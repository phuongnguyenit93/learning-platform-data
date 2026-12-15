# Federated Logout and Protocol Limitations

A user clicks Log Out in an application, returns to the login page, and is immediately signed back into their account without entering a password. This is not enough to conclude that the logout action is broken. The application's session may have ended, yet the Keycloak session or the session at the external identity provider remains alive and creates a fresh login.

In identity brokering, logout is a process of coordinating multiple session management domains. Keycloak acts simultaneously as an identity provider to applications and as a consumer of identities from upstream IdPs. Each leg has its own protocol, capabilities, and state.

This lesson explains how to define logout scope, distinguish OIDC/SAML mechanisms, configure both sides of the broker, and test actual outcomes. Knowledge applies generally to web, mobile, API, and multi-tenant systems, independent of programming language or framework.

## 1. How Many Things Must Be Terminated?

A single brokered login can create the following states:

| State | Who Manages It? | How Is It Terminated? |
|---|---|---|
| Application session | Application or its backend | Invalidate session and clear appropriate client-side data |
| Keycloak SSO session | Keycloak | Logout or supported session administration operations |
| Upstream IdP session | External identity provider | Logout mechanism supported by that IdP |
| Issued access tokens | Token held by client; validated by API | Expiration or effective inspection/revocation mechanisms at API |
| Standard refresh tokens | Client and corresponding session in Keycloak | Handled per session state and token policy |
| Offline sessions/tokens if any | Client and Keycloak per offline policy | Separately defined offline governance/revocation mechanism |
| Stored upstream tokens if any | Keycloak or authorized storage component | Revoked/purged per policy and upstream capabilities |

A cookie is merely a reference carrier or session data container. Clearing an application cookie does not automatically clear an IdP session on another domain. Conversely, invalidating a server-side session can render a cookie still sitting in the browser useless even before the cookie is physically deleted.

**Federated logout** is the effort to propagate session termination across configured participants. It does not automatically guarantee that every device, every token, and every external system loses access instantaneously.

## 2. Write Scope Requirements Before Configuring

Decide what the product's Log Out button means:

- Exit only the current application.
- Exit the active Keycloak SSO session and supported related clients.
- Attempt to exit the upstream IdP as well to limit automatic re-login.
- Revoke multiple sessions or all user sessions via a dedicated administrative action.
- Also revoke offline grants or long-lived authorizations when policy requires.

These requirements are not equivalent. An employee exiting the learning portal might not want to exit the entire corporate identity system used for email and other work. Conversely, on a shared kiosk, clearing only the application session may fail privacy expectations.

The product contract should describe verifiable outcomes. For example: "Terminates the application session and current Keycloak session; requests corporate IdP logout if supported by the provider." Avoid claiming "Logged out of all systems" without evidence and capability to guarantee that scope.

## 3. Keycloak Has Two Logout Coordination Directions

```mermaid
flowchart LR
    A[Application A] <-->|Client-side relationship| K[Keycloak broker]
    B[Application B] <-->|Client-side relationship| K
    K <-->|Provider-side relationship| I[Upstream IdP]
```

In OIDC, Keycloak is the OP to applications, yet the RP to upstream. In SAML, Keycloak is the IdP to SAML clients, yet the SP when connecting to an external SAML IdP.

A logout event can originate from an application, Keycloak, upstream, or an administrator. Propagation path and scope depend on where it starts, available session identifiers, and mechanisms registered on each leg.

| Originator | What Needs Verification |
|---|---|
| User clicks logout in Application A | How do A's session, Keycloak, Application B, and upstream change? |
| User logs out at Keycloak | Do clients attached to the session receive and process notifications? |
| User logs out at upstream | Does upstream notify Keycloak? |
| Administrator terminates Keycloak session | Can logout propagate to clients without the target user's browser? |
| Application deletes only local session | On re-login, does SSO at another layer immediately mint a new session? |

Do not assume one-way support automatically creates reverse-direction support. Keycloak being able to send logout upstream does not prove upstream knows how to notify Keycloak when a user logs out from the upstream portal.

## 4. OIDC RP-Initiated Logout: Relying Party Requests OP Logout

An OIDC application can send the browser to Keycloak's logout endpoint. The endpoint should come from `end_session_endpoint` metadata or verified configuration, rather than guessing from an untrusted URL.

Common parameters:

| Parameter | Purpose |
|---|---|
| `id_token_hint` | Hints the session/user via an ID token issued by the corresponding OP to the RP |
| `client_id` | Identifies the client in supported scenarios |
| `post_logout_redirect_uri` | Registered and accepted return destination |
| `state` | Correlates logout request with return callback |

Meanings and validation requirements are specified in [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

Illustrative example with sensitive values replaced by placeholders:

```text
https://sso.example.org/realms/workforce/protocol/openid-connect/logout
  ?id_token_hint=<ID_TOKEN_ISSUED_BY_KEYCLOAK>
  &post_logout_redirect_uri=https%3A%2F%2Flearn.example.org%2Fsigned-out
  &state=<CORRELATION_VALUE>
```

Line breaks are for readability; real URLs must be properly encoded. Never copy real tokens into documentation or logs.

### Common Pitfalls

- `id_token_hint` sent by the application to Keycloak must belong to the Keycloak–application relationship. A token issued by upstream to the broker client belongs to a different context.
- `post_logout_redirect_uri` must not be accepted arbitrarily. Configure exact allowed destinations; never use an arbitrary `return_to` parameter to redirect post-logout.
- Login redirect URIs and post-logout redirect URIs serve two different purposes; do not assume registering one automatically registers the other.
- Depending on hints, sessions, and config, Keycloak may show a confirmation prompt. Do not bypass confirmation by calling an off-contract endpoint.

Applications must coordinate local session invalidation with initiating OP logout. Clearing all data before preparing the request can discard info needed for logout; waiting solely for remote notifications without clearing local sessions can leave application sessions alive upon communication failures. Sequencing and error handling must match actual architecture.

## 5. OIDC Front-Channel Logout: Browser-Based Notifications

An OP can notify RPs to log out via the browser, typically by loading client logout URLs inside iframes. Clients must know how to map details like issuer and session ID to a local session.

The advantage is not needing a backend callback channel like back-channel logout. Yet results depend on whether the browser finishes all required requests.

Important limitations:

- User closes the tab or navigates away before completion.
- CSP or embedding policies block iframes.
- Privacy protections block cookies or storage in third-party contexts.
- Client fails to recognize the session or only clears UI state without invalidating server sessions.

The specification notes RP state access limitations when browsers block third-party content in [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html#UserAgents).

Do not fix this by loosely relaxing CSP or disabling all cookie protections. Select appropriate mechanisms, configure precisely, and test across supported browsers.

An admin-triggered logout from another machine also lacks the user's browser to load those iframes. This is why server-to-server channels must be evaluated when applications support them.

## 6. OIDC Back-Channel Logout: Verified Server Notifications

In this standard mechanism, the OP sends an HTTP POST to the RP's registered back-channel logout URI containing a `logout_token`. The RP validates the token and invalidates the corresponding local session without relying on browser cookies in that request.

Illustrative request format with token omitted:

```http
POST /oidc/backchannel-logout HTTP/1.1
Host: learn.example.org
Content-Type: application/x-www-form-urlencoded

logout_token=<SIGNED_LOGOUT_TOKEN>
```

This is an illustrative application endpoint, not a default URL used by every application or Keycloak.

### Verify the Right Token Type and Session

Validation includes signature and permitted algorithms, issuer, audience, timestamps, and logout event payload; the token must identify subject, session, or both per contract. Reject unsigned tokens; never accept arbitrary access tokens or ID tokens as logout tokens.

Once valid, the RP maps by issuer context and session/user identifiers in the notification. Already-ended sessions must be handled idempotently so repeated requests do not break the workflow with errors.

Contract details are described in [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0-final.html#Validation).

A `sid` is only meaningful within its issuer's context. Never use an upstream `sid` string as a direct key across all downstream sessions. Never use email to pick sessions for deletion when the protocol contract provides more reliable identifiers.

### Servers Must Invalidate Effective State

Returning HTTP success does not prove logout worked. The handler must affect the session store shared by application instances. Clearing only in-memory state on the receiving instance leaves other instances continuing to serve the session.

Back-channel logout does not directly delete every cookie or token across browser tabs. It invalidates the session controlled by the backend. Where frontends hold self-contained tokens, separately evaluate how APIs reject access and how long tokens live.

This channel avoids some browser dependencies, yet can still fail due to DNS, TLS, firewalls, timeouts, handlers, or session mapping bugs. Implement monitoring and idempotent retry handling rather than treating it as a guaranteed atomic distributed transaction.

## 7. Client and Provider Configuration in Keycloak Are Separate Tasks

### Downstream Application Side

In OIDC client settings, review front-channel options, front-channel URLs or back-channel URLs, and corresponding session-info options. Applications must actually implement the configured receiver, not merely point a URL at a homepage.

Keycloak documents these options in [Server Administration Guide: OIDC logout](https://www.keycloak.org/docs/latest/server_admin/index.html#_oidc-logout).

An application lacking logout receiver support may rely on short sessions or refresh outcomes, though its assurance differs from immediate logout notifications. Product requirements must reflect that distinction.

### Upstream IdP Side

Under Identity Providers, fields such as Logout URL and Backchannel Logout govern how Keycloak interacts with external providers. See [OpenID Connect identity providers](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/oidc.adoc).

Pay close attention: an option labeled **Backchannel Logout** on a provider is not identical to **Backchannel logout URL** on a client, nor does it prove both directions implement OIDC Back-Channel Logout under the same contract.

| Config Location | Direction to Understand |
|---|---|
| Client logout settings | Keycloak notifies downstream applications or handles client requests |
| IdP logout settings | Keycloak requests or coordinates logout with upstream |
| Broker client registration upstream | Upstream knows which callback/endpoint notifies Keycloak if supported |

A backend logout call to upstream may carry no browser cookies. If the IdP requires browser context or follows a different contract, flipping a switch will not terminate the upstream session. Verify the provider actually supports the sent request.

For the direction where upstream notifies Keycloak of logout, configure the exact receiver endpoint, broker client, issuer, keys, and session details per version documentation. Never confuse the login callback with the logout notification endpoint.

### Do Not Assume Notification Ordering

Depending on version, configuration, and provider mechanics, Keycloak may execute multiple hops before finishing. Do not infer from a conceptual diagram that every downstream client definitely received notification prior to an upstream redirect.

Test closing tabs mid-sequence, unresponsive upstreams, and unreachable downstream clients. Such tests reveal where state persists instead of looking solely at the final URL.

## 8. SAML Single Logout and Practical Limitations

SAML defines the Single Logout Protocol using `LogoutRequest` and `LogoutResponse`. Messages must identify sender, user, and relevant session while being authenticated and integrity-protected per configuration/binding.

`NameID` and `SessionIndex` play vital roles in matching logout requests to authenticated sessions. Endpoints and bindings are published via metadata such as `SingleLogoutService`. See [OASIS SAML Profiles: Single Logout Profile](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

Illustrative content description, not a complete signed message for actual transmission:

```text
LogoutRequest:
  Issuer: entity ID of initiating party
  Principal: NameID matching prior authentication
  SessionIndex: session index established by both parties
  Destination: appropriate Single Logout endpoint
  ID and timestamps: used for protocol validation/correlation
  Message protection: signature or accepted binding mechanism
```

### Bindings and Signatures Must Align

SAML SLO can use different bindings, yet both sides must support the same choice on each leg. Logging in with SAML over one binding does not prove all logout bindings are configured.

Signatures behave differently for HTTP Redirect versus HTTP POST. Never disable signature verification when one side sends the wrong format or uses a mismatched certificate. Cross-check metadata, entity IDs, endpoints, and key rotation plans.

Keycloak's SAML provider fields are described in [SAML identity providers](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/saml.adoc).

### Limitations of Single Logout

SAML calls it Single Logout, yet it still depends on each participant's capabilities. An application lacking SLO, unreachable endpoints, missing session identifiers, or error responses can leave the process only partially completed.

On browser-mediated paths, closing a tab or failing to finish the request/response chain also disrupts completion. On supported back-channel paths, network and server errors still occur.

Never conclude that "using SAML gives better global logout by default." Verify exact bindings, session identifiers, and connected products.

## 9. Mixed OIDC and SAML Chains Lack One Shared Session ID

Example:

```text
OIDC Application A ─┐
                    ├─ Keycloak ─ Enterprise SAML IdP
SAML Application B ─┘
```

Keycloak must maintain correlation between internal sessions and external relationships. OIDC `sid`, SAML `SessionIndex`, and application session cookies are separate identifiers with distinct scopes.

Brokering bridges protocol legs, yet overall capability is constrained by every link in the chain. If A supports back-channel logout while B lacks an SLO handler, do not infer B ended merely because A exited.

When upstream SAML initiates logout, test that Keycloak identifies the exact session and propagates to OIDC clients per config. When an OIDC client initiates, test the SAML leg up to upstream. Neither test substitutes for the other.

## 10. Logout Does Not Automatically Invalidate Access Tokens Everywhere

An API validating only JWT signatures, issuer, audience, and expiration can keep accepting unexpired access tokens after an SSO session ends. Deleting a session does not erase an old token's signature.

Illustrative policy example:

```text
10:00:00  Access token issued, expires in 5 minutes.
10:01:00  User logs out; Keycloak session terminates.
10:02:00  API validating JWTs locally may still accept the old token.
10:05:00  Token reaches expiration; API must reject per time check.
```

If faster revocation is required, design enforcement at access decision points: supported status checks, session invalidation event handling, denylists, or suitable token policies. Each choice carries cost, caching, and latency trade-offs; verify actual behavior rather than assuming a "revocation" label solves everything.

Standard refresh tokens tied to an ended session must follow Keycloak's session policy, without being confused with offline access. Offline tokens can keep working after normal logout under separate offline policies; that does not mean they live forever. See [Server Administration Guide: Offline access](https://www.keycloak.org/docs/latest/server_admin/index.html#offline-access).

When handling account compromise or offboarding, scope extends beyond a standard logout button: multiple sessions, offline grants, upstream tokens, app permissions, and credentials require dedicated workflows.

## 11. Designing Behavior for Partial Completion

Federated logout should not be treated as a transaction capable of clean rollback. If Application A invalidates its session and upstream times out, do not restore A's session to simulate "all sides failed together."

A sound design can:

1. Terminate state controlled by the application per chosen policy.
2. Initiate protocol logout with required context and permitted destinations.
3. Log observable per-leg outcomes.
4. Report only known scope accurately; guide users further if upstream was unconfirmed.
5. Use complementary session/token policies to bound impact from unnotified participants.

This is application design guidance, not a description of a fixed internal Keycloak execution order.

### Avoid Loops and Unintended Automatic Re-Login

The `signed-out` landing page should not immediately trigger mandatory login and bounce the user back via SSO. Users need a clear signed-out state and an intentional action to sign back in.

A frontend receiving logout should also not call global logout infinitely on every incoming notification. Session termination handlers must be idempotent and distinguish locally initiated events from propagated notifications.

### Old Pages in History Do Not Prove Active Sessions

The browser Back button can display previously cached pages. Distinguish data cached by the browser from a new server-authorized request. Verify using a call to a genuinely protected resource while applying appropriate cache headers to sensitive data.

Logout cannot erase files users already downloaded, screenshotted, or saved earlier. Product scope must focus on blocking new access and clearing system-controlled state.

## 12. Federated Test Matrix

Prepare at least two clients, one upstream, and relevant session/token types. Record before/after state at every layer for each test.

| Scenario | Evidence to Collect |
|---|---|
| Logout from Application A | A, Keycloak, B, and upstream sessions; requests/responses across legs |
| Logout from Keycloak | Which clients receive notifications; which handlers truly invalidate sessions |
| Logout from upstream | Keycloak accepts valid notice and impacts downstream per scope |
| Admin-initiated logout | Non-browser path operates as designed |
| Tab closed mid-logout | Which parties ended, which retained state |
| Third-party cookies/iframes blocked | Front-channel failure detected with graceful behavior |
| Client back-channel timeout | How Keycloak and application handle errors and retries |
| Logout token with wrong signature/issuer/audience | Does not invalidate sessions from unaccepted data |
| Replay of same valid notification | Causes no state errors or loops |
| Same user with multiple sessions/devices | Distinguish single-session vs all-session scope per notice/policy |
| Mismatched OIDC `sid` or SAML SessionIndex | Does not delete unrelated sessions |
| SAML key rotation | Logout signatures validate properly across key rollover |
| Old access token calls API post-logout | Exact acceptance window and enforcement mechanism measured |
| Offline token after standard logout | Matches offline policy, not inferred from standard refresh tokens |
| Re-login after logout | Distinguish new session via upstream SSO from un-cleared old session |
| Multiple application/Keycloak nodes | Consistent results across shared state store and topology |
| Multi-tenant users | Does not mispropagate logout across unrelated providers or session domains |

For logout tokens carrying subject without specifying a session, scope can differ from single-`sid` notices. Test separately against the contract; never assume every notification logs out only one tab.

## 13. Observability and Incident Troubleshooting

An investigation record might include:

```text
correlation_id: federated-logout-example-001
realm: workforce
initiator: client-learning-web
upstream_alias: corporate-saml
local_application_session: invalidated
keycloak_session_observation: ended
downstream_notification: timeout-for-client-b
upstream_result: not-confirmed
```

This is a proposed schema explaining observability, not default Keycloak field or event names. Recorded states must reflect verified evidence; never record `ended` merely because a request was sent.

Never log ID token hints, logout tokens, SAML assertions, or full URLs holding sensitive data. Restrict and protect session identifiers used for correlation.

When investigating "logout didn't work" reports, check sequentially:

- Did the user expect to exit the app, Keycloak, upstream, or all devices?
- Does a fresh request to a protected resource succeed?
- Is the old session alive, or did SSO just mint a new session?
- At which legs were logout notices sent, received, and processed?
- Does the API validate tokens locally only, or perform additional state checks?
- Which front-channel, back-channel, SAML bindings, and versions are active?

A design succeeds when logout scope is stated explicitly, OIDC/SAML legs are configured and tested in every direction, and residual token/session validity windows are measured and policy-aligned. A single success page proves none of those by itself.
