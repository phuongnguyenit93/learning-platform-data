# Tenant Deactivation

In a multi-tenant system, each tenant represents a customer or organization boundary with its own data, users, configurations, and access rights. **Tenant deactivation** is the process of transitioning a tenant into a state where it is no longer permitted to use the service. Once a tenant is deactivated, the system must prevent creating new sessions, issuing new tokens, and continuing to use old tokens to access that tenant's resources.

This is an application tenant lifecycle and authorization policy decision. OAuth 2.0, JWT, and OpenID Connect provide token, introspection, and revocation mechanisms that can implement it, but they do not define a standard claim or endpoint named `tenant_deactivation`. Therefore, the system must explicitly define tenant states, scope of impact, and how every component enforces that decision.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this topic connects the token lifecycle with the trust model and authorization: a token proves that an authorization grant occurred in the past, whereas the current tenant status decides whether that authorization remains usable.

## 1. What Is Tenant Deactivation?

Tenant deactivation is the act of stopping a tenant from accessing part or all of the platform under operational policy. Reasons may include customer contract termination, terms-of-service violations, security requests, breach detection, billing delinquency, or an administrator's suspension decision.

A single tenant can have multiple users, OAuth client applications, API keys, service accounts, and background processes. Consequently, deactivating a tenant must apply across every access path associated with that tenant, rather than merely hiding the tenant from the UI or locking a single user account.

For example, Company A uses a SaaS platform with tenant ID `tenant-a`. User Alice may belong to both `tenant-a` and `tenant-b`. When `tenant-a` is deactivated, Alice can no longer call APIs in the `tenant-a` context. If Alice's account and her membership in `tenant-b` remain valid, she can still work in `tenant-b`.

This requires the system to distinguish three concepts:

- **User identity:** the user's identity at the platform or identity provider level.
- **Tenant membership:** the relationship between a user and a tenant, including role, status, and permissions within that tenant.
- **Tenant status:** the operational status of the tenant itself, applying to all principals and applications operating within that tenant.

A valid user does not mean every tenant the user has joined is still active. Conversely, an active tenant does not mean every user or service account within it is permitted to access resources.

## 2. Distinguishing Deactivation, Suspension, and Deletion

Lifecycle states need crisp definitions so services do not interpret them inconsistently. A commonly used model:

| Status | Meaning | Access Rights |
|---|---|---|
| `ACTIVE` | Tenant is operating normally. | Allows login, token issuance, and API calls if the principal has permission. |
| `SUSPENDED` | Tenant is temporarily suspended, e.g., due to risk or operational decision. | Denies normal access; only authorized administrative workflows may operate. |
| `DEACTIVATING` | Deactivation workflow in progress, revoking credentials and stopping tasks. | Denies new requests; cleanup processes are running. |
| `INACTIVE` | Tenant has been completely deactivated. | No tokens issued and no access to tenant resources permitted. |
| `DELETION_PENDING` | Scheduled for data deletion after a retention period or legal review. | Tenant cannot operate; data is retained per retention policy. |
| `DELETED` | Tenant data has been deleted or disposed of per policy. | Tenant no longer exists for use; recovery requires a separate process if still possible. |

`SUSPENDED` and `INACTIVE` may both block customer access, yet they differ in intent and recovery procedures. `DEACTIVATING` denotes a transitional state so the system can track revocation work. `DELETED` is a data lifecycle state and should not be used merely as another flag for locking login.

Data should not be deleted immediately when an administrator clicks deactivate. Retaining, exporting, masking, archiving, or deleting data must follow contracts, retention windows, legal requirements, and a dedicated offboarding workflow.

### State Transition Model

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> SUSPENDED: Suspend
    SUSPENDED --> ACTIVE: Controlled restoration
    ACTIVE --> DEACTIVATING: Start deactivation
    SUSPENDED --> DEACTIVATING: Terminate tenant
    DEACTIVATING --> INACTIVE: Revocation and access stop complete
    INACTIVE --> ACTIVE: Approved reactivation
    INACTIVE --> DELETION_PENDING: Start retention period
    DELETION_PENDING --> DELETED: Delete per policy
```

State transitions must be controlled by an authoritative service or workflow. Do not let individual microservices mutate tenant status in their own databases without a unified source of truth.

## 3. Access Paths That Must Be Affected

A tenant is typically accessed through many types of principals and credentials. When deactivating a tenant, inventory all related access paths:

| Access Path | Action on Tenant Deactivation |
|---|---|
| User login | Do not create sessions or tokens with that tenant context. |
| Existing access tokens | Reject tokens once the tenant is no longer active, even if the JWT signature is still valid. |
| Refresh tokens | Revoke or mark ineligible to obtain new access tokens. |
| Token Exchange | Deny exchange if the subject, actor, or tenant context belongs to a deactivated tenant. |
| Opaque tokens | Introspection must reflect that the token is no longer active per policy. |
| API keys | Disable keys belonging to the tenant and reject authentication with them. |
| Client credentials/service accounts | Stop issuing tokens and block existing tokens for workloads belonging to the tenant. |
| Session cookies | Destroy server-side sessions or validate session/tenant status on every request. |
| Background jobs | Stop scheduling new jobs and check tenant status before executing queued jobs. |
| Webhooks or integrations | Stop outbound event delivery and reject callbacks per tenant policy. |

Locking only the login page is insufficient. A service may keep accepting previously issued access tokens; a worker may continue processing messages already sitting in a queue; an old API key may still authenticate successfully if status checks are missing.

## 4. An Unexpired Token Does Not Mean the Tenant Is Still Accessible

Access tokens usually have a finite lifetime. With JWTs, the resource server verifies the signature, issuer, audience, validity timestamps, and the `exp` claim. If the token has not reached `exp`, it will pass expiration checks. However, the tenant may have been deactivated after the token was issued.

Example:

1. At 09:00, the authorization server issues a JWT access token for `tenant-a`, expiring at 10:00.
2. At 09:15, an administrator deactivates `tenant-a`.
3. At 09:20, the client sends the old JWT to the Inventory API.

The JWT signature is still valid and `exp` is still in the future. If the Inventory API only checks the signature and `exp`, it may continue granting access for the remaining 40 minutes. This creates a window where tenant status has changed while authorization decisions remain stale.

Therefore, authorization must combine two questions:

- Was the token validly issued and is it still within its lifetime?
- Are the tenant and associated membership still permitted to operate at request time?

A token is proof of a past grant. It does not prove on its own that the tenant remains active in the present.

## 5. Designing Tenant Claims in Tokens

Access tokens for tenant operations generally need to carry a tenant context. Illustrative JWT example:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://inventory.example.com",
  "iat": 1795431000,
  "exp": 1795431900,
  "jti": "at-7f2c91",
  "scope": "inventory.read",
  "tenant_id": "tenant-a",
  "tenant_authz_version": 12,
  "membership_id": "membership-456",
  "membership_version": 4
}
```

These are examples of custom claims. `tenant_id`, `tenant_authz_version`, `membership_id`, and `membership_version` are not universally required claim names in OAuth 2.0 or JWT. The system must agree on names, data types, and semantics between the authorization server and resource servers.

Key principles:

- Tenant context must be resolved by a trusted component and signed in the token by the issuer.
- Never take a tenant ID from the request body, query string, or client-set header and treat it as authorization proof.
- Match the token's tenant against the tenant requested by the endpoint or resource.
- Check the principal's membership and permissions within the tenant, not just that `tenant_id` exists.
- Do not place sensitive information or unnecessary personal data inside tokens.
- Issue a token for a specific tenant context only when both the client and user are authorized for that context.

If a user belongs to multiple tenants, the client must select a tenant context through a server-controlled flow. The authorization server verifies the user's membership in the chosen tenant before issuing the token. Avoid issuing a generic access token containing hundreds of tenants and leaving it to the resource server to sort out permissions.

## 6. Techniques for Invalidating Old Tokens

No single mechanism fits every system. Choose based on token type, data sensitivity, revocation requirements, and acceptable latency.

### 6.1. Online Tenant Status Check

The resource server checks tenant status from an authorization service or tenant security service during authorization. If the tenant is no longer `ACTIVE`, the request is denied even if the JWT is unexpired.

```text
request = receive_api_request()
token = validate_signature_issuer_audience_and_exp(request)

tenant = tenant_security_service.get_status(token.tenant_id)
if tenant.status != ACTIVE:
    deny_request()

membership = membership_service.get(token.membership_id)
if membership.status != ACTIVE:
    deny_request()

authorize_scope_and_resource(token, request)
allow_request()
```

The advantage is that status changes take effect quickly. In return, it adds a network dependency and read load to the request path. Define timeouts, retries, and behavior when the tenant check service is unreachable. For sensitive operations, usually fail closed: if you cannot verify the tenant is still active, do not allow the operation.

Never let a connection failure to the tenant service default to `ACTIVE`. Unknown status is not an allowed status.

### 6.2. Opaque Tokens and Introspection

Opaque tokens do not carry a JWT payload that the resource server can verify locally. The resource server calls the authorization server's introspection endpoint per RFC 7662 to check token status. The authorization server can combine token, tenant, and membership states to return `active: false` when a tenant is deactivated.

Illustrative response example:

```json
{
  "active": false
}
```

If the tenant is active and the token is valid, introspection can also return `sub`, `client_id`, `scope`, `aud`, `exp`, and tenant context per the system contract. The resource server must deny when `active` is `false`.

Centralized introspection simplifies revocation, though caching responses can allow stale state to persist. If a cache serves `active: true` for 60 seconds, tenant deactivation may not take effect across all resource servers immediately. Cache TTL must align with revocation requirements.

### 6.3. Tenant Authorization Version

One JWT approach is adding a tenant security version claim, such as `tenant_authz_version`.

- When issuing a token, the authorization server writes the tenant's current version into the claim.
- When a tenant is deactivated or a security event requires revoking tokens, the system increments the tenant version.
- The resource server compares the version in the token against the current version fetched from a trusted state store.
- If the two values differ, the resource server rejects the token.

Example:

```text
Issued token:   tenant_authz_version = 12
Current tenant: tenant_authz_version = 13
Result:         reject old token
```

Tenant versioning invalidates many tokens in bulk without storing every individual `jti`. You can also include `membership_version` to revoke one user's permissions within a tenant without affecting other users.

A version claim does nothing unless the resource server checks it against a current state source. If the resource server only reads the version inside the JWT, the old token validates itself. You need a cache with invalidation or a live read; update events must reach all request-handling instances.

When reactivating a tenant, never decrement the version back to an old value. Continue incrementing the version so pre-deactivation tokens cannot become valid again.

### 6.4. Short-Lived JWTs

If resource servers validate JWTs completely offline, one option is short access token TTLs. When a tenant is deactivated, the authorization server stops issuing tokens and refresh tokens; previously issued tokens expire naturally after a bounded time.

This narrows the risk window rather than providing instant revocation. If a token lives for 10 minutes, the system may still accept old tokens for up to nearly 10 minutes after deactivation, depending on issuance time and clock skew.

Short TTLs also increase token issuance frequency and load on the authorization server. Balance performance, user experience, and revocation requirements. For administrative operations or high-risk data, combine this with online tenant status checks or revocation mechanisms.

### 6.5. Denylist by `jti`

JWTs can carry a `jti` to identify individual tokens. To revoke a specific token, add its `jti` to a denylist until the token expires. The resource server checks the denylist before allowing requests.

A denylist is useful when only a handful of tokens need revocation, whereas revoking all tokens for a tenant can produce a large number of entries. Denylists can be combined with tenant versioning for tiered scoping: versions for whole tenants or memberships, denylists for per-token exceptions.

## 7. Revoking Refresh Tokens and Blocking New Issuance

Invalidating current access tokens is insufficient if old refresh tokens can still obtain new access tokens immediately afterward. Therefore, deactivation workflows must handle refresh tokens and authorization grants associated with the tenant.

Steps typically required:

1. Stop creating new authorization grants for the tenant.
2. Mark associated refresh tokens, token families, or grants as revoked per the authorization server's storage model.
3. Reject refresh requests if the tenant is no longer `ACTIVE`, even if the refresh token has not expired.
4. With refresh token rotation, revoke the entire token family upon detecting reuse per security policy.
5. Reject token exchanges using a subject token or actor token bound to the deactivated tenant.
6. Record revocation results and handle existing access tokens via introspection, versioning, denylist, or TTL.

RFC 7009 defines the OAuth 2.0 Token Revocation Endpoint. Revocation endpoints let clients request token revocation; the authorization server also needs internal policies to revoke grants and related tokens. Do not assume resource servers will automatically learn a token was revoked if they only validate JWTs offline.

Example condition at the authorization server:

```text
function refresh(refreshToken):
    grant = loadGrant(refreshToken.grantId)
    tenant = loadTenant(grant.tenantId)

    if tenant.status != ACTIVE:
        revokeTokenFamily(grant.id)
        reject("tenant_inactive")

    if grant.status != ACTIVE or refreshToken.revoked:
        reject("invalid_grant")

    verifyClientAndRotation(refreshToken)
    return issueAccessToken(grant)
```

Checking tenant status must happen on every refresh. Checking only at initial login turns refresh tokens into a bypass around deactivation.

## 8. Preventing Token Exchange from Re-Minting Access for a Disabled Tenant

In service-to-service architectures, a gateway or backend may use Token Exchange to obtain a token for another resource server. When a tenant is deactivated, the authorization server must verify the tenant context on every exchange.

Verification flow should include:

- Verify signatures or introspection of `subject_token` and `actor_token` (if present).
- Resolve the tenant context from claims signed by a trusted issuer or server-stored grants.
- Check that the tenant is `ACTIVE`.
- Check membership or delegation relationships for the subject and actor.
- Verify the client is permitted to exchange tokens for the target audience/resource.
- Issue only necessary scopes and attach the exact tenant context to the new token.

Never check only that `subject_token` is unexpired before issuing a new token. A cryptographically valid subject token can still belong to a deactivated tenant.

If the actor is a platform-level service account with multi-tenant access, policy must clearly state whether the actor is permitted to operate in a disabled tenant. Platform administrative privileges must be special, scoped, approved, and separately audited; never infer them implicitly just because the actor is a service account.

## 9. Enforcing Tenant Status at the Resource Server

The resource server is the final boundary protecting data and business actions. Every request must be bound to an explicit tenant context.

A typical verification order:

1. Verify credentials: JWT signature or opaque token status.
2. Verify `iss`, `aud`, timestamps, and token type per agreed profile.
3. Determine the tenant from a trusted claim or mapping.
4. Match the tenant context against the accessed resource's tenant.
5. Check current tenant status and membership.
6. Check scope, role, and policy for the specific action.
7. Only then read or modify tenant data.

Never load tenant data first and check tenant status afterward. For write operations, status verification and execution need consistent semantics so the tenant cannot be deactivated mid-flight between the two steps. Depending on architecture, use transactions, version checks, or short-lived authorization decisions.

Pseudocode example:

```text
function authorizeTenantRequest(request, token):
    verifyToken(token)

    requestedTenant = resolveTenantFromResource(request)
    if token.tenant_id != requestedTenant.id:
        deny("tenant_context_mismatch")

    state = tenantStateCache.get(requestedTenant.id)
    if state is missing or state.isStale:
        state = tenantSecurityService.fetch(requestedTenant.id)

    if state.status != ACTIVE:
        deny("tenant_inactive")

    if token.tenant_authz_version != state.authzVersion:
        deny("tenant_authorization_changed")

    verifyMembershipAndScope(token, request)
    allow()
```

This is illustrative logic. The system must handle cache or tenant security service failures using a fail-closed policy matched to sensitivity. Never skip tenant status checks simply because a dependency temporarily fails to respond.

## 10. Caching and Propagating Deactivation State

Tenant status is often cached to reduce queries to databases or authorization services. Caching improves performance, yet can cause some instances to keep seeing an old `ACTIVE` status.

A common architecture includes:

1. The tenant service writes the new status and increments `authz_version` inside a transaction.
2. After commit, it emits a `TenantDeactivated` or `TenantAuthorizationChanged` event.
3. The authorization server revokes grants/refresh tokens and stops issuing tokens.
4. Resource servers receive the event and clear caches or update versions.
5. Workers and schedulers receive the event to halt tenant jobs.
6. Components periodically reconcile state to recover from dropped events.

```mermaid
sequenceDiagram
    participant Admin as Admin Console
    participant TS as Tenant Service
    participant Bus as Event Bus
    participant AS as Authorization Server
    participant RS as Resource Servers
    participant W as Background Workers

    Admin->>TS: Deactivate tenant-a
    TS->>TS: Set DEACTIVATING, increment authz_version
    TS-->>Admin: State committed
    TS->>Bus: TenantAuthorizationChanged
    Bus-->>AS: TenantAuthorizationChanged
    AS->>AS: Block login, refresh and token exchange
    AS->>AS: Revoke tenant grants and refresh token families
    Bus-->>RS: TenantAuthorizationChanged
    RS->>RS: Invalidate tenant cache and reject old version
    Bus-->>W: TenantAuthorizationChanged
    W->>W: Stop or cancel tenant jobs
    TS->>TS: Mark INACTIVE after required steps
```

Events should include `tenant_id`, `event_id`, `occurred_at`, `authz_version`, change type, and correlation ID. Never include access tokens, refresh tokens, or secrets in event payloads.

Event buses typically provide at-least-once delivery, so consumers must be idempotent. Receiving the same `event_id` again must not corrupt state or re-enable the tenant. A transactional outbox can ensure tenant state changes and events are recorded consistently.

Shorter cache TTLs bound staleness, though they do not replace invalidation. Measure the time from when the tenant service commits until every resource server enforces the new version. For sensitive operations, require live checks instead of waiting for cache expiration.

## 11. Handling In-Flight Requests and Jobs

Deactivation can occur while a request or job is already underway. Policy must define what constitutes a blocking boundary:

- **New requests:** reject immediately once the new status takes effect.
- **In-flight requests:** may complete if already past the authorization checkpoint, or be canceled if long-running and able to re-check status.
- **Queued jobs:** check tenant status when the worker picks up the job and prior to major data writes.
- **Scheduled jobs:** do not schedule subsequent runs for an inactive tenant.
- **Emitted messages:** downstream consumers must verify tenant status before executing side effects.
- **Webhooks:** stop sending when the tenant is disabled; if retries exist, retry workers must also verify status.

Emitting an event alone cannot guarantee every running task halts instantaneously. For tasks with major side effects, use checkpoints or cancellation tokens. Where business logic requires atomicity, transactions must ensure tenant status and data operations are checked within a consistent boundary.

For example: a report export job was queued before the tenant was deactivated. The worker must not assume the job is valid merely because it was created while the tenant was active. Upon starting, the worker reads tenant status and rejects the job if the tenant has transitioned to `INACTIVE` or `DEACTIVATING` per policy.

## 12. Tenant Deactivation and Multi-Tenant Users

A user may hold memberships across multiple tenants. Thus, deactivating one tenant should not disable the user's platform-wide account.

Example:

| User | Tenant | Membership | Tenant Status | Result |
|---|---|---|---|---|
| Alice | `tenant-a` | `ACTIVE` | `INACTIVE` | Denied in `tenant-a`. |
| Alice | `tenant-b` | `ACTIVE` | `ACTIVE` | Allowed if other permissions pass. |
| Bob | `tenant-a` | `ACTIVE` | `INACTIVE` | Denied in `tenant-a`. |
| Carol | `tenant-b` | `SUSPENDED` | `ACTIVE` | Denied due to suspended membership. |

When issuing a token for Alice in `tenant-b`, the authorization server must mint a token with `tenant-b`'s context. Never reuse `tenant-a`'s token or switch tenants by modifying a client-side header.

If a user belongs to only one tenant and that tenant is deactivated, the application can display that the account no longer has access. Yet that decision should stem from tenant context and membership, without necessarily mutating the user's global identity status.

## 13. Reactivation: Safely Re-Enabling a Tenant

Reactivating a tenant must not merely flip `status` back to `ACTIVE` and restore all old tokens. While the tenant was deactivated, staff, memberships, client secrets, API keys, or security policies may have changed.

A reactivation workflow may include:

1. Verify the requester is authorized to reactivate the tenant.
2. Check contract, data, configuration, and security prerequisites.
3. Verify or rotate credentials for required service accounts, integrations, and clients.
4. Restore memberships from an approved list; never automatically re-enable previously revoked memberships.
5. Increment `tenant_authz_version` so all old tokens remain invalid.
6. Transition the tenant status to `ACTIVE` and publish the new status event.
7. Require users to log in again or run a new token issuance flow.
8. Verify that resource servers, workers, and caches have picked up the new status.

After reactivation, new tokens are issued based on current status and permissions. Never restore old refresh tokens or sessions unless explicitly allowed by policy.

## 14. Platform Administration and Emergency Access

Some SaaS platforms require operations staff or security engineers to access a tenant for support, incident investigation, or authorized data exports. This is platform administrative privilege and must be designed separately.

Principles:

- Separate platform administrators from regular tenant principals.
- Require explicit, scoped, time-bound permissions for each support action.
- For sensitive actions, apply two-person approval or a break-glass workflow.
- Log full audits: who accessed, which tenant, reason, timestamp, action, and outcome.
- Never use platform admin privileges to silently bypass tenant status in normal business APIs.
- Administrative tokens must have separate audiences, scopes, and lifetimes; never reuse admin tokens as tenant user tokens.

If a tenant was deactivated due to a suspected breach, support access must still adhere to incident response policies. Break-glass privileges must never become a backdoor allowing the tenant or its integrations to keep operating.

## 15. Auditing and Process Observability

Deactivation is a critical security and operational event. The system should record at minimum:

- `tenant_id` and before/after statuses.
- The user or service requesting the change, plus the permissions used to perform it.
- Reason, ticket, or associated approval ID.
- Request timestamp, commit timestamp, and revocation completion timestamp.
- Before/after `authz_version` and correlation ID.
- Counts of invalidated grants, refresh token families, API keys, or sessions where measurable.
- Processing status across authorization servers, resource servers, workers, and integrations.
- Errors or components that have not yet acknowledged applying the new status.

Never log raw access tokens, refresh tokens, cookies, client secrets, or API keys. Use identifiers, appropriate non-reversible fingerprints, or safe metadata for investigations.

Useful metrics:

- Time from deactivation request to tenant status commit.
- Propagation time to the authorization server and the last resource server.
- Number of refreshes or exchanges denied due to inactive tenant.
- Number of requests blocked due to tenant status or version mismatch.
- Number of workers/jobs still running after the tenant moved to inactive.
- Number of consumers that have not processed events or caches pending invalidation.

## 16. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Only hiding tenant from the UI | APIs and old tokens can still access data. | Enforce status at authorization server, resource servers, and workers. |
| Only blocking login | Old refresh or access tokens keep working. | Block refreshes, exchanges, and requests using existing tokens. |
| Checking only JWT signature and `exp` | Unexpired tokens keep getting accepted after deactivation. | Check current tenant status or authorization version. |
| Trusting client-sent `tenant_id` header | Users can swap tenant context for cross-tenant access. | Use trusted issuer-signed tenant context and match resources. |
| Incrementing version without resource servers reading current version | Old tokens self-validate indefinitely. | Compare claim against a trusted state store or invalidated cache. |
| Caching `ACTIVE` status for too long | Deactivation takes effect slowly. | Set appropriate TTLs, emit invalidation events, and measure propagation delay. |
| Defaulting to `ACTIVE` when tenant service fails | Infrastructure faults bypass authorization. | For data-protecting operations, fail closed when status cannot be verified. |
| Revoking only access tokens while forgetting refresh tokens | Clients can mint new tokens after tenant is turned off. | Revoke grants/token families and check tenant on every refresh. |
| Failing to check Token Exchange | Services can exchange old tokens for new ones in a disabled tenant. | Verify tenant and membership at the authorization server on every exchange. |
| Stopping only new jobs | Pre-queued jobs still mutate data after deactivation. | Check status at execution time and before side effects. |
| Keeping the old version during reactivation | Pre-deactivation tokens resume working. | Increment version and require new token issuance. |
| Deleting data immediately on deactivation | May violate retention, audit, or data export obligations. | Separate deactivation, offboarding, retention, and deletion into distinct workflows. |

## 17. Implementation Checklist

**Tenant service and workflow**

- Maintain a state machine with clear definitions for every tenant state.
- Only authorized principals may suspend, deactivate, or reactivate a tenant.
- Write status changes and increment `authz_version` atomically.
- Emit events after commit; consumers handle them idempotently with reconciliation.
- Track revocation progress and mark completion only after operational criteria are met.

**Authorization server**

- Issue no new tokens for inactive tenants.
- Check tenant and membership during login, refresh, and Token Exchange.
- Revoke refresh tokens, token families, or grants per policy.
- Include trusted tenant context and versions in access tokens when needed.
- Reflect revocation state properly for opaque tokens/introspection.

**Resource server**

- Verify issuer, audience, signature, expiration, and token profile.
- Bind tokens to the resource's tenant.
- Check current tenant status and membership proportional to risk.
- Reject tokens with stale authorization versions.
- Never fail open when tenant status cannot be verified.
- Maintain cache invalidation and measure status propagation latency.

**Workers and integrations**

- Check tenant status when picking up jobs and before major side effects.
- Halt schedules, webhooks, and integrations per policy.
- Never assume tenant status at message creation time still holds at processing time.
- Support canceling or checkpointing long-running tasks.

**Reactivation and auditing**

- Never automatically restore old tokens/sessions.
- Increment the version when a tenant is reactivated.
- Re-verify memberships, service accounts, API keys, and client credentials.
- Log complete audits without storing raw tokens or secrets.

## 18. Scenario Testing Matrix

| Scenario | Expected Result |
|---|---|
| Tenant `ACTIVE`, valid JWT, right scope | Allow if membership and resource also pass. |
| Tenant moves to `INACTIVE`, old JWT unexpired | Reject via tenant status/version or selected revocation mechanism. |
| Refresh token for inactive tenant | Deny and issue no new access token. |
| Token Exchange with subject token from inactive tenant | Deny exchange. |
| Opaque token introspection returns `active: false` | Resource server denies. |
| JWT `tenant_id` differs from resource's tenant | Deny due to tenant context mismatch. |
| Alice belongs to two tenants, one inactive | Denied in the inactive tenant; active tenant still evaluated by its own membership. |
| Cache holds stale active state after event | Invalidation/version check blocks old token within committed propagation SLA. |
| Tenant service unreachable | Sensitive operations denied or paused per fail-closed policy. |
| Pre-existing job processed after deactivation | Worker re-checks and performs no unauthorized side effects. |
| Tenant reactivated while old token still cached | Old token still rejected due to version mismatch; client needs a new token. |
| Deactivation event delivered twice | Consumer handles idempotently without corrupting state. |

Test both synchronous and asynchronous flows: login, refresh, exchange, API requests, introspection, cache invalidation, queue consumers, and reactivation. Tests should verify both denial behavior and that no tenant data leaks in responses or logs.

## 19. Conclusion

Tenant deactivation must be treated as an authorization state change affecting every credential and process belonging to a tenant. A valid token signature or unexpired `exp` is insufficient to permit access once a tenant is deactivated. The system must stop issuing tokens, revoke refresh grants, verify tenant status at resource servers, handle caches and in-flight jobs, while preserving the boundary between tenant membership and global user identity.

A reliable deactivation workflow has explicit states, change propagation to every component, fail-closed policies for sensitive actions, thorough auditing, and a reactivation process that mints fresh tokens. That ensures disabling one tenant does not wrongly affect other tenants and prevents old tokens from remaining unintended access paths.

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): defines JWTs and time claims such as `exp` and `iat`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): defines the endpoint for inspecting token status and the `active` attribute.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): defines revocation mechanisms for access and refresh tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): defines token exchange, subject tokens, actor tokens, and issued tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): specifies the JWT profile for OAuth access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth 2.0 security best practices, including refresh token protection and token risk mitigation.
