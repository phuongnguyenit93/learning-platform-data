# SameSite attribute

## 1. What is SameSite?

**SameSite** is an HTTP cookie attribute that helps browsers decide whether a cookie should be sent with requests originating in same-site or cross-site contexts. Its primary security goal is to reduce the risk of **Cross-Site Request Forgery (CSRF)**: an external website tricking a user's browser into sending a request to an application where the user is logged in, causing the session cookie to be attached automatically.

SameSite is a **browser-enforced** policy. The server sends the attribute in the `Set-Cookie` header; the browser stores the cookie with that policy and applies it when deciding whether to send the cookie. The server must still validate the session and check permissions on every request. SameSite does not encrypt the cookie, does not verify user identity, does not prevent XSS, and does not replace other CSRF defenses.

Three main values:

- **Strict:** sends the cookie only in same-site contexts.
- **Lax:** sends in same-site contexts and certain top-level navigations from other sites using safe methods, typically GET.
- **None:** allows the cookie to be sent in cross-site contexts if other conditions are met; the cookie must have Secure in modern browsers.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, SameSite ties directly to session cookie protection, browser trust boundaries, federated login, and CSRF prevention. You must accurately understand the concepts of site, origin, navigation, fetch, iframe, and login callbacks to choose a policy without inadvertently breaking authentication flows.

After this lesson, learners can:

- Distinguish site from origin and understand schemeful same-site.
- Explain the behavior of Strict, Lax, and None.
- Choose an appropriate SameSite value for session cookies and transaction cookies.
- Analyze the impact on form POSTs, fetch, iframes, and OAuth/OIDC/SAML callbacks.
- Understand the limitations of SameSite against CSRF, XSS, and third-party cookie restrictions.
- Test cookie behavior in real browsers and design safe fallbacks.

## 2. Site and origin are not the same concept

To understand SameSite, you must first distinguish **site** and **origin**.

- **Origin** is defined by scheme, hostname, and port. For example, `https://app.example.test:443` and `https://api.example.test:443` are two different origins because the hostnames differ.
- **Site** in the schemeful same-site model is defined by scheme and registrable domain (typically eTLD+1 per the Public Suffix List). Port is not a component that differentiates sites. For example, two hostnames under `example.test` can be same-site if they share the same scheme.

| URL A | URL B | Same origin? | Same site? |
| --- | --- | --- | --- |
| https://app.example.test | https://app.example.test | Yes | Yes |
| https://app.example.test | https://api.example.test | No | Usually yes |
| https://app.example.test | http://app.example.test | No | No under schemeful same-site |
| https://app.example.test | https://other.test | No | No |
| https://shop.example.test | https://evil.example.test | No | Usually yes, even though they are different origins |

The examples use fictional domains for illustration. The registrable domain depends on the Public Suffix List; simply taking the last two labels of a hostname is not always accurate. For instance, domains under a public suffix like `co.uk` follow specific registrable domain rules.

### 2.1. Why does scheme also matter?

The **schemeful same-site** model distinguishes HTTP and HTTPS. Consequently, an HTTPS page and an HTTP page on the same hostname can be treated as cross-site in the SameSite cookie context. This reduces certain risks where insecure content might interact with secure pages.

Applications should move all flows to HTTPS, enable HSTS appropriately, and avoid serving the same authenticated application over HTTP. Do not design around the assumption that HTTP and HTTPS are always treated as the same site.

### 2.2. Same-site does not mean same-origin

Suppose an application has:

- https://app.example.test — frontend.
- https://api.example.test — API.
- https://untrusted.example.test — a sub-application operated by another team.

The three addresses may be same-site, yet they are different origins. SameSite=Lax or Strict cookies may be sent in requests across same-site contexts depending on cookie conditions; however, SameSite does not stop JavaScript in another origin from calling the API if other browser mechanisms permit.

This is a critical limitation: **SameSite is not an isolation boundary between subdomains**. A compromised subdomain can generate same-site requests to the main application. Therefore, host-only cookies, Origin/CSRF token checks, authorization, and subdomain controls are necessary.

### 2.3. Cookie Domain and SameSite are two separate attributes

The Domain attribute determines which hostnames can receive the cookie; SameSite determines whether the cookie is sent in a given site context.

- Cookies without Domain are typically host-only, sent only to the host that set the cookie.
- Cookies with a broad Domain like `example.test` can be sent to many matching subdomains.
- SameSite=Lax does not narrow Domain scope.
- SameSite=Strict likewise does not replace restricting the cookie to a single host.

For session cookies, host-only cookies and minimal required scope should generally be used. Avoid setting a broad Domain just so frontend and API can both read one cookie; a BFF design or same-host endpoint can simplify boundaries.

## 3. The three values: Strict, Lax, and None

### 3.1. Strict

With SameSite=Strict, the browser sends the cookie only in contexts considered same-site. When a user is logged into `bank.example.test` and clicks a link from `news.example.test` to `bank.example.test`, the Strict cookie may not be sent on the initial navigation request because the navigation began from another site.

Advantages:

- Strongly restricts cookies from automatically accompanying cross-site requests.
- Suitable for sensitive cookies when the application does not need to preserve sessions across navigations coming from external sites.
- Reduces a layer of CSRF risk for session cookies.

Trade-offs:

- Users may appear logged out on first visit from an external link.
- SSO flows or IdP callbacks may require careful handling.
- Does not protect against same-site requests originating from an untrusted subdomain.
- Does not protect against XSS within the application's own origin.

Strict is generally suitable when high protection is required and UX allows users to re-navigate or re-authenticate in a controlled manner.

### 3.2. Lax

SameSite=Lax allows cookies in same-site contexts and certain cross-site **top-level navigations** using safe methods. The typical case is a user clicking a link from another website to open a page of the application via GET.

Example:

- The user is logged into `app.example.test`.
- They open a link from `external.test` to `https://app.example.test/account`.
- The browser can send the Lax cookie on the top-level GET navigation.
- A cross-site form POST to `app.example.test` will generally not include the Lax cookie.

Lax is a practical default choice for many web session cookies because it preserves navigation experience from external links while blocking many CSRF scenarios based on cross-site form POSTs.

However, Lax does not prevent all CSRF. If an application changes state via GET, an external page can lure the browser into navigating to that URL and the Lax cookie may still be sent. Therefore, **GET must be a safe method without side effects**.

Some browsers apply compatibility behavior when the SameSite attribute is omitted or a cookie was just created, commonly called Lax-by-default, and may have a brief temporary exception for POST. Do not rely on this behavior as a security contract; explicitly set SameSite and test target browsers.

### 3.3. None

SameSite=None allows cookies to participate in cross-site contexts if other cookie conditions and browser policies are met. For example, a service embedded in an iframe on another website or a cross-site callback may need the cookie to work in this context.

In modern browsers, SameSite=None cookies must have Secure:

~~~http
Set-Cookie: session_id=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=None
~~~

If Secure is missing, modern browsers typically reject the cookie or fail to apply it as expected. The cookie still requires HTTPS; do not use None as a quick fix for cookie errors.

Trade-offs:

- Enables necessary cross-site flows.
- Expands CSRF risk surface since the cookie is sent automatically.
- Does not guarantee third-party cookies are accepted; browsers may block third-party cookies under their own policies.
- Requires appropriate CSRF protections, Origin validation, Fetch Metadata, and authorization.

### 3.4. Quick comparison table

| Request context | Strict | Lax | None; Secure |
| --- | --- | --- | --- |
| Normal same-site request | Sent if other cookie conditions pass | Sent if other cookie conditions pass | Sent if other cookie conditions pass |
| Cross-site top-level link GET | Not sent | Usually sent | May be sent if browser allows |
| Cross-site top-level form POST | Not sent | Usually not sent | May be sent if browser allows |
| Cross-site fetch/XHR | Not sent | Not sent | May be sent if browser allows and fetch credentials/CORS match |
| Cookie inside cross-site iframe | Not sent | Not sent | May be sent if browser permits third-party context |
| Cookie without Secure | May depend on other cookie policies | May depend on other cookie policies | Secure is required in modern browsers |

The table describes common SameSite behaviors; Domain/Path, Secure, expiry, credentials mode, browser privacy settings, third-party cookie blocking, and other attributes still influence the outcome.

## 4. How does the browser decide to send a cookie?

When a request is created, the browser evaluates several conditions. It can be simplified as a model:

~~~mermaid
flowchart TD
    A[Request is created] --> B{Cookie matches host, path, and expiry?}
    B -- No --> X[Do not send cookie]
    B -- Yes --> C{Cookie has Secure and request uses HTTPS?}
    C -- No --> X
    C -- Yes --> D{Same-site context?}
    D -- Yes --> E[Send if other conditions pass]
    D -- No --> F{SameSite value?}
    F -- Strict --> X
    F -- Lax --> G{Top-level navigation with safe method?}
    G -- No --> X
    G -- Yes --> E
    F -- None --> H{Browser permits cookie in this context?}
    H -- No --> X
    H -- Yes --> E
~~~

This is an educational model, not the full algorithm of every browser. Browsers also evaluate cookie prefixes, partitioning, third-party cookie policies, credentials mode, sandboxing, privacy settings, and other conditions.

A key takeaway: SameSite is **one condition among many**. A cookie may not be sent because Domain/Path do not match, it expired, Secure is not satisfied, the browser blocks third-party cookies, or the request does not enable credentials.

## 5. Top-level navigation, fetch, and iframes

### 5.1. Top-level navigation

Top-level navigation is a navigation that causes the browser to change the main displayed page, such as a user clicking a link or submitting a form that loads a new page. Lax allows cookies in certain cross-site top-level navigations using safe methods, typically GET.

Do not confuse top-level navigation with every request made by a page. An external page calling fetch to an API is not a top-level navigation, even if the target URL belongs to an application where the user is logged in.

### 5.2. Fetch and XMLHttpRequest

For cross-origin fetch, JavaScript may need to set credentials mode to `include` so the browser sends matching credentials. However:

- `credentials: include` does not bypass SameSite.
- `SameSite=None` does not automatically bypass CORS.
- CORS determines whether scripts can read cross-origin responses per policy; it does not replace authentication or authorization.
- Browser privacy policies may still block third-party cookies.

Example:

~~~js
fetch("https://api.example.test/profile", {
  method: "GET",
  credentials: "include"
});
~~~

If the cookie has SameSite=Lax and the request is a cross-site fetch, the cookie is typically not sent. If the cookie is SameSite=None; Secure, the browser may send it if third-party cookie policies and CORS/credentials permit.

When using credentialed CORS, the server must specify an explicit origin, allow credentials as configured, and avoid wildcard origins with credentials. Yet even when CORS is properly configured, the API must still verify the session and permissions.

### 5.3. Iframes and embedded applications

Cookies used in cross-site iframes usually require `SameSite=None; Secure` to be sent. However, browsers may block third-party cookies outright or apply partitioned storage. Therefore, adding `SameSite=None` does not guarantee an embedded application works across all browsers.

Architectural options:

- Prefer top-level navigations or login popups when appropriate.
- Use Authorization Code + PKCE and a top-level callback instead of relying on long-lived third-party session cookies.
- Evaluate the Storage Access API or partitioned cookies when the product genuinely needs an embedded context.
- Limit privileges and lifetime of embedded sessions.
- Test across browser privacy modes and tracking-prevention settings.

## 6. SameSite and CSRF

CSRF occurs when the user's browser sends a request to a website where the user is logged in, automatically attaching the session cookie, while the request was triggered from another site. The server may mistake that request for an intentional user action.

~~~mermaid
sequenceDiagram
    participant U as User
    participant E as External website
    participant B as Browser
    participant A as Logged-in application
    U->>B: Log into application A
    B->>A: Set-Cookie session
    U->>E: Open external website
    E->>B: Trick into submitting form to A
    B->>A: POST request + cookie if policy allows
    A->>A: Check CSRF and authorization
    A-->>B: Reject or process per policy
~~~

SameSite prevents the browser from sending cookies in many cross-site contexts, especially with Lax/Strict. However, it must be treated as **defense in depth**, combined with:

1. Session cookies with appropriate SameSite (usually Lax or Strict depending on the flow).
2. Session-bound CSRF tokens or an equivalent mechanism for state-changing requests.
3. Origin and/or Referer validation per policy.
4. Fetch Metadata such as `Sec-Fetch-Site` to help distinguish cross-site, same-site, and same-origin requests.
5. Never performing state changes via GET.
6. Server-side authorization and business logic checks.

### 6.1. When is SameSite not enough?

- **Same-site subdomain:** a compromised subdomain can initiate same-site requests to the main application.
- **XSS:** script running in the application origin can send valid requests and may obtain CSRF tokens depending on how they are stored.
- **Broad cookie Domain:** cookies may be shared with unintended subdomains.
- **Unsafe GET:** Lax cookies can be sent on top-level GET navigations from external sites.
- **Legacy/unsupported browsers:** behavior may differ from modern browsers.
- **Legitimate cross-site workflows:** callbacks from an IdP, payment provider, or embedded service may require special policies.

SameSite does not prove a request originated from genuine user action. It only influences whether the browser sends cookies based on site context.

### 6.2. CSRF tokens still have a role

A synchronizer token can be stored server-side and bound to the session; the client sends the token in a form or custom header. The server verifies the token before executing side effects. The token should not simply be placed in a cookie where the server only checks its presence just like a session cookie, because an attacker may trigger the browser to send cookies without knowing their values.

Double-submit cookie is another pattern; the token must be bound to the session or appropriately signed to prevent attacker-set cookies from creating a bypass. Choose patterns based on threat model and maintained framework support.

## 7. SameSite in OAuth, OIDC, and SAML

Federated login often redirects the browser across multiple sites: application → Identity Provider (IdP) → application. The application's cookie may not be sent on the callback depending on how the result is returned.

### 7.1. Authorization Code callback via GET

An OIDC Authorization Code flow typically returns the authorization code via a top-level GET redirect to the redirect URI. The application's SameSite=Lax cookie can usually be sent on a top-level safe navigation, helping the application locate the needed login/transaction state.

Even if the cookie is sent, the application must still verify:

- `state` bound to the login transaction and protecting against CSRF.
- PKCE `code_verifier` when applicable.
- `issuer`, `audience`, `signature`, `expiry`, and `nonce` per OIDC.
- Registered redirect URI.
- That the callback belongs to the right browser transaction/session.

Do not treat the presence of the cookie as proof of a valid callback.

### 7.2. POST callbacks and form_post

Some protocols or configurations return results via a cross-site form POST, such as OIDC `form_post` response mode or SAML HTTP-POST binding. Lax cookies are usually not sent on cross-site top-level POSTs. Strict cookies are not sent either.

If the callback needs a transaction cookie, the design may require a separate short-lived cookie with `SameSite=None; Secure` and minimal scope. Considerations:

- The cookie is only used to bind the transaction, not to grant full session privileges before the response is verified.
- `state`/`nonce` and signature/assertion verification remain mandatory.
- A `None` cookie increases CSRF protection requirements.
- Browser third-party cookie restrictions may impact other flows, especially when using iframes.
- A top-level GET callback can be chosen if the protocol and threat model allow it.

Do not downgrade the entire main session cookie to `SameSite=None` just to fix a POST callback without evaluating the impact.

### 7.3. SameSite and SSO

SSO may rely on IdP cookies in top-level or embedded contexts. Strict cookies can cause the IdP login state to appear missing when users arrive from an external application. Lax cookies are generally more suitable for top-level navigation; None cookies may be needed for certain embedded flows, though subject to third-party cookie policies.

Modern SSO design should prefer top-level redirects, state/nonce/PKCE, and per-relying-party sessions. Do not rely on hidden iframes and third-party cookies as the sole mechanism to maintain SSO.

## 8. Secure cookie configuration

A common session cookie for a first-party web application:

~~~http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Meaning:

- **__Host-** requires browsers supporting this prefix to enforce Secure, Path=/, and no Domain.
- **Secure** restricts cookie transmission to HTTPS.
- **HttpOnly** prevents JavaScript from reading the cookie directly.
- **SameSite=Lax** reduces automatic cookie sending in many cross-site requests while still supporting top-level GET navigations.
- **Path=/** makes the cookie apply host-wide; the `__Host-` prefix requires this value.
- No Domain makes the cookie host-only.

For applications requiring Strict sessions, the cookie can be:

~~~http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Strict
~~~

For cookies requiring cross-site usage:

~~~http
Set-Cookie: __Host-cross-site-tx=<short-lived-random-id>; Path=/; Secure; HttpOnly; SameSite=None
~~~

Cross-site transaction cookies should have a short TTL, minimal data, and grant no privileges on their own. The prefix name and attributes must meet browser requirements; do not add Domain to `__Host-` cookies.

### 8.1. Set SameSite explicitly

If SameSite is omitted, modern browsers typically apply a Lax default or equivalent behavior. However, you should not rely on defaults because browsers, versions, and compatibility behaviors can differ.

Explicitly set Strict, Lax, or None for each cookie based on its function. An application can have multiple cookies with different policies: primary session, transaction callback, preferences, and analytics. Do not apply None to all cookies simply because one flow requires cross-site access.

### 8.2. SameSite does not replace Secure and HttpOnly

- SameSite controls the site context in which the cookie is sent.
- Secure controls that the cookie is only transmitted over HTTPS.
- HttpOnly restricts JavaScript from reading the cookie.
- Domain/Path restrict the sending scope.
- Expires/Max-Age restrict the lifetime.

Each attribute solves a different problem. Session cookies generally need a combination of appropriate attributes rather than choosing one attribute and assuming it is enough.

## 9. Third-party cookie blocking and Partitioned cookies

**Third-party cookies** are cookies used in embedded contexts or requests where the current site differs from the cookie's site. `SameSite=None` allows the cookie to be sent cross-site according to cookie attributes, but browsers may enforce separate policies that block or partition third-party storage to protect privacy.

Consequently:

- `SameSite=None` does not mean the browser is required to send third-party cookies.
- Browser privacy settings, tracking prevention, and private modes can block cookies.
- APIs such as the Storage Access API may allow certain embedded contexts to request storage access under browser policy.
- **Partitioned cookies** (CHIPS) can partition cookies by top-level site, allowing an embedded service to keep separate cookie state per embedding site without sharing a global cookie.

Example of a partitioned cookie:

~~~http
Set-Cookie: widget_session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=None; Partitioned
~~~

Partitioned is not a drop-in replacement for all session cookies. Check browser support, Secure requirements, partition key semantics, and impacts when an application needs shared state across multiple top-level sites. Do not store data usable for cross-site user tracking without appropriate basis and policy.

## 10. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting SameSite=None without Secure | Browser rejects or fails to send the cookie as expected | Use HTTPS and Secure |
| Using None for every cookie | Unnecessarily widens CSRF surface | Choose separate policies per cookie |
| Using Strict for SSO callbacks without testing | Transaction cookie is not sent on callbacks from another site | Design appropriate callbacks, state/nonce, and separate transaction cookies |
| Assuming Lax blocks all CSRF | Unsafe GETs or same-site subdomains can still trigger requests | No side effects via GET; use CSRF tokens and Origin validation |
| Assuming SameSite = same-origin | Ignores subdomain risks | Host-only cookies, subdomain controls, CSRF, and authorization |
| Using an overly broad cookie Domain | Untrusted subdomains may receive or affect cookies under certain rules | Prefer host-only and the `__Host-` prefix |
| Trusting CORS instead of CSRF defense | APIs can still receive browser-sent requests | CSRF controls and server-side auth |
| Relying on third-party cookies for SSO | Login breaks when browsers block cookies | Top-level redirects, PKCE, state/nonce |
| Modifying data via GET | Lax can send cookies on cross-site top-level GETs | GET read-only; use POST/PUT/DELETE and CSRF defense |
| Not testing POST callbacks | Lax cookie is not sent, causing login failure | Test response modes and transaction cookies |
| Testing on only one browser | Privacy/browser behavior differences cause production failures | Test a matrix of browsers, versions, and privacy settings |
| Using None to fix CORS errors | Confuses two distinct policies | Analyze credentials mode, CORS, SameSite, and browser privacy separately |

## 11. Testing SameSite in the browser

Do not merely read the `Set-Cookie` header and conclude the cookie will be sent. Inspect both **actual requests** in Developer Tools and safe server logs.

A minimum test suite:

1. Log into the application and confirm the session cookie has expected attributes.
2. Open a top-level GET link from another site to the application; observe Strict/Lax/None.
3. Submit a form POST from another site to a test endpoint; observe the cookie and verify no unauthorized side effects occur.
4. Call a cross-origin fetch from another site with `credentials: include`; check SameSite, CORS, and browser privacy.
5. Embed the application in a cross-site iframe; test third-party cookie blocking and partitioning.
6. Test OAuth/OIDC GET and `form_post` callbacks; check transaction binding.
7. Test a same-site but cross-origin subdomain; verify Origin/CSRF and authorization.
8. Test HTTP and HTTPS to verify schemeful same-site and Secure.
9. Test expired cookies, mismatched Domain/Path, and browser third-party cookie blocking.
10. Test XSS in a test environment to confirm SameSite is not treated as XSS mitigation.

### 11.1. Observing in Developer Tools

In the Application/Storage tab, inspect cookies and their Domain, Path, Secure, HttpOnly, SameSite, and expiry attributes. In the Network tab, open a specific request and check Request Headers for `Cookie`. Browsers may indicate why a cookie was blocked, such as SameSite, Secure, third-party cookie policy, or partitioning.

When diagnosing, check all of the following:

- URL of the page initiating the request.
- Target URL and scheme.
- Whether the request is a top-level navigation, form submission, fetch, or iframe resource.
- HTTP method.
- Cookie Domain/Path/Secure/SameSite.
- Fetch credentials mode and CORS response.
- Browser privacy settings and browser version.

Do not record session cookie values in tickets, screenshots, or shared logs. Only record cookie names and attributes; mask or omit secret values.

## 12. SameSite selection matrix by use case

| Use case | Suggested direction | Notes |
| --- | --- | --- |
| Typical first-party web session | Lax | Fits many applications; CSRF defense is still required |
| Sensitive app not needing cross-site navigation to keep session | Strict | Test external links and SSO callbacks |
| Transaction cookie for cross-site POST callbacks | None; Secure with narrow scope and short TTL | Use state/nonce, verify callback, and do not grant early session |
| Cookie inside cross-site iframe | None; Secure or Partitioned per architecture | Browsers may block third-party cookies |
| Non-sensitive preference cookie | Lax or Strict depending on UX | No need for None if cross-site is unneeded |
| Analytics/embedded widget cookie | Consider partitioning and privacy policy | Do not treat None as a guarantee the cookie will work |
| Same-site API on a subdomain | Lax/Strict depending on flow and architecture | Same-site is not same-origin; CORS/CSRF/authorization needed |

This is an initial design guide, not an absolute rule. Review full flows, supported browsers, UX requirements, and endpoint risks.

## 13. Review checklist

| Question | Sign of good design |
| --- | --- |
| Are site and origin mapped out? | Diagram of scheme, registrable domain, host, and port |
| Which cookies need cross-site access? | Specific justification for each cookie |
| Are Strict/Lax/None chosen per flow? | Not relying on defaults or setting None across the board |
| Does None have Secure? | HTTPS and Secure are present |
| Are session cookies host-only? | Broad Domain omitted unless necessary |
| Does GET have side effects? | No; state changes use proper methods and CSRF defense |
| Are CSRF tokens/Origin validation in place? | Server-side layer matches architecture |
| Are there untrusted subdomains? | Same-site but cross-origin scenarios addressed |
| Is the OAuth/OIDC callback GET or POST? | Transaction cookie and state/nonce/PKCE match |
| Are iframe/third-party contexts required? | Plan exists for browser privacy and partitioning |
| Is CORS confused with CSRF? | Both policies are verified separately |
| Tested across multiple browsers? | Matrix of browsers, versions, and privacy settings |
| Is the cookie value protected? | Session IDs are not logged or shared |

### Self-check scenarios

**Scenario 1:** Will a `SameSite=Lax` cookie be sent when a user clicks a link from another site to the application via top-level GET?

**Answer:** Usually yes, if other cookie conditions are met. This is why Lax preserves the navigation experience from external links.

**Scenario 2:** Will a Lax cookie be sent in a regular cross-site form POST?

**Answer:** Usually no. If a legitimate callback requires POST, design an appropriate transaction cookie and callback validation; do not carelessly downgrade the main session cookie.

**Scenario 3:** `app.example.test` calls `api.example.test`. The two URLs have different origins; can they be same-site?

**Answer:** Yes, if they share the same scheme and registrable domain under the schemeful same-site model. SameSite does not replace CORS or subdomain controls.

**Scenario 4:** Does a `SameSite=None; Secure` cookie always work in a third-party iframe?

**Answer:** No. Browsers may block third-party cookies or require separate partitioning/permissions.

**Scenario 5:** An application only uses `SameSite=Lax` and has an endpoint `GET /transfer?to=...&amount=...` that executes a money transfer. Is it safe against CSRF?

**Answer:** Not yet. A top-level cross-site GET can send Lax cookies. GET must not cause side effects; transfers require an appropriate HTTP method, CSRF defense, authorization, and policy-based transaction confirmation.

## 14. Key takeaways

**SameSite controls whether the browser sends cookies based on site context; it does not verify user identity and does not replace authorization.** Strict restricts cookies in cross-site contexts; Lax additionally permits certain safe top-level navigations; None allows cross-site when accompanied by Secure and allowed by browser policy.

To choose properly, distinguish site from origin, inspect HTTP methods and request types, check SSO callbacks, iframes, and third-party cookie policies. Use SameSite alongside Secure, HttpOnly, host-only cookies, CSRF tokens, Origin/Fetch Metadata validation, and server-side authorization. Most importantly, never cause side effects via GET and never treat SameSite as the sole layer protecting a session.
