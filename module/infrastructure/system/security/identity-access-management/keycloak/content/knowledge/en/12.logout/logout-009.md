# Offline Sessions and Related Termination Policies

A user can sign out of the UI while a backup or report-export job continues running on their behalf. In Keycloak, offline access serves that exact need. Therefore, a design assuming "clicking sign out immediately revokes all background tasks' permissions" will not hold true automatically if the application was granted an offline token.

This lesson explains the offline session lifecycle, termination points, and how to coordinate Keycloak with background applications. The content applies at the protocol and system-architecture level, independent of language or framework.

## 1. "Offline" Means the User Is Not Present

OIDC defines `offline_access` as a scope requesting a refresh token usable to obtain access tokens when the user is absent or no longer logged in. This mechanism still requires connecting to the token endpoint when acquiring new tokens. See [OpenID Connect Core, Offline Access](https://openid.net/specs/openid-connect-core-1_0.html#OfflineAccess).

A fitting example is a user authorizing a service to fetch data and generate periodic reports. After they close the browser, the service retains authorization credentials and continues processing within the granted scope.

Offline access does not mean:

- APIs can authenticate a new request without following their policies.
- The application gains expanded user roles or data scopes.
- Offline tokens can never expire or be revoked.
- The user granted unconditional permission for all future tasks.

Three objects must be distinguished:

| Object | Function |
|---|---|
| Access token | Carries API access rights within the granted lifetime and scope |
| Offline token | Credential used in a refresh grant to request new access tokens |
| Offline session | Server-side state in Keycloak supporting and governing offline access |

Applications send access tokens to APIs; they do not use offline tokens in place of access tokens. Offline tokens belong to the token-issuance path and must be stored where long-lived authorization credentials are controlled.

## 2. Relationship to Regular SSO Sessions

Keycloak allows offline tokens to continue being used after browser logout; this lifecycle is not governed by `SSO Session Idle` and `SSO Session Max` like online sessions. It has separate offline limits. See [Offline access in the Keycloak Administration Guide](https://www.keycloak.org/docs/latest/server_admin/#_offline-access).

```mermaid
flowchart TD
    U[User grants permission] --> O[Online SSO session]
    U --> F[Offline access granted to client]
    O --> L[Browser logout]
    F --> W[Worker stores offline token securely]
    W --> T[Refresh at Keycloak]
    T --> A[New access token]
    A --> P[API permits access]
    L -. does not inherently terminate .-> F
    R[Revoked or offline limit reached] --> X[No new tokens issued]
    F --> R
```

The diagram emphasizes independence of purpose. When evaluating a logout result, always ask whether you are testing the online session, the offline grant, or already-issued access tokens.

An application may need two separate operations:

```text
UI Sign Out:
  ends usage of the interactive session

Disconnect Background Task:
  stops the task and terminates the corresponding offline permission
```

If a product intentionally combines both operations, both must be implemented and tested. Changing a sign-out button label does not cause Keycloak to automatically revoke all offline permissions.

## 3. Granting Offline Access Is an Authorization Decision

A designed authorization flow might look like:

1. The user chooses to enable a scheduled task with an explicit purpose.
2. The client initiates an authorization request with appropriate scopes, including `openid offline_access` when needed.
3. Keycloak checks configuration, permissions, and applicable policies.
4. After successful authorization, the application receives token data and stores the offline token using appropriate protection.
5. The application creates a schedule bound to the exact user, realm, and client.

In Keycloak, issuing offline tokens also involves the user's `offline_access` realm role, client role scope, and corresponding client scopes. Do not merely append a scope string to a URL and assume it will be granted. See [Keycloak offline access conditions](https://www.keycloak.org/docs/latest/server_admin/#_offline-access).

OIDC has specific rules for obtaining consent for offline access, including cases with distinct handling conditions. Do not infer that a normal login constitutes consent for all background processing; inspect the actual authorization policy and consent flow. Refer to [offline consent rules](https://openid.net/specs/openid-connect-core-1_0.html#OfflineAccess).

Do not use an administrator's offline token as a generic credential for the entire system. If a task runs under a service identity and does not need to act on behalf of a specific user, evaluate an appropriate service-account model. The two models differ in permission principals and revocation responsibilities.

## 4. Time Limits to Distinguish

Key settings have the following meanings:

| Setting | Limit Type |
|---|---|
| Offline Session Idle | Inactivity time limit for the offline session |
| Offline Session Max Limited | Enables enforcing a maximum age limit |
| Offline Session Max | Maximum lifetime when the limit is enabled |
| Client Offline Session Idle | Shorter idle limit for a specific client |
| Client Offline Session Max | Client maximum lifetime limit, contingent on realm limit enablement |

Successful refreshes keep activity alive under idle policy, but do not negate maximum lifetime limits. Client settings must not be used to infer that the global offline user session changed. See [Session and token timeouts](https://www.keycloak.org/docs/latest/server_admin/#_timeouts).

Do not use default values remembered from another version to design task schedules. Deployment profiles must record effective realm values and client overrides.

### Example with One User and One Client

Suppose an operations team intentionally chooses these illustrative values:

```text
Realm offline idle:           7 days
Client offline idle:          2 days
Realm offline max:            30 days
Client offline max:           14 days
Realm max limit:              enabled
```

If the task refreshes successfully every 12 hours, it never hits the 2-day idle limit, yet it still requires re-authorization when reaching the effective maximum age limit. A refresh near the last day does not turn a 14-day grant into an indefinite grant.

If the task stops after day four and stops refreshing, the idle limit can terminate offline token usability before the maximum lifetime limit. Looking only at the initial grant timestamp and adding 14 days misses this condition.

This is a mental model for a simple example, not a formula reproducing every server detail. Multi-client systems have interrelated sessions and activity timestamps; verify actual values and behavior in the running version. When testing near time boundaries, account for synchronization mechanisms and tolerances applied by the deployment.

### API Activity Does Not Substitute for Refresh

A worker continuously calling an API with an existing access token is not necessarily updating the offline session's last-used timestamp. When investigating idle expiration, log the last successful refresh, not just the last job execution.

Conversely, a worker refreshing periodically even with no work to do may keep permissions alive longer than originally intended. Policy should state why permission must be maintained, when it must stop, and when to require the user to re-authorize.

## 5. Do Not Equate Offline Tokens with "Permanent Tokens"

Some older docs or applications rely on offline tokens lacking `exp` or responses having `refresh_expires_in: 0`. Those indicators do not prove the offline session is exempt from idle timeouts, revocation, or server limits.

Keycloak's upgrading guide describes changes so offline refresh tokens always include `exp` and lifetimes reflect the relevant idle limit. Therefore, interpreting claims and responses must match the deployed version. See [Upgrading Guide, refresh token lifespan changes](https://www.keycloak.org/docs/latest/upgrading/).

In client design:

- Use expiration metadata for sensible scheduling, while still handling server rejection before the expected time.
- Never decode a token yourself and treat the result as the sole source of truth for whether permission remains valid.
- Never hardcode that offline tokens always lack `exp`, always have `exp` as in every old version, or always live a fixed number of days.
- Distinguish the expiration metadata of a held token from the maximum lifetime of the authorization chain maintained via refreshes.

A token may still appear unexpired on paper yet be rejected by the server because the grant was revoked. Conversely, an offline grant still allowed to exist does not mean every old token copy can be reused after rotation.

## 6. Refresh and Rotation in Background Applications

Applications use offline tokens at the token endpoint under the refresh grant. Conceptual request shape:

```http
POST /realms/employees/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&client_id=report-worker&refresh_token=<stored-offline-token>
```

Confidential clients must also use their configured client authentication method. Never place tokens or client secrets in URLs, logs, or command histories. Keycloak OIDC endpoints are described in [Securing applications with OpenID Connect](https://www.keycloak.org/securing-apps/oidc-layers).

When rotation is active, the application must save the new token from the response and stop using the invalidated copy. Distinguish rotation from full grant revocation: replacing a token on each refresh does not necessarily end the offline grant.

OAuth Security BCP analyzes refresh token theft risks and mitigations such as rotation or sender-constraining tokens where supported. See [RFC 9700, protecting refresh tokens](https://datatracker.ietf.org/doc/html/rfc9700#section-4.14).

### A Common Architectural Bug

```text
Worker A reads token R1
Worker B reads token R1
Worker A refreshes successfully and saves R2
Worker B still sends R1
```

If policy disallows reusing R1, Worker B fails. Increasing retry counts with the same R1 does not fix the concurrency cause.

A deployment design can designate a single refresh owner per grant, using locks or version-checked updates. Records should include realm/issuer, user, client, grant identifier, and storage version, rather than keying only by email.

Illustrative pseudocode:

```text
acquire exclusive processing right for grant
read current token and record version
if grant is marked stopped: do not refresh
perform refresh with appropriate client authentication
if successful:
    save new token when response contains replacement token
    update expiration metadata and record version
    deliver token only to tasks still permitted to run
if error indicates grant is no longer valid:
    mark re-authorization required
    stop tasks depending on the grant
release processing right
```

If a request times out after the server may already have processed it, the application may not know whether the old token is still usable. A recovery strategy aligned with actual rotation policy is needed rather than assuming refresh can be retried indefinitely without state change.

## 7. Which Events Terminate Offline Access?

Separate explicit operations from guesses based on button labels:

| Event | How to Evaluate |
|---|---|
| Regular browser logout | Does not revoke offline access by default |
| Effective offline idle or max age reached | Server may reject refresh per policy |
| User revokes application access | Verify associated offline grant/session can no longer refresh |
| Administrator revokes by scope | Verify exact user, client, realm, and session type |
| Sign out all active sessions | Behavior must be checked per version; do not conflate with browser logout |
| Password or authentication factor change | Check "sign out other devices" option and version behavior |
| Delete token from application store | Only blocks the deleted app copy; does not prove stolen copies are invalid |
| Stop scheduler | Stops running jobs; does not prove permission in Keycloak was revoked |

Keycloak allows users and administrators to view or revoke offline access via appropriate management tools. UI placement and action scope must be verified on the deployed version; never rely on the online session disappearing as the sole proof.

### Notable Version Differences

Keycloak release notes record changes to the administrative **Sign out all active sessions** action to remove both regular sessions and offline sessions. This is why you must test the exact action used in incident response procedures rather than relying on names or experience from old versions. See [Keycloak Release Notes](https://www.keycloak.org/docs/26.5.7/release_notes/).

The upgrading guide also describes changes to the **Sign out from other devices** option: default checked state and offline session coverage vary by release. Therefore, "password changed" is not an adequate description of a revocation action. Record the exact action, options, version, and verified outcome. See [Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/).

There is no need to turn this lesson into a per-version button list. What operations must maintain is an event–scope–outcome table verified on the exact deployed build.

## 8. Token Revocation, Session Termination, and Consent Revocation

These are related concepts, though not completely identical:

| Concept | Operational Question |
|---|---|
| Revoking a token | Is the specific token still accepted by the server? |
| Ending an offline session | Can tokens depending on that session still refresh? |
| Revoking consent or grant | Does the application still hold granted offline permission? |
| Applying broad revocation policy | Which users/clients/sessions are affected? |

Keycloak provides the `/realms/{realm}/protocol/openid-connect/revoke` endpoint. Documentation notes that when revoking a refresh token, the user's consent for the corresponding client is also revoked. Therefore, inspect the scope of impact before treating it as a simple "delete one token string" action. See [Keycloak Token Revocation endpoint](https://www.keycloak.org/securing-apps/oidc-layers#_token_revocation_endpoint).

Per RFC 7009, a revocation request may return HTTP 200 even when the token is invalid or already revoked. Hence, a 200 response is not proof that a live token was just revoked in the exact intended scope. See [OAuth 2.0 Token Revocation](https://datatracker.ietf.org/doc/html/rfc7009#section-2.2).

Stronger evidence is attempting a controlled refresh with the target grant, observing admin state, and confirming out-of-scope grants continue working if policy intends to keep them.

Do not automatically apply realm-wide revocation to handle an individual task. Choose the smallest scope satisfying the goal, while using an auditable process when broad revocation is needed.

## 9. Backchannel Logout Notifications and Offline Access

The OIDC Back-Channel Logout specification distinguishes refresh tokens with `offline_access` from regular refresh tokens: offline access is typically not revoked merely due to an online session logout notification. See [Back-Channel Logout Actions](https://openid.net/specs/openid-connect-backchannel-1_0.html#BCLogoutActions).

Keycloak has a **Backchannel logout revoke offline sessions** setting associated with the `revoke_offline_access` event. This is an extension whose support on both sides must be verified; do not assume every RP or IdP understands that event. Setting details appear in [Keycloak Logout settings](https://www.keycloak.org/docs/latest/server_admin/).

If a broker is present, clarify notification direction, token issuer, receiving client, and which system owns the offline session. A session logout notification from an external IdP does not automatically prove all offline permissions across all layers were revoked.

Simply flipping a configuration flag is not enough to conclude an application stopped processing. Verify both Keycloak state and the receiving, invalidation, or job-stopping mechanisms in the related application.

## 10. Stopping Jobs Is Part of Termination Policy

Suppose a user chooses "Disconnect periodic report job". An application-level workflow might include:

```mermaid
flowchart LR
    A[Receive disconnect request] --> B[Mark grant ineligible to run]
    B --> C[Block new schedules and refreshes]
    C --> D[Revoke offline access per scope]
    D --> E[Verify no new tokens issued]
    E --> F[Handle local tokens and data per policy]
    F --> G[Record outcome or remaining follow-up]
```

This is a process design, not a mandatory ordering imposed by Keycloak's protocol. During incident response, central revocation may need to happen immediately; the application must still handle running tasks and credential copies.

### Race Window Between Refresh and Revocation

A worker may have received a new access token right before revocation occurred. If the API only verifies JWTs locally, that token can continue being accepted until expiration per API mechanics.

Thus, there are at least three distinct timestamps:

```text
T_stop_jobs:     no new tasks created
T_stop_refresh:  no additional access tokens acquired
T_stop_api:      API no longer accepts the associated authority
```

These three timestamps do not automatically coincide. If business needs require immediate stoppage, an authorization check and block must exist at the appropriate enforcement point rather than waiting for the next refresh.

One application design attaches a state or authorization generation to the grant. Workers check generation before starting sensitive work and before committing refresh results. This prevents a late response from accidentally re-enabling a task the user disconnected.

### Do Not Finish by Deleting Only the Local Secret

Deleting the offline token from the application database removes the copy the application holds. If the token was previously copied, the copy does not vanish. Revocation must happen at the issuing authority, alongside investigating and shutting down related usage paths.

Conversely, once Keycloak revokes access, the application still needs to clean up unused credentials and reflect a "re-authorization needed" status instead of continuing to report the job as active.

## 11. Intentional Storage and Observability

Offline tokens stay usable longer than an interactive session, so they must be managed as sensitive credentials. Storage must have access controls, appropriate encryption, and auditability; never ship the token to a browser if the job actually runs on the backend and the browser has no need to hold it.

Management records may store:

```text
issuer / realm
stable user ID within issuer scope
client ID
grant identifier or secret reference
run status and authorization generation
issuance timestamp, latest successful refresh
server expiration metadata
stop/revocation timestamp and reason
```

Never write raw tokens into logs, metrics, URLs, traces, or tickets. Use correlation IDs and secret-store references to link events.

Useful operational signals include active grant count, failed refreshes by reason group, time from disconnect request to worker stoppage, and rate of tasks requiring re-authorization. Do not use unbounded labels containing user IDs or tokens in metrics.

Transient network errors and invalid-grant errors must be handled differently. Retry with backoff can fit transient errors; `invalid_grant` must be analyzed against lifecycle and rotation rather than creating infinite refresh loops.

## 12. Sample Policy for a Report Export Job

The table below is an example decided by a design team, not a Keycloak default configuration:

| Event | Product Policy |
|---|---|
| User logs out of UI | Scheduled reports continue if offline grant remains valid |
| User chooses to disconnect report | Stop schedule, revoke associated grant, clean stored info |
| Offline access hits idle or max | Transition job to re-authorization required |
| User changes password | Follow defined procedure; do not guess revocation scope |
| Account handled for security incident | Revoke centrally, block jobs, and inspect unexpired tokens |
| Role or data scope changes | Re-evaluate permissions at execution time; do not treat offline access as frozen privileges |
| User logs back in | Do not auto-enable disconnected jobs without an appropriate authorization action |

Policy must be surfaced in the UI: users should see which tasks continue running after logout and have a way to disconnect them. This clarity prevents valid offline functionality from being mistaken for broken logout.

## 13. Testing Termination Policies

Use dedicated test clients and users; timeouts may be shortened in a test environment to observe lifecycles. Never alter production timeouts just to run a quick test.

### Minimum Test Set

| Case | Outcome to Confirm |
|---|---|
| Valid offline access grant | Receives expected grant type and metadata; app stores securely |
| Regular browser logout | Online and offline outcomes match published policy |
| No refresh past idle | Refresh rejected per effective configuration |
| Steady refresh hitting max | Activity does not extend beyond maximum lifetime limit |
| Targeted grant revocation | Targeted refresh fails; other scopes match expectations |
| Rotation with two concurrent workers | Old token not used against policy; new token not lost |
| Timeout after refresh request | Recovery strategy works without blind infinite retries |
| Revocation during worker refresh | Late response does not re-enable stopped grant |
| Access token issued before revocation | API demonstrates the committed blocking window |
| Broad administrative action | Covers offline sessions matching the exact version and runbook |

For each case, record Keycloak version, realm/client settings, timestamps, grant subject, and two independent results: whether the token endpoint still issues new tokens, and whether tasks/APIs still execute.

Do not conclude revocation failed just because a history record remains visible. Also do not conclude revocation succeeded just because the online session table is empty. Combine administrative state, controlled refresh attempts, and application behavior.

## 14. Scenario Exercise

A reporting service holds an offline token and refreshes every hour. A user logs out of the browser at 17:00. The 18:00 report is still generated. The operations team thinks Keycloak ignored logout and proposes lowering SSO Session Max to 5 minutes.

Identify the flaw in this reasoning and propose suitable handling criteria.

A sound answer is that offline access is designed to persist independently of regular browser logout; reducing online session limits does not directly address offline permissions. First determine whether reporting is supposed to continue after logout. If not, the product action must stop the job and revoke offline access in the right scope, then verify refresh is rejected.

If the requirement is "process no data after 17:00", running workers and access tokens issued prior to revocation must also be handled. Changing a timeout or deleting only the token in the app store is insufficient proof that requirement was met.