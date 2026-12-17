# Validate State Transitions

**Validate state transition** means ensuring a business object moves from its **current state** to a **target state** only when the action belongs to the defined workflow, the acting user or service holds authorization, business preconditions are satisfied, and the change persists **atomically**. This is a core pillar of **Integrity design** because many security flaws arise from state changes that are syntactically valid yet out of order or unauthorized.

For example, an expense request in `DRAFT` must not jump straight to `PAID` merely because a client submits JSON `{"status":"PAID"}`. Likewise, a rejected request cannot be re-approved via a legacy endpoint if policy forbids it, and creators cannot self-approve when workflows mandate separation of duties.

In the **Secure Design Principles** module, validating state transitions applies **least privilege, fail-safe defaults (deny by default), defense in depth, attack surface reduction, trust boundary demarcation, and fail-secure error handling**. Proper designs enforce this at the service owning the state and back it with storage integrity controls, even when an API Gateway already performs ingress checks.

## Learning objectives

After this lesson, you can:

1. Model a workflow using **states**, **events/commands**, **transition relations**, **guards**, and **invariants**.
2. Distinguish request-structure validation from **transition authorization** and **actual state validity**.
3. Design APIs preventing clients from writing raw `status` fields, skipping approval steps, or self-escalating privileges.
4. Handle concurrency conflicts and *time-of-check to time-of-use* (TOCTOU) flaws via transactions, versions, and conditional updates.
5. Protect transitions triggered by jobs, webhooks, and internal services, including idempotency, event provenance, audit, and failure recovery.

## 1. Why input validation alone is not enough

Suppose an API receives:

```http
PATCH /expense-requests/REQ-204 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "status": "APPROVED"
}
```

A schema validator can confirm `status` belongs to `DRAFT | SUBMITTED | APPROVED | REJECTED | PAID | CANCELLED`. Yet a valid enum **does not prove** transitioning to `APPROVED` is permitted.

The server must also know:

- What state is the object currently in? Is it genuinely `SUBMITTED`?
- Who is executing? Do they hold `expense.approve` in the right tenant and amount tier?
- Is the approver the creator themselves? Does the workflow prohibit self-approval?
- Is the request locked, expired, missing receipts, or over limit?
- If two people approve/reject simultaneously, what prevents both from succeeding?
- If the DB update succeeds yet event emission fails, how does the system stay consistent?

**State transition validation** is a business and security check against **trusted execution-time context**, not merely checking whether `status` sits in an enum allowlist.

## 2. Modeling state flows

Consider an expense payment request workflow:

| State | Meaning | Typically permitted actions |
|---|---|---|
| `DRAFT` | Creator is drafting | Edit contents, submit for approval, cancel |
| `SUBMITTED` | Submitted, awaiting authorized approval | Approve, reject, or cancel per conditions |
| `APPROVED` | Approved, awaiting disbursement | Execute payment by authorized service/person |
| `REJECTED` | Rejected | Terminal; to resubmit, create a new request or follow an explicitly defined reopen flow |
| `PAID` | Payment executed and evidence recorded | Terminal; refunds follow a separate workflow |
| `CANCELLED` | Request canceled | Terminal |

Reference state diagram:

```mermaid
stateDiagram-v2
    [*] --> DRAFT: create request
    DRAFT --> SUBMITTED: submit
    DRAFT --> CANCELLED: cancel
    SUBMITTED --> APPROVED: approve
    SUBMITTED --> REJECTED: reject
    SUBMITTED --> CANCELLED: cancel if policy permits
    APPROVED --> PAID: confirm payment
    PAID --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

The diagram shows only **reachable paths**, not full authorization: an edge `SUBMITTED → APPROVED` still demands checking the approver, tenant, receipts, limits, and transaction integrity.

### 2.1. Defining transitions explicitly

A transition rule can be modeled as:

```text
Transition = (
  currentState,
  command,
  nextState,
  authorizedActor,
  guards,
  sideEffects
)
```

Example:

| From | Command | To | Who may execute? | Mandatory guards |
|---|---|---|---|---|
| `DRAFT` | `submit` | `SUBMITTED` | Authenticated creator | Complete fields, right tenant, valid receipts |
| `DRAFT` | `cancel` | `CANCELLED` | Creator or delegated role | No non-cancelable obligations bound yet |
| `SUBMITTED` | `approve` | `APPROVED` | Authorized approver | Not creator; sufficient approval tier; request still valid |
| `SUBMITTED` | `reject` | `REJECTED` | Authorized approver | Valid rejection reason if policy requires |
| `SUBMITTED` | `cancel` | `CANCELLED` | Authorized creator/admin | Not yet approved and no conflicting tasks |
| `APPROVED` | `confirmPayment` | `PAID` | Trusted payment service | Valid transaction confirmation, matching amount and reference |

Every unlisted pair must be **denied by default**. If an error-correction or recovery flow is needed, define **a new guarded and audited transition**, never silently bypassing rules to edit the DB directly.

### 2.2. How transitions, guards, and invariants differ

- **Transition rule:** defines which command moves which source state to which target state (e.g., `approve` only moves `SUBMITTED` to `APPROVED`).
- **Guard:** conditions that must hold at execution time (e.g., `principal.id !== request.creatorId` and `amount <= approverLimit`).
- **Invariant:** rules that must always hold in every valid state (e.g., `PAID` must have a `paymentReference` bound to the confirmed amount; the request's tenant cannot change via a state transition).
- **Side effect:** actions emitted by a transition, such as audit records, ledger entries, or `ExpenseApproved` events. Side effects must be designed not to violate invariants on failure.

A workflow can satisfy a guard at check time yet still break an invariant due to non-atomic writes, duplicate event processing, or another field mutated before save. Verify both layers.

## 3. Placing the trust boundary at the service owning the state

Data sources carry varying trust levels:

| Information | Trust directly? | Handling |
|---|---|---|
| `request.body.status` | **No** | Never let clients dictate arbitrary target states; derive server-side from business command |
| `X-User-Role: approver` | **No** | Derive roles/permissions from verified principal or trusted authority |
| `request.body.tenantId` | **No** | Derive tenant from principal and verify against real record |
| DB record at transaction start | Conditionally trustworthy if DB protected and tx isolated | Read authoritative state, version, owner, tenant, and lock flags |
| Verified PDP decision | Conditionally | Must bind to exact actor, action, resource, context, and policy version |
| Message/webhook "payment succeeded" | Insufficient alone | Verify origin, payload, correlation, state, and anti-replay |
| Cache/read replica | Potentially stale | Never rely on as final basis for sensitive transitions without freshness controls |

**The state-owning service is the final enforcement point.** The gateway can verify tokens and run preliminary checks, yet only the service owning business rules and true state can decide transition validity. Background jobs, internal APIs, and admin consoles must traverse equivalent enforcement.

### 3.1. Command-oriented API design

Instead of a generic API:

```http
PATCH /expense-requests/REQ-204
{"status":"PAID"}
```

Prefer action-explicit endpoints:

```http
POST /expense-requests/REQ-204/submit
POST /expense-requests/REQ-204/approve
POST /expense-requests/REQ-204/reject
POST /expense-requests/REQ-204/cancel
```

These routes clarify permissions, validation, audit, and side effects per action. This is a design pattern, not a mandate to use HTTP `POST` everywhere. What matters is **never mass-assigning `status` or control fields** like `approvedBy`, `approvedAt`, or `paymentReference` from arbitrary payloads.

For updates permitted while in `DRAFT`, enforce a server-side field allowlist. Never allow editing amounts or beneficiaries post-approval unless policy routes back through fresh approval.

## 4. Evaluation order for a state transition request

A standard sequence:

1. **Authenticate caller:** user or workload; build principal solely from verified tokens/sessions/service identities.
2. **Normalize command:** validate schema, input values, idempotency key, and resource ID; determine action server-side.
3. **Read authoritative record:** load state, owner, tenant, version, and required attributes; ensure read isolation fits the transaction.
4. **Object-level authorization:** verify actor, command, exact resource, and tenant; enforce separation of duties.
5. **Check transition and guards:** does current state accept this command, and are business preconditions satisfied?
6. **Atomic update:** mutate only if state/version/tenant/guards still hold; prevent concurrent requests from interleaving wrongly.
7. **Record trail and side effects:** persist transition history and outbox messages in the same transaction where appropriate; dispatch events post-commit retryably.
8. **Return meaningful outcome:** distinguish unauthorized, stale state, duplicate command, and infrastructure errors.

**Steps 4 and 5 may swap** depending on resource-state disclosure rules. An unauthorized caller should not learn whether a request is `SUBMITTED` or `APPROVED` from error messages. Maintain consistent denial responses avoiding out-of-scope information leaks.

### 4.1. Transition table and guard pseudocode

Compact TypeScript showing decisions built from **actual state**:

```typescript
type State =
  | "DRAFT"
  | "SUBMITTED"
  | "APPROVED"
  | "REJECTED"
  | "PAID"
  | "CANCELLED";

type Command = "submit" | "approve" | "reject" | "cancel" | "confirmPayment";

const allowed: Partial<Record<State, Partial<Record<Command, State>>>> = {
  DRAFT: { submit: "SUBMITTED", cancel: "CANCELLED" },
  SUBMITTED: {
    approve: "APPROVED",
    reject: "REJECTED",
    cancel: "CANCELLED"
  },
  APPROVED: { confirmPayment: "PAID" }
};

function nextState(current: State, command: Command): State {
  const next = allowed[current]?.[command];
  if (!next) throw new InvalidStateTransition(current, command);
  return next;
}
```

This is **one part** of the check; transition tables alone do not verify roles, tenants, limits, business rules, or concurrency. Never treat `nextState` returning a state as permission to write the DB.

## 5. Checking authorization and guard conditions

To approve `REQ-204`, the server may require:

```text
MUST:
  subject.authenticated == true
  subject.tenantId == request.tenantId
  AND subject.hasPermission("expense.approve")
  AND subject.id != request.creatorId
  AND request.state == "SUBMITTED"
  AND request.amount <= approverLimit(subject, request)
  AND request.hasValidEvidence
  AND request.notExpired
  AND request.notFrozen

NEXT_STATE = "APPROVED"
```

This is an illustrative policy expression. Real systems may add the **four-eyes principle**, requiring two independent approvers above thresholds, department budget caps, and org/tenant scoping. Where two approval tiers are needed, avoid one ambiguous `APPROVED` state: model `PENDING_SECOND_APPROVAL` or explicit approval metadata upholding the invariant.

Frequently overlooked constraints:

- **Owner and tenant:** prevent ID-guessing access; authorize per record, never trusting client `tenantId`.
- **Role differs from permission:** holding role `manager` does not grant approval rights for any amount or department.
- **Separation of duties:** creator, approver, and disburser may all need to be distinct people.
- **Credential lifecycle:** disabled accounts or revoked workloads cannot finish in-flight steps.
- **Underlying data untouched:** if amount, bank details, or receipts change post-submission, invalidate or restart approval per policy.
- **Temporal validity:** expired requests or prior-period payment confirmations must not apply arbitrarily.

**Fail-safe defaults:** missing guards, unreadable required attributes, or indeterminate PDP → never perform the transition.

## 6. Atomicity, concurrency, and TOCTOU

A common bug:

```text
Request A reads state SUBMITTED
Request B reads state SUBMITTED
A checks valid and writes APPROVED
B checks valid and writes REJECTED
=> Both report success; history and side effects conflict
```

Checking before writing is insufficient if data can change in between. That is a *time-of-check to time-of-use* (TOCTOU) flaw. Protect **read → evaluate → write** via transactions/locks or conditional updates.

### 6.1. Optimistic concurrency via state and version

One approach maintains a `version` column incremented on every edit and performs conditional updates:

```sql
UPDATE expense_requests
SET
  state = 'APPROVED',
  approved_by = :verified_approver_id,
  approved_at = CURRENT_TIMESTAMP,
  version = version + 1
WHERE id = :request_id
  AND tenant_id = :verified_tenant_id
  AND state = 'SUBMITTED'
  AND version = :expected_version
  AND creator_id <> :verified_approver_id;
```

The application **must inspect affected row counts**. Only when exactly one row updates does the transition succeed. Zero rows means state/version changed, tenant mismatched, or a guard failed; re-read trusted data and return an appropriate conflict error, **never auto-overwriting**. This example **does not replace role/limit authorization** and cannot alone guarantee invariants spanning other tables.

When requests depend on multi-table data (e.g., department budgets or ledgers), run dependent updates inside **one transaction with suitable isolation/locking**, or pair with constraints and synchronization. Checking only the request's `version` will not stop two distinct requests from overspending a shared budget.

### 6.2. Transaction re-evaluating guards

The TypeScript pseudocode below assumes the store supports transactions and row locking; it is **not a runnable library**:

```typescript
async function approveExpense(httpRequest) {
  const principal = await requireVerifiedPrincipal(httpRequest);
  const input = parseApproveCommand(httpRequest);

  return database.transaction(async (tx) => {
    const request = await tx.expenses.findForUpdate({
      id: input.expenseId,
      tenantId: principal.tenantId
    });

    // Prevent cross-tenant users from inferring existence via ID.
    if (!request) return http404();

    await requireAuthorized(principal, "expense.approve", request);
    if (principal.id === request.creatorId) return http403();

    // Always verify state from authoritative source.
    if (request.state !== "SUBMITTED") {
      return http409({ code: "INVALID_STATE_TRANSITION" });
    }

    const guard = await evaluateApprovalGuards(tx, principal, request);
    if (!guard.allowed) return http403();

    const updated = await tx.expenses.approveIfUnchanged({
      id: request.id,
      tenantId: principal.tenantId,
      expectedState: "SUBMITTED",
      expectedVersion: request.version,
      approverId: principal.id
    });

    if (updated.count !== 1) {
      return http409({ code: "CONCURRENT_CHANGE" });
    }

    await tx.audit.insert({
      resourceId: request.id,
      actorId: principal.id,
      fromState: "SUBMITTED",
      toState: "APPROVED",
      action: "expense.approve"
    });

    // Outbox commits alongside state; event dispatched post-commit.
    await tx.outbox.insert({
      eventId: newRandomId(),
      type: "ExpenseApproved",
      aggregateId: request.id,
      aggregateVersion: request.version + 1
    });

    return http200({ id: request.id, state: "APPROVED" });
  });
}
```

In real implementations, audit/outbox writes and state updates must roll back together on transaction failure. Avoid calling external APIs or emitting messages directly **before commit**; if the transaction rolls back, external consumers observe a state that never existed. The **transactional outbox** pattern reliably persists events alongside DB writes for retryable dispatch, while consumers tolerate duplicates.

### 6.3. Optimistic vs pessimistic locking

| Strategy | Suitable when | Notes |
|---|---|---|
| **Optimistic version/CAS** | Many reads, low update contention | Reject on version mismatch; must inspect updated row count |
| **Pessimistic lock inside tx** | Short coordinated updates, shared-data guards | Avoid long transactions, deadlocks, and overly broad lock scope |
| **DB constraints** | Invariants expressible via unique, CHECK, FK | Use as supplemental defense; never replaces business authz |
| **Service state machine + atomic DB update** | Most business workflows | Keep logic and schema aligned during rolling multi-version deploys |

Never select a strategy purely for throughput. Base decisions on invariants to uphold, contention levels, and failure recoverability.

## 7. Idempotency, retries, and anti-replay

Clients retry due to dropped networks; workers redeliver due to *at-least-once* queues; webhooks resend. If mutating commands aren't idempotent, retries can trigger multiple payments, double credits, or duplicate alerts.

For commands like `confirmPayment`, enforce:

1. Identify a unique **event/command ID** and its scope (e.g., provider, tenant, and payment ID).
2. Persist processed markers **in the same transaction** as the state change where possible.
3. On retries with matching key and parameters, return consistent results; on matching key with altered payload, reject per policy.
4. Guard webhooks against replay via signatures, protocol timestamps/expirations, ID correlation, and authoritative transaction state checks.
5. Enforce unique constraints on external transaction IDs or ledger entries to block duplicate side effects.

Example:

```text
paymentId = pay-555
eventId   = evt-987
state     = APPROVED

Receive evt-987 (1st) -> verify -> check -> write PAID + ledger entry
Receive evt-987 (2nd) -> recognize processed -> skip second ledger write
Receive forged evt-988 -> origin verification fails -> reject
```

**Idempotency does not replace authorization**: a duplicate event counts as already-processed only after verifying origin and scope. Never trust a self-asserted event ID as proof of transition rights.

## 8. State transitions across multiple services

A transaction may span `order-service`, `inventory-service`, and `payment-service`, lacking a single shared ACID transaction across all steps. Model **intermediate states** and **recovery rules**.

Order flow example:

```mermaid
flowchart LR
    A[ORDER_CREATED] --> B[STOCK_RESERVING]
    B --> C[STOCK_RESERVED]
    B --> D[RESERVATION_FAILED]
    C --> E[PAYMENT_PENDING]
    E --> F[ORDER_CONFIRMED]
    E --> G[PAYMENT_FAILED]
    G --> H[COMPENSATING_STOCK]
    H --> I[ORDER_CANCELLED]
```

Design conditions:

- **Each service guards its own state**: `payment-service` never lets arbitrary callers mark `CAPTURED`; `inventory-service` checks permissions and stock units itself.
- **Never skip waiting states**: transition to payment only with stock-reservation proof; confirm orders only after valid payment confirmation.
- **Correlated and versioned events**: handle late, out-of-order, duplicate, or missing messages; never apply old events to newer versions in invariant-breaking ways.
- **Compensation is a business workflow**: releasing stock or refunding needs explicit transitions, permissions, idempotency, and audit; never assume external services "roll back" like a DB.
- **Define timeouts and reconciliation**: when third-party outcomes are unclear, hold `UNKNOWN/PENDING_RECONCILIATION` rather than guessing success or retrying into double charges.

When one service calls another, verify **workload identity**, scope tokens by audience/permissions, and never trust self-asserted headers like `X-Status: PAID`. State-transition enforcement still belongs to the service owning the target resource.

## 9. Verifying asynchronous events and webhooks

A webhook claiming "payment succeeded" arrives across an **external boundary**. Even over valid TLS, the server must verify sender, payload, references, and state:

| Check | Rationale |
|---|---|
| Provider-specified webhook signature/HMAC or auth | Prevents origin spoofing; protect and rotate secrets accordingly |
| Server-created merchant/tenant IDs and references | Prevents applying transactions to wrong tenant/order |
| Amount, currency, and payment target | Prevents marking success on mismatched payments |
| Expiration, event ID, anti-replay | Prevents recording stale or replayed events |
| Current state and version | Prevents applying confirmations after order cancel/edit |
| Querying transaction directly at provider if policy requires | Mitigates incomplete or inconsistent webhook notifications |

Never execute side effects before checking all conditions. Valid webhooks can arrive **out of order**: rather than regressing `PAID` back to `PENDING`, apply valid transition edges, versions, and reconciliation rules.

## 10. Storage-layer integrity and change history

Application logic is primary yet not alone. Reinforce invariants at the DB:

- **CHECK constraints** for allowed state sets or expressible local invariants.
- **NOT NULL / FK** for ownership links, transaction IDs, and mandatory fields.
- **UNIQUE** on `external_payment_id` or event IDs against duplicate side effects.
- **Transactions and version checks** across coupled tables.
- **Least-privilege DB roles**: services and operators cannot mutate states beyond need; avoid multiple systems writing tables uncontrolled.
- **Protected append-only audit or history tables**: capture from/to states, verified actor, server timestamp, reason, and correlation/trace ID.

For sensitive workflows, history must answer: **what was the prior state, what command ran, by whom, when, under what policy, and what effects followed**. Audit logs must be protected from unauthorized edits/deletions while avoiding unnecessary raw PII or tokens.

### 10.1. How to verify invariants

Suppose the system specifies:

```text
Invariant A: state == PAID  => paymentReference != null
Invariant B: state == APPROVED => approvedBy != creatorId
Invariant C: tenantId never changes after request creation
Invariant D: one externalPaymentId links to at most one ledger entry
Invariant E: no transition from a terminal state back to an active state
```

Verify invariants via unit tests, DB integration tests, schema/constraint checks, and reconciliation as needed. Conditions depending on external systems (e.g., actual provider state) require reconciliation workflows rather than local DB CHECK constraints.

## 11. Returning safe errors without leaking state

| Situation | Typical response | Notes |
|---|---|---|
| Unauthenticated or invalid token | `401 Unauthorized` | Never infer identity from body/headers |
| Authenticated yet unauthorized | `403 Forbidden` | Never expose out-of-scope internal state |
| Resource absent or unreadable | `404 Not Found` per policy | Helps prevent enumeration when required |
| Stale state/version | `409 Conflict` | Lets authorized callers re-fetch; never overwrites |
| Schema-invalid payload/command | `400 Bad Request` or `422 Unprocessable Content` per API | Separate format errors from transition errors |
| PDP/DB/provider dependency failure | `503 Service Unavailable` or suitable infra error | **Never** allow-through to preserve speed |
| Retry with same idempotency key & payload | Prior stored result or consistent status | Never execute side effects twice |

HTTP codes are suggestions and must match the API contract. More importantly, **never turn errors, indeterminate states, or race conditions into unauthorized allow paths**. Internal errors in responses must never leak tokens, SQL, file paths, or other tenants' private data.

## 12. Architecture and testing exercise

**Scenario:** A platform lets employees submit expense payment requests. Rules: employees create and submit requests; managers approve if not the creator and within limits; finance records `PAID` only after provider confirmation matches. Requests can retry, provider events can arrive late, and Tenants A/B share a database.

Design:

1. A state diagram and transition table listing source state, command, target state, actor, and guards.
2. Command-level endpoints; which fields the server sets vs which the client may send.
3. DB predicates or transactions so concurrent `approve`/`reject` never both succeed.
4. Webhook authentication, amount/currency/reference matching, idempotency, and late-event handling.
5. Audit and recovery when an event hits the outbox yet the consumer duplicates it, or when the payment provider times out.

**Hints:** don't stop at enum validation; place policy in the state-owning service, use conditional updates, persist history and outbox atomically, and hold intermediate states on uncertain external outcomes. On provider timeouts, never jump to `PAID` and never blindly recreate payments.

### 12.1. Minimum test suite

| Case | Input/context | Correct outcome |
|---|---|---|
| Valid | `DRAFT` + creator calls `submit`, receipts attached | `SUBMITTED`, version bumps by 1 |
| Step skip | `DRAFT` + request `approve` or `PAID` | Rejected |
| Self-approval | Creator calls `approve` on own request | Rejected |
| Over limit | Authorized manager yet amount exceeds cap | Rejected |
| Cross-tenant | Tenant A caller targets Tenant B ID | No read/write of B's state |
| Spoofed role | Client sends `X-Role: admin` or body `approvedBy` | Zero privilege escalation |
| Terminal state | `REJECTED`/`CANCELLED` + `approve` | Rejected |
| Post-approval edit | Client changes amount then pays | Rejected or routed back to approval |
| Approve/reject race | Two concurrent requests on same version | At most one transition succeeds |
| Lost update | Update using stale `expectedVersion` | Conflict rejected |
| Idempotency | Same command/key/payload sent twice | Zero duplicate side effects |
| Duplicate event | Provider delivers same event ID repeatedly | No duplicate ledger/disbursement |
| Unauthentic event | Webhook missing/invalid signature | Rejected, state unchanged |
| Mismatched event | Valid reference format yet wrong amount/tenant | Rejected |
| Late event | `PENDING` arrives after `PAID` | No illegal backward transition |
| DB failure | Transaction rolls back after local outbox insert | Zero half-baked state/events |
| PDP failure | Cannot verify permissions/guards | Zero updates |
| Retry after timeout | Client unsure of commit outcome | Uses idempotency/status query; never applies command twice |
| Anomalous side effect | Payment succeeded at provider, event missed | Reconciliation updates via allowed transition; never guesses |

### 12.2. Pre-deployment review checklist

- [ ] All states, commands, valid transitions, and terminal states clearly defined.
- [ ] Every transition specifies actor, permissions, tenant, guards, and invariants.
- [ ] Server derives target state from command; no mass assignment of control fields.
- [ ] Identity comes from verified principals; state/version come from authoritative DB.
- [ ] Decision conditions bind atomically to updates or re-evaluate inside transactions.
- [ ] Concurrency conflicts and zero-affected-row outcomes handled; stale versions never overwrite.
- [ ] Critical invariants reinforced by constraints/unique keys/transactions where feasible.
- [ ] Idempotency and anti-replay enforced for APIs, workers, events, and webhooks.
- [ ] Audit logs from/to state, actor, decision, and correlation while avoiding secrets.
- [ ] Intermediate states and reconciliation/compensation exist for distributed flows.
- [ ] Guards never bypassed when dependencies are down or inputs indeterminate.
- [ ] Tests cover invalid sequences, privilege escalation, cross-tenant, duplicates, out-of-order, and concurrency.

## Key takeaways

**Validate state transition** means checking **current state + command + actor permissions + guards + invariants + atomic persistence**. Valid input formatting does not prove a valid action; a clean state diagram is insufficient if a service still accepts arbitrary status overwrites, trusts forged events, or lets racing requests duplicate side effects. Placing controls at the state-owning boundary, denying undefined transitions, and preserving trustworthy change history are foundational to protecting business integrity prior to deployment.
