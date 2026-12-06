# Portal Permissions Do Not Match Actual Execution-Plane Permissions

A developer logs into the Internal Developer Platform (IDP) portal and sees only the actions permitted by their role. Because they lack permission to delete a production database, the Delete button is hidden. However, the backend provisioning service runs under a service account with broad administrative rights on the cloud provider. When the developer calls the API endpoint directly or replays an old request, the backend still executes the deletion because it only checks the service account's permissions. The UI hid the feature, yet the execution plane still accepted an unauthorized action.

Another scenario happens in reverse. The portal confirms a developer has permission to deploy a service, yet the job-processing worker uses a workload identity lacking write access to the target namespace. The request displays "accepted," then fails in the execution plane. The developer cannot tell whether the error came from policy, Kubernetes RBAC, cloud IAM, or the worker's identity. The platform team must intervene manually, and portal status no longer reflects reality.

This class of incidents is **portal permissions mismatching actual execution-plane permissions**. Causes typically lie in treating UI roles as an authorization boundary, using an overly broad shared service account, failing to propagate identity/delegation accurately across asynchronous steps, or failing to keep policies synchronized across portal, orchestrator, and provider. Consequences include privilege escalation, cross-tenant access, unintended mutations, failed requests, untraceable audits, and eroded trust in self-service.

This lesson explains how to detect, prevent by design, investigate, and remediate authorization mismatches in an IDP. The focus is on distinguishing requester, delegated principal, execution identity, and resource scope; enforcing checks at the backend; passing context safely through workflows; and verifying permissions at the target system before modifying resources.

An **Internal Developer Platform** is an internal product that helps developers create services, provision resources, and deploy along standardized paths. The **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module explores the service catalog, templates, self-service APIs, policy guardrails, platform operations, and measuring developer experience. This lesson belongs to the **Pitfalls and Incidents** chapter, focusing on a critical security and operational failure where portal-displayed permissions diverge from execution-plane permissions.

All principals, policies, APIs, roles, and logs in this lesson are illustrative examples. Actual service names and IAM integration depend on your cloud provider, Kubernetes distribution, CI/CD platform, and organizational policy architecture.

> **Principle:** The portal can improve UX by displaying only relevant actions, but authorization decisions must be enforced by the backend and target systems. Never infer user permissions from a service account's permissions; never trust roles or resource scopes supplied by the client; and preserve evidence of who requested, who approved, and which identity executed which action on which resource.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish authentication, authorization, UI visibility, and execution permission.
2. Describe the principals in an IDP workflow: requester, approver, orchestrator, worker, and workload identity.
3. Identify common mismatch patterns across portal, backend, policy engine, and target systems.
4. Explain the risks of confused deputy, privilege escalation, confused identity, and cross-tenant access.
5. Design authorization checks across subject, action, resource, and context.
6. Separate user permissions from service account permissions.
7. Select delegated authorization or controlled service execution models.
8. Propagate identity/authorization context safely across asynchronous jobs.
9. Handle token audience, expiry, revocation, and re-authorization.
10. Design resource ownership, tenant scoping, and least privilege.
11. Build policy enforcement points and policy decision points.
12. Synchronize roles/policies with IAM, Kubernetes RBAC, CI/CD, and cloud providers.
13. Design an end-to-end traceable audit trail.
14. Investigate and contain authorization mismatches.
15. Test negative cases, direct API access, cross-tenant attempts, and role revocations.
16. Build runbooks, guardrails, and post-incident recovery procedures.

## 2. Authentication, Authorization, and UI Visibility Are Different

These three concepts are often conflated during portal design.

| Concept | Question | Example |
| --- | --- | --- |
| Authentication | Who is logged in? | OIDC authenticates the developer |
| Authorization | Which actions may this principal perform on which resources? | Developer may deploy their team's service to dev namespace |
| UI visibility | Which buttons, menus, or data should the portal show? | Hide Delete button for Developer role |
| Execution permission | Which identity holds permission to act at the target system? | Worker workload identity may update one specific namespace |

### 2.1. UI Visibility Is a UX Layer

Hiding buttons keeps users from clicking the wrong action and cuts UX friction. Yet endpoints must still enforce permissions on every incoming request. Users can call APIs directly, tamper with payloads, replay requests, or use an alternative client.

### 2.2. Backend Authorization Is Mandatory

The API/orchestrator must verify:
- Authenticated identity.
- Requested action.
- Resource and tenant scope.
- Current roles/relationships/attributes.
- Applicable policies.
- Workflow state and approval conditions.

### 2.3. Execution Permission Lives at the Target System

Cloud IAM, Kubernetes RBAC, database grants, SCM permissions, and CI runner permissions determine whether an operation can execute. Backend authorization does not replace execution-plane controls.

### 2.4. Both Layers Must Agree Semantically

The backend may admit a request into a workflow while the provider rejects it during execution. That can be valid design if the portal clearly shows `accepted`/`pending execution`, yet it must never report `completed` before the target system confirms.

## 3. Principal Model in an IDP Workflow

A self-service workflow typically involves several distinct identities.

| Principal | Role | Authorization Question |
| --- | --- | --- |
| Requester | Initiates the request | Allowed to request this action on this resource? |
| Approver | Makes approval decision | Authorized to approve this scope/risk? |
| Portal backend | API accepting request | Allowed to start workflow on requester's behalf? |
| Orchestrator | Coordinates stages | Allowed to invoke next worker/action? |
| Worker | Executes an operation | Allowed to run this specific operation? |
| Workload identity | Credential of the workload | Are provider/cluster permissions properly scoped? |
| Resource owner | Owns the resource | Allowed to manage or approve per policy? |
| Break-glass principal | Emergency identity | Activated under emergency conditions with audit? |

### 3.1. Requester Is Not Necessarily the Executor

A developer can request database creation; a controller executes provisioning using a workload identity. Audits must record both requester and execution identity.

### 3.2. Executors Do Not Inherit Requester Permissions—Nor Vice Versa

A service account authorized to create databases does not mean every developer may request creating any database. The backend must confirm the requester is allowed to request the operation on that resource scope.

### 3.3. Approver Is a Separate Principal

Never use the requester's identity as the approver. Approvals must bind to an authorized person/group, policy version, scope, and timestamp.

### 3.4. Resource Owner Does Not Equal Platform Operator

Ownership metadata identifies who is accountable for a service, yet does not automatically grant cloud or namespace admin privileges. Separate relationship/ownership from administrative permission.

## 4. Common Permission Mismatch Patterns

| Mismatch Pattern | Manifestation | Risk |
| --- | --- | --- |
| UI-only authorization | Button hidden yet API executes anyway | UI bypass, privilege escalation |
| Overprivileged executor | Worker uses a broad service account | Confused deputy, huge blast radius |
| Underprivileged executor | Portal allows yet provider denies | Request failures, retries, support toil |
| Stale authorization | Role revoked while cache/session stays valid | Permissions outlive intended lifetime |
| Wrong resource scope | Valid permission applied to wrong tenant/namespace | Cross-team/cross-tenant access |
| Identity loss | Async job drops requester/approval context | Unable to evaluate policy accurately |
| Identity substitution | Worker uses wrong principal for the operation | Corrupted audit, out-of-scope access |
| Policy drift | Portal and provider enforce different policies | Inconsistent allow/deny decisions |
| Ownership drift | Catalog owner differs from target system owner | Misrouted approvals/actions |
| State mismatch | Portal marks complete before provider verification | False success, incomplete action |

### 4.1. One Request Can Have Multiple Mismatches at Once

For example, a worker uses an overly broad service account, the job lacks tenant binding, and the audit logs only the service account name. During an incident, it becomes difficult to trace who requested an operation on which team's resource.

### 4.2. Not Every Provider Denial Is a Security Bug

A provider can legitimately deny due to quota, IAM, or policy shifts. Determine whether a mismatch is a policy bug, permission drift, legitimate missing permissions, or wrong context data.

### 4.3. Classify Mismatches by Stage

A workflow may be validly authorized at submission yet lose permissions before the worker executes. Record decisions and context at every critical stage.

## 5. The Portal Is Not a Security Boundary

A common design mistake is checking roles solely in the frontend or relying on menus/routes.

~~~mermaid
flowchart TD
    U["Developer browser"] --> UI["Portal UI"]
    UI -->|Button hidden or shown| UX["User experience"]
    U -->|Direct API / modified request| API["Backend API"]
    API --> AUTH["Server-side authorization"]
    AUTH -->|Allow| ORCH["Orchestrator"]
    AUTH -->|Deny| STOP["403 / policy denial"]
    ORCH --> PEP["Execution policy enforcement"]
    PEP --> TARGET["Cloud / Kubernetes / CI / Database"]
~~~

### 5.1. Direct API Access

Users can call APIs via `curl`/SDKs, modify HTTP requests, replay requests, or hit legacy endpoints. Every side-effect endpoint must enforce server-side authorization.

### 5.2. IDOR and Object-Level Authorization

Do not check only the generic `Developer` role. Verify the requester has rights on the exact object/resource ID. Swapping `serviceId` in a request must never grant access to another team's service.

### 5.3. Never Trust Client-Supplied Roles

Never accept `role=admin`, `teamId`, `namespace`, or `ownerId` from the browser as authoritative. Resolve them from the identity provider, membership/ownership registry, and authoritative policy service.

### 5.4. Frontend Guards Are UX Defense-in-Depth Only

The frontend can hide inapplicable actions and prevent invalid submissions. The backend must still validate independently and return errors with proper reason codes.

## 6. Overprivileged Service Accounts and Confused Deputy Bugs

Confused deputy occurs when a high-privilege component is tricked into performing an action the requester is not authorized to do.

### 6.1. Example

- The portal backend holds wildcard permissions across a cloud project.
- A developer only has permission to manage services belonging to their team.
- The developer submits a request containing another team's project/resource ID.
- The backend uses its own credentials to run the operation without checking requester rights.
- The provider accepts because the service account holds broad privileges.

The backend becomes a high-privilege deputy that fails to check the caller's authority.

### 6.2. Impact

- Reading/writing/deleting out-of-scope resources.
- Creating invalid IAM bindings or secret access.
- Deploying into another team's namespace.
- Cross-tenant data access.
- Altering policies or ownership.
- Audits recording the service account instead of the real requester.

### 6.3. Narrow Executor Permissions

Split workload identities by capability, environment, and resource scope. For example, a development database worker only holds permissions to provision in development projects/namespaces, not to administer production IAM.

### 6.4. Never Use One Service Account for Every Workflow

If a single portal service account creates repositories, edits cluster RBAC, and provisions databases, compromising one endpoint jeopardizes the entire platform. Partition identities and permissions by operation boundary.

## 7. Choosing a Delegated Authorization Model

Two patterns are common; choice depends on the provider and workflow.

### 7.1. Delegated Execution

The backend uses a token/delegation representing the requester or a scoped token exchange. The target system checks permissions of the user or delegated principal.

Pros:
- Authority ties directly to the user/request.
- Provider audits capture clearer principal attribution.
- Revocation/consent can follow token semantics.

Limitations:
- Token lifecycle and audience handling add complexity.
- Some providers do not support delegation.
- User tokens should not be stored long-term for async jobs.
- Requires designing refresh/re-auth and failure handling.

### 7.2. Controlled Service Execution

The worker uses its own workload identity to execute the operation. The backend/policy layer verifies the requester is allowed to request the operation and constrains operation/resource scope before worker execution.

Pros:
- Fits controllers/automation well.
- Avoids holding long-lived user credentials.
- Enables fine-grained capability scoping.

Limitations:
- Easy to become a confused deputy if backend checks miss anything.
- Provider audits may only see the workload identity.
- Requires audit mapping `requester → authorized job → executor`.
- Service account scope must be tightly constrained.

### 7.3. Hybrid Model

Use requester identity to decide authorization and a scoped workload identity to execute a specifically authorized operation. What matters is tying the authorization decision to the job/resource/action—never a blanket portal privilege.

### 7.4. Do Not Arbitrarily Forward Access Tokens

Never pass raw user access tokens downstream to arbitrary workers/providers. Tokens must carry the right audience, minimal scope, and short expiry, adhering to contracts. If a provider is not a valid audience, use token exchange or a service identity with proper delegation metadata.

## 8. Authorization by Subject, Action, Resource, and Context

Every authorization decision needs full context.

~~~text
Authorization decision =
  subject
  + action
  + resource
  + context
  + policy version
~~~

### 8.1. Subject

Who is requesting or executing? E.g., user ID, group, workload identity, service principal.

### 8.2. Action

Which exact action? `create`, `read`, `update`, `delete`, `deploy`, `bind-identity`, `approve`, `rotate-secret` should not be collapsed into `manage`.

### 8.3. Resource

Which resource, belonging to which tenant/team/environment/project/namespace? Resolve canonical IDs at the backend; never trust display names alone.

### 8.4. Context

May include:
- Environment.
- Service class.
- Data/risk classification.
- Request state.
- Approval state.
- Resource ownership.
- Network/device/session context if required by policy.
- Time/expiry.
- Change windows.

### 8.5. Deny by Default

If subject, resource scope, policy decision, or required context is missing, deny the operation or move it to verification. Never fall back to broad service account permissions.

## 9. RBAC, ABAC, and Relationship-Based Access

An IDP typically combines multiple authorization models.

| Model | Based On | Example |
| --- | --- | --- |
| RBAC | Roles and permissions | `PlatformOperator` may view the provisioning queue |
| ABAC | Subject/resource/context attributes | Developers may deploy dev workloads of matching risk class |
| ReBAC | Relationships between principals and resources | Team members may edit services owned by their team |
| Policy-as-code | Centralized, versioned rules | Production deletion requires independent approval |

### 9.1. Pure RBAC Is Often Too Coarse

A `Developer` role does not tell which team, service, environment, or data sensitivity applies.

### 9.2. Relationships/Ownership Need a Source of Truth

Membership and ownership change. Use registries with effective dates, lifecycles, and reconciliation; avoid hardcoding team lists in the frontend.

### 9.3. Attributes Must Be Trusted

Do not take `environment=dev` from the payload if a client could swap it to `dev` to bypass production policy. Resolve from canonical resource records or deployment target registries.

### 9.4. Policy Versions Must Be Audited

Every decision should log policy ID/version and reason codes. When policies change, you can explain why a request allowed yesterday is denied today.

## 10. Authorization Across Architecture Layers

A secure architecture enforces policies at multiple points.

| Layer | Responsibility | Key Checks |
| --- | --- | --- |
| Portal UI | Show appropriate actions | UX hints, not a security boundary |
| API gateway | Authenticate requests/tokens | Issuer, audience, expiry, signature |
| Backend API | Authorize request | Subject/action/resource/context |
| Orchestrator | Validate jobs and state transitions | Requester, approval, scope, replay |
| Worker | Execute only assigned operations | Job binding, capability, target scope |
| Policy engine | Centralized policy evaluation | Versioned allow/deny + reason |
| Provider/cluster | Final enforcement at resource | IAM/RBAC/ACL/native policies |
| Audit pipeline | Record decisions and execution | Principal, action, resource, outcome |

### 10.1. Policy Decision Point and Policy Enforcement Point

A Policy Decision Point (PDP) evaluates policies and returns decisions. A Policy Enforcement Point (PEP) blocks or allows requests based on that decision. You can place the PDP in a policy service and PEPs at the API, orchestrator, worker, or admission controller.

### 10.2. Never Let Workers Infer Policy Themselves

Workers receive jobs for specific operations; they do not guess rights from queue names or client payloads. Workers must verify job signatures/integrity and trusted backend-generated context.

### 10.3. Providers Remain the Final Enforcement Layer

Where providers support IAM/RBAC/native authorization, configure them to bound blast radius. Portal policies never substitute for cloud/cluster permission boundaries.

### 10.4. Policy Service Failure Modes

If the PDP is unavailable:
- For sensitive actions, fail closed or queue awaiting policy decision per design.
- For low-risk read-only calls, an explicitly approved fallback may exist.
- Never default-fallback to allow.
- Log policy-unavailable state and correlation IDs.

## 11. Synchronizing Permissions Between Portal and Execution Plane

Permission drift happens when systems manage roles independently.

### 11.1. Permission Sources

- Identity provider groups.
- HR/team membership systems.
- Service catalog ownership.
- Platform RBAC.
- Cloud IAM.
- Kubernetes RBAC.
- CI/CD project roles.
- Database grants.
- Secret manager policies.

### 11.2. Establish Sources of Authority

Each permission category needs an owner and authoritative source. For example, membership belongs to the identity/team directory; service ownership belongs to catalog governance; cloud role bindings belong to the IAM controller.

### 11.3. Desired State vs. Observed State

Store desired permissions from policies/registries alongside observed permissions from providers. Reconciliation spots:
- Missing bindings.
- Extra bindings.
- Mis-scoped roles.
- Owner drift.
- Unapplied revocations.
- Out-of-band manual permissions.

### 11.4. Do Not Auto-Fix Risky Drift Without Understanding the Origin

If a provider holds a manual binding approved for an incident, controllers should not delete it instantly without checking exceptions/ownership. Drift requires classification, owners, and remediation policies.

### 11.5. Reconciliation Must Be Audited

Log expected state, observed state, diff, decision, action, actor/executor, and outcome. For destructive corrections, require approval or staged remediation per policy.

## 12. Identity Propagation Across Asynchronous Workflows

The portal often creates jobs that workers execute seconds or hours later. Permissions can change in the interim.

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant P as Portal API
    participant A as Authorization/PDP
    participant Q as Job Queue
    participant W as Worker
    participant X as Cloud/Cluster
    U->>P: Request action on resource
    P->>A: Check subject + action + resource + context
    A-->>P: Allow + policy version + scope
    P->>Q: Enqueue signed job with decision reference
    Q->>W: Deliver job
    W->>A: Re-check authorization / job validity
    A-->>W: Allow or deny
    W->>X: Execute with scoped workload identity
    X-->>W: Operation result
    W-->>P: Status + audit correlation
~~~

### 12.1. Store Trusted Authorization Context

Jobs may reference:
- Requester principal ID.
- Canonical tenant/team/resource IDs.
- Action.
- Approval reference.
- Policy decision ID/version.
- `createdAt`/expiry.
- Idempotency key.
- Request/journey correlation ID.

Do not trust these fields if clients can alter jobs; sign jobs or have workers read solely from trusted queues/stores.

### 12.2. Re-Authorize at Execution Time

If membership is revoked, resources change owners, or policies shift while a job waits, workers must apply re-authorization rules—especially for sensitive actions or long-delayed jobs.

### 12.3. Snapshot vs. Current Policy

Two competing needs exist:
- Retaining an approved decision snapshot so workflows complete consistently.
- Rechecking current policy to block operations when rights/risks changed.

Choose based on action type and policy. You can require both a still-valid decision snapshot and a live safety check. Never treat old snapshots as permanent permits.

### 12.4. Expiry and Cancellation

Jobs need expiry, cancellation semantics, and expired-permission handling. Never leave requests pending indefinitely and execute days later under stale context.

### 12.5. Do Not Store Long-Lived User Tokens in Queues

Prefer decision references, short-lived delegated tokens, or workload identities. Never store bearer tokens long-term in queue messages, dead-letter queues, or logs.

## 13. Tokens, Audience, Scope, and Credential Lifecycle

Tokens are credentials carrying bounded authority.

### 13.1. Token Validation

The backend must verify per protocol:
- Issuer/trust domain.
- Signature/key rotation.
- Audience.
- Expiry/not-before.
- Subject/client identity.
- Required scopes/claims.
- Token type and intended use.

### 13.2. Audience Separation

A token issued for the portal API is not automatically valid for a cloud provider or Kubernetes API. Never forward tokens to other services unless audience/contract permits.

### 13.3. Minimal Scope

Delegated tokens or workload credentials should hold only needed action/resource scopes. Avoid project-wide admin tokens when an operation only creates resources inside one namespace.

### 13.4. Short-Lived Credentials

Use workload identity federation or short-lived tokens wherever supported. Avoid long-lived static keys in environment variables, ConfigMaps, or queue payloads.

### 13.5. Revocation and Caching

Tokens may not revoke instantaneously across every provider. Set risk-based TTLs/caches, verify revocation/authorization when required, and maintain mechanisms to disable identities during incidents.

### 13.6. Never Log Tokens

Audits may log safe token IDs/fingerprints for correlation, yet never raw bearer tokens, private keys, secrets, or credential payloads.

## 14. Resource Scope, Tenant Isolation, and Ownership

Authorization must bind to real resources and tenant boundaries.

### 14.1. Resolve Resources from Canonical Registries

For example, the client sends `serviceId`. The backend looks up:
- Service canonical ID.
- Owning team/tenant.
- Environment.
- Resource/project/namespace.
- Data classification.
- Lifecycle status.

Never trust a client sending both `serviceId` and `teamId` and assume the two match.

### 14.2. Immutable Tenant Binding Inside Jobs

Once the backend determines the resource's tenant, bind the tenant ID into integrity-protected job context. Workers must verify target resources belong to that tenant.

### 14.3. Cross-Tenant Negative Tests

A developer on Team A attempting to read/update/delete Team B's resource must be denied at both API and execution plane. Test object IDs, nested resources, and indirect references.

### 14.4. Ownership Transfers

When a service changes teams, determine:
- Effective timestamp.
- Pending requests.
- Whether prior approvals remain valid.
- Which permission bindings must change.
- Whether provider resource owners need updating.
- How audit history retains old/new mappings.

### 14.5. Namespace/Project Names Are Not Identities

Names can collide or change. Use canonical provider resource IDs and verified tenant mappings.

## 15. Permissions by Action and Risk

Never lump sensitive actions into a generic `manage` permission.

| Action | Guardrail Example |
| --- | --- |
| Read metadata | Team membership/resource visibility |
| Create dev resource | Approved profile, quota, owner |
| Update configuration | Resource ownership and allowed fields |
| Deploy | Environment, service ownership, policy checks |
| Bind identity | Least privilege, approved role set |
| Read secret | Explicit secret access policy, audit |
| Delete resource | Ownership, lifecycle, confirmation/approval |
| Change IAM/policy | Restricted admin role, independent review |
| Production change | Risk-based approval and verification |
| Break glass | Time-bound, reason, audit, post-review |

### 15.1. Separation of Duties

Requesters must not self-approve high-risk actions when policy demands independent approval. Workers must never grant permissions to their own workload identities.

### 15.2. Step-Up Authorization

For sensitive actions, require re-authentication, stronger approvals, or explicit confirmation. Define risk thresholds clearly.

### 15.3. Understandable Policy Reasons

Deny responses should carry reason codes and next actions without leaking policy internals or sensitive details—for example `RESOURCE_OUT_OF_TEAM_SCOPE` or `APPROVAL_REQUIRED`.

### 15.4. Do Not Make Support Roles Default Admins

Support needs diagnostic capability, not necessarily secret reads or production mutations. Use time-bounded delegated access with auditing.

## 16. Authorization Decisions and API Contracts

API contracts should make identity and resource context explicit.

Example request body containing only business data; backend extracts requester from authenticated context:

~~~json
{
  "serviceId": "svc-rentals-api",
  "environment": "development",
  "databaseProfile": "standard",
  "requestedAction": "provision"
}
~~~

Backend resolves owner/tenant from the registry, evaluates policy, and creates the job. Never accept `requesterRole`, `effectiveUser`, `tenantId`, or `isAdmin` from the client as authoritative.

Illustrative decision record:

~~~json
{
  "decisionId": "dec-7f3a",
  "decision": "allow",
  "subject": {
    "type": "user",
    "id": "usr-opaque-42"
  },
  "action": "database.provision",
  "resource": {
    "id": "svc-rentals-api",
    "tenantId": "team-rentals",
    "environment": "development"
  },
  "policy": {
    "id": "database-dev-standard",
    "version": "v4"
  },
  "constraints": {
    "profile": "standard",
    "maxTtlHours": 72
  },
  "expiresAt": "2026-12-01T10:00:00Z"
}
~~~

### 16.1. Allows Can Carry Constraints

Decisions can permit within scoped constraints: profile, namespace, quota, TTL, region, or required approvals. Workers must enforce constraints rather than reading a bare boolean `allow`.

### 16.2. Deny vs. Indeterminate

Distinguish:
- `Deny`: policy explicitly forbids.
- `Indeterminate`/`error`: unable to decide reliably (e.g., PDP unavailable).
- `Not applicable`: policy does not match; clear workflow rules required.

Never treat a PDP error as `allow`.

### 16.3. Idempotency and Replay

Requests/jobs require idempotency keys and valid state transitions. Completed or revoked jobs must never replay to repeat unauthorized side effects.

## 17. Caching, Revocation, and Time-of-Check/Time-of-Use

Permissions verified at one moment may no longer hold when the operation executes.

### 17.1. TOCTOU

Time-of-check/time-of-use happens when:
1. The portal verifies the developer has permission.
2. Permission is revoked or ownership changes.
3. A worker executing later still relies on the stale decision.

### 17.2. Risk-Based Cache TTLs

Read-only metadata can tolerate longer caching. Production deletes, secret access, or IAM mutations require high freshness/revalidation. Never share one TTL across all actions.

### 17.3. Event-Driven Invalidation

Role revocations, team membership shifts, owner transfers, and policy updates can emit invalidation events. Even so, event delivery can lag; sensitive operations still require execution-time checks.

### 17.4. Expiring Permission Snapshots

Where policies permit decision snapshots, record `issuedAt`, `expiresAt`, `policyVersion`, scope, and approval reference. Once expired, require reauthorization.

### 17.5. Race Conditions

Two concurrent requests can both pass checks before one deletes or transfers ownership. Use state transitions, optimistic concurrency/version checks, or appropriate resource lifecycle locks.

## 18. Synchronizing Portal Roles and Provider Permissions

### 18.1. Permission Mapping

Maintain an owned mapping:

| Portal Capability | Backend Action | Provider Permission |
| --- | --- | --- |
| Create dev database | `database.provision` | Create database in dev project/scope |
| Deploy service | `service.deploy` | Update workload in allowed namespace |
| Bind workload identity | `identity.bind` | Attach approved identity role |
| Read service logs | `observability.read` | Read telemetry in service scope |
| Delete production resource | `resource.delete` | Delete permission + independent approval |

### 18.2. Mappings Are Not One-to-One

One portal action may need several provider permissions. For instance, deploying needs reading artifacts, updating deployments, reading rollout status, and recording events. Specify exact minimal permissions.

### 18.3. Reviewing Permission Drift

Periodically compare desired policy against observed IAM/RBAC:
- Obsolete role grants.
- Unmanaged bindings.
- Wildcard permissions.
- Shared service accounts.
- Stale group memberships.
- Resource scopes broader than designed.

### 18.4. Do Not Check Only at Provisioning Time

Permissions can drift after resource creation. Check during deploys, rotations, updates, deletions, and policy/ownership changes.

## 19. Audit Trail: Tracing from Requester to Executor

Audits must answer:
- Who initiated?
- Who approved?
- Which policy drove the decision?
- Which identity executed?
- Which action on which resource?
- Which tenant/environment?
- When and via which correlation ID?
- What result did the provider return?
- Were there retries/replays or exceptions?

Example audit event:

~~~json
{
  "eventId": "audit-9001",
  "occurredAt": "2026-12-01T09:30:00Z",
  "requestId": "req-42",
  "jobId": "job-42",
  "correlationId": "corr-42",
  "requester": "usr-opaque-42",
  "approver": "group-platform-approvers",
  "executor": "workload-id-db-dev",
  "action": "database.provision",
  "resourceId": "db-rentals-dev-01",
  "tenantId": "team-rentals",
  "policyId": "database-dev-standard",
  "policyVersion": "v4",
  "decision": "allow",
  "executionResult": "success"
}
~~~

### 19.1. Audit Decisions and Executions Separately

A request may be authorized yet fail execution, or execution may retry. Log decision events and provider execution events separately, linked by request/job IDs.

### 19.2. Audit Integrity

Use appropriate storage, retention, and access controls to prevent unauthorized edits/deletes. Synchronize timestamps and record source identities.

### 19.3. Never Log Secrets

Never log raw tokens, private keys, passwords, connection strings, or secret values. Redact payloads that may contain sensitive fields.

### 19.4. Traces Do Not Replace Audits

Distributed traces aid latency/path debugging; audit records serve as security/governance evidence. Keep purposes and retention separate.

## 20. Observing and Alerting on Authorization Mismatches

Early detection signals include:

- Spikes in portal-allow / provider-deny events.
- Backend allows targeting resources outside the requester's tenant.
- Workers running with identities mismatched to the capability.
- Provider role grants showing wildcards or unusually broad scopes.
- Jobs executing after expiry/revocation.
- Catalog resource ownership diverging from providers.
- Successful requests missing requester attribution in audits.
- Increases in `403`, `401`, or `policy_indeterminate` rates.
- Portal reporting `completed` before provider verification.
- Sensitive actions lacking approval references.

### 20.1. Correlate by Request/Job

Dashboards should connect portal decisions, PDP responses, worker identities, and provider results. Viewing only portal HTTP statuses hides which stage rejected.

### 20.2. Alert by Severity and Action

A provider denial on a dev resource may indicate permission drift. A cross-tenant success or out-of-policy production IAM mutation is a far graver incident. Alerts must distinguish action/risk/scope.

### 20.3. Tracking Authorization Coverage

Measure the ratio of side-effect endpoints enforcing server-side policy and the ratio of execution events carrying complete requester/decision correlation. This measures control coverage, not absolute proof of policy correctness.

## 21. Investigating Incidents When Portal and Execution Plane Diverge

Investigation procedure:

1. Identify affected requests/jobs/resources.
2. Identify requester, approver, backend, and executor principals.
3. Collect policy decisions and policy versions.
4. Check canonical tenant/owner/resource scopes.
5. Inspect actual provider IAM/RBAC at incident time.
6. Check caches, token audience/expiry, and revocations.
7. Inspect job payloads, signatures, replays, and state transitions.
8. Determine which side effects completed.
9. Assess blast radius and similar requests.
10. Contain and revoke credentials/permissions if needed.
11. Reconcile resource/permission state.
12. Document timeline, root cause, and corrective actions.

### 21.1. Preserve Evidence

Retain audit logs, policy decisions, provider events, job metadata, and configuration versions. Never alter logs or delete jobs before collecting evidence per incident procedure.

### 21.2. Identify the Bypassed Authorization Boundary

Pinpoint which endpoints checked only UI/generic roles, which workers held broad permissions, or which stages skipped reauthorization. Avoid patching a single role mapping when the root cause is architectural.

### 21.3. Distinguish Legitimate Denials from Mismatches

When the portal allows and the provider denies, compare policy intent, provider permissions, and resource state. The backend might have admitted a valid request while the worker lacked required access; never auto-widen provider roles blindly.

## 22. Runbook: Portal Allows, Provider Denies

1. Confirm request ID, job ID, and target resource.
2. Check provider error code and failing stage.
3. Identify the executing workload identity.
4. Compare expected permissions against observed IAM/RBAC.
5. Confirm requester authorization and approval remain valid.
6. Check resource scope/tenant binding.
7. If legitimate permissions are missing, update via least-privilege change process.
8. If the request is no longer valid, deny/cancel the job.
9. Retry only if the operation is idempotent and state is reconciled.
10. Update portal status/reason code and surface next action.

Never grant wildcard/admin permissions just to make a request pass. Determine the minimal permission needed for the exact operation and scope.

## 23. Runbook: Portal Denies, Provider Identity Still Holds Access

This scenario can conceal a confused deputy.

1. Pause affected endpoints/workers capable of out-of-scope execution if needed.
2. Verify whether provider actions already occurred.
3. Check for direct requests, replays, and payload tampering.
4. Check whether backend authorization enforces object-level/tenant scope.
5. Inspect service account permissions and workloads sharing that identity.
6. Revoke/rotate credentials or narrow roles if ongoing abuse risk exists.
7. Search for other requests executed under the same principal.
8. Reconcile resources, IAM bindings, and audit records.
9. Fix enforcement at API/orchestrator/worker.
10. Run negative tests before reopening the capability.

If evidence shows unauthorized or cross-tenant access, follow your organization's incident response and notification policies.

## 24. End-to-End Authorization Testing

Do not test only UI buttons. Verify the full path from identity to provider.

### 24.1. Positive Tests

- Developer creates a resource within permitted scope.
- Owner updates their own team's service.
- Approver approves requests within authority.
- Worker executes jobs with valid, unexpired decisions.

### 24.2. Negative Tests

- Calling APIs directly when UI hides buttons.
- Swapping resource IDs to another team's resource.
- Spoofing team/tenant/role in payloads.
- Using tokens with wrong audience or expired timestamps.
- Replaying completed/cancelled jobs.
- Executing jobs after requester revocation.
- Using a worker identity for another capability.
- Performing production actions without approval.
- Accessing secrets with insufficient support roles.

### 24.3. Cross-Tenant Tests

Test read, create, update, delete, and indirect references across nested resources. Never test only one `GET` endpoint.

### 24.4. Revocation/TOCTOU Tests

Create a pending job, revoke membership or transfer ownership, then let the worker execute. Outcomes must follow defined policy rather than executing indefinitely on stale snapshots.

### 24.5. Provider Contract Tests

In a sandbox, verify the workload identity actually holds only required permissions and that the provider rejects out-of-scope operations. Verify live role bindings, not just policy files.

### 24.6. Audit Completeness Tests

Each test must verify requester, executor, action, resource, policy decision/version, timestamp, and correlation IDs—with zero secrets in logs.

## 25. Protecting Workflows with Policy-as-Code

Policy-as-code enables versioning, reviewing, and testing authorization decisions.

Illustrative pseudo-policy:

~~~text
allow database.provision when:
  requester is authenticated
  AND requester belongs to resource.owner_team
  AND resource.environment == "development"
  AND resource.profile in approved_profiles
  AND request.tenant_id == resource.owner_team
  AND quota_check == "pass"
  AND job.expires_at > now
  AND policy_decision is current
~~~

### 25.1. Policies Need Trusted Inputs

`resource.owner_team`, `environment`, `risk_class`, and membership must resolve from trusted sources—never client-supplied values.

### 25.2. Unit Testing Policies

Test allow/deny across:
- Valid/invalid roles.
- Right/wrong owners.
- Dev/prod.
- Quota pass/fail.
- Approval present/absent.
- Expired jobs.
- Unknown resources.
- Cross-tenant requests.

### 25.3. Policy Reviews

Policy changes need owners, reviewers, versions, effective dates, tests, and rollout plans. Apply separation of duties for production/privilege changes.

### 25.4. Policy Decision Explanations

Return understandable reason codes without exposing internal details that aid bypassing. For example, show "You do not have permission to manage this service; contact the team owner" rather than the raw policy expression.

## 26. Designing Permissions by Capability and Blast Radius

A worker should hold only enough permissions for its specific operation.

### 26.1. Separate Workload Identities

Examples:
- `idp-db-dev-provisioner`.
- `idp-service-deployer`.
- `idp-catalog-sync`.
- `idp-secret-binding-worker`.

Never let one identity administer every resource.

### 26.2. Separate Environments

Development, staging, and production have distinct trust boundaries. Use separate identities/roles and accounts/projects/namespaces wherever architecture supports.

### 26.3. Resource-Level Scoping

Prefer specific namespaces/projects/resource groups over org-wide wildcards. Apply label/attribute constraints where supported by providers.

### 26.4. Time and Volume Limits

Limit:
- Job expiry.
- Resource TTL.
- Quotas.
- Concurrent operations.
- Rate limits.
- Approval validity.

Limits shrink blast radius when requests or credentials are abused.

### 26.5. Break-Glass

Emergency access needs:
- Dedicated principal.
- Strong authentication.
- Reason/ticket.
- Time limit.
- Alerts.
- Audits.
- Post-incident review.
- Credential revocation/rotation.

Never turn break-glass into a routine shortcut around workflows.

## 27. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Hiding buttons suffices for security | Direct API bypass | Server-side authorization |
| Admin-level service accounts | Confused deputy/blast radius | Capability-scoped workload identities |
| Generic `Developer` role | Missing object/tenant scope | Subject + action + resource + context |
| Trusting `teamId` from client | Cross-tenant access | Resolve canonical ownership |
| Portal allow guarantees execution | False success | Provider verification |
| Worker unaware of requester | Lost audit/auth context | Signed jobs/decision references |
| Storing user tokens in queues | Credential exposure | Short-lived delegation/references |
| Overly long permission caches | Revocations take too long | Risk-based TTL/revalidation |
| PDP errors fail-open to allow | Fail-open exposure | Fail closed on sensitive actions |
| One identity for all workers | Massive blast radius | Separate identities/scopes |
| Approver equals requester | Separation-of-duties failure | Independent approver |
| Missing replay checks | Duplicate/unauthorized side effects | Idempotency and state validation |
| Auditing only service accounts | Cannot trace requesters | End-to-end audit correlation |
| Unreconciled policy drift | Portal/provider permissions diverge | Desired/observed permission reconciliation |
| Skipping cross-tenant tests | IDOR ships to production | Negative tests across every action |
| Unversioned role mappings | Unable to explain historical decisions | Policy/version/effective dates |
| Broad support permissions | Privilege misuse | Time-bound delegated access |
| Treating owner metadata as ACL | Ownership confused with permissions | Separate ownership from authorization |
| Blind retries on provider deny | Spawns side effects or hides policy bugs | Classify errors and reconcile state |
| Non-expiring break-glass | Emergency privileges persist forever | Time-bound access and reviews |

## 28. Hands-On Exercise: Portal Permits Wrong-Namespace Deploy in Rental App

**Context:** Rental App has an IDP portal allowing developers to deploy services into their team's development namespace. The portal backend dispatches jobs to a deployment worker. The worker runs with a Kubernetes service account granted edit access across multiple namespaces to serve multiple teams.

A developer on `team-rentals` submits a deploy request for `svc-rentals-api`. The request payload includes `namespace=team-payments-prod`. The portal UI forbids picking that namespace, yet the backend API checks only the `Developer` role without checking service and namespace ownership. The worker executes using its edit service account, and deployment succeeds.

Available audit data:
- Requester: user in `team-rentals`.
- Executor: `idp-deploy-worker`.
- Resource: `svc-rentals-api`.
- Namespace in payload: `team-payments-prod`.
- Policy decision: recorded only `allow`, with no policy version or tenant scope.
- Provider result: deployment success.

### 28.1. Task A — Identify the Flaws

1. Which authorization boundaries were bypassed?
2. Why did the UI restriction fail to stop the request?
3. What risk does the worker's service account introduce?
4. Which resource attributes must be resolved from trusted sources?
5. Can cross-tenant action be confirmed from current audits alone?

### 28.2. Task B — Containment

1. Locate other requests run by the same executor.
2. Identify affected namespaces/services.
3. Inspect provider audits and deployment history.
4. Verify whether secrets, configs, or workload identities changed.
5. Audit service account permissions across all namespaces.
6. Preserve evidence and correlation IDs.

### 28.3. Task C — Remediation

1. Pause affected workers or endpoints.
2. Scope down service account permissions per namespace/capability.
3. Add object-level authorization for the service and target namespace.
4. Bind tenant/resource scope into signed jobs.
5. Reauthorize when the worker executes.
6. Log requester, approver, executor, policy version, and provider result.
7. Run cross-tenant negative tests before reopening.

### 28.4. Task D — Prevention

1. Design permission mappings for dev/staging/prod.
2. Define the ownership source of truth.
3. Write policy tests for namespace mismatches.
4. Design alerts for cross-tenant deployments.
5. Build reconciliation between desired roles and observed RBAC.
6. Write runbooks for portal-allow/provider-deny and portal-deny/provider-allow.

### 28.5. Guided Answers

- Core flaw: the backend checked only a generic role, failing to verify whether the requester was authorized to deploy that service into that target namespace. The worker used an overly broad service account, creating a confused deputy.
- UI restrictions affect only the UI; direct API calls still send altered payloads.
- The backend must resolve service owner, tenant, and approved deployment targets from a trusted catalog/registry; never trust client-supplied namespaces.
- Current audits distinguish requester and executor, yet omit policy version/tenant scope and therefore cannot fully explain why the request was allowed. Cross-check provider audits and canonical ownership.
- Remediation: disable the path/worker per risk, narrow RBAC, assess blast radius, reconcile the deployment, add backend/worker enforcement, and run negative tests.
- Policy should bind `service.owner_team == requester.team` and `target.namespace == approved_namespace(service, environment)` alongside approval/risk conditions.
- Alert when requester tenant differs from resource tenant or when worker actions fall outside approved scope.
- Never fix only the UI or add a frontend check; enforce end-to-end down to the execution plane.

## 29. Operations and Prevention Checklist for Authorization Mismatch

- [ ] Authentication, authorization, UI visibility, and execution permission are distinguished.
- [ ] Every side-effect API enforces server-side authorization.
- [ ] Authorization checks subject, action, resource, and context.
- [ ] Object-level and tenant-level access are enforced.
- [ ] Role/team/owner/environment resolve from trusted sources.
- [ ] Requester, approver, backend, worker, and workload identity are distinguished.
- [ ] Service accounts never inherit broad admin privileges.
- [ ] Workload identities are split by capability/environment.
- [ ] Delegation/token audience/scope/expiry follow clear contracts.
- [ ] Async jobs enforce integrity protection, expiry, and idempotency.
- [ ] Re-authorization runs at sensitive stages.
- [ ] Cache/revocation/ownership transfer semantics are explicit.
- [ ] PDP/PEP enforce deny-by-default and safe failure modes.
- [ ] Provider IAM/RBAC acts as final enforcement.
- [ ] Desired/observed permissions are reconciled.
- [ ] Approvals are separated from requesters when required by policy.
- [ ] Audits link requester, approver, executor, action, resource, and policy version.
- [ ] Logs contain no raw tokens, secrets, or sensitive payloads.
- [ ] Alerts exist for cross-tenant actions, overprivileged identities, and policy drift.
- [ ] Positive, negative, direct-API, replay, and revocation tests exist.
- [ ] Provider contract tests run in a sandbox.
- [ ] Runbooks exist for both portal-allow/provider-deny and portal-deny/provider-allow.
- [ ] Break-glass includes expiry, reason, audit, and reviews.
- [ ] Ownership metadata is never misused as administrative ACLs.
- [ ] Portal status reports `completed` only after the execution plane verifies outcomes.
- [ ] Note: readback/verification does not replace end-to-end authorization architecture or academic QA.

## 30. Summary

**Portal permissions mismatching actual execution-plane permissions** is a flaw causing both security incidents and poor self-service UX. A portal might hide buttons while APIs accept direct calls; the backend might admit requests while workers lack provider rights; or workers might hold overly broad permissions and perform actions requesters are barred from requesting. Therefore, authentication, authorization, UI visibility, and execution permissions must be kept distinct.

Every decision must tie to trusted subject, action, resource, and context. Requester, approver, and executor are distinct principals; a service account's rights never stand in for user rights. In asynchronous workflows, jobs must carry integrity-protected requester/tenant/action/approval context, expiry, and policy references; workers must validate eligibility and permissions at execution time. Provider IAM/RBAC remains the final enforcement layer.

Prevention demands least privilege, capability-scoped workload identities, source-of-truth ownership/tenant mappings, policy-as-code, reconciliation between desired and observed permissions, end-to-end auditing, and negative testing. When mismatches occur, assess side effects and blast radius, revoke necessary access, reconcile resources, and fix enforcement across the entire workflow. Never cure an authorization failure by handing a service account broader permissions.

When the service catalog provides trustworthy ownership, the portal displays context-appropriate actions, backend and workers enforce one policy contract, and the execution plane verifies permissions at the target resource, **an Internal Developer Platform can deliver safe, traceable, and consistent self-service from developer action to actual system execution**.
