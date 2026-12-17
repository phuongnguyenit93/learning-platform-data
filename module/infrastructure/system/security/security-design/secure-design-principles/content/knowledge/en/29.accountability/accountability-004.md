# Correlation ID and Causality — Tracing Links and Causal Relationships in Secure Systems

A customer clicks **Refund** once. The API receives the request in Region A, writes an operation to the database, emits an event via an outbox, a worker in Region B consumes the message, calls the payment provider, and records the result. Operators then receive two conflicting alerts: the API returned a timeout, yet the provider reports the refund succeeded. Meanwhile the queue redelivers the old event and another worker attempts to execute the operation again. Logs contain hundreds of lines labeled `requestId`, `traceId`, and `correlationId`, yet nobody knows for sure which lines belong **to the same refund intent**, and what **actually caused** the executed refund command.

The problem is not just a lack of log searchability. A secure system must be able to answer:

- **Who** requested the action, on which **resource** and **tenant**, with what permissions?
- Which **business intent** was accepted, and was it durably persisted?
- Which **requests, events, jobs, retries, and provider calls** belong to the same process?
- **Which event caused the next event**, backed by what evidence?
- Did a redelivered message produce an additional side effect, or was it only another attempt?
- When two tasks run concurrently, is there a **true causal order** or merely close timestamps?
- How far can audit records be trusted and verified when logs may be lost, altered, or carry client-forged IDs?

Within the **Accountability** chapter, **correlation IDs** connect observations belonging to the same flow/intent; **causality** models and substantiates *which action led to which event*. The two concepts complement each other yet are **not identical**. A shared ID helps locate records; it does not by itself prove order, authorization, or business outcomes.

This lesson belongs to module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, focusing on applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identifying trust boundaries, and reducing attack surfaces. Telemetry and auditing must be treated as architectural security components, not `console.log` lines bolted on after an incident.

> **Core invariant:** every sensitive mutation must carry an **authoritative operation identity**, events must bear **explicit provenance and causal links**, attempts must be distinguished from business effects, and evidence must suffice to reconstruct what happened — **never relying solely on correlation IDs, timestamps, or untrusted logs**.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish **request ID, correlation ID, trace ID, span ID, event ID, causation ID, job ID, operation ID, and idempotency key**.
2. Design consistent context propagation across **HTTP/gRPC, service-to-service, databases, outboxes, brokers, workers, webhooks, and providers**.
3. Correctly apply **trace/span parent, span link, causal parent, fan-out, fan-in, and asynchronous workflows**.
4. Understand **W3C Trace Context**, the roles of `traceparent` and `tracestate`, and how they differ from `baggage` without treating headers as permissions.
5. Distinguish **correlation**, **observed ordering**, **happens-before**, and proof of business impact.
6. Construct minimal event envelopes carrying `eventId`, `causationId`, `correlationId`/`operationId`, and appropriate scope metadata.
7. Maintain traceability across **retries, duplicate deliveries, partial failures, post-commit timeouts, failovers, and recovery**.
8. Design structured logs, traces, audits, and data lineage with **privacy, retention, integrity, and access control**.
9. Prevent context spoofing, cross-tenant correlation leakage, log injection, ID collisions, high-cardinality abuse, and confused deputies.
10. Produce threat models, negative/fault-injection tests, ADRs, runbooks, and pre-deployment evaluation checklists.

## 2. Running Problem: A Refund Request

Suppose a multi-merchant SaaS:

- User U is authorized to request a refund for order `O1` in `tenant_A`.
- Refunds require approval, amount/currency, business rules, and a provider reference.
- The API creates refund operation `R1` and writes outbox event `E1`.
- Worker W1 consumes `E1` and issues provider call `P1`.
- The provider commits the refund, but the response is lost.
- The broker redelivers `E1`; worker W2 receives it and inspects the operation before retrying/reconciling.
- Webhook `E2` confirms the final outcome and triggers an order update.
- An incident responder wants to determine whether there were **one or two actual refunds**.

### An Easy-to-Follow Identifier Set

```text
refund operation:      R1
first API request:     req_101
retry API request:     req_102
distributed trace:     trace_T
API span:              span_A
outbox event:          E1
worker delivery #1:    attempt_1
worker delivery #2:    attempt_2
provider operation:    provider_ref_881
provider webhook:      E2
follow-up event:       E3
tenant:                tenant_A
```

Someone holding only `trace_T` may not see the entire process. Provider webhooks can start **a new trace**. A message sitting in a queue for hours or replayed days later may also open a new trace. We need a durable **operation/business correlation**, plus authoritative causal edges connecting those observations.

## 3. How Does Correlation Differ From Causality?

**Correlation** means two observations share a linking attribute: ID, request, operation, resource, time window, or event family.

**Causality** means one action/event **caused or serves as an evidenced prerequisite for** another action/event under the workflow model.

Example:

```text
Event A: User clicks "Refund" button.
Event B: API creates refund operation R1.
Event C: Outbox publishes RefundRequested E1.
Event D: Worker calls provider P1.
Event E: Provider confirms refund.
Event F: Order transitions to REFUNDED.
```

This chain can have causal links:

```mermaid
flowchart LR
    A["A: User action"] --> B["B: Accepted operation R1"]
    B --> C["C: Event E1"]
    C --> D["D: Provider call P1"]
    D --> E["E: Provider result"]
    E --> F["F: Order state transition"]
```

Yet if an analytics request `X` and refund `B` share a tenant ID, that **does not prove X caused B**. If two logs appear at 10:00:01 and 10:00:02, increasing timestamps also **do not prove a causal relation**.

### Practical Relationships to Clarify

| Relationship | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Same `correlationId` | Likely related to the same request/operation group | Definitely that one event caused another |
| Same `traceId` | Same propagated/accepted trace context | Authorized or that effect committed |
| `parentSpanId` | Span is a child in the instrumented trace tree | Parent business action always produced a successful effect |
| `causationId=E1` | New event claims to originate from E1 | Source is trustworthy or signed/durably persisted |
| Same `eventId` | Message may be a single event delivered multiple times | Consumer executed side effect only once |
| Same `operationId` | Attempts likely share the same business intent | Current caller is allowed to view or execute |
| Timestamp A before B | Clock reported A earlier than B | A caused B |
| DB transaction commit | Local changes persisted atomically within transaction scope | HTTP provider also committed or email was sent |

**Lesson:** use **correlation to investigate**, but rely on **causal evidence, authoritative state, and trusted sources** to conclude.

## 4. Vocabulary of Identifiers to Distinguish

| Identifier | Typical Scope | Use It For | Do Not Use It For |
| --- | --- | --- | --- |
| `requestId` | One HTTP/RPC request | Finding request and response logs | Collapsing all retries into a single request |
| `correlationId` | A workflow/exchange per contract | Linking services/traces/logs | Replacing authentication/authorization |
| `traceId` | One distributed trace | Grouping spans in a trace | End-to-end business operation proof |
| `spanId` | One specific span | Identifying a unit of work in a trace | Global operation identity |
| `parentSpanId` | Parent of a span | Building a trace tree | Expressing all fan-in/multi-parent relationships |
| `eventId` | One logical event | Delivery deduplication; event references | Message delivery attempt ID |
| `causationId` | Event → event/command link | Knowing which prior event spawned this one | Sole causal proof without source checks |
| `operationId` | One business intent | State, idempotency, reconciliation | Self-sufficient access capability |
| `idempotencyKey` | One repeated intent within scope | Preventing duplicate effects on retries | Permission token or per-attempt random ID |
| `jobId` | Durable job | Claim, execute, retry, status | Blindly trusting any queue message bearing `jobId` |
| `attemptId` | One delivery/processing attempt | Counting retries, locating failure windows | Logical event/operation identity |
| `providerRef` | Third-party operation | Reconciling with payment/email/shipping | Authorizing internal resource reads |
| `actorRef` | Verified principal | Auditing who acted | Replacing tenant/resource policies |
| `tenantRef` | Business data boundary | Scoping correlation and authorization | Self-asserted header value |

No industry rule mandates **every system carry every column above**. What matters is that **each identifier carries unambiguous meaning**, and relationships are explicitly bound across trust boundaries.

## 5. What Goes Wrong When a System Has Only One Correlation ID?

Suppose every event and request shares `correlationId=R1`:

```text
R1 → API request
R1 → debit/refund provider request
R1 → analytics event
R1 → fraud evaluation
R1 → notification
R1 → retry provider
R1 → webhook
```

We know these activities **relate to R1**, yet we do not know:

- Did the notification follow provider success or merely API command acceptance?
- Did fraud evaluation finish before or after capture?
- Is the webhook a new message or a duplicate?
- Did the provider retry actually create a separate transaction?
- Where did an approval from operation R2 bleed into R1?
- Was an event emitted out of order or by a different principal?

A causal graph requires **distinct nodes per event/operation** and **verified edges**, not just a shared label.

## 6. Three Correlation Levels to Design Explicitly

### Level 1 — Single Request (request-level)

Each inbound request receives its own `requestId`. When a client retries after a timeout, the new request gets a new request ID.

```text
req_101 ── timeout
req_102 ── accepted/replayed result
```

### Level 2 — Execution Flow (trace-level)

A distributed trace has a `traceId` containing API, DB, and downstream spans per propagation. Retries may share or create new traces depending on instrumentation and context; **never assume**.

### Level 3 — Business Intent (operation-level)

A payment/refund/export business operation has a stable `operationId` surviving client retries, worker restarts, regional failovers, and reconciliation.

```mermaid
flowchart TD
    OP["Business operation R1"] --> REQ1["Request req_101 / trace T1"]
    OP --> REQ2["Retry req_102 / trace T2"]
    OP --> EV["Outbox event E1"]
    EV --> W1["Consumer attempt W1 / trace T3"]
    EV --> W2["Redelivery W2 / trace T4"]
    OP --> WEB["Provider webhook / trace T5"]
```

**Request ID, trace ID, and operation ID solve three distinct problems.** Secure systems link them without using them interchangeably.

## 7. W3C Trace Context: `traceparent` and `tracestate`

Over HTTP and certain context mechanisms, the **W3C Trace Context** standard defines how trace context propagates between components.

A `traceparent` header in version `00` format:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Components:

```text
version          trace-id (16 bytes / 32 hex chars)
  00                  |
   |                  v
   00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
                                            ^                ^
                                            |                |
                                  parent-id (8 bytes)   trace-flags
```

In this example:

- `trace-id` is **32 hex digits**; all zeros is invalid.
- `parent-id` is **16 hex digits**; all zeros is invalid.
- `trace-flags` is **2 hex digits**, containing sampling bits per specification.
- `version` enables format evolution; implementations must obey version parsing rules and limits.
- `tracestate` carries structured vendor/provider trace metadata; **it is not a place for PII, bearer tokens, roles, or secrets**.

`traceparent` links parent/child spans across hops. It **does not authenticate the caller, sign contents, grant permissions on resources**, or automatically bind to durable business operations.

### Two Common Mistakes

```ts
// INTENTIONALLY WRONG: trusting trace header as authorization.
const traceId = req.headers["traceparent"];
if (traceId) return db.readPrivateOrder(req.params.id);
```

```ts
// ALSO WRONG: embedding customer email/token into trace metadata.
setTraceState({
  userEmail: req.user.email,
  bearerToken: req.headers.authorization
});
```

Trace headers are **data crossing trust boundaries**; they can come from external clients or be altered. Enforce validation, boundary policies, sampling limits, and metadata minimization.

## 8. `baggage` Differs From `traceparent`

In tracing ecosystems, **baggage** carries key-value metadata for context propagation. It is commonly forwarded to many downstream hops unless filtered by policy.

### Risks

- A key can leak unintentionally to external partners.
- Unbounded size configurations inflate bandwidth and CPU.
- Clients can spoof metadata such as `tenantId`, `role`, or `isAdmin`.
- Personal info or secrets in baggage can appear in logs, traces, or third-party calls.
- Values may become stale or wrong yet continue propagating across hops.

### Example Policy

| Key | Should Propagate? | Why |
| --- | --- | --- |
| Validated `traceparent` | Allowed, per tracing contract | Links spans |
| Opaque `correlationId` | Allowed, per policy | Links workflows |
| Referenced `operationId` | Only when needed and appropriately scoped | Traces intent |
| Client-supplied `tenantId` header | Never treat as authority | Self-asserted by client |
| `role=admin` | Never treat as permission | Authz must rely on tokens/policies |
| `email` | Avoid | PII need not traverse entire topology |
| `Authorization` | Never | Secret |
| `apiKey` | Never | Secret |
| `fullCustomerProfile` | Never | Exceeds purpose |

**Do not let tracing propagation become an unauthorized channel for identities or sensitive data.**

## 9. Causal Graphs and Trace Trees Are Not Identical

A traditional trace resembles a **span tree**: one parent and multiple children. Business workflows, however, often have **multiple causes**, fan-out, fan-in, and merging independent events.

For example, shipping an order requires:

1. Payment confirmed.
2. Inventory reserved.
3. Fraud review approved.

### Fan-In With Multiple Prerequisites

```mermaid
flowchart LR
    PAY["PaymentConfirmed E10"] --> SHIP["ShipOrder command C20"]
    INV["InventoryReserved E11"] --> SHIP
    RISK["RiskApproved E12"] --> SHIP
    SHIP --> OUT["ShipmentCreated E21"]
```

A single `parentSpanId` **cannot express** all three prerequisites of `ShipOrder`. Instead:

- Use **span links** when instrumenting work triggered by multiple trace/span contexts.
- Use **event causal relations** or dependency records for mandatory business preconditions.
- Never fabricate a single parent and conclude it was the sole cause.

### Two Complementary Models

**Trace graph:** reflects execution across processes/RPCs, latency, span statuses, and instrumented links.

**Business causal graph:** reflects which events/operations enabled subsequent business states, tied to transactions, event IDs, versions, approvals, and authority.

Never substitute a trace graph for an event ledger when proving business effects.

## 10. "Happens-Before" and the Limits of Timestamps

In distributed systems, machines have differing clocks, variable network delays, and asynchronous processing. An earlier timestamp never guarantees an event caused a later one.

The **happens-before** relation (denoted \(\to\)) defines a partial causal order:

1. Two events within the same process have program-determined order.
2. Sending a message causally precedes receiving that message.
3. Transitivity holds: if \(A\to B\) and \(B\to C\), then \(A\to C\).
4. If neither \(A\to B\) nor \(B\to A\) holds, they may be **concurrent** with no necessary causal order.

### Example

```text
Region A:  10:00:02.120 — Event E1 committed.
Region B:  10:00:01.900 — Worker received E1.

Due to clock skew:
  wall-clock timestamp in B is earlier than in A.

Yet because the worker genuinely received E1:
  commit/publish E1 is a prerequisite for receive E1
  per verified message delivery mechanics.
```

Timestamps remain useful for investigations, latency measurement, and time-window correlation, yet **must never serve alone as causal proof or to resolve grant/revoke conflicts**.

## 11. Lamport Clocks, Vector Clocks, and Sequence Numbers: Knowing When to Use What

Some systems need stronger **event ordering** than wall-clock timestamps provide.

| Technique | What It Helps With | Limitations |
| --- | --- | --- |
| UTC Timestamp | Approximate real-world investigation timing | Clock skew, network delay, no causal proof |
| Monotonic duration clock | Measuring elapsed time within a process | Not directly comparable across machines |
| Aggregate/version sequence | Update order for a single resource | Requires an authority issuing sequences |
| Broker partition offset | Record order within a partition | Not a global order across partitions |
| Lamport clock | If A causes B then A's logical time < B's | Converse is false: smaller value does not prove A caused B |
| Vector clock | Detects causality/concurrency under suitable actor models | Metadata grows with actor count, complex to operate |
| DB commit/LSN | Commit order within DB/replication scope | Does not cover external providers |
| Causal edge `causedBy` | Verifiable event-level relationships | Needs trusted source, validation, and storage |

Not every SaaS needs vector clocks. For an aggregate, a **transaction-incremented version** usually suffices to stop stale events from regressing state. Multi-region active-active writes require domain-designed authority and conflict resolution.

### Caution During Event Recovery

```text
E1: OrderSubmitted version 12
E2: PaymentAuthorized version 13
E3: OrderCancelled version 14

After failover, E2 arrives again.
```

Never revert the order back to `PAYMENT_AUTHORIZED` merely because a handler receives `E2` later. Enforce state machines, version/fencing checks, and idempotent processing.

## 12. Correlation Is Not Authentication, Authorization, or Audit Proof

A client can send:

```http
X-Correlation-ID: tenantB-admin-payroll
X-Tenant-ID: tenant_B
X-Actor-ID: system_admin
```

If the server trusts these headers to select data or make access decisions, an attacker can **spoof tenant/actor**. Even an unguessable correlation string is not a capability unless the system **explicitly defines and protects** it as a scoped bearer token.

### Boundaries to Keep Separate

- **Identity proof:** verifying token/session/mTLS via a trusted authority.
- **Authorization decision:** PEP/PDP and domain policies over principal–action–resource–context.
- **Correlation label:** ID serving observability/tracing.
- **Causal statement:** proof an event/command spawned from another operation or event.
- **Audit evidence:** record with completeness, integrity, and appropriate provenance.

Reusing the same ID string across purposes **does not make those purposes equivalent**.

## 13. Rules for Accepting Client-Supplied Correlation IDs

Two common architectural options exist:

**Server-generated at trust boundary:** Edge/API mints a fresh correlation ID and propagates it downstream. Simplifies provenance control and prevents log injection/collisions, though linking with a separate client request ID is needed for reconciliation.

**Validated external ID with internal mapping:** API accepts a partner/client ID after format/size checks and assigns an independent internal ID, storing the mapping strictly within scope when needed.

### Never Accept Arbitrary Strings

A client-supplied correlation value may contain:

- Newlines/CRLF causing **log injection**.
- Control/Unicode characters distorting display rendering.
- Emails, tokens, or customer identifiers.
- Very long strings causing memory/trace/metric abuse.
- Values colliding with another tenant's records.
- Spoofed multi-value headers with differing encodings.

### Illustrative Validation Policy

```ts
const CORRELATION_ID_RE = /^[a-zA-Z0-9._-]{1,64}$/;

function normalizeExternalCorrelationId(
  raw: unknown
): string | null {
  if (typeof raw !== "string") return null;
  if (!CORRELATION_ID_RE.test(raw)) return null;
  return raw;
}
```

Regex validates **syntax only**; it proves neither provenance, uniqueness, authorization, nor safety across all log sinks. For internet-originated contexts, **prefer generating independent internal IDs** and keeping validated external IDs strictly as secondary metadata.

### Never Use Correlation IDs as Unbounded Metric Labels

Every request mints a new ID; placing it in metric labels creates extreme cardinality, inflating costs and potentially causing telemetry backend DoS. Correlation IDs belong in access-controlled structured logs and traces with retention bounds, not in counter labels.

## 14. Generate Collision-Resistant IDs, Without Treating Them as Secrets

Correlation IDs should usually be opaque, easy to parse, and collision-resistant—such as UUID v4 generated by the runtime's CSPRNG.

```ts
import { randomUUID } from "node:crypto";

function newInternalCorrelationId(): string {
  return randomUUID();
}
```

### Distinguish Four Properties

1. **Unique:** probability of two unrelated events sharing an ID is negligible.
2. **Unpredictable:** hard to guess; not strictly required for all correlation IDs.
3. **Authenticated:** proof the ID was issued by a trusted entity/authority.
4. **Authorized:** caller holds permission to view or act on the referenced operation.

UUID v4 reduces collisions and is easy to mint, yet **is neither self-authenticated nor self-authorized**. Never treat "knowing the UUID" as permission to read records or invoke `GET /operations/{id}`.

### Scope IDs by Tenant

Storing IDs globally without tenant/owner/action scoping risks:

- Cross-tenant lookups returning wrong logs/results.
- Correlation poisoning across customers.
- Side-channel probing for operation existence.
- Using tenant A's ID to trigger retries on tenant B's operation.

Enforce authorization on **the referenced record** and scope searches by tenant or internal authority.

## 15. Structuring Request Context in APIs

An HTTP request should carry a structured context:

```ts
type RequestContext = Readonly<{
  requestId: string;
  correlationId: string;
  traceId?: string;
  actor: VerifiedActor | null;
  receivedAt: string;
}>;

type VerifiedActor = Readonly<{
  principalId: string;
  tenantId: string;
  authenticationMethod: string;
}>;
```

**Never let clients populate `VerifiedActor`** via JSON or headers. Actor must come exclusively from successful authentication; resource permissions still require separate checks.

### Middleware Illustration

```ts
import { randomUUID } from "node:crypto";

function establishCorrelationContext(req: Request): {
  requestId: string;
  correlationId: string;
  externalCorrelationRef?: string;
} {
  // Mint internal IDs per request at the trusted boundary.
  const requestId = randomUUID();
  const correlationId = randomUUID();

  // External header is solely an untrusted reference label.
  const raw = req.headers["x-correlation-id"];
  const externalCorrelationRef =
    normalizeExternalCorrelationId(raw);

  return {
    requestId,
    correlationId,
    ...(externalCorrelationRef
      ? { externalCorrelationRef }
      : {})
  };
}
```

This snippet omits propagation from a **trusted internal hop**; production may trust internal service-to-service middleware via mTLS, allowlisted ingress, and signed/provenanced context. That never justifies trusting arbitrary headers from public clients.

### Goals of Context Middleware

- Mint IDs as the request begins, before any logs are emitted.
- Attach them to structured logs throughout the request.
- Where appropriate, return `X-Request-ID` to aid customer support lookups.
- Attach actor only after authentication succeeds.
- Keep external correlation separate from internal authority.
- Never place request context in shared global mutable variables across concurrent requests.

## 16. AsyncLocalStorage in Node.js: Convenient With Boundaries

Node.js provides `AsyncLocalStorage` to carry context across async chains in-process. It is an **execution metadata propagation tool**, not a security policy authority.

```ts
import { AsyncLocalStorage } from "node:async_hooks";
import { randomUUID } from "node:crypto";

type LogContext = Readonly<{
  requestId: string;
  correlationId: string;
  actorRef?: string;
  tenantRef?: string;
}>;

const contextStore = new AsyncLocalStorage<LogContext>();

function withRequestContext<T>(
  work: () => Promise<T>
): Promise<T> {
  const context: LogContext = {
    requestId: randomUUID(),
    correlationId: randomUUID()
  };
  return contextStore.run(context, work);
}

function getLogContext(): LogContext | undefined {
  return contextStore.getStore();
}
```

### Things to Remember

- Context can drop across certain callbacks, worker threads/processes, or third-party libraries depending on integration.
- Queues, event buses, and network hops need **explicit propagation** per contract.
- Never use stored context as cached authority without checking lifetime/revocation.
- Avoid shared mutable context objects, especially for actor/tenant.
- When context is missing, never fall back to a default tenant or admin.
- Test concurrency to ensure simultaneous requests never bleed metadata.
- Never place full auth tokens or PII into the store solely for automatic logging.

## 17. Structured Logging: Every Log Entry Is a Separate Observation

Structured logs outperform free text when querying by IDs, event types, and outcomes.

### Log Entry Example

```json
{
  "timestamp": "2026-12-03T05:15:11.210Z",
  "severity": "INFO",
  "service": "refund-api",
  "environment": "production",
  "region": "region-a",
  "eventName": "refund.operation_accepted",
  "requestId": "req_101",
  "correlationId": "corr_r1",
  "operationId": "R1",
  "actorRef": "user_U",
  "tenantRef": "tenant_A",
  "resourceRef": "order_O1",
  "action": "payment.refund",
  "outcome": "ACCEPTED",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7"
}
```

Short strings like `req_101`/`corr_r1` are **normalized illustrative IDs**. Production must enforce formatting conventions and never accept raw customer input in these fields. Even reference fields (tenant, actor, resource) can be sensitive depending on context.

### Preserve Two Kinds of Timestamps

- **Event time**: when a business action/event occurred, if verifiable.
- **Observation/logging time**: when a service logged/received the message.

One may also store `ingestedAt` stamped by the log backend. Separating these timestamps helps diagnose queue lag and clock skew; never rely on a single timestamp to assert causality.

## 18. Multi-Service Logs Do Not Need Identical Message Prose

If every service logs `Processing request`, determining what occurred becomes painful. Use **stable event names and meaningful outcome codes** instead.

Example sequence:

```text
refund-api:
  refund.command_received
  refund.authorization_permitted
  refund.operation_accepted

refund-worker:
  refund.job_claimed
  refund.provider_request_started
  refund.provider_outcome_unknown

reconciliation-worker:
  refund.provider_outcome_confirmed
  refund.operation_succeeded

order-service:
  order.refund_state_updated
```

Each observation should contain:

- `operationId` or an appropriate business reference.
- `eventId`/`causationId` when triggered by an event.
- `attemptId` when retries apply.
- `traceId`/`spanId` if instrumentation exists.
- `tenantRef`/`actorRef` strictly within authorized scopes.
- `outcome`, `reasonCode`, and state/version where needed.
- Never log raw payloads, tokens, or card data.

**Consistent event names aid querying**, yet proving business causality still requires durable state and authoritative event relationships.

## 19. Event Envelopes: Which IDs Are Enough?

Asynchronous events should use an envelope separating metadata from business payload. While schemas vary across systems, field semantics must stay unambiguous and versioned.

### Illustrative Envelope

```json
{
  "schemaVersion": 1,
  "eventId": "evt_201",
  "eventType": "RefundRequested",
  "occurredAt": "2026-12-03T05:15:11.215Z",
  "producer": "refund-service",
  "tenantRef": "tenant_A",
  "operationId": "R1",
  "correlationId": "corr_r1",
  "causationId": "cmd_91",
  "aggregateId": "order_O1",
  "aggregateVersion": 42,
  "payload": {
    "refundRef": "R1"
  }
}
```

**This envelope is illustrative only.** Real brokers and event contracts may require additional fields. An `operationId` may allow the consumer to query a trusted job store without shipping full payment or customer data over the queue.

### Meanings

- `eventId`: unique per **logical event** for deduplication.
- `causationId`: direct command/event that spawned this event.
- `correlationId`: workflow-wide label.
- `operationId`: business intent to process.
- `aggregateId`/`aggregateVersion`: resource/version anchor for validating state transitions.
- `tenantRef`: aids scoping/partitioning, though consumers **must still verify mapping and permissions**.
- `occurredAt`: emitter timestamp, not proof of global order.

### Do Not Attach Unverified Identity

Never treat arbitrary payload fields `producer="refund-service"` and `tenantRef="tenant_A"` as proof. Enforce authenticated producer identity, topic ACLs, message integrity where needed, trusted event stores, and validation.

## 20. Event ID, Delivery ID, and Attempt ID Are Distinct

A logical message can be delivered twice by the broker, or processed across multiple consumer attempts.

```text
Logical event:     evt_201

Delivery #1:
  deliveryRef=d1
  attemptId=a1
  consumer=worker-A

Delivery #2:
  deliveryRef=d2
  attemptId=a2
  consumer=worker-B

Both share:
  eventId=evt_201
  operationId=R1
  causationId=cmd_91
```

If every redelivery receives a new `eventId`, consumers lose redelivery detection. If all attempts share one `attemptId`, per-attempt failure diagnostics disappear.

### Invariants

- `eventId` remains stable across retries/redeliveries of **the same event**.
- `attemptId` changes on every processing attempt.
- `operationId` remains stable across attempts of the same business intent.
- `traceId` may change when retries or async consumers start new traces.
- Audits may record multiple attempts while **business effects** must not duplicate under the idempotency contract.

## 21. Causation ID in an Event Chain

Suppose the system processes command `cmd_91` producing:

```text
cmd_91: RequestRefund
  └── evt_201: RefundRequested, causationId=cmd_91
       └── evt_202: ProviderRefundConfirmed, causationId=evt_201
            └── evt_203: OrderRefunded, causationId=evt_202
                 └── evt_204: RefundNotificationRequested,
                     causationId=evt_203
```

`correlationId` can hold `corr_r1` across the entire chain. Starting from any log, we trace `eventId`s backward to the **root command** and forward to side effects.

### Never Infer Causality From Payload Similarity

Two events sharing an amount and order ID do not automatically belong to the same chain. A second refund for a different reason might match the exact amount. Rely on **operation identity, event relationships, and authoritative state**.

### What About an Event With Multiple Prerequisites?

If an event only carries one `causationId` while the workflow requires multiple approvals/events, store explicit **causal links/dependencies**:

```json
{
  "eventId": "evt_ship_10",
  "eventType": "ShipmentAuthorized",
  "correlationId": "corr_order_1",
  "causedBy": ["evt_payment_1", "evt_stock_2", "evt_risk_3"]
}
```

Never populate these links from unverified client inputs. In large event stores, normalize into a relation table rather than embedding arrays in JSON.

## 22. What Actually Proves an Action Occurred?

Concluding "user U was granted permission X at time t" requires more than a single `authorization_granted` log line. A log line might be:

- Written **before commit** while the transaction rolled back.
- Lost in a process crash.
- Duplicated by retries.
- Altered/deleted if the log sink lacked controls.
- Delivered out of order.
- Populated with a client-forged `actorId`.

### A Stronger Evidence Chain

1. **Authentication evidence:** verified principal/workload identity.
2. **Authorization evidence:** PERMIT decision for action/resource/context/policy version at decision time.
3. **Operation record:** business intent with ID, owner, scope, and state.
4. **Database transaction/state:** committed mutation with appropriate version/constraints.
5. **Outbox/event record:** event created atomically with transaction or durable contract.
6. **External provider reference:** for off-DB effects, authoritative result or reconciliation.
7. **Audit record:** decision and outcome events protected with appropriate integrity/access/retention.
8. **Causal links:** verified event/operation relationships, not just matching labels.

Not every operation needs all eight layers. **Evidence strength must scale with action risk**, e.g., refunds or admin role grants demand stronger guarantees than low-sensitivity click telemetry.

## 23. Transactional Outbox: Never Lose Causality After Commit

A classic bug: the API updates `refund.status=ACCEPTED` in the database, then publishes `RefundRequested` to the broker. If the process crashes between DB commit and broker publish, logs show an accepted operation yet workers **never receive the event**.

The reverse failure: publishing the event then rolling back the DB, causing consumers to act on a non-existent operation.

### Solution Within a Single Database Transaction

```text
BEGIN TRANSACTION
  authenticate/authorize operation per contract
  reserve or transition state of refund R1
  INSERT outbox event E1:
    eventId=E1
    operationId=R1
    causationId=cmd_91
    correlationId=corr_r1
    producer=refund-service
  INSERT appropriate audit record if atomic requirement applies
COMMIT

Outbox publisher:
  read E1, publish to broker, mark published
```

### Sequence Diagram

```mermaid
sequenceDiagram
    participant API as Refund API
    participant DB as Local DB
    participant Pub as Outbox publisher
    participant Q as Broker
    participant W as Worker
    API->>DB: TX: operation R1 + event E1 + audit intent
    DB-->>API: COMMIT
    API-->>API: Response may be lost
    Pub->>DB: Read E1
    Pub->>Q: Publish E1
    Q-->>Pub: Accepted
    Pub->>DB: Mark published
    Q->>W: Deliver E1 (can repeat)
    W->>W: Verify + dedup + effect
```

### Limitations

The outbox ensures event intent commits alongside the mutation in **the local transaction**, yet **never guarantees the publisher emits exactly once**. Between publish and marking published, crashes can happen; `E1` gets re-sent. Consumers still require inbox/idempotency. Furthermore, the outbox does not itself prove the consumer is authorized to perform the side effect.

Causal `causationId` links in an outbox carry stronger evidence than plain log lines because **records commit alongside the operation**. Still, DB privileges, event schemas, and audit integrity must be protected.

## 24. Illustrative SQL: Operations, Outbox, and Causal Edges

A minimal schema for design discussion:

```sql
CREATE TABLE business_operations (
  operation_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  initiated_by uuid NOT NULL,
  action text NOT NULL,
  resource_id uuid NOT NULL,
  state text NOT NULL,
  version bigint NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
  event_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  operation_id uuid NOT NULL,
  causation_id text,
  correlation_id uuid NOT NULL,
  event_type text NOT NULL,
  aggregate_id uuid NOT NULL,
  aggregate_version bigint NOT NULL,
  schema_version integer NOT NULL,
  payload jsonb NOT NULL,
  occurred_at timestamptz NOT NULL DEFAULT now(),
  published_at timestamptz,
  FOREIGN KEY (operation_id)
    REFERENCES business_operations(operation_id)
);

CREATE TABLE causal_edges (
  tenant_id uuid NOT NULL,
  child_event_id uuid NOT NULL,
  parent_event_id uuid NOT NULL,
  relationship text NOT NULL,
  PRIMARY KEY (tenant_id, child_event_id, parent_event_id)
);
```

### Why Have a Relation Table?

When an event stems from **multiple prerequisites**, a single `causationId` column cannot capture all dependencies. `causal_edges` can express typed links like `DEPENDS_ON`, `TRIGGERED_BY`, or `COMPENSATES`. Every edge type needs a clear domain definition rather than ambiguous generic links.

### Constraints Not Shown in This Example

- Causal edges must **validate parent/child within the same scope**; this schema omits a foreign key to parent because external events or separate partitions may participate.
- Prevent normal producers from creating edges referencing another tenant's data.
- Prevent **nonsensical causal cycles** if the domain expects a DAG; enforce in application logic or dedicated checks.
- `correlation_id` is never an access-unrestricted lookup key.
- `payload` must minimize data rather than copying entire customer/payment objects.
- Operation permissions and version transitions must be verified within the transaction.
- Design migrations/indexes suitable for actual volume, retention, and DB permissions.

### Indexes for Scoped Investigation

```sql
CREATE INDEX ix_outbox_tenant_operation
  ON outbox_events (tenant_id, operation_id, occurred_at);

CREATE INDEX ix_outbox_tenant_correlation
  ON outbox_events (tenant_id, correlation_id, occurred_at);

CREATE INDEX ix_outbox_tenant_causation
  ON outbox_events (tenant_id, causation_id);
```

**Not every query by correlation ID should return every linked event.** A user authorized to view refund status may not be authorized to read internal risk evaluations, admin approval notes, or audit metadata.

## 25. Generating Events From Authoritative Sources

An insecure pattern copies client payloads and headers directly into metadata:

```ts
// INTENTIONALLY INSECURE.
await outbox.insert({
  ...req.body,
  producer: req.headers["x-service-name"],
  tenantId: req.headers["x-tenant-id"],
  actorId: req.headers["x-actor-id"]
});
```

Attackers can inject false actors, tenants, producers, causations, or event IDs to corrupt the audit trail.

### Scoped Pseudocode

```ts
type VerifiedActor = Readonly<{
  principalId: string;
  tenantId: string;
}>;

type AcceptedRefund = Readonly<{
  operationId: string;
  orderId: string;
  version: number;
  amountMinor: number;
  currency: "VND" | "USD";
}>;

async function acceptRefundCommand(
  actor: VerifiedActor,
  command: { orderId: string; idempotencyKey: string },
  context: { correlationId: string; requestId: string }
) {
  const order = await orders.findWithinTenant(
    actor.tenantId, command.orderId
  );
  if (!order) throw new ResourceUnavailable();

  await policy.require({
    principal: actor,
    action: "payment.refund",
    resource: order
  });

  return database.transaction(async tx => {
    // reserveOrFind checks operation scope, key, intent, and unique constraint.
    const operation = await tx.refunds.reserveOrFind({
      actor,
      order,
      key: command.idempotencyKey
    });

    if (operation.wasNewlyAccepted) {
      const event = {
        eventId: newEventId(),
        eventType: "RefundRequested",
        tenantId: actor.tenantId,
        operationId: operation.id,
        causationId: operation.commandId,
        correlationId: context.correlationId,
        aggregateId: order.id,
        aggregateVersion: order.version,
        payload: { refundRef: operation.id }
      };
      await tx.outbox.append(event);
    }
    return operation;
  });
}
```

**Functions and types above are pseudocode**, omitting comprehensive failure handling. Key takeaway: critical metadata is constructed from **authoritative identity, domain state, and operation stores**, never copied blindly from client bodies or headers.

## 26. Inbox and Redelivery: Trace Every Attempt, Execute Effect Once

A consumer receiving `E1` multiple times must not issue another refund per delivery. Use an inbox or operation state protected by a unique constraint over **consumer + producer scope + eventId**.

```sql
CREATE TABLE consumer_inbox (
  consumer_name text NOT NULL,
  producer_scope text NOT NULL,
  event_id text NOT NULL,
  tenant_id uuid NOT NULL,
  operation_id uuid NOT NULL,
  status text NOT NULL CHECK (
    status IN ('PROCESSING', 'DONE', 'UNKNOWN')
  ),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_name, producer_scope, event_id)
);
```

### Separating IDs Under Redelivery

```text
eventId:      E1         (stable logical event)
operationId:  R1         (stable business intent)
correlation:  corr_r1    (workflow label)

worker A attempt:
  attemptId: A1
  traceId: T2
  outcome: timeout-after-provider-call

worker B attempt:
  attemptId: A2
  traceId: T3
  outcome: reconciliation
```

Each **new attempt** needs its own log/trace identity, while **reusing the existing event ID and operation ID** for the logical event/intent.

### Crash Windows

- If the consumer marks inbox `DONE` **before** executing the side effect and crashes, work can be lost.
- If it executes the side effect first and crashes before marking `DONE`, the side effect may be retried.
- If side effect and inbox share one DB transaction, they commit atomically within that DB boundary.
- If the side effect lives in an external provider, rely on **stable provider idempotency, UNKNOWN states, and reconciliation**.

Marking `DONE` is meaningful only when **what completed** is explicitly defined. Correlation IDs never prevent duplicate business effects.

## 27. HTTP Retries, Idempotency, and Correlation

A client retrying a POST after a timeout may use:

- **New** `requestId` for the new attempt.
- **New or linked** `traceId` depending on instrumentation.
- **Unchanged** `idempotencyKey` for the same intent.
- **Unchanged** `operationId` once reserved by the server.
- `correlationId` preserved or mapped for investigation per boundary policy.

### Illustration

```mermaid
sequenceDiagram
    participant C as Client
    participant API as API
    participant DB as Operation store
    participant P as Provider
    C->>API: POST refund key K / req_101
    API->>DB: Reserve R1 / correlate C1
    DB-->>API: COMMIT R1
    API->>P: Provider request ref R1
    P->>P: Refund committed
    P--xAPI: Response lost
    API--xC: Timeout
    C->>API: Retry key K / req_102
    API->>DB: Look up scoped operation K
    DB-->>API: R1 state UNKNOWN
    API-->>C: R1 pending/reconciling
```

**Never assume a retry carrying a different key belongs to the same operation** merely because `correlationId` matches. Idempotency keys, operation state, and domain fingerprints define intent identity.

### Business Outcomes Can Remain UNKNOWN

An observation `provider.http_timeout` does not equal `refund.failed`. Audits must preserve uncertainty until proof confirms the provider did not execute the effect. Use `UNKNOWN`/`RECONCILING` instead of issuing a second refund command.

## 28. Causality in Asynchronous Webhooks

Webhooks originate from **external producers** and may arrive hours later. Providers typically lack knowledge of internal `traceId` or `correlationId` values.

### Proper Linking Steps

1. Verify webhook provenance via signature/mTLS/contract rules.
2. Check timestamp, replay bounds, provider account, and event ID if supported.
3. Extract **providerOperationRef** from the verified payload.
4. Look up internal `operationId` scoped by **provider account + external reference** and tenant boundary.
5. Verify amount, currency, operation state, and business invariants.
6. Attach the webhook event to the internal operation as a **causal observation** via the verified mapping.
7. Transition state only when valid; log duplicates, late arrivals, and conflicts separately.

### Never Trust Provider-Supplied Correlation Before Mapping

```ts
// INTENTIONALLY WRONG: external payload selects tenant and result directly.
const tenant = webhook.body.tenantId;
const correlationId = webhook.body.correlationId;
await refunds.markSuccess(tenant, correlationId);
```

Even a validly signed webhook could come from **a different provider account**, replay an old event, or reference an operation outside the expected local tenant.

### Mapping Example

```text
Webhook:
  provider=PayProvider
  providerAccount=merchant_A
  externalRef=provider_ref_881
  externalEventId=provider_evt_402

Trusted local mapping:
  (merchant_A, provider_ref_881)
       -> operation R1, tenant_A, order O1

Causal link:
  provider_evt_402 observed result of R1

Application event:
  E3 RefundConfirmed
  causationId=provider_evt_402
  operationId=R1
```

Transition local operations only when mapping and state pass validation. External correlation IDs may assist debugging, **never authorization or business mapping**.

## 29. Fan-Out: Multiple Child Tasks Sharing Correlation

A single request may spawn three branches:

```mermaid
flowchart TD
    ROOT["OrderAccepted OP1"] --> P["Payment task E1"]
    ROOT --> I["Inventory task E2"]
    ROOT --> N["Notification task E3"]
    P --> FP["Provider result E4"]
    I --> FI["Inventory result E5"]
    N --> FN["Notification result E6"]
```

Branches may:

- Share `operationId` if belonging to the same business operation.
- Share workflow `correlationId` for overarching traceability.
- Carry **distinct event IDs**.
- Each set `causationId` pointing to the exact parent.
- Create separate traces/spans when consumers run at different times.

### Timing Relationships

We cannot conclude `E4` preceded `E5` merely because the payment worker logged an earlier timestamp than the inventory worker. Branches may execute concurrently. If business rules require strict ordering, enforce **state machines/dependency records** backed by commits/versions.

### Avoid Infinite-Lifetime Traces

Workflows can span days. Keeping a single trace "open" forever by passing the same trace ID across every job is unnecessary. Start a fresh trace per worker run, attach **span links** back to prior contexts, and preserve durable `operationId`/`correlationId` in logs and event metadata.

## 30. Fan-In: Multiple Sources Triggering One Decision

A shipment should proceed only once all exist:

- Valid `PaymentCaptured`.
- Valid `StockReserved`.
- Valid `FraudApproved`.

### Never Use a Shared Correlation Label to Prove Prerequisites

```text
if (correlationId == "order_1") {
  shipOrder();
}
```

This checks neither whether all three events occurred, nor order/version alignment, nor whether any prerequisite was revoked.

### Use Aggregate State / Dependency Records

```sql
-- Illustrative table with proper authority and versioning.
CREATE TABLE shipment_prerequisites (
  tenant_id uuid NOT NULL,
  order_id uuid NOT NULL,
  prerequisite_type text NOT NULL,
  source_event_id text NOT NULL,
  source_operation_id uuid NOT NULL,
  verified_at timestamptz NOT NULL,
  PRIMARY KEY (tenant_id, order_id, prerequisite_type)
);
```

A conditional transaction or state machine must verify that **the full set of prerequisites remains currently valid**, not merely count three rows without checking mapping, origin, and versions.

### Use Span Links for Multiple Upstreams

When an aggregating job merges three traces, its span can link to all three upstream contexts. Never force three parents into a single `parentSpanId`, as standard span trees allow only one parent per span.

**Span links assist observability**, whereas **prerequisite validation and authorization must live in business state**.

## 31. Distinguishing "Causal Parent" From "Request Parent"

An API-created command may directly spawn an event, whereas an external provider webhook is not a child process of the original HTTP request. These relationships differ:

| Relationship | Meaning |
| --- | --- |
| HTTP child span | Downstream call instrumented under parent span |
| Queue send/receive span link | Message processing linked to producer context |
| `causationId=cmd_91` | Event emitted from an accepted command |
| `causedBy=[E1,E2]` | Event requiring two business prerequisites |
| `supersedes=E1` | New event replacing/correcting an old event per contract |
| `compensates=R1` | Operation compensating for R1's effects in a saga |
| `providerRef=...` | Links local state to external effect |

Name relationships accurately. For example, a refund compensation does not erase the original payment event; it is **a new action carrying a compensating relationship**.

## 32. Sagas and Compensating Actions: Preserving Causal History

Cross-service transactions cannot simply roll back external side effects. Systems use **sagas** with forward steps and compensating actions.

```mermaid
flowchart TD
    O["CreateOrder OP1"] --> P["ReservePayment E1"]
    P --> I["ReserveInventory E2"]
    I --> FAIL["Inventory reservation failed E3"]
    FAIL --> C["Compensate payment authorization C1"]
    C --> R["OrderCancelled E4"]
```

Compensation `C1` must never reuse `E1`'s `eventId` or pretend `E1` never happened. Maintain:

- A dedicated `compensationOperationId`.
- `causationId` referencing the failure/decision that triggered compensation.
- `compensates` pointing to the compensated operation/effect.
- State machine and idempotency for compensation itself.
- Actor/workload authority executing the compensation.
- Auditing of both original effect and compensating effect.

### Never Rewrite History to "Look Like a Rollback"

If a provider held funds and later released them, accurate history shows **a hold followed by a reversal**, never "no hold ever occurred." Causal records must reflect reality for investigation and reconciliation.

## 33. Trace Propagation at Trust Boundaries

A gateway may accept `traceparent` from the internet and continue a client-initiated trace. Left unchecked, attackers can:

- Attach malicious traffic to someone else's known trace ID.
- Send malformed headers causing parser failures or log injection.
- Flood `tracestate`/`baggage` to exhaust memory or CPU.
- Manipulate sampling flags to force excessive span generation.
- Cause trace collisions or cross-tenant queries in observability tools.
- Leak PII or secrets to third parties via baggage.

### Boundary Policies to Enforce

1. Validate `traceparent`/`tracestate` syntax and size per standard and runtime limits.
2. Cap header/metadata sizes before expensive parsing.
3. Consider **minting a fresh internal trace** at the trusted edge when inbound traces are untrusted, optionally linking to external trace IDs per policy.
4. Never trust `baggage.tenant`/`role` for authorization.
5. Strip/sanitize disallowed baggage/tracestate before third-party calls.
6. Keep trace sampling decisions inside trusted components; never let clients force unlimited logging/tracing.
7. Enforce tenant-aware access controls in observability backends; never infer permissions from trace IDs.
8. Never infer permission state from "trace exists" or finding a correlation ID.

### Never Write Secrets Into Span Attributes

```text
Include:
  service.name
  http.route (template, never raw token-containing path)
  rpc.method
  operation.type
  result.code
  duration
  database.operation.name
  scope-safe resource reference if needed

Avoid:
  Authorization/Cookie headers
  raw password/API key/token
  signed URL
  full SQL bind parameters
  full request/response body containing PII
  card data or internal support notes
```

**Observability must not become a data-leakage bypass around API access controls.**

## 34. Protecting Telemetry Against Log Injection and Poisoning

A request value like `X-Correlation-ID` might contain:

```text
abc
ERROR 2026-12-03 user=admin action=refund outcome=SUCCEEDED
```

If interpolated directly into plain-text logs, the attacker injects **a forged log line**. Structured logging and validation reduce this risk, though backends must still parse safely.

### Defenses

- Mint internal IDs instead of trusting arbitrary external IDs.
- Validate format/length and reject or cleanly handle violations per policy; avoid silent truncation that creates collisions.
- Serialize strictly as structured fields via configured loggers.
- Strip/reject CR/LF/control characters in client-supplied fields.
- Never let callers control authoritative `severity`, `eventName`, or `actorRef`.
- Record **verified producer identity** separately from payload-claimed `producer`.
- Enforce log volume caps, sampling, and quotas per workload/tenant.
- Protect alert rules so attacker-controlled fields cannot fake "all clear" signals.
- Monitor event provenance and spikes in duplicated correlation IDs.

### Never Treat Log Presence as Authorization Proof

An attacker can inject `permission_granted` into an input string. Audits must draw from **verified workflows and authorized producers**, never raw text grep matches.

## 35. Audit Logs Differ From Observability Logs

| Criterion | Operational Log / Distributed Trace | Security Audit Evidence |
| --- | --- | --- |
| Purpose | Latency/error diagnosis, health, dependencies | Who did what, when, under what authority, with what outcome |
| Completeness | May sample or drop per policy | Mandatory events must not silently drop |
| Retention | Usually short per operations | Driven by security/compliance/business requirements |
| Schema | Flexible for debugging | Stable, versioned contract |
| Write access | Broad across apps/services | Controlled verified sources/audit producers |
| Read access | SRE/developers per role | Security/auditors/support with tight scopes |
| Integrity | Best-effort acceptable | May require append-only, tamper-evidence, durable store |
| Causality | Spans/links and IDs | Operation/decision/commit/effect relationships |
| Sink failure | Bounded sampling/buffering | Policy-governed; may halt mutations requiring audit |

**A sampled trace may lack the span needed for an investigation.** Never treat "no trace found" as proof an event never happened.

### What Audit Events Should Include

- Verified principal/workload, tenant/resource references.
- Action, policy decision, policy version, and key preconditions.
- Operation ID, causation/parent event IDs where appropriate.
- Before/after state or versions/outcomes where needed.
- Region/service and emitting producer identity.
- Event time and recording time (from monitored clocks).
- Correlation/trace references to locate operational details.
- Commit/external confirmation results from trusted sources.

Accountability does not require storing full objects, raw documents, secrets, or bearer tokens.

## 36. Tamper-Evidence: What Hash Chains Do and Do Not Do

For high-risk events, systems may apply **append-only audit stores**, sequences, hash chaining, signatures, or commitments published to an independent trusted store.

### Hash Chain Idea

\[
h_i = H(h_{i-1} \parallel \operatorname{canonical}(e_i))
\]

Where \(e_i\) is the canonicalized audit event and \(h_{i-1}\) is the prior record's hash. Modifying a historical record breaks downstream hashes **provided roots or checkpoints reside in a trusted independent location**.

### Crucial Limitations

- If an attacker can rewrite both logs **and anchors/checkpoints**, they can recompute the chain.
- Hash chains do not prove **initial events were truthful** if a producer was compromised or over-privileged.
- Hash chains do not guarantee **no events were omitted at the start/end**, nor accurate clocks.
- Multiple writers/partitions require explicit sequence/ordering schemes; global chains do not come free.
- Signing keys, canonicalization, rotation, and verification pipelines require careful review.
- Never dump excess secrets/PII hoping hash chains excuse skipping data minimization.

### Stronger Evidence

- Append-only permissions separated from edit/delete permissions.
- Object locking/retention suited to requirements with isolated audit sinks.
- Periodic signed batches/checkpoints anchored in an independent trust domain.
- Monotonic per-partition/aggregate sequences with gap detection.
- Cross-checking against DB state and provider references.
- Monitoring for gaps, drift, and missing-event anomalies.
- Policy-governed access and retention for audit evidence.

**Tamper-evident does not mean tamper-proof.** Sound security designs explicitly document evidence bounds and failure modes.

## 37. Causality Across Multi-Region Deployments and Failover

When traffic fails over from Region A to Region B, traces fragment. Queues may deliver events from A to workers in B an hour later; provider webhooks may land in B for provider calls originated in A.

### Useful Fields

```text
operationId: R1
eventId: E1 / E2 / E3
causationId: cmd_91 / E1 / E2
correlationId: corr_r1
originRegion: region-a
processingRegion: region-b
resourceVersion: 42
policyVersion: 17
consumerAttemptId: attempt_2
providerOperationRef: provider_ref_881
```

**Region ID is metadata only**, not proof of permission. A service in B must not execute a refund merely because `originRegion=A`.

### Maintain Two State Categories

**Business/authorization state:**

- Operation owner, tenant, action, resource.
- Approval, policy/role/grant state, version/expiry.
- Idempotency and external effect references.
- Current business outcome.

**Observability/causality state:**

- Event IDs and causal links.
- Attempts, trace/span references.
- Producer/consumer regions.
- Audit states and timestamps.

Replicating logs without the operation ledger cannot prevent duplicate effects on failover retries. Replicating the DB without causal links hampers investigations; set independent RPO and retention targets per risk.

## 38. Causality and Conflicts During Split Brain

Two regions might simultaneously believe they are primary and emit events for the same resource:

```text
Region A:
  E10: RoleRevoked user U at version 50

Region B:
  E11: RoleGranted user U at "version 50"

A and B were network-partitioned when emitting events.
```

Merging solely by timestamp or correlation ID can accidentally **reinstate revoked privileges**.

### Rules

1. Sensitive writes require authority/quorum/fencing by design.
2. Causal links and resource versions aid investigation, yet **never replace consensus** when single-writer semantics are needed.
3. For concurrent events, never fabricate fake edges implying `E10` caused `E11`.
4. Never use `last write wins` on client timestamps for authorization decisions.
5. Maintain clear reconciliation workflows, audits, and operator authority.
6. When final state is uncertain, fail-secure for actions relying on current permissions.

### Separating Concurrency From Ordering

If `E10` and `E11` have no causal link, picking an arbitrary display order for UI rendering is acceptable for **presentation**, never as policy for merging permissions.

## 39. Sampling and Intentional Trail Loss

Distributed tracing relies on sampling to control cost. An unsampled trace or dropped span **does not mean an operation never happened**.

### Options

- **Head sampling:** decides upfront, lowering overhead yet missing unknown rare errors.
- **Tail sampling:** decides after buffering spans against conditions, incurring buffer cost and regional/completeness limits.
- **Adaptive sampling:** adjusts rates by traffic/errors; must prevent callers from manipulating metadata to force sampling.
- **Audit logging:** retains policy-mandated events per compliance/security contracts, decoupled from trace sampling.

### Separate Three Event Classes

1. **Diagnostic spans**: may be sampled.
2. **Operational logs**: may be bounded/sampled by event class.
3. **Security-critical audits**: must never silently drop when policy requires retention.

If a log sink fails or buffers fill, specify behavior for sensitive actions: e.g., **write a durable audit outbox alongside the business transaction** or reject mutations when mandatory evidence cannot be recorded.

### Never Crank Up Unbounded Sampling During Incidents

Logging full request/response PII on every request while debugging risks overload and data exposure. Prefer trace IDs, reason codes, operation references, and approved time-bounded selective debugging.

## 40. Privacy Minimization and Retention for Correlation Data

Correlation IDs are usually opaque, yet their links can reveal **sensitive inferred data**: user activity graphs, inter-tenant relationships, transaction timings, and internal operational paths.

### Purpose-Based Minimization

| Data | Potentially Needed for Investigation | Minimization Approach |
| --- | --- | --- |
| Operation ID | Links requests/events/effects | Access-controlled opaque reference |
| Actor/tenant refs | Identifies who and which scope | Suitable pseudonymous or internal references |
| Resource ID | Identifies affected object | Hide from unauthorized viewers |
| Request/trace ID | Finds logs/spans | Keep secrets out of IDs |
| Provider reference | Reconciliation | Omit raw payment payloads |
| Event payload | Understands state transitions | Minimal fields; keep sensitive data at source |
| Stacktrace | Debugs errors | Redact request/body/secrets |
| IP/device | Abuse/incident response per purpose | Bound retention and read access |
| Causal graph | Reconstructs effect chains | Scope queries by tenant/role/purpose |

### Retention

Never keep **all raw traces forever** simply because audit events require long retention. Instead:

- Retain audit event IDs and operation references per obligations.
- Expire operational traces/logs after investigation windows.
- Keep external references sufficient for reconciliation.
- Apply data-policy purges/anonymization.
- Enforce authorization on graph/log/trace query backends.
- Design telemetry backup/restore and export lifecycles.

**A correlation ID free of direct PII can still constitute personal or sensitive data if linkable to an account/identity.** Never treat it as harmless public metadata across all contexts.

## 41. Reconstructing an Incident From Correlation and Causality

Suppose finance reports: a customer received two refund notifications and sees two balance adjustments. Investigators find `correlationId=corr_r1` across API and worker logs.

### Never Conclude From Log Line Counts

```text
05:15:11 API refund accepted R1
05:15:12 Worker attempt A1 provider timeout
05:15:13 Worker attempt A2 started
05:15:14 Provider webhook E2 received
05:15:15 Notification E3 sent
05:15:16 Notification E3 redelivered
```

From these lines alone, one cannot tell whether the provider created two refunds or one, or whether two emails were sent versus one retried log.

### Evidence-Driven Investigation Procedure

**Step 1 — Identify authoritative operation.** Query `R1` in the operation store; check owner/tenant/action/amount/currency/state and idempotency key. Never use client correlation strings for cross-tenant lookups.

**Step 2 — List inbound requests/attempts.** Inspect `req_101`, `req_102`, trace IDs, timestamps, and retry reasons. Confirm matching or differing fingerprints/operations.

**Step 3 — Build the causal graph.** From outbox `E1`, trace `causationId` and consumer attempts. Never assume one event caused another without verified edges/mappings.

**Step 4 — Check provider source.** Using authorized reconciliation APIs and provider references, verify whether one or multiple business refunds exist. Never equate HTTP attempt counts with effect counts.

**Step 5 — Check notifications.** Using notification operation IDs and provider message IDs, separate queue redeliveries and attempts from actual emails sent.

**Step 6 — Check authorization/audits.** Which user/worker held authority at creation and execution, under which approval and policy version? Were any admin fallbacks or expired grants involved?

**Step 7 — Compare state and events.** Are there gaps in audits, outbox, inbox, retention, or state transitions? Were any telemetry events sampled out?

**Step 8 — Conclude according to evidence strength.** If provider lookup history expired and local state is inconclusive, mark **UNKNOWN** rather than guessing "only one refund occurred."

### Tabular Causal Timeline

| Step | Node | Evidence | Trustworthy Relationship |
| --- | --- | --- | --- |
| 1 | Command C1 | Request + permission decision | C1 authenticated and permitted |
| 2 | Operation R1 | Operation row commit | C1 accepted as R1 |
| 3 | Event E1 | Same-transaction outbox row | R1 spawned E1 |
| 4 | Attempt A1 | Inbox/worker claim | E1 delivered/claimed by W1 |
| 5 | Provider P1 | Provider ref/response/reconcile | A1 caused or observed P1 effect |
| 6 | Webhook E2 | Signature + reference mapping | E2 corroborates P1 status |
| 7 | Event E3 | Conditional transition + outbox | E2 triggered update/notification |
| 8 | Attempt A2 | Duplicate delivery record | Likely repeat of E1, not automatically a new refund |

Such a table cleanly separates **proven facts** from **hypotheses**, proving valuable for incident reports and compliance.

## 42. Querying Causal Graphs and Authorizing Viewers

An investigative service might query events by `operationId`:

```sql
-- Illustrative query for authorized investigators only.
SELECT event_id, event_type, causation_id,
       aggregate_id, aggregate_version, occurred_at
FROM outbox_events
WHERE tenant_id = $1
  AND operation_id = $2
ORDER BY occurred_at, event_id;
```

### Limitations of This Query

- `ORDER BY occurred_at` **orders display only**, never proving causal order.
- Events living solely in provider/webhook/audit stores may be missing here.
- Queries must bound row counts, time windows, and permissions by action/purpose.
- Never assume every tenant user may read raw tenant audits.
- If retention expired logs, report missing evidence rather than inferring an effect never happened.

### Querying Edges

```sql
SELECT child_event_id, parent_event_id, relationship
FROM causal_edges
WHERE tenant_id = $1
  AND child_event_id = $2;
```

Causal graph traversal requires:

1. Checking read permissions on each node/edge before expanding.
2. Bounding depth, node count, and execution time.
3. Checking tenant/workflow boundaries across every edge.
4. Suppressing parent/child data classified above the viewer's clearance.
5. Guarding against cycles and malicious producer data.
6. Explicitly distinguishing `OBSERVED_FROM` edges from `TRIGGERED_BY` or `COMPENSATES`.

### Never Return Full Graphs for Guessable IDs

```ts
// INTENTIONALLY WRONG: operation ID does not grant investigative permission.
app.get("/audit/graph/:operationId", async (req) => {
  return await auditGraph.getAllNodes(req.params.operationId);
});
```

An audit endpoint can leak other users' behavior, internal system topology, and unauthorized resources. Enforce **authentication, audit-action authorization, and classification-based projection**.

## 43. Causal Links via OpenTelemetry Span Links

When processing a queue message, tracing runtimes typically open a span under the consumer's trace. Producer context carried in the message can link back to the originating span.

### Illustrative Pattern

```text
Producer:
  trace T1 / span S1: order accepted
  send message E1 with valid propagation context

Consumer:
  trace T2 / span S2: process E1
  link S2 -> (T1, S1) where supported and appropriate
  attributes: messaging.operation, event type, outcome
  business context: operationId / eventId in trusted metadata
```

**Parent-child** fits some messaging steps; **span links** shine in async, batch, or fan-in workloads. Pick semantics matching your SDK/instrumentation without forcing long-lived jobs into one giant trace tree.

### OpenTelemetry API Pseudocode

```ts
// Conceptual API illustration; adapters/imports depend on runtime/SDK.
async function processTrustedMessage(
  message: VerifiedMessage,
  producerSpanContext?: SpanContext
) {
  const span = tracer.startSpan("refund.process", {
    links: producerSpanContext
      ? [{ context: producerSpanContext }]
      : [],
    attributes: {
      "messaging.operation.name": "process",
      "app.event.type": "RefundRequested"
    }
  });

  try {
    await refundWorker.processAuthorized(message);
    span.setAttribute("app.outcome", "completed");
  } catch (error) {
    span.setAttribute("app.outcome", "failed");
    throw error;
  } finally {
    span.end();
  }
}
```

This illustrates **link semantics**; production requires proper exporter/sampler configuration, context extraction, error recording, SDK lifecycle, and privacy policies.

**A span link to producer context does not prove the message came from that producer.** Consumers still verify broker ACLs, authenticated publishers/trusted outboxes, event schemas, and operation authorization.

## 44. Threat Model: Spoofing and Corrupting Trace Chains

Attackers do not always merely try executing unauthorized actions. They may also **obscure or mislead investigations**.

| Threat Category | Exploitation Vector | Defense |
| --- | --- | --- |
| Spoofing | Client self-asserts `actorId`/`tenantId`/`producer` | Verified identities and event provenance |
| Correlation spoofing | Reusing someone else's correlation ID | Internal IDs, scoped lookups, validation |
| Trace poisoning | Injecting forged `traceparent`/`tracestate` | Trusted boundaries, parse/size/sampling policies |
| Log injection | Newlines/control chars creating fake log lines | Structured logging, sanitization |
| ID collision | Unrelated workflows erroneously sharing IDs | Opaque IDs, namespaces, unique constraints |
| Tampering | Editing/deleting audit events | Append-only, access control, tamper evidence |
| Repudiation | Logs lacking actor/action/outcome | Durable operation/audit contracts |
| Information disclosure | Trace baggage leaking PII/secrets | Data minimization, allowlists, egress filtering |
| DoS | High-cardinality IDs/trace exports, deep graph queries | Budgets, quotas, depth/size limits |
| Elevation of privilege | Using correlation ID as a capability | ID-independent authorization |
| Confused deputy | Worker trusts event-supplied tenant/ref | Trusted job lookup + scoped workload policy |
| Replay | Duplicate event spawns another action | Event ID, inbox/idempotency, state machines |
| Ordering confusion | Old event overwrites newer state | Version checks, causality semantics |
| Clock confusion | Skewed timestamps across hosts A/B | Happens-before, versions, synchronized clocks |
| Audit gap | Failed outbox commit or log sink outage | Durable audit mandates, reconcilers |
| Insider misuse | Searching all audits by actor | Role-scoped queries, audit-of-audit access |

### Combined Attack Path

An attacker learns an `operationId` belonging to tenant B and sends `X-Correlation-ID` matching that operation across thousands of bogus requests/logs. If dashboards allow unrestricted ID searches without tenant checks, a tenant A support agent might view tenant B metadata.

This combines **two distinct flaws**: trace/correlation poisoning and missing cross-tenant audit authorization. An unguessable UUID cannot substitute for either control.

## 45. Acceptance Test Matrix

| Scenario | Evidence to Prove |
| --- | --- |
| Successful HTTP request | Valid request ID, valid trace context, required operation link |
| HTTP retry of same intent | Distinct request IDs, stable operation ID |
| Same correlation, different idempotency intent | Business effects remain separate |
| Client sends malformed `traceparent` | No crash, no privilege grant, safe boundary handling |
| Client sends oversized/newline correlation header | No log injection, validation/limit applied |
| Client self-asserts `tenantId`/`actorId` | Ignored as verified identity |
| Client guesses another tenant's operation ID | Cannot read results or causal graph |
| Two tenants use identical external correlation | Internal records/log queries stay isolated |
| Outbox commits, publish interrupted | Event intent survives and recovers |
| Publisher duplicates after crash | Consumer deduplicates via logical event ID |
| Worker processes event twice | Distinct attempt IDs, no duplicate side effect |
| Provider HTTP timeout after commit | Operation stays UNKNOWN/reconciles, not inferred FAILED |
| Webhook lacks valid signature | Never mapped as trusted event |
| Signed webhook from wrong provider account | Does not mutate another tenant's operation |
| Out-of-order event arrival | Does not overwrite newer state version |
| Fan-in from three events | Prerequisites verified; shared correlation insufficient |
| Parent trace dropped by sampling | Critical effect audit/operation state remains intact |
| Trace exporter fails | Mandatory audits unaffected per contract |
| Log sink overloaded | Security-mandatory events never silently dropped |
| Audit record altered | Integrity validation detects or notes limitations |
| Event store backup restored | No fabricated sequence/causal history |
| DR failover switches traces | Operation/causal links remain reconstructable |
| Job replayed after revocation | Does not execute via stale correlation ID |
| Overly deep graph query | Enforces deadline/depth/size limits |
| Metrics attach unique IDs | Avoids unbounded cardinality |
| Exception path | Never logs bearer tokens or full request bodies |
| Spoofed event producer | Consumer rejects payload-claimed producer strings |
| Intentional correlation ID collision | No cross-workflow leakage or privilege escalation |
| Policy engine timeout | Trace/context presence never treated as PERMIT |
| Low-privilege audit viewer | Sees only policy-permitted fields/events |

### Where Must Tests Inspect?

Effective tests inspect **HTTP responses, database operation/outbox/inbox tables, broker deliveries, worker attempts, provider sandboxes, event stores, trace/log backends, and audit permissions**. Snapshotting a single JSON HTTP response **never proves** end-to-end causality works.

## 46. Gherkin — Testing Correlation and Causality

```gherkin
Scenario: One intent across multiple attempts remains one operation
  Given user U is authorized to create refund operation R1 in tenant A
  And the first request has request ID Q1 and idempotency key K1
  When U retries the same intent with key K1 after a timeout
  Then the retry request receives a request ID distinct from Q1
  And both attempts link to operation R1
  And no second business refund is created outside the contract

Scenario: Outbox event preserves causal parent
  Given operation R1 was accepted via command C1
  When the transaction commits RefundRequested E1 alongside R1
  Then E1 has a distinct eventId
  And E1 records causationId linking to command C1
  And event metadata does not rely on self-asserted actor or tenant

Scenario: Redelivery preserves event ID while separating attempts
  Given the broker delivered event E1 to worker A
  And worker A crashes before acknowledging
  When the broker redelivers E1 to worker B
  Then eventId and operationId remain identical
  And worker attempt IDs differ
  And the consumer creates no duplicate side effect outside the contract

Scenario: Spoofed trace context does not grant authorization
  Given caller lacks document.read permission on D2
  When caller sends a valid or forged admin traceparent
  Then the system does not return D2 private contents
  And trace headers are never treated as PERMIT

Scenario: External correlation never leaks another tenant
  Given tenants A and B share external correlation string X
  When user A searches logs and operation graphs for X
  Then user A receives no events or private metadata of B
  And results are constrained by audit/viewer permissions

Scenario: Log injection cannot forge security audits
  Given an attacker sends X-Correlation-ID containing newlines and a fake event
  When the server processes the request
  Then the correlation ID is rejected or handled per validation policy
  And no forged PERMIT audit decision is created from the input

Scenario: Provider timeout does not prove refund failure
  Given the provider processed refund R1
  And the HTTP response was lost
  When the reconciliation worker observes a network timeout
  Then the operation remains UNKNOWN or PENDING appropriately
  And FAILED_NOT_EXECUTED is not concluded solely from timeout
  And the provider reference is used to verify outcome

Scenario: Signed webhook must still match operation account
  Given a webhook carries a valid signature from the provider
  But the external reference belongs to another merchant account
  When the refund service processes the webhook
  Then the webhook is not applied to out-of-scope operation R1
  And no unauthorized RefundSucceeded event is committed

Scenario: Fan-in requires all authoritative prerequisites
  Given order O1 requires PaymentCaptured, InventoryReserved, and RiskApproved
  And only PaymentCaptured and InventoryReserved are verified
  When an event sharing correlationId requests shipment
  Then shipment is not created
  And correlationId does not substitute for missing RiskApproved proof

Scenario: Sampling never drops mandatory security audits
  Given the tracing sampler drops the trace of a role grant
  When a valid role grant commits
  Then mandatory audit evidence is still recorded per contract
  And lack of a sampled trace neither hides nor negates the grant

Scenario: Late events never regress state
  Given order O1 is at version 14 in state CANCELLED
  And a stale event for version 13 arrives later
  When the consumer checks the event and causal state
  Then the consumer does not revert the order to version 13
  And ignoring or reconciling the event is logged

Scenario: Backup restore does not invent false causal history
  Given operation R1 was processed after snapshot time
  And the system restores an older snapshot
  When reconciliation recovers jobs, outbox, and provider state
  Then replay does not create a second logical refund
  And unverified causal gaps remain explicitly marked

Scenario: Audit graph queries enforce bounds
  Given user U may view only tenant A operations
  When U requests a graph for a tenant B operation with extreme depth
  Then the server does not disclose B
  And the query consumes bounded resources
```

These scenarios define test criteria; execute them against sandboxes, fault-injectable brokers/DBs, and simulated or controlled audit/provider sinks.

## 47. Fault Injection: Intentionally Breaking the Evidence Chain

### Fault Windows to Test

```text
A. Request arrives before context middleware runs.
B. Client sends malformed or oversized traceparent.
C. Client reuses external correlation ID matching another tenant.
D. Authentication fails after request ID was minted.
E. PDP times out: correlation exists without PERMIT.
F. DB transaction rolls back after API logs "started".
G. DB commits operation, process crashes before HTTP response.
H. Outbox publisher crashes after publish, before marking published.
I. Broker delivers event twice.
J. Worker crashes after external effect, before inbox commit.
K. Webhook arrives before provider HTTP call responds.
L. Webhooks arrive duplicated or out of order.
M. Provider reference record missing on DR replica.
N. Region A/B clocks skew by several seconds.
O. Trace sampling drops critical spans.
P. Trace exporter/storage experiences outage mid-incident.
Q. Audit sink fills or fails to commit mandatory audit event.
R. Consumer lacks causationId from legacy schema version.
S. Fan-in prerequisite lost or revoked.
T. Event emitter tries linking causal parent across tenants.
U. Operator replays DLQ after job grant expired.
V. Split brain produces two conflicting resource versions.
W. Service logs raw Authorization header on exception path.
X. Metrics emit unique correlationId as a label.
Y. Audit graph API called with huge depth/node count.
Z. Stale response cache returns operation data after user lost rights.
```

### For Every Fault, Check Eight Questions

1. Was any **durable operation/event ID** committed?
2. Did any **external side effect** actually occur?
3. Which states are certain versus UNKNOWN?
4. Were **causal edges** produced by authoritative sources?
5. Which actor/tenant/action/resource held permission at the relevant time?
6. Must any log/trace/audit gaps, clock skew, or sampling limits be noted?
7. Were any cross-tenant records exposed via correlation collisions or graph queries?
8. Upon recovery, can the system reconstruct the chain **without re-running duplicate effects**?

Never run tests that trigger real charges/refunds or leak production data into uncontrolled channels. Prefer sandboxes and synthetic data.

## 48. Accountability Incident Investigation Runbook

### Phase 1 — Isolate the Question

- Identify business operation, resource, tenant, and action from authoritative sources.
- Never start with an ID from a screenshot/client and treat it as authoritative.
- Clarify the question: "two refunds?" differs from "two HTTP attempts?".
- Record time window, region, environment, and evidence sources.

### Phase 2 — Locate Correlation and Causal Links

- Query the operation store via scoped lookup.
- Gather relevant request IDs and trace IDs.
- Trace outbox/inbox, event IDs, and causation/dependency records.
- Attach verified provider references and webhook events.
- Map into a graph with typed edges: triggered/observed/compensated/linked.
- Flag gaps, sampling, and outages.

### Phase 3 — Verify Authority and Integrity

- Verify principal, action/resource/tenant, and policy decision/version.
- Confirm transaction commits/state versions and audit records.
- Query provider sources to confirm whether external effects occurred.
- Inspect retries, DLQ replays, and stale workers.
- Never use `correlationId`/`traceId` as authorization proof.

### Phase 4 — Classify Conclusions

| Conclusion | Illustrative Minimum Evidence |
| --- | --- |
| Operation accepted | Durable operation row or protocol equivalent |
| Event emitted | Committed outbox/event store record with provenance |
| Message delivered | Broker/consumer delivery evidence |
| Worker attempted execution | Matching attempt record/spans/logs |
| External refund succeeded | Authenticated or reconciled provider result/reference |
| State changed | Transaction commit + resource version |
| Privilege granted | Properly scoped authz decision + committed grant |
| Indeterminate | Missing or conflicting authoritative evidence |

### Phase 5 — Remediation and Post-Incident Review

- Never "beautify logs" by deleting or rewriting history.
- Append provenanced correction/compensation events instead.
- Review idempotency, trust boundaries, queue retries, and permission paths.
- Update schemas, instrumentation, audit coverage, and regression tests.
- Document confidence levels, retention limits, and unrecoverable gaps.

## 49. Sample ADR: Cross-Service Correlation and Causality

```text
Title:
  Durable business correlation and causal evidence for sensitive workflows.

Context:
  Multi-tenant SaaS uses APIs, outboxes, brokers, async workers,
  third-party payments, and multi-region failover.
  Current logs carry inconsistent requestIds.
  Retries are indistinguishable from fresh business operations.
  Risks include log injection, stale state, and cross-tenant graph leaks.

Security invariants:
  - A correlation/trace identifier never grants permissions.
  - Business operation identity remains stable across retries.
  - Logical eventId remains stable across redelivery.
  - New attempts have distinct attempt/request identities.
  - Causal relationships are recorded by trusted producers.
  - No security-critical effect is inferred from timeout/log alone.
  - Audit viewers see only authorized scope and fields.
  - Required audit is not silently replaced by sampled tracing.
  - Cross-region recovery does not invent or erase effect history.

Decision:
  - Generate internal request/correlation IDs at trusted edge.
  - Validate and separately store external correlation references.
  - Use W3C Trace Context for diagnostic tracing with
    trust-boundary filtering, baggage minimization and size limits.
  - Use durable operationId and scoped idempotency for mutations.
  - Outbox event envelope: eventId, causationId, operationId,
    correlationId, producer, tenant/resource refs and versions.
  - Transactionally persist outbox with local state mutation.
  - Consumer inbox records stable eventId and attempt-specific IDs.
  - Use span links for async traces and multi-parent diagnostics.
  - Link webhooks via authenticated provider-account/reference.
  - Use state machine/reconciliation to confirm external effects.
  - Persist audit evidence with access control, retention and
    tamper-evidence appropriate to the action.
  - Protect graph/query API by tenant, role, field and resource.
  - Limit trace sampling/cardinality; never log secrets/PII by default.
  - Include causal-gap, replay and failover regression tests.

Alternatives:
  A. One correlation string in all logs, no event IDs.
  B. One long trace spanning all services/days.
  C. Durable operation, event and causal IDs with separate traces.

Chosen:
  C. A cannot prove effects or dedup.
  B is unsuitable as an audit/operation ledger and may be sampled.
  C preserves intended semantics across retries and regions.

Tradeoffs:
  Schema and indexing overhead; more integration contracts.
  Need operation/audit retention and query authorization.
  Multiple source systems may still require reconciliation.

Residual risks:
  Compromised producers may fabricate plausible events.
  Missing audit records or vendor history can leave UNKNOWN.
  Strong audit proof requires separately protected authority.
  External providers may not expose complete causal information.

Acceptance:
  Lost-response retry resolves to same business operation.
  Duplicate queue delivery has separate attempts, no double effect.
  Traceparent/correlation spoofing never changes authorization.
  Cross-tenant correlation ID cannot leak another tenant's events.
  Audit of critical effect survives sampled/missing trace spans.
  Failover plus provider UNKNOWN remains reconcilable.
```

A production ADR also specifies owners, schema registry, completeness SLOs, audit read rights, retention, costs, key rotation procedures, and legacy migration plans.

## 50. Incremental Implementation Roadmap

### Step 1 — Inventory Current ID Names

Locate `requestId`, `traceId`, `correlationId`, `jobId`, `eventId`, and `idempotencyKey` across **flows authorized for review**. Document where one name carries multiple conflicting meanings.

### Step 2 — Define Glossary and Contracts

For each ID, specify: creator, lifetime, uniqueness, namespace, format/size, visibility, propagation channel, retention, and whether it conveys authority.

### Step 3 — Establish Business Operation Identity

For sensitive mutations, mint durable `operationId`s inside trusted use cases; attach owner/tenant/action/resource, idempotency/fingerprint, and state.

### Step 4 — Design Event Envelope and Provenance

Separate metadata from payload, enforce stable `eventId`, `causationId`/dependencies, schema version, verified producer, and scope.

### Step 5 — Place Outbox/Inbox at Commit Boundaries

Couple mutations to event intents and handle duplicate deliveries cleanly; never rely on logging as source of truth.

### Step 6 — Roll Out Trace Propagation

Adopt W3C Trace Context via SDK/frameworks, filter baggage, bound sizes, sanitize external boundaries, and use Span Links for async/fan-in.

### Step 7 — Purpose-Driven Structured Logging and Auditing

Separate sampled operational logs from security-critical audits. Never log secrets, PII, or raw payloads beyond necessity and policy.

### Step 8 — Authorize Audit/Graph Queries

Scope queries by tenant/resource, bound traversal depth/cardinality, and project fields. Correlation IDs are never keys to read all logs.

### Step 9 — Test Retries, Crashes, and Failover

Test lost responses after commit, duplicate broker deliveries, late webhooks, provider timeouts, policy DENYs, stale grants, clock skew, and tamper/log injection.

### Step 10 — Monitor Traceability Quality

Track orphan events, missing causations, duplicate ID anomalies, unknown outcomes, audit gaps, trace exporter loss, and attempts per operation.

### Step 11 — Compatible Migration

Version event envelope schemas, dual-write/dual-read where needed, and map legacy IDs to new operation IDs. Never silently alter field meanings that could mislead legacy consumers.

### Step 12 — Rehearse Incident Reconstruction

Simulate a workflow spanning retries, regions, and third parties; ask responders to reconstruct **who, authority, intent, cause, effect, and uncertainty** solely from stored evidence.

## 51. Common Misconceptions

**"Same correlation ID means causality."** No: correlation links observations; causality requires causal edges, workflow conditions, and evidence.

**"Trace ID always equals business operation ID."** No: one operation can span multiple traces and request attempts.

**"Having a traceparent means the caller is trusted."** No: trace headers propagate context, not authentication/authorization.

**"An unguessable correlation ID acts as an access token."** No: permissions must be checked independently.

**"W3C baggage can carry actor/role to skip PDP calls."** No: clients can forge baggage and metadata can leak downstream.

**"Put emails in every log to ease searching."** Exposes sensitive data across sinks; use internal references, policies, and minimization.

**"Minting a fresh event ID per redelivery is helpful."** It breaks logical event deduplication.

**"The same event ID should share the same attempt ID."** No: individual delivery/processing attempts must remain distinct.

**"A timeout means the external side effect failed."** No: it may have committed while the response was lost.

**"A SUCCESS log proves the transaction committed."** Logs may precede commits, be edited, or be lost.

**"Every trace exists in the observability backend."** Tracing commonly experiences sampling, dropped spans, or outages.

**"If no log is found, the event did not happen."** Insufficient; verify durable state and provider evidence.

**"Larger timestamp means the later event was caused by the earlier one."** Clock skew and concurrency invalidate this assumption.

**"A smaller Lamport timestamp proves A caused B."** Only the forward direction holds (if A caused B, logical time A < B); the converse is false.

**"A span tree represents all fan-in prerequisites."** Multi-parent business causality requires links or dependency records.

**"A causal ID in a payload proves the relationship."** Producers/callers can forge claims unless provenance is verified.

**"Outbox guarantees exactly-once event delivery."** Publishing may duplicate; consumers need deduplication.

**"Idempotency key deduplication replaces authorization."** No: known operations still require permission checks.

**"A signed webhook proves a new event for the right tenant."** Signatures do not replace event dedup, account mapping, or authorization.

**"Hash chains make all audit events truthful."** They help detect chain alterations when anchors are protected; they cannot prove producer honesty.

**"Audit events can be sampled like traces."** For policy-mandatory events, silent drops destroy accountability.

**"Keep all logs forever for investigations."** Increases privacy, storage, breach, and access risks; retain per purpose.

**"A correlation graph endpoint needs no limits since it is just metadata."** Graphs leak resources, relationships, and activity and invite DoS.

**"During DR failover, keeping the same trace ID is enough."** Operations, authority, event/causal state, and reconciliation matter far more.

## 52. Scenario Exercises

### Scenario A — One Click, Two Requests

Client calls `POST /refund`, gateway times out, client retries. Both requests have distinct `requestId`s.

*Prompt:* define `operationId`, idempotency key, trace IDs, and event IDs; explain when two refunds would genuinely happen.

### Scenario B — Correlation Poisoning

A tenant A actor sends `X-Correlation-ID` matching an important tenant B operation, then floods fake logs sharing that ID.

*Prompt:* design trust boundaries, namespaces, ID validation, and audit graph query authorization; prove tenant B never leaks.

### Scenario C — Webhook Lacking Original Trace

A provider reports `refund succeeded` via an asynchronous webhook carrying only merchant account/reference.

*Prompt:* link the webhook to the local operation authoritatively, separate external observations from internal causal links, and defend against duplicates and spoofed webhooks.

### Scenario D — Shipment Fan-In

Shipment requires three conditions: payment confirmed, stock reserved, risk approved. All three share a correlation ID, yet the risk event does not exist.

*Prompt:* explain why shipment must not proceed, and design suitable dependency state and span links.

### Scenario E — Outbox Crash

Service commits an operation then crashes before publishing; the publisher later emits twice after losing an ACK.

*Prompt:* design outbox/inbox, event IDs/attempt IDs, and evidence proving no duplicate effect occurred.

### Scenario F — Distributed Clocks

A logs `10:00:02`, B logs `10:00:01` when receiving A's event.

*Prompt:* identify true happens-before, clock skew's role, and when aggregate versions or logical clocks are required.

### Scenario G — Audit Graph Data Leak

A support agent may read ticket T1, yet querying the trace graph by correlation ID returns internal risk scores, payment notes, and other tenants' actions.

*Prompt:* design node/edge/field-level graph authorization and data minimization.

### Scenario H — Provider Timeout After Commit

Worker issues payment and times out. One log records "error"; provider reports "completed".

*Prompt:* separate transport outcome from business outcome, model UNKNOWN state and reconciliation, and write an incident causal timeline.

### Scenario I — Incomplete Sampled Traces

Traces are sampled at 1%, yet compliance requires full auditing of admin role grants.

*Prompt:* separate auditing from diagnostic tracing, propose a durable audit contract, and monitor gaps.

### Scenario J — Tamper-Evident Audit

A team builds a hash chain yet stores hashes and anchors in the same database editable by audit admins.

*Prompt:* explain limitations and propose protected checkpoints, key separation, and evidence verification.

### Scenario K — Queue Replay After Failover

Region B receives `E1` again after consumer A processed it before dying, while B's local inbox holds a stale snapshot.

*Prompt:* design operation state/idempotency and reconciliation, separating attempts from business effects.

### Scenario L — Saga Compensation

After payment reservation, inventory fails. The service issues a payment reversal and labels everything "transaction rolled back".

*Prompt:* design `compensates` links, new IDs, state machines, and truthful history.

### Scenario M — Baggage Carrying Tokens

An API places `Authorization` and email into trace baggage, propagating across three services and a third party.

*Prompt:* identify leakage boundaries, redaction policies, propagation allowlists, key rotation, and incident response.

### Scenario N — Causal Cycle

A buggy producer emits `E1 causedBy E2` and `E2 causedBy E1`; graph traversal loops infinitely.

*Prompt:* define graph constraints, cycle detection, max depth/node count, trusted sources, and invalid-data behavior.

### Scenario O — Role Revoked Between Attempts

Initial request was authorized to create an export; client retries after role revocation. Endpoint looks up cached response by correlation ID and returns the old signed URL.

*Prompt:* separate create/execute/read-result permissions, constrain capabilities and TTLs, and test preventing file leaks.

## 53. Correlation ID and Causality Review Checklist

1. Does every ID have a defined **meaning, scope, owner, and lifecycle**?
2. Is a fresh request ID minted for each inbound attempt?
3. Does business operation ID survive retries and failovers?
4. Are idempotency keys scoped by tenant/actor/action/resource and intent?
5. Does event ID remain unchanged across redeliveries of the same logical event?
6. Do attempt/delivery IDs distinguish each worker processing run?
7. Are correlation IDs separated from access permissions and operation authority?
8. Are internal IDs generated at trusted boundaries for untrusted clients?
9. Do external correlation headers enforce format/size limits and reject/strip CRLF/control characters?
10. Are users prevented from injecting external correlation IDs to expose another tenant's graphs?
11. Are W3C `traceparent`/`tracestate` parsed and validated per contract?
12. Does tracing propagation filter baggage to exclude tokens, PII, roles, and secrets?
13. Are trace/log export volumes and high-cardinality metadata bounded?
14. Do metrics avoid using unique request/correlation IDs as labels?
15. Do actor/tenant contexts come from authoritative authentication?
16. Does the PEP check action/resource/tenant independently of trace/correlation?
17. Does service-to-service context verify workload identity/trust boundaries?
18. Do event envelopes include `eventType`/`schemaVersion`, `eventId`, `causationId`, and operation links?
19. Is event producer identity verified rather than trusting self-asserted payload strings?
20. Do causal edges specify clear relation types and validate parent/child scope?
21. Does fan-in persist all prerequisites rather than relying on a single `parentSpanId`?
22. Is the business causal graph kept separate from the diagnostic span tree?
23. Are Span Links properly used for queues, async flows, and multiple upstream sources?
24. Do timestamps distinguish `occurredAt`/`receivedAt`/`ingestedAt` with clock-skew monitoring?
25. Are aggregate versions/sequences used wherever state requires ordering?
26. Do investigations avoid inferring causality solely from timestamps or matching correlations?
27. Do DB mutations and outbox events commit atomically in one transaction where required?
28. Do consumer inboxes deduplicate events while minting separate attempt IDs?
29. Are provider timeouts modeled as UNKNOWN rather than falsely marked FAILED?
30. Does webhook mapping verify signatures, provider accounts, references, and local state?
31. Are retries prevented from creating duplicate business operations just because `traceId`/`requestId` changed?
32. Do saga compensations receive new IDs and causal links without erasing original history?
33. Do audit events capture actor/action/resource/policy/outcome from trustworthy sources?
34. Are mandatory audits isolated from sampled tracing and best-effort logs?
35. Do log sinks and trace backends enforce data minimization, access control, and retention?
36. Do causal/audit graph APIs enforce object/tenant/field authorization?
37. Do graph traversals enforce max depth, node counts, deadlines, and cycle handling?
38. Are DB effective roles / append-only protections enforced to limit audit tampering?
39. Does tamper-evidence employ independently protected checkpoints/anchors where needed?
40. When logs are missing or sampled, do responders avoid assuming "the event never occurred"?
41. Does multi-region failover preserve operation/event provenance and reconciliation?
42. Are split-brain grant/revoke conflicts prevented from merging via wall-clock timestamps?
43. Is monitoring active for orphan events, missing causations, unexpected duplicate IDs, and audit gaps?
44. Are attempts per operation and UNKNOWN outcomes tracked?
45. Do tests inject crash-after-commit, duplicate delivery, and late webhooks?
46. Do negative tests verify trace header spoofing and log injection?
47. Are cross-tenant correlation/graph accesses tested, including ID collisions?
48. Are sampling, log sink outages, audit sink failures, and backup restores tested?
49. Do incident runbooks separate observed, inferred, and unknown facts?
50. Does the ADR document authority sources, causal contracts, retention, tradeoffs, and residual risks?

## 54. Key Takeaways

- **Correlation answers "which observations relate?"; causality answers "what produced or served as a prerequisite for what?"** They are distinct questions.
- **Request ID, trace ID, span ID, event ID, causation ID, operation ID, and idempotency key** require separate contracts; never overload one ID with every job.
- **W3C Trace Context** links spans, yet `traceparent`/`tracestate` headers and `baggage` **are neither identity, authority, nor proof of commit**.
- **One business operation can span multiple requests, traces, delivery attempts, and webhooks**; operation identity must survive retries and failover.
- **Event ID stays stable per logical event while attempt ID distinguishes each execution**, with causal links modeling inter-event relationships.
- **Fan-out/fan-in and sagas demand explicit causal graphs**, not merely a correlation label or parent span.
- **Timestamps do not prove causality.** Rely on causal links, versions, transactions, and authority, recognizing concurrent events.
- **Outbox/inbox preserve intent and deduplicate deliveries**, yet do not guarantee third-party effects execute exactly once.
- **Timeouts do not prove business failure.** Determine outcomes from authoritative operation/provider state, keeping UNKNOWN when proof is missing.
- **Operational traces may be sampled**, so mandatory audits require dedicated durability, integrity, permissions, and retention.
- **Hash chaining does not by itself prove events are genuine**; producer trust, protected anchors, permissions, and reconciliation govern evidence strength.
- **Correlation/causal metadata is itself an attack surface**: log injection, trace poisoning, cross-tenant leaks, graph query DoS, and PII exposure.
- **Accountability demands tracing who, action, resource, authority, intent, causal chain, committed state, and effect**, not merely grepping a matching ID string in logs.

When reviewing a design, ask: **"If two requests share an intent, an event redelivers three times, a provider commits right before timing out, and a standby region receives the webhook hours later, can the system prove who was authorized to do what, which attempt belongs to which operation, and which effect truly occurred?"** A strong answer relies on **role-specific identifiers, authoritative causal links, durable state, protected audits, and failure-window tests**—never just an `X-Correlation-ID` header.
