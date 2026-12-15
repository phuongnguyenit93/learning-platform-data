# Scope Versioning

## 1. When Permissions Change, Why Does Scope Need Versioning?

In the **Scope** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, we study how an Authorization Server (AS) grants access boundaries to clients, how a resource server (RS) checks scopes in access tokens, and how those boundaries interact with issuer, audience, subject, expiration, and resource-level permissions. **Scope versioning** is the process of managing changes to **scope names, permission meanings, and scope-issuance/acceptance contracts** as a system evolves across versions.

Suppose Orders API initially publishes only one scope:

~~~text
orders:read
~~~

This scope allows authorized applications to read order information that the principal is permitted to view. Over time, the API needs to separate **reading order status** from **reading shipping addresses** because addresses are more sensitive personal data.

If the old scope is kept and quietly expanded to read more data, previously approved clients may gain elevated privileges without a new authorization step. If the old scope is quietly narrowed, some active clients may break. If the scope is renamed on the client while the AS does not grant it, or the RS does not accept it yet, requests fail. That is why scope changes must be **designed, released, and migrated** as a security contract.

Scope versioning aims to achieve two goals:

1. **Compatibility:** clients, the Authorization Server, and resource servers understand the exact granted permissions at each stage.
2. **No privilege escalation:** existing grants, consents, and old tokens do not automatically acquire new capabilities for which they were not approved.

**Key point:** OAuth 2.0 has mechanisms to request and represent scopes, yet **does not prescribe version suffixes like v1, v2 or inheritance rules between scope names**. Meaning, versioning, and migration are defined by the API/Authorization Server.

### What Will You Learn?

- Distinguish API versioning from scope and policy versioning.
- Choose when to keep a scope, when to add a new name, and when to split permissions.
- Design rollouts/rollbacks, client migration, consent, and existing grants.
- Understand impacts on JWTs, opaque tokens, access tokens, refresh tokens, and token exchange.
- Test against accidental over-granting, skipping audience checks, and imprecise scope matching.

## 2. Reviewing Scope Semantics in OAuth 2.0

A client may request one or more scopes, for example:

~~~text
scope=orders:summary:read orders:shipping:read
~~~

In a URL or form, spaces must be encoded per the rules. The AS checks client policy, resource owner, consent, or administrative rights and decides **the actual granted scope**. The granted scope may be narrower than the requested scope; the client must handle the result rather than assuming request equals grant.

**Illustrative** JWT access token payload:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-271",
  "aud": "https://orders.example.com",
  "client_id": "shop-web",
  "scope": "orders:summary:read",
  "iat": 1893492000,
  "exp": 1893492900
}
~~~

This payload is shown for learning, **not a complete signed JWT**. In the RFC 9068 JWT access token profile, the **scope** claim when present represents scopes as a space-delimited string. With **opaque access tokens**, the resource server can receive the scope set from trusted introspection without decoding a JWT.

### 2.1. Scope Names Have Exact Meaning per Contract

| Rule | Practical Consequence |
|---|---|
| Scope names are **case-sensitive** values | `ORDERS:READ` is not automatically equivalent to `orders:read` |
| Scopes are separated by **spaces** in OAuth representation | Do not treat a multi-scope string as a single permission |
| OAuth does not interpret v1, v2, colons, or dots | The name `orders:read:v2` is a separate scope per product contract |
| No standard wildcard scopes exist | `orders:*` does not implicitly subsume `orders:read` or `orders:delete` |
| Scopes are granted per AS policy | A client asking for a permission does not force the AS to grant it |
| Token scope does not prove per-object rights | The RS must still verify owner, tenant, relationship, and specific action |

**Never check scope via prefix matching.** For example, matching strings starting with `orders:read` could falsely accept `orders:read:privileged` if a product defines such a name. Check **intact scope elements** that have been parsed and verified.

### 2.2. Scope, Audience, and Resource Are Not Identical

A resource server should accept only tokens with a **trusted issuer**, **audience matching the current API**, right access token type, unexpired lifetime, and verified signature or active state per token format.

Example:

~~~text
iss = https://login.example.com
aud = https://orders.example.com
scope = orders:summary:read
~~~

Those conditions allow evaluating permission to read an order summary. They **do not automatically allow** reading someone else's order. The API must confirm the principal is permitted to read **that exact order ID**. Scope versioning does not replace resource/action checks.

## 3. Distinguishing Four Types of Changes

| Change Type | Example | Must Scope Name Change? |
|---|---|---|
| **API versioning** | `GET /v1/orders/{id}` becomes `GET /v2/orders/{id}` | Not required if permissions stay the same |
| **Scope naming versioning** | `reports:export:v1` becomes `reports:export:v2` | Yes: each name is a distinct scope |
| **Scope semantics versioning** | Reading summary is separated from reading shipping address | Usually separate permissions are needed to avoid ambiguity |
| **Policy versioning** | Owner, order state, or tenant rules change | Can keep the scope and update policy under control |

**There is no rule that one URL version must correspond to one scope version.** An API can bump from v1 to v2 merely to change JSON response fields while keeping the old permission boundary. Conversely, an endpoint keeping the same path may need a new scope when the operation demands more sensitive rights.

### 3.1. When Should a Scope Name Be Kept?

You can keep the name if **the published permission meaning remains unchanged**, such as:

- Performance improvements, changing storage layers, or optimizing code.
- Renaming JSON fields without increasing data-access exposure.
- Replacing an endpoint with a new endpoint of identical business capability.
- Fixing enforcement to match an already published policy, while managing compatibility impacts.

If fixing an authorization bug breaks a client that was exploiting over-privileged behavior, do not preserve the vulnerability for compatibility. Fix it according to risk severity and communicate reasonably.

### 3.2. When Should a New Scope Be Created?

Create a new scope when:

- Adding read access to more sensitive data, such as national IDs, payment details, or shipping addresses.
- Splitting a broad scope into smaller permissions to enforce **least privilege**.
- Adding independent actions such as export, publish, approve, delete, or share.
- Requiring new consent or administrative approval.
- Two client types must receive different permissions on the same API.

Capability-descriptive names are usually clearer than version numbers:

~~~text
orders:summary:read
orders:shipping:read
orders:items:read
orders:export
~~~

A `v2` suffix can work when two contracts must run in parallel, yet **`reports:export:v2` does not tell readers whether v2 is broader or narrower than v1**. Clear comparison documentation is essential.

## 4. Running Example: Migrating Orders API to Finer-Grained Permissions

The legacy system has:

~~~http
GET /v1/orders/order-721 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <LEGACY_ACCESS_TOKEN>
~~~

The legacy **orders:read** scope allowed returning order details under the v1 contract, including status, line items, and shipping address for principals authorized on that order.

The new API version splits the data:

| Scope | Published Meaning | Endpoint Using Scope |
|---|---|---|
| orders:read (legacy) | Read order data per v1 contract | `GET /v1/orders/{id}` during support window |
| orders:summary:read | Read status, total, and summary info | `GET /v2/orders/{id}/summary` |
| orders:shipping:read | Read sensitive shipping information | `GET /v2/orders/{id}/shipping` |

New scopes must be granted by the AS per appropriate client/grant/consent policies. **Never automatically convert the legacy scope into both new scopes**, as doing so defeats the goal of splitting permissions.

### 4.1. Requests Must Yield Different Outcomes

~~~text
Token A: scope = orders:read
GET /v1/orders/order-721
  => May ALLOW if caller has permission and legacy endpoint is still supported.

GET /v2/orders/order-721/shipping
  => DENY because orders:shipping:read is absent.
~~~

~~~text
Token B: scope = orders:summary:read
GET /v2/orders/order-721/summary
  => May ALLOW if caller has permission on order-721.

GET /v2/orders/order-721/shipping
  => DENY due to missing orders:shipping:read.
~~~

~~~text
Token C: scope = orders:summary:read orders:shipping:read
GET /v2/orders/order-721/shipping
  => ALLOW only if audience matches and caller is permitted to view shipping.
~~~

Whether it **may ALLOW** still depends on token signature/active state, issuer, timestamps, tenant, and ownership. Alice holding the shipping scope still cannot read Bob's order address unless authorized.

### 4.2. New Scope Issuance Flow

~~~mermaid
sequenceDiagram
    actor U as Alice
    participant C as Client shop-web
    participant AS as Authorization Server
    participant RS as Orders API
    U->>C: Wants to view orders
    C->>AS: Request orders:summary:read
    AS->>AS: Verify client, grant, consent, or policy
    AS-->>C: Access token with actually granted scopes
    C->>RS: GET /v2/orders/order-721/summary + Bearer token
    RS->>RS: Verify iss, aud, signature/active, exp, and token type
    RS->>RS: Check scope and Alice's permissions on order-721
    RS-->>C: Permitted data or error
~~~

In Authorization Code + PKCE, the client must follow all rules protecting authorization codes, redirect URIs, and user authentication in the system. With client credentials, the AS checks application/workload policies; an end-user or interactive consent is not required at call time.

## 5. Three Scope Versioning Design Strategies

### 5.1. Strategy A: Scope Describes a Stable Capability

Example:

~~~text
orders:summary:read
orders:shipping:read
orders:delete
orders:export
~~~

**Pros:** permission names tie to actions, making consent review, code review, and auditing straightforward. API versions can reuse them if actual boundaries do not change.

**Cons:** when permission boundaries do change, the team must consider adding new names or updating contracts; old names must never silently take on new meanings.

**Recommendation:** usually the most maintainable approach when permissions can be divided into clear small actions.

### 5.2. Strategy B: Version Embedded Directly in the Scope Name

Example:

~~~text
reports:export:v1
reports:export:v2
~~~

**Pros:** two contracts are identified independently and can run concurrently during migration.

**Cons:** version counts can proliferate uncontrollably; readers of scope names cannot tell exact boundaries. `v2` **is not by default a superset of `v1`**.

Mandatory rules when using this approach:

1. Specify which actions and data types each scope permits.
2. Define which clients/grants the AS may issue each scope to.
3. Define which RS accepts the scope, and for which endpoints/actions.
4. Never automatically convert v1 grants into v2.
5. Set deprecation/sunset dates and test legacy behavior.

### 5.3. Strategy C: Keep Scope Name, Version Policy

For instance, the **orders:read** scope retains the meaning of reading orders the caller is permitted to view, while permissions by tenant, project, owner, or state are decided by a PDP/policy engine.

An **illustrative** policy, not a standard OAuth format:

~~~yaml
policy: orders-read
revision: 2026-11
action: order:read
conditions:
  - same-tenant-or-explicit-share
  - owner-or-authorized-delegate
~~~

This fits when **scope semantics do not change** yet relational data, organizational rules, or authorization mechanisms need refinement. Policy versioning must never become a way to quietly expand permissions granted by a scope.

### 5.4. Choosing by Change Type

| Scenario | Approach |
|---|---|
| API changes schema without changing permitted capabilities | Keep scope; version endpoints independently |
| Adding read access to sensitive data | Add new scope and grant via proper workflow |
| Overly broad scope needs splitting | Split into action/resource-specific scopes |
| Old and new contracts must coexist | May use v1/v2 in names with a time limit |
| Ownership, role, or membership rules change | Update/version enforcement policy |
| Alias old scope to new scope | Use only if permission equivalence is proven, with a removal deadline |

## 6. Designing a Scope Registry and AS–RS Contract

To prevent the AS from issuing one permission while the RS interprets another, maintain a **scope registry** or permission contract versioned alongside releases.

| Attribute | Example | Purpose |
|---|---|---|
| scope_name | orders:shipping:read | Identifier requiring exact matching |
| description | View shipping address | Guides clients, users, and administrators |
| audience | https://orders.example.com | Intended RS using the scope |
| action | order:shipping:read | Action checked by RS policy |
| data_sensitivity | Personal data | Required protection level |
| eligible_clients | Approved clients | Restricts where the AS may grant it |
| consent_policy | User consent or admin approval | Issuance conditions |
| introduced_at | Internal release version | Change traceability |
| deprecated_at | Migration start milestone | Warnings and communication |
| retired_at | Acceptance cutoff milestone | End of lifecycle |
| owner | API-owning team | Change accountability |

The registry must clarify **two distinct dimensions**:

- Whether the scope can still be **requested and newly granted** at the AS.
- Which endpoints on the RS still accept **already-issued** access tokens carrying that scope, and for how long.

Removing a scope from client registration config does not automatically invalidate already-issued JWTs. Conversely, having the RS reject old scopes before clients upgrade can cause outages.

### 6.1. Endpoint Rules Must Be Specific

~~~yaml
# Illustrative contract, not a real project config.
audience: https://orders.example.com
routes:
  legacy-order:
    path: /v1/orders/{id}
    action: order:read:legacy
    required_scope: orders:read
  summary:
    path: /v2/orders/{id}/summary
    action: order:summary:read
    required_scope: orders:summary:read
  shipping:
    path: /v2/orders/{id}/shipping
    action: order:shipping:read
    required_scope: orders:shipping:read
~~~

Across all three paths, the RS must still check **permissions on the specific order** by principal, tenant, ownership, and data policy. Scope names do not replace those decisions.

## 7. Multi-Phase Migration Plan

| Phase | Authorization Server | Resource Server | Clients and Operations |
|---|---|---|---|
| **Design** | Create new scopes and issuance policies | Map scopes to actions/endpoints | Inventory integrations and publish contract |
| **Prepare** | Grant new scopes to approved clients | Add new endpoints and enforce new scopes | Test tokens, consent, and resource rights |
| **Migrate** | Issue exact actual scopes per grant | Maintain legacy with limits | Clients re-request new permissions as needed |
| **Stop issuing legacy** | Stop granting legacy on new grants per schedule | Temporarily keep v1 legacy acceptance rule | Confirm legacy clients have upgraded |
| **Retire legacy scope** | Remove legacy issuance configuration | Stop accepting on related endpoints | Remove legacy code and docs |

Exact ordering can vary by product, yet the AS, RS, and clients must **be coordinated**. Deploying one service cannot be treated as proof that every client received the new grant.

### 7.1. Avoid Broad-Privilege Fallbacks

During migration, do not write:

~~~text
ALLOW shipping if token has orders:read
            OR token has orders:shipping:read
~~~

When the goal is requiring dedicated permission for shipping addresses, that expression gives legacy clients a bypass into the sensitive endpoint. An alias is valid only if **the two scopes have truly equivalent boundaries** with an explicit justification and deadline.

### 7.2. Measure Before Sunsetting

Observe:

- Which clients still **request** the legacy scope.
- For which clients/grants the AS still **issues** access tokens containing the legacy scope.
- On which endpoints the RS still **accepts** requests using the legacy scope.
- Rates of **invalid_scope**, **invalid_token**, **insufficient_scope**, 401, and 403 errors.
- Infrequently scheduled jobs or third-party integrations that may not appear in short observation windows.

Logs need only metadata such as `client_id`, issuer, audience, scope name, endpoint, decision, and trace ID within data-protection limits; **never log raw access/refresh tokens**.

### 7.3. Safe Rollback

If migration causes failures:

1. Permitted legacy endpoints can be kept active for a defined support window.
2. Client software can be rolled back or features requiring new permissions temporarily paused.
3. If rolling back policy, revert only to a policy already vetted as safe.
4. If overly broad permissions were accidentally issued, narrow/revoke appropriately; never roll back by letting every client use legacy scopes on the new API.

Rollback must protect **permission correctness** alongside availability.

## 8. Access Tokens and Refresh Tokens When Scopes Change

### 8.1. Already-Issued JWT Access Tokens

Suppose an old JWT contains:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-271",
  "aud": "https://orders.example.com",
  "scope": "orders:read",
  "iat": 1893492000,
  "exp": 1893492900
}
~~~

This token was issued with the legacy scope. Deploying new scopes at the AS or RS **does not alter already-signed payloads**. If the RS validates JWTs offline and still supports the v1 endpoint, the token may remain accepted until expiration unless additional state checks or token-blocking mechanisms exist.

**Opaque tokens** are typically verified via introspection; state/scope changes in the token store can be reflected depending on AS management and cache TTL. Never quietly expand the permissions of an already-issued opaque token merely because server-side metadata is easy to edit.

### 8.2. Refresh Tokens Are Not Automatic Tickets for New Scopes

Under OAuth 2.0 (RFC 6749), when a client sends a refresh request with a scope parameter, **the requested scope set must not include permissions not originally granted**. When the scope parameter is omitted, scope is treated as the original grant scope per protocol rules.

~~~text
Original grant: orders:read
Refresh asks:   orders:shipping:read
=> Must not expand grant via an old refresh token.
~~~

If a new scope represents additional permissions, an appropriate authorization, consent, or client/admin approval flow is required. For client credentials, the AS must likewise check workload/client policy. **Refresh token rotation** for reuse defense is a credential lifecycle concern, **distinct from scope migration**.

### 8.3. Expiration, Cutover, and Revocation

When deciding to stop accepting a legacy scope, account for:

- **`iat`/`nbf`/`exp`** and remaining TTL of access tokens.
- **Introspection cache duration** for opaque tokens.
- **Old refresh tokens/grants** that could mint new legacy access tokens if the AS has not stopped issuing them.
- Changed dynamic permissions, e.g., user leaving a tenant or having membership revoked.
- Potential need to immediately invalidate leaked or over-privileged access tokens.

Revoking a refresh token does not automatically invalidate unexpired JWT access tokens if resource servers validate offline. If immediate cessation of old permissions is required, RS-enforced policies and/or revocation/denylist/session-state mechanisms per architecture are needed.

### 8.4. Scope Versioning Does Not Replace Token Protection

Bearer access tokens can be reused if stolen while still valid. Alongside scope versioning, systems need **TLS, scope/audience/TTL limits, secure token storage, no logging of secrets, refresh token rotation, and reuse detection**. Where appropriate, DPoP or mTLS sender-constrained access tokens reduce reuse of leaked tokens. Tokens with new scopes must still undergo resource/action permission checks.

## 9. Multiple Issuers, Audience, OIDC, and Delegation

### 9.1. Same Scope Name Does Not Mean Same Permission Across Issuers/APIs

~~~text
Token A:
  iss = https://login.example.com
  aud = https://orders.example.com
  scope = orders:summary:read

Token B:
  iss = https://login.example.com
  aud = https://billing.example.com
  scope = invoices:read
~~~

Billing API cannot accept Token A simply because the issuer is trusted. Every RS must verify **audience and scope per its own contract**. With multiple issuers, the same scope string may be defined differently; explicit issuer/profile binding is required.

### 9.2. User-Delegated Scope and Application Scope

A client using Authorization Code + PKCE can carry permissions granted in a user context. A worker using Client Credentials receives a token with **application** permissions. Distinguish principal and grant types; never assign user permissions to client credentials.

With token exchange/on-behalf-of between two services, the downstream token must match target resource/audience, scope, and delegation policy. **A service must not use a higher-privileged service token to fulfill an over-privileged caller request.** That can constitute a confused deputy flaw even when token signatures are valid.

### 9.3. OIDC Scopes Are Not Where Arbitrary Versions Belong

OIDC scopes such as **openid**, **profile**, and **email** have specification-defined meanings. Do not rename `openid` to `openid:v2` and expect standard OIDC clients to understand it. Manage API business scopes via a dedicated contract, while remembering:

- **ID tokens** are for clients to verify login results, never substituted for access tokens to call APIs.
- **Access tokens** target resource servers with the right audience.
- **Refresh tokens** are used at the token endpoint, never sent to resource servers.

## 10. Implementing and Verifying in Java/Spring Security

### 10.1. Exact Scope Checking

Incorrect example:

~~~java
// WRONG: a string starting with orders:read is not necessarily scope orders:read.
boolean allowed = scopeString.startsWith("orders:read");
~~~

This could falsely match another scope like `orders:read:privileged`. Use the scope set parsed per protocol **after verifying the token**:

~~~java
// Pseudocode: VerifiedAccessToken is an application type.
boolean hasScope(VerifiedAccessToken token, String requiredScope) {
    return token.scopes().contains(requiredScope);
}
~~~

Never trust claims from a merely Base64-decoded JWT without verifying issuer, signature/active status, audience, and expiration.

### 10.2. Separating Legacy and New Permissions per Endpoint

~~~java
// Illustrative code: requires appropriate method security and scope converter setup.
@PreAuthorize("hasAuthority('SCOPE_orders:summary:read')")
@GetMapping("/v2/orders/{id}/summary")
public OrderSummary readSummary(
        @PathVariable String id,
        Authentication authentication) {

    VerifiedPrincipal principal =
        principalFactory.fromVerifiedAuthentication(authentication);
    return orders.readSummaryAuthorized(principal, id);
}
~~~

In Spring Security OAuth2 Resource Server, **`SCOPE_`** is the commonly used authority prefix when mapping scopes, depending on actual configuration. You must add **appropriate audience validation** in `JwtDecoder`/validators or the opaque token mechanism; configuring issuer alone does not enforce all business audience policies.

The **`readSummaryAuthorized`** method must still check whether the caller has permission on **that exact order ID**:

~~~java
// Pseudocode: domain/policy classes defined by the application.
OrderSummary readSummaryAuthorized(VerifiedPrincipal caller, String id) {
    Order order = repository.findById(id)
        .orElseThrow(NotFoundException::new);

    if (!policy.canReadSummary(caller, order)) {
        throw new ForbiddenException();
    }
    return mapper.toSummary(order);
}
~~~

During transition, v1 endpoints may be protected by the **`SCOPE_orders:read`** authority per the legacy contract. The v2 shipping endpoint must require **`SCOPE_orders:shipping:read`** without an indefinite OR fallback. If entry paths exist via background jobs, GraphQL, or bulk APIs, those paths must enforce the same policies.

## 11. Scope Versioning Test Matrix

Assume Alice owns `order-721` and lacks permission to view `order-999`; all tokens in rows without noted exceptions have verified issuer, audience, and expiration:

| Scope in Token | Request | Expectation |
|---|---|---|
| orders:read | GET /v1/orders/order-721 | May ALLOW while v1 is supported |
| orders:read | GET /v2/orders/order-721/summary | **DENY** because new scope is absent |
| orders:read | GET /v2/orders/order-721/shipping | **DENY** |
| orders:summary:read | GET /v2/orders/order-721/summary | May ALLOW |
| orders:summary:read | GET /v2/orders/order-721/shipping | **DENY** |
| orders:shipping:read | GET /v2/orders/order-721/shipping | May ALLOW if policy agrees |
| orders:shipping:read | GET /v2/orders/order-999/shipping | **DENY** due to wrong resource |
| orders:summary:read orders:shipping:read | GET /v2/orders/order-721/shipping | May ALLOW per policy |
| orders:shipping:read with Billing API aud | GET /v2/orders/order-721/shipping | **DENY** due to wrong audience |
| orders:shipping:read with untrusted issuer | GET /v2/orders/order-721/shipping | **DENY** due to wrong issuer |

**ALLOW in the table is a conditional result**, never meaning tenant, role, consent, ownership, or order state are skipped.

### 11.1. Testing Issuance at the Authorization Server

- Unapproved client requests a new scope: **must not grant beyond policy**.
- Approved client completes consent when needed: AS may grant the new scope per grant.
- Old refresh token grant with only `orders:read` requests `orders:shipping:read`: **must not expand permissions**.
- Client Credentials for service A requests a scope not meant for it: AS rejects per registration/policy.
- Wrong-cased or misspelled scope: never automatically converted into another permission.
- When the AS stops issuing legacy, the RS must still handle already-issued legacy tokens per transition timeline/security policy.

### 11.2. Compatibility and System Testing

- Old unexpired JWTs do not automatically carry new scopes.
- Tokens carrying both scope versions do not make v2 endpoints automatically accept legacy.
- Opaque introspection cache does not preserve revoked rights beyond policy limits.
- Multi-issuer/audience systems cannot use a shared scope string to cross boundaries.
- List, export, bulk, and async operations still enforce per-resource permissions.
- Infrequently used client integrations are checked before removing legacy.
- Rollback does not reopen old scopes on sensitive endpoints.
- Logs contain only metadata, never access tokens or refresh tokens.

In OAuth, the AS may return **`invalid_scope`** for invalid, unknown, or out-of-policy scope requests. At the RS, missing scope for an action usually returns **`403 Forbidden`** with **`insufficient_scope`** when applying RFC 6750; invalid or wrong-audience tokens usually return **`401 Unauthorized`**/`invalid_token` per protocol and API contract.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Changing old scope semantics without a contract | Old clients gain/lose rights unexpectedly | Create a new scope if rights change significantly |
| Bumping scope version on every API URL change | Scope catalog explosion | Decouple API version from permission version |
| Assuming v2 scope always subsumes v1 | Mis-granting or implicit privilege expansion | Never assume inheritance; document rights clearly |
| Granting new scopes via an old refresh token grant | Unapproved privilege escalation | Enforce grant boundaries and run a new flow |
| Using legacy OR new on sensitive endpoints | Bypasses new permission boundary | Alias only when boundaries are equivalent, with a sunset |
| Matching scopes with `startsWith` | Matches privileged scopes by mistake | Match intact scope names |
| Checking only scope while skipping `aud`/`iss` | Tokens from other APIs get accepted | Verify the entire access token |
| Checking only scope while skipping tenant/owner | BOLA/IDOR, data exposure | Authorize by resource and action |
| Stopping legacy acceptance before clients migrate | Widespread 403 errors | Phased rollout, measure traffic, and notify |
| Stopping legacy issuance and thinking old JWTs lose rights immediately | Offline tokens survive until `exp` | Account for TTL and revocation/RS policies |
| Logging tokens to analyze migration | Bearer credential leaks | Log controlled metadata |

## 13. Reasoning Scenarios

### Scenario A: URL Changes, Permissions Stay the Same

Orders API changes `GET /v1/orders/{id}` to `GET /v2/orders/{id}`, renaming JSON fields while keeping principals, data types, and permissions identical. **Is changing `orders:read` to `orders:read:v2` mandatory?**

**No.** API version and scope version are independent if granted permission boundaries stay unchanged.

### Scenario B: Adding Personal Data

The new version returns detailed shipping addresses, whereas the old scope only allowed viewing summaries. **Should the old scope be kept for compatibility convenience?**

**Do not expand silently.** A new scope/permission and appropriate issuance policy are needed.

### Scenario C: Old Refresh Token

A client holds an `orders:read` grant, has a valid refresh token, and asks for `orders:shipping:read` on refresh. **Can the AS grant it since the client is authenticated?**

**No.** Refresh requests cannot broaden scope beyond the original grant per RFC 6749. The client needs a new authorization grant via the proper workflow.

### Scenario D: Legacy JWT Still Valid

The AS stops issuing `orders:read` today, yet a signed JWT with that scope has 10 minutes remaining. **Does the JWT stop working immediately?**

**Not necessarily.** An offline RS may still accept the token under legacy rules until `exp`, unless blocking mechanisms or RS policy updates apply.

### Scenario E: Different Audience

A token issued for Billing API has scope `invoices:read`. The client sends that token to Orders API because both APIs trust the same issuer. **Should it be accepted?**

**No.** The resource server must check its own audience before evaluating scopes.

### Scenario F: Right Scope, Wrong Resource

Alice has `orders:shipping:read` yet requests the shipping address of Bob's order. **Is this allowed?**

**No**, unless Alice holds appropriate business permissions on Bob's order.

### Scenario G: Rolling Back with a Broad Alias

The team allows both `reports:export:v1` and `v2` to call a new sensitive-data export endpoint, even though v1 never granted that data category. **What is the risk?**

**Clients holding v1 grants gain access to unapproved data.** Remove the alias or keep legacy behavior within old permission limits without turning old scopes into new rights.

## 14. Decision Checklist Before Releasing a New Scope

1. **What changed?** API schema, URL, capability, data, objects, or policy?
2. **Did permission meaning grow or shrink?** Could old clients receive rights beyond their grant?
3. **Which name describes it clearest?** Action-based scope or `v1`/`v2` suffix with accompanying documentation?
4. **Who does the AS grant it to?** Which clients, users/delegated actors, workloads, consent, admin approval, and audience?
5. **How does the RS enforce it?** Exact-match scope, issuer, audience, token type, timestamps, ownership, and tenant.
6. **How long do old tokens survive?** JWT/opaque, introspection cache, refresh grants, and revocation behavior?
7. **What can migration prove?** Client usage, 401/403/`invalid_scope` rates, sunset schedule, rollback, and negative tests.

**Scope is a permission contract that must remain stable or evolve under control.** Version scopes when **permission meaning** changes; never equate it automatically with endpoint versions, never grant new scopes via old grants, and never let scopes replace authorization decisions on specific resources. AS, clients, and RSs must align from **issuance, verification, and usage through revocation**.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 3.3](https://www.rfc-editor.org/rfc/rfc6749#section-3.3): scope semantics, requested and granted permissions.
- [RFC 6749 — Refreshing an Access Token, Section 6](https://www.rfc-editor.org/rfc/rfc6749#section-6): scope constraints when using refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting access tokens, `invalid_token`, and `insufficient_scope`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `scope` claim and verifying JWT access tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying status and scope of opaque tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting tokens for specific resource servers.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): permissions and audience of downstream tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token protection practices and issuance boundaries.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC scopes and distinguishing ID tokens from access tokens.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, and object-level authorization.
