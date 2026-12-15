# Building an Endpoint Authorization Matrix: Mapping Permissions for APIs and Functions

An **endpoint authorization matrix** is a table describing which actor is permitted to perform which action on which resource through each endpoint or operation. The table links routes, HTTP methods, authentication requirements, roles/permissions, object scopes, field restrictions, business conditions, and expected outcomes. It helps development and security teams see granted permissions, uncover endpoints missing checks, spot discrepancies between design and code, and generate repeatable test cases.

An API may authenticate users correctly yet still permit access to the wrong object. For example, a support agent authorized to view tickets might alter an ID in the URL to read another tenant's ticket. An admin endpoint may be hidden from the UI yet remain directly reachable. A `GET` route may be properly guarded while an export or bulk action route enforces a broader policy. An authorization matrix forces inspection of each operation and resource scope rather than checking a single application-wide role.

A matrix is not a simple role list. An authorization decision often depends on actor, action, resource, tenant/owner, state, purpose, environment, and time. The table must capture those conditions clearly enough for reviewers to understand why a request is allowed or denied, and for testers to verify actual behavior.

## Why Build an Endpoint Authorization Matrix?

The matrix establishes a structured reference for:

- Designing permissions prior to endpoint implementation.
- Reviewing new APIs or changes to methods, paths, payloads, and responses.
- Identifying unowned endpoints or endpoints lacking clear policies.
- Detecting BOLA/IDOR, broken function-level authorization, and cross-tenant access.
- Identifying sensitive fields requiring dedicated controls.
- Creating positive/negative tests for every actor and resource scope.
- Verifying consistency across gateways, backends, workers, and databases.
- Supporting audits, incident response, and access reviews.
- Assessing blast radius when roles or permissions change.

Without a matrix, permissions are often scattered across code, API docs, frontend logic, IAM, and tickets. These descriptions frequently drift apart or overlook rarely invoked endpoints.

## Authorization Layers to Record in the Matrix

| Layer | Question | Example |
|---|---|---|
| Authentication | Who is the actor and have they been verified? | Session, OAuth/OIDC token, workload identity |
| Endpoint/function | Is the actor allowed to invoke this operation? | Only Support Agents may assign tickets |
| Object-level | Does the actor have rights on the specific resource? | Ticket belongs to the assigned tenant and team |
| Field-level | Which fields may the actor read or modify? | Agents cannot modify `tenant_id` or `billing_state` |
| Tenant/ownership | Which tenant/owner owns the resource? | Tenant context derived from server-side membership |
| Workflow/state | Does the current state permit the action? | Only approvers may approve a `pending` invoice |
| Contextual | What additional conditions apply? | Purpose, ticket, time window, device posture |
| Service-to-service | Which workload is permitted to invoke the operation? | Billing worker may read invoices, not grant roles |

Endpoint permissions do not replace object-level authorization. Having permission to call an endpoint does not mean a user may operate on every ID supplied in a request.

## Defining Endpoint Scope

A matrix is only useful when the operation list is comprehensive. Do not pull routes solely from the frontend or OpenAPI; uncover internal endpoints, admin routes, webhooks, GraphQL, gRPC, batch processes, scheduled jobs, and workers.

### Discovery Sources

- OpenAPI/Swagger and API gateway route configurations.
- Backend routers/controllers and middleware.
- GraphQL schemas, resolvers, and directives.
- gRPC service/method definitions.
- Webhook receivers and callback handlers.
- Queue consumers and scheduled jobs.
- Admin consoles, internal tools, and support APIs.
- Service-to-service clients and integrations.
- Access logs, traces, and runtime route telemetry.
- Legacy API versions or endpoints undergoing deprecation.

### Normalizing Endpoint Identity

Each row should represent a concrete operation, typically method + path + action. If one route supports multiple actions or differing permissions by payload, split into separate rows or specify explicit conditions.

Example:

| Endpoint ID | Method | Path/Operation | Action |
|---|---|---|---|
| API-001 | GET | `/v1/tickets` | List |
| API-002 | GET | `/v1/tickets/{ticketId}` | Read |
| API-003 | POST | `/v1/tickets` | Create |
| API-004 | PATCH | `/v1/tickets/{ticketId}` | Update |
| API-005 | POST | `/v1/tickets/{ticketId}/assign` | Assign |
| API-006 | POST | `/v1/tickets/export` | Export |

Do not merge `GET` and `DELETE` on the same path into one row if permissions differ. Do not merge admin actions with read operations merely because they share a resource.

## Identifying Actors and Roles

An actor is the principal executing a request. Actors may be users, employees, admins, partners, service accounts, workload identities, or delegated actors.

Sample actors in a matrix might include:

- Anonymous: unauthenticated.
- Customer User: user belonging to a tenant.
- Tenant Admin: administrator within their own tenant.
- Support Agent: assigned support staff.
- Support Manager: manager of a support team.
- Platform Admin: platform administrator with special privileges.
- Service Account: workload calling APIs with its own identity.
- External Partner: partner with a scoped integration.

Do not assume roles equal permissions. Roles group privileges; permissions and scopes dictate concrete actions. A Support Agent may view assigned tickets without being allowed to export all tickets. A Tenant Admin may manage users inside their tenant without accessing other tenants.

### Recording Actor Conditions

For each actor, document:

- Identity source and authentication strength.
- Tenant/organization membership.
- Granted roles/permissions.
- Delegation and expiration.
- Device/network conditions, if any.
- Service identity and audience for workloads.
- Active, suspended, or revoked status.

Never trust roles or tenant IDs from the request body as the source of truth. The backend must verify actor context from the identity provider or server-side mappings.

## Defining Resources, Actions, and Scopes

Each endpoint authorization row must identify the resource the actor operates on.

Resources may include:

- Tenant, organization, or project.
- Ticket, invoice, order, account, or document.
- User, group, role, or permission.
- File, object, report, or export job.
- API key, webhook, or integration.
- Database record or business transaction.

### Common Scopes

- **Own:** actor owns the resource.
- **Assigned:** resource is assigned to the actor/team.
- **Tenant:** resource belongs to a tenant of which the actor is a member.
- **Organization:** resource resides in a managed organization.
- **Project:** resource belongs to an authorized project.
- **Global:** privilege applies system-wide, usually requiring special approval.
- **Delegated:** actor acts on behalf of another principal under a bounded grant.

Scope must be verified against the actual resource. Never rely on IDs in the URL or payload to infer ownership.

## Endpoint Authorization Matrix Structure

A practical matrix should include these columns:

| Column | Meaning |
|---|---|
| Endpoint ID | Stable identifier |
| Method/operation | HTTP method, GraphQL operation, or RPC method |
| Path | Route or operation name |
| Resource | Type of object accessed |
| Action | Read, create, update, delete, approve, export, assign |
| Actor | User, role, service identity, or partner |
| Authentication | Required/optional and identity type |
| Permission | Required permission/policy |
| Object scope | Own, assigned, tenant, project, or global |
| Field scope | Fields readable/editable/hidden |
| Conditions | State, purpose, approval, time, environment |
| Expected decision | Allow, deny, or conditional |
| Enforcement point | Gateway, service, policy engine, DB/RLS, or worker |
| Negative cases | Cross-tenant, wrong owner, revoked role, invalid state |
| Evidence | Policy, code, test, log, or config reference |
| Owner/review | Team, reviewer, and verification date |

If the table becomes too wide, split actor matrix, field matrix, and test matrix into linked sheets/documents keyed by Endpoint ID. Never sever the relationship among endpoint, actor, resource, and decision.

## Decision Conventions

To avoid differing interpretations, standardize values:

- **ALLOW:** actor is permitted to execute the action within the recorded scope.
- **DENY:** actor is prohibited from executing the action.
- **CONDITIONAL:** allowed only when specific conditions are satisfied.
- **N/A:** authorization layer does not apply; rationale must be recorded.
- **UNKNOWN:** lacking evidence or undefined owner/policy.

Never leave a cell blank in place of `DENY`. Blank cells can be misread as unreviewed or overlooked. `UNKNOWN` is a finding requiring an owner and deadline.

## Example Matrix for a Ticketing SaaS

Assume the system has actors: Customer User, Tenant Admin, Support Agent, Support Manager, and Platform Admin. The primary resource is a ticket inside a tenant. The table below is illustrative; real policies must follow approved business rules and access control models.

| Endpoint | Customer User | Tenant Admin | Support Agent | Support Manager | Platform Admin |
|---|---|---|---|---|---|
| `GET /v1/tickets` | ALLOW: own/tenant policy | ALLOW: tenant | ALLOW: assigned scope | ALLOW: team scope | CONDITIONAL: audited support purpose |
| `GET /v1/tickets/{id}` | ALLOW: own/tenant | ALLOW: tenant | ALLOW: assigned | ALLOW: team | CONDITIONAL: break-glass/audit |
| `POST /v1/tickets` | ALLOW: own tenant | ALLOW: tenant | ALLOW: support intake | ALLOW: support intake | DENY by default |
| `PATCH /v1/tickets/{id}` | CONDITIONAL: customer fields | CONDITIONAL: tenant fields | CONDITIONAL: support fields | CONDITIONAL: team fields | CONDITIONAL: audited |
| `POST /v1/tickets/{id}/assign` | DENY | DENY | CONDITIONAL: within team | ALLOW: team | CONDITIONAL: audited |
| `DELETE /v1/tickets/{id}` | DENY | CONDITIONAL: tenant policy | DENY | CONDITIONAL: approved workflow | CONDITIONAL: break-glass |
| `POST /v1/tickets/export` | DENY | CONDITIONAL: tenant scope | CONDITIONAL: assigned scope | CONDITIONAL: team scope | CONDITIONAL: approved purpose |
| `GET /v1/admin/audit` | DENY | CONDITIONAL: tenant audit | DENY | CONDITIONAL: team audit | ALLOW: platform audit |

This matrix captures operation-level decisions. Every `ALLOW` or `CONDITIONAL` still requires object scope, field scope, state conditions, and tests. For instance, a Customer User must not read another user's ticket in the same tenant if policy restricts access to `own`; a Tenant Admin may view within their tenant but never across tenants.

## Field-Level Authorization Matrix

An update endpoint may be permitted yet restrict which fields can be modified. Record field policies separately:

| Field | Customer User | Tenant Admin | Support Agent | Support Manager |
|---|---|---|---|---|
| `subject` | ALLOW: own ticket | ALLOW: tenant | ALLOW: assigned | ALLOW: team |
| `description` | ALLOW: own ticket | ALLOW: tenant | ALLOW: assigned | ALLOW: team |
| `status` | CONDITIONAL: reopen policy | CONDITIONAL: tenant workflow | CONDITIONAL: allowed transitions | CONDITIONAL: team workflow |
| `assigned_team_id` | DENY | CONDITIONAL: tenant routing | DENY | CONDITIONAL: own team |
| `tenant_id` | DENY | DENY | DENY | DENY |
| `internal_note` | DENY | DENY | ALLOW: assigned | ALLOW: team |
| `priority` | CONDITIONAL: request only | CONDITIONAL: tenant policy | CONDITIONAL: assigned | ALLOW: team |
| `approval_state` | DENY | DENY | DENY | CONDITIONAL: separate approver |

Never bind request payloads directly to database entities. Use DTOs/field allowlists, enforce per-field authorization, and validate state transitions. Fields such as `tenant_id`, `owner_id`, `role`, `approval_state`, and audit metadata generally require strict server-side control.

## Detailed Endpoint Record Examples

### GET /v1/tickets/{ticketId}

| Attribute | Decision |
|---|---|
| Resource | Ticket |
| Action | Read |
| Authentication | Required |
| Customer User | Allow if ticket belongs to user or tenant per policy |
| Tenant Admin | Allow within verified tenant |
| Support Agent | Allow if assigned or holding support grant |
| Support Manager | Allow within team scope |
| Platform Admin | Conditional with purpose, approval, and audit |
| Object scope | Owner/tenant/assignment |
| Field scope | Internal notes and security metadata hidden from customers |
| Enforcement | Service policy and tenant-scoped query |
| Negative tests | Cross-tenant ID, unassigned ticket, suspended user, revoked role |
| Evidence | Policy version, test ID, audit reference |

### PATCH /v1/tickets/{ticketId}

| Attribute | Decision |
|---|---|
| Resource | Ticket |
| Action | Update |
| Authentication | Required |
| Customer User | Customer-editable fields and own scope only |
| Tenant Admin | Permitted tenant-admin fields |
| Support Agent | Permitted support fields on assigned tickets |
| Support Manager | Team-scope and assignment fields per policy |
| Platform Admin | Conditional, does not bypass workflow by default |
| Object scope | Verify tenant/owner/assignment at update time |
| Field scope | Allowlist per actor |
| State condition | Validate transitions and version |
| Enforcement | Service policy, conditional update, and transaction |
| Negative tests | Mass assignment, cross-tenant, stale version, invalid state |
| Evidence | Policy, code review, test, and DB audit |

## Endpoint Authorization Matrix for Service Identities

Humans are not the only principals needing a matrix. Service accounts and workload identities often hold broad privileges and run automatically.

| Service Identity | Operation | Resource Scope | Decision | Conditions |
|---|---|---|---|---|
| `ticket-api` | Read ticket | Tenant-scoped DB rows | ALLOW | Verified user context and policy |
| `notification-worker` | Read notification payload | Queued job assignment | ALLOW | Message integrity and tenant binding |
| `notification-worker` | Update ticket status | Business ticket | DENY | Outside worker responsibilities |
| `export-worker` | Read export rows | Job scope and tenant | CONDITIONAL | Re-authorize, field filter, and approval |
| `audit-collector` | Read audit stream | Audit event stream | ALLOW | Read-only, retention policy |
| `ci-deployer` | Deploy artifact | Approved environment | CONDITIONAL | Protected workflow, provenance, and approval |

Service identities must not share tokens or roles simply because services belong to the same team. Every principal needs operation- and resource-level scoping.

## Identifying Gaps in the Matrix

Warning signs warranting investigation:

- Endpoint missing a row or owner.
- New method unreviewed.
- Public route lacking documented authentication requirements.
- Only role-level decisions present, missing object scope.
- Missing field-level rules for updates/exports.
- Role granted global allow without justification.
- Service account holding broad admin permissions.
- GraphQL resolver or RPC method lacking mapping.
- Worker executing jobs without re-authorizing.
- Webhook trusting payloads without verifying the sender.
- Deprecated endpoint still reachable.
- Matrix states `ALLOW` while tests or code behave differently.
- Matrix states `DENY` while an alternate route still executes the action.

### Finding Unlisted Endpoints

Reconcile multiple sources:

1. OpenAPI/gateway routes.
2. Backend routers and controllers.
3. GraphQL schemas/resolvers and gRPC services.
4. Webhooks, queue consumers, and scheduled jobs.
5. Admin tools and internal APIs.
6. Runtime access logs and traces.
7. Legacy API versions and deprecation records.

Discrepancies between sources are findings that require explanation. Runtime logs may miss rarely invoked or incident-only endpoints; source code may contain undeployed routes. The matrix should capture deployment scope and status.

## From Matrix to Test Plan

Every row should have positive and negative tests. Negative tests are especially critical because authorization flaws often surface only when an actor holds general privileges but lacks rights to a specific resource.

### Test Dimensions

- Authentication: anonymous, expired token, invalid issuer/audience.
- Role: valid role, missing role, revoked role.
- Object: own, assigned, other owner, missing resource.
- Tenant: same tenant, other tenant, multi-tenant actor.
- Action: read, create, update, delete, approve, export.
- Field: allowed field, protected field, unknown field.
- State: valid transition, invalid transition, stale version.
- Context: purpose, approval, expiry, environment.
- Method: `GET`, `POST`, `PATCH`, `DELETE`, and method overrides.
- Async: enqueue, worker execution, retries, and revoked permissions.

### Illustrative Test Matrix

| Test ID | Actor | Request | Condition | Expected Result |
|---|---|---|---|---|
| AUTH-001 | Customer User | Read own ticket | Same tenant | ALLOW |
| AUTH-002 | Customer User | Read another user's ticket | Same tenant | DENY if policy is own-only |
| AUTH-003 | Customer User | Read ticket in another tenant | Cross-tenant | DENY, leak no metadata |
| AUTH-004 | Support Agent | Update assigned ticket | Allowed field | ALLOW |
| AUTH-005 | Support Agent | Update unassigned ticket | Same team, different assignee | DENY |
| AUTH-006 | Support Agent | Set `tenant_id` | Mass assignment | DENY |
| AUTH-007 | Tenant Admin | Export tenant data | Approved scope | CONDITIONAL/ALLOW per policy |
| AUTH-008 | Service worker | Execute stale job | Actor grant revoked | Re-authorize and DENY |
| AUTH-009 | Anonymous | Call admin endpoint | No identity | DENY |
| AUTH-010 | Platform Admin | Read sensitive audit | No purpose/approval | DENY |

Responses may mask differences between non-existent resources and unauthorized resources to prevent enumeration. Tests must verify responses, side effects, audits, and returned data.

## OpenAPI and Policy Annotation Example

OpenAPI can describe operation-level authentication and permissions. However, object-level authorization typically requires service-layer policies or organization-defined extension metadata.

~~~yaml
paths:
  /v1/tickets/{ticketId}:
    get:
      operationId: getTicket
      security:
        - bearerAuth: []
      x-authorization:
        action: ticket.read
        resource: ticket
        scope:
          - own
          - tenant
          - assigned
        fieldPolicy: ticket.read.v3
    patch:
      operationId: updateTicket
      security:
        - bearerAuth: []
      x-authorization:
        action: ticket.update
        resource: ticket
        scope:
          - own
          - tenant
          - assigned
        fieldPolicy: ticket.update.v5
~~~

The `x-authorization` extension is illustrative metadata, not an OpenAPI authorization standard. Tooling must validate or map it to policy enforcement; adding annotations without runtime enforcement creates a false sense of security.

### Policy Decision Pseudocode

~~~text
authorize(actor, action, resource, context):
    require actor is authenticated
    require actor is active
    require action is allowed for actor permissions
    require resource is resolved from trusted storage
    require actor scope matches resource tenant/owner/assignment
    require resource state allows action
    require requested fields are in actor field allowlist
    require contextual approval is valid when required
    return ALLOW
~~~

This pseudocode illustrates a general check sequence. Real policies must address deny precedence, delegation, separation of duties, time-bound grants, service identities, and failure modes when the policy engine is unavailable. For sensitive data, never fail open when policy evaluation fails.

## Endpoint Authorization Matrix for GraphQL and gRPC

GraphQL uses a single HTTP endpoint for many queries, mutations, fields, and resolvers. The matrix must list operations and resource actions, not merely `POST /graphql`.

For GraphQL:

- List queries, mutations, subscriptions, and sensitive resolvers.
- Verify object-level authorization at resolver/service layers.
- Check whether nested fields can traverse to unauthorized resources.
- Control introspection by environment and policy.
- Bound query depth, complexity, and batching.
- Check whether aliases/batching can bypass rate limits or authorization.

For gRPC:

- List services/methods and message fields.
- Document identity/mTLS and authorization interceptors.
- Verify resource scope inside service handlers.
- Inspect streaming methods, metadata, and cancellation.
- Record permissions per RPC method, not only service-level roles.

## Webhooks, Queues, and Background Jobs

Some operations lack direct user-facing HTTP endpoints yet remain system entry points.

### Webhooks

- Verify sender identity, signature, timestamp, and replay protection.
- Restrict event types and resource scopes.
- Never trust tenant/owner fields in payloads without verification.
- Map webhook endpoints to actors/partners and permissions.

### Queue Consumers

- Verify producer/queue ACLs.
- Validate schemas and message integrity.
- Verify tenant binding and job owner.
- Re-authorize at execution time if privileges or resource state may have changed.
- Enforce idempotency and per-item auditing.

### Scheduled Jobs

- Document service identity and trigger.
- Define the resource scope processed.
- Check read/write privileges and purpose.
- Maintain owner, schedule, approval, and run evidence.

## Designing the Endpoint Authorization Inventory

| Field | Content |
|---|---|
| Endpoint ID | Stable operation ID |
| API version | Version and deployment status |
| Method/operation | HTTP, GraphQL, RPC, webhook, or job |
| Path/name | Route or operation name |
| Resource/action | Specific object and action |
| Actor types | Anonymous, user, admin, partner, service |
| Authentication | Issuer, audience, session, or workload identity |
| Permission | Role/permission/policy name and version |
| Object scope | Own, assigned, tenant, project, global |
| Field scope | Allowlist/masking for requests and responses |
| Conditions | State, purpose, approval, expiry, environment |
| Enforcement | Gateway, service, policy engine, DB/RLS, worker |
| Expected decision | Allow, deny, conditional, or unknown |
| Negative tests | BOLA, cross-tenant, stale grant, mass assignment |
| Evidence | Code, config, test, audit, and trace |
| Owner | Responsible team |
| Review | Reviewer, last verified, and next review |

Do not store tokens or sensitive data in the matrix. Use references to controlled policy and evidence stores.

## Process for Discovering and Building an Endpoint Authorization Matrix

### 1. Collect Endpoints and Operations

Reconcile OpenAPI, routers, GraphQL, gRPC, webhooks, queues, jobs, admin tools, and runtime logs. Normalize method/path/operation IDs and versions.

### 2. Identify Actors and Authentication

List users, roles, partners, service identities, and anonymous access. Record issuer, audience, session, MFA, or workload identity.

### 3. Identify Resources and Actions

For each operation, identify the read/modified/deleted resource, action, and data class. Split operations if one route enforces differing permissions.

### 4. Record Object, Field, and Contextual Scopes

Determine own/assigned/tenant/project/global scopes, field allowlists, state transitions, approvals, purposes, and expirations.

### 5. Verify Enforcement Points

Inspect gateway/service/policy/DB/worker configs. Distinguish actual enforcement points from UI-only restrictions or metadata.

### 6. Record Decisions and Test Cases

Mark `ALLOW`, `DENY`, `CONDITIONAL`, or `UNKNOWN`. Build positive/negative tests covering actor, object, tenant, field, state, and async contexts.

### 7. Review Gaps and Prioritize

Spot endpoints missing owners, object scopes, field policies, tests, or evidence. Prioritize admin, export, cross-tenant, batch, and service identity operations.

### 8. Maintain the Matrix

Store versions, evidence, owners, and review dates. Update whenever routes, methods, roles, resources, fields, workers, or policies change.

## Prioritizing Risk from the Matrix

| Level | Indicators | Action |
|---|---|---|
| Critical | Endpoint permits cross-tenant read/write, privilege escalation, or unauthenticated admin actions | Block/restrict operation per incident process, investigate side effects, fix policy |
| High | Missing object-level/field-level authorization, broad exports, or workers lacking re-authorization | Add enforcement, tenant scoping, tests, and auditing |
| Medium | Incomplete matrix, unclear policy version, or tests missing certain actors | Add owner/evidence and complete tests |
| Low | Complete matrix, verified enforcement and negative tests | Maintain review per change lifecycle |

Prioritize based on data class, impact, exposure, actor privilege, and exploitability. A rarely used endpoint able to export an entire tenant may be more critical than a public endpoint serving public data.

## Testing and Post-Remediation Verification

Testing must prove the matrix matches runtime behavior:

- Every in-scope endpoint/operation has a row and owner.
- Method/path/operation IDs match actual deployments.
- Anonymous, user, admin, partner, and service identities are distinguished.
- Authentication failures are rejected.
- Object scope and tenant boundaries are enforced on the backend.
- Field allowlists prevent mass assignment and data disclosure.
- State transitions and contextual approvals are checked.
- Cross-tenant and wrong-owner negative tests pass.
- GraphQL resolvers/gRPC methods enforce appropriate per-operation policies.
- Webhooks/queues/workers verify senders, scopes, and replays.
- Async jobs re-authorize when required.
- Responses disclose no unauthorized metadata.
- Audit logs record actor, action, resource, result, and policy version.
- Matrix and tests stay aligned with API versions.

Use simulated tenants, test actors, and synthetic data. Never attempt to access customer data or execute destructive actions in production outside approved scope.

## Maintaining the Endpoint Authorization Matrix Across the Lifecycle

Re-review when:

- Adding endpoints, methods, GraphQL operations, or RPC methods.
- Adding fields to requests/responses.
- Changing roles, permissions, delegation, or identity providers.
- Changing tenant/ownership models or resource relationships.
- Adding export, batch, admin, or support actions.
- Offloading processing to queues/workers.
- Changing policy engines, gateways, database RLS, or service meshes.
- Changing API versions, route aliases, or deprecations.
- Discovering BOLA, IDOR, privilege escalation, or data leak findings.

Useful metrics:

- Percentage of endpoints with owners and policy versions.
- Percentage of operations with object-level authorization.
- Percentage of updates with field-level policies.
- Count of `UNKNOWN` endpoints or endpoints lacking tests.
- Count of cross-tenant findings and remediation times.
- Percentage of service identities with reviewed scopes.
- Percentage of matrices updated following API changes.
- Count of legacy routes still reachable post-deprecation.

Do not measure quality solely by row count. The matrix must reflect actual operations, scopes, enforcement, and verifiable evidence.

## Common Misconceptions

- **Being logged in grants access to every endpoint.** Authentication does not replace authorization.
- **Role checks at the gateway suffice.** Backends must still enforce object, field, and state checks.
- **Hiding a UI button protects the endpoint.** Attackers can invoke APIs directly.
- **One route needs only one permission.** Methods/actions and resource scopes may differ.
- **Tenant ID in the URL determines authorization.** Backends must verify membership and resource tenant.
- **Admins can bypass every policy.** Admin actions still require purpose, approval, auditing, and separation of duties.
- **Service accounts are internal and therefore trusted.** Workload identities require dedicated scopes and authorization.
- **GraphQL has one endpoint so the matrix needs one row.** Queries, mutations, resolvers, and fields can have distinct permissions.
- **Queues are not endpoints so they need no authorization.** Producers, consumers, and jobs all constitute trust boundaries.
- **Writing ALLOW in the matrix means it is enforced.** Code/config/runtime evidence and negative tests are required.
- **Zero test failures means the policy is right.** Tests may omit actor, object, or tenant scenarios.
- **The matrix does not need updates after release.** APIs, roles, and resources evolve throughout the lifecycle.

## Self-Check

1. Which columns should an endpoint authorization matrix contain?
2. Distinguish authentication, endpoint, object, and field authorization.
3. Why must every HTTP method be evaluated separately?
4. How do you determine tenant/owner scope from a trusted source?
5. Why is a separate matrix needed for service identities?
6. Into which operations must GraphQL and gRPC be decomposed?
7. Which negative tests detect BOLA and cross-tenant access?
8. How do you uncover unlisted endpoints?
9. What evidence does the matrix need to prove policy enforcement?
10. Which changes trigger a re-review of the matrix?

## Conclusion

An endpoint authorization matrix turns access permissions into a reviewable, testable map organized by operation, actor, resource, action, scope, and conditions. An effective matrix covers HTTP, GraphQL, gRPC, webhooks, queues, and workers; distinguishes authentication from object/field authorization; and documents enforcement points, expected decisions, negative tests, evidence, and owners. By reconciling the matrix with code, configuration, and runtime after every change, organizations can catch unprotected endpoints, reduce BOLA/cross-tenant risks, and maintain consistent permissions across the API lifecycle.
