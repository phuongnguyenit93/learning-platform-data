# Token scope — Permission boundaries carried by an access token

> **Chapter:** Session and token  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — learn the foundations of authorization by subject, action, resource, and context; distinguish authentication from authorization decisions; practice RBAC, ABAC, object-level and tenant-level checks on the server, policy management, auditing, and access testing.

When an application holds a valid access token, it is **not automatically allowed to call every API**. A token might only be allowed to read orders, without being permitted to export, update, or delete them. The permitted operational boundary is commonly represented by **scope**. Scope is an important delegation boundary, yet it **does not replace** server-side policy checks for the user, resource, and context.

Example: employee An's reporting application receives an access token containing `orders:read`. An sends `GET /orders/42` and the token is verified successfully. However, if order 42 belongs to another tenant, An must still be denied. Likewise, if An calls `POST /orders/export`, a read-only token is insufficient to allow the export action.

This lesson explains how to design, issue, and validate scopes securely in multi-API, multi-tenant systems and across user or service delegation flows.

## 1. Learning objectives

After this lesson, learners can:

1. Explain the meaning of scope in an access token and distinguish it from authentication, roles, business permissions, objects, and tenants.
2. Design a scope set following the **least privilege** principle for read, write, export, and administrative actions.
3. Validate token validity, audience, scope, and authorization policies on the server using the **subject–action–resource–context** model.
4. Handle scopes in user delegation, machine-to-machine, and service-to-service authorization flows.
5. Identify risks from overly broad scopes, confusing ID tokens with access tokens, tokens used with the wrong audience, and tokens remaining valid after permissions are revoked.
6. Write tests preventing scope bypass, IDOR/BOLA, cross-tenant access, and inter-service delegation flaws.

## 2. What is a scope?

In OAuth 2.0, scope is how a client requests a set of access boundaries; the authorization server decides which scopes are granted to the access token. A scope is an identifier string whose meaning follows **the convention of the issuing system and resource server**, for example:

```text
orders:read
orders:create
orders:update
orders:export
customers:read
reports:download
```

When transmitted using standard OAuth syntax, multiple scopes are represented as a space-delimited list:

```text
scope=orders:read orders:create reports:download
```

Key points to remember:

- **Requested scopes are not necessarily granted.** The authorization server may narrow or deny scopes based on policy, client, user, and appropriate consent.
- **Granted scopes do not by themselves prove per-record permissions.** The `orders:read` scope is only one input condition for reading orders; the API must still check object and tenant permissions.
- **Scope names have no universal meaning** outside the system's convention. `orders:read` in one API may have different limits than `orders:read` in another API.
- **Not all access tokens are JWTs.** Scopes may reside in a JWT claim, be retrieved via introspection, or be managed within a provider's proprietary token mechanism.
- **Do not infer scope hierarchies automatically.** `orders:read` does not implicitly include `orders:export`; `orders:*` only has meaning if the system actively defines and enforces that rule.

### Example of a token with scopes

Illustration of the **decoded payload** of a JWT-formatted access token; this is neither a real token nor proof that the token has been verified:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user_42",
  "aud": "https://api.example.test/orders",
  "client_id": "reporting_web",
  "scope": "orders:read reports:download",
  "tenant_id": "tenant_A",
  "iat": 1795668000,
  "exp": 1795671600
}
```

Some systems use the `scp` claim, which may be a string or an array depending on the provider. Other claims such as `permissions` or `roles` may also appear, but they are **not synonymous** with OAuth scopes without an explicit contract. The resource server must apply the exact format of the trusted issuer and use claims **only after verifying the token**.

`iss` identifies the issuer, `aud` identifies the intended receiving API, `sub` represents the subject per the issuer's semantics, and `exp` is the expiration timestamp. `tenant_id` should only be used as a trusted attribute if the issuer has been verified and tenant permissions/relationships are properly controlled; this claim does not replace resource-level permission checks.

## 3. How does scope differ from authentication, role, permission, and ACL?

| Concept | Question answered | Example |
|---|---|---|
| **Authentication** | Which identity does the subject have? | Token issued for `user_42` or client `worker_service` |
| **Scope** | Which types of API operations is the token/client allowed to request? | `orders:read`, `orders:export` |
| **Role (RBAC)** | What role does the subject hold in the system? | `viewer`, `analyst`, `tenant_admin` |
| **Permission** | Which actions does business policy permit? | `canExportOrderData` when conditions are satisfied |
| **ACL/object permission** | Can the subject access a specific object? | An reads `order_42` but cannot read `order_99` |
| **ABAC/context** | Do attributes and circumstances allow the action? | Internal data only, fresh MFA, active tenant |
| **Audience** | Which API is the token intended for? | A token for `orders-api` is rejected by the billing API |

In a proper authorization system, these components **work together**. For example, an `analyst` has business permission to read reports, while the token only carries `reports:read`; the API must still ensure the report belongs to the assigned tenant and department scope.

**Do not encode all authorization logic into scope names.** Creating scopes like `orders:read:tenant_A:region_south:order_42` for every record can make the scope list too large and difficult to revoke. Typically, scopes express action groups at the API boundary, while RBAC/ABAC policies and object-level permissions handle granular data scoping.

## 4. Authorization decision: scope is necessary, not sufficient

A request is allowed when all relevant checks pass simultaneously:

```text
allow(request) =
    valid_access_token
AND matching_audience
AND action_within_granted_scope
AND subject_allowed_to_perform_action
AND resource_within_allowed_boundary
AND verified_tenant
AND context_satisfies_policy
AND no_deny_conditions
```

This is a conceptual formula; systems may add quotas, purpose, device trust, approval, or re-confirmation steps. The core point: **a cryptographically valid token with a matching scope can still be denied at the business layer**.

Suppose an API has the following endpoints:

| Endpoint | Minimum scope from token | Other server-side authorization checks |
|---|---|---|
| `GET /orders/{id}` | `orders:read` | Tenant, permission to view that specific order, data fields |
| `GET /orders` | `orders:read` | Filter results by tenant, owner, department/region |
| `POST /orders` | `orders:create` | Role, target tenant, creation data limits |
| `PATCH /orders/{id}` | `orders:update` | Object edit permission and allowed mutable fields |
| `POST /orders/export` | `orders:export` | Export permission, row/column scope, quota, purpose |
| `POST /users/{id}/roles` | `roles:assign` | Tenant admin permission, anti-self-escalation, approval |

If An has `orders:read` but lacks `orders:export`, the export API must deny the request, even if An can read individual orders. If An has both scopes but is only allowed to read orders in the South region, the scope does not permit exporting North region data.

### Combined matrix example

| Scenario | Sufficient scope? | Sufficient business/object permission? | Result |
|---|---|---|---|
| Analyst views an order in their assigned tenant and region | Yes | Yes | Allow |
| Analyst views an order from another tenant | Yes | No | Deny |
| Viewer tries to export orders with an `orders:read` token | No | No | Deny |
| Service has `orders:export` but lacks permission on target tenant | Yes | No | Deny |
| Admin has business export permission but access token lacks `orders:export` | No | Yes | Deny |
| Token expired while subject still holds `analyst` role | Invalid token | No further evaluation needed | Deny |

## 5. Where are scopes issued and where are they checked?

```mermaid
flowchart TD
    C[Client requests scopes] --> AS[Authorization Server]
    AS --> P{Client, user, and policy allow granting?}
    P -->|No| X[Deny or reduce scopes]
    P -->|Yes| T[Issue access token with granted scopes]
    X --> T
    T --> R[Client sends token to Resource Server]
    R --> V{Token, issuer, audience, expiry valid?}
    V -->|No| U[401 Unauthorized]
    V -->|Yes| S{Scope sufficient for action?}
    S -->|No| F[403 Forbidden]
    S -->|Yes| A{RBAC/ABAC, tenant, object, context valid?}
    A -->|No| F
    A -->|Yes| D[Query and return data per effective scope]
```

### 5.1. At the authorization server

The token-issuing server must define:

1. Which scopes exist, what each scope means, and which APIs accept those scopes.
2. Which clients are allowed to request which scopes; whether consent/approval or administrative configuration is required.
3. Which boundaries the subject actually delegates to the client.
4. Intended audience/resource server to receive the token.
5. Lifetime, revocability, refresh procedure, and audit mechanism upon token issuance.

**Do not grant every scope a client requests simply because the request string is valid.** For example, a read-only reporting app should not be granted `users:admin` or `orders:export` without corresponding authorization.

When a client requests multiple scopes, the granted result may be an approved subset depending on the flow and provider. The client must inspect the actually granted scopes rather than assuming they match the requested scopes.

### 5.2. At the resource server/API

The API must enforce:

1. Confirming the access token is sent via a supported mechanism, typically `Authorization: Bearer ...`.
2. **Verifying** signature/algorithm and trusted keys for JWTs; or introspecting the token with a trusted issuer for opaque tokens.
3. Checking issuer, audience, `exp` and `nbf` (if present), required token/session status, and issuer constraints.
4. Extracting scopes in the format configured for the issuer, normalizing them into a distinct set of values, and matching the required scope **exactly**.
5. Applying RBAC/ABAC policies, tenant, ownership, ACL, and business conditions directly on the server.
6. Reading/returning only authorized resources, rows, and columns, and recording appropriate audits.

**Never write JWT verification from scratch**, trust `JSON.parse` on a decoded but unverified payload, or choose accepted algorithms solely from the token's self-declared header. The token verification library must be configured with issuer, audience, algorithms, and trusted keys matching the provider.

## 6. API example: checking scope and object/tenant permissions

Suppose an API reads an order in TypeScript. This is **typed pseudocode** to illustrate where checks belong; `verifyAccessToken`, `loadOrderWithinTenant`, `authorizeOrderRead`, and `sendJson` must be implemented according to the actual framework.

```ts
type VerifiedAccessToken = {
  subjectId: string;
  clientId: string;
  tenantId: string;
  issuer: string;
  audience: string[];
  scopes: Set<string>;
  expiresAt: number;
};

type Order = {
  id: string;
  tenantId: string;
  ownerId: string;
  regionId: string;
  amount: number;
  customerPhone: string;
};

type ReadDecision = {
  allow: boolean;
  allowedFields: Array<"id" | "amount">;
};

function hasScope(token: VerifiedAccessToken, needed: string): boolean {
  return token.scopes.has(needed); // Exact match, do not use startsWith.
}

async function getOrder(request: Request, orderId: string) {
  const accessToken = extractBearerToken(request);

  // This function must verify signature or introspection, issuer, audience,
  // exp/nbf, and token status per trusted configuration.
  const token = await verifyAccessToken(accessToken, {
    expectedIssuer: "https://auth.example.test",
    expectedAudience: "https://api.example.test/orders"
  });

  if (!token) {
    throw new HttpError(401, "Invalid or expired access token");
  }

  if (!hasScope(token, "orders:read")) {
    throw new HttpError(403, "Insufficient scope");
  }

  // Tenant comes from the verified token and is checked via domain policy;
  // do not read arbitrary tenantId from query/body to grant access.
  const subject = await loadActiveSubjectInTenant(
    token.subjectId, token.tenantId
  );
  if (!subject) throw new HttpError(403, "Access denied");

  // Enforce tenant filtering at the data layer to prevent cross-tenant IDOR/BOLA.
  const order: Order | null = await loadOrderWithinTenant(
    token.tenantId, orderId
  );
  if (!order) throw new HttpError(404, "Order not found");

  const decision: ReadDecision = await authorizeOrderRead({
    subject,
    action: "orders:read",
    order,
    context: { clientId: token.clientId }
  });
  if (!decision.allow) {
    throw new HttpError(403, "Access denied");
  }

  // Return only fields allowed by data policy.
  return projectFields(order, decision.allowedFields);
}
```

**Notable points:**

- `verifyAccessToken` is the token authentication boundary, **not the entire authorization**.
- `scopes.has("orders:read")` checks only one condition; it does not grant access to read every order.
- `loadOrderWithinTenant` enforces tenant constraints at the query layer, independent of whether a client can guess IDs.
- `authorizeOrderRead` enforces RBAC/ABAC, ownership, resource-level policy, and context.
- `projectFields` avoids accidentally sending `customerPhone` when policy only permits `id` and `amount`.
- The resource server may intentionally return `404` instead of `403` to avoid disclosing object existence, following a consistent policy.

Separating the `scope` and `policy` layers also protects other endpoints: `orders:update` must not be satisfied by `orders:read`, and `orders:export` must have dedicated row, column, and quota checks.

### 6.1. Converting scope claims into a safe value set

In OAuth, `scope` is typically represented as a space-separated string of values. Another issuer may use `scp` as an array. When converting to a scope set, accept only the format **explicitly configured for the verified issuer**.

```ts
function parseOAuthScopeString(value: unknown): Set<string> {
  if (typeof value !== "string") return new Set();

  return new Set(
    value.split(" ").filter(Boolean)
  );
}

const scopes = parseOAuthScopeString(
  "orders:read reports:download"
);

scopes.has("orders:read");   // true
scopes.has("orders:export"); // false
scopes.has("orders");        // false
```

This snippet only splits the string **after the token has been verified**; it is not a complete access token verifier. If the provider uses an `scp` array, use a dedicated parser with data type validation. Avoid `includes("read")`, `startsWith("orders:")`, or loose regexes to infer permissions; those approaches easily confuse `read` with `read_all` or regular permissions with admin permissions.

## 7. Scope and multi-tenant authorization

In a SaaS system, each request typically carries at least two layers of scope:

- **Token action scope:** does the token allow the API to accept `orders:read` or `orders:export` requests?
- **Business data scope:** which tenant's, region's, and specific objects' orders is the subject allowed to read?

Example:

```text
user = An
tenant = tenant_A
role = sales_analyst
token scopes = [orders:read, orders:export]
allowed regions = [VN-SOUTH]
request = export orders where region=VN-NORTH
decision = DENY (exceeds data scope)
```

Even though the token has `orders:export`, An still lacks permission to export the North region. Callers must not specify `tenant_id=tenant_B` to bypass tenant boundaries. When an application supports tenant switching, the API must verify that the subject actually belongs to the active tenant and that the token holds an appropriate tenant scope; never trust a tenant ID passed solely by the client.

A safe approach is to compute `effectiveScope` on the server and apply it in database queries:

```sql
SELECT order_id, created_at, amount
FROM orders
WHERE tenant_id = $1
  AND region_id = ANY($2::text[])
  AND status = $3
ORDER BY created_at DESC, order_id DESC
LIMIT $4;
```

Parameters come from the verified tenant, policy-allowed region list, and validated conditions. Never run a tenant-wide query and filter permissions only in the UI, because export paths, caches, logs, or pagination can leak data.

Even a token issued with a trusted tenant claim only describes part of the context; when tenant relationships or permissions are revoked, the resource server must apply checking/revocation mechanisms matching the system's consistency requirements.

## 8. Scopes across token types and delegation flows

### 8.1. Access token and ID token

- **Access token:** issued for a client to call a resource server; the API verifies this token, its scopes, and related policies.
- **ID token (OpenID Connect):** informs the client of the authentication event and some identity details; **must not be used by default as an access token for APIs**.
- **Refresh token:** used to request a new access token per authorization server policy; not a credential to send directly to a resource server to read data.

Scopes like `openid`, `profile`, and `email` are common in OpenID Connect to request identity info/claims per provider specification. They do not automatically grant `orders:read` or `users:admin` at business APIs.

### 8.2. Delegated access: client acting on behalf of a user

For example, a reporting application is consented by An to access order data. Scopes granted to the client remain within allowed limits; **An can only delegate what policy actually permits**.

```text
An: allowed to view orders in tenant A, South region
Client: granted orders:read
API: returns only orders in tenant A, South region
```

If An's role changes, the API should not treat an old token as immutable proof of business permissions until `exp`. Define a permission update model and a way to reject revoked permissions.

### 8.3. Client credentials: service calling an API with its own identity

In machine-to-machine communication, a client can obtain an access token carrying scopes granted to the **application/service** without an interactive user. The resource server must identify the proper subject in this context: `client_id` or the authenticated service identity, rather than assuming `sub` is always a user.

For example, a report aggregation service has `reports:generate` but is only allowed to query tenants assigned via service policy. A scope granted to a service **does not mean it can read all tenants**.

### 8.4. Service-to-service and token exchange

When `frontend → orders-service → billing-service`, do not automatically forward the Orders API's access token verbatim to the Billing API. The token may have `aud=orders-api`; the Billing API must reject tokens with the wrong audience, even if the scope string looks valid.

An appropriate pattern is to use a token issued specifically for `billing-service`, with the minimum necessary scope and issued via a supported delegation mechanism (such as token exchange/on-behalf-of when supported by the platform). Never self-"upgrade scopes" in an intermediate service.

Distinguish:
- **Audience:** which API the token is intended for.
- **Scope:** which actions that API permits from the token.
- **Subject/actor:** which user and/or service is performing the operation.
- **Domain authorization:** which specific resources the subject/actor is permitted on.

All four must be properly understood when forwarding calls across multiple services.

## 9. Designing a scope system by least privilege

A useful scope set usually has readable names, clear actions, and avoids embedding volatile details:

| Design | Assessment | Reason |
|---|---|---|
| `orders:read` | Suitable for read boundary | Easy to distinguish from edit and export |
| `orders:update` | Suitable for edit boundary | Still requires object/field-level permissions |
| `orders:export` | Should be separated | Bulk export carries different risks from single reads |
| `users:role:assign` | Dedicated sensitive action scope | Requires additional RBAC, tenant, and anti-escalation checks |
| `admin` for all APIs | Too broad in many systems | Hard to bound, audit, and isolate impact of token compromise |
| `orders:*` | Use only if explicitly defined and truly needed | Not a default wildcard syntax in OAuth |
| One scope per order ID | Usually hard to manage | Object-level permissions should be enforced by ACL/policy, or a purposefully designed resource-bound token mechanism |

Several principles:

1. **Choose scopes by API capability** and separate actions with differing risk: read, write, export, delete, approve, administer.
2. **Do not grant unnecessary scopes** to a client. A statistics-only integration needs neither edit nor raw data export permissions.
3. **Do not treat roles as scopes by renaming them.** Roles belong to subject policy; scopes belong to delegated boundaries for a token/client.
4. **Prefer separate tokens per resource server** with explicit `aud`; avoid tokens usable across multiple APIs without an evaluated requirement.
5. **Consider lifetimes and revocability** by action sensitivity; administrative scopes require stronger controls than public data read scopes.
6. **Define exact scope contracts** between authorization server, client, and resource server; document which scope each endpoint requires and which additional policies apply.

Scope is a capability label issued by agreement. Never rely on a string containing the word `admin` to implicitly pass administrative privileges; always use server-maintained mappings.

## 10. Token expiration, refresh, and permission revocation

Access tokens have a lifetime, yet `exp` only indicates that the token is valid with respect to time; it does not confirm that the subject's role/ACL has not changed.

Suppose:

```text
09:00  Token grants orders:read to user_42, exp=10:00
09:05  Admin revokes permission to view sensitive orders
09:06  User continues sending the old token
```

If the API relies **solely** on the scope in the JWT, stale permissions may remain effective until token expiration. For rapid revocation requirements, the resource server needs an appropriate mechanism: evaluating business permissions against current sources, checking session/subject status, using permission versions, revocation lists, or configured introspection; each option has its own latency and cost.

Key points:

- **Refresh must not arbitrarily escalate scopes.** New tokens must respect originally allowed scopes and current authorization server policy; requests to expand scope must go through an appropriate authorization flow.
- **Downscoping** can be helpful when a service only needs a narrower subset of permissions than the source set. Actual mechanics depend on the authorization server; clients cannot alter a JWT themselves to produce a valid token.
- **Scopes in old tokens can become stale** when roles change. The API layer must still enforce business conditions that need immediate effect.
- **Decision caches/introspection caches must have bounded lifetimes** aligned with `exp`, revocation policies, and contextual conditions. An `allow` cache must never live indefinitely.
- **Consistency guarantees must be clearly defined.** Short TTLs reduce the staleness window, but do not by themselves guarantee immediate permission revocation.

For high-consequence operations such as administrative role assignment, payments, tenant deletion, or sensitive data downloads, it is usually advisable to check current permissions close to the time of action and apply extra safeguards if required by policy (such as recent MFA or approval).

## 11. Token scope and auditing, logging, error handling

### 11.1. Responses when tokens are invalid or lack permissions

Two situations must be distinguished:

- **No valid access token, or expired/wrong audience:** typically use HTTP `401 Unauthorized` with an appropriate `WWW-Authenticate` challenge.
- **Valid token, but missing scope or lacking business authorization:** typically use `403 Forbidden`. Under the OAuth bearer model, insufficient scope may return `error="insufficient_scope"` in `WWW-Authenticate` per specification.

Illustration:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:export"
Cache-Control: no-store
```

It is unnecessary to expose full roles, ACLs, resource IDs, or internal policies to the client. Private resource endpoints may return `404` to hide object existence under a consistent policy, while still logging the denial reason in internal audits.

### 11.2. What to audit?

Audits should answer **who requested which action, on which resource and tenant, which client the token represented, and whether the system allowed or denied it and why**. Useful fields may include:

```json
{
  "event": "authorization.decision",
  "actorId": "user_42",
  "clientId": "reporting_web",
  "tenantId": "tenant_A",
  "action": "orders:export",
  "resource": "orders",
  "decision": "deny",
  "reasonCode": "missing_token_scope",
  "requiredScope": "orders:export",
  "issuer": "https://auth.example.test",
  "policyVersion": "orders-policy-v7",
  "correlationId": "req_82e1"
}
```

**Do not write raw access tokens, refresh tokens, session cookies, or sensitive information into logs.** Even payloads/claims can contain PII or sensitive metadata; keep only necessary fields and set appropriate access controls and retention periods for audit logs.

When investigating unauthorized access, distinguish error categories: forged/invalid token, wrong `aud`, missing scope, role lacking permission, ACL denial, wrong tenant, or unmet context conditions. Each error type has a different remediation.

## 12. Common security mistakes

| Mistake | Why it is dangerous | Remediation |
|---|---|---|
| Decoding JWT and immediately trusting `scope` | Payload can be tampered with | Verify token with trusted issuer/audience/key/algorithm configuration |
| Using ID token to call APIs | Confuses token purpose and audience | Resource servers accept only appropriate access tokens |
| Matching scopes with `includes` or prefix | Similar permission names can be confused | Exact-match each scope per contract |
| `read` scope implicitly allows `export` | Bulk export exceeds read permission | Separate `orders:export` and export policies |
| Valid scope skips ACL checks | IDOR/BOLA: reading other users' objects | Check object, ownership, role, tenant, context |
| Trusting client-sent `tenantId` | Bypasses multi-tenant isolation | Use verified identity and enforce tenant in DB |
| API B accepts token with `aud=API A` | Token misused on wrong recipient | Verify audience on every resource server |
| Forwarding broad-scoped tokens across all services | Expands blast radius if token leaks | Narrow-scope tokens per audience and valid delegation flows |
| Logging access tokens | Anyone retrieving the token can use it as bearer | Redact tokens, log minimal metadata |
| Unexpired token skips further permission checks | Revoked roles/ACLs remain usable | Re-authorize and apply appropriate revocation mechanisms |
| Only hiding UI action buttons for missing scope | API can still be called directly | Enforce scope and policy checks on the server |
| Treating client credentials as a user admin | Grants overly broad tenant access to services | Build dedicated policies for service principals |

## 13. Token scope testing matrix

Testing must **simultaneously** verify three groups: valid token, appropriate scope, and business permissions on the resource. Include direct requests bypassing the UI.

| Test case | Input/scenario | Expected outcome |
|---|---|---|
| Valid token, sufficient scope, sufficient ACL | `orders:read` on in-scope order | Allowed and returns only permitted fields |
| Missing token | Call private API without `Authorization` | `401` |
| Invalid signature/token | Token with tampered payload | `401`; do not trust claims |
| Expired token | `exp` in the past | `401` |
| Wrong issuer | Token from untrusted issuer | `401` |
| Wrong audience | Token for API A used on API B | `401` or equivalent protocol rejection |
| Missing scope | Token with only `orders:read` calls `orders:export` | `403`, no data exported |
| Similar scope name | `orders:reader` instead of `orders:read` | Rejected; no prefix matching |
| Same scope, wrong tenant | User A tries reading tenant B's order | `403/404`, no leakage of B's data |
| Same scope, wrong object | User A guesses B's private order ID in same tenant | Rejected (IDOR/BOLA) |
| Same scope, missing role | Token has `orders:export` but user lacks export permission | `403` |
| Invalid context | Fresh MFA required but session expired | Rejected or re-verification requested |
| JWT with `scope` but unverified | Decoded payload looks valid | Rejected before verification |
| Malformed `scope` | Claim violates issuer contract | Rejected/no undefined scope granted |
| Service token calls wrong API | Service token with `aud=orders` sent to `billing` | Billing rejects |
| Client credentials wrong tenant | Service has `orders:read` but is disallowed on tenant B | Rejected |
| Role revoked while token unexpired | Old token still carries `orders:read` | Current permissions enforced per revocation SLA |
| Stale decision cache | Cached `allow` before policy change | Stale permission not used beyond allowed window |
| Client alters tenant ID | Changing `tenantId` in body/query | Scope not expanded |
| ID token calls resource server | Token with `openid profile` | Rejected as an access token |

### Illustrative automated tests

```ts
describe("GET /orders/:id", () => {
  it("rejects valid token missing orders:read", async () => {
    const token = await issueTestAccessToken({
      subject: "user_A",
      audience: "orders-api",
      scopes: ["orders:export"]
    });
    const response = await api.get("/orders/42", { token });
    expect(response.status).toBe(403);
  });

  it("rejects reading cross-tenant object even with sufficient scope", async () => {
    await seedOrder({ id: "42", tenantId: "tenant_B" });
    const token = await issueTestAccessToken({
      subject: "user_A",
      audience: "orders-api",
      tenantId: "tenant_A",
      scopes: ["orders:read"]
    });
    const response = await api.get("/orders/42", { token });
    expect([403, 404]).toContain(response.status);
  });

  it("rejects token with wrong audience", async () => {
    const token = await issueTestAccessToken({
      subject: "user_A",
      audience: "billing-api",
      scopes: ["orders:read"]
    });
    const response = await api.get("/orders/42", { token });
    expect(response.status).toBe(401);
  });
});
```

This is pseudocode requiring application-compatible fixtures and a test token issuer. Tests should verify not only status codes, but also **no data disclosed**, no unauthorized side effects, and audit logs containing the proper decision.

## 14. Practical exercise: designing scopes for a multi-tenant order system

A platform has three applications:

- **Sales Dashboard:** staff can view orders within their assigned region.
- **Reporting App:** analysts can generate reports, and certain individuals can export data.
- **Background Worker:** automated service that aggregates reports for assigned tenants.

Resources are `orders` and `reports`. Each record has `tenantId`, `ownerId`, `regionId`, and `classification`. Some reports contain sensitive information and require fresh MFA upon download.

Design requirements:

1. Define the scopes `orders:read`, `reports:read`, `reports:generate`, `reports:export`, and `reports:download`. State which clients may request these scopes and why.
2. For `GET /orders/{id}`, model **subject–action–resource–context**; indicate where the access token is checked and where RBAC/ABAC/ACL apply.
3. Design a query returning only data for the proper tenant, region, and permitted fields. Do not accept a self-declared `tenantId` to expand permissions.
4. Describe the token for the Dashboard, the token for the Worker, and the audience for each API. Explain why a Worker with `reports:generate` cannot export every report.
5. Build a mechanism to re-evaluate permissions when roles/ACLs are revoked while an access token is unexpired and when jobs run in the background.
6. Write at least six negative test cases: missing scope, wrong audience, wrong tenant, wrong ACL, expired MFA, and revoked permission while token is live.

**Evaluation criteria:** a request is allowed only when the token is valid and carries the appropriate scope **while simultaneously** business policy permits the subject to operate on that exact resource in the current context. Users cannot alter IDs or parameters, use tokens on the wrong API, or reuse scopes from another action to gain extra privileges.

## 15. Principles to remember

1. **Scope limits the capabilities granted to an access token**, without automatically granting permissions over all API resources.
2. **Token verification and authorization decisions are two distinct steps**: validate issuer, audience, lifetime, and signature/token status, then evaluate scope, RBAC/ABAC, ACL, tenant, and context.
3. **Match scopes by exact value** and per the issuer/resource server contract; never infer wildcards or prefix permissions unless explicitly defined.
4. **Distinguish access tokens from ID tokens and refresh tokens**; never use the wrong token type or audience.
5. **Granted scopes must be minimal and bound to each client/API**, especially in inter-service communication.
6. **Business permissions change even while tokens remain valid**; design re-checks, revocation, and caching aligned with security requirements.
7. **Server-side enforcement and negative testing** are prerequisites for scopes to genuinely prevent privilege escalation, unauthorized object access, and cross-tenant leakage.
