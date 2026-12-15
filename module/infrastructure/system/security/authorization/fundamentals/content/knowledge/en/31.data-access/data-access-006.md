# Service authorization in data access

## Learning objectives

Within the **Data access** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson focuses on **whether one service is permitted to perform operations on data through another service**. This is a concrete application of authorization across **subject, action, resource, and context**. After completing it, you will be able to:

- Distinguish authenticating a service identity from authorizing a service; distinguish the service's own permissions from permissions delegated on behalf of a user.
- Design permission checks per action, data object, and tenant, even when a call has already passed through an API Gateway or internal network.
- Place authorization enforcement at the service owning the data, coordinated with access policies, database queries, and auditing.
- Recognize common vulnerabilities such as trusting the internal network, forwarding tokens with the wrong audience, *confused deputy*, IDOR/BOLA, and overly broad access scopes.
- Write test cases for allowed paths, denied paths, context switches, and permission expiration/revocation.

## 1. What is service authorization?

Suppose a system has three components:

- **Report Service** generates reports upon user requests.
- **Invoice Service** owns the invoice-reading APIs and invoice data.
- **Invoice Database** is accessed only by Invoice Service under granted privileges.

A user signs in to Report Service. To build a report, Report Service calls Invoice Service to fetch an invoice. There are at least **two independent authorization questions**:

1. Is Report Service permitted to invoke Invoice Service's invoice-reading operation?
2. Is the user whom Report Service is serving permitted to view **that specific invoice** belonging to **that specific tenant**?

A successful TLS connection, a valid token, or both services sitting inside the same internal network only tells you part of the **caller's identity and call validity**. They do not prove the call is authorized to read that invoice.

One way to express the decision is:

```text
Decision = authorize(
  subject  = { calling_service, effective_user },
  action   = "invoice:read",
  resource = { invoice_id, owner_id, tenant_id },
  context  = { requested_tenant, purpose, policy_version, time }
)
```

The outcome must be **ALLOW** or **DENY** under the active policy. When reliable data is missing to make a decision, the system defaults to **DENY** (*fail closed*).

### Where do authentication and authorization differ?

| Question | Example | Relevant mechanism |
| --- | --- | --- |
| **Authentication — who is calling?** | Does the connection come from a workload with identity `report-service`? | mTLS / workload identity, token signature and validity checks |
| **Authorization — what may it do?** | Is `report-service` allowed to call `invoice:read`? | Scopes, permissions, service-to-service policy |
| **Data authorization — on which records?** | May a user in tenant A read invoice `INV-42` of tenant A? | Object-level permissions, membership, ownership, tenant filters |
| **Field authorization — which fields are visible?** | May the report return the customer's bank account? | Field-level policy, projection/masking |

Common confusion: **mTLS is a mutual connection authentication mechanism**, not a blanket policy allowing every action. Likewise, a validly signed token with the wrong `audience`, missing permissions, or pointing to another tenant is still insufficient for access.

## 2. Two kinds of permissions to distinguish

### 2.1. Permissions of the service as a subject

A scheduled job such as **Settlement Worker** reconciling transactions may run without an interactive user. Here, the subject is the workload/service identity, e.g., `settlement-worker`. Policy must specify which actions that workload may perform and over what data scope.

Examples:

| Calling service | Action | Scope that may be granted | Must NOT be implicitly inferred |
| --- | --- | --- | --- |
| `report-service` | `invoice:read` | Invoices the user is permitted to view | Permission to edit or delete invoices |
| `settlement-worker` | `payment:reconcile` | Transactions belonging to the assigned reconciliation batch | Permission to read all customer profiles |
| `notification-service` | `invoice:summary:read` | Minimal fields needed to send notifications | Permission to read full payment details |

Never adopt a rule like "every internal service is an admin." Each workload needs least privilege, bounded by action, object, and purpose.

### 2.2. Permissions exercised on behalf of a user (on-behalf-of)

When Report Service handles a request from user `u-17`, distinguish:

- **Actor/calling service:** Report Service is the component actually sending the call to Invoice Service.
- **Effective user:** `u-17` is the principal holding rights to the invoice.
- **Tenant:** the organization the request is operating in.

A secure model requires **both the calling service's permissions and the user's data permissions to be valid**:

```text
ALLOW =
  service_is_authorized_to_call("invoice:read")
  AND delegated_user_is_valid_in_tenant
  AND user_is_authorized_for_this_invoice
  AND invoice_belongs_to_requested_tenant
  AND required_context_conditions_hold
```

Never synthesize a user identity from an `X-User-Id` header sent by a calling service. If delegation is required, user identity and actor relationships must be protected by a trustworthy mechanism, such as a delegation token issued by a trusted issuer specifically for **the receiving service**. Check both the actor's permissions and the effective user's permissions at the receiving boundary.

**Note:** A service running background jobs without an effective user does not automatically inherit admin privileges. It is **its own distinct subject type** with its own policy.

## 3. Trust boundaries in a service call chain

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant R as Report Service
    participant I as Invoice Service
    participant P as Policy / Membership
    participant D as Invoice DB
    U->>R: Request report for invoice INV-42
    Note over R: Validate request at entry service
    R->>I: GET /invoices/INV-42 + audience-scoped token
    Note over I: Authenticate caller, check service permissions
    I->>P: Check user, permission, tenant, resource
    P-->>I: ALLOW or DENY
    alt ALLOW
        I->>D: Conditional SELECT with invoice_id + tenant_id
        D-->>I: Authorized scoped data
        I-->>R: Only allowed fields returned
        R-->>U: Report
    else DENY
        I-->>R: 403 / 404 per resource-disclosure policy
    end
```

At each service boundary, **the receiving service** must independently decide authorization for the operations it exposes. The fact that an API Gateway authenticated the user does not let Invoice Service skip authorization checks. This is especially critical if Invoice Service can also be called by workers, schedulers, message consumers, or other services.

Common mechanisms for carrying and verifying identity:

| Mechanism | Useful for | What else must be checked |
| --- | --- | --- |
| mTLS or workload identity | Authenticating the calling service, protecting the channel | Whether that service is authorized for this **action** and **resource** |
| Service access token | Carrying client identity and granted scopes/permissions | Signature, issuer, audience, expiry, token type, permissions, and context |
| User delegation (on-behalf-of) token | Carrying user identity plus delegation context | Actor, user, tenant, delegated scope, live data-access validity |
| Policy Decision Point (PDP) | Making centralized policy-based decisions | Enforcement at the receiving service, trusted inputs, handling PDP failures |
| DB grants and Row-Level Security (RLS) | Limiting operations and rows at the DB layer | Accurate identity/tenant context; never letting apps arbitrarily widen DB privileges |

**Audience is a critical boundary.** An access token issued for Report Service is not automatically valid at Invoice Service. When delegating across services, mint or exchange tokens for the target service's audience with appropriate scopes and actor claims. Never blindly forward client-supplied tokens to every downstream service.

## 4. Determining permissions by action, resource, and tenant

For `GET /tenants/{tenantId}/invoices/{invoiceId}`, the decision cannot rest solely on the endpoint name:

1. **Subject:** Verified calling service identity; if delegated, valid user identity and valid delegation relationship.
2. **Action:** `invoice:read`, distinct from `invoice:update`, `invoice:export`, or `invoice:delete`.
3. **Resource:** The invoice identified by `invoiceId`, with owner, status, tenant, and sensitive fields.
4. **Context:** Requested tenant, active membership, purpose, business conditions, and policy version.

For example, the same user may read invoices they created, yet not read a colleague's invoices. A service holding the `invoice:read` scope must still be denied if the effective user lacks permission on the requested invoice.

### Data-access authorization must enter the query

A controller-level check like "the user has role `member`" is insufficient. A query filtering only by ID can inadvertently return another tenant's data:

```sql
-- Missing tenant binding: easily leads to out-of-scope access.
SELECT id, tenant_id, owner_id, amount
FROM invoices
WHERE id = $1;
```

At minimum, the query must bind to the verified tenant:

```sql
SELECT id, tenant_id, owner_id, amount
FROM invoices
WHERE id = $1 AND tenant_id = $2;
```

Parameter `$2` must come from **authenticated and authorized tenant context**, never directly from an untrusted header. After fetching the object, continue checking object-level permissions and return only permitted fields. A system with RLS can add database-layer rules, but must still set tenant context safely per connection/transaction.

## 5. Enforcement example at the data-owning service

The TypeScript snippet below illustrates an **Invoice Service** handler called by Report Service on behalf of a user. `verifyTrustedAccessToken` represents a library/middleware that fully verifies signature, issuer, audience, expiration, and token format, normalizing `scope` into `scopes`. This example focuses on **authorization**, not token issuance.

```typescript
type VerifiedCaller = {
  clientId: string;
  userId: string;
  tenantId: string;
  scopes: string[];
};

async function readInvoice(request: Request) {
  const caller: VerifiedCaller = await verifyTrustedAccessToken(request, {
    issuer: TRUSTED_ISSUER,
    audience: "invoice-service"
  });

  // Workload/actor permission to invoke the API.
  if (caller.clientId !== "report-service" ||
      !caller.scopes.includes("invoice:read")) {
    throw new ForbiddenError();
  }

  // Reject a URL tenant differing from the authorized tenant.
  if (request.params.tenantId !== caller.tenantId) {
    throw new ForbiddenError();
  }

  // Membership and permissions loaded from live authoritative source.
  const membership = await memberships.findActive(
    caller.userId, caller.tenantId
  );
  if (!membership) {
    throw new ForbiddenError();
  }

  // Bind tenant directly in the query; parameterize to avoid SQL injection.
  const invoice = await db.oneOrNone(
    `SELECT id, tenant_id, owner_id, amount, status
     FROM invoices WHERE id = $1 AND tenant_id = $2`,
    [request.params.invoiceId, caller.tenantId]
  );
  if (!invoice) {
    throw new NotFoundError();
  }

  // Object permission: read any invoice or only own invoices.
  const mayRead = membership.permissions.has("invoice:read:any") ||
    (membership.permissions.has("invoice:read:own") &&
     invoice.owner_id === caller.userId);
  if (!mayRead) {
    throw new ForbiddenError();
  }

  // Select only fields policy allows this client to receive.
  return {
    id: invoice.id,
    amount: invoice.amount,
    status: invoice.status
  };
}
```

Here, checks on **service scope**, **membership**, **ownership**, and **tenant** are all necessary. This illustrates a user-delegated flow; service-only tasks require a separate handler/policy with workload identity and narrow scope limits, rather than skipping steps when `userId` is empty.

In a real system, permissions may be evaluated by a PDP instead of `membership.permissions`. Invoice Service remains the **Policy Enforcement Point (PEP)**: the receiving service builds a decision request from trusted identity and resource facts, calls the PDP, allows access only on a valid **ALLOW**, and denies by default when no decision is obtained.

### Separation of enforcement checkpoints

| Layer | Typical responsibility | What happens if missing |
| --- | --- | --- |
| API Gateway / entry service | Input validation, route restrictions, throttling | Invalid requests penetrate deep into the system |
| Data-owning service | Verify calling service, action, user, tenant, object permissions | Internal callers can abuse overly broad privileges |
| Data access / repository | Embed tenant, owner, and status conditions in queries | Data leaks even if the controller checks partially |
| Database | Least-privilege DB roles, RLS where appropriate | Service bugs can widen query scope |
| Audit / observability | Record actor, effective user, resource, decision | Hard to investigate who accessed what data and why |

Never give every service global database credentials. If only Invoice Service owns invoice data, Report Service should call Invoice Service's authorized API unless an explicit data architecture and direct-access policy is designed.

## 6. Commonly exploited scenarios

### Confused deputy — a service tricked into abusing its own privileges

Report Service holds permission to read many invoices to build reports. A user only allowed to view `INV-42` modifies the URL to `INV-99`, belonging to someone else. If Invoice Service only checks "is the caller Report Service?" and returns `INV-99`, Report Service becomes a *confused deputy*: it uses its broad privilege to serve an unauthorized user's request.

**Prevention:** bind the effective user's identity and delegated scope to a trustworthy request; at Invoice Service, verify the user's permission on **that exact invoice** before reading/returning data. Never infer object permission from permission to call the API.

### Broken Object Level Authorization (BOLA/IDOR)

When an API takes `invoiceId` from the URL, changing `invoiceId` suffices to probe other invoices unless resource/tenant checks exist. Tests must involve at least two users and two tenants, including same-tenant different-owner cases.

### Validly signed token used for the wrong purpose

A token meant for `report-service` must not be accepted by Invoice Service if its audience omits `invoice-service`. Expired tokens, wrong issuers, wrong token types, or missing scopes must also be rejected before reading data. If rapid revocation is required, pair short-lived tokens with live permission checks and/or token revocation commensurate with risk.

### Queues, events, and background jobs

A message consumer handling `GenerateInvoiceReport` is also an entry point. Never treat `tenantId`, `requestedBy`, or `invoiceId` in a payload as proof of authorization. Verify event provenance per system architecture, identify the processing workload, and check permissions/scope at execution time. Long-queued jobs must account for user permissions changing between enqueue and execution; policy must define when a decision remains valid.

### Caching and time-varying permissions

Caching results solely by `invoiceId` without including tenant/user permissions in the cache key can serve records to unauthorized callers. Caching authorization decisions for too long can preserve revoked access. Set appropriate TTLs, cache scoping, and invalidation; sensitive operations should check live permission state as business policy dictates.

## 7. Auditing and error responses

For every significant decision, log **timestamp, request/correlation ID, calling service, effective user (if present), tenant, action, resource identifier, decision, reason code / policy version**. Protect logs according to sensitivity; avoid logging access tokens, secrets, full invoice contents, or unnecessary personal data.

API responses should be consistent:

- **401 Unauthorized:** missing or unverifiable credentials.
- **403 Forbidden:** subject authenticated, but lacks permission.
- **404 Not Found:** may be used when the resource does not exist or policy intentionally hides out-of-scope resource existence; keep behavior consistent to avoid leaks.

When the policy or membership service fails, never fail open to ALLOW. Return an error appropriate to system state and log the indeterminate decision for operational handling.

## 8. Minimum test matrix

Set up two tenants **A/B**, two users **Alice/Bob** in A, and a private invoice in B. Test both service permissions and user data permissions:

| Case | Expected outcome |
| --- | --- |
| Caller granted `invoice:read`; Alice has permission on Alice's invoice in tenant A | ALLOW; return only allowed fields |
| Missing credentials or expired/invalid-signature token | 401; no query or data returned |
| Token with audience intended for another service | 401; token rejected |
| Valid caller lacking `invoice:read` action | 403 |
| Valid caller, right scope, but Alice lacks permission on Bob's invoice in tenant A | DENY (403 or 404 per policy) |
| Valid caller, right scope, requesting tenant B invoice while token/user is in tenant A | DENY; disclose no tenant B data |
| User membership revoked after token issuance | DENY per designed permission freshness strategy |
| Service-only worker calls endpoint requiring user delegation | DENY; do not auto-elevate to admin |
| Consumer processes message with tampered `tenantId` | DENY when scope mismatches trusted context |
| PDP unresponsive or policy source unavailable | DENY / fail closed; log for investigation |
| Query or cache returns data from another tenant | Test must fail and flag leak |

Test **Invoice Service** directly (bypassing the entry service) as well as other data paths like background jobs, GraphQL resolvers, bulk exports, search, and message handlers. Test changing record IDs, switching tenants, revoked permissions, and higher-privilege actions like bulk export.

## 9. How to self-review a design

Before taking a data API live, ensure you can answer:

1. **Who is calling?** Which workload identity is verified? Is there a delegated user? Does the token match issuer and audience?
2. **Calling to do what?** Which specific action is permitted for the service and effective user? Are scopes overly broad?
3. **Which data?** Which tenant owns the resource, what are the ownership or business conditions, and which fields must be restricted?
4. **Who enforces?** Does the data-owning service check permissions on every path, and do DB queries apply proper tenant/condition bindings?
5. **What if something fails?** How do missing facts or unavailable policies DENY; does the audit trail capture enough for investigation without leaking secrets?

### Applied exercise

A system has an `Export Service` that creates a CSV of a tenant's invoices. Export Service is permitted to call Invoice Service with scope `invoice:export`. User Alice may only view her own invoices, yet the request specifies `tenantId=A` and `all=true`.

Identify the minimum checks required before returning CSV data: Export Service's identity and permission; Alice's identity, membership, and export permission; tenant binding; owner-based invoice scope; exportable fields; volume limits; and auditing. Without `invoice:export:any`, never treat `all=true` as authorization to export all invoices in tenant A.

**Takeaway:** Effective service authorization must pass through **service identity → action permission → user delegation (if any) → tenant/object/field policy → enforcement at the data-owning service and queries**. That is how RBAC, ABAC, and object-level permissions are applied consistently across a multi-service system.
