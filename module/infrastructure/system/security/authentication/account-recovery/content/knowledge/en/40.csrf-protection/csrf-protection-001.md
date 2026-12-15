# Cross site request forgery risk

## 1. How dangerous is CSRF for account recovery?

**Cross-Site Request Forgery, abbreviated CSRF**, occurs when an untrusted source causes a user's browser to send a request to an application, and the application accepts that request because of the context the browser automatically attaches.

The critical point is that the attacker may not know the cookie and does not need to read the response. If the server has already modified the account before the browser blocks reading the response, the damage has already occurred.

[CWE-352](https://cwe.mitre.org/data/definitions/352.html) describes the class of weakness related to insufficiently verifying whether a request was intentionally sent by a legitimate principal.

During recovery, the user may not be fully logged in yet, yet still hold:

- A cookie from a previous login session.
- A temporary session for submitting evidence.
- A recovery cookie issued after verifying a challenge.
- Restricted permissions for resetting a password or changing authentication methods.

Therefore, "the user is on the forgot-password page" is not enough to conclude that CSRF does not apply. One must look at the actual credentials each endpoint accepts.

All URLs, tokens, and data in this article are hypothetical examples with no real-world value.

## 2. Conditions that give rise to the risk

A cookie-based CSRF scenario typically requires a combination of conditions:

| Condition | Meaning in recovery |
| --- | --- |
| An action worth protecting exists | Changing password, completing recovery, replacing factors, or canceling a flow |
| Browser automatically attaches permission context | Login cookie or recovery cookie is sent along with the request |
| External origin can craft an effective request | Endpoint accepts a form or a request type that the origin can generate |
| Server lacks appropriate anti-forgery evidence | Relies solely on cookies without validating a CSRF token or source per policy |
| Server-side permissions allow the action | The recovery session is valid and at a step authorized to perform the change |

The mere existence of a cookie does not automatically prove a vulnerability. One must also consider cookie policy, request type, current permissions, and other defense layers.

Conversely, inability to read a cookie does not prove a request is safe either. A browser can automatically send a cookie to the target host even when code on another page cannot read its value.

Two conditions must be separated: **the request carries valid credentials** and **the request was created through an appropriate anti-forgery flow**. The server must handle both, alongside authorization for the right account and action.

## 3. Example: Password-change POST in a recovery session

Suppose an application has the following characteristics:

1. The user just verified a challenge and holds a recovery cookie.
2. The cookie is allowed to be sent in the context of the forged request.
3. The password-change endpoint accepts a URL-encoded form.
4. The backend only checks the recovery cookie, without appropriate CSRF defense.

An external page could cause the browser to send a request that looks like:

```http
POST /api/recovery/password HTTP/1.1
Host: accounts.example.com
Origin: https://untrusted.example.net
Cookie: recovery_session=DEMO_NOT_VALID
Content-Type: application/x-www-form-urlencoded

newPassword=DEMO_PASSWORD_NOT_FOR_USE
```

The cookie in the request is selected and attached by the browser according to its rules. The external page does not need to know the cookie value.

If the server resolves the account from the recovery session and accepts the password in the body, the operation may be executed even though the account owner did not intend to set that password. A single-use grant could also allow the forged request to be the first request to consume the permission.

This example is conditional: the cookie must actually be sent and the request must pass the remaining validation layers. With an explicitly set `SameSite=Lax` cookie, an ordinary cross-site POST is not sent with that cookie. Browser cookie-blocking policies can also change the outcome. Do not generalize the example into a claim that every cookie is sent in every request.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant X as External page
    participant R as Recovery API
    U->>R: Complete verification step
    R-->>B: Restricted recovery cookie
    U->>X: Open external content
    X-->>B: Content triggers request to API
    B->>R: Request with cookie if rules permit
    R->>R: Checks session only, lacks CSRF defense
    R-->>B: Account state modified
```

The confused boundary here is that the server treats "the browser has the cookie" as "the account owner submitted this operation through a protected flow."

## 4. Recovery tokens and CSRF tokens serve different roles

| Data type | What it proves or references | How it is used |
| --- | --- | --- |
| Recovery token sent via email | Recovery authorization scoped to a specific purpose and account | Server verifies before granting or executing narrow permissions |
| Recovery cookie | A stateful session with limited permissions | Browser may automatically send it to matching endpoints |
| CSRF token | Anti-forgery value bound to a protected context | Client submits via a form field or header verified by the server |
| Attempt ID | Identifier for a recovery attempt | Used for lookup; not inherently proof of authorization |

Do not treat a recovery cookie as a CSRF token merely because the cookie has a random value. The issue is that an external origin can exploit the browser automatically attaching that cookie.

Conversely, a valid CSRF token does not prove the sender is authorized to change the password. The server must still verify the account, purpose, state, expiration, and single-use permission.

If an endpoint requires a secret bearer token explicitly attached by the client, has no fallback cookie or auto-sent credential mechanism, and an external origin cannot obtain the token, traditional CSRF risk differs from a cookie-only endpoint. However, this assessment must be based on the endpoint's actual behavior. Do not simply see the name `Authorization` or the JWT format and conclude the entire application needs no CSRF protection.

The [Spring Security documentation on CSRF](https://docs.spring.io/spring-security/reference/features/exploits/csrf.html) explains that an application described as stateless can still face risk if the browser automatically sends credentials. Credential format alone does not settle the issue.

A secret recovery token that is properly bound and required in the request can play an important role in anti-forgery design. Once that token is exchanged for a cookie and is no longer required in subsequent steps, those subsequent steps must be re-evaluated under the new session mechanism.

## 5. SameSite reduces risk but must be understood accurately

Cookie attributes affect whether the browser sends a cookie in cross-site contexts:

| Attribute | General behavior |
| --- | --- |
| `SameSite=Strict` | Restricts the cookie in cross-site requests |
| `SameSite=Lax` | Allows certain top-level navigations using safe methods |
| `SameSite=None; Secure` | Allows cross-site usage, subject to other browser cookie policies |
| `HttpOnly` | Restricts JavaScript from reading the cookie; does not itself stop the browser from sending it |
| `Secure` | Limits sending the cookie over secure connections; does not itself prove the request source |

See [MDN's Set-Cookie documentation](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie#samesitesamesite-value) for specific conditions.

Do not rely on browser defaults as a fixed security contract. Configure attributes explicitly and choose them according to the application flow.

In particular, Lax does not rescue a design that uses GET to change passwords, remove MFA, or complete account modifications. A top-level navigation can carry the cookie; an endpoint must never interpret opening a URL as intent to perform a sensitive change.

### Same-site does not mean same-origin

In this example:

```text
https://accounts.example.com
https://promo.example.com
```

The two URLs have different origins but may be same-site. Origin considers scheme, host, and port; site in the modern model considers scheme and registrable domain according to public suffix rules. See [web.dev's explanation of same-site and same-origin](https://web.dev/articles/same-site-same-origin).

If a same-site subdomain is compromised or serves untrusted content, relying on SameSite alone may not block requests from that source. Even a host-only cookie belonging to `accounts` can still be sent by the browser to `accounts` on a qualifying request; the cookie does not need to be shared with the external subdomain for this risk to arise.

Therefore, the trust scope of a source policy must be narrower than "every company subdomain is safe."

## 6. Why does CORS not replace full CSRF defense?

A form can generate a cross-origin request of a type that does not require a preflight. CORS may prevent scripts on an external origin from reading the response, but the request can still reach the server.

According to [MDN's CORS guide on simple requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS#simple_requests), the server must protect form-style requests itself rather than counting on preflight.

In the password-change example, the attacker may only care that the operation occurred. Whether the response is readable is not a prerequisite.

For JSON APIs, requiring a specific content type and custom header can form part of a cross-origin request defense, provided the contract is strictly enforced and CORS allows only trusted origins. Risk arises when:

- The API also accepts form data or `text/plain` and infers JSON.
- A legacy endpoint performs the same operation with fewer requirements.
- The server reflects arbitrary origins in a credentialed configuration.
- An allowed origin actually hosts untrusted code.
- A protection layer checks the header on one route but misses another.

Do not state that "enabling CORS" or "only using POST" is sufficient. One must determine what kinds of requests external origins can trigger, which credentials are sent, and what conditions the backend checks before making changes.

## 7. Risks at pre-login steps and when switching context

Recovery also carries an account-confusion risk if the application does not protect establishing or replacing the recovery context.

Hypothetical example:

1. An attacker obtains a recovery link for their own account.
2. They get someone else to open that link.
3. The application silently replaces the existing temporary session with the attacker's account context.
4. The user believes they are handling their own account and continues entering data.
5. If the application automatically logs them in or continues operating under the wrong account, new data may go into the attacker's account.

This is a context-confusion risk similar to the class of issues discussed in login CSRF; impact severity depends on the design. It does not by itself prove the attacker has taken over the victim's real account.

The design must make clear which account and action are being processed, control attempt switching, and never silently upgrade a recovery context into a full session. For temporary sessions, appropriate binding and session-fixation protections must be in place when transitioning to a higher-privilege context.

A recovery link opened from email is normally a legitimate cross-site navigation. Therefore, do not mechanically apply a rule that "every navigation from an external site is an attack." Opening the landing page can be permitted, while the state-changing step must have its own contract and appropriate evidence.

A GET request that opens a page must never directly change credentials or consume a final grant. Aside from CSRF, link previewers and link scanners may also open URLs automatically.

## 8. Defense layers that must work together

The [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) covers tokens, source checks, and supporting layers. Prefer framework-maintained mechanisms when they fit the architecture.

In a recovery model using a server-side session, one option is an unpredictable CSRF token bound to that session, submitted back via a form field or header and verified on the backend. If using a double-submit cookie, the design must include signing and proper context binding; do not merely compare two arbitrary values that a client could manipulate.

Other layers serve distinct roles:

| Layer | Conditions to clarify |
| --- | --- |
| CSRF token | Bound to the right context, not leaked via URLs or logs |
| `Origin` validation | Match normalized origin against a trusted allowlist |
| `Referer` validation when appropriate | Clear policy when absent; do not allow by default simply because the header is missing |
| Fetch Metadata | Use signals such as `Sec-Fetch-Site` alongside a fallback policy |
| SameSite and cookie scope | Narrow where cookies are sent, suited to email flows |
| Authorization and state transitions | Right account, purpose, permissions, and expiration |
| XSS defense | Restrict malicious script execution inside trusted origins |

When comparing origins, parse the URL and compare scheme, host, and port according to configuration. Substring checks like "contains example.com" can mistakenly accept different hosts. Behind a proxy, the external target origin must come from configuration or trusted proxy data, not from arbitrary client-controlled headers.

Source signals are not proof of identity. Non-browser HTTP clients can set many headers arbitrarily; recovery authorization must still come from verified credentials and state.

## 9. A sound processing pipeline

The following pseudocode illustrates the order of responsibilities, not a verbatim configuration for every framework:

```text
receive a state-changing recovery request

validate route, method and request format
apply the endpoint's source and CSRF policy
resolve the authenticated recovery context
authorize action against account, purpose and current state

atomically:
    recheck time-sensitive and one-use conditions
    perform the permitted change
    consume the relevant recovery permission

return a minimal response
```

In a concrete implementation, the CSRF mechanism may need to read the session before verifying the token. The essential requirement is that no sensitive business state change occurs before the necessary protective conditions are satisfied.

If CSRF validation fails, reject the request before changing the password, removing a factor, or consuming the final permission. Do not "try processing first and report an error afterward."

When transitioning from a challenge session to a verified recovery session, session identifiers, CSRF tokens, and permissions must be re-managed according to the designed lifecycle. Never let a CSRF token from an unrelated session serve as proof for the new session.

Upon success, close single-use permissions and handle sessions per policy. CSRF protection does not replace protection against two valid requests executing concurrently.

## 10. Distinguishing CSRF from similar risks

| Scenario | Primary nature |
| --- | --- |
| External origin exploits a cookie to submit an unintended action | CSRF based on auto-sent credentials |
| Attacker already possesses a leaked recovery token | Credential exposure and unauthorized use |
| Client modifies account ID to affect another account | Missing object-level authorization |
| Malicious script runs within the application's own origin | XSS or untrusted client-side code |
| Outsider submits bulk public email requests without victim credentials | Abuse of a public flow, not automatically classic CSRF |
| Recovery page is embedded to trick user interaction via UI | Clickjacking, which may combine with other risks |

Distinguishing these helps choose the right mechanism. Rate limiting and CAPTCHA can reduce spam, but they do not prove a cookie-bearing request was intentionally sent by the account owner. A CSRF token does not save an API that lets callers swap arbitrary target accounts. Nor does CSRF protection stop a script already running inside a trusted origin from reading page data and issuing valid requests that way.

For recovery, the core questions are: by what credential is this request authorized, which origins can trigger it, and has the server verified sufficient conditions to execute the exact operation the user intends?
