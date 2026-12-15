# Refreshing Access Tokens and Refresh Token Acceptance Conditions

Access tokens typically have short lifetimes to limit their usability window if leaked and to keep permission state updated across subsequent issuances. Refresh tokens allow clients to request new tokens based on an existing grant and valid session state instead of prompting users to re-enter credentials every time an access token expires.

A refresh token is not an unconditional lifetime pass. Keycloak still checks the client, token, session, subject state, and applicable policies before accepting a refresh request.

## 1. Lesson Objectives

After this lesson, you can:

- Distinguish access tokens, refresh tokens, and application sessions.
- Describe the `grant_type=refresh_token` request and primary acceptance conditions.
- Understand the impact of idle/max limits, user state, client state, and granted scope.
- Design secure token storage and updates when rotation is enabled.
- Handle concurrent refreshes, timeouts, and errors without creating loops or losing new tokens.
- Coordinate refresh with permission checks, re-authentication, logout, and revocation.

The content uses Keycloak in a language- and framework-independent manner. Rotation options, reuse limits, and session behavior must be verified against your actual version and configuration.

## 2. Three Objects with Distinct Purposes

| Object | Purpose | Primary usage location |
|---|---|---|
| Access token | Access APIs per granted audience and permissions | Resource server / API |
| Refresh token | Request new tokens under previously granted conditions | Authorization server's token endpoint |
| Application session | Maintain browser or device logged-in state inside the app | Application or session-managing backend |

Never send a refresh token to business APIs in place of an access token. An API does not need to inspect a credential capable of minting additional tokens just to handle normal requests.

Do not use an ID token as a refresh token or use a refresh token to prove the user just completed MFA. Each type carries its own contract.

### An expired access token does not mean immediate re-login

If the refresh token is still accepted, the client can obtain a new access token. Conversely, a non-expired access token does not guarantee refresh will succeed, because session or client state may have changed.

## 3. Basic Refresh Flow

```text
Client holds refresh token R1
  -> sends request to trusted issuer's token endpoint
  -> Keycloak verifies client, R1, session, and policies
  -> returns access token A2 plus token data per configuration
  -> client updates state safely
  -> uses A2 to call appropriate APIs
```

Illustrative request:

```http
POST /realms/company/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded
Authorization: <co-che-xac-thuc-client-neu-duoc-yeu-cau>

grant_type=refresh_token&client_id=employee-portal&refresh_token=<gia-tri-da-ma-hoa-form>
```

Confidential clients must authenticate using their registered method. Public clients must not be protected with a shared secret embedded in software distributed to users.

PKCE protects authorization code exchange in the corresponding flow; do not assume a standard refresh request must resend `code_verifier` as if exchanging a code. Follow the exact protocol requirements and actually deployed extensions.

### Illustrative response

```json
{
  "access_token": "<access-token-moi>",
  "expires_in": 300,
  "refresh_token": "<refresh-token-duoc-tra-ve>",
  "refresh_expires_in": 1800,
  "token_type": "Bearer",
  "scope": "openid orders-read"
}
```

This response is condensed. Time values are illustrative only, not mandatory Keycloak defaults. `refresh_expires_in` is commonly seen in Keycloak responses and should not be treated as a guarantee that every refresh will succeed up to that exact second regardless of state changes.

## 4. Key Acceptance Conditions

A conceptual validation model:

```text
Client is identified and properly authenticated when required
AND refresh token is valid, right type, and bound to the client
AND token has not lost time or usage eligibility
AND associated session is valid per applicable mode
AND user/identity and client remain permitted
AND request does not exceed granted scope
AND additional policies or constraints are satisfied
```

This is an explanatory model, not a complete list of every internal branch in Keycloak.

| Condition group | Examples to check |
|---|---|
| Client | Right client, authentication method, and current credentials |
| Token | Valid token, right type, untampered, and used within rules |
| Time | Token expiration plus effective session limits |
| Session | Corresponding online SSO/client session or offline session |
| Subject | Account not disabled or missing required status |
| Reuse | Meets rotation config and reuse limits if applicable |
| Scope | Does not expand scope beyond granted permissions |
| Other constraints | Deployed policies or token protection mechanisms |

Do not inspect a refresh token's payload and conclude it is definitely valid. The server can reject it due to external state changes outside the token.

## 5. Binding Refresh Tokens to Clients

A refresh token is issued in the context of a specific client. Never use client A's token to request tokens as client B simply by changing `client_id`.

For confidential clients, the client authentication mechanism must match. A revoked secret or wrong signing key can cause refresh to fail even while the original token still has time remaining.

### Do not pick endpoints from arbitrary data

The token endpoint must come from the application's trusted issuer or configuration. Never send a refresh token to a URL supplied by a caller or an unverified payload.

If multiple issuers are supported, session state must remember the issuer and client that issued the token. Never loop through multiple providers sending a refresh token to see which accepts it.

### Services using client credentials

A service using client credentials typically obtains new access tokens using its own client credentials. Do not assume every grant issues refresh tokens or that every service account follows the same refresh loop as an interactive user login.

Choose token acquisition based on subject type and supported flows, not because a library happens to expose a function named `refresh`.

## 6. SSO Sessions, Client Sessions, and Time Limits

For online sessions, refresh is subject to conditions on the associated SSO session and client session.

Inspect:

- SSO Session Idle and SSO Session Max.
- Effective Client Session Idle and Client Session Max.
- Overrides or inherited values.
- Remember Me mode if used.
- Refresh token timing and conditions.

If a limit has invalidated the session, whether the previous access token expires later or earlier does not restore refresh permission.

### Refresh activity can maintain idle

A valid refresh may count as activity and update applicable timestamps per Keycloak's mechanism. Yet the same session remains subject to max timeout; do not treat every refresh as restarting the entire maximum lifetime.

If an application refreshes automatically in the background, sessions can remain alive without user interaction. Protocol idle alone does not prove user presence.

If policy requires session termination after actual human inactivity, the application must implement additional controls at the session and business layers.

## 7. Offline Access and Remember Me

Remember Me and offline access are not the same mode.

Remember Me can use corresponding online session lifetimes per configuration. Offline access ties to an offline session and separate conditions for approved scenarios.

For offline tokens, inspect limits such as offline idle, offline max when applicable, and related client conditions. Do not use standard SSO idle to infer that all offline tokens expire simultaneously.

### Do not request offline access just to avoid refresh errors

If a client frequently drops sessions due to token mishandling or concurrent refreshes, granting offline access prolongs exposure without fixing the root cause.

It requires a genuine need, an owner, secure credential storage, and a revocation path when the user, device, or integration stops being used.

## 8. Refresh Scope Is Not Self-Upgrade Permission

In a refresh grant, the client must not expand scope beyond previously granted permissions by adding arbitrary new scopes. How the server supports requesting the same or narrower scope must be verified against the protocol and deployment.

Do not treat:

```text
scope=openid admin offline_access
```

in a refresh request as a way to obtain extra administrative permissions or upgrade a normal session to offline access without meeting proper conditions.

If an application needs ungranted permissions or data, use the designed and supported authorization flow, including consent or approvals where applicable.

### Roles can change during a session's lifetime

A newly issued token generated from current state and configuration may reflect different permissions than the old token, depending on applied mechanisms. Do not assume role contents remain constant merely because the client used the same refresh token.

Conversely, do not treat refresh as a guarantee that every permission change has taken effect across every API immediately. Old tokens and permission caches may still exist.

## 9. Refresh Token Rotation

When rotation is enabled, a refresh can return a new refresh token and render the previous one unusable per server rules.

```text
R1 -> successful refresh -> A2 + R2
R2 -> successful refresh -> A3 + R3
```

Keycloak offers options around revocation/rotation and reuse limits, such as Revoke Refresh Token and reuse settings depending on version. Verify real behavior rather than assuming every deployment shares one policy.

### Always handle the newly returned value

If the response returns a new refresh token, store it securely and use it next time per contract. Do not keep using R1 merely because a previous attempt happened to be accepted.

Update access token, refresh token, and generation metadata atomically in one consistent workflow. A partial write should never leave the system holding a new access token paired with a stale refresh token.

### Do not assume all reuse has identical consequences

Different systems have different reuse tolerances or limits. Detecting reuse of an old token can also stem from concurrency or timeouts, not solely from attacks.

Do not assume the server always revokes every session or an entire token family in all cases without checking deployment policy. Design responses based on evidence and verified behavior.

## 10. Concurrent Refresh Is a Common Application Bug

Suppose multiple requests notice the access token is about to expire:

```text
Request A uses R1
Request B also uses R1
```

A may receive R2 and save it successfully. B may fail or receive a different outcome depending on reuse policy. If B handles the error by wiping the entire session or writing stale state back, it can break a session A just refreshed successfully.

### Coalesce to a single refresh per session state

A suitable model:

```text
Same client + session + token generation
  -> only one refresh task running
  -> remaining requests wait for the result
  -> all share the new access token on success
```

If the application runs multiple instances, locks or coordination mechanisms must span across instances appropriately. An in-memory lock inside one instance will not stop two servers from both using R1.

With multiple browser tabs, use mechanisms supported by your SDK or architecture. Never let each tab write tokens blindly to shared storage without conflict control.

## 11. Generation-Based Update Model

A conceptual record:

```json
{
  "applicationSessionId": "<tham-chieu-phien>",
  "issuer": "https://sso.example.internal/realms/company",
  "clientId": "employee-portal",
  "tokenGeneration": 7,
  "accessTokenReference": "<tham-chieu-an-toan>",
  "refreshTokenReference": "<tham-chieu-an-toan>",
  "refreshStatus": "IDLE"
}
```

When refreshing:

1. Read the current generation and acquire corresponding processing ownership.
2. Send the request using that generation's refresh token.
3. On success, update the new tokens and increment generation consistently.
4. Prevent stale results from overwriting newer generation state.
5. Release or finish the waiting state safely.

This is a design model, not a Keycloak representation. Never store plaintext tokens in a store readable by every component merely because a reference field exists.

### Failure from a stale request must not destroy new results

If B fails with R1 while the record has already moved to generation R2, the application must reconcile state before deciding to prompt for re-login. Never loop retrying R1 to test luck.

This does not mean ignoring anomalous reuse signals. Distinguish application concurrency from security incidents using correlation data and designed policies.

## 12. Timeouts and Indeterminate Outcomes

A refresh call can time out after the server already accepted R1 and issued R2. The client receives no response and does not know the new value.

If R1 is no longer eligible, resending it may be rejected. You cannot fix this by fabricating a new refresh token or editing the old token's payload.

Define clear recovery behavior:

- Stop infinite retries using the same indeterminate value.
- Check whether another worker already stored a newer result for that session.
- Respect verified retry capabilities and reuse policy.
- If safe recovery is impossible, end the associated state and trigger an appropriate new authentication transaction.

Never synthesize an authenticated session from unverified data just to avoid disruption. Likewise, do not automatically log out all user clients when a single refresh request times out.

## 13. Choosing When to Refresh

Clients can refresh proactively before access token expiration with an appropriate safety buffer rather than letting concurrent requests fail at the boundary.

Account for:

- Network latency and processing time.
- Clock skew within designed bounds.
- Browser background sleep or temporary device offline periods.
- Multiple requests or tabs sharing state.
- Idle/max and policies against extending sessions unintentionally.

Do not refresh excessively just because tokens can be refreshed. That generates unnecessary load, keeps idle alive, and can hide that the user has left the application.

### Stagger schedules across many clients

Many devices refreshing simultaneously at the exact same mark can cause load spikes. Adding controlled jitter within bounds reduces peak load, provided it does not refresh too late or violate session limits.

Expiration timestamps used for scheduling do not replace real token validity checks by APIs and Keycloak.

## 14. Not Every API Error Calls for Refresh

An API may reject a request due to token expiration, wrong audience, missing roles, or out-of-scope resources. Refresh does not fix all of these.

| Scenario | Appropriate action |
|---|---|
| Access token expired, session still eligible | Refresh may be appropriate |
| Wrong audience | Fix token request context and audience config; do not loop refreshes blindly |
| Missing business permissions | Check permission sources and policies |
| Different tenant | Never attempt to gain access via refresh |
| Infrastructure or business error | Handle per error contract; do not assume token failure |

If implementing retry-after-refresh, cap retry counts and ensure replaying the business request is safe. State-mutating operations may require duplicate-prevention or idempotency mechanisms per the API's design.

Never build an infinite loop: API rejects -> refresh -> resend -> rejects -> refresh forever.

## 15. Classifying Token Endpoint Errors

Error codes such as `invalid_grant` or `invalid_client` must be interpreted alongside stage and evidence, not solely from a display message.

| Error group | Example causes | Appropriate behavior |
|---|---|---|
| Invalid client | Wrong credentials or authentication method | Stop, inspect config; do not rapid-retry endlessly |
| Invalid grant | Stale token, expired session, wrong client, or other states | Reconcile state, handle session, or re-authenticate per design |
| Invalid scope | Requesting scope outside supported conditions | Fix the request; do not treat as lost password |
| Transient/network error | Timeouts, server temporarily unavailable | Bounded retry with backoff when safe |
| Rate limiting | Too many calls | Throttle back; look for runaway schedulers or duplicate jobs |

A single `invalid_grant` does not prove token theft. Nor should it be ignored while continuing to reuse the refresh token forever. Establish a stopping point and investigation workflow if anomalies appear.

User-facing messages can indicate that the session must be re-established, while operational logs preserve sanitized error types and correlation IDs.

## 16. Storing Refresh Tokens

Because refresh tokens can mint multiple access tokens while eligible, they must be protected according to the application model.

### Session-managing backend

The backend can store tokens in an appropriately protected store while the browser holds a session cookie. Secure store permissions, encryption at rest, backups, CSRF protections, and cookies per architecture.

A cookie-authenticated application refresh endpoint still needs protection against unauthorized cross-site requests; `HttpOnly` alone does not replace all CSRF controls.

### Browser or native applications

Use platform-appropriate SDKs and storage mechanisms. Assess XSS, dependency code, extension permissions, or device extraction risks.

Do not solve this by embedding a shared client secret. Never pass refresh tokens to every API the frontend calls.

### General principles

- Send only to trusted token endpoints over verified connections.
- Never place tokens in query strings or repositories.
- Never write tokens into logs, tracing, error reports, or metrics.
- Clean up data when sessions end per policy.
- Restrict who can read or copy them.

## 17. Refresh Is Not Re-Authentication or Step-Up

Refreshing tokens does not prove the user is currently present, entered a password, or completed MFA.

A new access token has a new `iat`, yet the authentication source may be an earlier session. If business logic needs freshness or authentication assurance, check the corresponding evidence and initiate an appropriate authentication transaction when needed.

Never set:

```text
lastUserAuthentication = time of successful refresh
```

if that is not what policy actually means.

Similarly, refresh is not a transaction approval prompt. Approving invoices or changing credentials still requires separate permission and business-context checks.

## 18. Revocation, Logout, and Old Access Tokens

A refresh generating a new access token does not necessarily cause all APIs to reject previous access tokens immediately. Old tokens may still pass verification based on their lifetimes and API policies.

During logout or account offboarding, examine:

```text
Ability to continue refreshing
Keycloak session and client session
Application session
Already issued access tokens
Offline access if present
External credentials or API keys outside Keycloak
```

Blocking refresh prevents minting future tokens through that path, yet does not resolve all existing access.

If APIs need rapid revocation, verification and state architecture must meet that requirement. Never simply increase refresh frequency assuming APIs will automatically learn about all account changes.

## 19. Verification Matrix

| Case | What to verify |
|---|---|
| Access token expired, refresh still eligible | Receives new token and updates state accurately |
| Client A refresh token used by B | Rejected outside client binding |
| Confidential client wrong credential | Does not receive new tokens |
| SSO session idle/max loses eligibility | Refresh handled per session policy |
| Client session expired, SSO remains | Do not assume refresh will definitely succeed |
| User disabled | Does not continue issuing tokens against policy |
| Scope exceeds granted permissions | Does not self-escalate permissions |
| Refresh returns new token | Stores and uses latest value for right generation |
| Two requests refresh simultaneously | Does not overwrite or lose the new token |
| Timeout after sending | No blind retries or sessions created from unknown results |
| API rejects due to missing permission | Does not loop refreshes indefinitely |
| Offline token | Inspect separate limits per mode |
| Background refresh without interaction | Understand impact on idle and presence policy |
| Logout/revocation | Test both refresh and old tokens at APIs |

With rotation and reuse limits configured, test the exact concurrency and counts your application can produce. Do not infer from a single serial test that all tokens can be reused or all sessions revoke identically.

## 20. Observability and Operations

Useful metrics include:

- Refresh success and failure rates by client or flow.
- Token endpoint latency.
- Concurrent refresh tasks per session measured appropriately.
- Errors due to stale generation or post-timeout states.
- Frequency of users forced to start fresh authentication.
- Background refresh traffic and its effect on idle.

Never put access tokens, refresh tokens, session cookies, or client credentials into metric labels. Avoid high-cardinality personal data and identifiers unnecessary for operations.

An error report should show client, expected issuer, stage, state generation, and correlation ID. You do not need raw tokens logged to see that a stale worker just overwrote a newer result.

When changing session policies, reuse settings, or mappers, verify dependent clients and update automated config sources alongside application logic. A small realm change can impact many refresh schedulers.

## 21. Common Mistakes

| Mistake | Correction |
|---|---|
| Refresh token is an unlimited pass | Check token, client, session, and policy |
| Expired access token means unable to refresh | Distinguish lifetimes of the two objects |
| Valid access token guarantees refresh works | Inspect session state and other conditions |
| Using refresh token to call APIs | Send only to appropriate endpoint and purpose |
| New token returned yet old refresh token kept | Update atomically per response |
| Every request refreshes simultaneously | Coalesce and coordinate for shared state |
| Timeout means server never used the token | Reconcile and apply safe recovery |
| Refreshing on every 401/403 | Classify errors per API contract |
| New refresh equals new MFA | Use proper freshness and assurance evidence |
| Blocking refresh stops all old access tokens immediately | Check revocation mechanisms at APIs |

## 22. Self-Assessment Questions

1. How do refresh tokens differ from access tokens in usage location and sensitivity?
2. Which conditions besides expiration can cause a refresh to be rejected?
3. Why must tokens be bound to the right client and issuer in application state?
4. How can background refresh affect session idle?
5. Why is offline access not a fix for concurrent token management bugs?
6. When a response includes a new refresh token, what must the application update together?
7. How can two requests using R1 lose the new state?
8. After a timeout, why can you not be sure R1 was not accepted by the server?
9. Why does refresh not solve wrong-audience or tenant-permission errors?
10. Upon logout, which access paths must be verified beyond blocking further refreshes?

Safe refreshing is a process of managing granted permissions and session state. Send tokens only to trusted sources, satisfy client bindings, persist new results consistently, and control concurrency. When eligibility ends, stop cleanly and re-authenticate through the proper flow instead of trying to extend sessions or escalate permissions with unbounded retries.