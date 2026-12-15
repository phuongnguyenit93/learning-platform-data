# Refresh Tokens, Retries, and Avoiding Login Loops

## 1. Three Distinct Actions Often Mixed Together

When an API call fails, an application may need to obtain a new access token, retry the request, or ask the user to log in again. These are three distinct actions and should not be chained into an unbounded automatic loop.

| Action | Purpose | Typical Condition |
| --- | --- | --- |
| Token refresh | Request a new access token within the granted session and scope | A refresh token remains usable per policy |
| Request retry | Re-attempt an operation that was interrupted or temporarily rejected | Grounds exist that retrying is appropriate and safe |
| Re-login | Restore or step up authentication via an interactive flow | Session cannot continue or business logic requires fresh interaction |

An API returning `403` due to missing permissions cannot be fixed by refreshing continuously. A few seconds of network loss also do not prove the user was logged out. Conversely, a conclusively rejected refresh should not be retried forever.

This lesson uses Keycloak as the authorization server and focuses on coordinating token lifecycles in web, backend, or native applications, independent of language or framework.

## 2. What Can a Refresh Token Do?

Access tokens are used to access APIs. Refresh tokens are used at the token endpoint to request new access tokens per supported grants.

An illustrative request for a public client:

```http
POST /realms/company/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&client_id=training-mobile&refresh_token=<current-refresh-token>
```

Confidential clients must authenticate via their configured method. Never ship a backend secret down to the browser or a native app package.

The PKCE verifier from the authorization code exchange step is not a reusable secret for every refresh. Each step must obey its corresponding grant contract.

Refreshing does not arbitrarily expand permissions and does not mean the user just re-entered a password or completed a new MFA challenge. If an operation requires fresh authentication, an interactive flow and appropriate authentication context checks must be used.

In Keycloak, whether refreshing can continue is affected by session limits and related client, realm, token, or revocation configurations. A refresh token is not a guarantee of infinite login.

Service account `client_credentials` flows typically acquire new access tokens using client credentials rather than relying on refresh tokens. Do not mechanically apply user-session management patterns to all machine-to-machine tokens.

## 3. Managing Sessions with Explicit States

A state machine helps prevent each request from making conflicting redirect or refresh decisions independently.

```mermaid
stateDiagram-v2
    [*] --> SignedOut
    SignedOut --> Authenticating: User initiates login
    Authenticating --> Active: Valid OIDC result
    Authenticating --> SignedOut: Cancelled or terminal error
    Active --> Refreshing: New access token needed
    Refreshing --> Active: Refresh succeeded
    Refreshing --> TemporarilyUnavailable: Temporarily unable to proceed
    TemporarilyUnavailable --> Refreshing: Controlled retry when appropriate
    Refreshing --> ReauthenticationRequired: Unable to continue session
    Active --> ReauthenticationRequired: Session revoked or fresh requirement
    ReauthenticationRequired --> Authenticating: Start an interactive flow
    Active --> SignedOut: Logout
    Refreshing --> SignedOut: Logout or local revocation
```

`TemporarilyUnavailable` does not permit sending an expired token to bypass errors. It indicates the application lacks evidence that identity must be terminated, yet cannot execute calls requiring a new token yet.

A `403` error on one resource is typically an authorization result for that request, not a reason to force the whole application into re-login.

Session state must be managed centrally per actual session. Never use a single global refresh flag across all users on a multi-user backend.

## 4. Proactively Refreshing Near Expiration Without Self-Inflicted Load

An application can refresh slightly before access token expiration to reduce rejections due to transit and processing time.

This margin differs from API clock tolerance. Clock tolerance is leeway when the API validates timestamps; the proactive refresh margin is a client scheduling decision.

Compute expiration from token responses and data properly processed by the library. `expires_in` is a duration, whereas `exp` is a point in time; never mix seconds with milliseconds.

A common bug:

```text
Access token lives 60 seconds
Application refreshes 120 seconds early
Every new token is immediately considered about to expire
Application refreshes continuously
```

Choose a buffer smaller than the token lifetime and test short-lifetime configurations. Avoid letting every opened UI component spawn its own independent refresh timer.

Backgrounded or suspended applications cannot guarantee timers fire on time. Upon resuming activity, inspect token state and coordinate refresh rather than assuming timers ran.

Never use the device clock to decide whether an API must accept a token; the API still checks time using the server clock. The client only schedules and handles outcomes per contract.

## 5. Single-Flight: One Refresh per Session at a Time

Suppose three requests simultaneously detect the token is near expiration. If all three use the current refresh token to refresh, they can collide when the server enforces rotation or reuse limits.

Single-flight pattern:

```text
Request A -> initiates refresh
Request B -> awaits A's refresh result
Request C -> awaits A's refresh result

Refresh succeeds -> A, B, C use the new token state
Refresh fails    -> A, B, C receive the same classified outcome
```

Pseudocode:

```text
function getUsableAccessToken(session):
    if session is signed out or revoked:
        fail with reauthentication required

    if current access token is sufficiently valid:
        return current access token

    if refresh is already in progress for this session:
        return await that refresh result

    start one coordinated refresh attempt
    try:
        result = await refreshCurrentSession(session)
        return result.accessToken
    finally:
        release refresh coordination and wake waiting callers
```

`finally` must release coordination state even if the network fails or the user logs out. An unreleased promise or lock can leave all subsequent requests hanging indefinitely.

Lock scope must match the exact session. Keying only by subject can mix two sessions, two clients, or two issuers for the same user. Use the internal session identifier and appropriate context.

On multi-node backends, single-node in-memory locks are insufficient. Shared coordination, conditional updates, or an equivalent mechanism suited to the session store is needed. On apps with multiple workers or tabs sharing session state, account for actual contention scope as well.

## 6. Rotation and Consistent Token State Updates

Depending on Keycloak configuration, refresh may return a new refresh token and enforce reuse limits. Never assume an old token can always be reused.

A classic race condition:

| Step | Request A | Request B |
| --- | --- | --- |
| 1 | Reads refresh token `R0` | Reads refresh token `R0` |
| 2 | Refresh succeeds, receives `R1` | Not yet sent or still in flight |
| 3 | Saves `R1` | Sends `R0` and may be rejected |
| 4 | Session already has fresh data | Logs out entire session if error handling lacks coordination |

Exact outcomes depend on server policy, yet the example shows why individual requests must not act as independent owners of the refresh token.

After a successful refresh:

- Save the new access token and its corresponding expiration metadata.
- If a new refresh token is returned, replace the current token per the protocol contract.
- If no new token is returned, retain or handle the current token per contract; do not delete it simply because an optional field is absent.
- Update state via a consistent operation, avoiding overwriting new data with an old session snapshot.
- Ensure the session was not logged out or revoked while awaiting the response.

A session version or generation number can prevent a late refresh response from resurrecting a closed session.

Calling Keycloak and writing to the session store do not automatically form an atomic cross-system transaction. If the server rotated the token yet the app lost the response or failed to persist, state can become ambiguous. The design must define recovery or re-login; do not promise that distributed locks eliminate every case of this ambiguity.

## 7. Classifying Errors Before Deciding to Retry

| Error or Signal | Interpretation | Handling Approach |
| --- | --- | --- |
| No eligible refresh token | No way to continue current grant via refresh | Transition to interactive prompt when needed |
| `invalid_grant` at token endpoint | Refresh token or grant no longer accepted, or related binding issue | End session continuation per policy; do not retry infinitely with the same data |
| `invalid_client` | Client configuration or credentials rejected | Investigate configuration or secret; repeated user login usually will not fix it |
| `invalid_scope`, unsupported grant | Request or protocol config mismatch | Fix integration rather than running continuous login loops |
| Timeout or connection drop | Request may not have been sent or server processed it and response was lost | Handle ambiguity and retry within actual safety bounds |
| HTTP `429` | Rate limited | Respect appropriate guidance like Retry-After, cap total attempts |
| HTTP `5xx` | Service or infrastructure error | May wait or retry within bounds if request semantics allow |
| API returns `403` | Usually authenticated but lacking permission | Display or handle permission denial; do not auto-refresh repeatedly |

HTTP status codes and OAuth errors must be read together per endpoint. Do not assign one universal meaning to every `400` or `401` from every server.

Do not assume every transient error allows resending an old refresh token. With rotation, a timeout after server processing differs completely from a connection failure before the request was sent.

If a deployment provides a reuse window or recovery mechanism, understand and test it. Never loosen rotation policies just to hide an application race condition.

## 8. Retries Must Have a Budget and Stop Condition

A retry policy must bound:

1. Attempt count.
2. Total wait duration for the request or processing session.
3. Maximum backoff interval.
4. Which conditions are eligible for retry.
5. Which condition terminates and returns control to the user or caller.

Exponential backoff and jitter can dampen request bursts, yet they do not make an unsafe operation safe. Nor should waiting last so long that UI requests hang without clear status.

Respect the caller's deadline and stop waiting when the caller no longer needs the result. Cancelling one request should not necessarily abort a shared refresh awaited by other requests; coordination must separate those two scopes.

Do not let retries across multiple layers multiply unexpectedly:

```text
HTTP client retries 3 times
Middleware retries 3 times
Job runner retries 3 times
=> one need can produce far more than 3 actual calls
```

Define which layer owns retries and observe total outbound attempts. For conclusive configuration errors, fail clearly and stop.

## 9. Do Not Refresh on Every `401`, Do Not Re-Login on Every `403`

When an API returns `401`, verify whether it is a trusted API and whether the error relates to the current access token. Wrong issuer, wrong audience, or misconfigured signatures will not fix themselves by refreshing under the same configuration.

A pattern for business APIs:

```text
Send request using token obtained via session manager
If succeeded:
    return result
If rejected for a recoverable token reason per contract:
    perform a single coordinated refresh or new token fetch
    resend request only if resending is safe
If still failing:
    return classified error, do not loop further
If lacking permission:
    return permission denied result
```

Track recovery attempts in the request context so interceptors do not recursively call themselves forever. The token endpoint and login-management endpoints must never go through the same "on error, refresh" branch in a recursive way.

Never send tokens to an arbitrary origin and interpret that origin's `401` as an instruction to fetch a new token. Target API lists must be controlled.

If a new token still lacks the required audience or permissions, the application must surface an appropriate configuration or authorization error. Do not keep refreshing until the user closes the browser.

## 10. Resending Write Requests Requires Checking Side Effects

Obtaining a new token is not enough to conclude every request can be replayed.

| Request | Consideration |
| --- | --- |
| Read-only query per contract with no side effects | Usually easier to retry, still requires bounds |
| Creating an order or payment | May already have been processed even if response was lost |
| Sending email or creating a job | Retrying can create duplicate side effects |
| Streaming upload | Body may no longer be replayable or may have been partially received |

If the API rejects authentication before any side effects per contract and the client clearly receives that response, resending after getting a new token can be appropriate. A timeout or lost response after sending the request is a different state: the server may have executed the operation.

For operations needing deduplication, use idempotency mechanisms supported by the API and enforced properly server-side. An idempotency key is meaningful only if the server binds it to the caller, operation, and payload properly and handles it consistently.

Never construct a new request with different data under the same key, nor assume any HTTP method is always safe merely because a library offers a retry toggle.

## 11. Common Causes of Login Loops

### Session No Longer Usable Yet Old Cookie or State Persists

The application receives `invalid_grant`, redirects to the login page, and then evaluates the old cookie as still logged in. It returns to the page needing a token, refresh fails, and the cycle repeats.

Mark or revoke unusable session state before initiating a new interactive flow. Clean up related data per policy.

### Callback Subjected to Login-Required Middleware

An OIDC callback that has not completed gets intercepted by middleware and redirected to a new login, preventing the old transaction from ever finishing.

Design login, callback, logout, and error routes according to their roles. They still require protocol and input checks, but must not enter the wrong protection guard at the wrong stage.

### Missing Permission Treated as Unauthenticated

The user logs in successfully yet lacks a required role. The application redirects back to Keycloak; SSO immediately returns the same user; permissions remain missing.

This is an authorization denial. Display an appropriate status or permission-request workflow instead of prompting re-login infinitely.

### Audience or Issuer Mismatch

Every fresh token carries the same misconfiguration, so logging in again will not change the API outcome. Break the recovery loop and investigate the token contract.

### Failed Callback Immediately Re-Initiates Itself

Invalid state, nonce, PKCE, or redirect URI must end the failed transaction cleanly. If an error callback always opens a new login, users only watch the browser bounce back and forth.

Give users a clear stopping point and action. Never loop infinitely in the name of "self-healing the session."

## 12. Background Requests Should Not Receive Unintended HTML Redirects

A web backend can redirect when a user navigates to a page requiring login. However, API calls from the UI usually need structured responses.

Example:

```json
{
  "code": "reauthentication_required"
}
```

This is an illustrative application code. The client should recognize that the session requires interaction, halt subsequent requests, and coordinate one login action rather than letting every request open a window.

If an API redirects to login HTML and the HTTP client automatically follows redirects, the UI may receive `200` containing HTML and throw a JSON parse error. That failure is not a protocol refresh failure, yet it easily triggers a bogus recovery loop.

Post-login return destinations must be validated and must not loop back to login or callback indefinitely. Never accept an allowlist-external URL simply because it accompanied an expired-session state.

## 13. Logout and Late Refresh Responses

An important race condition:

```text
1. Refresh starts
2. User logs out or switches accounts
3. Application clears the old session
4. Old refresh returns new tokens
```

If step 4 blindly saves tokens into current state, a logged-out session can be resurrected or old-account tokens can bleed into the new account.

Use a session generation or transaction ID to validate before accepting the response. On logout, mark the old session non-updatable; awaiting requests must receive the corresponding outcome.

When multiple tabs share login state, synchronize logout or session-change notifications via an appropriate mechanism. Never broadcast raw tokens across notification channels merely to announce that the session changed.

If logout requires revocation at Keycloak, execute it per supported protocol mechanisms and configuration. Clearing local tokens remains a separate task to complete; remote call outcomes should not allow old tokens to continue being used arbitrarily.

## 14. Operational Observability Without Leaking Credentials

Useful metrics include:

- Refresh counts grouped by outcome and reason category.
- Token endpoint latency.
- Number of requests awaiting the same refresh.
- Retry counts and limit-hit counts.
- Number of sessions transitioning to re-authentication required.
- Unusual redirect chains or callback failures.

Never use raw access tokens, refresh tokens, or real session IDs as metric labels or log contents. Avoid high-cardinality labels; use dedicated correlation IDs for investigation when needed.

A spike in `invalid_client` usually points to client configuration or secret rotation. A spike in concurrent refreshes can indicate missing coordination. Repeated successful logins followed by API rejections can point to audience or permission errors, not password failures.

Record application versions, relevant configurations, and timestamps of Keycloak changes for correlation. Never log full token responses for "easier debugging."

## 15. Lifecycle and Retry Testing Matrix

| Test Case | Expected Result |
| --- | --- |
| Token near expiration, single request needs it | Refreshes exactly once as needed |
| Multiple requests concurrently need a new token | Shares a single refresh per session |
| Two users refresh concurrently | Does not mix tokens or locks between sessions |
| Server returns new refresh token | New state persisted consistently |
| Refresh response lost or token persistence fails | Handles ambiguous state per design without infinite loops |
| Refresh definitively rejected | Transitions to appropriate state and stops using stale data |
| Wrong client secret | Does not open user login loops to mask configuration errors |
| API returns `403` for missing permission | Does not refresh or redirect continuously |
| API returns `401` after one recovery attempt | Stops per request budget, returns clear error |
| Token endpoint itself returns an error | Not recursively refreshed by an interceptor |
| Write request may have been processed before response loss | Does not create duplicate side effects outside idempotency contract |
| Logout during refresh | Late response does not resurrect session |
| Account switch while old request is in flight | Does not store old tokens into new session |
| Callback error or misconfigured middleware | Reaches a clear stop without infinite redirects |
| Keycloak temporarily unavailable | Bounded backoff without bypassing authentication |
| Token lifetime shorter than refresh margin | Does not trigger an immediate continuous refresh loop |

Refreshing lets an application continue a valid session; retrying handles failures eligible for re-attempt; re-login restores interactive context when needed. Keeping these three decisions separate, coordinated, and bounded makes systems more stable while preserving authentication and authorization boundaries.