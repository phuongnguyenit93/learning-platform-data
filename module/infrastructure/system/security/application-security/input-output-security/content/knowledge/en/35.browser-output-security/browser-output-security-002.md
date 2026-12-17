# Frame embedding and output-related clickjacking

This lesson belongs to module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, within the **Browser output security** chapter. It explains how to control whether a web page may be embedded inside a frame on another website, why clickjacking can cause users to interact with overlaid or deceptive interfaces, and how to configure response headers to restrict frame embedding.

When a server returns HTML, a browser can render that page in an independent window or inside an `iframe`, `frame`, or similar embedded context. If a sensitive page allows untrusted websites to embed it, an attacker can place the real page beneath misleading interface layers so that users accidentally click buttons, links, or interactive regions of the real page. This is an output and browser-interface protection issue; it must be controlled on the embedded page's response while also protecting sensitive actions with authorization, CSRF protection, and appropriate business confirmations.

## 1. What is frame embedding?

Frame embedding is how a browser displays one HTML document inside another document. Common mechanisms include:

- `iframe`: embeds an independent page inside the current page.
- `frame` and `frameset`: legacy mechanisms rarely used in modern applications.
- `object` or `embed`: can load document content or renderable resources.
- Platform components/portals that can create similar embedded contexts.

A page inside a frame is commonly called the framed document or child document; the page containing the frame is the parent/embedding document. A page can sit inside multiple nested frames—for instance, an application page inside a portal frame, and the portal itself inside an aggregator page's frame.

Embedding has legitimate use cases:

- An enterprise portal displaying a dashboard from another application.
- A payment provider embedding checkout into a storefront.
- An application supporting document or report viewing.
- A product providing a widget embedded by partners.
- A login or consent page integrated into a designed product flow.

However, a page that does not need to support embedding should refuse to be framed. For pages containing personal data, sessions, administrative functionality, or state-changing actions, the framing policy must be clearly defined per use case.

## 2. What is clickjacking?

Clickjacking (UI redressing) is a technique that tricks users into interacting with a different interface than the one they think they are operating. A malicious page can display bait content enticing users to click while a frame containing the target page is overlaid or aligned to capture the actual interaction.

Users may believe they are:

- Clicking a video play button, while actually clicking a confirmation button on an account page.
- Closing an advertisement, while actually triggering an action inside an embedded application.
- Selecting an element in a game, while actually clicking a button to grant permissions or change settings.
- Clicking a seemingly harmless area of the UI, while actually interacting with a sensitive feature.

Clickjacking does not necessarily require reading the DOM or response of the target page. A browser can still display a cross-origin page in a frame and forward mouse/keyboard actions to that page, even though the Same-Origin Policy prevents the parent script from reading content inside the frame.

Therefore, the fact that the parent page's JavaScript cannot read a cross-origin DOM does not mean users cannot be tricked into clicking the embedded UI.

## 3. Why is clickjacking related to output?

The server produces HTML and response headers; the browser uses them to decide whether the document is allowed to be displayed inside a frame. If a sensitive page omits a framing policy, the browser may allow an unwanted origin to embed it.

When that happens, an attacker can control the outer UI layer, layout, bait content, and frame positioning. The target page's content is still rendered by the browser using the logged-in user's session. This creates risk when the page contains buttons or controls that perform actions based on the current session.

Framing protection is a control on HTML output. It complements other controls:

- Authentication verifies the user.
- Authorization checks whether the user has permission to perform the action.
- CSRF protection checks whether requests using the browser's automatic credentials are valid.
- Output encoding prevents untrusted data from becoming HTML/script.
- Framing policy prevents the page from being embedded in unauthorized contexts.

No single header replaces all of these controls.

## 4. Same-Origin Policy does not prevent clickjacking by itself

The Same-Origin Policy restricts a script's ability to directly read or manipulate data from another origin. However, a browser may allow page A to embed page B in an `iframe` without allowing A's JavaScript to read B's DOM.

Example:

- `https://attacker.example` embeds `https://bank.example` in a frame.
- The browser loads the bank page with existing cookies/sessions if cookie policies permit.
- The parent page cannot read the bank's DOM.
- The user can still see part of the UI and interact with the frame.

CORS is also not an anti-clickjacking control. CORS governs whether scripts may read cross-origin responses through certain APIs; it does not decide whether a page is allowed to appear in a frame.

You must use a frame embedding policy such as CSP `frame-ancestors` or `X-Frame-Options` to control who may embed the page.

## 5. Content-Security-Policy frame-ancestors

The CSP directive `frame-ancestors` specifies which origins are allowed to act as ancestors of the current document. It controls whether the page can be embedded in a frame.

Example denying all embedding:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

Allowing only the same origin:

~~~http
Content-Security-Policy: frame-ancestors 'self'
~~~

Allowing the same origin and an identified partner portal:

~~~http
Content-Security-Policy: frame-ancestors 'self' https://portal.partner.example
~~~

Meaning:

- `'none'`: allows no ancestors to embed the document.
- `'self'`: allows only ancestors from the same origin as the document.
- List of origins: allows origins declared according to source expression rules.
- Absence of `frame-ancestors`: that CSP policy imposes no framing restriction via this directive.

`frame-ancestors` must be sent in the HTTP response header of the protected document. You cannot rely on `<meta http-equiv="Content-Security-Policy">` to apply this directive; browsers do not enforce `frame-ancestors` from a meta policy as framing protection.

## 6. frame-ancestors differs from frame-src

The two directives have similar names but control opposite directions:

| Directive | Controls | Example |
|---|---|---|
| `frame-ancestors` | Who is allowed to embed the current page? | A bank page only allows an internal portal as an ancestor. |
| `frame-src` | Where is the current page allowed to load frames from? | A portal only embeds widgets from `https://widget.example`. |

Example:

~~~http
Content-Security-Policy: default-src 'self'; frame-src https://widget.example; frame-ancestors 'self'
~~~

Here the current page can embed frames from `widget.example`, while it can itself only be embedded by same-origin ancestors. `frame-src` does not replace `frame-ancestors`, and `default-src` is not a fallback for `frame-ancestors`.

When reviewing CSP, do not conclude that clickjacking is mitigated simply because the policy includes `frame-src 'none'`. That directive restricts frames loaded by the page; it does not restrict other websites from embedding the current page.

## 7. X-Frame-Options for compatibility

`X-Frame-Options` is a legacy response header designed to control framing. Two commonly used values are:

~~~http
X-Frame-Options: DENY
~~~

Denies rendering the page in a frame on any origin.

~~~http
X-Frame-Options: SAMEORIGIN
~~~

Allows framing only from the same origin as supported by the browser.

`ALLOW-FROM` was previously proposed to permit a specific origin, but it is inconsistently supported and obsolete. Do not use it as a partner allowlist mechanism.

For modern browsers, prefer CSP `frame-ancestors` because it supports flexible source lists and is the modern mechanism. You may additionally send `X-Frame-Options: DENY` or `SAMEORIGIN` to support older browsers, while ensuring the two policies do not conflict with embedding requirements.

Example for a page disallowing embedding:

~~~http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
~~~

Example for a page allowing only same-origin:

~~~http
Content-Security-Policy: frame-ancestors 'self'
X-Frame-Options: SAMEORIGIN
~~~

Do not send multiple different `X-Frame-Options` values or allow proxies to append conflicting headers. Inspect the actual response after all middleware, reverse proxies, and CDNs.

## 8. Allowing partner embedding: allowlists must be narrow

Some products have legitimate embedding requirements. In those cases, identify the exact origin of each permitted parent and open access only for the necessary pages.

Example:

~~~http
Content-Security-Policy: frame-ancestors 'self' https://portal.partner.example https://reports.partner.example
~~~

Key considerations:

- Scheme, hostname, and port must match the intended policy.
- Only add partner origins that have a clear owner and specific use case.
- Do not use broad wildcards such as `https:` or `*` for sensitive pages.
- Do not allow all subdomains if subdomains can be created by tenants or users.
- Check every ancestor in the frame chain, not just the immediate parent frame.
- Review the allowlist when partner domains change or integration agreements end.

If a partner embeds through multiple nested frame layers, every ancestor in the chain must satisfy `frame-ancestors`. Allowing only the direct parent frame's origin may be insufficient if an ancestor higher up is not in the allowlist.

Do not construct the header by arbitrarily reflecting `Origin` or `Referer`. Framing policy is a server-side configuration; clients must not be allowed to choose parent origins via request headers.

## 9. Do not use JavaScript frame-busting as the primary protection

JavaScript snippets that check `window.top !== window.self` and try to navigate the page out of the frame are commonly called frame-busting. This is not a reliable substitute for response headers.

Reasons:

- Scripts may be disabled or fail to run before the user interacts.
- An iframe's `sandbox` can restrict top-level navigation.
- Behavior varies across browsers and embedded contexts.
- Scripts can fail due to navigation, redirects, or race conditions.
- Attackers can adjust how the frame is embedded so frame-busting logic does not run as expected.

JavaScript may be used as a supplemental UX signal in special cases, but protective policy must be enforced by the browser from response headers. Do not rely on a script snippet in the body instead of `frame-ancestors` or `X-Frame-Options`.

## 10. iframe sandbox does not replace framing policy

The `sandbox` attribute on an iframe restricts certain capabilities of the embedded document, such as scripts, form submission, popups, navigation, or origin access depending on granted tokens.

Example:

~~~html
<iframe
  src="https://widget.example/embed"
  sandbox="allow-scripts"
  title="Report widget">
</iframe>
~~~

Sandbox is useful when your application embeds external content and wants to limit that content's capabilities. However, it is not a measure to prevent other websites from embedding your page. Framing permission of a document must still be controlled with CSP `frame-ancestors` or `X-Frame-Options`.

Be careful when combining `allow-scripts` and `allow-same-origin` for content on the same origin as the parent; depending on the structure, this combination can significantly weaken sandbox benefits. For untrusted content, consider a separate origin and grant only minimal sandbox tokens.

## 11. Designing pages intended to be embedded safely

If a product intentionally offers embedding functionality, do not open the entire application to every origin. Create a dedicated embedding route or view containing only the required content.

A secure embedding endpoint should:

- Have a limited purpose and dataset.
- Not display navigation bars, administrative pages, or information outside the use case.
- Enforce authentication/authorization according to the integration model.
- Not rely on parent origin as proof of identity.
- Use a specific `frame-ancestors` allowlist.
- Use a dedicated token/handshake if linking with a parent is needed, while still verifying tokens server-side.
- Not contain sensitive actions without confirmation and additional controls.
- Be tested when embedded across the exact target domains and browsers.

`postMessage` can be used to exchange data between parent and child frames. When receiving messages, always check `event.origin`, `event.source`, and the payload schema; only reply to the exact target origin. `postMessage` does not prevent clickjacking and does not replace framing policy.

## 12. Protecting sensitive actions even when framing is blocked

Framing protection is one layer of defense. Sensitive actions still require verification of user permissions and intent.

For actions such as money transfers, changing email, adding payment methods, granting permissions, deleting an account, or modifying MFA:

- Verify authentication and authorization on the server.
- Apply CSRF protection for requests using cookies.
- Require explicit confirmation, re-authentication, or step-up authentication where appropriate.
- Display key transaction details in the confirmation step.
- Do not perform state changes over GET.
- Use idempotency keys or anti-replay measures for applicable actions.
- Log audit events with correlation IDs.

If there is a header misconfiguration or an older browser does not enforce the policy as expected, these controls still help reduce impact.

## 13. Cookies and sessions in embedded pages

When a page is embedded cross-site, session cookies may be subject to `SameSite` policies and browser third-party cookie restrictions. A page may be refused cookies inside an iframe even when CORS or framing headers allow it.

Do not weaken cookie policies merely to make embedding work. Evaluate the login model:

- A top-level redirect flow may be used so users authenticate before opening the embedded view.
- Short-lived tokens with restricted audience and scope can be used for widgets.
- Do not place long-lived access tokens in query strings or fragments where they can leak via logs/referrers.
- Do not treat the absence of cookies as authorization.
- If cross-site cookies are used, evaluate `SameSite=None; Secure`, third-party cookie restrictions, and CSRF risk.

CORS, cookie policy, and `frame-ancestors` are three separate mechanisms. Configuring one correctly does not ensure the other two are suitable.

## 14. Applying policy to all relevant responses

Identify which pages must not be embedded and ensure the header appears on every corresponding response.

Commonly overlooked places:

- Login, logout, and password reset pages.
- Admin pages and account settings pages.
- Error pages or exception handlers.
- Sensitive action confirmation pages.
- SPA fallbacks returning `index.html`.
- Document download or preview pages.
- Redirects to other HTML pages.
- Routes served through a CDN or reverse proxy.
- Secondary hostnames or subdomains.

Do not simply add a header to one controller and assume the whole application is protected. Middleware, web servers, or gateways can be suitable places to apply a global policy, but explicit exceptions must be defined for legitimate embedding routes.

If one page needs to be embedded, the policy on that route must be specific. Avoid relaxing the site-wide policy just to accommodate a single widget.

## 15. CSP Report-Only and rollout

When rolling out CSP on a system with many existing integrations, you can start in report-only mode to observe violations before enforcing. Example:

~~~http
Content-Security-Policy-Report-Only: frame-ancestors 'self'; report-to csp-endpoint
~~~

Report-Only collects reports without blocking framing. It is not an enforced protective layer. Once legitimate use cases are verified and the allowlist is tuned, switch the policy to `Content-Security-Policy`.

Rollout process:

1. Inventory routes with real embedding requirements.
2. Identify valid parent origins from integration contracts and owners.
3. Send Report-Only during an observation phase if appropriate.
4. Inspect reports, logs, and integration flows.
5. Apply the enforced policy per route or route group.
6. Test on supported browsers and a production-like environment.
7. Monitor embedding errors post-rollout and handle them through reviewed policy changes.

Do not leave Report-Only in place indefinitely and assume the application is protected. Also do not include sensitive data in the CSP report receiver endpoint; reports can contain URLs and request metadata.

## 16. Related headers and mechanisms

Several response headers complement browser protection, though their purposes differ:

| Header/mechanism | Purpose | Replaces frame-ancestors? |
|---|---|---|
| `Content-Security-Policy: frame-ancestors` | Controls which ancestors are allowed to embed the document. | This is the modern primary mechanism. |
| `X-Frame-Options` | Legacy mechanism to control framing. | Useful for compatibility, but less flexible. |
| `Content-Security-Policy: frame-src` | Controls which frames the current page may load. | No. |
| `X-Content-Type-Options: nosniff` | Reduces browser MIME sniffing in applicable cases. | No. |
| `Referrer-Policy` | Controls referrer information sent outward. | No. |
| CORS | Controls whether browser scripts may read cross-origin responses. | No. |
| `SameSite` cookie | Restricts certain contexts for sending cross-site cookies. | No. |

Do not lump these headers into a single "browser security header" concept and assume enabling a default header bundle prevents clickjacking. Know precisely which header controls framing.

## 17. Testing frame embedding and clickjacking

Testing must verify actual response headers and browser behavior, not only inspect configuration in source code.

### Checking responses

- Pages disallowing framing include `Content-Security-Policy: frame-ancestors 'none'`.
- Same-origin-only pages include `frame-ancestors 'self'`.
- Partner pages allow only the approved origins.
- `X-Frame-Options` has a value consistent with the policy and legacy browsers that need support.
- Headers are delivered on HTML responses after middleware, proxies, and CDNs.
- No duplicate or conflicting policy headers are present.
- Meta tags are not used as the sole means of configuring `frame-ancestors`.

### Checking in browsers

- Embed the page from an allowed origin.
- Embed from a disallowed origin.
- Embed across multiple nested ancestors.
- Test lookalike spoofed origins and different schemes/ports.
- Test login, error pages, redirects, and SPA fallbacks.
- Check cookie/session behavior inside iframes.
- Verify legitimate widgets still work after enforcing the policy.
- Inspect console/network logs to confirm the browser blocks frames due to the expected policy.

### Checking sensitive actions

- Unauthorized actions cannot be performed solely via interactions inside a frame.
- Authorization and CSRF remain enforced when requests are sent directly.
- Re-authentication/confirmation works properly.
- `postMessage` accepts only exact origins/sources and schemas.
- Privileged routes are not opened to embedding merely because a widget route needs to be embedded.

Browser automation can be used with two separate test origins: one page acting as an allowed parent and one acting as a disallowed parent. Use test fixtures and test accounts; do not run click tests on real accounts or transactions.

## 18. Common mistakes

- **Relying only on the Same-Origin Policy:** SOP does not stop browsers from rendering a cross-origin page inside an iframe.
- **Using CORS to prevent clickjacking:** CORS does not control framing permissions.
- **Using `frame-src` instead of `frame-ancestors`:** the two directives control opposite embedding directions.
- **Placing `frame-ancestors` in a meta tag:** this directive requires an HTTP response header.
- **Using JavaScript frame-busting as the primary defense:** scripts can be neutralized by sandboxing or browser behavior.
- **Allowing all subdomains:** subdomains may be taken over or tenant-controlled.
- **Checking only the immediate parent frame:** multi-layer ancestor chains must also be permitted by policy.
- **Opening framing site-wide for a single widget:** creates a wider embedding surface than needed.
- **Assuming `X-Frame-Options: ALLOW-FROM` is widely supported:** this value is obsolete and inconsistently supported.
- **Treating iframe `sandbox` as a way to stop others from embedding your page:** sandbox limits embedded content, not the target page's framing policy.
- **Neglecting authorization and CSRF:** framing headers do not protect endpoints when requests are invoked by other means.
- **Not testing behind proxies/CDNs:** headers can be stripped, overwritten, or duplicated.

## 19. Implementation checklist

- [ ] Identify which pages need to be embedded and which must deny framing.
- [ ] Use CSP `frame-ancestors 'none'` for pages with no embedding need.
- [ ] Use CSP `frame-ancestors 'self'` if only same-origin embedding is required.
- [ ] For partners, allowlist exact origins with clear owners and use cases.
- [ ] Do not reflect `Origin`/`Referer` or use broad wildcards to decide ancestors.
- [ ] Send `frame-ancestors` via HTTP response headers, not meta tags.
- [ ] Distinguish `frame-ancestors` from `frame-src`.
- [ ] Consider `X-Frame-Options: DENY` or `SAMEORIGIN` for required compatibility.
- [ ] Verify the entire ancestor chain and avoid duplicate/conflicting headers.
- [ ] Apply policies to login, admin, error, redirect, SPA fallback, and sensitive routes.
- [ ] Do not rely on JavaScript frame-busting or iframe `sandbox` as the primary layer.
- [ ] Protect sensitive actions with authentication, authorization, CSRF, and confirmation.
- [ ] Verify cookie/session and third-party cookie behavior in embedding use cases.
- [ ] Validate `postMessage` using exact origin, source, and schema.
- [ ] Use Report-Only to observe during rollout, then switch to enforce.
- [ ] Include browser integration tests for allowed/denied origins, nested frames, and responses behind proxies/CDNs.

## 20. Conclusion

Frame embedding is a browser capability that may be needed for portals, widgets, and partner integrations, but it also creates a clickjacking surface if sensitive pages are embedded unexpectedly. Use CSP `frame-ancestors` to define permitted ancestors precisely; use `X-Frame-Options` when legacy browser compatibility is needed; and distinguish these mechanisms from `frame-src`, CORS, and iframe `sandbox`. Keep allowlists narrow, apply headers to all relevant HTML responses, and test the entire frame chain. Sensitive operations must still be protected with authentication, authorization, CSRF protection, and appropriate business confirmations.
