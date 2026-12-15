# Single Logout

## 1. What Problem Does Single Logout Solve?

**Single Logout (SLO)** is a mechanism coordinating the termination of related sign-in sessions in a federation environment. Instead of signing out only from the currently open application, one party initiates a workflow so other participating parties also process the sessions within the scope to be terminated.

For example, an employee signs in via the corporate IdP and then uses the HR portal, expense application, and reporting system. Each application may maintain its own session. When the employee clicks "sign out" in the HR portal, deleting that portal's session does not automatically make sessions at the other two applications disappear.

SLO attempts to connect these actions into a coordinated workflow. However, "single" does not mean every session across every device is guaranteed to be deleted instantaneously. The outcome depends on protocol scope, which parties participate, ability to locate the right session, and processing outcomes at each party.

Three statements must be distinguished:

- The user has signed out of the current application.
- The SSO session at the IdP and related sessions have been processed within the coordination scope.
- All user access methods, tokens, and accounts have been revoked.

These three statements are not equivalent.

## 2. States That Must Be Distinguished

In a federated identity system, a user can simultaneously hold multiple types of state.

| State Type | Where Managed | Does Ending One Web Session Automatically Handle It? |
|---|---|---|
| IdP/OP session | Identity-providing system | Only if the flow processes that session |
| SP/RP session | Each application | Requires the application to invalidate the right session |
| Browser cookies | By domain and cookie scope | One application cannot arbitrarily delete cookies of all domains |
| Access tokens | Client and API protection mechanisms | Depends on token validity, revocation, and verification mechanisms |
| Refresh tokens | Client and authorization server | Requires separate or coordinated policy and handling mechanisms |
| API keys and local accounts | Application or governance system | Typically outside SSO session termination |
| Open connections | Application, gateway, or service | Needs handling if authentication state was held on the connection |
| Provisioned accounts and permissions | IAM source and application | Requires lifecycle workflows or permission changes |

Cookies are usually just carriers of session identifiers or session data. Deleting a cookie in one browser does not always prove the server-side session has been invalidated. Conversely, invalidating the server-side session can leave a cookie present yet unusable.

For signed self-contained cookies without revocation-state checks, the application needs to understand how to end validity early. Merely showing a "signed out" page does not strip value from an already-copied cookie.

### Current Session vs. All Devices

A person may hold sessions on a computer, phone, and another browser. A logout action may target only the current SSO session, or per policy may request a broader scope.

"Sign out of this session" and "sign out of all devices" must be designed, recorded, and explained separately. Do not infer all-device scope from the button name "Single Logout."

## 3. Who Initiates and Who Delivers Notifications?

Two axes must be distinguished.

The **initiation axis** answers: where does the user or system start from? It may be an application, the IdP portal, session expiration, or a supported administrative action.

The **notification delivery axis** answers: through what channel are other parties asked to terminate sessions? It may be through the browser or via direct server-to-server connections.

| Perspective | Example | What Is Not Automatically Determined |
|---|---|---|
| SP/RP-initiated | User clicks logout in the application | Via which channel other applications are notified |
| IdP/OP-initiated | Sign out at the identity portal | Whether all applications support receiving and processing notifications |
| Front-channel | Browser carries requests to receiving parties | Whether servers have invalidated the right sessions yet |
| Back-channel | Coordinator directly calls receiving party's endpoint | How the receiving party locates sessions and handles them |

An RP-initiated flow can combine different notification delivery mechanisms. "RP-initiated," "front-channel," and "back-channel" should not be treated as three mutually exclusive options.

## 4. Single Logout in SAML

SAML has a mechanism exchanging `LogoutRequest` and `LogoutResponse`. In a typical flow, an SP initiates the request; the IdP coordinates with other SPs belonging to the related session and then returns the result. Subject identifiers and session information help receiving parties determine processing scope. [OASIS — SAML Technical Overview, Single Logout](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html).

```text
User → SP A: logout request
SP A → IdP: LogoutRequest
IdP → SP B, SP C: request termination of related sessions
SP B, SP C → IdP: results
IdP → SP A: coordination result
```

This is a conceptual diagram. Bindings and exchange methods may differ across hops. Browser-dependent flows can be interrupted; starting SLO should not be treated as a guarantee of completion at every party.

When implementing, follow the corresponding profile, binding, and verification rules, rather than processing XML by reading only the username.

## 5. Logout Mechanisms in OpenID Connect

The identity-providing side in OIDC is the OpenID Provider (OP), and the application is the Relying Party (RP). The mechanisms below cover different parts of the logout process.

### RP-Initiated Logout

The RP asks the OP to sign the user out via the logout endpoint. The flow may use `id_token_hint` to supply context. If `post_logout_redirect_uri` is used, the return address must belong to an appropriate registered configuration; never accept an arbitrary URL from input. [OpenID Connect RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

This mechanism defines how to ask the OP to log out; it does not automatically prove all RPs have ended their sessions. The return page should also not immediately trigger sign-in automatically, causing a user who just logged out to immediately get a new session.

### Front-Channel Logout

The OP uses the browser to notify the RP's logout endpoint. Ability to access third-party content or state can affect processing, especially when the flow uses iframes. [OpenID Connect Front-Channel Logout](https://openid.net/specs/openid-connect-frontchannel-1_0.html).

Because the browser participates, testing in real environments is essential. Closing tabs, navigating away, or losing network connectivity can leave the sequence incomplete.

### Back-Channel Logout

The OP sends notifications directly to the RP using a signed Logout Token. The RP validates the token per dedicated rules and then locates and terminates related sessions. Because the mechanism does not rely on reading browser cookies, appropriate session correlation must be stored on the application side. [OpenID Connect Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html).

A Logout Token is not an ID Token for signing in. Tokens with different purposes must be distinguished during verification.

Back-channel reduces browser dependency, yet remains subject to network, endpoint, and session-storage failures. It creates no guarantee of success if the application merely receives the notification without updating its own state.

## 6. Locating the Right Session Before Terminating It

The hardest part of SLO is often correlating the session at the identity provider with local sessions.

An application may need to store a conceptual relationship:

```text
Trust relationship/issuer
    + external application account
    + federated session identifier if present
    + tenant or application scope
        → one or more local sessions
```

Session identifiers must be interpreted in the exact issuer context. Do not take a session ID string detached from the issuer and search across all data of all organizations.

### Do Not Use Email as the Sole Basis

Emails can change or be reused. Using email to invalidate sessions can target the wrong account or miss sessions created before the email changed.

Rely on managed identity links and identifiers agreed upon by the protocol and application.

### Specific Session vs. Subject-Wide Scope

A notification may specify a particular session or a subject-wide scope, depending on the mechanism used. The application must handle that exact meaning; do not turn a narrow request into deleting every session of every account with the same name.

Nor should one delete only the session the handling worker currently sees. If a user holds multiple local sessions within the exact requested scope, all of those sessions must be located and handled.

### Multiple Instances and Caches

If an application runs multiple instances yet deletes a session only in one instance's memory, other instances may keep accepting access.

An authoritative session state source or consistent invalidation propagation mechanism is needed. If cache layers introduce latency, know that delay window and its impact on access rights.

For long-lived connections like WebSockets, checking the session only when opening the connection may fail to meet requirements to terminate existing access. The application needs mechanisms to re-check or disconnect when policy requires.

### Cookies Remaining in the Browser

Back-channel logout can invalidate sessions on the server without directly deleting cookies sitting in the user's browser.

What matters is that the next use of the cookie must not resurrect an invalidated session. The application may clear the cookie when the user interacts again, but access protection must not depend entirely on that cleanup step.

## 7. Logout Sequence at the Application

A design typically needs to ensure the current application can end its own session even when external coordination fails.

Conceptual flow:

```text
1. Verify logout request and valid scope.
2. Record links needed for the coordination workflow.
3. Invalidate the local session per policy.
4. Clean up client-side state within the application's control.
5. Initiate or continue federated logout if supported.
6. Track per-party outcomes and timeout bounds.
7. Display results accurate to the confirmed level.
```

This is a way to organize responsibilities, not a mandatory sequence for every protocol. Libraries and platforms may need to retain some transaction info until response handling finishes.

### Do Not Restore a Session Because Another Party Failed

If SP A ended its session but failed to reach the IdP, do not restore SP A's session just to return to a "synchronized" state.

The outcome should reflect: session A is closed, federated logout is incomplete. This differs from reporting the entire process failed and leaving the user unsure which sessions remain alive.

### Do Not Auto-Sign Back In from the Result Page

A common loop occurs when logout redirects to a page requiring authentication, which automatically redirects to the IdP; if a suitable authentication session still exists, the user gets signed right back in.

Design the post-logout page to fit its purpose: show status and let the user actively choose to sign back in. Avoid giving the impression that the logout button is broken or misleading people into thinking the old session remained while the system actually just created a new one.

### Already-Loaded Pages Are Not Authentication State

After logout, the browser may still display already-loaded data or pages in history. Logout cannot recall information the user has already seen or copied.

The application needs to protect new requests, manage caching appropriately for sensitivity, and clear UI state within its capability. Merely having an old screen visible does not prove the session remains valid; verify whether actual access requests continue to be accepted.

## 8. Single Logout Does Not Mean Revoking All Tokens

This is one of the most important misconceptions.

An access token may be verified by an API using its own mechanism. If the token remains valid and the API is unaware of revocation state, ending a web session does not automatically make the API reject that token.

Similarly, refresh tokens have their own lifecycles and usage conditions. Policy must define which token types are bound to the session being terminated and which access rights are permitted to continue outside interactive sessions.

| Goal | Parts That Must Be Considered |
|---|---|
| Sign out of one application | Application session and related client state |
| End federated SSO session | IdP session along with in-scope SP/RP sessions |
| Stop already-issued API access | Access tokens, refresh tokens, and enforcement mechanisms at the API |
| Handle a compromised account | Sessions, tokens, keys, authentication methods, and related actions per incident scope |
| Revoke departing personnel | Account status, permissions, sign-in paths, and remaining access methods |

An expired ID Token also does not automatically prove the application session has ended. The token used as authentication evidence and the session created afterward by the application are two objects with different lifecycles.

An SLO button should not serve as the entire emergency revocation or deprovisioning process. Those workflows can use logout as one step, yet still must handle permissions and other access methods in the actual architecture.

## 9. Partial Logout Is an Operational State to Manage

SLO traverses multiple independent systems, so mixed outcomes can occur.

```text
Application A session: invalidated
IdP session: terminated
Application B session: recipient confirmed processing
Application C session: no result received yet
API tokens outside SLO scope: not evaluated
```

This is a clearer result than a `logoutSuccess=true` flag.

### Distinguishing Evidence

Levels must be separated:

1. Logout request created.
2. Notification sent.
3. Response received from the receiving party.
4. Session state at the receiving party processed per protocol contract.
5. Access capability within the scope needing verification confirmed.

A successful response is evidence provided by the receiving party per protocol. It does not prove layers outside that scope, such as standalone API keys or an application not participating in federation.

If a receiving party merely enqueues the request, avoid describing the intermediate result as "all sessions have been invalidated." Response behavior must match the deployed protocol and processing model.

### Retries and Safe Idempotency

Network errors can cause a notification to be processed while the response is lost. Retries must follow protocol rules and load controls.

Terminating an already-terminated session should not create unwanted side effects. However, safe idempotency does not mean skipping source verification or accepting invalid tokens.

An old request should not arbitrarily affect a new authentication session outside its scope. Session identifiers, state versions, and subject-level request meanings must be distinguished when applied.

### Timeouts and Escalation

Do not leave the browser waiting indefinitely because one party fails to respond. Timeouts, appropriate error messaging, and next actions are required.

For sensitive applications, unconfirmed parts may need follow-up by the application owner or IAM team. For security incidents, additional authorized invalidation measures may be needed. Response depth must tie to risk and authority, rather than turning logout into account deletion.

## 10. Protecting Logout Endpoints and Flows

Logout changes security state and must therefore be protected as part of the protocol.

### Verify Issuer and Message Purpose

For protocol-protected messages, the receiving party must verify the trusted origin, validity, and intended recipient per the applicable mechanism.

Do not accept a request merely because it contains a seemingly valid subject or session ID. Do not use an ID Token handler as a generic handler for all other JWTs without checking purpose.

Logout Tokens, sign-in responses, and access tokens may share some similar fields yet must never be used interchangeably.

### Request Correlation and Redirects

Steps requiring correlation must bind responses to the exact pending transaction. Return addresses must be checked against registration rules and trust configuration.

Do not use a free-form URL parameter as a post-logout redirect target. A user wanting to leave an application is not a reason to allow redirecting to an uncontrolled address.

### CSRF and Protocol Endpoints

Local logout flows need protection against unwanted state-changing requests per application design.

Endpoints receiving federated messages may use different verification than typical interactive endpoints, especially when the caller is an IdP server rather than a browser with a session. Do not apply one mechanism mechanically and then disable all protections when the protocol breaks.

Each endpoint must know who is allowed to call it, what evidence proves a valid call, and what scope can be affected.

### Avoid Data Leaks

Do not log cookies, tokens, or full assertions. If a protocol transmits a sensitive value through the browser, inspect logging at the application, proxies, monitoring tools, and landing pages to avoid copying that value beyond necessary purposes.

Error messages shown to users should also not disclose other people's accounts or sessions.

## 11. Example: One IdP, Three Applications

Mai is using:

```text
Corporate IdP
    ├── Application A: expenses
    ├── Application B: HR
    └── Application C: reporting
```

Mai clicks federated sign-out at A.

| Step | Result | Interpretation |
|---|---|---|
| A invalidates local session | Succeeded | Cannot continue accessing A with that session |
| IdP processes related session | Succeeded | In-scope IdP session terminated |
| B receives notification and ends session | Succeeded | B reports finishing processing the corresponding session |
| C unreachable due to network error | Unknown | No evidence yet that C has ended its session |
| Mai opens the result page at A | Displays status | Does not automatically re-initiate sign-in flow |

An appropriate message can be:

> You have signed out of this application. Federated sign-out has not been fully confirmed at some services.

If business scope requires handling C, the system continues tracking and escalates to the owner. Do not claim "signed out of all services" merely because A and the IdP succeeded.

If Mai is simultaneously signed in on a phone with a different session, verify whether the action just performed includes that session. If not, the UI and reports must preserve exact scope.

If this is a lost-device incident, SLO alone may be insufficient. Procedures to handle the device, sessions, tokens, and related access methods per policy are required.

## 12. Verifying Design and Operational Monitoring

A single successful logout on one browser proves only a small piece.

Scenarios to include in the system's verification plan:

| Scenario | Question to Answer |
|---|---|
| Local sign-out | Is the server session invalidated, or is only the cookie deleted? |
| IdP unresponsive | Is the current application session closed and is the result clear? |
| One RP misses the notification | Is the incomplete portion recorded with follow-up action? |
| Browser interrupts the flow | Which parts are confirmed executed and which remain unknown? |
| Notification with wrong issuer or wrong recipient | Is it rejected without wrongly affecting sessions? |
| Duplicate notification | Is it handled safely per protocol rules? |
| Multiple application instances | Is the session rejected everywhere enforcement is required? |
| Multiple tenants or IdPs | Are identity and session scopes preserved? |
| Multiple devices | Does session termination scope match the request? |
| Unexpired access tokens | How does the API handle them; are they within logout goals? |
| New session after logout | Is a valid new session distinguished from stale state? |

Operational evidence should include transaction ID, trust relationship, session scope, timestamp, recipients, results, and unverified portions. Sensitive identifiers must be protected; store only the detail level needed for investigation.

Useful metrics include processing time, count of unresponsive parties, session-mapping error count, invalidation propagation delay, and cases reported successful where access with the old session is still accepted.

Do not lump all outcomes into a single success rate without knowing the denominator: one application, one federated session, all participating parties, or all devices.

## 13. Pitfalls to Avoid

**Closing a tab is logout:** closing a tab does not automatically delete IdP or application sessions.

**Deleting a cookie destroys the server session:** another copy of a session identifier may still be accepted if server-side state has not been invalidated.

**IdP sign-out ends all application sessions:** each application holds its own state and requires appropriate coordination mechanisms.

**Back-channel always succeeds:** it reduces browser dependency, yet still depends on network, endpoints, and state management at the receiving party.

**A valid JWT works for any purpose:** logout messages must be verified for the right type, origin, and scope.

**SLO is deprovisioning:** logout does not automatically delete accounts, revoke roles, or disable API keys.

**One logout covers all devices:** scope must be determined by actual sessions and policies.

**If one party fails, reopen closed sessions:** that undoes progress already achieved. Keep local sessions closed and track the incomplete parts.

**Displaying success is enough:** conclusions must tie to processed state and evidence, not merely the UI page.

Single Logout is a coordinated session-termination workflow within a defined scope. To operate safely, one must locate the right sessions, verify messages, process state at each party, and faithfully reflect both completed parts and remaining unknowns.
