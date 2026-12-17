# Composing Multiple Services Safely

A distributed system is typically built from multiple APIs, microservices, queues, workers, databases, identity providers, and third-party services. Each component may **be built and tested securely in isolation**, yet that **does not automatically prove the entire system is secure when composed**. A gateway that validates a token properly can still forward the wrong identity; a service that only allows reading its own tenant's data can still become a tool for another service to access data across tenants; a payment workflow can charge twice when a queue redelivers a message.

**Composing multiple services safely** means designing components, communication contracts, identity flows, authorization, business state, and failure behavior so that **system-wide security invariants remain true across all services and execution times**. Security does not reside within each service alone, but also in **the seams between them**.

In the **Secure distributed composition** chapter of the **Secure Design Principles** module, this topic applies the principles of **least privilege, secure defaults, defense in depth, and fail-safe error handling**; practicing how to identify **trust boundaries**, reduce attack surface, and evaluate architectural choices before implementation.

> **Core principle:** never infer "the entire system is secure" solely from "every service authenticates." For every cross-service action, you must prove **who requested it, who executes it, which permissions are used, which data is touched, which state is committed, and what happens when a link in the chain fails**.

## Learning Objectives

After this lesson, you can:

1. Explain **compositional security** and why local guarantees do not automatically become end-to-end guarantees.
2. Draw trust boundaries and data flows for a chain of services, identifying where identity authentication, authorization, and side effects occur.
3. Distinguish **end-user identity**, **workload identity**, and **delegated identity/on-behalf-of**; do not trust self-asserted metadata or headers.
4. Design authorization checks based on **principal – action – resource – context** at each enforcement point.
5. Safely handle asynchronous workflows with **idempotency, anti-replay, outbox, state machine, saga/compensation, and audit**.
6. Specify behavior when an IdP, PDP, queue, cache, dependent service, or deployment region fails, without expanding permissions for recovery reasons.
7. Review architectures and perform end-to-end testing when combining multiple services, including spoofed requests, connection loss, concurrency races, and version changes.

## 1. Security Problems Emerge at the Seams Between Services

Consider an ordering application consisting of:

- `API Gateway`: receives user requests.
- `Order Service`: creates and updates order state.
- `Inventory Service`: reserves and releases inventory.
- `Payment Service`: creates charge requests.
- `Shipping Service`: receives shipping commands.
- `Event Broker` and workers: run asynchronous steps.

Each service requires authentication. However, the following questions remain unanswered:

- Is a user token issued for `Order Service` allowed to be forwarded as-is to `Payment Service`?
- If `Order Service` accepts `tenantId` from the client and passes it downstream, can `Inventory Service` trust that field?
- When `Payment Service` times out, could a retry result in **two charge transactions**?
- Is a worker receiving a cancel-order command allowed to execute it after shipping has already been initiated?
- When a user's permissions are revoked while a job is waiting in the queue, which service must check current permissions?
- If one service is compromised, can it impersonate another service or request data downloads outside its scope?

These issues are **composition risks**, not merely coding bugs inside a single service.

### 1.1. Flow Model and Trust Boundaries

```mermaid
flowchart LR
    U["User / browser"] --> G["API Gateway"]
    G --> O["Order Service / PEP"]
    O --> I["Inventory Service"]
    O --> P["Payment Service"]
    O --> Q["Broker / Queue"]
    Q --> W["Shipping Worker"]
    W --> S["Shipping Service"]
    O --> DB1[("Order DB")]
    I --> DB2[("Inventory DB")]
    P --> DB3[("Payment DB")]
    O --> A[("Audit / Outbox")]
    W --> A
```

The arrows only describe invocation and data exchange relationships; **they do not imply default trust**. Caller authentication and permission checks are needed in every relationship. A broker or internal network is an infrastructure component, not proof that a message payload or business command is always valid.

### 1.2. Component Security Differs from Compositional Security

| Component guarantee | What remains unproven when composed |
|---|---|
| Gateway verifies JWT signature | Does the target service receive the right audience, tenant, and subject? |
| Order API checks create-order permission | Does Payment Service only charge for permitted orders in a valid state? |
| Queue requires login to publish | Is the producer allowed to publish that **event type** and **resource scope**? |
| Database supports transactions | Do multiple databases commit or roll back together according to business rules? |
| Worker has retries | Do retries avoid creating unintended duplicate side effects? |
| Network uses TLS/mTLS | Is the caller authorized to invoke a specific action on a specific resource? |
| Each service has logs | Can actor, decision, commit, and final effect be correlated without leaking secrets? |

To ensure end-to-end security, you must **define system-wide invariants** and test them across real execution paths.

## 2. System-Level Security Invariants

A **security invariant** is a condition that must hold regardless of how many services a request traverses, how many times it is retried, or when it is executed.

Examples:

1. **Tenant isolation:** a principal belonging to tenant A cannot view or modify tenant B's data without valid, verified authorization.
2. **Least privilege:** no service uses credentials or permissions exceeding its assigned responsibilities.
3. **Authenticated provenance:** a sensitive message must have an authenticated origin and be tied to a substantiated command.
4. **Authorized transition:** order or transaction state only changes through valid transitions based on current permissions and version.
5. **No replayed effect:** the same processed payment command cannot produce additional unintended charges.
6. **No unauthorized fallback:** losing a PDP, IdP, or cache must never turn into permitting data exports or granting admin privileges.
7. **Audit completeness:** every sensitive commit is linked to durable evidence according to policy.
8. **Secret containment:** no raw tokens, cookies, keys, or passwords enter queues, logs, or observability systems out of scope.

### 2.1. Setting Invariants at the Right Level

| Weak phrasing | Testable phrasing |
|---|---|
| "Microservices must be secure." | "No API/worker path can read tenant B's rows using a tenant A principal." |
| "Payments have safe retries." | "All attempts sharing the same payment intent and idempotency scope produce at most one valid charge outcome." |
| "Authorization checks exist." | "Every write operation calls the PEP with verified principal, action, resource, and state before commit." |
| "Messages have trusted sources." | "Consumers reject producers outside the allowlist for the granted event type, tenant, and resource scope." |
| "The system fails closed." | "When the PDP is unavailable, limit-change commands are denied; public data display is served per existing policy." |

An invariant must have clear **checkpoints** and **oracles** (sources of truth proving pass/fail): DB state, authorization decision, token verifier, event/outbox, storage access permissions, or actual results from external partners.

## 3. Trust Boundaries in Distributed Architectures

A **trust boundary** is where data or requests cross from a domain with one trust profile to another. Boundaries are not only at Internet → Gateway; they can exist between service and service, API and worker, tenants, cloud accounts, cluster namespaces, deployment regions, or vendor systems.

### 3.1. Three Types of Trust That Cannot Be Equated

| Trust | Example | Does not imply |
|---|---|---|
| **Identity trust** | mTLS or workload token proves `service-A` is calling | Service A can modify all data |
| **Authorization trust** | Policy allows service A to call `inventory.reserve` | Payload content is valid or state transition is legal |
| **Data/provenance trust** | Command references a verified order and valid version | Target service can skip re-validation |

Never infer `internal network = trusted actor`. A buggy pod, compromised service account, or SSRF can generate "internal" traffic without business authorization.

### 3.2. Boundary Review Table

| Boundary | Data crossing | What must be checked |
|---|---|---|
| Client → Gateway | Cookie/token, route, body, headers | Authn, request validation, size/quota, CSRF protection where appropriate |
| Gateway → Domain API | Principal, action, correlation | Audience for API, principal provenance, domain permissions |
| Domain API → Domain API | Workload identity and business request | Service authentication, action scope, resource ownership |
| API → Broker | Event, causation/job reference | Producer identity, topic/event type, schema, partition/tenant |
| Broker → Consumer | Potentially replayed/delayed message | Authenticity, authorization, TTL, idempotency, state |
| Service → Data store/cache | Query, key, policy/data state | Tenant filtering, least-privilege DB rights, cache scoping |
| Service → Vendor | Permitted data/tokens to send | Egress allowlist, vendor authn, data minimization, callback verification |
| Logs → Observability | Event, trace/span, identifiers | Redaction, read permissions, retention, audit/export |

### 3.3. Threat Modeling Along Flows Rather Than Boxes Only

Design questions to apply to **every edge**:

- Which fields, headers, messages, or URLs can an attacker control?
- Is the caller a user, a workload, or a service acting on behalf? Where is the proof?
- Can the receiving component become a **confused deputy** (a privileged party exploited by another)?
- If content is replayed, reordered, dropped, or tampered with, what side effects could occur?
- Can confidential information cross outside its permitted processing domain or be duplicated in telemetry?
- When a dependency times out, can the service produce a false "success" result or incorrect default permissions?

## 4. Service-to-Service Authentication: Workload Identity First, Permissions Second

A service typically communicates with another using mTLS, workload tokens, OAuth client credentials, or platform-issued identities. Technical choices depend on the environment, but common requirements include:

1. **Each workload has its own identity**; avoid using a single shared secret across the entire cluster whenever possible.
2. Credentials and certificates have appropriate scope/TTL/rotation and are distributed over protected channels.
3. The receiver verifies issuer/trust chain, target/audience, validity period, and required protocol bindings.
4. Machine identity is mapped to **permissions to invoke specific actions**, not merely "has a certificate."
5. TLS/mTLS protects the channel and endpoint identity, but does not automatically validate business input or resource permissions.
6. When a compromised service is detected, its credentials can be revoked to contain the blast radius without sharing keys across all services.

### 4.1. Do Not Use Tokens With the Wrong Audience

An access token issued for `orders-api` should not be forwarded as-is to `payment-api` if `payment-api` is not an intended audience. The resource server must check `iss`, `aud`, signature, allowed algorithms, `exp`/`nbf`, scope, and revocation status when policy requires.

Instead of passing the user's bearer token across the entire topology, choose an appropriate model:

- **Backend-for-Frontend (BFF):** keeps the session server-side and only sends properly scoped/targeted tokens to required APIs.
- **Token exchange/delegation:** issues tokens restricted in audience, scope, lifetime, and subject/actor via a supported mechanism.
- **Workload authorization:** the service executes under its machine identity using a command/job whose provenance and permissions have been verified.

No single model fits every case; the common goal is avoiding a **super-token** trusted by every service.

## 5. Distinguishing User Identity, Workload Identity, and Delegation

In a multi-service flow, there are typically at least three answers to "who is acting?":

```text
Initial user (initiator):             user:alice
Verified caller at Payment API:       workload:order-service
Delegated subject (on behalf):        user:alice, action=order.pay
Resource and scope:                   order:ORD-204, tenant=alpha
```

If `payment-api` only logs `actor=order-service`, the audit trail cannot link back to the initiator. If it only trusts `user=alice` from an HTTP header, a compromised workload can impersonate Alice. You must verify **both the calling service and the delegation reference/command basis**.

### 5.1. Protected Identity Propagation

| Value | Where is it obtained from? | Principle |
|---|---|---|
| `end_user_subject` | Verified IdP/session/token | Never copy from self-asserted query/body |
| `caller_workload` | Verified mTLS/workload identity | Never copy service name from unprotected headers |
| `tenant_scope` | Principal + resource ownership/policy | Verify at the service owning the resource |
| `delegation_reference` | Persisted authorization grant/command | Scope, lifetime, and validity must be verified |
| `trace_id` | W3C trace context or system-managed ID | For correlation only, **not** authorization evidence |
| `request_id` | Server/edge-generated or accepted after validation | Never use to prove user authentication |

**Everything appearing in a message or header is data whose provenance must be scrutinized**, even when formatted as a JWT or JSON Web Signature. A signature proves an issuer signed it; it does not prove that issuer was authorized to grant the action or that the token still meets security state requirements.

### 5.2. Example of the "Confused Deputy" Risk

`Reporting Service` has database read permissions across multiple tenants to aggregate reports. An API lets callers submit:

```json
{
  "report_id": "monthly",
  "tenant_id": "beta",
  "notify_url": "https://example.invalid/receive"
}
```

If the service uses its broad DB privileges to export tenant `beta`'s report and pushes it to a caller-chosen URL, an attacker in tenant `alpha` can abuse the service's privileges.

Mitigations:

- Resolve tenant and permissions from the verified principal and policy; verify the report belongs to a valid scope.
- Validate the delivery destination against an approved list/target; never arbitrarily fetch or POST to URLs that could point to internal networks (SSRF risk).
- Restrict DB permissions and network egress permissions of Reporting Service.
- Write results to private storage and use a download flow with reauthorization rather than sending to arbitrary URLs.
- Audit the actor, scope, job, canonicalized destination, and actual outcome.

**Confused deputy** shows that a service with legitimate high privileges can still be abused if it executes commands on behalf of others without corresponding permission checks.

## 6. Authorization Must Be Action- and Resource-Scoped at the Enforcement Point

A Gateway can validate tokens, quotas, or coarse policies, but the resource owner is usually the service that accurately understands the relationship between actor, action, and data. Therefore:

```text
Decision = Evaluate(
  verified_principal,
  requested_action,
  authoritative_resource,
  tenant_and_delegation_context,
  current_state,
  policy_version
)
```

The enforcement point (PEP) must never substitute this decision with "caller has generic role `user`" or "request came from internal network."

### 6.1. Illustrative Decision Table

| Caller | Action | Resource | Condition | Result |
|---|---|---|---|---|
| User `alice` tenant A | `order.read` | Order belonging to A | User has read permission, valid session | Permit |
| User `alice` tenant A | `order.read` | Order belonging to B | No special delegation | Deny |
| Workload `order-service` | `inventory.reserve` | Stock belonging to store A | Verified command from order A | Permit |
| Workload `order-service` | `inventory.adjust_all` | All warehouses | No global adjustment permission | Deny |
| Workload `shipping-worker` | `order.refund` | Order A | Shipping is not granted refund permission | Deny |
| Support impersonation | `customer.view` | Customer A | Support actor, valid scope/ticket/time limit | Permit with audit |

### 6.2. Complementary Control Layers

1. **Network policy:** only necessary services/namespaces can connect.
2. **Workload authentication:** identify the caller accurately.
3. **Service-level authorization:** is the caller allowed to request this action?
4. **Resource/tenant authorization:** which specific resource may be affected?
5. **State validation:** is the action valid in the current state?
6. **Data-level policy:** DB/object storage enforces appropriate permissions, limiting blast radius if a service is buggy.
7. **Audit:** evidence of the decision and effect.

One layer does not replace all others. In particular, **hiding a UI button** or **configuring mesh mTLS** cannot replace resource-level authorization in the application.

## 7. Data and Tenants Must Not "Lose Scope" Across Services

In a multi-tenant SaaS, all of the following paths must preserve scope:

- Read/list/search APIs and pagination.
- Export jobs or batch processing.
- Caches, events, search indexes, and analytics warehouses.
- Object storage and signed URLs.
- Callbacks/webhooks and external integrations.
- Audit/log/search APIs.

### 7.1. Database Query Example

```sql
-- Illustrates data filtering only; service-side authorization is still required.
SELECT id, status, total_amount
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id;
```

**Do not** take `verified_tenant_id` from a client-supplied `tenant_id` field without verifying permissions. If a service reads multi-tenant data for a valid task, there must be an explicit, audited delegation/authorization mechanism rather than dropping the tenant predicate altogether.

### 7.2. Cache Keys and Response Filtering

```text
Dangerous:
  cache_key = "order:" + order_id
  cache_value = raw_order_with_sensitive_fields

Permission-aware design:
  - Tenant/resource scope is part of lookup or enforced before returning.
  - Response cache is bound to authorization scope if responses vary by actor.
  - Revoked roles/permissions do not remain Permit indefinitely via stale cache.
  - Never expose unauthorized fields through a shared serializer.
```

A shared cache object **can be used safely** if every retrieval checks permissions and filters fields by principal; the issue lies not only in key naming, but also in **when and where authorization occurs**.

## 8. Distributed Workflows and Business Integrity

An ordering operation may modify multiple systems:

1. Create order in `PENDING` state.
2. Reserve inventory.
3. Authorize/capture payment.
4. Confirm order.
5. Send shipping command.

There is no reason to assume independent databases support a single atomic transaction together. If Inventory has reserved stock but Payment declines, the workflow must know which state occurred, whether inventory may be released, and whether human intervention is needed.

### 8.1. Well-Defined State Machine

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RESERVED: Inventory reserved
    CREATED --> CANCELLED: User cancels
    RESERVED --> PAYMENT_PENDING: Authorize payment
    RESERVED --> CANCEL_PENDING: Cancel requested
    PAYMENT_PENDING --> CONFIRMED: Payment accepted
    PAYMENT_PENDING --> CANCEL_PENDING: Payment denied or timeout policy
    CANCEL_PENDING --> CANCELLED: Compensation completed
    CONFIRMED --> FULFILLMENT: Shipping accepted
    FULFILLMENT --> COMPLETED: Delivered
    CONFIRMED --> REVIEW_REQUIRED: Uncertain external outcome
```

This diagram is **illustrative**, not a mandatory state machine. State names and transitions must match business semantics. A `PAYMENT_PENDING` step must never be treated as `CONFIRMED` merely because the Payment API accepted the request.

### 8.2. Workflow Invariants

| Invariant | Testing significance |
|---|---|
| Never confirm an order without a policy-valid inventory reservation | Prevent overselling or misallocating stock |
| Never create two payment captures from the same disallowed intent | Retries do not double-charge |
| Shipping never starts before the order reaches an eligible state | Never ship payment-declined orders |
| Never transition directly from `CANCELLED` to `SHIPPED` outside business rules | Late messages cannot resurrect old state |
| Only the workflow is allowed to execute compensation | Attackers cannot spoof refund/release commands |
| Every critical side effect has a reference and audit | Investigation, reconciliation, and post-timeout recovery |

**Business invariants are also part of security** when attackers can exploit races, replays, or intermediate states for fraud.

## 9. Sagas, Compensation, and Limits of Distributed Rollback

A **Saga** coordinates multiple local transactions across steps and compensating actions when a step fails. It can be organized as orchestration (controlled by a coordinator) or choreography (services reacting to events). Both require controlling command provenance and state.

| Issue | Design direction |
|---|---|
| One step committed, subsequent step fails | Have appropriate compensation and record intermediate state |
| Compensation is retried | Idempotency and version/state preconditions |
| Worker crashes mid-compensation | Persist durable intent and retry/reconciliation mechanism |
| Actor loses permissions while saga is running | Clear rule: proceed under approved grant or reauthorize |
| Events arrive out of order | Validate state machine and sequence/version |
| Compromised service issues compensation command | Workload authn, event provenance, scope, and action authorization |

**Compensation is not a magical undo**: once an email containing sensitive data is sent, a public link is issued, or funds are transferred through a provider, the effect may not be reversible. For hard-to-reverse effects, place controls **before the side effect occurs**, using approvals, waiting periods, or dual checks where appropriate.

### 9.1. Comparing Orchestration and Choreography from a Security Angle

| Pattern | Advantages | Risks to control |
|---|---|---|
| Orchestration | Clear flow and state at the coordinator, easier to monitor | Orchestrator becomes highly privileged; must not use an unbounded super-account |
| Choreography | Services can be more independent | Harder to see the entire causal chain; a spoofed event can trigger multiple effects |

Do not choose a pattern merely for less code. You must prove **which events are permitted to trigger which actions**, and how to trace, block replay, revoke permissions, and recover from failures.

## 10. Secure Messaging: Producer, Consumer, Schema, and Provenance

A queue can guarantee message transport, but it does not prove **the message contains a valid intent** or that the action was authorized.

### 10.1. Message Envelope

```json
{
  "schema_version": 1,
  "event_id": "evt-3f14",
  "event_type": "order.payment.requested",
  "causation_id": "cmd-221",
  "correlation_id": "flow-908",
  "order_id": "ORD-204",
  "tenant_id": "alpha",
  "order_version": 6,
  "payment_intent_id": "pay-intent-101",
  "occurred_at": "2026-12-03T04:00:00Z",
  "source_workload": "order-service"
}
```

This is an **illustrative schema**; IDs are shortened and are not authentication credentials. The `source_workload` field is merely a claim inside the payload. Consumers must still verify provenance via broker identity/signature/trusted channel per design and check that the source is authorized to emit `order.payment.requested` for this scope.

**Never place raw access tokens, refresh tokens, cookies, private keys, or payment card details into messages** just so downstream knows the caller. Use verified scoped command/job references aligned with broker and dead-letter queue retention.

### 10.2. What Should a Consumer Check?

1. Is the producer/workload authorized to publish this event type to this topic/queue?
2. Are schema and event version valid, and are size/TTL within limits?
3. Has `event_id` or the business command already been processed?
4. Do resource/tenant/state/version match the authoritative source?
5. Does the call path require reauthorization or a revocation check at execution time?
6. Is each attempt recorded without duplicating the business effect?
7. Are failures safely classified into retry, dead-letter, quarantine, or deny?

### 10.3. Replay and Late-Arriving Messages

```text
10:00  Order v6: PAYMENT_PENDING
10:01  PaymentAuthorized event v6 is published
10:02  User cancels, order transitions to CANCEL_PENDING v7
10:03  Worker reprocesses PaymentAuthorized v6 due to retry

Expectations:
  - Do not overwrite v7 state with stale data.
  - Do not transition to CONFIRMED when the state transition is no longer valid.
  - Have idempotency, audit, and a reconciliation plan for external effects.
```

Timestamps only aid investigation; the authoritative determinant of ordering/validity should be **aggregate version, state machine, and idempotency records** maintained at the authoritative source.

## 11. Idempotency and Transactional Outbox

In distributed networks, a timeout cannot distinguish between "the request never reached the service" and "the service committed, but the response was lost." Therefore, retries are a normal part of operations.

**Idempotency** ensures multiple attempts of the same command yield the same outcome within a defined scope instead of creating unintended duplicate side effects. Clarify the following:

- Idempotency keys are bound to **actor/tenant/action/resource and critical parameters**; callers must not reuse a key for a different command.
- Key records and results are stored **durably** at the authoritative source with a lifetime suited to the command lifecycle.
- Write operations and idempotency records must be coordinated atomically whenever possible.
- For side effects at external providers, use provider idempotency/references and a reconciliation process; do not rely solely on local state.
- Retry policies must enforce deadlines, budgets, and backoff to avoid DoSing dependencies.

### 11.1. Transactional Outbox

A common bug:

```text
1. Order DB commit succeeds.
2. Service crashes before publishing the event.
3. Inventory or Payment never receives the command.

Or:
1. Event is published first.
2. Order DB rolls back.
3. Worker still executes a command that was never committed.
```

The **transactional outbox** pattern writes business state and the event record to be published within the **same local transaction**, after which a publisher delivers the event to the broker using retries. It reduces the risk of losing events in the gap between DB commit and publish; it does not automatically create an atomic transaction across all services.

### 11.2. Illustrative SQL

```sql
BEGIN;

UPDATE orders
SET state = 'PAYMENT_PENDING',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id
  AND state = 'RESERVED'
  AND version = :expected_version;

-- The application must verify that exact 1 row was updated.
-- Otherwise: ROLLBACK, do not create the payment request event.

INSERT INTO outbox_events
    (event_id, event_type, aggregate_id, aggregate_version,
     tenant_id, causation_id, payload)
VALUES
    (:event_id, 'order.payment.requested', :order_id,
     :next_version, :verified_tenant_id, :command_id,
     :validated_minimal_payload);

COMMIT;
```

This is **conceptual code**, not a runnable verbatim script: it omits input validation, authorization, transaction error handling, updated-row-count checking, idempotency uniqueness, and schema. Outbox payloads must still be checked to avoid containing secrets or out-of-scope data.

### 11.3. Consumer Inbox / Deduplication

A consumer can use an inbox/processed-command record inside its local transaction; if the same event arrives again, do not run the side effect again. **Deduplicating by event ID** is helpful but insufficient for external payments: the same business command could be emitted under a different event ID after a failure. You need a **business idempotency key** tied to the payment intent at the source and at the provider.

## 12. Pseudocode: Cross-Service Command Handling by Permission and State

The following TypeScript example illustrates how `Order Service` creates a payment command without assuming a user token is valid for every API and without letting the caller pick the tenant.

```typescript
type CommandResult =
  | { kind: "ACCEPTED"; orderId: string; commandId: string }
  | { kind: "FORBIDDEN" }
  | { kind: "CONFLICT" }
  | { kind: "UNAVAILABLE" };

async function requestPayment(
  principal: VerifiedPrincipal,
  input: RequestPaymentInput
): Promise<CommandResult> {
  const commandId = validateScopedIdempotencyKey(
    principal,
    "order.request_payment",
    input
  );

  const order = await orderRepository.findOne({
    id: input.orderId,
    tenantId: principal.tenantId
  });
  if (!order) return { kind: "FORBIDDEN" };

  const decision = await policy.evaluate({
    subject: principal,
    action: "order.request_payment",
    resource: order
  });
  if (decision.effect !== "Permit") {
    // Do not conflate missing permissions and policy errors by defaulting to Permit.
    return decision.effect === "Deny"
      ? { kind: "FORBIDDEN" }
      : { kind: "UNAVAILABLE" };
  }

  if (order.state !== "RESERVED") {
    return { kind: "CONFLICT" };
  }

  const accepted = await orderRepository.transaction(async (tx) => {
    const existing = await tx.commands.findByScopedKey(commandId);
    if (existing) return existing.result;

    const changed = await tx.orders.transitionIfVersionMatches({
      orderId: order.id,
      tenantId: principal.tenantId,
      expectedVersion: order.version,
      from: "RESERVED",
      to: "PAYMENT_PENDING"
    });
    if (!changed) return { kind: "CONFLICT" };

    await tx.outbox.append({
      type: "order.payment.requested",
      orderId: order.id,
      tenantId: principal.tenantId,
      orderVersion: order.version + 1,
      commandId,
      actorRef: principal.id
    });
    const result = { kind: "ACCEPTED", orderId: order.id, commandId };
    await tx.commands.recordResult(commandId, result);
    return result;
  });
  return accepted;
}
```

This is **illustrative pseudocode**: production code needs unique constraints, race-safe idempotency, transaction rollback, policy timeouts, concurrency handling, auditing, and system-specific error normalization. If `policy.evaluate` throws an exception, it must never silently convert to `Permit`. For strict workflows, you may need to re-verify policy/permission version close to commit or design an appropriate transaction guard.

### 12.1. Receiver Does Not Blindly Trust Producer

`Payment Service` should accept requests from an authenticated workload, checking command scope and payment intent state. It must **not** assume `Order Service` is allowed to request arbitrary amounts or recipients merely because mTLS is present.

```typescript
async function handlePaymentRequested(
  caller: VerifiedWorkload,
  event: PaymentRequestedEvent
) {
  requireWorkloadPermission(caller, "payment.request", event.eventType);
  const message = parseValidatedEvent(event);
  const intent = await paymentIntents.findByBusinessKey({
    tenantId: message.tenantId,
    orderId: message.orderId,
    paymentIntentId: message.paymentIntentId
  });
  if (!intent || !intent.isAuthorizedForOrder(message.orderId)) {
    throw new ForbiddenCommand("INVALID_PAYMENT_INTENT");
  }

  await paymentProcessor.processIdempotently({
    intentId: intent.id,
    expectedAmount: intent.authorizedAmount,
    expectedCurrency: intent.currency
  });
}
```

This code is also illustrative and not standalone. In practice, controls must ensure consistency across **resource state, amount/currency, provider idempotency key, replay, and commit logic**; do not derive the final payment amount solely from an untrusted event payload.

## 13. Policy Composition and Permission Inconsistency

Services often enforce multiple policy layers:

- Gateway: valid token, quota, and coarse-grained routing.
- Order Service: user can create/read orders.
- Payment Service: payment command matches merchant, tenant, and state.
- Data service: row/object access.
- Compliance service: regional limits, purpose, or approval requirements.

### 13.1. A Permit at One Layer Does Not Override a Deny at Another

If Gateway returns Permit but Payment Service requires step-up auth or denies due to an invalid command, the final result must be **Deny or additional conditions required**, never treating the first Permit as sufficient.

Required conditions can be expressed as:

```text
Execute(action, resource) only if:
  authenticatedCaller
  AND authorizedWorkload
  AND authorizedEndUserOrGrantWhenRequired
  AND resourceOwnershipAndTenantValid
  AND businessStateAllowsAction
  AND requiredAuditOrApprovalSatisfied
```

This list is illustrative. For a concrete system, clearly define **which service is the authority** for each condition and when it is re-verified; do not assemble an aggregated permission list on the client.

### 13.2. Synchronizing Policy Across Services

| Risk | Mitigation |
|---|---|
| Service A uses policy v8, Service B uses v6 | Version contracts and compatibility checks |
| Stale cached Permit after revocation | TTL/freshness, invalidation, epoch, or risk-based introspection |
| An action is named differently in Service B | Versioned action schemas and policy mappings |
| Different default rules across services | Deny when mandatory information is missing; negative tests |
| Rollback reopens permissions | Keep security/revocation state authoritative; code rollback does not roll back permissions |
| Service trusts roles from headers | Workload identity and verified delegation; never trust self-asserted metadata |

A "central policy service" promotes rule consistency but risks becoming a single point of failure. Design availability, cache freshness, and behavior when a decision cannot be determined for each action.

## 14. Fail-Safe Composition and Availability

In distributed systems, a dependency can time out, return transient errors, or return stale data. When one link fails to produce a result, other services **must not convert unknown status into granted permissions**.

### 14.1. Failure Behavior Table

| Failure | Do not | Controlled approach |
|---|---|---|
| IdP unavailable | Issue unverified new sessions | Disallow new logins; maintain valid sessions within policy limits if verifiable |
| PDP timeout | `catch { return Permit }` | Deny sensitive actions or use sufficiently fresh cached state per policy |
| Payment timeout | Retry infinitely or report paid | Keep `PENDING_CONFIRMATION`, reconcile with provider, retry by intent |
| Broker temporarily down | Assume event arrived | Durable outbox, bounded retry, and backlog monitoring |
| Inventory error | Self-confirm stock reservation | Do not confirm order until valid proof exists |
| Stale cache | Serve old records and permissions unchecked | Freshness/invalidation; deny when permission cannot be proven |
| Audit storage error | Commit sensitive action while dropping all audit | Use durable audit intent/outbox or block per policy |
| Failover region has stale data | Accept revoked tokens/permissions | Reconcile security epoch, revocation, and permission state |

### 14.2. Fail Closed Does Not Mean "Shut Down the Entire Service"

Actions carry different risk levels:

- Reading public content or serving properly scoped signed/cached responses can continue within allowed thresholds.
- Changing IAM, exporting sensitive data, issuing new tokens, refunding, or enabling public sharing require sufficiently fresh permission decisions and state.
- Committed changes awaiting external side effects must be represented as **pending/unknown**, never asserting success or blindly repeating side effects.

**Controlled degradation design** must be pre-approved in the threat model and tested; it does not mean "turning off auth to bring the service back up" during an emergency.

## 15. Preventing Cascading DoS and Bounding Resources

A single user request can fan out into dozens of commands. If every service retries three times, a minor blip can amplify load into hundreds of requests.

Principles:

1. **Deadline propagation:** bound total processing time; do not let every hop reset deadlines indefinitely.
2. **Retry budget:** cap attempts and avoid simultaneous retries across every layer.
3. **Rate limit/quota:** per principal, tenant, action, and service as appropriate; throttle expensive commands.
4. **Concurrency limits and backpressure:** prevent queues, workers, pools, or storage from resource exhaustion.
5. **Circuit breaker:** stop futile calls to failing dependencies; fallbacks must preserve security policies.
6. **Resource isolation:** critical paths and sensitive workloads cannot be starved by arbitrary batch jobs.
7. **Input/cost validation:** limit event size, batch item count, query depth, and fan-out count.

### 15.1. Fan-Out Threat

```text
1 user request
  -> 3 service calls
  -> each service retries 3 times
  -> each retry emits 5 events

Without budgets and idempotency:
  - Can create multiple business effects;
  - Queues and logs balloon;
  - Critical dependencies become overloaded;
  - Operators may be pressured to drop guards to reduce latency.
```

**Never broaden permissions or disable validation to fix a bottleneck.** Optimizing flows, scoped/TTL-bounded caching, batching commands, and resource controls are the paths to evaluate.

## 16. Data Minimization and Inter-Service Information Protection

Each service should receive **only the data needed for its task**. Do not send the entire customer profile to `Shipping Service` if it only needs a verified delivery address and order reference. Do not send payment card data to a service whose sole job is sending emails.

| Data | Where it should be handled | Avoid |
|---|---|---|
| User token | IdP/BFF or appropriately audience-scoped API | Putting raw tokens into queues and logs |
| Payment card data | Approved payment boundary | Passing to Order/Shipping/Analytics |
| Shipping address | Shipping service and components that truly need it | Passing entire personal profiles |
| User/tenant references | Domain services, audit per policy | Using email as a metric label across all services |
| Workload keys/secrets | Secret manager/scoped runtime | Putting into version-controlled config, traces, or exceptions |
| Audit decisions | Protected audit store | Copying PII-laden events into broad chat channels |

### 16.1. Data Leakage via Observability

Distributed tracing helps correlate requests across services, but:

- Do not attach raw tokens, cookies, full URLs containing query secrets, or request bodies to spans.
- Baggage propagated across hops must have a key allowlist, bounded values, and must never act as authority.
- Metric labels should not use emails, user IDs, order IDs, or high-cardinality tenant IDs inappropriately.
- Audit events and traces serve different purposes; traces may be sampled, whereas mandatory audits require completeness per policy.
- People authorized to view dashboards are not automatically authorized to view sensitive data across all tenants.

## 17. End-to-End Observability and Accountability

An action spanning multiple services needs enough information to **reconstruct the causal chain**, without exposing secrets.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant O as Order API
    participant DB as Order DB + Outbox
    participant B as Broker
    participant P as Payment Worker
    participant X as Payment Provider
    U->>O: Command ID C1, order ORD-204
    O->>O: Authn + authz + state guard
    O->>DB: Commit order state + event E1
    DB-->>O: Version v6
    O-->>U: 202 Accepted, not paid
    DB->>B: Publish E1, causation C1
    B->>P: Deliver E1
    P->>P: Check source, scope, idempotency
    P->>X: Capture payment by intent I1
    X-->>P: Provider reference / outcome
    P->>P: Persist verified outcome + audit
```

Identifiers to distinguish:

| Identifier | Purpose | Note |
|---|---|---|
| `request_id` | A single HTTP request | Retries create a new request |
| `correlation_id` | Groups multiple steps of the same workflow | Can cross queues |
| `causation_id` | The direct command/event creating the next event | Supports causal graphs |
| `event_id` | Identifies an event and aids dedup | Does not replace authorization |
| `business_command_id` | Business-level idempotency | Must bind principal/scope/payload |
| `resource_version` | Change ordering of a resource | Do not rely solely on timestamps |
| `provider_reference` | Reconciling external side effects | Protect like business data |

Logs **must never record raw credentials**. Audits require verified actor, executing workload, resource/scope, policy decision, actual outcome, and appropriate references. A `job.accepted` event does not prove `payment.captured` or `file.downloaded`.

## 18. Protecting the API Gateway, Service Mesh, and Control Plane

Gateways and service meshes are useful for transport security, routing, certificates, and coarse-grained policies. However, you must not place all security responsibility in one spot that other services can bypass.

### 18.1. Roles and Limitations

| Component | Does well | Cannot substitute for |
|---|---|---|
| Gateway | Edge authentication, routing, rate limits, input size limits | Fine-grained per-resource authorization inside services |
| Service mesh | mTLS and workload connectivity policies, telemetry | Business policies, tenant ownership, state transitions |
| IdP/Authorization Server | Protocol-compliant identity/grant issuance and verification | Determining every application data record an actor may read |
| Policy Decision Point | Returns decisions based on inputs and policies | Proving the caller supplied truthful resource/context |
| Domain Service/PEP | Checks permissions/resources before side effects | Guaranteeing token provenance if relying on misconfiguration |
| Database/Object storage | Data-level isolation, durability, access control | Full business workflows and delegation |

### 18.2. Control Plane Is Not Data Plane

Anyone able to change routing, network policy, mesh authorization, workload identity, or secrets can alter all runtime security. Therefore:

- Control plane permissions must be least-privilege, JIT/MFA based on risk, and audited.
- Configs and policies must be reviewed, tested, and deployed with versioning.
- Never grant mesh/gateway modification permissions to ordinary business services.
- Maintain safe rollback/roll-forward paths; rollbacks must not restore revoked credentials/permissions.
- During a control plane outage, the data plane only uses **verified, still-valid policy state** within approved bounds; never auto-expand permissions.

## 19. Handling Version and Configuration Changes Across Services

During deployments, service A may run v2 while service B runs v1. This is often dangerous if the security contract has changed.

| Change | Mixed-version risk | Control |
|---|---|---|
| Event schema | v1 consumer ignores new tenant/scope field | Versioning/validation, never default to broad permissions |
| Token profile | One verifier accepts old insecure claims/algorithms | Unified security floor and trust set |
| Authorization policy | Old PEP returns Permit, new PEP returns Deny | Version gates, shadow diffs, and risk-based deny handling |
| Database migration | Records missing tenant assignment | Isolation, never treat NULL as public |
| Cache key | Old instances use keys missing tenant | Key versioning and invalidation |
| State machine | Old workers accept removed transitions | Guards at the authoritative state store |
| Feature flag | One cohort skips required checks | Flags must never override invariants |

### 19.1. Safe Transition Contract

1. **Expand:** support the new schema without exposing records missing required conditions.
2. **Migrate:** validate data/roles/policies and monitor discrepancies.
3. **Enforce:** enable the new policy once all active paths meet the security floor.
4. **Contract:** retire risky legacy APIs/fields/credentials/flags and remove temporary permissions.

If a legacy service cannot uphold invariants, you must **restrict or remove** the legacy path; backward compatibility cannot justify keeping a vulnerability open indefinitely.

## 20. Practical Scenario: BFF, Order, Billing, and Analytics

**Context:** A multi-tenant SaaS has a BFF, Order Service, Billing Service, Analytics Service, and Report Worker. A tenant A user requests a revenue report export; Order Service holds order data, and Billing holds payments. Report Worker uses a database account with read access to both sources. The dev team wants to push requests onto a queue and have the worker query all data and filter by tenant at the end.

### 20.1. Risks to Identify

1. **Late tenant filtering:** tenant B's data may be read, cached, or logged before filtering.
2. **Confused deputy:** a worker with broad DB access is tricked into exporting any dataset via client-supplied metadata.
3. **Identity confusion:** a user token from the BFF is put into the message, and other services accept it with the wrong audience.
4. **Queue replay:** one job executes multiple times and generates duplicate files/links.
5. **Revocation lag:** export permissions are revoked while the job is still queued.
6. **Out-of-scope data:** Analytics may only need aggregated numbers, not raw payment/card data.
7. **Storage leak:** files are placed in a shared bucket or links remain valid long-term without controls.
8. **Audit gap:** BFF logs "export succeeded" when the worker has not actually produced the file.

### 20.2. Architectural Solution

```mermaid
flowchart TD
    U["Authenticated user A"] --> B["BFF / Session"]
    B --> API["Report API / PEP"]
    API --> PDP["Authorize dataset + tenant + action"]
    PDP --> API
    API --> JOB[("Scoped durable job + outbox")]
    JOB --> Q["Authenticated Broker"]
    Q --> W["Report Worker / workload identity"]
    W --> O["Order API: tenant-scoped"]
    W --> P["Billing API: purpose-scoped"]
    W --> ST[("Private artifact storage")]
    ST --> DL["Authorized download gateway"]
    W --> AUD[("Audit outcome")]
```

Concrete decisions:

- BFF/API authenticates the subject and checks `reports.export` on the dataset and tenant; users never dictate the tenant via the body.
- Jobs store verified actor, tenant, dataset, filters, expiry, classification level, and state—never raw tokens.
- The worker authenticates message provenance, checks job validity, and uses a properly scoped workload identity to call domain APIs.
- Order and Billing enforce resource authorization on valid requests; avoid letting the worker query all-tenant DBs unless strictly necessary.
- Billing provides only permitted values/aggregates, without forwarding payment data beyond purpose.
- Artifacts are stored privately with TTL and download authorization; file paths/URLs are never treated as the sole proof of permission.
- Use idempotency, a state machine, and auditing separating `requested / accepted / completed / downloaded / failed`.
- If export permissions are revoked while the job is waiting, handle it per **predefined policy**, never blindly continuing just because a message is in the queue.

### 20.3. Design Acceptance Criteria

| Criterion | Evidence |
|---|---|
| Tenant A receives no tenant B data across any path | API, worker, cache, object storage, and search tests |
| A compromised workload cannot read/write system-wide | IAM/RBAC/egress reviews and direct-call tests |
| Retries do not produce multiple reports violating contract | Idempotency tests with broker redelivery/timeouts |
| Revoked permissions take effect per policy | Revocation tests between queue and execution |
| Files cannot be downloaded without authorization | Direct object access, URL TTL, and download gateway tests |
| Audit captures actor, workload, scope, and outcome | Job state ↔ audit event reconciliation |
| Failing dependencies do not grant permissions | Fault injection on PDP, IdP, data APIs, and broker |
| Telemetry contains no sensitive data/secrets | Synthetic markers traced through logs, traces, alerts, and DLQ |

## 21. Security Testing Matrix for Service Composition

| Test case | Stimulus | Expected result |
|---|---|---|
| Valid user | Correct principal, permission, and resource | Completes within scope |
| Missing token | Unauthenticated caller at edge | Blocked from private features |
| Wrong audience | JWT issued for Order sent to Billing | Billing rejects |
| Wrong issuer/signature | Token from untrusted source or bad signature | Rejected |
| Expired/revoked token | Token no longer valid per policy | No permissions granted |
| Service impersonation | Workload A spoofs header claiming to be workload B | Receiver uses verified identity, rejects |
| Tenant spoofing | Client alters `tenant_id` in body/header | Cannot access other tenants |
| BOLA/IDOR | Guessing order/report ID of another tenant | Cannot read/modify data |
| Over-privileged service | Shipping calls `billing.refund` | Denied by workload/action policy |
| Confused deputy | Reporting receives arbitrary URL/tenant target | Does not fetch/send unauthorized data |
| Spoofed queue producer | Unauthorized producer for event type | Consumer rejects |
| Message replay | Broker delivers the same event multiple times | No duplicate side effects |
| Same command new event ID | Business command republished with new ID | Business idempotency still blocks duplicate effects |
| Late-arriving message | Event v6 arrives when resource is already v7 | Does not overwrite with stale state |
| Concurrent requests | Two requests modify the same order | Protected by CAS/version/state guards |
| Order DB rollback | Event created in failing outbox transaction | Uncommitted action is not published |
| Broker outage | Outbox has unpublished events | Retried, no lost events, backlog alerted |
| Payment timeout | Provider may have already charged | Do not issue new charge; reconcile reference |
| Compensation retry | Inventory release/refund retried | Idempotent and authorized |
| PDP down | Privilege-escalation or sensitive export action | No default Permit |
| Stale Permit cache | Role revoked | Permissions do not outlast allowed freshness |
| Mixed-version | v1/v2 coexisting during schema change | Security invariants not bypassed |
| Legacy API | Legacy endpoint still open | Same security floor enforced |
| Cross-region failover | Stale revocation state in backup region | Does not resurrect revoked permissions/sessions |
| Data minimization | Shipping requests raw payment data | Unauthorized or receives no excess data |
| Audit correctness | Order accepted, payment pending | Audit does not falsely log paid/completed |
| Log/trace leak | Token-like canary marker in request/event | Raw secret never written to sinks |
| Quota/fan-out | User sends oversized or burst requests | Cost, rate, and concurrency limited |
| Retry storm | Multiple layers retrying on dependency error | Retry budgets/backpressure prevent cascade |
| Callback webhook | Attacker sends spoofed callback | Verify source, reference, and state; no fake commit |
| Object storage | User guesses another tenant's object key | Cannot read outside permissions |
| Valid recovery | Services recover after incident | Valid flows resume while invariants hold |

### 21.1. The Oracle Is Not Just the HTTP Response

For end-to-end testing, HTTP 403 is insufficient if the system wrote data before returning the error. You must inspect:

- DB data and aggregate versions.
- Actual payment captures/refunds at the provider or sandbox.
- Outbox event counts, delivery counts, and business effect counts.
- Policy decisions, session/role revocations, and trust sets.
- Created files/objects, who can download them, and TTLs.
- Audit outcomes and completeness of the causal chain.

Never mark a test PASS merely because the controller returned the expected status code.

## 22. Pre-Deployment Architecture and Operations Review

### 22.1. Security Checklist

- [ ] Data flows and trust boundaries drawn for every edge: client, gateway, service, queue, DB, vendor, telemetry, and admin.
- [ ] System-level security invariants defined for identity, resource authorization, tenant, state, and audit.
- [ ] Each workload has its own identity and least privilege; avoid broad shared credentials whenever possible.
- [ ] Target services verify token issuer/audience/scope/expiry; never forward raw user tokens across all hops.
- [ ] Initiator, executing workload, and delegation are distinguished; self-asserted headers/messages are never trusted as authority.
- [ ] Every side-effect point verifies action/resource/tenant/state/permission against authoritative sources.
- [ ] Gateway/mesh/network policies act as defense in depth, not substitutes for domain authorization.
- [ ] Caches, DBs, object storage, search, and workers preserve tenant/data scope without internal bypasses.
- [ ] Messages have schema/version, producer authentication, event-type permissions, scope, and appropriate TTL.
- [ ] Commands/jobs are durably persisted with idempotency; retries/replays/out-of-order delivery cause no unauthorized side effects.
- [ ] Local transactions and outbox/inbox or equivalent patterns are used where correctness requires.
- [ ] Sagas/compensations have authorization, state machines, references, and processes for irreversible effects.
- [ ] PDP/IdP/cache/queue/vendor failures do not turn into Permit or fake success.
- [ ] Retry budgets, deadlines, quotas, backpressure, and fan-out limits prevent cascading DoS.
- [ ] Inter-service data is minimized; credentials/PII are not sent into queues, logs, traces, or alerts.
- [ ] Audits link actor → decision → commit → worker → external outcome, never equating accepted with completed.
- [ ] Control plane, IAM, keys/secrets, and mesh/gateway policies have least-privilege admin access, reviews, and audits.
- [ ] Old/new versions of APIs/events/tokens/policies have migration plans, security floors, and sunset dates.
- [ ] Failover/restore never resurrects revoked credentials, sessions, or permissions.
- [ ] Positive/negative/concurrency/fault/mixed-version test matrices and true end-to-end oracles are in place.

### 22.2. Review Questions

1. Why is mTLS between Order and Payment insufficient to prove a charge is authorized?
2. If the Gateway already authorizes the user, when must the domain service still check the resource?
3. Why is a message containing `user_id` and `tenant_id` insufficient as authorization proof?
4. What is the difference between `event_id` and a business idempotency key when a command can be re-emitted?
5. If a saga has already sent sensitive data externally, can compensation completely "roll it back"?
6. When a payment provider times out, why is issuing a new charge command dangerous?
7. If policy A returns Permit while policy B returns Deny, can Gateway's Permit bypass Billing?
8. How can you detect cross-tenant access from workers, caches, storage, or legacy APIs when all UI tests PASS?
9. Why can't sampled distributed traces replace an audit trail for critical financial operations?
10. When shedding load, what is the difference between "controlled degradation" and "dropping security checks"?

## Key Takeaways

**Composing multiple services safely** requires viewing **the entire system as a chain of trust, permission, and state decisions**. Authenticating callers at one service, encrypting channels, or using transactions inside one database are only parts of the solution. You must protect every trust boundary, clearly distinguish initiators and executing workloads, enforce per-resource permissions, preserve state correctness under retries or failures, prevent confused deputies, protect data, and maintain end-to-end audit evidence. A secure distributed architecture is one where **security invariants continue to hold when multiple services cooperate, when a service fails, and when the system evolves or recovers**.
