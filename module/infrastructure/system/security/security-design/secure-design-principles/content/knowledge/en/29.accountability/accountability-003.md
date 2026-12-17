# Audit Events and Actors

A system can reject unauthorized requests and still fail at **accountability** if it cannot answer: *Who requested this? Which identity executed it? Which resource was affected? Which policy permitted or denied it? What was the final outcome? Is there trustworthy evidence?*

An **audit event** is a structured record of an action or decision requiring accountability. An **actor** is the subject tied to that action; in a distributed system, the actor may involve an initiator, an authenticated principal, an executing service, and a delegation relationship. Proper audit design supports incident investigation, privilege-abuse detection, change proof, and timeline reconstruction without relying entirely on debug logs.

Within the **Security Design – Secure Design Principles** module, auditing is a **defense-in-depth** mechanism: it complements least privilege, secure defaults, trust boundaries, and fail-secure error handling. Auditing **does not replace** authentication or authorization, and it must itself be protected as a sensitive component.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish actor, authenticated principal, initiator, executor, subject, resource, action, outcome, and audit event.
2. Identify events requiring auditing based on security and business impact, rather than logging everything unconditionally.
3. Design audit schemas capable of correlating events, representing delegation chains, and separating intent from actual outcomes.
4. Bind actors to events from **verified identity context**, avoiding trusting client-supplied actor data.
5. Build durable audit pipelines across transactions, outboxes, queues, collectors, and integrity-controlled storage.
6. Balance security with privacy, availability, latency, searchability, and retention costs.
7. Test scenarios covering actor spoofing, event loss, ordering anomalies, log injection, privilege abuse, and unauthorized audit access.

**Running example:** a multi-tenant administration platform where admins grant roles to members, support agents perform delegated tasks, service accounts execute automated jobs, and the system emits events to downstream services. All IDs and configurations below are illustrative; real deployments must select identifier standards, SLOs, data scopes, and retention periods tailored to the actual system.

## 2. How Do Audit Events Differ From Application Logs and Security Alerts?

These three data types can be linked, yet serve distinct purposes:

| Data Type | Primary Question | Example | Key Design Requirement |
|---|---|---|---|
| Application/diagnostic log | How is the program running or failing? | Parse error, DB call latency, stack trace | Aids debugging, may be sampled |
| Audit event | Who did what, to which target, with what outcome and authority? | Admin A grants role to user B in tenant T | Stable structure, tamper-resistant, sufficient context |
| Security alert | What looks suspicious or crosses a threshold needing response? | Burst of anomalous role grants within 1 minute | Risk analysis, correlation, response workflow |

An audit event can feed an alert. An alert can lead investigators to many audit events. Never conflate them or rely solely on free-text logs to establish accountability.

### 2.1. Audits Supply Evidence, Not Absolute Conclusions

Good auditing provides **technical evidence of identities verified by the system and actions recorded by the system**. That does not automatically prove who physically held the device, whether they acted voluntarily, or whether the account was compromised. When reporting, distinguish clearly:

- **The system authenticated principal X** via a declared mechanism.
- **The system permitted or denied request Y** under policy version P.
- **Resource Z changed state** following an identified transaction.
- **Who the real-world human was** and their motive: requires additional evidence, never inferred solely from an ID.

Consequently, absolute "non-repudiation" should never be promised merely because a system keeps logs.

## 3. Actors and Concepts That Must Be Distinguished

A simple request may involve a single user. Yet a privilege-grant command may be submitted by a user from a UI, authenticated by an API gateway, authorized by an admin service, executed by a worker minutes later, and persisted by a database. If only `actor = service-account` is logged, investigators lose track of the initiator. Conversely, if only `actor = user` from the client payload is logged, an attacker can spoof identities.

| Concept | Meaning | Example |
|---|---|---|
| **Actor** | Subject held accountable for the action in an event, per explicit definition | Admin user_17 requests a role grant |
| **Authenticated principal** | Identity verified by a trusted component in the current context | Principal from a verified session or access token |
| **Initiator** | Subject starting the operation chain | Person clicking "Grant access" |
| **Executor** | Workload or component actually executing the step | admin-api, role-worker |
| **Delegated actor / on-behalf-of** | Subject acting for someone else under verifiable delegation | Support agent granted temporary access |
| **Subject** | Entity affected by the action; may differ from the actor | User receiving the role |
| **Resource / target** | Resource being read, modified, deleted, exported, or configured | Role binding RB-42 |
| **Action** | Operation type carrying business or security meaning | role.grant |
| **Outcome** | Result of each step with clear semantics | requested, denied, committed, failed |
| **Authority / policy** | Authorization basis for the operation | policy role-admin/v7 |
| **Correlation context** | Data linking events across services | request_id, trace_id, command_id |

Schema designs need not use these exact column names, but must keep **distinct semantics** across these identities.

### 3.1. Common Actor Scenarios

**Direct human user:** actor is the authenticated user; executor may be one or more services. User ID must come from a verified token/session, never from the request body.

**Automated service:** actor is a workload identity or service principal. If a cron job periodically revokes privileges, do not assign a fixed administrator as the actor merely because they created the cron job months earlier.

**User-initiated, worker-executed task:** record the real verified user as initiator **at command creation**, and record the worker as executor upon execution; link them via command/job ID. User context passed to a worker must have trustworthy provenance and explicit validity bounds.

**Acting on behalf of someone else:** record both the operator and the represented subject; verify the delegation grant before logging "on behalf of". Controlled impersonation needs dedicated events marking start, end, reason, and approval.

**Unauthenticated request:** no trustworthy user ID exists. Record `actor.kind = anonymous/unknown` along with technical indicators such as session reference, network origin, and access method within data-policy limits. Never derive user ID from the username typed into a login form.

**Internal system:** internal actors still need specific identities and scopes; "system" is too vague when multiple pipelines or agents hold different privileges.

### 3.2. Identifier Rules

- Use **stable, internal, non-reused IDs**; never use display names or emails as primary keys.
- Attach **tenant ID** verified from the authorization context; a tenant ID in a URL is merely a selection request and must be verified.
- When displaying account names, look them up through an access-controlled layer or store display snapshots under minimization policies.
- Deleted users may still require audit evidence within applicable retention windows; apply pseudonymization and proper retention policies.
- Actor identity and session identifier differ: session references link sessions; avoid logging raw session secrets or tokens.
- Every input identifier string must be length-bounded, normalized, and safely encoded on output to prevent log injection, misdirected queries, and investigative noise.

## 4. Trust Boundaries and Threat Model

An audit event traverses multiple components. Every receiver must know **which source is authoritative to assert what**.

~~~mermaid
flowchart LR
    U[User or client] --> G[Authenticating gateway]
    G --> A[Authorization and API]
    A --> B[Transaction DB]
    B --> O[Transactional outbox]
    O --> C[Audit collector]
    C --> S[Audit store with restricted edit rights]
    S --> Q[Query and analysis]
    W[Worker with workload identity] --> A
    P[Policy and schema registry] --> A
    C --> M[Missing-event monitoring]
    S --> M
~~~

**Boundary 1 — Client → gateway:** clients can arbitrarily send fields like actor_id, source_ip, tenant_id, or x-user. These are untrusted business inputs, never proof of identity. The gateway must validate sessions/tokens and normalize verified context.

**Boundary 2 — Gateway → service:** services trust gateway-propagated identity only over authenticated channels, with spoofed-header stripping policies, and while validating appropriate issuer/audience/scope or equivalent trust relationships. Never allow Internet traffic to reach services directly with forged internal headers.

**Boundary 3 — Service → outbox/collector:** a compromised service can emit fake events, skip emitting events, or alter contents before sending. Enforce producer identity, per-event-type ACLs, DB-to-audit reconciliation, heartbeat/sequence tracking, anomaly detection, and schema change controls.

**Boundary 4 — Collector → storage:** anyone administering the application database should not hold edit/delete rights over audit history. Enforce separate authorization, encryption, platform-appropriate immutable storage, and separation between key management and deletion rights.

**Boundary 5 — Storage → analyst:** audits may expose sensitive details about accounts, operations, and infrastructure layout. Queries must be restricted by role, tenant, and purpose; reading or exporting audits must itself be audited.

### 4.1. Attack Vectors to Consider

1. **Actor spoofing:** client injects an admin's actor_id into the request.
2. **Header spoofing:** attacker sends x-verified-user via a path bypassing the gateway.
3. **Confused deputy:** an over-privileged service executes a request exceeding the user's authority and the audit falsely implies the service acted autonomously.
4. **Untraced impersonation:** support staff act under a customer's identity while logs show only the customer.
5. **Log injection:** a user-controlled field carries newlines/JSON fabricating plausible-looking events.
6. **Log tampering/deletion:** a privileged actor deletes, edits, or overwrites events after misconduct.
7. **Silent drop:** full queues, network partitions, or collector failures drop evidence without alerting.
8. **Replay and duplicates:** duplicate delivery causes dashboards to double-count or skew timelines.
9. **Cross-tenant disclosure:** a tenant A investigator accesses tenant B events.
10. **Audit-as-exfiltration:** audit payloads inadvertently capture passwords, access tokens, secrets, or excessive personal data.

Each risk demands active controls, detection mechanisms, and test evidence; logging alone does not prevent these attacks.

## 5. Deciding Which Events Mandate Auditing

Never log entire request bodies and call it auditing. Select events from **actions impacting security, permissions, data, or business accountability**, with well-defined semantics and states.

| Category | Suggested Event Type | What Must Be Known? |
|---|---|---|
| Identity lifecycle | identity.user.created, identity.user.disabled | Who created or disabled the account; which target |
| Authentication | auth.login.succeeded, auth.login.failed, auth.mfa.changed | Mechanism, outcome, trusted source; no secrets |
| Sessions and tokens | session.revoked, api_key.created, api_key.revoked | Who issued the command, which credential reference |
| Authorization | access.role.granted, access.role.revoked | Who granted/revoked, role, scope, policy, and outcome |
| Elevated privileges | privilege.elevation.started, privilege.elevation.ended | Time-bound grant, purpose, approval, status |
| Sensitive data | sensitive_record.read, data.exported | Actor, data class, volume, scope, purpose |
| Security changes | security.policy.changed, audit.config.changed | Filtered before/after, policy version, executing actor |
| Secrets/keys | secret.accessed, key.rotated, key.revoked | Key reference, operation, outcome; never secret values |
| Deploy and config | release.promoted, release.rolled_back | Artifact digest, environment, approver, controller |
| High-risk business ops | payment.refunded, transfer.approved | Command and transaction, actor, committed outcome |
| Audit access | audit.records.viewed, audit.records.exported | Who queried/exported audit data, scope, and purpose |
| Jobs and automation | job.config.changed, job.executed | Who configured, running workload identity, impact |

Event type names are suggested conventions only. Maintain a **versioned catalog** specifying owner, action definition, producer, resource, outcome, risk tier, required fields, retention class, and emission rules.

### 5.1. Denied Events Matter Too

A denied permission-change request can be evidence of privilege probing. Audit events should capture **action attempted** and **authorization decision = deny**, without implying the resource changed. Never store token contents or details aiding control bypass.

When repeated unauthorized attempts occur, security alerts can correlate multiple denied events. Individual high-risk denial events generally must be retained intact, whereas routine query traffic may follow risk- and obligation-defined sampling or aggregation policies.

### 5.2. Different Phases Produce Different Events

For an asynchronous command, states carry distinct meanings:

- **requested:** intent received and command ID created.
- **authorized / denied:** policy allowed or denied at decision time.
- **accepted / queued:** system accepted work for processing; effect not yet guaranteed.
- **committed / completed:** effective state durably written or confirmed by partner.
- **failed / cancelled / compensated:** operation failed, was cancelled, or had a compensating action applied.

Never emit `.completed` events from HTTP middleware upon returning HTTP 202; that proves only acceptance. Outcome events must originate from components aware of actual execution state.

## 6. Designing Investigable Audit Schemas

A solid schema answers **who, what, where, when, why, how, and outcome**, and is versioned so system evolution does not break consumers.

### 6.1. Core Field Groups

| Field | Meaning and Rules |
|---|---|
| event_id | Stable unique ID supporting retry deduplication; never accepted unverified from clients |
| event_type, schema_version | Event definition and contract version |
| occurred_at, recorded_at | Occurrence time per trusted producer and ingestion time per collector |
| producer / environment | Emitting service, workload identity, and release version |
| tenant_id | Verified tenant scope |
| actor | Initiating or accountable subject with fixed semantics |
| authenticated_principal | Identity authenticated at the trust boundary |
| executor | Workload performing the operation |
| delegation | Delegation/impersonation chain if present and verified |
| action, resource | Command and target resource, ID, and resource kind |
| authorization | Policy ID/version, decision, relevant permission scope |
| outcome | requested/denied/committed/failed... with clear semantics |
| change_summary | Filtered modified fields, before and after values where safe |
| request_id, trace_id, command_id | Correlates requests, services, and jobs; never substitutes for actor ID |
| reason_code, approval_ref | Selected reason and approval proof, if applicable |
| integrity / ingestion | Producer auth proof, sequence, ingestion timestamp, verification status |

### 6.2. Example Role-Grant Event

~~~json
{
  "event_id": "evt_01JEXAMPLE7H5",
  "event_type": "access.role.granted",
  "schema_version": 2,
  "occurred_at": "2026-12-03T03:10:35.123Z",
  "producer": {
    "service": "identity-admin-api",
    "instance_ref": "workload_identity_ref",
    "release_id": "identity-admin-v24"
  },
  "tenant_id": "tenant_0042",
  "actor": {
    "kind": "human_user",
    "id": "user_017",
    "authenticated_principal_id": "user_017",
    "session_ref": "sref_8c1"
  },
  "executor": {
    "kind": "workload",
    "id": "service_identity_admin_api"
  },
  "action": "grant_role",
  "resource": {
    "kind": "role_binding",
    "id": "binding_081",
    "subject_id": "user_052",
    "role_id": "role_finance_approver"
  },
  "authorization": {
    "decision": "allow",
    "policy_id": "tenant-role-administration",
    "policy_version": "v7",
    "effective_scope": "tenant_0042"
  },
  "outcome": "committed",
  "change_summary": {
    "before": "role_absent",
    "after": "role_present"
  },
  "correlation": {
    "request_id": "req_72c",
    "trace_id": "trace_93a",
    "command_id": "cmd_450"
  },
  "reason_code": "approved_access_request",
  "approval_ref": "approval_1108"
}
~~~

This payload is **illustrative**, containing no real keys, tokens, emails, or personal names. IDs do not prove authenticity if the producer is unauthenticated; proof depends on trust boundaries, producer authorization, and write-path protections.

**Distinguish actor and subject:** user_017 performed the action; user_052 received the role. Logging only subject_id and treating it as actor flips investigative conclusions completely backward.

**Distinguish decision and outcome:** `authorization.decision = allow` means policy permitted it; `outcome = committed` means the change took effect. Both must be substantiated at their respective enforcement points.

### 6.3. Schema for Failed Actions

A denied action may lack a resource ID if the target does not exist or cannot be disclosed. Use an opaque reference/resource classification per policy without implying the resource changed. The event may contain `decision = deny`, `outcome = denied`, `reason_code = insufficient_scope`, and the authenticated actor. Never leak sensitive internal error messages to client responses.

For failures prior to successful authentication, never set `actor.id` from a form-submitted username. Record `actor.kind = anonymous` and optionally `attempted_identifier_hmac` using a separately controlled key if correlation is genuinely required and policy permits; avoid plain hashing over easily guessed dictionary inputs.

### 6.4. Versioning and Compatibility

- Producers stamp `schema_version` on every event; consumers must parse all supported versions.
- Never alter the semantics of an existing investigative field without incrementing the version.
- Required fields such as `actor.kind`, `event_type`, `resource.kind`, and `outcome` must undergo schema validation.
- When changing enums or actor representations, support migration windows and explicit mapping rules.
- A service must not stamp `actor = unknown` and still claim full accountability for actions requiring a verified actor.
- Bound event payload sizes; route malformed data into a safe quarantine flow with alerts rather than silently dropping evidence.

## 7. Deriving Actors From Verified Identity Context

### 7.1. Processing Flow at the API Boundary

1. Gateway or API authenticates token, session, or mTLS identity; validates issuer, audience, expiration, revocation status, and applicable constraints.
2. Authorization determines the effective principal, permissions, permitted tenant, and action/resource scope.
3. Application constructs audit context from **verified authentication and authorization results**, attaching request_id/trace_id and actor.
4. Business code emits events reflecting actual state transitions alongside the verified context.
5. Audit pipeline attaches producer identity, validates schema, and enforces per-producer permissions.

Illustrative pseudocode:

~~~text
function buildAuditContext(verifiedIdentity, authorizationDecision, request):
    require(verifiedIdentity.wasValidatedByTrustedVerifier)
    require(authorizationDecision.wasEvaluatedByPolicyEngine)

    return immutableAuditContext(
        actorKind = verifiedIdentity.principalKind,
        actorId = verifiedIdentity.principalId,
        tenantId = authorizationDecision.verifiedTenantId,
        sessionRef = verifiedIdentity.opaqueSessionReference,
        authMethodClass = verifiedIdentity.methodClass,
        policyId = authorizationDecision.policyId,
        policyVersion = authorizationDecision.policyVersion,
        requestId = trustedRequestId(request),
        traceId = trustedTraceContext(request)
    )
~~~

`trustedRequestId` and `trustedTraceContext` must regenerate or sanitize per boundary policy; client-supplied `traceparent` helps tracing but is not authentication proof. Never read actor directly from JSON bodies or untrusted headers.

### 7.2. Service-to-Service and Workload Identity

When an API invokes a worker, at least two facts apply:

- **Executor identity:** worker authenticated via workload identity (mTLS, token, or equivalent) with constrained execution rights.
- **Initiator context:** who originally issued the command, which request/command, scope, and approval timestamp.

Workers must not blindly trust `initiated_by` fields in a message queue. Message producers must be authenticated; payloads need appropriate provenance, audience, scope, and expiry/replay protection; workers re-verify task permissions at execution time per architecture. Broker signatures alone do not replace target resource policies.

If a legacy job's human initiator cannot be proven, the only trustworthy actor may be the workload identity. Record `provenance_unknown` explicitly and improve identity propagation afterward; never guess human names.

### 7.3. Delegation, Impersonation, and Break-Glass

Model when support staff receive temporary access to a customer account:

~~~yaml
actor:
  kind: human_user
  id: support_009
authenticated_principal:
  kind: human_user
  id: support_009
delegation:
  mode: support_access
  on_behalf_of_subject: customer_301
  grant_ref: delegated_grant_821
  approved_by_ref: approval_471
  expires_at: "2026-12-03T04:00:00Z"
executor:
  kind: workload
  id: support_portal_api
resource:
  kind: customer_account
  id: customer_301
action: customer_account.read_sensitive
~~~

Never record `customer_301` as the actor **performing** the action. The delegation chain must capture granter, scope, reason, expiration, and revocation conditions. Starting/ending impersonation, invoking break-glass access, and reading sensitive data require distinct events.

Break-glass flows may bypass normal approval paths yet must minimize scope, record explicit reasons, undergo independent auditing, and auto-revoke on schedule. Never allow users to edit events after privileges expire.

## 8. Coupling Audits With Business Transactions

The hard problem is atomicity: **data mutates without an audit record**, or **audit claims success while data did not mutate**. Sequentially calling two independent APIs cannot prevent both failures under crashes or network partitions.

### 8.1. Transactional Outbox for Committed Events

When business data and outbox live in a transaction-capable database, write both in the same transaction:

~~~sql
-- Simplified example on a transaction-capable RDBMS.
BEGIN;

-- Update permitted only after authorization was evaluated at the app layer
-- and current state matches expected version.
UPDATE role_bindings
SET role_id = :new_role_id,
    version = version + 1
WHERE id = :binding_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version;

-- Write committed event only when UPDATE affected valid row count.
INSERT INTO audit_outbox
    (event_id, event_type, schema_version, payload, created_at)
VALUES
    (:stable_event_id, 'access.role.granted', 2, :validated_payload, CURRENT_TIMESTAMP);

COMMIT;
~~~

This SQL illustrates a **design pattern**, not production-ready code. Applications must check exact affected row counts, uniqueness constraints, and pre-transaction authorization; on update failure, roll back the transaction and log failed or denied events via an appropriate separate path. Parameterize placeholders; handle races, locking, and isolation levels per the target database.

**Strength:** if the transaction commits, the outbox record commits alongside business data. Audit relay workers can retry after crashes. **Limitation:** the outbox alone does not prove the event reached the final store; monitor lag, durability, outbox edit/delete permissions, and ingest acknowledgements.

### 8.2. Denied Events and Pre-Commit Failures

Requests denied by authorization create no business transaction. Emit events via a safe audit path dedicated to denied decisions with verified policy metadata; never fabricate committed records.

For particularly high-risk operations, an organization may mandate durable audit evidence before proceeding. If recording cannot be guaranteed, the system can fail **fail-closed** for that operation. For routine reads or availability-critical paths, policy-governed durable buffering and graceful degradation can apply. No single rule fits all events: classify risks and specify audit failure behaviors explicitly.

### 8.3. Retries and Deduplication

Outbox consumers typically operate under at-least-once delivery: events may be redelivered. `event_id` must remain stable for **the same logical emission**; collectors use uniqueness constraints or idempotent ingestion to drop duplicates while still permitting two distinct business actions with identical payloads to appear separately.

Never mint a new `event_id` on every retry. Never attempt deduplication by deleting all events with matching payloads: two admins granting then revoking privileges can produce near-identical payloads with entirely different meanings.

### 8.4. Asynchronous States

For example, an API accepts a sensitive report export and returns HTTP 202. At that moment the event is `report.export.requested`/`accepted`; only after the worker finishes uploading should it emit `report.export.completed` with executor and appropriate output reference. If the job is cancelled or fails, emit matching events. Link all events via `command_id` with distinct timestamps.

Cross-service workflows lack a shared DB transaction: apply idempotency, event versions, correlation, outbox/inbox, and reconciliation; never claim cross-system exactly-once delivery unless proven.

## 9. Event Ordering, Time, and Tracing Action Chains

### 9.1. Do Not Treat Timestamps as Absolute Order

Host clocks skew; events may reach storage in a different order than emitted. Use UTC with explicit timezone format (e.g., ISO 8601), synchronize system clocks, and record both `occurred_at` and `ingested_at`.

To establish order within a single entity, prefer **transaction sequence/version**, event offsets, or causal links issued by a trusted system. Trace IDs indicate shared workflow membership, not global commit order.

### 9.2. Causal Linking

A privilege-change sequence might look like:

~~~text
request_id=req_01
  authorization.checked           decision=allow   policy=v7
  access.role.change.requested    command=cmd_88
  access.role.granted             command=cmd_88  binding_version=12
  cache.permission.invalidated   command=cmd_88
  notification.sent              command=cmd_88
~~~

If `notification.sent` fails, `access.role.granted` may still have committed. Investigations must know **which event represents business truth** versus side tasks. Use `parent_event_id` or `causation_id` when branches exist and independent outcomes must be distinguished.

### 9.3. Actor-Based Query Strategies

Common queries:

- "All privilege-escalation actions initiated by principal P in tenant T."
- "Who modified security policies prior to a spike in `access.denied` events?"
- "All worker tasks spawned from command C, including failed attempts."
- "Which break-glass sessions accessed sensitive datasets?"
- "Are there any DB mutation records missing corresponding audit events?"

Index by `tenant_id`, `occurred_at`, `actor.id`, `resource.id`, `event_type`, and `command_id`; consider partitioning by time and data class. Avoid indexing arbitrary payloads containing sensitive data.

## 10. Protecting Audit Integrity and Provenance

### 10.1. Read and Write Separation

Each producer may emit only event types matching its service and scope. Collectors have append access to storage, while edit/delete rights over history must be strictly restricted and separately administered. App operators do not automatically receive audit store admin rights.

Role separation model:

| Role | Needed Permissions | Permissions to Avoid |
|---|---|---|
| Application producer | Emit permitted schema-valid events | Edit/delete ingested events; read entire audit store |
| Audit collector | Validate, ingest, append, stamp metadata | Arbitrarily read out-of-scope sensitive data |
| Investigator | Query events within approved scope | Edit original events or alter retention |
| Audit security admin | Manage access policies and integrity checks | Unilaterally alter retention and erase tracks |
| Retention service | Execute policy-compliant scheduled deletion when eligible | Delete outside policy or under legal hold |
| Break-glass operator | Approved, audited temporary access | Standing unrestricted permissions |

### 10.2. Immutability, Tamper Resistance, and Verification

Protection layers may include:

1. **Append-only contract:** write API exposes append only, offering no update/delete to regular producers.
2. **Separate store:** application credentials cannot modify audit data; restrict infrastructure admin privileges.
3. **Immutable storage/WORM where appropriate:** retain versions or objects against modification for configured periods, honoring retention and legal hold policies.
4. **Encryption in transit and at rest:** independent key management, rotation, access monitoring, and decryption auditing.
5. **Source authentication:** workload identity, trusted channels, signatures or policy-based auth; validate schema and allowed event types.
6. **Completeness checks:** reconcile mutation/transaction counts against outbox and audit store; alert when producers go abnormally silent.

**Hash chaining** or **Merkle proofs** help detect alteration of recorded data when roots/anchors are independently protected. However, a hash chain alone **cannot detect** events omitted before entering the chain, nor stop an attacker holding rights to alter both data and anchor. Add completeness reconciliation, separation of duties, and pipeline integrity controls.

### 10.3. Auditing the Audit System Itself

Logging into the audit console, running sensitive queries, downloading or sharing results, modifying retention, changing access roles, disabling collectors, or placing legal holds may all require auditing. To avoid infinite loops, explicitly define event types and an independent meta-audit layer; never recursively emit events for every internal collector read in an unbounded feedback loop.

## 11. Protecting Sensitive Data Inside Events

Audits have long lifespans, are replicated for analytics, and are accessed across teams. Over-logging sensitive data can turn the audit store into a severe breach vector.

**Never log verbatim** passwords, OTPs, private keys, access/refresh tokens, session cookies, secrets, connection strings with credentials, payment card payloads, detailed medical records, or unnecessary private content. When proving a value changed, prefer state labels, opaque references, data classes, reason codes, or controlled fingerprints.

### 11.1. Field-Level Minimization

| Data | Preferable Representation |
|---|---|
| New password | action=password.changed, subject_id, result; store neither password nor password hash |
| Newly created API key | credential_ref, key type, scope, created_at; never store the key |
| Sensitive document access | document_id or opaque ref, actor, decision, sensitivity label |
| Permission change | role ID, resource scope, before/after role ID; never dump full profile |
| Dataset export | export_id, record count, classification, storage ref, and expiry |
| IP or device fingerprint | Purpose-bound collection, restricted access/retention; not public by default |
| User-provided reason | Validated/sanitized text or reason_code with length limit |
| Failing request contents | Error code, parser class, trace ref; never log raw request body |

**Pseudonymization** reduces exposure yet remains linkable to individuals while mapping keys or auxiliary attributes exist. Plainly hashing an email does not guarantee anonymity because dictionary attacks remain trivial.

### 11.2. Retention, Deletion, and Legal Hold

Retention must reflect applicable legal/contractual obligations, investigative value, data classification, cost, and privacy. No default day count fits all systems. Specify:

- Retention windows per event type and sensitivity class.
- Who can modify policies, who approves exceptions, and how changes are audited.
- Legal hold or active investigation workflows, including reason, owner, and release conditions.
- Timely deletion or de-identification mechanisms covering replicas, indexes, and analytics data.
- How personal-data requests are handled under applicable regulations while preserving mandatory evidence.

Audit storage immutability and data deletion obligations must be designed together from the outset; consider separating long-lived event metadata from shorter-lived sensitive details.

## 12. When Audit Recording Fails: Choosing a Safe State

Auditing cannot be assumed always available. Collectors may go down, queues fill, storage fail, networks partition, or schema policies reject events. Define consequences by **operation risk level**.

| Operation | When Audit Pipeline Fails | Principle |
|---|---|---|
| High-level admin role changes | Deny or hold when durable recording per policy cannot be assured | High-privilege actions demand accountability |
| Security configuration changes | Keep configuration unchanged, alert operators | Secure defaults |
| Business transactions sharing DB with outbox | Commit business+outbox together or roll back entire transaction | Prevent un-evidenced mutations |
| Very high-volume failed logins | Buffer and rate-limit within bounds; alert on dropped events | Prevent resource exhaustion from spam |
| Routine read queries | Apply documented risk policy | Balance availability and privacy |
| Queued async jobs | Retain command/event, retry with idempotency and backoff | Never claim completed prematurely |

**Fail-closed** suits high-sensitivity actions, though indiscriminate use causes denial of service. **Fail-open** must never be an unconditional default because it creates evidence gaps. Designs need a documented **degraded mode**: which operations halt, which buffer, and thresholds triggering incidents.

### 12.1. Monitoring Pipeline Health

Measure at minimum:

- Latency percentiles from `occurred_at` to `ingested_at`; separate clock skew from queue lag.
- Counts of emitted, received, accepted, duplicate, schema-rejected, quarantined, and unreconciled events.
- Outbox backlog per service, oldest pending event age, retry counts, and dead-letter queues.
- Sequence/heartbeat gaps and mismatches between mutations and audit events.
- Producer authentication failures, integrity verification failures, retention or access permission changes.
- Remaining buffer capacity, storage volume, cost, and encryption/key status.

Alert on complete silence from critical producers, not only on explicit collector errors. A compromised service may **go quiet**; anomalous silence is itself a signal.

## 13. Multi-Tenancy and Organizational Context

Tenants represent a critical security boundary. If a tenant A user requests tenant B's audit logs, the authorization layer must reject it. Filtering `WHERE tenant_id` in the UI without API/database enforcement is insufficient if queries run with broad privileges.

### 13.1. Tenant_id Must Be Verified

If an API receives `/tenants/T/resources/R`, `T` is untrusted input. The policy engine must verify the principal holds rights in `T` and `R` truly belongs to `T`. Events record `tenant_id` from **verified decisions**, not merely from the URL.

Cross-tenant actions may be legitimate for specialized operators, but require explicit scope, approval, time bounds, purpose, and separate auditing. Platform-wide queries require specific justification and must never be a default permission for every analyst.

### 13.2. Data Partitioning

Audits can be partitioned/routed by tenant or sensitivity, yet controlled cross-tenant query support must exist for platform-wide incident investigations. Tenant deletion, migration, and retention must account for audit trails alongside related data.

### 13.3. Audit Read Permissions

A tenant admin may need membership history for their own tenant, without seeing internal authentication details, network addresses, or internal investigative metadata. Define field-level redaction and query policies by viewer role, purpose, and access conditions.

## 14. End-to-End Example: Privilege Grant and Incident Investigation

Suppose admin Mai (`user_017`) requests granting the `finance_approver` role to employee Linh (`user_052`) in `tenant_0042`. The command traverses gateway, `admin-api`, `role-worker`, and DB.

### 14.1. Valid Flow

1. Gateway authenticates Mai via a valid session, capturing principal and tenant scope.
2. Authorization verifies Mai can manage `finance_approver` in `tenant_0042` under policy v7.
3. API creates `command_id` and event `access.role.grant.requested` with actor Mai and resource Linh's role binding.
4. Worker receives the command, authenticates the message producer, and establishes its own worker executor identity.
5. Worker re-checks preconditions and commits the role binding alongside outbox event `access.role.granted`.
6. Collector ingests the event; indexing and alerting support queries by actor, subject, and `command_id`.
7. Audit viewer lets authorized investigators inspect the action chain while unauthorized operators cannot alter or delete records.

### 14.2. If the Actor Is Spoofed

Attacker sends body:

~~~json
{
  "target_user_id": "user_052",
  "role_id": "role_finance_approver",
  "actor_id": "user_017",
  "tenant_id": "tenant_0042"
}
~~~

If the request is actually authenticated as `user_099` who lacks privileges, the service denies it. The audit event records `actor = user_099`, `outcome = denied`, `action = grant_role`, policy version, and filtered target; client-supplied `actor_id` is never used to populate `actor`. Sanitized spoofed-input signals can be logged in security telemetry without confusing them with verified identities.

### 14.3. If the Grant Commits While Collector Is Offline

Because the role binding and outbox share a transaction, the permission change commits alongside its audit intent. The relay retries once the collector recovers; `event_id` stays unchanged and the collector deduplicates. Monitoring alerts on outbox lag, and policy may pause further grants if risk thresholds are exceeded.

Be cautious: the outbox is not final evidence until verified, ingested, and stored per retention policy. If a DB admin can arbitrarily delete outbox rows before ingestion, add compensating controls and reconciliation.

### 14.4. If the Grant Occurs via Impersonation

Support agent `support_009` may be temporarily authorized to act for a customer admin. Audits must capture `actor = support_009`, `authenticated_principal = support_009`, `executor = workload`, delegation grant, reason, and customer subject. Recording only the customer admin as actor misattributes blame to the customer.

### 14.5. Incident Reconstruction

Upon detecting anomalous `finance_approver` grants, investigators query by `event_type`, time window, tenant, actor, and `command_id`; verify `policy_version`/`approval_ref`; compare against actual role bindings; and raise alerts. Queries, investigative exports, and break-glass actions also generate matching audit events.

## 15. Application-Boundary Code Pattern

An audit API is easy to misuse if developers can pass arbitrary `actor_id` values. Good interfaces accept a **verified context** produced at authentication/authorization boundaries plus an allowlisted event data object.

~~~typescript
// TypeScript pseudocode: type names and implementations are illustrative.
type VerifiedAuditContext = Readonly<{
  principalId: string;
  principalKind: "user" | "workload" | "anonymous";
  verifiedTenantId: string;
  policyId: string;
  policyVersion: string;
  decision: "allow" | "deny";
  requestId: string;
  traceId?: string;
  commandId: string;
}>;

type RoleGranted = Readonly<{
  resourceId: string;
  subjectId: string;
  roleId: string;
  beforeVersion: number;
  afterVersion: number;
}>;

// VerifiedAuditContext factory exists only inside the trusted boundary;
// API handlers never cast request.body directly into VerifiedAuditContext.
function buildRoleGrantEvent(
  context: VerifiedAuditContext,
  change: RoleGranted,
  executorIdentity: string,
) {
  if (context.decision !== "allow") {
    throw new Error("Cannot emit committed event for denied action");
  }

  return {
    eventId: stableEventId(context.commandId, "role-granted"),
    eventType: "access.role.granted",
    schemaVersion: 2,
    actor: {
      kind: context.principalKind,
      principalId: context.principalId,
    },
    tenantId: context.verifiedTenantId,
    executor: {kind: "workload", id: executorIdentity},
    resource: {
      kind: "role_binding",
      id: change.resourceId,
      subjectId: change.subjectId,
      roleId: change.roleId,
    },
    outcome: "committed",
    authorization: {
      decision: "allow",
      policyId: context.policyId,
      version: context.policyVersion,
    },
    correlation: {
      requestId: context.requestId,
      traceId: context.traceId,
      commandId: context.commandId,
    },
    change: {
      beforeVersion: change.beforeVersion,
      afterVersion: change.afterVersion,
    },
  };
}
~~~

**Example limitations:** TypeScript's type system does not enforce runtime boundary guarantees if code casts or invokes builders directly. Production requires module/service encapsulation, signed/authenticated cross-process context propagation, runtime validation, RBAC, and bypass testing. `stableEventId` must avoid collisions across distinct executions while never minting two IDs for a single retry.

### 15.1. Events Independent of HTTP Handlers

Place audit emission at **authoritative decision or commit points**, such as domain services or transaction boundaries, so APIs, CLIs, cron jobs, and message handlers obey identical rules. Middleware helps audit request attempts/authn/authz, yet HTTP middleware alone cannot know whether the underlying transaction actually committed.

### 15.2. Schema Registry and Review

Register new event types in a catalog specifying owner, data classification, retention policy, mandatory authorization context, and filtered sample payloads. Linters/tests can fail builds when events omit essential fields or attempt to emit high-privilege events without a verified actor.

## 16. Testing Audit Architecture

### 16.1. Identity and Authorization Tests

| Test | Trigger | Expected Outcome |
|---|---|---|
| Spoof actor | Under-privileged user sends admin's actor_id | Denied; event records actual verified user |
| Spoof tenant | Tenant A user sends tenant B | Denied; no tenant B data leaked |
| Spoof internal header | Client sends internal user header | Gateway strips/overwrites; service ignores untrusted input |
| Expired delegation | Worker receives expired grant | Denied or re-evaluated; event records basis |
| Support impersonation | Agent accesses customer account | Actor = agent; subject = customer; grant recorded |
| Unauthenticated attempt | Client submits another person's username | Actor = anonymous/unknown, never assigned to that person |
| Audit viewer privilege | Tenant A analyst requests tenant B | Query denied, audit access logged |

### 16.2. Transaction and Resilience Tests

- Kill process after DB commit but before outbox relay; event still delivers upon recovery.
- Disconnect collector, forcing multiple retries; event counted once per `event_id`.
- Force same-transaction outbox write failure; business mutation rolls back as designed.
- On authorization denial, no fake committed event exists; denied event records per policy.
- Trigger concurrent grants causing version conflicts; only truly committed mutations emit committed events.
- Test backpressure, buffer exhaustion, dead-letter handling, and missing-event alerts.
- Induce clock drift and out-of-order delivery; queries still distinguish `occurred_at`, `ingested_at`, and causal sequence.

### 16.3. Tamper Resistance and Privacy Tests

- Producer attempts update/delete of ingested audit; system denies.
- App operator tries altering retention or reading out-of-scope audits; system denies.
- Input contains newlines, fake JSON, special Unicode, or oversized strings; queries/renderers preserve single-event boundaries.
- Payload carries test passwords or tokens; verify redaction and ingestion blocking as configured.
- Modify bytes inside storage or evidence roots; integrity verification detects discrepancy.
- Verify timely deletion/de-identification and policy-compliant legal holds; no unintended retention gaps.

### 16.4. Acceptance Metrics

Each system should set quantitative targets for:

- **Audit coverage:** share of cataloged mandatory actions emitting valid events.
- **Integrity:** detection rate for tampering, unverified origins, missing sequences, and mutation-to-audit mismatches.
- **Latency:** commit-to-queryable event delay at target percentiles.
- **Availability:** protective behavior during collector/queue outages and pipeline recovery time.
- **Privacy:** zero secrets in events, tenant/field query restrictions enforced.
- **Traceability:** ability to link actor → decision → command → mutation → async effect during drills.

Never claim "100% completeness" solely by counting messages received at the collector; reconcile against **authoritative mutation sources** and run failure injection.

## 17. Common Design Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Actor taken from request body | Operation attribution spoofed | Derive from verified security context |
| Logging only service account | Initiator lost | Store initiator + executor + delegation |
| Setting subject as actor | Affected user blamed | Separate actor and `resource.subject` |
| Conflating allow with committed | Audits report uncommitted changes | Emit stage-accurate events |
| Free-text logging | Hard to query, injection-prone, unstable | Versioned event schemas, validation, encoding |
| Non-atomic DB write then event send | Mutations lose audits on crash | Transactional outbox / durable strategy |
| Generating new `event_id` on retry | Double-counting, false alerts | Stable event ID, ingest deduplication |
| Reading timestamps as total order | Broken timelines under clock skew | Sequence/version/correlation and `ingested_at` |
| Audits share app DB permissions | Admin can erase tracks | Separate storage and keys/roles, SoD |
| Hashing events without completeness checks | Omitted events go undetected | Reconciliation, heartbeats, independent anchors |
| Logging full request bodies | Leaks tokens, PII, secrets | Field allowlists, redaction, minimal metadata |
| Silent audit pipeline failures | Unlogged privileged actions | Backpressure policies, alerting, fail-safe |
| Analysts can read all tenants | Cross-tenant data boundary breach | Tenant/field-level authorization |
| Auditing only successful mutations | Misses probing and failed attempts | Separate semantic events for denied/failed |
| Not auditing audit store access | Blind to who viewed/exported evidence | Meta-audit and export controls |

## 18. Design Review Checklist

### 18.1. Event Definitions and Identities

- [ ] Audit event catalog defines owners, risk tiers, schema versions, and exact states.
- [ ] Actor, authenticated principal, initiator, executor, subject, and delegation are distinguished where needed.
- [ ] Actor ID and tenant ID come from verified trust-boundary context.
- [ ] Users cannot be attributed via client-asserted IDs.
- [ ] Events cover denied actions, privilege changes, break-glass, and sensitive audit queries.
- [ ] `request_id`, `command_id`, causation, and entity versions link events.

### 18.2. Reliability and Integrity Guarantees

- [ ] Critical mutations and audit outbox commit atomically or use a proven equivalent.
- [ ] Pipeline handling of retries, duplicates, out-of-order events, and poison messages is observable.
- [ ] Producer identity, schema validation, and allowed event types are enforced.
- [ ] Audit store restricts edit/delete; retention, access, and admin actions are independently audited.
- [ ] Reconciliation/heartbeats detect events dropped prior to ingestion.
- [ ] Fail-safe policy on audit pipeline failure is defined per operation category.
- [ ] Drills verify actor spoofing, missing events, tampering, and data-viewing permissions.

### 18.3. Data Minimization and Investigation Support

- [ ] Secrets, tokens, passwords, and sensitive raw request bodies are never logged.
- [ ] Schemas specify owners, classification, retention classes, and size limits.
- [ ] Audit queries authorize by tenant, role, and field level.
- [ ] Action chains can be traced from actor to actual business outcome.
- [ ] Legal hold, deletion/de-identification, and integrity evidence policies are defined.
- [ ] Dashboards monitor lag, missing sequences, schema rejections, drops, and unauthorized audit access.

## 19. Scenario Exercises

### Scenario A — Human or Service Actor?

The system receives a command from employee A and queues it. Two hours later worker B runs and updates C's privileges. The event records only `actor = worker B`.

**Task:** redesign actor, executor, and correlation fields for investigation; specify where data must be verified.

**Hint:** store verified principal A at command creation as initiator, workload B as executor, C as subject, `command_id`, and delegation/approval if applicable. Queue messages carrying initiator context need trustworthy provenance; workers validate execution scope and never blindly trust fields from unauthenticated producers.

### Scenario B — Event Exists, Wrong Conclusion

API emits `access.role.granted` immediately after policy returns allow. The transaction then rolls back due to conflict. Dashboards still report the role was granted.

**Task:** identify the cause and specify proper emission timing.

**Hint:** auditing allow is an authorization decision, not a committed outcome. Emit committed events from the successful transaction via outbox with mutation version and stable `event_id`; emit separate failed/conflict events if needed.

### Scenario C — Audit Store Healthy, Events Vanishing

Collector and storage report no errors, yet a compromised producer deliberately skips emitting events for role edits.

**Task:** how do you detect this when the hash chain of stored events remains intact?

**Hint:** reconcile source data mutations against audit/outbox, monitor producer heartbeats/sequences and anomalies, constrain producer rights, maintain independent anchors, and alert on silent intervals.

### Scenario D — Audit Queries Leak Data

Support staff may view only tenant A events, yet the query API uses an all-powerful DB account and accepts an arbitrary `tenant_id` parameter filter.

**Task:** redesign the query authorization boundary.

**Hint:** enforce principal and tenant authorization before querying, optionally paired with row-level/field-level security, constrain service account scopes, test cross-tenant access, and audit reads/exports.

### Scenario E — Free-Text Reason Field

A user-entered `reason` field contains an accidentally pasted token plus newline characters creating a "forged event" on dashboards.

**Task:** propose data limits and safe rendering mechanisms.

**Hint:** prefer `reason_code`, validate length/format, scan for secret patterns, encode on render, isolate records with immutable structured framing, and support policy-compliant scrubbing/de-identification of sensitive contents while preserving required audit metadata.

## 20. Conclusion

Audit events have value when they represent **verifiable truth about every action**: which identity was authenticated, who initiated, which workload executed, which permissions and policies applied, which target was affected, and what outcome actually occurred. Design must begin with trust boundaries and threat modeling, then tie into business transactions, resilient tamper-resistant pipelines, and scoped query access.

The cardinal rule is **never trust an actor field merely because it appears in a log**. Actors must derive from trustworthy identity proof; audits must withstand failures, avoid leaking sensitive data, and provide sufficient context for accurate, fair attribution.
