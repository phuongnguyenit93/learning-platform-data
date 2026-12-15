# Idle Timeout and Maximum Lifespan

A login session needs both a limit when inactive and a limit on its total lifetime. These two limits serve different purposes: idle timeout ends a session after a period without counted activity; max timeout places a ceiling on lifetime even while the session remains in use.

In Keycloak, limits must be examined on both the SSO session and the client session. Access tokens, refresh tokens, cookies, and the application's own session have related yet non-identical lifecycles. Understanding each layer helps avoid both unexpected logouts and sessions extended beyond policy.

## 1. Lesson Objectives

After this lesson, you can:

- Distinguish idle timeout from maximum timeout.
- Explain SSO Session Idle/Max and Client Session Idle/Max conceptually.
- Identify which activities actually touch a Keycloak session.
- Distinguish session expiration, access token expiration, and refresh failures.
- Evaluate the impact of background refresh, Remember Me, and offline access.
- Design and test session policies across multiple applications and multi-instance Keycloak clusters.

Examples use Keycloak as a common identity platform, independent of language or framework. Field names, override permissions, and inheritance behavior must be verified against your deployed version; do not assume identical values across all realms or clients.

## 2. Idle Timeout and Max Timeout

### Idle timeout

Idle timeout limits the duration since the most recent activity counted by the system as keeping the session alive.

```text
Expected idle deadline = time of most recent counted activity + idle interval
```

If new valid activity occurs before the session loses eligibility, the idle deadline may be updated. What activity counts depends on the session layer and implementation mechanism.

### Max timeout

Max timeout limits total lifetime measured from the applicable session start time.

```text
Expected max deadline = session start time + max interval
```

A refresh or new activity should not be understood as resetting the maximum lifetime of the same session. If the system creates a new session through a new authentication flow, that is a separate lifecycle that must be governed by policy.

### Combining the two limits

Conceptual model for a session:

```text
Session deadline = the earlier of:
  last counted activity time + idle
  start time + max
```

This formula assumes effective values are already known after inheritance, overrides, and session mode. It does not capture every detail of state updates, tolerances, or other invalidation conditions in Keycloak.

## 3. Simple Timeline Example

Suppose a session starts at 09:00:

```text
Idle: 30 minutes
Max: 8 hours
```

If no counted activity occurs, the idle deadline is around 09:30. If valid activity occurs at 09:20, the idle deadline moves to around 09:50.

However, the max deadline of the same session remains anchored at 17:00 under this assumption. Activity at 16:55 does not extend that session by another 8 hours.

| Time | Event | Conceptual consequence |
|---|---|---|
| 09:00 | Session starts | Idle and max tracking begin |
| 09:20 | Counted activity | Idle deadline updates |
| 09:50 | No activity after 09:20 | Session hits idle limit per model |
| Before 17:00 | Continuous valid activity | Idle can be maintained |
| 17:00 | Session max reached | Same session cannot continue via activity alone |

Illustrative timestamps ignore implementation latency and tolerances. In real testing, measure behavior around boundaries and inspect effective configuration.

## 4. Session Layers in Keycloak and Applications

```text
User's SSO session at Keycloak
  +-- client A session
  +-- client B session

Application A
  +-- application A self-managed session
  +-- access token and refresh token per protocol

Application B
  +-- application B self-managed session
```

The SSO session represents the login context at Keycloak. A client session links the user to a participating client within that context. Applications may also hold their own sessions or issued tokens.

Do not use a single word "session" for all components and conclude that one timeout invalidates them all simultaneously.

### Comparison table

| Component | Primary question |
|---|---|
| SSO session | Does the user still have a valid SSO context at Keycloak? |
| Client session | Is the specific client's session relationship still valid to continue the protocol? |
| Access token | Does the API accept this token per signature, time, audience, and policy? |
| Refresh token | Can it be used to request new tokens given current session state and conditions? |
| Application session | Does the application still allow the browser or device to use its own logged-in state? |
| Cookie | Does the browser still store and send the cookie data per its attributes? |

## 5. SSO Session Idle and SSO Session Max

SSO Session Idle limits the period without counted activity for the SSO session. SSO Session Max caps the lifetime of that SSO session.

Appropriate authentication and token refresh interactions can affect session activity per Keycloak's mechanism. That does not mean every business request in every application is observed by Keycloak.

For instance, an application might only send an access token to an API that verifies JWTs locally. Keycloak never receives those requests, so it cannot infer the user is still active from requests it does not see.

### SSO expiration does not always mean retyping a password

When a session loses validity, the client may need to start a new authentication transaction. How the user authenticates depends on policies, credentials, and context reuse at an external IdP.

Therefore, max timeout should not be treated as absolute proof that the user re-entered a password or MFA every interval. If specific freshness or authentication levels are required, design the request and verify results against the corresponding policy.

## 6. Client Session Idle and Client Session Max

Client Session Idle/Max limits a specific client's session. Values can be inherited from realm configuration and overridden per client depending on version capabilities.

A client may require shorter lifetimes than the baseline, such as an application managing sensitive data.

Example:

```text
Realm:
  SSO idle = 30 minutes
  SSO max = 8 hours

Client finance-portal:
  client idle = 15 minutes
  client max = 4 hours
```

A client session must not be assumed to outlive all SSO session limits merely because a longer value was configured on it. Online refresh capability is governed by the SSO session, client session, token, and related policies.

Reasoning model:

```text
To continue a client's online session:
  SSO session is still valid
  AND client session is still valid
  AND refresh/token and related conditions are still valid
```

### Activity in client B does not necessarily save client A

Activity from B may maintain the SSO context under the applied mechanism, yet A still has its own idle/max limits.

Do not conclude "the user is still working in one app so every client must still have a session." Conversely, do not assume client A expiring means the SSO session and B must end as well.

## 7. Timeline with Two Clients

Suppose at 09:00 the user opens A. Using illustrative values:

```text
SSO idle: 30 minutes
SSO max: 8 hours
A client idle: 15 minutes
A client max: 4 hours
```

At 09:10, A refreshes successfully and that activity updates the applicable timestamps:

```text
SSO idle deadline from this point: ~09:40
Client A idle deadline from this point: ~09:25
SSO max deadline: ~17:00
Client A max deadline: ~13:00
```

At 09:20, the user calls A's API with a JWT verified locally by the API. This request does not automatically update timestamps at Keycloak.

At 09:22, B performs qualifying activity that refreshes the SSO timestamp per deployment behavior. SSO may continue, while A still has its own idle mark from 09:10 unless new counted activity occurs for A.

If A attempts to refresh after exceeding its client idle condition, it may be rejected even though SSO remains alive. The client must handle protocol errors and re-authentication policy rather than looping refreshes indefinitely.

This example aims to separate the timelines. Actual behavior depends on the tokens used, effective configuration, tolerances, and the system's counted activity sources.

## 8. API Activity Does Not Mean User Activity at Keycloak

There are at least three ways to understand "activity":

| Activity type | Example | Does Keycloak automatically see it? |
|---|---|---|
| UI interaction | Mouse movement, typing in an unsubmitted form | No, unless the app has a suitable mechanism sending updates to relevant systems |
| Business request | Calling an API with local JWT verification | Not an operation to Keycloak |
| Protocol activity | Authentication or refresh via supported mechanisms | Can be counted per session layer and configuration |

Do not assume every call to any endpoint automatically extends the session. Whether reading info or checking status counts toward idle must be verified against actual functionality.

### Impact of background refresh

An application may refresh periodically even after the user leaves their desk. When refresh counts as activity, Keycloak idle can stay alive despite no human interaction.

Idle then reflects protocol activity, not proof of user presence.

If policy requires stopping access after actual user inactivity, the application needs additional design at the session and business layers. Do not merely configure Keycloak idle while leaving a continuous background refresh running.

## 9. Application Sessions and Inactivity Detection

Applications can maintain their own idle timeout, measured from requests or product-appropriate activity. This is an additional policy that must be enforced in a trusted place.

A JavaScript timer that only hides the UI may help UX, yet callers can still send requests directly to the API. Never use it as the sole protective check.

Determine:

- What activity is counted by the application.
- Whether background requests count as activity.
- How the server enforces the application session limit.
- Upon expiration, where tokens and refreshes are cleared or revoked by design.
- Whether SSO should end or only that application's session.
- Whether sensitive actions require re-authentication even while normal sessions remain valid.

If UI and API are separated, align policies between them. Hiding a login button or clearing a browser variable does not prove the API has stopped accepting tokens.

## 10. Access Token Lifespan Is Not Session Idle

Access tokens typically carry an expiration represented by `exp`. The API verifies the token per contract, including signature, issuer, audience, and time.

Session idle/max, on the other hand, governs session state and associated protocol operations.

| Scenario | What can happen |
|---|---|
| Access token expired, session still valid | Client can refresh if permitted and conditions are met |
| Session no longer valid, issued access token not yet expired | Local-verifying API may still accept the token under its rules |
| Refresh fails | Do not automatically infer all old tokens are rejected by all APIs |
| Application expires its own session | Separate design needed for handling SSO, tokens, and client state |

Do not assume the exact cutoff of an access token without reading actual values and configuration. When specific revocation timing is required, inspect the entire verification and session path rather than a single timeout number.

### Refresh tokens are governed by conditions beyond exp

A refresh token may be rejected due to session, client, credentials, user status, policies, or rotation settings. Reading an expiration timestamp inside the token is not enough to prove refresh will succeed up to that mark.

## 11. Remember Me Has Its Own Lifetimes

If the realm and login flow enable Remember Me, Keycloak may apply corresponding idle/max values for that mode per configuration.

Remember Me does not mean:

- Sessions live forever.
- No actions ever need re-authentication.
- Passwords are stored in cookies.
- Offline access is automatically granted.

Verify whether the user actually selected that mode and which values are in effect. Do not test a Remember Me account and apply the timeout findings to all users.

### Closing the browser is not proof of session termination

Cookies can have varied lifetimes, browsers can restore sessions, and server-side state may still exist. Never rely on closing a tab or browser as the sole revocation mechanism.

If the product requires explicit sign-out, implement logout and verify its impact on both application sessions and Keycloak per contract.

## 12. Offline Sessions Are a Separate Context

Offline access allows scenarios where access continues without relying on a standard online SSO session in the corresponding manner. It has its own idle limits and can have its own max limits when enabled or configured appropriately.

Do not directly apply SSO Session Idle/Max to infer that all offline tokens expire at the same time.

Configurations to inspect may include:

```text
Offline Session Idle
Offline Session Max limit condition
Offline Session Max value when applicable
Related client overrides if supported
```

Field names and how limits are enabled must be checked against your version. Do not merely enter a max value and assume it is enforced if a separate toggle enables the limit.

### Background refresh can maintain offline idle

If a job uses an offline token regularly, it may continuously maintain the idle condition under the applied mechanism. Thus, idle does not replace max when an organization requires a lifetime cap.

Granting offline access requires an owner, a clear need, and a revocation method when an account or device stops being used. Do not use it to dodge fixing timeouts on an improperly designed interactive application.

## 13. Inheritance, Overrides, and Special Values

Timeouts can be configured at the realm level and overridden per client where supported. An empty value or `0` may mean inheritance or a special behavior depending on the field.

Do not blindly apply rules like:

```text
0 always means unlimited
```

or:

```text
0 always means expire immediately
```

Verify the effective value for the exact field and session mode.

### A useful audit table

| Layer | Values to record |
|---|---|
| Realm online | SSO idle/max, baseline client idle/max if applicable |
| Client | Actual overrides and inherited fields |
| Remember Me | Effective idle/max and selection condition |
| Offline | Idle, max, and limit-enabling condition |
| Token | Lifespan and actual issued timestamps |
| Application | Own idle/max, refresh policy, and cookies |

This table helps spot a client with different lifetimes from the realm or a scheduler keeping sessions alive longer than intended.

## 14. Choosing Policies Based on Requirements

There is no single optimal idle/max pair for every application. Consider:

- Sensitivity of data and actions.
- Personal versus shared device environments.
- Work duration and acceptable interruption levels.
- Whether background activity continues when the user steps away.
- Re-authentication requirements for privileged operations.
- API revocation capabilities and access token lifespan.
- Needs for offline execution or long-running tasks.

For example, a general reporting app and a credential management portal may need different client timeouts or re-authentication policies even within the same realm.

### Do not use a long max to hide refresh bugs

If a client constantly drops sessions due to mishandling tokens or improper state persistence, increasing max significantly may mask symptoms without fixing the root cause.

If idle is too short for a long form-entry workflow that generates no requests, the design may need expiration warnings, secure draft saving, or appropriate re-authentication. Do not treat an open form as proof the user holds infinite permissions.

## 15. Experience When Refresh Is Rejected

The client must handle rejection cleanly:

1. Stop infinitely retrying refresh with the same invalid credential.
2. Do not continue assuming the application session definitely remains eligible.
3. Preserve in-progress input per allowed features and policies.
4. Restart authentication when needed with a fresh transaction, proper state, nonce, and PKCE per flow.
5. Avoid creating a redirect loop if policy still cannot be met.

If the current access token is still accepted by the API, the application still needs a clear decision regarding UX and risk level. Do not infer that a failed refresh permits skipping checks at the API.

### Errors are not always caused by idle

Refresh can fail because a token rotated, client credentials are wrong, the user was disabled, or policies changed. Diagnose using evidence rather than always raising timeouts upon encountering errors.

## 16. Multiple Instances, Activity Updates, and Latency

In a Keycloak cluster, session state and activity timestamps have storage, caching, and synchronization mechanisms depending on version and architecture. Expiration may also involve tolerances or update windows.

Do not take a single measurement right at a boundary second and conclude the entire policy is broken. Test before, around, and after the limit, along with how sessions are updated.

At the same time, do not use latency as an excuse to indefinitely accept sessions past policy. The goal of testing is to know actual behavior and confirm it meets requirements.

### A surviving record does not mean the session is still valid

Record cleanup or session list display timing may differ from request validity checks. A record not yet physically deleted does not prove refresh is still permitted.

Conversely, simply not seeing a session in the UI does not replace testing which tokens the API currently accepts. Verify at critical protocol and resource paths.

## 17. Practice Scenarios

Use a test realm with idle/max short enough to observe; never alter production configuration just to wait out expirations.

### Testing idle without background refresh

1. Log in and record timestamps with a correlation ID, keeping real tokens out of logs.
2. Stop any schedulers that might refresh.
3. Call only the local-verifying JWT API per the test plan.
4. After the idle mark, attempt a refresh and a new authentication transaction.
5. Compare with API behavior for valid versus expired tokens.

### Testing background refresh

1. Log into a new session.
2. Enable valid scheduled refreshes.
3. Do not interact with the UI.
4. Observe whether idle is maintained and how max still applies.

### Testing two clients

1. Log into A and B within the same valid SSO context.
2. Generate counted activity only for B.
3. Check A's session against its own client idle/max.
4. Confirm you do not infer every client's outcome from SSO state.

If using Remember Me or offline access, run separate scenarios with the corresponding configuration and tokens.

## 18. Verification Matrix

| Case | What to verify |
|---|---|
| No counted activity | Session ends per effective idle |
| Activity before idle deadline | Timestamp updates per applied mechanism |
| Continuous activity up to max | Same session does not extend infinitely |
| Calling only local-verifying JWT API | Do not assume Keycloak sees activity |
| Background refresh while user is inactive | Evaluate impact on idle and presence policy |
| Client idle shorter than SSO idle | Client can lose eligibility before SSO |
| Client B active, A inactive | Distinguish per-client limits |
| Overrides or inherited values | Record actual effective value; do not guess from 0 |
| Remember Me | Uses that mode's exact idle/max |
| Offline access | Inspect separate limits and max conditions |
| Old access token after session expiration | Know how long the API still accepts it |
| Concurrent refresh or rotated token | Do not blame every error on timeout |
| Callback/refresh via another instance | Policy works properly across multi-instance topology |
| Close and restore browser | Do not treat closing as guaranteed logout |

## 19. Observability and Diagnostics

For a timeout incident, collect non-secret indicators:

```text
Realm and client
Online, Remember Me, or offline mode
Effective idle/max values
Session start time from appropriate source
Most recent observed protocol activity
Token issuance and expiration times from safely sanitized data
Time and type of refresh error
Application session and active schedulers
```

Never log refresh tokens, access tokens, or session cookies to prove timing. Use correlation IDs and necessary metrics.

Key diagnostic questions:

- Is there an unknown background refresh running?
- Is the client using an override or realm values?
- Did the user select Remember Me?
- Is this an offline or online session?
- Was a refresh error actually caused by session expiration?
- Is the API verifying locally or checking state via another mechanism?
- Are infrastructure clocks synchronized?

## 20. Changing Timeouts on a Live System

Reducing timeouts may cause current sessions to hit limits sooner or change token issuance behavior per deployment mechanics. Increasing timeouts should also not be assumed to revive an already invalidated session.

Before making changes:

1. Identify affected clients and session modes.
2. Verify applications handle failed refreshes properly.
3. Test with sessions created before and after the change.
4. Evaluate already issued tokens against actual revocation requirements.
5. Update automated configuration sources, templates, and runbooks.

Do not change a shared realm value, test only one application, and conclude there are no side effects. Clients inheriting that value must be included in the evaluation scope.

For sensitive operations, separate freshness and authentication-level policies may be needed instead of forcing very short lifetimes across all normal sessions.

## 21. Common Mistakes

| Mistake | Correction |
|---|---|
| Idle means time without moving the mouse | Identify counted activity at the right session layer |
| Calling APIs with JWTs always extends SSO | Check whether requests actually touch Keycloak via a keep-alive mechanism |
| Background refresh proves user presence | Separate protocol activity from human interaction |
| Continuous activity bypasses max | Enforce the lifetime ceiling of the same session properly |
| Client B is active so A always keeps its session | Inspect client-specific idle/max |
| Expired token means re-entering password right away | Can refresh if session and policies still allow |
| Expired session means all old JWTs stop working instantly | Verify the API's verification mechanism |
| Remember Me is offline access | Treat as two distinct modes and limits |
| 0 always means unlimited | Check meaning for the specific field and inherited values |
| Closing the browser equals logout | Use explicit logout and revocation procedures |
| Raising timeouts to fix all refresh errors | Diagnose token rotation, credentials, state, and actual config |

## 22. Self-Assessment Questions

1. How do idle timeout and max timeout differ in their calculation starting points?
2. Why can regular refreshes maintain idle yet should not extend max for the same session?
3. Does a user continuously calling APIs without refreshing guarantee keeping SSO alive?
4. How does Client Session Idle differ in scope from SSO Session Idle?
5. When B is active while A goes idle, which states can coexist?
6. Why might a still-valid access token continue being accepted by an API after the session loses eligibility?
7. What must an application design beyond Keycloak timeouts if it wants to stop access after actual inactivity?
8. How can Remember Me and offline access affect timeout selection?
9. Which special meanings of blank fields or `0` must be verified rather than guessed?
10. When decreasing timeouts, why must both old sessions, new sessions, and issued tokens be tested?

Idle sets a limit on intervals without counted activity; max sets a ceiling on the lifetime of the same session. In Keycloak, account for SSO sessions, client sessions, Remember Me or offline modes, and token lifecycles. Then coordinate with application sessions and permission enforcement points so policy is enforced consistently with business needs—not just as a number on a settings screen.