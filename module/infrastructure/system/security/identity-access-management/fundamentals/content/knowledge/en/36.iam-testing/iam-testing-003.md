# Session Test

## 1. What Does Session Testing Need to Prove?

A **session test** tests the conditions for creating, using, modifying, and terminating an authentication session. The goal is not just seeing that a user can log in, but proving the system does not continue granting privileges via a session state that is no longer valid.

For example, the UI shows a successful logout message and redirects to the home page. If another request can still use the old cookie to read protected data, the page redirect does not prove the session was invalidated.

A session test suite must cover both directions:

- A valid session lets the right subject continue using granted functionality.
- An expired, revoked, replaced, or invalid session no longer grants privileges outside policy.

This lesson focuses on IAM test design. Specific status codes, APIs, and lifetimes must come from the contract of the application under test rather than applying one default set of values to every system.

## 2. Distinguishing States Often Grouped Under "Session"

An SSO application can simultaneously hold multiple states:

| State | Illustrative Management Point | Test Question |
| --- | --- | --- |
| Application session | Application backend or session store | Are business requests recognized as logged in? |
| IdP session | Identity provider | Can the user perform SSO login without re-verifying? |
| Access token | Issuer and token-accepting APIs | Do APIs still accept the token per contract? |
| Refresh token | Component managing renewal flows | Can the client still obtain new tokens? |
| Pending auth transaction | Login orchestrator | Are callbacks, MFA, and next steps still tied to the right transaction? |

Logging out of the application does not automatically prove the IdP session ended. Revoking a refresh token does not automatically prove all issued access tokens immediately lose validity. Tests must pinpoint which state changed and which access paths are affected.

Without separating these layers, testers may draw wrong conclusions when, after application logout, the browser immediately re-authenticates via SSO using a still-valid IdP session. Whether that behavior meets requirements depends on the type of logout the product commits to.

## 3. Writing the Lifecycle Contract Before Writing Tests

The following questions need clear answers:

| Topic | Details to Define |
| --- | --- |
| Session creation | After which step is a session created and to which subject is it bound? |
| Assurance level change | How does MFA or re-authentication modify state? |
| Idle timeout | Which activities refresh the last-active timestamp? |
| Absolute timeout | From which point is maximum lifetime measured, and can it be extended? |
| Renewal | By what rules are sessions and tokens rotated or extended? |
| Logout | Does logout cover one device, one app, or what full scope? |
| Revocation | Which account or permission changes invalidate the session? |
| Concurrency | How are multiple sessions and simultaneous requests handled? |
| Dependency failure | If the session store or IdP is lost, how does the system respond? |

These conditions form the basis for expected results. A test stating only "must log out after 15 minutes" lacks detail if it is unknown whether background polling or refreshes occur during that window and whether those activities count as session activity.

A simplified lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Unauthenticated
    Unauthenticated --> AuthenticationPending: Start authentication
    AuthenticationPending --> Active: Complete auth requirements
    AuthenticationPending --> Unauthenticated: Failure or transaction expired
    Active --> Active: Valid activity or renewal
    Active --> ReauthenticationRequired: Additional auth required
    ReauthenticationRequired --> Active: Completed per policy
    Active --> Terminated: Logout, expiration, or revocation
    ReauthenticationRequired --> Terminated: Expired or revoked
    Terminated --> Unauthenticated: Request requires new login
```

This diagram is a test model; the product need not use these exact state names. Steps like additional authentication can be implemented in various ways, but must maintain access restrictions until the required conditions are met.

## 4. Preparing Test Data and Environment

Use synthetic accounts with explicit roles and tenants. Have at least two distinct subjects to detect session confusion and two distinct resource scopes to test permission boundaries.

Test clients need isolated cookie jars or browser contexts. Two tabs in the same browser profile normally share applicable cookies; they do not automatically represent two independent users. Conversely, two separate browser contexts can simulate two devices or two independent sessions per test objectives.

Prepare ways to observe outcomes without logging secrets in reports:

- A protected endpoint returning identity or synthetic data sufficient for verification.
- Audit timestamps or authorized state-query results in the test environment.
- Controllable clocks if architecture permits, for stable timeout testing.
- Correlation IDs per scenario instead of printing raw cookies or tokens.

Do not use admin accounts or real data merely for convenience. If time simulation is needed, clock-control mechanisms should belong to clearly scoped test infrastructure; never expose a public endpoint allowing auth time changes in production.

## 5. Testing Session Creation and Correct Identity Binding

A basic success scenario must confirm:

1. Before login, the client cannot read resources requiring authentication.
2. After completing required authentication steps, the client receives the appropriate session state.
3. Protected requests recognize the right subject and tenant.
4. Other clients' sessions are unaffected.
5. Granted permissions match policy, not all permissions simply by virtue of logging in.

Failure-path testing must confirm a full authenticated session is not created on wrong credentials, cancelled transactions, or incomplete MFA.

A temporary state after the password step must not act as a full-assurance session if policy also requires MFA. Lower-assurance actions may still be allowed, but that function set must be clearly defined and tested separately.

### Session Fixation and Session Identifier Changes

For designs using server-side session IDs, verify that a pre-login context is not preserved as an identifier usable to hijack the post-authentication session. When the system rotates session IDs per policy, confirm the old ID can no longer access resources under the new identity.

A test scenario uses a pre-authentication session value in an authorized environment, completes login, and then retries the prior value against a protected endpoint. Checking merely that the new cookie differs from the old cookie is insufficient if the backend still accepts both.

After step-up authentication or privilege changes, identifier rotation or context binding must fit the session mechanism in use. Do not apply a single ID-rotation operation to every architecture, but always verify old state does not silently carry extra privileges outside the design.

## 6. Cookies and Client-Side Storage

If the application uses session cookies, test both issuance attributes and browser behavior.

| Factor | What to Check |
| --- | --- |
| `Secure` | Sensitive cookies restricted appropriately to secure transport |
| `HttpOnly` | Cookies protected from direct script reads with corresponding configuration |
| `SameSite` | Value fits application flows, including cross-site SSO |
| `Domain` and `Path` | Cookie transmission scope is no broader than designed and avoids cookie collision |
| `Max-Age` or `Expires` | Browser storage lifetime matches policy |
| Cookie deletion | Attributes used when deleting match the scope of the cookie to remove |

Cookie storage lifetime does not replace server-side session lifetime. If a browser retains an old cookie, the backend must still reject it once the session expires. Conversely, deleting a cookie on one client does not automatically revoke a copied value.

`HttpOnly` does not prevent all actions by malicious scripts: scripts running in the application context may still issue requests to which the browser attaches cookies. Session testing must pair with script controls and action protections rather than treating a cookie flag as a complete guarantee.

`SameSite` likewise does not replace complete anti-request-forgery design. State-changing operations like logout, profile edits, or session management must be tested against their chosen protection mechanism while ensuring valid SSO is not broken by cookie configuration.

For applications storing tokens via other mechanisms, test storage location, access scope, and corresponding cleanup paths. Do not mark cookie tests as covering the full token lifecycle.

## 7. Idle Timeout and Absolute Timeout

**Idle timeout** limits the duration without policy-recognized activity. **Absolute timeout** limits the total lifetime of a session from a defined anchor point, regardless of continued activity.

A hypothetical configuration uses a 15-minute idle timeout and an 8-hour absolute timeout. If the expiration rule is `elapsed >= timeout`, scenarios can be constructed:

| Scenario | Expected Result Under Assumption |
| --- | --- |
| Protected request just before 15 minutes of inactivity | Still valid if all other conditions hold |
| Request at exactly 15 minutes of inactivity | Old session no longer accepted |
| Recognized activity at minute 14 | Idle anchor updated per policy |
| No new activity from minute 14 to minute 29 | Reaches idle threshold again and expires |
| Continuous activity reaching 8 hours from creation | Bounded by absolute timeout per contract |

Values are illustrative only, not universal lifetime recommendations. Test before, at, and after boundaries to catch comparison bugs or unit mismatches.

Whether background polling, static asset loads, token refreshes, and browser pings update idle time must be explicitly specified. If every poll extends the session, an open page with no user interaction might never hit idle timeout as intended.

Use a controllable clock or appropriate wait mechanism in integration tests. Do not arbitrarily change a shared machine's clock. In distributed systems, also test the impact of clock skew within design-permitted bounds.

## 8. Logout and Revocation: Testing with Stale State

An application logout scenario should retain a reference to pre-logout session info in protected test memory, then verify that access paths using that state change per contract.

```text
clientA = create client with isolated cookie jar
log in clientA with test account
oldSession = retain session reference in test memory

call protected endpoint with clientA
verify right subject and permissions

perform valid logout
re-call endpoint using oldSession state
verify access is no longer permitted with terminated session
```

This is pseudocode illustrating the concept, not an existing API in the repository. Test reports should not print raw `oldSession` values.

For all-device logout or SSO-wide logout, include the related clients and applications. If revocation propagates asynchronously, establish an agreed convergence deadline and test up to that deadline; do not evaluate using an arbitrary sleep and declare success.

An outcome matrix can separate:

| Action | Application Session | IdP Session | Refresh Token | Issued Access Tokens |
| --- | --- | --- | --- | --- |
| App logout | Per app commitment | May still remain | Per token management flow | Per verification and revocation mechanism |
| SSO logout | Check participating parties | Must change per commitment | Per logout scope | Do not assume every token is immediately rejected |
| Revoke specific session | Only targeted session per policy | Depends on session relationship | Check related tokens | Check designed behavior |

Do not fill every cell with "revoked" simply because one endpoint returned success. Each state requires corresponding evidence.

## 9. Account, Password, and Permission Changes

Lifecycle events can affect existing sessions:

- Locking or disabling an account.
- Changing a password or authentication method.
- Removing roles, changing groups, or switching tenants.
- Revoking special privileges or temporary admin sessions.
- Risk changes triggering re-authentication requirements.

Not every system terminates every session identically for every event. Tests must derive expected outcomes from the specific policy, including acceptable propagation delays and states requiring refresh.

For example, after removing an export permission, a user might retain their login session but no longer be able to run `export`. If tests check only whether the user was logged out, they may miss old permissions lingering in caches or claims.

For disabled accounts, test new login paths, existing sessions, renewals, and background jobs acting on the user's behalf per policy scope. Do not check only the login screen.

## 10. Concurrent Sessions and Competing Requests

Certain bugs surface only under simultaneous operations:

| Scenario | What to Check |
| --- | --- |
| Two devices log into same account | Are limits and per-session management enforced? |
| Revoke session A | Is session B retained or revoked within the right scope? |
| Two concurrent refresh requests | Are designed rotation and reuse-prevention rules honored? |
| Logout concurrent with business request | Are clear bounds enforced for in-flight and new requests? |
| Instance loss mid-transaction | Do other instances handle shared state properly? |
| Login account B after A in same client | Does any data or privilege from A get misused? |

With rotating refresh tokens, two near-simultaneous valid requests from the same client can create a race condition. Tests must validate actual concurrency handling rather than assuming every repeated request is an attack or every attempt must succeed.

Crucially, an invalidated value must not become a path to mint new sessions or tokens outside policy. If the implementation includes a grace window or reconciliation logic, explicitly document the scope and test those limits.

For requests in flight when logout occurs, product requirements must define at what point a request is considered accepted and what level of cancellation is feasible. Do not assume an operation completed prior to revocation must automatically roll back.

## 11. Browser History, Caching, and Secondary Data Paths

After logout, the Back button might display a cached page. Distinguish two issues: whether new requests are still permitted by the backend, and whether stale data remains unintentionally visible.

Verify cache policies on sensitive responses per design, client-side stored state, and cleanup of related app data when switching accounts. A backend rejecting properly does not automatically erase data the client previously downloaded.

Paths to review include file downloads, export links, long-lived connections, background APIs, and pending jobs. These may carry separate lifetimes or authorization tokens; logging out of the main session does not automatically prove all such paths are invalidated.

Do not use the UI hiding the username as the sole pass criterion. Issue meaningful requests or state checks against each actual access path.

## 12. Dependency Failures and Test Result Safety

When the session store, IdP, or state source is unresponsive, verify the application handles it per the designed fallback. A session read error must not default to creating a privileged principal.

If the system allows continuing via still-valid cached state, verify scope, data age, and permitted actions. Do not treat "the page still opens" as proof that degradation policy is enforced properly.

Each test should record sufficient preconditions, actions, expected outcomes, actual outcomes, and sanitized evidence. Avoid capturing tokens, cookies, recovery codes, or real account info in artifacts.

A single successful run with a fresh cookie jar does not prove reusing stale state is safe. Good test suites actively replay previously valid states after modification, check time limits, and cross-check distinct session/token layers.

A session test is valuable when it proves valid sessions serve the right subject, while expired or invalidated sessions no longer grant privileges outside the contract. Page redirects, logout banners, and a single HTTP code are only indicators; the real proof lies in the access behavior of every tested state.
