# Token expiry: token lifetimes and authorization validity

## 1. Why do tokens need an expiration?

A token is an authentication credential that a client sends to a server to prove or look up a session, identity, or access right. In web applications and APIs, an **access token** is typically issued after login; some systems use a **refresh token** to obtain new access tokens without requiring login on every request.

If tokens could be used indefinitely, an attacker who steals a token could maintain long-term access. Even without theft, a token carrying stale roles could cause an API to grant improper permissions after a user's privileges are revoked or they leave a tenant.

**Token expiry** is the mechanism that limits how long a token is accepted. However, an unexpired token only proves that the credential remains valid under authentication rules. It **does not mean** the user is still permitted to perform every action described in the token.

Example:

~~~text
09:00  An logs in with the REPORT_ADMIN role in tenant Acme.
       The access token expires at 09:15.
09:05  An administrator revokes An's REPORT_ADMIN role.
09:06  An calls POST /reports/13/export with the still-unexpired token.
09:15  The token expires even though An may still maintain another login session.
~~~

If the API only verifies the token's signature and expiration and then trusts the role embedded at 09:00, the 09:06 operation might still succeed. Under a policy requiring immediate permission revocation, this is an authorization flaw.

This lesson belongs to the **Session and token** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, focusing on coordinating expiration checks with the **subject – action – resource – context** model, RBAC, ABAC, object-level ACLs, tenants, server-side policies, auditing, and testing unauthorized access.

Learning objectives:

- Understand the meaning of `exp`, `nbf`, `iat`, time units, and clock skew.
- Distinguish lifetimes for access tokens, refresh tokens, sessions, business permissions, and step-up authentication.
- Properly verify tokens on the server, including signature, issuer, audience, and purpose.
- Design revocation, rotation, refresh, and control of old tokens after role/ACL changes.
- Return appropriate authentication/authorization responses, audit events, and test boundary cases.

## 2. Different lifetimes in the system are not the same

| Object | Meaning of lifetime | After expiration |
| --- | --- | --- |
| Access token | Cutoff for using the token to call protected APIs | Resource server rejects the credential |
| Refresh token | Cutoff for requesting new access tokens | Authorization server rejects refresh |
| Session | Survival limit of the login state | Session is no longer valid even if cookie remains on device |
| Temporary role/grant | Cutoff when a business permission expires | Authorization decisions must no longer rely on that permission |
| Step-up authentication | Trust window of an elevated verification | Sensitive actions may require re-verification |
| Signed download URL | Duration a signed URL is accepted by object store/CDN | Link can no longer be used to download the file |
| Authorization decision cache | Duration an ALLOW/DENY decision may be reused | Must be re-evaluated; must also invalidate early when permission facts change |

**Expiration** is timing out based on elapsed time. **Revocation** is invalidating before expiration, such as after logout or detecting token compromise. **Rotation** is replacing an old token with a new one according to rules, commonly applied to refresh tokens. **Reevaluation** is re-computing permissions after roles, memberships, ACLs, or policies change.

Never conclude that permissions remain valid just because a token has not expired. Authentication answers *who is making the request*; authorization answers *whether that subject is allowed to operate on this resource in the current context*.

## 3. JWT and opaque tokens

Two common implementation models:

- **Signed JWT:** contains claims whose signature and timestamps the resource server can verify under trusted configuration. Standard signed JWTs do not encrypt their payloads; anyone holding the token can read the claims.
- **Opaque/reference token:** an unpredictable string; the resource server queries a session store or introspection endpoint to check whether the token is active, along with its subject, expiry, and relevant scopes.

| Criterion | JWT access token | Opaque token |
| --- | --- | --- |
| Expiry check | `exp` claim after verifying token | Expiry state from authoritative source |
| Offline verification | Possible with appropriate keys and configuration | Typically requires lookup or cached introspection |
| Revocation before expiry | Requires revocation list, session/revision check, or short lifetime | Can update active state centrally |
| Risks | Trusting stale role claims; wrong issuer/audience; key rotation | Stale `active=true` cache or failing to query fresh source |
| Shared control | Authenticate credential, check time, and check current authorization | Same |

Do not store passwords, other access tokens, document contents, or unnecessary personal data in a JWT payload. Regardless of token type, the server must make decisions according to its own policies, never delegating decision-making to browser JavaScript.

## 4. Meaning of `exp`, `nbf`, and `iat`

In JWT, a NumericDate is the number of seconds since the Unix epoch in UTC; values may contain fractional parts per specification. JavaScript's `Date.now()` returns **milliseconds**, so it must be divided by 1000 when comparing.

| Claim | Meaning | Validation rule |
| --- | --- | --- |
| `exp` – Expiration Time | Cutoff after which the token is no longer accepted | Token is expired when `now >= exp` |
| `nbf` – Not Before | Timestamp when the token becomes usable | Reject before `nbf` |
| `iat` – Issued At | Issuance timestamp | Helps check token age and time-since-issuance policies |

For this system's access tokens, a valid `exp` can be required, even though the general JWT specification does not mandate `exp` on every token. Reject tokens missing `exp` when the token profile requires it.

~~~text
now = currentServerTimeInUnixSeconds()

valid_expiry = exp exists AND now < exp
valid_not_before = nbf absent OR now >= nbf

token_time_valid = valid_expiry AND valid_not_before
~~~

Illustrative claims example:

~~~json
{
  "iss": "https://id.example.test",
  "sub": "user-17",
  "aud": "reports-api",
  "iat": 1795856400,
  "nbf": 1795856400,
  "exp": 1795857300,
  "jti": "token-901",
  "tenant": "tenant-acme",
  "scope": "report.read report.export"
}
~~~

`iss` is the issuer, `aud` is the intended audience, `sub` is the subject, and `jti` is the token ID if issued. Timestamps in the example only illustrate format. A signed `scope` claim does not guarantee that roles or ACLs have not been revoked since the token was issued.

**Note:** do not use `iat` in place of `exp`. Having `iat` does not mean the token automatically expires after a client-calculated duration; any additional max-age limit must be a server-side policy enforced consistently.

## 5. Clock skew and leeway

Clocks on the issuer, gateway, and resource servers can drift apart. Some verification libraries allow a small **leeway** (time tolerance) when checking `exp` and `nbf`. For example, a 20-second leeway may cause a token to be accepted slightly before or after the strict boundary, depending on the check.

Leeway selection should be based on measured clock drift and risk level:

1. Synchronize clocks across servers and authentication services.
2. Use UTC Unix time retrieved by the **server**, never trust `clientTime` from the request.
3. Configure consistent rules across gateways, APIs, and related workers.
4. Pick a small tolerance and test exact `exp` boundaries and before/after `nbf`.
5. Never use an overly large leeway as a way to "extend" tokens when client refresh fails.

If the application requires immediate blocking when a role is revoked, `exp` clock leeway cannot replace revocation checks.

## 6. Token validation is more than checking time

An unexpired JWT must still be rejected if the signature is invalid, the issuer is untrusted, or the audience belongs to another API. The resource server must check:

- **Signature:** verify with a proven library; never just `decode` the payload.
- **Algorithm/key:** allowlist algorithms and select keys from a trusted issuer/JWKS; never allow a token to arbitrarily specify its own key or URL.
- **Issuer (`iss`):** matches the configured issuing system.
- **Audience (`aud`):** matches the receiving API; prevent tokens for service A from calling service B.
- **Token purpose/type:** access token meant for the API; do not accept ID tokens or refresh tokens as access tokens.
- **`exp`/`nbf`:** expiration and effective start timestamps, within allowed tolerance.
- **Session/revocation:** whether the token or session has been revoked, per system requirements.
- **Subject/tenant/action/resource:** verify actual permission boundaries before granting business authorization.

~~~mermaid
flowchart TD
  A[Client calls API with credential] --> B[Verify signature type issuer audience]
  B --> C{Credential valid?}
  C -- No --> X[401]
  C -- Yes --> D{exp and nbf valid?}
  D -- No --> X
  D -- Yes --> E[Check session or revocation if needed]
  E --> F{Session still valid?}
  F -- No --> X
  F -- Yes --> G[Verify subject tenant and resource]
  G --> H[Policy evaluates action]
  H --> I{ALLOW DENY ERROR}
  I -- ALLOW --> J[Execute permitted action]
  I -- DENY --> K[403 or 404 per policy]
  I -- ERROR --> L[Fail closed and service error]
~~~

Enforce checks at the server-side **Policy Enforcement Point (PEP)** rather than relying on clients to self-detect expired tokens. The Policy Decision Point (PDP) and permission attribute sources must meet the consistency level required by the action.

## 7. Unexpired token when a role has been revoked

Suppose An holds an access token with `roles:["REPORT_ADMIN"]` issued before an admin revoked the role. The signature remains valid and `exp` is still in the future. If the API uses that claim as-is to permit export, it creates a false-authorization window.

Mitigation approaches:

| Approach | Mechanism | Limitation |
| --- | --- | --- |
| Short-lived access tokens | Old role expires when the token expires | Still leaves a window until expiry |
| Query authoritative membership/roles | PDP fetches current permissions in the tenant | Must handle source errors and latency |
| `authz_revision` or epoch | Compare session/token version with current version | Version must be fresh enough; stale version caches still cause flaws |
| Token/session revocation | Mark credential inactive | All nodes/APIs must enforce consistently |
| Token introspection | Resource server checks token status | Introspection caches may hold stale active status |
| Versioned decision cache | Cache ALLOW by user, tenant, resource, policy revision | Unsafe if dependencies like ACLs or policies are omitted |

No single strategy fits every action. For example, low-sensitivity UI views may tolerate a defined short permission lag. For admin operations, fund transfers, record deletions, or sensitive data exports, permissions generally must be verified **fresh enough at commit time**, not just at request receipt.

The reverse direction also matters: when **an additional role is granted**, old access tokens do not automatically gain new claims. If the API relies purely on claims, the user may need a new token before the new permission takes effect. Both grant propagation delay and revocation delay must be explicitly defined.

## 8. Authorization by tenant, resource, and context

A valid token for tenant Acme does not grant permission to read all documents in Acme, nor does it permit access to Beta's documents. Decisions also depend on RBAC, ABAC, and per-object permissions:

~~~text
allow(subject, action, document, context) =
    validAccessToken(context.token)
    AND activeMember(subject, document.tenant_id)
    AND tenantAllowedByTokenAndSession(context, document.tenant_id)
    AND roleAllows(subject, action)
    AND subject.clearance >= document.classification
    AND (
      document.owner_id == subject.id
      OR document.visibility == "TENANT"
      OR hasObjectGrant(subject, document, action)
    )
~~~

In this example, a client-sent `tenant` is only a scope selection request; the server must verify current membership and the resource's actual tenant. Token expiration never replaces ACL, ownership, or classification checks.

For resources whose existence must be hidden, when a user lacks permission to know about the document, the API may return a generic 404 instead of leaking tenant/owner names. Cases where the user is authenticated yet lacks permission for the action may return 403 per disclosure policy.

## 9. Caches must not be used to bypass expiry

Authentication results or `ALLOW/DENY` decisions can be cached to reduce latency. However, a cached `ALLOW` must never allow processing a request with an expired access token.

Example:

~~~text
09:10  Token valid until 09:15; ALLOW cache TTL=30 minutes.
09:16  API retrieves ALLOW from cache and skips token verification.
       => Bug: token is expired yet the request still succeeds.
~~~

The PEP must verify valid credentials **before using** cached authorization results. The TTL for an entry should be capped at the earliest boundary:

~~~text
cache_ttl <= min(
  access_token_expiry - now,
  session_expiry - now,
  authorization_freshness_deadline - now,
  max_configured_cache_ttl
)
~~~

This is only a **time** limit. If roles, ACLs, memberships, or policies change before expiry, invalidation/revisioning or re-querying a trusted permission source is required. A decision cache key must sufficiently capture subject, action, resource, tenant, permission revisions, and context affecting the decision.

Particularly for sensitive actions, when the revision/PDP source is unavailable, never fall back to a stale `ALLOW` whose correctness is no longer guaranteed.

## 10. Access tokens and refresh tokens have distinct purposes

Access tokens are used to call **resource APIs**. Refresh tokens are used to ask the **authorization server** for new credentials when an access token has expired or is about to expire.

~~~mermaid
sequenceDiagram
  participant C as Client
  participant AS as Authorization Server
  participant API as Resource API
  C->>AS: Log in
  AS-->>C: Access token + refresh token
  C->>API: Send access token
  API-->>C: Response when authentication & authorization succeed
  Note over C: Access token expires
  C->>API: Send old access token
  API-->>C: 401 invalid_token
  C->>AS: Send valid refresh token
  AS->>AS: Check session expiry revoked rotation
  AS-->>C: New token if permitted
  C->>API: Retry per policy
~~~

Never send a refresh token to a resource API in place of an access token. A refresh token does not prove the user has permission to read/edit/delete a resource. It only allows issuing a new access token after the auth server checks state.

Configured durations depend on risk:

| Credential | Guidance |
| --- | --- |
| Access token | Usually short-lived to shrink the token exposure window |
| Refresh token | Bounded lifetime with revocation/rotation mechanisms |
| Session idle timeout | Terminates after a period with no valid activity |
| Session absolute timeout | Ends when session hits max age regardless of activity |
| Step-up evidence | Very limited validity or bound to a specific transaction |

Ranges like "a few minutes" or "a few days" are merely illustrative guidance, **not fixed standards** for all applications. Organizations must define their own policies based on risk requirements and client types.

## 11. Refresh token rotation and replay protection

With **refresh token rotation**, upon a successful refresh, the auth server issues a new token and invalidates the just-used token:

~~~text
RT-1 ACTIVE
  -> refresh succeeds
  -> RT-1 USED, RT-2 ACTIVE

RT-1 is sent again
  -> reject, evaluate reuse/replay per policy
~~~

Must ensure:

1. Check expiration and revocation status of the refresh token before issuing a new token.
2. Bind the refresh token to the client/session and token family if using rotation.
3. Transition the old token to `USED` and create the new token in an **atomic** operation.
4. Handle two concurrent refresh requests: never issue two uncontrolled active successors.
5. Have a reuse detection policy, revoking the family/session when needed, alerting, and requiring re-login.
6. Never write raw refresh tokens into logs, URLs, telemetry, or exceptions.

A common legitimate race: two concurrent API requests receive 401 and each tries to refresh with RT-1. Clients should use **single-flight refresh**, so only one request performs the refresh while others wait for the outcome. The server must still perform atomic checks and distinguish retries/races from replays per its design. Never leave RT-1 indefinitely reusable to "reduce errors."

Refresh tokens **also expire**; rotation does not automatically let a token family live forever. Depending on policy, an absolute age limit on the session/refresh family can be enforced even when tokens are continuously rotated.

## 12. Session expiry: idle timeout, absolute timeout, and logout

In the session cookie model, the browser may store an ID while session state resides on the server. A cookie remaining in the browser does not prove the session is still active.

- **Idle timeout:** the session expires after a period without activity recognized as valid by the system.
- **Absolute timeout:** the session expires upon reaching maximum age, regardless of activity.
- **Revocation/logout:** server state is invalidated prior to expiry.

When both idle and absolute timeouts exist, the session ends at whichever comes first. Do not let polling/background requests extend a session indefinitely unless allowed by policy.

For session cookies, configure HTTPS, `Secure`, `HttpOnly`, appropriate `SameSite`, and CSRF protections for cookie-based flows. Cookie `Max-Age`/`Expires` controls browser storage duration; the server must still enforce its own expiry/session state.

Logout must invalidate the session or refresh token at the authoritative source. Merely deleting browser-side tokens does not revoke copied access tokens. An issued signed JWT may continue to be accepted until `exp` if the resource server lacks revocation or other state/version checks.

## 13. Step-up authentication has its own lifetime

A valid login session may still be insufficient for high-risk actions such as changing a payment recipient, approving a payment, or disabling MFA. Policy may require recently completed **step-up authentication**.

~~~text
canApprovePayment(subject, payment, context) =
    accessTokenValid(context.token)
    AND roleAllows(subject, "payment.approve")
    AND tenantAndLimitAllow(subject, payment)
    AND context.stepUpVerified
    AND context.now - context.stepUpAt <= allowedStepUpAge
    AND approvalMatchesCurrentPaymentVersion(payment)
~~~

`stepUpAt` must be a verified timestamp from a trusted system, not taken from the client body. A fresh access token's `iat` does not by itself prove the user just passed MFA: the token could have been issued silently via refresh.

When high protection is required, step-up or transaction confirmation should be bound to the subject, session, action, and **transaction digest**. If the recipient or amount changes, the prior confirmation is insufficient. Step-up does not replace RBAC/ABAC/ACL authorization checks.

## 14. Signed URLs and share links also expire

An API may issue a signed download URL so a client can fetch data directly from object storage/CDN. A signed URL is a form of **bearer capability**: anyone holding the URL can use it while signature and time constraints hold.

~~~text
09:00  User has permission and receives a file download URL expiring at 09:10.
09:02  User's read permission is revoked.
09:03  URL can still be used at object store if there is no revocation.
~~~

Expiration of the user's access token or revocation of their role does not automatically deactivate an already-issued signed URL. If immediate blocking is required, design reauthorization on the download path, proxy through the server, use revocable references, or accept a defined risk window.

Restrict signed URLs by HTTP method, object, scope, duration, and necessary conditions, and do not log full signed query strings: the URL itself is a replayable credential.

## 15. HTTP responses when tokens expire

In APIs using Bearer authentication, responses should distinguish:

| Case | Appropriate code | Reason |
| --- | --- | --- |
| Missing or expired token | **401 Unauthorized** | Invalid credential |
| Invalid signature, issuer, or audience | **401 Unauthorized** | Unable to authenticate credential |
| Valid token but lacks permission for action | **403 Forbidden** | Subject is authenticated but denied by policy |
| Subject not allowed to know resource exists | **404 Not Found** when required by policy | Hides resource existence |
| Mandatory introspection/PDP fails or times out | **503/appropriate 5xx** | Cannot make a reliable decision; must fail closed |

With the Bearer scheme, 401 should include an appropriate `WWW-Authenticate: Bearer` challenge; `error="invalid_token"` may be provided per applicable contract.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTHENTICATION_REQUIRED",
  "detail": "The authentication session is no longer valid.",
  "requestId": "req-ff20"
}
~~~

Never return 200 with `"tokenExpired": true` in the body for a failed protected API call. Do not expose raw tokens, secret key IDs, stack traces, or internal policies.

A client holding a refresh credential may attempt a bounded refresh and retry the request. For state-mutating requests, if a response is lost after server processing, retries require **idempotency** or result verification to avoid duplicate side effects.

## 16. Server-side enforcement

Do not write custom JWT signing or verification algorithms. Use a trusted library and configure an explicit token profile. The TypeScript snippet below is **pseudocode** explaining processing order, not tied to a specific JWT library's API:

~~~ts
async function readReport(
  bearerToken: string,
  reportId: string,
  requestedTenantId: string
) {
  // Verify signature, alg, issuer, audience, type, exp, nbf.
  const claims = await jwtVerifier.verifyAccessToken(bearerToken, {
    issuer: "https://id.example.test",
    audience: "reports-api",
    allowedAlgorithms: ["RS256"],
    requireExpiration: true,
    clockToleranceSeconds: 20
  });

  // Current authn/authz facts must come from the server.
  const auth = await authzSource.readCurrentContext({
    subjectId: claims.sub,
    tokenId: claims.jti,
    requestedTenantId
  });

  if (auth.kind === "UNAVAILABLE") {
    throw publicError(503, "AUTHORIZATION_UNAVAILABLE");
  }
  if (!auth.sessionActive) {
    throw publicError(401, "AUTHENTICATION_REQUIRED");
  }
  if (!auth.tenantMembershipActive) {
    throw publicError(403, "ACCESS_DENIED");
  }

  const report = await reports.findInTenant(
    reportId, auth.verifiedTenantId
  );
  if (!report) {
    throw publicError(404, "RESOURCE_NOT_FOUND");
  }

  const decision = await policy.authorize({
    subject: auth.subject,
    action: "report.read",
    resource: report,
    context: auth
  });

  if (decision.kind === "ERROR") {
    throw publicError(503, "AUTHORIZATION_UNAVAILABLE");
  }
  if (decision.kind !== "ALLOW") {
    throw publicError(404, "RESOURCE_NOT_FOUND");
    // Assuming a policy that hides report existence.
  }

  return reports.toAuthorizedResponse(report, auth);
}
~~~

This is illustrative; `jwtVerifier.verifyAccessToken` must genuinely verify signature, issuer, audience, type, and timestamps before returning trusted claims. Never merely call `decode(token)` and compare `exp`.

`authzSource` also requires consistent policy when permissions change. For data-mutating actions, consider re-checking permissions at commit time to prevent TOCTOU (time-of-check to time-of-use). When tenant membership is revoked while general login remains valid, that is typically an **authorization** case (403/404), not automatically 401.

## 17. System failures: avoid falling back to stale tokens or permissions

Distinguish:

~~~text
INVALID CREDENTIAL:
  expired exp, wrong signature, revoked token -> 401

DENY AUTHORIZATION:
  valid token, role/ACL/tenant disallows -> 403/404

ERROR/INDETERMINATE:
  unable to verify required session, policy, or revocation
  -> fail closed, return appropriate service error
~~~

If the introspection endpoint is unavailable, do not assume `active=true` from a cache past its trust bound. If the PDP times out, do not accept a stale `ALLOW` when the action requires current permissions. Do not cache `ERROR` responses as a long-TTL `DENY` causing the system to keep rejecting requests after recovery.

In systems with a degraded mode, allowed actions, acceptable staleness windows, and risks must be explicitly defined. Sensitive actions must never fail open.

## 18. Key rotation and token expiry

When JWTs are signed with keys, the system needs a **key rotation** mechanism. This is a distinct event from token expiry:

- An unexpired token signed by a key revoked due to secret compromise may need to be rejected immediately.
- During routine key rotation, the issuer may retain the old key for an appropriate grace window to verify previously issued tokens, per security policy.
- Resource servers caching JWKS must manage key lifecycles and authenticate key retrieval sources.
- Never fetch keys from a URL supplied by a token header or trust any algorithm the header declares.

Never "fix expired token errors" by disabling signature verification or dropping `exp`. If a signing key incident occurs, follow procedures to revoke, reissue, and monitor affected sessions.

## 19. Auditing token lifecycle without storing credentials

Useful events include:

- `token.issued` with token type, subject reference, client, `issued_at`, `expires_at`, session reference.
- `token.refresh_succeeded`, `token.refresh_denied`, and `token.reuse_detected` with internal reason codes.
- `token.revoked` or `session.revoked` with actor, target reference, and timestamp.
- `authz.membership_changed` with tenant, role, before–after revisions, and modifier.
- `authorization.decision` with subject, action, resource, tenant, policy version, result, and request ID.

**Never log** raw access tokens, refresh tokens, session cookies, OTPs, private keys, or full signed URLs. Controlled IDs/fingerprints can be used to correlate events. Restrict audit log readers and set appropriate retention.

Example metrics:

~~~text
access_token_rejected_total{reason="expired"} 104
refresh_token_requests_total{outcome="success"} 83
refresh_token_requests_total{outcome="replay_detected"} 2
authorization_denied_total{reason_group="role_revoked"} 9
~~~

Do not use raw user IDs or token IDs as metric labels because they can disclose data and cause massive cardinality.

## 20. Testing expiry and authorization

To test accurately, use a **controlled clock** and test tokens signed with valid keys. Create fixtures for two tenants Acme/Beta, An with the ADMIN role in Acme, Binh with only VIEWER, a document with a custom ACL, plus a mock PIP/PDP capable of timing out or changing permissions mid-request.

| Scenario | Expected result |
| --- | --- |
| Token with `now < nbf` | Rejected before effective start time |
| Token with `now < exp`, valid signature and claims | Passes authentication; must still check resource permissions |
| `now == exp` | Expired per standard rule; if leeway configured, verify exact tolerance |
| `now > exp` beyond leeway | 401, no side effects |
| Token missing `exp` when profile requires it | Rejected |
| Wrong type for `exp` or milliseconds instead of seconds | Rejected per profile validation |
| Wrong signature, issuer, audience, or token type | 401 even if token has not expired |
| JWT has old admin role but role was revoked | Admin action not executed per revocation requirement |
| User in Acme sends Beta resource ID | No cross-tenant bypass; no Beta metadata leaked |
| Access token expired while refresh token unexpired | API returns 401; refresh only through auth server |
| Refresh token expired or revoked | No new token issued |
| Refresh token reused after rotation | Reuse handled per policy |
| Two concurrent refreshes | Atomic rotation; no two active successors created illegally |
| Session idle or absolute timeout | Session no longer valid despite cookie remaining |
| Logout followed by reusing old token | Handled according to designed revocation mechanism |
| Valid token but ACL/clearance insufficient | DENY per policy; resource not disclosed |
| Cached ALLOW alive past `exp` | Expired token must not be accepted |
| Mandatory PDP times out | No execution; safe failure, never fail open |
| Step-up evidence expired | Re-verification required |
| Role revoked while transaction is running | Permissions re-checked at commit point per policy |
| Signed URL unexpired after role revocation | Behavior matches defined capability revocation model |

Invariants to automate:

~~~text
assert accepted_token_implies_verified_signature_issuer_audience_type
assert accepted_token_implies_time_claims_valid_under_configured_policy
assert expired_access_token_cannot_authorize_protected_action
assert authorization_allow_requires_current_subject_action_resource_context
assert refresh_rotation_has_at_most_one_active_successor_per_use
assert cross_tenant_access_requires_verified_membership
assert denied_sensitive_action_has_no_business_side_effect
~~~

Do not limit testing to unit tests on `exp`; run integration tests covering real APIs, caches, node clocks, concurrent refreshes, and revoked permissions. Timestamp boundary tests must use the same leeway configuration as production.

## 21. Practical exercise and checklist

**Prompt:** Build `GET /reports/{id}` and `POST /reports/{id}/export` for tenants Acme/Beta. `REPORT_VIEWER` can read; `REPORT_ADMIN` can read and export. Reports may have ACLs/clearances. Access tokens carry `exp`, `iss`, `aud`, and `sub`. Sessions and refresh tokens have separate expirations.

Practice requirements:

1. Design server-side token verification middleware covering signature, alg, issuer, audience, token type, `exp`, and `nbf`.
2. Write `authorize(subject, action, resource, context)` checking current role, tenant, clearance, and ACL.
3. Use revisions or introspection to handle JWTs carrying stale roles after permission revocation; state consistency requirements explicitly.
4. Design atomic refresh rotation, client single-flight refresh, and replay detection policy.
5. Check expiry and revocation before using cached ALLOW; bound the lifetimes of signed URLs, sessions, and step-up auth.
6. Define HTTP 401/403/404/503 responses and credential-free audit events.
7. Test boundary timestamps, wrong issuer/audience, revoked roles, cross-tenant access, concurrency, and PDP failures.

**Pre-deployment checklist:**

- Do all protected endpoints verify the token before using cached permissions?
- Is `exp` required with the right type, compared in seconds against the server clock?
- Is clock tolerance bounded, measured, and tested?
- Are access tokens, ID tokens, and refresh tokens separated by purpose?
- Are unexpired tokens re-evaluated per policy when roles/ACLs/tenants change?
- Do session/logout and token revocation take effect across all necessary APIs?
- Does refresh rotation prevent replays and handle concurrent requests?
- Do HTTP responses and client refresh logic avoid loops or retries causing duplicate side effects?
- Do logs include issuance/expiration timestamps without storing raw tokens?
- Do sensitive actions re-check permissions at commit time?

**Takeaway:** `exp` bounds when a token is accepted; it does not prove business permissions remain valid. A secure request must **verify token and time on the server**, then **authorize on subject–action–resource–context** with sufficiently fresh roles, memberships, tenants, and ACLs. Access tokens, refresh tokens, sessions, step-up proofs, and caches each have separate lifecycles; expiry must work alongside revocation, rotation, auditing, and testing to prevent the use of stale permissions.
