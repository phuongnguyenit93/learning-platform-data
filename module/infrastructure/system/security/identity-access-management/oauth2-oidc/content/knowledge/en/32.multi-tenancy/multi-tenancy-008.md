# Controlled Tenant Switching and Account Switching

SaaS applications and enterprise systems frequently serve multiple organizations (tenants). A single user may belong to multiple tenants, hold different roles in each tenant, and use the same account to access separate resources. When a user switches tenants or switches to another account, the application must transition the security context accurately and preserve data boundaries across organizations.

These two operations are not the same:

- **Tenant switching** keeps the same authenticated identity while changing the organization/context in which the user is operating. The server must verify that the user remains a member of the target tenant and holds required permissions.
- **Account switching** changes the principal (the signed-in identity). The application must terminate or isolate the current local session and execute a fresh authentication transaction for the other account.

Merely changing the tenant ID in the URL, header, or UI is not secure tenant switching. Likewise, simply clearing the user's name in the UI is not account switching. Every transition must be validated server-side, update session/token context, and purge cached data belonging to the prior context.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, this lesson guides you through designing controlled tenant switching and account switching—from OIDC authentication, membership checks, and binding tenant to authorization context, to session, token, cache management, and isolation testing. The content applies to web, mobile, APIs, and service-to-service; it does not depend on Java, Spring, or Spring Security.

## Distinguishing Tenant Switch and Account Switch

| Attribute | Tenant Switch | Account Switch |
|---|---|---|
| Principal | Preserves the authenticated subject | Changes subject/principal |
| Issuer | Usually stays the same; may differ if the tenant uses its own OP | May stay the same or change |
| Tenant context | Changes the active tenant | Re-determined from the new account's memberships |
| Membership | Must verify membership and target tenant status | Must load memberships for the new account after authentication |
| Application session | Creates a new context or new session bound to the target tenant | Terminates/isolates the old session and creates a new session |
| Token | May require a new token bound to the new audience/tenant context | Token must belong to the new principal |
| Stale data | Clear caches/state belonging to the prior tenant | Clear caches/state belonging to the prior account and tenant |
| Goal | Work within another organization | Use a different identity |

Example: An signs in with a corporate account and is a member of both Tenant A and Tenant B. Switching from A to B keeps An as the principal; An's permissions are evaluated based on membership in B. If An signs out and signs into a personal account, the principal has changed and the application must establish a new session.

One user might have the same email across two accounts or two issuers. Never use email to decide that two sessions represent the same principal. OIDC identity must be determined by the verified issuer and corresponding subject.

## Identity and Membership Model

In a multi-tenant system, user identity and organizational membership should be separate relationships:

~~~text
Identity:
  issuer = https://identity.example.test/
  subject = sub-opaque-123

Membership:
  identity = (issuer, subject)
  tenant = tenant-a
  status = active
  roles = [billing-reader]

Membership:
  identity = (issuer, subject)
  tenant = tenant-b
  status = active
  roles = [project-editor]
~~~

The example above illustrates one identity holding different memberships per tenant. Roles from Tenant A do not automatically take effect in Tenant B. The server must resolve permissions based on the active tenant's membership and policy.

Identity binding keys should use the verified `(issuer, subject)` pair. A subject is meaningful only within its issuer's scope; never assume a `sub` value is unique across all OPs. If an OP issues pairwise subjects, the same person may have different `sub` values across different clients or sectors.

Memberships require explicit states and lifecycles:

- **active:** the user is currently permitted to participate in the tenant per policy.
- **suspended:** access is temporarily paused; requests must be denied per policy.
- **revoked/removed:** membership has been revoked or deleted.
- **pending/invited:** access is not yet permitted until acceptance and verification workflows complete.

Never infer membership merely because the user knows a tenant ID or can pick that tenant in the UI.

## Secure Tenant Switching Flow

A common flow starts from an authenticated principal and fetches the list of tenants the server confirms the user can access.

1. The user opens the tenant switcher.
2. The backend returns available tenants based on current memberships; this list is not final authorization proof.
3. The user selects the target tenant.
4. The client sends a tenant switch request to the backend using the current session.
5. The backend verifies session, subject, membership, tenant status, and policies at switch time.
6. The backend establishes a new tenant context; it may issue a new session ID or rotate the session ID to prevent session fixation/context confusion.
7. The backend invalidates state/caches belonging to the previous tenant and returns the switch result.
8. Subsequent requests are checked against the new tenant context on every endpoint.

~~~mermaid
sequenceDiagram
    participant U as User
    participant App as Application
    participant API as Backend
    participant DB as Identity/Membership store
    U->>App: Select Tenant B
    App->>API: POST /session/tenant
    API->>API: Verify session and subject
    API->>DB: Check membership in Tenant B
    DB-->>API: Active membership and current permissions
    API->>API: Create new tenant context, rotate session ID
    API-->>App: Tenant context B accepted
    App->>API: Business request in Tenant B
    API->>API: Verify tenant context and policy
    API-->>App: Response belonging to Tenant B
~~~

The backend must verify membership on every tenant switch. If membership is revoked between loading the list and selecting the tenant, the switch request must be denied. The UI tenant list can be stale; the final decision always belongs to the server.

## Do Not Trust Client-Selected Tenant IDs

Clients can send a tenant ID in the URL, path, header, or body to indicate the desired resource/context. That value is solely a **selector** for the server to identify the request; it does not prove the user has access rights to the tenant.

Example request:

~~~http
POST /api/session/tenant
Content-Type: application/json
Cookie: app_session=<opaque-session>

{
  "tenant_id": "tenant-b"
}
~~~

The backend must verify:

- The current session is valid and unrevoked.
- The principal in the session was established from a trusted authentication result.
- The principal holds an active membership in `tenant-b`.
- The tenant is active and not locked by policy.
- Roles/permissions in `tenant-b` allow using the required application or feature.
- Switching tenants does not violate policies such as region restrictions, contracts, or step-up requirements.

Never verify merely that the tenant ID exists. Never accept a tenant context from a header like `X-Tenant-ID` unless that header is verified and bound to the session by the backend. If a gateway injects an internal header, the gateway must strip same-named headers sent by the caller and transmit only verified values over a trusted channel.

A tenant ID in the URL can assist routing or object selection, yet every read/write operation must still check membership and permissions on the specific resource. This is how you prevent IDOR and cross-tenant access.

## Binding Tenant Context to Sessions

Application sessions must explicitly represent the principal and active tenant. A session record might store references:

~~~json
{
  "session_id": "opaque-session-reference",
  "issuer": "https://identity.example.test/",
  "subject": "sub-opaque-123",
  "active_tenant_id": "tenant-b",
  "membership_version": 42,
  "created_at": "2026-12-04T10:00:00Z"
}
~~~

This is illustrative data. It is unnecessary to store all claims inside the session; store only necessary references and state. The backend must protect the session store and prevent clients from tampering with `active_tenant_id` or `membership_version`.

When switching tenants:

- Verify the new membership from an authoritative source.
- Update the tenant context in an atomic operation.
- Rotate the session ID or create a new session context per the session model.
- Clear caches, state, and temporary data belonging to the old tenant.
- Guard in-flight requests so results from the old tenant are not written into the new context.
- Record an audit event with principal, old tenant, new tenant, timestamp, and outcome; never log tokens.

If the application uses session cookies, cookies should contain an opaque session identifier with appropriate `Secure`, `HttpOnly`, and `SameSite` attributes. Avoid embedding full tenant memberships or access tokens inside self-managed cookies without a clear need and corresponding protection design.

## Binding Tenant to Access Tokens

In some architectures, access tokens carry a tenant claim or are issued specifically per tenant/resource. Claims like `tenant_id` are profile/provider-specific claims, not a universal guarantee that every OAuth/OIDC token carries a tenant context.

If a token carries tenant context, the resource server must verify:

1. Token signature or status per the exact token profile.
2. Issuer and audience targeting the API itself.
3. Expiration, token type, and mandatory claims.
4. That the tenant claim was issued by a trusted issuer and has a valid structure.
5. That the subject has membership/permissions in that tenant per current policy.
6. That the accessed resource's tenant matches the verified tenant context.

Never trust a client-added `tenant_id` in a request to override claims in the token. If a token was issued for Tenant A, never allow using that token to request Tenant B simply by changing a header or path.

### Per-Tenant Tokens vs. Multi-Tenant Tokens

Two common implementation models:

| Model | Characteristics | What Must Be Controlled |
|---|---|---|
| Single-tenant bound token | Token carries a specific audience/resource or tenant context | Switching tenants may require fresh authorization/token exchange; never reuse the old token |
| Multi-tenant token | Token represents a client/subject authorized across multiple tenants | Resource server must check membership and policy on every request; token scope must not be interpreted as global rights |

Single-tenant bound tokens are usually easier to scope-control. Multi-tenant tokens can be convenient, yet increase risk if a resource server relies on a broad claim or fails to check each object's tenant.

Never add a tenant ID to a token on the client side. Only an authorization server or trusted token-issuing component may mint security-meaningful claims.

## Does Switching Tenants Require a New Token?

This depends on how tokens are designed:

- If the access token is issued for a shared API and authorization is decided via server-side membership per request, you may keep the current token while updating the session's tenant context, if policy allows.
- If the token binds a specific tenant in its audience, scopes, or claims, switching tenants typically requires a new token with the right context.
- If the authorization server supports Token Exchange, the backend can exchange the current token for one targeting the new resource/tenant, provided policy allows and new permissions do not exceed original rights.
- If the provider uses tenant-specific issuers or grants, a new authorization flow may be required per provider configuration.

Never use a refresh token bound to Tenant A to silently request a token for Tenant B unless the authorization server explicitly grants that authority. Refresh tokens typically inherit the original grant and boundaries; they are not an arbitrary mechanism for switching tenants or escalating scopes.

When obtaining a new token, perform it on the backend or client according to application type with appropriate credential protection. Handle old tokens per policy; do not discard tokens before determining how to complete the switch transaction and revocation.

## Controlled Account Switching

Account switching means changing the principal—for example, a user signed in with a corporate account wants to switch to a personal account. This requires creating a new authentication transaction, verifying the OIDC result, and replacing the entire session/token context of the old account.

A workflow may include:

1. User selects "Switch account".
2. Application blocks new business requests and marks the current session as terminating.
3. Destroy the local session or create an isolated session space to avoid mixing two accounts' data.
4. Clear token caches and temporary state tied to the old principal; revoke tokens if the user chooses to disconnect and the provider supports it.
5. Initiate a fresh Authorization Code Flow with fresh `state`, `nonce`, and PKCE.
6. If requesting the OP to display account selection, use `prompt=select_account` per OIDC and OP support.
7. Verify issuer, signature, audience, `nonce`, expiration, and required claims of the new ID token.
8. Establish the new principal/session and load memberships from an authoritative source.
9. Never carry over tenant context, roles, tokens, or caches from the old account to the new account.

~~~mermaid
flowchart TD
    A[User selects switch account] --> B[Block new requests]
    B --> C[Terminate or isolate old session]
    C --> D[Clear old token cache and state]
    D --> E[Fresh Authorization Code Flow]
    E --> F[Verify ID token and issuer]
    F --> G[Load memberships for new principal]
    G --> H[Create new session and tenant context]
    H --> I[Allow requests under new principal]
~~~

### Role of `prompt` in OIDC

OIDC defines `prompt` values such as:

- **`select_account`:** asks the OP to prompt the user to choose an account.
- **`login`:** asks the OP to perform re-authentication.
- **`consent`:** asks the OP to display the consent step per rules.
- **`none`:** requests non-interactive processing; if interaction is needed, the OP returns an appropriate error.

`prompt=select_account` helps request account selection, yet not every OP provides the same UX or displays the same set of accounts. It does not replace ID token verification and does not guarantee the chosen account holds membership in the desired tenant.

`prompt=login` requests re-authentication, yet does not necessarily force the user to choose a different account. If the product requires switching accounts, explicit account selection and verification of the new principal are needed.

Never use `prompt=none` as a way to force account switching. If the OP holds an SSO session and returns the same subject, the client must handle it per transaction and policy rather than interpreting it as a different account.

## When Each Tenant Uses Its Own Identity Provider

Some systems let each tenant connect its own OP/IdP. In that case, tenant selection can lead to selecting a different issuer. This requires strict controls to prevent issuer mix-up or signing into the wrong organization.

Principles:

- Maintain an allowed issuer list per tenant from trusted administrative configuration.
- Never take an arbitrary issuer URL from a query parameter to automatically discover and trust it.
- Bind the authorization transaction to the selected issuer, client, redirect URI, `state`, `nonce`, and PKCE.
- Verify that `iss` in the ID token matches the issuer selected for the transaction exactly.
- Fetch JWKS and metadata from trusted sources per registered issuer; never use keys from another issuer.
- If the authorization response supports issuer identification per RFC 9207, verify that the response issuer matches the initiated transaction.
- Scope subjects to their issuer; never merge accounts across issuers merely because emails match.
- Check the subject's membership in the tenant after authentication succeeds.

If a user switches to a tenant that uses a different IdP, the application must initiate a fresh authorization transaction against that tenant's configured issuer. Never reuse callbacks or `state` from the prior transaction.

## Managing Tokens and Refresh During Tenant or Account Switching

Token caches must be keyed to the exact principal, issuer, client, audience/resource, and tenant context when tokens are tenant-bound. Never use a generic cache key based solely on client ID or username.

A cache key may combine these components:

~~~text
issuer | subject | client_id | audience | tenant_context | grant_id
~~~

This is a design suggestion, not a mandatory format. Caches must protect stored data and enforce appropriate TTLs.

When switching tenants:

- Check whether the current token is bound to a specific tenant.
- If a new token is needed, obtain it under a valid grant/policy.
- Never use an old refresh token to expand permissions beyond its grant.
- Clear cached tokens or data no longer valid for the new tenant.
- Prevent in-flight requests from using stale tokens or tenant contexts after the switch.

When switching accounts:

- Completely separate token caches of the old and new principals.
- Never allow the old account's refresh token to mint tokens inside the new account's session.
- Cancel background tasks or jobs tied to the old principal per policy.
- Revoke old grants/tokens if the goal is disconnection or credential incident response.
- Never log tokens in audit trails to prove an account switch occurred.

## Data and Cache Isolation Across Tenants

Multi-tenant bugs often occur not during login, but in caches, data queries, temporary files, and background tasks. Every layer must preserve the verified tenant context:

| Component | Risk | Control |
|---|---|---|
| Database | Query omits tenant predicate | Enforce tenant predicates in policies/queries; consider row-level security where suitable |
| Cache | Shared key between Tenant A and B | Include tenant and subject/resource in cache keys |
| Object storage | URL/file reference skips tenant check | Verify ownership and permissions before issuing URLs or downloading files |
| Search index | Missing tenant filter | Apply tenant filters server-side; never trust client-supplied filters |
| Message queue | Event lacks tenant context or is tampered with | Attach verified tenant ID to event metadata and validate in consumers |
| Background job | Job uses context from a prior request | Pass tenant context explicitly and re-verify upon execution |
| Session/UI state | Old tenant data remains displayed after switch | Reset state, query caches, and subscriptions per tenant |
| CDN/report/export | Exported files or reports shared wrongly | Bind owner/tenant, expiration, and check permissions on access |

Do not rely solely on a client-sent tenant ID in queries. The backend must read tenant context from a verified session/token and verify the resource belongs to that tenant. In multi-worker systems, context must be passed explicitly in messages/jobs rather than relying on global variables or leftover thread state.

## Handling Membership Revoked Mid-Session

Membership can change while a user is signed in—for example, an administrator removes the user from Tenant A or suspends the tenant. Active sessions and already-issued access tokens may hold stale information.

Depending on sensitivity, systems can:

- Check membership/policy on every sensitive request.
- Use a `membership_version` or tenant policy version to detect stale state.
- Use introspection or grant/session status checks when rapid revocation is needed.
- Emit update events to invalidate caches/sessions across nodes.
- Use short access token TTLs to limit how long stale claims survive.
- Block requests immediately when a tenant is suspended or membership is revoked per policy.

Self-contained JWTs do not automatically know that membership was just revoked. If a resource server checks only signature and `exp`, old tokens may continue being accepted until expiration. For sensitive data or transactions, server-side current-state checks are required.

## Protecting Tenant Switch and Account Switch Operations

Endpoints for switching tenants and switching accounts modify the security context, so they must be protected:

- Use `POST` or an appropriate state-changing method; never switch tenants via `GET`, which can be triggered from external pages.
- Enforce CSRF protection when sessions rely on cookies.
- Validate `Origin`/`Referer` per policy and use CSRF tokens where needed.
- Bind the operation to the current session and prevent request replay where required.
- Rotate session IDs when the security context changes.
- Prevent open redirects after callbacks or logout.
- Never place access tokens, refresh tokens, or ID tokens in URLs.
- Audit tenant switches and account switches with outcome and reason; never log credentials.
- Clearly display the active tenant/account so users remain aware of their context.

On mobile, account switching must wipe tokens and state belonging to the previous account from app storage, and handle system browser SSO sessions according to UX and policy. Deleting tokens inside the app does not automatically terminate shared browser SSO sessions.

## Example: Project Management Platform

A user has an account at one OP and is a member of two tenants:

- Tenant Alpha: role `project-viewer`.
- Tenant Beta: role `project-editor`.

When the user signs in, the application verifies the ID token and uses `issuer+sub` to look up memberships. The user selects Tenant Beta. The backend verifies active membership, creates Tenant Beta context, and rotates the session ID. Subsequent read/write requests must be evaluated against `project-editor` permissions in Beta.

If the user edits the URL to Tenant Alpha, the server must not continue using Beta's `project-editor` role. The backend checks the current tenant context and requires a valid tenant switch; after switching, permissions load from Alpha's membership. If Alpha's membership has been revoked, the switch request must be denied.

When the user chooses to switch to another account, the application terminates the current session, clears token caches, and starts a new OIDC flow. After verifying the new principal, the backend loads the new memberships. No roles, caches, refresh tokens, or tenant contexts from the old account are carried into the new session.

## Common Mistakes

- Treating tenant switching and account switching as the same operation.
- Trusting client-sent tenant IDs without checking membership.
- Checking only that a tenant exists without checking subject status and permissions.
- Reusing roles from the old tenant after switching to a new tenant.
- Using email as a unique identifier across issuers.
- Allowing a tenant ID in a header to override the verified tenant context.
- Reusing a Tenant A-bound access token for Tenant B's APIs/resources.
- Using an old refresh token to expand tenant or scope permissions autonomously.
- Failing to rotate the session ID when security context changes.
- Retaining caches, query state, or temporary files from the prior tenant after switching.
- Failing to verify the issuer when each tenant has its own IdP.
- Assuming `prompt=login` always allows picking a different account.
- Assuming `prompt=select_account` guarantees the selected account holds membership in the tenant.
- Failing to handle revoked memberships while sessions or JWTs remain unexpired.
- Testing only successful tenant switches without testing cross-tenant access.

## Implementation Checklist

- [ ] Separate tenant switch and account switch in both UX and APIs.
- [ ] Use verified `issuer+sub` to identify the principal.
- [ ] Store memberships separately per principal and tenant; roles do not carry over across tenants.
- [ ] Generate tenant lists from server data; re-verify upon user selection.
- [ ] Never trust tenant IDs in URLs/headers/bodies as authorization proof.
- [ ] Bind the active tenant to server-controlled session or token context.
- [ ] Rotate session IDs and clear caches/state when security context changes.
- [ ] Verify audience and tenant binding of access tokens at resource servers.
- [ ] Obtain new tokens or perform token exchange when policy/provider requires tenant-specific tokens.
- [ ] Never use refresh tokens to escalate permissions beyond the grant.
- [ ] For per-tenant IdPs, use an issuer allowlist and bind transactions to the chosen issuer.
- [ ] Use `prompt=select_account` when asking the OP to show account selection; still verify the new principal.
- [ ] Isolate caches, databases, object storage, search, queues, and background jobs per tenant.
- [ ] Detect membership/tenant policy changes and invalidate stale state.
- [ ] Protect switch endpoints against CSRF, replay, and open redirects.
- [ ] Audit tenant switches/account switches without logging tokens or unnecessary sensitive claims.
- [ ] Run negative tests to ensure other tenants' data cannot be accessed.

## Self-Check

1. How does a tenant switch differ from an account switch in terms of principal and security context?
2. Why is a client-sent tenant ID only a selector rather than proof of access rights?
3. Why must identity be separated from membership in a multi-tenant model?
4. When an access token is bound to Tenant A, what must happen if the client sends a request for Tenant B?
5. When does switching tenants require a new access token or token exchange?
6. How do `prompt=select_account` and `prompt=login` differ?
7. If each tenant uses its own OP, how must issuers and authorization transactions be controlled?
8. Why must caches/query state be cleared when switching tenants or accounts?
9. How do you handle a revoked membership while an old JWT remains unexpired?
10. Which layers besides the database require tenant isolation?

Learners master this lesson when they can design separate tenant switch and account switch workflows, verify membership server-side, bind tenant properly to sessions/tokens, isolate caches and data, and prevent privileges or credentials from an old context from being used after switching.
