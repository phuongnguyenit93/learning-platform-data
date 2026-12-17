# Cookie Attributes: HttpOnly, Secure, and SameSite

This lesson falls within the scope of SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, in the **Headers and Cookies** chapter. This scope covers designing controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding by context such as HTML, JavaScript, URL, or JSON. These controls help prevent injection, XSS, dangerous file handling, and data leakage through logs, APIs, and shells.

Cookies are commonly used to maintain sessions, store login state, or carry a server-issued identifier. Because cookies are automatically sent by the browser on requests matching their domain, path, scheme, and cookie policy, misconfiguration can increase the risk of session hijacking, cross-site request abuse, or sending cookies over an insecure connection.

The three security attributes to understand clearly are:

- **HttpOnly:** prevents JavaScript from reading the cookie via APIs such as document.cookie.
- **Secure:** restricts sending the cookie to secure connections, typically HTTPS.
- **SameSite:** controls whether the browser sends the cookie on requests originating from another site, helping reduce certain forms of Cross-Site Request Forgery (CSRF).

These three attributes address different risks and should be explicitly configured for session cookies. They complement server-side session protection, CSRF tokens, Origin checks, and XSS prevention; none of these attributes alone guarantees a secure session.

## 1. How Are Cookies Sent and Received?

The server creates a cookie using the Set-Cookie header in the response. The browser stores the cookie according to its attributes and policy, and then automatically sends the cookie on matching requests using the Cookie header.

Example:

~~~http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

In this example:

- __Host-session is the cookie name with the __Host- prefix.
- opaque-session-id is a session value carrying no guessable secret information; the server looks up the corresponding session.
- Path=/ allows the cookie to be sent to paths on the host.
- Secure requires sending the cookie over a secure connection.
- HttpOnly prevents JavaScript from reading the cookie value.
- SameSite=Lax restricts sending the cookie on most cross-site requests while permitting certain safe top-level navigations.

The browser sends only the cookie value in the request; attributes like HttpOnly, Secure, and SameSite are metadata enforced by the browser and are not sent back as part of the Cookie header. The server must set attributes via Set-Cookie and inspect actual responses to verify that the browser receives the intended configuration.

Do not store passwords, long-lived access tokens, or sensitive data directly in cookies without an appropriate protective design. Cookies should generally contain a random, unpredictable, revocable session identifier verified on the server.

## 2. HttpOnly: Restricting JavaScript from Reading Cookies

When a cookie has the HttpOnly attribute, the browser prevents JavaScript from accessing the cookie value via document.cookie. This is especially useful for session cookies because an XSS vulnerability typically allows JavaScript code to run within the application's origin.

Example of a cookie without HttpOnly:

~~~http
Set-Cookie: session=abc123; Path=/; Secure; SameSite=Lax
~~~

JavaScript running on the page can read cookies without HttpOnly:

~~~js
const visibleCookies = document.cookie;
~~~

Session cookie with HttpOnly:

~~~http
Set-Cookie: session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

With this configuration, document.cookie does not return the session cookie. The browser still automatically sends that cookie in matching requests; HttpOnly does not prevent the browser from attaching the cookie to fetch/XHR requests or navigations.

### What HttpOnly Helps With and What It Does Not

HttpOnly reduces the ability of client-side scripts to directly read and steal cookie values. However:

- XSS can still perform actions with the user's privileges by sending same-origin requests; the browser still attaches the cookie automatically.
- XSS can read or alter page content, manipulate forms, and retrieve data that the current user is authorized to view.
- Cookies without HttpOnly, tokens in local storage, or other data can still be read by scripts.
- HttpOnly does not prevent CSRF, does not authenticate users, and does not protect the session if the server is compromised.
- HttpOnly does not encrypt the cookie and does not prevent users or their tools from managing cookies.

Therefore, set HttpOnly on session cookies and sensitive authentication cookies while continuing to prevent XSS using context-aware output encoding, template auto-escaping, safe DOM APIs, and sanitizers for rich HTML.

## 3. Secure: Sending Cookies Only Over Secure Connections

The Secure attribute instructs the browser to send the cookie only over a secure connection, typically HTTPS. This reduces the risk of cookies being exposed when requests travel over unencrypted HTTP connections.

Example:

~~~http
Set-Cookie: session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

If a session cookie lacks Secure, an insecure configuration or HTTP path could cause the cookie to be sent over an unencrypted connection. Anyone able to observe or intercept traffic could capture the cookie and hijack the session.

### Secure Does Not Replace System-Wide HTTPS

Secure is a browser-side attribute for a specific cookie. The application still needs to:

- Redirect HTTP to HTTPS and avoid serving login pages over HTTP.
- Use valid TLS with proper certificate and cipher suite configuration.
- Consider HTTP Strict Transport Security (HSTS) so browsers prefer HTTPS for the host.
- Avoid mixed content and insecure API endpoints.
- Ensure reverse proxies forward accurate scheme information to the application when the application creates cookies.

Secure does not encrypt cookie data in the database, does not protect against XSS, and does not prevent a cookie from being used if the session identifier has been leaked via logs, URLs, or other systems. For localhost environments, browsers have special handling for secure contexts; do not use local development exceptions as a reason to omit Secure in production.

## 4. SameSite: Controlling Cookies in Cross-Site Requests

SameSite is an attribute indicating whether the browser should send a cookie in requests initiated from another site. It helps mitigate CSRF because many forged requests from external pages will not carry the session cookie as same-site requests do.

Three common values:

| Value | General Behavior | Use Case |
|---|---|---|
| Strict | Does not send the cookie in most cross-site request contexts | Applications requiring strict policy that do not depend on cookies when users arrive from external links |
| Lax | Allows the cookie in certain safe top-level navigations from another site; blocks most other cross-site requests | Suitable baseline for many web session cookies |
| None | Allows the cookie in cross-site requests, subject to other browser policies | Integrations genuinely requiring cookies in iframes or cross-site flows |

Exact cookie-sending details depend on request type, browser, and current policies. Do not treat the table above as a substitute for integration testing on target browsers.

### SameSite=Strict

Strict restricts cookies more tightly in cross-site contexts. When a user clicks a link from an external site to open the application, a Strict cookie may not be sent on the initial navigation request. This can prevent the application from recognizing the session on first load, affecting deep-link experiences or external login flows.

Choose Strict when the application policy prioritizes minimizing cross-site cookie transmission and navigation flows, external links, SSO, and callbacks have been tested.

### SameSite=Lax

Lax is often a balanced choice for web application session cookies. Browsers may send the cookie on certain safe top-level navigations, typically GET, while restricting cookies on cross-site requests such as form POSTs or subresource requests.

Do not use GET to change state simply because SameSite=Lax typically permits certain cross-site GET navigations. GET should be safe and free of business side effects. Data-modifying actions require appropriate methods, CSRF protection, and authorization.

### SameSite=None

None allows cookies to be sent in cross-site contexts if other conditions permit. Modern browsers require SameSite=None cookies to also include Secure; for example:

~~~http
Set-Cookie: embedded-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=None
~~~

Only use None when functionality genuinely requires cross-site cookies, such as certain iframe integrations or embedded services. Also evaluate third-party cookie blocking policies, partitioning, and browser differences; SameSite=None does not guarantee third-party cookies will always be stored or sent.

When using None, strengthen CSRF tokens, check Origin/Referer where appropriate, validate requests server-side, and limit session privileges. Do not set None merely to fix a login bug without understanding which requests need cross-site cookies.

## 5. SameSite Is Not Equivalent to Same-Origin

Origin and site are two different concepts:

- **Origin** consists of scheme, hostname, and port.
- **Site** in the SameSite model is based on scheme and registrable domain (the schemeful site calculation); port does not create a new site.

Two subdomains can be different origins yet belong to the same site. For example, https://app.example.com and https://files.example.com are two different origins, yet they are generally considered the same site under the schemeful site model. Therefore, SameSite is not an isolation mechanism between subdomains of the same site.

If one subdomain is compromised or hosts a less-trusted application, requests from that subdomain may be treated as same-site and carry cookies depending on other attributes. Control subdomains, avoid issuing overly broad cookie Domains, and use Origin/CSRF token checks for sensitive actions.

SameSite also does not replace the Same-Origin Policy, CORS, or authorization. CORS governs under what policy scripts from another origin can read responses; SameSite affects whether the browser sends cookies; authorization determines whether an authenticated request is permitted to perform an action.

## 6. Secure Session Cookie Configuration

For a typical web application session cookie, a common baseline is:

~~~http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Choices to decide based on architecture:

- Secure: enabled in production when the application uses HTTPS.
- HttpOnly: enabled for session identifiers and sensitive authentication cookies.
- SameSite=Lax: common starting choice; switch to Strict if product flows allow, or None when a cross-site need has been evaluated.
- Path=/: sets cookie scope across the application if needed.
- Omit the Domain attribute if sharing cookies across subdomains is unnecessary; the cookie is then host-only.
- Set Max-Age or Expires matching the session lifecycle; sensitive sessions should have an expiration and server-side revocation mechanism.

Express example:

~~~js
res.cookie("session", sessionId, {
  httpOnly: true,
  secure: true,
  sameSite: "lax",
  path: "/",
  maxAge: 30 * 60 * 1000
});
~~~

In Express, maxAge is measured in milliseconds. Depending on the framework, option names and units may vary; read the documentation for the version in use and verify the final Set-Cookie header. Do not assume framework defaults fit every environment.

## 7. Cookie Prefixes __Host- and __Secure-

Modern browsers support certain cookie name prefixes with mandatory conditions:

- __Secure-: the cookie must be set from a secure origin and have the Secure attribute.
- __Host-: the cookie must be set from a secure origin, have Secure, have Path=/, and have no Domain attribute.

Example:

~~~http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The __Host- prefix binds the cookie to a specific host, preventing a subdomain from setting a same-named cookie with a broad Domain scope to overwrite it in browsers that support and enforce prefixes. Do not add Domain=.example.com to a __Host- cookie; doing so violates the prefix condition and browsers must reject the cookie.

Prefixes are an additional layer of defense depending on browser support. Attributes must still be set explicitly, host/path/domain verified, and prefixes must not be used as a substitute for session management.

## 8. Domain and Path: Limiting Cookie Scope

Cookies can have Domain and Path attributes that determine which hosts/paths qualify for the browser to send the cookie.

- If Domain is omitted, the cookie is host-only and is sent only to the host that set it.
- If Domain=example.com is set, the cookie can be sent to that domain and matching subdomains.
- Path=/account restricts the cookie to paths starting with the matching scope; Path is not a reliable security boundary for isolating applications.

Do not set a broader Domain than necessary. Sharing cookies across multiple subdomains increases the number of components that can affect the cookie and can create cookie-tossing or naming-collision risks. Prefer host-only cookies; if sharing is needed, evaluate all subdomains and DNS/hosting controls.

Path is primarily a request-selection mechanism, not a substitute for SameSite, authorization, or origin isolation. Applications on the same host should not rely on Path to protect a session from another application running under the same origin.

## 9. CSRF: SameSite Is One Layer, Not the Entire Solution

CSRF occurs when a browser sends a request carrying a user's credentials to an application without the user intending to perform that action. Cookies automatically attached by the browser are part of that attack surface.

SameSite reduces some cross-site requests carrying cookies, but does not eliminate all cases:

- Same-site requests from another subdomain may still carry cookies.
- Certain safe top-level navigations are still allowed by Lax.
- The application might have state-changing endpoints accessible via GET.
- Older browsers or integrations may behave differently.
- Requests from a compromised environment or same-site XSS may not be blocked by SameSite.

For state-changing actions, combine:

1. Unpredictable CSRF tokens bound to the session or request by design.
2. Origin and/or Referer checks for appropriate requests.
3. Using GET/HEAD only for non-state-changing operations.
4. Server-side authentication and authorization for every action.
5. SameSite appropriate to the product flow.
6. Additional confirmation for sensitive actions such as changing email, password, or payment methods.

Do not treat the presence of a SameSite cookie on a request as proof that the user intended to perform the action.

## 10. Deleting and Rotating Cookies Properly

On logout or session revocation, the server must invalidate the session server-side and send an expired cookie with the matching scope. To delete a cookie, Path and Domain must match the cookie being deleted; if cookies previously had different scopes, each corresponding cookie must be handled.

Example:

~~~http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
~~~

Deleting the browser-side cookie without revoking the session on the server may be insufficient if the cookie value has been copied elsewhere. Conversely, revoking the session on the server makes the old cookie invalid even if the browser still retains it. After login, privilege escalation, or credential changes, consider rotating the session identifier to mitigate session fixation and limit the impact of old sessions.

Do not log session cookie values in logs, URLs, analytics, or error messages. When investigation is needed, use a hashed session ID or a correlation ID that cannot be used to authenticate.

## 11. Common Mistakes

| Mistake | Why It Is Insecure or Incorrect | Remediation |
|---|---|---|
| Not enabling HttpOnly on session cookies | XSS can directly read the cookie value via JavaScript | Enable HttpOnly on sensitive authentication cookies |
| Assuming HttpOnly blocks XSS | Scripts can still send requests using the user's session | Prevent XSS and reduce session privileges |
| Not enabling Secure | Cookies can be sent over insecure connections | Use HTTPS and Secure in production |
| Assuming Secure encrypts cookies everywhere | Secure only controls browser transmission over a secure channel | Protect logs, storage, and server sessions separately |
| Using SameSite=None without Secure | Modern browsers generally reject the cookie | Pair None with Secure and test browsers |
| Using Strict without testing SSO/deep links | Cookies may not be sent on initial navigation from external sites | Choose policy based on actual flows |
| Using Lax and allowing GET to change state | Cross-site GET navigations can still carry cookies | Keep GET side-effect-free; use CSRF tokens for state-changing actions |
| Believing SameSite prevents all CSRF | Same-site subdomains, XSS, and certain flows can still send cookies | Combine CSRF tokens, Origin checks, and authorization |
| Setting a broad Domain for all subdomains | Expands cookie scope and increases risks from subdomains | Prefer host-only cookies |
| Deleting cookies only on the browser | Server-side session may still remain valid | Revoke session on the server and delete cookie with matching scope |

## 12. Testing Cookie Attributes

Testing must inspect the Set-Cookie header in actual responses and browser behavior, not just check configuration in source code. Cover login, refresh, SSO, iframes, logout, expiration, and HTTP/HTTPS environments.

Test matrix:

| Case | Expected Result |
|---|---|
| Successful login | Session cookie has HttpOnly, Secure, and SameSite per policy |
| JavaScript reads document.cookie | HttpOnly session cookie is not visible |
| Request over HTTPS | Browser sends the cookie matching domain/path/SameSite |
| Request over HTTP | Secure cookie is not sent under normal browser behavior |
| Cross-site POST request | Lax/Strict cookie is not sent per corresponding policy |
| Cross-site top-level GET navigation | Verify Lax behavior and login/deep-link experience |
| SameSite=None cookie | Includes Secure and check browser third-party cookie policy |
| Iframe or SSO | Flow works properly with selected SameSite; CSRF protection present |
| Other subdomain | Host-only cookie is not sent to a subdomain outside the host |
| Logout | Session is revoked on the server and cookie deleted with matching Path/Domain |
| Session rotation | Old identifier is invalidated after login or privilege change |
| Proxy/TLS termination | Final response still retains Secure and required attributes |

In browser DevTools, inspect the Application/Storage tab to check cookie flags and the Network tab to inspect Set-Cookie alongside request Cookie headers. Automate tests with target browsers to confirm cross-site behavior; do not rely solely on unit tests of cookie-creation functions.

## 13. Review Checklist

- [ ] Session identifier is a random value containing no sensitive data and is revocable on the server.
- [ ] Sensitive authentication cookies have HttpOnly.
- [ ] Production cookies have Secure and the application uses HTTPS.
- [ ] SameSite is explicitly set per requirements; Lax is a common baseline, Strict/None have clear justification.
- [ ] SameSite=None is always paired with Secure and tested on target browsers.
- [ ] SameSite is not treated as the sole CSRF defense; state-changing actions have appropriate CSRF tokens/Origin checks.
- [ ] GET/HEAD do not perform business state changes.
- [ ] Host-only cookies are preferred; Domain and Path are expanded only when required.
- [ ] Consider the __Host- prefix for session cookies if supported by the architecture.
- [ ] Max-Age/Expires match session lifecycle and revocation policy.
- [ ] Logout revokes the session on the server and deletes the cookie with matching Path/Domain.
- [ ] Session identifiers are rotated after login or appropriate privilege changes.
- [ ] Cookies/session IDs are never written to logs, URLs, or analytics.
- [ ] Set-Cookie headers and actual behavior are tested through proxy/CDN, HTTPS, SSO, and iframes.

## Conclusion

HttpOnly, Secure, and SameSite protect three different aspects of cookies. HttpOnly prevents JavaScript from directly reading session cookies but does not stop XSS from sending requests with the user's privileges. Secure restricts browsers to sending cookies over secure connections but does not replace HTTPS or protect cookies at rest. SameSite mitigates some cross-site requests with cookies but does not replace CSRF tokens, Origin checks, and authorization. Set these attributes explicitly for authentication cookies, prefer host-only and the __Host- prefix when appropriate, manage session lifecycles on the server, and test browser behavior across login, SSO, iframe, logout, and cross-site request flows.
