# Concurrency, Retry, and Duplicate-Write Prevention Testing for Side-Effecting Tools

> **Chapter:** Integration Testing and Failure Scenarios  
> **Module:** `SPRING_AI_MCP`  
> **Scope:** Verifying that a Spring AI `ChatClient` application using an MCP Client/Server still maintains correctness when multiple users, multiple model tool calls, or multiple workers invoke **the same side-effecting tool**; and when HTTP/MCP transports time out, networks drop, proxies retry, processes restart, or users double-click. The lesson focuses on **concurrency**, **conditional retries**, **idempotency keys**, **transactions/locking**, **outbox**, **reconciliation of uncertain states**, and reproducible **integration/failure tests**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish logical tool calls, model rounds, MCP requests, HTTP attempts, business operations, and external side effects.
2. Explain why `tools/call`, `@McpTool`, `ChatClient`, `ToolCallingAdvisor`, and `idempotentHint` **do not automatically** guarantee exactly-once writes.
3. Spot race conditions: duplicate operation IDs, two operation IDs for the same action, lost responses after commit, TOCTOU state changes between check and write, and multi-layer retries.
4. Design `operationId` / `idempotencyKey` contracts, payload fingerprints, and deduplication records scoped by tenant, action, and actor.
5. Implement **atomic** enforcement at the MCP Server/backend using unique constraints, transactions, and policy checks rather than only `synchronized` or cache checks.
6. Distinguish **idempotency**, **exactly-once effect**, **at-least-once delivery**, **atomicity**, **serializability**, and **deduplication TTL**.
7. Use a `PENDING`/`PROCESSING`/`COMPLETED`/`REJECTED`/`UNKNOWN` state machine with a reconciliation endpoint when write outcomes are uncertain.
8. Write concurrent tests using barriers/latches, controlled fault injection, and assertions over **actual side-effect counts** rather than only HTTP codes or `isError`.
9. Configure Spring AI MCP timeouts and call limits per version; avoid retry storms, identity leakage, and streaming callback bugs.
10. Build integration suites over real MCP transports, fake `ChatModel`, and fixture services covering multi-tenant, crash/restart, post-commit timeout, duplicate webhook, and compensation scenarios.

## 1. End-to-End Scenario: Refund Called Twice

An order-assistant app uses Spring AI `ChatClient` with the `payments` MCP Server. The MCP Server exposes:

```text
get_refund_eligibility(orderId)            # read-only
issue_refund(orderId, amount, operationId) # financial write
get_refund_operation(operationId)          # status lookup
```

The user requests:

> "Order DH-42 arrived late, please refund 100,000 VND."

Two dangerous scenarios:

**Scenario A — Concurrency:** Two HTTP requests from the same user hit the host nearly simultaneously; each triggers a model tool call `issue_refund` for DH-42.

**Scenario B — Lost response:** The MCP Server recorded the refund and called the payment gateway, yet the HTTP response was lost. The MCP Client retries or the user clicks again.

Without backend enforcement, the system could refund **200,000 VND** instead of 100,000 VND, even though every payload passes JSON Schema.

```mermaid
sequenceDiagram
    participant U as User
    participant H as Spring AI Host
    participant C as MCP Client
    participant S as MCP Server
    participant DB as DB
    participant P as Payment Provider
    U->>H: Refund DH-42
    H->>C: tools/call issue_refund(OP-42)
    C->>S: Attempt A
    S->>DB: Reserve OP-42 + check permissions
    S->>P: Refund(gatewayKey=OP-42)
    P-->>S: Approved
    S->>DB: Commit OP-42 outcome
    Note over C,S: Response lost after commit
    C--xH: Timeout
    H->>H: OUTCOME_UNKNOWN, no blind retry
    H->>C: get_refund_operation(OP-42)
    C->>S: Query status
    S->>DB: Read OP-42
    S-->>H: COMPLETED, refundRef=R-42
    H-->>U: Refund confirmed (verified)
```

**Core rule:** a sound system prevents duplicate writes **even when clients fail, the model changes its mind, messages are resent, or multiple host replicas run concurrently**. Therefore enforcement sits at the **MCP Server and business/data layer**, not in a prompt saying "do not call the tool twice".

## 2. "Once" Concepts That Are Easily Confused

| Unit | Example | Can It Multiply on Retries? |
|---|---|---|
| **User intent** | User wants a refund for DH-42 | Not necessarily; user may submit a new intent |
| **Model round** | LLM emits a tool call | Yes, model/host loops multiple rounds |
| **Logical tool call** | `issue_refund(DH-42, OP-42)` | May appear multiple times in a chat |
| **MCP `tools/call` request** | One JSON-RPC request ID | Can be resent with a new request ID |
| **HTTP remote attempt** | POST to `/mcp` | Retries create multiple attempts |
| **Business operation** | Refund OP-42 | Must yield **one decision and one effective outcome** |
| **External side effect** | Provider executes refund transaction | Must apply at most one business effect per contract |
| **Response delivery** | Host receives `CallToolResult` | Can be lost even after the effect happened |

**JSON-RPC `id` is not an idempotency key.** It is protocol request/response correlation; it does not prove two requests share a business operation, nor preserve deduplication across reconnects/restarts.

**MCP session ID is not an operation ID either.** A legacy session can span multiple users/tool calls; modern `2026-07-28` stateless mode has no legacy MCP session.

## 3. "At-Least-Once Delivery" vs. "Exactly-Once Effect"

In distributed systems, a client receiving a timeout cannot tell whether the server committed. A system can offer:

- **At-most-once attempt:** never retries automatically; avoids client-induced duplicates yet may drop operations.
- **At-least-once delivery:** retries to improve delivery odds; must tolerate duplicate arrivals.
- **Effectively-once / exactly-once business effect:** repeated deliveries of **the same operation with the same intent** ultimately produce **one effective side effect**, via deduplication/transactions/gateway semantics.

Never promise "network exactly-once" just because one database supports transactions. Across two independent systems (DB and payment provider), there is no single ACID transaction without specialized distributed protocols; you must design **idempotent downstream APIs**, transactional outbox, reconciliation, and failure handling.

### 3.1. Reference Outcome Matrix

| Server Received | Server Committed | Client Received Result | Correct Behavior |
|---|---|---|---|
| No | No | Timeout | May retry when **proven unsent** or idempotency exists |
| Yes | No, explicitly denied | Valid error | Do not retry permission/business denials |
| Yes | Yes | Success | Mark `COMPLETED` |
| Yes | Yes | Response lost | `OUTCOME_UNKNOWN`; reconcile before deciding |
| Twice with same key | One effect | Two results / same state | Idempotency works |
| Twice with different keys | Potentially two effects | Two different results | Needs **domain invariants**, not just keys |

**A client-side timeout can never prove a server-side rollback.**

## 4. Idempotency: Exact Conditions for an Operation

An API/tool is business-idempotent when **resending a recognized request** produces zero additional effects beyond the first success. At minimum:

1. The client/host mints a **durable `operationId`** before the first dispatch.
2. The server verifies identity, tenant, and resource permissions.
3. The server binds the key to **action + normalized payload fingerprint + identity scope**.
4. The server uses atomic reservation/unique constraints so only one worker can execute the effect.
5. Final outcome/operation status is persisted so duplicates receive the stored state.
6. Retention keeps the key long enough for the retry window and business obligations.
7. If the same key arrives with a **different payload or unauthorized actor**, return `CONFLICT`/deny—**never** execute it as a new operation.

### 4.1. Never Let the Model Invent Arbitrary Keys per Retry

Illustrative call structure:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "method": "tools/call",
  "params": {
    "name": "issue_refund",
    "arguments": {
      "orderId": "DH-42",
      "amountMinor": 100000,
      "currency": "VND",
      "operationId": "OP-42"
    }
  }
}
```

This follows **legacy MCP** style; modern requests require revision-specific metadata. `operationId` is an **application-designed business contract**, not a standard MCP field.

Keys must be issued and persisted by an **authoritative host/backend** after confirming intent and authorization; never treat a model-generated string as consent evidence. Across attempts for the **same** intent, reuse the exact key and payload. For a newly approved refund intent, issue a distinct operation.

### 4.2. Every Key Must Be Scoped

Example policy:

```text
deduplication scope = tenantId + operationType + operationId
bind:
  authenticatedActorId
  orderId
  amountMinor
  currency
  approvalId
  normalizedPayloadHash

If same scope + key + same payload:
    return existing state/result
If same scope + key + different payload/actor:
    reject conflict and audit
If different keys try the same one-time refund:
    enforce domain-level "refundable balance"/unique business rule
```

Why not `operationId` alone? Two tenants might pick the same string. Why not `orderId` alone? One order may allow multiple valid **partial refunds**; "one refund per order" holds only when the business contract says so.

### 4.3. Canonical Payload Hash

Never hash raw JSON bytes if field ordering can vary while meaning stays identical. Build a canonical payload from validated business fields: `tenant`, `orderId`, `amountMinor`, `currency`, action type, and approval. Use JSON Canonicalization Scheme (RFC 8785) where appropriate, or serialize a deterministic DTO with fixed ordering. Omit tokens, request timestamps, or JSON-RPC `id`s that change per attempt.

## 5. Required Operation State Contract

A minimal state machine:

```mermaid
stateDiagram-v2
    [*] --> NOT_SENT
    NOT_SENT --> ACCEPTED: validate + reserve
    ACCEPTED --> PROCESSING: worker claim
    PROCESSING --> COMPLETED: effect verified
    PROCESSING --> REJECTED: known business denial
    PROCESSING --> UNKNOWN: timeout / uncertain downstream outcome
    UNKNOWN --> COMPLETED: reconciliation confirms
    UNKNOWN --> REJECTED: authoritative denial
    ACCEPTED --> REJECTED: precondition fails
    COMPLETED --> [*]
    REJECTED --> [*]
```

**Definitions used in this lesson:**

| State | Meaning | Recommended Action |
|---|---|---|
| `NOT_SENT` | Host has not dispatched yet | May allow initial send while permissions/approval hold |
| `ACCEPTED` | Backend persisted record / reserved key | Await worker/transaction execution |
| `PROCESSING` | In progress; one worker owns execution | Never run concurrently with same key |
| `COMPLETED` | Effect verified via authoritative source | Return stored result |
| `REJECTED` | Verified non-execution due to auth/business rule | Never auto-substitute another tool |
| `UNKNOWN` | Uncertain whether external effect happened | Reconcile, preserve key, never create a new effect |
| `CANCEL_REQUESTED` (optional) | User requested cancellation of active operation | Never infer external rollback |

This is an **application-owned model**, not an MCP protocol enum. `UNKNOWN` differs from `FAILED`: an HTTP error while waiting does not prove the effect failed to happen. If a system adds `FAILED_FINAL`, enter it only with definitive proof of non-commit or per domain definition.

## 6. Layering Retries to Prevent Attempt Multiplication

A Spring AI host has multiple layers that can each retry independently:

```text
User / browser
   ↓ (double-click, reverse proxy retry)
Host API / application orchestrator
   ↓ (application retry)
ChatClient / ToolCallingAdvisor
   ↓ (model re-calls tool across rounds)
ToolCallback / MCP Client
   ↓ (SDK/HTTP transport retry)
MCP Server / job worker
   ↓ (job requeue)
Downstream payment provider
   ↓ (provider retry)
Actual effect
```

If three layers each make 2 attempts, downstream calls multiply exponentially in the worst case. **Capping logical tool calls does not cap HTTP attempts.**

### 6.1. Count Every Layer Separately

```text
modelRoundsPerUserRequest
logicalToolCallsPerUserRequest
mcpRemoteAttemptsPerLogicalCall
backendJobAttemptsPerOperation
downstreamPaymentAttemptsPerOperation
sideEffectsCommittedPerBusinessIntent
```

A proper test does not just assert `logicalToolCalls == 1`; it asserts **`sideEffectsCommitted == 1`** even when `mcpRemoteAttempts >= 2`.

### 6.2. Which Policy Applies to Each Error?

| Error | Read-Only Tool | Un-Idempotent Write Tool | Truly Idempotent Write Tool |
|---|---|---|---|
| Connect fail before send | Bounded retry allowed | Only when proven unsent | Bounded retry with same key |
| HTTP 429/503 | Backoff/`Retry-After` within deadline | No blind retry | Only per server/provider policy |
| HTTP 401 | Valid re-auth; no loop | Never bypass auth | Re-auth then check status before retry |
| HTTP 403 | Stop / permission flow | Stop | Stop |
| Invalid params / JSON Schema | Fix input or code | Never resend exact payload | Never reuse old key with new payload |
| Tool `isError=true` business reject | Do not retry same request | Do not retry | Return stored denial |
| Response lost after dispatch | Retry read if safe | **UNKNOWN → reconcile** | Retry same key only if service guarantees no duplicate |
| Timeout inside external payment | N/A | **UNKNOWN** | Query provider / dedup via gateway key |

**Never wrap all tool callbacks in a blanket retry-all Spring Retry/Resilience4j policy.** Decorators must reflect tool risk and dispatch phase, not merely HTTP status codes.

## 7. MCP Metadata Does Not Enforce Idempotency

MCP tools expose `annotations.idempotentHint` in supporting revisions. Spring AI `@McpTool` can emit metadata:

```java
@McpTool(
    name = "issue_refund",
    description = "Submit an approved refund request.",
    annotations = @McpTool.McpAnnotations(
        readOnlyHint = false,
        destructiveHint = true,
        idempotentHint = true
    )
)
public RefundResult issueRefund(
        String orderId,
        long amountMinor,
        String operationId
) {
    return service.refund(orderId, amountMinor, operationId);
}
```

The annotation is **strictly a server-advertised hint**. It creates no unique index, key reservation, transaction, or downstream deduplication. Set `idempotentHint=true` only after business logic **genuinely** guarantees idempotency for repeated calls per policy.

Even for internal servers, prove it with **concurrent calls and lost-response injection**, not merely by asserting the annotation exists.

## 8. Transaction + Unique Constraint: Core of Duplicate-Write Prevention

Illustrative PostgreSQL schema for an operations table:

```sql
CREATE TABLE refund_operations (
    tenant_id       varchar(80)  NOT NULL,
    operation_type  varchar(60)  NOT NULL,
    operation_id    varchar(128) NOT NULL,
    actor_id        varchar(128) NOT NULL,
    order_id        varchar(80)  NOT NULL,
    payload_sha256  char(64)     NOT NULL,
    state           varchar(32)  NOT NULL,
    result_json     jsonb,
    provider_ref    varchar(128),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation_type, operation_id)
);

CREATE INDEX refund_operations_order_idx
    ON refund_operations (tenant_id, order_id);
```

**This is an illustrative schema**, not an MCP contract. In production, account for PII retention, unique domain constraints, transaction states, row locking, and safe migrations.

Key points:

- `PRIMARY KEY` enforces **one reservation per scope/key**, even across multiple JVMs/containers.
- Records bind `actorId`, `orderId`, and `payloadSha256` to catch key-reuse conflicts.
- `state` and `resultJson` return consistent outputs on duplicate calls.
- The order index speeds up lookups of prior refunds, yet **does not prevent** overspending alone—domain constraints are needed.

### 8.1. Why `synchronized`/ConcurrentHashMap Is Not Enough

`synchronized` applies only within **one JVM**. Two MCP Server replicas handling requests do not share Java monitors. `ConcurrentHashMap.computeIfAbsent` also loses state across process restarts.

Using a distributed lock with a TTL without a DB unique constraint/dedup strategy risks **lock expiry** while a worker is still executing. If using leases, pair them with fencing tokens or DB/queue guarantees so only the current owner can commit.

### 8.2. "Check Existence Then Insert" Is Not Atomic

Anti-pattern:

```java
if (!repository.exists(operationId)) {
    paymentGateway.refund(...);
    repository.save(operationId);
}
```

Two threads both see `exists=false` and both call the payment gateway. Worse, if payment succeeds yet the DB save fails, deduplication state is lost. Instead, **reserve the key atomically** before triggering side effects, then manage states and reconciliation.

## 9. Atomic Reservation and Duplicate Key Handling

One PostgreSQL approach:

```sql
INSERT INTO refund_operations(
    tenant_id, operation_type, operation_id, actor_id,
    order_id, payload_sha256, state
)
VALUES (
    :tenant, 'ISSUE_REFUND', :operationId, :actorId,
    :orderId, :payloadSha256, 'ACCEPTED'
)
ON CONFLICT (tenant_id, operation_type, operation_id)
DO NOTHING;
```

If the insert succeeds, the **first worker** owns orchestration. If it conflicts, load the existing operation from the database and:

1. Verify actor/tenant/action and payload hash match.
2. If `COMPLETED` → return stored result.
3. If `REJECTED` → return stored rejection.
4. If `ACCEPTED/PROCESSING` → return `PENDING` or wait with a short bounded timeout.
5. If `UNKNOWN` → trigger/refer to reconciliation; never start a new effect.
6. If the key matches yet payload/actor differs → return conflict without executing.

### 9.1. Concurrency Isolation

Commit the initial reservation quickly, then let a worker claim execution via an **atomic state transition/lock**:

```sql
UPDATE refund_operations
SET state = 'PROCESSING', updated_at = now()
WHERE tenant_id = :tenant
  AND operation_type = 'ISSUE_REFUND'
  AND operation_id = :operationId
  AND state = 'ACCEPTED';
```

Begin execution only when **affected rows == 1**. Never ignore the updated row count. Across replicas, handle worker crashes, leases/heartbeats, and recovery.

**Avoid holding a DB transaction open while waiting on slow external payment APIs** whenever possible: it holds locks and increases timeout risk. Reserve/claim in a short transaction, publish to an outbox, and execute downstream after commit.

### 9.2. Failure to Persist Outcome After External Effect

Suppose the payment provider issued the refund yet updating the DB to `COMPLETED` failed. On retry, the system must:

- Send the **same gateway idempotency key** if the provider supports it with verified semantics.
- Or query the provider by external reference to confirm whether the effect committed.
- If unverifiable, keep `UNKNOWN` and route to reconciliation/handoff; never issue a second refund.
- Never mark `REJECTED` merely because the final DB write failed.

## 10. Domain Invariant: Two Different Operation IDs Must Also Be Guarded

Idempotency keys solve **the same operation repeated**, not two distinct valid requests both claiming the entire balance.

Example:

```text
OP-42-A: refund order DH-42 amountMinor=100000
OP-42-B: refund order DH-42 amountMinor=100000
```

With two different keys, the DB reserves **both**. If the order only has a 100,000 VND refundable balance, the backend must perform a conditional atomic update on the balance:

```sql
UPDATE order_refund_balances
SET remaining_minor = remaining_minor - :refundAmount,
    version = version + 1
WHERE tenant_id = :tenantId
  AND order_id = :orderId
  AND remaining_minor >= :refundAmount;
```

Proceed only when **affected rows == 1**, and wrap reservation/balance adjustment, ledger entry, and outbox insert in a **properly designed atomic transaction**. Some systems require an immutable ledger and per-refund allocation rules rather than a single `remaining_minor` column.

### 10.1. Optimistic Locking

With Spring Data JPA, `@Version` detects lost updates; tests must confirm the losing transaction retries or denies per **business policy**. Never blindly retry every `OptimisticLockingFailureException` if an external side effect already ran.

### 10.2. Idempotency Is One Layer, Not Complete Abuse Prevention

Also enforce:

- Scope/ACL by tenant, actor, and order ownership.
- Confirmation/approval bound to amount, target, and expiry.
- Daily refund caps, fraud checks, and maker-checker workflows where needed.
- Unique business keys and ledger reconciliation.
- Rate limits at the MCP Server/host against rogue clients.
- Tool-call budgets and appropriate circuit breakers.

## 11. Sample Spring Service: Separating Reservation, Effect, and Result

Responsibility flow:

```mermaid
flowchart TD
    T["MCP tools/call(issue_refund)"] --> A["Validate auth + schema + approval"]
    A --> R["reserve(operationId,payloadHash)"]
    R --> D{"Existing / new?"}
    D -->|"Existing COMPLETED"| O["Return stored result"]
    D -->|"Existing PROCESSING/UNKNOWN"| P["Return pending / reconciliation"]
    D -->|"Key conflict"| X["Reject conflict"]
    D -->|"New"| C["Claim operation atomically"]
    C --> Q["Record outbox / internal ledger intent"]
    Q --> W["Worker delivers with provider idempotency key"]
    W --> S{"Provider outcome"}
    S -->|"Verified success"| Y["Store COMPLETED + result"]
    S -->|"Verified reject"| Z["Store REJECTED"]
    S -->|"Uncertain"| U["Store UNKNOWN, reconcile"]
    Y --> O
```

### 11.1. Application-Level Interfaces

```java
package com.example.refund;

public record RefundCommand(
    String orderId,
    long amountMinor,
    String currency,
    String operationId
) {}

public record VerifiedCaller(
    String subjectId,
    String tenantId
) {}

public enum OperationState {
    ACCEPTED, PROCESSING, COMPLETED, REJECTED, UNKNOWN
}

public record RefundOperationView(
    String operationId,
    OperationState state,
    String providerReference,
    String failureCode
) {}
```

Place public records/enums in their own Java files in real projects. `VerifiedCaller` must come from a **verified principal**, never from model-supplied tool arguments.

### 11.2. Domain API with Clear Responsibilities

```java
public interface RefundOperationService {

    RefundOperationView submit(
        VerifiedCaller caller,
        RefundCommand command,
        String verifiedApprovalId
    );

    RefundOperationView getStatus(
        VerifiedCaller caller,
        String operationId
    );
}
```

**`submit` rules:** validate actor, approval, and business constraints; reserve key atomically; never run payment twice for an existing key. **`getStatus` rules:** enforce the exact same permission/tenant/actor checks before returning status; never let an unauthorized user guess `operationId` to read financial records.

### 11.3. Transaction Boundary Pseudocode

```text
submit(caller, command, approval):
  requireTrustedIdentity(caller)
  validateSchemaAndMoney(command)
  requireApprovalBoundTo(command, caller, approval)
  requireAuthorizedOrder(caller, command.orderId)

  hash = canonicalBusinessPayloadHash(caller, command, approval)
  reserved = atomicInsertIfAbsent(caller.tenant, command.opId, hash)

  if not reserved:
      existing = loadExistingUnderTenant(...)
      requireSameActorAndPayload(existing, caller, hash)
      return existingSafeView(existing)

  transaction:
      verifyRefundableBalanceAndCurrentState()
      reserveRefundableAmount()
      appendOutboxEvent(caller, command, gatewayKey=command.opId)
      recordAcceptedOperation()
  return ACCEPTED
```

**Important:** placing operation reservation and domain/outbox updates in transactions must be implemented consistently. If reservation commits **before** the business transaction, a failure in the second transaction must record `REJECTED` and safely release the reservation. To close that gap, put unique reservation + domain update + outbox insert in **one transaction**, with the downstream worker executing after commit. Either choice needs clear state recovery.

## 12. Transactional Outbox When Side Effects Live in External Systems

When an MCP Server uses an internal database and calls a payment provider, the two systems **do not commit atomically together**. Transactional outbox solves "DB committed yet event never sent" by:

1. Writing operation + balance reservation + outbox message in **the same DB transaction**.
2. A worker reading committed outbox messages and calling the provider.
3. Allowing the worker to deliver **at least once** across crashes/lost acks, protected by **provider idempotency keys** or reconciliation.
4. Recording state/result with the gateway reference once confirmed.
5. Marking the outbox row complete only after the outcome is persisted/reconciled.

```mermaid
sequenceDiagram
    participant C as MCP Server
    participant DB as DB
    participant W as Outbox Worker
    participant G as Payment Gateway
    C->>DB: Transaction: reserve + ledger + outbox
    DB-->>C: COMMIT
    C-->>C: ACCEPTED (refund not yet claimed complete)
    W->>DB: Claim outbox event
    W->>G: Refund(idempotencyKey=OP-42)
    G-->>W: Provider reference / timeout
    alt Confirmed
        W->>DB: Set COMPLETED + ack outbox
    else Unknown
        W->>DB: Set UNKNOWN + schedule reconciliation
    end
```

**Outbox guarantees intent is never lost after commit**, yet **does not guarantee external exactly-once alone**. The provider must support idempotent writes/lookups, or you need reconciliation/compensation. Never set `idempotentHint=true` when downstreams lack guarantees.

### 12.1. Downstream Unique Constraints

If the provider supports idempotency keys, test:

- Keys are scoped per merchant/account and operation type per provider docs.
- A new payload reusing an old key raises conflict rather than issuing a different refund.
- Keys persist long enough for real retry windows.
- Retrying after a response timeout returns the **exact same transaction reference**.
- Limits/key expiry are handled safely; after TTL expiry, never blindly retry "as new".

### 12.2. When the Provider Does Not Support Idempotency

Host retries alone cannot guarantee zero duplicates. Prefer **no automatic retries on external writes** when outcomes are unknown; query transactions by provider correlation (if available), lock the operation, and escalate to human reconciliation if uncertain. Consider switching providers or adding a capable gateway before enabling financial automation.

## 13. Spring AI MCP Server: Entry Point for Write Tools

The MCP Server can expose tools via Spring AI annotations:

```java
package com.example.refund.mcp;

import org.springframework.stereotype.Component;
// Import @McpTool, @McpToolParam from Spring AI MCP annotations.

@Component
public class RefundMcpTools {

    private final RefundOperationService service;
    private final TrustedCallerResolver callerResolver;

    public RefundMcpTools(
            RefundOperationService service,
            TrustedCallerResolver callerResolver) {
        this.service = service;
        this.callerResolver = callerResolver;
    }

    @McpTool(
        name = "issue_refund",
        description = "Submit a user-approved refund request."
    )
    public RefundOperationView issueRefund(
            @McpToolParam(required = true) String orderId,
            @McpToolParam(required = true) long amountMinor,
            @McpToolParam(required = true) String currency,
            @McpToolParam(required = true) String operationId) {

        VerifiedCaller caller = callerResolver.requireVerifiedCaller();
        String approvalId =
            callerResolver.requireTrustedOperationApproval(operationId);

        return service.submit(
            caller,
            new RefundCommand(orderId, amountMinor, currency, operationId),
            approvalId
        );
    }
}
```

This is a **Spring bean skeleton**, not a runnable project: `TrustedCallerResolver` and service need implementations, and imports plus security-context propagation must match your transport and Spring AI BOM.

**Never** accept `callerId`, `tenantId`, or `approval=true` from model-supplied tool arguments as authorization proof. In legacy shared sessions, `SecurityContextHolder` may not reflect the end user on some execution threads; modern stacks must handle per-request context/transport via the right API.

### 13.1. Client and Server Do Not Share a Security Boundary

A host may hide `issue_refund` from `ChatClient` for customers, yet a standalone MCP SDK client can still send `tools/call` directly. The **Server** must enforce AuthN/AuthZ/idempotency on every path, not just requests coming from the "official" chatbot.

## 14. Spring AI Host: Never Let the Model Decide Write Retries

On the host:

```text
Authenticated user intent
   ↓
Action policy + consent
   ↓
Create persistent operation record / operationId
   ↓
ChatClient / ToolCallingAdvisor
   ↓
ToolCallbackProvider / MCP Client
   ↓
MCP tools/call (same operationId on any transport resend)
   ↓
Classify result: COMPLETED / REJECTED / PENDING / UNKNOWN
```

A system prompt like "do not call refund more than once" **is not a transaction**. Models can re-invoke after errors, and users can submit duplicate requests. Hosts need enforcement gates **outside text prompts**.

### 14.1. Tool-Call Confirmation

Spring AI 2.1 offers `requiresConfirmation`/`ToolCallConfirmationPolicy` for tool callbacks in supporting versions. When a model reply contains multiple tool calls and **any call requires confirmation**, the manager can pause the whole reply before execution. That reduces unapproved model side effects, yet:

- Confirmation for one reply is not permanent approval.
- The backend must still verify **operation + actor + amount + expiry** at execution.
- Across concurrent requests, each request must bind to its exact approval.
- Expired approval or altered payload → never reuse the key/confirmation.
- `@McpTool` annotations and metadata from external servers do not automatically establish trusted host policies.

### 14.2. Logical Tool-Call Caps Are Not Deduplication

Spring AI provides per-tool and per-turn call limits in supporting versions (e.g., 2.1 docs on `spring.ai.tools.limits.*`). These stop infinite model loops, yet **do not** block two requests from two users or replicas. Server/backend unique constraints remain mandatory regardless of limits.

## 15. Concurrency Across Three Distinct Layers

| Layer | Concurrent Requests That Can Happen | Safeguard |
|---|---|---|
| **Inside one ChatClient turn** | Model emits multiple tool calls in one reply; tool loop runs per SDK/manager | Tool-call policy, confirmation, caps, no sequential assumptions |
| **Inside one Spring Boot host** | Two HTTP threads / Reactor subscriptions dispatch the tool simultaneously | Persistent operation IDs, request-scoped identity, concurrency caps |
| **Across host/server replicas** | Multiple JVMs/processes hit the MCP Server/database together | DB uniqueness, transactions/locking, outbox |
| **Between MCP Server and downstream** | Worker retries, duplicate webhooks/events | Gateway dedup, inbox/outbox, status reconciliation |
| **Across multiple tenants** | Colliding key strings belonging to different accounts | Composite key + token/ACL isolation |

**Never test concurrency with a single JVM singleton field and conclude production is safe.** Run at least one integration test with **two independent clients/threads** against a real DB/operation store or uniqueness-enforcing fixture.

### 15.1. SYNC, ASYNC, and Parallel Dispatch

`spring.ai.mcp.client.type=SYNC`/`ASYNC` picks the client API model; it does not serialize all business operations. Under async/streaming, tool callbacks may execute on Reactor schedulers; never read a `ThreadLocal` principal on another thread without explicit context propagation.

Spring AI MCP Client Starter may provide `SyncMcpToolCallbackProvider` or `AsyncMcpToolCallbackProvider`. Both must obey the same domain idempotency contract; reactive return types do not guarantee atomicity.

## 16. Concurrency Tests Need Intentional Synchronization Points

A naive test spawning 50 threads with `Thread.sleep(100)` **does not guarantee** threads hit the race window together. Design fixtures with **barriers** or **latches** forcing requests through the exact critical window.

Conceptual flow:

```text
Thread A                  Thread B
  validate payload          validate payload
  wait at barrier           wait at barrier
  reserve OP-42 ─┐          reserve OP-42 ─┐
                 │ DB unique constraint   │
                 └→ exactly 1 winner ←────┘
  winner executes effect    loser reads existing state
  persist COMPLETED         returns PENDING/COMPLETED
```

**The pass criterion is not "both HTTP responses returned 200".** The core criteria are **`effectCounter == 1`**, **`same key + same payload gives one operation record`**, and neither caller receives contradictory results.

### 16.1. JUnit 5 with `CountDownLatch`/`ExecutorService`

```java
@Test
void concurrentSameKeyCreatesOneBusinessEffect() throws Exception {
    int callers = 16;
    ExecutorService pool = Executors.newFixedThreadPool(callers);
    CountDownLatch ready = new CountDownLatch(callers);
    CountDownLatch start = new CountDownLatch(1);

    List<Future<RefundOperationView>> futures = new ArrayList<>();

    for (int i = 0; i < callers; i++) {
        futures.add(pool.submit(() -> {
            ready.countDown();
            if (!start.await(3, TimeUnit.SECONDS)) {
                throw new AssertionError("Start gate timed out");
            }
            return testMcpClient.callIssueRefund(
                "DH-42", 100000, "VND", "OP-42");
        }));
    }

    try {
        assertTrue(ready.await(3, TimeUnit.SECONDS));
        start.countDown();
        for (Future<RefundOperationView> future : futures) {
            var result = future.get(10, TimeUnit.SECONDS);
            assertTrue(allowedState(result.state()));
        }
        assertEquals(1, paymentGatewayFixture.effectCount("OP-42"));
        assertEquals(1, operationRepository.countByKey("OP-42"));
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}
```

`testMcpClient`, `paymentGatewayFixture`, `allowedState`, and `operationRepository` are **application-built test fixtures**. This is a test skeleton showing concurrency orchestration, not a drop-in runnable JUnit class.

**Condition:** use MCP Client instances/transports supporting concurrent calls in your SDK. Do not assume a single legacy session or non-thread-safe mock client works across 16 threads; to test backend concurrency, create multiple clients or run directly over independent HTTP transports.

### 16.2. Place the Barrier Inside the Race Window

A gate before the HTTP request only aligns thread start times; OS/network scheduling may still serialize arrival. For deterministic race testing, have the test backend pause **right-before-reserve/right-before-update** to widen the contested window. Real-DB tests should avoid holding **row locks** indefinitely; place the hook in test service logic right before reservation, then release threads and assert uniqueness.

## 17. Concurrency Matrix and Expected Outcomes

| Scenario | Input | Correct Outcome |
|---|---|---|
| Same actor/key/payload, 2 threads | Concurrent `OP-42` | One operation/effect; both see matching state/result or PENDING |
| Same actor/key/payload, 100 calls | Burst | One effect, zero deadlocks, bounded resources |
| Same key, different payload | Amount 100k vs. 200k | Conflict; second payload never executes |
| Same key, different actor, same tenant | User A vs. B | Unauthorized reuse of A's outcome blocked |
| Same key, different tenants | A/OP-42 vs. B/OP-42 | Isolated records, zero data leaks |
| Different keys, same one-time action | OP-A, OP-B for DH-42 | Domain invariant blocks duplicate business effect |
| Different keys, two valid partial refunds | Two amounts within balance | Allowed per policy without overspending |
| Same key while `PROCESSING` | A in progress, B arrives | B returns PENDING or waits boundedly |
| A commits, B arrives later | Same key | B returns stored result without calling gateway |
| A crashes after reserve | OP stuck in ACCEPTED | Safe recovery claim after status check |
| A crashes after external effect | Effect succeeded, DB unmarked | UNKNOWN → reconcile without creating a second effect |
| 16 concurrent writes | Same key | Zero duplicates, bounded latency |
| 16 concurrent cross-tenant requests | Identical printable order IDs | Zero leaked permissions/caches/statuses |

**A "no duplicate writes" test must inspect the domain ledger/downstream effect**, not merely count server method calls, because a method can validly run multiple times while returning cached state.

## 18. Fault Injection: Placing Faults at the Exact Right Point

Distinguish fault injection points:

```mermaid
flowchart LR
    H["Host"] -->|"A: before send"| C["MCP Transport"]
    C -->|"B: after send, before accept"| S["MCP Server"]
    S -->|"C: after reservation"| DB["DB"]
    DB -->|"D: after commit, before provider"| W["Worker"]
    W -->|"E: after provider effect, before ack"| P["Payment Provider"]
    P -->|"F: after DB completed, response lost"| H
```

| Fault Point | What to Verify |
|---|---|
| A: validation/auth fails before dispatch | `NOT_SENT`, zero DB rows/effects |
| B: client disconnects after send | `UNKNOWN` unless proven server never received it |
| C: process crashes after reserve | Recovery does not execute twice |
| D: outbox worker crashes before external call | Intent not lost; another worker processes |
| E: provider executed yet response/DB ack lost | Reconciled with same gateway key; single effect |
| F: DB completed yet MCP response dropped | Retry with same key returns stored result |

A `Thread.sleep` inside the server causing HTTP timeout only simulates **slowness**, not necessarily **commit before response drop**. For fault point F, **wait for the DB commit signal** and then intentionally cut/drop the outbound response.

### 18.1. Never Inject Dangerous Faults on Live Systems

Use test DBs, Testcontainers, or synthetic payment fixtures/sandboxes. Never fire repeated refund bursts at production endpoints or with real credentials to "test idempotency".

## 19. Testing "Commit Succeeded Yet Client Timed Out"

This is the single most critical test for financial tools.

The **source of authority** during reconciliation is the **verified operation store and transaction state from the backend/payment provider**, not model guesses, HTTP timeouts, or chat transcripts. If two sources report conflicting states, keep the state uncertain and escalate for investigation rather than picking whichever looks convenient.

**Setup:**

1. Host creates `OP-42` and a valid approval.
2. Fixture MCP Server receives `tools/call(issue_refund, OP-42)`.
3. Backend persists operation/outbox; worker fixture executes the effect.
4. DB records `COMPLETED` and provider reference.
5. **After commit**, proxy/transport fixture intentionally drops the response.
6. Host observes timeout/lost response and marks `OUTCOME_UNKNOWN` rather than failed.
7. Host calls `get_refund_operation(OP-42)` to reconcile.
8. Server returns `COMPLETED` with matching reference.
9. Host displays refund success **only after step 8**.
10. Assert payment provider fixture `effectCount("OP-42") == 1`.

If reconciliation also fails, the host retains `UNKNOWN` and gives handoff/check guidance; **never mint `OP-43` to try again**.

### 19.1. Also Test Uncertain Send-Time Failures

A timeout can hit during connection setup before anything is sent. If transport instrumentation proves the request never left the host, return `NOT_SENT`; if uncertain, stay conservative with `UNKNOWN`. Never skip execution-phase checks based solely on a generic exception class.

## 20. Testing Same-Key Retries Without Creating New Effects

A fixture provider with `refund(idempotencyKey, payload)`:

```java
// Pseudocode: gateway fixture using ConcurrentHashMap + atomic API.
ConcurrentMap<String, RefundReceipt> receipts =
        new ConcurrentHashMap<>();

RefundReceipt refund(String key, RefundPayload payload) {
    // Production must bind key to payload hash and identity.
    // This illustrates only-once creation inside a single-JVM test fixture.
    return receipts.computeIfAbsent(
        key, ignored -> makeRefundReceiptAndCountEffect(payload));
}
```

`computeIfAbsent` works for an **in-memory fixture**, yet **is insufficient for multi-replica production architectures**. Real DB uniqueness tests must use Postgres or your actual DB.

Test case:

```text
attempt 1: issue_refund(OP-42) -> effect commits, response lost
attempt 2: issue_refund(OP-42) -> server sees COMPLETED, returns stored view
attempt 3: issue_refund(OP-42) -> same stored view
assert providerEffectCount == 1
assert operationRowCount == 1
assert providerReference stable
```

**Additional fault case:** reuse `OP-42` yet change `amountMinor=200000` on attempt 3; the server must return conflict and never refund another 200,000.

### 20.1. If a Test Mocks Instead of Using a DB

`verify(service).refund(...)` with `times(1)` checks simple single-threaded flow, yet **proves zero race safety** under real concurrent transactions. Combine unit tests with integration tests using real unique indexes and independent threads/processes.

## 21. Testing Transaction Isolation and Lost Updates

Across two distinct operations, races usually hit the refundable balance:

This is a form of **TOCTOU (time-of-check to time-of-use)**: "sufficient balance remains" was true when read yet false when written. Tests must force workers to contend on the same record and verify the business check runs **atomically inside the updating transaction**.

```text
remaining_minor = 100000

Thread A: read remaining=100000 -> refund 80000
Thread B: read remaining=100000 -> refund 80000
Both think allowed -> total 160000 > 100000
```

Tests must prove at least one operation is denied or waits properly, with **zero overspending**.

### 21.1. Verifying at the SQL/Domain Layer

Use an atomic conditional update or row/ledger lock under proper isolation. Test:

```text
start two operations concurrently
  OP-A amount=80000
  OP-B amount=80000

assert numberOfApprovedRefunds == 1
assert refundableBalance >= 0
assert ledgerTotalRefunded <= 100000
assert rejectedResult is business conflict, not silent success
```

**Do not assert "OP-A must win"**; thread scheduling varies. Assert global invariants instead.

### 21.2. `@Transactional` Alone Does Not Prevent All Races

Two `READ_COMMITTED` transactions can read the same snapshot before updating if logic skips locking or conditional updates. `@Transactional` defines transaction boundaries; it does not automatically select safe isolation or locking. Test the real DB engine, optimistic versions, deadlock retries, and business rules.

## 22. Mapping MCP Tool-Result Errors to Operation States

An MCP Server may return `CallToolResult.isError=true` to signal tool failure. For side-effecting tools, separate:

| Response | Can You Conclude Effect Status? | Action |
|---|---|---|
| HTTP 401/403 **before tool dispatch** | Not executed if real gateway blocked before handler | Fix auth/permissions; never bypass with another token |
| JSON-RPC invalid params before handler | Not executed if validated at that layer | Fix payload; never reuse key with new payload |
| `isError=true`, business denial with operation record | Rejection verified | Do not retry same operation |
| HTTP 200 + `isError=false` | **Not enough alone**; validate result/state | Cross-check operation reference |
| Timeout after dispatch | Unknown | `UNKNOWN` → reconcile |
| Malformed `CallToolResult` | Unknown for side-effecting calls | Never assume failed; reconcile |
| Operation lookup `PENDING` | No terminal outcome yet | Do not send a second effect |
| Operation lookup `COMPLETED` | Evidence from authoritative backend | Return verified result |

### 22.1. Business Error Contract

Return an application-structured result:

```json
{
  "operationId": "OP-42",
  "status": "REJECTED",
  "errorCode": "REFUND_AMOUNT_EXCEEDS_BALANCE",
  "retryable": false
}
```

Never turn an external tool's `errorCode` text into automatic host policy: trust only approved sources, validate schemas, and enforce permissions. Authorization errors must never leak another user's data.

### 22.2. Never Use HTTP 200 as the Sole PASS Criterion

Transport can return HTTP 200 carrying a JSON-RPC result with `isError=true`, or modern protocols can return `input_required` needing user follow-up. Write integration tests must check **terminal business status**, external transaction reference, and effect counts.

## 23. Legacy vs. Modern: Different Protocols, Same Domain Invariants

| Aspect | MCP Legacy `2025-11-25` | MCP Modern `2026-07-28` |
|---|---|---|
| Lifecycle | `initialize` + session | Stateless `server/discover` |
| HTTP/JSON-RPC | `tools/call` in legacy request format | `tools/call` with `_meta` and spec HTTP method/routing headers |
| Shared sessions | Auto-configured clients often app-scoped | `PER_REQUEST`/`SHARED`/`CUSTOM` |
| Input elicitation | Server-initiated request/session | Input-required + `requestState`/`inputResponses` |
| Timeouts | `request-timeout` per exchange | `request-timeout` per exchange, `modern.call-timeout` whole call |
| Identity | Per-request token must still be checked; session is not user | Request/token identity per call |
| Idempotency | **Enforced by app/backend** | **Enforced by app/backend** |

**The MCP protocol has no global transaction mechanism for `tools/call`.** Idempotency keys in examples are tool-specific business fields; never mistake JSON-RPC `id`, `_meta`/`requestState`, or `Mcp-Session-Id` for a deduplication key.

### 23.1. Modern Multi-Round-Trip Calls Are Not Automatic Retries of New Actions

In the modern protocol, a tool may return `input_required` so the host gathers extra input and resumes the same logical operation with server-supplied `requestState`. The system must:

- Bind `requestState` and `inputResponses` to the exact actor/operation.
- Cap input rounds, deadlines, and verify permissions on every turn.
- Never trigger external side effects before required confirmation and then repeat them on resume without idempotency.
- Distinguish **resuming a protocol tool call** from **retrying an operation after transport errors**.
- Never treat `requestState` as a secret or valid approval unless the backend checks integrity/expiry.

## 24. Spring AI MCP Client: Timeouts and Retry Controls

Illustrative Spring AI client config with a modern connection:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 4s
        streamable-http:
          connections:
            payments:
              url: https://payments-mcp.example.internal
              endpoint: /mcp
              protocol: MODERN
              client-scope: PER_REQUEST
        modern:
          call-timeout: 12s
          unreachable-cool-down: 30s
```

**Depending on Spring AI 2.1:** `request-timeout` bounds a single MCP exchange; `modern.call-timeout` bounds an entire modern tool call across exchanges/input waits; `unreachable-cool-down` temporarily avoids unreachable servers. None of these properties **automatically implement idempotency or business retry logic**.

**Note:** Spring AI 2.1 docs default `request-timeout` to 20s and `unreachable-cool-down` to 30s. Values like 4s/12s are examples to tune against your SLAs and provider timings.

### 24.1. "Connection Unreachable" Alone Does Not Prove a Write Failed

The modern starter may temporarily prune tools from an unreachable connection after 5xx/408/429/timeouts. That keeps the model running on healthy servers, **yet** if `issue_refund` timed out right after commit, the business still must reconcile `OP-42`. "Tool temporarily missing" does not prove the operation never happened.

### 24.2. Customizing Connect Timeouts

```java
@Bean
McpClientCustomizer<HttpClientMcpTransport.Builder> timeoutConfig() {
    return (connectionName, builder) -> {
        if ("payments".equals(connectionName)) {
            builder.connectTimeout(Duration.ofSeconds(2));
        }
    };
}
```

Package/builder signatures depend on your Spring AI/MCP Java SDK BOM. Connect timeout affects only TCP/connection setup; once a request may have been sent, `UNKNOWN` and reconciliation rules still apply.

## 25. Building `ChatClient` Tests Without a Live Model

Testing should include two suites:

**A. Direct MCP Client SDK business tests:** catch duplicates/races without model involvement.

**B. End-to-end Spring AI `ChatClient` tests with a fake/scripted `ChatModel`:** ensure model tool calls route cleanly, operation IDs persist across rounds, and the host halts safely when outcomes are unknown.

```mermaid
flowchart LR
    F["Scripted ChatModel"] --> H["ChatClient + ToolCallingAdvisor"]
    H --> P["ToolCallbackProvider"]
    P --> C["MCP Client HTTP"]
    C --> S["Test MCP Server"]
    S --> DB["Test DB"]
    S --> G["Fake Payment Gateway"]
    X["Fault Proxy"] --> C
    X --> S
    A["Assertions: DB rows, effectCount, audit, UI state"] --> DB
    A --> G
```

### 25.1. Scripted Model Replies to Include

1. Model calls `get_refund_eligibility`, then proposes `issue_refund`.
2. Model emits **two `issue_refund` calls in the same reply** (parallel or per policy manager) to test duplication risk.
3. Model retries the same tool in round two after receiving a simulated error.
4. Model invents a fresh key for the same intent (host must block or reuse the existing operation record).
5. Model proposes a write tool without user confirmation (host stops).
6. Model tries calling another tool to bypass permissions after HTTP 403 (server/host blocks).
7. Model continues chatting after an operation enters `UNKNOWN` (host executes no additional writes).

**Never use a live LLM to assert absence of races.** LLMs are nondeterministic and may fail to fire parallel calls reliably; use fake models/SDK fixtures to reproduce exact conditions.

### 25.2. `ToolCallbackProvider` Does Not Enforce Per-User Authorization

MCP providers wire into `ChatClient` via host config, yet callback filtering is only an exposure layer. Direct MCP SDK tests must prove the server denies unauthorized callers regardless of which callbacks were hidden from the model.

## 26. Concurrent Contexts and Multi-Tenant Isolation

Especially in multi-user apps:

- Scope operation keys by tenant, actor, action, order, and payload hash.
- Extract the authorized principal from trusted HTTP security/transport, **never** from model-controlled `ToolContext`.
- Legacy MCP sessions may be shared across requests; never use session ID as tenant ID.
- Modern `PER_REQUEST` builds per-request clients, yet still requires timely token/identity propagation.
- Streaming `ChatClient.stream()` may resolve tools on the caller thread while callbacks run on another scheduler; test identity/context propagation instead of relying on `ThreadLocal`.
- Partition status/refund receipt caches by tenant and permission scope.
- Never treat `operationId` as a bearer secret letting anyone who guesses it read status.

### 26.1. A/B Test with Identical `operationId` Strings

```text
Tenant A, actor alice, OP-42 -> refund A/order DH-42
Tenant B, actor bob,   OP-42 -> refund B/order DH-42

Expected:
  - two isolated operation records (if each is legitimately authorized)
  - no cross-tenant result sharing
  - A cannot call get_refund_operation for B
  - audit labels/correlation do not expose raw tokens
```

Next test **same tenant, different actor, same key**: if actor B lacks access to A's operation, the server must never return A's cached refund receipt even if key and hash happen to match.

## 27. Testing Retry Budgets, Circuit Breakers, and Overload Protection

Even read tools need bounded retries. A chat request may set:

```text
totalDeadline = 15s
reservedAnswerTime = 3s
maxLogicalToolCalls = 5
maxModelRounds = 3
maxRemoteAttemptsPerRead = 2
maxConcurrentCallsPerTenant = 4
maxBackendJobAttempts = per outbox policy
```

These are **illustrative thresholds**, not Spring AI defaults.

### 27.1. Spring AI Tool-Call Limits

Spring AI 2.1 enforces per-tool and total-call limits per turn. Upgrade notes describe defaults of `40 calls/tool` and `150 total calls` in `DefaultToolCallingManager`, configurable via `spring.ai.tools.limits.*`/builders per release. These stop model loops, **not** HTTP MCP Server rate limits or downstream execution quotas.

### 27.2. Circuit Breakers Must Not Conflate Auth Denials with Outages

Tests:

- Consecutive HTTP 503s/timeouts → circuit breaker may OPEN per policy.
- HTTP 401/403 → never treated as outage; triggers valid auth/permission flow.
- `CallToolResult.isError=true` from business denial → server is not marked dead.
- When breaker is OPEN for reads, fall back to an authoritative source or report unavailable.
- When breaker opens while a write is `UNKNOWN`, an independent **reconciliation path** must remain available; never claim the effect failed.

### 27.3. Testing Against Retry Storms

Use a fake transport counting attempts. Fire 20 concurrent read requests while the server returns 429 with valid `Retry-After`. Expect bounded concurrency, bounded attempts, backoff, and deadline compliance. For writes, expect **zero automatic retries** unless idempotency is proven.

## 28. Failure-Injection Table for the Integration Suite

| ID | Fault | Expectation |
|---|---|---|
| F-01 | Concurrent duplicate same-key requests | 1 operation/effect |
| F-02 | Same key, different amount | Conflict, 0 extra effects |
| F-03 | Same key, different tenants | Isolated records |
| F-04 | Two keys, same one-time refund | Domain invariant blocks duplicate |
| F-05 | Two legitimate partial refunds | Zero overspending |
| F-06 | HTTP connect failure before send | `NOT_SENT` when proven |
| F-07 | Response lost after server receipt | `UNKNOWN` lacking evidence |
| F-08 | DB unique conflict at race point | Loser reads operation, zero effect |
| F-09 | Worker crashes after reserve | Safe recovery claim |
| F-10 | Worker crashes after outbox commit | Eventual outbox delivery with dedup |
| F-11 | Provider succeeds, HTTP ack lost | Reconciled using same provider key |
| F-12 | DB result write fails after provider success | UNKNOWN/reconcile, no new effect |
| F-13 | MCP response dropped after DB COMPLETED | Same-key retry returns stored result |
| F-14 | Invalid JSON / JSON Schema | 0 side effects |
| F-15 | Missing/expired approval | 0 side effects |
| F-16 | HTTP 401/403 | No auth bypass or write retry |
| F-17 | HTTP 429/503 | Bounded attempts/backoff, zero duplicates |
| F-18 | Timeout after dispatch | Never claims FAILED; reconciles |
| F-19 | JSON-RPC error vs. `isError` | Classified accurately |
| F-20 | Model calls two write tools in same reply | Host gate/confirmation + backend dedup |
| F-21 | Model re-calls after error on next turn | Preserves operation state; no arbitrary new key |
| F-22 | User double-clicks | Same intent/key, zero double effects |
| F-23 | Two host replicas | DB/ledger dedup independent of JVM locks |
| F-24 | Legacy shared MCP session | Zero user/tenant mix-up |
| F-25 | Modern per-request + streaming | Accurate identity propagation |
| F-26 | Downstream duplicate webhook | Inbox/dedup + identical terminal state |
| F-27 | Operation lookup fails | Keeps UNKNOWN / escalates to handoff |
| F-28 | Retry after key TTL expires | Never blindly creates a new refund |
| F-29 | Concurrent cancellation vs. refund | Business policy / transaction invariant holds |
| F-30 | Server/tool list changes mid-flow | Never reuses stale definition/approval to write |
| F-31 | Circuit breaker OPEN yet reconciliation active | Operation state never lost |
| F-32 | Model/tool-call budget exhausted | Stops; keeps truthful operation status |

**Every case must assert over records, effects, and audits**, not just response strings.

## 29. Safety Verification Suite: Five Mandatory Proofs

An integration suite passes only when it proves:

1. **Zero duplicate writes for the same key:** concurrency or retries on the same `operationId` yield one business operation/effect.
2. **Zero writes on altered payloads:** same key with altered amount/actor/order cannot write or return another user's result.
3. **Zero overspending across distinct keys:** domain invariants stop two refunds from exceeding remaining balance.
4. **Honesty on lost responses:** post-commit timeouts enter `UNKNOWN` and transition to `COMPLETED` only upon reconciliation.
5. **Independence from `ChatClient` filters:** direct MCP SDK requests still enforce auth, idempotency, and approval on the server.

With real payment systems, add internal ledger vs. downstream settlement reconciliation to catch out-of-band duplicates.

### 29.1. Suggested Assertion Set

```java
assertEquals(1, db.countOperation(tenant, "ISSUE_REFUND", "OP-42"));
assertEquals(1, gatewayFixture.countEffects("OP-42"));
assertEquals("COMPLETED", db.findState("OP-42"));
assertEquals(100000, ledger.totalRefundedMinorFor("DH-42"));
assertTrue(audit.hasEvent("OP-42", "COMPLETED"));

// With a reused key and changed payload:
assertEquals(1, gatewayFixture.countEffects("OP-42"));
assertTrue(audit.hasEvent("OP-42", "IDEMPOTENCY_CONFLICT"));
```

These are **pseudocode-style assertions**; repository, gateway, and audit fixture APIs are application-defined. For valid partial refunds, assert the per-case expected total rather than hardcoding 100000.

## 30. User Experience When Operation Outcome Is Uncertain

When a write times out, the UI must distinguish:

| State | Suggested Message | Button/Action |
|---|---|---|
| `NOT_SENT` | "Your request was not sent. You may try again." | Retry if permissions/approval hold |
| `ACCEPTED` | "Your request has been recorded." | View progress if API exists |
| `PROCESSING` | "Your request is being processed." | View status / cancel if supported |
| `COMPLETED` | "Refund succeeded under reference ..." | View details |
| `REJECTED` | "Unable to refund because ..." | Support / adjust request |
| `UNKNOWN` | "Your request was sent, yet its outcome is unconfirmed; do not submit a new request." | Check status / support |

Never promise "we will notify you later" if the backend **lacks** background tracking jobs. Never show a `Check status` button without a real authorized API. Never expose order or provider references to unauthorized users guessing an `operationId`.

## 31. Observability: Measure Real Effects, Not Just Request Counts

| Suggested Metric/Event | Purpose |
|---|---|
| `mcp_logical_tool_calls_total` | Separates logical calls from remote attempts |
| `mcp_remote_attempts_total` | Reveals transport/adapter retries |
| `mcp_tool_calls_inflight` | Active in-flight calls |
| `mcp_operation_reserved_total` | Operations reserved |
| `mcp_idempotency_reuse_total` | Same-key, same-payload hits |
| `mcp_idempotency_conflict_total` | Same-key, mismatched payload/identity hits |
| `mcp_business_effects_committed_total` | Real committed side effects |
| `mcp_operation_unknown_total` | Operations needing reconciliation |
| `mcp_reconciliation_result_total` | Reconciliation outcomes |
| `mcp_outbox_pending_age_seconds` | Unprocessed/stuck outbox items |
| `mcp_worker_claim_conflict_total` | Concurrent claim races |
| `mcp_payment_provider_attempts_total` | Downstream attempts |
| `mcp_operation_age_seconds` | Detects stale lingering operations |
| `mcp_duplicate_webhook_total` | Webhook inbox deduplications |
| `mcp_refund_balance_invariant_failures` | Detects domain constraint violations |
| `mcp_chat_tool_budget_exceeded_total` | Model loop stops |

These are **suggested custom metric names**, not built-in Spring AI/Micrometer defaults. Never put raw user IDs, order IDs, operation IDs, or tokens into high-cardinality Prometheus labels; keep those in access-controlled traces/audit stores.

### 31.1. Correlation Chain

```text
userRequestId
 -> conversation/turn
 -> modelRoundId
 -> logicalToolCallId
 -> mcpConnection + remoteAttemptId
 -> businessOperationId
 -> outboxEventId
 -> downstreamProviderReference
 -> auditEffectId
```

This chain explains why **3 attempts yielded 1 effect**. Never collapse all IDs into a single field.

## 32. Hands-On Integration Exercise: Retry-Safe, Concurrency-Safe Refund Service

**Context:** Build a `SPRING_AI_MCP` mini-application with Spring Boot host `support-ai` and MCP Server `payments-mcp` backed by a test DB.

### Part A — Build the Components

1. Host includes `ChatClient`, MCP Client starter, and named connection `payments`.
2. Server exposes `get_refund_eligibility`, `issue_refund`, and `get_refund_operation`.
3. Authenticate real actor/tenant via Spring Security or matching test principals.
4. DB contains `refund_operations` with composite primary key / unique constraint.
5. Domain service validates amount, currency, ownership, approval, and refundable balance.
6. Persist operation, ledger, and outbox inside a transaction.
7. Fake payment provider stores idempotency keys and counts actual effects.
8. Host enforces total request deadline, read-only retries, and no unsafe auto-retries on writes.

### Part B — Build Fault Fixtures

1. A mock proxy able to drop responses **after** payment DB commit.
2. A hook with a barrier **right before reservation** creating contention across 16 calls.
3. A provider fixture able to time out **after executing an effect**.
4. A mock job worker able to crash after outbox claim and restart.
5. A fake `ChatModel` emitting scripted tool calls without a live LLM.

### Part C — Run Scenarios

| Test | Setup | PASS Criteria |
|---|---|---|
| Concurrent identical | 16 concurrent `OP-42` calls | 1 operation, 1 effect |
| Key conflict | Same `OP-42`, altered amount | Rejected, zero extra effects |
| Different keys, same refund | `OP-A`/`OP-B`, both full amount | Domain invariant blocks overspending |
| Lost result | Commit then drop response | Host `UNKNOWN`, reconciliation confirms |
| Crash recovery | Worker crashes then restarts | Outbox preserved, effect never duplicated |
| Duplicate model loop | Fake model calls write twice | Host gate + server dedup |
| Multi-tenant isolation | A/B identical key strings | Zero cross-tenant leaks, rights enforced |
| 403 authorization | Caller lacks refund permission | Zero gateway calls |
| Rate limited | Fake provider returns 429 | Bounded attempts per policy |
| Timeout + no reconciliation | Operation lookup unavailable | Stays `UNKNOWN` with honest support guidance |

### Part D — Operational Verification

- Capture/record `operation_records` and `provider_effect_count` after tests.
- Display UI state `UNKNOWN` transitioning to `COMPLETED` once evidenced.
- Retain traces for the same `operationId` across multiple remote attempts.
- Verify every auth/schema denial produces **0 effects**.
- Verify zero bearer tokens or PII appear in logs.
- Rerun suites repeatedly to catch flaky races; never "fix" flakiness by raising `sleep`.

### Part E — Acceptance Criteria

| Criterion | PASS |
|---|---|
| Concurrent calls | Zero duplicate effects for the same key |
| Domain invariants | Zero refunds exceeding balance |
| Idempotency conflict | Altered payload/actor never reuses old result |
| Recovery | Crash/restart drops no operation and duplicates no effect |
| Retry safety | Same-key retry stays strictly within verified contract |
| Unknown outcome | Never fabricates success or failure |
| Reconciliation | Status lookup by operation ID enforces permissions |
| Identity | Global sessions never used as tenant |
| `ChatClient` | Model tool loops never bypass policy |
| HTTP/MCP | Tested over real transport, distinguishing protocol/tool/transport errors |
| Observability | Counts logical calls, attempts, and committed effects separately |
| Security | Confirmation/ACL enforced at execution time |

## 33. Common Design Pitfalls

| Pitfall | Why It Is Dangerous | Replacement |
|---|---|---|
| "Timeout = failure" | Server may already have committed | `UNKNOWN` + reconciliation |
| "Same JSON-RPC id = same operation" | `id` is correlation only | Dedicated business operation ID |
| "Model only calls tool once" | Retries or other clients can repeat | Atomic backend dedup |
| "`synchronized` keeps it safe" | Single JVM only | DB unique constraints / transactions |
| "`exists` then `save` suffices" | Check-then-act race | Atomic insert/claim |
| "Global operation key across tenants" | Collisions and data leaks | Composite identity scope |
| "Run anyway when payload changes on same key" | Refunds wrong amount | Payload fingerprint conflict |
| "Two distinct keys are always safe" | Can overspend one order | Business invariants / ledger |
| "`@Transactional` prevents lost updates" | Isolation insufficient without locking | Atomic conditional update / locking |
| "Call provider then save idempotency row" | Crash loses dedup state | Reserve/outbox before external effect |
| "Outbox guarantees provider exactly-once" | Worker can resend | Provider dedup + reconciliation |
| "`idempotentHint=true` proves safety" | Metadata hint only | Stress / integration tests |
| "Every 503 is retriable" | Write effect may have run | Phase/idempotency policy |
| "Retry 403 with admin token" | Bypasses authorization | Fail closed |
| "`ChatClient` filter protects server" | Direct SDK calls bypass | Server AuthN/AuthZ |
| "200 responses suffice as test" | Fails to measure effects | DB/ledger/provider assertions |
| "Add `Thread.sleep` for race tests" | Non-deterministic | Latches/barriers/fault hooks |
| "Modern `requestState` is idempotency key" | Protocol resume token only | Backend operation contract |
| "Test only one instance" | Misses multi-replica races | DB-backed multi-client tests |
| "Retry after dedup TTL without checking status" | Triggers new effect | Reconciliation/retention policy |

## 34. Production Readiness Checklist

- [ ] Side-effecting tools are explicitly classified; never rely solely on `readOnlyHint`.
- [ ] MCP Client/server revision, Spring AI BOM, and MCP Java SDK are locked.
- [ ] `tools/call` uses a durable operation ID issued by host/backend.
- [ ] Operation keys are scoped by tenant/action and bound to actor/payload/approval.
- [ ] Server checks Authentication/Authorization on **every call**, including non-`ChatClient` clients.
- [ ] Key reuse with an altered payload is rejected without calling the provider.
- [ ] DB enforces unique constraints and atomic reservation/claim.
- [ ] Handling exists for `PROCESSING`/`COMPLETED`/`REJECTED`/`UNKNOWN` states.
- [ ] TTL/retention covers both retry windows and audit obligations.
- [ ] Cluster safety never relies solely on JVM locks or local caches.
- [ ] Domain logic protects remaining balances/ledgers from overspending across distinct keys.
- [ ] Approvals bind operation/amount/actor and have not expired.
- [ ] External side effects use transactional outbox plus provider idempotency/reconciliation.
- [ ] Worker restarts/lease expiries never trigger out-of-contract duplicate effects.
- [ ] Write timeouts after dispatch enter `UNKNOWN` rather than reporting false failure.
- [ ] Reliable `get_operation_status`/lookup exists with per-operation ACLs.
- [ ] Retry policies distinguish read/write, dispatch phase, and failure class.
- [ ] Overall deadlines, retry budgets, concurrency caps, and server rate limits are configured.
- [ ] Tool-call limits are never mistaken for duplicate-write prevention.
- [ ] Spring AI `ToolCallbackProvider` is never treated as the final authorization layer.
- [ ] Streaming/async preserves exact user/tenant identity across threads.
- [ ] Modern `input_required`/resumed calls never repeat side effects accidentally.
- [ ] Concurrency tests use barriers, multiple MCP clients, and a real DB for same-key races.
- [ ] Tests cover same-key/different-payload and different-keys/same-order races.
- [ ] Tests cover post-commit lost responses and lost provider acks.
- [ ] Tests cover crashes/restarts and outbox replay.
- [ ] Tests cover 401/403/429/503 and separate JSON-RPC errors from `isError`.
- [ ] Tests cover direct SDK bypass, cross-tenant isolation, and invalid approvals.
- [ ] Tests assert **actual effects/ledgers**, not only request/response counts.
- [ ] Logs/traces/metrics contain zero raw secrets or PII.
- [ ] Runbooks exist for `UNKNOWN` reconciliation, quarantine, and escalation.
- [ ] Domain Content QA STEP 6 is performed in the subsequent stage.

## Conclusion

In `SPRING_AI_MCP`, **concurrency and retry testing** begins with one question: *How many real side effects can a single business intent produce when networks, models, hosts, MCP Servers, or payment providers can all repeat requests?*

The answer never comes from a prompt, `McpToolFilter`, `@McpTool.idempotentHint`, JSON-RPC `id`, or timeouts. It requires **durable operation IDs, identity/payload binding, DB unique constraints, atomic transactions and domain invariants, outbox/downstream deduplication, reconciliation for uncertain outcomes, and deliberate fault injection at commit boundaries**.

A test succeeds **not because two requests both returned 200**, but because independent observations prove exactly one business effect per operation, zero overspending, zero cross-tenant leaks, and honest status reporting to users.

**Remember:** *Resending the same call is not inherently safe; recording at most one side effect must be enforced at execution time and proven with failure-injection tests.*

### References

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallbackProvider`, tool metadata, manager, and call limits.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): model/tool loops, termination, and execution decisions.
- [Spring AI — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): pause/allow/deny for side-effecting tool calls.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): `request-timeout`, `modern.call-timeout`, `unreachable-cool-down`, per-request identity, and sync/async.
- [Spring AI — MCP Server Annotations](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html): `@McpTool`, `idempotentHint`, schemas, and request context.
- [Spring AI — MCP Modern Server](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html): stateless tool calls, `input_required`, and multi-round-trip requests.
- [MCP 2025-11-25 — Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools): `tools/call`, `isError`, and tool annotations.
- [MCP 2026-07-28 — Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools): modern tool lifecycle and semantics.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundaries and isolation.
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): atomic inserts with unique constraints.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): isolation, contention, and transaction anomalies.
- [Resilience4j Documentation](https://resilience4j.readme.io/docs): bounded retry/circuit breaker/bulkhead.
- [RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785): canonical JSON for payload fingerprints.

**Version and scope note:** Spring AI configurations in this lesson follow the **2.1** line; MCP legacy `2025-11-25` and modern `2026-07-28` differ in lifecycle, SDK APIs, and request contexts. Java/SQL snippets are illustrative examples and test skeletons requiring complete imports, fixtures, Spring Security, persistence, and error handling tailored to your real BOM/DB/provider; they do not form a standalone compilable project. This lesson completes **STEP 4** content and has not yet undergone **STEP 6 Specialist Content QA**.
