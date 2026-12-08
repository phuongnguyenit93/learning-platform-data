# Operation Authorization

## 1. What Is Operation Authorization in a DSL?

A DSL (*Domain-Specific Language*) can describe operations that affect data, processes, or external systems: reading records, updating orders, approving transactions, running workflows, calling services, creating resources, or deleting configurations. Not every user or runtime component should be permitted to perform all of those operations.

**Operation authorization** is the mechanism that determines whether a subject is permitted to perform a specific action on a specific resource in a specific context.

For example, in an order management DSL:

~~~text
operation "approveOrder" on Order {
    action: approve
    permission: "orders.approve"
}
~~~

A policy might allow employees in the order management team to approve orders within their own branch, while forbidding them from approving orders belonging to other branches.

Authorization must answer these questions:
- Who is requesting the operation?
- Which user, service, or system does the subject represent?
- Is the specific action read, create, update, delete, execute, or a domain action?
- Which resource is affected?
- Which tenant, organization, or owner does the resource belong to?
- Do the resource's current state and attributes permit the operation?
- Within what scope and time window does the subject hold permission?
- Which role, attribute, relationship, or capability grants the permission?
- If permission is denied, what is the reason and how should it be handled?

Authorization is part of DSL security, yet the final decision usually must be enforced by the runtime or host application. A policy line in source does not protect a resource on its own if other access paths can bypass that policy.

## 2. Distinguishing Authentication, Authorization, and Access Control

These three concepts are related but not synonymous.

| Concept | Question | Example |
|---|---|---|
| Authentication | Who is the subject? | Verifying a session or access token |
| Authorization | What is the subject allowed to do? | Does the user have permission to approve this order? |
| Access control | Enforcement and management mechanisms | Policy engine blocking unauthorized requests |

Authentication establishes an identity or principal. Authorization evaluates the principal's permissions against an action and resource. Access control encompasses policies, enforcement points, permission stores, auditing, and measures ensuring all access paths are checked.

A valid token only proves identity or the authority represented by the token; it does not automatically mean the token holder can read every resource in the system.

### 2.1. Identity Is Not Permission

For instance, a logged-in user has principal ID `user-42`. That does not automatically grant permission to:
- Read all customers.
- Delete orders.
- Edit policies.
- Execute administrative operations.
- Access another tenant's data.

Permissions must be determined from appropriate policies and context.

### 2.2. Authorization Is Not UI Hiding

Hiding a Delete button in the UI only improves user experience. A client can call the API directly or tamper with requests. The server/runtime must check permissions at the execution point.

### 2.3. Policy Declaration Does Not Replace Enforcement

A DSL may declare permissions, roles, and policies. However, if handlers or the data access layer do not check the decision, users can take another path to perform the same operation.

## 3. Decision Model: Principal, Action, Resource, and Context

An authorization decision is typically built from four groups of data:

~~~text
Authorization Request
    |
    +-- Principal: who is requesting?
    |
    +-- Action: what do they want to do?
    |
    +-- Resource: which object is affected?
    |
    +-- Context: under what conditions?
             |
             v
        Policy Evaluation
             |
             v
        Permit / Deny
~~~

### 3.1. Principal

A principal is the identity used by the system to evaluate permissions. A principal can be:
- An end user.
- A group or organization.
- A service account.
- A workload identity.
- A job or scheduler.
- A system principal for internal operations.
- A delegated principal acting on behalf of another subject.

Principals should have stable IDs and an explicit issuer/trust domain. Display names or emails should not be used as sole identity keys because they can change.

### 3.2. Action

Action describes the requested operation. Common generic actions include:
- `read`.
- `create`.
- `update`.
- `delete`.
- `execute`.
- `approve`.
- `publish`.
- `export`.
- `administer`.

A DSL can define domain actions such as `orders.approve`, `payment.refund`, or `workflow.cancel`. Actions need clear semantics; avoid vague names like `manage` if they bundle disparate privileges.

### 3.3. Resource

A resource is the target object affected by the operation:
- A record.
- A file or module.
- A workflow instance.
- An API endpoint.
- A configuration key.
- A tenant.
- A resource group.
- An operation defined in the DSL.

Resources need stable identities and resource types. Policies must distinguish specific resource instances from resource types or collections.

### 3.4. Context

Context holds supplemental decision data:
- Tenant ID.
- Organization or department.
- Resource owner.
- Resource status.
- Request time.
- Network zone.
- Device posture.
- Authentication strength.
- Approval state.
- Environment.
- Purpose of access.
- Request origin.
- Transaction risk.

Context must come from trusted sources. Never trust client-submitted `tenantId` or `role` values unless verified by the server.

### 3.5. Authorization Tuple

A request can be represented as a tuple:

~~~text
principal = user:42
action    = orders.approve
resource  = order:ORD-100
context   = {
    tenant: tenant:acme,
    branch: branch:north,
    time: 2026-11-15T10:00:00Z
}
~~~

The policy engine evaluates this tuple and returns a decision along with explanatory metadata.

## 4. Permission, Role, Policy, and Scope

These terms are often conflated:

- **Permission:** the right to perform an action on a resource type or instance.
- **Role:** a collection of permissions assigned to a principal or group.
- **Policy:** a rule deciding whether a principal requesting an action on a resource in a context is allowed.
- **Scope:** the boundary within which a permission or role takes effect.
- **Entitlement:** an entitlement or capability granted to a principal by an authoritative management source.
- **Capability:** a token or reference carrying authority to perform a specific operation.

Example:

~~~text
permission "orders.read"
permission "orders.approve"

role "OrderViewer" {
    grant "orders.read"
}

role "OrderApprover" {
    grant "orders.read"
    grant "orders.approve"
}
~~~

Roles organize permissions by responsibility. Policies can add conditions based on resources or context. An `OrderApprover` role does not necessarily permit approving every order across all tenants.

### 4.1. Permission Granularity

Overly broad permissions like `orders.manage` can grant more access than needed. Overly granular permissions are hard to administer.

Design around business-meaningful actions and separate operations with different risk profiles. For example, `read`, `approve`, `refund`, and `delete` should rarely be merged into one permission.

### 4.2. Scope

A permission can be scoped to:
- The entire system.
- A tenant.
- An organization.
- A project.
- A resource collection.
- A specific resource.
- An environment such as staging or production.

Scope must be checked on the server/runtime. Enforcing scope only in the UI is insufficient to protect resources.

## 5. Role-Based Access Control (RBAC)

RBAC grants permissions through roles. Principals are assigned one or more roles; each role contains permissions.

Basic model:

~~~text
User ---- assigned role ----> Role
                                  |
                                  v
                             Permissions
                                  |
                                  v
                           Resource actions
~~~

Example:

~~~text
role "OrderReader" {
    grant "orders.read"
}

role "OrderOperator" {
    grant "orders.read"
    grant "orders.update"
}

role "OrderManager" {
    grant "orders.read"
    grant "orders.update"
    grant "orders.approve"
}

assign role "OrderManager" to user:42
within tenant:acme
~~~

### 5.1. Role Assignment

A role assignment should record:
- Principal or group.
- Role ID.
- Scope.
- Start time.
- Expiration time.
- Granting user or system.
- Grant reason.
- Assignment status.

Roles can be granted directly or via group membership. Define how permissions are handled when a principal leaves a group or an assignment expires.

### 5.2. Role Hierarchy

Some systems support role inheritance:

~~~text
role "OrderManager" inherits "OrderOperator"
role "OrderOperator" inherits "OrderReader"
~~~

Here, `OrderManager` inherits permissions from parent roles according to inheritance rules.

Detect cycles in role hierarchies and specify whether inheritance propagates scope, expiry, and deny rules.

### 5.3. Separation of Duties

Some operations require the creator and approver to be different people. This is separation of duties.

For example:
- The person creating a payment cannot approve that same payment.
- The person deploying a policy cannot self-approve production changes.
- The person requesting a refund cannot self-approve refunds above a threshold.

This condition must rely on actor identity and audit context, not solely on roles.

### 5.4. Advantages and Limitations

RBAC is easy to understand, easy to audit, and suited to organizations with stable responsibilities. However, role counts can explode if every combination of tenant, resource ownership, time, and attributes must be encoded as roles.

When permissions depend heavily on resource context, combine RBAC with ABAC or relationship-based policies.

## 6. Attribute-Based Access Control (ABAC)

ABAC decides permissions based on attributes of the principal, resource, action, and environment.

Example policy:

~~~text
policy "approve-own-branch-orders" {
    permit when
        principal.hasRole("OrderApprover")
        and principal.branchId == resource.branchId
        and resource.status == "PENDING"
        and context.environment == "production"
}
~~~

An ABAC policy can check:
- Which department the principal belongs to.
- Who owns the resource.
- Whether the amount exceeds a threshold.
- What state the resource is in.
- During what hours the request is sent.
- Whether the device meets security posture.

### 6.1. Subject Attributes

Subject attributes may include role, department, tenant, clearance level, or employment status.

### 6.2. Resource Attributes

Resource attributes may include `ownerId`, classification, `tenantId`, status, region, or sensitivity.

### 6.3. Action Attributes

Actions may carry risk level, required assurance, side-effect category, or approval requirements.

### 6.4. Environment Attributes

Environment may include time, network zone, deployment environment, device state, or incident mode.

### 6.5. Attribute Trust

Not all attributes are equally trustworthy. Record source and verification time. For example, a `branchId` fetched from a directory service is more trustworthy than a `branchId` sent in the request body.

### 6.6. Advantages and Limitations

ABAC expresses fine-grained conditions without creating roles for every scenario. Conversely, policies can become complex and hard to predict if attribute schemas, sources, and evaluation semantics are unclear.

## 7. Relationship-Based Access Control (ReBAC)

ReBAC decides permissions based on relationships between principals and resources.

For example:
- User is `owner` of a document.
- User is `member` of a project.
- User is `manager` of an employee.
- Team is assigned to a workspace.
- Organization owns a repository.

Relationships can be modeled:

~~~text
relation "owner" from User to Document
relation "member" from User to Project
relation "parent" from Project to Organization

policy "project-document-read" {
    permit read Document when
        principal is owner of resource
        or principal is member of resource.project
}
~~~

### 7.1. Direct and Indirect Relationships

A user may not be directly assigned permissions on a document, yet be a member of the project containing the document. Policies can inherit permissions across the relationship graph.

### 7.2. Relationship Graph

A graph may include:
- Principal nodes.
- Group/team nodes.
- Resource nodes.
- Relation edges.
- Parent/child relations.

The policy engine queries the graph to determine whether a valid relationship path exists from the principal to the resource.

### 7.3. Cycles and Inheritance

Relationships can be nested or cyclic. The system must define traversal rules, depth limits, cycle detection, and result caching.

### 7.4. When to Use ReBAC

ReBAC fits well for:
- Document sharing.
- Project/workspace membership.
- Organizational hierarchies.
- Team-owned resources.
- Collaborative systems.

It can be combined with RBAC: roles define actions, while relationships define resource scope.

## 8. Capability-Based Access Control

A capability is an authority represented by a token, handle, or object reference capable of authorizing a specific operation.

For example, a service receives a capability granting read-only access to one artifact:

~~~text
capability "artifact-reader" {
    resource: artifact:build-42
    actions: ["read"]
    expiresAt: 2026-11-15T12:00:00Z
}
~~~

Capabilities can be passed to a component instead of letting that component look up all of the user's roles.

### 8.1. Least Authority

A capability should grant only the necessary permissions, on the exact resource, for the shortest required duration.

### 8.2. Delegation

A capability can be delegated if policy allows. Delegation must not amplify permissions beyond the original capability. Limit depth, expiry, and whether further delegation is permitted.

### 8.3. Revocation

Bearer-style capabilities can be difficult to revoke before expiry without revocation lists or online validation. Use short-lived tokens, reference tokens, or revocation registries depending on requirements.

### 8.4. Capabilities Do Not Replace Identity

A capability proves authority granted for a specific operation/resource. The system may still need to verify the user or service exercising the capability for auditing and additional context checks.

## 9. Combining RBAC, ABAC, and ReBAC

Real-world systems often use multiple models simultaneously.

For example:
- RBAC determines the user holds the `OrderApprover` role.
- ReBAC determines the user is a member of the branch owning the order.
- ABAC checks that the order is `PENDING` and the amount is within the user's limit.
- Context checks that the request originates from an allowed environment.

A combined policy:

~~~text
policy "approve-order" {
    permit when
        principal.hasRole("OrderApprover")
        and principal.belongsTo(resource.branch)
        and resource.status == "PENDING"
        and resource.amount <= principal.approvalLimit
}
~~~

Order and combination semantics must be clearly defined. A `permit` from RBAC must not inadvertently bypass a `deny` from ABAC or a resource boundary.

## 10. Policy Evaluation and Decision Semantics

A policy engine typically returns one of these outcomes:

| Decision | Meaning |
|---|---|
| Permit | The operation is permitted |
| Deny | The operation is denied |
| NotApplicable | No policy applies |
| Indeterminate | A reliable decision cannot be produced |

Some systems collapse `NotApplicable` and `Deny` at the API layer, but should still distinguish them internally for clearer diagnostics.

### 10.1. Default Deny

If no policy permits the request, the default must be deny. This is the fail-safe principle.

Never permit by default simply because policies failed to load or a resource attribute was not found.

### 10.2. Deny Overrides

A common combining algorithm is `deny-overrides`: if any applicable policy returns `Deny`, the combined decision is `Deny` even if another policy returns `Permit`.

### 10.3. Permit Overrides

`Permit-overrides` lets a `Permit` win over another `Deny` according to defined semantics. Use only when the business/security model explicitly warrants it.

### 10.4. First Applicable

`First-applicable` picks the outcome of the first policy that applies. Policy ordering becomes part of semantics and must be versioned, tested, and reviewed.

### 10.5. Indeterminate

`Indeterminate` can occur when:
- An attribute provider fails.
- A policy cannot be evaluated.
- A resource cannot be resolved.
- Context lacks required data.
- A timeout occurs or a policy version is unavailable.

For sensitive operations, `Indeterminate` must be treated as `Deny`. Never convert a technical error into a `Permit`.

### 10.6. Obligations and Advice

A decision may include obligations:
- Redact certain fields.
- Write an audit event.
- Require MFA step-up.
- Apply a watermark.
- Restrict exports.
- Notify the data owner.

Obligations must be fulfilled before or during the permitted operation. If an obligation cannot be fulfilled, the enforcement point must deny or handle it per fail-safe policy.

## 11. Structure of a Policy DSL

A policy DSL must be expressive enough yet readable and statically checkable.

An illustrative example:

~~~text
policy "read-customer" {
    effect: permit
    actions: ["customer.read"]
    resources: ["Customer"]

    when:
        principal.tenantId == resource.tenantId
        and (
            principal.id == resource.ownerId
            or principal.hasRole("CustomerSupport")
        )
}
~~~

### 11.1. Policy Metadata

A policy should have:
- Stable policy ID.
- Name and description.
- Effect.
- Actions.
- Resource types or resource selectors.
- Condition.
- Scope.
- Version.
- Owner.
- Validity interval.
- Priority or combining metadata if applicable.
- Audit metadata.

### 11.2. Typed Attributes

Attributes need types such as `String`, `Boolean`, `Integer`, `DateTime`, or `ResourceReference`. Type checking helps catch invalid comparisons before runtime.

### 11.3. Null and Missing Attributes

The DSL must distinguish:
- Attribute does not exist.
- Attribute value is `null`.
- Attribute provider did not respond.
- Attribute is not permitted to be read.

Do not treat a missing attribute as `true` or silently coerce it to an empty string. Semantics must be explicit and safe.

### 11.4. Pure Policy Expressions

Policy expressions should be pure expressions without side effects. The policy engine should not send emails, write to databases, or invoke state-changing operations while evaluating permissions.

If obligations are needed, the enforcement point executes them after receiving the decision.

### 11.5. Avoid Arbitrary Dynamic `eval`

Policies must not call arbitrary host methods, reflection, or unrestricted scripts. Expose only a controlled, typed, resource-budgeted set of functions.

## 12. State-Based and Workflow Authorization

Permissions can change across a resource's lifecycle.

Order example:

~~~text
state DRAFT {
    allow "orders.update" to role "OrderOwner"
    allow "orders.submit" to role "OrderOwner"
}

state PENDING {
    allow "orders.approve" to role "OrderApprover"
    allow "orders.reject" to role "OrderApprover"
}

state APPROVED {
    allow "orders.ship" to role "WarehouseOperator"
}

state CANCELLED {
    deny "*"
}
~~~

This syntax is illustrative. The runtime must check the current state immediately before the operation.

### 12.1. State-Based Permissions

A user may be permitted to edit a resource in `DRAFT` state, yet only read it once `APPROVED`. Policies must combine role and state.

### 12.2. Transition Authorization

Do not check only state access; verify permission to perform transitions:
- `submit`.
- `approve`.
- `reject`.
- `cancel`.
- `reopen`.

Transitions may have their own preconditions and permissions.

### 12.3. Time-of-Check/Time-of-Use

If permission was checked when rendering a button, yet the resource changed state before the request arrived, the old decision is no longer valid. The enforcement point must re-check within the transaction or right before commit.

### 12.4. Approval Workflows

Sensitive operations may require multiple steps:
- Requester creates request.
- Manager approves.
- Security officer approves if over threshold.
- Only then does the runtime execute the action.

Authorization and approval workflows are related but not synonymous. Having permission to submit a request does not mean having permission to execute the final action.

## 13. Multi-Level Resource Authorization

A DSL may need to enforce permissions at multiple granularities.

### 13.1. API/Operation Level

Permit or deny invoking an operation such as `orders.create` or `payments.refund`.

### 13.2. Resource Level

The same operation may be permitted on a resource owned by the user while denied on someone else's resource.

### 13.3. Field Level

A principal can read customer name but not national ID or payment token. On update, a principal can modify address but not `riskScore`.

Field-level policies can:
- Hide fields.
- Redact fields.
- Reject the entire request if forbidden fields are present.
- Ignore forbidden fields according to an explicit policy.

Do not silently ignore sensitive fields if the client needs to know the update was not applied.

### 13.4. Row Level and Collection Level

When querying lists, policies must filter individual records or translate conditions into safe queries at the data layer. Checking permission only on the endpoint does not ensure every returned row is authorized.

### 13.5. Property Access in DSLs

If a DSL lets expressions read object properties, the runtime must enforce field visibility. Otherwise, users could access sensitive data via expressions, templates, or log actions even though the main API masks the field.

## 14. Operation Authorization Inside the DSL Runtime

A DSL may provide built-in operations or extension functions such as:
- `readFile`.
- `writeFile`.
- `callService`.
- `publishEvent`.
- `executeQuery`.
- `sendNotification`.
- `modifyResource`.
- `invokePlugin`.

Each operation can cause side effects or access resources. The runtime needs a capability registry or operation registry describing required permissions.

Example:

~~~text
operation "publishEvent" {
    requiredCapability: "events.publish"
    resourceType: "EventChannel"
    effects: ["network", "external-write"]
}
~~~

### 14.1. Operation Registry

The registry should contain:
- Operation ID.
- Input/output schema.
- Required permission/capability.
- Resource types.
- Side-effect classification.
- Timeout and resource budget.
- Allowed environments.
- Audit requirement.
- Implementation binding.

### 14.2. Least Privilege for Built-ins

Never grant filesystem, network, or database permissions to every DSL program by default. Grant only capabilities required for allowed operations.

### 14.3. Plugin Operations

Plugins or extensions may add new operations. Installing a plugin should not automatically grant permissions to all DSL programs. The host application must control:
- Plugin identity and trust.
- Operation permissions.
- Resource scope.
- User consent or administrator approval when needed.
- Versioning and revocation.
- Auditing.

### 14.4. Sandboxing

Sandboxing limits what the DSL runtime can do. Apply:
- No filesystem access outside permitted areas.
- Network allowlists.
- No arbitrary process execution.
- Memory/CPU/time limits.
- No reflection or native code.
- Capability-based APIs instead of broad OS privileges.

DSL-level authorization does not replace process/OS-level sandboxing.

## 15. Policy Enforcement Architecture

A common architecture separates decision from enforcement.

~~~text
Client / DSL Runtime
        |
        v
Policy Enforcement Point (PEP)
        |
        +---- principal/action/resource/context
        |
        v
Policy Decision Point (PDP)
        |
        +---- Policy Store
        +---- Attribute Providers
        +---- Relationship Store
        |
        v
Permit / Deny / Indeterminate
        |
        v
PEP enforces decision and obligations
        |
        v
Resource / Operation Handler
~~~

### 15.1. Policy Enforcement Point (PEP)

The PEP sits where operations are performed:
- API gateway.
- Service handler.
- DSL operation dispatcher.
- Data access layer.
- File/resource service.
- Workflow transition handler.

The PEP must guard every access path that can affect protected resources.

### 15.2. Policy Decision Point (PDP)

The PDP evaluates policies and returns decisions. It should be independent of the UI and must not execute the requested operation itself.

### 15.3. Policy Administration Point (PAP)

The PAP manages creating, editing, reviewing, publishing, and rolling back policies. Someone permitted to execute an operation does not automatically have permission to edit policies.

### 15.4. Policy Information Point (PIP)

The PIP supplies attributes and relationship data to the PDP, such as directory, tenant registry, resource metadata, or device posture providers.

The PIP must verify data source authenticity, freshness, and access errors.

### 15.5. Complete Mediation

Every access to a protected resource must go through an enforcement point. If an internal handler or plugin can call the data store directly without checking permissions, the system has a bypass path.

## 16. Deny-by-Default and Fail-Safe Behavior

A secure system must deny by default when proof of permission is absent.

Cases requiring fail-safe handling:
- Policy store unreachable.
- Attribute provider timeout.
- Relationship graph unavailable.
- Principal unauthenticated.
- Resource ownership undetermined.
- Invalid policy version.
- Untrusted decision cache.
- Required obligation unfulfillable.

### 16.1. Fail Closed

Fail closed means authorization evaluation failures must never turn into `Permit`. For certain low-risk operations, a specially designed degraded mode may exist, but it must be explicitly approved by policy and risk owners.

### 16.2. `NotApplicable` Is Not `Permit`

No applicable policy does not mean the request is allowed. If the combining algorithm does not return an explicit `Permit`, default deny must apply.

### 16.3. Availability and Security

The PDP is a critical dependency. Design caching, redundancy, and timeouts to preserve availability without opening bypass paths when the PDP fails.

## 17. Delegation, Impersonation, and Service Identity

### 17.1. Delegation

A principal may delegate certain operations to another principal. Delegation must specify:
- Who delegates?
- Who receives authority?
- Which actions are delegated?
- Resource scope.
- Expiration.
- Whether sub-delegation is allowed.
- Revocation mechanism.

Delegated permissions must not exceed what the delegator currently holds.

### 17.2. Impersonation

Impersonation allows a service to perform an operation in a user's name. Record both:
- The actual actor (the service).
- The impersonated subject.
- Reason.
- Approval or ticket.
- Scope and expiry.

Never replace the actor identity with the user identity, as that erases who actually performed the operation.

### 17.3. On-Behalf-Of

A service may call another service on behalf of a user. Token exchange or delegated credentials must preserve the delegation chain and target the correct audience.

### 17.4. Service-to-Service Authorization

Service accounts need distinct permissions tied to workload identity. Avoid sharing a single admin credential across all services.

### 17.5. Background Jobs

Jobs running after a user submits a request must decide:
- Are permissions snapshotted at enqueue time or re-checked at execution time?
- If a role is revoked while queued, may the job continue?
- Does the job run under user identity, service identity, or delegated context?
- Who is accountable in audit logs?

For sensitive operations, re-checking permissions and resource state at execution time is usually necessary.

## 18. Multi-Tenancy and Isolation

In multi-tenant systems, tenant boundaries are part of authorization.

Policies must check the tenant of both principal and resource:

~~~text
permit read Document when
    principal.tenantId == resource.tenantId
~~~

### 18.1. Tenant Context

Tenant context must be derived from authentication/session or trusted routing metadata. Never trust a tenant ID solely because the client placed it in a query or request body.

### 18.2. Cross-Tenant Operations

Cross-tenant operations such as support access or global administration require special permissions, narrow scope, expiration, and complete auditing.

### 18.3. Data Isolation

Authorization must be paired with storage-layer data isolation. A query missing a tenant predicate can leak data even if the endpoint policy checked the tenant in another step.

### 18.4. Cache Isolation

Decision caches must include tenant, principal, resource, action, policy version, and decision-affecting attributes. Never use overly broad cache keys that apply one tenant's permit to another tenant.

## 19. Policy Versioning and Lifecycle

Policies are security logic and must be managed like critical code.

Lifecycle stages may include:

~~~text
Draft
  |
  v
Review
  |
  v
Test / Simulate
  |
  v
Approve
  |
  v
Publish
  |
  v
Monitor
  |
  +----> Rollback
~~~

### 19.1. Immutable Policy Versions

Each publish should create an immutable version. Executions must record the policy version used so decisions can be explained and reproduced.

### 19.2. Policy Change Reviews

Changes to roles, permissions, conditions, or combining algorithms can broaden access. Review:
- Who receives additional permissions?
- Has resource scope widened?
- Does it conflict with deny policies?
- Does it affect other tenants?
- Does it break separation of duties?

### 19.3. Simulation and Dry Run

New policies can be run against sample requests or redacted logs to compare before/after decisions prior to enforcement. Simulation results must be clearly separated from live decisions.

### 19.4. Rollback

Rolling back a policy should create a new revision referencing a known-safe version while auditing who requested and approved it. Never delete history of the policy that caused an incident.

### 19.5. Emergency Access

Break-glass access requires:
- Very narrow permissions.
- Short expiry.
- MFA or additional approval.
- Mandatory reason.
- Auditing and alerts.
- Post-use review.

Never create a permanent admin role used for every emergency.

## 20. Caching and Permission Revocation

Authorization decisions can be cached to reduce latency, yet caches can preserve a `Permit` after permissions have been revoked.

### 20.1. Cache Keys

Cache keys must include all factors affecting the decision:
- Principal ID.
- Action.
- Resource ID/type.
- Tenant.
- Policy version.
- Relevant attribute versions.
- Context dimensions such as environment or time window.

### 20.2. TTL

Short TTLs reduce staleness windows while increasing load on the PDP. TTL must match risk level and permission change frequency.

### 20.3. Invalidation

When role assignments, resource ownership, or policies change, invalidate entries by principal/resource/policy dependencies. Pub/sub invalidation helps, but missed or delayed messages must be handled.

### 20.4. Revocation-Sensitive Operations

For operations like payments, deletions, or admin actions, re-checking directly before commit may be needed instead of trusting a decision cache alone.

### 20.5. Time-Based Policies

If a policy depends on working hours or expiration, cache entries must not outlive the next condition boundary. Cache expiration must account for the upcoming policy boundary.

## 21. Auditing and Decision Explanation

Important authorization decisions should produce an audit record.

Example:

~~~json
{
  "decisionId": "authz-42",
  "principal": "user:42",
  "action": "orders.approve",
  "resource": "order:ORD-100",
  "tenant": "tenant:acme",
  "decision": "DENY",
  "reasonCode": "BRANCH_SCOPE_MISMATCH",
  "policyVersion": "policy-18",
  "timestamp": "2026-11-15T10:00:00Z"
}
~~~

### 21.1. Decision Explanations

An explanation can state:
- Which policies applied.
- Which conditions evaluated true/false.
- Which roles or relationships were evaluated.
- Which attributes were missing or invalid.
- Which combining algorithm produced the final decision.
- Which obligations must be executed.

### 21.2. Do Not Over-Log Data

Audits must be sufficient for investigation without logging passwords, tokens, secrets, or sensitive full request bodies. Store IDs, reason codes, and references to protected records.

### 21.3. Tamper Resistance

The audit store needs strict access controls, retention policies, and integrity protection. Users authorized to edit policies must not be able to delete traces of their own decisions.

### 21.4. Correlation

Decision IDs can be linked to request IDs, workflow instances, transaction IDs, and execution traces. This allows tracing back from a business event to the authorization decision.

## 22. Error Handling and User Experience

When access is denied, the API or DSL runtime must return consistent results.

Responses may distinguish:
- Unauthenticated: not authenticated or invalid credentials.
- Forbidden: authenticated but not permitted.
- Not found: resource does not exist or is hidden by policy.
- Conflict: resource state does not allow the operation.
- Indeterminate: unable to evaluate permissions due to dependency failure.

Never expose internal policies, sensitive role names, or other people's attributes in error messages.

### 22.1. Reason Codes

Stable codes can be used, such as:
- `PERMISSION_MISSING`.
- `RESOURCE_SCOPE_MISMATCH`.
- `TENANT_MISMATCH`.
- `RESOURCE_STATE_NOT_ALLOWED`.
- `POLICY_EVALUATION_FAILED`.
- `OBLIGATION_NOT_SATISFIED`.
- `AUTHENTICATION_REQUIRED`.

Messages shown to end users can be simpler than explanations intended for administrators.

### 22.2. Do Not Leak Resource Existence

In some systems, returning `403` reveals that a resource exists. Policy may return `404` to conceal existence. This must be an intentional, consistent choice rather than accidental behavior.

### 22.3. Retries

If a decision is denied due to missing permissions, immediate retries usually will not succeed. If `Indeterminate` due to a timeout, clients may retry per policy. Distinguish the two cases.

## 23. Protecting the Policy Engine and Policy Language

The policy engine executes security logic, making it an attack surface itself.

Principles:
- Policy syntax has a clear grammar.
- Static type checking for attributes and operators.
- No arbitrary code execution.
- No uncontrolled reflection.
- No direct network/file I/O inside expressions.
- Limits on evaluation time and recursion.
- Limits on graph traversal depth.
- Limits on policy count and expression complexity.
- Escape and validate external inputs.
- Version policies and dependencies.
- Never let principals modify trusted attributes themselves.
- Verify policy compiler/runtime compatibility.

### 23.1. Policy Injection

Never concatenate user input strings into policy source. Use typed parameters or AST construction to prevent injection.

### 23.2. Confused Deputy

A service with broad permissions can be tricked into performing an action on behalf of an unprivileged user. The PEP must pass accurate principal/actor context, and policies must inspect both delegator and service identity when required.

### 23.3. TOCTOU

Permissions can change between check time and operation time. For sensitive updates, check within the same transaction or bind the commit to the resource/policy version.

### 23.4. Policy Denial of Service

Overly complex policy expressions or relationship graphs can consume PDP CPU and memory. Enforce timeouts, complexity budgets, bounded traversal, and cancellation.

## 24. Authorization Testing

### 24.1. Policy Unit Tests

Each policy must be tested for:
- Principal holding a valid role.
- Principal missing the role.
- Resource in the same tenant.
- Resource in a different tenant.
- Attribute boundaries.
- Resources in allowed and disallowed states.
- Missing or invalid context.

### 24.2. Role Matrix Tests

Create a role/action/resource matrix:

| Role | Read | Update | Approve | Delete |
|---|---:|---:|---:|---:|
| Viewer | Permit | Deny | Deny | Deny |
| Operator | Permit | Permit | Deny | Deny |
| Approver | Permit | Deny | Permit | Deny |
| Administrator | Permit | Permit | Permit | Scoped Permit |

This matrix is illustrative; also test resource scope and tenant isolation.

### 24.3. Negative Tests

Negative tests are just as important as positive tests:
- User not belonging to the tenant.
- User with revoked role.
- Expired token.
- Changed resource owner.
- Policy store failure.
- Attribute provider timeout.
- Client-spoofed context.
- Expired or revoked capability.

### 24.4. Integration Tests

Verify PEPs across every access path:
- API endpoints.
- DSL operation dispatchers.
- Background jobs.
- Plugin calls.
- Direct data access.
- Admin consoles.
- Batch executions.

Passing policy unit tests does not prove every route enforces policy.

### 24.5. Property-Based Tests

Invariants to test:
- No principal accesses another tenant without cross-tenant permission.
- Deny policies are never overridden by permit policies under `deny-overrides`.
- Expired permissions are never cached past expiration.
- Delegation never widens permissions.
- Invalid resource states always block corresponding transitions.

### 24.6. Policy Regression Tests

When policies change, re-run a representative corpus of requests and compare before/after decisions. Unexpected permission changes must be reviewed.

### 24.7. Penetration and Bypass Tests

Attempt direct handler calls, resource ID tampering, tenant switching, UI bypassing, plugin invocations, or secondary endpoints to uncover enforcement bypass paths.

## 25. Performance and Scalability

Authorization frequently sits on the critical request path, making latency and throughput crucial.

Considerations:
- Cache compiled policies.
- Cache decisions keyed by full context.
- Batch attribute lookups.
- Batch relationship queries.
- Index resource ownership and memberships.
- Bound graph traversals.
- Avoid sequential network calls per attribute.
- Support cancellation and deadlines.
- Measure PDP latency p50/p95/p99.
- Monitor cache hit/miss ratios and `Indeterminate` rates.

### 25.1. Decision Caching and Correctness

Caches must not omit policy version, tenant, or resource identity. If a dimension is missing, a permit from one request can be wrongly reused for another request.

### 25.2. Batch Authorization

An API returning a list of resources may need permission checks across many items. Batch APIs reduce round trips, yet must verify each resource independently and ensure results do not leak unauthorized items.

### 25.3. Attribute Fetching

The PIP may query multiple sources. Independent lookups can be parallelized, but timeouts, fallback semantics, and authoritative sources must be clear.

### 25.4. Observability

Useful metrics:
- `authorization_decisions_total` by decision/reason class.
- `policy_evaluation_duration`.
- `policy_evaluation_errors`.
- `decision_cache_hit_ratio`.
- `attribute_lookup_duration`.
- `relationship_query_duration`.
- `obligation_failures`.

Avoid using raw user IDs or resource IDs as metric labels due to high cardinality. Per-request details belong in controlled audits/traces.

## 26. Overall Architecture for Operation Authorization

A conceptual architecture:

~~~text
DSL Source / Operation Definitions
              |
              v
      Parser and Type Checker
              |
              v
       Policy Model / AST
              |
              v
        Policy Compiler
              |
              v
         Policy Store
              |
              v
Request ---> PEP ---> PDP
                 |      |
                 |      +---- Policy evaluation
                 |      +---- Attribute providers
                 |      +---- Relationship store
                 |      +---- Role/permission data
                 |
                 v
         Permit / Deny
                 |
                 v
       Operation Dispatcher
                 |
                 v
       Resource / Host Service
                 |
                 v
           Audit / Trace
~~~

### 26.1. Policy Compiler

The compiler validates syntax, types, references, role hierarchies, and policy consistency. It can produce a restricted executable policy representation.

### 26.2. Policy Store

Stores policy versions, statuses, owners, approvals, and deployment metadata.

### 26.3. Authorization Service

The PDP evaluates decisions and may return obligations. The PEP enforces decisions before invoking handlers.

### 26.4. Operation Dispatcher

The dispatcher invokes an operation only after authorization succeeds. Operation handlers should never trust a client-supplied boolean.

### 26.5. Resource Service

The data access layer ensures resource scope and tenant filters are applied even when operations are invoked from multiple entry points.

### 26.6. Audit Pipeline

Auditing records decisions, policy versions, actors, actions, resources, and correlation IDs according to retention/access policies.

## 27. End-to-End Example: Approving an Order

Suppose a DSL defines:

~~~text
permission "orders.read"
permission "orders.approve"

role "OrderApprover" {
    grant "orders.read"
    grant "orders.approve"
}

policy "approve-order" {
    permit action "orders.approve"
    on resource Order
    when
        principal.hasRole("OrderApprover")
        and principal.tenantId == resource.tenantId
        and principal.branchId == resource.branchId
        and resource.status == "PENDING"
        and principal.id != resource.createdBy
}

operation "approveOrder" {
    resource: Order
    action: "orders.approve"
    authorization: "approve-order"
    handler: OrderService.approve
}
~~~

### 27.1. Request

User 42 requests to approve order `ORD-100`. Authenticated context indicates:
- User 42 has role `OrderApprover`.
- User belongs to tenant `ACME`.
- User belongs to branch `NORTH`.
- Order belongs to tenant `ACME`.
- Order belongs to branch `NORTH`.
- Order is `PENDING`.
- User is not the order creator.

### 27.2. Decision

All permit conditions evaluate true. The PDP returns `Permit`. The PEP allows the operation dispatcher to call `OrderService.approve`.

### 27.3. Denied Request

If the order belongs to branch `SOUTH`, the policy returns `Deny` due to branch mismatch. The PEP does not invoke the handler.

### 27.4. Re-Checking Before Commit

If the order transitions to `APPROVED` after the PDP evaluates yet before the update occurs, the handler must verify version/state within the transaction. Never approve twice simply because an earlier decision was `Permit`.

### 27.5. Audit

The audit event should record:
- Actor `user 42`.
- Action `orders.approve`.
- Resource `order ORD-100`.
- Decision and reason code.
- Policy version.
- Resource version.
- Request/correlation ID.
- Operation result.

Do not log full tokens or sensitive order data.

## 28. Common Mistakes

1. **Only hiding UI buttons:** APIs or runtimes can still be called directly.
2. **Confusing authentication with authorization:** logged-in users are treated as having all permissions.
3. **Overly broad permissions:** a single `manage` permission combines read, update, delete, and approve.
4. **Skipping resource scope checks:** valid role accesses the wrong resource.
5. **Trusting client attributes:** tenant, owner, or role gets spoofed.
6. **Missing default deny:** unmatched policies result in access allowed.
7. **Fail-open on PDP failure:** infrastructure outages become authorization bypasses.
8. **Checking only at the API gateway:** internal handlers or plugins can bypass checks.
9. **Not distinguishing actor and subject:** audits lose track of service impersonation.
10. **Decision caches lacking context:** permits are reused across wrong tenants/resources.
11. **Skipping re-checks at commit:** TOCTOU lets operations violate current state.
12. **Failing to revoke capabilities:** old tokens keep unintended permissions.
13. **Role hierarchies without cycle checks:** permission inheritance becomes incorrect or infinite.
14. **Policies with side effects:** authorization decisions mutate the system prior to enforcement.
15. **Unversioned policies:** historical decisions cannot be explained.
16. **Secrets in audit logs:** security logs become a data leakage source.
17. **Skipping negative path tests:** only proving legitimate users are permitted.
18. **Ignoring background jobs:** jobs run after user permissions have been revoked.

## 29. Process for Implementing Operation Authorization

An implementation process may follow these steps:

1. **Inventory operations:** identify actions, resource types, and side effects of each operation.
2. **Define the principal model:** users, groups, services, workloads, and delegated identities.
3. **Design the permission catalog:** use meaningful actions and appropriate granularity.
4. **Select access-control models:** RBAC, ABAC, ReBAC, capabilities, or combinations.
5. **Define resource scopes:** tenant, owner, organization, project, and instance.
6. **Design the policy language:** typed attributes, pure expressions, default deny, and combining semantics.
7. **Identify enforcement points:** APIs, DSL dispatchers, data layers, plugins, and background jobs.
8. **Build PEP/PDP/PAP/PIP:** separate decisions, enforcement, administration, and attribute lookups.
9. **Ensure fail-safe behavior:** handle timeouts, missing attributes, stale policies, and `Indeterminate`.
10. **Design delegation and service identity:** preserve actor chains, scope, and expiry.
11. **Integrate workflow states:** check transitions and re-check before commit.
12. **Build auditing/explanation:** reason codes, policy versions, correlation, and tamper resistance.
13. **Manage policy lifecycle:** review, simulate, publish, monitor, and rollback.
14. **Design caching/revocation:** complete cache keys, TTLs, and invalidation.
15. **Test thoroughly:** positive, negative, tenant isolation, bypass, concurrency, and policy regression tests.
16. **Instrument operations:** latency, error rates, cache hits, attribute lookups, and audit completeness.
17. **Roll out incrementally:** observe decisions first, enforce under control, then expand across resources/actions.

## 30. Conclusion

Operation authorization in a DSL determines which subject can perform which action on which resource in a given context. A reliable model requires clear principal identity, actions, and resources, trusted context, deterministic policy semantics, and enforcement across every access path.

RBAC fits role-based permission management; ABAC expresses attribute-based conditions; ReBAC checks relationships; capabilities grant narrow authority for an operation or resource. Models can be combined, provided default deny, fail-safe behavior, scoping, and combining rules are explicit. Policies must be versioned, reviewed, audited, and tested across both permitted and denied paths. When authorization is enforced across the runtime, data layer, and DSL operation dispatcher, the system can protect data and actions consistently.
