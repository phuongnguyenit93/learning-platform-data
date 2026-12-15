# First Sign-In and Session Observation

## 1. Goal: seeing the state behind the login screen

A Keycloak sign-in is not merely submitting a username and password and navigating to a new page. The browser goes through an authentication transaction, Keycloak creates or reuses a user session, the client receives the protocol result, and the UI continues operating based on that state.

This lab uses the built-in Account Console in a realm to observe:

- The redirect sequence when not yet signed in.
- The difference between a temporary authentication transaction and an established SSO session.
- Cookies in the browser, tokens in the client, and session records at Keycloak.
- What happens when reloading the page, opening another tab, signing in from another browser profile, and signing out.
- Why a UI still displaying a username is not enough to prove the server-side session is still valid.

The Account Console lets you inspect a real client without building an application first. This lesson does not require a specific framework, backend language, or ecosystem security library.

## 2. Prepare the observation environment

Assume the Keycloak lab is running at:

```text
http://localhost:8080
```

Prepare the following objects:

| Object | Lab value | Requirement |
|---|---|---|
| Realm | `learning-lab` | Separated from the `master` admin realm |
| User | `learner01` | Enabled, with a known password |
| Observed client | The realm's Account Console | Default configuration unaltered in ways that break login |
| Admin profile | Browser Profile A | Has permission to view the lab user's sessions |
| First learner profile | Browser Profile B | Initially has no login session in the lab realm |
| Second learner profile | Profile C, used in a later step | Separate cookie jar from Profile B |

If the realm or account does not exist yet, create them via the Admin Console before proceeding. Use synthetic data only. To avoid introducing extra steps outside the lesson, you can set a non-temporary password and leave email verification unrequired for the lab user. If required actions or MFA are still enabled, note them as additional flow steps rather than treating them as session errors.

Account Console address:

```text
http://localhost:8080/realms/learning-lab/account/
```

If your environment uses a different hostname or port, substitute it consistently throughout the lesson. `localhost` and `127.0.0.1` are not the same hostname for cookies and origins. Do not switch back and forth between the two when comparing results.

### Why are separate browser profiles needed?

A new tab normally shares cookies with other tabs in the same profile. Two private windows of the same browser can also share the same private context, depending on the browser and when they were opened. Therefore, to test two independent cookie stores, use two separate browser profiles or two browsers with isolated storage.

Keep the admin UI in Profile A, and perform `learner01` actions in Profile B/C. This layout reduces confusion and avoids accidentally capturing admin credentials while inspecting network traffic.

## 3. Three types of state to distinguish

| State | When it appears | Role |
|---|---|---|
| Authentication session / login transaction | When starting a flow and stepping through authentication | Tracks an incomplete login progress |
| Keycloak user session | After the user authenticates through the flow | Represents the user's session in the realm and the basis for SSO |
| Client session and client state | When a client participates in the session/protocol | Associates the session with the client and supports the client's token lifecycle |

An authentication session is not a logged-in user session. Seeing a flow-support cookie on the password entry screen does not prove the user has authenticated successfully.

In an application system with a backend, there may also be an **application session** created separately by the backend. The Account Console in this lab is a Keycloak UI client; its observed behavior does not mean every external application stores state identically.

Cookies and tokens are also not the same thing:

- Cookies are sent by the browser according to domain, path, Secure, SameSite, and related attributes.
- Access tokens are used by the client to call resources per the designed mechanism, typically via the `Authorization` header.
- ID tokens provide the OIDC authentication result to the client.
- Refresh tokens, if issued, serve requests for new tokens according to session policy.

A token can expire while the SSO session remains active. An application session can expire while Keycloak still recognizes the user. This lab helps separate those layers rather than calling everything "session."

## 4. Open Developer Tools before the first sign-in

In Profile B:

1. Open a blank page or the lab realm's Account Console page.
2. Open the browser's Developer Tools.
3. Select the Network tab.
4. Enable preserving logs across navigations, usually named Preserve log or equivalent.
5. If you want to observe page-load requests more clearly, toggle disable cache while DevTools is open as supported by the browser.
6. Open the cookie/storage inspection area, usually under Application or Storage.

There is no need to clear cookies for the entire browser. If cleanup is needed, only clear data for the lab origin within the active profile, after confirming no needed data remains.

### Protect observed data

Network logs may contain passwords submitted via forms, authorization codes, tokens, and cookies. Even in a lab, never export raw HAR files, copy full headers, or share screenshots containing these values.

The goal is to record endpoint names, status codes, sequence, and security attributes. In result tables, use markers like `<redacted>` for codes, tokens, cookies, `state`, and sensitive identifiers.

Never paste tokens into public JWT decoder websites. If you need to inspect claims, use only trusted local tools and understand that decoding a payload is not verifying its signature.

## 5. Perform the first sign-in

### 5.1. Open the Account Console without a session

In Profile B, navigate to:

```text
http://localhost:8080/realms/learning-lab/account/
```

Without an active matching sign-in state, the Account Console initiates the login flow and the browser is redirected to the realm's authentication page.

In Network, locate the request to the authorization endpoint, typically with a path like:

```text
/realms/learning-lab/protocol/openid-connect/auth
```

Observe the parameter structure without copying sensitive values:

| Parameter | What to identify |
|---|---|
| `client_id` | Client requesting sign-in; for Account Console this is typically the console's corresponding client |
| `redirect_uri` | Where the client receives the result after completing the flow |
| `response_type` | Requested response type, typically `code` in modern flows |
| `scope` | Requested scopes; OIDC requires `openid` |
| `state` | Data correlating the request and callback |
| `nonce` | Binds the OIDC request to the ID token result when used |
| PKCE parameters | Challenge and method if the client uses PKCE |

Do not add or edit redirect URIs on built-in clients just to make an error disappear. If the Account Console client was altered previously, restore it per the lab environment procedure or use a clean test realm.

### 5.2. Enter the learner account

Sign in with `learner01` and the lab password. If there is a required action step, complete it or record the active policy accurately.

You may also observe form and flow handling requests, but there is no need to memorize internal paths or temporary UI parameters. They are not a stable API for an external application to automate password submission.

Upon successful sign-in, the browser returns to the Account Console and displays the appropriate account details.

### 5.3. Observe the return trip to the client

A conceptual sequence:

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Account Console
    participant K as Keycloak Authentication Service
    B->>C: Open Account Console
    C-->>B: Initiate sign-in request
    B->>K: Authorization request
    K-->>B: Authentication page
    B->>K: Submit credentials
    K->>K: Authenticate and establish user session
    K-->>B: Return result to redirect URI
    B->>C: Resume at client
    C->>K: Exchange code per client mechanism
    K-->>C: Tokens and valid result
    C-->>B: Render account area
```

The Account Console and authentication service may share the same origin in the lab. Separating them in the diagram illustrates client responsibilities versus authentication responsibilities, rather than claiming they are two independent servers.

Depending on the response mode and client implementation, `code` and `state` may appear in the query string or fragment of the callback URL and be processed very quickly by the client. Fragments after `#` are not sent by the browser as part of HTTP requests to the server. Therefore, do not conclude "there was no callback" merely because you do not see `code` in the query string of a Network request.

If the client exchanges tokens in the browser, you may see a POST to the token endpoint. If another application uses a backend to exchange the code, that exchange step will not appear as a browser request. That is an architectural difference, not a sign of a missing protocol step.

## 6. Observe cookies before and after sign-in

In the lab origin's cookie section, record attributes rather than values:

```text
Cookie name
Domain
Path
Expires or Max-Age
Secure
HttpOnly
SameSite
When it appears or changes
```

Cookie names may vary by version and feature. In some deployments you may see names such as `AUTH_SESSION_ID`, `KEYCLOAK_IDENTITY`, or `KEYCLOAK_SESSION`, but do not treat this list as a fixed contract across all versions.

The categories to understand are:

| Category | Observed role |
|---|---|
| Authentication transaction cookies | Help Keycloak track the flow before sign-in completes |
| Identity/SSO cookies | Help the browser return to Keycloak with the right session context |
| UI or preference cookies | May serve language or UI state; do not prove identity |

### Meaning of the attributes

`HttpOnly` restricts JavaScript access to a cookie. Not seeing a cookie via `document.cookie` does not mean the cookie does not exist; the browser can still send it on matching requests.

`Secure` governs sending cookies over connections the browser considers eligible for this attribute. A local HTTP lab operates under different conditions than a public HTTPS system. Do not use observations on localhost to conclude HTTPS can be omitted in real environments.

`SameSite` affects cookie transmission in site contexts. A same-origin lab does not fully test cases where the application and Keycloak are on different sites, inside iframes, or using POST callbacks.

Cookies without a fixed expiration date are generally treated as browser session cookies. Browser tab/session restoration can affect behavior when closing and reopening. Do not treat closing a window as conclusive proof that the Keycloak server-side session has ended.

### Do not infer identity by reading cookies manually

Cookie values are internal session mechanism data, not something an external application reads directly to trust a user. Applications must complete OIDC or SAML and verify the protocol output.

Similarly, deleting a cookie in the browser can prevent the browser from reusing the session, but does not necessarily revoke the server-side session record or issued tokens. Both client and server sides must be observed.

## 7. Cross-check the session in the Admin Console

Switch to Profile A, keeping Profile B signed in.

In the `learning-lab` realm, locate the Sessions area or `learner01`'s user page and view the account's sessions. Exact locations and field labels may vary by version and administrative permissions.

Useful details may include:

- User associated with the session.
- Start time and relevant last-activity timestamp.
- Source address recorded by the system.
- Clients participating in the session.
- Session identifier and termination action.

Record results using a redacted template without unnecessary data:

| Observation | Lab result |
|---|---|
| User | `learner01` |
| Realm | `learning-lab` |
| Visible session count | Record actual count |
| Observed client | Account Console or matching displayed identifier |
| Start time | Record with timezone |
| Source address | Record per environment, partially redacted if needed |

The IP address may be a proxy, gateway, or container network address depending on deployment. It does not by itself prove the physical address of the user's device. Multiple users may also appear under a single NAT address.

Do not treat a single view of the list as proof that all data updates instantaneously. Refresh the page when needed and compare timestamps. "Last access" fields may also be subject to update/caching mechanisms rather than acting as an exact counter for every browser request.

### User session and client session are not two mandatory logins

One user session can span multiple clients when the user uses SSO within an eligible scope. A client session represents the relationship with a client, not that the user had to re-enter their password for every client.

In this lab, we primarily observe the Account Console. Reopening the same console only proves state reuse with that client. Proving SSO between two independent applications requires configuring a second client and a corresponding login flow; do not infer it merely from two tabs pointing to the same URL.

## 8. Try reloading the page and opening a new tab

### 8.1. Reload in Profile B

Reload the Account Console. Observe:

- Are you prompted to re-enter the password?
- Is there a brief check/redirect cycle?
- Is a token requested or an account API called?
- How does the user session list change?

A reload does not necessarily create a new user session. The client may reinitialize its state and rely on the still-valid Keycloak session to continue. Exact exchanges depend on the client and version.

Not every request needs to match the first login identically. The important outcome is understanding which component provides the still-valid state.

### 8.2. Open a new tab in the same Profile B

Open the same Account Console in another tab. Because both tabs share the profile's cookie store, Keycloak can recognize the existing session.

Record whether a password prompt appears and compare the user session count. Do not assume one tab equals one user session. Depending on the client, each tab may hold its own JavaScript state and tokens while still relying on the same SSO session.

Closing one tab and returning to the remaining tab is also not a logout operation. Closing a tab does not automatically send a reliable session-termination message across all architectures.

## 9. Sign in from an independent browser profile

In Profile C, which has no lab cookies, open the Account Console and sign in as the same `learner01`.

With a local account and a lab flow without automatic external authentication, Profile C typically has to authenticate because it lacks Profile B's session cookies. After completing login, switch to Profile A and view the sessions list.

You may see two sessions corresponding to the two browser contexts. Record the actual observed result rather than expecting an absolute fixed count in every environment, as the account might already have earlier sessions.

This test clarifies:

- The same username does not mean all devices/profiles share one cookie.
- Sessions are differentiated by login context, not solely by user ID.
- Administrative policies can target a single session or all sessions of a user.

If Profile C still signs in automatically, check whether it is truly independent, had a prior session, or involves an external authentication mechanism. Do not conclude Keycloak shared cookies across profiles without evidence.

## 10. Observe tokens and lifetimes without exposing tokens

In Profile B's Network tab, you can look for requests to the token endpoint or calls carrying client authorization headers. Observe only within your own lab and do not save copies of raw values.

Useful token response fields:

| Field | How to interpret |
|---|---|
| `access_token` | Token for resources; must be kept confidential |
| `expires_in` | Lifespan of the access token reported in the response |
| `refresh_token`, if present | Sensitive credential used to request new tokens |
| `refresh_expires_in`, if present | Expiration info per response and related policy |
| `id_token`, if present | OIDC authentication result for the client |

An illustrative redacted payload:

```json
{
  "iss": "http://localhost:8080/realms/learning-lab",
  "sub": "SYNTHETIC_USER_ID",
  "aud": "SYNTHETIC_AUDIENCE",
  "iat": 1796000000,
  "exp": 1796000300
}
```

This is not a usable token. `exp - iat` in the example is 300 seconds, but remaining lifetime at any moment must be calculated from `exp` relative to the current time. Do not treat illustrative numbers as defaults for every realm.

Decoding a payload only lets you read the data; APIs must still validate signature, issuer, audience, timestamps, and other acceptance conditions.

### Access token expiration does not necessarily require re-entering a password

The client can use a refresh token if issued and still valid, or restart the flow based on the still-active SSO session. Therefore, a short-lived access token does not mean the user must type their password every time it expires.

If you observe a `grant_type=refresh_token` request, record the timestamp and outcome, not the refresh token value. A client may refresh only when about to call an API or according to its own schedule; not seeing a refresh request within a few seconds does not prove the feature is broken.

The absence of tokens in Local Storage also does not mean the client does not use tokens. Tokens may live in browser process memory or be managed by a different architecture. Do not deduce storage mechanisms from an empty storage pane.

## 11. Test signing out from the Account Console

In Profile B, select the Account Console's sign-out action.

Observe all three perspectives:

1. **Network:** are there requests/redirects related to ending the login?
2. **Browser:** what state does the UI transition to, and do relevant cookies change?
3. **Admin:** does the corresponding session still appear after refreshing?

Then reopen the Account Console in Profile B. If the session ended within the expected scope, the user will need a fresh authentication result before continuing. In a local-account lab with no external SSO source, this usually leads back to the login screen.

Do not expect every cookie to disappear. Some UI cookies may remain and do not prove the user is still signed in.

Profile C may still remain signed in if the action only ended Profile B's session. Ending all sessions requires an action with matching scope. Record logout scope based on actual observed behavior and version/UI capabilities.

### Logout does not automatically alter existing access token copies

An API performing local JWT verification may continue accepting an unexpired access token if it relies solely on a valid signature and claims without additional session-state or revocation checks. Ending an SSO session does not rewrite the contents of already issued tokens.

Refresh tokens and session-dependent operations may be rejected once the session ends, but that should not be equated with every API everywhere immediately rejecting every old token. Token policy, revocation mechanisms, and API verification logic determine final behavior.

## 12. Test terminating a session from the admin side

Use an active `learner01` session, such as the one in Profile C. In Profile A:

1. Select the right `learning-lab` realm.
2. Locate the right `learner01` user.
3. Identify the lab session to terminate using available timestamp/context info.
4. Use the action to terminate that specific session if the UI supports it.
5. Refresh the list and observe Profile C again.

Act only on the lesson's test account. Clearly distinguish the button to terminate a single session from the action to sign out all sessions for a user or across the entire realm.

In Profile C, do not draw conclusions immediately from what is currently rendered on screen. An already loaded UI may still show stale data. Perform an action requiring the server, reload the page, or wait for the client's check/refresh mechanism.

The outcome may manifest as a failed refresh, redirect to login, or prompt for re-authentication. Display and detection timing depend on the client. Record the difference between **the server session having been terminated** and **the client detecting that event**.

## 13. Result recording matrix

Use a separate table for the practice run, without saving tokens or cookies:

| Action | Password entered? | Network observation | User session observation | Explanation |
|---|---|---|---|---|
| Open console in clean Profile B | Record actual | Authorization and login processing | Session appears after authentication | Starts a session in a new context |
| Reload in Profile B | Record actual | Client reinitialization/state check | Compare against prior session | Session can be reused |
| New tab in same Profile B | Record actual | Observe new requests | Do not equate tab with session | Shared cookie store |
| Sign in in Profile C | Record actual | Flow in separate profile | Additional separate session may appear | Independent cookie store |
| Close one tab | Not applicable | Likely no logout | Verify session still exists | Closing a tab differs from ending a session |
| Logout in Profile B | Record on reopen | Observe end-session and return | Check the exact session | Logout scope must be understood |
| Admin terminates session C | Record on retry | Client detects on matching request | Session removed from list | Client may detect lazily |

Results may differ if the realm uses MFA, a broker, session-limit policies, or customized clients. When reporting differences, note those conditions rather than trying to alter the environment to match a sample screenshot.

## 14. Common false conclusions

**"Having cookies means being signed in."** Cookies may only support a temporary flow, language, or UI. State type and server-side evidence must be examined.

**"Not entering a password the second time means authentication was bypassed."** Keycloak may be reusing a valid SSO session, or the client still holds valid state.

**"Every tab is a separate session."** Tabs in the same profile typically share cookies; the relationship among tabs, tokens, and user sessions is not one-to-one.

**"Clearing cookies logs out everywhere."** Deleting local state differs from terminating the server session record and revoking token usage as designed.

**"Once an admin terminates a session, every screen must disappear immediately."** The UI may still display already-loaded data and only detect termination when contacting the server.

**"Two Account Console tabs prove SSO across all applications."** That test lacks a second client and does not cover multi-app realm/site conditions.

**"As long as the access token is unexpired, the user session must still exist."** An already issued token can remain in the client even after the session was terminated; receivers need appropriate verification mechanisms.

**"Cookies on localhost are enough to draw conclusions about production."** HTTPS, domains, sites, proxies, and browser policies in real environments can produce different behavior.

## 15. Lab completion criteria

Learners complete the lab when they can explain and cross-check the following evidence:

- Observed the authorization request and the return to the Account Console of the right realm.
- Distinguished authentication-transaction cookies from established SSO state.
- Located `learner01`'s session on Keycloak and identified the associated client.
- Described differences between reloading a page, opening a tab in the same profile, and using an independent profile.
- Observed client-initiated logout and admin-initiated session termination without operating on the wrong account.
- Distinguished access token lifetime, refresh capability, and session lifetime.
- Recorded findings without copying secrets from Network or Storage.

The first sign-in generates a trail of evidence across multiple places: browser requests, cookies, token responses, and Keycloak session records. Reading these pieces together builds an accurate understanding of SSO, session management, and logout behavior before integrating custom applications.