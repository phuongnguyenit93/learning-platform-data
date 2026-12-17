# Accountability in Secure Design

> **Chapter:** Accountability  
> **Scope:** Security Design — Secure Design Principles  
> **Focus:** Designing systems so sensitive actions can be bound to the right principal, authority, context, and sufficiently trustworthy evidence for inspection, investigation, and attribution.

## Learning Objectives

After this lesson, learners can:

1. Explain **accountability** in secure design and distinguish it from authentication, authorization, observability, traceability, and non-repudiation.
2. Identify **who actually initiated, who executed, on which resource, under what authority, and with what outcome** in a synchronous or asynchronous flow.
3. Select events to record, design audit event structure, and place event emission points at **trust boundaries**.
4. Design an audit pipeline capable of preserving evidence against infrastructure failures, spoofing, log tampering/deletion, and data synchronization incidents.
5. Balance accountability requirements with least privilege, privacy, data retention, and operational cost.
6. Define testing criteria, monitoring, and architecture review questions before deployment.

## 1. What is Accountability?

**Accountability** is the property that enables a system and organization to identify, explain, and verify responsibility for actions or decisions that affect resources. In system security, the question does not stop at "a document deletion operation occurred," but must go further:

- Which subject initiated the request? By what mechanism was that identity verified?
- Which component actually executed the action, and did it act on behalf of another user or service?
- Which resource, tenant, version, and permission scope did the action affect?
- Based on which policy did the system make an allow or deny decision?
- When did the event occur, in what order, and what were the actual outcome and impact?
- Can we verify that the recorded data has been protected against modification, deletion, or retroactive reconstruction?
- Who is responsible for responding when an action violates policy or when the system fails to provide sufficient evidence?

Accountability is therefore a **cross-cutting design property**: trustworthy identity, explicit authority, controlled execution points, high-quality evidence, and processes with clear human ownership. A single log line alone does not create accountability.

### 1.1. Distinguishing Easily Confused Concepts

| Concept | Primary Question | Relationship to Accountability |
|---|---|---|
| **Authentication** | Who does the subject claim to be, and what verifies it? | Establishes the prerequisite for tying an action to an identity. |
| **Authorization** | Is the subject allowed to perform this action on this resource? | Clarifies the basis for granting/denying access and bounds responsibility. |
| **Auditability** | Are there sufficient events and context to reconstruct what happened? | A capability that supplies evidence serving accountability. |
| **Traceability** | How are steps in a processing chain linked together? | Links actions across multiple services, jobs, and resources. |
| **Observability** | How is the system behaving, and where are the errors? | Aids diagnostics; technical metrics and traces are not automatically sufficient as audit evidence. |
| **Non-repudiation** | Is there strong evidence to counter plausible denial of an action? | Can support accountability when backed by appropriate signatures, processes, and key management; not synonymous with logging. |

For example: a request carrying a trace ID allows locating a failing service, but if the event lacks the verified identity, resource, and authorization decision, there is **traceability without sufficient accountability**. Conversely, knowing an employee logged in does not prove that employee directly performed every service action after login.

### 1.2. Levels of Evidence

The trustworthiness of an event depends on how it is produced and protected:

1. **Self-asserted:** the browser sends "user_id = A" in the body; this information can be forged.
2. **Server-contextualized:** the system verifies the token and derives the principal ID and permission context from a trusted source.
3. **Decision-traced:** additionally records action, resource, tenant, policy version, and permission check outcome.
4. **Integrity- and durability-assured:** events are durably persisted, shipped to an audit store with independent permissions, with completeness checks and tamper protection.
5. **Independently verifiable:** cross-checked against business transactions, timestamps, signatures or hash chains, other log sources, and incident response procedures.

Do not claim level 5 merely because an audit database has a timestamp column or because the system uses HTTPS. HTTPS protects data in transit; it does not prevent a privileged system user from altering history after storage.

## 2. Context: What Must Secure Design Solve?

Consider a multi-organization (**multi-tenant**) document management platform. Employees can read, edit, and share documents; administrators can grant permissions; a background worker generates data exports; the operations team has an emergency access mechanism.

If the system only logs "DELETE document=123", an investigation struggles to answer: which organization sent the request, whether the owner permitted it, who authorized it, which service actually deleted it, and whether deletion succeeded or was merely queued. If any client can send an "actor" field, an attacker can shift blame onto someone else.

The design problem spans three layers:

- **Prevent unauthorized actions:** apply strong authentication, resource-level authorization, least privilege, and default deny.
- **Record meaningful actions:** at authentication, authorization decision, and state-change points, emit evidence bound to a trustworthy identity.
- **Preserve traceability:** durably store, protect, and consume evidence across multiple services, storage systems, and operational workflows.

Accountability is considered alongside **defense in depth**, **attack surface reduction**, and **fail-secure error handling**. The architecture must evaluate potential evidence loss at design time, rather than waiting until an incident occurs.

## 3. Subject and Action Model

To record responsibility accurately, we must first use consistent terminology.

| Component | Meaning | Example |
|---|---|---|
| **Principal** | The authenticated identity of the entity requesting an operation. | User U42, service account svc-export. |
| **Actor / initiator** | The entity initiating the decision or workflow to be held accountable. | U42 clicks "Export data". |
| **Executor** | The process or identity actually executing the technical step. | Worker running as svc-export. |
| **Subject / target** | The target entity affected by the business action; not necessarily the executor. | Account U77 whose role is changed. |
| **Resource** | The resource being read, modified, shared, or deleted. | Document doc-88 in tenant T9. |
| **Action** | The behavior normalized into an auditable name. | document.export, member.role.change. |
| **Decision** | The conclusion of the authorization control point. | allow or deny, with reason/policy. |
| **Outcome** | The actual execution result, distinct from the allow decision. | success, failed, partial, queued. |
| **Evidence** | Events, links, and confirmations retained to reconstruct the action. | Event ID, policy version, transaction ID. |

**Actor is not always equal to executor.** A user may initiate a task; a worker executes it minutes later. Audit records must capture both and the relationship between them. For scheduled automated actions, the business actor may be the system/automation operating under an approved schedule, while the executor is the service account running the job.

**Do not conflate "acting on behalf of" with "logging in as".** When an administrator assists a user, record the real administrator, target account, reason, and authorization mechanism. Recording only the assisted user's name obscures who actually performed the action.

### 3.1. Canonical Questions for a Sensitive Event

A good record can answer the following structure:

> **Who** (principal/actor/executor) **requested or performed what** (action) on **which target** (resource/tenant), **under what authority** (decision/policy/delegation), **when** (time/ordering), **via which flow** (request/job/correlation), and what was the **actual outcome** (outcome)?

For sensitive data, the answer must be accurate and **sufficient** without placing verbatim secret data into logs.

## 4. Threat Model for Accountability

When defining trust boundaries, account for external attackers, insiders misusing privileges, compromised service accounts, automated tasks, and system failures.

| Threat | Scenario | Consequence | Design Mitigation |
|---|---|---|---|
| **Actor spoofing** | Client supplies someone else's actor_id. | Misattributed responsibility. | Derive identity solely from server-verified session/token; ignore self-asserted actor. |
| **Cross-tenant mix-up** | Request from tenant T1 modifies resource in T2. | Data leakage and wrong audit scope. | Validate tenant from principal and bind resource queries; check permissions on the actual object. |
| **Broken delegation chain** | Worker retains only service account, loses initiator. | Cannot determine business accountability. | Propagate signed/verified initiator info or look up by job ID from server source; record executor too. |
| **Event loss** | Database commit succeeds, but sending audit over network fails. | State change without evidence. | Transactional outbox for internal mutations; retry, reconciliation, and backlog alerting. |
| **History alteration or deletion** | Privileged system user modifies logs after an incident. | Evidence destroyed. | Separate store, appropriate append-only/immutable permissions, deletion monitoring, and integrity checks. |
| **Duplicates on retry** | Message delivered at least once. | Miscounted executions or misinterpreted impact. | Event ID, operation ID, and idempotent processing; distinguish request from effect. |
| **Data leakage via logs** | Logging access tokens, passwords, or document payloads. | Logs become an attack surface. | Data minimization, secret filtering, access controls, retention limits. |
| **Audit flooding or evasion** | Attacker generates high volume of error requests. | Loss of critical signals, storage exhaustion. | Reasonable rate limits, quotas, priority for critical events, alerts on missing log sources. |
| **Timestamp distortion** | Service clock skew, job rerun. | Incorrect event ordering reconstruction. | Time synchronization, record both event time and ingest time, sequence/transaction IDs. |
| **Emergency access abuse** | Operator uses temporary privilege without leaving a reason. | Unable to determine grant basis and purpose. | Break-glass workflow, time bounds, heightened monitoring, and post-use review. |

The threat model must identify **points where an attacker has permission to write logs, alter clocks, change policies, or interfere with transport**. Increasing log volume does not compensate for the entire evidence pipeline being controlled by the same compromised account.

## 5. Reference Architecture: From Request to Evidence

~~~mermaid
flowchart LR
    U["User / calling system"] --> G["Gateway and authentication"]
    G --> A["Business API"]
    A --> P["Authorization check point"]
    P --> A
    A --> D[("Business DB")]
    A --> O[("Audit outbox in same transaction")]
    O --> R["Relay and retry"]
    R --> L[("Separate audit store")]
    L --> S["Query, alerting, investigation"]
    A --> Q["Task queue"]
    Q --> W["Worker with service identity"]
    W --> P
    W --> O2[("Worker outbox")]
    O2 --> R
~~~

The diagram above illustrates the concept; not every implementation requires these exact services. Core principles:

1. **Identity is verified at a trusted point:** the gateway or service validates tokens, checking issuer, audience, expiration, and relevant constraints. Downstream services only trust properly protected context.
2. **Authorization decisions sit close to the operation:** the policy engine or authorization layer checks action, resource, tenant, resource state, and permissions when needed.
3. **Business write path and audit write path are coordinated:** critical mutations produce durable evidence at the transaction boundary whenever feasible.
4. **Audit store has a separate administrative domain:** reduces the ability of business services or operators to delete all history.
5. **Asynchronous flows preserve context:** jobs are assigned IDs, record a trusted initiator source and executing worker identity, and enforce controls on job authorization.
6. **Monitor for absence of events:** detect stopped relays, missing source heartbeats, growing backlogs, or sequence gaps.

### 5.1. Common Trust Boundaries

**Client → gateway:** every header, body, user_id, tenant_id, and IP address asserted by the client must be treated as untrusted until verified. IP info passed through a reverse proxy is meaningful only if a trusted proxy list is configured and spoofed headers are stripped.

**Gateway → service:** if identity is passed via internal headers, prevent clients from sending those headers directly, authenticate service-to-service calls, and restrict network paths. In a token-based model, services must verify appropriate audience and permission scopes.

**Service → queue → worker:** a message is data, not standalone proof of authorization. The worker verifies the source, re-checks necessary permissions at execution time, or validates a capability with explicit scope/expiration; avoid blindly trusting arbitrary claims from the payload.

**Service → audit collector:** producers have write permissions strictly scoped to what is needed. The collector authenticates the source, enforces schema, attaches ingestion time, and protects evidence from modification/deletion.

**Investigator → audit store:** read access to evidence is itself a sensitive privilege. Accessing, exporting, and deleting under retention policies must be recorded and reviewed.

## 6. Linking Identity Across Multiple Steps

An action can involve multiple identity layers:

- **authenticated_principal:** the identity verified by the authentication point.
- **initiated_by:** the person or task that initiated the business need.
- **executed_by:** the service account or process executing the current step.
- **on_behalf_of:** the subject on whose behalf the system is authorized to act, if any.
- **delegation_context:** who granted delegation, scope, expiration time, and approval evidence.
- **affected_subject:** the account or resource acted upon, not the actor's identity.

For example, U42 requests a document set export; the API creates job J7; worker svc-export processes it. If the worker only logs "svc-export downloaded 2,000 documents", the executor is known but **the initiator is missing**. If the worker logs "U42 downloaded 2,000 documents", it hides the fact that an automated job performed the action. The right approach is to record initiated_by=U42, executed_by=svc-export, job_id=J7, tenant=T9, action=document.export, outcome=success, and worker completion timestamp.

Do not turn request_id or trace_id into identity proof. They are used to **correlate** events, not replace authentication. Client-supplied request IDs must be normalized or regenerated on the trusted side; IDs in logs must be protected against newline, delimiter, or format-control injection.

### 6.1. Delegation and Emergency Actions

For customer support, delegation, impersonation, or break-glass access, additional design requirements include:

- Verify the eligibility of both delegator and delegatee; explicitly record allowed scope and duration.
- Constrain actions using least privilege; never transfer full privileges by default.
- When impersonating a user, retain both the real administrator identity and the impersonated identity.
- For break-glass access, require justification, automatic expiration, alerts, post-session review, and usage evidence.
- For two-person approval, record proposal and approval actions separately; verify the approver is not the proposer when policy requires separation of duties.
- For autonomous agents, record the automation owner, configuration version, granted permission scope, and decisions requiring human confirmation.

## 7. Authorization as Part of the Accountability Chain

An action is meaningful only alongside its authorization decision. Auditing should help distinguish:

1. **Request:** what the subject proposed to do.
2. **Decision:** whether policy allowed, denied, or required additional approval.
3. **Execution:** whether the service began execution.
4. **Effect:** how data/system state actually changed.
5. **Confirmation:** whether the final outcome was confirmed or remains pending.

For example: policy allows export, but the job fails because storage runs out of space. Logging outcome=success as soon as policy returns allow is wrong from an accountability standpoint.

For permission-changing actions, store the **policy version** reference, check type, resource scope, and reason code at a level that does not leak sensitive rules to unauthorized users. Authorization decisions must be enforced by an authoritative service; logging does not replace enforcement.

Apply secure design principles:

- **Least privilege:** users and services hold only needed permissions, bounded by resource/tenant/time.
- **Fail secure:** if identity cannot be verified or permissions cannot be determined, deny by default.
- **Separation of duties:** high-risk operations such as changing audit policy, granting highest-level roles, or deleting long-term data warrant independent approval.
- **Complete mediation:** check permissions on every execution path, including admin APIs, batch jobs, retries, and internal support paths; avoid "shortcuts" bypassing audit.
- **Defense in depth:** event-writing permissions, log-store administration, key management, and evidence-viewing permissions should not be concentrated in a single principal.

## 8. Designing Structured Audit Events

Not every operational message is an audit event. Audit events must carry business or security significance, consistent naming, a defined schema, and retention rules.

### 8.1. Core Fields

| Group | Suggested Fields | Principle |
|---|---|---|
| Event identification | event_id, schema_version | Unique ID, versioned schema; supports deduplication and schema evolution. |
| Time | occurred_at, recorded_at | UTC with appropriate precision; distinguish occurrence time from ingestion time. |
| Action | action, outcome, reason_code | Standardized naming; result clearly expresses success/deny/failure/partial/queued. |
| Identity | actor_id, actor_type, executed_by | Derived from verified sources; use semantically meaningful null for non-applicable fields. |
| Delegation | on_behalf_of, delegation_id | Record only when a verified delegation relationship exists. |
| Resource | resource_type, resource_id, tenant_id | Sufficient to distinguish targets without copying secret contents. |
| Authorization basis | policy_id, policy_version, decision | Tied to the access control decision at operation time. |
| Correlation | request_id, trace_id, operation_id, job_id | Links events together; not treated as identity proof. |
| Event source | service, environment, source_identity | Identifies producing component, environment, and emission channel. |
| Context | client_app, risk_level, approval_id | Add only when genuinely needed for investigation or audit compliance. |

Whenever a field may contain personal data, define collection purpose, visibility scope, and retention period. IP addresses, user-agents, and geolocation can assist investigations but carry privacy risks and do not guarantee identifying an individual person.

### 8.2. Example Event JSON

~~~json
{
  "event_id": "evt-7d2c8b4a",
  "schema_version": "1.0",
  "occurred_at": "2026-11-05T08:15:30.123Z",
  "recorded_at": "2026-11-05T08:15:30.180Z",
  "action": "member.role.change",
  "decision": "allow",
  "outcome": "success",
  "reason_code": "ROLE_CHANGE_APPROVED",
  "actor": {
    "id": "U42",
    "type": "human",
    "auth_method": "federated_sso"
  },
  "executed_by": {
    "id": "iam-api",
    "type": "service"
  },
  "tenant_id": "T9",
  "resource": {
    "type": "tenant_member",
    "id": "U77"
  },
  "change": {
    "field": "role",
    "before": "viewer",
    "after": "editor"
  },
  "authorization": {
    "policy_id": "tenant-role-admin",
    "policy_version": "v14"
  },
  "request_id": "req-e92f",
  "operation_id": "op-2041",
  "source": {
    "service": "identity-service",
    "environment": "production"
  }
}
~~~

This is **illustrative data**. IDs are not real identifiers, and the event stores no tokens, cookies, or document contents. For sensitive change data, replace before/after values with change-type labels or protected references if audit goals do not require the content itself.

### 8.3. Event Catalog by Purpose

| Domain | Events to Consider | Why Needed |
|---|---|---|
| Login | auth.login.success, auth.login.failed, auth.mfa.changed | Detect anomalous logins and authentication factor changes. |
| Access rights | authorization.denied, role.assigned, permission.revoked | Prove permission boundaries, detect privilege escalation. |
| Critical data | document.export, document.deleted, document.shared | Attribute actions that impact data. |
| Administration | policy.changed, audit.config.changed, service_key.rotated | Explain changes to controls and evidence mechanisms. |
| Approvals | approval.requested, approval.granted, approval.rejected | Reconstruct multi-person decision chains. |
| Emergency actions | privileged_session.started, break_glass.used | Detect and evaluate special privilege usage. |
| Automation | job.created, job.started, job.completed, job.failed | Link business requests with automated executors. |
| Audit infrastructure | audit.source_missing, audit.delivery_failed | Detect gaps in accountability capability itself. |

Select events based on **risk and investigative goals**. Routine reads do not necessarily belong in permanent audit storage, whereas bulk exports of sensitive documents, permission changes, or security configuration updates typically require dedicated trails.

### 8.4. Event Content Design Principles

- **Structured:** use JSON or a schema-enforced format instead of free-form prose that is hard to query.
- **Semantic:** distinguish proposed, allowed, started, and completed actions.
- **Consistent:** action names, outcome codes, and resource types preserve uniform meaning across services.
- **Correlatable:** unique event_id; stable operation_id per business operation; job_id for asynchronous flows.
- **Write-safe:** escape/validate input fields to prevent log injection; enforce length bounds.
- **Provenance-tagged:** identify the service and trust level; client telemetry must never be equated with server audit.

## 9. Ensuring Records Are Neither Lost Nor Reordered

### 9.1. The Dual-Write Trap

A common implementation:

1. Service updates U77's role in the database.
2. Service sends an event to the logging system over HTTP.
3. Service returns success.

If step 1 commits but step 2 fails, the role changed without an event. If audit is written first and step 1 fails, the log may falsely state the change succeeded.

**Transactional outbox** is one solution for mutations within the same database: a single transaction writes both business data and an outbox row; a relay ships the event from the outbox to the audit store after commit.

~~~mermaid
sequenceDiagram
    participant API as API
    participant DB as Database
    participant Relay as Outbox relay
    participant Audit as Audit store
    API->>DB: BEGIN
    API->>DB: UPDATE member role
    API->>DB: INSERT outbox event
    API->>DB: COMMIT
    DB-->>API: Committed
    Relay->>DB: Read pending outbox
    Relay->>Audit: Publish event with event_id
    Audit-->>Relay: Ack durable receipt
    Relay->>DB: Mark delivered
~~~

Properties to understand accurately:

- DB commit guarantees **the business change and the outbox record** coexist or roll back together.
- Events may arrive at the audit store **with delay**; monitor backlog and retries.
- The relay may send duplicates after a timeout. Consumers need idempotency keyed on event_id.
- "Exactly once" across DB, network, and multiple systems is not guaranteed by default; design around at-least-once + deduplication or a proven specific protocol.
- External side effects such as sending email, transferring funds, or commanding devices require state machines/operation IDs, attempted/confirmed/failed events, and separate reconciliation; a single DB transaction cannot make external effects atomic.

### 9.2. When the Audit System Is Unavailable

Behavior depends on risk level, defined upfront:

| Operation Type | Typical Suitable Design Policy | Conditions |
|---|---|---|
| High-privilege changes, sensitive data deletion | Reject or defer if mandatory evidence cannot be durably stored. | Durable event write path at transaction boundary or approved policy exists. |
| Routine read actions | May continue during central audit disruption if durable buffering and recovery plan exist. | Acceptable risk, bounded backlog, and monitoring. |
| High-volume failed logins | Record at authentication layer with flood protection. | Prevent log floods from taking down auth or drowning critical signals. |
| Background workers | Requeue for retry or keep pending until recording conditions are met. | Clearly define when a job counts as complete. |

Never use in-process memory as the sole durable store for mandatory events. When buffering, know its bounds, overflow policy, and how ingestion confirmation works.

### 9.3. Accurate Time and Ordering

- Use UTC in a uniform format, synchronize clocks, and alert on drift.
- Record both **occurred_at** at the source and **recorded_at/ingested_at** at the collector to surface latency.
- When exact ordering within a transaction is required, prefer authoritative transaction IDs, versions, or sequences; do not infer total distributed order solely from timestamps.
- Asynchronous operations need explicit progress states: requested → authorized → queued → started → completed/failed/cancelled.
- Late or duplicate events must never silently mutate original events; append corrective events with references instead.

## 10. Protecting Evidence Integrity

The audit log itself becomes a critical security asset. The system must resist deletion, tampering, forged insertion, reordering, and unauthorized access.

### 10.1. Control Layers

1. **Restrict write permissions:** services may append events via an authorized interface, but cannot delete or modify historical events.
2. **Separate administrative domains:** separate application privileges, audit store privileges, and key management privileges; app deployment accounts must not hold all permissions.
3. **Appropriate immutable storage:** choose WORM/object lock or storage policies supporting retention over the required period; verify retention configuration.
4. **Transport protection:** use authenticated and encrypted connections across producer, collector, and store.
5. **Integrity verification:** hash chains, HMAC, or digital signatures can help detect tampering/deletion provided keys, anchors, and verification workflows are protected.
6. **Backup and recovery:** verify records remain readable, gaps are detectable, and recovery works after incidents.
7. **Administrative auditing:** separately audit changes to collector configuration, access permissions, retention, keys, and evidence export operations.

### 10.2. What Does a Hash Chain Solve?

Events can be linked into a chain using the formula:

~~~text
digest_0 = hash(genesis_record)
digest_i = HMAC(key, digest_(i-1) || canonical(event_i))
~~~

If an anchor or digest is stored independently, verifiers can detect certain kinds of event modification and deletion within the chain. However:

- If an attacker controls data modification, the HMAC key, and the anchor location, they can rebuild the chain.
- A hash chain does not prove the initial event content was truthful; a compromised source can still emit false events.
- Verifiability depends on canonicalization, key management, key rotation, partition ordering, and inspection processes.
- Do not claim legal "non-repudiation" for every hashed log; evidentiary strength also depends on identity, key custody, and organizational procedures.

Audit protection is therefore a **multi-layered problem**: trusted sources, transport channels, independent storage, access controls, technical verification, and reconciliation against business data.

## 11. Example: Role-Change API Design

Consider an endpoint allowing an administrator to change a member's role within a tenant. The goal is to log both denied requests and committed changes, without trusting arbitrary actor_id or tenant_id from the payload.

~~~python
# Python pseudocode: the function below illustrates security boundaries,
# not a complete runnable API.

def change_member_role(request):
    principal = authenticate_and_verify(request)  # issuer, audience, expiry
    tenant_id = principal.tenant_id               # from verified context
    member = load_member_in_tenant(
        member_id=request.member_id,
        tenant_id=tenant_id,
    )
    if member is None:
        raise NotFound()

    decision = authorize(
        principal=principal,
        action="member.role.change",
        resource=member,
        proposed_role=request.new_role,
    )

    event_base = {
        "event_id": generate_event_id(),
        "action": "member.role.change",
        "actor_id": principal.id,
        "executed_by": "identity-service",
        "tenant_id": tenant_id,
        "resource_type": "tenant_member",
        "resource_id": member.id,
        "request_id": trusted_request_id(request),
        "policy_version": decision.policy_version,
    }

    if not decision.allowed:
        append_durable_audit({
            **event_base,
            "decision": "deny",
            "outcome": "denied",
            "reason_code": decision.reason_code,
        })
        raise Forbidden()

    # Do not report success before the transaction commits.
    with database.transaction() as tx:
        tx.update_member_role(
            tenant_id=tenant_id,
            member_id=member.id,
            new_role=request.new_role,
        )
        tx.insert_audit_outbox({
            **event_base,
            "decision": "allow",
            "outcome": "success",
            "reason_code": "ROLE_CHANGE_COMMITTED",
        })

    return {"status": "ok"}
~~~

**Implementation verification points:**

- The authenticate function must verify tokens/sessions, not merely decode strings. Requests may carry client-supplied parameters, but must never dictate actor and tenant.
- The member lookup function must scope by tenant inside the query itself; authorization must also check against the **actual resource**.
- If a policy-mandated denial event cannot be durably stored, the error path must have defined safe behavior and alerting. Authentication failures prior to establishing a principal require a separate event marking an unverified identity.
- In this example, success means **the transaction committed**, not that the collector already received the event. The relay needs retry, deduplication, and backlog monitoring.
- If the DB transaction rolls back, no success event may be emitted; a separate operation.failed event may be emitted from a controlled error path.
- Concurrent role changes across two requests require object version checks / transaction isolation to avoid recording misleading semantics; sensitive updates may need before/after values or versions.
- Return only safe error codes to the client. Internal details and sensitive investigative data must stay within access-controlled systems.

### 11.1. Preventing Bypass of the Main Path

An architecture that audits only HTTP endpoints is incomplete if other mutation paths exist:

- Maintenance CLIs or direct database queries.
- Migration scripts and scheduled jobs.
- Internal support tools, webhooks, and legacy API versions.
- Batch imports, retries, admin consoles, and emergency access.

Identify a shared enforcement point or apply data/infrastructure-level controls for special paths. If a DBA is permitted to modify data directly, there must be an approval workflow, database access logs, change monitoring, and corresponding reconciliation. Never assume every action flows through one application controller.

## 12. Security and Privacy of Audit Logs

Accountability fails if the system leaks data through its own evidence. Audit logs commonly contain user IDs, access history, resources, and details usable to infer personal activity.

A sound design policy must answer:

- **Purpose:** which fields are essential for investigation and compliance; which are merely "logged for convenience"?
- **Minimization:** can reference IDs, change types, or outcomes replace raw payloads?
- **Classification:** which events contain personal data, sensitive business data, or administrative identifiers?
- **Access:** who can view full events, and who only redacted versions?
- **Retention:** what durations fit business, legal, and risk needs; how does policy-driven deletion work?
- **Access accountability:** how are querying, downloading, sharing, and retention changes logged?
- **Data transfer:** to which regions, tools, or vendors does the system ship events; what are access controls and protections?

**Do not log** passwords, access/refresh tokens, secrets, private keys, session cookies, or full document contents in audit logs. Fields like email or IP should be collected only with explicit purpose and appropriate safeguards.

Encryption at rest and in transit reduces exposure risk, but does not replace query access restrictions. If using pseudonymization or ID hashing, assess re-identification risks, event linkability, and key or salt management. Never assume a plain hash is anonymous.

## 13. Organizational and Process Accountability

Records provide practical value only when people define expected behaviors, inspect alerts, and handle anomalies. Responsibility must be embedded in change, operations, and incident response processes.

| Role | Typical Responsibilities |
|---|---|
| Product/data owner | Designate high-risk actions, affected targets, approval requirements, and retention periods. |
| Security architect | Define threat model, trust boundaries, audit requirements, integrity controls, and independent checks. |
| Development team | Emit semantically accurate events, enforce authz on all execution paths, handle errors, and correlate events. |
| Platform/SRE | Operate collectors, log stores, retries, backups, infra permissions, clock sync, and data-loss alerts. |
| SOC/Incident response | Monitor signals, investigate, preserve evidence, manage chain of custody, and improve detections. |
| Privacy/compliance owner | Review personal data, retention/deletion policies, sharing scope, and query permissions. |

Smaller organizations may combine roles, but **review and control permissions should never concentrate entirely in one account**. Each critical event type needs a schema owner, monitoring owner, and policy-change approver.

### 13.1. Chain of Custody During Investigations

When audit events may become incident evidence, procedures must specify:

1. Who is authorized to extract data and under which ticket/incident ID.
2. Extraction source, time window, filters, schema version, and timezone.
3. How copy integrity is verified and how verification proofs are recorded.
4. Who received, accessed, transferred, or processed the evidence copy.
5. Retention period, protection mechanisms, and policy-compliant destruction workflow.

Chain of custody does not turn a forged event into truth, but reduces the risk of losing evidence continuity during an investigation.

## 14. Real-World Scenario: Detecting Data Export After Privilege Grant

**Context:** Tenant T9 holds sensitive documents. U42 is an administrator. U77 currently holds the viewer role. A worker executes exports for asynchronous requests.

Illustrative action sequence:

| Time UTC | Event | Target | Meaning |
|---|---|---|---|
| 08:15:30 | member.role.change, success | U42 → U77, viewer → editor | U77's role changed and transaction committed. |
| 08:17:02 | document.export.requested | U77 → dataset D5, tenant T9 | U77 initiated the export request. |
| 08:17:03 | document.export.authorized | U77, policy v14 | System permitted at check time. |
| 08:17:04 | job.created | J7, initiated_by U77 | API queued processing. |
| 08:18:11 | job.completed, success | J7, executed_by svc-export | Worker finished, recorded count or export reference. |
| 08:19:00 | document.export.alerted | J7, risk=high | System alerted on anomalous data export. |

To evaluate behavior, investigators cross-reference **grant purpose**, **approver**, **exported resources**, **effective permissions**, **executor identity**, and **proof the export was created/received**. Audit data enables reconstructing the sequence, but does not by itself prove U42 intentionally abetted misconduct; combine with tickets, approvals, and other traces.

If logs only contained the final line "svc-export completed", J7 could not be linked to U77. If logs had "U77 requested export" while the job had not finished, one could not conclude data was successfully exported. Accountability design bridges the gap between **intent, granted privilege, execution, and outcome**.

### 14.1. Analysis by Investigative Question

- **Who granted the permission?** Check the role change event, actor, tenant, before/after role versions, and approval basis.
- **Who requested the export?** Check the request's authenticated principal and linked job initiator.
- **Who executed technically?** Check the executor service and job version.
- **Did data leave the system?** Combine export events, storage/download records, and recipient confirmation if required.
- **Are there audit gaps?** Compare transactions/outbox, job counts, relay status, and ingest intervals.
- **Can the logging source be trusted?** Check service permissions, integrity markers, collector config changes, and privileged login events.

## 15. Testing Accountability Design

Testing must cover both happy paths and failure paths. Every test needs **expected behavior and observable evidence**, rather than merely asserting an API returned HTTP 200/403.

| Test | Test Action | Expectation |
|---|---|---|
| Actor spoofing | Client sends actor_id differing from token identity. | Server ignores self-asserted actor; audit binds verified identity only. |
| Cross-tenant access | U in T1 accesses resource in T2. | Access denied; no data leaked and policy-appropriate event recorded. |
| Unauthorized attempt | User attempts to change a role. | No business change; decision=deny durably recorded. |
| DB rollback | Induce failure after write but before commit. | No committed success event; DB state unchanged. |
| Collector disconnect | Shut down audit publishing path after DB commit. | Outbox retains record; retries run; backlog triggers alert. |
| Message replay | Redeliver event/job with same operation_id. | No duplicate business effect; events correlate and dedup properly. |
| Asynchronous flow | API creates job, worker completes in another service. | Captures initiated_by, executed_by, job_id, and actual outcome. |
| Break-glass | Exercise emergency access in valid and invalid flows. | Privilege limits, expiry, reason, alerts, and review enforced. |
| Log tampering | Attempt to edit/delete events with normal app credentials. | Blocked; allowed admin lifecycle actions controlled and traced. |
| Buffer overflow | Simulate backlog exceeding threshold. | Policy-defined fail-secure/fallback behavior, no silent data loss. |
| Secret data | Send token/secret inside failing input. | No secret appears in audit, error logs, traces, or notifications. |
| Clock drift | Skew source clock in test environment. | Drift detected or sequence and ingest time still allow reconstruction. |

For infrastructure fault tests, use controlled environments and synthetic data. Verify **actual event contents**, store access controls, and post-incident queryability—not merely that the service invoked a logging function.

### 15.1. Measurable Acceptance Criteria

A design can specify criteria such as:

- Every admin permission change passes through policy enforcement and emits an event carrying principal/tenant/resource/decision.
- No successful permission-change transaction lacks a corresponding outbox record.
- Committed events are shipped by the relay with retry, idempotency, and latency-threshold alerting.
- Service accounts cannot modify or delete stored events in the independent audit store.
- Any completed job can be traced back to its initiator and effective policy.
- Test results verify tokens, passwords, and document contents do not leak into logs.
- Evidence extraction has accountable owners and access trails.

Timing thresholds, retention durations, and granularity must match risk levels and operational requirements rather than arbitrary universal numbers.

## 16. Operational Metrics and Alerting Signals

A system may emit well-designed events yet lose accountability by failing to monitor delivery pipelines and data quality.

| Metric | Meaning and Usage |
|---|---|
| **Audit delivery lag** | Delay from occurrence time until the audit store confirms durable persistence. |
| **Outbox backlog and oldest record age** | Indicator that the relay is falling behind or stuck. |
| **Mandatory event coverage** | Ratio of critical operations having matching events, reconciled from business transactions. |
| **Schema validation failure** | Events missing actor/resource/outcome or using invalid schema versions. |
| **Source heartbeat / missing source** | Detects unusually silent services or broken log pipelines. |
| **Clock drift** | Time skew capable of distorting investigative ordering. |
| **Integrity verification failure** | Indicator of tampering, missing segments, or anchor/key issues. |
| **Privileged audit access** | Who queries high volumes of audit data, alters retention, or changes read permissions. |
| **Unreviewed break-glass sessions** | Emergency sessions not yet reviewed within organizational SLA. |

Distinguish **zero events due to inactivity** from **zero events due to a broken source**. Coverage analysis, heartbeats, and business-system signals help prevent false silence.

## 17. Common Misconceptions and Design Pitfalls

**"Having logs means having accountability."** Logs may lack verified identities, carry wrong timestamps, be altered, be lost, or go unmonitored. Both evidence generation and protection are required.

**"A service account sufficiently represents the user."** A service account identifies the executor, not necessarily the initiator or approver.

**"Trace ID proves who did it."** Trace ID is merely a correlation identifier; it proves neither identity, authority, nor outcome.

**"Log success right after authorization allows it."** Authorization allow differs from successful execution, especially across queues, external APIs, and long-running jobs.

**"All logs should be kept as long as possible."** Indefinite retention increases data risk, cost, and attack surface. Retain per purpose and approved policy.

**"Hashing all logs provides non-repudiation."** Hashing does not authenticate the producer and can be recomputed if an attacker controls keys or anchors.

**"Audit is solely the operations team's responsibility."** Developers place emission points, product owners define sensitive actions, security designs controls, operations ensures durability, and investigators need usable evidence.

**"Audit failures may always be ignored to preserve availability."** Certain privileged actions must defer or reject if evidence cannot be assured. This tradeoff must be designed upfront per risk and service goals.

## 18. Pre-Deployment Architecture Review Framework

Use this checklist when reviewing flow diagrams, threat models, schemas, authorization mechanisms, and operational design:

- [ ] Listed sensitive actions, resources, tenants, and risk levels requiring accountability.
- [ ] Distinguished principal, initiator, executor, affected subject, and delegation relationships.
- [ ] Identities, tenants, and approval sources are verified at trust boundaries.
- [ ] Every critical state-change path enforces authorization with no unmonitored shortcuts.
- [ ] Events include semantically accurate action, resource, outcome, time, correlation, policy, and event ID.
- [ ] Distinguished requested, allowed, executed, committed, completed, and failed states where needed.
- [ ] Critical synchronous operations coordinate durable audit persistence with business commit.
- [ ] Jobs, retries, and external side effects carry reliable operation IDs, executors, and final states.
- [ ] Designed retry, deduplication, reconciliation, backlog alerts, missing-source detection, and schema error handling.
- [ ] Audit store, keys, edit/delete rights, and read permissions are separated and protected commensurate with risk.
- [ ] Specified prohibited log data, classification, retention, access, and deletion policies.
- [ ] Assigned owners for event taxonomy, audit pipeline, and investigation/evidence preservation workflows.
- [ ] Testing covers identity spoofing, cross-tenant access, rollbacks, collector loss, and log tampering.
- [ ] Residual risks, potential evidence loss, and behavior during audit disruptions are documented in architecture decisions.

### 18.1. Short Architecture Decision Record Template

~~~text
Decision: Mandate durable audit for tenant role changes.
Asset: Access rights to sensitive documents.
Threats: Actor spoofing, cross-tenant access, history tampering, dual-write loss.
Controls: SSO authentication; resource-level authz;
          same-transaction outbox; separate audit store.
Identity: actor from verified token; executor from service identity.
Events: role.change denied/committed; request_id; policy_version.
On failure: Do not commit role change if outbox write fails.
Reconciliation: Compare change history table against events/outbox.
Operations: Alert on relay lag, integrity failure, and audit permission changes.
Privacy: Never log tokens or document content; policy-driven retention.
Residual risk: Compromised source service can emit false events.
Owners: IAM team; Security review; SRE operates collector.
~~~

This decision record is a design review artifact, not a substitute for testing or actual operations. Each product must populate specifics from its own policies, infrastructure, roles, and requirements.

## 19. Applied Exercise

**Scenario:** A SaaS platform lets tenant administrators download complete financial reports. Export requests are processed 5–20 minutes later by workers on separate infrastructure. The system supports emergency access for internal staff and uses object storage to stage downloadable files.

Design the accountability flow and verify:

1. Which actors, executors, resources, tenants, and delegation mechanisms may appear?
2. Which events must be emitted upon request creation, authorization, worker execution, file creation, and actual user download?
3. Where must permissions be re-checked? Should export rights persist if a user's permissions are revoked while the job is queued?
4. What evidence proves data was actually accessed rather than merely queued as a job?
5. If the collector is disconnected, should export results be released? When must execution defer?
6. How do you prevent operators from altering or deleting their own break-glass usage history?

**Solution hints:** Define clear policies on effective permissions at initiation and execution time; scope capabilities by tenant, dataset, and expiration. The API records initiated_by and approval when creating the job. Workers verify job/capability validity, recording executed_by and started/completed/failed events. Object storage emits appropriate release/download events linked to operation_id and access identity; never infer a download solely from export completion. Use outbox/durable buffers, object-creation reconciliation, an independent audit store, and separate review for break-glass sessions.

## 20. Key Takeaways for Design Application

Accountability in secure design is the capability to **bind actions to verifiable responsibility**. Achieving it requires knowing real identities at trust boundaries; enforcing accurate authorization; preserving initiator and executor context; recording semantically accurate outcomes; protecting evidence integrity and completeness; and assigning clear human ownership for using that evidence.

During architecture reviews, pick a sensitive action and trace its full path from client, gateway, service, database, queue, and worker through to the audit store. Whenever a step cannot answer **who, did what, on which resource, under what authority, with what outcome, backed by what evidence**, that is a design gap to address before deployment.
