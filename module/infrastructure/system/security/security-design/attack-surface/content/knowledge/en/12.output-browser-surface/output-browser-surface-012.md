# Clickjacking Surface: Inventorying and Protecting Surfaces Embedded in Frames

**Clickjacking** (also called a UI redress attack) is a technique that tricks users into interacting with a web UI in ways they do not realize. An attacker can embed a target page in an `iframe`, layer it beneath or above other UI elements, make it transparent, obscure it, or align buttons so that a click seemingly intended for the attacker's content actually triggers an action on the target page. Depending on functionality and login state, a single click can change settings, submit transactions, grant permissions, confirm operations, or disclose information.

Within browser attack surface management, the **clickjacking surface** is the set of pages, routes, session states, and actions that can be embedded or visually manipulated inside a frame context. This surface includes login pages, admin pages, account settings, transaction confirmations, permission grants, drag-and-drop features, and interfaces with critical action buttons. The inventory must determine which pages may be embedded, by which origins, under what conditions, and whether embedding can cause users to perform unintended actions.

The primary server-side control is governing who may embed the page via the HTTP response header `Content-Security-Policy` with the `frame-ancestors` directive; `X-Frame-Options` can supplement compatibility for legacy browsers. Application-level measures such as transaction confirmation, re-authentication, and privilege constraints reduce impact if the UI is still embedded. Do not rely solely on JavaScript frame-busting or hiding a button in the UI.

## 1. How Does Clickjacking Work?

Browsers allow one page to embed another document using `iframe`. This is a legitimate capability used for videos, maps, payment gateways, widgets, and integrated applications. Clickjacking abuses this capability by making the user see one interface while actually interacting with another.

A typical scenario:

1. The user is logged into a legitimate application and the browser holds a session cookie.
2. The user visits a page controlled by an attacker.
3. That page embeds a sensitive page of the application inside an `iframe`.
4. The outer UI places misleading buttons or content directly aligned over the real button inside the frame.
5. The user clicks where they believe the outer page's button sits, yet the interaction is delivered to the authenticated page inside the frame.

For example, the user thinks they are clicking "View Reward" while actually clicking "Enable Public Sharing" in account settings. If a sensitive operation executes on a single click and the current session holds sufficient permissions, the application may accept the action.

Clickjacking does not necessarily require reading the embedded page's content. The same-origin policy generally stops a parent page from reading the DOM of a cross-origin iframe, yet does not stop the parent page from displaying the iframe and trying to manipulate interaction positioning. Thus, protecting cross-origin data reads and protecting against framing address two separate problems.

## 2. UI Redress Variants to Identify

| Variant | Mechanism | Scenario to examine |
|---|---|---|
| Iframe overlay | Target page is placed underneath another UI layer | User clicks a sensitive button unknowingly |
| Iframe opacity | Frame is made transparent or nearly invisible | Real UI is obscured yet still receives clicks |
| Cursor/visual deception | Cursor or instructions on the outer page mislead the user | User believes they are interacting with a different component |
| Double-clickjacking | Two UI states or windows shift at precise timing to guide the user into an unwanted action | Multi-step confirmation flows sensitive to click timing |
| Drag-and-drop redress | Target page drop zone aligns with user dragging actions on the outer page | Uploading files, moving data, or changing settings via drag-and-drop |
| Nested framing | Target page sits inside multiple frame layers | An intermediate ancestor can alter the embedding context |
| Likejacking / actionjacking | Abuses interactive gestures to trigger unintended actions or content | Likes, follows, shares, subscriptions, or action confirmations |

These names describe UI variants and techniques. Assessments should focus on embeddability, executable actions, authentication state, and required confirmation depth rather than relying solely on variant names.

## 3. Distinguishing Clickjacking from Other Browser Risks

| Risk | Core problem | Primary controls |
|---|---|---|
| Clickjacking | Users are tricked into interacting with an embedded UI | CSP `frame-ancestors`, X-Frame-Options, and sensitive-action confirmation |
| Cross-site scripting (XSS) | Untrusted script runs within the application's origin | Output encoding, sanitization, CSP, and eliminating dangerous sinks |
| Cross-site request forgery (CSRF) | Browser sends credentialed requests unintentionally | CSRF tokens, SameSite cookies, Origin checks, and request design |
| Open redirect | Application redirects users to an uncontrolled destination | Destination URL allowlisting and validation |
| Phishing | Users are tricked into submitting credentials or visiting spoofed sites | Domain authentication, login protections, and user awareness |

Clickjacking and CSRF can combine, yet they are not synonymous. CSRF tokens are typically still submitted in valid requests triggered by actions on an authenticated page; if a user is tricked into clicking the genuine button, pure CSRF mechanisms may not block the action. Conversely, CSP `frame-ancestors` does not replace CSRF protection for requests sendable from other sources.

## 4. Identifying the Embeddable Surface

Not every public page carries the same risk level. A static article page may execute no sensitive actions, whereas a security settings page or admin page can alter permissions in a single interaction. The inventory must classify by function and state, including routes accessible only after login.

### 4.1. Page Categories to Inventory

| Page category | Examples | Attention level |
|---|---|---|
| Account | Profile, email, password, MFA, sessions, privacy settings | Can alter security posture or personal information |
| Administrative | User management, roles, configuration, tenants | Can grant privileges or change critical configurations |
| Financial/transactional | Payments, refunds, transfers, checkout | Can create financial impact or business obligations |
| Confirmation | Deleting data, revoking access, accepting terms | One click may confirm hard-to-reverse actions |
| Upload/drag-and-drop | File uploads, moving documents, reordering content | Can modify or expose data |
| Support and sharing | Submitting tickets, sharing documents, granting access | Can disclose content or open access to others |
| Login/linking | Login, consent, OAuth authorization, account linking | Can affect identity or application permissions |
| Read-only public pages | News, documentation, landing pages | Usually lower impact, yet content and links still require assessment |

### 4.2. Discovery Sources

Combine the following sources to build the list:

- Route registries, frontend/backend routers, and API/service catalogs.
- Sitemaps, website navigation, and post-login page lists.
- CMSs, admin systems, and feature lists by role.
- Business flow designs, authentication diagrams, and transaction flows.
- Reverse proxy, CDN, gateway, and response header configurations.
- Approved access logs, telemetry, and error reports.
- Legitimate embed page configs, partner portals, and iframe integrations.

Do not inspect only the home page or routes linked from navigation menus. An administrative route may not appear in standard navigation yet still be reachable once a user holds a valid session.

### 4.3. States and Actions to Document

For each page, determine:

- Is it accessible anonymously or does it require authentication?
- Can it be embedded in a frame?
- If embeddable, which origins are permitted and what is the business justification?
- Does the page carry state-changing actions, privilege grants, or sensitive data handling?
- Do actions require additional confirmation, re-authentication, or step-up authentication?
- Does the page have multiple states such as view, edit, confirm, complete, or error?
- Are there drag-and-drop, double-click, consent, or popup flows?

A page can be low-risk in a read state yet high-risk when rendering state-changing forms or buttons. Record actions and states separately when framing policies differ or per-flow controls are needed.

## 5. HTTP Response Headers Protecting Framing

### 5.1. Content-Security-Policy `frame-ancestors`

The CSP `frame-ancestors` directive defines which origins are allowed to embed the current document in a frame, iframe, object, or embed. This is the primary recommended control for modern browsers.

Example blocking all framing:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Example allowing only same origin:

```http
Content-Security-Policy: frame-ancestors 'self'
```

Example allowing a specific portal application to embed:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com
```

Key rules:

- `'none'` blocks all ancestor framing.
- `'self'` permits only the same origin as the protected document.
- Specific origins may be declared if business needs require embedding from another website.
- Every ancestor in the frame chain must satisfy the policy; checking only the immediate parent frame is insufficient.
- Avoid broad wildcards or permitting all subdomains without genuine need and matching domain governance.
- `frame-ancestors` must be sent in an HTTP response header; it has no effect inside a `<meta>` tag.
- This directive does not inherit from `default-src`; declare it explicitly.

If permitting only a single partner portal, specify the exact origin including scheme and hostname, adding port if non-default. Avoid permitting domains where untrusted users or third parties can create subdomains, since subdomain control can become a bypass path to embed the page.

### 5.2. X-Frame-Options

`X-Frame-Options` is a legacy header yet remains useful for compatibility with certain older browsers:

```http
X-Frame-Options: DENY
```

Or:

```http
X-Frame-Options: SAMEORIGIN
```

- `DENY`: forbids displaying the page inside a frame.
- `SAMEORIGIN`: permits only same-origin frames as interpreted by the browser.
- `ALLOW-FROM`: obsolete and inconsistently supported; do not use as a modern allowlist mechanism.

For modern applications, prefer CSP `frame-ancestors`. `X-Frame-Options` can be sent alongside it for older browser support, but test to ensure it does not conflict with legitimate embedding needs. In modern browsers, when CSP `frame-ancestors` is present, it takes precedence over X-Frame-Options per standard behavior; do not use this as an excuse to skip compatibility testing.

### 5.3. Distinguishing `frame-ancestors` and `frame-src`

The two directives control opposite directions:

| Directive | Controls | Example question |
|---|---|---|
| `frame-ancestors` | Who is allowed to embed the current page? | Which websites can place this application inside an iframe? |
| `frame-src` | Where is the current page allowed to load frames from? | Which domains can this application embed in an iframe? |

`frame-src` does not replace `frame-ancestors`. A page can still be blocked from being embedded by its `frame-ancestors` policy even when the parent page permits loading content from that domain in its own `frame-src`.

## 6. Intentional Embedding Policies

Some products require legitimate embedding, such as partner dashboards, support widgets, checkout pages, or shared content. Do not open framing globally just to support a single integration.

For each origin permitted to embed, record:

- Organization name and origin owner.
- Business purpose and routes permitted to be embedded.
- Exact scheme, hostname, and port.
- Method for verifying domain ownership and DNS change workflows.
- Displayed data and types of actions users can perform.
- How authentication, sessions, and cookies operate inside the iframe.
- Expiration date or integration review schedule.

If only specific routes require embedding, configure headers per route or matching response policy. Avoid making the entire application embeddable just for one needed widget. When feasible, design a dedicated embed page with minimal data and privileges rather than directly embedding full admin or settings pages.

### 6.1. Risks from Wildcards and Subdomains

Allowing `https://*.example.com` can extend embedding privileges to every subdomain, including test subdomains, retired subdomains, or subdomains hosting user-controlled content. Use wildcards only when governance covers all subdomains and their trust levels are evaluated.

If a subdomain hosts untrusted content, do not permit it as an ancestor of sensitive pages. Prefer explicit origin allowlists and review the list periodically.

## 7. Cookies, Sessions, and Action Confirmation

Clickjacking typically exploits an existing valid browser session. Cookies carrying the `SameSite` attribute can affect whether cookies are sent inside cross-site iframe contexts, yet this is a supplementary layer and does not replace frame policies.

### 7.1. SameSite Cookies

- `SameSite=Strict` restricts cookie transmission across cross-site contexts and may disrupt legitimate navigations or integrations.
- `SameSite=Lax` generally withholds cookies in subresource requests or cross-site iframes while allowing certain safe top-level navigations.
- `SameSite=None; Secure` permits cookies to be sent in cross-site contexts when accepted by the browser, often needed for embedded integrations.

Actual behavior depends on browsers, privacy policies, and request context. Do not assume SameSite always prevents clickjacking; if the application needs cross-site cookies to function in an iframe, sensitive operations must still be protected with CSP and server-side confirmation.

Session cookies should carry appropriate `Secure` and `HttpOnly` attributes. These attributes protect cookies from certain insecure accesses or transmissions, yet do not prevent users from being tricked into clicking inside the active UI within an existing session.

### 7.2. Re-Confirming Sensitive Operations

For high-impact actions, do not rely on a single button inside a logged-in page. Require measures such as:

- Re-confirmation via a screen explicitly showing the target object and consequence.
- Re-entering password or step-up authentication for sensitive actions.
- Confirmation via OTP, WebAuthn, or a method matching the risk level.
- Transaction confirmation bound to specific details, such as amount and recipient.
- Post-action notifications and cancellation/recovery mechanisms where business logic allows.

Additional confirmation must be verified on the server and bound to the exact action. A simple JavaScript dialog or "Are you sure?" button is insufficient if users can still be tricked into clicking the confirmation button.

### 7.3. Preventing Repeated Actions and Limiting Privileges

For actions creating transactions, deleting data, or granting permissions, apply idempotency, object-level authorization checks, rate/quantity limits, and auditing. A successful clickjacking action should not be able to repeat automatically or escalate across multiple accounts.

## 8. Application-Side Measures and Their Limitations

### 8.1. JavaScript Frame-Busting

Some legacy applications use JavaScript checking `window.top !== window.self` and attempting to break out of frames. This is not a reliable sole control: scripts can fail to run, be sandboxed, or be interfered with by the embedding context, and can break legitimate integrations.

If frame-busting is retained for compatibility, treat it as a secondary layer. Decisions allowing framing must be enforced via HTTP response headers from the server or gateway.

### 8.2. Iframe Sandbox

The `sandbox` attribute placed on an iframe by the embedding page restricts certain capabilities of the child document—such as scripts, form submissions, popups, or top-level navigation—depending on granted tokens. This is a control held by the embedder over its iframe; the embedded application cannot rely on every external website applying sandboxing properly.

When the organization actively embeds third-party content, apply `sandbox` with minimal privileges and enable only genuinely required tokens. Do not add `allow-scripts`, `allow-same-origin`, `allow-forms`, or other permissions by default without evaluation. For first-party content, test sandbox configurations carefully because certain token combinations can weaken isolation.

### 8.3. Permissions Policy and Other Headers

`Permissions-Policy` can restrict browser feature access such as camera, microphone, or geolocation inside documents and frames. It does not replace `frame-ancestors` and is not a general anti-clickjacking control.

`Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy`, and other cross-origin policies address distinct browser boundaries. Do not treat them as substitutes for CSP `frame-ancestors` or X-Frame-Options.

## 9. Inventorying Headers and Configurations by Route

A website may emit responses through multiple layers: application, reverse proxy, CDN, API gateway, and hosting platform. Headers configured at one layer can be overwritten or stripped by another. Therefore, inspect the actual responses received by browsers.

| Item | Information to record | Evidence |
|---|---|---|
| Route | URL pattern, method, and login state | Route registry and feature list |
| Framing policy | `frame-ancestors`, `X-Frame-Options` | HTTP response headers per route |
| Allowed ancestors | Permitted origins, rationale, and owner | Approved allowlist |
| Header source | Whether app, proxy, CDN, or gateway sets headers | Deployment config and actual responses |
| Cookies | SameSite, Secure, HttpOnly, and Domain/Path | Redacted Set-Cookie headers |
| Action sensitivity | Actions, data, and impact level | Business flows and data classification |
| Authentication | Session, re-authentication, and step-up | IdP config and app logic |
| Embed use case | Widget, partner portal, or payment frame | Integration docs and owner contract |
| Browser support | Supported browsers/versions | Compatibility matrix and test results |
| Monitoring | CSP reports, header change logs, and frame errors | Telemetry, report endpoints, and audits |
| Ownership | Route owner, security contact, and approver | Service catalog or operations records |

### 9.1. Inspecting Actual Responses

Authorized HTTP tools can inspect headers for a route:

```bash
curl -sSI https://app.example.com/account/security
```

This command only reads response headers for a specific URL. Results can vary by CDN, cache, redirect, device, or authentication state. Check the right route and environment; if a session is needed, use a browser or an approved test account.

Check responses after redirects and on the final page as well. Do not inspect only the home page, because admin routes, error pages, confirmation pages, and framework-generated routes can carry different policies.

## 10. Scoped Clickjacking Testing

Testing must be restricted to approved domains, routes, environments, and features. Prefer staging with test accounts and synthetic data. Do not build pages tricking real users or perform impactful operations on production accounts.

Appropriate verification steps:

1. List routes with sensitive actions and routes permitted to be embedded.
2. Check `Content-Security-Policy` and `X-Frame-Options` response headers on each route.
3. Verify `frame-ancestors` matches policy across every ancestor in the frame chain.
4. Use an organization-controlled test page to verify browsers block or permit framing strictly per the allowlist.
5. Check post-login routes using test accounts and dedicated sessions.
6. Verify sensitive operations enforce appropriate confirmation or step-up controls.
7. Verify legitimate embedding flows are not broken by CSP/X-Frame-Options.
8. Inspect headers at CDN, proxy, gateway, and backend layers to detect overrides or inconsistencies.
9. Record browser, version, route, response headers, and observed outcomes.

Do not use overlays to trick employees or customers into performing actions. When demonstrating UI behavior, use a test page, harmless content, and buttons with no business impact. Never collect session cookies or login credentials during testing.

### 10.1. Testing CSP in Report Mode

`Content-Security-Policy-Report-Only` is not a framing-blocking mechanism. Do not rely on this mode to protect or verify enforcement of `frame-ancestors`; deploy the directive in an enforced HTTP response header and verify using an organization-controlled iframe test page. Report-Only can be used to observe impacts of other CSP directives, but never infer that a frame policy is enforced simply because CSP reports arrived.

Report endpoints must be protected against unnecessary data and excessive report volumes. CSP reports can contain URLs or contextual details; apply appropriate privacy, rate-limiting, and retention policies.

## 11. Prioritizing Findings and Remediation

| Finding | Potential impact | Initial remediation direction |
|---|---|---|
| Admin page lacks frame protection | Can be embedded to trick users into privileged actions | Set `frame-ancestors 'none'` or an approved narrow policy |
| Account settings allow any origin to embed | Email, MFA, or sharing permissions can be altered unintentionally | Block framing or allowlist specific origins |
| CSP has only `frame-src` without `frame-ancestors` | Current page can still be embedded by other sites | Add `frame-ancestors` directive in response headers |
| Using `X-Frame-Options: ALLOW-FROM` | Browsers may ignore intended policy | Use CSP `frame-ancestors`; XFO only as legacy supplement |
| Wildcard allowlist covers unmanaged subdomains | Weak subdomains can become valid ancestors | Narrow origins and audit subdomain governance |
| Relying solely on JavaScript frame-busting | Can be disabled or behave inconsistently | Enforce frame policies via HTTP headers |
| Sensitive action takes only one click | Tricked users can confirm operations | Add transaction-bound confirmation and step-up where appropriate |
| Header set at backend gets overwritten by proxy | Actual response lacks intended policy | Audit end-to-end and standardize header configuration |
| Sensitive route or error page missing headers | Part of the surface remains embeddable | Apply policies consistently across routes and states |
| SameSite treated as the sole defense | Some contexts or integrations still permit actions | Use frame protection and server-side authorization |

Assign high priority to admin pages, security settings, consent, transactions, and actions with hard-to-reverse impact. Read-only pages may carry lower priority, yet still require a defined framing policy and avoidance of data leaks when embedded.

## 12. Configuration Examples and Inventory Records

### 12.1. Response Policy Examples

For pages with no embedding needs:

```http
Content-Security-Policy: default-src 'self'; frame-ancestors 'none'
X-Frame-Options: DENY
```

For a dedicated embed page allowing only an identified portal:

```http
Content-Security-Policy: default-src 'self'; frame-ancestors 'self' https://portal.example.com
```

These are abbreviated examples; production CSPs must include directives suited to the application and be tested to avoid inadvertently loosening other policies. Do not copy sample headers verbatim into production without verifying actual script, style, image, connect sources, and embedding needs.

### 12.2. Clickjacking Surface Inventory Record Example

```yaml
clickjacking_surface:
  id: BROWSER-FRAME-ADMIN-001
  service: admin-portal
  route: /admin/security-settings
  environment: production
  page_classification:
    authentication: required
    actions:
      - change-mfa-policy
      - update-session-settings
    sensitivity: high
  framing:
    allowed: false
    csp_frame_ancestors: "'none'"
    x_frame_options: DENY
    header_owner: edge-security-policy
  session:
    cookie_secure: true
    cookie_httponly: true
    cookie_samesite: Lax
  action_controls:
    object_level_authorization: required
    step_up_for_sensitive_changes: enabled
    audit: enabled
  dependencies:
    - admin-frontend
    - identity-provider
    - edge-proxy
  ownership:
    owner_team: identity-platform
    security_contact: application-security
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: route-registry-and-http-response-review
    validation_status: owner-confirmed
```

Values above illustrate structure only. Check actual response headers across every layer, cookie state on supported browsers, and server-side logic of actions. `step_up_for_sensitive_changes: enabled` requires evidence from the authentication flow, not merely a declared configuration.

## 13. Lifecycle and Change Monitoring

Framing policies can change when adding partner portals, switching domains, changing CDNs, creating new routes, or modifying authentication configs. Integrate clickjacking controls into UI design and release workflows.

Reference lifecycle:

1. **Registration:** identify route, functionality, owner, and embedding need.
2. **Classification:** assess actions, data, sessions, and impact level.
3. **Design:** select CSP `frame-ancestors`, X-Frame-Options, and action controls.
4. **Approval:** confirm embedded origins, owners, and route scope if exceptions apply.
5. **Deployment:** configure headers at the accountable layer and verify actual responses.
6. **Operations:** monitor header changes, origins, routes, and legitimate embedding errors.
7. **Review:** verify origins remain needed, subdomains remain managed, and browser support holds.
8. **Decommission:** remove origins from allowlists and revoke related privileges.

Changes to monitor include new sensitive routes, relaxed CSPs, new origins in `frame-ancestors`, added wildcards, removed X-Frame-Options, SameSite cookie changes, proxy/CDN header overrides, and new embedding features.

Metrics to track:

- Percentage of sensitive routes with verified frame policies.
- Count of production routes missing `frame-ancestors` or X-Frame-Options per policy.
- Count of external origins permitted to embed and exceptions overdue for review.
- Count of CSP/header changes unlinked to releases or approvals.
- Percentage of legitimate embedding flows tested across the browser support matrix.
- Count of findings related to sensitive actions lacking step-up or transaction confirmation.

Metrics require explicit scope and denominator. If the inventory omits post-login routes, CMS-generated routes, or separate admin UIs, coverage percentages will not reflect the full browser surface.

## 14. Clickjacking Surface Inventory Checklist

- [ ] Inventoried public routes, post-login routes, and admin pages.
- [ ] Classified sensitive actions such as changing MFA, granting roles, payments, deletions, and sharing.
- [ ] Determined which pages require legitimate embedding and which origins are permitted.
- [ ] Routes not needing embedding enforce CSP `frame-ancestors 'none'` or equivalent policies.
- [ ] Routes permitting only same-origin use `frame-ancestors 'self'` appropriately.
- [ ] External origins are declared explicitly with owners and business justifications.
- [ ] Broad wildcards or `X-Frame-Options: ALLOW-FROM` are not used as primary controls.
- [ ] `frame-ancestors` is sent via HTTP response headers, never placed in meta tags.
- [ ] Distinguished `frame-ancestors` from `frame-src`.
- [ ] Verified the entire ancestor chain and actual responses through CDN/proxy/gateway.
- [ ] Session cookies carry appropriate attributes; SameSite is not treated as the sole control.
- [ ] Sensitive actions enforce server-side authorization and appropriate additional confirmation.
- [ ] Organization-embedded iframes apply sandboxing and minimal privileges where appropriate.
- [ ] JavaScript frame-busting is not the sole defense layer.
- [ ] Testing uses test pages, accounts, and data within approved scope.
- [ ] CSP/headers and origin allowlists are monitored, approved, and periodically reviewed.

## Conclusion

Clickjacking exploits UI embedding capabilities to trick users into interacting with an authenticated page without realizing the true target. The surface to inventory includes routes, session states, sensitive operations, origins permitted to embed, and infrastructure layers generating HTTP responses. CSP `frame-ancestors` is the primary control restricting ancestors; X-Frame-Options can assist older browsers. SameSite cookies, transaction confirmation, step-up authentication, server-side authorization, and sandboxing for organization-embedded iframes serve as contextual supplementary layers. When policies are applied consistently, verified on actual responses, and tied to owners and change lifecycles, organizations reduce the risk of legitimate interfaces being abused to trigger unintended actions.
