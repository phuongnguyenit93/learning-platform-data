# Never Treat Claims as Always Up-to-Date Data

## 1. Opening Scenario: Token Unexpired, Permission Revoked

Suppose an order management system has an authorization server and an Orders API. At **10:00**, employee An logs in and receives an access token containing:

```json
{
  "iss": "https://auth.example.com",
  "sub": "employee-123",
  "aud": "https://orders-api.example.com",
  "iat": 1900000000,
  "exp": 1900000900,
  "scope": "orders:read orders:write",
  "roles": ["order-editor"]
}
```

The timestamp values only illustrate a **15-minute** validity window, not exact wall-clock moments in the story. By **10:04**, an administrator revokes An's `order-editor` role because An transferred to another department. At **10:07**, the application still presents the original access token to edit an order.

If the Orders API only validates **signature, `iss`, `aud`, `exp`, and `scope` inside the token**, it may still see `orders:write` and allow the operation. The signature is still valid; the token has not expired; yet An's **current** permissions have changed.

This is the core of the lesson:

> **A cryptographically valid claim does not mean the claim reflects the system's latest state.** A token records information or decisions placed into it at issuance/recording time. To know what remains true right now, the system must have **an authoritative source of truth and appropriate update/check mechanisms**.

This lesson belongs to the **Claims** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It connects the token trust model to JWTs, opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, claim validation, `scope`, `audience`, expiration, storage, revocation, and mitigating damage from stolen or replayed tokens.

## 2. What Is a Claim and Why Can It Go Stale?

A **claim** is an assertion or attribute attached to a token or security object. In a JWT, claims typically reside in the JSON payload. Examples:

- `iss`: token issuer.
- `sub`: subject the token refers to, per issuer and token-type semantics.
- `aud`: intended recipient of the token.
- `iat`: issuance time.
- `nbf`: earliest time accepted.
- `exp`: token expiration time.
- `scope`, `roles`, `groups`, `tenant_id`: attributes/permissions defined by the system or token profile.

Not all claims share the same semantics. `iss`, `sub`, `aud`, `iat`, `nbf`, and `exp` are JWT registered claim names. Fields like `roles` or `tenant_id` are **application/profile claims**; OAuth 2.0 does not define a universal `roles` structure across all systems. `scope` follows OAuth semantics and can appear in an access token or introspection metadata depending on profile.

A digitally signed JWT protects **the integrity of the issued message** and enables verifying the signer under trusted configuration. A signature **has no live wire** back to HR databases, user groups, customer profiles, or resource states.

```mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant C as Client
    participant Admin as Administrator
    participant DB as Current Permission Source
    participant API as Orders API
    AS->>DB: Read permission info at token issuance
    DB-->>AS: An has orders:write
    AS-->>C: Access token with scope/role at issuance time
    Admin->>DB: 10:04 - revoke An's permission
    C->>API: 10:07 - call API with old token
    API->>API: Verify signature, iss, aud, exp: pass
    Note over API: Stale claim still exists inside token
    API->>DB: Check current permissions (if policy requires)
    DB-->>API: An no longer has orders:write
    API-->>C: Reject write operation
```

Token state and business state are **two things that can change independently**. Some claims are relatively stable attributes; others change constantly. Required freshness must be determined by **the risk level of the decision consuming the claim**, not merely whether the format is JWT or opaque.

## 3. Distinguishing Four Commonly Conflated Checks

| Check | Real Question | Example | Proves Current Permissions? |
|---|---|---|---|
| **Authenticity / integrity** | Was the token genuinely issued by a trusted issuer and untampered? | Valid JWT signature; introspected opaque token | **No** |
| **Time validity** | Has the token reached start time and not yet expired? | `nbf <= now < exp` | **No** |
| **Right place, right type** | Was the token issued for this API and right purpose? | `aud` is Orders API, token is an access token | **No** |
| **Current permissions and state** | Does the subject/client still hold permission for this action on this resource? | `orders:write` not revoked, right tenant | **Potentially yes**, if checked against a sufficiently fresh and trusted source |

The API must pass **all appropriate conditions** before granting access. Verifying a stale claim must never "elevate" privileges.

### 3.1. `iat`, `nbf`, and `exp` Are Not Profile-Sync Clocks

- `iat` (*issued at*) states **when the token was issued**, not when the profile/roles were last synced.
- `nbf` (*not before*) bounds the earliest usable time, not role freshness.
- `exp` (*expiration*) bounds token acceptance time; a token **can be invalidated earlier** or a business claim may already have gone stale before `exp` arrives.
- `auth_time` in OIDC, when present, indicates user authentication time per OIDC definition, **not when all permissions or profile attributes were last checked**.
- `jti`, if present, only identifies the token per profile and **does not automatically** indicate revocation status. Using `jti` in a denylist requires corresponding data and verification logic.

**A token with 30 minutes left before `exp` does not guarantee claims remain accurate for those 30 minutes.** It only sets a time bound on accepting the token under verification rules.

### 3.2. Scope Does Not Mean Always-Current Roles

`scope` typically expresses **the access scope granted to the client/token**, not a live mirror of the entire user permission system. A token with `orders:write` does not automatically authorize editing all orders. The API must still check object permissions, tenant, account status, and business constraints.

If an organization revokes An's permission **after the token was issued**, the `scope` value inside a signed token normally **does not change on its own**. A safe model for APIs requiring current permissions is:

```text
Effective permissions at API
  = permissions within the granted token bounds
  ∩ current permissions/policies applying to subject and resource
```

This is a **mental model**; actual evaluation may rely on a policy engine, RBAC, ABAC, or complex rules. The key is that current permissions can **shrink** compared to what is inside the token, and the API never accepts client-supplied claims to expand permissions.

## 4. Which Claims Easily Become Outdated?

| Claim / Attribute | What Can Change After Issuance? | Risk of Trusting Stale Values | Mitigation |
|---|---|---|---|
| `roles`, `groups` | User added/removed from roles or groups | Retaining admin rights or sensitive actions | Check current permissions for high-risk tasks; invalidation/versioning where appropriate |
| `scope` | Grant policy or grant revoked | Token keeps getting accepted under old scope | Short-lived access tokens, revocation, and/or policy checks depending on immediacy needs |
| `tenant_id`, membership | User leaves tenant or transfers orgs | Cross-tenant access | Verify tenant/resource from authoritative source; separate identifier namespaces |
| `email`, `name`, `picture` | Profile updated | Wrong display; sending contacts to old email | Fetch fresh profile from authoritative API/source when needed; never use email as authz key |
| `account_status` | Account locked, disabled, password reset required | Blocked user continues accessing | Check current account status or revoke tokens/sessions promptly |
| `plan`, `subscription` | Subscription expires / tier changes | Using features no longer entitled | Check current subscription data at execution time |
| `risk_level`, `device_trust` | Risk or device posture changes | Bypassing step-up authentication | Consult risk engine or live signals; step-up policies |
| `iss`, `aud` | Trust policy / resource config changes | Token accepted under wrong issuer/resource | Validate against current trusted configuration; never substitute request data |

Some attributes like `sub` are **stable identifiers within the issuer's context** and suited for linking to current records. However, never equate one `sub` across issuers; the **(`iss`, `sub`)** pair is typically a safer starting point for resolving subjects. With client credentials, an access token may represent a **client/workload**, so checks must apply the right principal type rather than assuming a human user.

## 5. Lifecycle Causing Claims to Go Stale: Timeline Example

Consider a signed JWT access token accepted only by the Orders API with a 15-minute lifetime:

| Time | Event | Access Token State | Current Permission State |
|---|---|---|---|
| 10:00 | AS issues token with `orders:write` | Newly issued, unexpired | Has permission |
| 10:04 | Admin revokes `orders:write` | Bytes of old token **unchanged** | No longer has permission |
| 10:07 | Client sends old token to Orders API | Signature still valid, unexpired | No longer has permission |
| 10:15 | Token reaches `exp` | Expired and must be rejected | No longer has permission |

If the API **only** verifies the JWT locally and pulls permissions from token claims, in this example there can be an **11-minute** window from permission revocation until token expiry. That is the maximum remaining token lifetime **in this hypothetical scenario**; not a general guarantee for every system.

If the client also holds a refresh token and the authorization server still reads from an **old permission source**, newly minted tokens may continue carrying wrong permissions. Thus **short access token lifetimes only bound individual token lifespans**, without guaranteeing subsequent grant decisions reflect updated state.

```mermaid
flowchart TD
    A["Token issued with role = editor"] --> B["Admin revokes role in permission system"]
    B --> C["Client keeps using unexpired access token"]
    C --> D{"Does API check current permissions?"}
    D -- "No" --> E["Risk of honoring stale permission until expiry/blocking"]
    D -- "Yes" --> F{"Does policy source return current write permission?"}
    F -- "Yes" --> G["Proceed to resource checks and allow if valid"]
    F -- "No" --> H["Reject operation"]
```

## 6. JWTs, Opaque Tokens, and Introspection: How Do They Differ in Freshness?

### 6.1. Self-Contained JWTs

An API can verify JWT signatures and claims **locally**, without calling the AS on every request. Benefits include performance and resilience to network outages. Trade-off: tokens can continue being accepted until `exp` if the API **lacks supplemental policy-change or revocation checks**.

A valid JWT signature only proves **the assertion was not altered since signing**. It does not prove the authorization system has remained unchanged since signing.

### 6.2. Opaque Tokens and State Lookups

An opaque access token is typically a string the client/API cannot interpret by itself. The resource server can call **OAuth 2.0 Token Introspection** (RFC 7662) or a trusted lookup mechanism to learn whether the token is `active`, its audience, scope, and other metadata.

Illustrative response:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "employee-123",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read",
  "exp": 1900000900
}
```

**`active: true` does not mean all user attributes, roles, or per-record permissions are up to date.** Results depend on how the AS maintains state, the policy introspection applies, and **caching** at the AS, API gateway, or resource server. If introspection returns stale cached data, opaque tokens can also produce stale decisions.

Conversely, JWTs can also use **denylists/token versions/live permission checks** to reflect changes promptly. Therefore:

> **JWTs are not inherently always staler than opaque tokens; opaque tokens are not inherently always instantly up to date.** Freshness is a property of **verification architecture, data sources, revocation policies, and caching**, not just token format.

### 6.3. When Introspection Is Unavailable

If an API requires introspection/policy checks to grant access and that service fails, the API **must never assume tokens are valid merely to keep traffic flowing**. For sensitive operations, apply **fail closed**: deny when current evidence is lacking. Return an appropriate temporary service error such as `503` rather than falsely claiming the token is definitely invalid with `401 invalid_token`.

Design availability and bounded caching **before** incidents occur; never disable security checks when a dependency fails.

## 7. When Must Fresh Data Be Fetched from an Authoritative Source?

Not every claim requires a database query on **every** request. Classify by **volatility and potential damage if stale**.

| Decision | Example | Typically Appropriate Freshness Need |
|---|---|---|
| Displaying name/avatar in UI | Header "Hello An" | Can temporarily tolerate stale profile data, then refresh |
| Reading low-sensitivity data | Public lists / bounded reads | Short-lived tokens and bounded policy caches may suffice |
| Editing/deleting tenant data | Editing orders, transferring ownership | Check current permissions and record rights per system needs |
| Administrative or financial actions | Refunds, account deletion, raising limits | Strict verification of current permission state and risk at execution time |
| Account lock / incident response | Lost device, leaked token, departing employee | Session/token invalidation mechanisms meeting clear time targets |
| Accessing highly classified data | Health, financial, sensitive internal records | Trusted policy source, tiny cache windows, or live verification when needed |

Distinguish **freshness requirements** from **source trustworthiness**. Even fresh data just sent by the client is **not** a trusted authorization source. Access rights must rest on verified tokens and server-controlled policy/resource sources.

## 8. Designing Authorization Without Relying on Stale Token Claims

A practical approach is letting the access token supply **verifiable context** (issuer, principal, audience, maximum scope, expiration) while making **sensitive decisions against current state** at the API or authorization service.

### 8.1. Separating Token Authentication from Business Authorization

Example request:

```http
PATCH /orders/42 HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json

{"status":"SHIPPED"}
```

Conceptual pseudocode:

```text
function updateOrder(request, orderId):
    token = validateAccessToken(
        request.Authorization,
        trustedIssuer = AUTH_ISSUER,
        expectedAudience = ORDERS_API,
        expectedType = ACCESS_TOKEN
    )
    if token.invalid: reject401("invalid_token")

    # Token only bounds GRANTED scope; does not prove current permissions.
    if not token.scopes.contains("orders:write"):
        reject403("insufficient_scope")

    principal = resolvePrincipal(token.issuer, token.subject, token.client)
    current = policyStore.getCurrentPrincipalState(principal)

    if current.unavailable:
        failClosedWithServiceError()
    if current.disabled or current.revokedSince(token.issuedAt):
        rejectAccess()

    order = ordersRepository.load(orderId)
    if order.notFound:
        reject404()

    if not policyEngine.canWriteOrder(
        principal = principal,
        currentMembership = current.membership,
        currentPermissions = current.permissions,
        order = order
    ):
        reject403("forbidden")

    persistChangeWithAppropriateConcurrencyControls(order, request.body)
    return success()
```

This is **illustrative pseudocode**, not production middleware. Using `revokedSince(token.issuedAt)` is only valid when the revocation timestamp source **is reliably designed with proper clock and sync policies**. Systems can use `tokenVersion` instead. Production checks must also cover `iss`, `aud`, `exp`, `nbf`, signature or introspection, algorithms, token type, and profile bounds.

Crucial point: **both token permissions and current permissions are needed** if policy requires both. Never bypass `scope` just because the database shows broader user rights; likewise never trust a stale `scope` once the database has revoked access.

### 8.2. Checking Current Permissions Alongside the Resource

In multi-tenant systems, authorization can depend on the state **of the object itself**:

- Has the order been transferred to another tenant?
- Is the order locked against edits?
- Have the user's group permissions changed?
- Does the tenant's current contract/subscription still permit this feature?

The API should evaluate these conditions at **decision or write time**. For actions vulnerable to race conditions, database transactions, versioned conditional updates, or database-level policy enforcement may be needed. Checking permissions long before committing changes creates a **time-of-check to time-of-use (TOCTOU)** vulnerability.

### 8.3. Never Take Permissions Directly from the UI

The following sources **must never** be used as sole proof to grant access:

```text
X-Role: admin
?tenantId=other-tenant
{"isAdmin": true}
localStorage.role = "editor"
```

Client-sent data can help **choose display modes or filter requests**, yet the API must verify the token and apply permissions and data state from server-trusted sources.

## 9. Strategies to Reduce Latency When Permissions Change

No single mechanism fits every application. Combine options thoughtfully:

| Strategy | How It Works | Pros | Limitations |
|---|---|---|---|
| **Short-lived access tokens** | `exp` close to issuance time | Bounds how long a stale token can be used | Not instant revocation; new refreshes may still carry old rights if AS is stale |
| **Direct policy check** | API queries permission source at access time | Reflects live source changes | Increases latency/dependencies; must handle outages and races |
| **Introspection / centralized state** | API queries AS for token and metadata | Supports centralized revocation checks | Caches and replication still introduce lag |
| **Token denylist / `jti` revocation** | Resource server checks blocked token list | Blocks specific tokens before `exp` | Needs state store, distribution, and expiry cleanup |
| **`tokenVersion` / security stamp** | AS embeds version; API compares with current version | Invalidates batches of old account/client tokens | **Must query or cache live version**; putting version in JWT alone is useless |
| **Event-driven invalidation** | Permission changes emit events clearing caches/marking sessions | Reduces continuous polling | Delayed, lost, or out-of-order events leave stale windows |
| **Server-side session / BFF** | Backend holds session state and tokens | Easier centralized logout/session control in some architectures | Sessions and policy caches still need invalidation and per-request checks |
| **Step-up authentication** | Requires extra authentication for sensitive actions | Strengthens user assurance in risky contexts | **Does not replace** checking current permissions |

### 9.1. TTLs and "Staleness" Bounds Must Be Explicitly Defined

Suppose:

- Access token lives at most **10 minutes**.
- API permission cache has a **60-second** TTL.
- Revocation events are pushed to nodes, though they can be delayed.

You cannot simply conclude "the stale window is strictly 60 seconds" if caches can repopulate from an unsynced replica or events drop. **Actual staleness window** depends on when the token was issued, when policy updated, cache lifecycles, replication, failures, and exact check paths.

Systems should define a **revocation propagation objective** aligned with risk. If the organization requires cutting admin access nearly instantaneously, a stateless JWT relying solely on a long `exp` is the wrong choice.

### 9.2. Token Version and "Not Valid Before" Timestamps

A common pattern:

```json
{
  "iss": "https://auth.example.com",
  "sub": "employee-123",
  "aud": "https://orders-api.example.com",
  "iat": 1900000000,
  "exp": 1900000600,
  "security_version": 7
}
```

The live database records `security_version = 8` after an account lock or sensitive change. The API can reject token version 7 **if** it checks the version in a live/cached source with reliable synchronization policies.

**Merely adding a `security_version` claim to a JWT without comparing against live state provides zero revocation capability.** When using a `tokens_valid_after` timestamp, account for clocks, timestamp comparisons, and consistency; monotonically increasing versions often avoid clock issues while still requiring state management.

### 9.3. When a Revocation Event Arrives Mid-Request

For financial transactions or permission-changing operations, you may encounter:

1. API checks permissions at time A.
2. Admin revokes permissions at time B.
3. API writes data at time C.

If B occurs between A and C, merely "checking permissions before the request" does not guarantee the decision reflects B. The system must define a clear **linearization point for the authorization decision** and use transactions, locks, versions, or pre-commit re-checks when business rules demand it. Never promise "instant revocation" without a concrete synchronization design proving it.

## 10. OAuth 2.0/OIDC and Each Token Type

### 10.1. Access Tokens

Access tokens grant clients access to a **designated resource server**, governed by `scope`, `aud`, and other constraints. The resource server must validate tokens per profile. If an endpoint demands **current permissions**, it cannot blindly treat permission claims inside the token as fresh.

- JWT access tokens can be verified locally, yet need supplemental mechanisms when permission changes must take effect promptly.
- Opaque access tokens can be introspected, yet you must know whether the AS reflects live state and whether responses are cached.
- With OAuth **client credentials**, tokens can describe **application/workload** permissions; changing client permissions raises the same freshness issues as user permissions.

### 10.2. Refresh Tokens

Refresh tokens are sent to the **authorization server**, never used as access tokens at business APIs. When a client requests a new access token, the AS must run grant/client, policy, constraint, and status checks.

Revoking or rotating refresh tokens restricts continued token minting. However:

- **Revoking a refresh token does not automatically invalidate already-issued access tokens**, especially JWTs verified independently by resource servers.
- A new access token only reflects updated permissions if the AS genuinely **reads/enforces current permission sources** at issuance.
- Refresh token reuse detection must respond safely to suspected theft; correctness of granted permissions still requires separate enforcement.

### 10.3. ID Tokens in OIDC

ID tokens let an **OIDC client** verify an authentication event. They may contain `name`, `email`, or other profile claims depending on scope and issuer. That data is a snapshot from the authentication/issuance flow, **not automatically updated live profile data**.

When an application needs current email for contact, it should fetch it via an authoritative API/profile source under proper authorization and caching rules. Never use ID tokens as API access tokens. Never treat `email_verified` in an old ID token as proof the current email has not changed; its meaning applies to the exact email value and state when the claim was created.

OIDC provides `auth_time` and mechanisms to request fresh authentication (such as `max_age` where applicable). **Re-authenticating identity does not prove business permissions have not been revoked**; those are two distinct checks.

### 10.4. Logout and Session State

Logging out may clear application cookies/sessions or request revoking refresh tokens. That **does not guarantee** all copied bearer access tokens become invalid immediately. Many systems must combine session revocation, short access token TTLs, introspection/denylists, and account status checks.

Sender-constrained tokens like DPoP/mTLS reduce reuse of **just a stolen token value**, yet if the subject's permissions were revoked, a PoP token can still carry stale claims. **PoP does not solve the core stale-claim problem.**

## 11. Caching Claims and Authorization: Controlled Optimization

Caches can appear at:

- Authorization server when aggregating groups/permissions from identity stores.
- Resource server during introspection.
- API gateway when validating tokens or caching authorization decisions.
- Policy engine/permission service when looking up roles, tenants, and ACLs.
- UI when rendering profiles.

A safe cache should codify at least these policy decisions:

| Question | Example Control |
|---|---|
| **What is cached?** | JWKS public keys, introspection results, groups, roles, or allow decisions? |
| **Cache key?** | Issuer, token/session identity, audience, principal, tenant, resource, action, and policy version where applicable |
| **TTL?** | Risk-based, never exceeding token or relevant state validity |
| **Invalidation?** | Token revocation, account lock, role change, tenant transfer, policy change |
| **Network errors?** | Continue using unexpired cache or reject? Explicitly specified by policy |
| **Observability?** | Track hit rate, age, invalidation lag, and failure events |

**Specifically:** Never cache "An may edit *order 42*" and reuse it for **all orders** or another tenant. Cache keys must include full **permission context**, avoiding cross-user/tenant/resource leaks.

Even with a proper cache TTL, an authorization decision can go stale **immediately after** being cached. For sensitive operations, consider point-of-use checks or tighter synchronization designs rather than merely shrinking TTLs.

## 12. Real-World Example: Role Transfer in a Multi-Tenant System

A SaaS system has two tenants: **Alpha** and **Beta**. An used to be an Alpha administrator. A JWT access token issued at 09:00 contains:

```json
{
  "iss": "https://auth.example.com",
  "sub": "employee-123",
  "aud": "https://billing-api.example.com",
  "exp": 1900003600,
  "scope": "invoices:read invoices:approve",
  "tenant_id": "alpha",
  "roles": ["billing-admin"]
}
```

At 09:05, An is removed from tenant Alpha. At 09:07, the client sends:

```http
POST /tenants/alpha/invoices/456/approve HTTP/1.1
Host: billing-api.example.com
Authorization: Bearer <still_unexpired_access_token>
```

A secure API must distinguish:

1. **Valid token?** Check issuer, audience is Billing API, token type, signature/introspection, expiration, and related rules.
2. **Sufficient token scope?** `invoices:approve` is a necessary bound, yet insufficient alone.
3. **Does An currently hold membership/permission in Alpha?** Query the appropriate policy source. If removed, **reject**.
4. **Does invoice 456 genuinely belong to Alpha and sit in an approvable state?** Check live data; never trust client-sent `tenant_id`.
5. **Is the decision consistent at write time?** For sensitive requests, apply transactions/conditional updates or proper anti-race designs.

Checking only `roles` in the JWT allows operations to keep succeeding after An's permissions were revoked. Checking only the database while ignoring `scope` risks letting clients perform operations the token was never authorized for. Both are needed.

For rendering a tenant name in the UI, a few seconds of staleness may be harmless. For approving invoices or exporting Alpha data, freshness is a critical security requirement.

## 13. Security Risks of Trusting Stale Claims

| Design Flaw | Potential Consequence | Mitigation |
|---|---|---|
| Treating valid JWT signature = current permissions | User with revoked role keeps acting | Check current state/permissions when needed |
| Checking only `exp` | Waiting until expiry to cut access | Reasonable TTLs + revocation/denylist/policy checks |
| Treating `scope` as permanent authority | Fails to reflect revoked grants/permissions | Combine token scope with current policy |
| Treating introspection `active=true` = all roles up to date | Misses stale sources/caches | Clarify introspection and cache contracts; check data permissions |
| Changing role in DB without invalidating cache | Prolonged unauthorized access window | Events/versions and monitored propagation targets |
| Taking live roles from request body/header | Client forges privileges | Trust only issuer and server-side policy sources |
| Using email from an old ID token as authorization key | Wrong identity when email changes/recycles | Use stable issuer-scoped subject identifiers |
| Revoking refresh token while old access tokens survive | Continued API calls during an incident | Block access tokens per policy or bound lifetimes |
| Failing open when policy service errors on locked user | Fail open | Reject when mandatory evidence is unavailable |
| Checking permissions once and committing much later | TOCTOU in sensitive transactions | Finalize decision near write time; versions/transactions when needed |
| Treating PoP tokens as "always-current permissions" | Stale permission claims still used from valid device | Separate key proof verification from live authorization checks |

## 14. Testing: Permission Changes While Token Remains Valid

Assume Orders API accepts access tokens with `aud = Orders API` and requires `orders:write` for write endpoints. The cases below use **test tokens** and a controllable policy source in a test environment:

| Test Case | Expected Outcome | What It Proves |
|---|---|---|
| Valid token, right scope, user currently has write rights | **Allow** if object rights also pass | Verification layers work together properly |
| Valid token, right scope; permission revoked post-issuance | **Deny** if endpoint requires current permissions | Stale role/scope is not sole source of truth |
| Valid token, yet `aud` is Payments API | **Deny** | Freshness does not replace audience |
| Expired token, yet policy DB says user has rights | **Deny** | Current permissions do not validate invalid tokens |
| Unexpired token, yet user locked post-issuance | **Deny** per policy | Account state or revocation check works |
| User holds broader rights than token scope | **Deny out-of-scope operations** | Does not exceed granted scope |
| User switches tenants; token retains old `tenant_id` | **Deny old-tenant access** | Current tenant membership enforced |
| Invoice changes owner after token issuance | **Deny if no longer permitted** | Authorization relies on current resource state |
| JWT has `security_version=7`, live state = 8 | **Deny** if version guard enabled | Guard compares against live state |
| Token revoked, yet introspection cache returns `active=true` | **Must not violate freshness policy** | Cache invalidation and TTL meet requirements |
| Policy service temporarily unreachable | **Fail closed** when policy check is mandatory | Outages do not lower verification bar |
| Permission revoked between check and commit | Outcome matches defined transaction policy | Prevents TOCTOU on sensitive operations |
| Valid DPoP proof, yet permissions revoked | **Deny** | Key possession does not prove fresh permissions |

You can add real-world propagation latency tests: update permissions at the primary source, measure until **every** API node begins denying, and compare against security objectives. Tests should cover gateways, replicas, caches, multi-region setups, and delayed events—never conclude from a single node.

## 15. Checklist Before Using Claims in Security Decisions

1. **Specify claim meaning:** under which issuer/profile are `iss`, `sub`, `aud`, `exp`, `scope`, `roles`, and app metadata defined?
2. **Verify the token:** has the resource server checked signature or introspection, issuer, audience, expiration, and token type?
3. **Question freshness:** which claims can change during a token's lifetime, and what is the risk if stale?
4. **Identify the source of truth:** where do current permissions, account status, tenant, and resource rights come from?
5. **Combine boundaries:** if the access token has sufficient `scope`, does the API still check appropriate business permissions?
6. **Design revocation:** must account locking/role changes/logout invalidate access tokens before `exp`? How?
7. **Control caches:** do TTLs, keys, invalidation, versions, and replication meet freshness targets?
8. **Never fail open:** when mandatory policy/introspection is unavailable, does the API fail closed safely?
9. **Protect data:** exclude sensitive claims and tokens from logs; never let clients inject permission claims.
10. **Prevent races:** do critical operations check permissions close to write time with proper concurrency controls?
11. **Test mid-session changes:** did you test user locking, tenant switching, and role/grant revocation while tokens remain valid and across refreshes?
12. **Observe:** can you measure propagation time from revocation to rejection across all services and diagnose cache/replication lag?

**Conclusion:** A claim is an **assertion in a specific context and moment**, not a guarantee that the originating system has remained unchanged. `iat`, `nbf`, and `exp` govern token timing; signatures, `iss`, and `aud` verify trusted provenance and intended recipients; `scope` bounds granted capabilities. For actions depending on **current permissions or live data**, the resource server must also enforce **policy checks, revocation, versioning, introspection, and proper caching**. Distinguishing **"token is still valid"** from **"permissions are still valid"** is what prevents security vulnerabilities caused by stale claims.

## Standards for Further Reading

- **RFC 7519 — JSON Web Token (JWT):** registered claims `iat`, `nbf`, `exp`, `iss`, `sub`, `aud`, and `jti`.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claim models and JWT access token validation at resource servers.
- **RFC 7662 — OAuth 2.0 Token Introspection:** token state and metadata looked up by resource servers.
- **RFC 7009 — OAuth 2.0 Token Revocation:** requesting token revocation at authorization servers and related limits.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access tokens, refresh tokens, and authorization scopes.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting access/refresh tokens and handling OAuth risks.
- **OpenID Connect Core:** ID tokens, `auth_time`, `max_age`, and OIDC authentication semantics.
