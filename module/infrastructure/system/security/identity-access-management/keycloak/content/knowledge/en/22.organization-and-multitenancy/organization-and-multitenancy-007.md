# Multi-Organization Users and Active Context

In a B2B platform, one person can work for multiple organizations simultaneously. Lan may be an administrator at Acme while only a learner at Globex. Sharing a single account makes the experience smoother, but also raises a mandatory question for every operation: **in which organization and under which permissions of that organization is the current request acting?**

The membership list and the active context are not the same piece of data. Membership describes a user's relationships with organizations; active context identifies the scope that a single request or application session is currently using.

This lesson references Organizations in Keycloak 26.8.2. Scope, mapper, and membership management capabilities must be verified against the exact deployed version. Examples apply across platforms and do not depend on Java or Spring.

## 1. One Identity, Multiple Relationships, and Multiple Permission Sets

Suppose Lan is a user in the `learning-b2b` realm:

| Organization | Relationship | Product Permissions |
|---|---|---|
| Acme | Member | Manage classes and invite learners |
| Globex | Member | View assigned courses |
| Initech | Not a member | No membership-based access |

The issuer/subject pair identifies Lan within the realm's identity space. That pair alone does not identify which tenant is currently in use or which permissions apply in which tenant.

Under the Organizations model, a realm user can be linked to multiple organizations; managing memberships does not require creating a new local user per organization. See [Keycloak 26.8.2 Managing members](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_managing_members).

At least three pieces of data must be distinguished:

```text
Identity: Who is Lan in the realm?
Memberships: Which organizations does Lan belong to?
Request context: What is Lan doing in which organization?
```

Do not store a global user attribute like `currentOrganization=acme` and use it across every application and every tab. A user may have Acme open in one tab and Globex in another. A silently mutating global field can cause requests to be processed in the wrong context.

## 2. Active Context Belongs to a Specific Execution Path

An active context can be represented by the application via a route, a server-side session, or an explicitly designed request state. Regardless of the representation, the server must still validate it against identity and permission evidence.

Route examples:

```text
/tenants/acme/courses
/tenants/globex/courses
```

The name `acme` in the URL is a tenant selection. It is not yet proof that Lan belongs to Acme. The API must map the route to a known tenant, then verify membership and the requested action.

A server-verified context might contain:

```text
issuer
subject
active_tenant_id
organization_id or appropriate mapping
permission source used for evaluation
evidence timestamp/version if managed
```

This is an application conceptual structure, not a mandatory claim set or a standard Keycloak active-organization field.

If the tenant appears simultaneously in the path, header, and request body, there must be a single authoritative source or a rule rejecting conflicts. Do not authorize against an Acme header and then use `tenantId=globex` from the body to write data.

## 3. Requesting Organization Scopes to Obtain Appropriate Token Context

Keycloak provides mechanisms to put organization information into tokens via scopes and mappers. Per the 26.8.2 documentation, the primary request forms include:

| Scope Form | Purpose |
|---|---|
| `organization` | Selects a single organization context; if multiple memberships exist, an organization selection step may be needed during authentication |
| `organization:acme` | Requests the organization with alias `acme` |
| `organization:*` | Requests information about the organizations of which the user is a member |
| Multiple specific scopes | E.g., `organization:acme organization:globex`, depending on version capabilities |

Do not arbitrarily mix different scope forms in the same request. That version's documentation states that requests with a non-existent alias or non-matching membership are rejected. See [Mapping organization claims](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_mapping_organization_claims).

Illustrative authorization request excerpt:

```text
client_id=learning-portal
response_type=code
scope=openid organization:acme
```

This shows only the organization-related portion. A real login transaction must still include the redirect URI, state, PKCE, and OIDC constraints appropriate to the client type.

### 3.1. Mappers Decide Which Data Is Emitted

Do not assume IDs, groups, roles, or all organization attributes are present in tokens by default. Configure the mapper and target token type per the application contract. For example, the option to include the organization ID in the claim must be enabled if the API relies on that ID.

Information appearing in the frontend's ID Token does not mean the access token sent to the API contains the same data. Verify the exact token and mapper for the resource server.

### 3.2. Refresh Is Not a Default Organization-Switch Command

Do not assume calling `updateToken()` or refreshing an existing token switches from Acme to Globex. Token refresh and changing scopes/context have their own protocol constraints.

The application must initiate an authorization request with the desired organization or use a context-switching mechanism explicitly supported by the version and library. SSO can spare the user from re-entering a password, but the application must still receive and verify the new transaction result.

## 4. Two Token Models to Choose Intentionally

### 4.1. Token Containing One Organization Context

Example payload excerpt after appropriate mapper configuration:

```json
{
  "organization": {
    "acme": {
      "id": "organization-id-acme"
    }
  }
}
```

This token carries Acme information in the organization claim. The API can require that the organization matching the request's tenant be present per the chosen contract.

The advantage is that usage scope is easier to reason about. When switching organizations, the application must obtain matching new evidence; do not merely update the organization name in the UI and keep sending the old token.

However, selecting a single organization scope does not by itself prove that all roles in other claims are restricted to that organization. Check the actual mappers and permission sources.

### 4.2. Token Containing Multiple Organizations

Illustrative example:

```json
{
  "organization": {
    "acme": {
      "id": "organization-id-acme"
    },
    "globex": {
      "id": "organization-id-globex"
    }
  }
}
```

The token represents multiple relationships; it does not pick one active organization for every request. The API still receives a specific tenant choice and validates the request within that scope.

Do not pick the first element of the object as a default tenant. Serialization order is neither a user choice nor an authorization rule. If a single context cannot be determined unambiguously per contract, the application must ask for explicit selection or deny the operation.

| Criterion | Single Organization in Token Context | Multiple Organizations in Token |
|---|---|---|
| Context switching | Usually requires obtaining a matching new token/context | Can use request selection if contract permits |
| API responsibility | Match tenant to token context and corresponding permissions | Select the right organization within multi-organization evidence |
| Risk to avoid | Old token used after UI switched | Merging memberships/permissions across organizations into shared rights |
| Emitted data | Can limit unnecessary organization info | Can expose more metadata if mappers emit broadly |

## 5. Permissions Must Be Read in the Exact Organization

A particularly dangerous bug is collecting roles from multiple organizations into a flat set and checking `admin` without preserving the role's origin.

Suppose permission data means:

```text
Acme:   course-manager
Globex: learner
```

If the backend turns that into:

```text
Lan has roles: course-manager, learner
```

and applies `course-manager` to Globex, the tenant boundary is lost.

### 5.1. Be Careful with Flat Role Claims

Keycloak 26.8.2 documentation describes mappers placing group role mappings inside the `organization` claim per organization. At the same time, standard top-level role claims may contain roles from groups, including organization groups, under current mapping mechanisms. Therefore, do not assume a top-level role always shares the same scope as the active organization. See [Organization groups and token mapping](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_managing_groups_).

The application needs an explicit permission source contract, such as:

- Reading roles under the appropriately mapped organization context.
- Or looking up entitlements in a permission system keyed by subject and tenant.
- Or querying a PDP with a trusted tenant/resource context per design.

Do not take a role with unclear scope to infer tenant permissions. A platform-wide admin role, if the product has one, must also be designed and controlled explicitly, not emerge from dropping the organization dimension.

### 5.2. Membership Is Not Automatically Administrative Privilege

A user invited into an organization or added via an IdP may only need basic rights. Rights to invite others, grant roles, or manage billing are separate permissions.

Do not turn every member of an organization into an admin in the application merely because their identity was authenticated by an enterprise IdP.

## 6. APIs Must Construct a Verified Tenant Context

Conceptual processing flow:

```text
handleRequest(request):
    identity = verifyAccessToken(request.token)
    tenant = resolveKnownTenant(request.route)

    requireTenantIsActive(tenant)
    requireOrganizationEvidenceMatches(identity, tenant)

    permissions = resolvePermissionsFor(identity, tenant)
    requirePermission(permissions, request.action, request.resource)

    return executeWithinTenant(tenant, request.resource)
```

`verifyAccessToken` includes verifying issuer, audience, integrity, and expiration per the token contract. Do not read an unverified payload and treat the organization claim as evidence. Issuer/audience validation requirements are emphasized in [JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.9).

`requireOrganizationEvidenceMatches` does not necessarily just read a claim. Membership source and freshness depend on product requirements. However, the outcome must bind to the request's tenant, not merely confirm the user belongs to at least one arbitrary organization.

For database data, the tenant condition must still accompany the operation:

```sql
SELECT id, title
FROM courses
WHERE tenant_id = :authorized_tenant_id
  AND id = :course_id;
```

A token containing Globex does not automatically make a query omitting the tenant condition safe. Background jobs, file stores, search indexes, and caches must also maintain corresponding scoping.

### 6.1. If No Valid Context Exists

Do not automatically fall back to the first tenant found just to make the request succeed. That could cause a write to happen in a different organization from what the user is looking at.

For sensitive actions, return an error or require context selection; when membership has been revoked, the application must drop the invalid selection and guide the user to choose another organization according to available capabilities.

## 7. Switching Organizations Is an Application Transaction

Switching from Acme to Globex should have clear states:

```text
Using Acme
    -> User selects Globex
    -> Confirming/obtaining Globex context
    -> Receiving and verifying matching evidence
    -> Activating Globex and loading Globex data
```

If obtaining the context fails, the UI must know which state it is in. Do not display a Globex header while continuing to execute operations with Acme permissions/context without informing the user.

A practical sequence includes:

1. Record the target organization and switch transaction in the appropriate session/tab scope.
2. Pause write operations that depend on an unresolved context.
3. Obtain or confirm the new token/context per the chosen model.
4. Verify the received organization matches the target organization and expected identity.
5. Swap displayed permission sets and organization-bound data.
6. Handle caches and in-flight requests per explicit rules.

### 7.1. Requests Sent Before Switching Still Have Their Own Context

An Acme request may complete after the user has already switched the UI to Globex. That does not mean the server processed wrongly: the request may have been validly sent for Acme earlier.

The issue is that the frontend must not render an Acme response onto a Globex screen. Attach a tab-context version identifier to each switch, and apply responses only when both tenant and version still match the issued request.

Canceling browser requests avoids unnecessary processing, but does not guarantee the server did not execute the effect. For writes, explicit tenant parameters, clear transaction outcomes, and idempotency/reconciliation mechanisms remain necessary if required by business logic.

### 7.2. Return URLs and State Must Also Preserve the Target

If switching organizations triggers an authorization round-trip, bind the transaction to the desired organization via controlled state. Do not trust an arbitrary `organization` or `returnTo` parameter in the callback to decide permissions or redirect to an arbitrary URL.

When the callback completes, verify the outcome before updating active context. A stale transaction arriving late must not overwrite a newer user selection.

## 8. Multiple Tabs, Multiple Applications, and Shared Sessions

One person can have open:

```text
Tab 1: Acme / class management
Tab 2: Globex / taking assigned courses
Another app: Acme / reporting
```

A shared SSO session does not force all three windows to share one active organization. Decide whether the product allows independent contexts or synchronizes selections; then implement intentionally.

If `localStorage` holds a single `activeTenant` shared across all tabs, a change in tab 2 can affect tab 1. Do not view this as merely a display glitch: a callback or API helper reading a global variable at send time could select the wrong tenant for an operation the user just prepared.

One approach is keeping context per tab/route and passing the tenant explicitly into operations that need it. If cross-tab synchronization is desired, handle change events and halt or re-confirm operations being prepared under the old context.

Different applications must also not infer active context solely from the user having SSO. Each application needs appropriate scope, callback, and selection-handling contracts.

## 9. Caches, Background Jobs, and Logs Must Carry the Tenant Dimension

### 9.1. Data and Decision Caches

The following caches typically require tenant context in their keys or an equivalent partitioning mechanism:

- Course lists and object details.
- User permission sets.
- Resource/scope decisions.
- Membership lookup results.
- UI state containing organization-specific data.

Keys containing only the subject can cause Acme results to be used for Globex. Keys containing only the resource ID are also insufficient if business IDs are unique only within each tenant.

When switching context, it is not strictly necessary to wipe all application-wide data, but old data and permissions must be prevented from being used out of scope. Cache lifetimes must still satisfy permission revocation requirements.

### 9.2. Background Jobs and Messages

When a request creates an asynchronous job, the message must carry the verified tenant and actor details required for auditing by design. Workers must not fetch the tenant from a global "active" variable at execution time.

Determine whether the job uses permissions at creation time or must re-evaluate before running. For jobs executing hours later, memberships or permissions may have changed. A long-lived bearer token stored in a message does not solve this problem by itself.

If using connection pools or database session mechanisms with tenant context, ensure context is set and cleared properly per unit of work; never let a subsequent request inherit the previous tenant's state.

### 9.3. Auditing Actual Actions

Logs should record subject/issuer, verified target tenant, action, resource, and outcome. Organization ID and correlation IDs can be added, without needing to store every membership or full tokens.

Log both the requested tenant and resolved tenant when investigating mapping failures, with appropriate data access controls. A log entry with only a username and generic route cannot explain an incident spanning two organizations.

## 10. Membership Changed While the User Is Working

Removing Lan from Acme should not necessarily lock the entire account if Lan still has a valid relationship with Globex. Distinguish organization permissions from global user status.

At the same time, managed accounts have their own lifecycle constraints; removal can affect user existence depending on configuration. Operators must understand the membership type before using deletion as a narrow-scope revocation tool.

Issued tokens and cached decisions may continue reflecting old state. For fast blocking requirements, put an appropriate check or invalidation mechanism at enforcement points; do not merely wait for the UI to refresh the organization list.

If Acme is disabled in the product, APIs must check tenant status per contract. Do not assume changes propagate to all tokens, gateways, and caches instantaneously.

The application must also update the user's selection: do not present Acme as an available context if current evidence no longer permits it. However, an error refreshing the list must not automatically pick Globex for a write operation targeting Acme.

## 11. Meaningful Verification Scenarios

A good test suite uses the same user with differing permissions across organizations, rather than only two completely separate users.

| Scenario | Observable Outcome |
|---|---|
| Lan administers Acme, only learns in Globex | Acme admin permissions do not work in Globex |
| Single-context token sent for a different tenant | API rejects per contract, does not auto-switch tenant |
| Multi-organization token, request selects Acme | API uses only permissions applicable to Acme |
| Organization claim absent or missing required fields | Does not infer membership from email or display name |
| Two tabs using two organizations | Requests and responses do not mix context |
| Switching context while old request is still running | Old response does not update the new tenant's screen |
| Cache warm in Acme then switch to Globex | Stale data/decisions are not misused |
| Specific scope requests an organization outside membership | No token/context accepted against contract |
| Acme membership revoked | Acme permissions blocked within designed limit; other relationships handled properly |
| Acme job runs after tab switched to Globex | Worker still uses the job's tenant and defined permission rules |

Test bearer APIs, cookie sessions, gateways, and asynchronous flows if they are real access paths. A working organization switcher in the UI does not prove all backend layers preserve the right context.

## 12. Context Contracts Must Be Documented Explicitly

Integration documentation should define the membership source, which organization scope forms are used, what data mappers emit into access tokens, how active tenant is chosen, and which permission source is authoritative within that tenant.

It must also describe multi-tab behavior, membership changes, token/cache TTLs, and handling when context cannot be determined. When multiple tenant indicators appear in a request, establish a reconciliation rule instead of letting each layer pick a different source.

The multi-organization model operates safely when a single identity can hold multiple relationships while every action uses only the permissions of the verified scope. Active context is a request and application session constraint that must be verified, not merely the organization name displayed on screen.