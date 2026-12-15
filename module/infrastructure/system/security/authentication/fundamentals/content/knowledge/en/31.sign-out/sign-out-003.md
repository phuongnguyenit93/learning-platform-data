# Federated Logout

> **Chapter:** Sign-out  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Learners understand how to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Understand how to terminate sessions across multiple applications and Identity Providers in a federated system; distinguish local logout, IdP logout, and Single Logout; implement OIDC/SAML logout securely, revoke sessions/tokens, and handle browser restrictions and partial or network failure scenarios.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain federated logout and distinguish local logout, IdP logout, RP/SP logout, and Single Logout (SLO).
2. Describe why a single SSO login typically creates multiple independent sessions and why ending one does not automatically end all of them.
3. Analyze OIDC RP-initiated logout, front-channel logout, and back-channel logout flows.
4. Describe SAML Single Logout with `LogoutRequest`, `LogoutResponse`, `SessionIndex`, and related bindings.
5. Bind logout events to the correct issuer, subject, session, and client; prevent spoofing, replay, and logging out the wrong user.
6. Distinguish revoking browser sessions, refresh tokens, access tokens, and authentication credentials.
7. Design idempotent logout with timeouts, retries, auditing, and partial failure handling in distributed systems.
8. Test logout across multiple RPs, browser privacy restrictions, IdP outages, unexpired tokens, and logout CSRF/DoS attacks.

## 1. What Is Federated Logout?

**Federated logout** is the process of coordinating the termination or invalidation of related sessions across an identity federation system, typically encompassing the session at the current application, the session at the Identity Provider (IdP), and sessions at other applications that trust the IdP.

In SSO, a user can log in once at the IdP and then access multiple applications. Each application typically creates its own **local session** after verifying the login result. The IdP also maintains its own session. Consequently, the system holds multiple session states representing the same user across different components.

For example, an employee has signed in to the Learning Portal (RP A), Staff Console (RP B), Support Desk (RP C), and the organization's IdP. When the user chooses logout in the Learning Portal, that application can terminate its own local session. However, Staff Console, Support Desk, and the IdP session may remain valid. If the user wants to sign out of the entire ecosystem, a logout coordination mechanism supported by all components is required.

### Concepts to Distinguish

| Concept | Scope | Result |
| --- | --- | --- |
| **Local logout** | One application/RP/SP. | Terminates the local session of that application. |
| **IdP logout** | Session at the Identity Provider. | Terminates the IdP session; does not automatically delete every local session. |
| **RP/SP logout** | A relying party or service provider. | Terminates the application session and may send a request to the IdP. |
| **Federated logout** | Multiple parties in a federation. | Coordinates termination of related sessions according to protocol and each party's capabilities. |
| **Single Logout (SLO)** | Federated logout mechanism/protocol. | Attempts to notify and terminate related sessions; outcome depends on implementation. |
| **Token revocation** | A token or token family. | Makes tokens no longer accepted per the authorization server/resource server revocation mechanism. |

**Logout does not mean revoking all credentials.** Ending a session does not delete a user's password, passkey, or certificate. Revoking access tokens/refresh tokens is also a separate operation, depending on the authorization server and how resource servers verify state.

## 2. Why Does SSO Create a Logout Problem?

SSO centralizes authentication, but does not necessarily centralize all session state. Each application can have its own cookies, session stores, timeouts, and policies.

~~~mermaid
flowchart TD
    U["User logs in"] --> I["Identity Provider"]
    I --> A["RP A: local session A"]
    I --> B["RP B: local session B"]
    I --> C["RP C: local session C"]
    I --> S["IdP session"]
    A --> X["Logout at RP A"]
    X --> XA["Terminate session A"]
    X -. "If SLO is configured" .-> I
    I -. "Logout event" .-> B
    I -. "Logout event" .-> C
    I -. "Terminate IdP session" .-> S
~~~

When RP A deletes its cookie, RP B does not automatically know. The browser also cannot delete cookies belonging to RP B's domain. Only the IdP or a federation mechanism can send appropriate notifications to other RPs, and each RP must verify the notification and invalidate its own session.

### Why Can't SLO Be Treated as an Atomic Operation?

Components may be offline or time out, may not support the same logout profile, may have different session stores or caches, may fail to receive browser callbacks due to cookie policies, or may hold valid access tokens independent of the browser session. A subject can also have multiple sessions across multiple devices.

Therefore, federated logout is typically a distributed workflow that can succeed partially. The system must explicitly define what has been terminated, what is pending, and what needs to be retried.

## 3. State Model and Logout Scope

Before designing the protocol, identify the objects that logout must terminate.

| Object | Common Identifier | How to Invalidate |
| --- | --- | --- |
| Local application session | Session ID or server-side session reference | Mark revoked/invalid in the session store, delete cookie. |
| IdP session | IdP session reference; may be represented via `sid`/session index | IdP terminates session per policy. |
| RP session at another application | Issuer + subject and/or session identifier | RP receives logout event, locates matching session, and revokes. |
| Refresh token | Token reference or token family | Authorization server revokes token/family. |
| Access token | Token reference/`jti` or introspection state | Resource server rejects via revocation/introspection/denylist if supported. |
| Device/workload credential | Credential ID or key/certificate reference | Separate credential management workflow; logout does not auto-revoke credentials. |

### Logout One Session or All Sessions?

A subject may be signed in on a laptop, a phone, and a lab computer. Logging out one session should not accidentally sign out all devices if the user only requested ending the current session.

- **Current session:** terminates only the current application session.
- **Current IdP session:** terminates the corresponding IdP session and notifies RPs bound to that session.
- **All sessions for subject:** terminates all sessions of the subject across applications/devices, typically used in security incidents or actions.
- **Credential compromise response:** revokes sessions, refresh tokens, and compromised credentials according to dedicated procedures.

You must know whether the protocol provides a session identifier or only subject-level logout. If only the subject is available, the RP must be careful not to revoke all of the user's sessions beyond the requested scope.

## 4. OIDC RP-Initiated Logout

OpenID Connect RP-Initiated Logout allows an RP to ask the OP to terminate the user's login session at the OP. The RP typically redirects the browser to the `end_session_endpoint` published in discovery metadata.

Common parameters:

- **`id_token_hint`:** ID token previously issued to the RP, helping the OP identify the associated session/user.
- **`post_logout_redirect_uri`:** URI to which the OP may redirect the browser after logout; must be registered/permitted by OP policy.
- **`state`:** value used by the RP to bind the post-logout response to the request initiated by the RP itself.

Illustrative URL example:

~~~text
GET https://id.example.org/logout
    ?id_token_hint=<id-token>
    &post_logout_redirect_uri=https%3A%2F%2Fapp.example.org%2Flogout%2Fcomplete
    &state=<random-state>
~~~

This is a conceptual example; endpoint names and parameters must follow the OP's metadata/profile. Do not construct logout URLs from arbitrary user input.

### RP-Initiated Logout Flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant RP as Relying Party
    participant OP as OpenID Provider
    U->>B: Select Logout
    B->>RP: POST /logout
    RP->>RP: Revoke local session and clear cookie
    RP->>RP: Generate logout state
    RP-->>B: Redirect to end_session_endpoint
    B->>OP: Logout request + id_token_hint + state
    OP->>OP: Identify and terminate IdP session per policy
    OP-->>B: Redirect to post_logout_redirect_uri
    B->>RP: GET /logout/complete?state=...
    RP->>RP: Verify state and display result
    RP-->>B: Signed-out page
~~~

### Ordering Local and Remote Logout

An application should invalidate its local session immediately upon receiving a valid logout request. If it redirects the browser to the IdP first and waits to return before deleting the session, the user could keep using the local session if the redirect fails or is abandoned.

After terminating the local session, the RP can redirect the browser to the OP. If the OP is unavailable, local logout must still complete and the application should explain that sessions at other applications may not have ended.

### Validating Post-Logout Redirects

- Only allow URIs that are registered or permitted by OP policy.
- Do not use arbitrary URLs supplied in the request.
- Validate `state` to prevent mismatching callbacks.
- Do not put secrets or tokens into redirect URIs.
- The logout completion page should not automatically log back in or trigger unintended flows.

`id_token_hint` is sensitive data. Do not record it in access logs, analytics, referrers, or URL logs. Use TLS and configure log redaction.

## 5. OIDC Front-Channel Logout

Front-channel logout uses the browser as a delivery channel for notifications from the OP to RPs. The OP can load RP logout URIs inside the browser, typically via iframes or navigation per the profile.

Each RP receives the notification and locates the associated session to terminate.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant OP as OpenID Provider
    participant A as RP A
    participant C as RP C
    U->>B: Logout at OP
    B->>OP: Terminate IdP session
    OP->>B: Logout page with RP logout URIs
    B->>A: Front-channel logout request
    B->>C: Front-channel logout request
    A->>A: Verify logout context and revoke related session
    C->>C: Verify logout context and revoke related session
    A-->>B: Processing result
    C-->>B: Processing result
~~~

### Advantages and Limitations

Front-channel logout can be compatible with web ecosystems supporting the profile, but it depends on the browser staying open, network connectivity, iframes/navigation, and cookie policies. Third-party cookie restrictions can prevent iframe- or cookie-based mechanisms from working as expected. An RP that fails to load or process in time can miss the notification.

Front-channel logout must not be treated as a guarantee that all RPs received the event. Requests should not be accepted just because they hit the logout URL; they must be verified per the specification/profile and designed against logout CSRF/DoS.

### Session Binding

OIDC Front-Channel Logout can use `iss` and `sid` in the logout request per the profile. The RP must verify `iss` matches the trusted OP and terminate only the corresponding session. If `sid` is absent, the mapping may be broader and requires explicit policy.

## 6. OIDC Back-Channel Logout

Back-channel logout allows the OP to send logout notifications directly to the RP over a server-to-server channel. The browser does not need to participate in transmitting this notification.

The OP sends a **Logout Token** to the RP's registered back-channel logout URI. A Logout Token is a JWT containing claims and events per the OIDC Back-Channel Logout specification.

Key checks include:

- Valid signature using the trusted issuer's key.
- `iss` matches the OP.
- `aud` contains the client ID of the receiving RP.
- `iat` is valid per timing policy.
- `jti` can be used to detect replay.
- `events` claim contains the back-channel logout event URI per specification.
- Contains `sid` and/or `sub` per profile rules.
- Does not contain `nonce` per specification.
- Token is sent to the exact registered back-channel endpoint.

Abbreviated payload example:

~~~json
{
  "iss": "https://id.example.org",
  "aud": "learning-portal-client",
  "iat": 1795334400,
  "jti": "logout-event-unique-id",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  },
  "sid": "op-session-reference",
  "sub": "learner-42"
}
~~~

### Back-Channel Logout Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant OP as OpenID Provider
    participant RP as Relying Party
    participant DB as Session Store
    OP->>OP: User ends IdP session
    OP->>RP: POST Logout Token to back-channel URI
    RP->>RP: Verify signature, iss, aud, iat, events
    RP->>RP: Check jti and session binding
    RP->>DB: Revoke session by sid/sub within policy scope
    DB-->>RP: Update result
    RP-->>OP: HTTP success after processing
~~~

### Why Is Back-Channel Useful?

- Does not depend on whether the browser is still open.
- Does not depend on third-party cookies to deliver notifications.
- The OP can notify the RP backend directly.
- The RP can revoke server-side sessions even when the browser is inactive.

### Risks to Control

- Do not accept a Logout Token merely because it decodes.
- Do not skip audience or issuer checks.
- Do not allow a token from another tenant to terminate sessions.
- Use a replay cache for `jti` with an appropriate window.
- Map `sid`/`sub` accurately to stored sessions; do not revoke more broadly than policy permits.
- Protect the endpoint against request floods and bound payload sizes.
- Design safe duplicate handling because the OP may retry if no response is received.

Back-channel logout is a notification requiring verification, not an unconditionally trusted command simply because the endpoint is invoked server-to-server.

## 7. Comparing Front-Channel and Back-Channel Logout

| Criterion | Front-Channel | Back-Channel |
| --- | --- | --- |
| Delivery channel | Browser orchestrates requests to RPs. | OP calls RP directly via server-to-server. |
| Browser dependency | Yes. | Does not depend on browser for event delivery. |
| Third-party cookies | May be affected if implementation relies on iframes/cookies. | Does not need third-party cookies for notification. |
| Delivery reliability | May be disrupted by browser, tabs, network, or privacy controls. | Can use retries, timeouts, and server-side monitoring. |
| Verification | RP must verify request per front-channel profile. | RP verifies Logout Token and issuer/audience/session bindings. |
| Best fit | Web systems supporting front-channel needing compatibility. | Backends with stable endpoints needing more reliable logout notifications. |
| Limitations | Does not guarantee all RPs receive notification. | Requires managing endpoints, retries, key validation, and availability. |

Both mechanisms can be supported in parallel depending on architecture. Idempotent handling must be ensured so that a single session receiving both types of notifications is still safely revoked once.

## 8. SAML Single Logout

SAML 2.0 defines the Single Logout Protocol for federation components to exchange logout messages.

Key components:

- **`LogoutRequest`:** asks a party to terminate related sessions.
- **`LogoutResponse`:** reports the outcome of processing a `LogoutRequest`.
- **`NameID`:** subject identifier under the federation contract.
- **`SessionIndex`:** reference to a specific session of the subject at a party.
- **`Issuer`:** the party issuing the message.
- **`Destination`:** the endpoint receiving the message.
- **`RelayState`:** state data accompanying the binding; must be controlled and never trusted as an arbitrary redirect URL.

### Conceptual SAML SLO Flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant SP as Service Provider
    participant IdP as Identity Provider
    participant Other as Other SP
    U->>B: Select logout at SP
    B->>SP: Logout request
    SP->>SP: End local session or initiate SLO
    SP-->>B: Redirect/POST LogoutRequest to IdP
    B->>IdP: LogoutRequest with NameID/SessionIndex
    IdP->>IdP: Verify request and end IdP session
    IdP-->>Other: LogoutRequest to other SP per config
    Other->>Other: End matching session
    Other-->>IdP: LogoutResponse
    IdP-->>B: LogoutResponse for initiating SP
    B->>SP: Deliver result to SP
    SP->>SP: Verify response and correlation
~~~

SAML SLO can use bindings such as HTTP-Redirect, HTTP-POST, or SOAP depending on implementation. Each party must configure the corresponding metadata and endpoints.

### Validating SAML LogoutRequest/LogoutResponse

- Verify signatures according to policy and trusted metadata.
- Check `Issuer`, `Destination`, and matching endpoint.
- Validate request ID and `InResponseTo` to correlate responses to requests.
- Validate `NameID` and `SessionIndex` to identify the exact session.
- Prevent message replay via IDs and time windows.
- Validate `RelayState` per configuration and never redirect to arbitrary URLs.
- Handle status codes in `LogoutResponse` and record each party's result.

Do not trust an XML message simply because the parser succeeded. Use vetted SAML libraries and protect against XML Signature Wrapping, XML External Entity (XXE), and other XML processing vulnerabilities.

## 9. Logout for Sessions, Access Tokens, and Refresh Tokens

Systems often have multiple access credential types. Logging out a browser session does not automatically invalidate every issued token.

| Component | What Happens on Local Logout | Additional Action Needed |
| --- | --- | --- |
| Session cookie | Cookie deleted/expired in browser. | Revoke session server-side so copied cookies no longer work. |
| IdP session | May remain active. | Invoke RP-initiated logout or IdP logout mechanism if termination is desired. |
| Local session at another RP | Usually remains active. | SLO notification and handling at each RP. |
| Refresh token | May remain valid. | Revoke token/family at authorization server if policy requires. |
| JWT access token | May still be verified locally until `exp`. | Introspection, denylist, token version, or short TTL if early revocation is needed. |
| API key / passkey / certificate | Not deleted by logout. | Use separate credential management/revocation workflows if compromised or disallowed. |

### Token Revocation

OAuth Token Revocation (RFC 7009) allows clients to send tokens to the authorization server's revocation endpoint to request revocation. Revoking refresh tokens and access tokens depends on authorization server support and how resource servers validate tokens.

For JWT access tokens verified locally by resource servers, calling the revocation endpoint does not necessarily make tokens immediately rejected unless resource servers check state. Understand your system's mechanisms before promising that logout revoked all access tokens.

### When Must Refresh Tokens Be Revoked?

- User proactively chooses to log out of a device or application.
- Account is locked or offboarded.
- Credential or device is suspected of compromise.
- User changes password or swaps authenticators per policy.
- Administrator revokes sessions due to an incident.

Revocation scope can be the current token, token family, client grant, or all refresh tokens of the subject. Choose the right scope to avoid leaving attacker access intact while not accidentally signing out every device when the user only ended one session.

## 10. Secure Logout Flow at an RP

An RP should have a clear local logout flow before coordinating with the federation.

### Recommended Steps

1. Receive the logout request using an appropriate HTTP method and anti-CSRF mechanism.
2. Identify the local session from a server-verified cookie.
3. Mark the session revoked/invalid in the session store.
4. Revoke related refresh tokens or token references if required by policy.
5. Expire the cookie using the exact name, `Path`, and `Domain`/host scope used on creation.
6. Clear sensitive session data from server-side caches.
7. Write an audit event with a masked/hashed session reference, never logging intact cookies or tokens.
8. If the user selected federated logout, initiate RP-initiated logout or process SLO per protocol.
9. Return an appropriate result, stating the logout scope clearly if other parties have not confirmed.

### Logout Must Be Idempotent

Users might click logout twice, browsers might resend requests, or the IdP might retry notifications. Repeated logout calls must be safe:

- Revoking an already-revoked session still returns a valid result.
- Already-processed Logout Tokens are recognized via `jti`/replay store.
- Do not create a new session while processing a logout callback.
- Do not accidentally revoke unrelated sessions due to overly broad subject lookups.
- Retries must not repeat side effects such as sending excessive notifications.

### Do Not Rely on the Browser to Revoke Sessions

Deleting a cookie in the browser only removes that browser's copy. An attacker may have copied the cookie. The server must invalidate the session reference in the session store, and all nodes must observe the revoked state within consistency requirements.

## 11. Logout CSRF, Spoofing, and Replay

Logout typically receives less attention than login, yet it can still be abused.

### 11.1 Logout CSRF

An attacker can trick a victim's browser into sending a logout request to an application. The usual consequence is forcing an unwanted sign-out, causing disruption or assisting another attack chain.

Controls:

- Use POST for state-changing operations.
- Apply CSRF tokens or appropriate origin validation mechanisms.
- Configure reasonable `SameSite` cookie attributes.
- Do not perform logout via a simple GET triggerable from external websites, if avoidable by design.
- For protocol-defined logout callbacks, verify the message and session binding per protocol rather than mechanically applying local form CSRF tokens.

### 11.2 Forged Logout Notifications

An attacker might send requests to back-channel or front-channel endpoints to attempt to log users out.

Controls:

- Verify the signature and issuer of the Logout Token.
- Verify `aud` matches the exact RP.
- Verify the `events` claim per OIDC Back-Channel Logout.
- Verify `sid`/`sub` and session mapping.
- Verify `jti`, timestamps, and replay.
- For SAML, verify signature, issuer, destination, request correlation, and session index.
- Apply rate limits, payload limits, and secure logging.

### 11.3 Replaying Logout Messages

If an old logout message is replayed, the RP should not process it as an unbounded new event. Store processed IDs in a replay cache with an appropriate TTL; handle repeats idempotently.

Do not blindly reject legitimate retries if the OP is redelivering due to a timeout. Success can be returned for an already-processed event without repeating side effects.

## 12. Partial Failure and Resilience

Federated logout is a distributed process. One RP may terminate its local session while another RP has not received the notification. The IdP may time out after some RPs finish processing.

### States to Distinguish

- **Local logout complete:** the current application's session has been revoked.
- **IdP logout requested:** the RP sent a request to terminate the IdP session.
- **IdP logout confirmed:** the OP returned a result per protocol.
- **RP notification pending:** some RPs have not confirmed or received the event.
- **Federation logout partial:** some sessions have terminated, others remain uncertain.
- **Federation logout complete:** required parties per policy have confirmed or been handled via defined timeout/revocation mechanisms.

Do not display "signed out of all applications" if only the local session was cleared.

### Retries and Timeouts

- Set timeouts for outbound requests and callbacks.
- Retry with backoff, jitter, and bounded attempts.
- Use event IDs/idempotency keys to avoid repeating side effects.
- Have dead-letter queues or reconciliation jobs for failed notifications.
- Track which RP endpoints are failing and when events were sent.
- Set a maximum duration for pending states.
- Do not block browser requests indefinitely waiting on every RP.

### Policy When the IdP Is Unavailable

If a user clicks logout while the IdP is down:

1. Terminate the local session immediately.
2. Delete local cookies.
3. Revoke local refresh tokens as applicable.
4. Notify that sign-out from the IdP/other applications is unconfirmed if relevant.
5. Persist server-side retry work if a safe mechanism exists.
6. Do not leave the user locally logged in simply because the OP does not respond.

For compromised accounts, administrators may need to urgently revoke local sessions at individual applications or through a centralized mechanism independent of the browser.

## 13. Protecting Sessions and Callbacks During Logout

Logout endpoints and callbacks must be engineered as security-sensitive endpoints.

### Protecting Callbacks

- Accept callbacks only at registered URIs.
- Validate `state` or correlation per protocol.
- Validate issuer and audience of logout messages/tokens.
- Do not accept arbitrary redirect destinations from query strings.
- Do not create authenticated sessions from logout callbacks.
- Do not let a logout callback invalidate all sessions based solely on subject if the request specifies a particular session.
- Do not log raw tokens, cookies, Logout Tokens, or SAML Responses.

### Cookies After Logout

Cookie expiration example:

~~~http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
~~~

Cookie name and attributes must match the issued cookie. For `__Host-` cookies, maintain `Secure`, `Path=/`, and no `Domain`. Deleting cookies does not replace server-side revocation.

### Preventing Session Fixation on Re-Login

After logout, the browser might hold an expired cookie or start a new anonymous session. When the user logs back in, the RP must still rotate the session ID at the authentication boundary. Never reuse old session IDs or revoked session references.

## 14. Auditing, Monitoring, and Privacy

Logout events are critical data for investigations and operations.

### Useful Audit Fields

- Event ID and logout type (local, RP-initiated, front-channel, back-channel, SAML SLO).
- Issuer/tenant and receiving client/RP.
- Protected or pseudonymized subject reference.
- Masked/hashed session reference or `sid` per policy.
- Timestamps for receipt, verification, and completion.
- Validation result and processing status.
- Retry count, timeouts, and pending parties.
- Policy version and correlation ID.

### Do Not Log in Cleartext

- Session cookies.
- ID tokens or access tokens.
- Refresh tokens.
- Logout Tokens.
- SAML assertions/responses containing personal attributes.
- Private keys, client secrets, or authentication credentials.

### Operational Metrics

- Local logout success rate.
- OP logout request success rate.
- Rate of processed front-channel/back-channel notifications.
- Time from IdP logout to RP session revocation.
- Count of replay/invalid signature/issuer mismatch events.
- Count of sessions remaining active past SLA after logout.
- Partial logout rate and retry exhaustion.

Monitoring helps detect RPs failing to process logout, broken endpoints, or misconfigured key rotations. However, logs and metrics must avoid exposing raw subject/session identifiers.

## 15. Practical Example: Learning Platform Using OIDC

An organization has a Learning Portal, Staff Console, and Support Desk all trusting a single IdP.

### Learner Logs Out of the Learning Portal

1. The learner clicks Logout.
2. The Portal validates the request and revokes the local session.
3. The Portal expires the session cookie.
4. The Portal sends the browser to the OP `end_session_endpoint` with `id_token_hint`, `post_logout_redirect_uri`, and `state` per configuration.
5. The OP ends the IdP session if policy permits.
6. The OP dispatches back-channel logout notifications to Staff Console and Support Desk if they registered endpoints.
7. Each RP verifies the Logout Token, checks issuer/audience/event/`jti`, and locates sessions by `sid`/`sub`.
8. Each RP revokes the corresponding local session and responds with success.
9. The Portal verifies `state` on the post-logout callback and displays the appropriate outcome.

### Staff Console Misses the Notification

If Staff Console times out, the OP or orchestration system can retry per policy. The Portal has already terminated the learner's local session. The UI should not assert that the entire federation is logged out while Staff Console's status remains uncertain.

If the organization requires immediate revocation due to an incident, administrators can use a session revocation API or internal mechanism to terminate remaining sessions without relying on browser front-channel.

### Unexpired Access Tokens

An issued JWT access token may still be accepted by APIs until expiration if APIs only verify signatures locally. If rapid revocation is required, the architecture needs introspection, a denylist, token versioning, or appropriately short TTLs. Logging out a browser session does not automatically make a copied JWT vanish from an external device.

## 16. Testing Federated Logout

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Local logout | Log out at RP A then call API A with old cookie. | Session A rejected by server. |
| RP-initiated logout | Inspect redirect to OP endpoint and `state` callback. | OP receives valid request; RP verifies `state`. |
| Unregistered redirect URI | Replace `post_logout_redirect_uri` with attacker host. | OP rejects or refuses redirect to disallowed target. |
| Front-channel notification | OP sends logout event to RP. | RP verifies and revokes right session per profile. |
| Third-party cookies blocked | Run in browser privacy mode. | System does not assume front-channel always delivers; status handled via fallback. |
| Valid back-channel token | Send Logout Token with valid signature, issuer, audience, and event. | RP revokes matching session and returns success. |
| Back-channel token wrong issuer | Use token from another issuer. | RP rejects, does not revoke session. |
| Back-channel token wrong audience | Use token meant for another client. | RP rejects. |
| Logout Token missing event claim | Omit back-channel logout event claim. | RP rejects per specification. |
| Logout Token contains `nonce` | Add invalid `nonce` per specification. | RP rejects. |
| Logout Token replay | Resend same `jti`. | Second event recognized; no duplicate side effects. |
| Specific `sid` | Send event with `sid` bound to one session. | Only corresponding session revoked. |
| `sub` without `sid` | Send subject-level event per policy. | RP handles defined subject scope without revoking wrong tenant. |
| Valid SAML `LogoutRequest` | Send signed request with matching `NameID`/`SessionIndex`. | SP/IdP ends related session. |
| SAML wrong `InResponseTo` | Return `LogoutResponse` not matching request. | Initiator rejects response. |
| Invalid SAML signature | Modify XML after signing. | Message rejected. |
| Logout CSRF | External site triggers local logout request. | CSRF/origin controls block invalid request by design. |
| IdP outage | OP times out during logout. | Local session still revoked; UI reflects unconfirmed remote status. |
| RP outage | One RP fails to respond to back-channel event. | Timeouts/retries applied; partial state tracked. |
| Unexpired tokens | Use issued access token after local logout. | Result matches revocation design; do not assume token auto-invalidates. |
| Repeated logout | Send logout multiple times. | Handled idempotently, no error or accidental revocation of other sessions. |
| Concurrent sessions | One subject has two devices/sessions. | Current-session logout ends only the right session if policy requires. |

## 17. Design and Operations Checklist

- [ ] Defined logout scope: local, IdP, current session, all sessions, or credential compromise.
- [ ] Distinguished session cookies, IdP sessions, local RP sessions, access tokens, and refresh tokens.
- [ ] Local session is revoked server-side immediately upon valid logout.
- [ ] Cookies are expired with the exact name and attributes issued.
- [ ] RP-initiated logout uses trusted OP endpoints/metadata.
- [ ] `post_logout_redirect_uri` is allowlisted; `state` is validated.
- [ ] Front-channel logout checks issuer/session and accounts for browser privacy restrictions.
- [ ] Back-channel Logout Token verifies signature, `iss`, `aud`, `iat`, `jti`, `events`, and `sid`/`sub`.
- [ ] Logout notifications are handled idempotently with replay protection.
- [ ] SAML SLO verifies signature, issuer, destination, request correlation, `NameID`, and `SessionIndex`.
- [ ] Logout does not revoke more broadly than the requested session scope.
- [ ] Refresh tokens are revoked per policy; limitations of JWT access token revocation are understood.
- [ ] Timeouts, retries, backoff, monitoring, and reconciliation exist for partial failures.
- [ ] IdP outages do not block local logout.
- [ ] UI does not claim global logout is complete while RPs remain unconfirmed.
- [ ] Audit logs do not store raw cookies, tokens, Logout Tokens, or SAML assertions.
- [ ] Tests cover logout CSRF, forged notifications, replay, wrong audience, wrong issuer, and concurrent sessions.
- [ ] Incident procedures exist to revoke sessions/credentials if an account or IdP is compromised.

## 18. Self-Check

**Question 1.** Why does local logout at one RP not automatically end sessions at other RPs?

**Answer:** Each RP typically maintains its own local session and cookies. Deleting RP A's cookie does not affect RP B's session store or cookies. SLO notifications are required, and each RP must process them.

**Question 2.** Does federated logout mean revoking all access tokens?

**Answer:** No. Session logout, IdP session, refresh tokens, and access tokens are separate scopes. JWT access tokens can remain valid until `exp` unless resource servers check state.

**Question 3.** What is `id_token_hint` used for in RP-Initiated Logout?

**Answer:** It helps the OP identify the session/user associated with the RP logout request per the profile. It does not replace `state`, redirect URI validation, or local session termination.

**Question 4.** What notable limitation does front-channel logout have?

**Answer:** It depends on the browser and can be affected by iframes, third-party cookie restrictions, closed tabs, or network disruptions. Delivering notifications via the browser should not be treated as a guarantee that all RPs are logged out.

**Question 5.** How does back-channel logout differ from front-channel logout?

**Answer:** The OP directly calls the RP's backend endpoint via a server-to-server request carrying a Logout Token. The RP verifies the token and revokes the session without requiring browser forwarding.

**Question 6.** Why must `aud` be checked in a Logout Token?

**Answer:** To ensure the token was issued for the exact RP receiving the notification. A token meant for a different client must not terminate sessions at the current RP.

**Question 7.** How do `sid` and `sub` differ in logout?

**Answer:** `sub` identifies the subject within the issuer's scope; `sid` identifies an IdP session per profile. `sid` allows revoking a specific session, whereas subject-level logout has a broader scope.

**Question 8.** If the IdP is unavailable when a user logs out, what should the RP do?

**Answer:** Revoke the local session and delete cookies immediately. Remote logout can be marked pending/retried; the UI must clearly state the unconfirmed scope.

**Question 9.** What does SAML SLO need `SessionIndex` for?

**Answer:** `SessionIndex` binds the `LogoutRequest` to a specific session of the subject at the federated party, preventing accidental termination of other sessions.

**Question 10.** Why must logout notifications be idempotent?

**Answer:** Browsers, OPs, or networks may resend the same event. Idempotent handling allows safe retries, avoids repeating side effects, and does not corrupt revoked session state.

## Key Takeaways

**Federated logout** coordinates session termination across RPs/SPs, the IdP, and related applications in an SSO system. Each application typically has its own local session, so local logout does not automatically sign out other applications. OIDC supports RP-initiated, front-channel, and back-channel logout; SAML has the Single Logout Protocol with `LogoutRequest`/`LogoutResponse` and session correlation.

Revoke the local session on the server immediately upon valid logout, delete cookies properly, and verify every logout notification against issuer, audience, signature, expiration, event, session identifier, and replay policy. Distinguish session logout from refresh/access token revocation; design timeouts, retries, idempotency, and partial status when a party fails to respond. **Only claim ecosystem-wide sign-out when the required scopes have been confirmed or handled according to published policy.**
