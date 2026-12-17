# Permissions Changing While a Token Remains Valid

## Lesson Objectives

After this lesson, learners will be able to explain why an access token can still be cryptographically valid yet hold stale permissions; recognize changes such as role revocation, account suspension, consent withdrawal, or resource permission changes; select appropriate mechanisms to update authorization decisions; and design predictable permission revocation windows for APIs.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. The content applies at the protocol and general security architecture level, independent of Java, Spring, or any specific framework.

## Why Can Permissions Change While a Token Is Still Valid?

An access token is issued at a point in time and reflects the permissions the authorization server granted at that moment. With self-contained access tokens such as JWTs, claims for scopes, roles, or permissions are typically a snapshot of the grant state when the token was created. After issuance, the token can continue to be accepted until `exp` if the resource server only verifies the signature and local claims.

Meanwhile, business permissions can change at any time:

- An administrator removes a role or permission from an account.
- An employee transfers departments or leaves the organization.
- An account is locked after detecting a compromise.
- A user revokes consent or disconnects an application.
- A client is disabled or a workload is decommissioned.
- A user loses ownership or access rights to a specific resource.
- A policy changes, such as reducing transaction limits or restricting tenants.

Therefore, a token can simultaneously satisfy two conditions: valid signature and unexpired; yet the permissions recorded in the token no longer reflect current policy. APIs must distinguish **token validity** from the **authorization decision**.

## A Valid Token Does Not Equal an Allowed Request

Access token validation answers questions such as whether the token was issued by a trusted issuer, is intended for this API, is unexpired, and has not been tampered with. The authorization decision must also evaluate current entitlements and request context.

| Validation layer | Question | Example |
|---|---|---|
| Token validation | Is the credential valid for this API? | Signature, `iss`, `aud`, `exp`, `nbf`, token type. |
| Token permission | Which scopes/permissions were granted to the token? | `invoices.read`, `invoices.approve`. |
| Current entitlement | Are the principal/client's current entitlements still active? | Is the employee still in the approver group? |
| Resource policy | Does the principal have permission for the specific resource in this context? | Invoice belongs to an assigned tenant and unit. |
| Business constraints | Does the action meet current business conditions? | Invoice unpaid, limit not exceeded. |

An API that only checks the JWT signature and `exp` may accept stale permissions until the token expires. That may be acceptable for certain low-risk functions, but is insufficient for sensitive operations requiring rapid revocation.

## Example of Permissions Revoked Mid-Token Lifecycle

Suppose at 09:00, the authorization server issues an access token with the `payments.approve` scope and a `payment-approver` role claim, expiring at 09:15. At 09:05, an administrator detects account compromise and removes approval permissions.

If the Payments API only validates the JWT's signature, audience, and expiration, the token can still be accepted until 09:15. The token holder can continue attempting to approve transactions during that window.

The system needs a mechanism for the API to learn that permissions changed before token expiration, or to limit the window during which stale permissions can be used. How strict this needs to be depends on the risk of the action and operational requirements.

## Sources of Permission Changes

| Change | Impact scope | Question the API must check |
|---|---|---|
| Role/permission removal | Subject or workload | Is the role/permission still assigned currently? |
| Account lock | User identity | Is the account still permitted to operate? |
| Consent/grant revocation | Client and delegated permissions | Is the grant/token still accepted by the authorization server? |
| Client disablement | Application/workload | Is the client still allowed to call the API? |
| Tenant/department transfer | Data scope | Does the subject still belong to the resource's tenant or unit? |
| Resource ownership change | One or more records | Is the relationship to the resource still valid at request time? |
| Policy change | Action group or system-wide | Does the request still satisfy the new policy? |

Not every change requires revoking all tokens. For instance, changing permissions on a single invoice may only require the API to re-check the relationship to that invoice. Conversely, a locked account or compromised client may require blocking all related requests.

## Mechanisms for Handling Permission Changes

No single mechanism fits every system. Options are commonly combined:

1. Short-lived access tokens.
2. Introspection or online token status checks.
3. Revocation events and cache invalidation.
4. Denylists by token ID or token reference.
5. Authorization version or entitlement version.
6. Current policy checks at the API for sensitive actions.

These mechanisms differ in latency, cost, and consistency requirements. Designs must clearly specify the maximum time during which revoked permissions may still be accepted.

## 1. Short-Lived Access Tokens

Reducing access token lifetime limits the window during which an old token can be used if the API does not perform online status checks. For example, a token living 5 minutes creates a shorter stale-permission window than a 60-minute token.

However, short-lived tokens do not immediately revoke a token when a role is removed. If a token has 5 minutes remaining, an API validating JWTs strictly locally can still accept stale permissions for the rest of that time.

Pros:

- Easy to implement with self-contained JWTs.
- Limits exposure time when a token is stolen or permissions change.
- Reduces dependency on online lookups for every request.

Trade-offs:

- Clients must obtain tokens more frequently.
- Increases load on the token endpoint and requires proper refresh handling.
- Unsuitable if TTL is set too short relative to network latency, processing time, or availability requirements.
- Does not solve immediate permission revocation.

Choose TTL based on risk, API type, and operational capacity. There is no single fixed number right for every application.

## 2. Token Introspection and Online Status Checks

With opaque access tokens or architectures needing current state, the resource server can call the authorization server's introspection endpoint per RFC 7662. The endpoint returns information about the token, including `active` and attributes supported by the provider.

Conceptual request example:

```http
POST /introspect HTTP/1.1
Host: identity.example.com
Authorization: Basic RESOURCE_SERVER_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

token=ACCESS_TOKEN_VALUE&token_type_hint=access_token
```

Example response:

```json
{
  "active": true,
  "client_id": "payments-api-client",
  "scope": "payments.read payments.approve",
  "sub": "user-82a1",
  "aud": "https://api.example.com/payments",
  "iss": "https://identity.example.com",
  "exp": 1796400000
}
```

This is illustrative data. The resource server must authenticate to the introspection endpoint per the provisioned configuration, protect the request, and validate required attributes. `active: true` indicates the authorization server currently considers the token active; the API must still check audience, scope, and resource policies per the contract.

If permissions or the grant are revoked, the authorization server can return `active: false` on subsequent introspection calls once state updates. This mechanism lets the API detect an invalidated token without waiting for `exp`.

### Introspection Trade-Offs

- API requests may incur an extra network call, increasing latency.
- The authorization server becomes an availability and load dependency.
- Caching introspection results reduces load but introduces a stale-data window.
- Behavior must be defined when introspection times out or is unreachable.

For sensitive APIs, online checks per request or very short caches can be used. For lower-risk APIs, longer caching may be acceptable if the maximum revocation delay is explicitly published.

## 3. Revocation Endpoint

OAuth 2.0 Token Revocation per RFC 7009 allows clients to ask the authorization server to revoke a token. Depending on the provider and token type, revocation can prevent the token from being accepted in subsequent status checks.

Example request:

```http
POST /revoke HTTP/1.1
Host: identity.example.com
Authorization: Basic CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

token=REFRESH_TOKEN_VALUE&token_type_hint=refresh_token
```

Revoking a refresh token prevents the client from continuing to use that token to obtain new access tokens. Access token revocation may be supported separately depending on the provider. For self-contained JWTs verified purely locally by the API, recording revocation at the authorization server does not automatically notify the API that the token was revoked. The API needs introspection, denylists, revocation events, or another status-checking mechanism for early enforcement.

Do not conflate three distinct operations:

- Revoking a refresh token.
- Revoking an access token or grant at the authorization server.
- Terminating a local application session.

They can be coordinated, but have different lifecycles and scopes.

## 4. Revocation Events and Cache Invalidation

In distributed systems, the authorization server or IAM system can emit events when permissions change, such as `user.disabled`, `client.revoked`, `grant.revoked`, or `role.removed`. Resource servers consume these events and clear caches or mark tokens/subjects invalid.

Conceptual flow:

```mermaid
flowchart LR
    A[Admin revokes role] --> B[IAM / Authorization Server]
    B --> C[Emit permission-change event]
    C --> D[Resource Server receives event]
    D --> E[Clear cache / update entitlement version]
    E --> F[Next request checks new permissions]
```

Events should contain safe reference identifiers such as subject, client, grant, or version; do not send plaintext access tokens or refresh tokens in messages. Event channels must authenticate producers, protect integrity, prevent replay, and enforce consumer access controls.

### Issues to Handle

- Events may arrive late, duplicated, or out of order.
- Consumers may disconnect and miss events.
- Caches across multiple instances or regions may not clear simultaneously.
- An event may be processed successfully while a local cache still holds stale data.

Therefore, idempotency, sequence/version numbers, retries, dead-letter handling, and full state reconciliation mechanisms are required. For sensitive permissions, do not rely solely on a best-effort event stream with no way to detect lost events.

## 5. Denylist by `jti` or Token Reference

If an access token carries a unique `jti` claim, the resource server can maintain a denylist of revoked token IDs. Upon receiving a request, the API validates the token and checks whether `jti` appears in the blocklist.

Illustrative JWT payload example:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-82a1",
  "aud": "https://api.example.com/payments",
  "scope": "payments.read payments.approve",
  "jti": "token-9f31",
  "exp": 1796400000
}
```

When token `token-9f31` is revoked, the API records that ID in the denylist and rejects requests using that token.

Denylists must retain state at least until token expiration, synchronize across instances, and prevent tampering with update messages. If there is no stable `jti` or tokens are opaque, an appropriate token reference/hash per design can be used; do not store plaintext tokens in the list.

The trade-offs are list size, lookup cost, and synchronization latency. Token-based denylists handle only specific tokens; to block all tokens for a subject or client, subject/client/grant or version-based mechanisms are needed.

## 6. Authorization Version and Entitlement Version

A system can attach a version to the permission state of a subject or client. For example, a token is issued with claim `authz_ver=12`. When permissions change, IAM increments the current version to `13`. The API compares the version in the token against the subject's latest version.

```text
Access token: authz_ver = 12
Current entitlement record: authz_ver = 13

Decision: token contains permissions from an old snapshot; deny or recompute authorization.
```

This approach can block all older tokens for a subject without enumerating every `jti`. However, the API needs access to the current version or a cache with reliable invalidation. If the version is cached too long, the stale-permission window persists.

Versions must be managed by an authoritative source; clients must not increment or set versions. Distinguish profile version, credential version, and permission version if they have separate lifecycles.

## Checking Current Permissions at the API

Even when a token is valid and its scope remains in force, the API still needs to verify resource relationships and current policy. For instance, `documents.read` does not mean a client can read every document; access still depends on tenant, owner, data classification, and sharing status.

For sensitive operations such as fund transfers, granting admin privileges, or exporting personal data, the API can query the entitlement/policy service right before execution. The decision must rely on current data and, if possible, be checked within the same transaction boundary as the business mutation.

Pseudocode example:

```text
function approvePayment(request, accessToken):
    claims = validateAccessToken(accessToken)
    require claims.audience includes PAYMENTS_API
    require claims.scope includes "payments.approve"

    current = authorizationService.getCurrentEntitlements(
        subject = claims.subject,
        client = claims.client_id,
        resource = request.paymentId
    )

    require current.accountActive
    require current.canApprove(request.paymentId)
    require paymentPolicy.allows(request, current)

    executeApprovalAtomically(request.paymentId)
```

This pseudocode only illustrates the validation layers. The API needs to handle errors from the authorization service, protect critical operations against TOCTOU (time-of-check to time-of-use), and log audit decisions without storing tokens.

## Choosing Mechanisms by Risk Level

| Risk level / function | Potentially suitable design | Notes |
|---|---|---|
| Reading low-sensitivity data | Short-TTL JWT and local scope/audience validation. | Max stale-permission window roughly equals remaining TTL. |
| Reading internal data with frequent role changes | Short TTL combined with short introspection/cache or version check. | Set bounds on revocation latency. |
| Operations modifying critical data | Token validation plus checking current entitlements/policies. | Do not rely solely on role claims in JWTs. |
| Financial or administrative transactions | Online permission checks, account status, and appropriate step-up conditions. | May require fail closed when current permissions cannot be verified. |
| Compromised client/workload | Disable client/grant, emit events, block tokens, and rotate credentials. | Coordinate authorization server, APIs, and operations. |

Not every request requires calling a policy service. However, the system must classify actions by risk and explicitly define the maximum acceptable revocation delay.

## Caching and Consistency: Trade-Off Between Speed and Freshness

Caching introspection or entitlement results reduces latency and load on the authorization server. However, the longer the cache lasts, the longer the API may honor stale permissions.

Examples:

- 30-second cache: revoked permissions may continue to be accepted for roughly 30 seconds without other invalidation.
- 5-minute cache: reduces calls to the authorization server but widens the stale authorization window.
- No cache: new state is visible faster, but depends on the availability and latency of the verification service.

Numbers are illustrative only. Account for event propagation, queue backlog, cache replication, and clock skew when setting revocation targets.

Good designs typically combine:

- Short cache TTLs for sensitive permission data.
- Push invalidation when permissions change.
- Periodic pull/reconciliation to repair caches if events are dropped.
- Authoritative versions or timestamps to prevent out-of-order stale events from overwriting newer state.
- Fail closed for high-risk operations when current state cannot be verified.

## Fail Open or Fail Closed When the Permission Service Fails?

If introspection or the policy service is unreachable, the API must have an explicit policy:

- **Fail closed:** deny the action when permissions cannot be verified. Appropriate for fund transfers, permission changes, sensitive data, or irreversible operations.
- **Bounded fail open:** continue relying on the most recent cache for a predefined short window. Consider only for low-risk functions with impact controls.

Do not leave infinite timeouts or allow all requests by default when the authorization service fails. Use short timeouts, circuit breakers, bounded retries, and operational alerts. Fail-mode decisions must be documented in the API's security design.

## Token Revocation Is Not the Same as Resource Permission Revocation

Suppose a user still has the `documents.read` scope, but a document is moved to another tenant. It is not necessarily required to revoke the entire access token. The API can deny access to that document by checking current tenant relationships.

Conversely, if an account is locked, the API may need to deny all requests from that subject even if the token has broad scopes and has not expired. This is where subject-level revocation or entitlement versioning helps.

Distinguish:

- **Token revocation:** the token/grant is no longer accepted.
- **Permission revocation:** a specific permission is removed.
- **Resource authorization change:** the relationship between a principal and a resource changes.
- **Session termination:** a local session or OP session is terminated.

Choose the smallest revocation scope that meets security and business requirements. Overly broad revocation can disrupt users and unrelated integrations.

## ID Tokens Are Not Permission Sources for APIs

ID tokens confirm OIDC authentication outcomes to clients and carry claims about the subject. Business APIs require access tokens scoped to the API's audience. Do not use an ID token to call an API or extract roles from an ID token and assume they represent current permissions.

Even when an access token carries role/permission claims, the API must know under what contract those claims were issued, when they are updated, and whether they must be checked against the current permission source. Claims in a token are data signed by the issuer, but can be a stale snapshot.

## Example: Revoking Payment Approval Permissions

An employee holds a JWT access token with `payments.approve` expiring in 10 minutes. Upon detecting account compromise, an administrator removes approval permissions and locks the account.

A design can execute:

1. IAM updates the account status and entitlement version.
2. The authorization server revokes related grants/refresh tokens if policy requires.
3. IAM emits versioned `subject.disabled` and `permission.removed` events.
4. The Payments API clears the subject's permission cache and updates block status.
5. The next approval request validates the token, then checks the current subject status/version.
6. The API denies the request even though the JWT is unexpired and its signature remains valid.
7. Audits log subject, client, payment reference, policy version, and denial reason; without logging tokens.

If events are delayed or the API loses connectivity to IAM, approval operations must fail closed or rely on synchronized state within a very tight SLA. For low-sensitivity read functions, the organization may accept brief stale caching within an evaluated window.

## Common Design Mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Assuming an unexpired JWT means permissions remain active | Roles were removed yet the API still accepts stale claims. | Combine TTLs, online status, or current policy checks based on risk. |
| Assuming the revocation endpoint makes local JWT validation fail automatically | APIs skipping online status checks may still accept the JWT. | Use introspection, denylists, versions, or short TTLs. |
| Caching introspection results too long | Revoked permissions remain accepted during the cache window. | Set TTLs per revocation target and support invalidation. |
| Relying solely on push events | Dropped messages leave an instance holding stale permissions. | Use versions, retries, dead-letter queues, and reconciliation. |
| Using scopes instead of resource checks | Token has read permission but accesses the wrong tenant/record. | Check ownership, tenant, and policy on each resource. |
| Allowing requests when the policy service times out | Sensitive actions may bypass authorization. | Fail closed for high-risk actions; configure bounded timeouts/retries. |
| Treating refresh token rotation as immediate access token revocation | Already-issued access tokens may remain valid until `exp` or per another mechanism. | Manage access token revocation separately. |
| Using ID tokens for API authorization decisions | Conflates user authentication with resource authorization. | Use access tokens with the right audience and API policies. |

## Design Checklist for Changing Permissions

- Has the API separated token validation from current authorization decisions?
- Has it identified which changes require immediate blocking: account locks, grant revocations, role removals, or resource permission changes?
- Does the access token TTL align with the required maximum revocation window?
- Does the API support introspection or online status checks when needed?
- Do caches have explicit TTLs, invalidation, and reconciliation?
- Are revocation events authenticated, replay-protected, deduplicated, and ordered?
- Is there a `jti`/reference denylist or entitlement version for rapid blocking cases?
- Does the API verify audience, scope, tenant, ownership, and business policy?
- Do high-risk actions check permissions close to execution time?
- Is fail-open/fail-closed behavior decided when the authorization service is unavailable?
- Is the latency from permission revocation to enforcement across all APIs measured and alerted?
- Are logs/audits sufficient for investigation without storing plaintext tokens or credentials?
- Have multi-instance, multi-region, stale cache, and dropped-event scenarios been tested?

## Self-Check

1. Why can a JWT with a valid signature and unexpired timestamp still carry stale permissions?
2. How does token validity differ from an authorization decision?
3. What risk does a short access token TTL limit, and what does it not solve?
4. How does introspection help an API detect revoked tokens? What are its trade-offs?
5. Why does the revocation endpoint not guarantee that an API performing local JWT validation will reject the token immediately?
6. How do a `jti`-based denylist and an entitlement version differ?
7. Why do revocation events need versioning, idempotency, and reconciliation?
8. When the policy service is unreachable, which cases should fail closed?
9. Why does the `documents.read` scope not by itself permit reading every document?
10. Distinguish token revocation, permission revocation, and resource authorization changes.

Permissions can change faster than an access token's lifetime. Explicitly define the maximum revocation delay each API can tolerate, and combine token lifetimes, introspection, invalidation, versioning, and current policy checks according to risk. A request should only be accepted when the token is valid, permissions remain effective, and the action matches the resource and policy at execution time.