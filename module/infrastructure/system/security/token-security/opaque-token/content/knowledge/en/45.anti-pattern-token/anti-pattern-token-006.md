# Unbounded Scopes

A dangerous OAuth 2.0 design flaw is issuing access tokens with **overly broad, un-allowlisted, or virtually unbounded scopes**. For example, every client can request `*`, `admin`, `orders.write`, `billing.refund`, and `users.read`; the Authorization Server (AS) grants all of them merely because the client asked; the Resource Server (RS) only checks that the token has `active:true` and allows all routes. When a token is leaked, replayed, or a client is compromised, an attacker can perform many actions far beyond the original need.

With opaque access tokens, the AS holds token state and the RS typically verifies via **RFC 7662 Token Introspection**. Opaque tokens let the RS ask the AS about current state and metadata, yet **do not automatically make scopes narrow**. If the AS grants broad permissions, introspection returns `active:true` with broad scopes, the cache stores that metadata, and the RS maps all scopes into authorities, the system remains overprivileged. Permissions must be designed from token issuance, bound to the right resource/audience, checked by scope at the RS, and further checked by tenant/object in the domain.

This lesson belongs to the **Token Anti-Patterns** chapter of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: understanding opaque access tokens in OAuth 2.0, distinguishing them from JWTs, how the RS verifies via introspection, and managing scope, audience, lifetime, revocation, caching, and fault tolerance. The direct topic is **"Unbounded Scopes"**. The lesson focuses on identifying and eliminating overly broad permissions in opaque tokens, from AS issuance policies to Spring Security authorization and production operations. There is no additional SPECIAL_NOTE.

> **Principle:** A token should carry only the smallest set of permissions required for a **specific client, actor, grant, resource, and operation** for the needed duration. `active:true` only confirms token status per the AS; it does not mean the token is permitted to call every endpoint.

## 1. Learning Objectives

After this lesson, learners can:

1. Identify the anti-pattern of `scope=*`, `scope=admin`, `all`, wildcards, or granting every scope to every client.
2. Explain why an opaque token can still be overprivileged even when AS introspection works properly.
3. Distinguish **scope**, **audience/resource**, **role**, **tenant**, **object ownership**, and **sender binding**.
4. Design scope allowlists per client/grant/resource/actor and least-privilege policies.
5. Understand the roles of requested scope, granted scope, and actual scope returned by the AS.
6. Map scopes into Spring Security authorities without implicitly widening permissions.
7. Combine scope authorization with method, tenant, and object-level authorization.
8. Test permission issuance, introspection, caching, revocation, token exchange, and failure handling.
9. Detect scope drift via metrics/audit logs and handle incidents when overly broad tokens have been issued.

## 2. What is the anti-pattern?

**Unbounded scopes** is a condition where one or more layers fail to restrict the set of permissions an access token can represent. It commonly appears in these forms:

- The AS accepts any scope the client requests without checking registration, grant, user consent, or resource.
- Clients are permitted to request wildcards such as `*`, `admin`, `all`, or strings meaning "every operation".
- A generic scope like `api.access` or `service.full_access` encompasses dozens of sensitive actions.
- A client needing only to read data is granted write, delete, approve, refund, and user administration.
- A token meant for one API is accepted at multiple APIs due to missing audience/resource checks.
- The RS checks `active:true` yet skips scope checks or maps every token into an administrative role.
- The RS treats the token's scope as sufficient proof to access every object in a tenant.
- Scopes are added incrementally over time with no owner, expiry, review, or revocation process.

### Dangerous example

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credential>

grant_type=client_credentials&
scope=*
```

If the AS issues a token with permission `*` without a restricting policy, a client service can receive permissions far beyond its task. The same problem occurs when the AS automatically grants `admin` or `api.full_access` to all clients.

**Note:** OAuth 2.0 does not define standard meanings for scope names like `read`, `write`, `admin`, or `*`. They are system-defined values. Therefore, a scope string containing `*` does not by itself prove wildcard semantics; the anti-pattern lies in **the actual policy allowing unbounded or blanket permissions**. Organizations should forbid wildcard/broad scope values in their registry and contracts.

## 3. Why are unbounded scopes dangerous?

### 3.1. Larger blast radius upon token exposure

A Bearer access token can be used by whoever possesses the token. If a token has `orders.read` and leaks, the damage may be limited to Orders data that the client was allowed to read. If a token has `*`, `admin`, or multi-resource permissions, an attacker can read, modify, delete, or approve many kinds of data.

### 3.2. Confused deputy between client and resource

A client may be trusted to call Orders yet not allowed to call Billing. If the AS issues overly broad tokens or the RS fails to check audience/resource, a service may inadvertently use its privileges to perform actions on another resource. This is a form of **confused deputy**: an overprivileged component is tricked into acting outside its original intent.

### 3.3. A bug in one service can spread to others

One token shared across the gateway, Orders, Billing, and Inventory blurs boundaries between resources. When one service is compromised, attackers can reuse the same credential at other APIs if those APIs accept overly broad scopes/audiences.

### 3.4. Hard to revoke and investigate

Broad scopes are often used across many flows. When permissions need narrowing, operators must identify which clients depend on that scope, which tokens were issued, which services cached introspection metadata, and which actions occurred. A small change can have widespread impact, making operations reluctant to revoke permissions.

### 3.5. Authorization becomes hard to reason about

A `SCOPE_admin` authority may be checked across many controllers/services without clarity on which endpoint truly requires which permission. Policies become hard to review, test matrices balloon, and exceptions gradually become default permissions.

## 4. How scopes work in OAuth 2.0

RFC 6749 `3.3` defines the `scope` parameter to specify the scope of the access request. Scopes are represented as one or more space-delimited values; the meaning of each value is defined by the AS and resource ecosystem. Scope values are case-sensitive.

A request may send:

```http
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders.read%20orders.write
```

The AS may grant all or a subset per policy. If the granted scope differs from the scope requested by the client, the token response must indicate the actual scope per OAuth 2.0 rules. The client must use the **granted scope**, not assume the entire requested scope was approved.

### Requested scope vs. granted scope

| Concept | Meaning | Who decides? |
| --- | --- | --- |
| Requested scope | Which permissions the client requests | Client proposes |
| Allowed scope | Which permissions the client/grant/resource is allowed to ask for | AS policy |
| Granted scope | Which permissions the AS actually grants to the token | AS decides |
| Effective permission | Permissions allowed on a request after checking scope + resource + domain policy | RS/domain |

**Never treat requested scope as granted scope.** A client sending `scope=orders.read orders.write` does not mean the AS must grant both. Similarly, the RS must never take a client-sent `scope` query parameter/header to construct authorities.

### Scopes have no default hierarchy

Do not assume `orders.write` implies `orders.read`, or `admin` implies all scopes, unless the system has explicit, reviewed rules. Scopes are permission identifier strings per contract; any hierarchy/implication must be designed, tested, and audited.

## 5. Scope differs from audience, role, and object authorization

| Concept | Question answered | Example |
| --- | --- | --- |
| **Scope** | What kinds of operations may the token perform? | `orders.read`, `orders.refund` |
| **Audience/resource** | Which API/resource was the token issued for? | `orders-api` |
| **Issuer** | Which AS issued the token? | `https://auth.example.test` |
| **Client identity** | Which application requested the token? | `orders-batch-worker` |
| **Subject/actor** | Which user/component does the token represent? | user or service principal |
| **Role** | Which business role does the subject hold? | `ORDER_MANAGER` |
| **Tenant** | Which organization is the subject operating within? | `tenant-42` |
| **Object policy** | Does the subject have rights on a specific object? | order 123 belongs to tenant 42 |
| **Sender binding** | Is the token bound to a key/certificate? | DPoP or mTLS |

A token with `orders.read` and `aud=orders-api` still does not automatically allow reading every order. The RS must still check subject/actor, tenant, owner, and object policies.

**Scope does not replace audience.** `orders.read` at Billing does not automatically become a valid permission. **Audience does not replace scope.** A token sent to the right Orders API yet missing `orders.refund` still cannot refund.

## 6. Least-privilege principle for access tokens

A token should be restricted along at least five dimensions:

1. **Client:** grant only permissions allowed by the client registration.
2. **Grant/actor:** distinguish client credentials from delegated user grants; do not elevate service permissions to user permissions automatically.
3. **Resource/audience:** target only the API(s) that need to be called.
4. **Operation/scope:** grant only the operations needed.
5. **Lifetime:** duration suited to the task and revocation SLO.

For multi-tenant systems or sensitive objects, add **tenant/object policies** at the RS. For sender-constrained tokens, add binding proofs per request.

### Reference policy formula

A useful conceptual model:

```text
granted_scopes =
    requested_scopes
    ∩ client_allowed_scopes
    ∩ grant_or_consent_scopes
    ∩ resource_allowed_scopes
    ∩ current_security_policy
```

This is a **design model**, not a mandatory RFC expression. The AS can apply extra conditions based on risk, authentication strength, tenant, device, time, transaction amount, or policy engine. If the intersection is empty, the AS denies or issues a token with no access to protected operations per contract; never add a broad default permission.

## 7. Example of a clear scope registry

A good registry describes scopes by resource, action, owner, sensitivity, and client eligibility:

| Scope | Meaning | Sensitivity | Suitable client example |
| --- | --- | --- | --- |
| `orders.read` | Read authorized orders | Medium | Order dashboard |
| `orders.create` | Create orders | Medium | Checkout service |
| `orders.update` | Edit allowed fields | Medium | Order operations |
| `orders.cancel` | Cancel orders | High | Customer support workflow |
| `orders.refund` | Create refunds | Critical | Approved refund service |
| `billing.invoice.read` | Read invoices | High | Billing portal |
| `billing.payment.capture` | Capture payments | Critical | Payment processor |
| `inventory.stock.read` | Read stock | Low/Medium | Catalog service |
| `inventory.stock.adjust` | Adjust stock | High | Warehouse system |

### Metadata needed by the registry

- Canonical, case-sensitive name.
- Specific action description and resource owner.
- Allowed client types/grants.
- Corresponding audience/resource.
- Sensitivity/risk tier.
- Whether user consent/step-up authentication is required.
- Whether transaction limits or approvals are required.
- Creation date, owner, version, deprecation date.
- Services/routes using the scope and test references.

**Never use `admin`, `all`, `full_access`, `api.access` as blanket scopes** if they open unrelated actions. If an operation is genuinely administrative, name it by resource and action, such as `orders.policy.manage`, and restrict clients/actors/approvals.

## 8. Wildcard and broad scopes

Wildcard/broad scopes are dangerous because they make the scope contract unpredictable:

| Value | Problem |
| --- | --- |
| `*` | Can represent all permissions if AS/RS define it that way |
| `orders.*` | Can include sensitive operations added in the future |
| `admin` | Ambiguous: admin of which resource, able to do what? |
| `all` | Does not define resource/action boundaries |
| `api.full_access` | Easily expands beyond initial client needs |
| `read` | Too generic if shared across multiple resources |
| `user` | Unclear whether reading profile, editing email, resetting credentials, or administering users |

**Special risk of wildcards over time:** Today `orders.*` might cover `read`/`create`/`update`; six months later the team adds `orders.refund` and the wildcard accidentally grants refund rights to every client already holding tokens. An old token or cached old metadata can end up broader than intended when policies are interpreted dynamically.

**Recommendation:** Do not grant wildcards to regular application/API access tokens. If special operational needs arise, create dedicated scopes per administrative operation, dedicated clients, dedicated audiences, approvals, audits, and short lifetimes; avoid dynamic wildcards.

## 9. Restricting scopes at the Authorization Server

**The AS is the first place that must prevent overprivilege.** An RS can reject overly broad scopes, yet if the AS mis-issues tokens to many clients, every resource server must defend against a flawed issuance policy.

The AS should determine:

1. Which grant types a registered client is allowed to use.
2. For each grant, which scopes the client may request.
3. Which scopes require user consent, administrator approval, or step-up authentication.
4. Which scopes are permitted for which resources/audiences.
5. Which scopes are forbidden for client credentials or delegated user flows.
6. Which scopes are deprecated/revoked and when issuance stops.
7. The effective permission set after applying policy, not merely what the client requested.

### Issuance rules

| Condition | AS behavior |
| --- | --- |
| Client requests allowlisted scopes with valid grant | May grant per policy |
| Client requests some disallowed scopes | Reject those scopes or entire request per contract; response must show granted scope |
| Client requests forbidden wildcard/broad scope | Reject; audit policy violation |
| Scope does not exist in registry | Reject; do not auto-create scope |
| Scope invalid for resource/audience | Reject or do not grant that permission |
| Scope requires consent not yet granted | Do not grant that scope |
| Scope requires step-up yet auth context is insufficient | Require stronger authentication or reject |
| Client credentials asks for user-only permission | Reject; do not impersonate a user |
| Scope is retired | Do not issue newly; handle old tokens per migration/revocation plan |

**Do not "fix" this by ignoring unrecognized scopes and granting the overly broad remainder.** Policy must be deterministic and have an audit trail.

## 10. Client credentials: service permissions are not default admin permissions

With `client_credentials`, the token represents a **client/service principal**. It does not represent a consenting user and should not inherit user-level rights merely because the client is a backend service.

| Client | Need | Appropriate scope |
| --- | --- | --- |
| `orders-report-worker` | Read order reports | `orders.read` or dedicated report scope |
| `orders-reconciliation` | Reconcile statuses | `orders.reconcile.read` |
| `refund-executor` | Execute approved refunds | `orders.refund.execute` workflow-scoped |
| `billing-notifier` | Read invoice status | `billing.invoice.read` |

A client should not receive `orders.*`, `billing.*`, `users.*` merely because services reside in the same backend cluster.

### Client credentials may need strong rights, yet must be bounded

A service genuinely needing `billing.payment.capture` may be granted it if:

- The client registration is dedicated to that service.
- The scope is in an allowlist approved by the Billing owner.
- The audience is the Billing/payment resource.
- Secrets/keys/certificates have rotation and access controls.
- Transaction-level limits/approvals are still enforced at Billing.
- Token lifetime is short and audits clearly record actor/client.
- Permissions are periodically reviewed with a revocation procedure.

**Do not grant `admin` merely to avoid adding one scope to the registry.** Specific permissions enable reviewing and revoking one client without disrupting all other services.

## 11. Delegated user grants: do not grant more than user rights and consent

In an authorization code flow, a client can request scopes for a user. The AS must examine:

- Is the client registered to request that scope?
- Does the user have the permission or consent for that scope?
- Does the authentication context meet sensitivity requirements?
- Does the resource/audience match the target application?
- Are there policies restricting by tenant, relationship, or transaction?

A commonly used policy model:

```text
effective_grant =
    client_registration
    ∩ user_or_admin_consent
    ∩ subject_entitlements
    ∩ resource_policy
    ∩ authentication_context
```

This describes logic, not a mandatory OAuth calculation. For sensitive actions, consent does not necessarily replace step-up or transaction approval. A user may consent to reading invoices yet have no right to change payout bank accounts.

**Do not turn scopes into "every permission the user ever had".** Clients should request only permissions needed for the current use case; the AS can grant a subset and must reflect the outcome.

## 12. Clients must not escalate privileges via request parameters

All of the following data are client-sent and **do not prove permissions**:

- `scope`
- `resource`
- `audience` if the system uses custom parameters
- `tenant_id`
- `role`
- `is_admin`
- `X-User-Id`, `X-Tenant-Id`, `X-Scopes`

The AS must verify client registration, subject, grant, tenant relationship, resource indicator, and policy before issuing a token. The RS gets its expected audience from **trusted server configuration**, not from request headers/queries.

### Request scope injection

```http
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders.read%20orders.refund%20users.admin
```

A client can send any string. The AS must decide which parts are granted. Never use code like:

```java
// ANTI-PATTERN: biến input client thành authority của token.
Set<String> granted = new HashSet<>(request.getParameterValues("scope"));
return issueToken(granted);
```

That code bypasses client allowlists, grant policies, resource bindings, and approvals.

## 13. Resource Indicators and audience binding

RFC 8707 defines Resource Indicators so clients specify the resource an access token is intended for. Resource indicators help the AS determine the **token target**, yet do not mean clients may pick arbitrary resources.

Illustrative request example:

```http
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
resource=https%3A%2F%2Fapi.example.test%2Forders&
scope=orders.read
```

The AS must verify:

- Is the client allowed to request tokens for the Orders resource?
- Is scope `orders.read` allowed on Orders?
- Does any policy forbid that client from accessing Billing/Inventory?
- Under what contract does token introspection return audience/resource metadata?
- Does the RS compare audience against its own expected resource ID?

**Do not use scope instead of audience.** `orders.read` is insufficient to prove a token is only for Orders. **Do not use audience instead of scope.** `aud=orders-api` does not automatically permit all operations inside Orders.

## 14. Token Exchange: granting downstream permissions by specific delegation

If Orders receives a token intended for Orders yet must call Billing, do not forward the wrong-audience token. Use **RFC 8693 Token Exchange** when supported by the AS and permitted by policy:

```http
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <orders-service-credential>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=T_ORDERS&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
resource=https%3A%2F%2Fapi.example.test%2Fbilling&
scope=billing.invoice.read
```

The AS must check the subject token, actor/client, exchange permission, target resource, and allowed scopes. The new token should carry only permissions needed for Billing. Billing still verifies the token and enforces domain authorization.

**Do not fall back to the original token** if exchange is denied or the AS is unavailable. Do not assume revoking the original token automatically revokes all derived tokens; lifecycles must be defined and tested by AS policy.

## 15. Scope is not transaction approval

A scope like `orders.refund` may allow a client to initiate a refund flow, yet does not necessarily allow refunding any amount, any order, at any time.

For high-risk operations, combine:

- Scope for operation kind.
- Audience for resource.
- Subject/client/actor policy.
- Object ownership/tenant.
- Transaction amount/currency/limits.
- Dual approval or workflow state.
- Step-up authentication or proof-of-possession.
- Audit events and idempotency.

**Broad scopes cannot replace business policies.** A token with `billing.payment.capture` must not be interpreted as unbounded approval for every payment.

## 16. Opaque tokens do not automatically solve overprivilege

Opaque tokens have an advantage: the RS can ask the AS about token state via introspection instead of decoding the access token locally. The AS can revoke the token, return `active:false`, and manage metadata centrally. However:

- If the AS grants `scope=*`, introspection will confirm the token active along with overly broad permissions.
- If the RS only checks `active:true`, it skips operation restrictions.
- If the RS caches principals for too long, narrowed/revoked scopes may still be used within the cache window.
- If a shared cache does not separate issuer/caller/resource, token metadata may be used by the wrong RS.
- If the AS returns different metadata per caller, cache projections must bind the proper caller context.

**Opaque is a token format/type; least privilege is an authorization issuance policy.** They are two independent concepts.

### Comparing opaque and JWT in the context of scope

| Question | Opaque access token | JWT access token |
| --- | --- | --- |
| Where is scope? | AS holds metadata; RS retrieves via introspection | Usually in signed claims |
| Who verifies? | AS introspection + RS policy | RS signature/claims validation + policy |
| Early revocation | Can check current state via AS; cache affects freshness | Usually needs denylist/version/introspection or short lifetime |
| Are overly broad scopes dangerous? | Yes | Yes |
| Does token format guarantee least privilege? | No | No |
| Must RS check audience/scope? | Yes | Yes |

## 17. Introspection: `active:true` is not access to the entire API

RFC 7662 describes introspection responses containing `active` and optional metadata such as `scope`, `client_id`, `username`, `sub`, `aud`, `iss`, `exp`, `iat`, `nbf`, `cnf` depending on AS/profile. Actual responses depend on the AS contract and caller authorization.

Illustrative response example:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "orders-report-worker",
  "sub": "service:orders-report-worker",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1790000000
}
```

The RS must check:

1. AS endpoint and issuer are trusted.
2. `active` is strictly Boolean and equals `true`.
3. Audience/resource includes the right RS per contract.
4. Expiration/validity window is still valid.
5. Scope contains the exact authority for the current operation.
6. Client/subject/actor/tenant policy matches.
7. Sender binding/proof if the token is constrained.
8. Object-level authorization in the domain.

**Never write logic like `if (active) permitAll()`**. Introspection is the token authentication step, not a replacement for authorization.

## 18. Do not grant unknown scopes or auto-generate authorities

A registry should have a canonical scope list. If the AS returns an unrecognized scope:

- Do not automatically turn unknown strings into roles/authorities.
- Do not use an `admin` prefix or wildcard mapping to open permissions.
- Record a metric/audit reason enum such as `unknown_scope`.
- Reject the token or ignore the unknown permission per the defined contract; never let unknown permissions be exercised.
- Investigate drift between the AS registry and RS deployment.

**Policies should fail closed on unrecognized permissions.** If an RS receives a new scope before being updated, the new scope must not automatically grant access merely because it appeared in the introspection response.

## 19. Scope design: small, specific, stable, and owned

A good scope describes **a group of operations sharing the same security boundary**. Avoid creating a scope for every tiny field to an unmanageable degree, yet avoid lumping operations with vastly different risk levels into one blanket permission.

### Naming

Reference pattern:

```text
<resource>.<domain-or-object>.<action>

orders.read
orders.create
orders.cancel
orders.refund.request
orders.refund.approve
billing.invoice.read
billing.payment.capture
inventory.stock.adjust
users.profile.read
users.credential.reset
```

This is an internal convention, not a mandatory OAuth grammar. Choose a consistent, case-sensitive naming scheme; never let two resources interpret the same scope name with two different meanings.

### Dividing scopes by risk

| Risk tier | Characteristics | Suggested controls |
| --- | --- | --- |
| Low | Reading low-sensitivity data | Narrow read scope, proper audience |
| Medium | Standard data creation/modification | Dedicated scope, tenant/object checks |
| High | Cancellation, permission changes, sensitive data | Dedicated scope, audit, consent/step-up per flow |
| Critical | Refunds, payment capture, credential resets, policy administration | Strict client allowlist, dedicated audience, approvals, transaction limits, audit, and short lifetime |

**Never let lower-tier scopes implicitly include higher tiers.** `orders.read` does not imply `orders.refund`; `users.profile.read` does not imply `users.credential.reset`.

## 20. Scope versioning and deprecation

Scope is a contract between AS, client, and RS. When semantics change:

1. Create a new scope instead of silently changing the meaning of an old scope.
2. Document owner, purpose, resource, and client allowlist.
3. Deploy RS recognizing the new scope with no clients granted it yet by default.
4. Update AS policy/registration so only approved clients request the new scope.
5. Run positive/negative tests.
6. Migrate clients on schedule; track usage via bounded metrics.
7. Stop issuing the old scope; handle old tokens per expiry/revocation plan.
8. Remove old mappings once no valid tokens or consumers remain.

**Never reuse a retired scope name for a new permission.** An old token or cached authority could be misinterpreted if the same string changes meaning.

## 21. Spring Security: mapping scopes to authorities explicitly

With Spring Security Resource Server opaque tokens, the default introspector can map scopes in metadata to authorities prefixed with `SCOPE_`. Thus, endpoints can require specific authorities:

```java
@Bean
SecurityFilterChain api(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/refund")
                .hasAuthority("SCOPE_orders.refund.request")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.create")
            .requestMatchers("/internal/policy/**")
                .hasAuthority("SCOPE_orders.policy.manage")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()))
        .build();
}
```

**Key points:**

- `authenticated()` only requires an `Authentication`; it does not automatically require a specific scope.
- `hasRole("ADMIN")` checks authorities with prefix `ROLE_`; it is not equivalent to `SCOPE_admin`.
- `hasAuthority("SCOPE_orders.refund.request")` is an exact authority check.
- `anyRequest().denyAll()` prevents new routes from accidentally being opened merely by being authenticated.
- Verify that custom introspectors/audience guards are actually wired into this chain.

If the system uses a custom authority converter, verify it does not create broad roles from `client_id`, `sub`, `username`, headers, or unapproved scope prefixes.

## 22. Method security and domain authorization

Request matchers protect HTTP routes, yet business services can be invoked from schedulers, message listeners, or other services. Method security adds another protective layer:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}

@Service
class OrderRefundService {
    @PreAuthorize("hasAuthority('SCOPE_orders.refund.request')")
    public Refund requestRefund(long orderId, Money amount) {
        // Domain checks vẫn phải được thực hiện bên dưới.
        return refundWorkflow.request(orderId, amount);
    }
}
```

Scope gates do not replace domain checks:

```java
public Refund requestRefund(
        Actor actor, long orderId, Money amount) {
    Order order = orderRepository.requireById(orderId);

    authorization.requireCanAccessOrder(actor, order);
    authorization.requireCanRequestRefund(actor, order);
    refundPolicy.requireWithinLimit(actor, order, amount);
    workflow.requireRefundable(order);

    return refundRepository.createPending(order, actor, amount);
}
```

In this example, `Actor` must be built from the trusted authenticated principal/authorization context. Never take arbitrary actors or tenants from the request body and trust them.

**Scope permits starting a category of operation; domain policy decides whether that operation is valid for a specific object/transaction.**

## 23. Anti-pattern in Spring: checking only `authenticated()`

Overly broad configuration example:

```java
// ANTI-PATTERN: token có bất kỳ scope nào cũng vào mọi route.
http.authorizeHttpRequests(auth -> auth
    .anyRequest().authenticated());
```

If an API only requires authentication for certain routes, that configuration may be valid per a specific contract. Yet for APIs requiring specific permissions, it fails to restrict scopes and easily leaves new routes open automatically.

A clearer pattern:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/orders/**")
        .hasAuthority("SCOPE_orders.read")
    .requestMatchers("/api/refunds/**")
        .hasAuthority("SCOPE_orders.refund.request")
    .anyRequest().denyAll());
```

In practice, distinguish HTTP methods and operation scopes; do not grant read-only permission across `/api/orders/**` if that path also exposes update/delete.

## 24. Anti-pattern in code: wildcard scope turned into admin privileges

Never write logic like:

```java
// ANTI-PATTERN: wildcard được nâng thành mọi authority.
if (scopes.contains("*") || scopes.contains("admin")) {
    authorities.addAll(ALL_APPLICATION_AUTHORITIES);
}
```

Because:

- AS-issued scope strings may be overly broadly configured.
- `ALL_APPLICATION_AUTHORITIES` changes whenever endpoints are added to the app.
- Old tokens can automatically gain new permissions without re-issuance or new consent.
- Caches holding old principals can prolong the impact.
- You cannot review which client truly needs which specific permission.

**If an administrative permission is needed, define a dedicated authority and bound it explicitly.** Never create a `* -> all roles` shortcut.

## 25. Java example: scope issuance policy via allowlist and intersection

The following code **illustrates logic on the AS/policy service side**, not a complete OAuth server implementation:

```java
import java.util.HashSet;
import java.util.Set;

public final class ScopeGrantPolicy {
    private static final Set<String> KNOWN = Set.of(
        "orders.read",
        "orders.create",
        "orders.cancel",
        "orders.refund.request",
        "billing.invoice.read"
    );

    private static final Set<String> FORBIDDEN_BROAD = Set.of(
        "*", "all", "admin", "api.full_access"
    );

    public Set<String> grant(
            Set<String> requested,
            Set<String> clientAllowed,
            Set<String> subjectOrConsentAllowed,
            Set<String> resourceAllowed) {

        if (requested == null || requested.isEmpty()) {
            throw new IllegalArgumentException("Explicit scope required");
        }
        if (requested.stream().anyMatch(FORBIDDEN_BROAD::contains)) {
            throw new IllegalArgumentException("Broad scope is forbidden");
        }
        if (!KNOWN.containsAll(requested)) {
            throw new IllegalArgumentException("Unknown scope requested");
        }

        Set<String> granted = new HashSet<>(requested);
        granted.retainAll(clientAllowed);
        granted.retainAll(subjectOrConsentAllowed);
        granted.retainAll(resourceAllowed);

        if (granted.isEmpty()) {
            throw new IllegalArgumentException("No permitted scope");
        }
        return Set.copyOf(granted);
    }
}
```

### Unit tests for issuance policy

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ScopeGrantPolicyTest {
    private final ScopeGrantPolicy policy = new ScopeGrantPolicy();

    @Test
    void grantsOnlyIntersectionOfAllPolicySets() {
        Set<String> granted = policy.grant(
            Set.of("orders.read", "orders.create"),
            Set.of("orders.read", "orders.create"),
            Set.of("orders.read"),
            Set.of("orders.read", "orders.create"));

        assertEquals(Set.of("orders.read"), granted);
    }

    @Test
    void rejectsWildcardEvenWhenClientRequestsIt() {
        assertThrows(IllegalArgumentException.class, () ->
            policy.grant(
                Set.of("*"),
                Set.of("*"),
                Set.of("*"),
                Set.of("*")));
    }

    @Test
    void rejectsUnknownScopeInsteadOfCreatingAuthority() {
        assertThrows(IllegalArgumentException.class, () ->
            policy.grant(
                Set.of("orders.superuser"),
                Set.of("orders.superuser"),
                Set.of("orders.superuser"),
                Set.of("orders.superuser")));
    }
}
```

### Limitations of the example

- `KNOWN` and allowlists must come from managed configuration/registries; do not hardcode production lists in a class and forget to review them.
- Policies must identify grant type, client, subject/actor, target resource, tenant, and risk context.
- For `client_credentials`, `subjectOrConsentAllowed` should be service entitlements/client policy, not fake user permissions.
- If the contract permits the AS to grant a subset, the token response must reflect the actual **granted scope**.
- Never issue tokens if policy evaluation fails or the registry is unavailable; never fall back to all scopes.
- The code does not cover consent UI, step-up, transaction approvals, persistence, auditing, token signing/opaque handle creation, or concurrency.

## 26. Spring Security: testing exact authorities

A simple authorization test can check scope authorities:

```java
@Test
void ordersReadAuthorityCanReadOrders() throws Exception {
    mvc.perform(get("/api/orders")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isOk());
}

@Test
void ordersReadAuthorityCannotRequestRefund() throws Exception {
    mvc.perform(post("/api/orders/42/refund")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isForbidden());
}
```

**This is an authorization test using a mock `Authentication`.** It does not prove the AS grants the right scopes, that opaque introspection works, that audience is checked, or that caching/revocation are accurate. Those parts require testing raw Bearers through the real filter chain and an AS stub.

## 27. Scopes in opaque introspection caches

If the RS caches introspection results, the cache may retain **scopes/authorities**. Overly broad scopes granted by the AS can be reused across many requests within the TTL.

Cache controls:

- Cache keys include the token's HMAC fingerprint and trusted context such as issuer, RS introspection caller, expected resource, and policy/authority mapping version.
- Never use `sub` or `client_id` as the sole key.
- Positive entries have an absolute deadline, never exceeding `exp`, maximum TTL, and revocation freshness budget.
- Hits do not reset TTL; never use stale positives indefinitely when the AS is unavailable.
- Scope/authority projections are immutable, schema-versioned, and validated on read.
- When narrowing scopes or changing policies, have invalidation/namespace migration and regression tests.
- Never cache AS timeouts, HTTP 401 caller-auth errors, or malformed responses as `active:false`.

**Caching must never widen permissions beyond the AS verdict.** If cached metadata contains scope `*` or unrecognized scopes, the RS must reject per policy; never skip scope validation due to a cache hit.

## 28. Scope changes and revocation

If a client was already granted overly broad scopes, fixing the allowlist **only prevents future token issuances**. Existing tokens may remain valid until expiry or revocation. Assess:

1. Which tokens were issued with broad scopes?
2. Can the AS revoke by token/client/grant/session?
3. How long does the RS cache hold positive metadata?
4. Does cache invalidation reach all pods/regions?
5. Did token exchange create derived tokens needing separate revocation?
6. Are there in-flight requests executing mutations?
7. Is there an audit trail to determine which resources were accessed?

**Narrowing scopes does not automatically shrink already-issued tokens.** With opaque tokens, the AS may update state/metadata if the implementation supports it, yet RS caches still affect when changes take effect. Designs must rely on contracts and measure actual revocation/permission-change freshness.

### Permission-change freshness

Separate two durations:

- **Revocation freshness:** from when a token is revoked until the last RS denies the token.
- **Scope-change freshness:** from when an AS policy/grant is narrowed until RSs stop using the old scope.

These two milestones can differ. If the AS applies policies only at issuance, old tokens must be revoked or left to expire. If the AS returns dynamic metadata via introspection, cache TTL/invalidation still governs convergence time.

## 29. Testing the AS: broad requests must not become broad granted scopes

Issuance tests must verify **both the token response and AS state**. A test checking only HTTP 200 can miss the AS granting too many permissions.

| Request | Client policy | Expected outcome |
| --- | --- | --- |
| `orders.read` | Only allowed to read Orders | Grant `orders.read` |
| `orders.read orders.refund.request` | Only allowed to read Orders | Grant subset only if AS contract permits; response states granted scope |
| `*` | Wildcard forbidden | Reject |
| `orders.superuser` | Nonexistent scope | Reject |
| `billing.payment.capture` | Client lacks Billing entitlement | Do not grant |
| `orders.refund.request` | Consent/approval missing | Do not grant |
| `orders.read` with Billing resource | Scope/resource mismatch | Reject or do not grant permission |
| Retired scope | Old client still requests it | Do not issue newly; audit migration |

**Do not inspect only scopes in the request.** Read the response, then introspect the newly issued token with a suitable test client and verify the `scope` metadata matches the approved set. When the AS stores token state, inspect record state with appropriate test APIs/fixtures; do not dump token handles or secrets.

## 30. MockMvc: testing routes requiring minimal authority

Authorization test example:

```java
@Test
void readScopeDoesNotAuthorizeRefund() throws Exception {
    mvc.perform(post("/api/orders/42/refund")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isForbidden());
}

@Test
void refundScopeCanReachRefundPolicy() throws Exception {
    mvc.perform(post("/api/orders/42/refund")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.refund.request"))))
        .andExpect(status().isOk());
}
```

The second test can only return 200 when **domain conditions** in the fixture are valid. If the object does not belong to the tenant or workflow does not permit refunds yet, the request must still be denied despite the right authority.

**Limitation:** `opaqueToken()` creates a fake `Authentication`. It is useful for testing method/route authorization, yet does not prove AS issuance policy, raw token introspection, audience guards, caching, revocation, or the actual bearer filter chain. Separate integration tests with synthetic tokens and an AS stub are needed.

## 31. Integration test: raw Bearer tokens with broad scopes are rejected

Default Spring Security does not know what an organization's custom wildcard scopes mean. If the system defines wildcard/broad scopes as forbidden, a policy guard is needed after AS introspection and before the principal is used to authorize requests.

Wrapper example for **Orders RS**:

```java
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.core.OAuth2AuthenticatedPrincipal;

public final class OrdersScopeGuard implements OpaqueTokenIntrospector {
    private static final Set<String> ALLOWED = Set.of(
        "orders.read",
        "orders.create",
        "orders.refund.request"
    );
    private static final Set<String> BROAD = Set.of(
        "*", "all", "admin", "api.full_access"
    );

    private final OpaqueTokenIntrospector delegate;

    public OrdersScopeGuard(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token);
        String rawScope = principal.getAttribute("scope");

        if (rawScope == null) {
            // No authority is granted here; protected routes still require scope.
            return principal;
        }
        if (rawScope.isBlank()) {
            return principal;
        }

        Set<String> scopes = Arrays.stream(rawScope.trim().split("\\s+"))
            .collect(Collectors.toUnmodifiableSet());

        if (scopes.stream().anyMatch(BROAD::contains)
                || !ALLOWED.containsAll(scopes)) {
            throw new BadOpaqueTokenException(
                "Token contains unsupported Orders scope");
        }
        return principal;
    }
}
```

**Note:** this wrapper only illustrates Orders' scope registry. Wire it into the chain via explicit introspector configuration, such as `oauth2.opaqueToken(opaque -> opaque.introspector(ordersScopeGuard))`, or verified equivalent bean wiring. Audience guards must use trusted expected resource config; the AS delegate must verify active state. If the AS returns scopes in a different data type per contract, the parser must handle that schema explicitly. Never pull allowlists from the request.

A test needs to send a raw Bearer token through the real filter chain and have the AS stub return broad scope metadata. The goal is verifying the RS guard rejects the token before authorities are used:

```java
@SpringBootTest
@AutoConfigureMockMvc
class BroadScopeOpaqueTokenIntegrationTest {
    @Autowired MockMvc mvc;
    @Autowired WireMockServer authorizationServer;

    @Test
    void wildcardScopeIsRejectedByResourceServerPolicy() throws Exception {
        authorizationServer.stubFor(post(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_SYNTHETIC_BROAD"))
            .willReturn(okJson(
                "{\"active\":true,\"aud\":\"orders-api\","
              + "\"scope\":\"* orders.read orders.refund.request\","
              + "\"client_id\":\"unapproved-client\"}")));

        mvc.perform(post("/api/orders/42/refund")
                .header("Authorization", "Bearer T_SYNTHETIC_BROAD"))
            .andExpect(status().isUnauthorized());
    }
}
```

**This is an integration-test fragment**, requiring WireMock setup, the right custom introspector, expected audience config, and endpoint fixtures. Policy may reject the entire token upon encountering broad/unknown scopes; if the contract chooses to ignore unknown scopes, ensure wildcard permissions do not generate authorities and the refund route still returns 403. Never use production tokens/secrets.

### RS test matrix

- Token `active:true`, right audience, only `orders.read`: GET succeeds; POST refund returns 403.
- Token `active:true`, right audience, `orders.refund.request`: passes refund gate only; domain policy still checks object/approval.
- Token contains `*` or `admin`: rejected per strict token policy or generates no broad authority; must not grant all roles.
- Token has unknown scope: generates no authority.
- Token `active:false`: 401.
- Token audience Billing: Orders rejects.
- AS caller HTTP 401: dependency/credential error; do not turn into `active:false`.
- AS timeout: fail closed; do not grant default authority.

## 32. Property and regression testing for scopes

Several invariants should be checked with property-based tests or automatically generated test data:

1. Granted scope is always a subset of requested scope.
2. Granted scope is always a subset of client allowlist.
3. Granted scope is always a subset of subject/consent entitlements.
4. Granted scope is always a subset of resource allowlist.
5. Forbidden wildcard/broad scopes never produce authorities.
6. Unknown scopes never produce roles.
7. Adding a scope to the registry never opens permissions for unapproved clients.
8. Changing scope mapping versions invalidates reuse of old cache projections.
9. One scope never implies another without an explicit implication rule.
10. Valid scope never bypasses audience, tenant, object, and sender-binding checks.

**Key regression test:** when the team adds `orders.refund.approve`, a client holding only `orders.*` (if a legacy wildcard exists) must not automatically gain the new permission after deployment without explicit policy/approval. This catches wildcard expansion over time.

## 33. Default scopes and tokens without scopes

A client omitting the scope parameter does not mean the AS should grant all permissions. RFC 6749 allows the AS to apply a default scope per policy when the client omits scope; therefore **default scopes must also be narrow and intentional**.

### Default anti-patterns

- Omitting scope causes the AS to grant `api.full_access`.
- Every new client automatically receives `admin`.
- RS sees no `scope` in introspection and allows all endpoints.
- Scope parsing fails and falls back to `SCOPE_admin`.
- Clients unsure which scope they need request the broadest scope.

### Correct policy

| Situation | Expected behavior |
| --- | --- |
| Client omits scope | AS applies an approved narrow default scope or requires explicit scope |
| Default scope invalid for resource | Do not grant protected operation permissions |
| Introspection response has no scope | RS handles per AS contract; never infer all permissions |
| Scope metadata has wrong type/parse error | Reject per strict contract |
| API endpoint requires scope yet token lacks authority | 403 |
| Public endpoint needs no token | Configure separate permit rule; do not use a broad default scope |

**Tokens without scopes can be valid in a system using another authorization model**, yet the RS must have an explicit policy. Never infer "no scope seen" means "all scopes".

## 34. Scopes in multi-tenant systems

A scope like `orders.read` only describes the operation type. It does not identify **which tenant** or **which order** may be accessed.

Example:

- Token has `orders.read`, `aud=orders-api`, subject is a customer support service.
- Request passes `tenant_id=tenant-99`.
- Subject is only permitted to support `tenant-42`.

The RS must not trust client-sent `tenant_id` merely because the scope matches. Tenant must come from authenticated context and verified relationships/entitlements, then be applied to data queries.

```java
public Order readOrder(AuthenticatedActor actor, long orderId) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow(NotFoundException::new);

    if (!tenantAccess.canAccess(actor, order.tenantId())) {
        throw new AccessDeniedException("Tenant access denied");
    }
    if (!orderPolicy.canRead(actor, order)) {
        throw new AccessDeniedException("Order access denied");
    }
    return order;
}
```

This is an illustrative fragment; `AuthenticatedActor` must derive from trusted security context. When querying sensitive data, tenant constraints can be placed directly into database queries to reduce retrieving wrong records before checking.

## 35. Observability: detecting scope drift and abnormal permissions

Do not write raw tokens or full scopes/principals into logs. Use metrics with bounded labels and controlled audit events.

### Suggested metrics

| Metric | Meaning | Safe labels |
| --- | --- | --- |
| `oauth_scope_issuance_total` | Token issuance count by scope class | client class, resource, registered scope ID |
| `oauth_scope_issuance_denied_total` | Denied scope requests | reason enum, client class |
| `oauth_scope_unknown_total` | Scopes absent from registry | resource, issuer ID |
| `oauth_scope_broad_request_total` | Requests containing wildcard/broad scopes | client class, grant type |
| `oauth_scope_authorization_denied_total` | RS denials due to missing scope | resource, route template, required scope ID |
| `oauth_audience_denied_total` | Tokens failing audience | resource, reason enum |
| `oauth_introspection_dependency_errors_total` | AS call errors | AS cluster, error class |
| `oauth_scope_cache_stale_total` | Cache projections expired/wrong policy version | resource, cache tier |

**Never use raw tokens, token fingerprints, `sub`, email, tenant IDs, or arbitrary scope strings as metric labels.** For the scope registry, use a bounded ID/enum; unregistered new scopes record only `unknown`.

### PromQL examples

```promql
sum by (resource, scope_id) (
  rate(oauth_scope_issuance_total[5m])
)
```

```promql
sum by (resource, reason) (
  rate(oauth_scope_issuance_denied_total[5m])
)
```

```promql
sum by (resource) (
  rate(oauth_scope_broad_request_total[5m])
)
```

```promql
sum by (resource, route) (
  rate(oauth_scope_authorization_denied_total[5m])
)
```

The metric names above are **illustrative contracts**; map them to actual Micrometer/Prometheus names. Never draw conclusions from rates when traffic is too low; dashboards must display sample counts/no-data.

### Audit events

An issuance audit event can record:

- Event type: `access_token_issued` or `scope_request_denied`.
- Client registration ID (trusted, bounded) and grant type.
- Resource/audience ID.
- Scope registry IDs requested/granted/denied.
- Policy version and reason enum.
- Subject reference pseudonymized per audit policy.
- Timestamp/correlation ID.

Do not record access tokens, opaque handles, `Authorization` headers, client secrets, private keys, or introspection form bodies.

## 36. Incident response: overly broad scopes detected on issued tokens

When confirming the AS issued tokens with scopes exceeding policy:

### Step 1 — Contain issuance

- Pause granting broad scopes for affected clients/grants.
- Disable wildcard/default broad mappings in AS policy.
- Do not widen allowlists merely to keep requests running.
- Record policy version, client class, and affected timeframe.

### Step 2 — Identify issued tokens

- Query the AS token store/audit by client, grant, resource, and time.
- Identify actual scopes, expiries, statuses, and derived tokens if any.
- Do not export raw opaque handles into shared files or tickets.
- Identify RS/cache regions that may hold old metadata.

### Step 3 — Revoke or narrow

- Revoke tokens/grants/sessions per AS capabilities and incident policy.
- If the AS supports updating token metadata, verify contract and cache behavior before relying on it.
- Invalidate cached positive projections by issuer/caller/resource/policy namespace.
- Handle derived/exchanged tokens per their own lifecycle.
- Do not treat changing the allowlist as having revoked old tokens.

### Step 4 — Protect RSs

- Deploy exact scope allowlists/deny broad scopes.
- Check audience, issuer, expiry, and client/actor policies.
- Verify unknown/broad scopes do not create authorities.
- Ensure route/method/object checks remain active.
- If policy or cache integrity is untrusted, fail closed per plan.

### Step 5 — Assess impact

- Audit sensitive operations during the mis-issuance window.
- Identify data/resources accessed or modified via permitted logs.
- Check DB/outbox/payment/audit trails and service-to-service calls.
- Classify the incident per security incident process.

### Step 6 — Recover and prevent recurrence

- Run issuance tests and raw Bearer RS probes.
- Measure scope-change/revocation freshness across all regions.
- Add regression tests for affected clients/grants/resources.
- Review scope registry, client registrations, default scopes, and wildcard policies.
- Assign owners and review dates to all sensitive scopes.

**If you do not know which tokens received broad permissions, assume impact may extend beyond a single client until audits prove otherwise.**

## 37. Catalog of common scope anti-patterns

| Anti-pattern | Why it appears | Risk | Remediation |
| --- | --- | --- | --- |
| Granting `*` to all clients | Easy integration | All clients can gain future permissions | Exact allowlist per client/resource |
| Shared `admin` | Fewer scopes to manage | Ambiguity and overly broad admin rights | Scopes by operation, owner, and approval |
| Default scope `full_access` | Client unsure of scopes | New tokens get big rights automatically | Minimal default or require explicit scope |
| Requested = granted | Simple AS code | Client proposes its own permissions | Policy intersection at the AS |
| Unregistered scopes | Teams add strings ad-hoc | Drift, typos, unclear authorities | Registry, owner, review |
| Scope prefix becomes role | Convenient mapping | Unknown scopes can turn into rights | Exact mapping, unknown fail closed |
| Checking only `authenticated()` | Easy route config | Fails to check specific permissions | Authority per operation |
| Scope replaces audience | Fewer claims to check | Token used at wrong API | Dedicated audience/resource guard |
| Scope replaces tenant | Less domain code | Cross-tenant data access | Trusted tenant/object checks |
| One token shared across APIs | Fewer token acquisitions | Blast radius and confused deputy | Resource-specific tokens/exchange |
| No scope reviews | Features grow over time | Old permissions never removed | Owner, expiry, access reviews |
| Editing allowlist without revoking old tokens | Thinking policy updates immediately | Existing tokens stay broad | Revoke/expire/cache invalidation |
| Unversioned scope cache | Easy reuse | Old policies outlive deployments | Policy version + absolute TTL |
| AS outage treated as `active:false` | Simplifies error handling | Token state misinterpreted | Separate invalid and unavailable |
| Broad scopes for service accounts | Backend trusted by default | Compromising one service hits many resources | Per-service client, least privilege |
| Read scope implies write | Ad-hoc hierarchy | Implicit privilege escalation | Exact semantics, explicit implications |

**Review warning signs:** wildcards, `permitAll`, `authenticated()` on every route, `ALL_AUTHORITIES`, role mapping from requests/headers, default `full_access`, missing expected audience, or tests covering only positive cases.

## 38. Roadmap for migrating from broad scopes to least privilege

Do not delete a blanket scope immediately if many clients depend on it. Migrate in measurable steps:

### Phase A — Discover

- List client registrations, grant types, requested/granted scopes, and resource targets.
- Measure scope usage by client class/resource/route with bounded labels.
- Identify which scopes are actually used vs. granted but unused.
- Find `*`, `admin`, `all`, `full_access`, broad default scopes, and custom wildcard mappings.
- Identify token lifetimes, refresh behaviors, cache TTLs, and revocation capabilities.

### Phase B — Define

- Build a scope registry with owner, description, resource, action, risk, and client eligibility.
- Define mappings from old broad scopes to the new scope set.
- Separate read/write/approve/refund/admin permissions.
- Define audience/resource for each token.
- Define policies for client credentials and delegated user grants.
- Choose deprecation deadlines and handling for old tokens.

### Phase C — Observe-only

- Deploy RS recognizing new scopes without automatically granting authorities for unregistered scopes.
- Run shadow evaluation logging which requests would be denied if broad scopes were removed.
- Do not record raw tokens/PII; use client/resource/route/reason IDs.
- Compare shadow decisions with current business authorization.

### Phase D — Migrate clients

- Update each client to request the smallest needed scopes.
- Issue dedicated audiences/resources for target APIs.
- Run positive/negative integration tests.
- Monitor 403s and client error budgets; fix clients lacking permissions rather than loosening global policies.
- For service-to-service, use token exchange when a different downstream audience is needed.

### Phase E — Enforce

- AS stops issuing broad scopes to migrated clients.
- RS rejects broad/unknown scopes per policy.
- Revoke old tokens or wait for expiry per approved plan.
- Invalidate old cache projections.
- Check all RSs/regions and no-side-effect cases.

### Phase F — Remove

- Remove old scopes from client registrations, AS defaults, and RS mappings.
- Remove compatibility code once no valid consumers/tokens remain.
- Delete shadow-only dashboards while keeping needed alerts and audit controls.
- Assign owners/review dates for the scope registry.

**Never let the observe-only phase drag on indefinitely.** Set owners, deadlines, success criteria, and escalations if clients fail to migrate.

## 39. Case study: a reporting worker granted system-wide permissions

A system has Orders, Billing, and Inventory. Worker `orders-report-worker` only needs to read order statuses to generate reports. For quick integration, the AS grants `api.full_access` and tokens carry a shared audience `platform-api`. RSs check `active:true` and `authenticated()`, caching positive introspection for several minutes.

### Before fix

| Component | Behavior |
| --- | --- |
| Client | Requests one blanket scope |
| AS | Grants broad scope because client registration permits it |
| Token | Shared audience across multiple APIs |
| Orders | Accepts active token |
| Billing | Also accepts active token |
| Inventory | Also accepts active token |
| Cache | Retains principal/authorities per TTL |
| Incident | Compromising worker credentials can lead to multi-resource access |

### After fix

| Component | New behavior |
| --- | --- |
| Client registration | Allowed to request only `orders.read` |
| AS policy | Exact allowlist and grant-specific rules |
| Resource | Token intended solely for `orders-api` |
| Orders RS | Checks active, audience, expiry, and `SCOPE_orders.read` |
| Billing/Inventory | Reject wrong-audience tokens |
| Domain | Reads only orders belonging to permitted tenants/relationships |
| Cache | Key isolates issuer/caller/resource/policy; absolute TTL |
| Review | Scope owner and expiry/review date |

### Expected outcomes

- The worker continues generating necessary order reports.
- Tokens cannot be used at Billing/Inventory.
- No create/cancel/refund/admin permissions exist unless granted.
- If worker credentials leak, the blast radius drops significantly.
- When the worker no longer needs to read Orders, the AS can revoke client/grant/tokens per designed lifecycle.

**Do not declare migration successful merely because the report job runs.** Cross-resource negative tests, scope denials, and tenant/object authorization must be checked.

## 40. Matrix of 50 scope anti-pattern test cases

Each case requires synthetic client/tokens, expected AS grant, RS decision, and side-effect assertions. Issuance tests run against an AS test instance/stub; never send experimental scopes to the production AS without approval.

| ID | Scenario | Mandatory outcome |
| --- | --- | --- |
| **SCP-01** | Client requests allowlisted scope | Grant only approved scope |
| **SCP-02** | Client requests un-allowlisted scope | Reject or grant subset per contract |
| **SCP-03** | Client requests wildcard | Reject; do not create full-access token |
| **SCP-04** | Client requests broad scope `all` | Reject if broad scopes are forbidden |
| **SCP-05** | Client requests `admin` | Grant only if approved dedicated admin permission |
| **SCP-06** | Client requests `api.full_access` | Reject per policy |
| **SCP-07** | Client requests nonexistent scope | Reject; do not auto-create authority |
| **SCP-08** | Client requests wrong-cased scope | Case-sensitive registry match |
| **SCP-09** | Client requests scope with whitespace/duplicates | Normalize/validate per contract without expanding rights |
| **SCP-10** | Requested scope has both allowed and forbidden | Granted scope does not exceed allowlist |
| **SCP-11** | Client omits scope | Narrow default only or require explicit scope |
| **SCP-12** | Default scope config empty | Never fall back to full access |
| **SCP-13** | Default scope changed to broad | Config/release gate fails |
| **SCP-14** | Client credentials requests user-only scope | Reject |
| **SCP-15** | Delegated grant lacks consent | Do not grant consent-required scope |
| **SCP-16** | Scope needs step-up yet weak auth context | Require step-up or reject |
| **SCP-17** | Client disallowed from Billing resource | AS rejects resource |
| **SCP-18** | Right resource yet scope invalid for resource | Do not grant mismatched scope |
| **SCP-19** | Orders token sent to Billing | Billing rejects wrong audience |
| **SCP-20** | Write scope has no implication rule | Does not infer read unless policy defines it |
| **SCP-21** | Scope `orders.read` calls GET | Permit if audience/domain policy passes |
| **SCP-22** | Scope `orders.read` calls POST create | 403 |
| **SCP-23** | Scope `orders.read` calls refund | 403 |
| **SCP-24** | Scope refund request calls read endpoint | Allow only if separate read scope granted |
| **SCP-25** | Scope refund request yet object unrefundable | Domain rejects |
| **SCP-26** | Right scope, wrong tenant | 403/404 per contract |
| **SCP-27** | Right scope, subject has no object relationship | Reject |
| **SCP-28** | Token has no scope | Protected route denied |
| **SCP-29** | Introspection missing scope metadata | Per AS contract; never treat as all scopes |
| **SCP-30** | Introspection scope wrong type | Reject per strict schema |
| **SCP-31** | Introspection active false | 401 invalid token |
| **SCP-32** | Introspection active true + wildcard | Broad-scope guard rejects/grants no authority |
| **SCP-33** | Introspection has unknown scope | Generates no authority |
| **SCP-34** | AS HTTP 401 due to wrong RS credentials | Dependency error, do not mark user token inactive |
| **SCP-35** | AS timeout/5xx | Fail closed, do not grant default authority |
| **SCP-36** | Spring `authenticated` on scope-requiring route | Test detects overly broad permission |
| **SCP-37** | Spring `hasRole` confused with `SCOPE` authority | Test mapping uses exact prefix |
| **SCP-38** | New route has no rule | Deny by default |
| **SCP-39** | Method security bypassed via scheduler/message | Service authorization still checked by context |
| **SCP-40** | Wildcard mapped to `ALL_AUTHORITIES` | Regression fails |
| **SCP-41** | Unknown scope mapped to role by prefix | Regression fails |
| **SCP-42** | Scope string read from request header | Never create `Authentication`/authorities from header |
| **SCP-43** | Cache hit contains broad scope | Broad guard still rejects |
| **SCP-44** | Cache key uses only subject | Isolation test fails |
| **SCP-45** | Old cache projection after policy version change | Never reuse old authorities |
| **SCP-46** | Positive cache TTL exceeds expiry/revoke budget | Regression fails |
| **SCP-47** | AS outage cached as active true/false | Regression fails |
| **SCP-48** | Scope narrowed yet old token still active | Revoke/expire/invalidate per contract |
| **SCP-49** | Original token revoked, exchanged token remains | Derived-token lifecycle tested separately |
| **SCP-50** | Denied mutation request | Zero DB/outbox/payment/queue side effects |

**Release gate priority:** SCP-01..20 (AS issuance), SCP-21..42 (RS authorization), SCP-43..49 (cache/lifecycle), SCP-50 (business side effects). A release must not be promoted if any broad-scope token is accepted beyond policy.

## 41. Pre-release scope review checklist

- [ ] Every scope has a canonical name, action description, owner, and resource.
- [ ] The scope registry distinguishes read/create/update/delete/approve/refund/admin permissions.
- [ ] No default wildcard or broad scopes exist for application/API clients.
- [ ] Client registrations have separate allowlists per grant type and resource.
- [ ] Requested scope is never treated as granted scope.
- [ ] AS computes granted scope from client, grant/consent, resource, and policy.
- [ ] Unknown scopes are rejected or generate no authority per contract.
- [ ] Default scopes are narrow and reviewed; missing scope does not mean full access.
- [ ] Client credentials are never granted user permissions by default.
- [ ] Delegated grants verify consent, subject entitlements, and authentication context.
- [ ] Resource indicators/audiences are verified via trusted configuration.
- [ ] Scope does not replace audience, tenant, object ownership, or transaction approval.
- [ ] Scope hierarchies/implications exist only with explicit rules, tests, and owners.
- [ ] Spring routes check specific authorities, not just `authenticated`.
- [ ] Role and scope authorities use proper semantics/prefixes.
- [ ] New routes deny by default.
- [ ] Method/domain authorization protects scheduler/message/internal callers too.
- [ ] Wildcards are never mapped to `ALL_AUTHORITIES` or admin roles.
- [ ] Custom introspectors/broad-scope guards are wired into the actual filter chain.
- [ ] AS active false, AS caller-auth errors, and AS outages are separated.
- [ ] Cache keys isolate issuer/caller/resource/policy and token HMAC fingerprint.
- [ ] Cached scope projections have schema/policy versions, absolute TTLs, and expiry.
- [ ] Cache hits do not bypass broad/unknown scope guards.
- [ ] Narrowing allowlists accompanies token revocation/expiry/cache invalidation plans.
- [ ] Derived/exchanged tokens have separate lifecycles.
- [ ] Cross-RS negative tests and tenant/object tests pass.
- [ ] Denied requests create zero business side effects.
- [ ] Metrics/audit labels are bounded, logging no raw tokens/PII/secrets.
- [ ] Scope registry has review cadences, deprecation dates, and client owners.

## 42. Self-check questions

1. What is the "unbounded scopes" anti-pattern?
2. Why can an opaque token still be overprivileged even when introspection works properly?
3. Do scope wildcards have standard semantics in OAuth 2.0, or are they system-defined?
4. How does requested scope differ from granted scope?
5. If a client requests 5 scopes yet policy permits only 2, how should the AS express the result?
6. Why should `admin` not be granted to every client credential?
7. Who does a `client_credentials` token represent?
8. Why does consent not always replace step-up or transaction approval?
9. How does scope differ from audience?
10. Why does `orders.read` not permit calling Billing?
11. Does scope automatically identify tenant/object owners?
12. Why is `authenticated` insufficient for endpoints needing specific permissions?
13. How do role authorities differ from scope authorities?
14. Why must unknown scopes never auto-create roles?
15. Why are dynamic wildcards dangerous when teams add new scopes in the future?
16. How can default scopes cause overprivilege?
17. What does an introspection response without `scope` mean?
18. Is `active:true` enough to allow a request?
19. When should RFC 8707 Resource Indicators be used?
20. When is RFC 8693 Token Exchange appropriate?
21. Can you assume revoking an original token automatically revokes all exchanged tokens?
22. Why does a refund scope not replace checking amounts and workflow state?
23. Why do previously issued broad tokens not shrink automatically when the AS allowlist changes?
24. How can introspection caching prolong broad permissions?
25. Which contexts must cache keys separate?
26. Why must cache hits still check scope/audience/policy?
27. How do you test that AS issuance never grants scopes outside the allowlist?
28. Why does the `opaqueToken` helper not prove introspection works?
29. How do you test a raw Bearer token through the real filter chain?
30. Why are no-side-effect assertions needed for denied mutations?
31. In what order should scope versioning be rolled out?
32. How do you migrate clients using broad scopes without causing outages?
33. Which metrics detect scope drift?
34. Why not use raw tokens or subjects as metric labels?
35. When broad scope issuance is discovered, what should the order of containment/assessment/revocation be?
36. Why must scope-change freshness be measured separately from revocation freshness?

## 43. Takeaways and References

**Unbounded scopes is a bug at the authorization boundary.** The AS must not grant every scope merely because the client asks; the RS must not treat `active:true` as access to the entire API; caches must not hold broad authorities past deadlines; scope does not replace audience, tenant/object authorization, or transaction approval. Use an owned scope registry, exact allowlists per client/grant/resource, granted-scope intersections, operation-specific authority checks, deny-by-default, absolute cache TTLs, revocation plans, and regression tests. **Least privilege must be enforced from AS issuance down to every RS/domain operation.**

**Standards and technical references:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, especially `3.3` scope and token endpoint: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Authorization*: https://docs.spring.io/spring-security/reference/servlet/authorization/index.html
- Spring Security — *Method Security*: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- Spring Boot — *Actuator Metrics*: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Micrometer — *Meters and Registries*: https://docs.micrometer.io/micrometer/reference/concepts/registry.html
- Prometheus — *Query Functions*: https://prometheus.io/docs/prometheus/latest/querying/functions/
- OpenTelemetry — *Semantic Conventions for HTTP*: https://opentelemetry.io/docs/specs/semconv/http/
- JUnit 5 — *User Guide*: https://docs.junit.org/current/user-guide/
