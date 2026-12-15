# Enforcing Permissions at the API Instead of Just Hiding UI Buttons

## 1. Access Decisions Must Happen at the Data Boundary

An application can hide the "Approve" button when a user lacks permission. That improves usability, but it does not stop a user from sending HTTP requests with another tool, modifying JavaScript, or replaying a saved request.

If the API still executes the operation upon receiving that request, the system is not enforcing authorization.

In a system using Keycloak Authorization Services, two responsibilities must be connected:

- Keycloak evaluates policies and permissions per configuration, and can issue tokens carrying permissions or return authorization decisions.
- The API, gateway, or resource-protecting component must enforce the outcome on each specific request before reading data or mutating state.

This lesson uses an invoice API as an example. A user may be allowed to read an invoice but not approve it; permissions on tenant A's invoices do not open access to tenant B's invoices.

All examples are language- and framework-agnostic. Keycloak configuration only takes effect when the API processing path actually requires and verifies the appropriate permissions.

## 2. Why Hiding a Button Does Not Form a Security Boundary

Suppose the UI uses the following conditional:

```text
If capabilities.approve is true:
    show the Approve button
```

A user can still send:

```http
POST /invoices/INV-1042/approval HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{}
```

Nothing in an HTTP request proves it came from a legitimately rendered button. Nor must the API trust fields like:

```json
{
  "canApprove": true,
  "role": "administrator",
  "tenantId": "tenant-a"
}
```

Those are caller-modifiable inputs, not authorization decisions.

The following measures do not replace API-level permission checks either:

| Measure | Practical value | What remains unguaranteed |
| --- | --- | --- |
| Hiding buttons or locking menus | Improves UX | Direct requests can still be sent |
| Frontend route guards | Reduces unintended navigation | Does not protect server-side endpoints |
| CORS | Controls certain browser interactions | Does not stop HTTP tools or other callers |
| Hard-to-guess IDs | Reduces resource guessing | Anyone who knows an ID still needs permission checks |
| HTTPS | Protects transport channel | Does not determine what the caller may do |
| Successful login | Establishes identity | Does not grant all permissions on all objects |

The UI and the API can both use permission information, but the API is where final decisions are enforced over the data it manages.

## 3. Separating Authentication, Authorization, and Business Conditions

A request must pass three distinct groups of checks:

| Group | Question | Example |
| --- | --- | --- |
| Authentication | Who is the caller and is the proof valid? | Access token has valid issuer, signature, and lifetime |
| Authorization | May the caller perform this action on this resource? | Has `approve` scope on `INV-1042`'s resource |
| Business logic | Does the current resource state allow this change? | Invoice is not closed and creator does not self-approve |

Having a valid token is not enough to approve an invoice. Having the `approve` permission is not enough to approve a cancelled invoice either.

General flow:

```mermaid
flowchart TD
    REQ[HTTP request] --> AUTHN[Authenticate token and caller]
    AUTHN --> MAP[Identify tenant, resource, and action]
    MAP --> AUTHZ[Check permission or authorization decision]
    AUTHZ --> DOMAIN[Check state and business rules]
    DOMAIN --> EXEC[Read data or update]
    EXEC --> AUDIT[Respond and record appropriate audit trail]
```

A failing branch must stop processing before producing side effects. Never send emails, emit events, enqueue jobs, or write data first and check permissions afterward.

## 4. Building a Permission Contract per Endpoint

Do not start with a blanket condition like "if the user has an employee role, allow calling the entire API". First build a map of endpoints, actions, and resources.

| Endpoint | Resource to check | Required scope or permission | Additional checks |
| --- | --- | --- | --- |
| `GET /invoices/{id}` | Requested invoice | `read` | Tenant, permitted viewable fields |
| `POST /invoices` | Appropriate invoice creation domain | `create` | Target tenant and input data |
| `PATCH /invoices/{id}` | Invoice being edited | `edit` | Status and editable field allowlist |
| `POST /invoices/{id}/approval` | Invoice being approved | `approve` | Separation of duties, status, limit |
| `GET /invoices/{id}/export` | Invoice being exported | `export` | Sensitive fields and export format |
| `DELETE /invoices/{id}` | Invoice being deleted | `delete` | Retention rules and status |

Scopes in this table are illustrative design choices; they must be created and bound to appropriate permissions. Do not assume Keycloak automatically maps HTTP method names to these scopes.

Nor should you infer that `edit` implies `read`, or `approve` implies `export`. If such relationships are desired, express and test them explicitly in the permission model.

For creation operations, the object does not yet exist, so identify the appropriate resource or permission domain for the create action. Do not skip authorization just because there is no resource ID for the new object yet.

Every endpoint must have a clear contract. A new route must never be open by default just because it is missing from the permission list.

## 5. Authenticate the Token Properly Before Reading Permissions

The API must accept the token type intended for API access. ID tokens serve login purposes and should not be used in place of access tokens simply because they contain familiar claims.

For JWT access tokens, checks typically include:

- Valid signature using keys from a trusted configured issuer.
- Issuer matching the accepted realm or issuer set.
- Audience matching the API per the deployment contract.
- Expiration and time-based claims checked with reasonable clock skew.
- Algorithm and token type within allowed configuration.
- Required identity claims present with valid semantics.

Never merely split the three JWT parts and read the JSON. Decoding a payload does not prove the sender has not altered its contents.

When fetching keys via JWKS, rely on the trusted issuer and corresponding endpoint. Never trust an arbitrary key URL appearing in the token or request. Manage key caching and handle key rotation safely; an unknown key is never a reason to skip signature verification.

If using introspection, authenticate the call per configuration and check both token status and authorization-relevant details. `active=true` does not by itself prove permission on a specific invoice.

In systems accepting multiple issuers, `sub` must be understood within issuer context. Two tokens from two realms having the same `sub` value do not necessarily represent the same identity.

For machine-to-machine tokens, explicitly identify the workload identity and its permissions. Never assign a dummy user or turn a service account into an admin account just to reuse old logic.

## 6. Two Ways to Integrate Decisions from Authorization Services

### Checking Permissions Inside the Token

An RPT or appropriate permission token can contain permissions by resource and scope:

```json
{
  "authorization": {
    "permissions": [
      {
        "rsid": "<resource-id-for-INV-1042>",
        "scopes": ["read"]
      }
    ]
  }
}
```

After validating the token, the API must locate the exact resource ID and verify the needed action. The excerpt above does not grant `approve`, nor does it grant `read` on another invoice.

Do not merely check "the permissions list is non-empty". Do not substitute mutable display names for stable identifiers if doing so could confuse resources.

### Obtaining Authorization Decisions During Processing

The API or enforcement component can ask Keycloak to evaluate permissions via a supported flow. It must supply the exact subject, resource server, resource, and scope to check.

Never swap the user's token for a privileged service account token and treat the outcome as the user's permissions. A service token may be needed for technical calls, but it does not preserve the requesting party's identity.

The two integration approaches trade off latency, load, and permission freshness. Caching or hybrid approaches can be used by design, provided you specify precisely when a decision is considered valid.

If the contract requires a per-resource permission and the token lacks the matching permission, the outcome must be denial or continuing a controlled permission-request flow. Never fall back to a broad role condition just to make the request succeed.

## 7. Mapping the Exact Object and Preserving Tenant Boundaries

A common vulnerability is checking permission on object A and then reading or modifying object B.

Dangerous example:

```text
Request URL: /invoices/INV-1042
Body sent by caller: resourceId = resource-of-INV-2000
API checks resourceId from body
API updates INV-1042
```

If the caller has permission on `INV-2000`, the API checked a permission unrelated to the object being modified.

Remediation:

1. Extract the business ID from the route per contract.
2. Determine the tenant or data domain from authenticated context and trusted relationships.
3. Look up the object within that scope.
4. Retrieve the mapped resource ID from server-side data.
5. Check permissions for that exact identified object.
6. Read or update that exact same object.

Never trust `tenantId`, `ownerId`, or `resourceId` in the body just because the caller is logged in. If the API lets callers select a tenant, verify the chosen tenant against the caller's actual permissions.

Data queries can be scoped from the start, conceptually for example:

```sql
SELECT id, tenant_id, authorization_resource_id, status, version
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id;
```

`:authorized_tenant_id` must be determined via trusted logic, not copied verbatim from a URL parameter. Tenant-scoped queries reduce mix-ups, though they do not replace all resource, scope, or field-level permission checks.

Never allow mass-updating sensitive fields from the request body. A typical `edit` endpoint might only allow editing descriptions, whereas `tenant_id`, `owner_id`, approval status, or total amount require separate permissions and checks.

## 8. Processing Pattern for an Approval Operation

The pseudocode below illustrates responsibilities; function names do not represent a specific SDK:

```text
function approveInvoice(request):
    identity = authenticateAccessToken(request.authorization)
    tenant = resolveAuthorizedTenant(identity, request.tenantSelector)

    invoice = findInvoiceWithinTenant(request.invoiceId, tenant.id)
    if invoice does not exist:
        return resourceNotAvailableResponse()

    decision = authorize(
        subject = identity,
        resourceServer = "invoice-api",
        resourceId = invoice.authorizationResourceId,
        scope = "approve"
    )

    if decision is not an explicit valid permit:
        return forbiddenResponse()

    begin transaction
        current = loadInvoiceForConsistentUpdate(invoice.id, tenant.id)

        require current is still approvable
        require current.creatorId is not identity.userId
        require current amount is within the applicable approval limit
        require expected version and other mandatory conditions match

        mark current as approved by identity
        write audit record and required transactional event data
    commit

    return success
```

Requesting a decision from an external service and updating the database do not automatically form a cross-system atomic transaction. The design must define acceptable decision freshness and keep business conditions consistent at write time.

If the invoice changes status or amount between check time and update time, use appropriate consistency mechanisms such as locks, version checks, or conditional updates. Never trust a stale object copy just because permission was granted.

For requirements that must reflect permission revocation right before writing, design and verify appropriate additional checks. Never describe an unexpired token as proof that all upstream source conditions remain unchanged.

Never write a success response before the transaction genuinely commits. External side effects need appropriate mechanisms so they do not occur when a transaction aborts.

## 9. Lists, Search, and Pagination Also Need Permissions

Checking single-object read endpoints is insufficient. List, search, count, analytics, or export endpoints can leak out-of-scope information.

For example, a user forbidden from reading tenant B's invoices might still learn tenant B's total revenue if an analytics endpoint lacks corresponding restrictions.

For lists, define the permission model:

- Is the caller allowed to read the entire dataset scoped by tenant?
- Can the caller only see specific shared objects?
- Are certain fields hidden even when the object is readable?

`read` permission on one invoice does not permit listing all invoices. Conversely, a list query permission does not grant every operation on each individual object.

Apply permission filters inside the query or data retrieval strategy wherever appropriate. Fetching all data and filtering in memory can leak data via logs, caches, counts, response timing, or broken pagination.

If the architecture requires per-object checks, handle contents, total counts, and pagination cursors consistently. Never return `total=10000` from an unauthorized set when the list was filtered down to a few records, unless disclosing that count is intentional and approved in the data contract.

## 10. Bulk Operations, Exports, and Asynchronous Jobs

Less visible processing paths in the UI are still permission enforcement points:

| Processing path | Risk | Requirement |
| --- | --- | --- |
| Bulk update | A single request contains both permitted and forbidden objects | Check the object set and define clear all-or-nothing or partial-handling rules |
| Export | Data across many objects or sensitive fields | Check data scope and corresponding export permission |
| Background job | Permissions change between creation and execution | Define subject, scope, and re-evaluation timing |
| Downloading job results | Others guess or obtain the job ID | Check permissions to access the job and output file |
| Webhook or events | Data sent to external destinations | Check subscribing subject, target destination, and data scope |

Do not create a privileged job merely because a user is allowed to open an input screen. Creating jobs, running jobs, and reading outputs are actions that may require separate checks.

For bulk operations, never check only the first object. If choosing partial processing, responses and audits must reflect appropriate outcomes without disclosing objects the caller is not permitted to know about.

Do not hold a raw user bearer token in a long-lived queue without designing expiration, storage, and revocation handling. Asynchronous workloads need clear identity and delegation models, avoiding broad service tokens turning into blanket permission to execute every user-submitted request.

## 11. Gateways and Other Access Paths

A gateway can validate tokens or block requests lacking scopes, but usually lacks sufficient data to verify owners, tenants, status, and internal resource IDs.

Responsibilities can be split:

```text
Gateway:
  validates tokens and coarse-grained conditions

Business API:
  checks objects, resource-level scopes, and business state
```

Never trust a header like `X-User-Id` from the Internet just because the gateway also uses that header. When passing authenticated context between components, use anti-spoofing mechanisms and prevent callers from bypassing the checkpoint.

Audit all of the following paths:

- Internal API addresses called directly, bypassing the gateway.
- Legacy APIs or older versions missing new checks.
- GraphQL, RPC, WebSocket, or download endpoints serving the same data.
- Admin routes, test endpoints, or file-export paths.
- Downstream services receiving requests from other services and blindly trusting internal calls.

A request arriving from the internal network does not prove permission to access an object. Workload identity, user context when present, and action permissions still must be verified per the inter-service contract.

## 12. Using Permissions in the UI to Assist Users

The UI should still hide or disable unavailable actions to avoid confusion. Permission metadata can come from a protected capability endpoint, for example:

```json
{
  "invoiceId": "INV-1042",
  "actions": {
    "read": true,
    "edit": false,
    "approve": false,
    "export": true
  }
}
```

This response must be computed for the current user and object. Never cache one shared capability set for everyone or extrapolate one invoice's permissions to an entire list.

Capabilities are point-in-time UI hints. When the user clicks a button, the API still checks permissions again per the enforcement model. If state or permissions changed, the UI must handle denial or conflict responses cleanly.

Never send sensitive data fields down to the frontend and hide them solely with CSS. Data present in the response can be inspected via developer tools or direct requests. Field filtering must occur before the API returns data.

## 13. Error Responses and Behavior When Authorization Services Fail

Response categories to distinguish:

| Case | General handling |
| --- | --- |
| Missing or invalid token | Reject authentication, typically `401` |
| Authenticated but lacking permission | Reject authorization, typically `403` |
| Do not wish to reveal resource existence | Can use a not-found response under a consistent policy |
| Permitted, but business state disallows | Business error or conflict response per API contract |
| Cannot obtain mandatory decision | Never fabricate a permit result; return appropriate error |

Never return the entire policy tree, privileged group names, or credentials inside error messages to callers. Diagnostic details belong in controlled observability systems.

If Keycloak is unavailable and the API strictly needs a fresh decision, the system must never bypass authorization by default. Cached decisions may be used if allowed by design and still valid, but with bounded scope, lifetime, and usage conditions.

Distinguish caching tokens or keys for authentication from caching permission decisions. Holding a signature-verification key does not mean a revoked permission may remain valid indefinitely.

When using cookies for browser authentication, apply appropriate request protections including CSRF per the deployment model. CSRF checks and permission checks are separate layers; passing one does not satisfy the other.

## 14. Testing by Bypassing the UI

A meaningful test suite must invoke HTTP endpoints directly using tokens of different identities.

| Test case | Expected result |
| --- | --- |
| No token, call protected endpoint | Denied |
| Tampered, expired, wrong-issuer, or wrong-audience token | Denied |
| User with read-only permission calls `approve` | Denied, invoice unchanged |
| Token permitted for invoice A calls invoice B | Denied |
| User of tenant A supplies ID from tenant B | Cannot read or modify tenant B data |
| Caller sends `canApprove=true` or admin role | Does not elevate permissions |
| Caller modifies `tenantId`, `ownerId`, or resource ID | Cannot bypass server-side mapping and policies |
| Bulk request containing one out-of-scope object | Handled per contract, no unauthorized mutation |
| Download or export same data via another route | Same data boundary enforced |
| Permission revoked while UI still displays old button | API handles per defined lifetime policy |
| Invoice changes status during processing | Not approved in violation of consistency rules |
| Decision service fails | Does not auto-permit |

Beyond HTTP status codes, check database state and side effects. An API returning an error after already emitting an approval event can still cause damage even though the client sees a failed request.

Use dedicated test data for write operations. Never test delete or state-reset permissions on production objects just to confirm a configuration.

## 15. Monitoring and Maintaining the Enforcement Point

Every critical decision should leave a sufficient investigation trail: subject or workload, tenant, resource, action, outcome, and request correlation ID. Avoid logging tokens, secrets, or full personal data.

Do not assume Keycloak logs record every time the API reads data. If the API verifies RPTs locally, Keycloak may receive no corresponding request at use time. The API must provide observability matching its own behavior.

When adding endpoints or changing permission models, update the endpoint map and corresponding denial tests. Re-review after changes to policies, resource mappings, token mappers, gateways, or caching mechanisms.

An endpoint can be considered properly protected only when permissions are checked on the live request, for the right subject, right object, and right action before any side effects. The UI helps users see what is available; the API holds that boundary even when callers bypass the UI completely.