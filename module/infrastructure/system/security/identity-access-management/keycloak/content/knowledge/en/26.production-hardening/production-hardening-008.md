# CSRF, Clickjacking, XSS, and Content Security Policy

Login and identity management pages are surfaces where users routinely enter passwords, enroll MFA, or confirm sensitive changes. A browser holding an active session may also automatically attach cookies when visiting related endpoints. Protecting Keycloak in the browser therefore requires addressing CSRF, clickjacking, XSS, and how browsers enforce security headers together.

This lesson belongs to the **Production Hardening** chapter and focuses on Keycloak flows, custom themes, and applications integrating via OIDC/SAML. The principles apply across all application platforms, independent of language or framework.

After this lesson, learners will be able to:

- Distinguish the behaviors exploited by CSRF, clickjacking, and XSS.
- Identify the roles of `state`, `nonce`, PKCE, cookies, and request anti-forgery mechanisms.
- Read CSP without confusing `frame-src` and `frame-ancestors`.
- Protect themes, custom content, and admin pages against XSS.
- Modify security headers with testing so OIDC, SAML, or legitimate iframe functionality does not break.

## 1. Three Attack Classes, Three Different Conditions

| Type | Typically exploited condition | Typical consequence | Primary defense layer |
|---|---|---|---|
| CSRF | Browser sends an authenticated request the user did not intend to perform | Unintended account actions or state changes | Binding requests to session/flow, anti-CSRF tokens, context checks, appropriate `SameSite` |
| Clickjacking | Sensitive page is embedded and overlaid inside UI controlled by another party | User clicks or types into a target they do not accurately perceive | CSP `frame-ancestors`, `X-Frame-Options` where appropriate, not embedding sensitive pages |
| XSS | Untrusted data executes as code inside a trusted origin | Reading data, acting under current session, hijacking login flow | Context-aware encoding, safe DOM APIs, theme/dependency control, and CSP |

One layer does not fully replace another. Blocking iframes does not automatically prevent CSRF. An anti-CSRF token may not protect a page compromised by XSS because malicious code running in the same origin can read or reuse what the legitimate page can access.

## 2. Identify Origins and Sensitive Surfaces

A browser origin consists of scheme, hostname, and port. Two pages with different paths sharing those three components typically share an origin; two different subdomains are two different origins.

Distinguish origin from site in cookie policies. Two subdomains can be different origins yet still be treated as same-site under browser rules. Consequently, a poorly protected subdomain must not be considered harmless simply because it is not the login hostname.

Surfaces to examine in a Keycloak system include:

- Login, registration, password reset, and email verification pages.
- Required-action steps, enrolling/removing authenticators, and account actions.
- Account Console and Admin Console.
- Identity brokering, account linking, and federated login flows.
- Custom themes, localized messages, profile fields, and provider-supplied content.
- OIDC/SAML callbacks and application pages handling post-login sessions.

Do not inspect only the initial login page. A profile field rendered safely in the Account Console yet interpolated into raw HTML in an email theme or custom admin page still needs proper handling.

## 3. CSRF: The Browser Carries Authenticated State into a Request

Another website can cause a browser to send requests to the identity system. Depending on request type, cookies, and browser policy, that request may carry the victim's active session state.

```mermaid
sequenceDiagram
    participant U as Browser with active session
    participant BAD as Third-party controlled page
    participant KC as Sensitive endpoint
    U->>BAD: Open page
    BAD-->>U: Content triggering request
    U->>KC: Request may carry cookies per browser policy
    Note over KC: Must verify request belongs to exact session and flow
    Note over KC: Cookie presence does not prove intent to perform action
```

Keycloak includes protections in flows implemented by the product. When extending themes, providers, or authentication flows, preserve the bindings required by the flow rather than copying only the visible UI.

### Principles to Preserve

- Do not perform sensitive state changes just because a plain read request hit an endpoint.
- Do not strip hidden fields, flow parameters, or session-binding mechanisms required by the original form.
- Do not build an extension endpoint accepting state-changing commands while checking only "a cookie is present."
- Do not bypass request/flow checks when troubleshooting compatibility errors.
- Require re-authentication or appropriate confirmation for especially sensitive operations per design.

Cookie names, parameters, and verification details depend on version/flow. Do not hardcode internal mechanisms observed in an older version as a substitute for supported APIs or flows.

## 4. State, Nonce, and PKCE Are Not the Same Tool

OIDC applications must also protect the portion of the flow under their responsibility.

| Component | Primary role | Limitations to remember |
|---|---|---|
| `state` | Binds the authorization response to the app's login transaction and helps prevent flow forgery | Must be generated, stored, validated, and bound properly; a constant value offers no useful protection |
| `nonce` | Binds the ID token to the login request/context per flow and detects related replay | Not a general-purpose anti-CSRF mechanism for arbitrary APIs or forms |
| PKCE | Binds authorization code exchange to the holder of the code verifier | Does not make arbitrary redirect URIs or callbacks with open redirects safe |
| App anti-CSRF token | Binds state-changing requests to the app's session/context | Does not protect endpoints outside its scope or pages compromised by XSS |

Depending on flow and library, these mechanisms work together per protocol requirements. Use supported protocol libraries and test cases where a response does not belong to a pending transaction.

### Login CSRF and Account Linking

CSRF concerns are not limited to "change password" actions. A flawed login or identity-provider linking flow can leave a user logged into an unintended account or linked to the wrong identity.

For identity brokering and account linking, preserve the session, state, and identity confirmation checks required by the flow. Never expose a linking URL callable freely from any context to modify accounts.

Applications creating sessions after callbacks must also verify issuer, signature, audience, timestamps, and flow conditions; `state` does not replace token validation.

## 5. How Far Do Cookies, SameSite, and CORS Help?

### Cookies

`Secure`, `HttpOnly`, `SameSite`, domain, and path serve distinct roles:

- `Secure` restricts cookie transmission to secure connections as enforced by browsers.
- `HttpOnly` prevents JavaScript from reading the cookie directly via standard APIs.
- `SameSite` influences cookie transmission in cross-site contexts.
- Domain/path affect cookie transmission scope, though they should not be treated as a complete authorization boundary between applications.

If XSS runs inside a sensitive origin, `HttpOnly` still does not prevent malicious code from triggering requests to which the browser automatically attaches cookies. It reduces direct theft rather than eliminating XSS impact.

Do not arbitrarily rewrite Keycloak cookies at the proxy. Federated login flows, callbacks, and browser features may depend on exact cookie attributes. When changes are needed, verify supported capabilities and test affected browsers/flows.

### SameSite

`SameSite` is a useful layer, not a replacement for transaction binding. Browsers, request methods, and flows behave differently. Same-site subdomains can also invalidate the assumption that "a different origin means cookies will not be sent."

### CORS

CORS primarily governs whether JavaScript on another origin can read responses and related browser-enforced steps. It does not guarantee that state-changing requests cannot be sent.

Keycloak's Web Origins is not a general anti-CSRF policy, does not configure CORS for business APIs, and does not constrain HTTP clients outside browsers.

## 6. Clickjacking: Restrict Who Can Embed Sensitive Pages

In clickjacking, users see attacker-crafted content while their actual interaction hits a sensitive page embedded underneath or overlaid.

A key defense layer is the policy delivered in the embedded page's HTTP response:

```http
Content-Security-Policy: frame-ancestors 'none'
```

This policy states the page may not be embedded by any ancestor. Another option is permitting only specific ancestors based on evaluated requirements.

This example illustrates one directive, not a complete CSP for all Keycloak pages. Do not apply it globally before checking which endpoints/features genuinely require iframes.

### `frame-ancestors` Differs from `frame-src`

| Directive | Question answered |
|---|---|
| `frame-ancestors` | Which pages/origins are allowed to embed the current page? |
| `frame-src` | From which sources is the current page allowed to load frames? |

Setting `frame-src 'none'` does not prevent another website from embedding the current page. Likewise, configuring `frame-ancestors` does not restrict all resources the page itself loads.

`frame-ancestors` must be delivered via an appropriate HTTP header mechanism; do not rely on a meta tag inside a theme to replace this protection completely.

### X-Frame-Options

`X-Frame-Options` can support browser compatibility with values like `DENY` or `SAMEORIGIN`. Keep its intent consistent with CSP and check target browser support.

Do not rely on arbitrary syntax to represent a multi-origin allowlist where browsers do not support it. CSP `frame-ancestors` provides a better policy model when a controlled list of sources is needed.

### Features That May Be Affected

Some session-checking mechanisms, silent SSO, or frontchannel logout flows may use iframes depending on library and configuration. An absolute frame-blocking policy can break them.

Do not resolve this by opening all login/admin pages to all ancestors. Identify the exact endpoint requiring embedding, necessary origins, and supported deployment options. If safe boundaries cannot be met, consider top-level redirect flows instead of embedding sensitive pages.

## 7. XSS: Untrusted Data Becomes Executable Code

XSS can arise from stored data, reflected request data, or client-side DOM manipulation. In an identity system, consequences reach far beyond altering text on screen.

Code executing in a sensitive origin can read whatever data the page can access, manipulate UI, issue actions, or intercept credential-entry flows. Protecting passwords with HTTPS is therefore insufficient if page content allows script injection.

### Sources to Control

- Display names, profile attributes, and user federation values.
- Error messages, redirect parameters, and query/hash data.
- Localized content or custom messages capable of containing markup.
- Logos, asset paths, and theme configurations.
- Data returned by providers or extension endpoints.
- Deployed JavaScript/CSS dependencies and theme artifacts.

Data arriving from LDAP, an external identity provider, or an internal system still requires context-appropriate handling. "Internal source" does not mean content is safe to inject directly into HTML.

## 8. Protecting Themes and Custom Code

### Context-Aware Encoding

A string safe in HTML text is not necessarily safe inside an attribute, JavaScript, CSS, or URL. Use escaping mechanisms and template APIs matched to the context.

Never disable escaping just to make a message look nicer. If a restricted subset of HTML is truly required, use a proper sanitization workflow with an explicit tag/attribute allowlist and understand where it is used.

For URLs, beyond encoding, restrict allowed schemes and destinations. Placing an untrusted URL into an attribute with encoding does not automatically remove dangerous schemes or unintended targets.

### Safe DOM Manipulation

Illustrative example:

```javascript
// This data may come from a profile or external source.
const displayName = profile.displayName;
const target = document.querySelector('#display-name');

// When the goal is strictly displaying text, use text APIs.
target.textContent = displayName;
```

Do not switch to `innerHTML` merely to render the same text string. When building UI structures, create elements and assign properties using safe APIs or use frameworks/templates with proper escaping instead of concatenating HTML from untrusted data.

### Theme Supply-Chain Control

An allowed theme or provider can alter sensitive page content. Review and control artifacts, deployment permissions, and related dependencies.

Restrict third-party scripts on login, account, or admin pages. An analytics script embedded on the login page executes inside that context; calling it "analytics" does not reduce JavaScript's privileges.

When upgrading Keycloak, re-verify custom themes to avoid retaining incompatible legacy code or bypassing product security improvements.

## 9. CSP Is a Mitigation Layer and Resource Constraint

Content Security Policy tells browsers which resource types may load or execute, from which origins, and under what conditions. It helps reduce the impact of certain injection bugs, but does not replace fixing XSS.

| Directive | Role | Points to evaluate |
|---|---|---|
| `default-src` | Default source for resource types with corresponding fallback | Not every directive falls back to this |
| `script-src` | Script sources and execution conditions | Avoid inline/eval beyond need; nonces/hashes must be implemented properly |
| `style-src` | Style sources/application conditions | Themes may have distinct needs; do not widen indefinitely to fix styling bugs |
| `img-src`, `font-src` | Image and font sources | Evaluate CDNs, dynamic data, and third-party sources |
| `connect-src` | Connection targets used by relevant browser APIs | OIDC clients, APIs, and session features may require specific sources |
| `object-src` | Object/plugin content per browser scope | Usually can be tightly restricted when unneeded |
| `base-uri` | Permitted base URLs in document | Mitigates impact of base-tag injection |
| `frame-src` | Frame sources loaded by the page | Must match genuinely used iframe features |
| `frame-ancestors` | Sources allowed to embed the current page | Critical anti-clickjacking layer |
| `form-action` | Permitted targets for form submissions | Can affect OIDC `form_post` or SAML POST to applications |

Do not copy a short CSP from a static website and apply it wholesale to Keycloak. Identity systems involve multi-origin flows and diverse page types.

### Nonces and Hashes

Script nonces must be generated and attached properly per response and deployment model. A static nonce pasted into configuration does not provide the same protection as a per-response random nonce.

Hashes require exact matches against permitted content. Theme edits can invalidate hashes. Only adopt mechanisms genuinely supported by templates/runtime and build pipelines, rather than pasting a sample string into a header and assuming it is complete.

### Watch Out for `form-action 'self'`

A policy restricting form submissions to the same origin may fit some pages yet block legitimate form POSTs in SAML or OIDC flows using matching response modes to external applications.

Identify which pages generate forms, which targets are allowed, and actual headers on those responses. Never drop the entire CSP when a flow is blocked; nor should you add every domain just to get one integration working again.

## 10. Header Configuration at Keycloak and Proxy Must Align

Keycloak supports realm-level security header configuration in corresponding versions. Reverse proxies can also add or modify headers. Decide clearly which layer owns responsibility and inspect the final response reaching the browser.

Common mistakes:

- Headers exist on the backend but are stripped or replaced by the proxy.
- The proxy injects another CSP unknown to operators.
- Only `200` responses carry headers, while related error pages or redirects lack the expected policy.
- One realm is hardened while the admin realm or other realms retain non-compliant configs.
- A new theme needs different asset origins yet skips security review.

When multiple enforcing CSP headers are present, browsers enforce policies per CSP rules; do not assume a new header simply overrides and relaxes an older one. Combined policies can block unexpected resources.

Additional headers like `X-Content-Type-Options`, `Referrer-Policy`, and HSTS serve specific useful purposes. They do not replace anti-CSRF, escaping, or `frame-ancestors`. HSTS also depends on HTTPS/domain design; roll it out with an appropriate plan, especially when applying options to subdomains.

## 11. Use Report-Only to Observe Before Enforcing

`Content-Security-Policy-Report-Only` can be used to observe expected violations before enabling enforcement, where tools and environments support it.

Logical sequence:

1. Inventory required pages, flows, and resource sources.
2. Draft a narrow target policy per deployable scope.
3. Observe in test environments and representative test sessions.
4. Classify violations into legitimate needs, implementation bugs, or unwanted content.
5. Fix sources and transition to enforcement per plan.
6. Continue monitoring after theme, library, or integration updates.

Report-Only does not block reported behavior. Never treat merely having a Report-Only header as completed defense.

### Protect Report Data

Reports can contain URLs, resource origins, and contextual details. Login flow URLs may carry sensitive parameters or user identifiers.

Limit data sent to report collectors, apply access controls/retention, and avoid forwarding reports to external services without evaluating information scope. Never turn on full request/response logging just to track down a CSP error.

## 12. Practical Test Matrix

| Category | Test | What to confirm |
|---|---|---|
| CSRF | Login response not matching pending transaction | App does not mistakenly create a session |
| CSRF | Sensitive action missing or invalid request binding | Rejected, not merely displaying an error after mutating state |
| Account linking | Attempt flow without proper session/confirmation | No unintended identity linking |
| Clickjacking | Embed login/admin page from unauthorized test origin | Browser blocks per chosen policy |
| Legitimate iframe | Enabled session-check / silent flow features | Works properly or uses chosen alternative |
| XSS | Profile fields with harmless test markup/characters | Rendered as data or sanitized per policy |
| DOM | URL data entering custom UI | Does not become unintended HTML/script |
| CSP | Standard and custom themes | Does not require overly broad sources to work |
| OIDC | Active login, callback, logout, and response modes | Not broken by new headers |
| SAML | POST responses and logout per integration | Legitimate forms/targets not unintentionally blocked |
| Headers | Across proxy, every realm, and related error responses | Browser receives exact final headers |
| Sessions | Session timeout, re-auth, and MFA | Error handling creates no bypass path |

Execute with authorized accounts and environments. For XSS test inputs, prefer harmless markers and inspect DOM/console structure; never use real credentials or sessions as proof.

### Verify "No State Change Occurred"

A `403` response is insufficient if state mutation was already persisted beforehand. For CSRF or authorization tests, inspect actual account/resource state before and after the request.

Similarly, a blank iframe is not necessarily caused by `frame-ancestors`; it could be a login or network failure. Inspect the browser console and headers to confirm which mechanism actually blocked it.

## 13. Diagnosing Without Weakening Policies

### Theme Loses Styling After Adding CSP

Identify the exact blocked resource or style, its origin, and why it is needed. You may need to refactor the theme to remove inline styles/scripts or host assets from controlled origins. Avoid adding broad wildcards just to silence warnings.

### SSO Works in One Browser but Fails in Another

Check cookies, tracking/third-party cookie policies, iframes, and CSP. Never assume every error is CORS or fix it by allowing all origins.

### SAML Login Stalls on the Forwarding Page

Inspect the browser console, `form-action`, scripts/styles required by the page, and valid receiving endpoints. Check against the real SAML flow rather than disabling signatures or recipient validation to resolve a browser error.

### Page Has HttpOnly Yet Unauthorized Actions Still Occur

`HttpOnly` stops direct cookie reading, not same-origin JavaScript sending requests with cookies attached. Investigate XSS and generated requests; never treat cookie flags as proof against XSS.

### Web Origins Is Narrow Yet Unwanted Requests Still Arrive

CORS does not block all requests. Check anti-CSRF, HTTP methods, session bindings, `SameSite`, and endpoint conditions.

### CSP Is Present Yet XSS Still Has Impact

Re-examine policy breadth, trusted scripts, inline/eval allowances, DOM sinks, and allowed content. CSP is a risk-reduction layer; injection flaws must still be fixed at the source.

## 14. Example: Custom Login Theme for a Learning Platform

A platform wants to display an organization name pulled from configuration and allow per-tenant logos. The initial theme interpolated the organization name into raw HTML, accepted arbitrary logo URLs, and loaded scripts from multiple CDNs.

Improved design:

- Organization name is inserted into text context with proper escaping.
- Logos have restricted sources and types per configuration workflow, never accepting arbitrary URLs from requests.
- Required scripts are inventoried, dependencies reduced, and routed through build/review pipelines.
- CSP is verified across login, MFA, password reset, identity brokering, and authentication errors.
- Sensitive pages cannot be embedded from unauthorized origins.
- Application callback flows continue validating `state`/`nonce`/PKCE per library and protocol configuration.

When adding a SAML client, the team found a test `form-action` policy blocked legitimate POSTs to the service provider. The team refined the policy to the scope and target genuinely needed while keeping other destinations restricted. The new integration did not become an excuse to drop CSP altogether.

## 15. Completion Criteria

A browser protection configuration can be evaluated against the following evidence:

- Sensitive flows preserve necessary request, session, and transaction bindings.
- OIDC applications perform all checks under their responsibility.
- Sensitive pages carry appropriate embedding policies verified on final responses.
- Themes and extensions do not place untrusted data into unintended execution contexts.
- CSP reflects actual resource origins and flows rather than using wildcards to ignore errors.
- Report-Only and logging do not leak login session data.
- In-scope OIDC, SAML, MFA, account linking, and iframe features continue working properly.
- Keycloak/theme/dependency updates include re-verification of protective layers.

Effective protection comes from understanding which requests are trusted, which content executes, and which pages may be embedded. CSRF protection, anti-clickjacking, XSS defenses, and CSP must work together in one design, verified for both blocked behavior and valid flows.