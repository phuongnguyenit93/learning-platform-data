# Testing Across Multiple Applications and Multiple Devices

A Sign Out button can work properly in the tab just clicked while leaving another application continuing to accept the old session. The reverse can also happen: an operation intended to terminate one session ends up signing the user out on another device. Both issues are hard to catch if testing only checks that the screen switched to a login page.

Logout testing must define **the scope that must be affected**, **the scope that must remain intact**, and **the time limit for each component to stop accepting the session**. With Keycloak as the centralized identity platform, these criteria must be verified across applications, SSO sessions, and API access paths.

This lesson presents a reproducible testing methodology across multiple clients and device sessions. Examples use protocols, sessions, and observable behaviors applicable to systems in many programming languages.

## 1. Distinguishing Devices, Browser Profiles, Tabs, and Sessions

"Logged in at two places" is an insufficient description for designing a test. You must determine whether those two places share cookies and an identity session.

| Unit | Meaning in Testing |
|---|---|
| Physical device | Computer, phone, or other hardware |
| Browser profile | Relatively isolated container for cookies and browsing data |
| Tab | A UI context; tabs in the same profile usually share cookies |
| Keycloak SSO session | Central login state used by multiple clients |
| Application session | Separate authentication state managed by the application |
| Token set | Issued credentials with their own lifecycle and storage location |

Two tabs in the same profile should not immediately be assumed to be two independent SSO sessions. Conversely, one computer can hold multiple identity sessions when using separate browser profiles.

Two private windows are also not automatically two independent cookie jars; behavior depends on the browser and the lifecycle of private windows. For reliable preconditions, use profiles or browser contexts with explicit isolation mechanisms, then verify the actual sessions in Keycloak.

In this lesson, `D1` and `D2` denote **two verified independent login contexts**, which may live on two real devices or two test profiles. `S1` and `S2` denote two distinct SSO sessions. Do not infer session counts merely from the number of open windows.

## 2. Define the Logout Action Before Setting Expectations

At minimum, separate three action types:

1. **Local logout in application A**: A destroys its own session without inherently terminating SSO.
2. **Logout of SSO session S1 at Keycloak**: terminates the selected identity session and signals clients per integration.
3. **Terminate multiple sessions of an account in a realm**: administrative or account scope broader than one current session, if supported and explicitly chosen.

An administrative "all sessions in realm" action is even broader than terminating one user's sessions. Never use these terms interchangeably in test scenarios.

Keycloak allows observing sessions by user and by client; each user session may involve multiple visited clients. This is a useful source of evidence to verify preconditions and post-logout scope. [Session Management in Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

### Baseline Expectation Matrix

Suppose user `U` has:

- `D1` using `S1`, logged into A and B.
- `D2` using `S2`, logged into A and B.
- A user `V` as an independent control.

| Action | A on D1 | B on D1 | A, B on D2 | User V |
|---|---|---|---|---|
| Local logout of A on D1 | Target local session invalidated | Per policy, typically preserved | Preserved | Preserved |
| SSO logout of S1 | Associated session must end per integration | Associated session must end per integration | Preserved if S2 is out of scope | Preserved |
| End all sessions of U in chosen realm | Invalidated per operation scope | Invalidated per operation scope | Invalidated per operation scope | Preserved |

"Invalidated" in the table is a criterion for old sessions and protected access paths. It does not mean every UI screen disappears at the exact same instant. For each application, also document the detection mechanism and acceptable time window.

If product policy differs from this sample matrix, change expectations before running. Never edit expectations after observing results just to mark a test case as passing.

## 3. Building a Small but Discriminating Test Environment

You can start with the following model:

```mermaid
flowchart TB
    KC[Keycloak\nRealm academy]
    D1[D1: isolated profile\nSSO Session S1]
    D2[D2: isolated profile\nSSO Session S2]
    A[Application A\nOIDC, backend session]
    B[Application B\nOIDC, SPA or different session type]
    API[Protected API]
    D1 --> A
    D1 --> B
    D2 --> A
    D2 --> B
    A --> KC
    B --> KC
    A --> API
    B --> API
```

Applications A and B should represent at least two state-management styles present in the product. If production has both OIDC and SAML, add a SAML client and protocol-specific criteria.

There is no need to spin up dozens of applications upfront. A model with two clients, two isolated sessions, and one control account already catches many scoping bugs. Only expand to match full production architecture once the baseline model is clear.

### Recording Relevant Configuration

Before a test run, save a sanitized description including:

- Keycloak version, OIDC/SAML library versions, and application build versions.
- Issuer, realm, client, and protocol type of each application.
- How each application manages sessions, tokens, and session caches.
- Front-channel, back-channel, or client-side SSO logout detection mechanism in use.
- Access token lifetimes, SSO session, client session, and relevant cache bounds.
- Browser, tracking-protection mode, and cookie policies.
- Number of application instances, reverse proxies, and relevant network paths.
- Presence of external IdPs, offline permissions, or background refresh flows.

Never record raw client secrets, cookies, or tokens in the description. The goal is reproducing conditions, not creating extra credential storage.

## 4. Preparing Preconditions with Real Sessions

A run should begin from an explainable state:

1. Create test account `U` and control account `V` per lab procedures.
2. On `D1`, log into A as `U`, then open B via SSO.
3. On isolated `D2`, log into A and B as `U`.
4. Create `V`'s session in another isolated context.
5. Confirm `S1` differs from `S2`, and confirm A and B genuinely joined their respective sessions.
6. Verify a request to a protected resource on every application succeeds prior to logout.
7. Record timestamps, reference session identifiers, and active session counts.

Step 6 avoids a common false-positive conclusion: application B's session had already expired beforehand, yet gets counted as a successful logout from the action just run.

### Identifiers to Use

For correlation, record obfuscated or hashed identifiers per lab policy:

| Identifier | What It Answers |
|---|---|
| Issuer and client ID | Which identity scope and application is this? |
| Correlatable SSO session ID | Is this S1 or S2? |
| OIDC `sid`, if supported and stored by app | Which protocol session does the logout notice target? |
| Local session identifier | Did the backend destroy the old session or create a new one? |
| Run ID | Which logs belong to the same scenario? |
| Issuance and expiry timestamps of test tokens | Was API rejection due to logout or natural token expiry? |

Do not use email as the sole key when comparing across realms or tenants. The same email string does not prove the same subject, same issuer, or same session scope.

## 5. Observing Four Result Layers Separately

### 5.1. UI State

Is the username still displayed or gone? Can private actions still be clicked? Does the UI cache still hold old account data?

This matters to users, yet does not prove the backend ended the session. An application can hide menus while still accepting old cookies.

### 5.2. Application Session and Cookies

Use the old session to send a fresh request to a protected resource. The application must handle it as unauthenticated per its contract: APIs may return auth errors; web apps may redirect to authentication.

Do not tie every test case to one single HTTP code. `403` can mean an authenticated user lacking permissions; a redirect may create a new session. Classify per contract and inspect full redirect chains where present.

### 5.3. SSO Session and Continued Token Issuance

Verify whether Keycloak still uses the target session and whether refreshes bound to that session still succeed. Distinguish regular session-bound refreshes from offline credentials if the system uses them.

Do not treat a refresh failure caused by a network error as proof the session was revoked. Record error type, Keycloak-side status, and connectivity conditions.

### 5.4. Already-Issued Access Tokens and APIs

Evaluate old tokens against API policy. If an API only verifies JWTs locally, tokens remaining accepted while unexpired may match the current design; if product requirements demand earlier blocking, that is a gap to address.

Keycloak documentation notes that signing out all sessions does not automatically revoke circulating access tokens immediately. Never treat a session disappearing from the admin screen as proof that all APIs already reject old tokens. [Limits of Keycloak session sign-out](https://www.keycloak.org/docs/latest/server_admin/).

## 6. Scenario 1: Local Logout at A on D1

The goal is confirming narrow impact as designed.

### Sequence

1. Complete preconditions; confirm A and B work on both `D1` and `D2`.
2. Trigger the action explicitly defined as local logout at A on `D1`.
3. Record the timestamp when A's backend destroyed the session, if available.
4. Use A's old session identifier to test a protected resource.
5. Check B on `D1` and both A and B on `D2`.
6. Observe `S1` and `S2` at Keycloak without proactively logging back into A.
7. Only after collecting old-session results, initiate a new login at A to verify the SSO experience.

### Outcomes to Distinguish

If A's old cookie is still accepted, session destruction has a bug. If the old cookie is rejected yet A automatically redirects through Keycloak and creates a new session via the still-valid SSO session, those are two different events.

Thus, compare A's session identifier before and after rather than only observing "the page is still logged in". The test should explicitly log the new-session creation event to avoid misattribution.

In this scenario, B and `D2` act as scope controls. If they get logged out unexpectedly, inspect whether the actual operation accidentally invoked SSO logout or used a query destroying all sessions of the subject.

## 7. Scenario 2: Ending SSO S1 from D1

The goal is confirming logout propagates to clients in `S1` and does not spill over to out-of-scope `S2`.

### Sequence

1. Restore baseline state via a fresh login with clearly recorded identifiers.
2. Confirm `S1` and `S2` are independent and both A and B hold active linked sessions.
3. Execute the SSO logout flow for `S1` from A on `D1`.
4. Record outcomes in Keycloak and logout notifications received by A and B per integration mechanism.
5. Test requests using old sessions on A and B in `D1`.
6. Check control sessions on `D2` and for `V`.
7. Monitor old tokens at the API across the defined time window.
8. Only afterward test a new login to confirm the return experience.

If B uses back-channel, correlate verified notifications against actual session destruction. An "HTTP 200" log from B's endpoint does not tell whether B found the right `sid` or invalidated the session store across every instance.

If B uses front-channel, also test closing the tab or blocking relevant browser conditions. Do not assume a single session's logout reached all applications merely because the central logout page showed success.

Keycloak describes back-channel as direct communication to clients, whereas front-channel depends on the browser of the relevant session. Therefore, test both browser-initiated logout and admin-initiated logout according to actual mechanisms. [OIDC logout in Keycloak](https://www.keycloak.org/docs/26.8.0/server_admin/).

## 8. Scenario 3: Ending Multiple Sessions of U

The goal is testing features the product describes as "sign out across devices" or equivalent admin actions.

Before running, translate the description into an explicit scope:

```text
Account: U
Issuer/realm: academy
Scope: active sessions of U in this realm
Out of scope: user V, other realms, credentials or external sessions
              not committed to be handled by this feature
```

In testing, pick the exact operation applying to `U`. A function ending all realm sessions can affect `V` too and is unsuitable for proving behavior intended only for `U`.

### Points to Verify

- Were both `S1` and `S2` terminated within the chosen scope?
- Did A and B on `D1` and `D2` stop accepting old sessions within the committed time window?
- How were clients using different protocol types handled?
- Can `V` still use valid sessions?
- Were `U`'s sessions in other realms preserved if out of scope?
- Were offline tokens and credentials handled per their separate policy?

Device names shown in the UI are not always precise enough identifiers for tests. Correlate against actual sessions, login timestamps, clients, and appropriate observable data.

## 9. Measuring Latency Without Perturbing the System Under Test

A system might commit to destroying application sessions within seconds while only stopping API access-token acceptance upon token expiry. Measure each milestone separately:

```text
t_request        User or admin sends logout request
t_sso_ended      Evidence exists that SSO session ended
t_notice_seen    Application receives relevant notification
t_local_invalid  Local session is no longer accepted
t_ui_updated     UI reflects logged-out state
t_api_rejects    API begins rejecting old credentials
```

Not every deployment exposes every milestone. When evidence is missing, record "not observable" rather than filling in guessed timestamps.

Self-constructed illustrative data for a single test run:

| Milestone | Relative Time |
|---|---|
| Send logout request | 0.0 seconds |
| SSO termination observed | 0.4 seconds |
| B receives notification | 0.6 seconds |
| Request using old session B rejected | 0.8 seconds |
| B's UI updates | 2.1 seconds |
| Old JWT rejected by API due to expiry | 180.0 seconds |

These numbers are not Keycloak default characteristics. They illustrate why a label like "logout takes 180 seconds" is inadequate: B's session was destroyed early, while the API path has a different window.

### Sampling and Precision

If polling every two seconds, you can only conclude the change occurred between two consecutive checks. Do not report millisecond precision from a test harness polling at multi-second intervals.

Clocks on Keycloak, applications, and test runners must be aligned well enough to explain ordering. Account for clock skew and log-collection latency when comparing timestamps across multiple hosts.

### Avoiding Refreshing State During Measurement

A test harness can accidentally:

- Auto-refresh tokens before every request, leaving it no longer testing the old token.
- Auto-run the login flow and create a new SSO session.
- Auto-follow redirects, turning an unauthenticated response into a fresh successful authentication.
- Send background traffic that alters the idle timer of control sessions.

For measuring old sessions, freeze the test credentials or context, disabling or separating auto-recovery behaviors per lab design. For measuring user experience, keep real behaviors intact. Run the two objectives as two clearly separated parts.

## 10. Expansion Matrix for Real-World Conditions

You do not need to test every combination immediately. Prioritize combinations that change logout mechanisms or session scopes.

| Testing Axis | Representative Values |
|---|---|
| Client type | Backend with session store, SPA, mobile app, SAML service provider |
| Logout initiator | User at A, Account Console, administrator |
| Notification mechanism | Back-channel, front-channel, client-side session detection |
| Browser context | Same profile, isolated profiles, third-party cookie restrictions |
| Application activity | Open tab, sleeping tab, background app, closed app |
| Connectivity | Normal, client temporarily disconnected during notice, offline device |
| Deployment | Single instance, multiple instances, multiple routes behind load balancer |
| Identity | Direct password, external IdP, multiple realms/tenants |
| Concurrent timing | Mid-refresh, mid-API call, mid-relogin |

Keycloak's JavaScript adapter documentation notes that when third-party cookies are blocked, the Session Status iframe may fail to work and clients may only detect logout when refreshing an access token. Thus, results from one browser do not represent all browser policies. [JavaScript adapter browser limitations](https://www.keycloak.org/securing-apps/javascript-adapter).

For offline devices, do not require the UI to receive instant notices over a lost network. Define criteria for whether old sessions remain accepted when the device reconnects, calls new APIs, or attempts refresh, and how local offline data is handled per policy.

With external IdPs, Keycloak logout completing while the IdP still holds a session can make a new login happen very fast. That is a separate issue to record, not proof that the old Keycloak session still exists.

## 11. Recording Results by Expectation and Evidence

A run record should suffice for others to understand the conclusion without rewatching full videos or raw logs:

```yaml
runId: logout-scope-017
scenario: SSO logout S1 from app A on D1
subjectAlias: user-U
realmAlias: academy
baseline:
  D1: S1, A and B active
  D2: S2, A and B active
  control: user-V active
expectation:
  target: S1 and linked application sessions
  preserved: S2 and user-V
  localSessionDeadlineSeconds: 5
observation:
  A_D1: old session rejected
  B_D1: old session rejected after 0.8s
  A_D2: continues working
  B_D2: continues working
  control: continues working
  apiOldToken: remains valid until recorded expiry
result: evaluate against each agreed criterion
```

This is a descriptive template, not a Keycloak configuration file. Deadlines and results must come from real product requirements and actual test runs.

Never mark an entire test run PASS if part of it went unverified. Record items separately:

- SSO scope: passed.
- Local session destruction: passed.
- No impact on D2: passed.
- Rejecting old tokens before business deadline: failed.
- Cleaning UI data when tab wakes up: not tested.

This reporting style tells the team where to fix issues rather than arguing whether a logout button "works".

## 12. Diagnosing from Result Combinations

| Observed Result | Investigation Direction |
|---|---|
| A logged out, B keeps session, S1 still exists | Action may have been local logout only or SSO termination never completed |
| S1 gone, B still accepts old cookie | Notification mechanism, verification, session mapping, or B's cache |
| B logs receiving notice, yet no session changed | `sid`/`sub` data and issuer/client mapping |
| Requests succeed only through certain instances | Session store and cache sync across instances |
| D2 logged out when targeting only S1 | Overly broad session deletion query or wrong admin action selected |
| V also logged out | Scope may be realm-wide or shared session-deletion logic is buggy |
| UI logged out, yet API accepts JWT | Separate UI state, application session, and API token policy |
| API rejects, yet UI keeps private data | UI lifecycle, caching, and tab-resumption handling |
| Logged back in right after logout | Check for new session, remaining SSO, remaining IdP, or auto-login route |
| Results vary by browser | Inspect cookies, iframes, CSP, and actual client mechanisms |

Never change multiple configurations simultaneously when diagnosing. For example, if you lower token lifetime, enable back-channel, and clear caches all at once, it is hard to tell which change fixed the bug. Form one hypothesis, change the relevant factor in the lab, and rerun the smallest test case that distinguishes that hypothesis.

A logout run can be evaluated accurately only when you know which sessions existed beforehand, which scope the action targeted, where old credentials were rejected, and whether out-of-scope sessions stayed alive. Testing across multiple applications and multiple devices turns those commitments into observable evidence.