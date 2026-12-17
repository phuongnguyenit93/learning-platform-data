# Cross-Service Tracing and Auditing

A customer reports their order was refunded even though they never requested it. Operations finds three log lines: the API received a refund request, the payment service returned success, and a worker sent an email notification. Yet the logs do not reveal which session sent the request, which user the system verified, which service checked permissions, which messages were retried, or who actually approved the operation. All three services logged the same `requestId`, except that value was chosen by the client. The team cannot tell apart a legitimate operation, a forged request, or a replayed job.

This is the challenge of **cross-service tracing and auditing**: observing the execution path of a distributed operation while storing trustworthy evidence of security-relevant decisions and effects. A clean trace does not automatically yield valid audit records; an audit log with plenty of fields is equally useless if its origin can be spoofed or asynchronous steps are not correlated properly.

This lesson belongs to the **Case study service** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Through an order, payment, and refund scenario, learners apply **least privilege**, **secure defaults**, **defense in depth**, and **fail-secure error handling**, identify **trust boundaries**, reduce **attack surface**, and evaluate architectural decisions *prior to deployment*. The goal is not merely "having logging," but answering: **who requested it, which permissions were checked where, what did the system actually execute, is the evidence trustworthy, and who is permitted to read/modify/delete that evidence?**

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish distributed tracing, application logs, security audit events, business events, and metrics; understand the value and limits of each data type.
2. Map a request journey across gateways, APIs, internal services, queues, workers, databases, and external partners; locate trust boundaries and evidence generation points.
3. Design correlation/causation IDs, trace/span IDs, operation IDs, and idempotency keys with accurate semantics—never overloading one ID for all purposes.
4. Propagate trace context over HTTP/gRPC and messaging safely; never trust client-supplied `traceparent`, `baggage`, or self-claimed actor/tenant headers.
5. Define context-rich audit schemas ensuring identities and decisions are verified at authoritative points.
6. Choose storage, access controls, integrity, retention, reconciliation, and audit pipeline outage handling matched to impact.
7. Test retries, duplicate events, partial failures, out-of-order arrivals, log loss, clock skew, sensitive data exposure, and trace spoofing attacks.

## 2. Distinguishing traces, logs, metrics, and audits

A common design mistake is sharing a single event stream and assuming all needs are met. These five concepts serve distinct purposes:

| Type | Answers the question | Typical fields | Trust caveats to watch |
| --- | --- | --- | --- |
| **Distributed trace** | Which components did the request traverse, and where was time spent? | `trace_id`, `span_id`, `parent_span_id`, service, latency, error | May be sampled, lose spans, or carry untrusted context |
| **Application log** | Which status/error did a component emit? | timestamp, service, level, message, request ID | App code or libraries can emit arbitrary strings |
| **Metric** | How are errors, latency, throughput, or deny rates changing? | counters, histograms, low-cardinality labels | Aggregated counts do not prove individual operations |
| **Security audit event** | Who performed/requested which action, on which resource, with what decision and outcome? | actor, action, resource, outcome, policy, producer identity, operation ID | Must authenticate source, protect integrity, and govern evidence lifecycle |
| **Business event** | How did domain state transition? | `order.paid`, `refund.approved`, aggregate version | Does not by itself prove who was permitted to mutate state |

For example, a span `payment.refund` ending with `status=OK` shows only that the instrumented call finished. It **proves neither** that the user held refund permissions nor that a transaction committed. A `refund.authorized` audit event requires a trusted authorization decision and verified subject at the right moment, while `refund.executed` must reflect **confirmed effects**, not merely a request sent toward a provider.

### 2.1. Traces aid pathfinding; audits serve as evidence

Traces excel at finding spans, failures, and call paths during debugging. Audits establish that mandatory security actions and conditions actually occurred. Both can link via `operation_id` and `trace_id`, yet must not be conflated: traces normally use sampling and shorter retention, whereas audits demand durable writes, strict access control, and stronger origin verification.

### 2.2. Do not make audits "dump every log"

Sending entire HTTP bodies, headers, SQL statements, and provider replies into audits inflates costs and creates a PII/secret treasure trove. Audits need **semantic events with stable schemas** capturing critical security actions; debug logs only supplement where permitted.

## 3. Defining requirements and security invariants before adding SDKs

Deciding "let's install OpenTelemetry and log JSON" is merely tooling. First, write **security invariants**:

```text
INV-01. Every refund action has verified actor and authority evidence.
INV-02. No service may use a client-supplied traceId or userId as
        proof of authentication or authorization.
INV-03. Every critical ALLOW/DENY decision binds action, resource,
        policy/version, principal, and enforcement point.
INV-04. "refund.executed" events are emitted only after the effect
        commits or receives authoritative provider confirmation per contract.
INV-05. Retries/duplicate messages never create two refunds or
        two business audit events counted as separate operations.
INV-06. A compromised workload cannot delete/edit stored audits
        or grant read access to another tenant's audits.
INV-07. Never emit access tokens, card numbers, private keys, or
        out-of-scope customer payloads into traces, logs, or audits.
INV-08. When mandatory audits cannot be persisted durably, high-privilege
        operations must not proceed via an arbitrary fail-open branch.
INV-09. Async steps remain traceable even when outside the original trace
        or when messages arrive late, duplicated, or out of order.
INV-10. When tracing has gaps, investigation findings must explicitly state
        missing evidence rather than inferring from absent logs.
```

Depending on business rules, further invariants may require zero-loss audit persistence, bounded audit ingestion SLOs, or halting sensitive operations when collectors go down. Separate **hard commitments** from best-effort targets and document allowed behavior when evidence is missing.

## 4. Trust boundaries in the refund case study

Consider a multi-tenant commerce platform:

- Users or support agents call `POST /refunds` from clients.
- API gateway authenticates tokens and forwards requests to Refund API.
- Refund service checks permissions on order, tenant, amount, limits, and approvals.
- Payment adapter calls an external provider; the provider may time out even after processing the request.
- Refund service publishes events to a queue; notification workers send emails and accounting workers update ledgers.
- Audit service ingests records from enforcement points; trace collectors assemble call graphs.

```mermaid
flowchart LR
    C[Untrusted client] --> G[Gateway]
    G --> R[Refund API / PEP]
    R --> AZ[AuthZ decision service]
    R --> DB[(Refund DB + Outbox)]
    R --> PA[Payment adapter]
    PA --> EXT[External provider]
    DB --> Q[(Event broker)]
    Q --> AC[Accounting worker]
    Q --> NO[Notification worker]
    G --> TR[(Trace pipeline)]
    R --> TR
    PA --> TR
    AC --> TR
    NO --> TR
    AZ --> AU[(Independent audit pipeline)]
    R --> AU
    PA --> AU
    AC --> AU
```

Boundaries to document explicitly:

| Boundary | Data crossing | What must be verified |
| --- | --- | --- |
| Client → gateway | Tokens, requests, client-supplied trace context | Authenticate identity independently; treat trace context only as an observation hint |
| Gateway → Refund API | Identity context, resource/action, correlation | Trust identity only over protected channels and contracts |
| Refund API → PDP/DB | Permissions, tenant, order, refund status | Decisions from authoritative points and accurate commit behavior |
| Refund API → provider | Refund reference, idempotency key, amount | Verified outcome; timeout does not equal failure |
| DB/outbox → broker | Business events, aggregate version, causation | Authenticate producer; handle duplicates and late arrivals |
| Broker → worker | Messages, identities, request/operation refs | Worker checks provenance, scope, permissions, and task state |
| Service → trace collector | Span attributes and links | Free of secrets; never trust trace context as proof |
| Service/authority → audit sink | Normalized sensitive events | Authenticate producer, integrity, write/read rights, and retention |

Never treat the internal network as an automatic trust boundary. Workers or services can be compromised, containers misconfigured, and headers forwarded across hops might have originated from the client. Reviews must establish **who verifies each value**, **at which hop**, and **which service enforces authorization**.

## 5. IDs you need — and IDs that are not identities

Systems easily mix up `requestId`, `traceId`, `operationId`, and `idempotencyKey` because all look like random strings.

| Identifier | Purpose | Scope | Caveats |
| --- | --- | --- | --- |
| `trace_id` | Groups spans of a trace | Instrumented execution path | Not an actor or authorization proof |
| `span_id` | Identifies one instrumented step | Single span | Can be dropped by sampling |
| `parent_span_id` | Expresses parent–child call relationship | Same trace graph | Async flows may require span links instead |
| `correlation_id` | Finds logs/audits for a workflow | Per contract: request or workflow | May use a server-issued ID independent of traces |
| `operation_id` | Uniquely identifies a business action | Single refund/export/transfer | Issued/managed by an authoritative source |
| `causation_id` | Points to the event/command causing a downstream event | Links async events | Does not prove the causing event was valid |
| `event_id` | Deduplicates an emitted event | Producer-generated event | Requires consistent uniqueness contracts |
| `idempotency_key` | Identifies retries of the same business request | Scoped to principal, operation, resource | Not a bearer credential; never bypasses auth |
| `actor_id` | Authenticated subject per identity system | Verified user/workload | Never extract from trace `baggage` or client headers |
| `policy_version` | Rule version used at decision time | PDP/PEP | May also need separate resource permission versions |

### 5.1. Example: one action spanning two traces

A user submits a refund; the HTTP request flows under trace `T1`. The payment provider times out; the system creates a reconciliation job, and the next day a worker executes under trace `T2`. Two distinct traces share **one** `operation_id` and `refund_id`. Investigating only by `trace_id=T1` misses the completion step in `T2`. Hence business/audit correlation must not depend solely on keeping one trace alive across hours.

### 5.2. Generating IDs from trusted sources

APIs may accept a client-supplied `X-Request-ID` for troubleshooting correlation, provided length, character set, cardinality, and spoofing are bounded. For sensitive operations, issue a server-side ID with uniqueness and scoping rules, linking to the client-supplied ID if useful. IDs are not authentication credentials: **knowing or guessing an ID confers zero right to read related audits**.

## 6. Distributed tracing: spans, context, and links

A trace consists of **spans** describing structured durations and operations. Each span holds context and may carry attributes, events, error statuses, or links to other spans.

Synchronous HTTP calls typically form parent–child trees:

```text
Trace T1
  gateway HTTP POST /refunds
    refund-api: validate request
      authz-service: evaluate refund permission
      refund-db: create pending refund
      payment-adapter: call provider
        provider HTTP request
```

For queues and retries, a consumer may use **span links** back to the producer's context rather than forcing a single parent. For example, a batch processing 50 queued messages cannot treat all 50 as sharing "one parent request" if their business operations are independent.

### 6.1. Cross-service context propagation

Ecosystems use propagation standards such as W3C Trace Context (`traceparent` and `tracestate`). A **syntactically valid** `traceparent` aids telemetry correlation; it proves neither actor, provenance, nor authorization. Services must **authenticate callers separately** and never let security decisions depend on trace IDs.

External context need not pass unchanged across every boundary. At untrusted ingress, validate syntax/size, strip invalid fields, constrain `tracestate`, start fresh trace contexts per policy, and link external references safely without letting clients dictate sampling or inject sensitive metadata.

### 6.2. Keeping personal data out of span attributes

Useful attributes: `service.name`, operation class, HTTP route template, status class, dependency class, latency, outcome, error code, and request correlation. Avoid storing URLs with query-string tokens, request bodies, emails, phone numbers, cookies, `Authorization` headers, or financial payloads. When tenant/user references are needed for correlation, prefer pseudonymous or internal IDs under clear access controls, never exposing them in public metric labels.

## 7. Protecting trace context from spoofing and abuse

Headers like `traceparent`, `tracestate`, `baggage`, `X-Request-ID`, and `X-User-Id` flow through proxies, SDKs, and libraries. External callers can set them in many setups. Therefore:

1. **Never treat trace context as identity.** Authorization relies strictly on verified authn/authz.
2. **Validate formats and sizes.** Reject oversized values, invalid characters, or excessive baggage entries.
3. **Never let clients control trace sampling freely.** Untrusted sampled flags must not blow out telemetry budgets or leak data.
4. **Restrict propagated fields.** Never push `user_role=admin`, tokens, or sensitive data into baggage.
5. **Create/normalize context at ingress.** Accept bounded correlation or mint fresh server traces at the edge, preserving external correlation safely without elevating trust.
6. **Prevent log injection.** Encode client inputs per output format so callers cannot forge log lines or break JSON structure.
7. **Control access to trace UIs.** Holding a trace ID must not let anyone view another customer's spans.

### 7.1. Design flaw example

```text
Client sends:
  X-User-Id: system-admin
  X-Tenant-Id: tenant_B
  traceparent: <client-chosen string>

Downstream service:
  actor = request.headers["X-User-Id"]   # wrong
  audit(actor, action, result)
```

Here, tracing merely links calls; it offers zero protection against **spoofing actors in audit logs**. Derive actors from verified tokens/sessions or workload identities, passing authorization context over protected internal channels verifiable by the receiving service.

## 8. Security audits must originate from authoritative points

An audit event has value only when an **authoritative component** records a real decision or committed effect:

- PDP/PEP records `allow/deny/unknown` for actor, action, resource, and policy version.
- Business services distinguish commands **accepted** from **committed**; never blur these states.
- Payment adapters record outbound provider calls and reconciled outcomes; never claim refund success simply because a packet left the host.
- Databases/control planes emit separate audits for permission, schema, or secret changes.
- Workers record message receipt, provenance checks, deduplication, processing, and published outputs.

Never rely solely on a client-side `audit("refund successful")` or exclusively on a worker with unrestricted write rights. A compromised worker can emit fake audits or drop logs altogether. Verify effects at target systems, audit across independent boundaries, and reconcile states where needed.

### 8.1. Two event groups to separate

**Decision events** describe authorization, quota, or policy evaluations before an action. **State-change events** record committed effects. An `ALLOW` may still fail downstream; a `DENY` must produce zero side effects. Never infer from one event's presence that the other occurred.

## 9. Audit schemas binding actor, action, resource, and outcome

Sample refund audit event:

```json
{
  "schema_version": 2,
  "event_id": "evt_9c71",
  "event_type": "refund.authorization_decision",
  "occurred_at": "2026-12-03T08:20:15Z",
  "producer_service": "refund-api",
  "verified_producer_identity": "workload-refund-api",
  "operation_id": "refund_op_302",
  "correlation_id": "corr_483",
  "trace_id": "8cce3259b7f1483bb3e2dbfd39dd49d3",
  "actor": {
    "type": "user",
    "reference": "actor_ref_17",
    "assurance": "verified_session"
  },
  "action": "refund.create",
  "resource": {
    "type": "order",
    "reference": "order_ref_82",
    "tenant_reference": "tenant_ref_4"
  },
  "decision": "deny",
  "reason_code": "ROLE_NOT_ALLOWED",
  "policy_version": "refund-policy-12",
  "outcome": "not_executed",
  "request_reference": "req_450",
  "source_region": "region-a"
}
```

This schema is illustrative, not live data. `verified_producer_identity` should be attested by the collector or transport channel, never trusted from a JSON field set by the producer. Actor/tenant/resource references may still constitute personal or sensitive data requiring matching controls.

### 9.1. Essential fields by category

| Category | Typically needed fields | Notes |
| --- | --- | --- |
| Event identification | `event_id`, type, schema, version | Preserve uniqueness and dedup rules |
| Subject | Verified actor, actor type, delegation | Separate end user from executing workload |
| Target | Resource class, reference, trusted tenant | Avoid logging full sensitive contents |
| Action | Business action, valid purpose, outcome | Standardize `requested/allowed/committed/failed` |
| Policy | Decision, reason, policy/authz version | `UNKNOWN` differs from `DENY` |
| Linkage | Operation, correlation, causation, trace | IDs are not proof of identity |
| Context | Timestamp, region, service, deploy version | Keep clock skew and collector lag separate |
| Evidence integrity | Channel-verified producer identity, integrity metadata | Never trust self-claimed JSON alone |

### 9.2. Watch "final actors" and delegation

Across user → API → worker, the business actor is the initiating user, while the **service principal** is the executing workload. Audits should distinguish `initiated_by` and `executed_by`, adding `on_behalf_of` or `delegation` where applicable. A worker must never pick a username itself and claim that user issued the command; require authenticated job/message provenance, scope, expiration, and server-side task records.

## 10. Audit events across HTTP and RPC: propagate context, not blind trust

When API A calls service B, tracing libraries may forward trace context automatically. Authentication and authorization contexts obey stricter rules:

```mermaid
sequenceDiagram
    participant U as User
    participant G as Gateway
    participant R as Refund API
    participant Z as AuthZ
    participant P as Payment service
    participant AU as Audit sink
    U->>G: POST refund, client headers
    G->>G: Authenticate, build trusted context
    G->>R: Request + trace context + verified identity
    R->>Z: Actor, action, order, tenant
    Z-->>R: DENY/ALLOW and policy version
    R->>AU: Audit decision with authenticated origin
    R->>P: Call only if ALLOW and business rules hold
    P->>P: Verify caller workload and command scope
    P->>AU: Audit effect at point of execution
```

Components may use **service-to-service authentication** or contracted token exchange/delegation; avoid forwarding raw user access tokens across every service merely for tracing convenience. Each receiving service validates exact audience and scope, defines how far it trusts the gateway, and enforces authoritative permissions at the effect boundary.

### 10.1. When only the gateway checks permissions and backends trust blindly

An architecture placing PEPs only at the gateway leaves requests exposed via queues, crons, direct service calls, or internal admin routes. Traces may reveal the path taken, yet **cannot block** bypasses. Reviews must enumerate all entry points and verify backend enforcement proportional to impact.

### 10.2. Provenance of audited fields

If the gateway packages signed or channel-authenticated context, receiving services may consume it within defined bounds. Meanwhile, client-supplied `requester_id`, `baggage`, `traceparent`, or `X-Acting-As` from the Internet remain untrusted. Anyone inspecting an audit event must know **which verification step established the actor**, not just see an ID-like string.

## 11. Asynchronous tracing: queues, outboxes, inboxes, and span links

After Refund API persists `pending`, it emits events for accounting and notification. Messages can duplicate, arrive late, arrive out of order, or sit unprocessed for hours.

### 11.1. Illustrative async flow

```mermaid
sequenceDiagram
    participant R as Refund service
    participant DB as DB + Outbox
    participant B as Broker
    participant W as Accounting worker
    participant A as Audit authority
    R->>DB: Commit refund.pending and outbox event v1
    DB-->>R: Transaction committed
    R->>A: Audit command accepted / committed
    DB->>B: Publisher sends refund.pending v1
    B->>W: Message m1 (with causation + trace context)
    W->>W: Verify consumer context, dedup, check state
    W->>A: Audit event consumed / processed
    B->>W: Retry message m1
    W->>W: Detect duplicate, skip repeated business effect
    W->>A: Audit duplicate if policy requires
```

A **transactional outbox** writes business mutations and publication intents in one database transaction. It does not guarantee end-to-end exactly-once execution: brokers still redeliver, so consumers need idempotency/inboxes and version checks. Audits must distinguish committed changes from "requested" intents.

### 11.2. Event envelope for correlation

```json
{
  "event_id": "evt_447",
  "event_type": "refund.approved",
  "aggregate_id": "refund_ref_302",
  "aggregate_version": 3,
  "operation_id": "refund_op_302",
  "causation_id": "cmd_refund_302",
  "correlation_id": "corr_483",
  "producer": "refund-service",
  "occurred_at": "2026-12-03T08:22:40Z",
  "schema_version": 1,
  "trace_context": {
    "traceparent": "00-8cce3259b7f1483bb3e2dbfd39dd49d3-4d3a9cf12af870de-01"
  },
  "payload": {
    "refund_ref": "refund_ref_302",
    "status": "approved"
  }
}
```

Never treat self-declared `producer` as verified identity. Brokers and consumers should verify publishing principals, signatures/channels per design, schemas, source queues, and message scopes. `trace_context` builds spans/links—it grants zero data access.

### 11.3. When traces break across delays

If a message sits in a dead-letter queue and replays hours later, stretching one parent span across the entire wait rarely reflects real execution. Start a new processing span and **link** back to the producer or originating event context using `operation_id`, `event_id`, and `causation_id`. This keeps traces useful without forcing misleading parent–child timing relationships.

## 12. Retries, idempotency, and interpreting audit counts accurately

When a refund request retries, three distinct things can multiply:

1. Multiple HTTP attempts for **one** operation.
2. Multiple deliveries of **one** business event.
3. One actual charge/refund at the provider, even if the caller hit a timeout.

If audits simply count `POST` calls or `payment.refund` spans, forensic reports will misstate refund totals. Separate:

| Event | Semantics | Can it repeat? |
| --- | --- | --- |
| `refund.request_received` | Server received an attempt | Yes, one operation can have multiple attempts |
| `refund.authorization_decision` | Permission decision at a point in time | May repeat on retries/rechecks; preserve version |
| `refund.operation_created` | Business operation created once | Guarded by idempotency and unique constraints |
| `refund.provider_attempted` | One outbound provider call started | May repeat; track distinct attempt IDs |
| `refund.provider_confirmed` | Provider confirmed outcome per contract | Same outcome may arrive repeatedly; dedup per provider/operation |
| `refund.committed` | Authoritative state finalized | Must match state machine |
| `refund.notification_sent` | Notification sent or accepted by provider | Does not prove customer read it |

### 12.1. Idempotency keys do not replace authorization

Clients may send `Idempotency-Key`, yet servers must bind it to actor/tenant/operation and request fingerprint per policy. If an attacker guesses someone else's key, they **must never** view cached results or hijack privileges. Traces and audits link attempts to operations without treating keys as bearer credentials.

### 12.2. Never fake "exactly once" via logs

At-least-once pipelines deliver duplicate events; audit storage needs uniqueness rules and semantic deduplication. Keep individual *attempt* records for diagnostics, yet report "successful refunds" strictly by committed/provider-confirmed operations—never by raw collector message count.

### 12.3. `UNKNOWN` state after provider timeouts

A payment provider may complete a refund right before the network drops. Never audit `refund.failed` definitively on a timeout; emit `provider_result_unknown` and reconcile via authoritative provider status APIs or webhooks per contract. Retrying without provider-side idempotency risks double-refunding. Security and integrity depend on authoritative status checks, not an `ERROR` span on one attempt.

## 13. Time accuracy: occurred, recorded, and ingested

During multi-region investigations, timestamps diverge due to clock skew, queue delays, and retries.

| Timestamp | Meaning | Guidance |
| --- | --- | --- |
| `occurred_at` | When producer observed the event/effect | Reference ordering only; know clock source |
| `committed_at` | When authoritative store committed, if supported | Useful for business state |
| `published_at` | When event published to broker | Measures outbox lag |
| `consumed_at` | When consumer received/applied | Measures delivery lag |
| `ingested_at` | When audit/trace sink persisted | Never substitutes for business event time |
| `sequence` / `version` | Per-aggregate order from authoritative store | More reliable than raw timestamps for out-of-order resolution |

Never sort two events across two machines by timestamp alone and declare absolute global order without synchronized clock and ordering guarantees. Use `aggregate_version`, commit order, causal links, and correlation/causation IDs to reconstruct timelines; state uncertainties explicitly if order remains ambiguous.

### 13.1. Audit timestamps are a trust boundary too

A worker can self-report `occurred_at` inside a payload, yet collectors should not accept it as authoritative time when strong evidence is needed. Store both producer-reported time and collector-ingested time, flag large skews, and combine with business store sequences. A late-arriving log does not mean the action occurred after earlier-ingested logs.

## 14. Sampling: traces may drop, audits need a dedicated contract

Tracing routinely samples traffic to manage volume, cost, and data exposure:

- **Head sampling:** decides whether to sample when a trace begins.
- **Tail sampling:** selects traces by outcome/latency/errors after observing spans.
- **Attribute-based sampling:** prioritizes key operation classes per rules.

Because of sampling, **absence of a trace never proves a request did not happen**. Tail samplers can also drop partial spans under delay, collector faults, or split pipelines.

Security audits include **mandatory retention events** dictated by organizational policy and impact. Never apply distributed trace sampling by default to `permission.changed`, `refund.approved`, `secret.accessed`, or other evidentiary events. Separate pipelines, capacity, schemas, and retention instead.

### 14.1. Correlating without relying on 100% span retention

Audit events can include `trace_id` when available, yet must always carry `operation_id` and unique event IDs so investigations succeed even when traces are sampled out. Missing `trace_id` in an async hop or uninstrumented agent must never erase business accountability.

## 15. Protecting audit integrity and accountability

An actor permitted to modify business data must not simultaneously hold permission to **erase evidence** of those changes. Compromised workloads can tamper with local logs, delete files, or emit forged events; trustworthy audits require controls outside the workload itself.

### 15.1. Applicable defensive layers

1. **Source identity:** collectors authenticate producers via workload identity, mTLS, or equivalents, checking which event types each publisher may emit.
2. **Restricted write rights:** producers hold append/submit rights only—never query or delete rights across the audit store.
3. **Protected channels:** authenticate sinks, encrypt in transit, and restrict allowed target endpoints.
4. **Durable storage, tamper-resistant access:** separate accounts/projects, independent admins, retention locks, or WORM/immutable storage where required.
5. **Integrity:** hash chaining, batch sealing/signatures, checksums, and independent anchor records can detect post-sealing edits depending on capability and threat model.
6. **Reconciliation:** cross-check audits against transaction logs, outboxes, control-plane logs, and expected counts; alert on gaps.
7. **Key and owner governance:** signing keys must be protected, rotated, and kept out of the audited workloads themselves.

**Critical:** hash chains or signatures **do not guarantee all real events were emitted**, nor do they stop a compromised actor from emitting validly signed fake events. They detect post-seal tampering/deletions; pair them with origin authentication, reconciliation, and creation controls for stronger assurance.

### 15.2. Environment separation and blast radius

Production audit stores must not share write/delete credentials with business services or staging environments. Investigator read access must be scoped by role, incident, tenant/data scope, and time bounds. Engineers viewing operational error traces should not automatically read all customer or token-adjacent audits.

### 15.3. Tamper-evident vs. tamper-proof

State capabilities accurately: "edits after sealing and anchoring in an isolated zone are detectable," rather than claiming "nobody can modify audits." Root/admins controlling both storage and KMS still pose threats; analyze who can alter retention policies, delete keys, shorten retention, or disable collectors.

## 16. Audit ingestion: ensuring durability and reconciliation

Sending audits over best-effort HTTP after business mutations creates a crash window: DB commits before the process crashes prior to sending the audit. Conversely, logging "committed" before DB commit creates false evidence.

### 16.1. Transaction-backed design

Where databases support it, write an **audit/outbox record inside the same transaction** as critical mutations, then let a publisher deliver it to the audit sink. Committed changes thus carry durable source records for retry. However:

- Not all actions live in one DB; external providers and control planes need separate mechanisms.
- Outboxes do not make collector delivery instant; monitor retries, dedup, lag alerts, and reconciliation.
- Source DBs and outboxes can be compromised; ship copies outside app control as promptly as possible.
- Events must state exact phases: `requested`, `authorized`, `committed`, `confirmed`, `failed`, `unknown`.

### 16.2. Transaction and event example

```text
begin transaction
    assert refundable(order, amount)
    assert current_authorization(actor, action, order) == ALLOW
    insert refund(id=R, status=PENDING, operation_id=O)
    insert audit_outbox(
        event_id=E,
        event_type="refund.operation_created",
        operation_id=O,
        actor_ref=verified_actor,
        decision_policy_version=V,
        resource_ref=order.id
    )
commit transaction

outbox_publisher:
    publish E with idempotent retry
    mark delivered only after acknowledgement as designed
```

This is a logical model, not runnable transaction syntax. If `assert current_authorization` and the write span separate services/DBs, TOCTOU remains; mitigate with version contracts, commit-time rechecks, or equivalent guards. Audit outboxes prove **what committed to the source DB**, not that the external provider completed the refund.

### 16.3. Backpressure and Dead Letter Queues

Overloaded collectors can drop events or bottleneck services. Enforce queue bounds, retry budgets, tightly restricted DLQs, event-age alerts, controlled replays, and retention policies. Never dump sensitive event payloads into raw debug logs to "avoid dropping them."

## 17. When the audit pipeline fails: fail secure by impact

When sensitive operations **require durable evidence**, skipping audits on collector timeouts violates invariants. Yet crashing the whole application on every collector blip may also be disproportionate. Classify by action:

| Action | When audit sink is unavailable | Appropriate design behavior |
| --- | --- | --- |
| Read public content | No mandatory security audit required | Keep serving; best-effort telemetry |
| Consecutive failed logins | Abuse signals needed | Rate-limit, buffer safely per policy, and alert |
| Change admin/ACL roles | Audit may be mandatory | Commit only via verified durable local receipt/outbox, or defer/deny |
| High-value refund | Needs decision and effect trail | Use durable transaction+outbox or halt when guarantees fail |
| Low-sensitivity notification job | Lower audit/biz log priority | Bounded retries, never widen privileges |
| Emergency credential revocation | Must stop threat rapidly | Never delay urgent revocations for collector outage; use approved backup evidence channel |

### 17.1. Fail secure does not mean "skip revoking without audit"

When locking down a compromised account or rotating an exposed secret, stopping active harm **takes priority** over waiting for collector recovery. Use an approved alternate durable evidence path or authoritative source log, then reconcile afterward. Pre-approve this in runbooks based on risk.

### 17.2. Three clear states

```text
AUDIT_PERSISTED = Durably stored per system commitment.
AUDIT_PENDING   = Durable source record exists, awaiting delivery.
AUDIT_UNKNOWN   = Unable to verify required evidence was saved.
```

`logger.info()` returning without error does not equal `AUDIT_PERSISTED`. High-privilege release gates must rely on verifiable persistence states and invariants rather than assuming "sent request = safely stored."

## 18. Protecting sensitive data in traces, logs, and audits

Telemetry becomes a **data replica**: it acquires storage sinks, administrators, retention schedules, processing environments, export capabilities, and breach risks. Auto-capturing full HTTP request/response bodies on payment APIs can mirror tokens and PII into an observability store wider-open than the database.

### 18.1. Minimal fields per purpose

| Data | Include in traces? | Include in audits? | Guidance |
| --- | --- | --- | --- |
| `trace_id`, `span_id` | Yes | May link | Never treat as secret or auth proof |
| Route template, status class, latency | Yes | Optional | Avoid full URLs carrying query tokens |
| API keys, cookies, bearer tokens, private keys | No | No | Record event type, never secret values |
| Card numbers / payment details | No | Usually raw content unneeded | Use minimized transaction references |
| Actor/resource/tenant references | Per policy and need | Usually needed under access control | Pseudonymize/minimize, control reader access and retention |
| Authorization decision, policy version | Allowed as technical span event | Usually required for security audits | Trusted origin, never client-supplied |
| HTTP bodies, SQL params, full messages | Not by default | Not by default | Watch PII and cross-tenant data |
| Error stack traces | Filtered when needed | Usually reason codes suffice | Stacks can expose secrets and runtime data |
| Source IP/device | Per purpose and policy | When suitable for forensics | Often personal data requiring scoped retention/roles |

**Collector-side redaction** is a helpful backstop, not a substitute for **omitting secrets at the source**. Once an agent ships a token over the wire or writes it to local disk, downstream scrubbing cannot erase prior copies.

### 18.2. Check three frequently forgotten leak points

1. **HTTP client auto-logging/exceptions:** can print full URLs with token query params, headers, or sensitive response bodies.
2. **Message tracing instrumentation:** can serialize whole queue payloads containing emails, password-reset tokens, or customer records.
3. **Baggage and metric labels:** fields like `userId` or email propagate across every service or cause massive metric cardinality.

### 18.3. Retention and deletion

Do not apply identical retention across all telemetry. Technical traces typically expire far sooner than security audits kept per organizational policy, while incident forensics may require legal holds or deletion locks. Clarify data classifications, storage locations, reader permissions, retention periods, deletion processes, backups, and third-party transfers rather than picking arbitrary windows.

## 19. Least privilege for observability systems

A service permitted to **emit spans** must not automatically read traces across all tenants. A worker allowed to **submit audits** must not delete past records. An operator inspecting latency metrics need not search events exposing sensitive actors and resources.

### 19.1. Example permission matrix

| Subject | Traces | Security audits | Pipeline admin |
| --- | --- | --- | --- |
| API workload | Emit filtered spans/metrics | Submit permitted event types | Cannot edit retention or delete |
| Payment adapter | Emit own spans | Submit scoped decisions/effects | Cannot read all tenant audits |
| Security analyst | View case-scoped data with approval | Query approved events | Cannot arbitrarily delete/edit records |
| SRE on-call | View minimized operational telemetry | Narrow incident-scoped audit access when granted | Change operational configs within bounds |
| Audit custodian | Per oversight duties | Controlled storage/retention management | Separate duties from producers where feasible |
| CI/build worker | Emit build-specific telemetry | Zero production audit permissions | Zero audit admin secrets |

"Encrypting logs at rest" does not replace authorization: any user or workload holding decryption privileges can still read out-of-scope records. Audit inherited permissions, cloud admin roles, exports/downloads, snapshots, and backups.

### 19.2. Tenant separation in search portals

An audit portal offering `GET /audit?tenant=B` relying solely on query parameters creates IDOR/BOLA. Derive authorized tenants from authenticated context, enforce actor/action/resource checks on the backend, and guard pagination, counts, autocomplete, filters, and bulk exports against cross-tenant metadata leaks.

### 19.3. Separating write and read privileges

Producers may need only **append** rights to a dedicated stream/queue, while readers receive case-scoped search rights. Privileges to alter retention policies, delete storage, rotate KMS keys, or disable collectors carry far greater risk than viewing latency charts; enforce separate authz and independent audits on the observability control plane itself.

## 20. Reducing attack surface of collectors and agents

Trace exporters, logging agents, and audit collectors are **privileged dependencies** touching data from many services. A node-level agent can observe logs, environments, or sockets across workloads if overly permissive. Designs must clarify:

- Which collectors accept traffic from production, staging, and the Internet?
- How are producers authenticated, and are they prevented from emitting arbitrary event types?
- Are payloads, queues, memory, cardinality, and ingest rates bounded against telemetry floods?
- Are disallowed fields guaranteed stripped/blocked prior to third-party vendor export?
- Where can the collector reach over the network—can it query cloud metadata, read secrets, or access host files?
- How are agent updates, exporter plugins, and remote configs authorized and verified?
- If a collector is compromised, can its credentials edit/delete audits or pivot into production?

In secure architectures, collectors run under scoped workload identities and tight network rules, holding zero business DB keys or unrelated cloud admin credentials. Trace pipelines prioritize availability and sampling; audit pipelines use distinct storage, permissions, and lifecycles rather than collapsing everything into one overly privileged sink.

### 20.1. Telemetry floods and denial of service

Attackers can force error spans/logs per bad request, send oversized trace baggage, or trigger exception storms. If each failure logs kilobytes, telemetry consumes heavy CPU, network, and storage, degrading primary services. Mitigate with input bounds, controlled trace sampling, dropping high-cardinality fields, collector quotas/queues, bounded retries, and prioritizing mandatory audit events.

**Never** randomly sample away mandatory security audits just to cut costs during an active attack; design capacity and prioritized fallbacks instead.

## 21. End-to-end case study: investigating a suspicious refund

### 21.1. Context

Tenant A operates a store with two roles: `support_agent` (views orders) and `finance_approver` (approves refunds above thresholds). A refund flows from API through approval, provider call, webhook, and accounting events across services with distinct privileges and a message broker.

During an incident, order `O-42` appears refunded twice according to the customer. Trace dashboards show one successful Refund API call, while worker logs show two `refund.completed` entries. The team must determine:

1. Who initiated the request, and which source verified their identity?
2. Were there genuinely two operations or one retried operation?
3. Was proper approval recorded for that amount?
4. Did the provider confirm one or two live transactions?
5. Which workers processed which events, what duplicated, and what committed?
6. Which evidence is authoritative, and which steps remain `UNKNOWN`?

### 21.2. Hypothetical trace/audit sequence

| Relative time | Component | Record / observation | Correct interpretation |
| --- | --- | --- | --- |
| T0 | Gateway | `req_11`, trace T1, actor A authenticated | One attempt with verified identity |
| T1 | Refund API | `operation_ref_7`, `authz=ALLOW`, policy v12 | Conditional authorization decision at T1 |
| T2 | Database | `refund.pending` and outbox event E1 commit | Operation durably recorded; provider refund still unconfirmed |
| T3 | Payment adapter | Attempt P1 times out | Provider outcome unknown; not proven failed |
| T4 | Reconciliation worker | Trace T2, linked to E1 and `operation_ref_7` | Separate trace for the same operation |
| T5 | Provider | Sends confirmation webhook for provider tx X | Requires source verification and webhook dedup |
| T6 | Broker | `refund.confirmed` event E2 delivered twice | Two deliveries do not equal two refunds |
| T7 | Accounting worker | Applies E2 once, ignores second as duplicate | Likely single ledger entry if idempotent |
| T8 | Audit sink | Stores decision, commit, provider-confirmed, worker-applied | Reconcilable via operation and event IDs |

If the provider reports **two distinct transaction IDs**, evidence points to two financial charges requiring immediate investigation. Two spans or two E2 deliveries carrying the same ID do not prove two refunds occurred. Always ground conclusions in authoritative state and evidence.

### 21.3. Correlation graph

```mermaid
flowchart LR
    OP[Operation R7] --> T1[Trace T1: HTTP API]
    OP --> T2[Trace T2: reconciliation worker]
    OP --> E1[Outbox event E1]
    E1 --> E2[Confirmed event E2]
    E2 --> D1[Delivery attempt 1]
    E2 --> D2[Delivery attempt 2]
    OP --> P1[Provider attempt P1]
    OP --> TX[Provider transaction X]
    T1 -.context link.-> T2
    D1 --> AP[Accounting applied E2]
    D2 --> DD[Duplicate ignored]
```

This model separates **causality** from **delivery/log counts**, preventing incident reports from inflating completed business actions from retry or log counts.

### 21.4. Layered investigation workflow

```text
1. From operation_id: locate refund origin and authoritative DB state.
2. From decision audits: verify authenticated actor, action, resource,
   tenant, policy, and required approval level.
3. From trace IDs: inspect request hops, timeouts, retries, and latency.
4. From event/causation IDs: trace source messages, duplicates, gaps, and workers.
5. From provider references: reconcile completed provider transactions.
6. From storage/audit ingest: confirm which evidence persisted durably.
7. Explicitly note missing evidence and next investigative steps.
```

Even if trace T1 was dropped by sampling, `operation_id` and decision/commit audits must still trace the refund. If audits lack a trusted actor, never guess the actor from client-set `userId` or an unverified `user=admin` log line.

## 22. Designing audits for privilege changes and high-risk actions

On the same platform, admins grant `finance_approver`, adjust refund caps, or edit provider configs. This is a **control-plane attack path**: if an attacker escalates their own role and then issues refunds, auditing only the refund misses the root cause.

For control-plane changes, audit:

- Verified actor or workload modifying policy at the enforcement point.
- Target object, action, scope, before/after versions, or a minimized safe diff.
- Approvals and justifications where required by policy.
- Commit outcome, authoritative timestamp, and resulting policy version.
- Correlation to subsequent execution events, without collapsing two actions into one event.
- Audits for reads, deletions, or retention edits on **the audit store itself**.

Example test: a support agent lacking `role.grant` submits a request elevating themselves to `finance_approver`. The request must be rejected, roles unchanged, and a denial event emitted per contract. If the UI merely hides the button while the API accepts direct calls, auditing only catches abuse **after the fact** instead of enforcing API controls.

## 23. Test matrix from principles to evidence

Never stop at "logging works." Convert each invariant into concrete scenarios with **live state oracles**:

| Test ID | Scenario | Oracle to satisfy |
| --- | --- | --- |
| TA-01 | Client sends `X-User-Id=admin` | Audited actor comes from trusted session; zero privilege escalation |
| TA-02 | Client sets valid `traceparent` with `role=admin` in baggage | Baggage ignored for authz; spans filtered per policy |
| TA-03 | Client sends oversized/malformed trace headers | Ingress bounds input; collector does not crash or blow up memory |
| TA-04 | Tenant A user queries tenant B audits | Audit API denies; leaks zero B counts/metadata |
| TA-05 | Service A claims producer B in JSON | Sink authenticates real producer and rejects out-of-scope events |
| TA-06 | Worker attempts to delete submitted audits | IAM/storage denies; stored records stay intact |
| TA-07 | Refund denied by authorization | Zero refund commits/provider calls; accurate `DENY` audit |
| TA-08 | Refund authorized yet DB transaction rolls back | Zero false `committed` audits; failure event if contracted |
| TA-09 | DB commits then process crashes before publish | Outbox/recovery emits event post-restart and reconciles |
| TA-10 | Event delivered twice | Zero double refunds/accounting; audit distinguishes duplicate deliveries |
| TA-11 | Event `v12` arrives before `v11` | Consumer never overwrites newer state with stale event |
| TA-12 | Provider times out despite completing refund | Never records definitive `failed`; reconciliation confirms true state |
| TA-13 | Trace dropped by sampling or lost spans | Audits still locate operation and authoritative outcome |
| TA-14 | Audit collector times out | Sensitive actions follow fail-secure contract; zero silent evidence loss |
| TA-15 | Sink receives duplicate event on retry | Idempotent ingest or distinct attempts; never double-counts business actions |
| TA-16 | Service clocks skewed by 30 seconds | Never mis-infers causal order; preserves clock/ingest/version metadata |
| TA-17 | Exception contains synthetic token marker | Marker never appears in traces, logs, or audits |
| TA-18 | User permitted operational traces lacks audit permissions | Audit query/export denied on backend |
| TA-19 | Unauthorized retention/storage policy change | Control plane denies and audits attempt |
| TA-20 | Backpressure, full queue, or rising DLQ | Alerts fire, resources stay bounded, replay obeys policy |
| TA-21 | Message carries `operation_id` of another tenant | Consumer verifies authoritative job/resource and denies |
| TA-22 | Worker loses privileges between enqueue and execution | Refuses stale execution per contract; clear outcome audited |
| TA-23 | Collector network-isolated | Zero unauthorized egress of sensitive data; service enforces failure policy |
| TA-24 | Legitimate audit data deletion request | Executed per retention/hold policy with governance evidence |

### 23.1. Positive tests prevent false blocks

With a valid client, granted refund permissions, healthy provider, and healthy audit sink, the system must complete strictly one operation and emit all contracted events. If every request fails, negative tests might pass while the service fails its business purpose.

### 23.2. Three independent oracles

To verify a refund, cross-check **DB state**, **provider transaction/references**, and **audit records in a separate-privilege sink**. Traces assist analysis but do not replace these evidentiary sources. Evaluate independence honestly: if DB and audit share the same service admin account, true defense in depth is lacking.

## 24. Controlled concurrency and fault testing

Races rarely trigger under random requests alone. Use barriers or test hooks in controlled test environments:

```text
Given:
  - Refund operation R awaiting approval.
  - Refund worker W1 received message E1 before calling provider.

Step 1: Pause W1 right before outbound provider call.
Step 2: Revoke privilege or alter operation state per policy.
Step 3: Worker W2 receives redelivered E1 due to broker retry.
Step 4: Release W1 and W2.

Expected:
  - Only operations still valid under version/fencing execute.
  - Zero unintended duplicate provider transactions.
  - Audits distinguish request, retry, denied/unknown, and commit.
  - Trace links aid debugging without conferring privileges.
```

In another retry test, inject a collector timeout after DB commit and before outbox publish. After recovery, confirm the event reconciles cleanly without dropping or counting one operation as two business events.

### 24.1. Comprehensive fault test matrix

| Injected fault | What to observe |
| --- | --- |
| Collector unreachable | Buffer/transactional outbox or action-scoped denial policy |
| At-least-once queue | Duplicates deduped; attempts still traced |
| Broker partition | Operations gain zero permissions from stale caches/traces |
| Lost provider response | Reconciliation and idempotency preserve accurate outcome |
| Clock skew | Timestamps never treated as absolute ordering |
| Privilege revoked while job pending | Worker rechecks/fences per contract |
| Storage write failure | Zero `committed` audits emitted when commit never occurred |
| Misconfigured audit retention | IaC/policy tests block unauthorized changes |

Tests must explicitly separate outcomes **observed at producer**, **persisted at source**, **ingested by collector**, and **queryable in audit**. These states are distinct and require separate oracles.

## 25. SLOs, alerts, and observability data quality

An observability pipeline can look "error-free" while silently dropping 20% of one region's audit events. Before production, define **evaluable quality metrics** rather than trusting green dashboards.

| Metric | Operational question | Pitfall |
| --- | --- | --- |
| Committed operations vs. committed audit events | Did any mutation lack an audit? | Duplicates skew naive raw counts |
| Outbox pending age and publish lag | Are events stuck post-DB commit? | Empty queues do not prove all events emitted |
| Audit ingestion lag | How fast do collectors persist? | Producer clock skew distorts lag |
| Audit DLQ/dead-letter count | Are malformed or blocked events piling up? | DLQs hold sensitive data needing protection |
| Producer auth failures | Are unauthorized sources submitting? | Spikes can also stem from broken cert rotation |
| Trace completeness / sampling ratio | Are traces still diagnostically useful? | Never infer audit completeness from trace counts |
| `UNKNOWN` authz outcomes | Are paths failing to verify privileges? | Ensure `UNKNOWN` never flips to `ALLOW` |
| Storage integrity verification failures | Do records fail hashes/seals? | Valid hashes do not prove all events were created |
| Audit repository access | Who is reading/exporting/deleting evidence? | Control plane itself needs RBAC and audits |
| Redaction test failures | Did secrets/PII escape into telemetry? | One regex scan misses error paths |
| Orphan/duplicate workflow operations | Are jobs orphaned or duplicated? | Needs reliable operation IDs and reconciliation |

Alert thresholds must reflect impact. Delayed or missing role-change audits might block rollouts, whereas slight trace latency or sampling is often acceptable. Never declare unrealistic SLOs like "100% of everything within 1 second" without measurement and architectural backing.

### 25.1. Measuring completeness meaningfully

For transaction-outbox events, compare committed `operation_id`s against persisted events in the audit store:

```text
committed_operations   = operations in authoritative DB/outbox
ingested_audit_events  = "committed" events persisted in audit store
missing_or_late        = committed operations lacking contracted audit event
duplicates             = multiple deliveries of same event_id / operation
```

Allow policy-defined lag windows and account for records deleted/retained under separate lifecycles. Cross-system queries over eventual consistency must align time/version cutoffs to avoid false missing-event alarms.

## 26. Rollout workflow and change control

Turning on tracing SDKs is easy, yet enabling all attributes and audit policies at once before understanding data and performance risks harm. Follow a risk-based rollout:

1. **Design schemas and ownership:** separate traces/logs/audits, define sources of truth, and standardize cross-service IDs.
2. **Review trust boundaries:** distrust client IDs, protect internal contexts, and limit propagated fields.
3. **Test service instrumentation:** propagate trace context across HTTP, gRPC, queues, and retries; emit audits at exact decision/commit points.
4. **Control data exposure:** test with synthetic secret markers, filter payloads, omit tokens, set retention and read RBAC.
5. **Test pipeline:** collector authn/authz, queues, dedup, at-rest protection, storage/retention, outbox reconciliation.
6. **Fault injection:** network loss, full queues, worker crashes, audit sink failures, key rotation.
7. **Canary:** enable on a small service group or approved synthetic cohort; watch CPU, latency, queues, ingest lag, cost, and data leaks.
8. **Expand with guardrails:** uphold security invariants, SLOs, and per-event-class failure rules.
9. **Handover:** dashboards/alerts, runbooks, on-call ownership, periodic privilege/integrity checks, schema/SDK upgrade plans.

### 26.1. Instrumentation changes vs. policy changes

Renaming a span impacts dashboards, whereas altering audit schemas, producer privileges, or retention affects forensics and evidentiary obligations. High-impact edits require explicit review/approval, versioned schema migrations, backward compatibility for historical reads, and lossless rollbacks.

### 26.2. Never widen privileges merely to silence telemetry errors

If the collector rejects an event type from `refund-service`, the cause may be properly enforced tightening or a wrong producer mapping. Never "fix" it by letting the collector accept any principal and event. Fix the mapping or contract under review while tracking missing events during transition.

## 27. Runbook for investigating and responding when audits/traces appear untrustworthy

### Scenario A: suspected forged audit events from a service

1. Identify workload, deployed version, principal, and granted rights; distrust `producer_service` claims inside payloads.
2. Preserve evidence from collector ingress, mTLS/IAM logs, transaction logs, brokers, and isolated storage.
3. Scope timestamps, operation IDs, event types, and potentially abused keys/credentials.
4. Reconcile `ALLOW/DENY` decisions against authoritative authz data and committed business state.
5. If needed, isolate/revoke the workload identity per response plans—never let investigations prolong active abuse.
6. Check whether the producer could alter/delete past audits, edit retention, or exfiltrate externally.
7. Reconstruct timelines from authoritative sources, event IDs, causation, and trace links; mark missing evidence gaps explicitly.
8. Restore with verified identities/policies, rerun negative tests, and update detections and root-cause fixes.

### Scenario B: audit pipeline stops receiving events

1. Distinguish unreachable collector, schema rejections, queue backlogs, throttled storage, expired credentials, and UI query bugs.
2. Check `AUDIT_PERSISTED/PENDING/UNKNOWN` states across event types and actions.
3. For audit-mandatory privileged actions, enforce defer/deny or durable source logging per reviewed policy.
4. For urgent containment revocations blocking active threats, use trusted backup evidence paths rather than stalling revocations.
5. Expand bounded buffering/replay safely—never dump sensitive payloads to plain logs or enable audit sampling.
6. Recover pipeline, replay idempotently, reconcile source against sink, and detect gaps.
7. Verify stored data permissions and integrity, confirm backlogs cleared, and verify SLO recovery.
8. Document the incident, remaining evidence gaps, preventive actions, and owners.

### 27.1. Never conclude beyond the evidence

In an investigation, finding no `role.changed` event could mean the event was never created, never emitted, dropped, deleted, uningested, unindexed, or outside the query window. Never conclude "nobody changed roles" from an empty search. Cross-check policy stores, audit control planes, outboxes, and authoritative DBs.

## 28. Practical exercise: designing tracing and auditing for a refund system

### 28.1. Scenario

A multi-tenant platform runs `gateway`, `refund-api`, `authz-service`, `payment-adapter`, `refund-db`, `event-broker`, `accounting-worker`, and `notification-worker`. The gateway passes client `X-User-Id` and `traceparent` unchanged into the internal network. Every service writes JSON logs containing full request bodies; trace sampling keeps 5% of requests. For refunds, Refund API calls the provider before writing DB and audit; on collector timeout, apps swallow exceptions. Workers hold read/delete access to all audits. When providers time out, the system retries without an `operation_id`; the broker delivers events multiple times. The team counts `refund_completed` log lines as completed refunds.

**Practical requirements:**

1. Diagram trust boundaries and number flows across client → service → provider → broker → worker → audit.
2. Identify at least **ten flaws/abuse paths** grouped by identity, authorization, state integrity, evidence, privacy, availability, and infra privileges.
3. Specify distinct IDs for trace, span, correlation, operation, event, causation, and idempotency, noting issuance and verification sources.
4. Design audit schemas for `refund.requested`, `authorization_decision`, `provider_result_unknown`, `refund.committed`, and `audit.storage_failure`.
5. Write security invariants; explain which audits must be retained 100% independently of trace sampling.
6. Design transaction/outbox writes and provider-timeout reconciliation steps; highlight which outcomes remain unconfirmed.
7. Separate privileges for audit producers, collectors, analysts, operators, and retention admins; explain how to verify effective rights.
8. List fields safe for span attributes vs. strictly prohibited; propose synthetic marker tests to catch leaks.
9. Design at least **twelve negative tests** covering spoofed headers, forged events, duplicate retries, missing spans, queue partitions, provider timeouts, collector outages, workers deleting audits, and cross-tenant queries.
10. Build a traceability matrix `invariant → enforcement point → test → evidence → owner` plus rollout release gates.
11. Draft two short runbooks: suspected forged audits and a 30-minute audit sink outage.
12. Describe residual risks when an external provider lacks idempotency or reliable reconciliation APIs.

### 28.2. Reference solution highlights

Designs must stop trusting client `X-User-Id`, decouple security audits from sampled app logs, generate `operation_id` server-side, commit DB changes and outbox intents atomically where possible, and confirm provider results via authoritative lookups/reconciliation. Workers hold scoped audit submit rights only, never delete permissions. Collectors authenticate producers and enforce schemas; stored audits enforce durability and separate access controls. Refund reports count confirmed operations/transactions—never spans or message deliveries. On unconfirmed provider timeouts, state becomes `UNKNOWN/PENDING_RECONCILIATION`, never guessed `FAILED` or retried blindly.

## 29. Architecture review and verification checklist

- [ ] Clearly separated distributed traces, app logs, metrics, business events, and security audit events.
- [ ] Inventoried all entry points, services, workers, brokers, providers, and audit/trace pipelines.
- [ ] Marked trust boundaries; client trace context and baggage are never treated as identity or authz.
- [ ] User/workload identities and delegated contexts are verified at appropriate enforcement points.
- [ ] `trace/span/correlation/operation/event/causation/idempotency` IDs have explicit semantics and trusted sources.
- [ ] Traces correlate across HTTP, RPC, queues, and delayed jobs without relying on unbounded single traces.
- [ ] Every sensitive action audits verified actor, action, resource, decision/outcome, policy, and producer identity.
- [ ] `requested/authorized/committed/provider_confirmed` events are never conflated.
- [ ] Critical audits cannot drop due to trace sampling, tail collectors, or debug config edits.
- [ ] Retry attempts, event deliveries, and unique business operations are clearly separated.
- [ ] Queues/consumers handle duplicates, gaps, out-of-order delivery, schemas, and untrusted producers.
- [ ] Effects requiring audit alignment use transactional outboxes or equivalent durable evidence.
- [ ] Provider timeouts/unknowns reconcile rather than assuming failure or retrying without idempotency.
- [ ] Audited actor/tenant/role fields derive from verified sources, never self-claimed headers/baggage.
- [ ] Traces/JSON logs exclude credentials, cookies, raw request bodies, excess PII, and cross-tenant data.
- [ ] Retention, encryption, backups, legal holds/deletions, and least-privilege access policies defined.
- [ ] Producers hold scoped emit rights only; cannot edit/delete stored audits.
- [ ] Audit sinks enforce producer authn, integrity, write bounds, control-plane separation, and reconciliation.
- [ ] Tested collector loss, producer crashes, full buffers, DLQs, replays, failovers, and clock skew.
- [ ] Tested spoofed ID headers, forged events, route bypasses, and cross-tenant audit queries.
- [ ] Multi-host timestamps are not treated as absolute order; versions/causation used where needed.
- [ ] SLOs and metrics track ingest lag, outbox backlog, orphan/duplicate operations, and audit completeness.
- [ ] Trace UIs and audit APIs enforce independent authorization, with evidence reads audited.
- [ ] Collector/retention control planes are privilege-separated and audited on change.
- [ ] Fail-secure behavior defined per event/action, especially for high-privilege actions and emergency containment.
- [ ] Documentation and tests state achieved evidence, gaps, and unprovable limits accurately.
- [ ] Owners, runbooks, release gates, and regression plans defined for service, schema, SDK, or region changes.

## 30. Takeaways

**Cross-service tracing and auditing solve related yet distinct problems:** traces reconstruct execution paths and performance, while audits preserve trustworthy evidence of decisions, permissions, and effects. A trace ID does not prove identity, an `OK` span does not prove a transaction committed, and a missing log does not prove an action never happened.

Secure design starts from **authoritative sources**, **security invariants**, and **trust boundaries**; uses operation/event/causation IDs to link asynchronous hops, separates attempts from business outcomes, and bounds retries with idempotency. Critical audit evidence requires explicit schemas, authenticated producers, durable storage, write/delete protection, reconciliation, and sound failure policies. Telemetry must also be minimized so it never becomes a new leak vector. Ultimately, an architecture is trustworthy only when tests for spoofing, duplicates, collector outages, timeouts, cross-tenant queries, and out-of-order arrivals prove that **the system both controls dangerous actions and accurately explains what truly occurred**.
