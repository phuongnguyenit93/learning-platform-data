# XSS can lead to session theft and actions on behalf of the user

Cross-site scripting (XSS) allows untrusted JavaScript code to execute within the application's origin in the victim's browser. When that happens, malicious code can observe content the page is allowed to read, access data visible to JavaScript, and send requests to same-origin APIs using the active login session. Depending on how the application stores authentication credentials, XSS can steal session credentials or leverage the victim's session to perform actions on their behalf.

Two consequences must be distinguished. **Session theft** occurs when malicious code obtains a cookie or token that can be reused to authenticate elsewhere. **Session riding** occurs when malicious code does not need to know the session value; it uses the already authenticated browser to send authenticated requests. The `HttpOnly` attribute can prevent JavaScript from reading a cookie, but it cannot prevent same-origin scripts from using the browser to call APIs with that cookie.

Therefore, protecting sessions requires multiple layers: preventing XSS at data ingestion and output points, reducing credential readability, limiting session lifetime and scope, enforcing server-side authorization per action, and supporting session revocation when incidents occur.

## Learning outcomes

After this lesson, you will be able to:

- Explain how XSS executes within an application's origin and affects data, credentials, and login sessions.
- Distinguish session token theft from session riding when cookies have `HttpOnly`.
- Understand the roles and limits of `Secure`, `HttpOnly`, `SameSite`, CSRF tokens, CSP, and Trusted Types.
- Choose appropriate storage for sessions and access tokens, avoiding placing bearer secrets where untrusted JavaScript can read them.
- Design a session lifecycle with rotation, timeouts, logout, and server-side revocation.
- Protect APIs with authentication, resource-level authorization, and additional confirmation for sensitive operations.
- Plan detection, response, and testing when XSS impacts sessions.

## 1. XSS executes within the application's origin

Browsers enforce the same-origin policy to restrict one origin from reading data belonging to another origin. An origin is typically defined by scheme, host, and port. When XSS executes inside an application page, the script runs with that page's origin. Consequently, it can exercise many of the same capabilities as legitimate application JavaScript, subject to sandboxing and browser policies.

An untrusted script running in the origin can:

- Read DOM content that the current page is allowed to access.
- Read displayed data, profile information, page contents, and form values.
- Read tokens or credentials stored in locations accessible to JavaScript.
- Send requests to same-origin APIs and read responses the page is permitted to read.
- Alter the UI, replace links or forms, and mislead the user.
- Monitor user input entered into fields observable by the page.
- Perform actions under the current session's privileges if the API permits that actor.

XSS does not automatically bypass every security boundary. It does not elevate a regular user into an administrator if the server enforces authorization properly. However, the script can act with the victim's existing permissions, and privileges held by administrative or elevated users can make the impact far more severe.

### Why same origin matters

If a page on the application's origin contains an untrusted script, the browser does not treat that script as an external website trying to access the application. The script runs inside the trusted page context. CORS generally does not block a script from calling same-origin APIs; same-origin requests are allowed by the browser security model.

This is why XSS undermines many defenses that assume JavaScript running on the page belongs to the application. Preventing data from becoming executable code remains the primary line of defense.

## 2. Two paths: credential theft and session riding

| Consequence | Common condition | Impact |
|---|---|---|
| Session credential theft | Cookie lacks `HttpOnly`, token in `localStorage`/`sessionStorage`, or other credential readable by JavaScript | Attacker can take the credential to another environment until it expires or is revoked |
| Session riding | Browser holds an active session; XSS script runs in the origin and sends valid requests | Actions are executed from the victim's browser without needing to read the cookie value |
| Reading session-scoped data | API returns data the current actor is permitted to view | Response contents can be read and exfiltrated |
| UI spoofing | Script can modify the DOM or page content | Victim can be tricked into entering information or confirming wrong actions |

Both paths can occur simultaneously. Blocking cookie reads reduces the ability to extract credentials for reuse elsewhere, yet does not eliminate a script's ability to abuse an active session inside the browser.

### Illustrating session riding

Suppose a user is logged in and the browser holds a valid session cookie. An application page has an XSS vulnerability causing untrusted script to run in that origin. When the script sends a same-origin request to an API, the browser automatically attaches the cookie if cookie attributes and request rules allow it.

The server receives a request with valid authentication credentials. If the endpoint checks only for an authenticated session without verifying the actor's permission for the specific resource and action, the script can perform unintended actions within the session scope.

Fixes are required for both XSS and API authorization. Hiding cookies from JavaScript alone is not enough to prevent all actions on behalf of the user.

## 3. Session credentials are bearer secrets

Session IDs and access tokens typically act as bearer credentials: any party possessing a valid value can use it within its granted scope and lifetime. If the credential leaks, the system can hardly distinguish an attacker's request from a legitimate user's request based on that value alone.

Therefore:

- Generate session IDs using a cryptographic random source with sufficient entropy.
- Do not encode personal data, roles, or permissions into the session ID.
- Do not place session IDs or access tokens in URLs, query strings, fragments, logs, or analytics.
- Do not return credentials in JSON responses if the browser does not need to read them.
- Limit scopes, audiences, and lifetimes of access tokens.
- Provide server-side mechanisms to revoke or invalidate sessions.
- Protect session store storage and transport paths.

An unpredictable session ID does not replace authorization. If a user is permitted to read one document, knowing another document's ID must not grant access to it.

## 4. Cookies: `HttpOnly`, `Secure`, and `SameSite`

Cookies are a common way to maintain login sessions on the web. Cookie attributes mitigate specific risks but serve distinct roles.

### `HttpOnly`

`HttpOnly` prevents client-side JavaScript from reading the cookie value via APIs such as `document.cookie`. This is an important control to reduce XSS's ability to directly steal session cookies.

However, `HttpOnly` **does not stop the browser from sending the cookie** on matching requests. A script running in the same origin can still call endpoints where the browser automatically attaches the cookie. Thus, `HttpOnly` protects cookie confidentiality against JavaScript, not the integrity of operations authenticated by that cookie.

### `Secure`

`Secure` requires the cookie to be sent only over HTTPS connections. It prevents sending cookies over unencrypted HTTP. Applications should use HTTPS everywhere, enable HSTS appropriately, and avoid mixed content that could degrade page security.

`Secure` does not prevent same-origin JavaScript from issuing requests over HTTPS.

### `SameSite`

`SameSite` controls whether cookies are sent in certain cross-site request contexts:

- `Strict` restricts cookies across most cross-site navigations.
- `Lax` allows certain safe top-level navigations according to browser rules.
- `None` allows sending in cross-site contexts and requires `Secure`.

`SameSite` helps mitigate CSRF from external websites. XSS running in the application's own origin generates same-origin requests, so `SameSite` is not a defense against XSS-driven session riding.

### `Domain`, `Path`, and prefixes

Unless cookies must be shared across subdomains, avoid setting a broad `Domain`. Host-only cookies limit scope to the issuing host. `Path` should match the required application scope, though `Path` is not a security boundary replacing authorization.

The `__Host-` prefix can tighten session cookies in supported browsers: the cookie must have `Secure`, `Path=/`, and no `Domain`. Example configuration:

~~~http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

`RANDOM_SESSION_ID` is a server-generated random value; the example is not a real credential. If the architecture requires cross-site cookies, evaluate `SameSite=None; Secure` and corresponding CSRF defenses.

## 5. Do not store bearer tokens where XSS can easily read them

### `localStorage` and `sessionStorage`

Page JavaScript can read `localStorage` and `sessionStorage`. If an access token is stored there, XSS can read and exfiltrate it. `sessionStorage` has tab-level scope and a different lifecycle than `localStorage`, yet remains accessible to scripts running in the same origin.

Do not assume `sessionStorage` is safe against XSS just because data disappears when the tab closes. While the session is active, scripts can read the value.

### JavaScript memory

Holding tokens in JavaScript memory can reduce long-lived persistence in durable storage. However, when XSS runs inside the same context, it can still interact with the application, call APIs, or access data usable by page code. In-memory storage is not an XSS defense.

### Backend-for-Frontend (BFF)

A BFF architecture can keep access tokens on the server. The browser holds only an `HttpOnly`, `Secure`, and appropriately `SameSite` session cookie; the frontend calls the BFF, and the BFF validates the session before calling downstream APIs with server-side credentials.

The benefit is that service access tokens never appear in JavaScript or browser storage. Yet XSS can still use the browser session to call the BFF within the user's permissions. Therefore, a BFF reduces long-lived token theft risk without replacing XSS prevention, CSRF protection, and authorization.

### Do not place tokens in URLs

Tokens in query strings or fragments can leak through browser history, clipboards, screenshots, referrers, logs, or telemetry. Fragments are not sent in normal HTTP requests, yet JavaScript on the page can still read them. Do not treat fragments as secret storage.

## 6. Session lifecycle: issuance, rotation, and revocation

Sessions need a clear lifecycle. An old or unrevoked session can remain usable after a user changes their password, logs out, or reports an incident.

### Rotation

Issue a new session ID when:

- A user logs in successfully.
- A user elevates privileges or moves into a sensitive functional area.
- Identity verification or step-up authentication completes.
- Significant security changes occur per policy.

Rotation reduces session fixation and limits continued use of a session ID issued before authentication or privilege change. During rotation, invalidate the old session ID appropriately; do not leave both sessions active indefinitely without intent.

### Timeouts

Combine:

- **Idle timeout:** expires after a period of inactivity.
- **Absolute lifetime:** expires after a maximum total duration, even with continuous activity.
- **Reauthentication:** requires re-verification before sensitive actions or when risk signals change.

Lifetimes must align with sensitivity, usability, and organizational policy. Administrative sessions or sessions handling sensitive data typically need tighter limits than public read sessions.

### Logout and revocation

Logout should invalidate the session on the server while deleting the cookie on the client with matching attributes. Clearing the cookie in the browser alone does not guarantee the credential is revoked on the server or that other token copies have expired.

The system should support:

- Revoking a specific session.
- Revoking all sessions for an account during an incident.
- Revoking refresh tokens and access tokens according to system design.
- Tracking active devices/sessions so users can terminate suspicious sessions.
- Enforcing revocation policy on password changes, lost devices, or role changes.

## 7. Authorization must be checked on the server for each action

XSS can use an active session, but it should not turn that session into unlimited authority. The server must check:

1. Is the actor authenticated?
2. Is the actor authorized to perform this action?
3. Does the resource belong to the permitted user, tenant, or group?
4. Does the business state permit the action?
5. Does the operation require additional confirmation?

Do not rely on hidden UI buttons or routes omitted from menus. Scripts can issue requests directly to endpoints not shown in the UI. Every API must enforce authorization independently.

### Object-level authorization check

Pseudocode example:

~~~text
actor = authenticateSession(request)
documentId = parseDocumentId(request.path)
document = loadDocumentWithinActorScope(documentId, actor.tenantId)

if document is null:
    return notFound()

authorize(actor, "update", document)
validateAllowedChanges(request.body)
applyChanges(document, validatedChanges)
save(document)
~~~

Every request must check permissions on the specific resource. Do not check merely whether the user has a `"member"` role or is logged in. In multi-tenant systems, scope queries and policies to the actor's tenant.

### Limiting endpoint blast radius

- Use field allowlists for update operations.
- Never allow clients to supply `role`, `owner`, `tenant`, or `permission` to self-assign privileges.
- Apply rate limits and operation volume caps.
- For sensitive operations, require password re-entry, MFA, or risk-based step-up authentication.
- Record audit events for critical actions.
- Consider out-of-band approval or confirmation for high-risk transactions.

These layers do not make XSS vanish, but they limit damage if a script vulnerability still occurs.

## 8. CSRF and XSS are distinct problems

CSRF exploits the browser's automatic inclusion of credentials in requests initiated by another site. XSS injects scripts into the application's own origin. Both flaws can coexist, yet each requires separate controls.

| Control | CSRF | XSS |
|---|---|---|
| `SameSite` cookie | Mitigates certain cross-site requests | Does not stop same-origin scripts from using the session |
| CSRF token | Verifies requests originate from expected application flows | XSS script can read tokens from DOM/responses or invoke legitimate flows |
| `Origin`/`Referer` validation | Can supplement request-origin checks | Cannot distinguish legitimate scripts from same-origin XSS scripts |
| `HttpOnly` | Not a primary CSRF control | Blocks JavaScript cookie reads, not session riding |
| Output encoding and sanitizers | Does not replace CSRF tokens | Core controls to prevent XSS at sinks |

Applications using cookies still need CSRF protection: appropriate `SameSite`, CSRF tokens, or `Origin`/`Referer` checks per architecture. However, never claim CSRF tokens protect an application once an attacker executes JavaScript inside the origin. In that scenario, the script has access to the same UI interactions and data as application code.

## 9. Preventing XSS at the source and sink

Session protection begins by preventing untrusted scripts from executing.

### Context-sensitive output encoding

- HTML text: use template auto-escaping or `textContent`.
- HTML attributes: use context-appropriate template attribute encoding and quote values.
- JavaScript: avoid interpolating input into inline scripts; pass data via safe JSON or APIs.
- URLs: parse, validate scheme/host/path, and encode components.
- CSS: never let input dictate CSS syntax; use classes/tokens and allowlists.
- Rich text: use a maintained allowlist sanitizer when the product genuinely needs HTML.

A validated string can still cause XSS if placed into the wrong context. Never use a single generic escape function for every sink.

### DOM APIs and unsafe sinks

Prefer `textContent`, `createTextNode`, `createElement`, and APIs with explicit semantics. Avoid passing untrusted strings into `innerHTML`, `outerHTML`, `document.write`, `eval`, or APIs that interpret strings as code. If rich HTML is required, sanitizers must be configured for the feature and updated regularly.

### CSP and Trusted Types

Content Security Policy can restrict scripts using nonces/hashes, reduce inline execution rights, and constrain script origins. Trusted Types in supported browsers can govern certain DOM XSS sinks by requiring data to pass through defined policies.

CSP and Trusted Types are defense in depth. A script granted a valid nonce can still process data unsafely if the application interpolates input into code. Fix the data source and sink rather than relying on CSP to excuse code injection.

## 10. Detecting and responding when XSS is suspected of affecting sessions

When evidence shows an untrusted script executed in the origin, treat active sessions and data accessible to that script as compromised.

Response steps should include:

1. **Isolate the vulnerability:** identify the endpoint, template, component, or dependency causing XSS; temporarily disable the feature or display path if necessary.
2. **Fix the execution source:** patch output encoding, remove unsafe sinks, update sanitizers or dependencies, and deploy appropriate CSP.
3. **Revoke sessions:** revoke affected sessions, refresh tokens, and related credentials based on blast radius; require re-login where needed.
4. **Assess data exposure:** determine what data the page could read and what APIs the actor could call; evaluate privileged accounts as well.
5. **Audit actions:** inspect audit logs for anomalous activity, account modifications, transactions, and newly created tokens.
6. **Protect secrets:** rotate server-side secrets if they could have been exposed; do not rotate only session cookies if long-lived credentials were accessed.
7. **Notify and assist:** inform operations teams and affected users according to organizational incident response procedures.
8. **Regression testing:** add tests for the offending payload/context and verify that sessions were genuinely revoked.

Never log raw session IDs or access tokens during investigations. Use request IDs, appropriate internal account IDs, separate session correlation IDs, and audit events free of bearer secrets.

## 11. Example cookie and API controls

### Session cookie

A response may set a session cookie as follows:

~~~http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The server stores the mapping between session ID and actor in a session store. Upon receiving a request, the server looks up the session and checks its status, expiration, and actor. Do not encode roles into the cookie and trust client-returned values directly; if using signed tokens, still check issuer, audience, expiry, revocation strategy, and authorization.

### Resource update API

~~~text
actor = authenticateSession(request)
input = validateUpdateSchema(request.body)

resource = loadResourceWithinTenant(
    request.route.resourceId,
    actor.tenantId
)

authorize(actor, "update", resource)

if requiresStepUp(resource, input):
    requireRecentAuthentication(actor)

applyOnlyAllowedFields(resource, input)
recordAuditEvent(actor, "resource.updated", resource.id)
save(resource)
~~~

This example demonstrates layered controls: session authentication, schema validation, tenant-scoped lookup, authorization, step-up authentication when needed, field allowlisting, and auditing. An authenticated request does not imply every action is permitted.

## 12. Testing session protection against XSS

Testing should cover both script execution vectors and session impact.

### XSS testing

- Stored XSS: persisted data rendered on profiles, comments, admin pages, and email previews.
- Reflected XSS: request parameters echoed back into responses.
- DOM XSS: fragments, queries, or API data placed into the DOM via dangerous sinks.
- Contexts: HTML text, attributes, JavaScript, URLs, and CSS.
- Rich text: sanitizer permits only feature-approved tags/attributes/schemes.
- CSP/Trusted Types: browser receives proper policies and violations are reported.

Use test environments and synthetic data; verify test scripts cannot read or alter out-of-scope data.

### Session and cookie testing

- Session cookies carry `HttpOnly`, `Secure`, and `SameSite` per policy.
- Cookies omit broad `Domain` when unnecessary; `__Host-` prefix is configured properly if used.
- Session ID changes after login and major privilege changes.
- Logout invalidates the session on the server.
- Revoking one session or all sessions invalidates old credentials.
- Tokens do not appear in URLs, logs, analytics, or unnecessary browser storage.
- Sessions enforce idle timeouts and absolute lifetimes.
- XSS tests cannot read `HttpOnly` cookies; simultaneously, tests confirm APIs still require authorization per action.

### Authorization and sensitive-action testing

- Changing a resource ID does not allow access to another tenant's resources.
- APIs reject out-of-schema `owner`, `role`, or `permission` fields.
- Sensitive actions require step-up verification per policy.
- CSRF protection works for cross-site requests, while tests do not assume CSRF tokens block same-origin XSS.
- Audit logs record actor, action, resource, and outcome without logging bearer secrets.

## 13. Common misconceptions and remedies

| Misconception or practice | Why it is insufficient | Proper handling |
|---|---|---|
| `HttpOnly` stops all XSS impact | Only stops JavaScript cookie reads; scripts can still use the browser session | Prevent XSS, enforce authorization, and revoke sessions when needed |
| `SameSite` stops XSS | `SameSite` primarily governs cookies in cross-site contexts | Fix XSS at source/sink and protect APIs |
| CSRF tokens stop all XSS requests | Same-origin scripts can interact with tokens or application flows | Keep CSRF protection, but do not treat it as an XSS defense |
| Storing tokens in `localStorage` is convenient and safe | Same-origin JavaScript can read the token | Prefer BFF/server-side token storage when appropriate |
| Only clearing browser cookies on logout | Server-side sessions or refresh tokens may stay valid | Revoke on the server and delete the cookie |
| Checking roles only at login | Resource permissions and state can change per request | Enforce per-action and per-object authorization on the server |
| CSP fixes XSS | Trusted scripts can still process dangerous input | Output encoding, DOM APIs, sanitizers, and CSP |
| XSS can always steal cookies | `HttpOnly` can block cookie reads; impact depends on credential storage | Distinguish credential theft from session riding |
| Session riding equals server privilege escalation | APIs can and must check permissions independently | Validate actor, tenant, resource, and business rules |
| Logging session IDs for debugging | Logs can become a leak vector for bearer secrets | Use correlation IDs and token-free audit events |

## 14. Design and code review checklist

- [ ] Identify all data entry points and sinks that could lead to stored, reflected, or DOM XSS.
- [ ] Choose output encoding per HTML, attribute, JavaScript, URL, or CSS context.
- [ ] Use allowlist sanitizers for rich text; eliminate or govern unsafe DOM sinks.
- [ ] Configure session cookies with appropriate `HttpOnly`, `Secure`, and `SameSite`.
- [ ] Avoid broad cookie `Domain` when unnecessary; consider the `__Host-` prefix.
- [ ] Keep session IDs and access tokens out of URLs, logs, or JavaScript-readable storage without clear justification.
- [ ] Protect server-side tokens with scopes, audiences, expirations, and revocation strategies.
- [ ] Rotate session IDs after authentication and critical privilege changes.
- [ ] Support server-side revocation during logout and incident response.
- [ ] Enforce idle timeouts, absolute lifetimes, and risk-based reauthentication.
- [ ] Check authorization in every API across actor, action, resource, and tenant.
- [ ] Prevent mass-assignment of `owner`, `role`, `permission`, and internal state fields from payloads.
- [ ] Require step-up or additional confirmation for sensitive operations per policy.
- [ ] Implement CSRF protection separately without treating it as an XSS defense.
- [ ] Use CSP nonces/hashes and Trusted Types as defense in depth.
- [ ] Ensure logs and audits omit session IDs, access tokens, or replayable secrets.
- [ ] Include tests for XSS, cookie flags, rotation, logout/revocation, authorization, and session riding.

## Conclusion

XSS can lead to session theft when scripts can read cookies or tokens, and it can lead to actions on behalf of the user even when cookies are `HttpOnly` because the browser continues to use the active session for valid same-origin requests. Distinguish credential theft from session riding, prevent XSS with validation and context-sensitive output encoding, protect cookies/tokens, manage the session lifecycle, and enforce server-side authorization for every action. `SameSite`, CSRF tokens, CSP, and Trusted Types each play specific roles; none of them replaces eliminating XSS and bounding session privileges.
