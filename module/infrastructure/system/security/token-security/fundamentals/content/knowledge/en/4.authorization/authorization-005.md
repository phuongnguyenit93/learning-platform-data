# Policy Evaluation at the Resource Server

When an API receives an **access token** with a valid signature, that is **still not enough** to permit the request. The token may have been issued by the right **Authorization Server**, be unexpired, and be intended for this API, yet the caller may still lack permission to view another customer's invoice, modify a finalized order, or access data belonging to a different tenant. The final decision rests with the **Resource Server**: here the system performs authorization **policy evaluation** for the **specific action, resource, and context**.

This lesson sits in the **Authorization** chapter of the SECURITY_TOKEN_SECURITY_FUNDAMENTALS module. Its content bridges the token trust model with OAuth 2.0/OIDC, JWT and opaque tokens, claims such as *iss*, *aud*, *scope*, token lifetimes, and dynamically changing business entitlements in real-world systems.

After this lesson, you will be able to:

- Distinguish **token validation** (is the token valid and trustworthy?) from **authorization policy evaluation** (is this request permitted?).
- Identify the data a Resource Server must use to make decisions: identity/subject, client, scope, resource, ownership relationships, tenant, business state, and context.
- Understand **Policy Enforcement Point (PEP)**, **Policy Decision Point (PDP)**, the role of an API gateway, and service-layer policies.
- Design an authorization example for a multi-tenant API, handle **401/403/404**, test denial paths, and balance caching against permission freshness.

## 1. Valid Token and Authorized Access Are Two Different Questions

Suppose an invoicing application exposes an endpoint:

~~~http
GET /tenants/t-17/invoices/inv-900 HTTP/1.1
Host: billing.example.org
Authorization: Bearer <access_token>
~~~

Here, invoice *inv-900* belongs to tenant *t-17*. The token may indicate the caller is account *user-42* and was granted scope *invoices:read*. Yet from the token alone, the API **does not know** whether this user is still a member of the tenant, holds a role permitted to read invoices, or whether the invoice actually belongs to that tenant.

Two decision layers:

| Layer | Question | Example Data to Check | Outcome |
|---|---|---|---|
| **Token validation** | Is this a trustworthy and active access token for this API? | Signature or introspection, *iss*, *aud*, *exp*, *nbf*, token type | Establishes trusted principal/claims or rejects |
| **Policy evaluation** | Is this principal allowed to perform this action on this resource under these conditions? | Scope, membership, role, ownership, invoice state, tenant, timestamp | Permit/Deny, optionally with enforcement obligations |

A **valid scope is not unconditional access**. Scope generally expresses the permission boundary granted to the client or limits how the access token can be used, such as *invoices:read*. Effective permission is usually the **intersection** of token-granted scopes and the Resource Server's current policies.

Conceptually:

~~~text
Permit = valid_access_token
         AND correct_audience
         AND scope_allows_action
         AND current_subject_entitlement
         AND resource_policy_allows_action
         AND applicable_context_constraints
~~~

If a required condition is not proven or authorization data is untrusted, the system should **deny by default**. The formula merely outlines groups of conditions; each system must define exact policies, missing-data handling, and execution order.

### Where Does OAuth 2.0/OIDC Draw the Boundary?

- **Authorization Server** authenticates or evaluates authorization per flow, issues access tokens, and decides granted token scopes.
- **Resource Server** receives the access token, must verify the token is meant for itself, and then **enforces resource-protection policies on its own**.
- **Client** is the application carrying the token. The client cannot declare itself authorized merely because the UI showed or hid a button.
- **OpenID Connect** issues ID tokens for client identity authentication. **Do not use ID tokens in place of access tokens** to access APIs.

In the **client credentials** flow, the principal may represent a service or client **with no end user**. Policy must distinguish machine client privileges from user privileges, avoiding treating every *sub* value as a signed-in user account.

## 2. Policy Evaluation Workflow at the Resource Server

~~~mermaid
sequenceDiagram
    actor Caller as Client
    participant API as Resource Server / PEP
    participant Auth as Token verifier
    participant Store as Data/Entitlement store
    participant PDP as Policy Decision Point
    Caller->>API: Request + access token
    API->>Auth: Validate token and audience
    alt Token invalid
        Auth-->>API: Reject
        API-->>Caller: 401 Unauthorized
    else Token valid
        Auth-->>API: Trusted principal + claims
        API->>Store: Load resource and current entitlements
        Store-->>API: Resource, tenant, membership, status
        API->>PDP: Evaluate subject, action, resource, context
        PDP-->>API: Permit or Deny
        alt Permit
            API-->>Caller: Authorized result
        else Deny
            API-->>Caller: 403 Forbidden or policy-approved 404
        end
    end
~~~

The workflow typically consists of:

1. **Normalize request and identify action**: for example, HTTP GET on an invoice endpoint corresponds to action *invoice.read*. Do not rely solely on the URL: the service must know which business operation is actually requested.
2. **Verify the access token**: the Resource Server confirms a trusted issuer, matching audience, token type, temporal validity, signature and algorithm (for JWTs), or checks status via a trusted introspection source (for opaque tokens).
3. **Construct principal from verified data**: determine user/service and client, along with relevant scopes/claims. Never treat Base64url-decoded claims as trustworthy before checking signatures and validity conditions.
4. **Load resource details and current entitlements**: such as the tenant owning the invoice, membership, role, ownership relationship, and lock/edit state of the invoice from server-controlled data.
5. **Evaluate policy**: combine token scopes, role/attribute/relationship policies, business constraints, and context. Return an explicit decision.
6. **Enforce the decision at the actual access point**: only query sensitive data, return results, or perform side effects when permitted. For updates, ensure authorization conditions do not become false between check and write.

The diagram separates PEP/PDP to illustrate roles. In practice, PEP and PDP can reside in **the same application**; an HTTP call to a separate PDP service per request is not mandatory.

## 3. What Data Is Policy Evaluated On?

A sufficiently explicit decision is typically modeled along **subject – action – resource – context**, along with client and scope information:

| Data Group | Example | Trusted Source and Notes |
|---|---|---|
| **Subject** | User ID, service account, account status | Identity from verified token; current status may require querying user store |
| **Client** | Client ID, application type, calling service | Verified claim or context; distinguish user tokens from machine tokens |
| **Action** | *invoice.read*, *invoice.approve*, *invoice.export* | Mapped from endpoint/business operation on server; do not let client pick privilege level |
| **Resource** | ID, owning tenant, creator, invoice state | From database/trusted service; do not take attributes solely from request body |
| **Token grant** | Audience, scopes, token type, lifetime | Verified JWT or introspection from trusted Authorization Server |
| **Current relationships/entitlements** | Active membership, accountant role, ownership, delegation | Trusted entitlement store; mind update/revocation latency |
| **Context** | Timestamp, authentication method, risk level, workflow state | Trusted source; never directly trust self-asserted IP/headers unless via trusted proxy |

### Claims That Cannot Automatically Become Current Entitlements

Suppose a JWT issued at 09:00 contains role *ACCOUNTANT* with a 30-minute lifetime. At 09:05, an administrator revokes the accountant role. If the API only verifies the signature and the role stored inside the JWT, until 09:30 the token still carries the stale role. When **immediate privilege revocation** is required, the Resource Server needs a way to check current policy, entitlement version, or revocation state; or use short-lived tokens with an explicitly accepted latency window.

Similarly, a *tenant_id* claim can help narrow scope, but **does not replace** checking which tenant the invoice actually belongs to and whether the subject still holds rights in that tenant. The *tenantId* parameter in a URL path is **untrusted input** until compared against server data.

## 4. RBAC, ABAC, and ReBAC in the Same Policy

A Resource Server can combine multiple ways of expressing privileges:

| Model | Idea | Example | Limitation When Used Alone |
|---|---|---|---|
| **RBAC** (Role-Based Access Control) | Assign permissions by role | *ACCOUNTANT* can view invoices in tenants they belong to | Having a role does not prove the invoice belongs to that tenant |
| **ABAC** (Attribute-Based Access Control) | Decide based on attributes of subject, resource, and context | Allow approval only when invoice is *PENDING* and amount is under threshold | Attributes must come from a sufficiently trusted and fresh source |
| **ReBAC** (Relationship-Based Access Control) | Rights based on relationships | Creator can view own invoices; manager views team invoices | Relationships must be scoped to the right context/tenant |

All three models can appear together. For example, to allow viewing an invoice:

~~~text
token has scope invoices:read
AND subject is still a member of the tenant owning the invoice
AND (
      role in tenant is ACCOUNTANT or AUDITOR
      OR subject is the invoice creator
    )
~~~

To **approve** an invoice, in addition to scope *invoices:approve*, policy may require the *APPROVER* role, invoice status *PENDING*, and disallowing the creator from self-approving. This is **business policy** enforced by the Resource Server; the Authorization Server cannot fully infer it from a generic scope.

**Least-privilege principle:** scopes set a protocol- and grant-level boundary, while roles/attributes/relationships enforce resource-specific conditions. Never infer that a scope such as *invoices:read* grants permission to read **every** invoice in the system.

## 5. Running Example: Policy Evaluation for a Multi-Tenant Invoice API

### 5.1. Explicit Policy Design

Suppose *billing-api* has two actions:

| Action | Token Conditions | Current Data Conditions |
|---|---|---|
| **invoice.read** | Access token for *billing-api* with scope *invoices:read* | Invoice belongs to target tenant; subject is an active member; has *ACCOUNTANT*/*AUDITOR* role or is invoice creator |
| **invoice.approve** | Token for *billing-api* with scope *invoices:approve* | Subject is active member, *APPROVER* role, invoice belongs to tenant, status *PENDING*, subject is not creator |

Suppose the issuer is *https://auth.example.org*. An illustrative-only JWT payload:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "billing-api",
  "scope": "invoices:read invoices:approve",
  "exp": 1900000000
}
~~~

This is merely **illustrative claim content**, not a usable JWT. The Resource Server must verify signature, issuer, audience, validity, and applicable revocation policies before feeding claims into authorization decisions. Space-delimited scopes are a common profile convention; scope parsing and requirements must follow the actual API contract.

Consider these requests:

| Scenario | Token | Server-Side Data | Decision |
|---|---|---|---|
| User-42 reads tenant T17 invoice | Valid token, has *invoices:read* | Active T17 membership, role *ACCOUNTANT* | **Permit** |
| User-42 reads tenant T99 invoice | Valid token, has *invoices:read* | No T99 membership | **Deny** |
| User-42 approves T17 invoice | Has *invoices:approve* | Role *APPROVER*, but user-42 is creator | **Deny** |
| User-42 reads T17 invoice after membership removal | Unexpired token, has *invoices:read* | Membership revoked | **Deny** if policy checks current state |
| Token for *reports-api* calls *billing-api* | Similar scope | Audience mismatch | **Reject token** before evaluating permissions |
| Service A uses client credentials | Valid token for *billing-api* | Policy only allows users with membership | **Deny** unless separate policy exists for machine principals |

These cases show that policies must enforce **both token-level and resource-level checks**. Even two requests using the same token can yield different outcomes because the target object or state has changed.

### 5.2. Pseudocode for Evaluating Invoice Read Access

~~~text
handleGetInvoice(request):
    token = extractBearerToken(request)

    # Use preconfigured library/gateway for full validation
    principal = validateAccessToken(
        token,
        trustedIssuer = "https://auth.example.org",
        expectedAudience = "billing-api",
        allowedAlgorithms = configuredAlgorithms,
        requiredTokenType = "access_token"
    )
    if principal is invalid:
        return 401

    if principal.kind != "user":
        return 403
    if not principal.hasScope("invoices:read"):
        return 403

    routeTenant = request.path.tenantId
    invoiceId = request.path.invoiceId

    # Never return an invoice from another tenant even if ID is guessed
    invoice = repository.findByIdAndTenant(invoiceId, routeTenant)
    if invoice is missing:
        return 404

    membership = membershipStore.findActive(
        principal.userId, invoice.tenantId
    )
    if membership is missing:
        return 404  # Policy may hide existence

    permitted = membership.role in ["ACCOUNTANT", "AUDITOR"]
                or invoice.createdBy == principal.userId
    if not permitted:
        return 403

    return 200, projectAllowedInvoiceFields(invoice, principal)
~~~

This pseudocode intentionally separates **access token verification**, **loading current data**, and **policy enforcement**. In production applications, use reputable security libraries for JWT/introspection, signatures, token profiles, and exception handling; never write custom signature/decoding logic. Data lookups must be safe against cross-tenant queries and avoid leaking data in logs/exceptions.

Key points:

- A user cannot change *tenantId* in the URL to cross into another tenant simply because they hold a scope.
- A client cannot send *role=ADMIN* in a request and expect the API to trust that role.
- Results are filtered via *projectAllowedInvoiceFields* when fields have differing visibility rules. Viewing an invoice **does not necessarily** grant viewing every sensitive field on it.
- Returning **404** instead of **403** can hide resource existence. Apply this consistently and avoid turning responses or timing into information leakage channels.

### 5.3. Writes Require Avoiding Time-of-Check to Time-of-Use Gaps

For an action like approving an invoice, policy may require *PENDING* state. If permissions are checked and then another thread alters data before the update occurs, the initial decision can become stale. This is the **time-of-check to time-of-use (TOCTOU)** problem.

A worthwhile implementation approach is to check state conditions and modify data within the **same transaction** and bind conditions directly into the update statement:

~~~sql
UPDATE invoices
SET status = 'APPROVED'
WHERE id = :invoice_id
  AND tenant_id = :tenant_id
  AND status = 'PENDING'
  AND created_by <> :approver_id;
~~~

**Note:** the statement above **does not perform full authorization by itself**. Beforehand, the system must still verify token, scope, and membership/role; within the transaction, current entitlements must hold per the chosen consistency level. The SQL merely shows how to bind invariants, tenant, and state simultaneously to prevent updating a resource that no longer qualifies. If affected rows is 0, never report approval success.

## 6. PEP, PDP, and Placement of Permission Controls

- **PEP – Policy Enforcement Point:** where operations are blocked or allowed per policy decision. Can reside at a gateway, middleware, controller, or service layer; must prevent data access and side effects when the decision is Deny.
- **PDP – Policy Decision Point:** where rules are applied to subject, action, resource, and context to produce a decision. Can be a function inside the app, a policy library, or a centralized policy service.
- **Policy Information Point (PIP):** attribute source for the PDP, such as membership/role data, ownership, and resource state.
- **Policy Administration Point (PAP):** where policy versions and entitlement change workflows are managed/operated; not necessarily a separate service.

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway / coarse PEP"]
    G --> API["Billing API / resource PEP"]
    API --> PDP["Policy decision logic / PDP"]
    PDP --> PIP["Membership, invoice, context / PIP"]
    PDP -->|Permit or Deny| API
    API --> DB["Protected data / operation"]
~~~

A **Gateway** can validate tokens, audience, and endpoint-level scopes to reject requests early. However, gateways typically **do not know** which tenant an invoice belongs to or who created it. Policies regarding ownership, per-tenant rights, order state, or record-level data must be enforced where **trusted business context** exists.

If the PDP is separated into a shared service, the API remains the PEP and bears responsibility for **enforcing** the outcome. A PDP decision must stay bound to the exact input subject, action, resource, tenant, and context; avoid reusing a Permit result for another invoice or subject. When the PDP cannot return a valid result, sensitive operations should **deny per defined policy** instead of defaulting to allow.

## 7. JWT, Opaque Tokens, Caching, and Permission Freshness

A Resource Server may validate different access token styles:

| Mechanism | Token Validation Step | Impact on Policy Evaluation |
|---|---|---|
| **Self-contained, signed JWT** | Verify signature, issuer, audience, lifetime, token type, security conditions | Claims are locally available, yet current membership, ownership, and entitlements may still require querying data |
| **Opaque token** | Introspection or state lookup at trusted source | Can obtain *active* status, scopes, and returned claims; must still enforce resource policies |
| **JWT + revocation check** | Verify token plus check denylist/epoch/state per policy | Shrinks stale-permission window at the cost of state and cache dependencies |

With self-contained access tokens, **there is no guarantee that roles inside a JWT reflect current entitlements** down to the second. If roles or memberships are copied into the token at issuance, the Resource Server must decide how much staleness is acceptable. Strategies include:

1. **Query current entitlements at the Resource Server** for sensitive operations, such as payment approval, viewing personal data, or managing permissions.
2. **Short-lived tokens** to limit how long stale claims remain valid; suitable only when token-lifetime revocation latency is acceptable.
3. **Permission version/epoch** or session status checked at the API when rapid revocation is needed; trades off lookup cost.
4. **Decision/entitlement caching** with complete keys (subject, client when needed, action, resource, tenant, policy version...), short TTL, and invalidation mechanisms. Caching reduces load but can retain stale Permits after revocation.

Never cache a **Permit for an entire endpoint** keyed only on *sub* or *scope* because different resources under the same endpoint can have different permissions. With caching, account for changes in **resource** (tenant, owner, state), **subject** (locked, role removed), and **policy** (new rules), not just JWT expiration time.

**Introspection does not eliminate policy evaluation.** An opaque token with *active=true* proves the token remains valid per the Authorization Server; it does not grant reading every resource. Conversely, introspection caching can create revocation lag similar to caching JWT claims, even though validation is centralized.

## 8. HTTP Responses and Avoiding Information Leakage

For APIs using Bearer tokens, distinguish errors by **decision source**:

| Case | Common Response | Reason |
|---|---|---|
| Missing token, bad signature, expired, wrong issuer/audience, or unacceptable token | **401 Unauthorized** | Lacks valid authentication credentials for the resource |
| Valid token but missing required scope | **403 Forbidden** | Lacks granted scope; may return Bearer challenge with *insufficient_scope* per relevant standard |
| Valid token and scope, but insufficient role/membership/record permission | **403 Forbidden** | Business policy denied |
| Resource does not exist or policy intentionally hides existence | **404 Not Found** | Avoids disclosing resources the caller must not know about, when applied consistently |

Example response for invalid token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="billing-api", error="invalid_token"
~~~

Example denial due to insufficient scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="billing-api", error="insufficient_scope"
~~~

Client-facing messages must not expose sensitive info about memberships, tenants, hidden resources, or internal rules. Server-side logs should capture enough information for auditing, such as **verified principal ID, client, action, relevant resource ID, policy version, decision, and reason code**, without logging raw access tokens, refresh tokens, passwords, or keys.

Note that **401** does not always mean the user needs to "log in again"; the token may have the wrong audience or the client may be sending the wrong token type. And **403** does not mean the UI can override access if the API denied it.

## 9. Common Design Mistakes

1. **Verifying only the JWT signature and allowing all requests.** A valid token only passes token validation; audience, scope, resource permissions, and current state remain.
2. **Using role/tenant from request body or query parameters as truth.** Clients can tamper with these. Only use them as filters/requests to compare against trusted data.
3. **Treating any bearer token with matching scopes as equivalent.** Must verify issuer, audience, token type, and delegation context; APIs must reject ID tokens or tokens issued for other APIs.
4. **Treating scope as complete business authorization.** Scope *invoices:read* does not confirm permission for a specific invoice, tenant, or data field.
5. **Placing policies only at the gateway.** Gateways lack sufficient data for object-level authorization; services must block at the resource access point.
6. **Fetching/returning data before checking permissions.** This leaks data via responses, logs, background jobs, or event messages even if the controller eventually returns 403.
7. **Caching Permits too long or omitting resource/tenant from cache keys.** When memberships or policies change, unauthorized access may persist.
8. **Failing open when PDP, JWKS, introspection, or membership store errors.** Never skip critical checks just to keep requests flowing; define explicit error-handling policies prioritizing resource protection.
9. **Checking permissions only when enqueuing async requests.** Workers executing jobs later must receive trusted authorization context or re-evaluate permissions per designed policy; never rely on a self-asserted user ID in the payload.
10. **Ignoring transactions when updating resources.** State/relationships may change between check and write; bind update conditions, transactions, or locking when needed.

### Minimum Test Scenarios

Test both **Permit** paths and independent **Deny** paths: missing token, expired token, wrong issuer/audience, missing scope, revoked permissions with unexpired token, right role in wrong tenant, right tenant with wrong owner, changed resource state, service token misapplied to user policy, nonexistent resource, PDP/entitlement store failure, and un-invalidated cache after revocation.

A meaningful test traces from request to final data/side effect and asserts **no side effects occur** when policy denies, rather than just testing a helper function returning boolean.

## 10. Review Questions and Key Principles

**1. A JWT has a valid signature, is unexpired, and includes a read scope. Why does the API still return 403?** Because permissions may depend on membership, role, tenant, ownership, or resource state. Token validation and policy evaluation are two independent steps.

**2. Can a Resource Server delegate everything to the Authorization Server?** The Authorization Server decides which tokens to issue under protocol and grant policies; the Resource Server remains responsible for enforcing access decisions on specific resources. A centralized PDP may be used, yet the PEP at the access point must still enforce the outcome.

**3. Why can a role claim in a JWT be insufficient?** Claims reflect issuance time; roles/memberships may have changed since. If immediate updates are needed, current state or revocation mechanisms are required.

**4. Why must policies care about audience?** An access token issued for another API must not bypass the current API's trust boundary even if scope names overlap.

**5. Does an opaque access token with introspection result `active=true` automatically permit reading an invoice?** No. The API must still identify the action and verify permissions on the specific invoice.

**6. When can 404 replace 403?** When policy wants to hide the existence of a resource the caller is not permitted to know about, provided it is handled consistently and creates no other information leak channels.

**Key Takeaway:** **An access token serves as an authenticated input and privilege boundary, while the Resource Server is where final resource access is enforced.** A trustworthy decision combines a verified token, audience/scope, subject/client, action, resource, current entitlements, and context; defaulting to deny when evidence is lacking. Proper policy design also places controls at the right points, handles revocation/caching, and verifies behavior with negative test cases.
