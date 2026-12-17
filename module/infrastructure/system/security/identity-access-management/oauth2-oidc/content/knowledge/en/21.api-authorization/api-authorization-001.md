# Scope Does Not Replace Resource Ownership Checks

An OAuth scope indicates what type of operation a client is allowed to request from an API, such as reading invoices or creating reports. Scope is typically a permission at the API or functional group level. It does not by itself prove that a user is allowed to access a specific record. When receiving a request such as `GET /invoices/INV-2048`, the Resource Server must still verify whether the caller is authorized to view invoice `INV-2048` itself.

If an API only checks that the access token has the `invoices.read` scope and then returns any invoice matching the ID sent by the client, a user can swap the ID to read someone else's data. This is a Broken Object Level Authorization (BOLA) vulnerability, often referred to as Insecure Direct Object Reference (IDOR) in object reference scenarios. Token/scope validation must be combined with authorization policies for each object, tenant, and business relationship.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module focuses on distinguishing OAuth 2.0 for authorization from OpenID Connect for authentication, understanding authorization code, PKCE, scope, access tokens and ID tokens, token validation, session management, consent, refresh and revocation, defending against attacks, and applying these concepts to web, mobile, and service applications. The content applies at the protocol and general security architecture level, independent of Java, Spring, or any specific framework.

## 1. What Question Does Scope Answer?

Scope describes the permission scope that the Authorization Server has granted to the client for a resource/API. The client requests scopes in the appropriate authorization request or token request; the Authorization Server decides which scopes to grant based on client registration, grant, consent, and policy.

For example, an invoice API publishes the following scopes:

| Illustrative scope | API-level meaning |
|---|---|
| `invoices.read` | Allowed to request reading invoice data via the API. |
| `invoices.create` | Allowed to request creating an invoice. |
| `invoices.update` | Allowed to request updating an invoice. |
| `invoices.delete` | Allowed to request deleting an invoice. |

Scope names are a contract agreed upon by the Authorization Server and Resource Server; OAuth does not require every system to use these exact names. Scope typically helps restrict the type of operation, but does not necessarily describe all business rules. For instance, `invoices.read` does not by itself state that a user can read invoices from another department, locked invoices, or invoices belonging to another tenant.

Scope is also not a user identity. An access token may be issued in a delegated context with a user, or in an app-only context for a workload. The Resource Server needs to determine the token profile and appropriate principal before applying policy.

## 2. API Permissions Differ from Per-Resource Permissions

Authorization should be viewed across at least two layers:

1. **Functional/API permission:** Is the caller allowed to perform this type of operation? Scope can help enforce this layer.
2. **Per-resource permission:** Is the caller allowed to read/modify/delete that exact object, in the right tenant, and in the right business state? The Resource Server must enforce this layer.

For example: a token with the `invoices.read` scope allows the client to invoke the invoice-reading function. The API must still verify that the requested invoice belongs to the user, organization, or scope that the user is permitted to access.

| Check | Question | Example |
|---|---|---|
| Token | Is the token valid and intended for this API? | `iss`, `aud`, signature/introspection, `exp`. |
| Scope | Does the token have permission to call the invoice-reading function? | Has `invoices.read` per the token profile. |
| Subject | Which user or workload does the request represent? | Verified `(iss, sub)` or workload identity. |
| Tenant | Does the principal belong to the tenant being accessed? | Tenant derived from trusted membership/claims, not trusting arbitrary headers. |
| Object authorization | Does the principal have permission for the specific invoice? | Invoice belongs to an authorized user/group/department. |
| Business policy | Does the current state allow the operation? | Invoice is not locked, accounting period is not closed. |

A valid token with an appropriate scope only passes part of the access decision. The API must not skip the remaining checks.

## 3. BOLA/IDOR Example: Swapping IDs to Read Another User's Data

Suppose an API exposes:

```http
GET /v1/invoices/INV-2048 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

User An has permission to read invoice `INV-2048`. An's access token has the `invoices.read` scope. If the API only checks the scope and then queries:

```sql
SELECT * FROM invoices WHERE invoice_id = :invoice_id;
```

then An can replace `INV-2048` with `INV-9912`. If invoice `INV-9912` belongs to user Binh and the API still returns the data, the API has a BOLA vulnerability.

Unpredictable IDs or UUIDs do not solve the problem. An attacker can obtain IDs from URLs, logs, emails, exports, shared links, or another API. Random IDs only make guessing harder; they are not an authorization mechanism.

### Permission-Constrained Queries

In a model where each invoice belongs to one user, the query should constrain both the object ID and the verified owner/relationship:

```sql
SELECT *
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id = :authorized_tenant_id
  AND owner_user_id = :verified_user_id;
```

`verified_user_id` and `authorized_tenant_id` must come from the verified identity/token along with server-side membership/policy. Do not take these values directly from the request body or query parameters and treat them as proof.

In systems with sharing by group, department, or role, the ownership condition may be a more complex relationship. In that case, use an appropriate policy instead of forcing every resource into a single `owner_user_id` column.

## 4. Per-Request Access Check Workflow

An API should execute steps in order:

1. Extract the access token from the location supported by the API, typically `Authorization: Bearer`.
2. Validate the token according to the trusted profile: signature or introspection, issuer, audience, expiration, token type, and required claims.
3. Identify the client and subject/workload from the verified claims.
4. Check the scope or app permission for the function being called.
5. Determine the tenant and resource context from trusted server-side data.
6. Check the relationship between the subject and the object: owner, member, assigned user, role, relationship, or ABAC policy.
7. Check business conditions and current state.
8. Only return data or perform mutations after all conditions are satisfied.

```mermaid
flowchart TD
    A[API request + access token] --> B{Valid token?}
    B -- No --> X[401 / authentication rejected]
    B -- Yes --> C{Correct audience and token profile?}
    C -- No --> X
    C -- Yes --> D{Has functional scope/permission?}
    D -- No --> Y[403 / permission denied]
    D -- Yes --> E[Identify subject or workload]
    E --> F[Determine tenant and resource]
    F --> G{Authorized on object?}
    G -- No --> Y2[403 or 404 per policy]
    G -- Yes --> H{Business policy allows?}
    H -- No --> Y
    H -- Yes --> I[Perform operation and return result]
```

Do not stop at the scope check if the request accesses a specific object.

## 5. Delegated Access: Scope and User Permissions

With a delegated token, the client calls the API on behalf of a user. The API needs to combine:

- Functional permissions granted to the client/user, typically represented by delegated scopes.
- Verified user identity, typically based on issuer and subject.
- The user's membership, ownership, role, or relationship within the tenant.
- Business rules on the resource.

For example, An has the `invoices.read` scope, but is only a member of the Sales department. The API may allow An to read Sales invoices, while denying Finance invoices. Scope allows calling the read function; membership restricts the set of objects.

Do not infer user ID from email or display name. If account linking is needed, use a stable identifier within the issuer scope such as the `(iss, sub)` pair per OIDC/token profile. Do not use `client_id` in place of user identity: `client_id` identifies the application, not which user owns the resource.

## 6. App-Only Access: Workloads Also Need Resource Limits

With an app-only token, a workload calls the API using its own identity without a logged-in user. In this case, personal ownership checks may not apply; the API needs to check which tenants, datasets, resource types, or partitions the workload is allowed to operate on.

For example, a reconciliation service has the `invoices.read.all` app permission per the organization's profile. That does not necessarily mean the service is allowed to read data across every tenant in a multi-tenant system. The API needs to bind the workload to approved tenants/resources and allow only the necessary task scope.

| Delegated context | App-only context |
|---|---|
| Checks user subject and user permissions on the object. | Checks workload identity and app permissions on the resource. |
| May check user owner, group membership, or assignments. | Checks tenant allowlist, workload-resource assignment, service role, and policy. |
| Does not let scope override user permissions. | Does not let broad app permissions cross tenant or resource boundaries. |

The API needs to distinguish delegated and app-only tokens according to the agreed Authorization Server profile. Do not rely on the presence or absence of a single claim if the provider has complex conventions.

## 7. Object Permission Check Models

Not every resource has a single owner. Choose the model that fits the business domain:

### Ownership-Based Access

A resource belongs to a user or account. The API checks whether the server-stored owner matches the current subject.

For example: a user only reads their own personal profile.

### Role-Based Access Control (RBAC)

Permissions are tied to a role within a specific scope, such as `InvoiceApprover` in a tenant or department. The API must check that the role assignment is effective on the object/tenant, not merely observe a role string in the token.

### Attribute-Based Access Control (ABAC)

Decisions are based on attributes of the subject, resource, and environment: department, data classification, time, status, location, or risk level. For example, Finance staff can only approve invoices below their assigned limit.

### Relationship-Based Access Control (ReBAC)

Permissions are based on relationships between the subject and the resource: creator, assignee, group member, manager, or shared recipient. For example, An can view a report because An is a member of the group assigned to that report.

Models can be combined. Scope can still serve as the initial functional permission gate, while RBAC/ABAC/ReBAC decide access to the specific object.

## 8. Do Not Trust Client-Supplied Object IDs, Owner IDs, or Tenant IDs

Clients commonly send resource IDs in the path, query, or body. These values are only input data to identify the target object, not proof that the caller is authorized to access it.

Example update request:

```http
PATCH /v1/invoices/INV-2048 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "owner_user_id": "user-binh",
  "tenant_id": "tenant-finance",
  "status": "approved"
}
```

The API must not allow the client to change the owner or tenant on its own by sending those fields in the body. This is a mass assignment / property-level authorization risk. Sensitive fields such as `owner_user_id`, `tenant_id`, `approved_by`, `role`, and `created_at` must be set or controlled by server logic and dedicated policies.

When creating a resource, the server determines the owner/tenant from the verified context and business rules. When updating, the server checks whether the caller is authorized to modify that specific object and each submitted attribute.

## 9. Permission Checks Across Different API Operations

Object authorization checks must be applied consistently to all operations, not only `GET`:

| Operation | Required check |
|---|---|
| Read one | Has read scope and permission to read the specific object. |
| List/search | Returns only objects the subject/workload is allowed to see; applies server-side filtering. |
| Create | Has create permission; server determines tenant/owner; validates link to parent object. |
| Update | Has permission to modify object; enforces field-level policy; prevents mass assignment of protected fields. |
| Delete | Has permission to delete object; checks state, retention, and dependent relationships. |
| Export/download | Checks permission across the entire exported dataset, not just permission to call the endpoint. |
| Batch operation | Checks each object or verifies the entire set before execution; avoids unintended partial processing. |
| Nested resource | Checks both the parent object and child object belonging to the valid relationship. |

For example, `GET /users/{user_id}/invoices/{invoice_id}` needs to verify that the invoice actually belongs to that path user and that the caller has permission to access the corresponding user/invoice. Do not merely check that the invoice ID exists.

## 10. List, Search, and Pagination Also Need Permission Filtering

A common mistake is that the single-object read endpoint checks ownership, while the list/search endpoint returns all data matching client-supplied filters.

Insecure example:

```sql
SELECT * FROM invoices
WHERE tenant_id = :tenant_from_request
ORDER BY created_at DESC;
```

If `tenant_from_request` is arbitrarily set by the client, a user can swap the tenant to read other data. The API must determine the tenant from trusted membership/claims and add a policy filter:

```sql
SELECT i.*
FROM invoices AS i
WHERE i.tenant_id = :authorized_tenant
  AND EXISTS (
      SELECT 1
      FROM invoice_access AS a
      WHERE a.invoice_id = i.invoice_id
        AND a.subject_key = :verified_subject
        AND a.permission = 'read'
  )
ORDER BY i.created_at DESC;
```

This is an illustrative example of an access relationship. The actual schema depends on the data model. The key point is that permission filtering must happen server-side before pagination and returning data. If pagination happens first and filtering happens afterward, the response can leak total record counts, produce anomalous empty pages, or omit valid records.

Apply the same rule to search indexes, autocomplete, reports, exports, GraphQL resolvers, and file download endpoints. Every access path to the same object must follow a consistent policy.

## 11. Checking Nested Resources and Parent-Child Relationships

Suppose an API exposes:

```text
/projects/{project_id}/documents/{document_id}
```

It is not enough to verify only that the user has permission for `document_id`. The API must verify that the document actually belongs to `project_id` in the path and that the user has permission on both the project and the document. If an attacker swaps `project_id` or `document_id`, the API must not mistakenly access an object from a different relationship.

For resources with many-to-many relationships, use policy to check the real relationship in the data. Do not trust an ID pair sent by the client as proof that two objects have a valid relationship.

## 12. Scope, Role, and Permission Are Not the Same Concept

Systems may use several closely related terms:

| Concept | Meaning |
|---|---|
| OAuth scope | Permission scope granted to the client/token per the Authorization Server and API contract. |
| Application permission/app role | Permission granted to a workload/client in an app-only context per the platform. |
| User role | Business role of a user within an application or tenant. |
| Object permission | Specific permission on a resource, such as read/update/share an invoice. |
| Policy | Set of conditions combining subject, resource, action, and environment to make a decision. |

Claims such as `scope`, `scp`, `roles`, or `permissions` vary in usage by token profile/provider. Do not assume all OAuth access tokens contain the same claim names. The Resource Server must explicitly configure the issuer, audience, and agreed token interpretation rules.

## 13. Response Codes and Anti-Enumeration

Typically:

- `401 Unauthorized`: missing valid credentials, expired/invalid signature/wrong issuer/wrong audience token, or unable to authenticate the request.
- `403 Forbidden`: valid identity/token, but missing scope or lacking permission to perform the action.
- `404 Not Found`: may be used instead of 403 under some policies to avoid revealing the existence of an object the caller is not permitted to know about.

Using 404 to reduce ID enumeration does not replace authorization checks. The API must still enforce the same policy and ensure the response does not leak data via messages, timing, pagination counts, or secondary metadata.

Do not echo tokens, sensitive object metadata, or detailed internal reasons in errors sent to the client. Log audit events securely on the server with a request ID and policy code, without logging access tokens.

## 14. Caching and Asynchronous Jobs

### Caching

If an API caches responses by URL/object ID without including subject, tenant, or policy context in the cache key, user A's data can be returned to user B. Caches must be partitioned by tenant/subject/permission context when content depends on permissions, or cache only public data. When permissions are revoked or memberships change, appropriate invalidation is required.

### Background Jobs

An export creation request may be processed after the HTTP request ends. The system must securely store the necessary subject, tenant, resource, and policy context. When the job executes or when the user downloads the result, permissions must be checked against the current policy; do not assume permissions at job creation time remain valid forever.

Do not pass refresh tokens into queues or job workers. If a worker needs to call an API, use an access token with the right audience or a dedicated workload identity per the architecture. Do not store access tokens in job payloads if credentials can be obtained via workload identity at runtime.

## 15. Race Conditions and Re-Checking Before Data Mutation

Permissions can change between the check and the operation execution: a user is removed from a group, a resource changes owner, or an invoice status is locked. For sensitive operations, ensure appropriate consistency between the authorization check and data update.

Ways to mitigate risk:

- Perform the policy check and mutation within the same transaction when data allows.
- Use versioning/optimistic concurrency to detect whether the object or membership has changed.
- For financial/sensitive operations, re-verify status and permissions immediately before commit.
- Record an audit event for subject, client, action, resource, and result, without logging tokens.
- If an external authorization service is unavailable, apply fail-closed for sensitive operations rather than allowing by default.

## 16. Access Decision Pseudocode Example

```text
function readInvoice(request):
    token = validateAccessToken(request.authorizationHeader)
    if token is invalid:
        return 401

    if token.audience does not include invoicesApi:
        return 401

    if not tokenHasScope(token, "invoices.read"):
        return 403

    principal = resolveTrustedPrincipal(token)
    invoice = loadInvoice(request.path.invoiceId)
    if invoice does not exist:
        return 404

    decision = authorizationPolicy.evaluate(
        subject = principal,
        action = "invoice.read",
        resource = invoice,
        tenant = resolveAuthorizedTenant(principal, invoice),
        environment = currentRequestContext
    )

    if decision is not ALLOW:
        return 404 or 403 according to anti-enumeration policy

    return 200 with permitted invoice fields
```

The pseudocode illustrates the conceptual order. Real systems should optimize queries to avoid loading objects before verifying permissions if doing so could leak information or introduce a side channel. Crucially, the final decision must bind the right principal, action, resource, and tenant.

## 17. BOLA and Object Authorization Test Matrix

| Test case | Scope/token | Relationship to object | Expected result |
|---|---|---|---|
| User reads own object | Valid `invoices.read` | Is owner | Allow. |
| User reads another user's object | Valid `invoices.read` | No relationship | Deny, return no data. |
| User lacks read scope | Valid token | Is owner | Deny due to missing functional permission. |
| Wrong audience token | Scope looks suitable | Any | Reject token validation. |
| User A swaps object ID to B's ID | Valid scope | No permission on B | Deny; do not rely on unpredictable IDs. |
| User sends B's `owner_user_id` when creating object | Valid create scope | Client tries to assign another owner | Server ignores/rejects protected field and assigns owner per policy. |
| User changes `tenant_id` in query | Valid token | Does not belong to that tenant | Deny; tenant is determined from trusted membership. |
| List endpoint with another tenant filter | Valid read scope | No membership | Return no objects from other tenants and do not leak count. |
| Nested resource using wrong project ID | Valid scope | Document does not belong to project | Deny. |
| App-only workload reads ungranted tenant | Valid app permission for another tenant | Workload not assigned tenant | Deny. |
| User removed from group during request | Token not yet expired | Membership revoked | Current policy applies; sensitive operation does not proceed with old permission. |
| Response cached for A is requested by B | Both tokens valid | Different cache context | Do not return A's data to B. |

Testing must cover read, list, search, create, update, delete, export, batch, and auxiliary APIs. Use two test identities with separate resources to verify that swapping IDs does not leak data.

## 18. Common Implementation Mistakes

- **Checking only scope:** allows access to any object even if the caller has no ownership/relationship.
- **Using UUIDs instead of permission checks:** unpredictable IDs are not an authorization control.
- **Trusting client-supplied owner ID/tenant ID:** the client can tamper with requests; the server must derive them from trusted data.
- **Protecting only single-read endpoints:** list/search/export/batch can still leak data.
- **Filtering permissions after pagination:** can leak counts, produce inconsistent results, and break pagination.
- **Not checking parent-child objects:** allows combining IDs from two different relationships to access resources.
- **Confusing app permissions with user roles:** workloads may be granted permissions exceeding the user context.
- **Caching without tenant/subject context:** one user's response can be served to another.
- **Assuming an unexpired token means unchanged permissions:** membership, ownership, and business state can change before the token expires.
- **Allowing by default when the policy service errors:** creates fail-open behavior for sensitive operations.

## 19. Key Takeaways

Scope limits the type of operation a client can request from an API; it does not by itself prove that a user or workload is permitted to access a specific object. The Resource Server must validate the access token, audience, and scope, then check the subject/workload, tenant, ownership or object relationship, and business conditions. Checks must apply to read, list/search, create, update, delete, nested resources, export, and batch; never trust IDs, owners, or tenants sent by the client. For delegated tokens, combine scope with user permissions; for app-only tokens, restrict the workload to approved tenants/resources. Use server-side query filtering, permission-partitioned cache keys, background job controls, and fail-closed behavior for sensitive operations. Test for BOLA by swapping object IDs between two identities to ensure neither can read or modify the other's resources.

## Reference Standards

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Section 3.3 Access Token Scope.
- RFC 9068 — *JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OWASP API Security Top 10 — API1: Broken Object Level Authorization (BOLA).
- OpenID Connect Core 1.0 — Subject Identifier and OIDC identity verification.