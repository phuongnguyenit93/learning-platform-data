# Cloud Audit Authorization: Auditing Authorization Decisions and Access in Cloud Infrastructure

In a cloud-hosted application, a successful API call depends on more than whether a user logged in. A request can traverse an identity provider, API gateway, application, service account, cloud provider IAM, storage policies, and per-tenant authorization mechanisms. After a data leak or permission change, security teams must answer **who requested which action, on which resource, under which identity/permissions, why it was permitted or denied, and whether the action actually took place**.

**Cloud audit authorization** is the process of designing, collecting, protecting, and utilizing audit evidence related to **authorization decisions and the exercise of permissions** in the cloud. It comprises two inseparable dimensions:

1. **Auditing the granting and use of permissions:** logging IAM operations, policy/role changes, resource accesses, PDP/PEP decisions, machine identity usage, and cross-tenant/cross-account behavior.
2. **Authorization over the audit system itself:** determining who may read logs, ingest logs, configure collection sources, change retention periods, disable logging, or delete evidence.

This lesson belongs to the **Cloud and Infrastructure** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It connects authorization by **subject – action – resource – context**, differences between **authentication** and **authorization**, RBAC, ABAC, object/tenant-level ACLs, server-side enforcement, policy management, auditing, and access vulnerability testing.

> **Principle:** A `login_success` event only proves authentication at one point in time; **it does not prove the user was authorized to read/edit a specific resource**. Similarly, a `decision=Permit` log does not prove the operation executed; decisions must be linked to execution events and final state.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **authentication audits**, **authorization decision audits**, **control-plane audits**, **data-plane audits**, and **log-management audits**.
2. Identify the real identity, delegated identity, tenant/account, service role, action, resource, context, and policy revision across a cloud call chain.
3. Design log schemas supporting investigations into BOLA/IDOR, cross-tenant breaches, IAM abuse, privilege escalation, and service-account/worker operations.
4. Restrict read/write/edit/delete permissions on audit logs using **least privilege**, protecting evidence via partitioning, integrity, retention, and independent controls.
5. Understand coverage limits of cloud-native logs; supplement with PEP/PDP and application events where cloud providers cannot record business authorization decisions.
6. Write test scenarios, monitoring rules, and investigation procedures grounded in logs with well-defined trustworthiness.

## 1. What Is Audit Authorization, and How Does It Differ from Login Auditing?

A request should be evaluated as:

```text
Authorization request:
  subject  = user / workload / service principal
  action   = document:read, storage:object_get, iam:role_grant...
  resource = document, bucket/object, VM, role, secret...
  context  = tenant, account, project, region, MFA, source, time...

Decision = Permit | Deny | NotApplicable | Indeterminate
Enforcement = Blocked | Executed | Failed | PartiallyExecuted
```

| Event Class | Question Answered | Example |
| --- | --- | --- |
| **Authentication** | Who proved their identity? | User logged in and passed MFA |
| **Authorization decision** | Which rule allowed/denied the action on the resource? | `document:delete` denied because role has read-only permission |
| **Authorization administration** | Who changed permissions and policies? | Admin granted role, edited resource policy, changed ABAC condition |
| **Cloud control plane** | Who performed cloud resource management operations? | Created service account, changed IAM binding, configured logging |
| **Cloud data plane** | Who accessed live data/resources? | Read object, fetched secret, called workload API |
| **Enforcement outcome** | Did a real side effect occur? | File exported, role assignment committed, record deleted |
| **Audit infrastructure** | Who controls evidence and pipelines? | Altered retention, disabled log collector, queried audit store |

Suppose a SaaS app serves `GET /tenants/t_red/reports/r_7`: the cloud gateway may log HTTP `200`, yet only the service knows whether user `u_17` holds `report:read` on `r_7`. Conversely, the service may log `Permit`, yet object storage denies the download because the IAM role lacks permission. Full investigations require **correlating multiple signal layers**, never inferring from a single event.

### 1.1. Auditing Does Not Replace Enforcement

Logging "user lacks permission" while still returning document contents is an authorization vulnerability. Logs serve **detection and accountability**; they do not create permissions or eliminate the obligation to protect data. The server-side PEP must block requests **before** unauthorized actions execute. Where pre-commit auditing is mandatory, it is an **obligation** the system must enforce under an explicit contract.

### 1.2. Not Every Deny Appears Automatically in Cloud Audits

Depending on provider, service, and configuration, native audits may record only certain management APIs, certain data events, or only requests reaching specific layers. Requests blocked at a CDN/gateway, auth errors before identity resolution, internal bypass paths, or in-app business decisions may **not appear in the collected log stream**.

Hence, "seeing no Deny log" **does not** mean the request never occurred. Build a **coverage matrix** per source and verify via real testing rather than assuming every cloud service logs every operation.

## 2. Architecture Map and Trust Boundaries

A cloud SaaS flow can traverse multiple layers:

```mermaid
flowchart TD
    U[User / API client] --> IDP[Identity Provider]
    U --> GW[Ingress / API Gateway]
    GW --> APP[Application PEP]
    APP --> PDP[PDP: RBAC / ABAC / tenant policy]
    PDP --> PIP[(Role, ACL, resource attributes)]
    APP --> WORK[Workload identity / service account]
    WORK --> IAM[Cloud IAM / resource policy]
    IAM --> DATA[(Object store / DB / Secrets)]
    IDP --> LOG[(Audit collection)]
    GW --> LOG
    APP --> LOG
    PDP --> LOG
    IAM --> LOG
    DATA --> LOG
    LOG --> SINK[(Protected audit storage / SIEM)]
```

**Points to control and instrument with logs:**

1. **Client → gateway:** client ID, trace ID, route, authentication result; never trust self-asserted `tenantId` or `isAdmin` in request bodies.
2. **Gateway → application:** verified identity forwarded over a trusted channel; gateway `200` does not replace resource checks inside the app.
3. **Application → PDP/PIP:** subject, action, resource, tenant/scope, policy revision, and ABAC inputs; record reason codes while avoiding logging secret data.
4. **Application → workload identity:** correlate the **initiating business user** with the service principal actually calling Cloud APIs; never conflate the two identities.
5. **Workload → Cloud IAM/resources:** verify permissions at the cloud provider and resource policies, including across accounts/projects/subscriptions.
6. **Log sources → audit sink:** authenticate sources, enforce append permissions, monitor latency, potential event loss, integrity, and queryability.

### 2.1. Control Plane vs. Data Plane

| Cloud Control Plane | Cloud Data Plane |
| --- | --- |
| Grant/revoke IAM roles or policy bindings | Read object in storage |
| Create/update service accounts, workload identities | Read secret value via API |
| Enable/disable or reconfigure audit trails | Query data tables / read files |
| Create VMs, clusters, network security policies | Call business APIs on VMs/containers |
| Modify bucket policies or KMS key permissions | Download object using signed URL |

Typically, **control-plane** changes can open broad permissions even before any data is accessed at that moment. **Data-plane events** help determine whether permissions were actually exercised; logging availability often depends on service type, configuration, cost, and log scope. Both event types must be linked via identity, resource, timestamp, and appropriate correlation IDs.

### 2.2. Original Identity and Delegated Identity

Suppose `u_42` creates an export job. Service `report-api` enqueues the job; a worker uses IAM role `report-exporter-prod` to read objects and build the file. Cloud audits may only show the **service role** accessing storage.

```text
End user:             user:u_42
Tenant/Scope:         tenant:t_red, project:p_9
Business action:      report:export
API request ID:       req_7f0
Job ID:               job_82
Workload identity:    role:report-exporter-prod
Cloud action:         storage:object_get
Resource:             object://reports/t_red/r_17
Cloud event ID:       cloud_evt_916
```

Recording only the service principal leaves investigators unable to tell who triggered the job. Recording only the user fails to show which workload actually accessed cloud resources. Therefore, maintain a **correlation chain**: user → API request → job → workload identity → cloud event.

Never pass permissions by trusting arbitrary `userId` or `tenantId` attached by callers in queue messages. Jobs need trusted-provenance metadata—verified or referencing server-side records—and must undergo authorization checks at execution per system contract.

## 3. Cloud Authorization Decisions Requiring Auditing

### 3.1. IAM Policy/Role Changes

Sensitive changes include:

- Adding wildcard permissions, widening resource lists, or removing `Deny` statements.
- Granting administrative roles to users, groups, service principals, or external principals.
- Editing trust policies so other principals can **assume/impersonate** a workload role.
- Changing MFA constraints, time, IP/network, tags, or ABAC conditions.
- Creating access keys, machine tokens, long-lived credentials, or changing federation trust mechanisms.
- Adding `audit:disable`, `log:delete`, or retention-modification permissions.
- Removing permission boundaries, policy guardrails, or changing inheritance.

Depending on cloud provider, operation names and blocking capabilities differ. **Map** native actions into an internal taxonomy rather than assuming providers share identical action names or resource structures.

### 3.2. Workload Identity and Delegated Sessions

When a workload obtains a temporary role/credential, track:

| Signal | Purpose |
| --- | --- |
| Source and target identities | Trace the delegating actor or workload |
| Audience, trust relationship, federation provider | Verify whether the delegation source is valid |
| Redacted/minimized credential/session identifier | Link events using the credential without logging secrets |
| Expiration, purpose, and scope | Detect tokens/roles used outside intended windows |
| Cloud account/project, tenant, cluster/namespace | Detect cross-scope escalation |
| Verified session tags/attributes | Investigate ABAC decisions without trusting self-asserted attributes |

Token signatures verify token provenance yet **do not grant permissions across all resources**. APIs still must decide whether the user/workload is permitted that **action** on the target **resource**, in the right tenant and context.

### 3.3. Resource-Based Policy, Secret, and Key Changes

Effective permissions can depend not only on IAM principal policies but also bucket policies, key policies, object ACLs, network boundaries, or scoped role assignments. Switching a resource policy from private to public can have major consequences even when no user is assigned a new role.

For secrets and encryption keys, audit **access metadata and permission changes**, never logging plaintext secrets or keys. Distinguish `secret:read_metadata` from `secret:read_value`, and verify audit readers do not inadvertently gain access to sensitive data through logs.

### 3.4. Denials and Evaluation Errors

Distinguish:

```text
DENY:             valid policy determined request is not permitted
NOT_APPLICABLE:   no granting rule in the applicable policy set
INDETERMINATE:    facts/engine failed so permissions could not be confirmed
UNAUTHENTICATED:  caller identity not verified
EXECUTION_FAILED: permitted, yet downstream operation errored
```

A gateway `403`, Cloud IAM `AccessDenied`, and business PDP `Deny` may be three distinct outcomes. `Indeterminate` must **not execute the operation**, while reporting an evaluation incident rather than falsely logging a business-policy denial. Never convert `timeout` or `invalid response` into `Permit` to preserve availability.

## 4. Designing an Authorization Audit Event Schema

An event may include these fields:

| Group | Suggested Fields | Why Needed |
| --- | --- | --- |
| Correlation | `event_id`, `request_id`, `trace_id`, `job_id` | Stitch journeys across services and cloud |
| Subject | `actor_type`, `actor_id`, `workload_principal` | Distinguish end user from executing identity |
| Scope | `tenant_id`, `cloud_account`, `region`, `namespace` | Identify permission boundaries |
| Target | `action`, `resource_type`, `resource_ref` | Permissions on specific action and resource |
| Policy | `policy_id`, `policy_revision`, `decision`, `reason_code` | Reconstruct why allowed/denied |
| Context | `auth_assurance`, `attribute_revisions`, `delegation_id` | Explain ABAC/delegation decisions |
| Execution | `enforcement_status`, `outcome`, `obligations` | Avoid confusing Permit with completion |
| Source | `source_service`, `log_source`, `collector_received_at` | Verify provenance, latency, and coverage |

Illustrative application event:

```json
{
  "schema_version": "1.0",
  "event_id": "authz_evt_217",
  "event_type": "authorization.decision",
  "occurred_at": "2026-11-28T08:30:00Z",
  "request_id": "req_7f0",
  "trace_id": "tr_880",
  "job_id": "job_82",
  "actor": {
    "type": "user",
    "id": "u_42",
    "workload_principal": "report-exporter-prod"
  },
  "scope": {
    "tenant_id": "t_red",
    "cloud_account_ref": "acct_prod_a",
    "region": "region_1"
  },
  "action": "report:export",
  "resource": {
    "type": "report",
    "id": "r_17",
    "project_id": "p_9"
  },
  "policy_revision": "v31",
  "effect": "Permit",
  "reason_code": "PROJECT_REPORT_ANALYST",
  "obligations": ["mask_personal_email", "audit_export"],
  "enforcement_status": "queued",
  "source_service": "report-api"
}
```

**Note:** `enforcement_status=queued` only confirms the job was enqueued; **it does not prove data was exported**. Add `export.started`, `export.completed`, `export.failed`, `download.authorized`, and `download.completed` per business contract.

### 4.1. What Data Should Never Appear in Logs?

Never record:

- Raw access tokens, refresh tokens, session cookies, passwords, API keys, sensitive signatures.
- Secret values, KMS private keys, file/report contents, SQL result rows, or unnecessary personal data.
- Entire request bodies containing customer information or contractual data.
- Internal policy/guardrail details in responses returned to unauthorized users.

When investigating a specific resource, store **reference identifiers** or linkable tokenized IDs. Combine retention, read access control, encryption, and data minimization policies for the audit store. If hashing IDs, assess input-guessing feasibility and key/salt management under your threat model.

### 4.2. Time Synchronization and Identifiers

Log timestamps can skew across machines, regions, and collectors. Store both **occurrence time** and **ingestion time** in UTC alongside source/event IDs and request traces for reconciliation. During incidents, never assert exact ordering between permission changes and permission usage solely from timestamps if clocks are unsynchronized or events arrive delayed.

## 5. Authorization Over Audit Logs: Who Can View, Ingest, and Manage?

Audit logs often contain resource names, actors, tenants, IPs/networks, and sensitive actions. Log stores are high-value assets, **not public data pools for every admin**.

### 5.1. Separating Independent Roles

| Sample Role | Permissions Needed | Should Not Hold by Default |
| --- | --- | --- |
| `log_emitter` | Emit events into designated sink/stream | Read full audits, edit/delete events |
| `tenant_auditor` | Query events of granted tenant | Read other tenants, change retention |
| `security_analyst` | Query events within approved investigation scope | Alter raw logs, disable collectors |
| `audit_pipeline_operator` | Monitor collectors, queues, ingest errors, adjust approved configs | Delete evidence or self-grant content read access |
| `audit_retention_admin` | Manage retention per process and approval | Arbitrarily disable mandatory log retention |
| `platform_recovery_operator` | Restore ingestion/sinks during incidents | Delete logs or read all tenant data |

Role names are illustrative. In practice, permissions must map to specific resources and actions: `audit:append`, `audit:query`, `audit:export`, `audit:manage_config`, `audit:change_retention`, `audit:delete`. High-blast-radius actions require independent approval or outright prohibition per policy.

### 5.2. Tenant/Account Boundaries and Cross-Region Investigations

`tenant_auditor(t_red)` must not reuse permissions to read `t_blue`, even if both tenants share a cloud account or SIEM. Filtering tenants **only in a dashboard UI** is insufficient; query, export, API, and storage permissions must enforce boundaries on the server and data layer.

For legitimate cross-tenant investigations, use a dedicated policy, scoped/approved grants, MFA or step-up requirements, audit the investigation queries themselves, and restrict visible data. Holding a platform admin role does not grant arbitrary rights to download all customer logs.

### 5.3. Protecting Logs from Tampering, Deletion, or Disabling

Evaluate:

1. **Write-once/immutable retention** or mechanisms blocking edits/deletions for the mandated duration.
2. Separate audit storage accounts/projects from workload accounts so compromising a workload admin does not easily allow deleting evidence.
3. Restrict permissions to alter logging configs, routing, retention, key policies, and storage deletion.
4. Encrypt in transit/at rest, separate key management, and plan access during KMS failures.
5. Protect integrity/provenance using native mechanisms, verifying hashes/signatures/manifests where appropriate.
6. Audit **reads/edits/deletions of audits themselves** and alert when log sources unexpectedly stop emitting events.

`Append-only` in an application does not mean immutable storage: a storage administrator may still delete objects or shorten retention. Verify native permissions and actual trust models rather than claiming "undeletable" just because app code has no DELETE endpoint.

## 6. Collecting and Correlating Audit Sources

Never lump every event under a `cloud-audit` label and assume uniform trustworthiness. An inventory table helps spot gaps:

| Source | Observable Decisions/Accesses | Limits to Verify |
| --- | --- | --- |
| Cloud control-plane audit | IAM changes, config edits, resource creation | Does it record full identity and diff contents? |
| Cloud data-plane audit | Object/secret/resource access | Is it enabled and scoped to the right resources/actions? |
| API gateway/WAF | Requests, status codes, rate limits, authentication | Lacks full in-app object-level permissions |
| Application PEP | `Permit/Deny` outcomes for business actions | Covers all routes, jobs, batches, GraphQL resolvers? |
| PDP / policy engine | Rule/policy revisions, reason codes | Linked to requests and execution effects? |
| IAM/STS/federation | Assume-role/token issuance, trust relationships | May show only delegated principal, missing original user |
| Kubernetes API audit | Kubernetes API operations and outcomes | Does not log in-pod application operations |
| Data access / DB audit | Data queries or mutations | DB service principal may obscure business actor |
| Audit sink/SIEM | Ingestion, correlation, queries, exports, deletes | Must control access and ingest lag |

### 6.1. Multi-Layer Investigation Example

Event: a service account read an object containing a `t_blue` tenant report, yet the user who created the job belonged to `t_red`.

1. From **cloud data-plane logs**, identify the object key and workload principal that read it.
2. From **workload/platform logs**, correlate the cloud event with `job_id`, `request_id`, or operation ID.
3. From **API/PEP logs**, identify the initial actor, `report:export`, tenant, and authorized resource list.
4. From **PDP/policy logs**, inspect policy revision, role/ACL, tenant, effect, and obligations.
5. From **admin audits**, check for recent changes to roles, IAM trust policies, or resource policies around that time.
6. Cross-check export file status and download authorizations: was data read internally only or delivered to a client?

Without step 2, you cannot reliably attribute every service-account read to a specific user. Without step 6 facts, you cannot definitively assert data leaked to a user, even though the storage read warrants investigation.

### 6.2. Verifying Coverage with Safe "Canaries"

In an authorized test environment, generate known requests:

- One legitimate `Permit` and one `Deny` in the application.
- One approved IAM/role change.
- One permitted cloud resource read.
- One denied cloud request (if supported by the log source).
- One audit config change in the test environment.

Cross-check them against live logs to identify **which sources emit/miss events**, ingest latency, missing fields, and joinability. Never test by leaking real secrets, deleting production logs, or disrupting primary auditing.

## 7. Server-Side Implementation: Decision Audits and Outcome Audits

The goal is recording decisions **without turning failures into Permit via fallback**, and accurately reflecting execution outcomes. The TypeScript below is **typed pseudocode**, not a specific cloud library.

```ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type AuthzDecision = {
  effect: Effect;
  policyRevision: string;
  decisionId: string;
  reasonCode: string;
  obligations: string[];
};

type TrustedRequestContext = {
  requestId: string;
  principalId: string;
  tenantId: string;
  authAssurance: string;
};

async function grantProjectRole(
  ctx: TrustedRequestContext,
  targetUserId: string,
  projectId: string,
  requestedRole: string
): Promise<void> {
  // Tenant and actor derive from server-verified session/identity.
  const project = await projects.requireInTenant(projectId, ctx.tenantId);
  const input = {
    subject: ctx.principalId,
    action: "role_assignment:grant",
    resource: {
      tenantId: project.tenantId,
      projectId: project.id,
      targetUserId,
      requestedRole
    },
    context: { authAssurance: ctx.authAssurance }
  };

  let decision: AuthzDecision;
  try {
    decision = await pdp.evaluateTrusted(input);
  } catch (error) {
    // Audit evaluation failure via durable/best-effort channel
    // per policy; never turn exceptions into Permit.
    await securityTelemetry.recordEvaluationFailure({
      requestId: ctx.requestId,
      tenantId: ctx.tenantId,
      action: input.action,
      errorCode: classifyError(error)
    });
    throw new AuthorizationUnavailable();
  }

  if (decision.effect !== "Permit") {
    await securityTelemetry.recordDecision({
      requestId: ctx.requestId,
      tenantId: ctx.tenantId,
      effect: decision.effect,
      decisionId: decision.decisionId,
      reasonCode: decision.reasonCode
    });
    throw decision.effect === "Deny"
      ? new Forbidden()
      : new AuthorizationUnavailable();
  }

  // Disallow privilege-escalating roles/scopes; validate mandatory obligations.
  await rolePolicy.validateGrantScope(input, decision);
  await obligations.requireSatisfiedBeforeCommit(decision, ctx);

  // Audit role grant in the same transaction as the role change.
  await database.transaction(async (tx) => {
    const current = await tx.projects.loadForUpdate(project.id);
    await authorizationVersionGuard.requireStillValid(
      ctx, current, decision, tx
    );
    await tx.roleAssignments.grant({
      projectId: current.id,
      targetUserId,
      role: requestedRole
    });
    await tx.auditEvents.append({
      eventType: "role_assignment.granted",
      requestId: ctx.requestId,
      actorId: ctx.principalId,
      tenantId: ctx.tenantId,
      projectId: current.id,
      targetUserId,
      role: requestedRole,
      decisionId: decision.decisionId,
      policyRevision: decision.policyRevision
    });
    await tx.outbox.enqueue({
      type: "SECURITY_AUDIT_EVENT_READY",
      requestId: ctx.requestId
    });
  });
}
```

**Practical implementation notes:**

- `TrustedRequestContext` is not arbitrary client-supplied JSON. The service must verify identity, tenant membership, and real action/resource; role-granting rights also depend on target role, actor, target user, and scope.
- `PDP Permit` alone is insufficient to write a role: grant scope rules, separation of duties, approvals, and active obligations are required.
- `authorizationVersionGuard` must rely on real DB/version/consistency checks, not merely comparing a request `policyRevision` against a client-sent value.
- Event `role_assignment.granted` is persisted **in the same transaction** as the role change; the outbox only signals readiness to ship to the SIEM. Never record "SIEM received" simply upon outbox commit.
- `securityTelemetry` logging denials/evaluation errors requires separate protection. If policy mandates auditing prior to action, audit failures must block the action; for non-mandatory diagnostic logs, design queues, retries, and alerts without turning telemetry failures into permission grants.
- The snippet omits retry/idempotency, transaction deadlocks, concurrent group/role mutations, and notification publish failures. Test all of these scenarios.

### 7.1. Cloud-Native APIs Do Not Share Application Transactions

If an application API grants IAM roles in a cloud provider, do not assume an internal DB transaction can roll back a provider-side grant. Safe design requires:

1. Verify actor, action, resource, target role, and policy before calling.
2. Persist durable **request intent/audit attempt** prior to calling sensitive APIs when policy requires.
3. Call the Cloud API using a minimal identity and idempotency keys where supported.
4. Inspect provider response; log verified outcomes, request/event IDs, and uncertain state on timeouts.
5. When outcomes are uncertain, **reconcile cloud state**; never assume failure and blindly retry granting permissions.
6. Use workflows/sagas and compensating actions where needed; never claim cross-system atomicity when none exists.

### 7.2. Batch Auditing and Asynchronous Processing

A batch export may contain 9 `Permit` resources and 1 `Deny` resource. **Never** log a successful `export.completed` event and export all 10. Per contract:

- **All-or-nothing:** block the entire job and log the reason.
- **Partial export:** process only items with valid `Permit`, enforce per-item masking/obligations, and log counts of processed/skipped items without exposing forbidden resource IDs to unauthorized clients.

Workers must bind jobs to subject, tenant, scope, and policy consistently; service credentials never confer permission to export data beyond the initiating actor's authorization.

## 8. Anomaly Detection and Monitoring

Effective detections correlate **permission changes** with **permission usage**:

| Signal | What to Investigate | Additional Checks |
| --- | --- | --- |
| User/service newly granted admin rights | Privilege escalation | Approval, scope, actor/target, timing |
| Trust policy opened to external principal | Unauthorized assume-role path | Added principal, issuer/account, subsequent sessions |
| Cross-tenant object access | BOLA/tenant escape | Original actor, request/job, policy, object |
| Service account reads unusually many secrets | Credential harvesting or new task | Workload rollout, job schedule, resource list |
| `Deny` rule deleted or priority changed | Policy manipulation | Policy diff, editor permissions, reviewer |
| Logging disabled / collector goes silent | Intentional blind spot or outage | Config changes, ingest health, failure domain |
| IAM/ACL changed followed immediately by data-plane read | Newly granted permission exercised | Chain role change → session → resource access |
| API `Permit` alongside downstream `AccessDenied` | Policy drift/identity mismatch | PEP decision vs. Cloud IAM, scope, credentials |
| PEP `Deny` alongside successful mutation | Enforcement bypass | Correlation ID, side effects, source service |
| High `Indeterminate` alongside `2xx` requests | Fail-open during PDP failure | Check control flow and audits |

Never infer an attack from a single `403`, single admin role usage, or change-request-backed edit. Signals require **context, baselines, adjacent events, and actual access evidence**.

### 8.1. Monitoring the Logging System Itself

Suggested metrics:

```text
audit_ingest_events_total{source,tenant}
audit_ingest_failure_total{source,reason}
audit_ingest_lag_seconds{source}
audit_source_last_event_age_seconds{source}
audit_integrity_check_failed_total{sink}
audit_query_denied_total{tenant}
authorization_decisions_total{effect,service}
authorization_evaluation_failed_total{reason}
authorization_enforcement_mismatch_total{service}
iam_privileged_binding_changes_total{scope}
```

Alerts on `last_event_age` must account for naturally quiet sources; do not treat silence as an outage unless heartbeats or expected traffic exist. Design independent canaries/heartbeats to verify collection pipelines.

## 9. Security Testing for Cloud Audit Authorization

Test **application/cloud permissions**, **log coverage**, and **log integrity and access control**, rather than just testing one SIEM query.

### 9.1. Testing Matrix

| Case | Setup / Action | Expectation |
| --- | --- | --- |
| Legitimate access | User has `report:read` on same-tenant report | PEP Permit; proper action; event logged per coverage |
| Object-level unauthorized access | User A swaps report ID to user B's | Returns no content; Deny logged at right layer |
| Cross-tenant unauthorized access | Tenant A admin requests tenant B resource | Blocked; no leakage of B data or logs |
| PDP/ABAC error | Missing classification/timeout | Does not execute; evaluation error event, no fake Permit |
| Unauthorized role grant | Project admin tries self-granting tenant owner | No new role; grant attempt audited |
| Authorized role grant | Actor permitted to grant project role | Role + audit commit consistently with provenance |
| Workload identity | Export worker reads object via service role | Correlates user → job → role → cloud resource |
| Widened resource policy | Bucket/secret/key policy edited | Diff/approval flagged; post-change data accesses correlatable |
| Data-plane coverage | Intentional test object read | Event appears in enabled source per verified config |
| Cross-tenant log reader | `tenant_auditor(t_red)` searches `t_blue` logs | Cannot query/export B logs |
| Log writer tries reading/deleting | Collector emits events then calls delete/query | Append-only to right sink; query/delete blocked |
| Change retention / disable source | Ordinary user tries disabling logging | Blocked; control-plane attempt audited |
| Slow cloud audit ingest | Artificially throttle collector in test | Backlog/lag alert fires, no event loss beyond contract |
| Duplicate/retried event | Repeated event ID or outbox retry | Does not record two side effects; deduplication intentional |
| Clock skew | Late-arriving event / skewed clock | Correlation relies on event ID, request ID, and ingestion time |
| Stale role/policy cache | Revoke role while `ALLOW` cache exists | Does not exceed published consistency window |
| Sensitive data in logs | API request includes token/secret | Logs contain no secret values |
| Audit storage tampering | Unprivileged actor tries editing/deleting events | Blocked; integrity check/attempt signal recorded |

### 9.2. Integration Test Examples (Illustrative)

```ts
test("authorized role grant commits an audit event", async () => {
  const { actor, target, project } =
    await fixtures.authorizedProjectGrant();

  const res = await api.grantProjectRole(actor, {
    projectId: project.id,
    targetUserId: target.id,
    role: "project_viewer"
  });

  expect(res.status).toBe(200);
  expect(await db.roleAssignments.exists({
    projectId: project.id,
    userId: target.id,
    role: "project_viewer"
  })).toBe(true);
  expect(await db.auditEvents.exists({
    requestId: res.requestId,
    eventType: "role_assignment.granted"
  })).toBe(true);
});

test("tenant auditor cannot access another tenant's audits", async () => {
  const { auditorA, eventB } = await fixtures.twoTenantAudit();
  const response = await auditApi.getEvent(auditorA, eventB.id);

  expect([403, 404]).toContain(response.status);
  expect(response.body).not.toContain(eventB.secretMarker);
});

test("PDP failure causes no mutation and no false success audit", async () => {
  const { actor, target, project, app } = await fixtures.grantScenario({
    pdpFailure: "timeout"
  });
  const before = await db.roleAssignments.forTarget(target.id);

  const response = await app.tryGrantProjectRole(actor, {
    projectId: project.id,
    targetUserId: target.id,
    role: "project_editor"
  });

  expect(response.status).toBe(503);
  expect(await db.roleAssignments.forTarget(target.id)).toEqual(before);
  expect(await db.auditEvents.hasSuccessfulGrant(response.requestId))
    .toBe(false);
});
```

Helpers are illustrative only, not tied to any specific framework. In real testing, use fixtures across isolated tenants/accounts, verify **both data-plane and control-plane**, ensure native log configs are active, and validate evidence from independent sources where possible.

### 9.3. Invariants to Uphold

1. **No permission, no side effect:** `Deny` or `Indeterminate` never turns into a successful read/write via fallback.
2. **Audits are not authorization grants:** logging failures never turn a request into `Permit`.
3. **No cross-tenant leaks:** users/workers/auditors never cross authorized tenant/account scopes.
4. **Role-granting rights must be protected like sensitive assets:** no unauthorized privilege self-grants.
5. **Truthful evidence:** `Permit`, `queued`, `executed`, `failed`, and `rolled_back` mean different things and are recorded accurately.
6. **Protect logs:** read-only or ingest-only roles cannot modify/delete/reduce retention.
7. **Restrict observability access:** logs omit unnecessary secrets; queries obey RBAC/ABAC.
8. **No unmonitored alternate paths:** batches, background workers, cloud console, APIs, and IaC/deployments all have corresponding checks and audits.
9. **Consistency:** post-revocation/policy change, Cloud IAM, PDP, and caches stop allowing within the published window.

## 10. Scenario Exercise: Multi-Tenant Cloud IAM and Auditing

A cloud SaaS has two tenants `t_red` and `t_blue`. User `u_15` is project admin in `t_red/p_1`, allowed to grant `project_viewer` in that project yet **not** permitted to grant `tenant_owner`. The app uses worker role `exporter-prod` to read objects and centralizes logs from API, PDP, and cloud control/data planes into a dedicated audit account.

Events:

1. `u_15` submits `POST /role-assignments` to self-grant `tenant_owner`.
2. An export job created by `u_15` causes `exporter-prod` to read an object belonging to `t_blue`.
3. An operator with collector-config permissions attempts to shorten audit retention from mandatory duration down to a few hours.
4. The dashboard logs `Permit` for `report:export`, yet the file is never delivered because storage returned `AccessDenied`.
5. A new IAM role is granted; cloud audits show the machine principal but not the human user who initiated the workflow.

**Tasks:** for each scenario, identify (a) subject – action – resource – context, (b) enforcement point, (c) audit sources to correlate, (d) security invariant, and (e) regression test.

**Reference answers:**

| Scenario | Analysis and Controls |
| --- | --- |
| 1 | Check `role_assignment:grant` on target role, scope, and target; disallow self-granting `tenant_owner`. Audit both Deny and any role change; verify DB has no assignment row. |
| 2 | Correlate `exporter-prod` cloud event to job/actor; worker must enforce per-object tenant permissions rather than abusing broad IAM role to bypass user permissions. Test that `t_blue` data is never emitted. |
| 3 | Permission to configure collectors differs from modifying mandatory retention. Block change, audit attempt, and alert from control plane/audit sink; test operator identity lacks `audit:change_retention`. |
| 4 | `Permit` is a decision, not export success. Use `export.failed`, cloud AccessDenied, and job status to investigate. Never log fake `export.completed`. |
| 5 | Persist correlation from original actor to request/job/workload and cloud event; if missing, flag an **observability gap** rather than guessing who acted. |

Scenarios become more nuanced if a worker is legitimately authorized for cross-tenant operations; that requires explicit scoped grants, tenant, and justification, never relying on an IAM role having storage-wide read permissions.

## 11. Cloud Audit Authorization Implementation Checklist

Before deploying to production, confirm:

- **Inventory:** all cloud accounts/projects/subscriptions/clusters, data stores, tenants, and workload identities inventoried?
- **Coverage:** control-plane, data-plane, app PEP/PDP, gateway, federation, queues, and job-creation paths mapped?
- **Decisions:** logs distinguish `Permit/Deny/Indeterminate` from execution status?
- **Identity:** original actor, delegated principal, session/job, and cloud events linked without logging tokens?
- **Scope:** action, resource, tenant/account/region, and role/ACL/ABAC context accurate from trusted sources?
- **Policy management:** role creation/edits/grants/revocations, resource policies, policy revisions, combining algorithms, and IAM trust logged?
- **Audit authorization:** read, append, query, export, config, retention, and delete permissions cleanly separated?
- **Immutability:** retention, integrity, delete/config-change permissions, and encryption keys protected from compromised actors?
- **Reliability:** event loss, ingest lag, collector health, queue backlog, and required recovery paths monitored?
- **Privacy:** logs exclude unnecessary tokens, secrets, or personal data; retention and query access restricted?
- **Testing:** negative tests, role/tenant isolation, cloud read coverage, policy changes, fail-closed, rollback, and replay executed in proper environments?
- **Investigation:** ops teams can trace actor → request → PDP → workload → cloud resource → real outcome and document any blind spots?

## 12. Key Takeaways

**Cloud audit authorization** is more than turning on a cloud provider's logging feature. It requires **recording authorization decisions at the right layers**, linking user identities to delegated workloads/roles, distinguishing **control plane** from **data plane**, and verifying actual action outcomes. Audit logs are also assets that must be authorized by RBAC/ABAC, tenant, and investigation purpose, and protected against modification, deletion, or event loss. By combining cloud-native logs with PEP/PDP and business audits, systems can investigate unauthorized access, govern IAM safely, and test incident detection **without mistaking authentication or logging for granted permissions**.
