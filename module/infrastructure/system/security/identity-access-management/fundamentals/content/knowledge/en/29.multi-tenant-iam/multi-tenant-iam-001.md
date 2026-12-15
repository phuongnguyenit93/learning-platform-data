# Tenant isolation: isolating tenants in multi-tenant IAM systems

## 1. What is a tenant and why must it be isolated?

In a multi-tenant application, multiple organizations or customer groups use the same product, yet each tenant has its own data and administrative scope. For example, An Binh Company and Minh Hai Company both use a contract management service. The two companies may run on the same server cluster, but the accounts, contracts, SSO configurations, and authorization decisions of one company must not automatically affect the other.

**Tenant isolation** is the practice of maintaining that boundary across every access path. In IAM, the boundary does not exist solely in business data. It also encompasses identities, memberships, roles, policies, login sessions, credentials, workload identities, and administrative activities.

A single user can be a member of multiple tenants. Therefore, "logged in" does not answer "which organization is the user acting for" or "what are they allowed to do in that organization."

This lesson uses a running scenario:

- Tenant `tenant-an-binh` owns contract `contract-417`.
- Lan is an administrator at An Binh and a viewer at Minh Hai.
- Minh Hai has another user who also holds a role named `admin`.
- A background worker exports contracts on behalf of each tenant's request.

The core requirement is: Lan's permissions at An Binh do not follow Lan to Minh Hai; Minh Hai's `admin` role cannot open An Binh's contracts; and the background worker must also respect the same boundary.

## 2. Authentication, authorization, and tenant isolation are three distinct questions

| Question | Meaning | Example |
| --- | --- | --- |
| Who is the principal? | Authenticating the user or workload identity | A valid session identifies Lan as user `user-73` |
| What is the principal allowed to do? | Authorizing by action, resource, and conditions | Lan is allowed to read contracts within a defined scope |
| Which tenant does the decision belong to? | Isolating the scope of memberships, permissions, and resources | Permissions are evaluated for `tenant-an-binh` |

A valid token does not implicitly grant access to any tenant named in the URL. Likewise, having a `tenant_id` column on a resource does not protect data by itself if the application forgets to apply that column during queries.

The condition to allow reading a tenant-owned resource can be expressed as:

```text
ALLOW =
    identity_is_authenticated
    AND tenant_context_is_accepted
    AND principal_has_valid_relationship_with_tenant
    AND resource_belongs_to_correct_tenant_scope
    AND policy_permits_action
```

This is a mental model for a standard tenant access path. Systems that support cross-tenant resource sharing must add an explicit sharing relationship rather than bypassing the scope condition.

## 3. Clearly defining the boundaries to protect

### 3.1. Identity and membership

Global identity and membership within a tenant are two distinct concepts.

```text
User
  id = user-73

Membership
  user = user-73, tenant = tenant-an-binh, state = ACTIVE
  user = user-73, tenant = tenant-minh-hai, state = ACTIVE

RoleAssignment
  membership at An Binh  -> tenant_admin
  membership at Minh Hai -> contract_viewer
```

Separating these concepts allows the system to revoke Lan's permissions at An Binh without necessarily deleting Lan's global identity or membership at Minh Hai.

A role name is not a permission scope. A record that only says `user-73 -> admin` lacks essential context if that role is intended for a specific tenant.

### 3.2. Federated identities and authentication configuration

A tenant may use its own identity provider for SSO login. The system needs to know which federation configuration was established by an authorized administrator for which tenant.

For identities from external providers, an email address should not be treated as a sufficient unique key to identify a principal. A mapping typically needs to consider both the identity issuer and the subject identifier at that issuer; membership in a tenant remains the application's own data.

A self-asserted claim such as `organization=an-binh`, an email with a matching domain, or a callback parameter does not automatically create membership. Verifying the identity source and the tenant onboarding process must follow explicit rules.

### 3.3. Resources and administrative configuration

Beyond contracts or invoices, the following objects also require ownership scope:

- Custom roles, authorization policies, and user groups.
- Tenant SSO configurations, MFA rules, and session settings.
- API keys, integration clients, webhooks, and connection credentials.
- Audit logs, data export reports, and file storage.

If an SSO administration screen only checks "the user is an admin" without checking tenant scope, a bug could allow one tenant to modify another tenant's login mechanism. This is an isolation failure even when no business data query has occurred.

## 4. Establishing a trustworthy tenant context

### 4.1. Client-supplied data is only a tenant selection request

The tenant may appear in the hostname, path, headers, or request body:

```http
GET /tenants/tenant-an-binh/contracts/contract-417
X-Tenant-ID: tenant-an-binh
```

These values indicate where the client wants to operate. They do not prove the client is authorized to operate there.

A request processing flow needs to:

1. Authenticate the user or workload.
2. Read the requested tenant from the request.
3. Verify that the tenant exists and is in a serviceable state.
4. Verify that the principal has a valid access relationship with that tenant.
5. If the credential is tenant-scoped, verify that its scope matches the request.
6. Construct a verified tenant context for downstream layers to use.

If a request carries conflicting tenant IDs—for example, the URL specifies An Binh while the token specifies Minh Hai—the system must handle it according to an explicit contract and reject mismatched cases. Never silently pick one value just to let the request proceed.

### 4.2. Context should be passed explicitly

A context object may contain:

```text
TenantContext
  tenantId
  actorId
  membershipId or serviceGrantId
  authenticationContext
  correlationId
```

The context is created after validation and passed to authorization decision points, data queries, audit logging, or downstream service calls.

Individual functions should not re-read `X-Tenant-ID` on their own and treat it as trusted data. When a required context is missing, the execution path must deny or fail; never fall back to the first tenant, a default tenant, or the previous request's tenant.

In concurrent execution models, global variables or shared state can leak context between requests. If a thread-bound or task-bound context mechanism is used, you must understand how it is propagated and cleared across thread switches, thread reuse, or asynchronous execution.

### 4.3. Tokens with tenant claims still require proper verification

A tenant claim is only valid after the token has been verified according to the system's contract, including checks such as signature, issuer, audience, and expiration.

Even after that, the meaning of the claim must still be evaluated:

- Is this token bound to a single tenant, or does it represent an identity allowed to select among tenants?
- What scope do the roles inside the token have?
- Has the membership state changed since the token was issued?
- Is the receiving service the intended audience permitted to accept this token?

Never decode the payload and immediately use `tenant_id` or `roles` as an authorization decision.

## 5. Checking permissions together with resource ownership

Consider the contract-reading flow. The following pseudocode illustrates the order of checks, not a complete framework implementation:

```text
function readContract(request, credential):
    actor = authenticateAndValidate(credential)

    requestedTenant = request.path.tenantId
    context = establishTenantContext(actor, requestedTenant)

    contract = contractRepository.findByTenantAndId(
        context.tenantId,
        request.path.contractId
    )

    if contract is absent:
        return responseForUnavailableResource()

    if not policyAllows(context, "contract:read", contract):
        return responseForDeniedAccess()

    auditRead(context, contract.id)
    return contract
```

The key point is that the repository accepts both the tenant and the resource ID. Having an unpredictable resource ID does not replace permission checks.

Illustrative SQL statements with named parameters:

```sql
SELECT id, tenant_id, title, state
FROM contract
WHERE tenant_id = :tenant_id
  AND id = :contract_id;

UPDATE contract
SET state = :new_state
WHERE tenant_id = :tenant_id
  AND id = :contract_id;
```

Here `:tenant_id` is taken from the verified context, never directly from an arbitrary field in the payload.

The tenant filter only restricts the set of candidate resources retrieved. It does not replace business conditions such as "only the contract owner may edit" or "viewers may only read published versions."

When creating a resource, the server must assign or verify the owning tenant. When updating, users must not be allowed to transfer ownership to another tenant by submitting `tenant_id` in a normal update object.

For list-of-IDs access, every item must be checked within the same permitted scope. Checking the tenant on only the first item and then processing the entire list is insufficient.

## 6. Storage model choices do not replace IAM

| Model | Storage boundary | IAM considerations |
| --- | --- | --- |
| Shared table with `tenant_id` | Tenants share data tables | Tenant scope must be consistently enforced across reads, writes, and data relationships |
| Separate schema per tenant | Each tenant has its own schema namespace | Schema selection and connection privileges must still derive from a valid context |
| Separate database per tenant | Each tenant has its own database | Must prevent connecting to the wrong tenant and restrict service identities |
| Separate environment or infrastructure account | Adds deployment and infrastructure permission boundaries | Still requires user, tenant, and action checks in the application |

No single option fits every product. Operational cost, per-tenant recovery needs, required isolation level, and multi-environment management overhead all influence the decision.

With shared-table data, database constraints can help prevent cross-tenant linking. For example, a contract line item carrying `(tenant_id, contract_id)` should reference a contract within the same tenant rather than referencing `contract_id` alone.

Uniqueness must also be properly scoped. If group names only need to be unique within a tenant, the constraint should express `(tenant_id, group_name)` rather than inadvertently forbidding two tenants from using the same group name.

Some databases provide row-level security policies as an additional defense layer. The effectiveness of this layer depends on the policy definition, connection roles, policy-bypass privileges, and how context is set for each unit of work. It must be tested alongside the application, not merely enabled and assumed to guarantee isolation.

IAM isolation also does not equate to compute resource isolation. Rate limits, queues, and usage quotas reduce operational noisy-neighbor impact between tenants, but they do not prevent cross-tenant data reads on their own.

## 7. Roles and policies must be tenant-scoped

In RBAC, a role assignment should be understood in the form:

```text
(principal, tenant, role)
```

For example:

```text
(user-73, tenant-an-binh, tenant_admin)
(user-73, tenant-minh-hai, contract_viewer)
```

The name `tenant_admin` indicates administrative scope within one tenant, not platform-wide administration. Operations such as modifying another tenant's details or changing global operational policies must belong to separate platform permissions.

In ABAC, tenant attributes of the principal, resource, and context can participate in the decision:

```text
allow contract:read when:
    membership.state == ACTIVE
    membership.tenantId == context.tenantId
    resource.tenantId == context.tenantId
    role permits reading contracts
    other business conditions are satisfied
```

Attributes used for authorization decisions must come from trusted sources. If a client can freely submit `resource.tenantId` or `role=admin` without server verification, a formally correct policy expression can still yield the wrong outcome.

Role assignment authority must also be controlled: a tenant administrator must not be able to create or assign platform privileges simply by picking a role name in a request.

## 8. Tenant switching, sessions, and permission revocation

When Lan switches from An Binh to Minh Hai, the application must re-establish the context and recompute permissions. Changing only the organization name in the UI is not enough.

A tenant-switching flow can perform:

1. Receive the target tenant selection request from Lan.
2. Re-verify membership in the target tenant.
3. Establish the context or issue session/token credentials appropriate to the design.
4. Refresh the displayed data and permissions for the target tenant.
5. Ensure subsequent requests do not continue using the previous tenant's permissions.

If a user opens two tabs for two tenants, each request must still represent its scope consistently. A single "currently active tenant" variable shared across the entire session can cause confusion between tabs if the design does not account for this case.

When a membership is suspended or a role is revoked, stale permissions may persist in tokens, caches, or queued jobs. The system must define the acceptable propagation window for changes to take effect and the enforcement mechanism—such as checking current state, invalidating caches, or limiting the lifetime of permissions captured in tokens.

Never assume that deleting a membership record immediately invalidates every copy of permissions already issued.

## 9. Maintaining boundaries beyond synchronous APIs

### 9.1. Caches and authorization results

Cache keys for data or permissions must include the full scope of the cached value.

```text
Insufficient:
  contract:417
  permissions:user-73

Better scoped:
  contract:tenant-an-binh:417
  permissions:tenant-an-binh:user-73:<policy-version>
```

Exact key patterns vary by system. The rule is never to allow a result computed for one tenant to be reused for another. If a decision also depends on the action, resource state, or other conditions, the key and invalidation mechanism must reflect those dependencies as well.

### 9.2. Queues and background jobs

A contract export job must carry enough information for the consumer to identify the tenant, requesting principal, action, and data scope.

```text
ExportJob
  tenantId = tenant-an-binh
  requestedBy = user-73
  operation = export_contracts
  selection = ...
```

A message containing a tenant ID does not create authorization by itself. The consumer must verify the message source and enforce the defined authorization model. Some systems require re-checking permissions at execution time; others use a bounded delegated grant issued at job creation. That choice must be stated explicitly, especially when membership is revoked while the job is queued.

Regardless of the model, the worker must restrict queries and output files to the accepted tenant. A missing tenant must never be interpreted as "export everything."

### 9.3. Internal services and workload identities

A service capable of accessing multiple tenants can easily become a confused deputy executing unauthorized requests on behalf of a caller. Beyond authenticating the calling service, the receiving service must know the target tenant and why the caller is authorized to request that action.

If a workload only serves An Binh, its permissions should be restricted to An Binh. For multi-tenant workloads, each request still needs tenant and delegated-action checks; never treat a service account's technical privilege as the requester's business permission.

### 9.4. Search, files, and integration channels

Frequently overlooked access paths include:

- Tenant filters in search engines and aggregate reports.
- Subscription and event scopes on real-time connections.
- Authorization to generate file download URLs, along with URL scope and expiration.
- Webhook destinations and integration credentials belonging to each tenant.
- Sensitive data written to logs or exposed in error messages.

A folder name or object prefix is merely data organization unless backed by corresponding permission checks. Checking permissions on a list screen does not protect a file download URL called directly.

## 10. Support access and intentional cross-tenant access

Certain operations need to cross normal tenant boundaries, such as incident support or platform operations. Those operations require a dedicated, scoped, and auditable authorization path.

A design may require:

- Dedicated platform identities, separated from tenant administrator roles.
- Grants scoped to the exact tenant, action set, and required time window.
- Step-up authentication or approval when required by sensitivity.
- Recording the actual actor, target tenant, reason, and support ticket ID.
- Revoking the grant and ending the privileged context once handling is complete.

If support acts on behalf of a user, audit logs must distinguish the real actor from the impersonated user. Logging only the impersonated identity erases accountability.

Avoid introducing a parameter like `ignoreTenant=true` on regular APIs. Cross-tenant access must be governed as a distinct capability, not a convenience branch triggered from a request.

For legitimate resource sharing between two tenants, the design must represent the sharing party, recipient, resource, shared actions, and revocation conditions. Members of the receiving tenant do not thereby become members of the owning tenant.

## 11. Walkthrough of a cross-tenant access bug

An initial API receives:

```http
GET /contracts/contract-417
Authorization: Bearer <Minh Hai user token>
```

The server validates the token, sees the user holds the `contract_viewer` role, and then queries the contract by ID. An Binh's contract `contract-417` is returned.

Each individual piece can appear valid: the token is valid, the role permits reading, and the ID exists. Yet the binding between principal, tenant, and resource was missing.

The design fix is:

1. Establish the permitted tenant for the request.
2. Look up the contract within that tenant's scope.
3. Evaluate read permission in the right tenant and on the right contract.
4. Apply the same principle to detail views, updates, search, and file downloads.
5. Add adversarial tests between two tenants.

Returning "not found" versus "forbidden" should match the API contract and resource-existence disclosure policy. Either way, never return content or sensitive metadata before authorization checks complete.

## 12. Testing boundaries with at least two tenants

Use An Binh and Minh Hai with separate data, roles, and memberships. Include cases with colliding local IDs to catch faulty uniqueness assumptions.

| Scenario | Expected outcome |
| --- | --- |
| An Binh viewer reads an An Binh contract within granted scope | Allowed |
| Minh Hai viewer swaps ID to read an An Binh contract | Does not receive An Binh data |
| Lan switches from An Binh admin role to Minh Hai tenant | Retains only Lan's Minh Hai permissions |
| URL specifies An Binh while credential is scoped to Minh Hai | Request rejected per contract |
| Request missing tenant on a tenant-required path | Does not fall back to a default tenant to continue |
| Update payload attempts to change contract's `tenant_id` | Does not transfer resource via normal update path |
| List query or export includes IDs from both tenants | Does not process resources outside permitted scope |
| Cache warmed with An Binh data then receives Minh Hai request | Does not return An Binh data or permissions |
| Background job has missing or invalid tenant context | Does not execute a global query |
| Minh Hai admin calls API to modify An Binh SSO config | Does not modify An Binh's configuration |
| Membership revoked while token or job still exists | Behavior matches published revocation policy |
| Two requests for two tenants execute concurrently | Context is not swapped between requests |

Beyond HTTP responses, observe actual side effects: which records were modified, which files were created, which events were emitted, and which tenant was logged in audit. A rejected response after a side effect has occurred is still an isolation failure.

## 13. Design red flags to watch for

The following signs often indicate that tenant boundaries are not thoroughly enforced:

- Checking the tenant only in the UI without server-side checks.
- Sharing a single `isAdmin` flag for both tenant admins and platform admins.
- Letting each repository decide independently whether to filter by `tenant_id`.
- Relying on email, domain name, or unguessable IDs instead of membership verification.
- Internal services trusting any tenant ID passed by an authenticated caller service.
- Caches, background jobs, and file download paths lacking tenant scope.
- Allowing a tenant field in payloads to alter data ownership.
- Having no tests exercising two independent tenants.

The goal of multi-tenant IAM design is to make tenant scope explicit across membership identities, permissions, request contexts, and resource ownership. That boundary must hold all the way to where data is read, modified, or sent externally.
