# Tracing the Requester, Approver, and Executing System

In an **Internal Developer Platform (IDP)**, a single self-service action can traverse multiple components: a developer submits a request in the portal, the self-service API authenticates and evaluates policies, a budget owner approves, the workflow engine schedules execution, a worker uses a machine identity to provision cloud resources, and the service catalog records the result. When an unexpected database appears or access permissions are misconfigured, the critical question is not merely "which job ran?" but:

**Who requested it? Who authorized it? Which policy applied? Which system actually mutated the resource? What evidence links those decisions into a trustworthy chain?**

End-to-end traceability is the ability to answer those questions without guessing from scattered log lines. For an IDP operated as **an internal product**, traceability both protects the organization against unauthorized changes and helps developers check progress, troubleshoot errors, and identify accountability at every step of the **golden path**.

This lesson in the **Request Workflows** chapter focuses on three actors: the **requester**, **approver**, and **executor**. Provisioning PostgreSQL for `billing-api` serves as the running example. Identifiers, APIs, schemas, and policies shown here are illustrative and **not runnable production configurations** for a specific product.

## 1. Traceability Is a Business Contract, Not Just Logging

A well-traced operation answers six questions:

| Question | Required Evidence | What Happens If Missing? |
|---|---|---|
| **Who requested it?** | Authenticated identity, tenant, service, role, and timestamp | Unclear who is accountable for the intent |
| **What was requested?** | Action/version, normalized inputs, digest, target | Cannot reconstruct what was reviewed |
| **Who approved it?** | Authorized approver/group, decision, scope, expiration | Cannot prove exception or cost sign-off |
| **Why was it allowed?** | Policy version, permission/guardrail results, reason codes | Unclear which conditions the request passed |
| **Which system executed it?** | Job/step, workload identity, cloud principal, provider operation ID | Cannot identify the technical actor causing mutation |
| **What changed and what was the result?** | Resource ID, postconditions, status, cleanup, and timestamps | Cannot reconcile live infrastructure with the catalog |

What matters is **recording a verifiable causal chain**:

> Valid request → policy decision → appropriate approval (if any) → execution authorization → infrastructure mutation → result verification → catalog and audit updates.

Traceability does not mean letting everyone read everything. A developer can view request status for services they manage, while detailed logs, security fields, and sensitive permission histories belong strictly to authorized roles.

### 1.1. Distinguishing Four Sources of Evidence

| Component | Best Answers | Does Not Replace |
|---|---|---|
| **Audit trail** | Who did what, under what authority, when, on what target? | Unprotected debug logs or metrics |
| **Request/job state** | Is the request pending, running, succeeded, failed, or cancelled? | Complete decision and change history |
| **Distributed trace/log** | Which technical call was slow/errored, how services interacted? | Business-grade identity and approvals |
| **Service catalog/resource inventory** | Who owns the resource now, where is it, which request created it? | Historical sequence of past events |

A distributed trace may expire after a few days, whereas audit logs must persist longer per governance policies. Conversely, audits need not capture every span and stack trace. **Design shared identifiers to link them rather than dumping everything into one uncontrolled log sink.**

## 2. Core Roles and Related Stakeholders

### 2.1. Requester

The requester is the human or workload authenticated by the system when creating the request—never an arbitrary `requestedBy` string sent by the client.

For example, an employee uses the portal to provision a database for `billing-api`:

- The Identity Provider authenticates `actorId` and tenant.
- The backend reads service ownership from the **service catalog**.
- Authorization verifies whether `actor` holds `database.create` rights on `staging`.
- The API saves the actor, target, and digest of normalized content in the request record.

If the request originates from CI/CD, the requester can be a **workload identity** such as a verified workflow/repository. You may additionally record who triggered the pipeline when a trusted source provides it, without substituting an unverified username for the workload identity.

### 2.2. Approver

The approver is the subject deciding on a **specific approval reason**: cost, data, operational exception, or access. For instance, `service-budget-owner` can approve over-threshold costs, but is not implicitly authorized to approve sensitive data access.

An approval record should include:

- Authenticated approver identity, role, and permission scope at decision time.
- Immutable `approvalId`, `requestId`, and `requestDigest` being approved.
- Justification, `APPROVED` or `DENIED` decision, timestamp, and expiration.
- Policy version, triggering rule, and supporting evidence/comments when required.
- **No self-approval (separation of duties)** rules when the risk type requires independence.

**Approvals do not grant permanent rights.** If the requester loses permissions, the service changes owner, or a new guardrail takes effect before the job runs, the IDP must re-evaluate the relevant conditions.

### 2.3. Executor

The executor can span multiple layers:

| Layer | Identity or ID to Store | Meaning |
|---|---|---|
| **Orchestrator** | Workflow run ID, service identity | Coordinates steps and states |
| **Worker** | Workload identity, pod/job identity, worker version | Process claiming and executing jobs |
| **Cloud/Kubernetes principal** | Cloud role/service account actually calling provider | Technical principal observed by provider |
| **Provider operation** | Cloud API request/operation ID, resource ARN/UID if any | Links API calls to real resources |
| **Service catalog updater** | Service identity writing to catalog | Who updated metadata post-provisioning |

A request created by a developer **does not mean cloud audit logs show that developer's principal**. The cloud may only see the IDP's service account. Hence store **both requester and executor**, plus the verified delegation chain. Never log "user called cloud API" when a worker actually used a machine identity.

### 2.4. Owners Differ from Executors

Beyond the three core roles sit **service owners**, **resource owners**, **policy owners**, **data owners**, and **platform operators**. If a platform operator intervenes to clean up a resource, they do not retroactively become the original requester; the intervention event must capture the **new actor**, reason, permissions, and link back to the original request.

## 3. Designing End-to-End Linked Identifiers

A common mistake is keeping only one `jobId` field, yet a pending request has no job, a job can have multiple attempts, and a request can create multiple resources.

| Identifier | Applies To | Usage Rule |
|---|---|---|
| **`requestId`** | Self-service intent | Stable throughout lifecycle; user-facing lookup key |
| **`approvalId`** | An approval decision/evidence | Bound to exact request/digest/role; never blindly reused |
| **`jobId`** | One executable job | Appears only once request qualifies to run |
| **`workflowRunId`** | One engine execution | May vary across recovery runs by design |
| **`stepId`, `attemptId`** | Specific step and attempt | Supports retries, compensation, and fault localization |
| **`eventId`** | Business/audit event | Deduplicates broker redeliveries |
| **`resourceId` / `providerOperationId`** | Resource or provider task | Reconciles actual infrastructure state |
| **`requestDigest`** | Normalized request content | Binds approval to exact content |
| **`correlationId`** | Group of related calls/events | Locates logs across systems |
| **`traceId` and `spanId`** | Distributed trace | Analyzes latency and paths; does not replace audit |
| **`idempotencyKey`** | Client request-creation intent | Retries of same intent resolve to same request |

### 3.1. How Identifiers Map Across the Lifecycle

~~~text
requestId = req_9101
  |-- requester: principal from IdP
  |-- requestDigest + policyDecision
  |-- approvalId = appr_9101
  |     |-- approver: budget-owner authorized at approval time
  |-- jobId = job_9101
  |     |-- workflowRunId = run_5521
  |     |-- stepId = provision-db
  |     |     |-- attemptId = attempt_2
  |     |     |-- cloudOperationId = op_cloud_8101
  |     |-- stepId = register-catalog
  |-- resourceId = pg_billing_staging_01
  |-- eventId: state transitions and outcomes
  |-- correlationId/traceId: technical calls
~~~

You do not need one single ID as the primary key everywhere. What matters is **persisting links durably** for bidirectional queries within authorized bounds: from request to job, job to provider operation, and catalog resource back to origin request.

### 3.2. Never Substitute IDs for Security

`requestId`, `jobId`, and `traceId` can appear in URLs, screenshots, or support tickets. Even with unguessable UUIDs, **every GET still requires object/tenant authentication and authorization**. Never embed tokens, passwords, personal emails, or secrets inside IDs.

`correlationId` is a linking attribute, **not proof of caller authorization**. Client-supplied headers may be accepted as lookup hints only after validating format/length, pairing with server-generated IDs, and never trusting them to spoof identity.

## 4. Traceability Flow from Request to Resource

~~~mermaid
flowchart TD
    A["Portal / CLI / CI submits request"] --> B["Self-service API authenticates actor"]
    B --> C["Cross-check IAM + service catalog"]
    C --> D["Policy engine: allow / approval / deny"]
    D -->|Deny| E["Audit DENIED + reason code"]
    D -->|Approval required| F["Persist request PENDING_APPROVAL"]
    F --> G["Approval service authenticates approver"]
    G -->|Rejected/expired| H["Audit decision + terminal state"]
    G -->|Approved| I["Record approvalId + digest + timestamp"]
    I --> J["Re-check permissions, quota, policy, and evidence"]
    D -->|Auto allow| J
    J -->|Failed| E
    J -->|Passed| K["Persist job + outbox + provenance"]
    K --> L["Worker runs with workload identity"]
    L --> M["Cloud/Kubernetes audit logs principal and operation"]
    M --> N["Verify postconditions"]
    N --> O["Resource in catalog + request result"]
    O --> P["Audit SUCCEEDED/FAILED + linked IDs"]
~~~

This path highlights that **the authorizer is not necessarily the provider caller**, and **the executor must never self-authorize beyond policy**. Even auto-approved cases must record `ALLOW_AUTO` policy evidence, the requester actor, and the worker identity.

### 4.1. Which Milestones Require Audit Events?

| Milestone | Illustrative Event | What to Capture |
|---|---|---|
| Request accepted | `REQUEST_ACCEPTED` | Request ID, actor, action, target, digest |
| Permissions/policy evaluated | `POLICY_EVALUATED` | Decision, reason codes, policy version |
| Routed to approval | `APPROVAL_REQUESTED` | Rule, approver role, deadline |
| Approver decides | `APPROVAL_GRANTED` / `APPROVAL_DENIED` | Approval ID, approver, scope, digest |
| Conditions re-evaluated | `ADMISSION_REVALIDATED` | Changed conditions, updated decision |
| Job issued | `JOB_QUEUED` | Job ID, authorizing identity, outbox/event ID |
| Worker starts step | `STEP_STARTED` | Step ID, worker identity, operation token |
| Provider confirms mutation | `RESOURCE_CREATED` or equivalent | Provider operation ID, resource ref, verification status |
| Job succeeded/failed/cancelled | `REQUEST_SUCCEEDED` / `REQUEST_FAILED` / `REQUEST_CANCELLED` | Postconditions, errors, cleanup |
| Operator intervenes | `MANUAL_REMEDIATION_PERFORMED` | New actor, permissions, reason, affected resources |

**Never equate logging a command call with confirming a side effect.** `STEP_STARTED` only indicates the worker began; `RESOURCE_CREATED` must rest on verified provider details. Timeouts can happen after resource creation: when uncertain, record `OUTCOME_UNKNOWN` or reconciliation status rather than falsely logging "not created."

## 5. Complete Example: An Approval-Gated Request

Suppose a developer requests a `medium` PostgreSQL database for `billing-api` in `staging`. The golden path requires a private DB, catalog owner, sufficient quota, and budget approval when crossing automatic thresholds.

### 5.1. Submitting the Request

~~~http
POST /v1/actions/database.postgresql.provision/requests
Authorization: Bearer <access-token>
Idempotency-Key: 8aef11f9-7005-44ef-a459-593043f764a0
Content-Type: application/json

{
  "serviceId": "billing-api",
  "environment": "staging",
  "resourceName": "billing-report-db",
  "plan": "medium",
  "networkMode": "private"
}
~~~

The server extracts the actor from the authenticated token; **it never trusts an arbitrary `requestedBy` field as identity proof**. If eligible for approval, the API responds:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_9101
Content-Type: application/json
Cache-Control: no-store

{
  "requestId": "req_9101",
  "status": "PENDING_APPROVAL",
  "jobId": null,
  "policy": {
    "decision": "REQUIRE_APPROVAL",
    "policyVersion": "policy-2026-12",
    "reasonCode": "STAGING_COST_THRESHOLD"
  },
  "approval": {
    "requiredRole": "service-budget-owner",
    "expiresAt": "2026-12-02T09:00:00Z"
  },
  "statusUrl": "/v1/requests/req_9101"
}
~~~

`202 Accepted` means the request record was saved with a tracking URL, **with no executable job yet**. Resending the same `Idempotency-Key` and payload must return **the same `requestId`**, never spawning two approval flows.

### 5.2. Authenticating the Approver

The approval service displays normalized inputs, estimated cost, service owner, justification, and deadline. The approver submits their decision over an authenticated channel:

~~~http
POST /v1/requests/req_9101/approvals
Authorization: Bearer <approver-access-token>
Content-Type: application/json

{
  "decision": "APPROVE",
  "reason": "Staging cost fits within agreed budget",
  "requestDigest": "sha256:illustrative-digest"
}
~~~

In a real system, the digest must be recomputed/verified by the server from canonical representation. **Never trust a client-supplied `requestDigest` without verifying it against the original request.** The approver must hold the right role for the risk type, valid service/budget scope, and adhere to separation-of-duties rules.

An audit record captures the approval; the IDP then **re-checks requester permissions, policy, quota, deadline, and approval evidence** before enqueueing the job. If the service changed owners and stripped the requester's rights, record `REVALIDATION_DENIED`—never provision solely because approval was granted earlier.

### 5.3. Worker Executes Using Machine Identity

After admission passes, the IDP saves the job and outbox event. The worker uses a cloud role scoped specifically to `database.postgresql.provision` in `staging`. Provider audit logs record **the worker's cloud role**, not the requester's identity.

The internal job record should carry a provenance reference such as:

~~~json
{
  "requestId": "req_9101",
  "jobId": "job_9101",
  "actionId": "database.postgresql.provision",
  "actionVersion": 1,
  "requestDigest": "sha256:illustrative-digest",
  "admission": {
    "decision": "ALLOW_AFTER_APPROVAL",
    "policyVersion": "policy-2026-12",
    "evaluatedAt": "2026-12-01T09:06:00Z",
    "approvalEvidenceIds": ["appr_9101"]
  },
  "execution": {
    "workerIdentityRef": "workload://platform/staging/db-provisioner",
    "targetEnvironment": "staging",
    "operationId": "req_9101.create-db.v1"
  }
}
~~~

`ALLOW_AFTER_APPROVAL` here is an **illustrative internal status label**, not necessarily a separate policy engine decision type. In simpler setups, the policy engine keeps returning `REQUIRE_APPROVAL` while the admission layer verifies valid approval evidence before running. What matters is that the job event explicitly records **why the workflow was cleared to run**.

### 5.4. Results and Resource Attribution

Once the provider creates PostgreSQL, the worker records the provider resource ref and operation ID. The final step verifies database readiness, networking/owner accuracy, secure secret handling, and catalog registration.

~~~json
{
  "requestId": "req_9101",
  "status": "SUCCEEDED",
  "jobId": "job_9101",
  "result": {
    "resourceId": "pg_billing_staging_01",
    "catalogUrl": "/catalog/resources/pg_billing_staging_01",
    "providerOperationId": "op_cloud_8101",
    "credentialRef": "secret://billing-api/staging/report-db"
  },
  "finishedAt": "2026-12-01T09:12:00Z"
}
~~~

Credentials return strictly as **authorized references**, never placing passwords in audits or API results. Users look up by `requestId`; authorized operators can trace backward from the catalog resource to job, approval, and origin request.

## 6. Audit Event Schema: Capturing Explainable Events

Every event can use a **shared envelope** so systems emit consistent events:

~~~json
{
  "eventId": "evt_9101_008",
  "eventType": "APPROVAL_GRANTED",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T09:05:30Z",
  "recordedAt": "2026-12-01T09:05:31Z",
  "requestId": "req_9101",
  "jobId": null,
  "serviceId": "billing-api",
  "tenantId": "team-staging",
  "actor": {
    "kind": "human",
    "principalId": "idp-user-204",
    "identityProvider": "corporate-idp",
    "authnMethodRef": "oidc-session"
  },
  "actingAs": {
    "role": "service-budget-owner",
    "scope": "service/billing-api"
  },
  "decision": {
    "value": "APPROVE",
    "reasonCode": "STAGING_COST_THRESHOLD",
    "policyVersion": "policy-2026-12",
    "requestDigest": "sha256:illustrative-digest"
  },
  "approvalId": "appr_9101",
  "correlationId": "corr_9101",
  "traceId": "a1e0f136da05446abb3816257d4425b9"
}
~~~

IDs are dummy data. In practice, not every event carries all fields; e.g., `JOB_STARTED` carries `executorPrincipal` and `stepId`, whereas `APPROVAL_GRANTED` carries `approvalId` and approver.

### 6.1. Minimum Field Groups

| Group | Illustrative Fields | Role |
|---|---|---|
| **Identity** | `actor.kind`, `actor.principalId`, trusted issuer/source | Who actually initiated the event |
| **Context** | `tenantId`, `serviceId`, `environment`, target ref | What the action targets |
| **Action** | `actionId`, version, request digest | Exact content processed |
| **Decision** | decision, reason code, policy version | Why permitted or blocked |
| **Approval** | approver, approvalId, deadline, scope, requestDigest | Who approved what content |
| **Execution** | executor workload identity, job/step/operation ID | Which identity actually mutated resources |
| **Outcome** | status, resource ref, verification/cleanup | Effects and result |
| **Lineage** | request ID, event ID, correlation/trace ID, parent event | Chains events together |
| **Time** | occurredAt, recordedAt, version/sequence | Orders transitions, spots lag |

**`occurredAt` and `recordedAt` can diverge** across queues, retries, or network drops. Arbitrate transitions using a monotonic `statusVersion`/sequence at the state owner rather than comparing timestamps across potentially skewed host clocks.

### 6.2. Immutable Events and State Snapshots

The audit trail should store events in an **append-only** model or access-controlled equivalent, while the request table holds the current snapshot for fast GETs. Never edit a recorded event into a different outcome; to correct something, append a new event referencing the original.

For example, if the first worker logs `PROVIDER_CALL_TIMED_OUT` and reconciliation discovers the DB was created, append `RESOURCE_FOUND_BY_RECONCILIATION`. Never delete the timeout log to pretend it didn't happen; the new event sequence faithfully reflects reality.

## 7. Illustrative Data Storage Model

A PostgreSQL design can cover requests, approvals, jobs, audit events, and resource attributions. Simplified schema:

~~~sql
CREATE TABLE self_service_requests (
    request_id         text PRIMARY KEY,
    tenant_id          text NOT NULL,
    requested_by       text NOT NULL,
    action_id          text NOT NULL,
    action_version     integer NOT NULL,
    service_id         text NOT NULL,
    request_digest     text NOT NULL,
    status             text NOT NULL,
    status_version     bigint NOT NULL DEFAULT 1,
    submitted_at       timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE request_approvals (
    approval_id        text PRIMARY KEY,
    request_id         text NOT NULL
                       REFERENCES self_service_requests(request_id),
    approver_id        text NOT NULL,
    approver_role      text NOT NULL,
    request_digest     text NOT NULL,
    policy_version     text NOT NULL,
    decision           text NOT NULL,
    reason_code        text,
    decided_at         timestamptz NOT NULL,
    valid_until        timestamptz
);

CREATE TABLE workflow_jobs (
    job_id             text PRIMARY KEY,
    request_id         text NOT NULL
                       REFERENCES self_service_requests(request_id),
    workflow_run_id    text,
    executor_identity  text,
    status             text NOT NULL,
    started_at         timestamptz,
    finished_at        timestamptz
);

CREATE TABLE resource_attributions (
    resource_ref       text PRIMARY KEY,
    request_id         text NOT NULL
                       REFERENCES self_service_requests(request_id),
    job_id             text REFERENCES workflow_jobs(job_id),
    provider_op_id     text,
    service_id         text NOT NULL,
    owner_ref          text NOT NULL,
    recorded_at        timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE audit_events (
    event_id           text PRIMARY KEY,
    request_id         text REFERENCES self_service_requests(request_id),
    job_id             text REFERENCES workflow_jobs(job_id),
    event_type         text NOT NULL,
    actor_principal    text NOT NULL,
    actor_kind         text NOT NULL,
    event_version      bigint,
    occurred_at        timestamptz NOT NULL,
    recorded_at        timestamptz NOT NULL DEFAULT now(),
    event_data         jsonb NOT NULL,
    UNIQUE (request_id, event_version)
);

CREATE INDEX idx_audit_request_time
  ON audit_events(request_id, recorded_at);
~~~

This is an **educational schema**, not production-ready. Clarify events unbound to requests (if any), ID types, sensitive-data handling, indexes, partitioning, retention, append-only enforcement, row-level security, and auditing of audit reads/modifications themselves.

If using a shared `event_version` across all events, the unique constraint must fit the versioning scope; concurrent technical events on one request may not share one sequential version. An alternative is unique `eventId` plus a dedicated `requestStatusVersion` for request transitions, avoiding forcing a global order across every span/log.

### 7.1. Persisting Decisions and Outbox Within One Consistency Boundary

Once admission passes, persist the request/job and **outbox event** inside one database transaction. A publisher emits the event after commit, and the worker verifies the authorized job record before running. Key audit events for decisions and state transitions should share the same consistency boundary whenever possible.

Transactional outbox prevents scenarios where "worker receives job before request exists" or "request shows QUEUED yet event never published." Brokers can redeliver events, so consumers must be idempotent. If external audit sinks sit outside that transaction, use durable forwarding, retries, reconciliation, and gap monitoring.

### 7.2. Preserving the Provenance Chain Across Worker Retries

A job can span multiple attempts or cloud operations. On worker restart, never create a new `requestId`; preserve stable `jobId`, `stepId`, and provider operation tokens per contract. New events carry a fresh `attemptId` yet still link back to **the same origin request**.

If the provider created the resource before the worker lost the response, reconcile by token/ID, verify owner, and emit `RESOURCE_RECONCILED`. Never treat a retry as a brand-new user request.

## 8. Trust Boundary: How Can We Trust Records of "Who Did What"?

Traceability holds value only when identity and decisions come from **trusted sources**, never client-asserted fields.

### 8.1. User Identity

- The API validates access tokens/sessions, verifying issuer, audience, expiry, and scopes.
- `actorId` comes from server-side authentication, never trusting `requestedBy` in a JSON body.
- Roles and owners come from managed IAM/service catalog records, never trusting client-sent `isAdmin` or `ownerTeam`.
- If an account is revoked while waiting, admission must re-check before emitting a job.
- If "acting on behalf of" is supported, record **the actual operator**, **the represented principal**, **delegation authority**, scope, and expiration; never spoof the original actor.

### 8.2. Approver Identity

- Approval endpoints mandate authentication and authority verification against risk type, target, and time.
- Confirm the approval matches the exact `requestId` and `requestDigest`; payload edits require re-evaluation.
- Anti-self-approval rules compare **real identities** and delegation links, not merely role labels.
- Save `approvalId` and validity evidence; never accept `approved=true` from a client or unverified message broker.
- Denials, expirations, and duplicate/late approvals should also be recorded for investigations.

### 8.3. Worker Identity and Cloud Principal

- Workers run with **least-privilege** workload identities/service accounts, never sharing one global root/admin token across actions.
- Queue events must be authenticated by origin or validated against trusted job records; never treat arbitrary messages as cloud provisioning commands.
- A job binds `actionId`, target, environment, template/version, and approval/admission.
- Cloud provider audits log the actual executing principal; the platform stores the mapping from principal/operation back to job and request.
- When short-lived credentials or assumed roles are issued, log metadata about **granted role** and expiration, never credential values.

This prevents **confused deputy** attacks: privileged infrastructure workers only execute requests authorized by the IDP, never provisioning resources simply because a caller reached a worker endpoint.

### 8.4. Traceability Does Not Automatically Guarantee "Non-Repudiation"

Good audits support accountability, yet logs alone cannot guarantee absolute *non-repudiation*. If an account is compromised, logs reflect the victim's account; if the log store is tampered with, evidence loses integrity. Assurance depends on the IdP, strong authentication, key protection, write controls, time sync, tamper resistance, monitoring, and investigative processes.

For highly sensitive actions, organizations may require step-up authentication, multi-party approval, appropriate cryptographic signatures, or tamper-evident audit storage; tie these controls to **threat models and governance mandates**.

## 9. Distributed Tracing: Connecting Portal, API, Queue, Worker, and Provider

A request can cross multiple services, with the job running hours later after approval. **Distributed tracing** links technical calls, yet must remain distinct from business audits.

### 9.1. Trace Context Across Asynchronous Workflows

Example:

~~~text
Portal / CLI
  |
  +-- HTTP POST /requests
       traceId = T1
       requestId = req_9101
       |
       +-- IAM + catalog + policy spans
       +-- request persisted
       +-- outbox event:
             requestId, jobId, causationEventId,
             sanitized trace context where appropriate
             |
             +-- Worker picks up event after wait
                   traceId = T2 (or linked trace)
                   jobId = job_9101
                   stepId = provision-db
                   |
                   +-- provider API / catalog update
                   +-- audit events and status update
~~~

Because a request may wait longer than trace retention, workers can start a **new linked trace** pointing to the prior event/request rather than keeping one span open for hours. In OpenTelemetry, use **span links** carrying valid producer context alongside minimal business attributes like `request.id`, `job.id`, and `action.id`. Propagating context across queues must follow system standards without mixing security labels into trace context.

### 9.2. Useful Traceability Attributes

| Logical Attribute | Where Attached? | Security Condition |
|---|---|---|
| `request.id`, `job.id`, `step.id` | Relevant spans/logs/events | No secrets/PII inside IDs |
| `action.id`, `action.version` | Admission and worker | Stable, governed naming |
| `service.id`, `environment` | Scoped spans/logs | Filter when viewed out of scope |
| `policy.version`, `decision.reason` | Audit and admission logs | Do not leak sensitive details |
| `provider.operation_id` | Worker/provider logs | Never confuse IDs with secret tokens |
| `resource.ref` | Catalog/worker/audit | May have restricted read scope |
| `trace.id`, `correlation.id` | Aids technical call lookup | Never use in place of authorization |

Avoid placing full request payloads, access tokens, or secret-bearing cloud responses in span attributes. Trace sampling can drop technical spans; **critical audits must never depend on trace sampling**.

### 9.3. External Headers and Context Are Untrusted Data

Clients can send arbitrary `traceparent` or `X-Correlation-ID` headers. Backends may accept them for tracing per configuration, but must:

- Validate format and length limits to prevent log injection or telemetry bloat.
- Never use trace/correlation headers as actor, owner, approval, or permission proof.
- Generate `requestId` server-side and bind it to the authenticated principal.
- Reset or govern sampling/baggage per policy at trust boundaries.
- Prevent sensitive data from tenant A leaking via context propagation into tenant B systems.

## 10. From Audit Events to User-Facing History

Traceability is not just for operators. The portal/CLI should expose an understandable request history within permission boundaries.

### 10.1. Request and History Lookup APIs

~~~http
GET /v1/requests/req_9101
Authorization: Bearer <access-token>
Accept: application/json
~~~

Response while running:

~~~json
{
  "requestId": "req_9101",
  "status": "RUNNING",
  "actionId": "database.postgresql.provision",
  "serviceId": "billing-api",
  "requestedByDisplay": "Authorized member of team billing-api",
  "approval": {
    "status": "APPROVED",
    "reasonCode": "STAGING_COST_THRESHOLD"
  },
  "job": {
    "jobId": "job_9101",
    "currentStep": "configure-access"
  },
  "links": {
    "history": "/v1/requests/req_9101/events",
    "self": "/v1/requests/req_9101"
  }
}
~~~

You can expose an endpoint:

~~~http
GET /v1/requests/req_9101/events?limit=20&cursor=opaque-cursor
Authorization: Bearer <access-token>
Accept: application/json
~~~

returning a concise timeline:

~~~json
{
  "requestId": "req_9101",
  "events": [
    {
      "eventId": "evt_001",
      "type": "REQUEST_ACCEPTED",
      "occurredAt": "2026-12-01T09:00:00Z",
      "message": "PostgreSQL provisioning request received."
    },
    {
      "eventId": "evt_002",
      "type": "APPROVAL_GRANTED",
      "occurredAt": "2026-12-01T09:05:30Z",
      "message": "Budget request approved."
    },
    {
      "eventId": "evt_003",
      "type": "JOB_STARTED",
      "occurredAt": "2026-12-01T09:06:10Z",
      "message": "Platform system started provisioning the resource."
    }
  ],
  "nextCursor": null
}
~~~

**The History API does not need to expose raw audit payloads.** Approver names, sensitive roles, cloud principals, provider resource IDs, or security metadata may require masking or restriction to operator views. Displayed events need consistent ordering, stable pagination, and clear behavior if audit write lag causes history to trail state snapshots.

### 10.2. Read Access Requires Object-Level Checks

Knowing `requestId` is never proof of access. The API must:

1. Authenticate the viewer.
2. Check tenant, service ownership, and active sharing/audit policies.
3. Filter events by privilege level: requester, service owner, approver, platform operator.
4. Hide unnecessary fields such as private approver identities if policy dictates.
5. Audit reads of sensitive records and apply rate limiting.

If a user had permission to submit a request and later lost rights to the service, **history viewing rights** are an explicit policy choice rather than universally kept or revoked. Define it in product policy.

## 11. Protecting and Retaining Traceability Evidence

Audit trails often outlive technical logs, imposing stricter protection needs.

### 11.1. Minimal Data, Zero Secrets

**Store:** authenticated actor IDs, action, target ref, policy version, reason codes, input digest, approval/job/resource refs, state, timestamps, and permitted metadata.

**Never store directly:** passwords, API tokens, private keys, secret values, credentials in connection strings, unrelated PII, full copies of sensitive payloads, or confidential ticket text. If detailed audit evidence is required, store it in an encrypted, access-controlled vault and reference it from the audit record.

### 11.2. Tamper Resistance and Access Controls

- Separate **append/read/export/admin** rights; regular workers cannot modify historical audit records.
- Write events append-only with policy-driven backups and retention.
- For high-assurance environments, use tamper-evident storage, hash chains, or external cryptographic anchors/signatures; verify key protection and gap detection.
- Audit every export or administrative operation against the audit store itself.
- Synchronize clocks and log both occurred time, recorded time, and sequence/version to tolerate skew.
- Partition data by tenant, restrict read roles, and encrypt at rest and in transit.

**A hash chain alone does not guarantee history cannot be rewritten or deleted** if an attacker controls both data and trust root. Meaningful tamper detection requires protecting external anchors, keys, and independent verification.

### 11.3. Retention Need Not Be Uniform

| Data Type | Retention Need | On Expiration |
|---|---|---|
| Request + approval decisions | Matches operations, accountability, and internal rules | Archive/delete per policy |
| Critical audit events | Sufficient for investigations and governance | Tamper-evident storage or controlled archive |
| Debug logs and distributed traces | Based on SLOs, cost, and sensitivity | Purge/aggregate per telemetry retention |
| Resource attribution in catalog | Throughout resource lifecycle | Retire via lifecycle flow; retain history links as needed |
| Idempotency key lookups | Long enough for retries and workflows | May expire separately from requests/audits |

Never delete an existing live resource simply because trace or request records expired. The catalog must maintain ownership and resource lifecycles independently.

## 12. Tracing Special Cases

### 12.1. Automation Without Human Approval

A `namespace.create` action in dev may get `ALLOW_AUTO` under a golden path. Audit must log:

- Authenticated requester, action, target, and digest.
- Policy version, `ALLOW_AUTO`, and checked conditions/quotas.
- Job ID, worker identity, provider operation, and resource ID.
- Postconditions and terminal status.

Never fabricate a "dummy approver" such as Platform Team or the server to fill a column. **No separate approval** is a valid state when policy authorizes automation.

### 12.2. Multiple Approvers

If an action requires both `budget-owner` and `data-owner`, store **two independent approval records** with role, timestamp, conditions, request digest, and authentication source. Admission issues a job only once all required evidence remains valid.

Never collapse them into `approved=true`, erasing who signed off on which aspect. If one approver loses authority or an approval expires, mark **missing evidence/re-approval**, never substituting the other approval.

### 12.3. Delegation and "Acting on Behalf Of"

When an authorized operator submits a request for another team, record:

| Field | Meaning |
|---|---|
| `initiatingActor` | Person who actually clicked submit |
| `representedPrincipal` | Principal on whose behalf the action runs |
| `delegationId` | Managed delegation authority record |
| `delegationScope` | Allowed actions/resources/environments |
| `delegationExpiresAt` | When delegation ceases to be valid |
| `authorizedBy` | Who or which policy granted delegation |

An honest audit record states **operator A acting on behalf of team B**, never pretending team B submitted it directly. Delegation must be verified at execution time.

### 12.4. Cancellation and Compensation

The user cancelling a request may differ from the operator performing compensation. Audit must capture **who requested cancellation**, state at receipt, **worker/operator executing compensation**, affected resources, reason, and cleanup result.

If the cloud created a database yet a later step failed, record remaining resources and reconciliation. Never rewrite history to "job created nothing" solely because the final status is `FAILED`.

### 12.5. Emergency Recovery (*Break-Glass*)

If the organization supports emergency workflows, audit requires justification, initiator, temporary privilege expiration, targets, notifications, and post-incident review. This is a **governed special process**, not a shortcut around daily approvals.

## 13. From Logs to Investigable Evidence

Example incident: operations discovers an unexpected PostgreSQL instance in `staging`. They trace backward:

1. **From provider:** grab resource ID, tags/labels, cloud principal that created it, timestamp, and provider operation ID.
2. **From IDP resource attribution:** find the `jobId` and `requestId` recorded during provisioning.
3. **From job/step ledger:** inspect workflow version, worker identity, attempt, and step that called the provider.
4. **From admission:** verify `policyVersion`, guardrail results, and requester permissions at acceptance and execution.
5. **From approval:** if approval was required, verify exact approver, role, deadline, and request digest.
6. **From request:** read original intent, service/tenant, timestamps, submitter, and state transitions.
7. **From live catalog and provider:** verify whether owner and config still match rather than trusting stale history alone.
8. **If anomalous:** record investigation event, impact, handler, and cleanup decision per policy.

If a provider resource **lacks tags/request references**, never guess from similar names. Correlate cloud and workflow audits by time window, principal, and operation ID, documenting confidence levels in findings.

### 13.1. Periodic Reconciliation Checks

A reconciliation job can detect:

- Resources in the provider missing catalog/attribution records.
- `SUCCEEDED` requests whose resources are unready or mis-owned.
- `EXPIRED` approvals whose jobs were still enqueued.
- Provider operations executed by cloud principals outside the allowed worker list.
- `FAILED`/`CANCELLED` jobs with lingering resources and unresolved cleanup.
- `JOB_STARTED` events missing required admission or approval evidence.
- Audit sequences with missing events or anomalous timestamps/versions.

Reconciliation must never blindly delete unknown resources: first classify, isolate where appropriate, and route to the right owner for review.

## 14. Operational and Developer Experience Metrics

Having voluminous audit logs does not guarantee good traceability. Measure **how reliably the journey connects from request to outcome**.

| Metric | What It Reveals |
|---|---|
| Share of jobs with valid `requestId` | Do workers always link back to authorized intents? |
| Share of resources with request/job provenance | Are "orphaned" resources hiding in cloud/catalog? |
| Share of approval-gated requests with full evidence | Are there policy-to-execution gaps? |
| Share of audit events carrying actor/target/policy version | Is evidence sufficient for investigations? |
| Jobs blocked due to invalid admission | How well do guardrails protect workers? |
| Lag from audit event creation → queryable | Is history fresh enough for support? |
| Duplicate/out-of-order events handled safely | Does the audit pipeline survive retries? |
| Time to trace resource → request → approver | How fast can operators investigate? |
| Completed requests with working catalog links | Can users actually use outcomes? |
| Incidents with complete evidence chains | Are investigation and accountability improving? |

For developer experience, ask: "When a request is slow or fails, can you locate the tracking ID, reason, who needs to approve, and next steps?" Combine this feedback with telemetry to improve portal, CLI, notifications, and golden path docs.

## 15. Common Design Mistakes

| Mistake | Risk | Fix |
|---|---|---|
| Storing only client-supplied `requestedBy` JSON | Identity spoofing | Derive actor from verified IdP/token |
| Logging "user created cloud resource" when worker used a role | Misattributed accountability | Record requester and executor separately |
| Using `jobId` instead of `requestId` while pending approval | Tracking lost before job exists | Lifecycle-wide durable `requestId` |
| Using `correlationId` as authority proof | Clients can forge headers | Base authz/approvals on trusted sources |
| Storing `approved=true` without approver or digest | Unknown who approved what content | Approval record bound to request/version/role |
| Emitting jobs before persisting decisions | Workers run without admission records | Persist request/decision/job/outbox atomically |
| Not linking cloud principal/provider operation | Cannot trace cloud back to IDP | Resource attribution and provider audits |
| Using debug logs as the sole audit | Logs drop, sample, or expire | Dedicated, durable, protected audit events |
| Ordering events globally across hosts by timestamp | Clock skew and late arrivals | Source version/sequence, occurred/recorded timestamps |
| Letting everyone read full audits | Leaks sensitive data and PII | Object/role authorization and field filtering |
| Logging raw tokens or credentials | Secret exposure | Store refs/digests/minimal metadata only |
| Deleting/editing error events after reconciliation | Erases true history | Append corrective events with causation links |
| Omitting actor when operators clean up | Unknown who altered resources post-request | Audit manual remediation separately |
| Assuming hash chains alone prevent tampering | False sense of security | Independent anchors/keys/verification |
| No cloud–catalog–request reconciliation | Orphaned resources go undetected | Periodic reconciliation and alerts |

## 16. Testing End-to-End Traceability

Key acceptance criterion: **every IDP-provisioned resource traces back to a valid request, permission/policy decision, required approval (if any), and actual executor identity**.

| Scenario | Expected Outcome | What to Verify |
|---|---|---|
| User submits request via portal | Audit actor comes from IdP | Client `requestedBy` ignored |
| CI submits via workload identity | Verified CI/repository identity recorded | Not misattributed to a human |
| Request needs approval | Request ID and approval record exist; no job prior | `jobId=null` while pending |
| Authorized approver approves | Saves approver, role, digest, policy version | Evidence matches reviewed content |
| Unauthorized user POSTs approval | Rejected and safely logged | No valid approval created |
| Requester self-approves when forbidden | Rejected | Separation of duties enforced |
| Requester permissions revoked while waiting | Revalidation blocks job | Old approval doesn't bypass authz |
| Retry with same idempotency key/payload | One request, one approval/job chain | No duplicate provenance |
| Queue redelivers event twice | Event/job deduplicated | Not two resources created |
| Worker crashes after cloud create | Resource reconciled to request | Provider operation and owner linked |
| Worker uses wrong-scoped cloud role | Blocked/alerted | Exact executor identity audited |
| Cloud times out yet creates resource | Event logs uncertain state then reconciles | No false negative recorded |
| User queries out-of-tenant request | Denied or concealed | No metadata leaked |
| Trace sampled out or expired | Audit retains critical evidence | Audit independent of trace sampling |
| Approval expires but late callback arrives | No job emitted | Audit records accurate state |
| Policy changes version | Evaluated version saved and re-decided | Never relies blindly on stale snapshot |
| Request cancelled mid-provisioning | Records canceller, cleanup executor, residuals | Not falsely marked "never created" |
| Operator performs break-glass | Captures actor, reason, scope, expiry | Dedicated post-review trail |
| Reconciliation finds unrequested resource | Flagged and investigated | Owner not guessed by name |
| Audit pipeline disconnects | Events buffered/outbox/retried with alerts | No silent provenance loss |
| Two status events arrive out of order | Snapshot does not regress terminal state | Versioning/state guards hold |

Integration tests must inspect the **request store, approval store, audit events, outbox, worker, provider audits, and service catalog**. An endpoint returning `200 OK` does not prove the entire evidence chain persisted.

## 17. Checklist Before Publishing a Self-Service Action

For a new action like **"Create service from template,"** **"Provision namespace,"** **"Create preview environment,"** or **"Deploy to staging,"** the platform team must answer:

1. From what source is the requester authenticated? Are tenant, action, and service ownership verified?
2. When is `requestId` created/saved, and does it stay intact across approval, retries, and cleanup?
3. Where are action/version, target, request digest, and policy decisions stored?
4. Is approval required? How are approver identity, role, deadline, and digest proven?
5. Is self-approval blocked or scope-restricted? How are permission changes handled while waiting?
6. When is the executable job created? Does it carry admission/approval evidence and an outbox event?
7. Which workload identity does the worker use, how is least privilege enforced, and does it map to the cloud principal?
8. Does every provider operation and resource link back to job/request?
9. Do audit events have explicit schemas, actors, timestamps, sequences, reason codes, and outcomes?
10. Do trace/correlation IDs aid debugging without being misused as permission proof?
11. Can portal/CLI users view history and outcomes within their permissions?
12. How are audit logs protected, sanitized of sensitive data, and retained under policy?
13. Do reconciliation and alerts detect resources, jobs, or approvals missing provenance?
14. Are duplicate events, disconnects, late callbacks, and manual interventions tested?

### Practical Exercise: Tracing Back a Preview Environment

A preview environment for a pull request is built with a standard template: the worker provisions a namespace, deploys workloads, creates a private endpoint, and registers in the catalog. The request is triggered by CI and may require budget owner approval if exceeding quota.

Design the **evidence chain** for these cases:

- **A.** Preview created automatically within quota. Capture CI/repository identity, `ALLOW_AUTO` policy, job/step, and provider resource ID; **do not invent an approver**.
- **B.** Preview exceeds standard quota and requires approval. Record two distinct records: CI requester identity and budget owner approver; bind approval to exact request digest.
- **C.** Worker creates namespace successfully but crashes before catalog registration. Use provider operation/trusted labels to reconcile, log recovery event, and update resource attribution.
- **D.** Operator uses emergency rights to revoke the broken preview's private endpoint. Record the operator as actor of the new action, emergency privilege, reason, target, original request, and result—never rewrite history to pretend CI deleted the endpoint itself.

Design at least the events `REQUEST_ACCEPTED`, `POLICY_EVALUATED`, `APPROVAL_GRANTED` (when needed), `JOB_STARTED`, `RESOURCE_CREATED`, `REQUEST_SUCCEEDED`, and `MANUAL_REMEDIATION_PERFORMED`. Choose common fields, correlation IDs, audit read rights, retention windows, and a query to "trace from resource ID back to who requested it, who approved it, and which worker executed it."

**Trustworthy traceability connects an authenticated intent to an authorized decision and actual infrastructure impact.** When an IDP separates requester, approver, and executor, keeps identifiers consistent, protects audits, and reconciles with providers/catalog, developers can track requests themselves while the platform team has the evidence needed for operations, auditing, and incident response.
