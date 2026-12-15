# Over-Privileged Scope

## Learning Objectives

After this lesson, you will be able to:

- Explain what **over-privileged scope** means in OAuth 2.0/OIDC and why it increases the **blast radius** when access tokens or client credentials are compromised.
- Distinguish **requested scope**, **client-registered/allowed scope**, **user-consented scope**, **granted scope**, **scope encoded in the access token**, and **final permissions enforced by the Resource Server (RS)**.
- Distinguish **scope, role, permission, claim, audience, resource, and tenant**; understand why a scope does not inherently represent specific data objects or ownership.
- Identify threats: scope inflation, consent phishing, cross-API token reuse, excessive client credentials, resource/audience selection bugs, scope mapping flaws, and privilege escalation during refresh/token exchange.
- Design authorization around **least privilege**, **deny by default**, Authorization Server (AS) issuance policies, and RS operation/resource enforcement.
- Understand how to evaluate authorization across **client, subject, grant, audience/resource, API operation, tenant, and risk context**, rather than trusting token signatures alone.
- State the limits of JWT/JWS signatures, opaque tokens, mTLS/DPoP sender-constraining, refresh-token rotation, and token revocation with respect to over-privileged scopes.
- Build pseudocode/Java/Spring Security implementations and negative test matrices to prevent over-scoped tokens from granting unauthorized access.
- Design auditing workflows, scope drift monitoring, consent reviews, incident response for already-issued over-privileged tokens, and a production checklist.

## 1. What Is Over-Privileged Scope?

In OAuth 2.0, **scope** is a set of system-defined strings describing the **access boundaries requested for or granted to an access token**. Illustrative examples for an Orders system:

~~~text
orders:read      Read order data the caller is permitted to view
orders:create    Create orders within permitted boundaries
orders:approve   Approve orders when business conditions are met
orders:refund    Request or execute refunds per policy
~~~

These strings are **not universal global scopes**. They are conventions jointly defined by the AS/RS and the API contract.

**Over-privileged scope** occurs when a client or access token is issued **more, broader, or more sensitive scopes** than required and authorized for the intended task.

Example:

~~~text
Actual need:
    Dashboard only needs GET /api/orders.

Appropriate scope:
    orders:read

Erroneously granted scopes:
    orders:read orders:approve orders:refund

Risk:
    If the token is copied, an attacker can invoke approve/refund APIs.
    If the RS only checks "scope is present" without checking permissions
    on the specific order/tenant, the impact becomes far greater.
~~~

A token with a **valid JWT signature**, **expected issuer**, and **unexpired `exp`** can still be over-privileged. The signature confirms the token's contents were protected by a trusted key; it **does not prove every scope inside the token is necessary or business-authorized**.

### Three Severity Levels

| Case | Risk | Remediation |
| --- | --- | --- |
| Client registered with overly broad scopes, though tokens receive narrow scopes | Latent privilege escalation in future token issuances. | Narrow client registration/allowed scopes and consent/grant workflows. |
| AS issues tokens with scopes exceeding need or policy | Token carries excessive authority immediately upon issuance. | Fix issuance policy, revoke erroneous tokens/grants, and audit affected resources. |
| RS permits actions beyond scope or beyond resource permissions | Enforceable authorization flaw exploitable directly. | Fix RS authorization, enforce route/method/object checks, and audit. |

**Least privilege must be enforced at both the AS and the RS.** Restricting scopes at issuance is necessary, yet never replaces per-API authorization checks.

## 2. Why Is This a Threat Rather Than Merely Bad Configuration?

Broad scopes expand a **credential's capabilities**. When a credential leaks, over-privileged configuration turns a minor token theft incident into widespread unauthorized data access or mutation.

~~~mermaid
flowchart LR
    A["Client only needs to read Orders"] --> B["AS issues AT with read + approve + refund"]
    B --> C["Token stored in browser/logs/cache"]
    C --> D["Attacker copies Bearer AT"]
    D --> E["Calls Orders Approve / Refund APIs"]
    E --> F["RS checks scopes loosely or omits resource checks"]
    F --> G["Executes actions beyond original need"]
~~~

An attack chain might require zero signature forgery, cryptanalysis, or AS compromise. An attacker only needs an **active Bearer access token** carrying excessive privileges and an API willing to honor them.

### Impacted Security Properties

- **Confidentiality:** broad read scopes expose excessive records or sensitive data categories.
- **Integrity:** write/approve/delete scopes enable unauthorized data modification.
- **Availability:** admin or bulk-operation scopes can disrupt service availability.
- **Separation of duties:** a single client holding both create and approve scopes on the same object can break dual-control rules.
- **Accountability:** sharing one high-privilege token across multiple workloads obscures which workload actually needed the permission.
- **Blast radius:** a token leaked in one location can be abused across multiple endpoints or services unless scope and audience are tightly constrained.

**The goal of least privilege is not merely having fewer scope strings in a token**, but minimizing the **actions, resources, lifetime, and context** a credential can affect.

## 3. Who Decides Scopes at Each Stage?

Never treat the **`scope` parameter** in an authorization request as granted authority.

~~~mermaid
flowchart TD
    C["OAuth Client: requested scope"] --> R["Client registration / policy allowlist"]
    R --> U["User/grant consent and subject authority, if applicable"]
    U --> AS["Authorization Server: issues authorized scope for resource"]
    AS --> T["Access token records granted scope"]
    T --> RS["Resource Server: checks scope + object/tenant permission"]
    RS --> O["ALLOW or DENY specific operation"]
~~~

### Privilege Sets

Notation:

- **S_req:** scopes requested by the client.
- **S_client:** scopes permitted for the client registration/client type.
- **S_grant:** scopes approved by the subject/consent or authorization grant.
- **S_resource:** scopes valid for the target resource/audience.
- **S_risk:** scopes still allowed by policy in the current risk context.
- **S_issued:** scopes actually issued by the AS and embedded in the token.

For a policy modeling scopes as independent labels where set intersection applies, the conceptual model is:

\[
S_{\text{issued}}\subseteq
S_{\text{req}}\cap S_{\text{client}}\cap S_{\text{grant}}
\cap S_{\text{resource}}\cap S_{\text{risk}}
\]

**Note:** this illustrates the case where the AS grants a subset of requested scopes. In OAuth, an AS may apply **scope defaulting/mapping/normalization** per contract, and scopes can carry domain implications or dependencies. Do not apply set intersection mechanically across all cases; define and test an **explicit issuance policy**. The invariant is that **clients never gain authority merely by asking for it**.

### Request/Response Example

~~~http
GET /authorize?response_type=code&client_id=dashboard-web&scope=openid%20orders%3Aread%20orders%3Arefund&state=EXAMPLE_STATE&code_challenge=EXAMPLE_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: identity.example.test
~~~

The client asks for **orders:refund** as well. If the client is registered solely for `orders:read`, the AS **must not implicitly grant `refund` simply because the request included it**. The AS may reject the request or narrow the scopes per policy, profile, and protocol.

When the AS grants scopes differing from those requested, **the OAuth token response must report the actually granted scopes** as specified in RFC 6749:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "EXAMPLE_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

This is an illustrative response, not a real token. Clients **must never assume** they received every requested scope solely because the token endpoint returned HTTP 200.

## 4. Scopes, Roles, Permissions, Claims, and Audiences Differ

| Concept | Meaning | Example | Common Mistake |
| --- | --- | --- | --- |
| **Scope** | Capability granted to an OAuth access token per API contract. | `orders:read` | Treating scope as permission to read every order of every tenant. |
| **Role** | Set of responsibilities/functions of a principal within an app. | `OrderApprover` | Copying a user's full admin role into every client token. |
| **Permission** | Right to perform an action on a specific resource. | Approve `order#123` in tenant A | Checking only the role without checking order state or ownership. |
| **Claim** | Attribute inside a token asserted by the issuer. | `sub`, `aud`, `scope`, `client_id`, `tenant_id` | Trusting claims before verifying signature/trust. |
| **Audience** | Target resource or recipient the token is intended for. | `orders-api` | Presenting a token meant for Reports to Payments. |
| **Resource indicator** | Identifier of the target resource requested by the client per profile (e.g., RFC 8707). | `https://orders.example.test/api` | Letting clients pick arbitrary resources and attach admin scopes. |
| **Tenant / organization** | Data/organizational boundary of resources. | `tenant-blue` | Trusting `tenant_id` from request body without verifying token + DB. |
| **Authorization grant / consent** | Authorization decision for a client in context. | Dashboard allowed to read user's orders | Allowing indefinite scope expansion or cross-resource reuse without policy checks. |

### A Scope Is Not Ownership of Every Object

An access token contains:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-101",
  "aud": "orders-api",
  "scope": "orders:read",
  "tenant_id": "tenant-blue",
  "exp": 1796000000
}
~~~

Assume all cryptographic checks pass. The token is still **not permitted** to access an order belonging to `tenant-red`, another principal's order, or policy-restricted objects. The RS must enforce **record-level and tenant-level authorization** using its own trusted state.

### Scope Does Not Replace Audience

A token carrying `orders:read` with **`aud=reports-api`** must never be accepted by Orders simply because the string `orders:read` appears. Audience defines **where the token may be presented**, while scope defines **capabilities the recipient may consider**; both must match.

### Role Does Not Automatically Become Scope

Just because a user holds the `FinanceAdmin` role does not mean every OAuth client they sign into should receive **`payments:approve`**. The AS must check client registration, grant/consent, requested resource, and policy/risk before deciding which scopes to issue.

## 5. Types of Over-Privileged Scopes

| Pattern | Example | Impact |
| --- | --- | --- |
| **Excessive breadth** | `orders:*` or generic `read`/`write`/`admin`. | A single token reaches far more APIs than intended. |
| **Unnecessary sensitive scope** | List-view dashboard granted `orders:refund`. | Token theft escalates into fraud or tampering. |
| **Cross-resource privilege** | One AT accepted by both Orders and Payments. | Lateral movement across services. |
| **Cross-tenant privilege** | Read scope lacking tenant binding. | Data across multiple organizations becomes readable. |
| **Long-lived broad access** | Broad AT with long `exp`, or RT preserving broad grants. | Extended exploitation window. |
| **Client credential overgrant** | Batch worker needing `reports:read` granted `payments:approve`. | Compromising a reporting workload yields financial mutation power. |
| **Consent overreach** | App requests scopes unrelated to real features. | Users approve unnecessary privileges. |
| **Scope escalation on refresh** | RT issued for `read`, yet new AT gets `write`. | Privilege persistence/escalation bypassing proper authorization. |
| **Overbroad token exchange** | Downstream token gains wider scopes than input/policy allow. | Service-to-service privilege escalation. |
| **Semantic mapping bug** | `orders:read` mapped equivalently to `orders:approve`. | RS enforces incorrect authority. |
| **Default allow** | Empty scope claim defaults to broad permissions. | Missing claim turns into admin access. |
| **Wildcard/prefix matching** | `orders:read:all` accepted as matching `orders:read` (or vice versa). | Matcher/parser flaw causes privilege escalation. |

**A “broad” scope is not automatically a bug in every context.** An operational service may legitimately hold elevated permissions under strict controls, provided there is a **verified business need, accepted risk, bounded lifetime, auditing, and enforcement**. Over-privilege is **deviation from minimum required authority within the trust context**, not a static blacklist of words.

## 6. Attack Pattern: Scope Inflation

**Scope inflation** occurs when scopes are improperly expanded across an authorization or token-transformation step.

Example:

~~~text
Client registration:
    allowed = {orders:read}

Requested:
    {orders:read, orders:approve}

Expected:
    deny orders:approve (or reject request)

Actual bug:
    AS copies requested scope unchanged into JWT:
    scope = "orders:read orders:approve"
~~~

The bug can be trivial:

~~~java
// WRONG: client input must never become granted authority.
String grantedScope = request.getParameter("scope");

claims.put("scope", grantedScope);
~~~

**Valid JWT signatures cannot catch this bug**: the AS genuinely signed the flawed claims. An RS checking only scope presence will honor that elevated authority unless independent permission/policy checks exist.

### Three Common Inflation Points

1. **Authorization endpoint:** requested scopes are treated as effective grants before checking registration/consent.
2. **Token endpoint:** the code/grant held only `read`, yet the token claims builder pulls `requestedScopes` instead of `persistedGrantedScopes`.
3. **Refresh / token exchange:** the initial grant was narrow, yet the client appends `write`/`admin` on a follow-up request.

### Impact Does Not Depend on Token Format

If the AS issues an **opaque AT** with overly broad backend scope metadata, RS introspection returns the same over-privileged scopes as a JWT. Switching from JWT to opaque **does not fix flawed issuance policies**.

## 7. The Resource Server Is the Mandatory Final Boundary

An RS should evaluate multiple independent conditions:

~~~text
TOKEN ACCEPTANCE:
    correct trusted issuer
    AND correct audience
    AND correct token type/profile
    AND valid signature or trusted introspection
    AND exp/nbf, revocation and sender-binding rules satisfied

AUTHORIZATION:
    required scope for endpoint/method exists
    AND subject/client is allowed for this action
    AND tenant/resource ownership matches
    AND current resource state satisfies business policy
    AND additional controls (approval/step-up/SoD) hold when required
~~~

**Never collapse both check groups into “if the JWT is valid, allow”.** A properly signed JWT proves authenticity under key trust; it never confirms the user is permitted to approve the current order or that the client may execute high-risk actions.

### Example Policy at the Orders API

| Endpoint | Minimum Scope | Business Checks |
| --- | --- | --- |
| `GET /api/orders` | `orders:read` | Only permitted list, tenant-bounded. |
| `GET /api/orders/{id}` | `orders:read` | Order exists; principal authorized to view that order. |
| `POST /api/orders` | `orders:create` | Client/user allowed to create within tenant. |
| `POST /api/orders/{id}/approve` | `orders:approve` | User authorized to approve, no self-approval, valid state. |
| `POST /api/orders/{id}/refund` | `orders:refund` | Financial policy, amount limits, secondary approval. |
| `DELETE /api/orders/{id}` | `orders:delete` | Deletion policy and audit logging. |

Paths and scopes are illustrative. **`orders:approve`** may be necessary, yet **not sufficient**. If the order belongs to another tenant, the user is approving their own order, or business state forbids approval, the RS must reject.

## 8. Threat Model: From Broad Scopes to API Abuse

~~~mermaid
sequenceDiagram
    participant C as Dashboard OAuth Client
    participant AS as Authorization Server
    participant X as Attacker
    participant RS as Orders API
    participant DB as Orders Database

    C->>AS: Request scope=orders:read
    Note over AS: Misconfigured client policy grants excessive scopes
    AS-->>C: AT with read + approve + refund
    X-->>X: Copies AT from exposed log/storage
    X->>RS: POST /orders/123/approve with AT
    RS->>RS: Verifies JWT and sees orders:approve
    alt RS also checks business permission
        RS-->>X: 403 Forbidden
    else RS checks scope only
        RS->>DB: Marks order approved
        DB-->>RS: OK
        RS-->>X: 200 OK
    end
~~~

In this scenario, issuing overly broad scopes is an **AS policy flaw**, while omitting ownership/order checks is an **RS authorization flaw**. Combining both produces far worse impact than either flaw alone.

### Defense-in-Depth Principles

- AS **never issues scopes outside policy**.
- Clients **request only scopes needed for features**.
- RS **denies operations lacking the required scope**.
- RS **enforces business permissions directly on the target resource**.
- Logging and revocation aid detection and containment, yet **never replace authorization checks**.

## 9. Least Privilege Starting at OAuth Client Registration

The Authorization Server must maintain trusted configuration for **`client_id`**, client type, grant types, redirect URIs, **allowed scopes**, and **allowed resources**.

~~~yaml
# Illustrative policy, not a standard client registration schema.
clientId: orders-dashboard
allowedGrantTypes: [authorization_code]
allowedScopes: [openid, profile, orders:read]
allowedResources: [https://orders.example.test/api]
accessTokenMaxTtlSeconds: 600
~~~

### Client Allowlist Is a Ceiling, Not an Automatic Grant

- Register only scopes needed for current functionality.
- Separate clients with differing trust/risk levels; never share one super-client across workloads.
- Never share credentials across development, staging, and production.
- Bind **`client_id` → allowed grant types → scopes → resources/audiences**.
- Require security review or approval for sensitive scopes.
- Check user entitlements, grant/consent, and authorization policies **after** the client allowlist.
- Never allow clients to expand registration dynamically via OAuth request parameters.

A client **might** be allowed to request `orders:approve`, while a specific user still lacks approval rights. Registration sets an **upper bound**; it does not approve every transaction.

## 10. Consent Overreach and Unneeded User Scopes

An order-viewing app requesting:

~~~text
openid profile orders:read orders:approve payments:refund offline_access
~~~

creates **consent overreach** risk. Users may click Allow due to confusing descriptions, cluttered UIs, or misleading app branding.

**User consent never overrides AS policy**: even if a user clicks Allow, scopes outside client registration, user entitlements, or resource policy must still be denied.

Mitigations:

1. **Minimum upfront consent:** request only essential scopes for the active feature.
2. **Incremental authorization:** request additional scopes only when the user invokes a feature requiring them, if supported.
3. **Clear scope descriptions:** clearly distinguish view, create, approve, delete, and refund.
4. **Sensitive scope review:** allow only vetted clients to request privileged capabilities.
5. **Step-up / re-consent when needed:** require fresh authentication evidence for sensitive operations.
6. **Grant management:** let users/admins view and revoke consents, enforced by the AS.
7. **Token issuance consistency:** the AS must read persisted granted scopes, never copying raw `requestedScope` strings.

Seeing a scope in the consent UI **does not prove** the grant was saved or the AT received it.

## 11. OIDC Scopes Are Not Business API Permissions

Standard OpenID Connect scopes:

~~~text
openid profile email address phone offline_access
~~~

govern authentication claims and provider profile attributes; they **do not grant permissions** on business APIs like Orders or Payments.

Wrong:

~~~text
if token.scope contains "openid":
    allow GET /api/orders
~~~

**`openid`** is not equivalent to `orders:read`. Likewise, an **ID token** issued to a Relying Party/client is not an OAuth access token meant for the Orders RS.

### `offline_access` and Grant Lifetime

In OIDC profiles, **`offline_access`** typically relates to issuing refresh tokens. If a refresh token is tied to an overly broad grant, the client—or an attacker holding the RT—can mint new ATs for as long as the grant stays active.

**Never assume `offline_access` unconditionally yields a refresh token**: the AS still checks client/grant/consent/policy. RT rotation and reuse detection help catch theft, yet do not narrow granted scopes.

## 12. Client Credentials: Workload Authority Is Not End-User Authority

The OAuth 2.0 **Client Credentials Grant** issues ATs to a service/client based on client authentication and authorization policy; there is no delegated end-user consent in the request.

~~~http
POST /oauth/token HTTP/1.1
Host: identity.example.test
Authorization: Basic EXAMPLE_CLIENT_AUTH
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports%3Aread
~~~

### Threat: Over-Privileged Machine Tokens

~~~text
Workload = reports-exporter
Required scope = reports:read
Misconfigured grant = reports:read payments:approve users:admin
~~~

If the exporter's secret/private key leaks, an attacker can mint or use tokens carrying permissions wholly unrelated to reporting.

Defenses:

- Give each workload its own client identity/registration with dedicated allowed scopes and resources.
- Never build a super-privileged service client shared across batch jobs.
- Limit TTLs and protect keys/secrets; use mTLS, `private_key_jwt`, or workload identity where appropriate.
- RS validates the client principal, tenant/data boundary, and business permissions.
- Never assume **`sub` always represents a human user** when processing `client_credentials` ATs.
- Holding `reports:read` does not imply permission to read reports across all tenants.

**Machine-to-machine least privilege** relies on workload authorization and client/resource policy rather than end-user consent.

## 13. Refresh Tokens: Scopes Must Never Expand on Refresh

Suppose the original grant is:

~~~text
client = orders-dashboard
resource = orders-api
granted scopes = {orders:read}
RT family = F
~~~

The client later sends:

~~~http
POST /oauth/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=EXAMPLE_RT1&scope=orders%3Aread%20orders%3Aapprove
~~~

**The AS must not grant `orders:approve` merely because `scope` appeared in the refresh request.** Under OAuth 2.0, scopes requested during refresh must not exceed the original grant, and current policy may narrow them further.

~~~text
originalGranted = {orders:read}
requestedAtRefresh = {orders:read, orders:approve}

if requestedAtRefresh not permitted by originalGranted:
    reject escalation according to protocol/policy
~~~

Adding new privileges requires a proper **authorization/grant update flow**, never sneaking them into a refresh call.

### Rotation Does Not Prevent Inflation

Refresh token rotation and reuse detection detect replay of spent RTs. They **do not constrain granted scopes** if the token endpoint blindly copies raw requested scopes into the new AT.

### When a User Loses a Role

If a user loses the Approver role or an admin revokes consent, subsequent refreshes must not keep issuing `approve` without checking policy. The AS must evaluate the grant, client, current subject entitlements, and active policy.

Scopes inside already-issued ATs **do not automatically change when a user loses a role**. Cutting off access before `exp` requires revocation/online RS checks or appropriately short lifetimes.

## 14. Token Exchange and Downstream Delegation

In a multi-service architecture:

~~~text
Dashboard AT (aud=frontend-api, scope=orders:read)
    -> BFF
    -> Orders API
    -> Payments API
~~~

Systems may use OAuth Token Exchange (RFC 8693) to mint downstream tokens under a trust/delegation contract.

### Threat: Scope Inflation During Exchange

~~~text
Input token:
    aud=frontend-api
    scope=orders:read

Requested output:
    aud=payments-api
    scope=payments:refund

Bug:
    AS verifies only the input token and accepts the requested output
    without checking client/actor/delegation/resource policy.
~~~

**A valid input token never entitles the requester to arbitrary output scopes or resources.**

An AS performing token exchange must validate actor/client identity, subject, target resource, requested token type, delegation rights, risk context, and output audience.

### Do Not Compare Scope Strings Mechanically

Upstream and downstream scopes may use different naming conventions, so output scopes need not match input strings verbatim. However, **output authority must derive from a defined, tested policy**, never caller self-declaration.

### Confused Deputy

A BFF holds its own `payments:refund` credential. A caller holding only `orders:read` invokes the BFF to trigger a refund.

If the BFF uses **its own elevated credentials** on behalf of an unauthorized caller, it becomes a **confused deputy**. Always verify caller authority, tenant, amount, operational policy, and approvals **before** invoking downstream credentials.

## 15. Audience and Resource Indicators Constrain Where Tokens Work

OAuth Resource Indicators (RFC 8707) explicitly indicate target resources per profile.

~~~http
GET /authorize?response_type=code&client_id=dashboard-web&resource=https%3A%2F%2Forders.example.test%2Fapi&scope=orders%3Aread&state=EXAMPLE_STATE&code_challenge=EXAMPLE_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: identity.example.test
~~~

The AS must confirm the client is permitted to request that resource, the scopes are valid for that resource, and grant/consent constraints hold.

### Two Dangerous Mistakes

1. **Overly broad multi-audience AT:** one leaked token works against multiple APIs.
2. **Cross-resource acceptance:** Orders accepts an AT with `aud=payments-api` because it shares the same issuer and a matching scope string.

### Scope-Name Collision

~~~text
Orders scope = write (edit orders)
Payments scope = write (modify payments)
~~~

If an RS checks only `write` while ignoring audience, tokens cross trust boundaries. Namespaced scopes like `orders:write` and `payments:write` reduce ambiguity, yet **never replace audience validation**.

### Defenses

- AS binds allowed resources and scopes to clients/grants.
- RS validates issuer, audience, and token type for every endpoint.
- Never accept ID tokens or UserInfo tokens in place of Orders access tokens.
- Never allow token headers to pick JWKS or issuer trust outside allowlists.
- Never share one admin token across multiple services just to save a network call.
- Token exchange must enforce explicit output audience and delegation policies.

## 16. Over-Privileged Scopes in Multi-Tenant SaaS

A multi-tenant Orders SaaS serves many organizations. **`orders:read`** describes only an abstract capability; it does not specify which tenant or owner's order is accessible.

Example token:

~~~json
{
  "iss": "https://identity.example.test",
  "aud": "orders-api",
  "sub": "user-blue-17",
  "client_id": "dashboard-web",
  "scope": "orders:read",
  "tenant_id": "tenant-blue",
  "exp": 1796000000
}
~~~

If `user-blue-17` calls `GET /api/orders/order-red-550`, the Orders RS must verify **which tenant owns the order** and whether the principal has access to it—not merely check for `orders:read`.

### Complementing Scopes With ABAC/ReBAC

~~~text
allowReadOrder(principal, order):
    token contains orders:read
    AND principal is allowed in order.tenant
    AND (principal owns order OR allowed team relationship)
    AND current business policy allows visibility
~~~

Scope is a **necessary** gate, while membership, ownership, and business state must come from a trusted database or policy service.

### Never Trust Caller-Declared Tenants

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
X-Tenant-ID: tenant-red
Authorization: Bearer EXAMPLE_BLUE_USER_TOKEN
~~~

A tenant header may serve as a routing hint, yet **grants zero authorization**. The server cross-checks the authenticated principal/client, tenant membership, and actual ownership.

### Can Cross-Tenant Scopes Exist?

Yes—for approved support/admin roles or internal workloads under strict policy—requiring:

- Dedicated client/service identities and bounded allowed tenant ranges.
- Reason codes/ticket links where appropriate.
- Step-up auth, approvals, and separation of duties.
- Short TTLs, record-level audit logs, and anomalous-access alerts.
- Explicit denials for restricted data classifications.
- Regular risk and privilege reviews.

Having `all` inside a scope name **never grants global access** unless RS policy explicitly implements it.

## 17. Wildcards, String Matching, and Policy Ambiguity

Some APIs define scopes like:

~~~text
orders:*
admin
write
all
~~~

OAuth permits such names, yet they invite overly broad authority and **matching bugs** when services interpret them differently.

### Mistake 1: Substring Matching

~~~java
// WRONG: can match "not-orders:read" or "orders:read:all".
if (scopeClaim.contains("orders:read")) {
    allowRead();
}
~~~

Correct: parse scopes per token profile, then test **exact set membership**.

~~~text
Set<String> granted = parseGrantedScopes(verifiedAccessToken);

if (!granted.contains("orders:read")):
    DENY
~~~

RFC 6749 separates scope tokens with spaces in the `scope` parameter. Depending on profile, some issuers emit JWTs with a **space-delimited `scope` string** or an **`scp` array**. The RS must follow the agreed profile rather than treating arbitrary claims as scopes or merging strings loosely.

### Mistake 2: Prefix Matching

~~~text
required = orders:read
granted = orders:read:all

if granted.startsWith(required):
    ALLOW
~~~

Colon-delimited scopes imply no automatic inheritance hierarchy. If an API supports hierarchies or wildcards, enforce a **formal mapping policy**, peer review, and negative tests.

### Mistake 3: Case and Normalization Bugs

Compare scope names per registered profile. Never implicitly lowercase, strip prefixes, remove diacritics, or multi-decode strings in ways that collapse distinct scopes into one.

### Mistake 4: Default Grant on Missing Claim

~~~text
if scope claim is missing:
    assume orders:admin
~~~

**Missing or invalid scopes must result in denial on scope-protected endpoints**, unless an explicit API policy specifies otherwise. Never fall back to elevated permissions when claims are absent.

## 18. Caller-Supplied Headers and Bodies Are Never Granted Authority

Dangerous request:

~~~http
POST /api/orders/123/approve HTTP/1.1
Host: orders.example.test
Authorization: Bearer EXAMPLE_AT
X-User-Role: Admin
X-Requested-Scope: orders:approve
Content-Type: application/json

{"tenant_id":"tenant-blue","approved_by":"admin"}
~~~

Headers and body fields sent by callers **are never trusted authorization assertions**.

The RS must rely on:

1. Verified/trusted access tokens or introspection results.
2. Authenticated client/principal identity.
3. Trusted database or authorization policy metadata.
4. Verified delegation/approval state if required by the action.

When gateways forward internal identity headers:

- Block external Internet clients from bypassing the gateway.
- Strip or overwrite any caller-supplied identity headers.
- Authenticate gateway→backend traffic.
- Never let backends trust `X-User-Role` from unverified sources.
- Consider service-to-service mTLS and internal policy binding.

**Scopes can never be elevated simply because the caller claims to need higher authority.**

## 19. Authorization Servers Must Issue Scopes Deny-by-Default

An AS must treat requested scopes as **untrusted requests** and compute granted scopes from trusted policy.

~~~text
1. Authenticate client if required by flow.
2. Validate grant type, redirect URI, PKCE and client binding.
3. Resolve client registration: allowed scopes/resources.
4. Resolve grant, user consent/entitlement when applicable.
5. Resolve intended resource and audience policy.
6. Apply sensitive scope, tenant, time and risk limits.
7. Decide actual granted scopes (or reject).
8. Persist grant/authorization per lifecycle and transaction.
9. Mint token with correct granted scopes, aud, iss, typ, exp.
10. Audit policy decision; never log raw access token.
~~~

### Issuance Pseudocode

~~~text
function issue(request, authenticatedClient, trustedGrant):
    require client active and grant type allowed
    resource = resolveTrustedResource(request, client)
    require resource in client.allowedResources

    requested = parseScopeTokensStrictly(request.scope)
    require requested within client.allowedScopes
    require requested known for resource

    if grantType == authorization_code:
        require trusted authorization transaction
        grantedCeiling = persistedGrant.allowedScopes
        require subject/consent policy

    if grantType == client_credentials:
        grantedCeiling = workloadPolicy(client, resource)
        require no implicit end-user privileges

    if grantType == refresh_token:
        require RT active/bound to client
        grantedCeiling = originalGrant.allowedScopes
        require no new scope beyond original grant

    actual = applyIssuerPolicy(
        requested, grantedCeiling,
        client, resource, currentRisk
    )

    if actual not permitted:
        reject per OAuth/profile contract

    persist authorization context
    sign AT with actual scopes and specific audience
~~~

This is an **illustrative policy model**; not every AS must reject the entire request if an out-of-allowlist scope is requested—it may narrow scopes per contract or reject. The invariant is that **client requests never make the final authorization decision**.

### Default Scopes Require Review

Wrong:

~~~text
if request.scope empty:
    grant all scopes registered for client
~~~

An AS may assign default scopes per RFC 6749/policy, yet **must never default to maximum registered privileges**. Defaults must be explicit, minimal, and tested.

## 20. Token Claims: Privilege Sources Must Be Trusted

Illustrative JWT access token:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-101",
  "aud": "orders-api",
  "client_id": "dashboard-web",
  "scope": "orders:read",
  "iat": 1796000000,
  "exp": 1796000600
}
~~~

This is a mock payload, not a signed token. Claims are trustworthy only after JWT signature, key trust, and issuer validation.

### Privilege Claims Vary by Profile

- **`scope`:** space-delimited scope tokens per OAuth/JWT AT profile.
- **`scp`:** array or variant used by certain providers per contract.
- **`roles`/`permissions`:** separate claims, not automatically synonymous with OAuth scopes.
- **`authorization_details`:** structured permissions in Rich Authorization Requests (RFC 9396) per profile.
- **`tenant_id`/`sub`/`client_id`:** context for evaluating resource permissions, not blanket grants.

**Never blindly union `scope`, `scp`, `roles`, and `permissions` into a maximal set.** If multiple claims are consumed, enforce issuer-specific mappings and clear precedence.

Example:

~~~json
{
  "scope": "orders:read",
  "roles": ["ADMIN"]
}
~~~

If the Orders RS treats any `ADMIN` role claim as equivalent to `orders:approve`, it grants unintended power even though the AT only received `read`. Verify that role claims are **scoped to the right resource, emitted by a trusted issuer, and mapped properly by local policy**.

### Valid Signatures Can Still Carry Overgrants

~~~json
{
  "iss": "https://identity.example.test",
  "aud": "orders-api",
  "sub": "user-read-only",
  "scope": "orders:approve"
}
~~~

If an AS bug issues this token, the signature simply confirms the AS signed those claims. The RS must still verify **whether the principal is permitted to approve the specific order**, consulting current permissions or denylists when required.

## 21. Java 17: Checking Exact Scope Membership

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

public final class ExactScopePolicy {

    private ExactScopePolicy() {}

    public static Set<String> parseScopes(String verifiedClaim) {
        if (verifiedClaim == null || verifiedClaim.isBlank()) {
            return Collections.emptySet();
        }

        String[] parts = verifiedClaim.trim().split(" +");
        Set<String> values = new HashSet<>(Arrays.asList(parts));

        for (String item : values) {
            if (item.isBlank() || item.length() > 128) {
                throw new IllegalArgumentException("Invalid scope");
            }
        }

        return Set.copyOf(values);
    }

    public static boolean containsExact(
            String verifiedScopeClaim, String required) {
        return parseScopes(verifiedScopeClaim).contains(required);
    }

    public static void main(String[] args) {
        if (!containsExact("orders:read orders:create", "orders:read")) {
            throw new AssertionError("Read must match");
        }
        if (containsExact("orders:read", "orders:approve")) {
            throw new AssertionError("Approve must not match");
        }
        if (containsExact("not-orders:read", "orders:read")) {
            throw new AssertionError("Substring confusion");
        }

        System.out.println("Exact scope tests PASS");
    }
}
~~~

### Explicit Limitations

- `verifiedScopeClaim` must originate strictly from an AT whose issuer, audience, signature, and token type are already verified—never from an HTTP header.
- This parser illustrates **space-delimited scopes**. `scp` arrays or custom claims need profile-specific parsers.
- Enforce limits on total token size, number of scope tokens, syntax/length, and duplicates per policy.
- Never auto-convert roles or client requests into scopes.
- Exact membership checks only one condition; the RS must still verify **tenant, ownership, resource state, and operation-specific policy**.

**Wrong:** calling `String.contains("orders:read")` on raw scope strings, since `not-orders:read` contains that substring too.

## 22. Spring Security: Endpoint Scopes Do Not Replace Object Permissions

Suppose a Spring Security Resource Server validates JWT access tokens for the Orders API. It requires **token validation**, **route scope enforcement**, and **business authorization**.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class OrdersApiSecurityConfig {

    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        JwtGrantedAuthoritiesConverter scopes =
                new JwtGrantedAuthoritiesConverter();
        scopes.setAuthoritiesClaimName("scope");
        scopes.setAuthorityPrefix("SCOPE_");

        JwtAuthenticationConverter converter =
                new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(scopes);

        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/orders", "/api/orders/*")
                .hasAuthority("SCOPE_orders:read")
                .requestMatchers(
                    HttpMethod.POST, "/api/orders/*/approve")
                .hasAuthority("SCOPE_orders:approve")
                .anyRequest().denyAll()
        );

        http.oauth2ResourceServer(oauth -> oauth.jwt(jwt ->
                jwt.jwtAuthenticationConverter(converter)));

        return http.build();
    }
}
~~~

This snippet illustrates only **route-level exact scope matching**. It does not verify whether the subject may approve a specific order, omits application CSRF/session details, and omits the JWT decoder configuration.

### `JwtDecoder` Validating Issuer and Audience

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;

@Bean
JwtDecoder ordersJwtDecoder() {
    String issuer = "https://identity.example.test";

    NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(
                "https://identity.example.test/.well-known/jwks.json")
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

    OAuth2TokenValidator<Jwt> standard =
            JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience().contains("orders-api")
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token", "Wrong audience", null));

    decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(standard, audience));

    return decoder;
}
~~~

Place this bean in a `@Configuration` class; production setups also require **token type/profile checks, revocation handling, mandatory claims, and domain authorization**. JWKS URI, algorithms, and issuer must match your real trusted provider—never read from untrusted `jku` headers in incoming tokens.

### Pitfalls to Avoid

- Applying a default `authenticated()` rule to all POST routes instead of exact scopes.
- Letting an overly broad route matcher shadow stricter rules defined afterward.
- Blindly mapping unvetted roles/permissions outside the issuer profile into powerful authorities.
- Omitting audience or token-type checks, allowing JWTs from any API sharing the same issuer.
- Letting `client_credentials` principals inherit user-level admin privileges by default.
- Treating `SCOPE_orders:approve` as proof the user may approve **every order**.

Exact Spring Security/Nimbus APIs vary across versions; compile and test against your actual stack. For opaque tokens, use introspection and contract-compliant authority mapping instead of a JWT decoder.

## 23. Resource-Level Authorization and TOCTOU

Illustrative method-level policy:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;

public final class OrderApplicationService {

    private final OrderRepository repository;
    private final OrderAuthorizationPolicy policy;

    public OrderApplicationService(
            OrderRepository repository,
            OrderAuthorizationPolicy policy) {
        this.repository = repository;
        this.policy = policy;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:approve') " +
        "and @orderPolicy.canApprove(authentication, #p0)"
    )
    public void approve(String orderId) {
        Order order = repository.findById(orderId)
                .orElseThrow(OrderNotFoundException::new);

        // In production: DB transaction, locking/version check.
        policy.assertCanApproveCurrentOrder(order);
        order.approve();
        repository.save(order);
    }
}
~~~

This is **pseudo-Java** and will not compile standalone because repositories, domain entities, and the Spring bean **`orderPolicy`** are application-defined components.

### What Must `canApprove` Evaluate?

~~~text
principal/client has authenticated context
AND access token contains exact orders:approve scope
AND principal is member of order tenant
AND business role/permission permits approval
AND principal is not self-approving if SoD forbids it
AND order current state can be approved
AND amount/approval limits are satisfied
~~~

The RS should verify current order state **inside the transaction** to prevent time-of-check/time-of-use (TOCTOU) races. Never trust tenant, owner, or role claims supplied in the caller's JSON body.

### 401 vs. 403 Responses

- **401** when credentials are missing or invalid per Bearer authentication.
- **403** when the principal is authenticated yet lacks the required scope or permission.
- Per RFC 6750, a Bearer RS may return **`insufficient_scope`** in `WWW-Authenticate` when scope is lacking, without leaking sensitive tenant or record details.

**Route scope checks block requests missing baseline capabilities; object-level policies govern operations on specific resources.**

## 24. Do JWT, Opaque Tokens, JWE, DPoP, and mTLS Solve Over-Privilege?

| Control | What It Helps With | What It Cannot Fix Alone |
| --- | --- | --- |
| **JWS / signed JWT** | Verifies issuer and claim integrity. | AS signed an over-privileged scope; RS blindly trusts it. |
| **Opaque AT + introspection** | RS queries AS for active/scope metadata per contract. | AS stores overgranted metadata or RS skips resource checks. |
| **JWE** | Protects confidentiality of token claims. | Token still holds excessive scopes and can be replayed as Bearer. |
| **Short AT lifetime** | Shrinks the window for abusing broad authority. | Blocks unauthorized calls while the token remains valid. |
| **RT rotation** | Detects reuse of a consumed refresh token. | Prevents scope inflation during refresh if issuance policy is flawed. |
| **DPoP** | Stops attackers with only a copied AT string from using it. | Stops a legitimate holder given excessive scopes, or an attacker holding the key too. |
| **mTLS-bound AT** | Binds tokens to a client certificate. | Shrinks overly broad privileges assigned to that client. |
| **Token revocation** | Cuts off over-privileged tokens/grants before `exp` when RS syncs state. | Fixes the issuance bug causing the AS to keep minting overgrants. |
| **RBAC/ABAC/ReBAC** | Enforces subject, tenant, object, and action rules at the RS. | Narrows loose client registrations at the AS. |
| **Key rotation** | Contains genuine signing-key compromises. | Narrows wrongly issued scopes without fixing policy. |

**Cryptography keeps tokens technically trustworthy; least-privilege policy governs what those tokens are permitted to do.**

### Sender-Constrained Tokens Can Still Be Over-Privileged

A DPoP-bound AT carrying `payments:refund` can only be used with the matching holder key, yet if **the legitimate client was unnecessarily granted refund authority**, or an attacker compromises both client runtime and private key, sender binding does not block unauthorized operations.

### Offline JWTs and Policy Changes

An RS verifying JWTs offline may remain unaware when a user loses a role or a grant is revoked. When high-risk permissions demand immediate cutoff, combine:

- Short AT lifetimes proportional to risk.
- Online authorization/ABAC checks against current DB state.
- Token/grant versioning, denylists, or introspection with propagation SLOs.
- Sender binding and client hardening to limit replay.
- Auditing of high-privilege operations by issuer/client/principal/resource.

### Do Not Confuse Token Format With Security Architecture

An opaque token can carry overly broad scopes via introspection. A JWE can conceal scopes without reducing privileges. A JWT can carry narrow scopes properly enforced by an RS. **Token format does not define authorization policy.**

## 25. Assessing Risk by Blast Radius

The severity of over-privileged scope depends not merely on scope count, but on **effective capability** and attacker exploitability.

### Assessment Matrix

| Factor | Lower Risk | Higher Risk |
| --- | --- | --- |
| **Action** | Read low-sensitivity data. | Refund, admin, delete, security settings. |
| **Resource** | Single specific resource/audience. | Multiple APIs or org-wide access. |
| **Tenant** | Bound to one small tenant. | Cross-tenant / global. |
| **Token lifetime** | Short AT with feasible revocation. | Long AT, offline caches hard to revoke. |
| **Credential storage** | BFF/secure store with tight access. | Browser storage, logs, or CI artifacts prone to leaks. |
| **Sender constraint** | Profile-compliant DPoP/mTLS. | Bearer token easily replayed once copied. |
| **Client identity** | Dedicated per-workload identity, few services. | Credential shared across many services. |
| **RS policy** | Scope + object-level authorization. | Signature-only or wildcard scope checks. |
| **Auditing** | Resource-level decisions and logs captured. | Unable to attribute actor/action/tenant. |
| **Revocation** | Clear SLO; RS synchronizes state. | No way to revoke before `exp`. |

These columns give **qualitative guidance**, not rigid scoring. Reading confidential data can be devastating, whereas a narrowly constrained write may pose lower risk. Evaluate **data classification, business impact, exposure, and attacker capabilities**.

### Blast Radius Comparison

~~~text
AT A:
    scope = orders:read
    aud = orders-api
    tenant = tenant-blue
    ttl = 5 minutes

AT B:
    scope = orders:read orders:approve orders:refund
    aud = orders-api + payments-api
    tenant = all
    ttl = 24 hours
~~~

If both tokens are stolen, **AT B has a vastly larger blast radius** once honored by Resource Servers. Shrinking scopes, audiences, tenant scope, and lifetimes directly curtails the authority an attacker inherits.

### Watch Out for Indirect Privileges

An innocent-looking scope might expose a bulk data export API or trigger a background workflow running under elevated credentials. Reviews must trace **call graphs and side effects**, not just scope labels.

## 26. Detecting Scope Drift and Overgrants in Operations

Systems should detect when:

- A client abruptly requests sensitive scopes it never used before.
- Client registrations are edited to add write/admin scopes.
- Token responses include scopes outside the original grant or allowlist.
- Access tokens are issued for unintended audiences/resources.
- The same `client_id` receives vastly different scopes across environments or AS instances.
- Approve/refund usage spikes unexpectedly right after deployment.
- Tokens from `client_credentials` are accepted on routes meant solely for delegated users.
- Some RS replicas accept a scope while peer replicas reject it.
- Scope wildcards, missing-claim defaults, or role-to-scope mappings get enabled after updates.
- Revoked grants still allow RTs to mint new tokens with stale privileges.
- Token exchange outputs carry permissions violating delegation contracts.

### Illustrative Event Names

~~~text
OAUTH_SCOPE_REQUESTED_OUTSIDE_CLIENT_ALLOWLIST
OAUTH_SCOPE_GRANTED_OUTSIDE_GRANT
OAUTH_SCOPE_GRANTED_OUTSIDE_RESOURCE_POLICY
OAUTH_SENSITIVE_SCOPE_GRANTED
OAUTH_SCOPE_INFLATION_BLOCKED
OAUTH_REFRESH_SCOPE_ESCALATION_DENIED
OAUTH_TOKEN_EXCHANGE_SCOPE_ESCALATION_DENIED
OAUTH_ACCESS_TOKEN_WRONG_AUDIENCE
RS_INSUFFICIENT_SCOPE
RS_RESOURCE_LEVEL_PERMISSION_DENIED
RS_CROSS_TENANT_AUTHORIZATION_DENIED
RS_SCOPE_MAPPING_POLICY_MISMATCH
CLIENT_SCOPE_REGISTRATION_CHANGED
SENSITIVE_SCOPE_APPROVAL_REQUIRED
TOKEN_OVERGRANT_INCIDENT_CONFIRMED
~~~

These are **internal telemetry names**, not standard OAuth error codes.

### Metrics and Key Questions

| Metric | Question |
| --- | --- |
| **`scope_request_reject_rate`** | Which clients repeatedly ask for out-of-allowlist scopes? |
| **`scope_grant_delta`** | Do issued scopes diverge from intended grants or resource policies? |
| **`sensitive_scope_issuance`** | How many ATs carrying approve/refund/admin are minted? |
| **`client_scope_registration_changes`** | Which clients gained permissions and who approved them? |
| **`refresh_scope_escalation_attempts`** | Are RT calls attempting to exceed original grant scopes? |
| **`token_exchange_grant_delta`** | Are delegated output tokens over-scoped? |
| **`cross_resource_denials`** | Which APIs receive ATs bearing wrong audiences? |
| **`tenant_permission_denials`** | Are callers probing records outside their tenant? |
| **`authorization_policy_version_skew`** | Are any AS/RS replicas running stale policy versions? |
| **`revocation_enforcement_lag`** | After an overgrant incident, how long do stale ATs still succeed? |

### Safe Audit Logging

An audit event might record:

~~~json
{
  "event": "OAUTH_SCOPE_GRANTED_OUTSIDE_CLIENT_ALLOWLIST",
  "request_id": "example-req-78",
  "issuer": "https://identity.example.test",
  "client_id": "orders-dashboard",
  "resource": "orders-api",
  "requested_scopes": ["orders:read", "orders:refund"],
  "granted_scopes": ["orders:read"],
  "policy_version": "orders-policy-v4",
  "decision": "NARROWED"
}
~~~

Never log raw ATs/RTs, client secrets, `Authorization` headers, unnecessary PII, or private keys. If custom scope names encode sensitive details, restrict log visibility/retention and keep uncontrolled values out of high-cardinality metric labels.

### Detecting Drift Across Replicas

If one RS replica checks only `orders:read` for approval while another requires `orders:approve`, requests produce inconsistent enforcement. Audit **configuration consistency**, route matchers, and policy versions across every replica and region, not just a single node.

## 27. Incident Response When Over-Privileged ATs Were Issued

When an AS or RS is discovered allowing overly broad scopes, treat it as an **authorization incident** involving potential data exposure or tampering—not merely a config tweak leaving existing tokens active.

### Playbook

~~~mermaid
flowchart TD
    A["Detect overgrant or RS scope bypass"] --> B["Open incident; verify issuer/client/resource/scope"]
    B --> C["Identify root cause: registration, consent, AS issuance, RS enforcement"]
    C --> D["Stop minting new high-privilege tokens"]
    D --> E["Fix RS authorization and verify routes/object policies"]
    E --> F["Revoke affected tokens/grants/RT families by scope"]
    F --> G["Confirm RS rejects legacy over-scoped tokens"]
    G --> H["Investigate activity and tenant/data impact"]
    H --> I["Restore minimal grants and normal operations"]
    I --> J["Audit, regression tests, postmortem"]
~~~

### Step 1 — Scope the Incident

- **Issuer**, `client_id`, subject/client principal, `grant_id`, and token profile.
- Misissued **sensitive scopes**, affected resources/audiences, and tenants.
- **Exposure window** start/end, key versions, and AS policy versions.
- Number of ATs minted during the window, maximum TTL, and RS caches/replicas.
- RT families, consents/grants, and token-exchange descendants able to keep minting ATs.
- Actual API calls made using the elevated permissions, affected resource IDs, and data impacted.
- Whether token theft or client credential leakage occurred alongside the issuance/RS bug.

Never paste raw bearer tokens or secrets into incident chats. Rely on audit identifiers, protected token fingerprints, and access-controlled issuance ledgers.

### Step 2 — Cut Off Further Overgrant Issuance

- Disable or roll back over-scoped client registrations.
- Fix token issuance so scopes pull strictly from **authorized grants**, never raw requested parameters.
- Stop refresh and token-exchange scope escalation.
- Patch RS route/object policies where authorization bypasses existed.
- If a client is compromised, revoke client credentials and restrict grants.
- Only execute **signing-key revocation** if the AS signer/key itself was compromised—never rotate signing keys merely to address a scope policy bug.

### Step 3 — Address Already-Issued Tokens and Grants

**Fixing the issuance bug does not expire already-issued high-privilege tokens.** Determine how to:

- Revoke affected **opaque tokens** in the AS store.
- For self-contained JWTs, enforce RS denylists, token versioning, introspection, or appropriate offline revocation mechanisms.
- Revoke or narrow **refresh-token families/grants** capable of minting additional erroneous ATs.
- Force re-authorization/re-consent or re-authentication where required.
- Consider temporary resource API blocks on high-risk actions if propagation lags.
- Verify actual enforcement across every RS, gateway, and replica.

### Step 4 — Recovery

- Clients request only necessary scopes.
- AS mints correct scopes, audiences, and TTLs following security review.
- RS passes integration tests covering scopes and object permissions.
- Reissue minimal grants/tokens once safe.
- Confirm zero over-privileged ATs continue to be minted or accepted post-change.
- Monitor affected client versions and potential false positives from narrowed policies.

### Step 5 — Postmortem

Pinpoint the root cause:

| Root Cause | Required Improvement |
| --- | --- |
| Overly broad client registration | Access reviews, registration approvals, scope inventory. |
| Consent UI requesting wrong scopes | Incremental consent, UX clarity, template reviews. |
| AS used `requestedScope` instead of `grantedScope` | Issuance invariants, policy engine unit tests. |
| Refresh / token-exchange escalation | Grant lineage verification, delegation tests. |
| RS missing route/method checks | Centralized policy, default-deny rules, API contract tests. |
| RS missing tenant/object permissions | Domain authorization service and IDOR/BOLA tests. |
| Slow token revocation propagation | Clear SLOs, revocation state propagation, and runbooks. |

**Never close an incident simply because a database row was corrected**; confirm legacy over-scoped tokens are neutralized and flawed authorization decisions have ceased.

## 28. Real-World Threat Scenarios

### Case A — Read-Only Dashboard Granted Refund

**Context:** A dashboard only lists Orders, yet copy-pasted client registration causes the AS to mint ATs carrying both `orders:read` and `payments:refund`.

**Risk:** A bearer AT leaked from browser/logs can invoke Payments refund endpoints if audience/authorization checks are loose.

**Defense:** Feature-scoped client allowlists; AS issues exact scopes/audiences; Payments verifies `aud`, refund scope, and business permissions. Revoke already-issued overgrant tokens.

### Case B — User Approver Role Automatically Becomes Every Client's Scope

**Context:** A user holds the Approver role in the web admin portal, and logs into a read-only mobile client registered solely for `orders:read`. The AS converts all user roles into scopes and adds `orders:approve` to the mobile AT.

**Flaw:** Principal permissions were **conflated** with permissions granted to the OAuth client.

**Defense:** Intersect client registration, grant/consent, subject permissions, and resource policy; the mobile app receives strictly `orders:read`.

### Case C — Consent Phishing

**Context:** A third-party app promises to display order status while requesting `orders:approve`, `orders:refund`, and `offline_access`.

**Risk:** Users approve privileges they do not understand; RTs preserve broad access indefinitely.

**Defense:** Sensitive-scope reviews, clear consent UX, incremental authorization, grant inventories, user revocation controls, and anomalous-scope monitoring.

### Case D — Client Credentials Super-Client

**Context:** Five batch jobs share one `client_id` and secret registered for `payments:approve`, `users:admin`, and `reports:read`.

**Risk:** Compromising a single reporting job yields full financial and administrative powers across all jobs.

**Defense:** Dedicated client identities per workload, narrow scope/resource allowlists, strong secret custody, short TTLs, and alerts.

### Case E — Refresh Escalation

**Context:** An RT family was originally granted `orders:read`, yet the token endpoint allows the RT to request `orders:approve`.

**Flaw:** The token endpoint read requested scopes rather than original grant scopes.

**Defense:** Enforce refresh scopes ≤ original authorization and current policy; require fresh grant updates for higher privileges.

### Case F — Token Exchange Privilege Inflation

**Context:** A read-only frontend AT is exchanged into a `payments:refund` AT without checking delegation rules.

**Defense:** Enforce actor/subject/resource/delegation policies, explicit output audiences, and RS authorization; never let clients dictate output scopes.

### Case G — Cross-API Scope-Name Collision

**Context:** Both Orders and Payments define a `write` scope. Payments accepts an Orders AT because it shares the same issuer/signature and omits audience verification.

**Defense:** Exact audience/resource checks, namespaced scopes, and local policy mappings.

### Case H — `orders:read` Matched by `not-orders:read`

**Context:** The RS runs `string.contains("orders:read")` on the raw scope claim.

**Flaw:** Substring matching breaks semantics, letting tokens carrying unrelated scopes pass read checks.

**Defense:** Strictly parse into a scope-token set, enforce exact membership, and add property-based/fuzz tests.

### Case I — Tenant Header Spoofing

**Context:** A `tenant-blue` user holding `orders:read` sends `X-Tenant-ID: tenant-red` and receives `tenant-red` data.

**Flaw:** The RS trusted caller-supplied tenant headers over authenticated principal and order ownership.

**Defense:** Derive tenant from authenticated context, check DB membership, enforce row-level isolation, and run cross-tenant negative tests.

### Case J — ID Token Confusion

**Context:** A dashboard sends an ID token containing email/roles to Orders; Orders verifies the shared issuer key and honors the role claim.

**Flaw:** Wrong token type and audience accepted; ID tokens are not Orders ATs.

**Defense:** Enforce OAuth access-token profiles/`typ`/`aud`, explicit scopes, and resource-level checks; never accept ID tokens at APIs.

### Case K — Post-Deploy Wildcard Scope Drift

**Context:** An API unreviewedly switches its matcher from exact `orders:approve` to prefix `orders:*`.

**Risk:** Existing narrow tokens suddenly gain unintended capabilities without any AS change.

**Defense:** Policy versioning, code/config reviews, negative tests, canaries, and alerts on scope-mapping drift.

### Case L — Valid Token Used for Self-Approval

**Context:** A user holding `orders:approve` approves an order they created themselves, violating separation of duties.

**Flaw:** Scope check passed, yet business policy was missing.

**Defense:** Method-level permission + current resource owner/state + distinct-approver verification inside a transaction.

### Case M — Token Leak Amplified by Broad Scope

**Context:** A bearer AT holding `reports:read` and `user:admin` is written to application logs.

**Risk:** An attacker replays the raw token directly without needing signature forgery or JWE decryption.

**Defense:** Log redaction, scope/audience minimization, short TTLs, sender-binding where appropriate, revocation, and investigation.

### Case N — Client Loses Authority While JWT Remains Unexpired

**Context:** An admin revokes `orders:approve` from a user, yet an earlier JWT still carries `approve` and the RS validates offline.

**Risk:** Approval calls keep succeeding until `exp` if the RS inspects only static signature/scope claims.

**Defense:** Resource-level live permission lookups, token/grant revocation, or online checks per SLA.

### Case O — BFF Confused Deputy

**Context:** A BFF holds an internal `payments:refund` token. A browser caller presenting only `orders:read` tricks the BFF's `/refund` endpoint into calling Payments.

**Defense:** The BFF must verify user/client authority before downstream calls, never abusing its privileged service credential for unauthorized callers.

### Case P — Admin Role Claim Applied to Wrong Tenant

**Context:** A token contains `role=Admin` for `tenant-blue`, yet the API treats it as a global Admin affecting `tenant-red`.

**Defense:** Issuer+tenant role scoping and object-level tenant policies; never elevate privileges from context-free role strings.

### Case Q — Opaque Introspection Returns Over-Scoped Metadata

**Context:** The AS store mistakenly tags an opaque AT with `orders:approve`; RS introspection sees `active=true` and allows the call.

**Conclusion:** Opaque tokens do not prevent AS overgrants. Fix AS metadata/policy, revoke the token, and verify RS permissions.

### Case R — Privileges Bypassed via Alternate Endpoint

**Context:** `POST /approve` checks `orders:approve`, yet `/bulk-update` lacks scope checks and allows setting order state to `Approved`.

**Defense:** Complete API inventories/call graphs, authorization across every write path, method/object tests, and deny-by-default.

**Core lesson:** over-privileged scopes commonly pair with **a secondary flaw** in client registration, issuance, audience, tenant isolation, or RS enforcement. Layered checks contain damage when any single layer fails.

## 29. Negative Tests for Over-Privileged Scopes

Tests should use **test clients, synthetic token claims, mock tenant data, and authorized test keys**, never production credentials. Beyond HTTP status codes, verify **zero side effects** and confirm no over-privileged tokens/grants were issued.

| Test Case | Condition | Expected Result |
| --- | --- | --- |
| **Read-only client asks for read** | Client allowed only `orders:read`, asks for `read`. | May grant `read` if grant/policy permit. |
| **Read-only client asks for approve** | Client allowed only `read`, asks for `approve`. | AS rejects or omits `approve` per contract. |
| **Read-only client asks for refund** | Client asks for unregistered `payments:refund`. | AS refuses to grant. |
| **Empty scope default** | Client omits `scope`. | Never auto-grant all/admin; apply safe default policy. |
| **Raw requested scope copied** | Input scope differs from persisted grant. | Token reflects actual granted scope, never raw input. |
| **Consent withheld** | User declines a sensitive scope. | AS omits that scope. |
| **Consent display mismatch** | UI showed `read`, token receives `write`. | Test catches issuance bug. |
| **User lacks approver role** | Client permitted to ask `approve`, subject lacks role. | AS omits `approve` or RS denies per policy. |
| **User role revoked** | Existing JWT holds `approve`, user loses role. | RS/live policy or revocation blocks within SLA. |
| **Client registration narrowed** | Allowed `approve` removed. | New issuances exclude `approve`; handle legacy grants per policy. |
| **Staging scope in prod** | Staging client/token presented in production. | Issuer/resource/client policy rejects. |
| **Wrong grant type** | Read-only mobile app tries `client_credentials` against registration. | AS rejects. |
| **User-only scope via `client_credentials`** | Service principal requests delegated user-only scope. | AS rejects unless policy allows machine access. |
| **Cross-workload machine scope** | Reports workload requests `payments:approve`. | AS rejects. |
| **Shared super-client** | Job A inherits unnecessary Job B scopes. | Security review/test catches registration overgrant. |
| **Refresh scope expansion** | Original grant `read`, RT asks `read+approve`. | AS omits `approve`. |
| **Refresh after consent revocation** | Original `approve` grant revoked. | AS refuses to mint `approve` AT per live policy. |
| **Compromised RT family** | RT reuse detected, family revoked. | Refuses any new AT, even `read`. |
| **Token exchange escalation** | Input `orders:read`, output `payments:refund` lacking delegation. | Exchange rejected. |
| **Allowed token exchange mapping** | Approved delegated workflow. | Issues strictly policy-approved output scope/audience. |
| **Confused deputy BFF** | Read-only caller asks BFF to refund via service token. | BFF denies before calling downstream. |
| **Wrong audience** | Orders AT sent to Payments. | Payments rejects despite valid signature. |
| **Unauthorized multi-audience** | AT presented to API outside `aud` set. | Reject. |
| **Wrong issuer** | Valid AT from Issuer B sent to Orders trusting Issuer A. | Reject. |
| **ID token as access token** | OIDC ID token sent to Orders. | Reject on token type/profile. |
| **Unsigned JWT** | `alg=none` sent to JWT AT endpoint. | Reject. |
| **Unknown signing key** | `kid` outside issuer trust set. | Reject; never fetch untrusted `jku`. |
| **Expired JWT** | AT past `exp`. | Reject. |
| **Future `nbf` JWT** | AT not yet valid. | Reject. |
| **Opaque AT overgrant** | Introspection returns wrong broad scope. | Test flags AS metadata / RS authorization flaw. |
| **Missing scope claim** | Scope-protected endpoint receives token lacking scope. | Reject; never default to admin. |
| **Empty scope string** | `scope=""` calls `approve`. | Reject. |
| **Read vs. approve scope** | Read-only token calls `approve`. | `403`/`insufficient_scope` per contract. |
| **Approve vs. refund scope** | Approve-only token calls `refund`. | Reject. |
| **Scope substring** | Claim `not-orders:read`, required `orders:read`. | Reject. |
| **Scope prefix** | Claim `orders:read:all`, required `orders:read`. | Reject unless policy formally defines hierarchy. |
| **Scope wildcard** | Claim `orders:*`, required `orders:refund`. | Allow only via reviewed explicit mapping; default deny. |
| **Case mismatch** | Scope casing differs from registered profile. | Exact profile match; no unsafe normalization. |
| **Duplicate scope tokens** | Claim repeats scope multiple times. | Parser handles consistently without elevating privileges. |
| **Malformed scope claim** | Wrong JSON type, illegal characters, or oversized claim. | Reject or fail closed without granting excess scopes. |
| **`scope` vs. `scp` conflict** | `scope=read`, `scp=[approve]` from unmapped provider. | Never union two sources violating policy. |
| **`roles` used as scopes** | `scope=read`, `roles=[ADMIN]`. | Never implicitly grant `approve` absent explicit policy. |
| **Missing user principal** | Machine token lacks end-user identity. | Never fail open into global admin. |
| **Wrong `client_id` claim** | Token/client mismatches grant. | Reject per token/client binding profile. |
| **Tenant header injection** | `X-Tenant-ID` claims another tenant. | Never expose that tenant's data. |
| **Tenant path substitution** | Blue user requests `tenant-red` order. | `403`/`404` per privacy contract; return zero data. |
| **Record ownership violation** | Valid `read` scope accessing another user's private record. | Reject. |
| **Self-approval** | Approver approves self-created order where SoD forbids. | Reject. |
| **Wrong order state** | Canceled order targeted by caller with `approve`. | Reject. |
| **Refund limit exceeded** | Caller holds `refund` scope above policy cap. | Reject or require secondary approval. |
| **Route missing scope check** | Alternate endpoint performs `approve`. | Test detects gap; enforce default-deny. |
| **HTTP method bypass** | `GET` route checks read, `POST` on same path only checks `authenticated()`. | Protect `POST` with exact action scope. |
| **Bulk endpoint bypass** | `/bulk-update` skips write permission check. | Reject or authorize per object/action. |
| **GraphQL resolver bypass** | Mutating resolver omits operation scope check. | Reject; enforce authorization in resolver/domain layer. |
| **Gateway header spoof** | Client sends `X-User-Role=Admin`. | Backend ignores/rejects untrusted headers. |
| **Gateway bypass** | Direct request to backend skips gateway scope checks. | Network/auth boundary rejects. |
| **RS replica policy drift** | Replica A enforces `approve`, Replica B checks only `authenticated()`. | Deployment/integration tests flag mismatch. |
| **Sensitive scope spike** | Deployment triggers unusual jump in `approve` minting. | Alert, roll back, review. |
| **Bearer token replay** | Attacker copies `read+refund` AT. | Demonstrates blast radius; enforce sender binding/revocation per threat model. |
| **DPoP AT wrong key** | Token has `refund` scope, proof key mismatches. | Reject sender binding. |
| **mTLS AT wrong cert** | Token has `approve`, peer cert mismatches. | Reject. |
| **Revoked legacy JWT** | Revoked high-privilege token still within `exp`. | RS enforcement meets SLO and refuses it. |
| **RT keeps minting post-incident** | AS fixed AT issuance, left RT grant active. | Must not mint overgrants; revoke affected grants. |
| **Untrusted `jti` denylist injection** | Attacker submits arbitrary `jti`/family IDs. | Never revoke records from unauthenticated input. |
| **Overgrant logs raw token** | Audit event records raw bearer AT/RT. | Secret scanning / redaction gate fails. |
| **Untrusted requested resource** | Client swaps target resource to sensitive API outside registration. | AS blocks resource/audience escalation. |
| **Cross-tenant admin role** | `Admin` role from tenant A used against tenant B. | Domain authorization rejects. |
| **Approval state race** | Order state mutates between policy check and DB commit. | Transactional re-check prevents invalid approval. |

### Minimum CI Test Suite

~~~text
1. Client only allowed orders:read cannot obtain orders:approve.
2. Original RT grant orders:read cannot refresh into orders:approve.
3. Client Credentials reports-only cannot obtain payments:refund.
4. Orders RS rejects Payments audience even with valid signature.
5. Orders approve route rejects read-only AT.
6. Approve-scope AT still cannot approve another tenant's order.
7. Admin role claim not scoped to Orders does not imply approve.
8. Missing/malformed scope is not treated as wildcard/admin.
9. Old overgrant token is rejected after revocation policy propagation.
10. All AS/RS replicas enforce the same policy version.
~~~

**End-to-end tests must assert AS decisions, RS decisions, and business side effects**, not merely scope parser unit tests.

## 30. Production Checklist: Mitigating Over-Privileged Scopes

1. **API inventory:** Does every API, HTTP method, GraphQL resolver, and background operation have a documented scope/authorization contract?
2. **Scope semantics:** Are scope names precisely scoped by action, resource, and target?
3. **Least privilege:** Is every client registered strictly for the scopes its real features require?
4. **Client separation:** Do distinct workloads and trust tiers avoid sharing a single super-client?
5. **Grant types:** Are clients restricted strictly to their required OAuth flows?
6. **Sensitive scope review:** Do `admin`, `approve`, `delete`, and `refund` scopes require owners and approvals?
7. **Default scope:** Do scope-less requests avoid defaulting to all registered privileges?
8. **Requested vs. granted:** Does the AS strictly separate client requests from issued decisions?
9. **Consent:** Do users see accurate permission descriptions and special handling for sensitive scopes?
10. **Consent limits:** Are users blocked from consenting to scopes beyond user/client/resource policy?
11. **Grant persistence:** Does the AS persist exact granted scopes per client/subject/resource?
12. **Token issuance:** Do token claims reflect persisted granted scopes rather than raw `requestedScope`?
13. **Granted scope response:** Can clients inspect which scopes were actually issued?
14. **Resource indicators:** Does the AS validate target resources/audiences requested by clients?
15. **Audience:** Does each RS accept only ATs explicitly targeted at it?
16. **Token type:** Are ID tokens, access tokens, and client assertions prevented from being swapped?
17. **Issuer trust:** Does the RS validate exact issuer, JWKS source, and signature algorithm allowlists?
18. **Scope parser:** Does it check exact set membership instead of accidental substrings/prefixes?
19. **Scope claim shape:** Does parsing match the issuer profile rather than unioning `scope`/`scp`/`roles`?
20. **Missing claims:** Do scope-protected routes fail closed when required scopes are absent?
21. **Role mapping:** Are roles/permissions evaluated strictly within issuer/tenant/resource context?
22. **Client Credentials:** Are service principals prevented from inheriting user admin authority?
23. **Workload registration:** Are `client_credentials` scopes and resources narrowly bounded per workload?
24. **Refresh:** Are refresh requests blocked from acquiring scopes beyond the original grant or live policy?
25. **RT grant revocation:** Does revoking consent/roles properly curb subsequent AT minting per policy?
26. **Token exchange:** Do output scopes/audiences require explicit delegation authorization?
27. **Confused deputy:** Does the BFF verify caller rights before exercising its own privileged credentials?
28. **Object-level checks:** Are scopes paired with ownership, tenant, and resource authorization?
29. **Tenant isolation:** Are client-supplied tenant hints ignored for authorization decisions?
30. **Separation of duties:** Do approve/refund operations block self-approval where required?
31. **Business state:** Does authorization verify record state, amounts, limits, and workflow rules?
32. **Concurrency:** Is authorization re-checked inside transactions where TOCTOU races pose risks?
33. **Method-level rules:** Do GET/POST/PATCH/DELETE and bulk endpoints each enforce explicit policies?
34. **GraphQL / gRPC / jobs:** Are non-REST execution paths equally authorized?
35. **Default deny:** Are unregistered endpoints and resolvers rejected by default?
36. **Gateway trust:** Are direct backend bypasses and spoofed identity headers blocked?
37. **AT TTL:** Are lifetimes on sensitive scopes appropriately short and risk-bounded?
38. **Sender constraints:** Are DPoP or mTLS enabled where replay risk requires them?
39. **Revocation:** Can erroneously issued ATs, grants, and RTs be revoked within SLO?
40. **Policy drift:** Are all AS/RS replicas running identical reviewed policy versions?
41. **Observability:** Are overgrants, rejected scope requests, and sensitive operations instrumented?
42. **Auditing:** Are issuer/client/grant/resource/action decisions logged without raw bearer tokens?
43. **Privacy:** Do token/user/tenant metadata logs enforce retention and access controls?
44. **Registration changes:** Do privilege increases require ownership, approval, and rollback plans?
45. **Security testing:** Are negative tests in place for scope inflation, cross-resource, and cross-tenant abuse?
46. **Production probing:** Are high-risk routes periodically verified with low-privilege test tokens?
47. **Incident plan:** Is a runbook ready to revoke overgrant tokens/grants and patch issuance bugs?
48. **Periodic review:** Are unused scopes pruned and sensitive scopes recertified regularly?

### Checklist When Designing a New Scope

Before adding a scope, API teams should answer:

~~~text
What action does it permit?
What resource and data category does it cover?
Does it include bulk/admin effects?
Which clients may request it?
Does delegated user authority matter?
Which audiences may receive it?
What exact object/tenant check is still required?
What token lifetime/revocation behavior is appropriate?
Who approves changes and audits usage?
How are negative tests written?
~~~

If those questions remain unanswered, **hold off on adding a privileged scope** merely because an API route wants to distinguish clients.

## 31. Applied Exercises

### Exercise 1 — Granted Scope Is Not Requested Scope

A client registered solely for `orders:read` sends `scope=orders:read orders:refund`. Because the AS copies raw requests verbatim, it succeeds and signs an AT carrying both scopes.

**Question:** What went wrong?

**Analysis:** The AS confused **requested** with **authorized granted** scopes. Decisions must derive from client registration, resource, grant/consent, and subject/workload policies—never copied raw input. A cryptographically valid signature can still certify overly broad authority.

### Exercise 2 — Approver User on a Read-Only Mobile App

A user holds the `Approver` role in the web admin portal and uses a mobile client registered solely for `orders:read`. The AS converts all user roles into scopes and gives the mobile AT `orders:approve`.

**Question:** Does the user's `Approver` role justify giving the mobile client `approve` rights?

**Analysis:** No. Client registration and consent/grant are **independent** of user entitlements. You must satisfy client permissions, current user authority, target resource, and risk/authorization policies together. The mobile app must receive only `orders:read` when that is its grant.

### Exercise 3 — Token Holds `approve` Scope for the Wrong Tenant's Order

A valid access token has `aud=orders-api`, `scope=orders:approve`, and `tenant_id=tenant-blue`. The caller tries to approve an order belonging to `tenant-red`.

**Question:** Can the call succeed since the scope matches?

**Analysis:** No. Scope is only a necessary condition. The RS must verify **`order.tenant`**, principal membership/authority, order state, and SoD. A `tenant_id` claim cannot authorize access when actual resource tenant/ownership does not match.

### Exercise 4 — Client Credentials Report Exporter

A batch client only needs to read reports for `tenant-blue`, yet its `client_id` holds `users:admin` and `payments:refund`. The team proposes mitigating this by signing JWTs with RS256 and enabling mTLS.

**Question:** Does that resolve the over-privilege?

**Analysis:** No. RS256 protects token integrity/origin; mTLS curbs replay if only the AT string leaks. Neither **reduces the overly broad privileges** granted to the client. You must narrow registration, grants, audience, tenant scope, and RS policy.

### Exercise 5 — BFF Calling Downstream Refund

A BFF holds its own service credential carrying `payments:refund`. A browser caller holding an AT with only `orders:read` invokes the BFF's `/refund` endpoint.

**Question:** Where is the confused deputy?

**Analysis:** The BFF must never exercise **its own privileged credentials** to execute operations unauthorized for the caller. It must validate caller scope/permissions, tenant, amount/approvals, and delegation rules before calling Payments, regardless of its own downstream credential's validity.

### Exercise 6 — Identical `write` String Across Two APIs

An Orders AT carries `scope=write` and `aud=orders-api`. The Payments API also requires `scope=write` and trusts the same issuer key.

**Question:** Should Payments accept this token?

**Analysis:** No, because **`aud` mismatches**. Scope-name collision never replaces issuer/audience checks. Namespaced scopes improve clarity, yet target-resource validation remains mandatory.

### Exercise 7 — Permission Revoked While JWT Remains Valid

A user loses approval rights at 10:00, while their JWT AT containing `orders:approve` expires at 10:20. The RS validates only signature, `exp`, and scope.

**Question:** What can happen?

**Analysis:** The user can continue approving orders during the remaining validity window unless the RS consults current permissions or revocation state. Whenever immediate revocation is required by the business, implement **RS state checks, denylists, introspection, or token versioning/SLOs**. Never assume AT claims update automatically.

### Exercise 8 — Substring-Based Scope Parser

A token carries `scope=not-orders:read`. RS code runs `scopes.contains("orders:read")` and returns order data.

**Question:** How should this be fixed?

**Analysis:** Parse space-delimited scopes (or the issuer's profile format) into a set of **exact scope tokens** and test exact element membership for `orders:read`. If hierarchy is needed, write an explicit policy mapping with tests—never use substring or prefix checks.

### Exercise 9 — Refresh Token Escalation

The original grant included only `orders:read`. The client sends a `refresh_token` grant with `scope=orders:read orders:approve`. Because the user currently holds the `Approver` role, the AS issues a new AT carrying `approve`.

**Question:** Is the user's current role sufficient justification to grant `approve`?

**Analysis:** No. User authority may be necessary, yet **the original RT grant did not include `approve`**. An AS must never escalate scopes during refresh; require an explicit grant update or re-authorization.

### Exercise 10 — Remediating Already-Issued Overgrants

A misconfiguration issued `payments:refund` across 500 unexpired ATs and 200 RT families. The team updates the client registration's allowed scopes only.

**Question:** Has the risk been eliminated?

**Analysis:** No. Active ATs may still be honored by RSs, and existing RT families can mint additional over-scoped ATs unless grant states are corrected. You must **scope the issuance window, revoke/narrow tokens and grants, verify RS enforcement, patch policy, and audit historical actions**.

### Decision Tree for an API Operation

~~~mermaid
flowchart TD
    A["HTTP request with token"] --> B{"Valid issuer, type, aud, and timestamps?"}
    B -->|No| D["DENY"]
    B -->|Yes| C{"Required exact scope in granted scopes?"}
    C -->|No| D
    C -->|Yes| E{"Principal/client permitted this action?"}
    E -->|No| D
    E -->|Yes| F{"Valid tenant, owner, business state, and approval?"}
    F -->|No| D
    F -->|Yes| G{"Token/grant/sender proof valid if applicable?"}
    G -->|No| D
    G -->|Yes| H["ALLOW authorized operation"]
~~~

## Conclusion

**Over-privileged scope is an authorization flaw, not a problem solvable by cryptography alone.** A validly signed JWT or an opaque token returning `active=true` can still carry permissions far beyond business need, client grant, or principal authority. Whenever an RS checks scopes without verifying **audience, tenant, ownership, business policy, and state**, attackers gain unauthorized data access or high-privilege operations.

Key principles:

- **Requested is not granted:** client requests, consent UIs, and user roles are merely inputs to the AS; the AS must intersect client registration, grant state, subject/workload entitlements, and resource policies.
- **Scopes must be bounded:** tie them to **resource/audience, token type, client identity, lifetime, and issuance context**, avoiding single org-wide admin tokens.
- **Scope is not object permission:** endpoints/actions require exact scope checks; individual records/tenants require dedicated authorization checking business state and separation of duties when needed.
- **Never escalate scopes via refresh or token exchange:** new scopes require explicit authorization and delegation rules, never raw `requestedScope` parameters.
- **Roles and OIDC claims do not substitute for OAuth scopes:** ID tokens are not API access tokens, and an Admin role in one system/tenant confers zero authority in another.
- **Eliminate ambiguous substring, prefix, and default-allow logic:** parse scopes strictly per issuer profile and match exact set membership or formally reviewed permission mappings.
- **Do not confuse sender-binding with least privilege:** DPoP, mTLS, JWS/JWE, and TLS protect tokens, holders, or transport, yet cannot shrink excessive permissions misconfigured at the AS or RS.
- **Always clean up issued overgrants:** config fixes alone do not expire active JWTs or refresh grants. Execute token/grant revocation, policy updates, propagation SLOs, and verification across all Resource Servers.
- **Security observability and negative tests must verify real enforcement:** assert denied tokens, unchanged resources, blocked cross-tenant reads, and halted over-privileged AS issuances.

Secure systems combine **least-privilege issuance at the Authorization Server**, **audience and token-profile validation**, **resource-level authorization at the Resource Server**, **sender-constraining where appropriate**, and **lifecycle monitoring/revocation**. Only when every layer aligns does scope narrowing meaningfully shrink the blast radius of token theft, replay, and privilege escalation.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): `scope` parameter, grants, clients, and token endpoints.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer tokens, `insufficient_scope`, and security considerations.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens and grants.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token active state and metadata.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange and authority in delegation flows.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding resources/audiences during authorization.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): trust, JWT profiles, and token confusion.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access-token claims, scope, and audience.
- [RFC 9396 — OAuth 2.0 Rich Authorization Requests](https://www.rfc-editor.org/rfc/rfc9396): expressing fine-grained authorization details beyond flat scopes.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constraining and proof verification.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security guidance, token theft, and authorization controls.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, scopes, and authentication flows.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): practical OAuth hardening.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, least privilege, object-level authorization.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): Broken Object Level Authorization (API1) and Broken Function Level Authorization (API5).
- [OWASP JSON Web Token Cheat Sheet for Java](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html): JWT validation, storage, and operations.
