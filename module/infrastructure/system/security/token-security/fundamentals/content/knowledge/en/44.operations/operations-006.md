# Disabling a User or Tenant

## 1. Disabling as an Access Operations Action

In OAuth 2.0/OIDC systems, **disabling a user** or **disabling a tenant** is an administrative action to prevent an identity or an organization from continuing to use the service. OAuth 2.0 does not define standard endpoints named "disable user" or "disable tenant"; the platform must implement appropriate administrative workflows, state synchronization, and credential revocation.

Disabling must handle multiple layers:

- **Identity:** the user account or service principal is no longer permitted to authenticate.
- **Membership:** the relationship between a user and a tenant can be disabled within the scope of a single tenant.
- **Tenant:** the entire organization is suspended, and members can no longer access tenant resources.
- **Session/grant:** login sessions and associated token-issuance grants must be terminated per policy.
- **Token:** refresh tokens, access tokens, and related token exchanges must be handled according to AS/RS capabilities.
- **Workloads and operational data:** background jobs, API keys, caches, message consumers, webhooks, and tenant-scoped integrations must receive the new state.

**Disabling does not mean deleting data.** A tenant may be suspended for policy violations, pending payment, or incident investigation while still needing to preserve data under retention policies. A disabled user may also need to retain audit history and data ownership relationships.

The goal is for every new request to be decided based on current state, for old credentials to stop granting access outside policy, and for reactivation not to resurrect invalidated sessions or tokens.

## 2. Distinguishing Disable User, Membership, and Tenant

A user can belong to multiple tenants. Identify the exact scope before acting.

| State | Impact Scope | Example |
|---|---|---|
| Disable global user | User account across the entire platform | Employee departure or compromised account |
| Disable tenant membership | Only the user–tenant relationship | User leaves Acme while remaining a member of Northwind |
| Disable tenant | All access and activity of a tenant | Suspending the Acme organization |
| Disable service principal | Specific workload/client | Disabling an integration client with leaked credentials |
| Revoke session/grant | One or more sessions/authorizations | Logging out the current device or revoking all sessions |

For example, `user-204` is a member of both `acme` and `northwind`. If only the Acme membership is disabled, tokens targeting Acme must be rejected; Northwind access can continue if the global user account and Northwind membership remain active. Never mark the global user disabled when the intent is only to remove access from one tenant.

### State Model

| Entity | Example States | Meaning |
|---|---|---|
| User | `ACTIVE` / `DISABLED` | Whether the account can log in |
| Membership | `ACTIVE` / `SUSPENDED` / `REVOKED` | Whether the user can access a specific tenant |
| Tenant | `ACTIVE` / `SUSPENDED` / `CLOSED` | Whether the tenant can use the service |
| Service principal | `ACTIVE` / `DISABLED` | Whether the workload can request tokens |
| Session/grant | `ACTIVE` / `REVOKED` / `EXPIRED` | Whether the session or grant remains valid |

`SUSPENDED` is typically temporary and reversible; `CLOSED` may be a terminal state per business workflows. Each state should define separate policies for tokens, data, and recovery.

## 3. Decisions Before Disabling

Before executing, the system must determine:

1. **Target:** global user, membership, tenant, or service principal?
2. **Scope:** one session, all sessions, one tenant, or all tenants?
3. **Reason:** admin request, offboarding, suspected credential compromise, policy violation, or tenant suspension?
4. **Effective timing:** block immediately, at a scheduled time, or after approval?
5. **Token policy:** which refresh tokens/grants to revoke; are access tokens blocked immediately or within a propagation SLA?
6. **Operational impact:** which jobs, webhooks, scheduled tasks, API integrations, and message consumers must stop?
7. **Recovery:** who can re-enable, what approvals are needed, and is re-authentication required?

For suspected account compromise, prioritize blocking authentication and new token requests, revoking related sessions/grants, and assessing issued access tokens. For commercially suspended tenants, separate policies may govern reading, exporting, billing, or support; do not assume every endpoint shares identical behavior.

| Requirement | Appropriate Action | Mandatory Verification |
|---|---|---|
| User leaves one organization | Disable membership | Other tenant memberships remain unaffected |
| User leaves completely | Disable global user | All sessions/grants and memberships per policy |
| Tenant violates terms | Suspend tenant | No remaining requests, jobs, or service integrations access the tenant |
| Integration secret leaked | Disable service principal/credential | Client cannot obtain new tokens; old tokens handled |
| One device lost | Revoke session/device grant | Other device sessions keep working if policy is current-session |

## 4. Impact on OAuth 2.0/OIDC Token Lifecycle

Disabling an identity or tenant does not automatically make all issued tokens disappear. Separate three behaviors:

- **Block new issuance:** AS prevents disabled users/clients from logging in, exchanging authorization codes, refreshing tokens, or exchanging tokens.
- **Revoke stateful credentials:** AS revokes refresh tokens, token families, grants, or related sessions.
- **Reject existing access tokens:** RS must recognize the disabled/revoked state or wait for expiration if tokens are verified offline.

### Token Endpoint Must Check Current State

| Grant/Flow | Checks at Issuance Time |
|---|---|
| Authorization Code + PKCE | User active, tenant/membership active, client and redirect valid at both authorization and code exchange |
| Refresh Token | User, grant/session, membership, tenant, and client still authorized; refresh token unrevoked/unrotated |
| Client Credentials | Service principal/client active, tenant active if client is tenant-bound, granted scopes/resources |
| Token Exchange | Subject token still valid; actor/client allowed to exchange; target subject, tenant, and resource active |
| OIDC login | OP authenticates user and enforces account, session, and policy status |

Do not check status only at login. An authorization code issued before a user was disabled but not yet exchanged must be rejected if policy requires the account to be active at token issuance time.

### Offline JWT vs. Opaque Tokens

| Access Token Type | After Disable/Revoke | Operational Testing |
|---|---|---|
| Opaque + introspection | AS can return `active=false`; RS must honor status and cache policy | Revoke, re-introspect, call RS, and measure propagation |
| Offline-verified JWT | May remain accepted until `exp` if RS does not check centralized state | Define TTL, denylist/version checks, or SLA |
| JWT with status/version check | RS can reject when user/session/tenant version changes | Verify cache invalidation and consistency |
| Sender-constrained token | Reduces token misuse elsewhere but does not auto-invalidate when user/tenant is disabled | Check status/revocation alongside mTLS/DPoP |

If an RS only verifies JWT signature, issuer, audience, and expiration, disabling a user at the AS does not alter an already-signed JWT. One or more additional mechanisms are required:

- Short access token TTLs to bound remaining lifetime.
- Denylist by `jti` or token fingerprint.
- Session/user/tenant authorization version checked at RS.
- Introspection or token status endpoint for sensitive APIs.
- Disable/revoke events propagated to gateways, RS, and caches.
- Policies checking tenant/user state on every request or at appropriate checkpoints.

Never claim "instant disable" if the architecture relies solely on offline JWTs without supplemental state checks.

## 5. User Disable Flow

Suppose an administrator disables `user-204` platform-wide due to suspected account takeover.

```mermaid
sequenceDiagram
    actor A as Admin
    participant M as Management API
    participant DB as Identity Store
    participant AS as Authorization Server
    participant E as Event Bus
    participant RS as Resource Servers

    A->>M: Disable user-204 + reason
    M->>M: Authenticate admin and authorization
    M->>DB: Set status DISABLED, increment authz_version
    M->>DB: Write audit and outbox event
    M-->>A: Accepted / Completed per contract
    E->>AS: UserDisabled event
    AS->>AS: Revoke sessions, grants, refresh token families
    E->>RS: UserDisabled event
    RS->>RS: Invalidate cache / denylist / update version
    RS-->>E: Processing Ack
```

A typical workflow:

1. Authenticate the admin and verify user-disable authorization; require reason/ticket if policy mandates.
2. Update user state to `DISABLED` within a transaction.
3. Increment `authz_version` or session version so old tokens can be detected.
4. Write the audit event and transactional outbox entry in the same transaction as the state change.
5. Block new logins, authorization code exchanges, refreshes, and token exchanges for the user.
6. Revoke sessions, refresh tokens, and related grants according to the chosen scope.
7. Emit events to RS, gateways, caches, job runners, and services holding user context.
8. Verify old tokens/sessions are rejected within SLA; confirm the user cannot log back in.
9. Retain data and audit trails per retention policy; do not delete data merely because an account was disabled.

If the API processes asynchronously, a `202 Accepted` response only means the request was accepted. Report completion only once mandatory steps are confirmed or operation status clearly reflects pending work.

## 6. Single Membership Disable Flow

For multi-tenant users, disabling membership must keep scope narrow.

Suppose `user-204` is removed from `acme` while retaining access to `northwind`:

- Update membership `(user-204, acme)` to `REVOKED` or `SUSPENDED`.
- Increment Acme's membership authorization version.
- Block new tokens carrying the Acme tenant context; reject refreshes/token exchanges for Acme as well.
- Revoke Acme-scoped grants/sessions per policy.
- RS validates membership and tenant context; old Acme tokens are rejected within SLA.
- Northwind tokens/sessions continue working if the user and Northwind membership remain active.

Do not merely change roles in the UI or remove the user from a tenant list without updating authorization state at AS/RS. Permissions must be enforced server-side, never relying on UI data.

## 7. Tenant Suspend Flow

Disabling a tenant typically has a broader scope than disabling a user. A tenant may have many users, service principals, integration clients, API keys, scheduled jobs, and in-flight data.

The procedure must:

1. Authenticate the platform admin or authorized governance workflow; record reason, timestamp, and scope.
2. Transition tenant state to `SUSPENDED` and increment `tenant_authz_version`.
3. Block logins into the tenant, new token requests, refresh tokens, and token exchanges with that tenant's context.
4. Disable tenant-scoped service principals, API keys, and integration credentials per policy.
5. Revoke sessions/grants/token families belonging to the tenant; leave other tenants unaffected.
6. Emit tenant-disabled events to APIs, gateways, caches, queue consumers, schedulers, and downstream services.
7. Stop new jobs; handle in-flight jobs safely and idempotently per policy.
8. Block access to tenant data, files, search indexes, reports, webhooks, and exports.
9. Verify all direct and indirect access paths are blocked.
10. Preserve data, billing/audit records, and export/retention capabilities if policy allows.

### Tenant-Wide Disable Is More Than Locking Login

A tenant can continue generating access via service-to-service calls or background jobs even when users cannot log in. Therefore, check:

- Client Credentials for tenant service principals.
- Refresh tokens and token exchanges carrying tenant context.
- Unexpired access tokens at downstream APIs.
- Already-scheduled jobs or messages already sitting in queues.
- Webhook callbacks and external integrations.
- Caches, signed download URLs, and file access.
- Support tasks or platform operators currently accessing the tenant.

Previously issued signed URLs may remain valid until expiration if storage does not check tenant state. If disabling must take immediate effect, use short TTLs, proxy authorization, or appropriate revocation/denylist controls for those access paths.

## 8. Administrative API Examples and Idempotency

An administrative API may accept requests like:

```http
POST /admin/users/user-204:disable HTTP/1.1
Authorization: Bearer <platform-admin-access-token>
Idempotency-Key: disable-user-204-ticket-8821
Content-Type: application/json

{
  "scope": "GLOBAL",
  "reason": "Suspected account compromise",
  "ticket": "SEC-8821"
}
```

Example tenant suspension request:

```http
POST /admin/tenants/acme:suspend HTTP/1.1
Authorization: Bearer <platform-admin-access-token>
Idempotency-Key: suspend-tenant-acme-incident-41
Content-Type: application/json

{
  "reason": "Security incident",
  "ticket": "INC-41",
  "effectiveAt": "immediate"
}
```

These are illustrative APIs, not standard OAuth endpoints. The system must authenticate the platform admin, check resource/tenant authorization, validate reason and ticket, and then perform the state transition.

Idempotency keys prevent retries after timeouts from creating duplicate disable tasks or skewed audit events. Keys must be scoped by actor/tenant/operation and bound to a request fingerprint. Same key with a different payload must be rejected.

| Response | Meaning | What to Verify |
|---|---|---|
| `200 OK` / `204 No Content` | Synchronous operation finished per contract | State and mandatory sync steps achieved |
| `202 Accepted` | Request accepted for asynchronous processing | Has operation ID, pending/failed/completed states |
| `403 Forbidden` | Admin lacks sufficient permissions | No state was modified |
| `404 Not Found` | User/tenant missing or masked per policy | Does not leak out-of-scope resources |
| `409 Conflict` | State transition or idempotency conflict | Does not overwrite newer state |
| `5xx` | Processing error | Transaction/outbox leaves no unrecoverable partial state |

## 9. Checks at the Resource Server

Each RS must verify the access token first, then validate identity/tenant state if policy requires. Validation model:

```text
validate_access_token(token):
    verify_signature_or_introspection(token)
    require(issuer_is_trusted)
    require(audience_contains_this_api)
    require(token_is_active_and_not_expired)
    require(required_scope_is_present)

    user = load_identity_status(token.subject)
    require(user.status == ACTIVE)

    if request_has_tenant_context:
        tenant = load_tenant_status(request.tenant_id)
        require(tenant.status == ACTIVE)

        membership = load_membership(token.subject, request.tenant_id)
        require(membership.status == ACTIVE)

        require(token_tenant_context_matches_request(token, request))

    require(resource_policy_allows_action(token, request))
```

This is pseudocode. Systems can optimize with caches or token versions, provided caches have TTLs/invalidations matching the disable SLA. Never skip state checks merely because a JWT has a valid signature.

### Spring Security Example: Checking Authorization Version

One approach embeds a version in the token and compares it against the current version in a state store/cache:

```java
@Component
public class AuthorizationVersionService {

    private final IdentityStatusRepository identities;

    public AuthorizationVersionService(IdentityStatusRepository identities) {
        this.identities = identities;
    }

    public boolean isCurrent(String subject, long tokenVersion) {
        return identities.findBySubject(subject)
            .filter(identity -> identity.getStatus() == IdentityStatus.ACTIVE)
            .map(identity -> identity.getAuthorizationVersion() == tokenVersion)
            .orElse(false);
    }
}
```

In a Resource Server, integrate this check using a custom authorization manager, request authorization component, or appropriate validator. Calling the database directly on every request increases latency and availability coupling; production setups usually employ a distributed cache with invalidation/version updates and bounded TTLs.

For tenants, also compare tenant version and membership version. A user may be globally active while their Acme membership has been revoked. Never use a single global user version to replace membership checks.

## 10. Event Propagation and Consistent Processing

Disabling often requires updating multiple services. A user event may contain:

```json
{
  "eventId": "evt-901",
  "eventType": "UserDisabled",
  "subject": "user-204",
  "scope": "GLOBAL",
  "authorizationVersion": 18,
  "occurredAt": "2026-11-23T10:30:00Z",
  "reasonCode": "SECURITY_REVIEW"
}
```

Tenant event:

```json
{
  "eventId": "evt-902",
  "eventType": "TenantSuspended",
  "tenantId": "acme",
  "tenantAuthorizationVersion": 7,
  "occurredAt": "2026-11-23T10:31:00Z",
  "reasonCode": "SECURITY_INCIDENT"
}
```

These are illustrative payloads. Never put raw access tokens, refresh tokens, passwords, or unnecessary personal data into events. Consumers must verify the event source and process events idempotently.

### Transactional Outbox

If updating database state succeeds but publishing the event fails, RS may continue accepting tokens. Transactional outbox writes both the state change and event in the same database transaction; a publisher dispatches the event afterward and retries until acknowledged.

Consumers should:

- Deduplicate by `eventId`.
- Tolerate duplicate events without corrupting state.
- Handle out-of-order events using versions/sequences; never let an older event overwrite newer state.
- Update caches or denylists atomically.
- Retry transient failures and route unprocessable messages to a monitored dead-letter queue.
- Avoid treating event publish success as confirmation that all RS instances finished processing; track acks/telemetry or operation status when SLA requires confirmation.

### Race Between Disable and Token Issuance

This scenario can occur:

1. Token endpoint reads user as `ACTIVE`.
2. Admin disables user.
3. Token endpoint completes issuing access/refresh tokens based on the stale read.

To reduce races, synchronize state transitions with token issuance: re-check version/status near commit time, use optimistic locking/appropriate transactions, or rely on an authorization state store with sufficiently strong consistency. Once disable commits, all new token issuance must be rejected. If a token slipped out during the race window, events/version checks must cause RS to reject it within SLA.

## 11. Re-enabling a User or Tenant

Re-enabling is a fresh state transition, not restoring old credentials as they were.

When enabling a user:

- Verify the authorizing principal and recovery reason.
- Confirm credentials, MFA, recovery factors, and compromise risks have been resolved.
- Keep old refresh tokens/sessions in the revoked state.
- Increment authorization/session versions if needed so old tokens do not regain validity.
- Require fresh login and issue new tokens per policy.
- Restore memberships separately; a globally active user must not automatically reactivate revoked memberships.

When enabling a tenant:

- Verify recovery conditions, billing/legal/security holds, and approvals.
- Audit service principals, API keys, webhooks, integrations, and scheduled jobs before enabling.
- Do not restore revoked credentials simply because the tenant returned to active status.
- Verify tenant config, quotas, data access, caches, and consumers.
- Re-enable integrations incrementally only after fresh credentials and permissions are verified.
- Monitor for anomalous requests after reopening.

**Never reuse old tokens after enabling.** If a token carries an old version or its session/grant was revoked, it must remain rejected. Clients perform a fresh authentication/authorization flow to obtain new credentials.

## 12. Auditing, Alerting, and Response Procedures

A disable event should record:

| Field | Purpose |
|---|---|
| Actor admin/client | Who requested the disable |
| Target type/ID | User, membership, tenant, or service principal |
| Scope | `GLOBAL`, `TENANT`, or `SESSION` |
| Reason/ticket | Rationale and incident/change link |
| Previous/new state | Before and after states |
| Authorization version | Before/after versions for reconciliation |
| Requested/effective time | Request timestamp and effective timestamp |
| Operation ID | Tracking asynchronous processing |
| Consumer acknowledgements | Services that received and applied the event |
| Result/failure | Success, pending, or error |

Never log raw tokens, refresh tokens, session cookies, private keys, or credentials in audit records. Token `jti`, grant/session IDs, or normalized fingerprints may be stored if needed for investigation.

Alerts should fire when:

- A user/tenant is disabled, yet RS still accepts requests past the propagation deadline.
- A disabled user/tenant's refresh token still obtains new access tokens.
- A disabled service principal continues calling APIs.
- Event consumers lag or dead-letter counts rise.
- Cache invalidation fails.
- Unusual repeated enable/disable toggles occur.
- A suspended tenant's background jobs or webhooks still produce side effects.

During an incident, preserve evidence safely, determine impact scope, revoke credentials, check old tokens, and audit downstream systems. Never delete logs or related data before completing investigation and retention review.

## 13. Disable/Enable Test Matrix

Assume user `user-204` belongs to tenants Acme and Northwind; service principal `billing-sync-acme` belongs to Acme.

| Test Case | Action | Expected Result |
|---|---|---|
| Disable global user | Disable `user-204` | Logins and new token issuance are rejected |
| Existing refresh token | Refresh after user disabled | Rejected |
| Existing offline JWT | Call RS with pre-disable token | Rejected via denylist/version or within TTL/SLA |
| Existing opaque token | Introspect after disable/revoke | `active=false` within propagation SLA |
| Pending authorization code | Exchange code after disable | Rejected if user is no longer active |
| Token exchange | Exchange subject token of disabled user | AS rejects |
| Disable Acme membership | User calls Acme API | Rejected |
| Disable Acme membership | User calls Northwind API | Continues working if global user and Northwind membership are active |
| Suspend Acme tenant | Acme user calls API | Rejected |
| Suspend Acme tenant | Acme's Billing Sync client requests token | Rejected |
| Suspend Acme tenant | Acme job/queue event | Creates no new side effects; handled per suspend policy |
| Other tenant | Northwind user calls Northwind API | Unaffected by Acme suspension |
| Duplicate disable | Resend same idempotency key | Returns same operation/result without erroneous state transition |
| Concurrent disable/refresh | Disable and refresh simultaneously | No valid token issued after disable commits |
| Out-of-order event | Older version event arrives after newer event | Does not overwrite newer state |
| Consumer unavailable | RS has not received event | Operation reflects pending; SLA/alert activates |
| Re-enable user | Enable after disable | Old tokens/sessions remain rejected; new tokens required |
| Re-enable tenant | Enable tenant | Only verified integrations/credentials operate |
| Audit | Disable or enable | Logs actor, target, scope, reason, and outcome; no raw tokens |

Tests must cover login, token endpoint, Resource Server, caches, background jobs, and integration clients. Checking only a database status column does not prove access has been blocked.

## 14. Common Operational Pitfalls

| Pitfall | Consequence | Control |
|---|---|---|
| Disabling user only in UI | APIs and token endpoint still accept tokens | Update server-side state and propagate to AS/RS |
| Blocking only login, not refresh | Users still mint new access tokens | Check status on refresh grants |
| Thinking revoking refresh tokens instantly invalidates access JWTs | Offline RS keeps accepting JWTs | Denylist/version/introspection or appropriate TTLs |
| Globally disabling user when only membership revocation is needed | Impacts other tenants | Separate user state and membership state |
| Suspending tenant while missing service principals | Integrations keep accessing tenant | Check client credentials and workloads |
| Publishing event before state transaction commits | Consumers see nonexistent or out-of-order state | Transactional outbox and versioning |
| Old event overwrites newer state | Tenant/user wrongly re-enabled or disabled | Sequence/version and state transition guards |
| Cache TTL too long | Old tokens accepted for too long | Invalidation and stale acceptance SLA |
| Re-enabling and restoring old tokens | Previously leaked credentials work again | Keep revoked state, bump version, require fresh tokens |
| Returning 200 before disable finishes without showing pending | Admins falsely assume system-wide block | Use operation status and acknowledgements |
| Failing to stop jobs/webhooks | Data keeps mutating after suspension | Manage workloads and side effects per tenant |
| Deleting data immediately upon disable | Loses audit/recovery capability and violates retention | Separate suspension from deletion lifecycle |

## 15. Implementation Checklist

- Clearly distinguish disabling global user, membership, tenant, or service principal.
- State transitions governed by admin permissions, reason, and audit logging.
- Login, authorization code exchange, refresh, and token exchange all verify current state.
- Client Credentials validates service principal and tenant state.
- Related refresh tokens, grants, and sessions are revoked within scope.
- Explicit policies exist for offline JWTs and opaque/introspected access tokens.
- RS uses version checks, denylists, introspection, or TTLs aligned with disable SLA.
- Tenant state is enforced across APIs and service-to-service flows.
- Caches, files, queues, webhooks, schedulers, and background jobs carry tenant/user context.
- Transactional outbox, event versioning, and consumer idempotency ensure propagation.
- Race tests cover disable, refresh, token issuance, and event processing.
- Re-enabling does not restore revoked tokens, sessions, or credentials.
- Audits omit raw tokens and secrets; alerts fire when propagation exceeds SLA.
- Test matrix covers global user, membership, tenant, service principal, and cross-tenant isolation.

## Standards References

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access and refresh tokens, and associated authorization grant behavior.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking token state at Resource Servers.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token endpoint, refresh tokens, and client credentials.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting refresh tokens, rotation, and OAuth risk mitigation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and validation.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): validating subject/actor and issuing tokens for target resources.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): authorization check principles and deny-by-default.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT validation at Resource Servers.

**Remember:** Disabling is a state transition of an identity, membership, tenant, or workload. To truly block access, the system must prevent new token issuance, revoke appropriate grants/sessions, notify Resource Servers of the updated state, and control background workflows. Re-enabling must issue fresh credentials per policy without resurrecting invalidated tokens.
