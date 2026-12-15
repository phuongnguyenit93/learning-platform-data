# Organization Claims in Tokens and Resource Constraints

## 1. An Organization Claim Alone Does Not Create Data Isolation

An access token may state that a user belongs to the Acme organization. The API must still determine which tenant the current request is operating on and which tenant the accessed resource actually belongs to.

A dangerous mistake is checking only that the token has an organization and then allowing objects to be read by ID:

```text
Token has organization -> allow reading any documentId
```

That check drops the relationship between principal, organization, action, and resource.

A sound decision must connect all parts:

```text
Valid token
AND caller is permitted in the selected tenant
AND caller has permission for the action in that tenant
AND the resource belongs to that tenant's scope
AND all remaining business conditions are met
```

In Keycloak, Organizations helps model organizations and memberships within a realm. Claims placed in tokens are inputs to the authorization contract; the API remains the enforcement point for data constraints.

## 2. Distinguish Organization, Tenant, and Resource

These three concepts can be mapped to one another but are not automatically identical:

| Concept | Meaning | Example |
| --- | --- | --- |
| Organization | Organizational entity in the identity model | Acme in Keycloak |
| Tenant | Data or business boundary in the application | Acme's billing workspace |
| Resource | Specific object being accessed | Invoice `INV-1042` |

One application may map one organization to one tenant. Another application may need multiple workspaces inside one organization. Define this relationship explicitly rather than inferring it from matching display names.

Contract example:

```text
Keycloak organization ID: org-acme-id
Application tenant ID:   tenant-acme
Mapping:                 org-acme-id -> tenant-acme
```

If the application uses the organization ID directly as the tenant key, store and check it consistently. If there is a separate mapping table, that table is security data that must be governed and audited.

Organization name, alias, and email domain serve different purposes. Do not use a mutable display name as the sole key for data isolation.

## 3. Putting Organization Information into Tokens

Having organizations in a realm does not guarantee every token automatically carries organization claims.

Check the relevant components on the Keycloak version in use:

1. Organizations capability and memberships are configured.
2. The organization client scope and protocol mappers are attached to the right client.
3. Login or token requests include the appropriate scope per design.
4. Whether the mapper places the claim into the access token received by the API or only into the ID token or elsewhere.
5. Claim format and granularity satisfy the API's contract.

In versions supporting the corresponding organization scope options, you may encounter:

| Scope Form | Meaning to Verify in Deployment |
| --- | --- |
| `organization` | Requests organization context according to flow behavior |
| `organization:<alias>` | Requests context for a specified organization |
| `organization:*` | Requests information about multiple or all memberships per supported capability |

Exact syntax and behavior must be verified against the version, mapper, and flow in use. Do not treat a caller-requested scope as a command that self-grants membership or bypasses organization access conditions.

The presence of the string `organization` in the token's `scope` claim also does not substitute for inspecting the actual organization claim needed for the decision.

Specifically, information appearing in a web app's ID token does not mean the access token sent to the API carries the same data. Inspect the right token type on the actual request path.

## 4. Reading Claims According to an Agreed Schema

One claim shape you may encounter when configured appropriately is an object keyed by organization alias containing data such as ID inside:

```json
{
  "iss": "https://sso.example.com/realms/b2b",
  "sub": "<user-id>",
  "aud": ["invoice-api"],
  "organization": {
    "acme": {
      "id": "org-acme-id"
    }
  }
}
```

This is an illustrative excerpt, not a guarantee that every mapper or version emits the exact same schema. Inclusion of IDs or additional attributes may depend on mapper options.

The API needs to specify:

- Exact claim name.
- Data type and required fields.
- Which value serves as the stable identifier.
- Whether the claim represents one active organization or a set of memberships.
- How missing, empty, mistyped, or multi-element claims are handled.
- Source and meaning of any additional attributes.

Do not take the first element in an object or list as the active tenant. Data ordering is not a security decision.

If the same API accepts tokens from multiple clients, ensure those tokens conform to the accepted claim profile. A claim with the same name generated from a different source does not automatically carry the same authorization semantics.

## 5. One Active Organization and a Set of Memberships Are Two Different Contracts

### Single-Tenant-per-Token-Context Contract

An application may design tokens or sessions bound to a single selected organization. The API requires the request's tenant to match that context.

Custom-designed claim example:

```json
{
  "active_tenant_id": "tenant-acme"
}
```

`active_tenant_id` is an illustrative application-designed name, not a default claim guaranteed by Keycloak. The claim-issuing source must validate the choice; do not copy a caller-sent parameter into a claim and treat it as a permission.

This model clarifies context, but requires appropriate tenant-switching flows and issuance or confirmation of the new context.

### Multi-Membership Token Contract

A token may represent a user belonging to both Acme and Northwind. The request must then select a tenant, and the API confirms that tenant is in the permitted set.

```text
Memberships in token: Acme, Northwind
Request selects: Acme
=> proceed to check caller permissions in Acme

Request selects: Contoso
=> deny as outside the permitted set
```

Holding multiple memberships does not mean every action is permitted in every organization. Roles or permissions must still be evaluated within the exact scope.

If a request omits the tenant while the token holds multiple memberships, require an explicit selection or apply a defined, trustworthy rule. Do not guess from the first element, email, or access domain.

## 6. A Valid Signature Does Not Make Every Data Source an Authorization Authority

The API must validate signature, issuer, audience, expiration, and access token profile before using claims. However, it is also necessary to understand where claims originate.

A mapper can place data into tokens from sources with differing levels of trust. If a user-editable attribute is used to produce `tenant_id` or an admin role, a valid signature only proves Keycloak issued the data per that configuration; it does not fix a poorly designed authority source.

For claims used in authorization, determine:

| Question | Significance |
| --- | --- |
| Who can modify the data source? | Prevents users from self-escalating via profile edits |
| By what workflow is membership established? | Distinguishes invitations, administration, and email hints |
| Which clients receive the mapper? | Keeps contracts consistent across callers |
| Which attributes are emitted into tokens? | Avoids unnecessary data exposure and bloat |
| When the data source changes, how long do old tokens remain usable? | Determines revocation latency |

Do not treat an email domain or frontend-supplied organization ID as proof of membership. They can serve as selection inputs that must be verified against a trustworthy permission source.

## 7. Realm-Wide Roles Are Not Automatically Roles in Every Tenant

Suppose a token contains:

```json
{
  "organization": {
    "acme": {"id": "org-acme-id"},
    "northwind": {"id": "org-northwind-id"}
  },
  "resource_access": {
    "invoice-api": {
      "roles": ["invoice-admin"]
    }
  }
}
```

One cannot infer that the user is `invoice-admin` in both organizations. The role claim may describe application-wide permissions or come from a source lacking a tenant dimension.

The application must choose a model:

- The role truly has application-wide scope, governed as a cross-tenant privilege.
- Per-tenant permissions reside in a separate authorization source, evaluated against the selected organization.
- Tokens carry a designed per-tenant permission structure issued from a trusted source.

Example custom claim for the third option:

```json
{
  "tenant_roles": {
    "tenant-acme": ["invoice-admin"],
    "tenant-northwind": ["invoice-reader"]
  }
}
```

`tenant_roles` is merely an illustrative model, not a default Organizations structure. If used, build appropriate mapper contracts, data sources, and verification logic.

The mistake to avoid is multiplying every role across every membership. Administrative rights in Acme must not unlock administrative rights in Northwind.

## 8. Matching the Request's Tenant with the Resource's Tenant

Endpoint example:

```http
GET /tenants/tenant-acme/invoices/INV-1042 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

The API not only checks that the token permits `tenant-acme`; it must also verify that `INV-1042` truly resides in that tenant.

Processing flow:

```text
1. Validate the access token.
2. Read and validate the organization claim schema against the contract.
3. Determine the requested tenant from the route or application context.
4. Match the tenant against memberships or the active tenant.
5. Check action permissions within that tenant.
6. Look up the resource using both tenant and ID.
7. Check remaining business conditions.
8. Return data or perform update.
```

Query example:

```sql
SELECT id, tenant_id, status, version
FROM invoices
WHERE tenant_id = :authorized_tenant_id
  AND id = :invoice_id;
```

`:authorized_tenant_id` must come from the verification outcome, not merely copying a URL parameter.

If the token is bound to Acme while the request targets Northwind, the API must deny or require a context switch per design. Do not silently take the tenant from one source while other parts of the operation use another tenant.

When a resource lacks a tenant field in the data model, there must be a trustworthy ownership relationship or mapping to perform the equivalent check. Do not treat an unpredictable ID as a tenant boundary.

## 9. Constraints in the Database and Write Operations

Application-layer checks should be backed by consistent data design.

Useful options include:

| Design | Benefit |
| --- | --- |
| Keys or indexes on `(tenant_id, id)` where appropriate | Prevents reading the wrong object sharing a business ID |
| Foreign-key relationships preserving the tenant dimension | Prevents a tenant A record from referencing tenant B data |
| Queries with tenant conditions | Preserves scope across all reads and writes |
| Version checks or appropriate locking | Preserves consistency under concurrent state changes |
| Tenant immutable in ordinary endpoints | Prevents ownership transfer via mass assignment |

For example, an endpoint updating an invoice description should not let the caller simultaneously alter `tenant_id` or organization ID in the body. If transferring resources between tenants is a supported business operation, it is a specialized operation requiring permissions and checks on both source and destination sides per policy.

When an object can change tenants, tokens or permission caches keyed by the old resource ID may no longer represent the right context. The API must check the current tenant while handling links, shared permissions, and caches as part of the transfer workflow.

Evaluating permissions from an external service and updating the database do not form an atomic transaction by themselves. Conditions mandatory at write time, such as current tenant and object state, must be kept consistent via an appropriate mechanism.

## 10. Resource/Scope Permissions Must Bind to Data Boundaries

When using Authorization Services, tokens can carry permissions such as:

```json
{
  "authorization": {
    "permissions": [
      {
        "rsid": "<invoice-resource-id>",
        "scopes": ["read"]
      }
    ]
  }
}
```

This permission must be matched against the actual resource served by the endpoint. The API must maintain a mapping between the resource ID in the authorization system and the object's business ID and tenant.

Do not take an `rsid` sent by the caller in the body to evaluate authorization and then read a different invoice from the URL. Do not treat all resources with scope `read` as interchangeable.

If the permission does not carry a tenant dimension directly, ensure the resource mapping is unambiguous and verify current data. A resource that once belonged to Acme must not continue granting unauthorized access to Northwind data after a tenant transfer simply because the ID stayed the same.

An attribute like `tenant_id` on a resource is also not a tenant-comparison policy by itself. Know where that constraint is actually evaluated and test the API execution path.

## 11. Stale Tokens, New Memberships, and Permission Revocation

Claims in a token are typically a snapshot of information at issuance time. After a user leaves an organization or has roles changed, an already-issued JWT does not automatically mutate its contents.

Example:

```text
09:00 -> Token with Acme membership is issued
09:05 -> User is removed from Acme
09:06 -> API receives the still-unexpired old token
```

Effectiveness at 09:06 depends on validation, revocation, caching, and lifetime design. Do not assume modifying membership immediately blocks every request at an API doing local JWT verification.

Determine:

- Acceptable revocation latency.
- Access token and decision cache lifetimes.
- When live evaluation of membership or permissions is required.
- How high-risk operations are handled immediately prior to writes.
- How sessions are terminated and emergency blocks enforced when needed.

Introspection or online checks are only as good as the information and mechanism they actually evaluate. Do not infer that `active=true` proves current membership and all business conditions remain valid.

## 12. Caches, Lists, and Background Jobs

### Caches Must Preserve Authorization Context

A cache keyed solely by `resourceId` can return tenant A data to a tenant B caller if two requests happen to use the same key.

Data or decision caches must consider relevant dimensions such as issuer, tenant, resource, action, identity or permission set, and policy version per design. Not every cache needs every dimension, but prove that omitting a dimension cannot mix scopes.

Do not use raw tokens as log labels or metrics. For authenticated responses, configure shared caches and CDNs appropriately; adding a single header does not substitute for understanding cache keys and storage policies.

### Lists Must Not Leak Through Counts

List, search, statistics, and export endpoints must apply the same tenant boundary. Do not filter returned records while still including totals or aggregates from other tenants.

### Background Jobs Must Carry Explicit Context

A job created by a user must record the tenant and actor or appropriate delegation model. Both at execution and when downloading results, verify permissions per defined policy.

Do not push an unchecked `tenantId` onto a queue and let a privileged worker execute any request. The worker's token or credentials do not replace the job creator's permissions.

## 13. Service Accounts in Multi-Tenant Systems

A `client_credentials` token does not necessarily have organization memberships the way a user does. The API must have a dedicated contract for workloads.

For example, Acme's sync service may be configured to process only `tenant-acme`. That scope must come from a trustworthy governed registry, claim, or permission mechanism.

Do not apply the rule:

```text
No organization claim -> this is a machine account -> allow all tenants
```

That is an unintended privilege-opening path. Missing required claims must be handled per profile; cross-tenant workloads must be explicitly provisioned, owned, and audited separately.

When one service calls another downstream on behalf of a user, preserve an appropriate delegation model or trusted context. An `X-Tenant-Id` or `X-User-Id` header from a caller must not become permission proof on its own. The receiving service must still verify the source and semantics of that context.

## 14. Claim Minimization and Reducing Profile Confusion

Not every API needs all of a user's organizations, domains, and attributes.

Tokens carrying all memberships can inflate header sizes and disclose organizational relationships the API does not need to know. Select the organization scope fitting the task and the minimum data needed for decisions.

Review:

- Does the API need a single active tenant or a set of memberships?
- Are display names, domains, and attributes needed, or only the ID?
- Are the same claims issued to clients that do not need them?
- Do tokens exceed proxy or server header limits?
- How are schema version changes rolled out?

Changing a mapper or client scope is a security contract change. Test new tokens and APIs before broad rollout, rather than merely checking that the login UI still works.

## 15. Claim and Resource Constraint Test Matrix

| Test Case | Expected Outcome |
| --- | --- |
| Valid token, right tenant, and right permissions | Access succeeds within scope |
| Token missing required organization claim | Rejected per profile |
| Empty claim, wrong type, or missing required ID | Does not infer a default tenant |
| Multiple memberships while request omits required context | Requires explicit selection or rejects per contract |
| Caller tampers with tenant in route or header | Does not bypass membership and permissions |
| Caller has admin role in A, reader only in B | Cannot use A's role to write B's data |
| Token from different issuer with same organization ID | Not treated as same tenant if outside trusted mapping |
| Permission for resource A used on resource B | Rejected |
| Resource transfers tenant after token issuance | Does not grant unauthorized access to new tenant's data |
| Membership revoked | Observed effective timing matches lifetime policy |
| Cache already warm with another tenant's data | Does not return cross-tenant data |
| Lists, counts, and exports | Same data boundaries enforced |
| Service account without user claims | Permitted only per explicit workload profile |
| User edits claim source attribute | Cannot self-escalate memberships or roles |
| Background jobs and result downloads | Tenant context and permissions remain enforced |

Verify response contents and data state, not just HTTP status codes. A `200` returning the wrong tenant is a critical failure even if the token is completely valid cryptographically.

Organization claims are one part of the chain of evidence. Tenant isolation is achieved only when claim sources are properly governed, APIs select the right context, permissions are evaluated within the exact scope, and resources are bound to the tenant across every read or write path.