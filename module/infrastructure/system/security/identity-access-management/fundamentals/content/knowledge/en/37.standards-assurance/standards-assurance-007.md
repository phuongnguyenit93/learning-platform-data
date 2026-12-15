# OWASP Session Management Cheat Sheet

## 1. Why Is Session Management Part of IAM?

After a user signs in, an application typically does not require re-entering a password on every request. Instead, the application maintains a **login session** to bind subsequent requests to the authenticated context. With sessions using a bearer session ID, anyone holding that value can use the session within whatever scope the system accepts.

For example, Lan signs in to the admin portal, completes MFA, and then grants a role to an employee. If someone else steals the session ID and can use it, the fact that Lan previously used MFA does not automatically prevent that attacker from continuing to operate through the session. Login protection and post-login state protection must be designed together.

The **OWASP Session Management Cheat Sheet** provides technical guidance on session identifier properties, transport and storage mechanisms, lifecycle, expiration, and session monitoring. Within the Standards and Assurance chapter, the goal is to turn guidance into verifiable implementation decisions rather than merely writing "secure sessions used." [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

In this lesson, the primary example is a web application with server-side session storage and a cookie carrying an identifier that contains no business data. When an architecture includes SSO or other tokens, teams must also specify which state is managed at each component.

## 2. Clearly Separate Secrets, State, and Permissions

An illustrative model:

```text
Browser: cookie containing session identifier
                       |
                       v
Backend: look up session and check validity
                       |
                       v
Authenticated context + current access policy
                       |
                       v
Decision to allow or deny the operation
```

In this model, the cookie does not need to contain Lan's name, email, tenant, or role. Those business values belong to backend-managed state. Receiving a cookie with the expected name also does not prove the session exists or remains valid.

OWASP specifies a minimum of 64 bits of entropy for session IDs; if generating identifiers yourself, the guidance recommends using a CSPRNG with at least 128 bits. It also prefers the platform's built-in session mechanism, meaningless identifiers, and avoiding passing session IDs in URLs. String length is not synonymous with unpredictability. [OWASP — Session ID Properties](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#session-id-properties).

For example, a very long string concatenated from username, timestamp, and an incrementing counter can still be predictable. In real implementations, use framework-supported session generation and verify its configuration; do not replace it with custom string concatenation.

The backend must also distinguish **session authentication** from **authorization**. Lan having an active session does not mean Lan can assign roles across every tenant. Every operation still requires evaluating corresponding permissions and resource scope.

## 3. Cookies: Each Attribute Solves a Specific Problem

Example header for an application served entirely over HTTPS:

```http
Set-Cookie: __Host-id=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

`<opaque-session-id>` is a placeholder for a system-generated value, not a real value.

| Attribute | Primary Effect |
| --- | --- |
| `Secure` | Restricts sending the cookie over secure connections. |
| `HttpOnly` | Prevents JavaScript from reading the cookie via APIs like `document.cookie`. |
| `SameSite` | Controls sending the cookie in cross-site contexts. |
| Omit `Domain` | Scopes the cookie to the host that set it. |
| `__Host-` prefix | Supporting browsers require `Secure`, `Path=/`, and no `Domain` attribute. |

`SameSite=None` requires `Secure`. Choosing `Strict`, `Lax`, or `None` must fit real flows, especially redirects or POSTs from an SSO provider. [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).

For the example above, do not add `Domain=example.com` just to "standardize configuration": that conflicts with the chosen prefix's requirements. If multiple apps need SSO, design a federation flow rather than sharing a single login cookie across all subdomains by default.

`Path` defines cookie transmission scope, not a security boundary between applications. When deleting a cookie, the name, domain, and path must match the cookie originally created. [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html).

In environments with reverse proxies, inspect the final header the browser receives. Correct configuration at one layer does not guarantee another layer did not modify it or set an extra cookie with the same name at a different path.

## 4. Session Fixation: Do Not Reuse Pre-Login Identifiers

**Session fixation** occurs when an attacker causes a victim to use an identifier the attacker already knows, and the application continues using that identifier after login. Spring Security describes this attack and provides fixation-protection strategies, including using `HttpServletRequest.changeSessionId()`. [Spring Security — Session Fixation Protection](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html#understanding-session-fixation-attack-protection).

Illustrative scenario:

1. The attacker knows an anonymous session identifier `S0`.
2. Lan is guided into a flow using `S0`.
3. Lan signs in successfully.
4. The application continues accepting `S0` as an authenticated session.
5. The attacker sends `S0` to act under Lan's account.

The test result that must be demonstrated is that `S0` can no longer be used to access post-login privileges, while the legitimate browser receives and uses an appropriate identifier. Simply observing a new cookie is insufficient if the backend still accepts the old cookie.

With Jakarta Servlet, the following API rotates the current session's identifier; it does not authenticate the user on its own. `getSession(true)` can create a session and also does not prove the caller is logged in. [Jakarta Servlet — HttpServletRequest](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpServletRequest.html).

```java
// Illustrates operating on an existing session only.
// Authentication and saving security context are handled by the auth mechanism.
HttpSession session = request.getSession(false);
if (session != null) {
    request.changeSessionId();
}
```

If using Spring Security, integrate via the framework's mechanism rather than inserting this snippet into every request. Rotating IDs continuously does not fix missing permission checks and can cause errors with concurrent requests.

Similarly, after step-up authentication or switching to a privileged context, clearly specify which session is elevated, where the old identifier remains accepted, and which attributes are preserved. Rotating IDs and re-authenticating are two separate operations.

## 5. Timeouts Must Be a Server Decision

A UI showing a session countdown timer helps users know when they must sign in again. It cannot be the authority deciding whether a session remains valid: callers can bypass the UI and send requests directly.

NIST distinguishes total lifetime limits from inactivity limits and requires session limits to be enforced even when the caller still proves possession of the session secret. [NIST — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

In application design, distinguish:

| Mechanism | Question |
| --- | --- |
| Idle timeout | Has the session been inactive long enough to be terminated? |
| Absolute timeout | Has the session reached its maximum age despite ongoing requests? |
| Periodic ID rotation | Should the session-carrying value be rotated while the session remains active? |
| Authentication recency | Is the authentication event recent enough for a sensitive operation? |

Suppose a hypothetical application sets a 15-minute idle timeout and an 8-hour absolute timeout. These values are for this lesson, not mandatory OWASP settings for every system.

- Lan signs in at 08:00 and works continuously: the absolute limit remains 16:00.
- Lan performs a final action at 09:00: the session must be rejected once the policy's inactivity limit elapses.
- The backend rotates the session ID at 10:00: rotating the ID does not create a fresh authentication event or extend the session by another 8 hours.

If the app has polling, background fetches, or multiple tabs, define which requests update last-activity timestamps. A recurring background request can make a session appear perpetually active. Never rely on a browser-reported timestamp as the sole source of truth.

## 6. Servlet API: Idle Timeout and Invalidate Are Not Substitutes

`HttpSession.setMaxInactiveInterval()` accepts an inactivity interval in **seconds**. A non-positive value means no timeout under this mechanism. `invalidate()` invalidates the session and unbinds objects attached to it. [Jakarta Servlet — HttpSession](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSession.html).

```java
HttpSession session = request.getSession(false);
if (session != null) {
    // 15 minutes is an illustrative value for idle timeout only.
    session.setMaxInactiveInterval(15 * 60);
}
```

This snippet does not configure an absolute timeout. If the application needs an absolute limit measured from authentication time, maintain and check that timestamp through an appropriate mechanism. Do not assume `HttpSession` creation time equals login time, as the session may have been created while the user was still anonymous.

In a minimal logout flow, the session-handling portion might look like:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
```

This illustrates the API, not a complete logout handler. Security mechanisms must also handle the security context, cookies, and any other state the application uses. Avoid calling `getSession(true)` just to log out, as it can create an unnecessary new session.

## 7. Logout: Verify by Replaying Old Evidence

Suppose the application only deletes the cookie in Lan's browser while the backend still accepts the session record. A previously captured copy of the cookie will still work. Conversely, invalidating the session server-side while leaving the old cookie intact can cause redirect loops or confusing UI states.

For the cookie illustrated earlier, a cookie-clearing response might be:

```http
Set-Cookie: __Host-id=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

The application flow should yield clear results: the old session can no longer access protected resources; the browser is instructed to discard the corresponding cookie; the UI transitions to an appropriate state.

In a multi-instance backend system, try reusing the cookie against another instance after logout. If instance A invalidated the session while instance B still accepts it from a local cache, logout only worked on part of the system. The deployment team must define and test revocation propagation.

For requests initiated before logout, define the validity boundary. Do not promise that an already-committed operation automatically rolls back simply because the user logged out afterward. Privileged operations may need to re-check status and permissions at an appropriate point before mutating data.

## 8. Secure Cookies Still Need CSRF and XSS Protections

`HttpOnly` restricts reading cookies via JavaScript, yet does not stop scripts running on the page from sending requests using the user's session. When assessing XSS, evaluate the ability to perform actions under the victim's account, not just reading the cookie value.

With CSRF, browsers can attach cookies automatically to requests. OWASP recommends leveraging framework CSRF protections, using appropriate token mechanisms, and treating `SameSite` as defense-in-depth in most deployments. State-changing operations should not sit behind `GET`. Same-site is also not synonymous with same-origin. [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

For example, the admin portal's role-grant API must check Lan's permissions and enforce appropriate CSRF protection. A request missing CSRF proof should not be accepted simply because the session cookie remains valid.

For SSO callbacks, verify the protocol's own protection mechanisms and how callbacks bind to the initial login request. Never fix callback failures by disabling protections across all endpoints. Similarly, do not move session IDs into query parameters just to bypass cookie-sending rules.

Controls serve distinct purposes: protecting client-side code, preventing forged requests, validating sessions, and enforcing authorization. One control does not automatically replace the rest.

## 9. Caching, Browsers, and Already-Displayed Data

A sensitive page might use:

```http
Cache-Control: no-store
```

Under RFC 9111, `no-store` instructs caches not to store the associated request/response; `no-cache` means something different, allowing storage while requiring revalidation before reuse per defined conditions. Cache headers are not a mechanism to recall data already delivered to a user. [RFC 9111 — Response Cache-Control Directives](https://www.rfc-editor.org/rfc/rfc9111.html#section-5.2.2).

For example, after logout, Lan presses Back and sees part of the old UI. Distinguish the browser redisplaying cached local data from the backend still permitting new data fetches or actions. Both residual displayed data and access validity require inspection, yet they are two different outcomes.

If the app uses service workers or JavaScript-managed caches, document how they handle logged-out user data. Inspecting backend HTTP headers alone may be insufficient to understand the full client-side data lifecycle.

Never treat closing a tab as proof of logout. In product design, display "session ended" only after server-side termination actions per policy have executed, rather than inferring it from UI disappearance.

## 10. SSO Involves Multiple Sessions and Logout Boundaries

In an SSO example, separate Lan's session at the application from the session at the identity provider. OIDC RP-Initiated Logout describes how an RP asks the OP to log out a user via the logout endpoint, typically published as `end_session_endpoint`. [OpenID Connect — RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

A product requirement like "log out" must be stated more concretely:

| Desired Scope | What Design Must Specify |
| --- | --- |
| Current application | Which RP session is terminated? |
| Other devices of the same account | How are related sessions located and revoked? |
| Identity provider | Is the OP's logout flow executed? |
| Other SSO-connected apps | What mechanism notifies and handles other RPs? |

If only the admin portal logs out while the IdP session remains active, a fresh login redirect can quickly bring Lan right back in. That alone does not prove the admin portal's old session failed to revoke. Tests must clearly state whether they are verifying old-session rejection or preventing new SSO session creation.

If the architecture also uses access tokens or refresh tokens, define whether they fall within this logout scope and how they are handled. Never assume deleting a cookie directly invalidates every credential type across every service.

## 11. Monitoring Sessions Without Leaking Secrets

The OWASP Logging Cheat Sheet separates data needed for investigation from data that must be excluded; session IDs, access tokens, and passwords should not appear verbatim in logs. When correlating session events, use an appropriate identifier instead of the value usable for access. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

An illustrative application-defined event:

```json
{
  "event": "session_revoked",
  "subject_id": "user-42",
  "session_audit_ref": "audit-ref-7c2",
  "reason": "user_logout",
  "result": "success"
}
```

`session_audit_ref` in the example is a separate correlation identifier, never accepted by authentication endpoints as a session ID. Generating, storing, and retaining this ID is an implementation decision; the sample record does not describe a mandatory OWASP schema.

Inspect application logs, proxies, APM, and error reports too. Even if developers never call `log.info(sessionId)`, automatic request loggers can still capture full `Cookie` headers. Likewise, session-store dumps or ops support tools can become leak points if access controls and collected contents are left unchecked.

## 12. Turning Guidance into Test Evidence

The following test suite applies to the lesson's admin portal scenario. Each test must be executed in an authorized environment and tied to the application's actual policy.

| Scenario | Expected Evidence |
| --- | --- |
| Sign in from an anonymous session | Pre-login ID cannot be used with post-login privileges. |
| Cookie configuration | Final response to the browser carries the right attributes and scope. |
| Sending a system-unissued ID | Does not create an authenticated session from a caller-chosen value. |
| Sending ID via URL or unsupported channel | Channel cannot be used to access as a valid session. |
| Exceeding idle timeout | Backend rejects even though the browser still sends the old cookie. |
| Steady requests reaching absolute limit | Activity does not extend the session beyond policy. |
| ID rotation with multiple active tabs | Does not leave unintended access paths open via the old ID. |
| Logout then reuse cookie on another node | Session is revoked according to the system's contract. |
| Role revoked while session remains active | Affected operations do not proceed under stale permissions against policy. |
| Calling state-changing API without CSRF protection | Request is handled per anti-forgery policy. |
| Backend cannot reach session store | Failures never turn into a default authenticated session. |
| Re-signing in via SSO after local logout | Distinguish the old session from the newly created session. |

When saving evidence, record initial conditions, actions, observed backend state, and results. For instance, "Logout button redirects to login page" is UI evidence; "old cookie rejected on every node within the promised window" directly verifies session revocation.

An effective way to apply the Cheat Sheet is tying each decision to the application's lifecycle: whom sessions are created for, which channels accept IDs, how context changes, when sessions end, and which tests prove it. Whenever access rights, MFA, SSO, or infrastructure change, those boundaries must be revisited as well.
