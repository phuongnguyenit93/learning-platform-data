# In-Flight Requests or Token Refresh After Logout

A user just clicked **Sign Out**, yet a data-fetching request still returns, or a token-refresh request completes afterward. If the application processes those responses as if still logged in, personal data may reappear in the UI, tokens may be written back into memory, and the application may look as though it logged itself back in.

This is an ordering problem across multiple asynchronous tasks. Solving it requires coordinating application state, token lifecycle, the session at Keycloak, and how APIs handle already-received work. No client-side token deletion command automatically halts everything already executing on the server.

This lesson applies to applications using Keycloak as their centralized identity management platform. Examples use JavaScript, HTTP, and pseudocode to describe general mechanisms without depending on a specific backend framework.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Explain why requests or refreshes can complete after a user begins logout.
- Distinguish canceling waiting for a response, discarding stale results, and canceling a business operation on the server.
- Block new requests, automatic refreshes, and retries once logout starts.
- Use authentication context versions to reject responses belonging to an old session.
- Safely handle concurrent refreshes and token updates on a stateful backend.
- Design targeted tests for logout, refresh, and API response orderings.

## 2. Logout Has Multiple Timestamps

Suppose an application uses:

- Access tokens to call APIs.
- Refresh tokens to obtain new access tokens.
- An SSO session at Keycloak.
- Login state and user data in application memory.

When clicking logout, the following milestones do not necessarily coincide:

| Milestone | Meaning |
| --- | --- |
| L1 | User expresses intent to log out |
| L2 | Application blocks new authenticated tasks and clears local state |
| L3 | Keycloak receives the logout request |
| L4 | Keycloak processes session termination within the requested scope |
| L5 | Related applications update their local sessions |
| L6 | A request sent before L1 returns to the browser |

A sound design places L2 immediately when handling logout intent, right after preparing the data needed for the logout request. Do not wait until Keycloak redirects back before blocking refreshes in the application.

Milestone L6 can occur before or after L4. The user seeing a logged-out UI does not prove all prior requests have stopped running.

## 3. Three Common Race Conditions

### 3.1. Late Data Response

```text
10:00:00.000  Send GET /api/me using user A's token
10:00:00.100  User clicks Sign Out
10:00:00.120  UI clears name and avatar
10:00:00.400  GET /api/me returns success
10:00:00.410  Old callback writes name and avatar back into the UI
```

The bug is that the callback only checked `response.ok`, without checking whether the response still belonged to the current login context.

If user B already logged into the same application before A's response arrived, the consequence is even worse: A's data can appear inside B's UI session.

### 3.2. Refresh Succeeds After the Application Already Deleted Tokens

```text
10:00:00.000  Timer starts refresh using R1
10:00:00.050  User clicks Sign Out
10:00:00.060  Application deletes access token and refresh token
10:00:00.200  Refresh returns access token A2 and possibly refresh token R2
10:00:00.210  Refresh callback writes A2/R2 back into memory
```

Deleting tokens once is not enough if a task still holds authority to write tokens back afterward. Authority to apply old task results must be revoked.

### 3.3. Error Response Triggers Automatic Re-Login

An interceptor might enforce the rule:

```text
If API returns 401 → refresh → resend request.
If refresh fails → redirect to login page.
```

If this rule remains active after logout begins, an old request returning `401` can trigger a fresh authentication flow. When an SSO session or upstream session still exists, the user may return to the application logged in without entering a password.

This may be a new login flow triggered by the application itself, not necessarily an un-deleted old session. Inspect timestamps and navigation sequences to tell them apart.

## 4. State Invariants to Guarantee

The design should establish conditions that must always hold:

1. Once logout starts, do not initiate any more authenticated requests from the closing context.
2. An in-flight refresh may finish at the network level, but its stale result must never become the current application's tokens.
3. Stale data responses must never be written into the store, cache, or UI of a new session.
4. Errors from old requests must never automatically start login after logout intent.
5. Canceling a request on the client must not be interpreted as successful business cancellation on the server.
6. Centralized logout results must be tracked separately from the application closing its local authentication context.

A minimal state model:

```mermaid
stateDiagram-v2
    [*] --> SignedOut
    SignedOut --> Active: Verified login
    Active --> LoggingOut: Start logout and increment context version
    LoggingOut --> SignedOut: Local handling complete
    SignedOut --> Active: User explicitly logs in again
```

Old refresh or API responses have no permission to trigger transitions from `LoggingOut` or `SignedOut` to `Active`.

If centralized logout fails, the application can keep a "SSO session termination unconfirmed" notice for the user to retry. Never restore old tokens as a way of handling a logout error.

## 5. Closing Local Context Before Continuing Network Tasks

Recommended procedure:

1. Prepare information needed for the logout request, such as the ID Token hint and a valid return URL.
2. Mark the application as logging out and increment the authentication context version.
3. Stop refresh timers, polling, retry queues, and tasks that automatically call APIs.
4. Abort cancelable requests and remove sensitive data from state/caches.
5. Clear or isolate local credentials away from new tasks.
6. Execute logout at the backend and/or Keycloak per application architecture.
7. Display the public post-logout page and only initiate a new login intentionally.

Prepare the hint before deleting the ID Token. At the same time, do not wait indefinitely for all in-flight requests to finish before letting the user log out.

If using a centralized cancellation mechanism, the logout request must have its own control channel. A common mistake is putting the logout request in the same request set and calling "cancel all", canceling the session-termination request itself.

## 6. Canceling Requests and Discarding Responses Are Complementary

### 6.1. Using AbortController to Reduce Browser Work

A request can have an abort signal attached:

```javascript
const controller = new AbortController();

const pendingRequest = fetch('/api/profile', {
  signal: controller.signal,
  headers: { Authorization: `Bearer ${accessToken}` }
});

// When the authentication context closes:
controller.abort();
```

Fetch supports aborting, but error handling must align with the API mechanism used and the abort reason. Never turn a logout-triggered abort into a "login error" alert that triggers an automatic refresh. [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/).

### 6.2. Abort Does Not Guarantee the Server Has Not Processed It

A request may already have reached the server, passed authorization checks, and written data before the browser calls abort. Example:

```text
Browser sends POST /api/orders
Server creates order
User clicks Sign Out and cancels waiting for the response
```

The order does not vanish because the browser stopped waiting. When the user logs back in, the application needs a way to view business state or look up outcomes instead of blindly resending order creation.

For operations with side effects, design idempotency, status queries, and explicit business cancellation when required. HTTP request cancellation does not replace those mechanisms.

### 6.3. Stale Responses Still Need Blocking

Cancellation can arrive too late, a library may not fully support aborting, or the task may already be parsing JSON. Therefore, before every write of data or tokens, the application must still check the authentication context.

## 7. Using Context Versions to Invalidate Stale Results

A simple technique is keeping a monotonically increasing number called `generation`. Increment this number whenever starting a new login context or closing an old one.

A task captures `generation` when starting. Upon completion, it may apply its result only if:

```text
Task belongs to the current generation
AND the application is still in a state permitted to use the result
```

Example:

```text
User A logs in: generation = 7
A's request starts: captures generation = 7
Logout starts: generation = 8
User B logs in: generation = 9
A's request finishes: 7 differs from 9 → discard result
```

Checking only `isLoggedIn === true` is insufficient in this example because once B logs in, that variable is `true` again.

### 7.1. Example Blocking Stale Requests and Responses

The code below illustrates the application's orchestration layer. `readAccessToken()`, `clearPrivateCaches()`, and UI functions are application-provided hooks, not Keycloak APIs.

```javascript
let generation = 0;
let authMode = 'signed-out';
const ordinaryRequests = new Set();

function requireActive(expectedGeneration) {
  if (authMode !== 'active' || generation !== expectedGeneration) {
    throw new Error('AUTH_CONTEXT_CLOSED');
  }
}

function acceptVerifiedLogin() {
  generation += 1;
  authMode = 'active';
}

function beginLocalLogout() {
  if (authMode !== 'active') return;

  generation += 1;
  authMode = 'logging-out';

  stopRefreshAndRetrySchedulers();
  for (const controller of ordinaryRequests) controller.abort();
  ordinaryRequests.clear();
  clearPrivateCaches();
  clearLocalCredentials();
}

async function loadPrivateJson(url) {
  const requestGeneration = generation;
  requireActive(requestGeneration);

  const controller = new AbortController();
  ordinaryRequests.add(controller);

  try {
    const accessToken = await readAccessToken();
    requireActive(requestGeneration);

    const response = await fetch(url, {
      signal: controller.signal,
      headers: { Authorization: `Bearer ${accessToken}` }
    });

    requireActive(requestGeneration);
    if (!response.ok) throw new Error(`HTTP_${response.status}`);

    const data = await response.json();
    requireActive(requestGeneration);
    return { generation: requestGeneration, data };
  } finally {
    ordinaryRequests.delete(controller);
  }
}
```

`acceptVerifiedLogin()` must only be called after the login flow is fully verified. Never call it from a stale refresh callback.

Before writing data to the UI, check again at the commit point:

```javascript
const result = await loadPrivateJson('/api/profile');

requireActive(result.generation);
renderProfile(result.data);
```

If there is another `await` or queued task before committing, re-check after the wait point. The critical guard sits right before data is written, not merely at the start of a function.

Caches or query libraries may write data internally before the application's callback runs. When integrating, control cache writes as well: use query cancellation/removal capabilities, key caches by user context, and prevent stale results from entering a new session's cache.

## 8. Coordinating In-Flight Refreshes

### 8.1. One Refresh at a Time per Context

Multiple requests seeing an access token about to expire can call refresh concurrently. This increases request volume and causes issues when refresh token rotation is enabled.

Applications should generally share a single in-flight refresh task per authentication context. Other requests await the same result, then each request re-checks the context before calling its API.

Keycloak has options regarding revoking/replacing refresh tokens after use. Behavior depends on client configuration and version; do not assume every refresh response always returns a new refresh token. [Keycloak Guide on Refresh Token Grant and Rotation](https://www.keycloak.org/docs/latest/server_admin/index.html#_oidc).

### 8.2. Commit Tokens Only If the Context Is Still Valid

Pseudocode for an application-controlled token management layer:

```text
refreshForCurrentContext():
    require authMode == ACTIVE
    capturedGeneration = generation

    if currentRefresh belongs to capturedGeneration:
        return currentRefresh.promise

    oldRefreshToken = currentTokenSet.refreshToken
    task = requestRefreshWithoutMutatingApplicationState(oldRefreshToken)
    currentRefresh = task tagged with capturedGeneration

    when task completes successfully with newTokenResponse:
        if authMode != ACTIVE or generation != capturedGeneration:
            discard newTokenResponse
            fail as CONTEXT_CLOSED

        merge newTokenResponse into currentTokenSet
        return currentTokenSet.accessToken

    when task finishes:
        clear currentRefresh only if it is still this exact task
```

Two important details:

- The function sending the refresh in the pseudocode does not write tokens into state before checking.
- An old task must never clear a new context's refresh pointer in its `finally` block.

If a library writes tokens internally before the Promise resolves, checking `generation` only outside the Promise does not protect the library's internal state. Use the lifecycle/cancellation mechanisms supported by the library, isolate instances per context, or coordinate at the actual commit point. Do not assume an outer wrapper blocks every side effect inside an SDK.

### 8.3. Discarding the Response on the Client Does Not Revoke Tokens on the Server

If Keycloak already issued new tokens before processing logout, the client discarding the response only stops the application from using them. It is not a token revocation operation at Keycloak.

Therefore, also complete logout/revocation within the appropriate scope at the identity provider. For already-issued tokens, how long APIs accept them depends on the API's validation mechanism and revocation policy.

## 9. When Using keycloak-js

In `keycloak-js`, `updateToken(minValidity)` returns a Promise indicating whether the token was refreshed. `clearToken()` clears local authentication state; it does not mean a centralized logout request was executed. The library also provides callbacks for token expiration, refresh success/failure, and logout. [Keycloak JavaScript Adapter Documentation](https://www.keycloak.org/securing-apps/javascript-adapter).

When integrating the adapter, review:

- Does `onTokenExpired` automatically call refresh after the user clicks logout?
- Do API interceptors check application state both before and after `updateToken()`?
- Do refresh callbacks update stores or emit login-success events when an old generation has closed?
- Can an already-running refresh task write tokens into the active instance?
- Does the post-logout page automatically invoke `login-required` and start a new login?

Do not add a parallel token manager alongside the adapter without explicit intent. Having two independent places holding tokens, refreshing, and emitting events increases race conditions. Establish a single owner of credentials and a consistent lifecycle orchestration mechanism.

Adapter versions may have release cycles distinct from the server. Test against the exact version pair in use, especially when the application relies on cancellation or callback behavior for logout handling.

## 10. Error-Handling and Retry Policy

A safe retry rule must consider both request type and context:

| State | Recommended Behavior |
| --- | --- |
| Active, API reports token no longer valid | May attempt a bounded refresh if request type permits |
| Logging out or already signed out | Do not refresh and do not auto-start login from stale request errors |
| Refresh returns terminal error like `invalid_grant` for current context | Close context per policy; avoid refresh loops |
| Refresh timeout or network error | Distinguish from credential errors; bounded retry if still active |
| Request belongs to an old generation | Discard result and all associated auth actions |
| Request canceled due to logout | Handle as intentional task termination, not a fake business error |

Never retry a request indefinitely simply because it keeps returning `401`. `403` is also not automatically a reason to refresh: the user may already be authenticated yet lack permission for the action.

For POST, PATCH, or actions with side effects, auto-retry only if the API contract permits. If using an idempotency key, keep the exact key for the same operation and positively identify the actor. Never continue user A's transaction using user B's new token.

Refresh token rotation helps limit replay and carries its own lifecycle requirements. It does not replace blocking old tasks after logout. [OAuth 2.0 Security Best Current Practice, RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html).

## 11. Backends Holding Tokens Face Similar Races

In an architecture where the backend holds tokens, the browser only has the application session cookie. Refresh occurs on the server, yet this sequence can still happen:

```text
Worker 1 reads session S and begins refresh
Worker 2 processes logout, invalidating session S
Worker 1 receives new tokens
Worker 1 writes session S data back from its stale copy
```

If the last step upserts the record when missing, a logged-out session can be resurrected in the application's session store.

### 11.1. Using Version Checks Before Writing

One design approach stores:

```text
session_id
status
version
token_set
```

Refresh reads the session at `version = 41`. When committing, update only if the record is still `ACTIVE` and still has the expected version:

```sql
UPDATE application_sessions
SET token_set = :new_token_set,
    version = version + 1
WHERE session_id = :session_id
  AND status = 'ACTIVE'
  AND version = :expected_version;
```

This is illustrative SQL for the application's session store, not a command modifying Keycloak's internal database. Raw unprotected tokens should not be kept in this column; encryption and secret management must follow the system's storage design.

If the updated row count is 0, the worker must never recreate the session by default. It must distinguish a closed session from a concurrent refresh that incremented the version.

Logout should mark the status inactive or delete the session using a mechanism that prevents old tasks from writing it back. Revocation markers retained long enough to block late-arriving tasks can be used, depending on storage and job lifetimes.

### 11.2. Multiple Instances Must Coordinate in a Shared Place

An `isLoggingOut` variable in one server's RAM does not protect other instances. The session store, compare-and-set mechanism, or distributed locks must fit the deployment model.

Locking refresh solves only part of the problem. Logout and refresh need shared concurrency rules and must re-check state before committing. Never hold locks indefinitely while waiting on the network.

### 11.3. Late Set-Cookie Responses

An old response can extend or rotate a cookie after the logout response already sent a cookie-deletion command. The order responses reach the browser does not necessarily match the order requests started.

The system must ensure old cookies or cookies re-set by late responses cannot resurrect a revoked server session. Creating new sessions, rotating session IDs, and renewing cookies must bind to the current status/version. When a new login occurs, also prevent responses from the prior session from overwriting the new session's cookie.

## 12. Multiple Tabs, Workers, and Long-Lived Connections

### 12.1. Synchronizing Logout Intent Across Tabs

Each tab may have its own memory and timers. Tab A logs out while tab B continues polling or refreshing if it has not noticed the change.

Applications can broadcast same-origin notices using a mechanism like `BroadcastChannel`. Messages only need to state that a context closed; never broadcast access tokens or refresh tokens between tabs to solve this.

Handle messages idempotently: a receiving tab closes its local context, avoiding infinite rebroadcast loops or every tab launching a separate logout navigation flow. Browser messaging helps synchronize UI and does not replace server-side session checks.

### 12.2. Web Workers, Service Workers, and Background Tasks

If tokens or request queues live in a worker, clearing main-window state is not enough. Workers need a protocol to stop tasks, invalidate context, and discard stale results.

For offline sync queues, define policy for operations created before logout. Never automatically upload personal data from the previous user when another person logs into the same browser.

### 12.3. WebSockets and Server-Sent Events

An authenticated connection opened earlier may stay open after logout if the application does not close it or the server does not check ongoing status. Close client-side connections, discard events from old generations, and provide an appropriate server-side mechanism to terminate or reject activity from revoked sessions.

Closing the connection also does not undo events already processed into data mutations. Those changes are governed by their respective business rules.

## 13. Is a Token Still Usable After Logout a Bug?

Check which token type it is and where it is verified.

- A regular refresh bound to a user/client session can be rejected once the corresponding session ends.
- Offline access has its own lifecycle; verify the exact scope of the logout/revocation operation used.
- JWT access tokens verified offline by APIs may remain accepted until expiration if the API checks no additional revocation state.
- A successful refresh response may have been generated before logout finished, even if it reached the client later.

If the system requires near-instant revocation, design appropriate API state checks, token lifetimes, and notification handling. Do not rely solely on the UI having deleted tokens.

Token revocation standards also acknowledge that state propagation latency can exist in practice. This is not justification for a client to keep actively using a revoked token; clients must stop using tokens per the revocation result. RP-Initiated Logout and token revocation are two distinct mechanisms to separate when analyzing. [OAuth 2.0 Token Revocation, RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html).

A useful measurement is recording separately when the server processed refresh, when logout was processed, and when the client received the response. Looking only at browser timestamps can lead to wrong conclusions about server-side execution order.

## 14. Observability and Diagnostics

Record values that help correlate events:

```json
{
  "event": "REFRESH_RESULT_DISCARDED",
  "requestId": "request-1042",
  "capturedGeneration": 7,
  "currentGeneration": 8,
  "authMode": "logging-out",
  "reason": "CONTEXT_CLOSED"
}
```

This is an example application log. Never log tokens, cookies, client secrets, or raw token responses.

Metrics to distinguish:

| Metric | Meaning During Investigation |
| --- | --- |
| Requests canceled due to logout | Intentional shutdown, not equivalent to network errors |
| Responses discarded due to old generation | Evidence the late-response barrier worked |
| Refreshes started after logout | Sign that timers, interceptors, or workers were not blocked |
| Session writes failed due to version change | Concurrency occurred to classify; do not auto-recreate session |
| New logins auto-started after logout | Possible auth-guard or interceptor loop |
| API accepts old tokens after session ended | Compare against verification policy and revocation latency |

Seeing many `REFRESH_RESULT_DISCARDED` entries after a bout of slow networking does not by itself prove an attack. Conversely, having zero logs does not prove no race exists if commit boundaries are uninstrumented.

## 15. Testing with Controlled Orderings

Do not merely run quick tests on a fast network and click logout a few times. Actively hold requests at wait points using mocks, test proxies, or synchronization primitives in the test suite.

### 15.1. Core Orderings

| Case | Constructed Sequence | Invariant to Hold |
| --- | --- | --- |
| A | API starts → logout → API succeeds | Data does not re-enter the closed context's UI/cache |
| B | Refresh starts → logout → refresh succeeds | Tokens are not committed to current context |
| C | Logout starts → refresh timer fires | No new refresh created |
| D | Logout → old API returns 401 | No refresh, retry, or re-login from old callback |
| E | A logs out → B logs in → A's response arrives | A's data or tokens never mix into B's session |
| F | Two requests need refresh simultaneously | Coordination does not overwrite wrong tokens or loop |
| G | Old refresh finishes after new context's refresh | Old `finally` does not clear new task state |
| H | Business request commits → client aborts | Do not report business op canceled if server completed |
| I | Backend logout → refresh worker tries saving session | Revoked session is not resurrected |
| J | Tab A logs out → Tab B receives late notice | Tab B halts tasks and discards closed-context results |
| K | Cookie-renewal response arrives after logout response | Re-set cookie does not revive closed server session |
| L | Keycloak logout hits network error | App keeps closed local context and reports SSO unconfirmed |

### 15.2. Verifying at the Commit Point

For the late-arriving refresh case:

1. Log in and record the current generation.
2. Start a refresh while holding the response back from the application.
3. Trigger logout and verify the application has blocked new requests.
4. Release the successful refresh response to the client.
5. Verify no tokens are written back to the current authentication owner.
6. Verify the success callback does not flip state to active.
7. Verify the UI emits no new authenticated requests caused by this response.

For backends, tests must inspect the session store after the refresh worker finishes. Checking only that the logout response returned success is not enough.

### 15.3. Separating UI Checks and Real Access Rights

A test suite should observe all of the following:

- Stores and caches contain no data from the old context.
- Current token manager or adapter instance is not overwritten by stale tasks.
- No new refreshes, polling, or retries occur from the closed context.
- Sessions at the backend and Keycloak are handled within the exact scope.
- APIs enforce proper policy on issued tokens and in-flight work.

Reliable logout requires closing the old context's right to apply results while also handling sessions on the server side. This coordination prevents the application from resurrecting login state while still accurately representing work the server already accepted before logout.