# Invalid refresh token, expired session, or concurrent requests

## 1. Scenario and objectives

An application operates normally, then begins receiving errors when refreshing access tokens. Users may be logged out after a few minutes, fail only when opening multiple tabs, or hit a situation where one refresh request succeeds yet the application immediately clears the session anyway.

A message like `invalid_grant` is not enough to conclude the cause. It can relate to an expired token, an invalidated session, a token belonging to another client, an old token being reused, or authorization conditions no longer being met.

This lesson helps learners:

- Distinguish lifespans of access tokens, refresh tokens, and Keycloak session types.
- Interpret token endpoint errors in the right context.
- Diagnose impacts of refresh token rotation and concurrent requests.
- Design coordinated refresh logic, consistent state persistence, and bounded error handling.
- Test lost responses, multiple tabs, and multiple application instances.

The content focuses on general IAM and OAuth/OIDC mechanics, independent of programming language or application framework.

## 2. What does a refresh token do and not do?

An access token lets a client call a resource server within its granted scope. A refresh token is sent to the authorization server to request new tokens per active policy.

```text
Client ── access token ──> API
Client ── refresh token ──> Keycloak token endpoint
```

Do not send refresh tokens to business APIs as routine access credentials. Do not use an ID token in place of a refresh token.

Clients must treat refresh tokens as privileged secret strings, regardless of whether the token looks structured like a JWT. Do not rely on self-decoding payloads to decide whether a token will definitely still be accepted; the authorization server alone knows session state and server-side conditions.

### 2.1. An expired access token does not always require re-login

A short-lived access token expiring is normal. If the refresh token and associated session remain valid, the client can request new tokens without asking the user to re-enter credentials.

Conversely, a still-unexpired access token does not prove the refresh token is still usable. The session may have been terminated or refresh permission revoked. An API performing local JWT validation might not detect that change immediately; behavior depends on the deployed enforcement mechanism.

### 2.2. Refresh is not an unlimited extension privilege

Refreshing can update session activity timestamps per policy, but does not automatically bypass maximum age limits. Actively working users may still need to re-authenticate when hitting configured session maximums.

Application cookie lifetimes also do not dictate session age at Keycloak. An existing cookie may point to a session that can no longer refresh.

## 3. Lifecycles to compare

In a Keycloak deployment, refresh eligibility depends on multiple layers of timing and state. Exact field names and override capabilities must be verified on the running version.

| Layer | Diagnostic meaning |
|---|---|
| Access token lifespan | Duration an access token is usable per token conditions |
| SSO session idle | Inactivity limit of the SSO session per policy |
| SSO session max | Maximum age limit of the SSO session |
| Client session idle | Inactivity limit of the session attached to the client |
| Client session max | Maximum age limit for the client session |
| Refresh token | Refresh credential, subject to its lifespan and associated state |
| Application local session | Application state used to recognize the user and hold tokens |
| Offline session, if issued | Separate lifecycle for offline access capability per policy |

Relationships and effective values must be determined from the realm, client, and active overrides. Do not read a single value at the realm level and assume it is the whole policy.

A useful mental model:

```text
Refresh is accepted when:
  token is sent properly and still permitted for use
  + client authenticates as required
  + token belongs to the right client and context
  + session and related conditions remain valid
  + rotation / reuse-prevention policy is satisfied
```

Do not treat this as a timeout formula checking a single `exp` field. A token with remaining lifetime can still be rejected due to server-side state.

### 3.1. What activity keeps a session alive?

Users continuously calling an API does not automatically guarantee Keycloak receives activity to update the session. If access tokens are validated locally by the API, those requests may never reach Keycloak.

Determine when the application refreshes and which operations actually affect idle timeouts in the deployment. Do not infer that "the user is typing on screen" means every related session is being renewed.

### 3.2. Offline tokens are not a default fix

Offline tokens serve access needs when the user no longer has a normal interactive session, with their own lifecycle and issuance permissions. They do not mean permanent or irrevocable tokens.

Do not enable or request `offline_access` just to mask ordinary refresh failures. Evaluate granted permissions, token storage, offline session idle/max if applicable, and revocation procedures. Specific rotation policies and behaviors must also be verified on the version in use.

## 4. Reading errors from the exact source

API errors and token endpoint errors must be distinguished.

| Result | Initial interpretation |
|---|---|
| API returns 401 | Access token missing, wrong, or unaccepted per API mechanism |
| API returns 403 | Typically authorization-related; not solved by refreshing by default |
| Token endpoint returns `invalid_client` | Inspect client authentication, secrets, or auth method |
| Token endpoint returns `invalid_grant` | Grant or refresh token rejected; needs further classification |
| Token endpoint returns request error | Inspect parameters, encoding, endpoint, and grant type |
| Timeout, 5xx, or network error | Insufficient info to conclude refresh token expired |
| 429 or rate-limit signal | Handle per service throttling and retry policy |

Illustrative response example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": "invalid_grant",
  "error_description": "<description depends on case and version>"
}
```

`error_description` helps diagnostics but should not become a stable API contract parsed via brittle string matching in applications. Use error type, context, and app-side state to drive behavior; log appropriate details for operations.

If the authorization server definitively rejects a refresh token, repeatedly sending the same token normally will not restore the session and can generate heavy load.

## 5. Inspecting the refresh request

An illustrative request looks like:

```http
POST /realms/partners/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

 grant_type=refresh_token&refresh_token=<secret>&client_id=<client-id>
```

The body line only illustrates fields; when executing, properly form-encode without unintended whitespace. The client authenticates using its configured method if the client type requires it. Never place a confidential client's secret in public browser applications.

Compare:

- Token endpoint belongs to the right issuer and realm.
- `grant_type` is exact.
- Token is passed completely without truncation, added quotes, newlines, or bad encoding.
- Client ID and client authentication method match.
- Refresh token actually belongs to the client sending the request.
- Client did not mistakenly send an access token or ID token.
- No stale data from another tenant, user, or previous login.
- If sending `scope`, it adheres to the flow's allowed scope; never use refresh to escalate privileges.

Do not troubleshoot by randomly changing client IDs until the server accepts the request. A refresh token is part of a specific authorization grant relationship.

When reconstructing requests for testing, use test tokens and test clients in an authorized environment. Never leave real tokens in shell history, screenshots, tickets, or full request logs.

## 6. Gathering evidence without exposing tokens

Before changing timeouts or rotation policies, record:

1. Version, realm, client, and login flow type.
2. Effective lifetime policies for SSO session, client session, and offline session if applicable.
3. Refresh token rotation settings and allowed reuse count, if applicable.
4. Login time, last successful refresh time, and first failure time.
5. Error code, HTTP status, application instance, and suitable correlation ID.
6. Number of concurrent refresh requests in flight for the same session/client context.
7. Whether logout, session revocation, account change, or config change occurred near failure time.
8. Which token version the client holds by internal generation number, not token value.

Example sanitized log:

```text
08:30:00 session_ref=local-42 refresh_generation=7 result=started instance=app-a
08:30:00 session_ref=local-42 refresh_generation=7 result=started instance=app-b
08:30:01 session_ref=local-42 refresh_generation=8 result=success instance=app-a
08:30:01 session_ref=local-42 refresh_generation=7 result=invalid_grant instance=app-b
```

`session_ref` here is a local reference designed for observability, not a token or secret cookie. Restrict access and log retention per data policy.

This trace is far stronger than a generic "user got logged out" report: it shows two refreshes concurrently using an old generation.

## 7. Refresh token rotation and reusing old tokens

Under a rotation policy, a successful refresh can issue a new refresh token. The client must update state from the accepted response rather than holding onto the original token forever.

Keycloak provides related settings such as revoking/rotating refresh tokens and reuse limits. Common UI labels are `Revoke Refresh Token` and `Refresh Token Max Reuse`; exact visibility, scope, and semantics must be verified on the running version.

Do not treat a large reuse count as the default fix for race conditions. It alters protection against stolen token reuse and can simply mask flawed client state management.

### 7.1. Persisting new tokens completely

After a successful response, the client must handle fields per the library and server contract:

- Update the access token and expiration timestamp.
- If a new refresh token is returned, replace the stored token per policy.
- Atomically/consistently update related session metadata.
- Prevent stale callbacks or tasks from overwriting newer state.

Per OAuth, not every refresh on every server is guaranteed to return a new refresh token. If the response omits a new refresh token, the client follows supported protocol and library handling; do not overwrite the existing value with an empty string.

For a specific Keycloak deployment, test actual responses rather than assuming behavior from another server.

### 7.2. Where do stale tokens linger?

Frequently overlooked locations:

- Another tab holds an in-memory copy.
- A worker or background task holds an old snapshot.
- A backend instance uses an un-refreshed cache.
- The session store saved the new token, yet the current request still uses an old object.
- The new token was written to storage, yet a late-arriving response overwrites it with an older generation.

Thus, "updated the token in one place" does not prove every subsequent refresh uses the current token.

## 8. Race conditions with concurrent refresh requests

Suppose the access token expires and two requests A and B both decide to refresh using `RT0`:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as App Session Store
    participant K as Keycloak
    A->>S: Read RT0
    B->>S: Read RT0
    A->>K: Refresh with RT0
    K-->>A: Success, returns AT1 and RT1
    A->>S: Save new generation
    B->>K: Refresh with RT0
    K-->>B: May be rejected per reuse policy
    B->>S: Clear session if error handling ignores generation
```

The final step can destroy the session A just refreshed successfully. Users get logged out even though the system received valid tokens.

Exact outcomes depend on server policy and version. Do not assume concurrent refreshes always yield one success and one error. If reuse allowance is non-zero, multiple requests may succeed; in that case, response save ordering can still leave the client with unintended state.

Two separate problems must be solved:

1. Limit multiple concurrent refreshes for the same context.
2. Prevent stale results or stale errors from destroying newer state.

## 9. Coordinating a single refresh for multiple waiting requests

A common pattern lets all requests within the same session/client wait on a single in-flight refresh operation. Lock scope must include the exact user, client, and tenant context needed.

Do not use a global lock across all users, as that serializes unrelated traffic. Nor lock solely on the token endpoint URL, since different sessions call that same endpoint.

Illustrative pseudocode:

```text
getUsableAccessToken(authContext):
    if current access token is sufficiently valid:
        return current access token

    join or acquire refresh coordination for authContext

    reload latest token state
    if another request already refreshed it:
        return latest access token

    remember current generation
    perform one refresh using current refresh token

    if successful:
        atomically store result if generation is still current
        return accepted latest access token

    if definitive refresh rejection:
        reload latest token state
        if generation changed:
            use or re-evaluate the newer state
        else:
            mark this authorization state as requiring reauthentication

    if transport or service failure:
        preserve useful state and apply bounded recovery policy
```

This is a mental model, not a complete algorithm for every library. Request cancellation, timeouts, storage failures, concurrent logout, and lock lifetimes must be handled according to actual architecture.

### 9.1. Single process, multiple tabs, and multiple instances

| Environment | What to watch out for |
|---|---|
| Single app process | A shared promise or waiter can coordinate in-process |
| Multiple browser tabs | An in-memory variable in one tab cannot lock another tab |
| Multiple workers | Must know how workers share and synchronize state |
| Multiple backend instances | A local mutex does not stop another instance from refreshing the same session |
| Backend-for-frontend holding tokens | Can centralize management but still needs consistent session store and coordination |

Cross-tab mechanisms or shared locks must be evaluated for browser support and security design. Do not broadcast refresh tokens over messaging channels solely to sync state without proper protective design.

With multiple backends, you may need per-session locking in a shared store alongside generation-conditional updates. Time-bounded distributed locks can also expire while a request is still in flight, so locking alone cannot prevent overwrites; state versioning and stale-lock-owner handling are needed.

## 10. Lost response is a distinct hard case

Suppose the client sends `RT0`; Keycloak processes it successfully and creates `RT1`, yet the response is lost in transit.

```text
Client knows: no result received
Server knows: request was processed
Client still holds: RT0
```

If policy disallows reusing `RT0`, blindly retrying with the same token may be rejected. Thus, a timeout does not mean "the server did nothing."

Define a recovery policy for uncertain states:

- Use library/client mechanisms tested against server policy.
- Retry only under designed conditions and bounds, never infinitely.
- Distinguish pre-send failures from post-send failures where the request may have reached the server, if infrastructure provides reliable signals.
- When safe recovery is impossible, prompt re-authentication with a clear UX.

Do not arbitrarily set a large reuse count just to avoid every re-login. Balance replay resistance, network conditions, and recoverability, then test specifically.

If refresh succeeds yet persisting to the session store fails, the client can also lose the new token. This shows state persistence is part of the refresh transaction, not an optional afterthought.

## 11. When is re-login required?

Re-login is generally the right outcome when the active refresh token is definitively rejected and no newer state is available.

Application behavior should be explicit:

1. Stop using authorization state determined to be invalid.
2. Do not let multiple requests trigger multiple simultaneous login flows.
3. Send the user to a supported authentication flow when interaction is needed.
4. Preserve or recover unsent work per application policy, without storing unnecessary secrets.
5. If login keeps failing, show an actionable error rather than a redirect loop.

Do not wipe every session just because one stale request failed while a newer token generation was already saved. Always compare context and generation before mutating state.

For non-interactive tasks, recovery depends on client and grant types. Never replace a user session with a broader-privileged service credential automatically.

## 12. Proactive refresh and API request retries

Clients can refresh slightly before access token expiration with an appropriate buffer to avoid multiple requests hitting the boundary simultaneously. The buffer should reflect latency and acceptable clock skew, not an arbitrary number across all environments.

This reduces contention but does not replace coordination. Multiple tabs can still run timers and refresh concurrently.

If an API returns 401, the client should attempt recovery only under bounded policies when the cause warrants it. A token with wrong audience or issuer cannot be fixed by refreshing repeatedly. An API returning 403 for insufficient permissions is also not a default signal to refresh.

After refreshing, retrying the business request requires checking idempotency. For order creation, money transfers, or data mutations, use idempotency mechanisms and proper application rules; do not automatically replay endlessly simply because a fresh token arrived.

5xx errors, 429, or connection drops need bounded retries with backoff, respecting service signals where appropriate. Do not turn every refresh error into "session expired" or every expired session into "keep retrying."

## 13. Practical diagnostic tree

| Question | If yes | If no |
|---|---|---|
| Does request hit right realm/client with proper encoding? | Continue lifecycle analysis | Fix request or token source |
| Is the error client authentication? | Check client auth config | Continue classifying grant |
| Was session logged out, revoked, or past limit? | Handle re-login per policy | Check tokens and concurrency |
| Are two requests using the same refresh token generation? | Check rotation, coordination, and write order | Look for stale token source or other conditions |
| Was there a successful refresh response before the error? | Compare new token generation and saved state | Inspect the first failing request |
| Does cookie/session store return the right context? | Continue tracing token | Fix session or tenant handling |
| Did a timeout happen after sending the request? | Consider uncertain outcome handling | Analyze exact returned error |
| Fails only when switching instances/tabs? | Check state sharing and locking | Compare timeouts and recent changes |

Without evidence, do not raise all realm timeouts. Increasing lifetimes can make symptoms rarer while widening abuse windows and leaving token-management bugs intact.

## 14. Test matrix

| Scenario | Outcome to confirm |
|---|---|
| Access token expired, session still valid | Refresh succeeds, request proceeds per policy |
| Inactive past idle timeout | Client handles session expiry cleanly, no infinite retry |
| Max age reached while still active | Does not bypass policy via continuous refresh |
| Logout or session revocation | Refresh handled per server state and client reacts properly |
| Sending refresh token of another client | Rejected, does not switch clients automatically |
| Reusing old token when rotation is active | Behavior matches chosen policy |
| Multiple API requests needing refresh concurrently | Coordinated, no refresh storm |
| Two tabs or two instances | Newer state not overwritten by stale result |
| Stale error arrives after a newer success | Does not mistakenly delete newer generation |
| Lost response or failure saving new token | Bounded recovery or clear re-authentication prompt |
| Temporary token endpoint error/rate limit | Proper backoff, not immediately treated as revoked token |
| Offline tokens if in scope | Lifecycle, revocation, and storage tested separately |
| Tenant or account changes | Tokens, keys, or results never mixed across contexts |

Use appropriate test durations and environments to reproduce timeouts. Never lower production session lifetimes just to test quickly.

## 15. Analysis scenario

An application has two instances sharing a session store. Server config rotates refresh tokens. After the access token expires, a user opens a page that fires multiple parallel requests.

Logs show:

```text
10:00:00 app-a reads refresh_generation=12
10:00:00 app-b reads refresh_generation=12
10:00:01 app-a refresh succeeds, saves generation=13
10:00:01 app-b refresh rejected, clears user session
10:00:02 next request redirected to login page
```

Answer:

1. Why should you not start by increasing SSO Session Max?
2. Why is an in-process mutex inside `app-a` insufficient to prevent the bug?
3. What condition must be checked before `app-b` clears state?
4. How does generation-conditional updating help?
5. If app-a receives the response but fails to write to the session store, what can happen?
6. Which test proves the fix works when responses arrive out of order?

A sound design coordinates refreshes per session/client across all instances, reloads state after acquiring refresh ownership, and persists results with generation control. When a stale error returns, the application checks whether state has already advanced to a newer generation before demanding re-login.

## 16. Key principle to remember

A refresh token remains useful only while credentials, client, session, and usage policies all remain valid. Expired access tokens, expired sessions, and reused old tokens are distinct causes requiring distinct traces.

Maintain one consistent source of state, persist new tokens properly, coordinate refreshes, and handle errors by generation. When safe refresh is impossible, terminate recovery within bounds and explicitly prompt re-authentication; never use retries or extended timeouts to mask session-management bugs.
