# Post-Request Tracking — Tracing Authorization Decisions and Outcomes

## Learning Objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an access request is evaluated across **principal, action, resource, and context**. However, protection does not end when the PDP returns **PERMIT** or **DENY**, or when the API sends an HTTP response. Afterward, the system still needs to know what actually executed, what data changed, how asynchronous tasks ran, and whether any signs of access-control flaws appeared.

The **Post-Request Tracking** lesson, part of the **Request lifecycle** chapter, helps learners:

1. Distinguish **authentication**, **authorization decision**, **decision enforcement**, and **business outcome**.
2. Correlate trails across API/PEP, PDP/PIP, databases, queues, and workers using correlation IDs.
3. Design security audit events capturing subject, action, resource, tenant, policy version, reason, outcome, and trusted data sources.
4. Apply logging, tracing, metrics, detection, durable auditing, and reconciliation to uncover BOLA/IDOR or cross-tenant leaks.
5. Track events after HTTP finishes, particularly for jobs, retries, permission revocations, caches, and authorization incidents.
6. Write tests verifying not just HTTP status codes, but actual side effects, audits, and effective access.

## 1. What Does Post-Request Tracking Mean?

**Post-request tracking** means recording, correlating, observing, and verifying events occurring during or after request processing to answer:

- Who requested it? Which principal was authenticated? Were there separate service actors and effective users?
- Which action was requested? Which real resource, belonging to which tenant, under which context?
- Which RBAC/ABAC rules, object ACLs, roles, or memberships produced the decision?
- Did the PEP block or allow in accordance with the PDP decision?
- Did the mutation, file download, export, or job actually occur?
- Were there unauthorized accesses, decisions misapplied to wrong requests, lost events, or lingering stale permissions?

**Audits do not replace authorization.** Systems must check permissions **before** returning data or executing actions. Post-request tracking helps detect discrepancies, investigate incidents, reconcile outcomes, and harden controls.

Example: an API receives an invoice export request, the PDP returns **PERMIT**, and the PEP creates a job and returns **202 Accepted**. The worker has not necessarily exported anything yet. If the user's permission is revoked before the worker runs, the job may become **DENY**. A dashboard marking **export completed** solely from HTTP 202 would be wrong.

Conversely, an API might return **403 Forbidden** after code already wrote to the database prior to running the authorization guard. That is a severe vulnerability because a 403 response does not prove no side effects occurred.

### 1.1. Four Distinct Outcome Layers

| Outcome | Question | Example |
| --- | --- | --- |
| **Authentication result** | Does the caller have a valid identity? | Token verified as usr-42 |
| **Authorization decision** | Is the principal permitted to perform action on resource? | PDP returns DENY due to wrong tenant |
| **Enforcement outcome** | Did the PEP enforce the decision accurately? | PEP blocked before touching DB |
| **Execution outcome** | What did business logic actually do? | Mutation committed, conflict, queued, failed |

For asynchronous jobs, add a **completion outcome** since the final result arrives only after HTTP closes.

**PERMIT does not mean the operation succeeded. DENY does not guarantee the action was blocked if the PEP has a bug. HTTP 202 means accepted for processing, not completed.**

## 2. Where Does Tracking Fit in the Request Lifecycle?

~~~mermaid
flowchart TD
    A["Client sends request"] --> B["Authenticate principal"]
    B -->|"Invalid"| U["401 / block"]
    B -->|"Valid"| C["Identify real action, resource, and tenant"]
    C --> D["PEP requests PDP decision"]
    D --> E{"Decision?"}
    E -->|"DENY / NOT_APPLICABLE / error"| X["PEP blocks"]
    E -->|"Valid PERMIT"| F["Enforce obligations and business logic"]
    F --> G{"Outcome"}
    G --> H["Synchronous: committed / conflict / failed"]
    G --> J["Asynchronous: enqueue, return 202"]
    J --> K["Worker executes per policy"]
    K --> L["completed / denied / failed"]
    U --> T["Audit + trace + metrics"]
    X --> T
    H --> T
    J --> T
    L --> T
~~~

Tracking events can be emitted **while the request executes** and **aggregated and reconciled afterward**. Never wait until the end to guess which actions occurred.

In an authorization architecture:

- **PEP (Policy Enforcement Point):** records whether the request was blocked/allowed, real action, status, execution outcome, and enforced obligations.
- **PDP (Policy Decision Point):** records the decision and policy version, denial reason, or evaluation error class as needed.
- **PIP (Policy Information Point):** supplies authoritative memberships, owners, ACLs, and resource states; may reference data versions rather than logging full sensitive contents.
- **PAP (Policy Administration Point):** records role, grant, policy, and approval changes; this explains why an earlier request received PERMIT while a later one received DENY.
- **Database/worker/event consumer:** records transaction commits, job lifecycles, and side-effect results.

Each component can store its own events, provided there are **correlation IDs and a consistent field contract**.

## 3. Minimum Data for an Audit Event

| Field | Example | Meaning |
| --- | --- | --- |
| eventId | evt-920 | Event ID, supports deduplication |
| timestamp | 2026-11-28T10:20:00Z | Server-side time, UTC format |
| requestId, traceId | req-281, trace-77 | Join API, PDP, and downstream events |
| actorPrincipalId, kind | usr-42, user | Verified actual caller |
| effectivePrincipalId | usr-42 or user represented by service | Avoid confusing service identity with user |
| action | invoice.export | Normalized business action |
| resourceType, resourceId | invoice, inv-811 | Exact requested resource |
| tenantId | north | Real tenant of resource or verified scope |
| policyVersion | policy-v18 | Policy version |
| authorizationDecision | PERMIT / DENY | Final PDP/policy decision |
| decisionReason | missing_scope / tenant_mismatch | Safe reason code |
| enforcementOutcome | blocked / allowed | Whether PEP blocked or let through |
| executionOutcome | committed / queued / conflict / failed | Separate business outcome |
| sourceService | invoice-api-prod | Authoritative event producer |
| jobId / attempt | job-91 / 2 | Link async tasks and retries |

Not every event has every field. When a request is blocked right at authentication, never fabricate a principal or real resource. Use **null/unknown** with explicit semantics.

JSON example:

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt-920",
  "occurredAt": "2026-11-28T10:20:00Z",
  "requestId": "req-281",
  "traceId": "trace-77",
  "sourceService": "invoice-api-prod",
  "actorPrincipal": {
    "kind": "user",
    "id": "usr-42"
  },
  "effectivePrincipalId": "usr-42",
  "action": "invoice.export",
  "resource": {
    "type": "invoice",
    "id": "inv-811",
    "tenantId": "north",
    "version": 8
  },
  "authorization": {
    "decision": "PERMIT",
    "reason": "matching_export_grant",
    "policyVersion": "policy-v18"
  },
  "enforcementOutcome": "allowed",
  "executionOutcome": "queued",
  "jobId": "job-91"
}
~~~

This is illustrative metadata. Never log **access tokens, session cookies, refresh tokens, private keys, passwords, full bodies, or invoice contents** in audits.

### 3.1. Do Not Trust Client-Asserted Values

Requests may contain **X-User-Id**, **X-Tenant-Id**, **role**, **isAdmin**, ownerId, and self-chosen requestIds. They are not proof of permissions:

- Principal must come from verified sessions/tokens or trusted workload identities.
- Action must be mapped on the server from endpoint and business semantics.
- Real tenant/resource must be loaded from trusted datastores or PIPs.
- Policy version and decision are supplied by the authorization system, not taken from the body.
- Client-sent Request IDs must be validated and length-bounded; maintain a separate serverRequestId to prevent spoofing/collisions/log injection.
- Reason and outcome must reflect what the system did, not what the caller claimed.

Audits written from untrusted sources can mislead investigations even when enforcement itself protected the data properly.

## 4. Correlation After the HTTP Request

In multi-service systems, one request can spawn spans/events across: gateway → PEP → PDP/PIP → database → queue → worker → storage. Distinguish:

- **requestId/traceId:** bound to the HTTP request and synchronous call path.
- **operationId/jobId:** bound to business work continuing beyond HTTP.
- **eventId:** bound to each event for deduplication.
- **aggregateVersion/resourceVersion:** helps reconstruct data-mutation order.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as PEP / API
    participant D as PDP
    participant Q as Queue
    participant W as Worker
    participant L as Audit

    C->>E: POST export (req-281)
    E->>D: authorize usr-42, invoice.export, inv-811
    D-->>E: PERMIT, policy-v18
    E->>Q: enqueue job-91
    E-->>C: 202 Accepted, job-91
    E->>L: req-281: allowed / queued
    Q->>W: execute job-91
    W->>D: authorize per job policy
    D-->>W: DENY if grant was revoked
    W->>L: job-91: denied, no data exported
~~~

**Each step is recorded by its actual state.** An HTTP 202 must never automatically count as a completed export.

Logs from multiple machines can arrive **out of order** due to retries, queue lag, and clock skew. Use occurredAt and ingestedAt where needed, object sequence/version, job ID, and attempt numbers; never assume a transaction committed just because a processing-started event was emitted.

### 4.1. Decision, Enforcement, and Consequence

| Authorization | Enforcement | Execution | Interpretation |
| --- | --- | --- | --- |
| DENY | blocked | not_started | Correct: action blocked |
| PERMIT | allowed | committed | Permitted and executed successfully |
| PERMIT | allowed | conflict | Authorized, yet data/version conflicted |
| PERMIT | allowed | queued | Job accepted; not yet completed |
| PERMIT | blocked | not_started | Possibly due to unfulfillable obligation or extra policy |
| DENY | allowed | committed | **Severe anomaly:** suspected PEP bypass |
| INDETERMINATE | blocked | not_started | Fail closed when unable to evaluate |
| unknown | allowed | committed | Needs investigation: missing audit or missing control |

A PERMIT for **one** resource does not allow processing other resources in a batch. Audits must accurately reflect the exact set of objects the code touched.

### 4.2. HTTP Status Does Not Tell the Whole Truth

- **401:** lacking valid authentication proof; not a decision on all permissions.
- **403:** blocked by policy, yet verify no side effects happened before blocking.
- **404:** may conceal an unauthorized resource; do not infer the resource definitely does not exist.
- **200/204:** API outcome per contract; does not itself prove the PDP was invoked properly.
- **202:** request/job accepted, not completed.
- **409/412:** state or version conflict, which can occur after PERMIT.
- **5xx:** system error; verify whether a mutation partially committed.

## 5. Tracking BOLA/IDOR and Tenant Boundaries

Suppose user usr-42 is a viewer in tenant **north**, while document **doc-99** belongs to **south**. The client calls:

~~~http
GET /api/tenants/north/documents/doc-99 HTTP/1.1
Authorization: Bearer <access-token>
~~~

The PEP must load the real document, verify tenant south, evaluate permissions on doc-99, and **DENY** if no valid grant exists.

Audits should distinguish:

- **requestedTenantId** (if needed for forensics): north from URL, client input.
- **resourceTenantId**: south from datastore, authoritative fact.
- Verified principal, action document.read, resource doc-99.
- Decision DENY, reason tenant_mismatch, and enforcement blocked.
- Request ID, PEP service, and policy version.

Never record a self-asserted tenant as the real tenant in security audit records. When a user repeatedly probes many IDs and tenants, the system may raise a detection finding, yet **many DENYs do not automatically prove an attack**: the client could be misconfigured.

For list, search, and export APIs, also verify **whether returned results were filtered per object**. Never check only the list endpoint permission and return all records. Track counts, scope filters, and server-side scope_violation signals without logging full sensitive contents.

## 6. Distinguishing Audit, Access Log, Trace, Metric, and Business Event

| Signal type | Purpose | Limitations |
| --- | --- | --- |
| **Security audit** | Proof of who was allowed/denied, by which policy, and what changed | Needs trusted sources, read/write access controls, and retention |
| **HTTP access log** | Traffic, routes, statuses, latency | Does not show async outcomes or policy details |
| **Distributed trace** | Follow call paths across PEP/PDP/DB/worker | May be sampled; must not carry secrets/PII |
| **Metric** | Aggregates and alerts by action, decision, service | Unsuitable as per-resource forensic evidence |
| **Business event** | Expresses business changes like export queued/completed | Must correlate with authorization and commit |
| **Detection finding** | Output of anomaly detection | Investigative signal, not final proof of violation |

These signals **complement** each other. Sampling traces to save costs never justifies dropping mandatory audit events for sensitive actions.

## 7. Post-Request Auditing for Asynchronous Tasks

For jobs spawned by HTTP 202, track the subsequent lifecycle separately:

~~~mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Running
    Queued --> Cancelled
    Running --> Completed
    Running --> Denied
    Running --> Failed
    Failed --> Queued: Controlled retry
    Completed --> [*]
    Denied --> [*]
    Cancelled --> [*]
~~~

Each job should carry: **jobId**, parentRequestId, actorServiceId, effectivePrincipalId if any, action, tenant, resource scope, delegation reference, state, attemptNumber, timestamp, and final outcome.

**Authorize at enqueue or at execution?** Choose an explicit policy:

1. Worker **re-checks permissions** at runtime; if the grant was revoked, the job DENYs.
2. Or use a **locked-in delegation** with trusted origin, explicit scope, expiry, revocation, and resource bounds.

Never assume PERMIT at enqueue authorizes every later step. A worker's service principal may have broad technical privileges, yet must never use them to exceed the represented user's scope (**confused deputy**).

Retries can produce duplicate side effects. Use jobId/idempotency keys, unique constraints/transactions, and attemptNumber to distinguish **multiple attempts of one job** from multiple distinct valid requests.

## 8. From Audits to Anomaly Detection

| Signal | Likely investigation trigger | Handling approach |
| --- | --- | --- |
| One principal probes many IDs and gets DENY | ID enumeration/BOLA or buggy client | Analyze user, IP, tenant, route; rate-limit where appropriate |
| Spike in tenant_mismatch requests | Cross-tenant probing or tenant-mapping bug | Inspect PEP and object-level permissions |
| DENY decision yet transaction committed | PEP bypass, wrong middleware order, or broken audit | High priority; preserve evidence |
| Sudden spike in sensitive data exports | Export privilege abuse or unusual valid business activity | Check grant, approval, scope, and owner |
| Role/grant changed right before sensitive action | Legitimate admin work or suspicious escalation | Correlate PAP audits with action/PEP |
| Spike in INDETERMINATE/PDP timeouts | PDP/PIP outage or overload attack | Verify fail-closed behavior and trace error root |
| Worker completes job after user revocation | Possible broken delegation/revocation model | Check execution-time policy |
| Delayed or missing audit pipeline events | Loss of visibility, missing trail | Alert, retry, reconcile events with DB |

An alert is a **signal**, not automatic proof of malicious intent. Establish baselines by service/action/tenant and sensitivity to reduce false positives.

### 8.1. Process for Handling a Finding

1. Gather eventId, requestId, traceId, principal, and timeframe.
2. Cross-check PDP decision against PEP enforcement and actual transaction/job state.
3. Verify event trustworthiness, potential log loss, or broken correlation.
4. Bound the scope of resources/tenants potentially exposed or modified.
5. Apply authorized containment measures, such as revoking grants or disabling credentials.
6. Preserve evidence, document timeline, remediate, and re-test.
7. Reconcile late-arriving events before finalizing conclusions.

## 9. TypeScript Example: Recording Decision, Enforcement, and Execution Separately

Code illustrating the PEP layer of a document-update API. **Principal, resource, and tenant must be resolved/loaded on the server**, never taken wholesale from client bodies or headers. The goal is distinguishing outcomes inside the audit record.

~~~typescript
type Action = "document.update";

type Principal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type DocumentMeta = {
  id: string;
  tenantId: string;
  version: number;
};

type PolicyDecision = {
  result: "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
  reason: string;
  policyVersion: string;
};

type AuditEvent = {
  requestId: string;
  principalId: string;
  action: Action;
  tenantId: string;
  resourceId: string;
  policyVersion: string;
  authorizationDecision: PolicyDecision["result"];
  enforcementOutcome: "blocked" | "allowed";
  executionOutcome: "not_started" | "committed" | "conflict";
  reason: string;
};

interface TrustedServices {
  loadDocument(documentId: string): Promise<DocumentMeta | null>;
  authorize(
    principal: Principal,
    action: Action,
    document: DocumentMeta
  ): Promise<PolicyDecision>;
  updateDocumentAtVersion(
    id: string,
    expectedVersion: number,
    title: string
  ): Promise<"committed" | "conflict">;
  writeAudit(event: AuditEvent): Promise<void>;
}

async function updateDocument(
  principal: Principal,
  requestId: string,
  documentId: string,
  validatedTitle: string,
  services: TrustedServices
): Promise<{ status: 204 | 403 | 404 | 409 | 503 }> {
  if (!principal.active) return { status: 403 };

  const document = await services.loadDocument(documentId);
  if (!document || document.tenantId !== principal.activeTenantId) {
    return { status: 404 };
  }

  let decision: PolicyDecision;
  try {
    decision = await services.authorize(
      principal, "document.update", document
    );
  } catch {
    decision = {
      result: "INDETERMINATE",
      reason: "pdp_unavailable",
      policyVersion: "unknown"
    };
  }

  if (decision.result !== "PERMIT") {
    await services.writeAudit({
      requestId,
      principalId: principal.id,
      action: "document.update",
      tenantId: document.tenantId,
      resourceId: document.id,
      policyVersion: decision.policyVersion,
      authorizationDecision: decision.result,
      enforcementOutcome: "blocked",
      executionOutcome: "not_started",
      reason: decision.reason
    });
    return { status: decision.result === "INDETERMINATE" ? 503 : 403 };
  }

  const outcome = await services.updateDocumentAtVersion(
    document.id, document.version, validatedTitle
  );

  await services.writeAudit({
    requestId,
    principalId: principal.id,
    action: "document.update",
    tenantId: document.tenantId,
    resourceId: document.id,
    policyVersion: decision.policyVersion,
    authorizationDecision: "PERMIT",
    enforcementOutcome: "allowed",
    executionOutcome: outcome,
    reason: outcome
  });

  return { status: outcome === "committed" ? 204 : 409 };
}
~~~

**Limitations of the example:**

- Code shows the audit shape and processing flow, **not a complete production endpoint**. When principal is inactive or resource is not found, real systems need appropriate PEP/gateway events without leaking information.
- **writeAudit** after mutation commit can fail, losing the audit even though data changed. That is why sensitive actions need durable strategies like the **transactional outbox** in Section 10.
- Policy may change between check and write (**TOCTOU**). Resource versioning solves only part of it: transactions, mutation guards, or permission synchronization aligned with revocation guarantees are required.
- **validatedTitle** is only a placeholder for validated data. TypeScript types do not verify runtime JSON.
- PDP responses must match request/principal/action/resource/tenant with verified policyVersion and obligations; the example assumes **TrustedServices.authorize** handles those checks.
- For dangerous actions where mandatory auditing cannot be guaranteed, enforce **fail closed** or transaction/outbox before execution so log failures never create untraceable actions.

### 9.1. A Single Request May Need Multiple Audit Events

For example, deleting a document may emit:

1. **authorization_evaluated**: whether principal was permitted or denied, policy version.
2. **document_delete_started**: PEP begins the authorized action, with requestId.
3. **document_delete_committed**: mutation committed with new resourceVersion.
4. **storage_cleanup_queued**: attachment deletion queued.
5. **storage_cleanup_completed/failed**: outcome after worker execution.

Do not pretend a single **request_finished** event captures all of these steps. Conversely, avoid flooding redundant events without purpose: define an **event contract** and key verification checkpoints.

## 10. Ensuring Audits Are Not Lost Once the Database Commits

A classic bug:

1. API updates the document successfully.
2. Process crashes before sending the audit event to the central system.
3. Resource changed, yet logs hold no proof of completion.

One solution is a **transactional outbox**: business mutation and outgoing event are written **in the same transaction** in the database owning the resource.

PostgreSQL example:

~~~sql
BEGIN;

-- $1: document_id, $2: verified real tenant_id
-- $3: expected_resource_version, $4: actor_id from server authn
-- $5: validated title, $6: server-side request_id

UPDATE documents AS d
SET
    title = $5,
    version = d.version + 1
WHERE d.id = $1
  AND d.tenant_id = $2
  AND d.version = $3
RETURNING d.id, d.tenant_id, d.version;

-- Application MUST verify UPDATE returned exactly one row.
-- If zero rows: ROLLBACK, do not emit committed event.

INSERT INTO audit_outbox (
    event_id,
    event_type,
    request_id,
    resource_id,
    tenant_id,
    actor_id,
    created_at
)
VALUES (
    gen_random_uuid(),
    'document_update_committed',
    $6, $1, $2, $4, CURRENT_TIMESTAMP
);

COMMIT;
~~~

**Conditions for use:**

- This statement illustrates **consistent mutation and outbox writes**, not full RBAC/ABAC enforcement. Check authorization and business preconditions within a consistency scope sufficient to prevent TOCTOU between PERMIT and mutation.
- If UPDATE does not affect one row or outbox INSERT fails, roll back; never emit a **committed** event before the transaction commits cleanly.
- Consumers delivering audit events can receive duplicate messages on retries. Require **stable eventId, idempotent ingestion**, retries, and dead-letter handling.
- If delivery fails, the outbox retains the row for retry. Still, **an outbox row does not mean the destination audit store has ingested it**. Monitor pending, delivered, and reconcile.
- The outbox row here is minimal. Production may need event schemaVersion, action, resourceVersion, policyVersion, enforcementOutcome, and controlled payload.
- Never issue an out-of-transaction INSERT event and assume it will always match the mutation outcome.

### 10.1. What About DENY Requests?

DENY requests do not necessarily write business mutations. Audits can be emitted from the PEP/PDP using an appropriate durable queue.

If the audit pipeline fails:

- **Never turn DENY into ALLOW.** Keep blocking the request and alert on the audit write failure.
- For actions where the organization requires audit proof prior to execution, you may need to **fail closed** if mandatory event recording cannot be guaranteed.
- Less sensitive actions may carry different audit guarantees under approved policy; document the trade-off and never silently drop trails.

Avoid unbounded synchronous logging that exhausts application resources; apply timeouts, backpressure, and monitoring while ensuring technical safeguards never break security commitments.

## 11. Metrics and Dashboards for Investigation

| Metric | Tracks | Notes |
| --- | --- | --- |
| **authz_requests_total** | Volume of permission evaluations | Break down by action, decision, service where useful |
| **authz_denied_total** | Denial rate | Spikes may indicate probing or bugs |
| **authz_indeterminate_total** | PDP/PIP unable to evaluate | Track fail-closed events and infra errors |
| **pdp_latency_ms** | Mean/p95/p99 latency | Spot timeouts and overload |
| **enforcement_mismatch_total** | Decision vs. side-effect inconsistency | High severity |
| **sensitive_action_commits_total** | High-risk actions actually committed | Separate from PERMIT counts |
| **async_jobs_denied_total** | Jobs blocked at run time | May stem from revocation, wrong tenant, or bad scope |
| **audit_delivery_failures_total** | Events failing ingestion | Needs retries and alerts |
| **audit_outbox_lag_seconds** | Time outbox waits for delivery | Detects tracking pipeline stalls |
| **policy_change_to_action_seconds** | Time from policy/grant change to sensitive action | Helps spot suspicious event sequences |

**Avoid high cardinality:** never put individual resourceId, principalId, or requestId into standard metric labels. Per-object details belong in audits/logs/traces with proper read controls.

Multi-tenant dashboards must enforce server-side viewing permissions. An admin of tenant A must never see user/resource details of tenant B merely because they share the monitoring platform.

### 11.1. Sampling and Security Data

Traces may be sampled to control volume. However, if policy mandates complete auditing for **document.delete**, **invoice.export**, or **policy.update**, never let trace sampling drop mandatory audit events.

Use aggregated metrics for routine monitoring and inspect detailed events during investigations, designing separate **durability, retention, and protection** per signal type.

## 12. Protecting the Audit System Itself

Security audits are sensitive resources: they can reveal user IDs, tenant structure, action names, and access patterns. Design for:

1. **Integrity:** only authorized services may write; restrict log edits/deletions; consider append-only, tamper-evident storage, or integrity proofs where appropriate.
2. **Confidentiality:** only authorized auditors/investigators may read; the audit-query API itself must check principal, action, tenant, and resource.
3. **Availability:** outboxes, queues, retries, dead-letter queues, alerts, and reconciliation when pipelines fail.
4. **Data minimization:** omit tokens, secrets, passwords, private keys, full HTTP bodies/headers, document contents, or unnecessary PII.
5. **Retention:** define retention periods by risk, need, and obligations; never keep forever out of convenience.
6. **Schema version:** explicit format and version so parsers do not silently drop new security fields.
7. **Source authentication:** know which service emitted each event; never let clients forge PDP/PEP decision events.

**Hash chains or signatures do not alone prove the whole log is truthful.** If the emitter is compromised before writing an event, forged facts can still be signed. Combine source protection, system privileges, separation of duties, and consistency checks.

### 12.1. Log Injection

Client-supplied user-agents, URLs, document titles, and headers can contain newlines, control characters, or forged JSON.

Use **structured logging**, escape/validate inputs, bound lengths, and never concatenate raw client strings into line-oriented logs. Reason fields should use server-side enums/codes rather than raw error messages that may leak internal paths, policies, or sensitive data.

For unauthorized requests, the API may return **404** to conceal resources while internal audits still record reasons like **tenant_mismatch** with restricted read access.

## 13. Testing Post-Request Tracking

Do not assert only HTTP status; verify **enforcement points, mutations, audits, correlation, retries, and log access controls**.

| Scenario | Expectation |
| --- | --- |
| User reads in-scope document | Event has real principal, action, resource, tenant, PERMIT, and valid outcome |
| User swaps ID to read another tenant's resource | DENY, no data returned, audit captures tenant_mismatch |
| API returns 403 yet handler wrote DB before blocking | Test catches unauthorized side effect |
| PDP timeout | PEP fails closed, audit captures indeterminate/error, no permit logged |
| PDP PERMIT yet update hits version conflict | Decision PERMIT, execution conflict, no committed event |
| Mutation commits then service crashes before publish | Outbox preserves event, retries/reconciles cleanly |
| Queue delivers event twice | Idempotent consumer creates no duplicate business effects |
| HTTP 202 yet worker DENYs later | Job denied, dashboard does not report completed |
| Grant revoked after enqueue | Worker obeys execution-time revocation/delegation policy |
| Permit cached by resourceId alone | Test detects wrong principal or tenant authorization |
| Admin edits role right before large export | Policy change can be correlated with action |
| Audit pipeline failure | Alert fires; follows specified durability behavior without silent loss |
| Tenant A user queries tenant B audit | Server DENYs, not just hidden in UI |
| User-agent header has newlines or forged JSON | Cannot inject fake log lines or break structure |
| Worker acts on behalf of user | Audit distinguishes actorService from effectivePrincipal |
| Traces are sampled | Mandatory audits are never lost to sampling |
| Events arrive out of order | Reconciliation uses eventId, version, and trusted timestamps |
| List API returns another tenant's object | Test detects scope_violation and zero data leakage |
| Storage download URL stays valid past revocation | Evaluated against URL/TTL policy, flagged if outside SLA |

Extend tests to uploads/downloads, GraphQL, bulk ops, webhooks, schedulers, object storage, signed URLs, internal services, and policy-administration actions.

## 14. Scenario Exercise: HTTP Succeeded, Outcome Unknown

**Context:** A SaaS platform has two tenants **alpha** and **beta**. User **usr-50** is an editor in alpha, viewer in beta. `POST /exports` accepts an invoice list, queries the PDP, and enqueues **job-501** on PERMIT. The API returns **202**. The worker runs minutes later.

During an incident:

- The user submits a list containing one invoice from beta, while the API records tenant from header **X-Tenant-Id: alpha**.
- The PDP returns PERMIT for export permission in alpha.
- The job is enqueued; before it runs, the user's export role is revoked.
- The worker holds a broad service principal without recording the effective user.
- A retry produces a duplicate export file.
- The audit recorded only **HTTP 202**, with no policyVersion, jobId, or correlation.

**Questions:**

1. Where is the dashboard wrong if it treats 202 as export completed?
2. Which audit and correlation fields are missing?
3. Why did the tenant header corrupt both authorization and forensics?
4. What must the worker re-verify if policy requires execution-time permission?
5. Can the service use broad technical privileges to bypass user permissions?
6. How do you prevent retries from creating two export files?
7. How do you detect when the PDP PERMITted one scope yet execution touched an out-of-scope object?
8. If the DB commits while the audit event remains stuck in the outbox, what is its state?

**Suggested solutions:**

1. **Accepted/queued** differs from **completed**. Dashboards must separate PERMIT, queued, running, denied, failed, completed, and partial.
2. Need requestId/traceId, jobId, actorService, effectivePrincipal, action, real resource/tenant, policyVersion, decision, enforcementOutcome, executionOutcome, attempt, and timestamp.
3. Client headers can be spoofed; real tenant comes from resource data. Missing cross-checks cause BOLA/IDOR and misattributed audits.
4. Verify membership, grant/role, tenant, scope of every invoice, delegation, state, and current policy conditions.
5. No. Account for actor service, effective user, and delegated scope to avoid confused deputy bugs.
6. Use idempotency key/jobId, unique constraints or transactions, and distinct attemptNumber.
7. Compare authorized resource scope against actually executed resources via trusted evidence; alert on enforcement mismatch.
8. Event is in **pending delivery** state; worker retries and reconciles. Never claim the destination audit system recorded it without ingestion proof.

## 15. Implementation Checklist

- [ ] Principal, action, resource, and tenant are established from trusted server-side sources.
- [ ] Authentication, authorization, enforcement, execution, and job completion are logged separately as needed.
- [ ] RequestId/traceId are linked across PDP, storage, queues, and workers.
- [ ] Audits capture decision, reason, policyVersion, and actual outcome—not just HTTP status.
- [ ] Never treat 202 as completed or 403 as proof of zero side effects.
- [ ] Sensitive mutations persist audits/outboxes at approved durability levels.
- [ ] Retries and duplicate events are handled idempotently; late events are reconciled.
- [ ] Track stale tokens/grants/caches and job delegations beyond the HTTP request.
- [ ] Alerts exist for cross-tenant attempts, unusual DENYs, large exports, PDP errors, and enforcement mismatches.
- [ ] Audits/logs are protected by least privilege, tenant isolation, integrity, and retention.
- [ ] Never log credentials, sensitive full payloads, or let clients spoof audit entries.
- [ ] Tests cover primary APIs, secondary APIs, batches, lists, service-to-service calls, and background tasks.
- [ ] Incident procedures exist to investigate, verify real impact, and remediate when anomalies appear.

## Key Takeaway

**Post-request tracking is part of the request lifecycle, not just writing HTTP access logs.** A **PERMIT** or **DENY** decision reflects only the policy result; you must also know **whether the PEP enforced it properly, which resources were actually affected, and how asynchronous work ended**. Trustworthy trails link **principal, action, resource, tenant, context**, requestId, policyVersion, decision, execution outcome, and jobs. Integrity-protected audits, tracing, metrics, alerts, and reconciliation uncover bypasses, BOLA/IDOR, and lingering post-request permissions—yet **never replace server-side authorization before every protected action**.
