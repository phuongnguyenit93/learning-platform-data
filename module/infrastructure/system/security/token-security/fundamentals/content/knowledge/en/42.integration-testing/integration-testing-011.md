# Testing Logout and Revocation

## 1. Logout and Revocation Solve Two Separate Problems

In authentication systems using OAuth 2.0/OIDC, **logout** and **token revocation** are related but not synonymous.

- **Logout at the application (Relying Party, RP):** ends the user's login session at the application, invalidates the RP-side session/cookie, and clears local login state.
- **Logout at the OpenID Provider (OP):** terminates or updates the SSO login session at the identity provider per OIDC protocols. Other applications may receive logout notifications via front-channel or back-channel if configured.
- **Token revocation:** requests the Authorization Server (AS) to invalidate a token or related authorization grant according to the AS's policy and capabilities. OAuth 2.0 Token Revocation is defined in RFC 7009.
- **Session termination:** ends a specific session or group of sessions. A single user may hold multiple sessions across devices and applications.

A UI logout action does not automatically prove that access tokens are invalidated across every Resource Server. Similarly, revoking a refresh token does not necessarily terminate the application's session cookie. You must define which states the product's logout policy intends to terminate, then test each one individually.

For example, a user logs into Admin Console and receives an access token and refresh token. When clicking Logout, the system may need to:

1. Terminate the Admin Console session.
2. Redirect the user to the OP to end the SSO session.
3. Send the refresh token to the revocation endpoint.
4. Invalidate access tokens immediately or within a committed propagation window.
5. Notify other RPs if using OIDC logout.
6. Prevent clients from continuing to use the old refresh token to obtain new access tokens.

These steps reflect a **system policy choice**; not every OIDC/OAuth deployment performs all of them by default.

## 2. State Layers to Observe in Tests

A logout/revocation test may be misleading if it only checks that the browser redirected back to the login page. You must observe state across all relevant components:

| Component | State Before Logout | What to Verify After Logout |
|---|---|---|
| RP local session | Active session | Session invalidated; cookie no longer accepted |
| OP/SSO session | User logged in at OP | OP session ended if required by the logout flow |
| Access token | Valid token | RS rejects per designed revocation mechanism |
| Refresh token | Can request new access tokens | Refresh token revoked or token family invalidated per policy |
| Other OIDC RP sessions | May be logged in via same OP | RPs receive logout notification and end the matching session |
| Token/introspection cache | May cache active state | Cache invalidated or expires within SLA |
| Audit/event store | Contains login history | Records logout/revocation with accurate actor, session, and timestamp |

Not every system uses OP-side sessions, refresh tokens, or back-channel logout. Tests must reflect the actual flows and chosen security contract.

## 3. Setting Up the Integration Test Environment

An integration testing environment should include:

- **Authorization Server / OpenID Provider:** issues access tokens, refresh tokens, and supports configured logout/revocation endpoints.
- **Relying Party (RP):** web application with session cookies and an OIDC client.
- **Resource Server (RS):** API receiving access tokens, with protected endpoints to test whether tokens remain accepted.
- **Session store:** stores RP login state, such as a database or distributed cache.
- **Introspection/revocation state:** when using opaque tokens or stateful JWT checks.
- **A second RP:** used to test logout notifications from the OP across multiple applications.
- **Clock/test time:** supports testing expiry, propagation windows, and clock skew.
- **Audit/event collector:** verifies logout/revocation events and processing outcomes.

Use an AS sandbox or test container whose contract closely matches production. Mocks work for unit tests, but cannot replace integration tests exercising real token families, revocation, OIDC logout, and caching behavior. Never use production accounts, refresh tokens, private keys, or session cookies in fixtures.

### Creating Test Fixtures

Each test should create isolated identities and sessions, for example:

| Fixture | Illustrative Value |
|---|---|
| User | `logout-user-01` |
| RP client | `admin-console-test` |
| RP session | `rp-session-101` |
| OP session ID | `sid-201` |
| Access token | `AT-01` |
| Refresh token | `RT-01` |
| Resource Server audience | `urn:service:admin-api` |
| Second RP | `report-console-test` |

These values are placeholder IDs. Actual test tokens must reside in test memory or dedicated secret fixtures without printing to output. Also create a separate user and a separate session to confirm logout does not accidentally end unrelated sessions.

## 4. Testing Local Logout at the RP

Local logout must invalidate the application's session even when the OP still holds an active SSO session. Basic test flow:

1. Log into the RP via OIDC.
2. Confirm the RP sets a session cookie and grants access to a protected page.
3. Send a logout request to the application's logout endpoint, including a CSRF token if required.
4. Confirm the server-side session is invalidated.
5. Resend the old cookie to a protected endpoint.
6. Confirm the RP forces re-login or returns the appropriate error.
7. Check that the logout cookie is cleared with the configured `Path`, `Domain`, `Secure`, `HttpOnly`, and `SameSite` attributes.
8. Confirm another session of the same user or a different user is unaffected if policy specifies current-session-only logout.

### Local Logout Test Matrix

| Test Case | Action | Expected Result |
|---|---|---|
| Normal logout | Log out from an active session | Session is invalidated |
| Reuse old cookie | Resend old cookie after logout | Not authenticated |
| Clustered session store | Log out on instance A, call instance B | Instance B also rejects old session |
| CSRF protection | Send logout request missing/invalid CSRF token if endpoint requires CSRF | Rejected |
| Repeated logout | Call logout again on an already-ended session | Safe outcome; does not restore session |
| Other user session | Log out user A, check user B's session | Session B remains intact |
| Other device session | Log out one session of user A | Matches current-session vs. all-sessions policy |
| Cookie clearing | Inspect logout response | Cookie cleared with proper scope and attributes |

Never assume the browser clearing a cookie is enough. A client that saved the old cookie can resend it; server-side sessions must genuinely be invalidated when the application uses stateful sessions.

## 5. Testing OIDC RP-Initiated Logout

OIDC RP-Initiated Logout lets the RP request the OP to log the user out. The RP typically redirects the user agent to the logout endpoint advertised in OP metadata, usually `end_session_endpoint`.

Parameters that may appear:

| Parameter | Purpose |
|---|---|
| `id_token_hint` | Hints to the OP which user/RP session to log out |
| `post_logout_redirect_uri` | Registered URI to redirect to after logout |
| `state` | Value used by the RP to correlate the response/redirect with the initial request |
| `client_id` | Identifies the client in certain cases or implementations |
| `logout_hint` | Identity/session hint for the OP to locate the session, if supported |

The RP must use endpoints and rules published by the OP rather than guessing logout URLs. `post_logout_redirect_uri` must match a registered URI per OP policy. Never accept arbitrary redirect URIs from query strings, as that creates an open redirect.

### RP-Initiated Logout Test Flow

```mermaid
sequenceDiagram
    actor U as User
    participant RP as Relying Party
    participant OP as OpenID Provider
    participant RS as Resource Server

    U->>RP: Select Logout
    RP->>RP: Invalidate local session
    RP-->>U: Redirect to OP end_session_endpoint
    U->>OP: Logout request + id_token_hint/state
    OP->>OP: End OP session per policy
    OP-->>U: Redirect back to post_logout_redirect_uri
    U->>RP: Return to post-logout page
    RP->>RP: Verify state and do not create a new session
    Note over RS: Access tokens are revoked only if token policy/mechanism enforces it
```

Tests to execute:

- OP accepts a valid `id_token_hint` and terminates the matching session.
- Valid redirect URIs are accepted; unregistered or slightly mismatched URIs are rejected.
- `state` is preserved across redirects and verified by the RP.
- Logout requests cannot be abused to redirect to arbitrary domains.
- Returning from logout does not create a new RP session.
- If the OP session has already expired, logout still terminates safely per OP behavior.
- If `id_token_hint` is omitted, confirm exact behavior per OP capability and policy; do not assume every OP handles it identically.
- Test whether OP logout affects other RPs via front/back-channel if implemented.

RP-Initiated Logout ends the OIDC/SSO session per protocol. **It is not automatically equivalent to calling the OAuth revocation endpoint for every access token and refresh token.** If tokens must be revoked, the application must execute that separately per policy.

## 6. Testing Front-Channel and Back-Channel Logout

OIDC provides logout notification mechanisms to RPs. They have distinct goals and operational constraints.

### Front-Channel Logout

The OP uses the user agent to invoke the RP's logout endpoint, typically via an iframe or navigation described in metadata. Tests must confirm:

- The RP registered the right front-channel logout URI.
- The OP calls the right RP endpoint and the RP ends the appropriate session.
- The RP handles missing or already-expired cookies/sessions gracefully.
- Logging out one RP does not accidentally clear unrelated sessions.
- Behavior in browsers blocking third-party cookies or iframes is documented; do not assume front-channel always behaves as it does in same-site tests.
- The endpoint performs no sensitive actions on unauthenticated requests outside the OIDC contract.

Front-channel relies on the user agent and browser cookie policies. Integration tests should run in real browsers under relevant cookie settings when this feature is critical.

### Back-Channel Logout

The OP sends a Logout Token directly to the RP's back-channel logout endpoint over a server-to-server channel. The RP must verify the Logout Token per OIDC Back-Channel Logout:

- Signature and issuer must be valid.
- `aud` must contain the RP's client ID.
- `iat` must be checked per freshness policy.
- `events` must contain the standard back-channel logout event URI.
- `nonce` must not appear in a Logout Token.
- The token should include `jti`, and the RP should defend against replay by tracking processed tokens.
- `sub` and/or `sid` must identify the session(s) to terminate per contract.
- Logout notifications must be processed idempotently; receiving the same notification again must not error or cause unintended side effects.

### Logout Notification Test Matrix

| Test Case | Action | Expected Result |
|---|---|---|
| Valid back-channel token | Send valid Logout Token to RP | Matching session is terminated |
| Wrong issuer | Token from untrusted issuer | Rejected |
| Wrong audience | `aud` lacks RP's client ID | Rejected |
| Invalid signature | Modify token after signing | Rejected |
| Missing logout event | Missing valid `events` claim | Rejected |
| Contains `nonce` | Logout Token contains `nonce` | Rejected |
| Unknown `sid` | Nonexistent session ID | Handled idempotently; no session created |
| Subject-only logout | Token has `sub`, no `sid` | Terminates matching sessions per spec/policy |
| Duplicate `jti` | Resend an already-processed Logout Token | No unintended duplicate processing |
| Delayed notification | Valid notification arrives late | Ends only the relevant session; does not affect a newer session |
| Front-channel cookie unavailable | RP receives no cookie inside iframe | Confirm fallback/limitation per design |

When logging out by `sid`, terminate only that specific session. When only `sub` is present, scope may be broader and follows OIDC Back-Channel Logout rules. Tests must verify an app does not accidentally log out all sessions when the notification specifies a single session.

## 7. Testing OAuth 2.0 Token Revocation

RFC 7009 defines the revocation endpoint for clients to ask the AS to revoke tokens. The endpoint must be called over HTTPS with required client authentication.

Illustrative request:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.internal
Authorization: Basic <client-credentials-redacted>
Content-Type: application/x-www-form-urlencoded

token=<redacted-refresh-token>&token_type_hint=refresh_token
```

`token_type_hint` is a hint to the AS about the token type; the AS still identifies the token via its own mechanisms. The token can be a refresh token or an access token if supported by the AS. Never send tokens in URLs/query strings.

A key detail of RFC 7009: a successful response is normally HTTP 200 even if the token is already invalid or nonexistent. This prevents leaking token existence/status. Therefore, **never conclude a token is invalidated from HTTP 200 alone**. Verify actual behavior at the token endpoint and Resource Server per contract.

RFC 7009 also recommends that when revoking a refresh token, an AS supporting access-token revocation should invalidate access tokens issued under the same authorization grant. When revoking an access token, the AS may also revoke the corresponding refresh token. Integration tests should verify this linked behavior per AS capability and contract, while measuring how long Resource Servers take to observe the new state.

### Revocation Test Procedure

1. Request an access token and refresh token for the test client.
2. Call the Resource Server with the access token; confirm the request is accepted.
3. Call the token endpoint with the refresh token; confirm a new access token can be issued.
4. Send the refresh token to the revocation endpoint.
5. Call the token endpoint again with the old refresh token; confirm no new token can be obtained.
6. Test the Resource Server with the old access token per the designed revocation mechanism.
7. If token families exist, verify related tokens are revoked per policy.
8. If the AS supports grant-linked access token revocation, verify related access tokens stop being accepted within the revocation SLA.
9. Send revocation a second time; confirm the operation is idempotent and does not corrupt state.
10. Verify logs/audits contain no raw tokens.

### Revocation Endpoint Test Matrix

| Test Case | Action | Expected Result |
|---|---|---|
| Revoke valid refresh token | Revoke active RT | Endpoint responds per RFC 7009; refresh token is no longer usable |
| Reuse revoked refresh token | Send old token to token endpoint | Rejected, typically with `invalid_grant` |
| Revoke valid access token | Revoke AT if AS supports it | RS rejects per implemented revocation mechanism |
| Revoke unknown token | Send nonexistent token string | Response does not disclose whether token existed |
| Revoke already-revoked token | Resend revoke | Safe/idempotent |
| Wrong client authentication | Client authenticates improperly | Rejected per client authentication policy |
| Missing token parameter | Request lacks `token` | Returns request error per RFC/implementation |
| Unsupported token type | Unsupported token type | Behavior matches AS contract; do not assume revoked |
| Network timeout | Client receives no response | Client does not assume revocation succeeded; safely re-verifies status |
| Concurrent revoke/use | Concurrent revoke and refresh/access requests | Outcome respects ordering/consistency policy; no new access granted after revocation takes effect |

## 8. Testing Access Token Revocation: JWT and Opaque Tokens

How a Resource Server learns a token was revoked depends on the token type and architecture.

### Opaque Access Tokens with Introspection

With opaque tokens, the RS usually calls the AS introspection endpoint (RFC 7662). After revocation, introspection should reflect inactive status within the system's SLA.

Test:

1. Call the RS with a valid opaque token.
2. Confirm introspection returns `active=true` and RS allows the request if scope/audience match.
3. Revoke the token.
4. Call introspection again; confirm `active=false` after the committed propagation window.
5. Call the RS; confirm the token is rejected.
6. If the RS caches introspection results, test cache invalidation or stale limits within SLA.

### Offline-Verified JWTs

If the RS checks only signatures, issuer, audience, and `exp` without centralized state checks, a JWT can remain accepted until expiration even after the AS processes a revocation request. That is an architectural property, not necessarily a test bug.

Early JWT revocation requires additional mechanisms, such as:

- Denylist by `jti` or token fingerprint at the RS/gateway.
- Introspection or token status checks for sensitive endpoints.
- Server-side checked token version/session version.
- Short access token TTLs to bound post-logout usability windows.
- Reliable event invalidation broadcast to RS/caches.

Integration tests must specify the exact **revocation SLA**: immediate, within seconds, within cache TTL, or only upon JWT expiration. Do not write tests demanding instant revocation of offline JWTs if the architecture lacks that mechanism; instead, verify the exact committed boundary.

### Testing Comparison Table

| Criterion | Opaque + Introspection | Offline JWT |
|---|---|---|
| Post-revocation status | Reflected via `active=false` | May remain valid until `exp` |
| Network dependency on AS | Usually yes, unless cached | Not required per request |
| Stale cache | Introspection cache can delay revocation | JWKS/status caches and denylists depend on design |
| Test focus | Introspection status, cache TTL, timeouts | Denylist/versioning, TTL, and revocation bounds |
| Failure mode | AS/introspection unavailable | Key/JWKS or status store unavailable if used |

## 9. Refresh Tokens, Rotation, and Full-Session Revocation

Logout might terminate only one RP session, one OP session, or an entire session/refresh token family. Define semantics explicitly:

- **Current device/session:** ends the active session without affecting other devices.
- **All sessions:** ends the subject's sessions across devices/RPs within policy scope.
- **Revoke current refresh token:** blocks that token from issuing further access tokens.
- **Revoke token family/grant:** blocks all related refresh tokens from further use.
- **Revoke access token:** takes immediate effect only if the RS checks status/denylists or the token has expired.

### Testing Refresh Tokens After Logout

1. Establish a session and token family with current refresh token `RT-1`.
2. Execute logout per the policy under test.
3. Submit `RT-1` to the token endpoint.
4. Confirm the AS refuses to issue a new access token.
5. If rotation already issued `RT-2`, test `RT-2` against the post-logout policy; it must be rejected if the entire family was revoked.
6. If policy logs out only the current session, confirm another session's refresh token continues working.
7. If an old refresh token is replayed after rotation, confirm reuse detection and family revocation per RFC 9700/AS contract.

Testing races between logout and refresh is crucial. If a refresh starts before logout yet completes afterward, the system must define the outcome. Never allow a late refresh response to overwrite logged-out state and save new tokens back to the client. Clients should lock refreshes during logout; AS/session stores must enforce proper update ordering on token families.

## 10. Testing Propagation Across Multiple RPs and Resource Servers

A user may log into multiple applications with the same OP. During global logout, the system can use back-channel logout to notify each RP, and token revocation/status propagation so RS instances stop accepting tokens.

Test topology:

```mermaid
flowchart TD
    OP[OpenID Provider / Authorization Server]
    RP1[Admin Console RP]
    RP2[Report Console RP]
    RS1[Admin Resource Server]
    RS2[Report Resource Server]
    CACHE[Session / Revocation Cache]

    OP -->|Back-channel Logout| RP1
    OP -->|Back-channel Logout| RP2
    OP -->|Revocation / status event| CACHE
    RP1 --> RS1
    RP2 --> RS2
    RS1 --> CACHE
    RS2 --> CACHE
```

Tests:

- Local logout on one RP does not end other RPs if policy specifies local logout only.
- OP global logout sends back-channel notifications to all relevant registered RPs.
- Each RP terminates the right session based on `sid` or `sub`.
- Duplicate notifications do not error or repeat side effects.
- One unavailable RP does not break logout on other RPs; the system retries/queues per policy.
- RS instances using introspection/denylists receive revoked status within SLA.
- Caches across multiple instances do not keep allowing tokens past the propagation deadline.
- User A logging out does not affect User B or a new session created after logout unless required by policy.
- Late-arriving old events do not delete a newer session; use appropriate session IDs/versions and timestamps/policies.

Do not assume OP logout automatically notifies every RP. Test front-channel/back-channel only when both OP and RPs are registered, configured, and support the corresponding profile.

## 11. Behavior-Driven Integration Test Examples

The pseudo-tests below illustrate tests with RP, AS, and RS running in an integration environment. Endpoint names are examples only; replace them with your system's actual contract.

```text
given:
  user = create_test_user()
  rp_session = login_via_oidc(user)
  access_token = rp_session.access_token
  refresh_token = rp_session.refresh_token

when:
  before_logout = call_protected_api(access_token)
  logout_response = rp.logout(rp_session.cookie, csrf_token)
  refresh_after_logout = as.refresh(refresh_token)
  api_after_logout = call_protected_api(access_token)

then:
  before_logout.status == 200
  rp_session.cookie_is_invalid == true
  refresh_after_logout.is_rejected == true
  api_after_logout.matches_configured_revocation_sla
  audit.contains_logout(user.id, rp_session.sid)
```

`matches_configured_revocation_sla` must be specialized per token architecture: for opaque/introspection, check `active=false` after the propagation window; for offline JWT, check denylist or expiration. Never use a single generic assertion across all token types.

### Testing a Revoked Refresh Token

```text
given:
  refresh_token = issue_refresh_token(client, user)

when:
  revoke_response = revoke_endpoint(client, refresh_token)
  refresh_response = token_endpoint(client, refresh_token)

then:
  revoke_response.status == 200
  refresh_response.error == "invalid_grant"
  no_new_access_token_was_issued == true
```

`revoke_response.status == 200` alone does not prove the token was revoked, because RFC 7009 allows success responses for already-invalid or nonexistent tokens. The critical assertions are that the refresh token can no longer request new tokens and the RS enforces the right policy on associated access tokens.

## 12. Testing Failure Modes and Consistency

Logout/revocation often spans multiple components and can encounter timeouts, retries, or delayed message delivery. Test:

| Failure Mode | What to Verify |
|---|---|
| AS timeout during revoke | RP still terminates local session; revocation status is retried/recorded per policy |
| RP misses back-channel logout | OP/RP retries, queues, or alerts; does not report global completion without confirmation per contract |
| Duplicate revocation events | Consumer is idempotent |
| Late-arriving revocation event | Does not resurrect revoked tokens/sessions |
| Session store unavailable | Does not fall back to accepting old sessions for sensitive endpoints |
| Introspection unavailable | Failure mode follows policy; never defaults to `active=true` |
| Cache invalidation fails | Alerts and bounds stale acceptance within SLA |
| Concurrent revoke and refresh | Issues no new tokens once grant/family is invalidated per processing order |
| Browser closed before OP redirect | Local logout still completes; OP logout may remain incomplete and must reflect actual state |
| One RP fails | Other RPs still receive and process logout notifications independently |

### Retries and Idempotency

Revoke and logout notifications must be idempotent: re-delivery must not restore sessions, issue new tokens, or produce misleading audit events. When a client receives no revoke response due to a timeout, never print the token to logs or send it over another channel to debug. Retry with bounds per policy and verify state through protected flows.

## 13. Auditing and Test Completion Criteria

A logout/revocation test must record enough metadata to prove:

- Which actor/subject or client requested logout.
- Related RP client, OP session ID, or RP session ID.
- Revoked token family/session reference (never store raw tokens).
- Request time, effective time, and propagation delay.
- Which Resource Servers confirmed token rejection.
- Which RPs processed front/back-channel logout notifications.
- Refresh token outcome after logout.
- Correlation ID linking logs across OP, RP, AS, and RS.

Never write full access tokens, refresh tokens, ID tokens, Logout Tokens, session cookies, or private keys into logs. You may log `jti`, `sid`, token fingerprints, or hashes per data policy and retention limits.

A test passes when:
1. Local sessions are terminated within the defined scope.
2. OP sessions are terminated if the test requires OIDC logout.
3. Refresh tokens cannot issue new access tokens after revocation/logout per policy.
4. Access tokens are rejected within SLA matching the JWT/opaque architecture.
5. Other RPs handle logout notifications for the exact session when front/back-channel is enabled.
6. No unintended side effects impact other users, tenants, or sessions.
7. Audits and logs leak no credentials.
8. Retries, duplicate notifications, and concurrency never resurrect revoked privileges.

## 14. Common Mistakes When Testing Logout and Revocation

| Mistake | Consequence | Mitigation |
|---|---|---|
| Checking only redirect to login page | Sessions/tokens may still remain valid | Check RP session, OP session, refresh, and RS |
| Confusing OIDC logout with OAuth token revocation | Access tokens remain accepted after logout | Test logout and revocation endpoints separately |
| Revoking only the refresh token | Issued access tokens may still be unexpired | Test access tokens per RS mechanism |
| Expecting offline JWTs to revoke instantaneously | Test mismatches stateless architecture | Define SLA or implement denylist/introspection |
| Checking only HTTP 200 from revocation endpoint | Token may not have existed or been revoked | Attempt refresh and RS calls after revoke |
| Clearing cookies while leaving server-side session intact | Stolen old cookies or session IDs remain usable | Invalidate sessions server-side |
| Logging out one `sid` but wiping all sessions for `sub` | Unintentionally logs out other devices | Test exact session scope |
| Back-channel endpoint skips Logout Token validation | External attackers can forge logout notifications | Check signature, issuer, audience, events, and replay |
| Logout Token replay undetected | Notifications can be reprocessed | Track `jti` and enforce idempotency |
| Introspection cache TTL too long | Revoked tokens remain accepted by RS | Align TTL/invalidation with SLA |
| Race between refresh and logout | New tokens issued after logout | Synchronize client and transaction/token-family state |
| Logging raw tokens for debugging | Credentials exposed | Log metadata and safe fingerprints |

## 15. Comprehensive Test Matrix

| Group | Case | Expected Result |
|---|---|---|
| RP local | Log out and resend old cookie | Session rejected |
| RP local | Log out one session, check another session | Matches current-session vs. all-sessions scope |
| OIDC OP | Valid RP-Initiated Logout | OP processes and redirects to registered URI |
| OIDC OP | Unknown redirect URI or wrong `state` | Rejected / redirect disallowed |
| Front-channel | OP invokes RP logout endpoint | Related session terminated per policy |
| Back-channel | Valid Logout Token | RP terminates matching session |
| Back-channel | Wrong issuer/audience/signature/events | Rejected |
| Back-channel | Duplicate `jti` | No unintended duplicate processing |
| Revocation | Revoke refresh token | Old refresh token cannot obtain new access tokens |
| Revocation | Revoke opaque access token | Introspection/RS rejects within propagation SLA |
| Revocation | Revoke offline JWT | Behavior matches designed denylist/TTL |
| Refresh race | Refresh concurrent with logout | No new privileges issued after revocation per policy |
| Multi-RP | Global logout | RPs receive notifications and end matching sessions |
| Cache | Slow or failed invalidation | Does not exceed stale acceptance SLA |
| Audit | Logout/revocation completed | Metadata recorded; no raw credentials |

## 16. Implementation Checklist

- Distinguish local RP logout, OP/SSO logout, session termination, and OAuth token revocation.
- Explicitly define current-session logout vs. all-sessions logout.
- RP terminates server-side sessions and clears cookies with the right scope.
- RP-Initiated Logout uses `end_session_endpoint` and registered redirect URIs.
- Validate `state` and disallow open redirects.
- Front-channel/back-channel are used only when registered and properly configured.
- Back-channel Logout Tokens have signature, issuer, audience, events, timestamps, and replay verified.
- Revocation endpoint is called over HTTPS with proper client authentication.
- Never infer revocation effectiveness from HTTP 200 alone; test tokens against the token endpoint and RS.
- Opaque tokens/introspection have explicit cache TTLs and propagation SLAs.
- Offline JWTs have denylists/status checks or TTLs aligned with revocation requirements.
- Refresh token rotation/revocation and token families are tested.
- Races between logout, refresh, and revocation are tested.
- Multiple RP/RS instances synchronize state within SLA.
- Audits record actor/session/result without raw tokens.
- Duplicate delivery, retries, timeouts, outages, and failure modes are tested.

## Reference Standards

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, requests, and responses.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking token status at the Resource Server.
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html): RP-initiated OP logout.
- [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html): logout notifications via user agent.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): Logout Tokens and server-to-server notifications.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting refresh tokens, rotation, and reuse detection.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): validating JWT access tokens.
- [Spring Security — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): integrating OIDC login/logout in Spring Security applications.

**Key Takeaway:** Logout terminates sessions within a defined scope; revocation invalidates tokens or authorization grants. A complete integration test checks local sessions, OP sessions, refresh tokens, access tokens at the Resource Server, and logout notifications across RPs, while measuring propagation delay against the architecture's SLA.
