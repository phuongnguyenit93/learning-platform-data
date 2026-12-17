# Front-Channel Logout and Browser Limitations

OpenID Connect (OIDC) can log a user out of multiple applications sharing a single OpenID Provider (OP). With **Front-Channel Logout**, the OP notifies each Relying Party (RP) through the user's browser, typically by loading an RP logout URL inside an iframe on the OP's logout page. The RP receives the notification and terminates the corresponding application session.

This mechanism is useful when a user logs out at the OP and applications need to be notified within the same browser flow. However, because notifications travel through the browser context, they are affected by cookie policies, third-party storage restrictions, iframe policies, extensions, and browser-specific behaviors. Therefore, Front-Channel Logout is a logout coordination mechanism with limitations; it should not be treated as guaranteed proof that all sessions and all tokens have been revoked.

## 1. What Problem Does Front-Channel Logout Solve?

A user may sign in once at the OP and open multiple RPs, such as an HR portal, a reporting app, and a document management system. Each RP typically creates its own local session. When the user logs out of the OP, RP sessions do not disappear automatically unless the RPs receive a notification or check session status with the OP.

Front-Channel Logout allows the OP to send notifications to RPs via the browser. The OP can render a logout page and load the RPs' logout URIs in iframes. When the request reaches an RP, the RP locates the related OIDC session and invalidates the corresponding application session.

Example:

1. Alice logs in at the OP and opens RP-A and RP-B.
2. Each RP creates a local session and stores the link to the OP session.
3. Alice chooses to log out at the OP.
4. The OP terminates the OP session according to its policy.
5. The OP's logout page loads the front-channel logout URIs of RP-A and RP-B in iframes.
6. Each RP receives the request, identifies the related session, and invalidates its local session.

~~~text
                 Alice's Browser
                         |
                         v
                   OP logout page
                    /          \
             iframe RP-A     iframe RP-B
                 |               |
                 v               v
          RP-A logout URI   RP-B logout URI
                 |               |
          Clear session A   Clear session B
~~~

The notification occurs in the browser context, not as a direct server-to-server call from the OP to the RP. This defines both the advantages and limitations of the mechanism.

## 2. Front-Channel Logout in OIDC

OIDC Front-Channel Logout 1.0 uses metadata for the OP and RP to declare support capabilities. Common fields include:

| Metadata | Declaring Party | Meaning |
|---|---|---|
| `frontchannel_logout_uri` | RP | URL at the RP that the OP loads in the browser context to notify logout. |
| `frontchannel_logout_session_required` | RP | Indicates whether the RP requires the OP to send `iss` and `sid` in the logout request. Defaults to `false`. |
| `frontchannel_logout_supported` | OP | Indicates whether the OP supports Front-Channel Logout. |
| `frontchannel_logout_session_supported` | OP | Indicates whether the OP supports sending session info (`iss` and `sid`) in Front-Channel Logout. |

If the RP sets `frontchannel_logout_session_required` to `true`, the OP must send the `iss` and `sid` parameters in the request to `frontchannel_logout_uri`. If the RP does not require session info, the OP may or may not send those parameters depending on its implementation capabilities.

Example request the browser might send to the RP:

~~~http
GET /oidc/frontchannel-logout?iss=https%3A%2F%2Fid.example.net&sid=sid-7f2a HTTP/1.1
Host: app.example.com
~~~

`iss` is the OP's issuer identifier; `sid` is the OP session identifier. These two values help the RP find the right related session. They are not access tokens, ID tokens, or cryptographic proof that the request was definitely sent by the OP.

The RP must register the exact logout URI and bind the issuer to the configured OP. Do not build the logout URI from arbitrary request data, do not allow arbitrary redirects, and do not treat query parameters as authentication credentials.

## 3. Distinguishing OP Session, RP Session, `sid`, and `sub`

To process logout with the right scope, the RP must distinguish these identifiers:

| Component | Meaning | Used During Logout |
|---|---|---|
| OP session | Login session managed by the OP. | OP terminates the centralized login session. |
| RP session | Local session of an application. | RP invalidates the cookie/session and corresponding server-side data. |
| `sid` | OP session identifier in OIDC Session Management/Logout. | Links an OP session with the RP sessions created from that session. |
| `sub` | Subject identifier within an issuer. | Identifies the user; does not by itself distinguish different login sessions. |
| RP session ID | Internal session identifier of the RP. | Must not be confused with `sid`; the two values have different scopes and lifecycles. |

The RP should store the relationship between `issuer`, `sid`, `subject`, and the internal session ID. A lookup key typically takes the form:

~~~text
(issuer, sid) -> list of RP session IDs
~~~

When receiving a logout request with `iss` and `sid`, the RP locates the sessions bound to that exact pair and invalidates them. Do not use `sid` as an RP cookie or bearer credential. Do not assume `sid` is unique across all issuers.

`sub` is usually stable within an issuer, but one user may have multiple OP sessions. If the RP relies solely on `sub` to delete all sessions, logging out one session could log out other sessions the user intended to keep. Policy may intentionally choose to log out all sessions of a subject, but this must be recognized as a broader choice than logging out by `sid`.

## 4. Front-Channel Logout Executed via Iframe

In the common model, the OP creates an iframe for each RP with a registered `frontchannel_logout_uri`. The browser loads each RP's URL while the OP logout page remains open. The request is typically a top-level resource load inside the iframe sent to the RP's origin.

The RP must have an endpoint suited for this invocation pattern:

- Can receive requests inside an iframe without requiring user interaction.
- Identifies the issuer/session per agreed metadata and parameters.
- Invalidates the corresponding server-side session.
- Prevents old cookies/sessions from being used to access resources.
- Returns a small response without sensitive data and without redirecting to a login-required page.
- Does not require cross-origin JavaScript operations for the OP to read iframe contents; the OP only needs to load the URL.

Front-channel logout is not a CORS request. Navigating an iframe to the RP's URL does not require the RP to open CORS for the OP. Instead, frame, cookie, and storage policies are what must be configured properly.

## 5. Limitations Due to Third-Party Cookies

When the OP embeds the RP in an iframe, the RP is typically loaded in a third-party context. Browsers may restrict or block the RP's cookies and storage in this context to protect privacy.

This directly affects logout:

- The RP's session cookie may not be sent with the iframe request.
- The browser may restrict setting or deleting cookies in a third-party context.
- Local storage, IndexedDB, or storage APIs may be partitioned or inaccessible compared to when the RP is a top-level site.
- Tracking prevention, private browsing mode, extensions, or enterprise policies may block certain requests or storage access.

The `SameSite` attribute also has an impact:

| Cookie Configuration | Related Behavior |
|---|---|
| `SameSite=Strict` | Cookie is generally not sent in cross-site iframes. |
| `SameSite=Lax` | Cookie is generally not sent in cross-site iframes; `Lax` mainly supports certain top-level safe navigations. |
| `SameSite=None; Secure` | Allows the cookie to be sent in cross-site contexts per cookie rules, but browsers may still block third-party cookies via their own policies. |

Therefore, changing cookies to `SameSite=None; Secure` does not guarantee Front-Channel Logout works across all browsers. Cookie partitioning may also cause cookies inside an iframe under a top-level OP to differ from first-party cookies the RP uses when the user opens the app directly.

Do not relax cookie policies across the entire application just to make front-channel logout work. To support a wide range of browsers, the RP should have a session identification mechanism that does not depend entirely on cookies sent inside an iframe.

## 6. Using `sid` to End Sessions When Cookies Are Absent

One benefit of `sid` is that the RP can locate the server-side session even when the browser does not send the RP session cookie in the iframe. When creating a login session, the RP stores the mapping of `(iss, sid)` to the internal session ID. When a logout request arrives with the right issuer and `sid`, the RP locates the corresponding sessions and invalidates them.

Workflow:

1. During OIDC login, the RP verifies the ID token per standard procedure.
2. The RP reads `iss`, `sub`, and `sid` if the issuer provides `sid`.
3. The RP creates a new internal session and stores the mapping to `(iss, sid)`.
4. When a front-channel logout request arrives, the RP verifies that the issuer belongs to a configured OP.
5. The RP looks up the mapping by `(iss, sid)` and invalidates the corresponding server-side sessions.
6. The RP marks the internal session ID as invalid, even if the browser still retains the old cookie.

Example mapping:

~~~text
issuer = https://id.example.net
sid    = op-session-7f2a
sub    = user-42

RP session:
  rp-session-A -> (issuer, sid)
  rp-session-B -> (issuer, sid)
~~~

When logging out by `sid`, the RP can invalidate both RP sessions if they are bound to the same OP session. If `sid` is absent, the RP needs another predefined policy—such as invalidating the subject's sessions at the RP scoped by issuer—rather than inferring from missing or invalid query parameters.

Mappings must be removed or updated when sessions expire, log out locally, or rotate. Mappings must be handled in a consistent server-side data store; deleting cookies in the browser alone is insufficient if the old session ID remains valid on the backend.

## 7. Limitations of Deleting Cookies in an Iframe

Even when the RP receives the iframe request, the browser may not allow the endpoint to delete first-party cookies the way the RP expects. As a result, the browser keeps the old cookie while the server-side session has already been invalidated.

This is not necessarily a security vulnerability if the RP validates session state on the server: the old cookie becomes merely an invalid identifier. However, it can cause a confusing experience if the user reopens the RP and the browser continues sending the old cookie.

The RP should:

- Invalidate the server-side session before or concurrently with sending an expired `Set-Cookie`.
- When the old cookie returns, reject the session and issue a new session only after the user re-authenticates.
- Never reuse old session IDs.
- Never rely on local storage or JavaScript inside the iframe to guarantee logout.
- Have a cookie cleanup flow when the user next opens the RP in a top-level context.

Cookies of an RP on another origin cannot be deleted via JavaScript running on the OP. Each RP can only manage cookies and sessions belonging to its own origin within the limits allowed by the browser.

## 8. CSP, `X-Frame-Options`, and Iframe Embedding Permissions

Front-channel logout requires the browser to load the RP's logout URI inside an iframe. If the RP returns `X-Frame-Options: DENY` or a CSP `frame-ancestors` directive that disallows the OP, the browser will block embedding and the endpoint will not execute in the iframe.

The RP can configure `Content-Security-Policy` `frame-ancestors` to permit only trusted OPs to embed the logout endpoint. The OP also needs an appropriate `frame-src` configuration so its logout page can load registered RP logout URIs.

Configuration principles:

- Allow only the configured OP origin in `frame-ancestors`.
- Do not open iframes to all origins with wildcards without an explicit reason.
- Maintain clickjacking protections on normal application pages; only relax the policy on the logout endpoint that needs to be embedded.
- Check `X-Frame-Options` header compatibility with CSP and target browsers.
- Do not use `frame-ancestors` as a substitute for backend issuer/session verification.

Illustrative policy example for the logout endpoint:

~~~http
Content-Security-Policy: frame-ancestors https://id.example.net
Cache-Control: no-store
Pragma: no-cache
~~~

This is a configuration example; replace the origin with the actual OP and review the overall policy. Do not disable CSP or `X-Frame-Options` across the entire application just to support one endpoint.

## 9. Front-Channel Logout Is Not Token Revocation

Browser session logout and OAuth token revocation are two different actions.

| Action | Primary Effect | Not Automatically Guaranteed |
|---|---|---|
| Ending OP session | User no longer has a login session at the OP per OP state. | That all RP sessions or issued tokens are invalidated. |
| Front-Channel Logout | Notifies via browser for RPs to end related local sessions. | That the iframe request always reaches the RP or all API tokens are revoked. |
| RP local logout | Clears the session of a single application. | That the OP session or sessions at other RPs have ended. |
| Token revocation | Requests the AS to revoke tokens/grants per supported mechanisms. | That offline JWTs are immediately rejected by all RSs if RSs do not check state. |
| Back-Channel Logout | OP sends a logout token directly to the RP backend. | Automatically revoking all access tokens or downloaded data. |

Front-channel logout is typically intended to terminate RP sessions. If the application needs to stop APIs from continuing to accept access tokens, it must combine token revocation, introspection, denylists, invalidation events, or short access token lifetimes by design.

Do not delete a refresh token in the browser and assume the token has been revoked at the AS. When refresh token revocation is needed, the client or administrative system must use the appropriate revocation mechanism.

## 10. Comparing Front-Channel and Back-Channel Logout

Back-Channel Logout uses a server-to-server channel. The OP sends a Logout Token to the RP's back-channel logout URI; the RP verifies the token and ends the corresponding session without browser involvement.

| Criterion | Front-Channel Logout | Back-Channel Logout |
|---|---|---|
| Transport channel | Browser, typically via iframe. | Server-to-server HTTP request. |
| Browser dependency | Yes. | Does not depend on an open browser. |
| RP cookie | May be restricted by third-party cookie policies. | Does not need browser cookies to locate sessions if the RP stores mappings. |
| Message proof | Browser request with `iss`/`sid` info per front-channel profile. | Signed Logout Token, verified by the RP per OIDC Back-Channel Logout. |
| Reliability when browser blocks iframes | May fail or not complete. | Less affected by cookie and iframe restrictions. |
| Suitable use case | Synchronizing logout via browser, supporting RPs requiring front-channel behavior. | Systems requiring more reliable backend logout notifications. |

If logout must be ensured across server-side systems, Back-Channel Logout is usually more suitable because it does not rely on third-party cookies. Both mechanisms can be supported concurrently to improve compatibility.

## 11. Protecting the Front-Channel Logout Endpoint

A front-channel logout request does not carry a signed Logout Token like back-channel does. Therefore, the RP should not treat an arbitrary GET request with `iss` and `sid` as strong cryptographic proof for performing other sensitive actions.

Principles:

- Accept only configured issuers and match them exactly.
- Look up sessions only within that issuer's namespace.
- Never use `iss` to dynamically fetch metadata or call arbitrary endpoints based on the request.
- Never allow `sid` or `sub` to drive unsafe dynamic queries.
- Never perform account modifications, data deletions, or credential revocations beyond session logout scope.
- Accept that logout notifications might be forged to trigger unintended logouts; limit the consequence to terminating the session.
- Do not reveal via the response whether a specific `sid` currently exists or which user it belongs to.
- Use `Cache-Control: no-store` to prevent caching of logout responses.

A forged request can cause a forced logout if the RP has no way to authenticate the notification source. This is usually an availability/UX risk rather than unauthorized access; however, the logout endpoint must never become an arbitrary administrative API. For strong verification and high reliability, use Back-Channel Logout and verify Logout Tokens.

### Do Not Turn Logout into an Open Redirect

The front-channel logout endpoint should not accept an arbitrary `return_url` and redirect the browser to that destination. If redirection is needed, use only internal URLs or a registered and validated allowlist of destinations. Responses inside an iframe should be minimal and need not navigate the user away.

## 12. Multiple OPs and Multiple Sessions

An RP may trust multiple OPs or allow users to sign in with multiple accounts. In that case, `sid` is only meaningful within the scope of the issuer that created it. The RP must use the `(iss, sid)` pair as the correlation key, never `sid` alone.

Example:

| Issuer | `sid` | Subject | RP session |
|---|---|---|---|
| https://id-a.example.net | s-123 | alice-a | rp-1 |
| https://id-b.example.net | s-123 | alice-b | rp-2 |

Two OPs may emit the same `sid` string, yet those are two distinct sessions. A logout from issuer A must not terminate issuer B's session just because the `sid` strings collide.

If a subject has multiple RP sessions from the same OP session, policy must define whether to end all sessions linked to `sid` or only one local session. Normally, front-channel logout aims to terminate all RP sessions associated with the notified OP session. Other independent sessions must be preserved per policy.

## 13. Handling Unreachable Front-Channel Requests

The OP can load multiple iframes, but browsers, networks, extensions, or policies may block some requests. The OP also cannot always determine whether the RP processed logout successfully merely from iframe creation.

RPs and OPs should design for tolerance of missed notifications:

- RPs enforce finite session lifetimes and require re-authentication upon expiration.
- RPs never keep sessions alive indefinitely just because a logout notification has not arrived.
- Sensitive operations can check account/session status against an authoritative source.
- When Back-Channel Logout is available, use it as the primary server-side channel for session invalidation.
- Maintain separate mechanisms for terminating local sessions and revoking tokens.
- Do not show users a "logged out everywhere" message if the system lacks confirmation from the necessary RPs.

Front-channel logout can improve the logout experience, but it does not replace session expiration, token revocation, or status-checking policies.

## 14. Testing on Real Browsers

Do not test only on a single desktop browser with third-party cookies enabled. Test across environments and cases:

- Third-party cookies enabled, blocked, and partitioned.
- RP cookies with `SameSite=Lax`, `Strict`, and `None; Secure`.
- Browsers in private/incognito mode.
- Tracking prevention or content blockers enabled.
- OP logout page allowed and disallowed from embedding the RP per CSP.
- RP returning different `X-Frame-Options` and `frame-ancestors` headers.
- Browser sending the iframe request without sending the RP cookie.
- RP receiving valid `iss` and `sid`, missing `sid`, wrong issuer, or nonexistent `sid`.
- One user having multiple OP sessions and multiple RP sessions.
- Two OPs sharing the same `sid` string under different issuers.
- RP session already expired or locally logged out before receiving the notification.
- Front-channel logout repeated or sent concurrently.
- Endpoint not leaking session existence via response or logs.
- Access token still valid after front-channel logout and RS still enforcing proper token policies.

Inspect both the server-side session store and browser cookies. A blank iframe page does not prove the session was invalidated; verify that the request reached the RP, the mapping was processed, and the old session ID can no longer access resources.

## 15. Common Implementation Pitfalls

| Pitfall | Consequence | Prevention |
|---|---|---|
| Treating front-channel logout as guaranteed system-wide logout | Some iframes may be blocked by browsers or fail to send cookies. | Treat as best-effort notification; supplement with back-channel/session checks. |
| Relying solely on RP cookies in iframes | Cookies may not be sent in third-party contexts. | Store `(iss, sid)` mappings to server-side sessions. |
| Using `sid` without binding to issuer | May accidentally terminate sessions from another OP. | Use `(iss, sid)` pairs and an issuer allowlist. |
| Using `sub` to delete all sessions unintentionally | Logging out one OP session may end independent sessions. | Prefer `sid` mapping; only log out by subject when explicitly required by policy. |
| Opening `frame-ancestors *` | Increases clickjacking risk on endpoints or app pages. | Allow only trusted OPs to embed the logout endpoint. |
| `X-Frame-Options: DENY` blocking the logout iframe | Browser refuses to load the endpoint in an iframe. | Configure a specific frame policy for the endpoint, still restricting origins. |
| Assuming `SameSite=None` always solves cookies | Browsers may still block third-party cookies. | Test privacy controls; do not depend solely on cookies. |
| Trusting `iss`/`sid` query params as signed messages | Forged requests can cause forced logouts or wrong mappings. | Validate issuer, limit impact, and use back-channel for strong verification. |
| Confusing front-channel logout with token revocation | Access/refresh tokens may continue working. | Separate session logout from token revocation. |
| Not invalidating server-side sessions | Old cookies can continue accessing resources. | Revoke sessions in the store and reject old session IDs. |
| Reporting global logout without confirmation | Creates false confidence in security state. | Clearly state the scope and confirmation limits. |

## 16. Implementation Checklist

Before enabling Front-Channel Logout, confirm:

- RP registers `frontchannel_logout_uri` accurately and uses HTTPS.
- `frontchannel_logout_session_required` metadata accurately reflects `iss`/`sid` requirements.
- OP supports Front-Channel Logout and publishes corresponding metadata.
- RP stores `(issuer, sid)` mapping to internal sessions upon successful authentication.
- RP does not confuse OP `sid` with RP session ID.
- Requests from unconfigured issuers are rejected or safely ignored.
- Endpoint only ends sessions and performs no other administrative actions.
- RP can handle logout requests when the browser does not send cookies.
- CSP `frame-ancestors` allows only trusted OPs; OP `frame-src` allows registered RPs.
- Cookie policies are tested with third-party cookies blocked and partitioned.
- Server-side sessions are invalidated; old cookies cannot restore access.
- Token revocation is handled separately if requirements cover access/refresh tokens.
- Back-Channel Logout or another mechanism is available when high reliability is needed.
- Logs/audits do not contain full tokens, cookies, or session identifiers.
- Testing covers real browsers and privacy settings.

## 17. Key Principles to Remember

1. Front-Channel Logout is a notification from the OP to the RP via the browser, usually through an iframe.
2. Browsers can block iframes, third-party cookies, or storage; delivery to all RPs is not guaranteed.
3. `sid` identifies the OP session; `sub` identifies the subject. Use `(iss, sid)` to distinguish sessions across issuers.
4. RP session ID is an internal identifier and must be invalidated in the server-side store.
5. `SameSite=None; Secure` does not guarantee third-party cookies will always be accepted by browsers.
6. CSP and `X-Frame-Options` must allow the right OP to embed the logout endpoint while preserving clickjacking limits.
7. Query `iss`/`sid` parameters are not a signed Logout Token; never use them to perform sensitive actions outside logout.
8. Front-channel logout ends the RP session; it does not automatically revoke access tokens or refresh tokens.
9. Back-Channel Logout is more reliable for server-to-server notifications when browsers are unavailable.
10. Test on browsers with cookie/storage restrictions and verify old sessions truly cannot access resources anymore.

Front-Channel Logout is helpful for coordinating logout through the browser, but its effectiveness depends on the browser environment and how the RP correlates sessions. A robust implementation must locate sessions using issuer plus `sid`, invalidate sessions on the server, configure restricted iframe policies, and provide fallback mechanisms when browsers fail to deliver notifications.
