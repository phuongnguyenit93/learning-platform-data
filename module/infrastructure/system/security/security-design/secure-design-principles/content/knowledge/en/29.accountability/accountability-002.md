# Action Traceability

**Action traceability** is the ability to trace an operation from the **initiating subject**, through authentication and authorization decisions, to the **executing systems, modified data, and final outcome**. When an incident occurs, the system must hold enough evidence to answer: *Which person or workload requested what? On whose behalf? Against which resource? At what time? Under what authority? Which steps actually completed, failed, or retried?*

Within the **Accountability** chapter of the **Secure Design Principles** module, traceability turns the principles of **least privilege, secure defaults, defense in depth, trust boundary identification, attack surface reduction, and fail-secure error handling** into inspectable evidence. Responsibility cannot be attributed from a single log line like `request completed` or from finding an access token in request history.

Traceability **does not mean surveilling all user content**. Good design records the exact facts needed to explain and audit actions, protects trace integrity, while **minimizing personal data collection and strictly avoiding raw credentials**.

## Learning Objectives

After this lesson, you can:

1. Distinguish **application log**, **audit trail**, **distributed trace**, **business event**, and **change history**; understand what evidence each system can and cannot provide.
2. Design an action record following the structure **actor – onBehalfOf – action – resource – decision – outcome – context** with identifiers for cross-service correlation.
3. Trace actions across API Gateway, PDP/PEP, microservices, queues, schedulers, workers, and third-party services, even when messages are retried or arrive out of order.
4. Protect provenance, completeness, integrity, timing, and access rights of traces; detect gaps and signs of tampering.
5. Choose safe audit write strategies across transactions, network faults, or collector outages; balance security obligations with availability by action category.
6. Build investigative queries, test suites, and pre-deployment architecture review checklists.

## 1. A Single Action Can Traverse Multiple Systems

**Scenario:** accounting employee An approves expense request `REQ-204` in a SaaS application. The flow may involve:

1. Browser sends `POST /expenses/REQ-204/approve`.
2. Gateway authenticates the token and routes the request to `expense-service`.
3. Service verifies tenant, current state, and `expense.approve` permission via policy.
4. Database updates `SUBMITTED → APPROVED`.
5. Outbox emits `ExpenseApproved`; queue delivers it to a worker.
6. Worker notifies the accounting system and receives a confirmation result.

An `HTTP 200` line at the Gateway **does not prove** every step completed. An `ExpenseApproved` message in the queue also **does not prove** An was authorized to approve; it only shows a producer emitted a message with that name. Evidence pieces must be linked together.

```mermaid
sequenceDiagram
    autonumber
    actor U as An - initiator
    participant G as API Gateway
    participant S as Expense Service / PEP
    participant P as Authorization PDP
    participant DB as Transaction DB + Outbox
    participant Q as Event Broker
    participant W as Accounting Worker
    U->>G: Approve REQ-204 (request ID)
    G->>G: Verify principal
    G->>S: Command + trusted identity context
    S->>P: Subject, action, resource, context
    P-->>S: Permit / Deny + decision ID
    alt Permit and valid business preconditions
        S->>DB: State transition + audit intent + outbox
        DB-->>S: Commit + resource version
        S-->>G: APPROVED
        G-->>U: Response
        DB->>Q: Publish event ID, causation ID
        Q->>W: Event (may redeliver)
        W->>W: Verify source, deduplicate
        W-->>Q: Acknowledge
    else Denied or error
        S-->>G: Deny / Conflict / Error
        G-->>U: Corresponding response
    end
```

To investigate, one must see **the decision**, **the committed change**, **asynchronous tasks**, and **the actual outcome**. Never assume these steps complete simultaneously.

## 2. Logs, Traces, Audits, and Business Events: Use Each for Its Purpose

| Data Type | Primary Question | Example | Limitations |
|---|---|---|---|
| **Application/diagnostic log** | What is each component doing or failing on? | `db timeout`, `queue lag=12s` | May be sampled, lack actor context, change across releases |
| **Distributed trace** | Which services/spans did the request traverse, and how long did it take? | `trace_id`, `span_id`, dependency latency | Not inherently business evidence; traces may be sampled or dropped |
| **Audit trail** | Who performed or was allowed to perform a critical action and what was the outcome? | `expense.approve`, actor, resource, decision, outcome | Requires provenance, retention, integrity, and read-access guarantees; not trustworthy merely because it is named "audit" |
| **Business event** | Which business state occurred? | `ExpenseApproved`, resource version | Serves workflows, may not capture full actor/policy/evidence |
| **Change history** | Which values changed from before to after? | `state: SUBMITTED → APPROVED` | Does not explain who held authority or which command triggered the change |
| **Security alert** | What looks anomalous or needs response? | Burst of admin role grants, sudden policy edits | Alerts are analytical findings; raw evidence is still required to verify |

**Audit trails serve accountability; distributed traces serve execution observability.** Both can link via `trace_id`, but neither should replace the other. For instance, if tracing samples only 1% of requests, mandatory audits of IAM changes must still be recorded per policy without dropping according to trace sampling rates.

### 2.1. Three Levels of "Evidence"

A mature system should distinguish:

- **Command received:** API received the request; not guaranteed to be authorized or executed.
- **Decision made:** authn/authz mechanism returned Allow/Deny; data not guaranteed committed.
- **Executed:** business operation or side effect completed with a state trail; may still require confirmation from an external system.

When a transaction fails mid-flow, audit records must reflect the accurate **outcome** (such as `DENIED`, `COMMITTED`, `FAILED_AFTER_COMMIT`, `PENDING_EXTERNAL_CONFIRMATION`), avoiding logging `SUCCESS` merely because the controller invoked a call without throwing immediately.

## 3. Defining Action Record Structure

An audit event should contain stable field groups protected according to purpose:

| Group | Example Fields | Why Needed? |
|---|---|---|
| **Event identity** | `event_id`, `schema_version`, `event_type` | Prevent confusion/duplicates, enable controlled schema evolution |
| **Initiator / source** | `actor_id`, `actor_type`, `authn_method` | Know which user, service, scheduler, or admin initiated |
| **Delegation** | `on_behalf_of`, `delegation_id`, `workload_id` | Separate final executor from original requesting principal |
| **Action / resource** | `action`, `resource_type`, `resource_id`, `tenant_id` | Pinpoint affected object and blast radius |
| **Decision** | `decision`, `policy_version`, `decision_id` | Know why the action was allowed/denied at an auditable level |
| **Outcome** | `outcome`, `before_version`, `after_version`, `error_class` | Distinguish authorization decision from commit/side-effect outcome |
| **Flow correlation** | `correlation_id`, `trace_id`, `causation_id`, `job_id` | Link distributed events and asynchronous jobs |
| **Time / provenance** | `occurred_at`, `recorded_at`, `service_id`, `environment` | Establish processing timestamps, emitter identity, and recording lag |

Not every event requires every field. Records must contain **enough information to prove what occurred** while avoiding copying sensitive payloads unnecessarily. For permission changes, `old_role` and `new_role` may be needed; for data reads, resource IDs and row counts suffice instead of full contents.

### 3.1. Structured Audit Event Example

```json
{
  "schema_version": 1,
  "event_id": "audit-7f1c",
  "event_type": "expense.approve.committed",
  "occurred_at": "2026-12-03T04:12:01.328Z",
  "recorded_at": "2026-12-03T04:12:01.390Z",
  "actor": {
    "type": "human",
    "id": "user:an",
    "authentication_level": "mfa"
  },
  "executing_workload": "expense-service",
  "on_behalf_of": "user:an",
  "action": "expense.approve",
  "resource": {
    "type": "expense-request",
    "id": "REQ-204",
    "tenant_id": "alpha",
    "version_before": 8,
    "version_after": 9
  },
  "authorization": {
    "decision": "Permit",
    "decision_id": "dec-f87a",
    "policy_version": "expense-policy-v12"
  },
  "outcome": "COMMITTED",
  "correlation_id": "corr-4f92",
  "trace_id": "trace-9ad2",
  "causation_id": "command-52ac",
  "source": {
    "service": "expense-service",
    "environment": "production"
  }
}
```

This is an **illustrative schema**; IDs are shortened for readability rather than matching standard production trace lengths. Do not assume the fields above are self-authenticating: `actor` and `on_behalf_of` must originate from a **verified** principal and delegation context, never copied verbatim from client JSON.

A field `actor_id=user:an` **does not by itself prove the human An actually pressed the button** if the account was compromised, a token was stolen, or support staff used impersonation. Audit records must capture authentication level, delegation mechanism, and related evidence within privacy limits.

## 4. Designing Correlation Identifiers and Causal Relationships

Distinct IDs serve distinct purposes and must not be conflated into one:

| Identifier | Purpose | Important Characteristics |
|---|---|---|
| `request_id` | Identifies a single HTTP request attempt | One operation may have multiple requests due to retries |
| `trace_id` | Links spans within one distributed execution | Crosses services; typically for telemetry, not authorization |
| `span_id` | Identifies a sub-unit of work | A trace holds many spans with parent/child relationships |
| `correlation_id` | Groups requests/jobs belonging to the same workflow | May outlive a single trace; must be sanitized/normalized |
| `causation_id` | Points to the direct event/command that caused this step | Helps construct causal graphs, including across queues |
| `event_id` | Distinguishes a single emitted event | Supports deduplication; does not replace source signatures/auth |
| `idempotency_key` | Links retries of the same intent to avoid duplicate effects | Must be bound to scope, principal, and parameters; not proof of permission |
| `resource_version` | Identifies data revision before/after transition | Detects commit ordering and lost updates |

**Trace ID is not proof of identity.** A client can forge `traceparent` or `X-Correlation-ID`; the system may accept them for observability **after validating format, size limits, and trust boundaries**, or mint fresh IDs at the edge. Never use client-originated IDs for authorization decisions or assume a span created by another service is authentic.

### 4.1. Time and Ordering Are Not Just Timestamps

In distributed systems, clocks drift and messages may be redelivered or delayed. Therefore:

- Store `occurred_at` from the emitting source and `recorded_at` from the receiving system to observe transmission/ingestion lag.
- Synchronize clocks across nodes and monitor skew; prefer server timestamps over client-supplied times.
- Use `aggregate_version`/sequence from an authoritative source to establish mutation order **for a given entity**.
- Use `causation_id` and parent-child spans to establish causal links; never infer "event A caused B" purely because A's timestamp precedes B's.
- During failure recovery, distinguish event **generation**, **commit**, **publication**, and **ingestion** order.

**Never assume a single global clock or total order across the system.** If business logic demands strict ordering, design an authoritative sequence/transaction source and concurrency controls.

## 5. Identity Across Service Chains: Who Initiated, Who Executed?

An action may be triggered by an employee and later executed by a workload. Record both roles explicitly:

```text
Initiator: user:an
Authenticated caller at service B: workload:expense-service
Delegation/on-behalf-of (if verified): user:an
Executing actor at current step: workload:accounting-worker
Business action: expense.approve / accounting.record
Resource: expense:REQ-204
```

At each hop, ask: **how does the target service authenticate the calling service and verify its authority to act on someone's behalf?**

- Access tokens require matching `issuer`, `audience`, scopes, expiration, and applicable constraints; do not blindly forward user tokens to every downstream service.
- Workload identity via mTLS or machine identity proves *which service is calling*, not that the service is permitted to approve arbitrary user requests.
- External `X-User-Id`, `X-Tenant-Id`, `X-Actor`, or message payload fields are not authoritative unless verified at a trust boundary.
- For tasks handed off to background jobs, use a clearly scoped delegation model: original subject, permitted action, tenant, expiration, revocation condition, origin, and command ID. Never push raw access/refresh tokens onto a queue merely so a worker "knows who the user is."
- If an operation runs via a scheduler with no direct user, log `actor_type=system`, `service_account`, or `schedule_id`; do not arbitrarily attribute it to an administrator's name.

### 5.1. Impersonation and Delegated Administration

Sometimes support staff are permitted to "view as customer." Audit records must capture **the real operator**, **the legitimately impersonated user**, reason, scope, expiration, and approval if required.

Example:

```json
{
  "actor": "support-agent:17",
  "acting_as": "customer:81",
  "delegation_type": "approved_support_impersonation",
  "delegation_reference": "support-case:SC-90",
  "action": "customer.profile.read",
  "resource": "customer:81",
  "outcome": "ALLOWED_AND_EXECUTED"
}
```

If the audit only logs `customer:81`, the system may falsely blame the customer. Impersonation permissions must be tightly restricted, monitored, and audited under dedicated policies.

## 6. Traceability Across Messages, Queues, and Background Tasks

Asynchronous systems decouple when a user submits a request from when data mutates. Workers may run minutes later under a different service identity, retry, or receive the same message multiple times.

### 6.1. Flow Path and Junctions

```mermaid
flowchart LR
    A["HTTP command: command-52ac"] --> B["DB commit: expense v9"]
    B --> C["Outbox: event-1001"]
    C --> D["Broker delivery #1"]
    C --> E["Broker redelivery #2"]
    D --> F["Worker processing: attempt-1"]
    E --> G["Worker processing: attempt-2"]
    F --> H["External accounting reference"]
    G --> I["Deduplicated: no second effect"]
```

Relationships to preserve:

1. `command_id` is the business command accepted after authentication.
2. Transaction persists **the new state record** and **the outbox event**, plus command/audit references.
3. Publisher emits events carrying `event_id`, `aggregate_id`, `aggregate_version`, `correlation_id`, `causation_id`.
4. Consumer records each attempt and business result; on duplicates, record `DUPLICATE_IGNORED` or an equivalent status.
5. When calling an external service, store the reference/idempotency key and verified outcome; never assume success merely because the request was sent.

**An event may be delivered multiple times while corresponding to only one business mutation.** Audits must distinguish `delivery_attempt` from `business_effect`; do not count each delivery as another user execution.

### 6.2. Protecting Correlation Metadata in Messages

The broker is not necessarily a complete trust boundary:

- Authenticate publishers/consumers and restrict topic/queue read/write access per workload.
- Accept events only from authorized producers; validate schema, version, resource ID, tenant, and command context.
- Tie `actor`/`on_behalf_of` references to trusted command/authorization records rather than treating metadata headers as standalone authorization proof.
- Never place tokens, cookies, private keys, or overly sensitive data into messages solely for tracing.
- Limit retained metadata, enforce TTL/retention, and protect DLQs where failed messages may linger.

Even if a third-party message carries a signature or source identifier, the consumer must still verify authorization and state transitions. **Source authentication does not prove the business action is currently valid.**

## 7. Binding Audit to Transactions: Never Report Success Before Commit

For trustworthy trails, critical data mutations should bind **business data writes and durable audit intents/events** in the same transaction where appropriate.

### 7.1. Risks of Logging Outside the Transaction

```text
1. Service logs "APPROVED".
2. DB UPDATE fails / transaction rolls back.
3. Investigator sees "APPROVED" log, assumes request was approved.

Or:
1. DB UPDATE commits successfully.
2. Service crashes before emitting audit event.
3. Data changed without corresponding audit record.
```

Both cases undermine action explainability. The **transactional outbox** pattern durably records business-change events within the same transaction for later delivery to the audit pipeline or event broker.

### 7.2. TypeScript Pseudocode

```typescript
async function approveExpense(httpRequest) {
  const principal = await requireVerifiedPrincipal(httpRequest);
  const input = validateApproveCommand(httpRequest);
  const commandId = getOrCreateScopedCommandId(httpRequest, principal);

  return database.transaction(async (tx) => {
    const expense = await tx.expenses.findForUpdate({
      id: input.expenseId,
      tenantId: principal.tenantId
    });
    if (!expense) return http404();

    const decision = await authorization.evaluate({
      subject: principal,
      action: "expense.approve",
      resource: expense
    });
    if (decision.effect !== "Permit") {
      // Record decision denial per separate audit policy; commit no mutation.
      return http403();
    }
    if (expense.state !== "SUBMITTED") {
      return http409({ code: "INVALID_STATE" });
    }

    const result = await tx.expenses.approveIfVersionMatches({
      id: expense.id,
      tenantId: principal.tenantId,
      expectedVersion: expense.version,
      approvedBy: principal.id
    });
    if (result.updatedCount !== 1) {
      return http409({ code: "CONCURRENT_CHANGE" });
    }

    const auditEvent = {
      eventId: newRandomEventId(),
      type: "expense.approve.committed",
      actorId: principal.id,
      tenantId: principal.tenantId,
      resourceId: expense.id,
      beforeVersion: expense.version,
      afterVersion: expense.version + 1,
      decisionId: decision.id,
      policyVersion: decision.policyVersion,
      commandId,
      traceId: serverTraceId(),
      outcome: "COMMITTED"
    };

    // Audit/outbox must commit alongside business state when mandatory.
    await tx.auditOutbox.insert(auditEvent);
    return http200({ id: expense.id, state: "APPROVED" });
  });
}
```

This is **architectural pseudocode**, not standalone runnable code. Idempotency, transaction callback handling, proper rollback, and retry limits must be implemented. HTTP responses must be sent only after the transaction truly commits; returning a value inside a callback does not guarantee transaction commit in every library.

Recording `Permit` does not prove business preconditions passed. If the action fails after PDP authorization, record an accurate final outcome. For commands denied **before a transaction**, denial audits need a dedicated durable mechanism; do not place denial events inside a transaction bound to roll back and assume they persist.

### 7.3. Simplified SQL Pattern

```sql
BEGIN;

UPDATE expense_requests
SET state = 'APPROVED',
    approved_by = :verified_actor,
    version = version + 1
WHERE id = :expense_id
  AND tenant_id = :verified_tenant
  AND state = 'SUBMITTED'
  AND version = :expected_version;

-- Proceed only if UPDATE affected exactly one row.
-- Then write the committed event to the outbox in the same transaction.
INSERT INTO audit_outbox
    (event_id, command_id, resource_id, action, actor_id,
     before_version, after_version, outcome)
VALUES
    (:event_id, :command_id, :expense_id, 'expense.approve',
     :verified_actor, :expected_version, :next_version, 'COMMITTED');

COMMIT;
```

The SQL above is a **conceptual illustration**, not production-safe code to run directly: verifying affected row counts, inserting into the outbox only when exactly one row changed, exception handling, transaction isolation, authorization, and idempotency must be implemented separately. Never skip the UPDATE condition check and insert an outbox row anyway to fabricate a success audit.

## 8. Trails Must Be Trustworthy: Integrity, Completeness, and Tamper Resistance

An audit record stored in the same database as business data can be modified or deleted by anyone with DB admin privileges. Logs written solely to stdout can be lost when a Pod dies or retention expires. Design must therefore evaluate **evidence strength** against the threat model.

| Property | Question | Controls |
|---|---|---|
| **Provenance** | Are we sure which service emitted the event? | Workload authentication, mTLS/trusted channels, schemas, and signatures where appropriate |
| **Integrity** | Can event modification be detected? | Narrow write permissions, immutable/write-once storage, or suitable hash/signature verification |
| **Completeness** | Can we tell if events were lost or omitted? | Outbox, idempotent delivery, sequences, reconciling state against events |
| **Ordering** | Can commit order be reconstructed? | Authoritative aggregate versions/sequences; do not rely solely on timestamps |
| **Investigative availability** | If production fails, is evidence still readable? | Separate backup/log storage domain, restore plans, and emergency read permissions |
| **Privilege abuse resistance** | Can a compromised admin erase their own tracks? | Separation of duties, separate deletion permissions, auditing log-admin operations |
| **Confidentiality** | Do logs leak sensitive data? | Redaction, field allowlists, encryption, IAM, retention |

### 8.1. Tamper-Evident Does Not Mean Tamper-Proof

A system can hash each event and chain it to the previous hash:

```text
entryHash[i] = H(
  canonicalSerialize(entry[i]) || entryHash[i-1]
)
```

Hash chains detect alterations or breaks **if a trusted comparison reference is held independently**. If an attacker can alter logs, all hashes, and the comparison anchor, they can rebuild the chain. Therefore, hash chains require checkpoints signed/exported to a separate trust domain, periodic verification, gap-handling rules, and logs of verification runs.

Signing individual events or placing logs in immutable object storage also does not completely solve **a compromised producer emitting false events from the start**. Combine source controls, authorization, data consistency checks, and cross-system evidence.

### 8.2. Reducing Reliance on a Single "Super Account"

Never allow routine operational accounts to simultaneously initiate transactions, edit authorization policies, delete audit logs, and delete backups. Instead, segregate privileges:

- Business producers only **append** schema-compliant events, without editing/deleting historical events.
- Collectors/ingestors have receive-and-store rights, unable to mutate business state.
- Analysts have scoped read access without write or delete rights.
- Policy-driven retention/deletion administration uses a separate role whose actions are audited.
- Signing keys, archive read rights, and emergency retrieval are bounded, monitored, and subject to rotation policies.

Never store credentials used to protect logs inside the logs themselves or where an attacker can easily read them from a compromised workload.

## 9. Privacy and Data Minimization in Traceability

Traceability does not permit logging every request/response body. Audit trails frequently hold data directly linkable to individuals or businesses, making the audit trail itself **an asset requiring classification and protection**.

### 9.1. What to Log vs. What Not to Log

| Log When Needed | Do Not Log Verbatim |
|---|---|
| Verified actor ID, identity type, workload ID | Passwords, access tokens, refresh tokens, cookies/session IDs |
| Action, resource type, appropriate resource ID/tenant ID | Full financial payloads, health records, private messages |
| Authorization decision, policy version, outcome | Private keys, API keys, HMAC secrets, OTP/recovery codes |
| Aggregate version, affected row count, standardized error code | Query strings containing secrets, Authorization headers, raw form data |
| Controlled trace/correlation/causation IDs | Full presigned URLs or bearer capabilities granting access |
| Minimal before/after fields sufficient to prove mutation | Full record copies kept "just in case" |

When before/after comparison is required, prefer status codes, role IDs, versions, changed-field sets, or purpose-built hashes. **Hashing a guessable value** like an email or phone number does not make it anonymous; pseudonyms, keyed HMAC with protected keys, or suitable tokenization may be required.

### 9.2. Data Controls Across Every Layer

- **Producer:** enforce event schemas and field allowlists; never call `JSON.stringify(request)` to build audits.
- **Transport:** encrypt, authenticate services, verify sources, and restrict authorized readers/subscribers.
- **Storage:** classify logs, encrypt at rest where appropriate, enforce least-privilege read access, retention, and backups.
- **Search/analytics:** keep PII or secrets out of unnecessary indexes; enforce authorization by tenant and purpose.
- **Investigative export:** enforce separate authorization for log exports, filter data, and audit the lookup/export actions themselves.
- **Deletion/expiration:** enforce retention schedules per applicable contracts/laws/policies, including handling backups and legal holds for active investigations.

Retention and deletion mandates vary by jurisdiction and data category. Never design a policy of "keep all logs forever for security."

## 10. When the Audit Pipeline Is Unavailable

Collector, broker, or storage outages create two opposing risks: **losing evidence** or **disrupting the entire service**. No single choice fits every action; classify by impact and recording obligation.

| Action Type | Examples | Handling When Mandatory Trail Cannot Be Written |
|---|---|---|
| Permission/key/secret changes | Granting admin role, rotating signing rights, changing policy | Usually must halt when durable audit per policy is unavailable |
| Sensitive transaction changes | Approving payments, raising limits, deleting critical data | Combine transaction + durable audit/outbox or reject if mandatory evidence cannot be saved |
| Sensitive data reads | Exporting records, bulk reads | Check audit obligation; throttle or deny if unmet |
| Low-risk reads/access | Viewing public pages, health endpoints | May favor availability with bounded telemetry degradation |
| Optional diagnostic logs | Debug timing, sampled spans | May drop/sample with monitoring, avoiding memory or disk exhaustion |

A sound pattern is **writing a durable local audit intent/outbox inside the transaction** and shipping asynchronously to the central store. During temporary collector outages, business operations may continue **only if** the recording obligation is durably satisfied locally and backlog stays within limits. If the outbox is full or cannot write, actions requiring mandatory auditing must be blocked per policy.

### 10.1. Bounding Backlog and Preventing Audit From Becoming a DoS Vector

- Audit queues require capacity caps, age limits, retry limits, and monitoring; never grow RAM/disk unbounded.
- Support idempotent replay, sequence-gap checks, protected dead-letter queues, and reconciliation.
- Never let callers inject huge audit payloads or unbounded-cardinality metric labels.
- Apply backpressure/circuit breakers and classify critical actions to choose appropriate degradation.
- Return clear infrastructure errors; do not tell users `403 Forbidden` when the actual cause is collector unavailability and policy requires audit.
- Test scenarios where the database commits but the broker fails to receive; never treat outbox insert success as final delivery.

**Fail safe** here means preventing high-risk operations from proceeding without mandatory evidence, without turning optional debug logs into a single point of failure blocking every request.

## 11. Reconstructing an Incident: From an Anomalous Permission Change

**Context:** at 09:10 the system detects that a service account was suddenly assigned a production admin role. Shortly afterward, multiple data export commands appear. Investigators need to determine whether the actions were legitimate or resulted from a leaked CI token.

Investigation steps:

1. Locate the `iam.role_binding.created` audit event with resource, target role, caller, workload, and `decision_id`.
2. Cross-check the principal and **authentication source**: human with MFA or service account? Was there JIT/approval and an expiration bound?
3. Link `correlation_id`/`causation_id` back to the originating command and pipeline/PR/deploy if available; never treat client-supplied trace IDs as sole proof.
4. Check before/after binding versions and actual IAM state: did the role really commit, or was a request merely received?
5. Inspect all operations occurring after the permission change: `data.export.requested`, jobs, object storage downloads, and egress events.
6. Compare API logs, outbox, IAM, and storage access; any single source could be incomplete or tampered with.
7. If a leaked token is confirmed, revoke the credential, inspect issuance time/source, and trace all impacts. Preserve evidence per policy.

Example fields to link:

| Event | Subject | Resource | Outcome | Link |
|---|---|---|---|---|
| `iam.role_binding.create` | `workload:ci-runner-3` | `role:prod-admin` | `COMMITTED` | `command:90`, `policy:v7` |
| `deployment.apply` | `workload:deploy-controller` | `release:r61` | `COMMITTED` | Caused by `command:90` if genuinely same workflow |
| `export.job.create` | `user:operator-9` | `dataset:customers` | `ACCEPTED` | `job:XP-4` |
| `export.job.execute` | `workload:export-worker` | `job:XP-4` | `COMPLETED` | `event:404` |
| `object.download` | Verified download identity/channel | `object:XP-4` | `DELIVERED` per log source | `job:XP-4` |

Table IDs are illustrative only. **Never assume a causal relationship** simply because two operations occurred close in time; verify via command references, approvals, resource versions, or authoritative logs.

### 11.1. Illustrative Investigative Query

```sql
SELECT
  occurred_at,
  event_id,
  actor_id,
  executing_workload,
  action,
  resource_id,
  outcome,
  decision_id,
  policy_version,
  correlation_id,
  causation_id
FROM audit_events
WHERE tenant_id = :authorized_tenant
  AND resource_id = :target_resource
  AND occurred_at >= :from_time
  AND occurred_at < :to_time
ORDER BY occurred_at, event_id;
```

This query is suggestive only. Protect the log search API itself: investigators must be authorized by tenant/scope/case ID and sensitive event class, preventing the search endpoint from becoming a data exfiltration vector or allowing enumeration of another tenant's resources. For concurrent or out-of-order events, check sequence/version/causation instead of treating `ORDER BY occurred_at` as absolute truth.

## 12. Designing a Controlled Audit System

A reference architecture:

```mermaid
flowchart LR
    A["Domain services + PEP/PDP"] --> B["Transactional audit outbox"]
    B --> C["Publisher with retry / dedupe"]
    C --> D["Authenticated collector"]
    D --> E[("Protected audit store")]
    E --> F["Audit search API / RBAC"]
    F --> G["Incident responders"]
    E --> H["Integrity verification / checkpoints"]
    H --> I["Independent trusted anchor"]
```

Architectural decisions:

1. **Event source:** events originate from actual actions or state transitions, not just HTTP request-handling logs.
2. **Schema and versioning:** changes are governed; required fields are enforced, optional fields have clear semantics, clients cannot write arbitrary attributes.
3. **Ingest:** authenticate producers, deduplicate, enforce payload size limits and per-workload quotas; monitor lag and gaps.
4. **Storage:** restrict edit/delete permissions, use verifiable tamper controls, encrypt, back up, and test recovery.
5. **Querying:** read-only roles, resource/tenant filtering, export protection; audit all audit accesses.
6. **Operations:** track completeness metrics, retention, integrity checks, and investigation procedures.

### 12.1. Trail Quality Criteria

| Criterion | How to Evaluate |
|---|---|
| **Coverage** | Which catalog of sensitive actions mandates auditing? Can any admin/worker path bypass it? |
| **Accuracy** | Does outcome match actual commit/side-effect results, or merely request receipt? |
| **Attribution** | Are actor, workload, delegation, authentication source, and actual target captured? |
| **Correlation** | Can request → policy → DB → event → worker → external outcome be linked? |
| **Integrity** | Are edits/deletions/gaps detectable, and is there an independent comparison anchor? |
| **Timeliness** | How much write/sync delay exists; when do alerts fire on lag? |
| **Availability** | Is evidence accessible if production or the collector fails? |
| **Privacy** | Do logs inadvertently retain secrets or excessive data? |
| **Retention** | Does storage conform to applicable retention durations, deletion rules, and legal/contractual holds? |

## 13. Common Design Pitfalls

| Flawed Design | Consequence | Improvement |
|---|---|---|
| Only logging `200 OK` at Gateway | Unknown whether DB committed or job finished | Record decision/outcome and audit in the resource-owning service |
| Recording `userId` from request body | Caller spoofs the initiator | Use verified principal; separate actor and delegation |
| Logging full request/response bodies | Leaks tokens, PII, and sensitive data into logs | Enforce field allowlists and producer-side redaction |
| Using 1% sampled tracing as audit | Loses most mandatory evidence | Dedicated unsampled durable audit pipeline |
| Logging `APPROVED` before DB commit | Reports success for rolled-back transactions | Tie audit outcome to commit/outbox |
| Storing audits only on Pod/local disk | Pod crash or deletion destroys evidence | Write durably, ship to protected store, monitor lag |
| Deploy admin can also delete audits | Attacker covers their tracks | Separate permissions and audit log-admin actions |
| Treating client trace ID as authentication | Enables spoofing / correlation poisoning | Validate IDs, authenticate every hop, bind trusted sources |
| Queue retries create multiple "success" logs | Misleads investigations on execution count | Separate delivery attempts from business effects via idempotency |
| Using timestamps as sole ordering | Wrong inferences under clock skew / late arrival | Aggregate version/sequence/causation |
| Dropping all audits on collector error while still changing IAM | No evidence of privileged operations | Fail closed or persist durable audit intent for mandatory actions |
| Halting public pages when collector fails | Optional audits cause a DoS | Classify audit obligations by risk; degrade within bounds |
| Uncontrolled audit search API | Audit store leaks cross-tenant data | RBAC/ABAC, tenant filtering, and auditing of search queries |

## 14. Practice Exercise: Tracing a Bulk Deletion Operation

**Context:** an enterprise SaaS lets administrators delete up to 1,000 records within their own tenant. A bulk-delete command creates a job processed asynchronously via a queue. A user cancels the job after 10 seconds, but the worker has already deleted some records. The next day, the customer asks who deleted 620 records, when, by which job, and whether any deletions crossed tenants.

Design:

1. Minimal audit structure for **delete request**, **authorization decision**, **job accepted**, **batch processed**, **job cancellation**, and **final outcome**.
2. How to preserve `actor_id`, `workload_id`, `job_id`, `correlation_id`, `event_id`, and `causation_id` across the queue.
3. How to distinguish "cancellation request received" from "cancelled before further deletion", especially while a worker is mid-batch.
4. How to ensure the reported deleted count reflects **transaction/DB outcomes**, not merely worker function calls.
5. How to detect message retries attempting to reprocess the same batch and protect tenant filters.
6. How to protect audits from operators trying to alter/delete evidence or leaking full record payloads.

A sound solution:

- API authenticates the admin, validates tenant and `records.bulk_delete` permission, checks quotas, and records `job.created` after durable job persistence.
- The job stores verified principal and scope without storing raw access tokens; workers run with workload identities and re-check scope/revocation per policy.
- Each batch uses idempotency/sequence and a transaction. Record actual deleted row counts, resource ranges or minimal reference IDs, and resource versions where appropriate.
- Cancellation takes effect only for uncommitted batches; explicitly record cancellation timestamp/action and final status `PARTIALLY_COMPLETED`, never reporting `CANCELLED` as though nothing was deleted.
- Audit events ship to a protected store via outbox, checked for completeness, with query authorization so customers view only their own tenant's evidence.

### 14.1. Minimal Test Matrix

| Test Case | Stimulus | Expected Result |
|---|---|---|
| Valid creation and execution | Authorized tenant A admin, job A | Links actor → decision → job → DB outcome |
| Cross-tenant attempt | Admin A submits tenant B resource ID | Denied; no B data exported or deleted |
| Actor spoofing | Client sends `X-Actor: admin-other` | Audit reflects verified principal, not header |
| Valid delegation | Support agent acting-as customer | Records both real agent and represented user |
| Denied action | Unauthorized user calls delete API | Policy-compliant denial trail, no data mutated |
| DB rollback | Audit intent created, transaction rolls back | No fabricated `COMMITTED` event |
| Outbox failure | Mandatory outbox write fails | No sensitive mutation commits outside policy |
| Publish retry | Publisher emits same event ID twice | Audit/consumer deduplicates, no double effect |
| Worker retry | Delete batch retried after timeout | At most one business effect per batch via idempotency |
| Job cancelled | Cancel sent mid-batch | Outcome shows committed count and unexecuted remainder |
| Out-of-order messages | `completed` arrives before `started` | Reconstructed via version/causation, not arrival order |
| Clock skew | Worker and API clocks differ | Investigation relies additionally on sequence/version/correlation |
| Sampled traces | Tracing retains only a fraction of spans | Mandatory audit remains complete |
| Compromised producer | Service emits incorrect actor ID | Source controls, cross-checked against principal/authz/state |
| Log injection | Resource name contains newline or fake JSON | Properly encoded / structured logging; no forged audit lines |
| Secret in request | Cookie/token in header | No raw credentials in audits or traces |
| Over-privileged auditor | Tenant A auditor queries tenant B resources | Cannot read or export tenant B audits |
| Unauthorized audit deletion | App operator tries modifying old logs | Blocked or produces tamper-evident proof |
| Collector disconnect | Ingest down for 10 minutes | Bounded backlog; high-risk actions follow policy, no mandatory loss |
| Backlog full | Outbox/disk near capacity | Backpressure / blocks sensitive tasks, no silent evidence loss |
| Backup restore | Audit storage restored behind head | Reconciles completeness/sequence and verifies checkpoints |
| Investigative query | Filter by actor, job, tenant, time | Correlatable results without leaking excess PII/secrets |

### 14.2. Architecture Review Checklist

- [ ] Catalog of sensitive actions mandating audit exists: IAM, keys, data, permissions, export, delete, approvals, and admin ops.
- [ ] Every event distinguishes initiating actor, executing workload, and on-behalf-of when delegated.
- [ ] Subject/tenant/action/resource derive from verified sources, never self-asserted caller fields.
- [ ] Audit captures decision and actual outcome, never equating "request received" with "committed".
- [ ] Event/schema versioning and appropriate correlation/causation/job/event IDs are present; ID provenance controlled at trust boundaries.
- [ ] Durable transaction-coupled mechanism exists for operations requiring mandatory audit.
- [ ] Worker/queue retries, duplicate events, and out-of-order delivery do not corrupt effect history.
- [ ] Timestamps are synchronized alongside aggregate versions/sequences for skewed-clock investigations.
- [ ] Producers, collectors, storage, and audit search use least-privilege identities with separated duties.
- [ ] Tamper/gap detection, backup/restore, and independent checkpoints exist commensurate with risk.
- [ ] No raw tokens, cookies, private keys, secrets, or full sensitive payloads are logged.
- [ ] Logs have classification, encryption, retention, scoped search permissions, and audit of sensitive log reads/exports.
- [ ] On audit dependency failure, explicit rules govern which actions block, which degrade, and backlog bounds.
- [ ] Tested transaction rollbacks, multi-service correlation, retries, outbox failures, admin tampering, and cross-tenant boundaries.

## Key Takeaways

**Action traceability** does not mean "log as much as possible," but rather **preserving a trustworthy chain of evidence from identity and authority through to the business mutation that actually occurred**. Systems must link hops, asynchronous tasks, and external outcomes, separate request/decision/commit states, detect missing or altered trails, and avoid inadvertently creating a new sensitive data store. When designed upfront, auditing, identity, authorization, databases, and messaging reinforce one another as defense-in-depth layers, enabling accurate audit and investigation even after failures or security incidents.
