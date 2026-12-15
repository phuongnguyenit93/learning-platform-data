# Tokens After Tenant Membership Changes

## 1. The Problem: Cryptographically Valid Token, Changed Permissions

In a multi-tenant system, a user can belong to multiple tenants with different roles. For example, user `user-42` is an `ADMIN` in `tenant-A`, a `VIEWER` in `tenant-B`, and has no membership in `tenant-C`. An access token issued at a point in time typically contains or represents the tenant context and permissions granted at that moment.

After the token is issued, an administrator may remove the user from the tenant, downgrade their role, suspend their membership, move them to a different group, or delete the tenant. The JWT signature may remain valid, `exp` may still be in the future, and `iss` remains trusted. Yet access rights have changed. If the Resource Server only verifies the signature and reads old claims, the user can keep using revoked permissions until the token expires.

This is the **stale authorization** problem: the token credential has not expired, yet the authorization data it reflects is outdated. This lesson focuses on keeping access permissions consistent after membership changes in the context of token security: JWTs and opaque tokens, access tokens and refresh tokens, issuance, verification, revocation, caching, and preventing token reuse.

The design goal is to ensure every request is evaluated against current membership or within an explicitly accepted latency bound. Issuing new tokens, refreshing tokens, or exchanging tokens must all re-evaluate current tenant policies.

## 2. Distinguishing Types of Membership Changes

Not every change carries the same risk level. Distinguish events that reduce permissions from events that grant additional permissions, as well as the scope of tokens/sessions affected.

| Change | Risk if Old Token Continues to Be Accepted | Desired Behavior |
| --- | --- | --- |
| User removed from tenant | User keeps reading or writing tenant data after removal | Reject all requests for that tenant promptly within the committed revocation SLA. |
| Role downgraded from `ADMIN` to `VIEWER` | Old token still carries `ADMIN` claim, permitting admin actions | Admin privileges disabled; only read rights remain if current membership allows. |
| Membership locked or suspended | Account locked in tenant while old token still works | Deny all access under the suspended membership. |
| Group transfer or permission set change | Old role/group claims no longer reflect policy | Recompute permissions from current membership and policy. |
| User added to tenant | Old token lacks the new membership | Never grant new permissions based on client-sent data; issue a new token or check live membership per design. |
| Role upgraded | Old token may lack new permissions | No need to make old tokens stronger; grant new permissions via token re-issuance or controlled policy evaluation. |
| Tenant deleted or closed | Old token still points to a defunct tenant | Reject requests and handle data per tenant lifecycle policy. |

Permission-revoking changes such as membership removal, suspension, and role downgrades generally require faster propagation than permission grants. Still, both categories need clear rules. In particular, the system must never treat `tenant_id` appearing in a request as proof that the user belongs to that tenant.

## 3. Why Verifying the JWT Signature Is Not Enough

A signed JWT lets the Resource Server verify that the token was issued by a trusted issuer and was not tampered with. It does not prove that external membership data remains accurate at request time.

Suppose at 09:00 the issuer mints a JWT:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://api.example.test",
  "tenant_id": "tenant-A",
  "roles": ["ADMIN"],
  "scope": "orders.read orders.write members.manage",
  "iat": 1900000000,
  "exp": 1900003600,
  "jti": "token-7f91"
}
```

At 09:10, an administrator downgrades `user-42` from `ADMIN` to `VIEWER`. The JWT above still has a valid signature and does not expire until 10:00. If the API checks only `roles` inside the JWT, the user can keep calling `members.manage` for nearly 50 more minutes.

Claims such as `iat`, `exp`, `jti`, `tenant_id`, and `roles` serve distinct roles:

- `iat` states when the token was issued; it does not signal subsequent membership changes.
- `exp` bounds token lifetime; shortening it narrows the risk window but does not guarantee instant revocation.
- `jti` identifies a token and can support denylists or investigations; the claim itself is not a revocation status.
- `tenant_id` binds the token to a tenant context per issuer convention; it does not replace membership and resource permission checks.
- `roles`/`scope` represent authorization data captured as a snapshot at issuance time; they become stale when membership or policy changes.

Opaque access tokens can also become stale if Resource Servers cache introspection results for too long. The main difference is that opaque tokens normally query an Authorization Server or status service for token info, whereas JWTs are often verified locally. Thus, revocation responsiveness depends on the status-checking path and cache policy, not merely on the token format.

## 4. Designing Tokens Bound to One Tenant

An easily controlled option is issuing access tokens per **specific tenant context**. For instance, a user can receive one token for `tenant-A` and another for `tenant-B`, each with the audience and permissions appropriate for the target API.

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders.api.example.test",
  "tenant_id": "tenant-A",
  "membership_id": "membership-8842",
  "membership_version": 12,
  "scope": "orders.read",
  "iat": 1900000000,
  "exp": 1900000300,
  "jti": "access-9c2a"
}
```

`tenant_id`, `membership_id`, and `membership_version` in this example are application conventions, not mandatory claims defined by OAuth 2.0. The issuer must populate them from verified data. Clients must never alter claims or submit a different `membership_version` to obtain higher privileges.

When receiving a request, the API must verify at least:

1. Signature or token status, `iss`, `aud`, `exp`, `nbf` (if present), and permitted token type.
2. Token tenant context matches the tenant handled by the endpoint/resource.
3. Current membership still exists and is active, or the membership version in the token remains the current version per the chosen verification mechanism.
4. Scope/role allows the invoked action.
5. The user has permissions on the **specific object** within that tenant, e.g., an order belonging to the tenant and within the user's visible scope.

If a token carries a list of multiple tenants, each access must still establish an explicit tenant context and verify permissions for the active tenant. A tenant list in a claim does not mean the user may access every record across all listed tenants. Single-tenant tokens generally reduce confusion among context, scope, and audience while limiting exposure if a token is leaked.

## 5. Strategies for Handling Tokens After Membership Changes

No single technique fits every system. Combine the strategies below based on API sensitivity, availability requirements, and revocation SLA.

### 5.1. Short-Lived Access Tokens

Issue access tokens with short lifetimes, such as 5 minutes, to bound how long an old JWT can be accepted if APIs verify locally. When the token expires, the client requests a new one; the Authorization Server reads current membership and issues only valid permissions.

The benefit is simplicity, fewer status queries per request, and suitability for moderate-risk APIs. The limitation is that membership changes may not take effect until the old token expires. Short lifetimes do not replace revocation workflows for sensitive actions like tenant administration, data exports, or billing changes.

### 5.2. Opaque Tokens and Introspection

With opaque tokens, the Resource Server calls the Authorization Server's introspection endpoint (per RFC 7662) or an equivalent status service. The response indicates whether the token is active along with attributes needed for authorization.

When membership changes, the system can mark associated tokens/sessions inactive. The API rejects the token on the next introspection call. Set timeouts and cache TTLs appropriately: a 10-minute cache means changes may take nearly 10 minutes to take effect, depending on cache timing and invalidation mechanisms.

Never cache `active=true` longer than the revocation SLA. For high-risk actions, check live or use caches with reliable invalidation. If introspection is unreachable, fail-open vs. fail-closed behavior must be defined by sensitivity; administrative actions should typically deny when required status cannot be verified.

### 5.3. Membership Version / Authorization Version

Each user-tenant relationship has a monotonically increasing version number. When membership is removed, locked, has its role changed, or its permission set modified, the system increments the version. Tokens carry the version at issuance time. The Resource Server compares the token's version with the membership's current version.

```text
Current membership in DB:
  user_id = user-42
  tenant_id = tenant-A
  status = ACTIVE
  role = VIEWER
  version = 13

Token issued prior to change:
  sub = user-42
  tenant_id = tenant-A
  role = ADMIN
  membership_version = 12

Comparison: 12 != 13  -> token no longer reflects current membership.
Result: deny old token or require a new token.
```

Java pseudocode:

```java
AuthorizationDecision authorize(Request request, VerifiedAccessToken token) {
    if (!request.tenantId().equals(token.tenantId())) {
        return AuthorizationDecision.deny("tenant_context_mismatch");
    }

    Membership current = membershipRepository.find(
        token.subject(), token.tenantId());

    if (current == null || current.status() != MembershipStatus.ACTIVE) {
        return AuthorizationDecision.deny("membership_inactive");
    }

    if (current.version() != token.membershipVersion()) {
        return AuthorizationDecision.deny("stale_membership_token");
    }

    return policy.evaluate(current, request.action(), request.resource());
}
```

This pseudocode illustrates the concept, not a built-in Spring Security API. Production implementations must handle missing memberships, data-store errors, caching, consistency, and resource permissions. If the membership version has changed, the system can ask the client to refresh or re-run the authorization flow; never accept stale claims merely because the token signature is valid.

Versions should be scoped appropriately. A `membership_version` for `(user_id, tenant_id)` revokes permissions in one tenant without forcing the user out of all other tenants. A global `user_token_version` helps when locking an entire account or revoking all sessions, though its blast radius is broader.

### 5.4. Denylist by `jti` or Session

The issuer can record revoked tokens/sessions, and Resource Servers check a denylist by `jti`, session ID, or an internal identifier. This helps when revoking specific tokens without rotating signing keys.

Bound the retention of denylist entries to the corresponding token's expiration to prevent unbounded growth and protect the denylist store. If an API only verifies JWTs locally without checking the denylist or receiving invalidation events, writing `jti` to a database does not invalidate the token by itself.

### 5.5. Event-Driven Cache Invalidation

When a membership-change transaction commits, the system emits an event such as `TenantMembershipChanged` containing user ID, tenant ID, new version, and change type. Resource Servers, token services, and authorization caches consume the event to evict or update cached entries.

Events should be published via a transactional outbox or equivalent mechanism so DB updates are not committed without emitting the event. Consumers must be idempotent, handling duplicates and out-of-order delivery by applying only newer versions. Implement retries, dead-letter queues, latency monitoring, and periodic reconciliation.

Event invalidation reduces synchronous per-request queries while leaving a small propagation window while events are in flight. For sensitive endpoints, combine cache invalidation with live version checks or introspection.

## 6. Refresh Tokens and Token Exchange Must Read Current Membership

Revoking access tokens is insufficient if old refresh tokens can still request new access tokens carrying removed permissions. Likewise, token exchange must never turn stale claims into a fresh, longer-lived token without checking membership.

### Refresh Tokens

When a client presents a refresh token, the Authorization Server must:

- Verify the refresh token is valid, belongs to the right client/session, and has not been revoked.
- Check the user's current membership status in the corresponding tenant.
- Recompute scopes/roles from current policy rather than copying permissions from the old access token.
- If membership was deleted or suspended, reject the refresh and revoke the refresh token or associated token family per design.
- If membership was downgraded, issue a new access token with the reduced permissions; never preserve old scopes.

Refresh token rotation and reuse detection limit abuse of stolen refresh tokens. Upon a membership change event, you can revoke the affected tenant's refresh token family or the entire session if required by policy. Do not confuse revoking a refresh token with immediately invalidating previously issued access tokens; the two token types have distinct lifecycles and verification paths.

### Token Exchange

If Service A exchanges a source token for a token targeting a tenant API, the STS must check current membership and actor delegation rights at exchange time. A valid signature on the source token does not mean the tenant permissions inside it remain valid. The target token must carry specific audience, tenant, and scopes, along with an appropriate lifetime. Never let clients submit `tenant_id`, role, or actor parameters to override verified information.

## 7. Membership Change Handling Flow

Suppose a user is downgraded in `tenant-A`. Membership data and version are updated in a transaction; after commit, an event is emitted so related components invalidate caches or sessions. Subsequent requests are blocked by version checks, introspection, or equivalent state mechanisms.

```mermaid
sequenceDiagram
    participant Admin as Tenant Admin
    participant API as Membership API
    participant DB as Membership Store
    participant Bus as Event Bus
    participant Cache as Authorization Cache
    participant RS as Resource Server
    participant User as Client / User
    Admin->>API: Downgrade ADMIN to VIEWER
    API->>DB: Update role, status, and increment version
    DB-->>API: Commit succeeded
    API->>Bus: TenantMembershipChanged(new version)
    Bus-->>Cache: Invalidate membership/token state
    User->>RS: Call API with old-version access token
    RS->>Cache: Read current membership/version
    Cache-->>RS: Version newer than token
    RS-->>User: 401/403 per verification policy
```

The diagram illustrates one implementation pattern. If the cache has not yet received the event, live version checks or introspection must still uphold the committed SLA. Specific HTTP status codes depend on the API contract: `401 Unauthorized` generally fits when credentials/tokens are no longer accepted; `403 Forbidden` fits when the token remains valid but the subject no longer holds permission for the action. Never expose internal membership details in error messages.

## 8. Isolating Tenants at the Resource Server

Even after checking token membership status, the API must still enforce tenant isolation at the data layer. A common bug is checking that the user holds membership in `tenant-A`, then querying a record solely by `order_id` without a tenant filter. An attacker can swap IDs to read another tenant's data.

Example query with a tenant predicate:

```sql
SELECT id, status, total
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant_id;
```

`verified_tenant_id` must come from a verified tenant context and authorization policy, never directly from query parameters or request bodies. In database engines supporting Row-Level Security, add database policies as a defense-in-depth layer. Foreign keys, unique constraints, and data relations should also include tenant IDs to prevent accidentally linking records across tenants.

When checking object permissions, verify all of:

- The token was issued for the right API (`aud`) and right tenant context.
- Current membership is active and grants permission for the action.
- The record truly belongs to that tenant.
- Ownership, group, state, or data classification conditions are satisfied.

Never use `tenant_id` alone as a role. Knowing which tenant is selected does not prove the user has permissions inside that tenant.

## 9. Failure Modes and Operational Decisions

| Scenario | Recommended Handling |
| --- | --- |
| Membership removed while JWT unexpired | Deny via version check, denylist, introspection, or committed revocation mechanism. |
| Cache has not received change event | Measure latency; for sensitive actions, check an authoritative state source before allowing. |
| Membership store unreachable | Fail closed for sensitive operations; never assume old tokens remain authorized. |
| Refresh token used after membership locked | Reject refresh, revoke family/session per policy, and log a security event. |
| User role downgraded while old token retains admin scope | Compare versions or check current policy; never rely on old scopes. |
| User switches active tenant | Verify membership in the new tenant and issue a new context token; never modify tenant claims client-side. |
| Invalidation events duplicated or out of order | Idempotent consumers, monotonic versions, ignore older events. |
| Tenant closed while request in flight | Check tenant status at critical processing boundaries; define behavior for active transactions. |

Design must specify **revocation latency**: the maximum time from committing a membership change until every relevant API rejects old tokens. For example, a 30-second SLA must be backed by matching cache TTLs, event delivery, retries, and status checks; you cannot simply claim "JWTs are revoked immediately" if APIs lack a live status-check path.

## 10. Testing After Tenant Membership Changes

Tests should verify actual API behavior, not merely compare claim contents.

| Test Scenario | Expected Result |
| --- | --- |
| Issue `ADMIN` token, then downgrade membership to `VIEWER` | Old token cannot perform admin actions after the revocation SLA. |
| Remove membership while JWT is still unexpired | Requests to that tenant are denied within SLA. |
| Lock membership while refresh token is unexpired | Refresh denied; no new access token issued for locked membership. |
| User has membership in A, sends `tenant_id=B` in body | Cannot access B's data without matching membership and permissions. |
| User has permissions in A and B, only A's membership changes | A's tokens/sessions handled per policy; B remains unaffected. |
| Invalidation event delivered twice | Cache and consumer do not corrupt state or roll back versions. |
| Event for version 12 arrives after version 13 | Newer state is not overwritten by older version. |
| Introspection or membership store timeout | Matches approved fail-open/fail-closed policy; never silently skips checks. |
| Token has right tenant, order belongs to another tenant | Resource Server denies object access. |
| Tenant closed or user suspended | Cannot continue using access/refresh tokens to bypass the new state. |

Integration tests should measure elapsed time from committing a membership change until requests are denied at each Resource Server. Test warm caches, cold caches, stopped consumers, event retries, duplicate events, and temporary loss of connectivity to the state store.

## 11. Logging and Monitoring

Record events useful for auditing and investigations:

- Reference user/subject and verified tenant ID.
- Membership ID, old/new versions, and change type (removed, suspended, role_changed, permissions_changed).
- Commit timestamp, event emission timestamp, and consumer invalidation acknowledgments.
- Revoked token/session families by internal identifier; never log raw tokens.
- Authorization decisions, denial reasons as safe error codes, and handling Resource Server.

Useful metrics include p50/p95/p99 revocation latency, consumer lag, failed cache invalidations, refreshes denied due to membership, stale tokens detected, and fallbacks to live checks. Alert when latency exceeds SLA, events pile up in dead-letter queues, or a user repeatedly attempts to access a tenant after membership removal.

Never log raw access tokens, refresh tokens, client secrets, private keys, or full sensitive claims. If request correlation is needed, use `jti` or protected identifiers and restrict access to logs.

## 12. Design Checklist

- [ ] Tokens have an explicit tenant context; selected tenant never comes from unverified client inputs.
- [ ] Issuer mints tokens strictly based on verified membership and policy.
- [ ] Resource Server verifies issuer, audience, timestamps, token type, and signature/token status.
- [ ] A strategy handles stale tokens after removal, suspension, role downgrade, and tenant closure.
- [ ] Refresh tokens and token exchange always re-evaluate current membership.
- [ ] Cache TTLs, event invalidation, retries, and fail-open/fail-closed policies meet the revocation SLA.
- [ ] Object-level permissions and tenant predicates are enforced at the Resource Server/data layer.
- [ ] Tests cover duplicate events, out-of-order events, timeouts, stale caches, and multiple tenants.
- [ ] Logs contain no tokens or secrets; revocation latency metrics and alerts exist.

**Key takeaway:** Membership is authorization state that can change after a token is issued. A token only carries evidence and context from issuance time; Resource Servers must have a way to detect stale state within the system's SLA. When membership is revoked or modified, every subsequent refresh, exchange, and resource access must adhere to current tenant policy.

## References

- IETF, **RFC 6749 — The OAuth 2.0 Authorization Framework**: access tokens, refresh tokens, and the token endpoint. <https://www.rfc-editor.org/rfc/rfc6749>
- IETF, **RFC 7009 — OAuth 2.0 Token Revocation**: token revocation endpoint and propagation considerations. <https://www.rfc-editor.org/rfc/rfc7009>
- IETF, **RFC 7662 — OAuth 2.0 Token Introspection**: how Resource Servers query token status. <https://www.rfc-editor.org/rfc/rfc7662>
- IETF, **RFC 7519 — JSON Web Token (JWT)**: JWT structure and registered claims such as `iss`, `sub`, `aud`, `exp`, `iat`, `jti`. <https://www.rfc-editor.org/rfc/rfc7519>
- IETF, **RFC 9700 — Best Current Practice for OAuth 2.0 Security**: current security best practices for OAuth 2.0 deployments. <https://www.rfc-editor.org/rfc/rfc9700>
