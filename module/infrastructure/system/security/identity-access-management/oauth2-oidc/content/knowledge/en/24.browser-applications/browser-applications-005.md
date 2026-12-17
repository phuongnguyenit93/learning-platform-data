# HttpOnly, Secure, and SameSite Cookies

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps learners distinguish OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, and understand authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This lesson focuses on three crucial cookie attributes when a browser stores session information: **HttpOnly**, **Secure**, and **SameSite**. They address different risks and must be configured alongside Domain, Path, cookie expiration, CSRF defenses, and how the application manages sessions.

In web architectures using OIDC, the browser typically receives an application session cookie after signing in. That cookie may contain a random session identifier; session data and tokens are kept on the server. Proper cookie configuration reduces the risk of JavaScript stealing the session identifier, prevents sending cookies over insecure connections, and controls when the browser sends cookies in cross-site requests.

After this lesson, learners will be able to:

- Explain the purpose and limitations of HttpOnly, Secure, and SameSite.
- Choose SameSite Strict, Lax, or None according to actual navigation flows.
- Distinguish same-site from same-origin.
- Design host-only session cookies, limit Domain/Path, and use appropriate cookie prefixes.
- Understand the impact of SameSite on OIDC redirects and the form_post response mode.
- Combine cookie attributes with CSRF defenses and XSS protections.
- Manage the cookie lifecycle, session rotation, logout, and browser testing.

The scope covers general web security protocols and architectures applicable to SPAs, BFFs, web apps, and OIDC clients. No Java-, Spring-, or Spring Security-specific guidance is used.

## 2. How Browsers Handle Cookies

A cookie is a small piece of data that a server instructs the browser to store and send back in matching requests. The server issues cookies via the Set-Cookie header; the browser sends eligible cookies in the Cookie header.

Example of a server creating a session cookie:

    Set-Cookie: app_session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax

In subsequent requests, the browser may send:

    Cookie: app_session=RANDOM_OPAQUE_VALUE

Cookies can be used for:

- A session identifier to associate requests with a server-side login session.
- UI or language preferences.
- Temporary state supporting a workflow.
- Certain credentials per the application's security design.

For login sessions, prefer a cookie containing an opaque, random, unpredictable value; the server looks up the corresponding session state in its store. Do not embed access tokens, refresh tokens, or sensitive profile data inside a cookie merely because the cookie is marked HttpOnly.

A cookie does not by itself prove the user is logged in. The server must verify the session identifier, session status, expiration, permissions, and relevant conditions before processing requests.

## 3. HttpOnly: Restricting JavaScript from Reading Cookies

The **HttpOnly** attribute instructs the browser to block standard JavaScript APIs—such as document.cookie—from accessing the cookie.

Example:

    Set-Cookie: app_session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax

### 3.1. What Does HttpOnly Protect?

If a page suffers from Cross-Site Scripting (XSS), malicious scripts executing within the application's origin normally cannot read an HttpOnly cookie's value directly via document.cookie. This reduces the attacker's ability to exfiltrate the session identifier and replay it from another machine.

For login session cookies, HttpOnly should always be enabled. It is especially useful when the browser automatically attaches cookies per cookie rules and JavaScript does not need to read the cookie value to send requests.

### 3.2. HttpOnly Does Not Stop XSS from Performing Actions

HttpOnly does not prevent a malicious script running on the page from sending requests to the application. The browser will still automatically attach matching HttpOnly cookies to eligible requests, including requests initiated with fetch or XMLHttpRequest.

Therefore, XSS can still:

- Read page content visible to the user.
- Send requests on behalf of the user within the active session.
- Modify data the user is permitted to modify.
- Read responses accessible to same-origin scripts.
- Execute business actions if the server lacks additional controls.

HttpOnly reduces direct cookie theft risk; it does not replace XSS prevention through output encoding, sanitization, Content Security Policy, dependency controls, and other appropriate measures.

### 3.3. When Does JavaScript Need to Read a Cookie?

Some designs use a cookie holding a CSRF token rather than a session credential and allow JavaScript to read that token to send it in a separate header. When using this pattern, the CSRF cookie may omit HttpOnly, but it must be designed separately and must not contain the session identifier or access token.

Do not remove HttpOnly from a login cookie merely so JavaScript can read the session ID. If the UI needs login state, provide minimal non-credential state via a server-side endpoint or application state.

## 4. Secure: Sending Cookies Only Over Secure Connections

The **Secure** attribute instructs the browser to send the cookie only over a secure connection, normally HTTPS.

Example:

    Set-Cookie: app_session=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax

Without Secure, a cookie could be sent over plain HTTP in situations matching browser rules. Attackers able to observe or intercept network traffic can capture the session identifier if the application allows transmitting cookies over unencrypted connections.

### 4.1. Secure Requires HTTPS Everywhere

The application must:

- Redirect HTTP to HTTPS at the appropriate edge.
- Use HTTPS for all pages and endpoints receiving session cookies.
- Configure HSTS after confirming all relevant domains and subdomains support HTTPS.
- Avoid mixed content and login/logout endpoints over HTTP.
- Ensure reverse proxies/load balancers forward accurate scheme information to the application.

Secure does not encrypt cookie contents in the browser's storage and does not protect cookies from malware or privileged extensions on the device. Nor does it replace TLS certificate validation.

### 4.2. Secure Is Not a Server Authentication Mechanism

Secure governs whether the browser sends a cookie over a secure connection. The browser must still validate TLS certificates and hostnames. Applications must never treat the presence of the Secure attribute as proof that a request came from the legitimate user or server.

## 5. SameSite: Controlling Cookie Transmission in Cross-Site Requests

The **SameSite** attribute controls whether the browser sends a cookie when a request is initiated from another site. A key goal is mitigating certain forms of Cross-Site Request Forgery (CSRF), since browsers may automatically attach login cookies to target websites.

Three common values:

- **Strict:** the browser sends the cookie only in same-site contexts.
- **Lax:** the browser allows the cookie in same-site requests and certain safe top-level cross-site navigations, typically GET.
- **None:** allows the cookie in cross-site contexts, but the cookie must also have Secure.

If SameSite is omitted, modern browsers typically apply a default equivalent to Lax, though specifics can vary by browser and compatibility policies. Sensitive session cookies should declare the attribute explicitly rather than relying on defaults.

## 6. Same-Site Differs from Same-Origin

Same-origin evaluates scheme, host, and port. Same-site is based on scheme and registrable domain per browser site rules; ports do not create distinct sites. Consequently, two origins can differ while still being same-site.

Example:

| URL | Relationship |
|---|---|
| https://app.example.com | Application origin |
| https://api.example.com | Different origin, yet usually same-site with app.example.com |
| https://login.example.net | Cross-site |
| http://app.example.com | Different scheme; schemeful same-site treats it as cross-site relative to HTTPS |

SameSite is not a CORS policy and does not decide whether JavaScript can read responses. CORS controls cross-origin response access; SameSite governs cookie transmission by site context. The two mechanisms solve different problems.

## 7. SameSite=Strict

Strict is the most restrictive mode. The browser does not send the cookie on requests initiated from another site, even when a user clicks a link from an external website to navigate to the application.

Suitable when:

- The cookie protects a sensitive area and the app does not need to preserve state immediately on arrival from an external site.
- The workflow can require users to open the application from a same-site page first.
- The application has thoroughly tested impacts on federated logins and callbacks.

Limitations:

- Users clicking links from emails or external websites may land on the application unauthenticated on the initial request.
- OIDC flows returning from an OP to an RP may omit required session/correlation cookies.
- Some payment, affiliate, or external integration flows may break.

Strict is not a good universal default for every OIDC RP. Choose it only after testing all cross-site navigation flows.

## 8. SameSite=Lax

Lax is typically the balanced choice for web application session cookies. The browser sends the cookie on same-site requests and permits it on certain safe top-level cross-site navigations, normally GET.

Example: a user on a search engine clicks a GET link to https://app.example.com. The browser can send a Lax cookie on this top-level navigation.

Lax cookies usually work well with the OIDC Authorization Code Flow using response mode query: the OP redirects the browser back to the RP's redirect URI via a top-level GET with the authorization code and state. Session/correlation cookies can be sent in this scenario when browser conditions are met.

However, Lax normally does not send cookies on cross-site POST requests. This matters for OIDC response_mode=form_post, where the OP delivers the authorization response via a form POST from the OP's site to the RP.

Some browsers previously applied special compatibility grace periods for newly created cookies without an explicit SameSite attribute. Do not rely on such exceptions or grace periods as security guarantees.

## 9. SameSite=None

None permits browsers to send cookies in cross-site contexts subject to other cookie rules. Any cookie with SameSite=None must also carry Secure.

Example:

    Set-Cookie: oidc_transaction=RANDOM_VALUE; Path=/; Secure; HttpOnly; SameSite=None; Max-Age=300

None may be needed for a short-lived transaction cookie when OIDC responses arrive via cross-site POST (form_post), or for explicitly designed iframe/cross-site integrations.

### 9.1. None Increases CSRF Defense Requirements

A None cookie can be sent in broader cross-site contexts. If that cookie authenticates requests or binds sensitive state, the application needs proper CSRF protection:

- Synchronizer tokens or signed double-submit tokens per an appropriate model.
- Checking Origin and/or Referer per policy.
- Requiring appropriate HTTP methods for state-changing actions.
- Never executing sensitive actions based solely on a request automatically carrying a cookie.
- Restricting accepted endpoints and payloads.

SameSite=None does not guarantee browsers will send the cookie in every environment. Third-party cookie blocking, tracking prevention, and browser privacy modes can block cross-site cookies, especially inside iframes.

### 9.2. Do Not Switch the Main Session Cookie to None Just to Fix Callbacks

If an OIDC callback using form_post fails to receive a Lax cookie, do not immediately switch the main session cookie to None without assessing CSRF. Instead, separate a short-lived transaction cookie from the application session cookie, or choose a top-level GET response mode if supported by the OP and design.

A transaction cookie must be short-lived, random, single-use, and contain only a reference to a server-side transaction. State, nonce, and PKCE must still be verified per OIDC/OAuth; cookies do not replace those mechanisms.

## 10. Impact of Cookies on OIDC Login

In the Authorization Code Flow, the browser travels from the RP to the OP and returns to the RP's redirect URI. Cookie SameSite determines whether RP cookies are included on the return request.

### 10.1. Response Mode query

Simple flow:

    Browser -> RP: initiate login
    RP -> Browser: redirect to OP
    Browser -> OP: authenticate user
    OP -> Browser: top-level GET redirect to RP callback
    Browser -> RP: GET /callback?code=...&state=...

With top-level GET navigation, SameSite=Lax cookies are usually sent. The RP must still verify state, PKCE verifier, issuer, and perform code exchange/token verification per protocol.

### 10.2. Response Mode form_post

form_post flow:

    Browser -> RP: initiate login
    RP -> Browser: redirect to OP
    Browser -> OP: authenticate user
    OP -> Browser: return auto-submitting HTML form
    Browser -> RP: POST /callback with code and state

This is a cross-site POST from the OP to the RP. SameSite=Lax cookies are usually omitted from this request. If the RP relies on a session cookie to look up the login transaction, the callback can fail.

Options:

- Use query/top-level GET response mode if aligned with security requirements and supported by the OP.
- Use a dedicated short-lived correlation cookie with SameSite=None; Secure after evaluating CSRF and browser compatibility.
- Store transactions server-side and design an appropriate state/nonce/PKCE correlation mechanism that does not rely on a blocked main session cookie.

Never disable state or PKCE to make a callback work. Never accept a callback solely because it hits the right URL.

### 10.3. Cookies Do Not Replace state, nonce, or PKCE

Each mechanism serves a distinct purpose:

| Mechanism | Role |
|---|---|
| RP session cookie | Associates requests with the application session |
| state | Binds the authorization response to the RP-initiated transaction and helps prevent CSRF in the flow |
| nonce | Binds the ID token to the OIDC authentication request |
| PKCE | Binds the authorization code to the client holding the code_verifier |
| SameSite | Restricts the browser from sending cookies in certain cross-site contexts |
| CSRF token | Proves a state-changing request carries an anti-forgery token per application design |

Do not substitute one mechanism for another. A callback with a valid cookie still needs state and PKCE; a request with a valid state still needs session verification and protocol checks.

## 11. Domain and Path: Limiting Cookie Scope

### 11.1. Omit Domain to Create Host-Only Cookies

When Domain is omitted, the cookie is host-only and is sent solely to the host that set it. This is generally the safer choice for session cookies.

For example, if app.example.com sets a cookie without Domain, it will not automatically be sent to api.example.com or blog.example.com.

If Domain=example.com is set, the cookie can be sent to matching subdomains. This expands the trust boundary and increases risk if another subdomain is compromised or hosts a less-trusted application.

Do not declare a broad Domain merely to share a session cookie across subdomains. If applications need shared state, design a dedicated SSO/session mechanism instead of exposing login cookies across the entire domain.

### 11.2. Path Is Not a Security Boundary

Path restricts which URLs receive the cookie, but Path should not be considered a security boundary between applications on the same host. Same-origin applications have numerous ways to access data or endpoints across paths.

Set Path=/ for application-wide session cookies. If a sub-application needs separate cookies, separate hosts and sessions appropriately rather than relying on Path to isolate untrusted components.

## 12. The __Host- and __Secure- Cookie Prefixes

Modern browsers support prefixes that enforce stricter cookie constraints.

### 12.1. __Host-

A cookie starting with __Host- must satisfy:

- Has the Secure attribute.
- Has Path=/.
- Has no Domain attribute.

Example:

    Set-Cookie: __Host-app_session=RANDOM_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax

This prefix locks the cookie to the host that set it and prevents subdomains from setting a cookie with the same name and a broader Domain scope in browsers supporting prefix rules.

### 12.2. __Secure-

A cookie starting with __Secure- must have the Secure attribute. This prefix indicates the cookie may only be set from a secure context, but unlike __Host-, it does not enforce host-only scoping and Path=/.

Where compatible with the application architecture, prefer __Host- for secure session cookies. Test browser support and do not treat prefixes as replacements for HttpOnly, SameSite, or session validation.

## 13. Reference Session Cookie Configuration

For a web app/BFF using server-side sessions, a common configuration is:

    Set-Cookie: __Host-app_session=OPAQUE_RANDOM_SESSION_ID;
      Path=/;
      Secure;
      HttpOnly;
      SameSite=Lax;
      Max-Age=1800

Meaning:

- OPAQUE_RANDOM_SESSION_ID contains no user data and is unpredictable.
- Secure restricts transmission to HTTPS.
- HttpOnly stops JavaScript from reading the session cookie directly.
- SameSite=Lax mitigates some CSRF requests while supporting top-level GET navigations.
- Path=/ applies across the host.
- Omitting Domain keeps the cookie host-only; the __Host- prefix enforces this.
- Max-Age bounds browser cookie lifetime; the server must still enforce session expiration independently.

Specific lifetimes depend on risk, sensitivity, and UX. Do not use long-lived cookies as a substitute for refresh-token policies or session lifecycles.

For a short-lived OIDC transaction cookie needing cross-site POST, consider:

    Set-Cookie: __Secure-oidc_tx=RANDOM_TRANSACTION_REFERENCE;
      Path=/;
      Secure;
      HttpOnly;
      SameSite=None;
      Max-Age=300

This transaction cookie is illustrative only. It must be bound to a server-side transaction, short-lived, and contain no tokens. If using the __Host- prefix, you must set Path=/ and omit Domain; __Secure- does not mandate host-only.

## 14. CSRF: Why Automatically Sent Cookies Must Be Protected

Browsers automatically attach cookies when requests satisfy domain, path, secure, and SameSite conditions. This convenience for session-based authentication also creates opportunities for CSRF.

Scenario:

1. Alice signs into bank.example.com and her browser stores a session cookie.
2. Alice visits a website controlled by an attacker.
3. That site triggers a request to bank.example.com.
4. If the browser sends the cookie and the server does not verify the request source, the action may execute under Alice's session.

SameSite reduces cross-site cookie transmission, yet it is not a standalone defense:

- Use CSRF tokens for state-changing requests.
- Check Origin/Referer per policy.
- Use POST/PUT/PATCH/DELETE for state-changing operations, never GET.
- Validate Content-Type and custom headers per API contract.
- Design endpoints never to execute actions merely because a browser loads a URL.
- Keep SameSite as strict as business flows permit.

Do not treat CORS as sufficient CSRF defense. Requests can still be submitted even when the attacker cannot read the response.

## 15. XSS and Cookies: Additional Defense Layers

HttpOnly hinders reading cookies via JavaScript, yet XSS can still exercise the page's privileges. Therefore, cookie security must accompany content security:

- Contextually escape/encode output for HTML, attribute, URL, or JavaScript contexts.
- Sanitize untrusted HTML whenever the app must render rich text.
- Use Content Security Policy to restrict script sources and inline scripts as designed.
- Consider Trusted Types to mitigate DOM XSS in supported browsers.
- Control dependencies and third-party scripts.
- Keep tokens, session identifiers, and secrets out of the DOM, URLs, and client-side logs.
- Restrict session permissions and lifetimes.

Once an attacker executes JavaScript in the application's origin, they can perform many actions with the user's rights even without reading the cookie. Thus, HttpOnly reduces the impact of certain credential thefts without making XSS harmless.

## 16. Session and Cookie Lifecycle

A cookie is merely a transport for the session identifier; the server decides whether a session remains valid.

Upon successful login:

1. Authenticate the user via OIDC and validate the ID token per protocol rules.
2. Generate a new, random, unpredictable session identifier.
3. Do not retain a pre-login session ID if session fixation is possible.
4. Store session state server-side bound to the appropriate subject/issuer/client.
5. Issue the cookie with Secure, HttpOnly, SameSite, and appropriate Domain/Path scope.

During active use:

- Validate server-side session state on every authenticated request.
- Enforce idle timeouts and absolute lifetimes.
- Rotate the session ID after privilege changes or significant security events.
- Require re-authentication for sensitive actions when warranted.
- Never trust browser-supplied user/role claims.

On logout:

1. Invalidate the server-side session record.
2. Revoke associated refresh tokens or tokens per policy.
3. Delete the cookie via Set-Cookie with matching name, Domain/Path, and attributes.
4. Do not rely solely on browser closure or cookie expiration.

Example of deleting a host-only cookie:

    Set-Cookie: __Host-app_session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax

Cookie deletion must match the original cookie's scope. If the old cookie had a different Domain or Path, target those exact attributes; setting a new cookie with a different Path will not delete the old one.

## 17. SPAs, BFFs, and Choosing Where to Hold Tokens

### 17.1. SPAs Holding Tokens in the Browser

An SPA can hold access tokens in memory and send them in the Authorization header. In this model, APIs do not necessarily use session cookies to authenticate requests, though the app may still use cookies for other purposes.

If an SPA stores access tokens or refresh tokens in JavaScript-readable storage, XSS can steal them. HttpOnly does not protect tokens located in localStorage or JavaScript memory.

### 17.2. BFF Holding Tokens Server-Side

A BFF executes the OIDC flow, retains access tokens/refresh tokens server-side, and issues a session cookie to the browser. The browser only needs an opaque session cookie:

    Browser -- HttpOnly/Secure/SameSite cookie --> BFF
    BFF -- access token --> Resource API

Advantages:

- JavaScript never needs to read refresh tokens.
- Tokens remain in a controllable server-side environment.
- Cookies can be HttpOnly and host-only.
- The BFF can centrally manage refresh rotation, session invalidation, and logout.

Because cookie authentication is still sent automatically by the browser, the BFF requires CSRF protection. SameSite is an additional layer, not a replacement for CSRF checks on sensitive operations.

### 17.3. Choose Cookie Settings by Flow, Not Habit

No single SameSite setting fits every application. List your flows first:

- Top-level GET navigations from OP to RP.
- OIDC callbacks via cross-site POST.
- Same-site API calls across subdomains.
- Iframes or third-party integrations.
- Logout redirects and front-channel logout.
- Payment forms or callbacks from external providers.

Then choose Strict/Lax/None for each specific cookie. You can use Lax for the main session cookie and None for a short-lived transaction cookie; not all cookies need identical settings.

## 18. Common Misconfigurations

| Mistake | Risk or Symptom | Fix |
|---|---|---|
| Session cookie lacks Secure | May be transmitted over plain HTTP | Serve only over HTTPS and enable Secure |
| Session cookie lacks HttpOnly | Scripts can read the session identifier | Enable HttpOnly; defend against XSS independently |
| SameSite=None without Secure | Modern browsers may reject the cookie | Combine None; Secure |
| Using Strict for all cookies | Callbacks or external links may lose the cookie | Test OIDC flows; consider Lax or a separate transaction cookie |
| Using Lax with form_post callbacks | Cookie omitted on cross-site POST | Use an appropriate response mode or a None; Secure transaction cookie |
| Omitting SameSite | Behavior depends on browser defaults | Declare explicitly per cookie purpose |
| Setting Domain=example.com for all sessions | Cookie shared across multiple subdomains | Omit Domain to create host-only cookies when possible |
| Treating Path as a security boundary | Same-host apps still pose cross-interaction risks | Separate hosts/sessions; do not rely on Path for isolation |
| Using JS-readable cookies as session credentials | XSS can steal the credential | Use HttpOnly cookies or a BFF |
| Deleting cookie without revoking server-side session | Copied cookies remain usable | Invalidate the server-side session record |
| Relying solely on SameSite for CSRF defense | Certain same-site flows or browser behaviors remain risky | Use CSRF tokens and Origin checks |
| Switching session cookie to None to fix callbacks | Expands CSRF surface | Scope cross-site only to required transaction cookies |
| Assuming HttpOnly blocks all XSS actions | Scripts can still issue in-session requests | Prevent XSS and limit session permissions |

## 19. Cookie Verification Checklist

- [ ] Session cookie has Secure.
- [ ] Session cookie has HttpOnly.
- [ ] SameSite is explicitly declared and matches real browser flows.
- [ ] Session cookie is host-only by omitting Domain unless subdomain sharing is required.
- [ ] Path is set appropriately; Path is not treated as a security boundary.
- [ ] Consider the __Host- prefix for host-only session cookies.
- [ ] SameSite=None always pairs with Secure.
- [ ] Cross-site transaction cookies are short-lived and contain no tokens.
- [ ] Both GET and form_post OIDC callbacks have been tested separately.
- [ ] state, nonce, and PKCE are verified independently of cookies.
- [ ] CSRF token/Origin checks are enforced for state-changing operations as appropriate.
- [ ] XSS defenses are implemented; never rely solely on HttpOnly.
- [ ] Session ID is regenerated after login and rotation-triggering events.
- [ ] Server enforces idle timeout, absolute lifetime, and session invalidation.
- [ ] Logout deletes cookies with matching Domain/Path and invalidates server-side sessions.
- [ ] Full cookies or session identifiers are never written to logs.
- [ ] Tested across browsers and privacy/tracking prevention settings used by target users.

## 20. Practice Exercises

1. A login cookie has Secure and HttpOnly but omits SameSite. Analyze what browser behavior may apply and how to make the configuration explicit.
2. An SPA uses OIDC response_mode=form_post, while its session cookie uses SameSite=Lax. Explain why the callback may fail to find the transaction and propose two design solutions.
3. A team sets Domain=example.com to share cookies between app.example.com and blog.example.com. Analyze the risk if the blog is a lower-trust application.
4. A page has an XSS flaw, yet the session cookie is HttpOnly. List actions an attacker can still take and additional defenses needed.
5. An API updates a shipping address via GET. Analyze the CSRF risk even when the cookie has SameSite=Lax.
6. Design a session cookie using the __Host- prefix and explain each attribute.
7. After logout, the browser deleted the cookie, yet the session store kept the session active. Describe how an attacker could exploit a copied cookie.
8. Compare an SPA holding tokens itself against a BFF using an HttpOnly/Secure/SameSite session cookie. State trade-offs regarding CSRF, XSS, and token operations.

## 21. Key Terms to Remember

| Term | Meaning |
|---|---|
| Cookie | Data stored by the browser and returned per cookie rules |
| Set-Cookie | HTTP response header used to create/update cookies |
| HttpOnly | Prevents normal JavaScript from reading the cookie |
| Secure | Sends the cookie only over secure connections |
| SameSite | Controls cookie transmission in same-site/cross-site contexts |
| Strict | Most restrictive SameSite mode |
| Lax | Allows same-site and certain top-level cross-site safe navigations |
| None | Allows cross-site per browser policy; requires Secure |
| Host-only cookie | Cookie without Domain, scoped only to the host that created it |
| Domain | Host/subdomain scope allowed to receive the cookie |
| Path | Request path scope for sending the cookie; not a security boundary |
| __Host- | Cookie prefix requiring Secure, Path=/, and no Domain |
| __Secure- | Cookie prefix requiring Secure |
| CSRF | Attack exploiting automatic browser credential sending to forge requests |
| XSS | Injecting and executing untrusted scripts within the application's origin |
| BFF | Backend for Frontend, holding tokens server-side and serving the browser |
| Session fixation | Attack exploiting a session identifier preserved across login |

HttpOnly, Secure, and SameSite protect different aspects of cookies. HttpOnly restricts JavaScript from reading credentials; Secure enforces encrypted transport; SameSite reduces automatic cross-site transmission. Strong configurations also require host-only scoping, session lifecycle management, CSRF defense, and XSS prevention. With OIDC, test GET and form_post callbacks separately, keep state/nonce/PKCE in their proper roles, and permit cross-site transmission only for cookies that genuinely require it.