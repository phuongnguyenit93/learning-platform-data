# Contracts Between Services

> **Chapter:** Secure distributed composition  
> **Lesson:** Contracts Between Services  
> **Context:** Security Design — Secure Design Principles. Apply least privilege, secure defaults, defense in depth, fail secure, and trust boundaries to compose multiple services into a secure system.

## Learning Objectives

After this lesson, learners can:

1. Explain **service contracts** in distributed systems and distinguish syntactic, semantic, security, operational, and transactional guarantees.
2. Identify producer/consumer responsibilities and control enforcement points at trust boundaries.
3. Design contracts for authentication, authorization, delegation, and tenant isolation across multi-service call chains.
4. Define request/response, error, retry, timeout, idempotency, correlation, and sensitive data contracts.
5. Build contracts for asynchronous messages/events: event provenance, schema versioning, state, replay, ordering, and control data.
6. Distinguish **authenticated**, **authorized**, **accepted for processing**, and **completed** when multiple services form a business workflow.
7. Establish versioning, backward compatibility, gradual rollout, revocation, and contract testing policies during changes.
8. Apply architecture review checklists and practical scenarios before deploying multi-tenant systems.

## 1. What Is a Contract Between Services?

A **service contract** is the set of commitments, assumptions, and constraints components use to interact with one another. A contract specifies **who calls whom, what may be done, what data is sent, what result is returned, when the outcome takes effect, how errors are handled, and what must not be inferred**.

In a monolithic application, many function calls occur in the same process and can share transactions and permission models. When split into multiple services, each step crosses boundaries of network, deployment lifecycle, data, permissions, and reliability. A request from service A cannot be assumed valid, authorized, or still current simply because it comes from "internal."

Consider a learning platform with a report export flow:

- Client calls **Report API**.
- Report API verifies principal, tenant, resource, and export permissions.
- Report API creates a job in **Queue**.
- **Export Worker** processes the job, reads data, and writes a file to **Object Storage**.
- **Notification Service** sends a notice once the job completes.

If they only agree on a JSON containing `report_id` and `tenant_id`, each service may interpret it differently:

- Worker treats `tenant_id` in the message as verified fact, while the producer let the client fill it in.
- Report API equates "job queued" with "exported successfully."
- Worker retries after an error and generates two files, while the API expects one file per request.
- Notification sends a signed URL with no expiration limit.
- User permissions are revoked after the job is enqueued but before the worker runs.

All of these are **inter-service contract failures**, even when the JSON is valid.

### 1.1. A Contract Is Not Just OpenAPI or Protobuf

| Contract layer | Core question | Example |
|---|---|---|
| **Transport** | Which protocol, connection limits, and deadlines apply? | HTTPS, gRPC, mTLS, HTTP status, timeout. |
| **Schema** | Field names, data types, valid values? | `report_id` is string, `event_type` is enum, `schema_version`. |
| **Semantic** | What does each field and state mean? | `queued` means awaiting processing, not `completed`. |
| **Security** | Which identities are trusted, who authorizes, what data may be sent? | Verify service identity, principal, tenant, resource authorization. |
| **Consistency** | How are states and events committed, observed, retried, or ordered? | Transactional outbox, at-least-once delivery, idempotency. |
| **Failure** | How are timeouts, retries, dependency outages, and uncertain states handled? | Unknown outcome, invariant-keyed retries, deny when permissions unclear. |
| **Operational** | Who owns, measures, upgrades versions, and responds to incidents? | Owner, SLO, audit, compatibility tests, deprecation window. |

OpenAPI, JSON Schema, AsyncAPI, or Protobuf help describe part of a contract. However, **a schema-valid request does not equal authorized access**, and an HTTP 200 response does not prove a business outcome has committed.

### 1.2. Consumers and Providers Can Misunderstand Each Other

A **provider** exposes an API/event or executes an action. A **consumer** invokes it or handles results. Both parties must agree not only on data types, but also on **preconditions** and **postconditions**.

Example:

~~~text
Operation: export.request
Precondition:
  - Caller workload is authenticated
  - Initiator and tenant scope are verified
  - Report exists within the permitted tenant
  - Authorization is valid at the decision point
  - Request is schema-valid and within limits

Postcondition when returning accepted:
  - Request is durably persisted per contract
  - Returns operation_id for tracking
  - Does not claim export is completed

Must not infer:
  - User has downloaded data
  - File has been created
  - Permissions remain valid indefinitely
~~~

Explicit "must not infer" statements help prevent **trust expansion**—where one service inadvertently grants another broader trust than intended.

## 2. Why Does Distributed Composition Carry Special Risks?

**Secure distributed composition** means combining multiple components so that security properties hold **across the entire chain**, not solely inside individual services.

An IdP validates tokens properly; a policy service returns correct decisions; a queue delivers messages properly; a worker writes files properly. Yet the whole system can still fail if:

- The permission decision was evaluated for resource T9, but the job uses a report from T12.
- The worker trusts stale or spoofed actor information.
- Service A returns "success" while service B failed.
- A delayed event reverses a newer state.
- Two retried requests execute the same operation and produce duplicate side effects.
- One component picks an unsafe fallback when another dependency fails.

Distributed systems amplify these divergences:

1. **Trust boundaries:** different services have distinct identities, keys, and permissions.
2. **No default global transactions:** a commit at A does not equal a commit at B.
3. **Stale data:** policies, memberships, resource state, and caches can change between steps.
4. **Uncertain networks:** a timeout does not prove an operation failed.
5. **Independent lifecycles:** deployment versions and schemas may be out of sync.
6. **Duplicate or out-of-order execution:** messages can be redelivered or delayed.
7. **Split responsibility:** each team may assume another team already mitigated the risk.

Contracts turn implicit assumptions into conditions that are **explicitly documented, enforced, and tested**.

## 3. From Threat Model to Contract

Do not write a security contract simply by adding a couple of token fields to an API. Start from assets, risky behaviors, and trust boundaries.

### 3.1. Responsibility Matrix

| Asset / property | Primary responsible service | What must the consumer do? | Must not trust by default |
|---|---|---|---|
| User identity | IdP / token verifier | Check issuer, audience, expiry, and context. | `user_id` or `role` in client-sent body/headers. |
| Report permissions | Report API / policy enforcement | Call enforcement point with real resource. | Valid token alone grants export rights. |
| Tenant isolation | Data-owning service and storage layer | Bind tenant into queries and resources. | Self-asserted upstream `tenant_id` without proof. |
| Export task | Report API + Export Worker | Link via `operation_id`, verify scope before execution. | Presence of message in queue implies authorized. |
| Object storage | Storage service and IAM | Write/read objects strictly within granted scope. | System-wide bucket permissions from one worker. |
| Security events | Producer and audit pipeline | Emit events at decision/commit points with required durability. | Debug logs are sufficient audit evidence. |
| Deployment | CI/CD and runtime policy | Verify approved provenance, artifacts, and configs. | Current version stays compatible just because API names didn't change. |

### 3.2. Questions to Answer During Review

- **Which data is trusted?** Caller identity, tenant, resource owner, job state, decision?
- **On what evidence is it trusted?** mTLS, verified token, signed capability, database record?
- **What actions are allowed?** Read, update, export, delete, grant role, sign, decrypt?
- **When is authorization evaluated?** On request receipt, on enqueue, on worker execution, or on file download?
- **What happens if a message is replayed or arrives late?**
- **Who owns error handling and reconciliation?**
- **How are contract violations detected?**

Answers must be reflected in protocols, code, configs, tests, and deployment docs.

## 4. Trust Boundaries in a Multi-Service System

~~~mermaid
flowchart LR
    C["Untrusted client"] --> G["Gateway"]
    G --> API["Report API"]
    API --> ID["Identity verifier"]
    API --> P["Policy service"]
    API --> DB[("Report DB + Outbox")]
    DB --> REL["Outbox relay"]
    REL --> Q["Queue"]
    Q --> W["Export Worker"]
    W --> P
    W --> S[("Object Storage")]
    W --> E["Completion event"]
    E --> N["Notification service"]
    API --> AUD[("Protected audit store")]
    W --> AUD
~~~

An arrow in the diagram represents a **contracted interface**, not an attestation that both endpoints share the same trust level.

| Boundary | Caller must prove | Receiver must check |
|---|---|---|
| Client → Gateway/API | User authentication info per protocol. | Token/session, input bounds, action, and route. |
| API → Policy | Workload identity and trusted decision inputs. | Caller's right to evaluate policy, schema, tenant/resource, and version. |
| API → DB | App/DB identity and authorized operations. | Tenant-scoped queries, transactions, and constraints. |
| Relay → Queue | Producer is allowed to publish to topic. | Publish permissions, payload limits, schema, retention. |
| Queue → Worker | Message arrived over an authorized path. | Job still valid, producer/context, replay, execution permissions. |
| Worker → Storage | Workload identity has permission in object scope. | Bucket/path/action/tenant policies; prevent out-of-scope writes. |
| Worker → Notification | Event completed, sufficient context and policy. | Origin, schema, idempotency, verified recipient. |

A consumer must never infer **"it passed through the queue, so it was authorized."** Producers, queues, handlers, data, and states can all change.

## 5. Defining Security Contracts Per Service

A security contract should specify both **mandatory checks** and **prohibited actions**.

### 5.1. Service Contract Template

~~~text
Service: export-worker
Operation: execute_export_job
Trust domain: internal production workloads

Caller:
  - Only configured, authorized job topic/relay
  - Worker has its own workload identity

Input:
  - operation_id, job_id, tenant_id, report_id
  - initiator_id authenticated by API
  - policy_context_version and created_at
  - schema_version, event_id

Preconditions:
  - Job exists in the business database
  - Payload matches committed job details
  - Tenant/resource belongs to granted scope
  - Execution permission verified per defined policy
  - Job is not already completed or cancelled

Postconditions:
  - Completed only after output is written and verified
  - Failures never return fake success
  - Side effects are idempotent by operation_id

Security:
  - No long-lived user tokens in the queue
  - No cross-tenant bucket permissions beyond task needs
  - Never log raw reports or signed download URLs

Failure:
  - Policy unavailable => defer/deny, never auto-allow
  - Duplicate event => no duplicate export effect
  - Unknown outcome => reconcile by operation_id

Owner:
  - Reporting team + Platform/Security
~~~

This template does not replace API specs; it clarifies conditions that schemas alone cannot express.

### 5.2. Distinguishing Contract from Implementation

A contract must clearly state **invariants to preserve**; the implementation can change without breaking the contract.

For example, the invariant "one `operation_id` must not produce multiple divergent export effects" can be implemented via unique constraints, state machines, idempotent writers, or deduplication. Consumers do not need to know every SQL statement, yet must know **retry semantics**.

If an implementation changes from synchronous to an async queue, the return contract must change—or be written from the outset not to promise immediate completion.

## 6. Inter-Service Authentication: Workload Identity

In distributed systems, distinguish **calling service identity** from **initiating user identity**.

- **Workload identity:** verifies the calling component is `report-api` or `export-worker`.
- **User principal:** authenticated human or account initiating the request.
- **Executor:** component actually writing files, changing permissions, or sending notices.
- **Delegation context:** permissions a service is allowed to exercise on a user's behalf within a specific scope.

### 6.1. mTLS Does Not Replace Authorization

mTLS helps two services authenticate workload identities within a configured PKI and protect the channel. Yet certifying the caller as `export-worker` **does not mean** the caller may read all reports.

Example:

~~~text
Transport identity: export-worker.production
Action: report.read_for_export
Resource: report R7
Tenant: T9
Delegation: initiated_by U42, operation OP-81
Decision: allow only after resource/scope checks
~~~

If a service holds a valid certificate yet is compromised, least privilege and tenant controls must still bound impact.

### 6.2. Properties to Verify

- Workload identity comes from a trusted configured mechanism.
- Issuer/trust anchor matches; certificate/token is valid.
- Audience and target service match; never use a token issued for A to call B.
- Actions and resources are separately authorized.
- Credentials have lifetimes, rotation, and revocation.
- Never place secrets unnecessarily into logs, traces, URLs, or queue payloads.
- Never rely on internal IPs or client-asserted hostnames as sole authentication.

**Zero trust in distributed systems** does not mean every message needs a user prompt. It means identity, context, and permissions are verified at appropriate points without exempting checks just because traffic is on an internal network.

## 7. User Identity Propagation and Delegation

A user request may traverse gateway, API, policy, queue, and worker. The contract must state **which information is propagated** and **who is responsible for re-verification**.

### 7.1. Do Not Blindly Forward Access Tokens

Passing raw user tokens to every service causes:

- Tokens having audiences unsuitable for target services.
- Multiple components gaining access to broader tokens than needed.
- Tokens lingering in queues and logs past their valid lifecycle.
- Inconsistent job behavior when tokens expire or are revoked.
- Intermediate services potentially abusing tokens outside the requested action.

Instead, consider **token exchange**, scoped capabilities, or service-to-service identity paired with verified initiator context and enforcement-point authorization checks.

### 7.2. An Explicit Delegation Contract

~~~text
Initiator: U42
Executor: export-worker.production
Allowed action: report.export
Resource: report R7, tenant T9
Operation: OP-81
Valid until: time bound approved by policy
Proof: server-issued scoped capability or committed job state
Replay control: one operation_id, idempotent execution
Revocation behavior: defined and testable
~~~

Properties must be created/verified by an authoritative component. Never trust `is_admin` or `verified_user` fields supplied by clients or unauthorized producers.

### 7.3. Permissions at Enqueue Time or Execution Time?

Three common approaches:

| Approach | Nature | Risks to address |
|---|---|---|
| **Reauthorize on execution** | Worker rechecks against current policy. | Updated permissions, changed resource, dependency failure; decide deny behavior. |
| **Time-bounded scoped capability** | Job carries proof of prior authorization for specific action/resource. | Protect signer, anti-replay, expiry, revocation, and policy shifts. |
| **Approved decision snapshot** | Permissions are locked for a task at a point in time. | Must specify when snapshots are acceptable and how to cancel jobs. |

No single solution fits all business cases. What matters is defining and testing **permission validity over time**.

## 8. Authorization Contract: Never Confuse Caller With On-Behalf-Of Principal

An authenticated service can send a request, yet that does not permit acting on arbitrary data. Every sensitive request must evaluate:

~~~text
Decision = Authorize(
    verified_actor_or_delegation,
    action,
    actual_resource,
    tenant_scope,
    policy_context
)
~~~

### 8.1. Invariants to Uphold

- Resource is loaded within the right tenant or tenant-verified independently.
- Specific action is checked, not just a generic role.
- Calling service is restricted to its functional scope.
- Initiator's permissions are never implicitly elevated when passing through a worker.
- No API, admin, batch, or consumer path bypasses controls.
- When permissions cannot be verified, never default to allow.
- Revoked permissions have clear effects on unexecuted jobs.

### 8.2. Confused Deputy in Composition

**Confused deputy** happens when a highly privileged service is induced by another party to misuse its privileges out of scope. For example, `export-worker` can read all tenants; an under-privileged producer submits a job with `tenant_id=T12`. If the worker blindly trusts the message, it may read tenant T12's data on the caller's behalf.

Defenses:

1. Restrict which producers can publish to the job topic.
2. Worker reconciles the job against the database for permissions and scope.
3. Enforce action/resource authorization/capability checks.
4. Storage IAM restricts tenant/object paths where possible.
5. Disallow arbitrary buckets/keys/paths from untrusted payloads.
6. Audit and alert on tenant/resource mismatches.

## 9. Synchronous Request/Response Contracts

For HTTP/gRPC, schemas must specify data types, required fields, and versions. Yet contracts also need behavioral definitions.

### 9.1. API Specification Example

~~~yaml
operation: POST /v1/reports/{report_id}/exports
authentication:
  user: required
  workload: verified at service boundary
authorization:
  action: report.export
  resource: report_id resolved within verified tenant
request:
  content_type: application/json
  body:
    export_format: [csv, pdf]
    idempotency_key: required
success:
  http_status: 202
  meaning: request durably accepted, not completed
  fields:
    operation_id: string
    status: queued
errors:
  - 400: invalid request structure
  - 401: authentication required/invalid
  - 403: policy denies this action
  - 404: resource unavailable to caller
  - 409: conflicting operation or idempotency key
  - 429: rate limit
  - 503: dependency unavailable, no operation committed
security:
  - no raw user ID/tenant override in request body
  - no export URL returned before resource is ready
  - error details must not expose another tenant's data
~~~

These HTTP status codes are **illustrative designs**, not rigid rules for every system. Whether to mask or distinguish 403/404, how to return 503, retryability, and response content must align with anti-disclosure policies and commit state.

### 9.2. Preconditions, Postconditions, and Observable State

A contract should specify:

- A structurally valid request is not necessarily permission-valid.
- `202 Accepted` means the system accepted the work per defined guarantees, not that the file was created.
- `200/201/204` may only be used per the operation's defined semantics.
- On timeout, the consumer **must not conclude it definitely failed**: the server may have committed before the connection dropped.
- If returning a `job_id`, there must be a permission-checked status API that does not leak other tenants' job states.

### 9.3. Validation at the Right Boundaries

| Type | Example | Who enforces? |
|---|---|---|
| Syntactic | String/enum, payload size, valid chars. | Request-receiving service. |
| Semantic | `export_format` supported for report type. | Domain service. |
| Identity | Principal and workload authenticated. | Trusted auth middleware/service. |
| Permission | Actor authorized to export report R7. | Policy enforcement at access point. |
| Tenant | Report belongs to a tenant in caller's scope. | Domain/data layer. |
| State | Report not deleted, job not cancelled. | State-owning service. |
| Data protection | No information exported outside permitted scope. | Data-owning service and output adapter. |

Gateway validation helps, yet does not replace validation against the actual resource at the domain service.

## 10. Data Contracts and JSON Schema

A schema defines data **shape** to reduce ambiguity. Choose clear field names and versions.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ExportRequestedV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "event_id",
    "operation_id",
    "tenant_id",
    "report_id",
    "initiator_id",
    "occurred_at"
  ],
  "properties": {
    "schema_version": { "const": "1.0" },
    "event_id": { "type": "string", "minLength": 1 },
    "operation_id": { "type": "string", "minLength": 1 },
    "tenant_id": { "type": "string", "minLength": 1 },
    "report_id": { "type": "string", "minLength": 1 },
    "initiator_id": { "type": "string", "minLength": 1 },
    "occurred_at": { "type": "string", "format": "date-time" }
  }
}
~~~

### 10.1. Schema Does Not Verify Provenance

A JSON payload with `initiator_id=U42` can satisfy the schema and still be spoofed. The consumer must know:

- Who is authorized to emit this event type?
- From which commit was the event derived, and which source confirmed it?
- Was `initiator_id` taken from authentication context or client body?
- Is `operation_id` reconciled against a job record?
- Are tenant and resource scopes constrained?
- If fields are missing, wrong version, or provenance unclear, how should it be rejected/quarantined?

Syntactic validity is a **necessary condition**, not a sufficient condition for a security contract.

### 10.2. Strict or Extensible?

Allowing extra fields supports forward compatibility during evolution, yet creates risks when consumers read unstandardized fields. Each system needs a policy:

- Producers stick to allowed fields and avoid sending secrets.
- Consumers ignore new fields only when the contract states it is safe.
- Fields affecting identity, authorization, tenant, amount, or dangerous actions must have no ambiguous defaults.
- Never treat an unknown enum as allow or success.
- Use version negotiation/migration when semantics must change.

## 11. Event Contracts for Asynchronous Messages

Messages are typically delivered **at-least-once** by system configuration; consumers may receive duplicates, delayed deliveries, global out-of-order deliveries, or arrivals after state has changed.

An event contract must specify:

- **Event type:** event category with stable semantics.
- **Producer identity:** who is permitted to emit it.
- **Aggregate/resource identity:** business resource the event pertains to.
- **Event ID and operation ID:** deduplication and correlation.
- **Tenant/purpose:** permitted scope.
- **`occurred_at` and `received_at`:** origin and receipt timestamps, with clock bounds.
- **Version:** schema and semantic versions.
- **Delivery guarantees:** at-least-once, ordering scope, replay policy.
- **Security classification:** which sensitive data may cross the topic.
- **Failure behavior:** retry, dead-letter, quarantine, escalation, and reconciliation.

### 11.1. Example Event

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-4c23",
  "event_type": "report.export.requested",
  "operation_id": "op-817",
  "job_id": "job-308",
  "tenant_id": "T9",
  "report_id": "R7",
  "initiator_id": "U42",
  "requested_format": "csv",
  "occurred_at": "2026-11-07T03:20:18Z",
  "source": "report-api",
  "authorization_policy_version": "v23"
}
~~~

This is synthetic data. The `source` field in the payload **is not proof of producer authentication**. You need topic ACLs, workload identity, committed-record confirmation, or signatures/capabilities per design to evaluate origin.

### 11.2. Is an Event a Fact or a Command?

| Type | Meaning | Example |
|---|---|---|
| **Command** | Requests the receiver to perform an action. | `execute-export`, `cancel-export`. |
| **Domain event** | A state/action that occurred at the source. | `report.export.requested`, `role.changed`. |
| **Audit event** | Evidence of an action/condition requiring accountability. | `permission.changed.committed`. |
| **Integration event** | Notifies consumers of a normalized event. | `export.completed.v1`. |

A message named `ExportCompleted` emitted merely when the request is enqueued is semantically false, even if schema-valid. A domain event does not automatically grant a consumer permission to perform unrelated actions.

## 12. Ordering, Causal Relationships, and Consistency

In distributed systems, a single request may emit multiple closely timed events. If services use different clocks, timestamps do not always yield absolute ordering.

### 12.1. Difficult Scenarios

1. U42's role is revoked.
2. A `role.revoked` event reaches the worker later than an already-enqueued job.
3. Worker executes the job using a stale policy cache.
4. A retry generates the file a second time.
5. Completion notification arrives before analytics receives `job.started`.

Contracts must state **which ordering truly needs to be preserved**, such as update order on an aggregate or role policy version.

### 12.2. Techniques to Use

- Aggregate version or monotonic sequence for a resource.
- Optimistic concurrency or conditional updates when changing state.
- Link events via `operation_id`/`job_id`, rather than relying on timestamps alone.
- Verify committed state before executing side effects.
- Reauthorization or time-bounded capabilities when running jobs.
- Consumers ignore events older than the already-applied state when semantics permit.
- Never assume all partitions of a queue share global ordering.

Contracts should only promise the level of ordering that the infrastructure and design can prove. A queue preserving order within one partition does not guarantee ordering across partitions, consumers, or external systems.

## 13. Retry, Timeout, and Idempotency Contracts

**A timeout does not prove an operation did not occur.** The service may have committed and sent a response, only for the network link to break before the client received it.

### 13.1. Duplicate Job Creation Example

~~~text
Client -> API: create export (idempotency_key=K1)
API -> DB: commit job OP-81
API -> Client: response times out
Client -> API: retry K1
~~~

If the API creates a new job on retry, the system may export data twice and send two notifications.

An appropriate contract should state:

1. An idempotency key is generated for one **business intent**.
2. Keys are scoped to caller/tenant/operation appropriately; never used as credentials.
3. Same key with same request means same operation/result per policy.
4. Same key with conflicting payload is explicitly rejected.
5. Idempotency data has retention covering the committed retry window.
6. Downstream side effects must also be idempotent or controlled.
7. When the outcome is unknown, the consumer queries status by `operation_id` rather than assuming failure.

### 13.2. Idempotent Create Pseudocode

~~~python
# Pseudocode; omits specific ORM syntax and error handling.
def request_export(principal, report, format, idempotency_key):
    authorize(principal, "report.export", report)

    normalized = canonical_request(
        tenant_id=principal.tenant_id,
        report_id=report.id,
        format=format,
    )
    fingerprint = secure_request_fingerprint(normalized)

    with database.transaction() as tx:
        existing = tx.find_idempotency_record(
            caller_id=principal.id,
            tenant_id=principal.tenant_id,
            key=idempotency_key,
            lock=True,
        )
        if existing is not None:
            if existing.fingerprint != fingerprint:
                raise IdempotencyConflict()
            return existing.operation_response

        operation_id = new_operation_id()
        job_id = tx.create_export_job(
            operation_id=operation_id,
            initiator_id=principal.id,
            tenant_id=principal.tenant_id,
            report_id=report.id,
            requested_format=format,
            status="queued",
        )
        tx.insert_outbox_event(
            event_id=new_event_id(),
            operation_id=operation_id,
            job_id=job_id,
            type="report.export.requested",
        )
        response = {"operation_id": operation_id, "status": "queued"}
        tx.insert_idempotency_record(
            caller_id=principal.id,
            tenant_id=principal.tenant_id,
            key=idempotency_key,
            fingerprint=fingerprint,
            operation_response=response,
        )
        return response
~~~

Production requires unique constraints, proper transaction isolation, key bounds, race control for concurrent requests, and clear retention policies. **API idempotency alone does not guarantee workers or storage avoid duplicate side effects.**

### 13.3. Retry Windows

| Factor | Contract must define |
|---|---|
| Deadline | Total time the caller is willing to wait, not just single-hop timeout. |
| Retryable errors | Which transient errors are safe to retry. |
| Non-retryable errors | 400/schema, 403/policy, conflicts not solved by blind retries. |
| Backoff | Exponential backoff with jitter and retry budgets. |
| Idempotency scope | Key bound to caller, tenant, operation, and payload. |
| Unknown outcome | Status lookup API, reconciliation, never guess. |
| Cancellation | Does cancelling a request cancel committed tasks, and up to which step? |

Aggressive retries across multiple layers can trigger a **retry storm**, overloading dependencies further. Maintain retry budgets and clarify which layer owns retries.

## 14. Transactional Outbox and Event Contract Durability

If an API updates a database and then sends a message directly, the following can happen:

- DB commit succeeds, publish fails → no job/event.
- Publish succeeds, DB rolls back → worker processes a nonexistent job.
- Publish times out → unknown whether the event was received.

For workflows requiring guaranteed event emission from a transaction, **transactional outbox** is one way to mitigate the dual-write problem.

~~~mermaid
sequenceDiagram
    participant A as Report API
    participant D as Business DB
    participant R as Outbox relay
    participant Q as Message broker
    participant W as Export worker
    A->>D: BEGIN
    A->>D: INSERT export_job
    A->>D: INSERT outbox event
    A->>D: COMMIT
    A-->>A: accepted only after commit
    R->>D: Read committed outbox
    R->>Q: Publish event
    Q-->>R: Broker acknowledgement
    R->>D: Mark delivered
    Q->>W: Deliver event (possibly again)
    W->>W: Dedup and check job state
~~~

### 14.1. What Does the Contract Actually Guarantee?

If the job and outbox live in the **same database transaction**, both commit or roll back together within that boundary. The relay can retry publishing to achieve at-least-once delivery. If the relay publishes successfully yet crashes before marking delivered, the event can appear twice.

Therefore:

- Unique event IDs aid deduplication.
- Consumers process idempotently by job/operation.
- Backlog, age, and delivery failures must be monitored.
- Never claim **end-to-end exactly-once** solely due to outbox.
- Control payload privacy/security and dead-letter queues.
- Define when the API may return "accepted" and how status is queried.

## 15. Sagas and Compensation: Limits of Distributed Contracts

A multi-service business process may not execute in a single ACID transaction. For example, course enrollment involves reserving a seat, generating an invoice, and sending notices. A **saga** with processing steps and compensations may be required.

Compensation is not always a "complete undo." Once an email is sent, it cannot be recalled from the recipient's inbox. Once data has been downloaded, revoking the URL does not erase copies.

### 15.1. Compensation Contract

| Step | Effect | Compensatable? | Limitation |
|---|---|---|---|
| Create reservation | Holds a seat in the course. | Can release reservation. | Must prevent accidentally releasing another reservation. |
| Create invoice | Issues invoice/accounting record. | Adjustment/void process per policy. | Does not erase all traces. |
| Send email | Notifies user. | Can send correction email. | Cannot recall already-received email. |
| Export report | Creates file. | Can delete system-managed file. | Cannot delete already-downloaded copies. |
| Grant access | Allows resource access. | Can revoke future access. | Prior access may have already occurred. |

Contracts should state intermediate states, reconciliation owners, and compensation limits rather than hiding consequences behind a generic rollback state.

## 16. Error Contracts and Fail Secure

When service B fails, service A must know **what remains unverified** and **what can safely happen next**.

### 16.1. Semantic Error Classification

| Error category | Example | What consumer should do |
|---|---|---|
| Authentication failed | Invalid token, wrong workload identity. | Grant no permissions; re-authenticate per policy. |
| Authorization denied | Principal unauthorized on resource. | Do not retry to alter outcome; present valid next steps. |
| Validation failed | Invalid field, enum, or bound. | Fix request; do not endlessly resend as-is. |
| Conflict/stale version | State changed, stale version. | Load fresh state, re-verify intent. |
| Rate limited | Exceeded quota. | Back off per contract; do not amplify traffic. |
| Dependency unavailable | Policy/KMS/DB temporarily failing. | Defer/deny per risk; never fail open against policy. |
| Unknown outcome | Timeout after possible commit. | Query operation status, retry idempotently, or reconcile. |
| Internal failure | Unexpected error. | Never leak secrets/stack traces to caller; controlled logging. |

### 16.2. Fail-Secure Contracts

**Fail secure** requires that error states never turn an unauthorized party into an authorized one. For instance, policy service failure must not permit sensitive exports.

However, not every feature must halt when a non-critical dependency fails. Email notification failure can be decoupled from already-granted permissions and committed transactions via a "pending send" state and retries. That is **tiered graceful degradation**.

### 16.3. Avoiding Information Leakage Through Errors

- Never return stack traces, internal IPs, key names, or SQL queries with sensitive parameters.
- Never disclose whether another tenant's resource exists against policy.
- Use stable error codes for consumers and safe public messages for users.
- Correlation IDs aid investigation, yet are not authentication tokens.
- Some 403/404 errors can be normalized to mitigate resource enumeration if the threat model requires.
- When failure happens after partial side effects, return truthful status and follow-up instructions rather than claiming full rollback.

## 17. Versioning and Contract Compatibility

Independently deployed services mean schemas and semantics can temporarily differ in version. API changes must be reviewed for **security semantics**, not just JSON syntax.

### 17.1. Types of Changes

| Change | Compatibility | Risk |
|---|---|---|
| Add optional field, no permission impact | Potentially compatible if consumers safely ignore. | Old/new consumers interpret defaults differently. |
| Rename or change required field type | Usually breaking. | Requests/events rejected or misparsed. |
| Add enum value | Can break exhaustive consumers. | Unknown status treated as success/allow. |
| Change meaning of success | Semantically breaking even if response schema stays identical. | Consumer thinks job completed when merely queued. |
| Add default export permission | Security-breaking. | Unintended privilege expansion. |
| Change required issuer/audience | Trust-contract breaking. | Tokens wrongly accepted or service downtime. |
| Change capability lifetime or retry behavior | Can affect correctness and replay. | Stale jobs execute or are unexpectedly cancelled. |
| Change message partition key | Can break ordering. | Old/new events processed out of order. |

### 17.2. Rules for Unknown Values

- Unknown action or scope → **deny**, never auto-allow.
- Unknown status → never treat as completed.
- Unknown security-outcome enum → controlled error or quarantine.
- Missing tenant/actor/resource in sensitive operations → reject.
- Unsupported schema major version → never process blindly.
- New fields may be ignored only when the contract explicitly notes they do not alter permissions and contain no prohibited data.

Backward compatibility does not mean "permit everything to avoid breaking callers."

### 17.3. Expand–Migrate–Contract

A safe rollout strategy:

1. **Expand:** provider accepts old and new versions under clear rules; consumers are updated to handle the new schema.
2. **Migrate:** transition producers/consumers in a tested order; monitor version ratios and errors.
3. **Contract:** remove old versions only after no consumers depend on them, following a notice window and rollback plan.

Changes to permissions, identity, or data classification may require dedicated, stricter rollouts than adding ordinary fields.

## 18. Consumer-Driven Contract Testing and Negative Tests

Contract testing does more than confirm the provider returns schema-valid JSON. It must verify **security conditions and outcomes**, including behavior with spoofed data, missing information, stale states, and dependency failures.

### 18.1. Testing Matrix

| Scenario | Input / condition | Expectation |
|---|---|---|
| Schema-valid API request lacking permission | Principal lacks `report.export`. | 403 or equivalent per contract; no job created. |
| Other tenant's resource | U42/T9 sends report R12/T12. | No data leaked, no job/export created. |
| Spoofed gateway header | Client sets `actor=admin`. | Backend ignores self-asserted identity. |
| mTLS caller lacks action permission | Workload has valid cert, wrong scope. | Authorization denies. |
| Wrong audience/issuer token | Valid token for another service. | Token rejected. |
| Duplicate request | Same idempotency key/payload. | Returns same operation per policy, no duplicate side effects. |
| Same key, different payload | Key K1 with different report. | Conflict, old operation not reused wrongly. |
| Queue duplicate delivery | Event delivered twice. | Worker performs idempotent effect. |
| Unknown schema version | Event newer than consumer supports. | Reject/quarantine properly; no fail open. |
| Unknown security enum | `decision=maybe`. | Never interpreted as allow. |
| Policy timeout | Permission service unresponsive. | Deny/defer sensitive action; alert, no auto-allow. |
| Worker runs after revocation | User permission revoked post-enqueue. | Behaves per defined reauthorize/capability policy. |
| Out-of-order event | `completed` arrives before `queued` downstream. | State is not wrongly downgraded. |
| Poison message | Oversized payload, invalid fields, control strings. | Validation, resource limits, leak-free quarantine. |
| Over-broad storage permissions | Worker attempts cross-tenant write. | IAM/policy blocks it. |
| Timeout after commit | Caller misses response. | Operation query/idempotent retry; no new job created. |
| Audit pipeline outage | Unable to emit durable required events. | Backpressure/defer/per policy, no silent loss. |
| Legacy producer version | Legacy consumer running. | Compatible within committed window, no permission shifts. |

### 18.2. Prerequisites for Reliable Tests

- Use synthetic data, multiple tenants, and principals with varied permissions.
- Provision test environments with roles and policies mirroring real boundaries.
- Verify DB/object storage state after tests, not just HTTP codes.
- Verify actual permissions of service accounts.
- Simulate unstable networks, clock drift, queue duplicates, and dependency timeouts.
- Reconcile security events and failure metrics against business effects.

A test checking only "consumer deserialized successfully" does not validate a security contract.

## 19. Observability and Auditing of Service Contracts

If a contract is violated in production, operations teams need to distinguish schema bugs, permission errors, network faults, and business mismatches.

| Signal | Question |
|---|---|
| `contract_validation_failures_total` | Which producer is sending schema-invalid events/requests? |
| `authentication_failures_total` | Which service identities/tokens fail verification? |
| `authorization_denied_total` | Which actions/resources are frequently denied? |
| `cross_tenant_mismatch_total` | Are there signs of cross-tenant data or jobs? |
| `unsupported_contract_version_total` | Are consumers/producers out of version sync? |
| `idempotency_conflicts_total` | Are keys being reused with differing payloads? |
| `duplicate_delivery_total` | Is the queue redelivering heavily? |
| `outbox_delivery_lag` | Latency from commit to publish? |
| `job_unknown_outcomes_total` | How many jobs are in uncertain states? |
| `unauthorized_artifact_deploy_total` | Are unapproved contract/policy versions deployed? |

### 19.1. Correlation and Trace Context

Request IDs, trace IDs, operation IDs, and event IDs link steps, yet **do not authenticate users**. Clients can control some tracing headers. Limit length, content, and provenance; never read `user_role` or `tenant` from unverified baggage.

A minimal chain:

~~~text
request_id: req-81
operation_id: op-817
job_id: job-308
event_id: evt-4c23
trace_id: trace-a9...
initiator: U42 (verified)
executor: export-worker.production (verified workload)
~~~

Do not turn `actor_id` or `resource_id` into high-cardinality metric labels. Sensitive details go into properly permissioned events/audits.

### 19.2. Audits Differ from Debug Logs

Audits of permission changes or data exports must record the actual event that occurred, trusted origin, actor, resource, outcome, and timestamp. Debug logs can be sampled, reformatted, or purged early. An audit event emitted at commit carries a different meaning than a `"user clicked Export"` log.

## 20. Data Contracts and Sensitive Information Protection

A service contract is also a **data minimization contract**: share only the fields the recipient needs to perform its task.

### 20.1. Purpose-Based Classification

| Service | Data typically needed | Should not receive by default |
|---|---|---|
| Policy service | Verified principal claims, action, resource attributes. | Raw report content, passwords, unrelated access tokens. |
| Export worker | Job ID, resource reference, tenant, scoped authorization. | All user credentials or entire unpermissioned DBs. |
| Notification service | Verified recipient, template, and operation status. | Raw reports, full audit histories, key material. |
| Analytics | Events and fields for approved reporting. | Unnecessary PII, secrets, raw request payloads. |
| Audit store | Security events with appropriate actor/action/outcome. | Debug dumps containing tokens or verbatim report data. |

### 20.2. Data Leakage via Errors and Dead-Letter Queues

Rejected messages are often sent to a dead-letter queue for investigation. If payloads contain sensitive data, the DLQ must also have access controls, encryption, bounded retention, and query controls. Never paste raw requests containing tokens into chat channels or broad logs just to debug.

### 20.3. Contracts When Using Third-Party Services

If Notification Service sends through an external provider, define:

- Which data is sent, processing location, and retention.
- API authentication and credential protection.
- Per-template/sender permission bounds.
- Retry conditions and duplicate email handling.
- Webhook callbacks: verify signature/origin, anti-replay, state reconciliation.
- Process to switch providers or revoke integration permissions.

A provider with a valid webhook signature is not automatically authorized to command tenant policy changes in internal systems.

## 21. Security Contracts of Service Discovery and Networks

Service-to-service communication over hostnames, DNS, load balancers, or service meshes can create the illusion that "it's internal, so it's trustworthy."

Principles:

- IP addresses or hostnames resolved via DNS do not authenticate a workload.
- mTLS/service identity and authorization must fit the trust model.
- Network policies shrink attack surface, yet do not replace resource authorization.
- Callers should be restricted to required endpoints/resources; avoid arbitrary Internet egress from workers.
- Endpoint/config versions need governance to prevent redirection to spoofed services.
- Adding a new service to a mesh does not automatically grant it read access to every topic and database.
- If DNS/service discovery fails, never "fall back" to unauthenticated endpoints.

### 21.1. SSRF and Service Contracts

An API accepting a client-supplied URL for a worker to fetch can cause SSRF if the worker has broad network access. Contracts must constrain domains/schemes/redirects, segment egress, block internal addresses/metadata services per threat model, and validate fetched content if needed. Never treat a URL arriving in an authorized request as proof the target endpoint is safe.

## 22. Configuration and Deployment Are Also Contracts

A stable schema does not guarantee safety after rollout. A change in IAM, trust anchors, config, or feature flags can alter inter-service semantics.

### 22.1. Configuration Contract

- List of accepted issuers/audiences.
- Workload identity policies and service roles.
- Policy versions and handling of old decisions.
- Topic producer/consumer allowlists.
- KMS key scopes and rotation.
- Tenant-scoped resource paths/bucket namespaces.
- Rate limits, deadlines, retry budgets.
- Feature flags affecting access permissions.
- Audit retention and required durable paths.

Every security-impacting change requires review, controlled rollout, observability, and a rollback plan.

### 22.2. CI/CD Checks

A good pipeline can run:

1. Validate OpenAPI/AsyncAPI/Protobuf/JSON Schemas.
2. Contract tests against supported consumers.
3. Negative security tests for permissions and tenants.
4. Backward-compatibility checks for schemas and test-encoded semantics.
5. Dependency, artifact provenance/integrity, and configuration checks.
6. Canary or phased rollout with monitoring.
7. Block rollout if security invariants are violated or unapproved privilege expansion is introduced.

Signed artifacts or passing tests do not prove code is bug-free. They serve as layers of evidence and control in the release chain.

## 23. Contracts Between Teams: Ownership and Change

If a provider alters a permission field yet consumers do not update, the bug is a **coordination gap**, not merely a parser error.

Every contract should define:

- **Provider owner:** maintains API/event, schema, semantics, and correctness.
- **Consumer owners:** declare requirements, consumed versions, and contract tests.
- **Security owner:** reviews trust assumptions, permissions, boundaries, and failure behavior.
- **Data owner:** determines data classification, tenant scope, and retention.
- **Platform owner:** network, identity, secrets, queues, runtime, and deployment policies.
- **Incident owner/runbook:** handles contract violations, corrupted data, and emergency revocations.
- **Change policy:** breaking-change notices, compatibility windows, deprecation, rollback.

A written contract lacking owners or pipeline tests quickly becomes stale documentation.

### 23.1. What Goes into an ADR?

~~~text
Decision: Secure contract for report export workflow

Business goal:
  Allow authorized users to export reports asynchronously.

Security invariants:
  - No cross-tenant report export
  - No export without required authorization
  - No raw user credential forwarded into queue
  - No duplicate side effect for one operation
  - No success claim before actual completion

Trusted inputs:
  - Verified user/session from identity boundary
  - Resource/tenant state from domain database
  - Workload identities from approved PKI/IAM

Service boundaries:
  API -> Policy -> DB/Outbox -> Queue -> Worker -> Storage

Delegation:
  Scoped operation, action, tenant, report, expiration;
  reauthorization at execution when policy requires.

Delivery semantics:
  At-least-once, dedup by event_id and operation_id.

Error behavior:
  Policy unavailable => deny/defer
  Unknown commit => query operation, retry idempotently
  Invalid event version => quarantine
  Storage failure => job.failed, no completed event

Data protection:
  Minimal event fields, no token/report body in logs or DLQ.

Compatibility:
  Explicit schema version and rollout policy.

Tests:
  Spoofed identity, cross-tenant, duplicate delivery,
  token expiry, revoked role, timeout-after-commit, old consumer.

Owners:
  Reporting, Security, Platform, Data governance.
~~~

An ADR records technical decisions; concrete contracts still require API/event specifications, tests, and operational configuration.

## 24. Case Study: Export Job Written to Wrong Tenant

**Context:** A multi-tenant SaaS has Report API, Export Worker, a queue, and object storage. A developer added a `tenant_id` field to messages so the worker knows where to write files, without specifying the trusted source of the field.

### 24.1. Insecure Design

~~~text
Client -> Report API:
  { "report_id": "R7", "tenant_id": "T12" }

Report API -> Queue:
  { "report_id": "R7", "tenant_id": "T12",
    "actor_id": "U42", "authorized": true }

Worker:
  trust authorized == true
  read report R7
  write to storage path tenant/T12/
~~~

An attacker or compromised service can inject/alter `tenant_id` or `authorized`. The worker holds permissions to read all data; a single boolean field becomes a policy bypass.

### 24.2. Improved Contract

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Report API
    participant P as Policy
    participant D as DB and Outbox
    participant Q as Queue
    participant W as Export Worker
    participant S as Storage
    C->>A: Request export R7
    A->>A: Verify user and tenant
    A->>D: Load R7 within verified tenant
    D-->>A: Resource state
    A->>P: Authorize user+action+R7
    P-->>A: Allow or Deny
    alt Allowed
        A->>D: Commit job + outbox (same transaction)
        A-->>C: 202 accepted + operation_id
        D->>Q: Relay committed event
        Q->>W: Deliver job (may retry)
        W->>D: Load committed job and check state
        W->>P: Reauthorize / validate scoped capability
        P-->>W: Decision
        W->>S: Write only authorized tenant object
        W->>D: Commit job outcome
    else Denied
        A-->>C: Denied, no job
    end
~~~

### 24.3. Invariants to Prove

1. Clients never determine tenant via unchecked fields.
2. API only creates jobs for real resources the principal is authorized to access.
3. Worker verifies job scope and provenance, never trusting self-asserted `authorized=true`.
4. Storage credentials prevent the worker from writing/reading out of scope or have equivalent compensating controls.
5. Duplicate messages never generate unintended files, data reads, or notifications.
6. Permission changes during queueing are handled per explicit policy.
7. `file.created` differs from `downloaded`; notification contracts reflect actual effects.
8. Every critical error emits an event without leaking data to logs or DLQs.

### 24.4. Verification Scenarios

- Change `tenant_id` from T9 to T12 in the request or message.
- Re-send an event with an already-completed `operation_id`.
- Revoke user permissions before the worker executes.
- Shut down the policy service and attempt an export.
- Time out at the API after the transaction commits, then retry.
- Inject storage failures while a file is being created.
- Run a consumer with an unsupported event schema version.
- Send payloads containing signed URLs, tokens, and log-injection strings.

Outcomes must be reconciled across API, database, storage, events, and audits—not just the response.

## 25. Common Anti-Patterns

**"It's internal, so no auth needed."** Network topology does not prove identity or permissions. A compromised service can call other endpoints.

**"OpenAPI is enough for a contract."** OpenAPI usually omits trusted sources for actor/tenant, permission validity windows, or retry semantics.

**"A signed token means all permissions are valid."** Token authentication and resource-level authorization are separate decisions.

**"The queue validated it, so the worker skips checks."** Queues protect transport, not current policy/tenant state.

**"Timeout means failed."** Commit may have occurred; blind retries create duplicate side effects.

**"Outbox gives exactly-once."** Outbox provides database atomicity and durable event emission, yet publish/consume can still repeat.

**"Adding an event schema field is compatible."** New fields affecting permissions or state can cause old consumers to misinterpret them.

**"Unknown enum defaults to allow."** Unknown permission-related values must be denied/handled safely.

**"Success from policy equals business success."** Policy allow does not prove DB commit or exported files.

**"Logging every payload aids debugging."** This can expose tokens, customer data, signed URLs, and create a new attack surface.

**"Retrying at every hop boosts reliability."** Layered retries cause request storms; enforce budgets and idempotency.

**"Putting user credentials in queues is more convenient."** Creates token-leak risks, wrong audiences, and mismatched lifetimes.

**"Client-supplied correlation ID means actor is verified."** Correlation supports tracing, not authorization.

## 26. Security Contract Review Checklist

- [ ] Identified assets, sensitive actions, and end-to-end security invariants.
- [ ] Listed all services, producers, consumers, and trust boundaries.
- [ ] Documented owners for API/events, policies, data, and incidents.
- [ ] Distinguished caller workload, initiator, executor, and delegation.
- [ ] Authenticated workloads and users via authoritative sources; never trust self-asserted headers/bodies.
- [ ] Enforced authorization by action/resource/tenant, including batch/queue/worker paths.
- [ ] Contract clearly states preconditions, postconditions, and forbidden inferences.
- [ ] Requests/responses have schemas, versions, input bounds, and semantic descriptions.
- [ ] Unknown security values and missing mandatory fields never turn into allow.
- [ ] Defined when requests are accepted, queued, committed, completed, and failed.
- [ ] Timeouts/unknown outcomes have idempotency and status lookup/reconciliation.
- [ ] Retry budgets, deadlines, and backoff prevent retry storms.
- [ ] Messages have trusted provenance, event ID, operation ID, schema version, and replay policy.
- [ ] Duplicate/out-of-order events are handled and state is checked before side effects.
- [ ] Specified permission validity when workers process delayed jobs.
- [ ] Tenant isolation verified at both application and data/storage boundaries as appropriate.
- [ ] Outbox/transactions protect dual-writes where business rules require.
- [ ] Never claim exactly-once without genuine end-to-end guarantees.
- [ ] Failure policies for IdP, KMS, policy engine, queue, DB, and storage are documented.
- [ ] Data minimization, retention, and access controls apply to logs, traces, audits, and DLQs.
- [ ] Contract versioning covers compatibility tests, rollout, migration, and rollback.
- [ ] CI/CD runs schema, consumer contract, and negative security tests.
- [ ] Tested cross-tenant, spoofed identity, revoked rights, policy timeouts, and duplicate delivery.
- [ ] Monitoring tracks version mismatches, authz failures, retries, event lag, and missing sources.
- [ ] Residual risks, compensation limits, and architectural decisions are approved.

## 27. Applied Exercise

**Context:** A training platform has three services: Enrollment API, Payment Service, and Course Access Service. Users enroll in a course, pay, and receive access. Payment events can be redelivered, and provider notices can arrive late; access can be revoked if a transaction is refunded.

Write an inter-service contract addressing:

1. Which party owns payment validity and which source confirms it?
2. Does Enrollment API pass user identity or only an `operation_id`/capability?
3. How does Course Access Service verify tenant, course, principal, and payment status?
4. What `event_id`, `schema_version`, `operation_id`, and source verification must `payment.completed` carry?
5. If the provider sends the same webhook three times, does the system grant access three times?
6. If a refund happens before a delayed `payment.completed` event is processed, how do you avoid reopening access?
7. If Payment Service times out after recording payment, how does the client retry?
8. If the policy engine fails, may access granting proceed?
9. When changing the payment event version, how do older consumers handle new fields?
10. Which audit events are needed to investigate an improperly granted access right?

### 27.1. Solution Hints

- Only Payment Service may confirm payment status via verified data; provider webhooks require source authentication and anti-replay.
- Enrollment/Course Access must not trust a client-sent `paid=true` field.
- Use `operation_id` and `event_id` for dedup; use a versioned/sequenced state machine so late events cannot reverse refund states.
- Grant access only after verifying principal/course/tenant and valid business state per policy.
- If permissions cannot be verified, defer or deny sensitive operations—never fail open.
- Define a dedicated contract for refunds, access revocation, disputes, and irreversible effects (user already viewed/downloaded materials).
- Include negative contract tests for duplicates, out-of-order, cross-tenant, unauthorized producers, and timeout-after-commit.

## 28. Conclusion

**Contracts between services** in secure distributed composition are not merely endpoint definitions or JSON schemas. They are the set of invariants, assumptions, and security commitments defining **who is trusted, on what evidence, within what scope permissions apply, what semantics data carries, when outcomes are recognized, and how distributed failures must be handled**.

When every service enforces the contract, the system can uphold **least privilege, secure defaults, complete mediation, defense in depth, and fail secure** across the entire chain. When contracts are vague, individually safe components can combine into severe vulnerabilities: wrong tenant, wrong permissions, double processing, late events, or false success.

During architecture reviews, pick a sensitive operation and ask: **"If every message can be delayed or duplicated, a service can be compromised, and policies can change mid-flow, which security invariants still hold, by what mechanism, and how are they tested?"** A solid contract answers this question before deployment.
