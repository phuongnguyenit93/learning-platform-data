# Frame Embedding: Controlling Which Websites Are Allowed to Embed a Page via Iframe

## 1. What Is Frame Embedding?

**Frame embedding** is when a web page displays another document inside its content area using elements such as `iframe`, `frame`, or `object` according to the browser's corresponding mechanisms. This is a legitimate web feature: applications can embed maps, videos, payment pages, dashboards, or UI components from other systems.

However, if a sensitive page allows any website to embed it, an attacker can use their own UI to place the real page underneath a deceptive layer of content. The user thinks they are clicking a normal button, but the click or touch interaction actually lands on a button on the embedded page. This is the foundation of **clickjacking** (UI redressing).

For example, an account page has a "Confirm" or "Enable feature" button. If that page allows itself to be embedded, another website can place a transparent iframe or align it beneath a fake button. The user does not realize the real UI is receiving the interaction.

**Frame embedding defense** controls who can place the application's page inside a nested browsing context. The modern mechanism is the CSP directive **frame-ancestors**; the **X-Frame-Options** header serves as an older compatibility layer. It must be configured correctly on the response of the page to be protected, while distinguishing it from `frame-src`, which controls which frames the current page is allowed to embed.

This lesson belongs to the **Clickjacking** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The module analyzes security boundaries between the browser, origin, cookies, and web applications, while practicing XSS, CSRF, and clickjacking defenses using CSP, security headers, and real-world behavior verification. This lesson focuses on permissions to embed a page, nested ancestor chains, how to allow trusted parents, and how to test in the browser.

### Learning Objectives

After this lesson, learners can:

1. Explain frame embedding and how it creates conditions for clickjacking.
2. Distinguish the embedded page (framed document) from the parent page (embedding document).
3. Configure CSP `frame-ancestors` to block or allowlist parent origins.
4. Distinguish `frame-ancestors` from `frame-src`, `child-src`, and `default-src`.
5. Understand the role, limitations, and compatibility of `X-Frame-Options`.
6. Analyze nested frame chains and why every ancestor must be allowed.
7. Use `iframe sandbox` and related attributes to reduce privileges of embedded content.
8. Select policies for public pages, login pages, dashboards, and integration flows.
9. Inspect response headers, DevTools Console, and actual behavior during embedding.

## 2. How Does Clickjacking Work?

Clickjacking is a technique that tricks users into interacting with a different UI than the one they think they are operating on. An attacker does not necessarily need to read the target page's content. The browser only needs to load that page into an iframe and have the user perform an action over the overlaid or misaligned area.

A general scenario:

1. The user is logged in to `app.example.test`.
2. `attacker.test` opens a page with an iframe pointing to `app.example.test/settings`.
3. The attacking page places a fake UI layer on top of the iframe.
4. The user clicks a fake button such as "Watch video" or "Claim prize".
5. The actual interaction goes to a control on the underlying account page.
6. If the application lacks confirmation or additional checks, the action may be executed under the active logged-in session.

Example illustrating an embedding structure in a lab environment:

~~~html
<iframe
  src="https://app.example.test/settings"
  title="Embedded page"
></iframe>
~~~

This is only an example of a frame structure. Defense must be implemented in the response of `app.example.test` so the browser knows that the page is not allowed to be embedded by untrusted parents.

### 2.1. Why Does SOP Not Block Clickjacking?

The Same-Origin Policy restricts a cross-origin page from reading the DOM and data of an embedded page. However, SOP does not by default prohibit another page from creating an iframe or displaying a cross-origin page.

Thus, two things can be true at the same time:

- `attacker.test` cannot read the DOM content of `app.example.test`.
- The browser can still render `app.example.test` inside an iframe and forward mouse/touch interactions to that area.

Clickjacking primarily exploits the fact that **a page can be displayed and receive interactions**, without requiring the attacker to read the response. A dedicated framing policy such as `frame-ancestors` or `X-Frame-Options` is needed.

### 2.2. Clickjacking Is More Than Just Transparent Iframes

Variants may use:

- Transparent or very low-opacity iframes.
- Offset or partially cropped iframes.
- Fake content overlaid on real controls.
- Multiple nested frames.
- Navigation or popup windows to create a confusing interaction flow.
- Interfaces optimized for touch interactions on mobile devices.

Therefore, simply looking for an iframe with opacity 0 is insufficient to detect or defend against clickjacking. Restrict framing permissions in the browser and design confirmations for sensitive actions.

## 3. Roles of the Embedding Page and Framed Page

Two sides must be distinguished:

- **Embedding page / parent:** the document that contains the iframe and requests embedding another page.
- **Framed page / child:** the document loaded by the browser inside the iframe.

Example:

~~~html
<!-- Parent page: portal.example.test -->
<iframe src="https://billing.example.test/payment"></iframe>
~~~

In the example, `portal.example.test` is the parent; `billing.example.test` is the framed page.

If `billing.example.test` wants to allow only `portal.example.test` to embed it, the header must be sent by `billing.example.test`:

~~~http
Content-Security-Policy: frame-ancestors https://portal.example.test
~~~

The parent page cannot declare on the child's behalf that the child may only be embedded by certain websites. The decision to allow or deny embedding belongs to the framed page's response.

### 3.1. Framing Permission Is the Target Page's Policy

A CSP configuration on `portal.example.test` cannot replace `frame-ancestors` on `billing.example.test`. If the portal sets `frame-src` to allow billing, that only states the portal is allowed to load billing in a frame; it does not state that billing is allowed to appear inside the portal.

Two independent directions must be considered:

1. Is the parent allowed to load the child? Use `frame-src` on the parent.
2. Does the child allow the parent to embed it? Use `frame-ancestors` on the child.

## 4. CSP `frame-ancestors`

**`frame-ancestors`** is a CSP directive specifying which ancestors are allowed to embed the current document. It checks the ancestor browsing contexts in the frame chain, including the immediate parent and higher ancestors.

Example blocking all framing:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

Allowing only the same origin:

~~~http
Content-Security-Policy: frame-ancestors 'self'
~~~

Allowing the same origin and a specific portal:

~~~http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.test
~~~

If an ancestor does not match the source list, the browser refuses to load the document into the frame and logs a CSP violation. When accessing the URL directly at the top level, there are no ancestors to check, so `frame-ancestors` does not block opening the page directly.

### 4.1. `'none'`: Do Not Allow Any Page to Embed

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

This is a strong choice for account pages, admin pages, or pages without iframe integration needs. It prevents even a same-origin parent from embedding the page.

If a product has a widget that needs to be embedded, do not use `'none'` on that widget; design a specific origin allowlist instead.

### 4.2. `'self'`: Allow Only Same Origin

~~~http
Content-Security-Policy: frame-ancestors 'self'
~~~

`'self'` is based on the framed document's origin. An origin consists of scheme, host, and port. A different subdomain is generally not considered the same origin, even when sharing the same registrable domain.

For example, `app.example.test` and `portal.example.test` are two different origins. If the portal needs to embed the app, `'self'` alone will block it.

### 4.3. Specific Host Source

~~~http
Content-Security-Policy: frame-ancestors https://portal.example.test
~~~

A host source should explicitly declare scheme, host, and port if necessary. This helps avoid unintentionally allowing more origins than intended.

If the portal has multiple environments:

~~~http
Content-Security-Policy: frame-ancestors https://portal.example.test https://portal-staging.example.test
~~~

Include staging in a production policy only when strictly necessary. It is better for the policy to be configured per environment and not carry test origins into production.

### 4.4. Wildcards and Scheme Sources

Broader source expressions can be used per CSP syntax, but wildcards expand the scope of trust. Example allowing subdomains:

~~~http
Content-Security-Policy: frame-ancestors https://*.example.test
~~~

Carefully audit subdomain scope, tenant hosts, legacy systems, and DNS. A compromised subdomain can become an authorized parent allowed to embed a sensitive page.

Do not use wildcards just to avoid integration errors. Prefer exact allowlists for verified parents.

### 4.5. Do Not Use `'unsafe-inline'` or Nonces for `frame-ancestors`

`frame-ancestors` is a source list for ancestor origins. It does not accept nonces/hashes like `script-src` and does not use `'unsafe-inline'` to allow a parent. Declare appropriate origin sources instead.

## 5. `frame-ancestors` Does Not Fall Back to `default-src`

This is a common point of confusion when writing CSP.

**`frame-ancestors` does not fall back to `default-src`.** If a policy only has:

~~~http
Content-Security-Policy: default-src 'self'
~~~

that does not automatically restrict which websites are allowed to embed the current page.

To forbid or restrict embedding, it must be explicitly declared:

~~~http
Content-Security-Policy: default-src 'self'; frame-ancestors 'none'
~~~

Or:

~~~http
Content-Security-Policy: default-src 'self'; frame-ancestors 'self' https://portal.example.test
~~~

Do not infer `frame-ancestors` from `default-src`, `frame-src`, or `child-src`. They control different directions.

## 6. Distinguishing `frame-ancestors`, `frame-src`, and `child-src`

These directives have similar names but address different questions:

| Directive | Configured On | Question |
| --- | --- | --- |
| `frame-ancestors` | Framed page / child | Which websites are allowed to embed the current page? |
| `frame-src` | Embedding page / parent | Which URLs is the current page allowed to load into an iframe/frame? |
| `child-src` | Parent, per legacy fallback mechanism | Which sources are allowed for workers/frames in supporting browsers; `frame-src` can override for frames. |
| `default-src` | Current document | Fallback for certain fetch directives; does not apply to `frame-ancestors`. |

Example parent portal:

~~~http
Content-Security-Policy: default-src 'self'; frame-src https://billing.example.test
~~~

The portal is allowed to load billing in a frame according to `frame-src`.

Example child billing:

~~~http
Content-Security-Policy: frame-ancestors https://portal.example.test
~~~

Billing allows the portal to embed it.

For the integration to work, both sides must permit it under their respective policies. A parent may allow a child while the child still rejects the parent; conversely, a child may allow the parent while the parent still blocks the child's URL.

### 6.1. `frame-src` Does Not Protect the Child from Clickjacking

If `app.example.test` only configures:

~~~http
Content-Security-Policy: frame-src 'self'
~~~

then the app only restricts which frames the app itself is allowed to load. That does not stop `attacker.test` from embedding the app in their iframe. To protect the app from being embedded, `frame-ancestors` is needed on the app's response.

### 6.2. `child-src` Does Not Replace `frame-ancestors`

`child-src` was historically used as a fallback for certain frame/worker resource types. It is not a directive controlling which ancestors are allowed to contain the current document. Do not use `child-src` in place of `frame-ancestors`.

## 7. Nested Frames: Every Ancestor Must Be Allowed

A framed page may sit inside multiple layers of iframes:

~~~text
top.example.test
  └── portal.example.test
        └── app.example.test
~~~

If `app.example.test` declares:

~~~http
Content-Security-Policy: frame-ancestors https://portal.example.test
~~~

the browser checks the entire ancestor chain. `top.example.test` is also an ancestor; if it does not match the policy, embedding may be blocked even though the immediate parent is `portal.example.test`.

If both ancestors are legitimate parents:

~~~http
Content-Security-Policy: frame-ancestors https://portal.example.test https://top.example.test
~~~

then every ancestor in the chain must match an allowed source expression.

Key takeaway: `frame-ancestors` does not check only the immediate parent. If a system integrates through multiple frame layers, the entire real ancestor chain must be listed and tested.

### 7.1. Do Not Allow an Unknown Ancestor Just Because the Immediate Parent Is Trusted

Suppose `portal.example.test` is a legitimate partner, but it is embedded inside `attacker.test`. If the child policy only checked the portal, one might assume the portal is trustworthy enough. The browser checks the entire ancestor chain to prevent a valid frame from being wrapped inside an unauthorized page.

If multi-layer integration must be allowed, identify every exact origin that can appear in the chain and why they are trusted.

## 8. `X-Frame-Options`: Legacy Compatibility Layer

**`X-Frame-Options` (XFO)** is an HTTP response header used prior to CSP `frame-ancestors` to control whether a page may be embedded in a frame.

Two common values:

~~~http
X-Frame-Options: DENY
~~~

Blocks the page from being displayed in a frame.

~~~http
X-Frame-Options: SAMEORIGIN
~~~

Allows framing only from the same origin according to the supporting browser's handling.

Some older systems used `ALLOW-FROM`, but this value is deprecated and not consistently supported. Do not use `ALLOW-FROM` to build a modern parent allowlist.

### 8.1. `DENY` and `SAMEORIGIN`

| Value | Behavior |
| --- | --- |
| `DENY` | Disallows embedding in a frame. |
| `SAMEORIGIN` | Allows framing when ancestors satisfy the browser's same-origin rules. |
| `ALLOW-FROM` | Legacy/lacks broad compatibility; do not use for new designs. |

If a page does not need to be embedded, `DENY` is the clear legacy choice. If same-origin integration is needed, `SAMEORIGIN` can support older browsers.

### 8.2. CSP `frame-ancestors` and XFO

CSP `frame-ancestors` is the modern mechanism, supporting multi-origin allowlists. XFO has only limited options and cannot express an arbitrary list of parents.

In modern browsers, CSP `frame-ancestors` takes precedence when present, and XFO is not used to override a valid `frame-ancestors` policy. However, XFO can still be sent to support older browsers as long as its value does not conflict with CSP.

Example of a combination to avoid:

~~~http
Content-Security-Policy: frame-ancestors https://portal.example.test
X-Frame-Options: DENY
~~~

Modern browsers evaluate `frame-ancestors` per CSP; older browsers that only understand XFO may block the portal. The result is inconsistent integration. If portal embedding is needed while still supporting older browsers, `XFO SAMEORIGIN` also cannot express a cross-origin portal; you must clearly decide on browser support and acceptable compatibility levels.

### 8.3. Do Not Use XFO `ALLOW-FROM` for Multi-Origin Allowlists

`ALLOW-FROM` is not a substitute for `frame-ancestors`. Browsers may ignore it or handle it differently. For multiple parent origins, use CSP `frame-ancestors`; determine fallback behavior for older browsers according to product requirements.

## 9. Headers Must Be Sent from the Framed Response

`frame-ancestors` and `X-Frame-Options` are response headers of the **document to protect**.

Example response from `app.example.test`:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
~~~

Configuring headers only on `portal.example.test` does not replace the policy of `app.example.test`.

Ensure headers appear on all sensitive HTML responses that could be embedded:

- Login pages.
- Account settings pages.
- Admin dashboards.
- Transaction confirmation pages.
- Password reset or security information update pages.
- Error pages containing sensitive content.
- Routes returning HTML through multiple backends or reverse proxies.

Some routes may be rendered by a different service or go through redirects. Inspect the final response containing the document embedded by the browser, not just the first response in a redirect chain.

## 10. `frame-ancestors` Must Use an HTTP Header

`frame-ancestors` has no effect when declared via a `<meta>` element:

~~~html
<meta
  http-equiv="Content-Security-Policy"
  content="frame-ancestors 'none'"
>
~~~

Browsers do not enforce `frame-ancestors` from meta CSP. Send it via an HTTP response header:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

This differs from some other CSP directives that can be declared in meta tags where supported. For `frame-ancestors`, configuration in the response header is mandatory.

## 11. Multiple CSP Policies and `frame-ancestors`

A response may receive multiple enforcing CSP policies. Browsers apply all active policies; an ancestor must be permitted by each relevant policy.

Example:

~~~http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.test
Content-Security-Policy: frame-ancestors 'self'
~~~

The cross-origin portal is blocked by the second policy. The second policy does not expand permissions; it narrows the set of allowed ancestors.

This commonly happens when CSP is added across the application, framework, reverse proxy, or CDN. If a legitimate portal is still blocked, inspect all response headers rather than looking at only a single header in application source configuration.

### 11.1. Report-Only

CSP Report-Only can be used to observe `frame-ancestors` violations without blocking embedding under that Report-Only policy:

~~~http
Content-Security-Policy-Report-Only: frame-ancestors 'self' https://portal.example.test
~~~

Report-Only does not replace an existing enforcing policy. If the page has no enforcing policy yet, Report-Only also does not protect against clickjacking on its own. Use it to observe before rolling out enforcement, not as an active defense layer.

## 12. Allowing Trusted Parents: Designing an Allowlist

Many products require controlled embedding, for example:

- Payment widgets inside an enterprise portal.
- Dashboards embedded inside internal admin pages.
- Partner applications with integration agreements.
- Login pages or SSO content in a custom-designed flow.

An allowlist should be based on verified origins:

~~~http
Content-Security-Policy: frame-ancestors https://portal.example.test https://admin.example.test
~~~

An origin includes scheme, host, and port. Do not check only the top-level domain or a string suffix. The following two hosts are different origins:

~~~text
https://portal.example.test
https://portal.example.test.attacker.test
~~~

Do not use broad wildcards like `*.example.test` if not all subdomains share the same trust level. If allowing dynamic subdomains, manage subdomain creation, revocation, and ownership as part of the threat model.

### 12.1. Do Not Build an Allowlist by Reflecting Arbitrary `Origin`

An anti-pattern is reading the `Origin` header from the request and echoing it straight into the `frame-ancestors` response:

~~~text
Content-Security-Policy: frame-ancestors <client-supplied Origin>
~~~

Without verifying `Origin` against a server-side static allowlist, an attacker can choose their own parent origin and make the policy allow them. Parse the origin, match it against a configured list, and only return a policy corresponding to approved configurations.

If the response varies by `Origin`, consider cache keys and `Vary` so a CDN/proxy does not serve one origin's policy to another origin. Static configuration per route or tenant is usually easier to control.

### 12.2. Separate Embeddable Routes from Non-Embeddable Routes

If only a widget needs embedding, grant the `frame-ancestors` allowlist to the widget route. Other account or admin routes can use `frame-ancestors 'none'`. Do not open framing permissions application-wide just because one integration page needs an iframe.

## 13. `iframe sandbox`: Restricting Capabilities of Embedded Content

The `sandbox` attribute on an iframe can impose additional restrictions on the child document:

~~~html
<iframe
  src="https://widgets.example.test/report"
  title="Report"
  sandbox
></iframe>
~~~

By default, `sandbox` applies a set of restrictions such as blocking scripts and limiting certain navigations/forms per HTML rules. Individual permissions can be enabled using tokens in the `sandbox` attribute when genuinely needed.

Example:

~~~html
<iframe
  src="https://widgets.example.test/report"
  title="Report"
  sandbox="allow-scripts"
></iframe>
~~~

### 13.1. Grant Only Needed Permissions

Common tokens:

| Token | General Meaning |
| --- | --- |
| `allow-scripts` | Allows scripts inside the frame to run. |
| `allow-forms` | Allows form submission. |
| `allow-same-origin` | Preserves the document's real origin instead of a sandboxed opaque origin. |
| `allow-popups` | Allows opening popups according to sandbox rules. |
| `allow-downloads` | Allows downloads in supported cases. |
| `allow-top-navigation` | Allows top-level navigation; broad privilege, requires caution. |
| `allow-top-navigation-by-user-activation` | Allows top navigation with user activation per browser rules. |

Do not add every token just to make a widget work. Start with an empty `sandbox` without tokens and only open permissions proven to be necessary.

### 13.2. `allow-scripts` Combined with `allow-same-origin`

For same-origin content, combining `allow-scripts` and `allow-same-origin` can significantly reduce the benefit of sandboxing: scripts in the frame may have same-origin access and in some scenarios access the parent to remove the `sandbox` attribute or interact with the parent document.

Do not use this pair mechanically for untrusted content. If scripts are needed, consider serving the content from a separate origin and granting only minimal permissions.

### 13.3. Sandbox Does Not Replace `frame-ancestors`

`sandbox` is the embedding page's policy applied to the child frame it creates. `frame-ancestors` is the framed page's policy regarding who is allowed to embed it. The two mechanisms complement each other but do not replace one another.

## 14. Other Iframe Attributes

Several attributes help control how a frame behaves:

~~~html
<iframe
  src="https://widgets.example.test/report"
  title="Report"
  loading="lazy"
  referrerpolicy="strict-origin"
  sandbox="allow-scripts"
></iframe>
~~~

- `title` helps assistive technologies describe the frame.
- `loading="lazy"` defers loading frames outside the viewport; not a security boundary.
- `referrerpolicy` controls referrer information sent when loading the frame; it does not decide who is allowed to embed.
- `allow` can grant Permissions Policy features such as camera or microphone to the frame; grant only when needed.
- `sandbox` restricts certain capabilities of the child document.

Do not confuse the `allow` attribute with `frame-ancestors`. `allow` manages feature permissions granted to the frame; `frame-ancestors` controls which ancestors may embed the framed document.

## 15. JavaScript Frame-Busting: Why It Should Not Be the Primary Layer

Some legacy applications use JavaScript to detect whether they are inside an iframe:

~~~js
if (window.top !== window.self) {
  window.top.location = window.self.location;
}
~~~

This approach is commonly called frame-busting. It is not a reliable primary defense because:

- Scripts may fail to run or be blocked before execution.
- `sandbox` can restrict top navigation.
- Cross-origin restrictions can cause unexpected behavior.
- Race conditions or logic bypasses may exist.
- Some UI redressing techniques do not depend on frame-busting scripts running properly.

Use `frame-ancestors` and `X-Frame-Options`. JavaScript detection can only serve as an auxiliary layer in certain legacy applications, not a replacement for response security headers.

## 16. Clickjacking and Supplementary Defense Layers

`frame-ancestors`/XFO prevent a page from being embedded by unauthorized parents. However, if a product intentionally allows a portal to embed a sensitive page, you still need to evaluate how actions are confirmed.

Supplementary layers:

1. **Confirm sensitive actions:** require the user to confirm specific details before transferring funds, deleting data, or changing permissions.
2. **Re-authentication/step-up:** require a password/MFA close to the time of critical operations.
3. **CSRF defense:** verify CSRF tokens and request origin for state-changing operations; clickjacking and CSRF are distinct issues and can coexist.
4. **Clear UI:** display account name, amount, transaction target, and status before confirmation.
5. **Reduce widget privileges:** use `sandbox` and Permissions Policy for embedded content.
6. **Do not trust frame size/opacity:** parent-side CSS can alter how the frame is displayed; do not rely on parent UI to determine what the user actually saw.

If an application allows a parent origin to integrate, both that parent and any ancestors that might wrap it must be protected. An origin allowlist does not automatically prove that content displayed in the frame is accurate or free from parent manipulation.

## 17. Choosing a Policy by Page Type

| Page Type | Typically Appropriate Framing Policy | Reason |
| --- | --- | --- |
| Account, personal profile | `frame-ancestors 'none'` | No iframe integration needed; reduces clickjacking. |
| Internal administration | `'none'` or verified internal parent | Interface holds sensitive privileges. |
| Public widget | Allowlist specific partner origins | Needs controlled embedding support. |
| Payment page | Approved integration parents only | Keeps embedding flow explicit and reduces UI redressing. |
| Read-only public content | May allow framing per product requirement | Still needs assessment of tracking, UI, and action permissions. |
| Login/SSO page | Per IdP/SP design and actual flow | Blocking too strictly may break login flows; opening too broadly increases risk. |

Do not use one blanket policy for all routes when embedding needs differ. In particular, do not open `frame-ancestors` broadly across the entire host just because one widget needs to be embedded.

## 18. Lab A — Testing `frame-ancestors 'none'`

Create a test parent page on origin A and a framed page on origin B under your control. On B's HTML response, configure:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

Parent A contains:

~~~html
<iframe
  src="https://child.example.test/frame-demo"
  title="Frame demo"
></iframe>
~~~

Open the parent and observe:

1. The frame does not display the document per the policy.
2. DevTools Console records a `frame-ancestors` violation.
3. Opening the child URL directly in a top-level tab remains accessible unless blocked by another policy.
4. Inspect the child's response to verify it carries the right CSP header.

**Goal:** distinguish blocking embedding from blocking direct access.

## 19. Lab B — Allowlisting a Parent Origin

On the framed page, replace the policy with:

~~~http
Content-Security-Policy: frame-ancestors https://portal.example.test
~~~

Create a parent on the exact origin `portal.example.test` and another parent on `attacker.example.test` or an unauthorized test origin.

Verify:

- The allowlisted parent can embed the child.
- The parent outside the allowlist is blocked by the browser.
- Changing the parent's scheme or port can cause the origin to no longer match.
- If the parent is placed inside another top-level frame, the ancestor chain must also be permitted.

Do not use wildcards just to make all test parents work.

## 20. Lab C — Distinguishing `frame-src` and `frame-ancestors`

Create a parent with policy:

~~~http
Content-Security-Policy: frame-src https://child.example.test
~~~

Create a child with policy:

~~~http
Content-Security-Policy: frame-ancestors https://portal.example.test
~~~

Test the scenarios:

1. Parent portal allows child, but child does not allow portal: frame is blocked.
2. Child allows portal, but parent does not allow child via `frame-src`: frame is blocked.
3. Both policies allow: frame can load if there are no other errors.

**Goal:** confirm that the two directives protect two different directions.

## 21. Lab D — Testing `X-Frame-Options` and CSP

On the child's response, try:

~~~http
X-Frame-Options: DENY
~~~

Then test in target browsers. Try adding CSP `frame-ancestors` and observe how modern browsers prioritize CSP when this directive is present.

Compare older browsers or browsers lacking `frame-ancestors` support if your organization still needs to support them. Do not rely on `ALLOW-FROM`; it lacks sufficiently broad compatibility for new designs.

Record:

- Actual response headers.
- Browser/version.
- Parent origin and ancestor chain.
- Console message.
- Whether the frame loaded or was blocked.

## 22. Frame Embedding Review Checklist

- [ ] Identify which routes genuinely need to be embedded.
- [ ] For pages not needing embedding, set CSP `frame-ancestors 'none'`.
- [ ] For pages needing embedding, allowlist specific verified origins.
- [ ] Send `frame-ancestors` in an HTTP response header; do not use a `<meta>` element.
- [ ] Do not assume `frame-ancestors` falls back to `default-src`.
- [ ] Distinguish `frame-ancestors` (who embeds this page) from `frame-src` (whom this page embeds).
- [ ] Check the entire ancestor chain, not just the immediate parent.
- [ ] Check all CSP headers; multiple enforcing policies apply simultaneously.
- [ ] If using `X-Frame-Options`, choose `DENY` or `SAMEORIGIN` according to compatibility needs.
- [ ] Do not rely on `ALLOW-FROM` for multi-origin allowlists.
- [ ] Ensure CSP and XFO do not produce unexpected divergent behavior in older browsers.
- [ ] Configure on the framed page's response and cover all sensitive routes.
- [ ] Do not reflect arbitrary `Origin` into `frame-ancestors`.
- [ ] If the policy varies by `Origin`, review `Vary` and cache keys.
- [ ] Separate embeddable widgets from account/admin pages that do not need embedding.
- [ ] Use `iframe sandbox` for less-trusted child content and grant minimal privileges.
- [ ] Consider the risks when combining `allow-scripts` and `allow-same-origin`.
- [ ] Use Permissions Policy/`allow` only for features the frame requires.
- [ ] Do not use JavaScript frame-busting as the primary protection layer.
- [ ] Add CSRF defense, transaction confirmation, and re-authentication for sensitive actions.
- [ ] Test with allowed parents, denied parents, and nested frame chains.
- [ ] Inspect DevTools Console and response headers on target browsers.

## 23. Common Misconceptions

| Statement | Assessment | Explanation |
| --- | --- | --- |
| "SOP prevents other websites from embedding my page." | **False** | SOP restricts data reading; framing can still occur. |
| "`frame-src` prevents other websites from embedding the current page." | **False** | `frame-src` controls frames the current document loads; `frame-ancestors` controls who embeds the current document. |
| "`default-src 'none'` automatically forbids framing." | **False** | `frame-ancestors` does not fall back to `default-src`. |
| "You only need to allow the immediate parent." | **False** | Browsers check every ancestor in the frame chain. |
| "`frame-ancestors` can be placed in meta CSP." | **False** | This directive requires an HTTP response header. |
| "`X-Frame-Options ALLOW-FROM` is supported by all browsers." | **False** | Legacy value and lacks broad compatibility. |
| "CSP `frame-ancestors` and XFO are always combined additively." | **False** | Modern browsers prioritize `frame-ancestors` when present; older browsers may only understand XFO. |
| "The parent configuring `frame-src` is enough to protect the child." | **False** | The child must set its own `frame-ancestors`/XFO. |
| "If transparent iframes are blocked, clickjacking is completely solved." | **False** | Framing protection and action confirmation design are both needed; there are many UI redressing variants. |
| "`sandbox` replaces `frame-ancestors`." | **False** | `sandbox` limits child privileges; `frame-ancestors` limits ancestors. |
| "JavaScript frame-busting is reliable enough." | **False** | Can be disabled or fail to run; use response headers. |
| "Allowing a portal means all ancestors above it are safe." | **False** | The entire chain must match the policy and fit within the threat model. |
| "If CSP blocks clickjacking, CSRF defense is unnecessary." | **False** | The two mechanisms address different threats and may both be needed. |

## 24. Summary

Frame embedding is a useful feature, but it can pave the way for clickjacking if sensitive pages are embedded by untrusted websites. CSP **`frame-ancestors`** is the modern mechanism for deciding which ancestors are allowed to host the current page. **`X-Frame-Options`** adds legacy compatibility with `DENY` and `SAMEORIGIN` options.

Three principles to remember:

1. **Protect at the framed page:** send `frame-ancestors` on the response of the page to protect; use `'none'` if embedding is not needed and an exact origin allowlist if integrations exist.
2. **Distinguish policy directions:** `frame-ancestors` answers who may embed this page; `frame-src` answers which pages this page may embed. Check every ancestor in the chain.
3. **Combine appropriate layers:** XFO for older browsers, `sandbox` for child privileges, CSRF and additional confirmation for sensitive actions. Do not rely on JavaScript frame-busting as the primary layer.

When reviewing an iframe, ask: **who is the immediate parent, which ancestors sit above it, which origins does the child response allow, does the parent allow loading the child, and what sensitive actions could still be tricked in the embedded UI?** Clearly answering these questions helps control embedding while still supporting integrations that are genuinely required.
