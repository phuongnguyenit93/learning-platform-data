# Local, Provider, and Back-Channel Logout

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, we distinguish OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, and study authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, and revocation across web, mobile, and service applications. This lesson focuses on testing logout across three scopes: ending the session at the relying party (RP), signing out at the OpenID Provider (OP/identity provider), and receiving Back-Channel Logout notifications from the OP.

These principles apply across all languages, frameworks, and providers. Logout is a multi-component session management workflow; simply clearing a browser cookie does not automatically end sessions at the OP, other RPs, or revoke all issued tokens.

## Distinguishing Logout Scopes

In an OIDC system, a user can hold multiple concurrent sessions: a session at the RP, an SSO session at the OP, and sessions across other applications using the same OP. You must specify which logout operation is being performed.

| Scope | Affected Components | What Must Not Be Assumed |
|---|---|---|
| Local RP logout | Session and cookies of the current application; may clear local tokens and revoke refresh tokens per policy. | Does not automatically end the OP SSO session or sessions at other RPs. |
| RP-Initiated Logout / provider logout | RP redirects the user to the OP to end the provider session per OP capabilities. | Does not guarantee all other RPs immediately end sessions unless corresponding notification and handling exist. |
| Back-Channel Logout | OP sends a server-to-server notification to the RP's endpoint so the RP invalidates designated sessions. | Does not require an open browser, yet requires proper handling of tokens, sessions, and delivery failures. |

Front-Channel Logout is a mechanism where the OP notifies RPs via the browser, usually through iframes or redirects. It can supplement the logout experience but depends on browsers and cookies; anti-tracking policies, blocked third-party cookies, or closed tabs can affect delivery. This lesson focuses on local, provider, and back-channel logout; when a system includes front-channel logout, test it separately and never treat it as a substitute for verifying server-to-server notifications.

## Session Model to Test

Suppose a user logs into application A via an OP. Application A creates a local session and stores bindings to the subject and session identifier from the ID token if present. The user may also sign into application B via the same OP.

```mermaid
flowchart TD
    U[User and browser] --> RP1[RP A: application A session]
    U --> OP[OP / Identity Provider: SSO session]
    OP --> RP2[RP B: application B session]
    OP -->|Back-channel Logout Token| RP1
    OP -->|Back-channel Logout Token| RP2
```

Logging out at RP A may clear only session A. When RP A initiates provider logout, the OP can end the SSO session. If the OP supports Back-Channel Logout and RPs have registered endpoints, the OP can send a Logout Token so each RP finds and invalidates related sessions.

Each RP needs a way to link local sessions to the verified OIDC identity. Typically it stores issuer (`iss`), subject (`sub`), and session ID (`sid`) if provided by the OP. Never use `sub` alone as a global identifier across issuers. `sid` identifies the OP session within the issuer/client scope per spec; store that binding accurately when creating the session.

## 1. Local RP Logout

Local logout is the operation where an application ends its own session. This is baseline behavior an RP must perform even when the OP does not support federated logout.

### Local Logout Workflow

1. Receive the logout request from the current session; for state-changing requests, enforce CSRF protection per cookie/session architecture.
2. Invalidate the server-side session so the old session ID is no longer accepted.
3. Clear the browser session cookie using a cookie with matching name, `Path`, and `Domain`; preserve appropriate `Secure`, `HttpOnly`, and `SameSite` attributes per design.
4. Clear locally stored tokens and authentication data within the application's scope, including access tokens, refresh tokens, ID tokens, and sensitive caches if held by the app.
5. If policy requires, send the refresh token to the authorization server's revocation endpoint per RFC 7009; never log tokens.
6. Redirect the user to a predefined page and display a clear logged-out state.

For apps using a BFF, the backend must destroy the server-side session and clear the browser session cookie. For SPAs holding tokens in memory, the app must clear token state and caches; however, clearing one tab does not revoke copies already exfiltrated or held by another process.

### Points to Verify

- Old session IDs are rejected even if the browser resends the old cookie.
- Cookies are cleared with matching attributes/path/domain; cookies with another `Path` can otherwise persist.
- Refresh tokens are handled per policy; errors from the revocation endpoint do not leave the RP session active.
- The post-logout page does not auto-login again from a leftover RP session or stale token cache.
- Back button, other tabs, and in-flight requests cannot restore an ended session.
- One RP logout does not accidentally wipe sessions for another tenant or account in the same browser.

Local logout should end the RP session first before performing network operations such as revoking refresh tokens. If the authorization server is unavailable, the app must keep the local logged-out state and queue/retry revocation per policy.

## 2. Provider Logout via RP-Initiated Logout

OIDC RP-Initiated Logout lets an RP ask the OP to sign out the user. The RP typically directs the browser to the `end_session_endpoint` published in OpenID Provider Configuration.

Common parameters:

| Parameter | Role |
|---|---|
| `id_token_hint` | Previously issued ID token helping the OP identify the session/user and RP. Sensitive data; never log it. |
| `post_logout_redirect_uri` | URI the OP may redirect the browser back to after logout; must be pre-registered per OP policy. |
| `state` | Value generated by the RP to bind the post-logout response to the pending logout transaction. |
| `client_id` | May be used in certain cases per spec/implementation, such as identifying the client without `id_token_hint`. |
| `logout_hint` | User identity hint for the OP if supported; does not replace session verification or `id_token_hint`. |

Illustrative example:

```http
GET /logout?
  id_token_hint=<previous-id-token>&
  post_logout_redirect_uri=https%3A%2F%2Fapp.example.test%2Fsigned-out&
  state=<random-logout-state>
```

The `/logout` path is an example only; the RP must obtain `end_session_endpoint` from trusted OP metadata. Exact parameters and requirements depend on the OIDC RP-Initiated Logout spec and OP capabilities.

### Testing Workflow for Provider Logout

1. RP terminates or marks the local session per policy before redirecting, so the user is no longer treated as signed into the RP if the OP errors.
2. RP generates a random `state` and stores a temporary logout transaction bound to the current session/browser.
3. RP sends the browser to the right OP's `end_session_endpoint`, including `id_token_hint` and registered `post_logout_redirect_uri` when appropriate.
4. OP processes the provider session and may prompt for confirmation or apply its own policies.
5. If the OP redirects the browser back to the RP, the RP checks `state` against the pending transaction before displaying the outcome.
6. RP deletes the temporary logout transaction and never recreates a session just because the browser returned to the callback.

Never accept arbitrary `post_logout_redirect_uri` values from a user request query string. Use only pre-registered URIs matched per OP policy. If the OP does not redirect back or the user closes the tab, the local RP must remain logged out.

### Provider Logout Does Not Mean Every App Logs Out

The OP can end the user's SSO session, yet each RP holds its own session. Other RPs end sessions only if the OP and RPs configure a logout notification mechanism such as Back-Channel Logout or Front-Channel Logout. An RP must not infer that all sessions were destroyed merely because the browser returned from `end_session_endpoint`.

Multi-RP testing must verify:

- The OP session ended per published behavior.
- The local session at the initiating RP ended.
- Other RPs end sessions only upon receiving and successfully verifying a supported logout notification.
- If the OP does not support back-channel logout, the app does not claim all RPs are logged out.
- Visiting another RP again may require re-authentication once the SSO session ends, though exact behavior depends on cookies and OP policy.

## 3. Back-Channel Logout

Back-Channel Logout allows the OP to send notifications directly to an RP endpoint over server-to-server HTTP. The browser does not need to be open or participate in delivering this notification. The notification is wrapped in a Logout Token, which is a JWT signed by the OP.

The RP must register a `backchannel_logout_uri` and verify the Logout Token before ending sessions. Never process a request solely because it hits an endpoint named logout; the request must carry a valid token from a trusted issuer intended for the right client.

### Logout Token and Critical Claims

A Logout Token follows OIDC Back-Channel Logout. Components to verify include:

| Component | Validation Rule |
|---|---|
| JOSE header `typ` | Must be `logout+jwt` per the Back-Channel Logout spec. |
| Signature and algorithm | Signature must be valid under a trusted issuer key; algorithm must be in the allowlist. |
| `iss` | Must match the exact configured OP issuer. |
| `aud` | Must contain the receiving RP's client ID. |
| `iat` | Issuance time; enforce a reasonable time window per clock policy. |
| `jti` | Unique identifier of the Logout Token; used to detect replay. |
| `events` | Must contain event `http://schemas.openid.net/event/backchannel-logout` with an empty object value per spec. |
| `sub` and/or `sid` | At least one must be present to identify the session or subject to log out. |
| `nonce` | Must NOT be present in a Logout Token. If present, reject the token. |

A Logout Token is a specialized JWT for logout events, not an ID token and not an access token. Never use this token to call APIs or sign in users. Never skip `aud` validation merely because the signature is valid.

### Semantics of `sid` and `sub`

- If `sid` is present, the RP locates the OP session matching that issuer, client, and session ID and invalidates the linked local sessions.
- If only `sub` is present, the notification applies to RP sessions associated with that subject per spec rules.
- If both `sub` and `sid` are present, the RP can verify consistency and identify the subject's exact session.

Never wipe all sessions of a user when only one `sid` is logged out if other sessions remain active. Conversely, when a token carries only `sub`, do not treat it as a single tab if the spec requires logging out all sessions for that subject at the RP. Store session bindings with `(iss, client_id, sid)` and `(iss, sub)` as needed to apply the exact scope.

### Back-Channel Logout Flow

```mermaid
sequenceDiagram
    participant U as User browser
    participant OP as OpenID Provider
    participant RP1 as RP A
    participant RP2 as RP B
    U->>OP: RP-Initiated Logout
    OP->>OP: End provider session per policy
    OP->>RP1: POST signed Logout Token
    OP->>RP2: POST signed Logout Token
    RP1->>RP1: Verify token, resolve session by sid/sub
    RP2->>RP2: Verify token, resolve session by sid/sub
    RP1-->>OP: HTTP response
    RP2-->>OP: HTTP response
    OP-->>U: Redirect to post_logout_redirect_uri (if supported)
```

Notification ordering relative to the redirect depends on the OP implementation. RPs must handle back-channel notifications independently of whether the browser returns.

### Endpoint Receiving Logout Tokens

The OP typically sends the Logout Token in the body of an HTTP POST to `backchannel_logout_uri` in the spec-defined form format. The endpoint must:

- Accept HTTPS only in production.
- Limit request size and validate content type.
- Parse JWTs with a standard library; never write custom parsers or verification algorithms.
- Fetch keys from the configured issuer's JWKS; never load keys from URLs inside token headers.
- Verify `typ`, signature, `iss`, `aud`, `iat`, `jti`, `events`, `sub`/`sid`, and the absence of `nonce`.
- Check replay by storing processed `jti` values for an appropriate window.
- Invalidate matching sessions only after verification succeeds.
- Handle duplicate deliveries safely: receiving the same Logout Token again must not fail or reopen sessions.

The back-channel endpoint is a security interface between the OP and RP. Network controls, rate limiting, and transport-layer authentication may be added where supported by the provider, yet these do not replace verifying the Logout Token.

## Distinguishing Logout from Token Revocation

Logout and revocation are related yet serve different purposes:

| Action | Primary Effect | Limitations |
|---|---|---|
| Local logout | Invalidates the RP session and clears local state. | Does not automatically revoke tokens at the authorization server or end the SSO session. |
| RP-Initiated Logout | Asks the OP to end the provider session. | Does not automatically clear all RP sessions unless logout notifications are configured. |
| Back-Channel Logout | Notifies RPs to invalidate sessions linked to the subject/session. | Does not necessarily revoke access tokens or refresh tokens at the authorization server. |
| Token Revocation (RFC 7009) | Asks the authorization server to revoke tokens. | Self-contained JWT access tokens may remain accepted until `exp` unless resource servers check extra state. |

During logout, an RP may need to end its session and request refresh token revocation. If access tokens are self-contained JWTs, know how resource servers handle revocation state. Never claim "all tokens have been revoked" merely because the browser redirected to the logged-out page.

## Testing Real-World Scenarios

### Local Logout Test Suite

| Scenario | Expected Result |
|---|---|
| Logout from a valid session | Server-side session is invalidated; cookie is cleared. |
| Replay old cookie/session ID | Request is rejected and no new session is created. |
| Logout when OP is unreachable | RP still ends local session; revocation may retry per policy. |
| Multiple tabs open on the same RP | Other tabs cannot keep using the invalidated session once the server confirms logout. |
| Cookies with different Paths/Domains | Scoped session cookie is cleared; no duplicate cookies remain reusable. |
| User navigates back via Back button | Sensitive content is not served from cache in a way that exposes the ended session; APIs require re-authentication. |

### RP-Initiated Logout Test Suite

| Scenario | Expected Result |
|---|---|
| `end_session_endpoint` resolved from trusted OP metadata | Browser is redirected to the right OP. |
| Valid `id_token_hint` | OP identifies client/session per policy. |
| Registered `post_logout_redirect_uri` | OP redirects only to permitted URIs. |
| Arbitrary or wrong `post_logout_redirect_uri` | OP rejects or refuses to redirect to that URI. |
| Returned `state` mismatches | RP rejects outcome as a valid logout transaction. |
| User closes browser before OP completes | Local RP session is already ended. |
| OP ends SSO without sending notifications | Other RPs are not assumed logged out; behavior is documented per config. |

### Back-Channel Logout Test Suite

| Scenario | Expected Result |
|---|---|
| Logout Token has valid signature, right issuer/audience, and valid event | RP resolves sessions by `sid`/`sub` and invalidates the exact scope. |
| Invalid signature or `kid` absent from trusted JWKS | Notification rejected, sessions unchanged. |
| `iss` mismatch | Token rejected. |
| `aud` does not contain RP client ID | Token rejected. |
| Missing `events` or wrong event URI | Token rejected. |
| `nonce` present | Token rejected per spec. |
| Both `sub` and `sid` missing | Token rejected. |
| `iat` too old or outside allowed time window | Rejected per anti-replay/time policy. |
| Already processed `jti` | Not reprocessed; return appropriate response and keep operation idempotent. |
| `sid` matches one session among many for the same subject | Invalidate only the designated session. |
| Only `sub` present | Invalidate sessions of that subject at the RP per spec scope. |
| Session already logged out previously | Succeed idempotently; do not error in a way that causes infinite OP retries. |
| RP receives notification while session store temporarily fails | Do not ack completion if persistence is unassured; use retries/queues per design. |

## Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Clearing only browser cookies | Server-side session may remain active. | Invalidate session server-side and clear cookies. |
| Assuming local logout logs out of the OP | SSO session may remain active. | Use RP-Initiated Logout when the provider session must end. |
| Assuming provider logout ends all RP sessions automatically | Other RPs may keep local sessions. | Configure Back-Channel Logout or a supported notification mechanism. |
| Trusting back-channel requests without verifying the JWT | Attackers can send forged logouts to force-logout users. | Fully verify Logout Tokens before invalidating sessions. |
| Skipping audience validation | Logout Tokens for another client can affect the current RP. | Require `aud` to contain the exact client ID. |
| Using bare `sub` across multiple issuers | May log out the wrong account sharing a subject value. | Namespace by issuer and client; use `sid` when available. |
| Not preventing `jti` replay | Old notifications can be replayed. | Store processed `jti` values for a suitable window and handle idempotently. |
| Failing to handle retries or session-store failures | OP may not know the RP received but failed to process. | Design acknowledgments, retries, and durable handling per OP contract. |
| Treating token revocation as logout | RP or OP sessions may still remain active. | Coordinate local sessions, provider sessions, and token revocation separately. |
| Logging `id_token_hint` or Logout Tokens | Authentication data and session details leak. | Redact tokens; log only issuer/client/correlation ID/`jti` per policy. |

## Pre-Release Testing Checklist

- [ ] Clearly define scopes for local logout, provider logout, and back-channel logout.
- [ ] Local logout invalidates server-side sessions, clears properly scoped cookies, and wipes token caches.
- [ ] Refresh tokens are handled via the revocation endpoint if policy requires; ending the local session never depends on network success.
- [ ] `end_session_endpoint` is obtained from trusted OP metadata.
- [ ] `id_token_hint` is treated as sensitive data and never logged.
- [ ] `post_logout_redirect_uri` uses registered URIs only; never accepts arbitrary URLs.
- [ ] Logout `state` is freshly generated, stored per transaction, and verified on callback.
- [ ] Back-channel endpoint verifies `typ=logout+jwt`, signature, issuer, audience, timestamps, `jti`, event, and `sub`/`sid`.
- [ ] Logout Token omits `nonce`; `jti` is replay-protected.
- [ ] Sessions bind to issuer, subject, and `sid`; single-session vs. all-subject-sessions scope is handled accurately.
- [ ] Back-channel logout safely handles duplicates, session-store errors, timeouts, and retries.
- [ ] Test multiple RPs sharing an OP and confirm only the right sessions end.
- [ ] Logs contain no ID tokens, access tokens, refresh tokens, Logout Tokens, or session cookies.
- [ ] Document limitations of the OP and any RPs that do not support federated logout.

Reliable logout requires coordinating state across the RP, OP, and participating applications. Testing must prove local sessions are invalidated, provider logout requests are handled properly, and each Back-Channel Logout Token impacts only sessions belonging to the matching issuer/client/subject/session after thorough verification.
