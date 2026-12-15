# Logout with an Intermediate Identity Provider

When Keycloak bridges to an external identity provider, a single login creates state across multiple systems. Therefore, an application terminating its own session does not prove the Keycloak session is gone; the Keycloak session ending also does not prove the user has logged out of the external provider.

A common symptom is a user clicking sign out, returning to the application, and immediately logging back in without re-entering credentials. This can be a session-handling bug, or it can be a brand-new login performed thanks to a still-alive session at an upstream layer. This lesson builds a way to distinguish those two cases, design logout scope, and verify each hop when Keycloak acts as an identity broker.

## 1. Drawing the Identity Chain and Roles Accurately

Consider this model:

```mermaid
flowchart LR
    A[Learning Application] -->|OIDC| K[Platform Keycloak]
    B[Reporting Application] -->|OIDC or SAML| K
    K -->|OIDC or SAML| I[Enterprise IdP]
    I -->|May federate further| H[Source Identity System]
```

The arrows represent identity federation relationships, not an assertion that every message travels directly server-to-server. Some steps require browser navigation.

Keycloak holds two roles simultaneously:

- Toward downstream applications, Keycloak is the authority that authenticates and issues identity information.
- Toward an upstream IdP, Keycloak is an application or Service Provider requesting authentication.

The same product can sit at multiple layers—for example, a service realm in Keycloak federating to an enterprise Keycloak realm. That does not merge the realms into a single shared session or a single issuer.

| Layer | Typical State | Entity Deciding Termination |
|---|---|---|
| Application | Cookies, server session, active tokens | Application and integrated logout notification mechanism |
| Keycloak | Realm SSO session, client sessions | Keycloak |
| External IdP | Login session with the provider | The IdP per its protocol and policy |
| Other source identity layer | Session at a further IdP or device SSO mechanism | Source system and related policy |

One component has no authority to arbitrarily delete cookies on another domain. Logout across identity federation is message exchange between trusted systems, not a "delete all login cookies" operation from the end application.

## 2. Agreeing on Scope Before Implementation

The phrase "log out completely" is too vague unless the set of systems and devices is specified.

| Goal | Example Acceptance Criterion |
|---|---|
| Leave one application | Application A's local session cannot access protected resources |
| End platform SSO | Relevant Keycloak session becomes invalid and in-scope applications are handled |
| Leave the enterprise IdP too | Logout flow to the IdP succeeds per the integration contract |
| Terminate across all devices | Separate action and policy covering other sessions, not just the current browser |
| Require fresh authentication | Next visit meets the defined authentication assurance and freshness level |

These goals are not identical. Someone may want to leave the learning portal while keeping corporate email open in another tab. Conversely, on a shared computer, exiting only the application may not meet user-switching requirements.

Product design must state the scope explicitly. Labels like "Sign out of the learning portal" and "Sign out of the enterprise system" should appear only when the system actually implements the corresponding scope. Do not promise ending all sessions on all devices if only one browser session is handled.

## 3. What Does Broker Logout Mean in Keycloak?

Keycloak's administration guide describes identity broker logout as sending a request to the external provider originally used to log in. Actual capability depends on the provider and its logout configuration. For OIDC, there is `Logout URL` and a `Backchannel Logout` option; for SAML, there is `Single Logout Service URL` and a corresponding backchannel option. See [IdP integration and identity broker logout](https://www.keycloak.org/docs/latest/server_admin/).

From this, three separate questions must be answered:

1. Which provider did the current Keycloak session originate from?
2. Does that provider support the selected logout mechanism?
3. Do downstream applications receive and process logout notifications?

The list of linked accounts does not answer the first question. A user may link multiple IdPs, but the current session was created through one specific flow. Do not assume Keycloak will log out every provider ever linked to the account.

Logout also does not delete accounts, unlink identities, or revoke all consents granted to applications. Those are administrative actions distinct from terminating a session.

### Two Easily Confused Configuration Places

| Position in the Model | Relationship to Configure |
|---|---|
| Application's Client in Keycloak | Keycloak notifies downstream applications of logout |
| Identity Provider in Keycloak | Keycloak coordinates logout with the upstream IdP |

Enabling backchannel on client A does not configure logout with the enterprise IdP. Conversely, configuring the upstream IdP properly does not prove client A has destroyed its local session.

## 4. OIDC Logout Flows Have Two Distinct Client Relationships

Suppose:

```text
Application A:
  client_id at Keycloak = learning-portal

Keycloak when connecting to the IdP:
  client_id at IdP = platform-broker

Keycloak Issuer:
  https://sso.example.com/realms/employees

IdP Issuer:
  https://identity.example.net
```

There are two sets of identity data:

| Data | Issuer | Direct Recipient |
|---|---|---|
| Application A's ID token | Keycloak | Client `learning-portal` |
| ID token used in the broker relationship | External IdP | Client `platform-broker`, represented by Keycloak |

These are two tokens with different issuers and audiences. Do not forward the raw ID token issued by Keycloak for the application to the external IdP's logout endpoint expecting it to be treated as the broker relationship's token.

In RP-Initiated Logout, `id_token_hint` is the ID token previously issued by the OP to the RP; the logout endpoint is typically discovered via `end_session_endpoint`. `post_logout_redirect_uri` must follow the OP's registration and validation rules. See [OpenID Connect RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

Because Keycloak sits in the middle, two return paths must be separated:

```text
Application → Keycloak logout
  final return path: the application's logged-out page

Keycloak → IdP logout
  intermediate return path: callback used by the broker
```

The broker's return path at the IdP and the application's return path at Keycloak are not a single shared registration. If the IdP reports an invalid redirect URI, inspect the broker–IdP relationship instead of only editing the application's redirect list.

### Expected Logical Flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    participant K as Keycloak Broker
    participant I as External IdP
    B->>A: Select sign out
    A->>A: End application state per design
    A-->>B: Initiate logout with Keycloak
    B->>K: Request logout of relevant session
    K->>K: Process session and notify clients per config
    K-->>B: Coordinate logout to IdP if browser-based
    B->>I: Request logout within broker relationship
    I->>I: Process session within IdP-supported scope
    I-->>B: Return to registered callback
    B->>K: Complete broker leg
    K-->>B: Return to public logged-out page
```

The diagram illustrates responsibilities, not a mandatory internal ordering across all versions or providers. Backchannel paths can replace some browser hops with server connections. Do not rewrite the sequence manually by concatenating URLs and clearing cookies by hand when the library or protocol integration already manages logout context.

## 5. Do Not Equate Every Option Named Backchannel

In a standard OIDC relationship, an OP can send a signed logout token to the RP's backchannel endpoint. The RP must verify signature, issuer, audience, timestamps, and logout-specific claims before determining which sessions to destroy. A broker that is both an RP and an OP may further propagate notifications down to its own RPs. See [OpenID Connect Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html).

However, a label "Backchannel Logout" on a provider screen is not enough to prove both sides use the exact same protocol and message format. Verify the provider's documentation and the deployed Keycloak version.

In particular, some IdPs only process logout through the browser because they need cookies to identify the session. Sending a request from the Keycloak server does not carry the user's browser cookies. Thus, switching to backchannel solely to avoid redirects can eliminate the very condition the IdP needs to terminate its session; this limitation is noted in [Keycloak OIDC identity provider configuration](https://www.keycloak.org/docs/latest/server_admin/).

Define contracts per direction:

| Direction | What to Clarify |
|---|---|
| Keycloak requests IdP logout | Endpoint, method, session-identifying data, authentication method, whether browser is required |
| IdP notifies Keycloak of logout | Registered endpoint, protocol, message verification, session scope |
| Keycloak notifies application of logout | Front-channel/backchannel mechanism and application session mapping |

IdP-initiated logout is a separate test case. Keycloak successfully calling the IdP's logout does not prove the reverse direction is registered and working.

When relaying notifications across layers, each relationship uses its own issuer, client, and session identifier. Never relay a raw logout token intended for Keycloak down to an end application if that token lacks the exact issuer and audience the application trusts.

## 6. When Upstream Uses SAML

A downstream application may use OIDC while Keycloak federates to an upstream IdP over SAML. In that case, no single OIDC `id_token_hint` exists for the entire chain.

SAML Single Logout uses `LogoutRequest` and `LogoutResponse` messages; subject identifier and `SessionIndex` participate in identifying the session per protocol. Supported bindings and metadata on both sides must match. See [SAML 2.0 Profiles, Single Logout section](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

Example integration inventory:

```text
Application → Keycloak leg:
  OIDC, issuer of realm employees

Keycloak → Enterprise IdP leg:
  SAML, broker SP entity ID
  Enterprise IdP entity ID
  Single Logout Service and binding taken from matching metadata
```

When investigating the SAML leg, check:

- Whether the Entity ID and endpoint in use belong to the right environment.
- Whether both sides support the same binding for logout.
- Whether signatures and trusted certificates meet configuration.
- Whether subject identifier, session identifier, and request–response correlation match the original flow.
- What the response status indicates—success or where logout failed.

Do not disable signature checks or widen endpoints arbitrarily just to push a redirect past an error. If metadata is updated, verify both incoming and outgoing directions after the change.

## 7. Why Does the User Log Back In Right After Logout?

This is the clearest distinction to make:

```text
The old session was never destroyed
              versus
The old session was destroyed, and then a new session was created
```

Example timeline:

```text
10:00:00  Application ends session APP-1
10:00:01  Keycloak ends session KC-1
10:00:02  Browser is sent to a page requiring authentication
10:00:03  That page initiates a new authorization request
10:00:04  IdP still holds session IDP-1, so it authenticates the user
10:00:05  Keycloak creates session KC-2
10:00:06  Application creates session APP-2
```

Identifiers here are illustrative only. Looking solely at the application "being logged in again", operations teams might mistake KC-2 for an un-destroyed KC-1.

Evidence that distinguishes them includes session creation timestamps, a new authorization flow, an authorization code exchange, and new authentication events. The UI not prompting for a password is not enough to conclude an old session still exists.

### Avoiding Immediate Session Recreation on the Landing Page

The post-logout page should be public and should not automatically initiate login on load. If the landing page sits behind middleware requiring authentication, the browser can immediately bounce back to Keycloak and the IdP.

A verifiable design is:

```text
/logout-complete
  displays status that the user has left the application
  does not automatically initiate SSO
  provides a "Sign in again" button intentionally chosen by the user
```

This design does not by itself solve IdP logout, but it avoids masking the outcome with an unintended new login.

## 8. Logout and Fresh Authentication Are Two Separate Requirements

If the business requires re-authentication before a sensitive operation, do not rely solely on logout as an indirect way to force password entry.

OIDC provides `prompt=login` and `max_age` to request re-authentication or limit authentication age; when `max_age` is used, the returned ID token must contain `auth_time`. See [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html).

In a brokered model, verify how a request on the application–Keycloak leg is handled on the Keycloak–IdP leg. Do not assume a parameter is automatically forwarded verbatim across all protocols and intermediate layers.

Fresh authentication also does not necessarily mean typing a password. Depending on policy, users may use passkeys, device authentication, or other methods. Criteria should specify assurance level and authentication freshness rather than describing a single screen.

For shared machines, also consider device sessions and the control boundary of the operating system or source system. Web logout in one realm does not prove the next user will not be automatically authenticated by the source system.

## 9. Multiple Intermediate Layers Make Integration Limits Clearer

Extending the model:

```text
Application → Service Keycloak → Enterprise Broker → Source IdP
```

Each hop must be able to send, receive, and map logout. One hop supporting only login can make the login chain work flawlessly while the logout chain stops right there.

Logout capability cannot be inferred from login success. OIDC discovery describes provider metadata; logout capabilities and endpoints must be checked via the corresponding extensions, not inferred from the presence of an authorization endpoint. See [OpenID Connect Discovery](https://openid.net/specs/openid-connect-discovery-1_0.html).

Build a capability matrix before promising SLO across the whole chain:

| Hop | Login Protocol | Outbound Upward Logout | Inbound Downward Logout | Verified Outcome |
|---|---|---|---|---|
| Application–Keycloak | OIDC | Application-initiated mechanism | Front/backchannel supported by app | Fill from testing |
| Keycloak–Enterprise Broker | OIDC or SAML | Per provider integration | Per broker registration | Fill from testing |
| Enterprise Broker–Source IdP | Per source design | Per source contract | Per source capability | Fill from testing |

Unknown cells are limits that need clarification. Do not fill them with assumptions that an intermediate component will automatically forward every message.

## 10. Handling Partial Failures

Logout across multiple systems is not an atomic transaction. The application may have destroyed its session and Keycloak may have ended SSO while the IdP times out or the browser is closed before completing the external leg.

Application design must terminate local session usage rights within its own scope and handle external-leg outcomes explicitly. Never restore a destroyed application session just to return to an "all logged in together" state when an IdP fails.

An appropriate message when the external leg is unconfirmed is:

> Your application session has ended. Sign-out from the enterprise identity provider has not been confirmed.

This message should only be shown when the system has corresponding evidence. Do not use an HTTP 200 status from a landing page as proof that the entire chain destroyed its sessions.

Recommended design measures:

- A public endpoint that does not create login–logout loops.
- Safe handling of repeated callbacks and binding callbacks to the right transaction.
- Restricting return URLs to registered addresses; never accept arbitrary URLs as redirect targets.
- Clear per-hop timeouts and error observability; avoid blindly retrying a browser flow that has lost context.
- Audit records sufficient to correlate events across systems without exposing tokens or cookies.

Do not manually delete broker context before the library completes the steps that need it. Doing so can leave callbacks unable to correlate with the logout transaction. Use supported flows and test against the exact running distribution.

## 11. Testing Layer by Layer Before Testing the Full Chain

Prepare two applications A and B in the same realm plus a test IdP. Record browser profile, realm, IdP alias, clients on each side, and configuration versions. Do not use the same label "client" to refer to both the end application and the broker at the IdP.

### Verification Procedure

1. Log into A via the selected IdP; then log into B via the same Keycloak session. Confirm protected resources are genuinely accessible.
2. Record correlation identifiers for sessions at each layer without exposing sensitive values. Identify which provider created the initial session.
3. Initiate logout from A while capturing browser Network logs. Also collect server logs for backchannel legs.
4. Confirm A invalidated the old session, not merely navigated to a blank page.
5. Confirm the target Keycloak session ended and B reacted properly per its logout mechanism.
6. Confirm the request going to the IdP uses the right endpoint, client relationship, and return path; verify the result using tools or logs provided by the IdP.
7. Upon returning to A, observe whether a new authorization request occurs. Distinguish creating a new session from re-accepting an old session.
8. Separately check unexpired tokens, refresh tokens, and sessions on other devices if they are part of business criteria.

A protected API request is better evidence than looking at a username on an old screen. Locally validated access tokens may still have remaining lifetime; explicitly state the API's verification mechanism when evaluating logout outcomes.

### Test Case Matrix

| Case | What to Prove |
|---|---|
| Login via IdP, logout from app | Both downstream and upstream legs operate within the selected scope |
| Direct login at Keycloak | Do not infer an active source session solely because the user has a linked IdP account |
| Logout initiated at IdP | Reverse notification direction is integrated and verified |
| IdP does not support logout | System accurately describes limits; application still handles its own session |
| IdP times out or returns error | Evidence of partial failure exists; no redirect loop |
| Browser closed mid-flow | Distinguish completed steps from unconfirmed steps |
| Two sessions or two devices | Action impacts only the intended or published scope |
| Two tenants with identical usernames | Do not mistakenly log out by email or an identifier lacking issuer scope |
| IdP certificate or keys rotated | Message verification flow continues working under key rotation procedures |

## 12. Diagnosing by Symptom

| Symptom | Hypothesis to Check First |
|---|---|
| App lost session, but re-login asks nothing | IdP still has a session or auto-auth exists; inspect the new login flow |
| Keycloak lost session, yet B remains accessible | B has not handled logout, session store not updated, or API still accepts tokens |
| IdP reports invalid callback | Misregistered broker return path at the IdP |
| OIDC logout works, SAML logout fails | Check metadata, binding, signature, and session identifier of the SAML leg |
| Backchannel returns success, yet IdP cookie remains | Does the provider actually support ending sessions that way? |
| Fails only for certain tenants or providers | Check alias, configuration, and client registration for that exact relationship |
| Logs back in immediately after every logout | Landing page requires auth or frontend auto-initiates SSO |

Avoid changing multiple layers simultaneously without evidence. Changing logout URL, redirect URI, and application session mechanisms all at once can mask the root cause and make results hard to reproduce.

## 13. Scenario Exercise

The learning portal signs in through Keycloak; Keycloak federates to an enterprise IdP via OIDC. When a user clicks sign out, both the learning portal session and the Keycloak session are recorded as ended. The browser is then sent to `/dashboard`, which requires authentication. A new authorization request travels through Keycloak to the IdP; the user returns to the dashboard without entering a password.

Answer the following:

1. Can you conclude the old Keycloak session was not destroyed?
2. What evidence indicates this was a new login?
3. What needs to change if the goal is simply preserving the logged-out state from the app?
4. What else must be verified if the goal is logging out of the enterprise IdP as well?

A sound answer is that you cannot conclude the old logout failed. Compare session identifiers and creation timestamps, the new authorization request, and new token issuance events. To avoid automatically recreating a session, use a public landing page and start login only when the user explicitly selects it. To cover the IdP, verify the provider's logout capability, broker relationship config, actual requests/responses, and the scope the IdP commits to handling.

If the IdP does not support the desired scope, reflect that limitation in design and acceptance criteria. A "sign out everywhere" label cannot conjure capability that the integration chain does not have.