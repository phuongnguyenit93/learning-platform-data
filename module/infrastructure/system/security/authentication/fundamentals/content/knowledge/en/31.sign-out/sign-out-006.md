# Logout Notification

## 1. What Is a Logout Notification?

A **logout notification** is a message or event indicating that a login session needs to be terminated at another application or component. In a Single Sign-On (SSO) system, a user may log in once at an Identity Provider (IdP) and then access multiple Relying Parties (RPs). When the user signs out at the IdP, applications relying on that SSO session need to be notified to terminate their corresponding sessions.

A logout notification can be delivered via the browser (front-channel) or sent directly server-to-server (back-channel). It helps synchronize sign-out state across components, but **the notification itself does not automatically delete sessions**. The RP must verify the message, locate the right session, invalidate the session, and handle related tokens/credentials per policy.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, logout notifications connect authentication, sessions, tokens, federation, and trust boundaries. Secure sign-out requires understanding which session is ending, who is authorized to request it, whether the message is authentic, how to prevent replay, and what happens when notifications are delayed or lost.

After this lesson, learners will be able to:

- Distinguish local logout, IdP logout, RP-initiated logout, and global SSO logout.
- Explain front-channel and back-channel logout.
- Describe OIDC logout notifications and verify Logout Tokens.
- Understand SAML Single Logout and related session identifiers.
- Map notifications to sessions of the right issuer, subject, and session ID.
- Design idempotent handling, replay protection, retries, and auditing.
- Distinguish logout from token revocation and user-facing security notifications.
- Test session invalidation across multiple applications, devices, and browsers.

## 2. Why Are Logout Notifications Needed?

A user may simultaneously hold multiple sessions:

- A session at the IdP after signing in.
- A separate session at Application A.
- A separate session at Application B.
- Sessions on other browsers or devices.
- Access tokens and refresh tokens issued to individual clients.
- Sessions at API gateways or backend services.

If the user signs out only from Application A, Application B and the session at the IdP may remain active. Conversely, if the user signs out from the IdP, RPs may still retain internal sessions if they do not receive and process a logout event.

Logout notifications allow one component to inform another that a session or set of sessions must be invalidated. For example:

1. The user signs out of the IdP.
2. The IdP terminates the SSO session.
3. The IdP sends logout notifications to related RPs.
4. Each RP verifies the message and finds the corresponding session.
5. The RP invalidates the session, refresh credentials, and caches per policy.
6. Subsequent requests from terminated sessions are rejected.

~~~mermaid
sequenceDiagram
    participant U as User
    participant OP as OpenID Provider
    participant A as RP / Application A
    participant B as RP / Application B
    U->>OP: Logout
    OP->>OP: Terminate IdP session
    OP-->>A: Logout notification
    OP-->>B: Logout notification
    A->>A: Verify and locate session
    B->>B: Verify and locate session
    A->>A: Invalidate related session
    B->>B: Invalidate related session
    A-->>OP: Notification receipt result
    B-->>OP: Notification receipt result
~~~

This is a conceptual diagram. Specific protocols govern how messages are sent, acknowledged, and processed. Not every SSO system supports global logout or guarantees all sessions terminate immediately.

## 3. Distinguishing Logout Types

Logout concepts are frequently conflated:

| Type | Meaning | Scope |
| --- | --- | --- |
| **Local logout** | User signs out of a single application | Current RP's session |
| **RP-initiated logout** | RP asks the IdP to end or update the SSO session | Initiated from the application |
| **IdP-initiated logout** | IdP initiates termination of related RP sessions | Initiated from the IdP |
| **Front-channel logout** | IdP uses the browser to redirect/embed requests to RPs | Via user-agent |
| **Back-channel logout** | IdP sends a message directly to the RP's backend endpoint | Server-to-server |
| **Global/session-wide logout** | Ends multiple sessions tied to an IdP session or subject | Depends on protocol capability and policy |
| **Token revocation** | Invalidates a token or grant per AS capability | Token/grant, does not necessarily clear UI session |

Local logout does not necessarily sign out of the IdP. IdP logout also does not guarantee every access token expires immediately. Scope must be designed explicitly and accurately shown to the user.

### 3.1. RP-Initiated Logout

RP-initiated logout happens when a user chooses Sign out at an application. The RP can:

1. Invalidate the local session.
2. Delete the application's cookies/session state.
3. Revoke refresh tokens or grants if supported by policy and endpoints.
4. Redirect the browser to the IdP's end-session endpoint if the SSO session should also terminate.
5. Receive a result or redirect back to a registered URI.

In OIDC, an RP can use RP-Initiated Logout and the `end_session_endpoint` published in metadata. Requests may carry `id_token_hint`, `post_logout_redirect_uri`, and `state` per specification. The RP must validate the registered redirect destination and must not treat a successful redirect as proof that sessions at all other applications were destroyed.

### 3.2. IdP-Initiated Logout

The IdP may initiate logout when a user signs out centrally, an administrator disables an account, a session is revoked, or security policy demands it. The IdP sends notifications to RPs that participated in the corresponding session.

The RP must verify the message comes from a trusted issuer and invalidate only sessions within the message's scope. Never accept an anonymous logout request and delete arbitrary sessions based on caller-supplied subjects or emails.

### 3.3. Logout vs. Closing the Browser

Closing a tab or browser does not equal logout. Cookies may be persistent cookies, browsers may restore sessions, and server-side sessions remain valid. To terminate a session, the user should perform logout or the system must enforce timeout/revocation policies.

## 4. Front-Channel vs. Back-Channel Notifications

The two mechanisms differ in delivery path and operational characteristics.

| Characteristic | Front-Channel | Back-Channel |
| --- | --- | --- |
| Delivery channel | Browser/user-agent | Server-to-server |
| Common mechanism | Redirect, iframe, or browser navigation | HTTP POST to logout endpoint |
| Browser dependency | Yes | Low dependency |
| Third-party cookie dependency | Can be impacted when RP needs cookies inside iframes to identify sessions | Does not need browser cookies to deliver notifications |
| Observability | Affected by closed tabs, scripts, or browser policies | Supports retries and server-side status tracking |
| Trust level | Must verify request/context; browser is an untrusted intermediary | Verifies token and server-to-server connection |
| Use case | Compatibility with systems needing browser propagation | Reliable backend session synchronization |

### 4.1. Front-Channel Logout

In front-channel logout, the IdP instructs the browser to visit each RP's logout URI, typically via iframes or redirects per profile. The RP receives the request in the browser context and attempts to terminate the matching session.

Its advantage is leveraging the browser to notify multiple apps without the IdP calling each RP backend directly. However, browser privacy controls, third-party cookie blocking, iframe restrictions, CSP, closed tabs, or network disruptions can prevent notifications from processing as expected.

Front-channel logout should not be the sole mechanism when guaranteeing server-side session invalidation is required. When higher reliability is needed, consider back-channel logout or supplemental session revocation mechanisms.

### 4.2. Back-Channel Logout

In back-channel logout, the IdP sends a message directly to the RP's registered backend endpoint. With OIDC Back-Channel Logout, the message typically contains a JWT-signed Logout Token.

Advantages:

- Does not rely on the browser remaining open.
- Does not require third-party cookies for the server to receive notifications.
- Allows verifying signatures, issuer, audience, and session identifiers.
- Supports retries when an RP is temporarily unavailable.
- Makes recording delivery outcomes on the server straightforward.

The RP must still protect the endpoint, verify tokens, prevent replay, and process idempotently. Back-channel does not mean a request is automatically trustworthy just because it comes from a familiar IP or URL.

## 5. OIDC Back-Channel Logout Token

OIDC Back-Channel Logout uses a Logout Token to inform an RP that a session or subject must be logged out. A Logout Token is a JWT signed by the OP and sent to the registered `backchannel_logout_uri`.

Core claims per specification include:

- **`iss`:** issuer that minted the Logout Token.
- **`aud`:** client/RP that is the audience of the message.
- **`iat`:** timestamp when the token was issued.
- **`jti`:** unique token identifier supporting replay detection.
- **`events`:** contains the back-channel logout event URI mapped to an empty object per profile.
- **`sub`:** subject being logged out, if the message identifies by subject.
- **`sid`:** session ID at the OP, if the message identifies by session.

The Logout Token must have an `exp` expiration per specification; the RP must validate expiration and other token conditions. The Logout Token must not contain a `nonce`. The RP must verify the signature and claims per the OIDC Back-Channel Logout specification before taking action.

Illustrative JWT payload example:

~~~json
{
  "iss": "https://id.example.test",
  "aud": "portal-web",
  "iat": 1795323000,
  "exp": 1795323300,
  "jti": "logout-event-8a21",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  },
  "sub": "user-4821",
  "sid": "op-session-91f2"
}
~~~

This is a structural example, not a usable token. Values must be generated by the OP and verified against real metadata, keys, and client registrations.

### 5.1. Verifying the Logout Token

At a minimum, the RP must verify:

1. Valid JWT signature against trusted keys of the issuer.
2. Algorithm is on the allowlist; never trust an algorithm chosen by the token itself.
3. `iss` matches the configured issuer exactly.
4. `aud` contains the RP's client ID.
5. `iat` and `exp` are valid per policy, accounting for bounded clock skew.
6. `jti` has not been processed previously within the replay cache window.
7. `events` contains the back-channel logout event per specification.
8. Token does not contain `nonce`.
9. Contains `sub` or `sid` as required by the specification.
10. Token is not confused with a standard ID token or access token.

Never decode the payload and trust claims before verifying the signature. Never fetch JWKS from a URL self-specified in the JWT header; use the JWKS URI bound to the trusted issuer.

### 5.2. How Do `sub` and `sid` Differ?

- **`sub`** identifies the user within the issuer's scope.
- **`sid`** identifies a session at the OP.

If the Logout Token contains `sid`, the RP can terminate local sessions linked to that OP session. If only `sub` is present, policy/protocol allows the RP to terminate sessions related to that subject in the defined manner. Avoid mistakenly deleting accounts or sessions sharing the same email under a different issuer.

A subject can have multiple sessions across browsers or devices. `sid` distinguishes a specific IdP session; `sub` identifies the subject. The RP should store explicit session mappings to enforce the exact scope.

### 5.3. Replay Protection with `jti`

A valid Logout Token could be resent by retries or replayed by an attacker if intercepted. The RP should store processed `jti` values in a replay cache with a TTL aligned to the token's expiration and clock skew.

Checking and recording `jti` must be atomic. If two identical requests arrive concurrently, only one should be treated as new. Subsequent duplicates should be handled idempotently or return a safe response without extra side effects.

Do not store `jti` indefinitely; the TTL only needs to cover replay detection while the token remains valid. Distributed caches must provide sufficient consistency across RP instances.

## 6. Mapping Logout Notifications to Local Sessions

The RP must know which session was created from which issuer and IdP session. Without storing that mapping, the RP might receive a valid message and not know which session to invalidate.

Conceptual model:

~~~text
LocalSession
  local_session_id
  principal_id
  issuer
  federated_subject
  idp_sid
  created_at
  status
  expires_at
~~~

When processing a logout token:
- Identify the issuer from the verified token.
- If `sid` is present, find local sessions bound to `issuer + sid`.
- If only `sub` is present, find sessions matching `issuer + subject` per policy.
- Mark sessions revoked/terminated in the session store.
- Revoke related refresh tokens or grants if supported by policy.
- Clear or invalidate caches/session state across nodes.
- Write an audit event with event code and handled scope.

Do not look up sessions by email or display name. Emails can change, collide across issuers, or be reassigned. Use the subject/session identifiers defined by the protocol.

### 6.1. Multiple Sessions and Multiple Devices

A user may sign in from a laptop, phone, and shared computer. A logout notification containing `sid` may apply to only one IdP session; a `sub`-based notification may have a broader scope per protocol/policy.

The application must decide:
- Log out one browser or all sessions of the subject?
- Are internal sessions mapped one-to-one or one-to-many with `sid`?
- Can local sessions continue using separate credentials after IdP logout?
- Which refresh tokens must be revoked?
- Must mobile app or API gateway sessions also terminate?

Do not infer "global logout" when the message specifies a single session.

## 7. SAML Single Logout

In SAML 2.0, **Single Logout (SLO)** enables the IdP and Service Providers (SPs) to exchange `LogoutRequest`/`LogoutResponse` messages to end related sessions.

A `LogoutRequest` can identify the subject via `NameID` and `SessionIndex`, along with issuer, destination, and timing information per profile. The SP must validate signatures, issuer, destination, timestamps, request correlation, and session mapping per configuration.

~~~mermaid
sequenceDiagram
    participant U as User
    participant SP as Service Provider
    participant IdP as Identity Provider
    U->>SP: Logout
    SP->>IdP: SAML LogoutRequest
    IdP->>IdP: Terminate IdP session
    IdP-->>SP: SAML LogoutRequest to other SP
    SP->>SP: Verify and terminate local session
    SP-->>IdP: LogoutResponse
    IdP-->>SP: Result per binding/profile
    SP-->>U: Complete logout per status
~~~

SAML SLO can use HTTP-Redirect, HTTP-POST, or another supported binding/profile. In practice, interoperability depends on IdP/SP configuration; some systems support only partial SLO or exhibit differing behaviors.

### 7.1. `NameID` and `SessionIndex`

`NameID` identifies the subject in the SAML context, while `SessionIndex` identifies a specific session at the IdP. Never use `NameID` alone as a global key without issuer/partner context.

The SP must map `SessionIndex`/`NameID` to local sessions per metadata and policy. If a `LogoutRequest` does not specify a session or a safe scope cannot be determined, handle it according to the agreed profile and avoid terminating the wrong principal.

### 7.2. Validating SAML Logout Messages

An SP should verify:
- `Issuer` matches the configured IdP.
- Valid XML signature per trust metadata and safe canonicalization.
- `Destination` and recipient match the endpoint.
- `InResponseTo` matches the request when responses require correlation.
- `NameID`/`SessionIndex` map to the right session.
- Expiration and replay policies.
- XML parser hardened against XXE, signature wrapping, and dangerous XML parsing flaws.

Never disable signature verification just to work around SLO errors. If metadata/certificate rollover causes failures, follow proper trust configuration and rotation procedures.

## 8. Logout Notifications and Token Revocation

Logout and revocation are related but not synonymous.

| Mechanism | What Is Affected | Limitation |
| --- | --- | --- |
| **Local session invalidation** | Session at RP | Independent tokens may remain valid at other APIs |
| **Logout notification** | Tells RP to end related sessions | RP must receive, verify, and process it |
| **Refresh token revocation** | Ability to mint new access tokens from refresh tokens | Already-issued access tokens may stay valid |
| **Access token revocation/introspection** | Token state per AS/RS policy | Self-verified JWTs may stay accepted until `exp` if RS does not check state |
| **Global account disable** | Principal state and access across systems | Requires propagation and enforcement at every system |

An issued JWT access token may remain accepted by RS until expiration if RS only verifies signature, issuer, audience, and `exp`. If faster revocation is required, use opaque tokens with introspection, a denylist/token status, short token lifetimes, or synchronized revocation events.

Never promise users that logout deleted every token across every service if the architecture does not support it. Status messages must accurately reflect scope: whether the local session ended, SSO logout was requested, or token grants were revoked.

## 9. Delivery, Retries, and Error Handling

Logout notifications can fail due to RP downtime, timeouts, network errors, certificate/JWKS rollovers, or misconfigured endpoints. Distributed designs require clear delivery rules.

### 9.1. Idempotency

Processing the same logout event multiple times must not cause errors or dangerous side effects. The RP should:
- Identify events by `jti` or request ID per protocol.
- Invalidate sessions via idempotent operations.
- Never create new sessions or modify principals while processing logout.
- Store processed event state with a TTL.
- Audit initial and duplicate deliveries as needed.

If a session was already logged out earlier, a valid notification can be treated as already fulfilled. Do not return errors that cause the IdP to retry endlessly simply because the session no longer exists.

### 9.2. Retries and Timeouts

Back-channel endpoints should enforce reasonable timeouts and respond quickly once the event is verified/persisted by design. If heavy work is needed, enqueue the event durably and acknowledge once safely stored; workers can process asynchronously with retries.

Required controls:
- Bounded retries with backoff.
- Dead-letter queues or alerts for prolonged delivery failures.
- Monitoring of notification failure rates.
- Idempotency for at-least-once queue delivery.
- Policy for RPs offline for extended periods.
- Never silently drop events when endpoints error.

For front-channel, the RP cannot guarantee the browser will complete every iframe/navigation. Treat it as best-effort and supplement with timeouts/session expiration.

### 9.3. Fail-Open or Fail-Closed?

If an RP cannot verify a logout notification, it must not delete sessions based on unauthenticated data; doing so creates a denial-of-service vector. However, if a notification is valid while the session store is failing, policy must protect data: temporarily reject sensitive requests or require re-authentication until state synchronizes.

Fail-open/fail-closed decisions depend on risk and operability. Never treat a network error as proof that logout succeeded.

## 10. Protecting Logout Endpoints

Logout endpoints are an attack surface that can be abused to log users out or generate high load.

Required controls:
- Accept only specified protocols, HTTP methods, and content types.
- Verify signature, issuer, audience, and expiration before processing.
- Enforce request/token size limits.
- Rate-limit and defend against request floods.
- Use TLS; protect endpoints with client authentication or network controls if allowed by profile, without replacing token verification.
- Never delete sessions based on caller-supplied subject/email.
- Prevent replay via `jti`/request IDs and atomic consumption.
- Do not reveal whether a session existed via responses.
- Log reason codes, issuer, event ID, and affected session counts; never log raw tokens.

An attacker can send forged logout tokens to force an RP to delete sessions. Signature and issuer validation are mandatory preconditions before taking action.

## 11. Front-Channel, Browser Privacy, and Cookies

Front-channel logout can run in iframes or cross-site navigations. Modern browsers may restrict third-party cookies, partition storage, or block embedded content. Thus, RPs should not assume session cookies are always sent when a logout URI loads in an iframe.

Limitations:
- `SameSite=Lax`/`Strict` cookies may not be sent inside cross-site iframes.
- `SameSite=None; Secure` may still be blocked by browser third-party cookie policies.
- CSP `frame-ancestors` or `X-Frame-Options` can block the IdP from framing the logout page.
- Browsers may close tabs or abort requests.
- Applications may run across multiple browser profiles or devices.

If front-channel requires cookies to locate sessions, the design must account for `SameSite`, browser policies, and alternatives. Do not downgrade all session cookies to `SameSite=None` just to make iframe logout work.

Back-channel logout is usually more reliable for server-side session invalidation since it does not depend on browser cookies. Front-channel can be combined to update UI alongside back-channel to ensure backends receive the event.

## 12. User-Facing Logout Notifications and Security Alerts

Distinguish system-to-system logout notifications from notifications sent to users.

**Protocol notification** is a message the IdP sends to an RP to end a session. **Security alert** is a notice to the user about a notable event, such as signing out from a new device, session revocation, or an admin disabling the account.

Security alerts can be useful when:
- A session is terminated due to risk detection.
- An account is disabled or credentials change.
- The user requests logout across all devices.
- A session from an unfamiliar device/location is revoked.
- An administrator forces logout due to a security incident.

User notifications must:
- Never contain session IDs, tokens, or authentication credentials.
- Never include login links to untrusted domains.
- Use verified contact channels and notification policies.
- Avoid revealing details that help attackers learn another person's security status.
- Provide safe action guidance if the user does not recognize the event.
- Include anti-spam and anti-spoofing mechanisms.

Do not email users for every normal local logout if it creates noise; select events with genuine security value or explicit user opt-in.

## 13. Auditing and Observability

Logout is an important security event. Auditing assists investigations into hijacked sessions, unsynchronized logouts, or reports of continued access after signing out.

An event can record:
- Event type: `local_logout`, `rp_initiated_logout`, `idp_logout_received`, `backchannel_logout_processed`.
- Issuer/IdP and client/RP.
- Protected subject reference.
- `sid` or `SessionIndex` when available and permitted by policy.
- Masked or referenced event ID/`jti`.
- Receipt time, processing time, and outcome.
- Count of invalidated sessions.
- Failure reason via reason code.
- Correlation ID and service instance.

Do not log raw Logout Tokens, ID tokens, access tokens, cookies, sensitive `NameID` values, or excessive personal data. Use internal subject references, masking, and appropriate retention.

Useful metrics:
- Notification verification success rate.
- Delivery failure and retry rates.
- Latency from IdP logout to RP invalidation.
- Number of sessions ended per event.
- Rate of detected duplicates/replays.
- Count of requests to logged-out sessions still being accepted.
- Count of unmapped sessions not found.

## 14. Threat Model and Controls

| Threat | How It Happens | Control |
| --- | --- | --- |
| **Forged logout** | Attacker sends fake logout requests | Verify signature, issuer, audience, and token profile |
| **Logout replay** | Reusing a valid notification | `jti`/request ID, replay cache, and atomic consumption |
| **Wrong-session invalidation** | Using subject/email to delete unrelated sessions | Map `issuer + sid/sub` and policy scope |
| **Denial of service** | Flooding logout requests to force user logouts | Authenticate before deleting, rate limits, and monitoring |
| **Notification loss** | RP down or browser drops iframe | Back-channel, retries, queues, timeouts, and session expiry |
| **Token remains valid** | Local session deleted while access token stays valid | Token revocation/introspection, short lifetime, or denylist |
| **Issuer confusion** | Token from another IdP accepted | Issuer allowlist and audience/client binding |
| **Key confusion** | Untrusted JWKS/algorithm | Issuer-bound JWKS, allowlist, key rotation |
| **Session mapping gap** | RP failed to store `sid`/`sub` with local session | Record mapping at session creation and test |
| **Front-channel cookie blocked** | Browser omits cookies in iframe | Do not rely solely on front-channel; use back-channel |
| **XML signature attack** | SAML XML signature wrapping or parser flaws | Node-accurate XML signature validation, parser hardening |
| **Sensitive audit leakage** | Logging raw tokens or raw subjects | Redaction, access control, and retention |
| **Stale browser cache** | Data stays visible after logout | Cache policy, clear client state, and server enforcement |

## 15. Example OIDC Back-Channel Logout Handler

Illustrative pseudocode:

~~~text
function handleBackchannelLogout(httpRequest):
    requireMethod(httpRequest, "POST")
    requireContentType(httpRequest, "application/x-www-form-urlencoded")
    requireBodySizeWithinLimit(httpRequest)

    logoutToken = parseLogoutToken(httpRequest.body)

    claims = verifyJwt(
        token = logoutToken,
        trustedIssuer = configuredIssuer,
        trustedJwks = issuerBoundJwks,
        allowedAlgorithms = configuredAllowlist
    )

    require(claims.iss == configuredIssuer)
    require(audienceContains(claims.aud, registeredClientId))
    requireValidIssuedAtAndExpiry(claims.iat, claims.exp)
    require(claims.events contains backchannelLogoutEvent)
    require(claims.nonce is absent)
    require(claims.sub exists OR claims.sid exists)

    if replayStore.consumeOnce(claims.iss, claims.jti) == false:
        return safeDuplicateAcknowledgement()

    sessions = sessionStore.findByIssuerAndSessionOrSubject(
        issuer = claims.iss,
        sid = claims.sid,
        sub = claims.sub
    )

    for each session in sessions:
        sessionStore.invalidate(session.id)
        revokeAssociatedRefreshGrantIfSupported(session)

    audit("backchannel_logout_processed", claims.jti, sessions.count)
    return success()
~~~

The pseudocode only illustrates the sequence of responsibilities. Production implementations must use vetted OIDC/JWT/XML libraries, validate the full profile, and handle concurrency, database transactions, queues, retries, and session mapping.

Never delete sessions before verifying the token. If revoking refresh tokens or writing audits fails, use retry/compensation policies and never report success beyond the achieved state.

## 16. Testing Logout Notifications

| Test Case | Expected Result |
| --- | --- |
| Local logout at RP | Local session invalidated |
| RP-initiated logout | RP terminates local session and calls end-session per config |
| Logout Token with valid signature | RP locates exact session and processes |
| Wrong issuer | Rejected, no session deleted |
| Wrong audience | Rejected |
| Expired token or anomalous `iat` | Rejected per clock policy |
| Missing logout event claim | Rejected |
| `nonce` present in Logout Token | Rejected per specification |
| Neither `sub` nor `sid` present | Rejected per specification |
| Already-processed `jti` | No duplicate side effects |
| Two concurrent notifications | Atomic replay handling, no duplicate processing |
| `sid` matches one session | Only corresponding session terminated |
| `sub`-only notification | Scope handled per policy and protocol |
| Different issuer with identical `sub` | Does not delete sessions of another issuer |
| RP temporarily offline | Delivery retried or queued per policy |
| Front-channel iframe without cookie | Does not assume server-side session ended |
| Refresh token revoked | Cannot refresh per AS state |
| Unexpired JWT access token after logout | RS handles per revocation/expiry policy |
| SAML `LogoutRequest` invalid signature | SP rejects |
| SAML `SessionIndex` mismatch | Does not delete other sessions |
| Browser back button after logout | Does not show cached sensitive data per policy |
| User-facing alert | Contains no tokens, cookies, or session IDs |

### 16.1. Testing Multiple Applications and Devices

Build a test matrix with at least two RPs and two sessions/devices for the same subject. Verify:
- Does logout at RP A end only session A or also invoke IdP logout per policy?
- Does logout at the IdP reach both RP A and B?
- Does logout by `sid` preserve other sessions of the same subject if required by protocol/policy?
- Does logout by `sub` process the right subject scope?
- Can a revoked session be recreated using an old refresh token?
- Does an old browser still show data from cache or back-forward navigation?

Do not test only the final redirect. Verify the server-side session store, refresh token state, and API access after logout.

## 17. Review Checklist

| Question | Sign of Good Design |
| --- | --- |
| Is logout scope defined? | Local, RP, IdP, session, or subject clearly specified |
| Are front-channel and back-channel distinguished? | Channel chosen by reliability and capability |
| Is the Logout Token verified? | Signature, `iss`, `aud`, `exp`, `iat`, `events`, and `jti` |
| Are `sub`/`sid` mapped accurately? | Issuer-bound session mapping |
| Is replay protection present? | Atomic consumption and appropriate TTL |
| Is handling idempotent? | Duplicate notifications create no side effects |
| Are retries/delivery monitoring present? | Timeouts, backoff, queues, and alerts |
| Is the local session truly invalidated? | Store/cache/API enforcement updated |
| Are refresh tokens/grants handled? | Revoked per policy, not assumed auto-revoked |
| Are unexpired JWT access tokens handled? | Short lifetime, introspection, or revocation strategy |
| Is SAML SLO verified? | Signature, issuer, destination, `NameID`/`SessionIndex` |
| Is browser privacy accounted for? | Front-channel is not the sole mechanism |
| Is the endpoint DoS-resistant? | Authenticated before deletion, size/rate limits |
| Are user alerts safe? | Verified channel, minimal content |
| Are audits sufficient without leaking secrets? | Event ID/reason codes, no raw tokens logged |
| Tested across multiple RPs/devices? | Session scope and propagation verified |

### Self-Check Scenarios

**Scenario 1:** User logs out at the IdP. Can we assume local sessions at all RPs terminated immediately?

**Answer:** No. RPs must receive and process the notification or use another synchronization mechanism. Delivery may be delayed or fail.

**Scenario 2:** An RP receives a Logout Token with a valid signature, but the audience is a different client. Should it delete the session?

**Answer:** No. Audience must contain the receiving client/RP. A token meant for another client must not end sessions at the current RP.

**Scenario 3:** A Logout Token has `sid`. Should the RP delete every session sharing the same email?

**Answer:** No. `sid` identifies an IdP session; `issuer + sid` must map to the exact local session. Email is not a trustworthy session key.

**Scenario 4:** Back-channel logout deleted the session, but a JWT access token is still unexpired and the API only checks signature/`exp`. Can the API still accept the token?

**Answer:** Potentially yes. Revocation/introspection, a denylist, or short access token lifetimes are needed if early revocation is required.

**Scenario 5:** The browser blocked third-party cookies so a front-channel iframe could not locate the session cookie. Can logout be considered complete?

**Answer:** No. A server-side mechanism such as back-channel or appropriate session expiry/revocation is needed.

**Scenario 6:** The IdP sent the same logout event three times due to retries. Should the RP delete the session three times and return errors on the second and third attempts?

**Answer:** Processing should be idempotent. An already-verified and processed event can be safely acknowledged without repeating side effects.

## 18. Key Takeaways

**Logout notification is the mechanism for transmitting session termination requests between an IdP and mutually trusting applications.** Front-channel uses the browser and can be disrupted by cookie/privacy policies; back-channel sends directly to the backend and is typically better suited for server-side session invalidation. OIDC uses signed Logout Tokens with issuer, audience, timestamps, events, and subject/session identifiers; SAML uses `LogoutRequest`/`LogoutResponse` per the SLO profile.

RPs must verify messages before acting, map `issuer + sid/sub` accurately, prevent replay, handle idempotently, and update the session store. Logout notifications do not automatically revoke all access tokens, do not replace authorization, and do not guarantee all devices are logged out immediately. A complete design combines session invalidation, a token revocation strategy, retries, auditing, browser behavior handling, and multi-RP/multi-device testing.
