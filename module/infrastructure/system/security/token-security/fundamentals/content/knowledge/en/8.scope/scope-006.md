# Overly Broad Scopes and the Risk of Over-Privilege

## Learning Objectives

After this lesson, you will be able to:

- Explain why **granting scopes beyond actual needs** increases potential damage when an access token or client is compromised.
- Distinguish scopes that a client **requests**, scopes that an Authorization Server **grants**, and scopes that a Resource Server **enforces**.
- Design access boundaries following the **least privilege** principle in OAuth 2.0/OIDC.
- Recognize forms of overly broad permissions: wildcards, administrative scopes, tokens shared across multiple APIs, write permissions when only read is needed, and excessively long-lived scopes.
- Combine scope checks with audience, permissions, tenant, token lifetime, and permission revocation to prevent unauthorized access.

## 1. The Problem: A Token Holds More Permissions Than Its Task Needs

A reporting application only needs to display aggregate order counts, yet is issued an access token containing these scopes:

~~~text
reports:read orders:read orders:write customers:read payments:refund admin:all
~~~

If this token is copied from logs, a browser, or a server, the holder can **attempt** to access far more endpoints than the reporting feature actually requires. Whether those actions succeed still depends on audience, permissions, and Resource Server policies, yet the number of operations that can be attempted has increased unnecessarily.

This is a form of **over-privilege**: a principal, client, or token is granted access capabilities broader than required for the task. In OAuth 2.0, broad scopes are an audit red flag because scope represents the access boundary granted to the client/token.

| Design | Granted Scope | Impact if Bearer Token Leaks |
| --- | --- | --- |
| Task-appropriate | **reports:read** | Token only opens the boundary to request reading reports; API must still verify current permissions. |
| Overly broad | **reports:read orders:write payments:refund admin:all** | If other conditions permit, a copied token can be tried against write and refund operations as well. |

The scope names above are custom illustrative examples, **not mandatory OAuth 2.0 standard values**. Actual damage depends on issuance policies and how the API enforces authorization.

> Principle: Grant only the access capabilities necessary for **the current task, target recipient, and timeframe**. A properly signed token does not mean the token should carry every possible permission.

## 2. What Is Scope and How Does It Differ from Permission and Role?

Under OAuth 2.0 (RFC 6749), scope expresses the access boundary a client requests and the Authorization Server approves. When represented in the standard scope parameter, values are space-separated strings, for example:

~~~text
scope = "orders:read orders:approve"
~~~

OAuth does not inherently define the meaning of **orders:read** or **orders:approve**; the system must publish and enforce a contract between the Authorization Server (AS) and Resource Server (RS).

Three concepts to keep separate:

- **Scope**: the OAuth access boundary granted to a client/token for an API.
- **Permission**: the business privilege for a principal to perform an action on a resource type or specific resource.
- **Role**: an organizational role, typically mapped to permissions according to RBAC policies.

For example, a manager holds permission to approve orders in tenant A. If the dashboard receives only the **orders:read** scope, it cannot use that access token to escalate to approval operations. Conversely, a token with **orders:approve** does not mean the user may approve all orders in every tenant.

**Scope is the token's constraining condition; resource-level permission lets the Resource Server make the final decision.** A secure system typically verifies both.

In OIDC, scopes such as **openid**, **profile**, and **offline_access** serve authentication semantics, claims, or offline access requests under protocol conditions. They are not implicitly permissions to manipulate business data.

## 3. Over-Privilege Appears at Three Points

An access token typically passes through three stages: **request → issuance → usage**. Mistakes can happen at any stage.

| Layer | Responsibility | Example of Over-Privilege | Mitigation |
| --- | --- | --- | --- |
| **Client** | Requests only scopes needed for the feature. | Every screen requests **admin:all** even when only viewing data. | Split scopes by task; request more only when needed. |
| **Authorization Server** | Grants boundaries matching client, delegation, and policy. | Grants all client-requested scopes without checking an allowlist. | Restrict scopes by client, grant, resource, and policy. |
| **Resource Server** | Validates access token, scope, and permissions per request. | Allows write operations just because the token has a valid signature. | Verify audience, exact scope, and resource-level permissions. |

**Requested scope is not necessarily granted scope.** A client may ask for **orders:read orders:write**, while the AS grants only **orders:read** per policy. The client must handle the actual result rather than assuming it received every permission requested.

**Granted scope also does not equal permission to act on a record.** The Resource Server must check whether the principal holds the corresponding permission for the current tenant and resource.

## 4. Measuring Breadth Across Multiple Dimensions

A token can be over-privileged along multiple dimensions, not just the count of scopes.

| Dimension | Broad Example | How to Constrain |
| --- | --- | --- |
| **Action** | **admin:all** covers read, edit, delete, approve. | Separate read, update, and approval boundaries when security value warrants it. |
| **Data type** | **data:read** opens every data type. | Grant only **reports:read** or needed resource groups. |
| **Target API** | One token accepted by multiple APIs without checking audience. | Check **audience** matching the Resource Server; issue narrow-target tokens. |
| **Tenant** | A role in tenant A is applied to tenant B. | Policy verifies the resource's actual tenant and current membership. |
| **Time** | Privileged access tokens live too long. | Limit TTL, track revocation state, re-authenticate per risk. |
| **Client** | Low-trust clients are granted admin scopes. | Separate allowlists per client, client type, and authorization flow. |
| **Renewal** | Refresh tokens preserve overly broad boundaries for a long time. | Re-check policies on refresh, apply rotation/revocation and session limits. |

Not every dimension belongs stuffed into scope names. **Audience**, **tenant**, **lifetime**, and **principal type** usually have their own claims, data, and policies. Scopes should be clear enough for the AS to issue and the RS to enforce consistently, while dynamic policies remain governed by the authorization system.

## 5. Running Example: Reporting App and Payment API

Suppose a system consists of:

- **Reports API**: exports aggregate figures.
- **Orders API**: reads and modifies orders.
- **Payments API**: creates refund requests.

The **reporting-client** application actually calls only Reports API. An uncontrolled design:

~~~text
client_id = reporting-client
aud = multiple APIs or audience not checked consistently
scope = "reports:read orders:read orders:write payments:refund admin:all"
~~~

The problems: the client carries many unnecessary permissions; if an API accepts the wrong audience or enforces insufficient policy checks, the token can be used for high-risk operations; selective monitoring and revocation also become harder.

A more constrained design:

~~~text
client_id = reporting-client
aud = reports-api
scope = "reports:read"
ttl = short lifetime determined by risk

Reports API:
    verify exact issuer and audience
    check exact reports:read scope
    check report-viewing permission in current tenant
~~~

If a new feature requires updating orders, the development team must define the corresponding scope, target API, and authorization conditions. Never pre-open order-modification rights on all tokens of the reporting feature.

~~~mermaid
flowchart TD
    A["Client requests scopes beyond task"] --> B["AS issues overly privileged token"]
    B --> C["Token is copied or client is compromised"]
    C --> D["Attempts endpoints outside original purpose"]
    D --> E{"Does RS verify aud, scope, permission, and resource?"}
    E -->|Missing checks| F["Risk of unauthorized access"]
    E -->|Complete| G["Unauthorized requests are denied"]
    B --> H["Constrain scope/audience, TTL, and revocation"]
    H --> I["Reduce abusable surface area"]
~~~

The diagram depicts **conditional risk**. Broad scopes do not guarantee an attacker bypasses every defense layer; the problem is creating unnecessary opportunity if one layer is misconfigured or compromised.

## 6. Generic Scopes, Wildcards, and Implicit Permissions

Scope names like **all**, **full_access**, **admin:all**, or **orders:\*** work only if explicitly defined by the system. OAuth 2.0 does not introduce wildcards or inheritance between scope names on its own.

Overly generic scopes cause several difficulties:

1. **Hard to review:** users, administrators, or approvers cannot clearly see which endpoints are affected.
2. **Hard to audit:** logs show a token carrying **full_access**, without describing which permissions were actually needed.
3. **Prone to implicit expansion:** a new feature can accidentally fall under an old scope.
4. **Hard to revoke selectively:** read and approval permissions are bundled together and cannot be partially narrowed via simple scope configuration.
5. **Expanded abuse surface:** multiple capabilities are exposed simultaneously when a token is copied.

Some systems have legitimate business reasons to use broad administrative scopes, such as tightly controlled internal operational tools. In those cases, clearly **define eligible principals, lifetimes, auditing, additional authentication, and approval policies**, rather than treating wildcards as defaults.

### Do Scopes Need to Be Granular Down to Individual Records?

Not necessarily. A design with hundreds of thousands of scopes corresponding to individual order IDs is hard to maintain. It is usually more sensible for scopes to express **capability groups** (read orders, update orders), while a policy engine checks the **user – tenant – order** relationship at runtime.

Scope granularity should balance **meaningful privilege restriction** with **operational maintainability**.

## 7. Do Not Infer Scope Relationships Without a Contract

These three strings do not automatically subsume one another:

~~~text
orders:read
orders:write
orders:*
~~~

The OAuth standard does not dictate that **orders:write** always includes **orders:read** or that **orders:\*** always includes everything. If an organization wants an inclusion relationship, it must define, enforce, and test it consistently at both the AS and RS.

Also avoid substring matching:

~~~text
Granted scope = "orders:readall"
Required scope = "orders:read"

Wrong:   scope_string.contains("orders:read")  => true
Right:   parse into scope set and match exact element => false
~~~

With the standard space-delimited scope representation, the parser must evaluate each element accurately. Some issuers use custom claims like **scp** or an array of scopes; use only the format specified in the contract with the issuer, never guessing by field name.

Never use scope strings from **client-declared headers/queries** to grant permissions. The RS must obtain granted scopes from a verified access token or trusted introspection response.

## 8. Audience and Scope Must Be Checked Together

**Audience** answers **which Resource Server the token was issued for**; **scope** answers **what access boundary the token was granted**.

Example JWT access token payload:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1730000000,
  "exp": 1730000900
}
~~~

This is only an illustrative payload, not a complete JWT. Payments API must reject a token with **aud=orders-api** when Payments API requires its own audience, even if the scope string sounds finance-related.

A flawed design might let microservices accept any access token from the same issuer without distinguishing audience. When one service or token is compromised, the token can be used for the wrong target (**token substitution/confused deputy**).

In systems with multiple Resource Servers, consider **Resource Indicators for OAuth 2.0 (RFC 8707)** if supported by the AS, allowing clients to indicate the target resource. Issuing narrow-audience tokens still depends on AS configuration and system policy.

## 9. Verifying Token, Scope, and Current Permissions Across Three Layers

**Layer 1 – Is this token trustworthy for this API?** The Resource Server verifies the token is the right **access token** type; issuer, audience, JWT signature/key/algorithm or opaque introspection match configuration; expiration and revocation status comply with policy. OIDC ID tokens and refresh tokens must not be used in place of access tokens.

**Layer 2 – Is the granted scope sufficient for the endpoint?** The API contract defines required scopes. The RS parses granted scopes per the issuer profile and performs exact matching without inferring wildcards or subsumed rights. When using DPoP/mTLS-bound tokens, proof or certificate must be verified per profile.

**Layer 3 – Does the principal have permission on the specific resource?** Check active account, current permissions, role within the tenant, ownership/relationship, record status, and business conditions. A valid scope only allows evaluation to proceed.

An illustrative condition:

~~~text
ALLOW if and only if:
    valid_access_token_for_orders_api
    AND token_within_accepted_lifetime
    AND exact_scope_present("orders:approve")
    AND account_active
    AND principal_has_current_permission("order:approve", order.tenant)
    AND order_eligible_for_approval
    AND separation_of_duties_satisfied
~~~

If an order creator is forbidden from self-approving, then even if the token has the approval scope and the principal holds a manager role, the policy must still deny.

### Pseudocode Example

~~~text
function approveOrder(request, orderId):
    token = extractAccessToken(request)
    context = validateTokenUsingConfiguredProfile(
        token,
        trustedIssuer = service.trustedIssuer,
        expectedAudience = "orders-api",
        expectedTokenType = "access"
    )

    if context.invalidOrExpired:
        return HTTP_401

    scopes = parseGrantedScopesAccordingToIssuerContract(context)
    if not scopes.containsExact("orders:approve"):
        return HTTP_403

    order = orderRepository.find(orderId)
    if order == null:
        return HTTP_404

    principal = principalDirectory.resolveVerifiedSubject(context)
    if principal == null or not principal.active:
        return HTTP_403

    if not policyEngine.allows(
        principal = principal,
        client = context.verifiedClientId,
        action = "order:approve",
        tenant = order.tenantId,
        resource = order
    ):
        return HTTP_403

    return orderRepository.approveIfCurrentRulesAllow(order)
~~~

This is **pseudocode**, not production JWT verification code. It separates token validation, scope checking, and business policy. The **order's tenant** should be retrieved from a server-side data source, not solely from a client-supplied path value.

Per HTTP Bearer token usage (RFC 6750), missing or invalid tokens typically yield **401 Unauthorized**; accepted tokens lacking scope typically yield **403 Forbidden**, potentially with an appropriate **insufficient_scope** error. Avoid exposing internal resource and permission details in error messages.

## 10. Choosing Scopes by Client Type and OAuth Flow

### 10.1 Interactive-User Clients

In the Authorization Code flow, an application can request scopes for the feature the user is currently using. The AS must evaluate:

- Which scopes is the client registered/permitted to request?
- Is user delegation or consent valid and sufficient?
- Does organizational policy permit granting that scope?
- What is the target API, and which data and actions need protection?
- Can additional scopes be requested **when the user uses a new feature** instead of asking for everything at login?

Requesting extra permissions at the time of use is commonly called **incremental authorization**. Details depend on AS capabilities and authorization flows; do not assume every AS supports it identically.

**Consent cannot replace permission:** a user clicking approve for a client does not mean they are authorized to grant access beyond organizational limits.

### 10.2 Client Credentials and Service-to-Service

In the **client credentials** flow, a token may represent a client/workload and does not necessarily have an end-user. Each service should be restricted by purpose:

~~~text
nightly-report-worker:
    audience = reports-api
    scope = reports:generate

payment-settlement-worker:
    audience = payments-api
    scope = payments:settle
~~~

Avoid sharing a single service account and token with **admin:all** scope across all batch jobs. If one worker is compromised, tokens constrained by audience and scope limit affected systems.

### 10.3 SPA and Mobile

Clients running on user devices face token exposure risks via XSS, logs, backups, or device compromise. Minimize scopes and TTLs, and store refresh tokens appropriately. For public clients issued refresh tokens, OAuth 2.0 Security BCP (RFC 9700) requires protections such as rotation or sender-constraining per the applied model.

## 11. Broad Scopes Combined with Stolen or Replayed Tokens

Broad scope itself is not a JWT signature flaw. It expands the **blast radius** when a token is copied or a client is compromised.

| Scenario | Risk When Scope Is Broad | Mitigation |
| --- | --- | --- |
| Access token leaks into logs, URLs, or telemetry. | Copy can be tried against many high-value endpoints. | Redact tokens in logs, use TLS, narrow TTL and scope/audience, revoke upon detection. |
| XSS on SPA. | Malicious script can read token if storage permits. | Prevent XSS/CSP; consider BFF/secure cookies, narrow scopes, and protect sessions. |
| Mobile device compromised. | Token holds many privileges and can be extracted/abused. | Secure storage, token binding where appropriate, revoke device/session. |
| Token forwarded across microservices. | Token may be used with wrong audience or privileges leak to other services. | Issue tokens with right audience; never indiscriminately forward privileged tokens. |
| Privileged refresh token stolen. | Attacker can attempt to obtain additional broad-scoped access tokens. | Protect storage, rotation/sender constraint, limit authorization. |
| Replaying business requests. | Same token can be used to submit the same operation repeatedly. | Transaction idempotency/nonce; scope checking does not replace anti-replay. |

A **bearer token** can generally be used by whoever holds a copy, provided other checks pass. With **DPoP** (RFC 9449) or **mTLS-bound tokens** (RFC 8705), the AS/RS can bind token usage to a key/certificate. These mechanisms reduce simple token-copying risks, yet do not replace narrow scopes or business permissions and do not prevent every attack on an already compromised client.

Both JWT and opaque access tokens can be issued with overly broad scopes; **token format does not automatically determine privilege level**.

## 12. Scope Across Access Token and Refresh Token Lifecycles

**Short-lived access tokens** narrow the usability window if leaked, yet offline JWTs do not automatically know when an account is locked or permissions are revoked mid-flight. If early revocation is required, there must be a revocation list, introspection, session state, or dynamic permission policy based on risk level.

**Refresh tokens** are used at the Authorization Server to obtain new access tokens while conditions remain valid. When handling a refresh, the AS must respect client bindings, session, policy, and authorized scope. The refresh grant **cannot expand scope beyond the original authorization**; the AS may issue only a narrower scope per policy.

**Revocation** (RFC 7009) allows requesting token revocation per protocol, though effectiveness across APIs depends on how they check status. For opaque tokens, caching `active` introspection results can delay revocation visibility. For offline-verified JWTs, signatures and claims can remain valid until expiration unless the RS checks additional state.

If the business requires stopping refund privileges almost immediately when an administrator removes a role, a JWT still carrying **payments:refund** in its payload must not be treated as proof that the permission still exists. Current permission checks or revocation mechanisms meeting the **maximum acceptable latency** are required.

## 13. Narrowing Scopes Already in Use

A legacy system might use the **api:all** scope for every function. Migration should proceed in stages:

1. **Inventory** clients, APIs, endpoints, actual actions, and currently requested/granted scopes.
2. **Define the new contract** by actually needed action groups: **reports:read**, **orders:read**, **orders:update**, **orders:approve**, **payments:refund**.
3. **Build a client → API → scope matrix** to know exactly which client needs which boundaries.
4. **Configure the AS** with scope allowlists per client, grant, audience, and user/organizational policy.
5. **Update the RS** to validate tokens and enforce new scopes alongside resource-level permission checks.
6. **Migrate clients** to request narrow scopes; monitor legitimate failures blocked and unauthorized attempts.
7. **Stop issuing broad scopes**; have an expiration/revocation plan for old tokens or grants per policy.
8. **Re-measure risk** via negative tests, monitoring, and permission-revocation SLAs.

Example migration matrix:

| Client | Task | Legacy Scope | Target Scope |
| --- | --- | --- | --- |
| reporting-client | View reports | api:all | reports:read |
| order-dashboard | View and update orders | api:all | orders:read orders:update |
| approval-console | Approve orders | api:all | orders:read orders:approve |
| refund-worker | Issue approved refunds | api:all | payments:refund |

During the compatibility phase, legacy broad scopes need an **end-of-life deadline, an owner, and a bounded list of permitted clients**. Never keep special privileges forever merely to avoid updating clients.

## 14. Testing Requests That Must Be Denied

Testing only successful access does not prove permission boundaries. Negative cases must be tested:

| Test | Expected Result |
| --- | --- |
| Reporting client requests **payments:refund** outside allowlist. | AS rejects or withholds that scope per contract. |
| Token with **reports:read** calls order-modification endpoint. | RS rejects due to missing scope or wrong audience. |
| Token has **orders:readall**, endpoint requires **orders:read**. | Reject unless an explicit subsumption rule exists; no substring match. |
| User has manager role, yet token only has **orders:read**. | Cannot perform write/approval operations with this token. |
| Token has **orders:write**, yet user only has read permission. | RS rejects per business policy. |
| Token has right scope yet **aud=reports-api** is sent to Orders API. | Reject due to invalid audience. |
| User has role in tenant A, accesses tenant B data. | RS rejects without explicit permission for tenant B. |
| Role is revoked while JWT has not expired. | Outcome meets designed revocation SLA; do not trust stale roles indefinitely. |
| Opaque token revoked while introspection cache has not expired. | System measures and controls time to reflect revocation. |
| Policy check API fails or times out. | Handle per fail-safe policy; never open sensitive permissions automatically. |
| Client sends OIDC ID token instead of access token. | RS rejects due to wrong purpose/token type. |
| Client loses broad scope permission while refresh token still exists. | AS applies current policy and stops issuing invalid permissions. |

For APIs with state-changing or transactional operations, also test **retry and idempotency**: after refreshing an access token, resending a request must not accidentally create duplicate transactions.

## 15. Case Exercises

A dashboard only needs to fetch aggregate figures from Reports API, yet receives an access token with:

~~~text
aud = reports-api
scope = "reports:read orders:read customers:read"
~~~

**Scenario A — Which scopes might be over-privileged?** If the dashboard truly only calls Reports API and aggregation happens in the backend, **orders:read** and **customers:read** are scopes to question. Keep only scopes actually used per Reports API's contract.

**Scenario B — With a narrow audience already set, do scopes still need to be restricted?** Yes. Audience prevents using the token at the wrong API; narrow scope further limits permissions within the target API and minimizes damage when contracts or configurations change.

**Scenario C — If an employee holds a manager role, can scope checking be skipped?** No. Roles/permissions and scopes solve two different layers; a token lacking the right scope must not pass just because the principal holds a high role.

**Scenario D — The AS revokes a leaked token; will every API reject it immediately?** Not necessarily. Offline-verified JWTs and introspection caches can delay status propagation. Specific revocation mechanisms and SLAs are needed.

**Scenario E — Should wildcards be granted to avoid requesting new scopes in the future?** Usually no. Issue based on evaluated needs; new features need an appropriate permission-request workflow and policy checks.

## 16. Least-Privilege Checklist

Before deploying, the development team should confirm:

- **Actual need:** Is the client requesting scopes just because they "might be used later"?
- **Semantics:** Does each scope have clearly defined actions/resources and a contract owner?
- **Issuance:** Does the AS restrict by client, grant, audience, delegation, and policy?
- **Audience:** Does every Resource Server reject tokens meant for other APIs?
- **Token type:** Does the API block ID tokens/refresh tokens from being used as access tokens?
- **Matching:** Are scopes parsed per schema and matched by exact value, avoiding inferred substrings/wildcards?
- **Business permissions:** Are permissions, actual tenant, and resource relationships checked after scope checks?
- **Lifecycle:** Do access tokens, refresh tokens, rotation, and revocation have risk-appropriate lifetimes/SLAs?
- **Leak prevention:** Are tokens kept out of URLs, logs, analytics, clipboards, or insecure backups?
- **Monitoring:** Are anomalous scope grants, wrong-audience token usage, `insufficient_scope` errors, and permission changes tracked?
- **Testing:** Are there negative tests for missing scopes, excess scopes, wrong audience, cross-tenant, stale roles, and revoked tokens?

## Conclusion

**Overly broad scopes expand the access a token or client can request**, especially when a token is stolen or a Resource Server enforces authorization loosely. Reducing over-privilege means **requesting little, granting accurately, verifying thoroughly, and enforcing strictly**, combined with audience, lifetime, revocation, and token protection.

Scope remains only **one OAuth boundary layer**. A valid access token with matching scopes does not automatically grant access to every resource: the Resource Server must verify permissions, tenant, relationships, and current business policies. The goal is that when a token leaks, the blast radius stays small and out-of-scope actions are always denied.

### References

- [RFC 6749 — OAuth 2.0 Authorization Framework, Section 3.3 Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
