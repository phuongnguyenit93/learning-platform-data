# UI Redress — Identifying and Preventing Clickjacking

> **Chapter:** Clickjacking  
> **Objective:** Understand UI redress and clickjacking, how attackers exploit iframes and overlaid UI to make users perform unintended actions; distinguish the Same-Origin Policy from anti-embedding policies; configure CSP `frame-ancestors` and `X-Frame-Options`; design safe partner embedding when required and verify using DevTools.

## 1. What Is UI Redress?

**UI redress** is a class of techniques that causes users to misunderstand the interface or the target of their interaction. An attacker arranges UI elements so users think they are clicking a button, link, or dialog, while the actual interaction affects a different element.

**Clickjacking** is a common form of UI redress. An attacker's website embeds the target page inside an iframe, then uses CSS to obscure, make transparent, or align the iframe underneath a fake UI. The user clicks the button they see, but the click is forwarded to the application's real button inside the iframe.

Examples of commonly targeted actions:

- Enabling camera, microphone, or location access permissions.
- Changing email, password, or security settings.
- Granting permissions to third-party applications.
- Adding items, confirming orders, or executing transactions.
- Deleting data, making content public, or changing sharing permissions.

Clickjacking does not necessarily require reading the embedded page's content. An attacker may be unable to read the cross-origin DOM yet still cause the user to click at the position of a valid button.

## 2. How Does a Clickjacking Attack Unfold?

Suppose a user is logged in to `https://app.example.com`. The attacker creates another page, embeds the application page inside an iframe, and places a fake button over it:

```mermaid
flowchart TD
  A["User opens attacker-controlled page"] --> B["Attacker page loads application iframe"]
  B --> C["Iframe is positioned under a fake UI layer"]
  C --> D["User sees 'Watch video' button"]
  D --> E["User clicks at the fake button's position"]
  E --> F["Click actually hits the real button in the iframe"]
  F --> G["Application performs action under user's session"]
```

Example of an embedded page structure:

```html
<iframe
  class="target-frame"
  src="https://app.example.test/settings"
  title="Test application"
></iframe>
```

In an attack, the iframe can be made transparent, offset, or aligned underneath an element the user believes is a button on the outer page. No JavaScript flaw in the target application needs to be exploited; the application's legitimate UI is used as the instrument to carry out the action.

Embedding an iframe alone is not enough to create clickjacking. The risk arises when the user is deceived into interacting with embedded content and the application permits external pages to embed it.

## 3. Why Does the Same-Origin Policy Not Prevent Clickjacking?

The Same-Origin Policy (SOP) restricts how a document can read or manipulate data of a document from another origin. It does not by default forbid other websites from displaying your page inside an iframe.

For example:

- Attacker page at `https://attacker.example.net`.
- Application at `https://app.example.com`.
- The browser does not allow the attacker page to arbitrarily read the cross-origin iframe's DOM.
- Yet if the application's response allows framing, the browser can still display the application inside the iframe.

The attacker does not need to read the iframe's content to place an outer UI layer and trick the user into clicking. Therefore, **SOP protects data reading permissions; anti-framing policies protect how a page is embedded and presented**.

This is why an application needs an explicit policy governing who is allowed to embed its pages.

## 4. UI Redress Variants

Clickjacking is not limited to just one transparent button style:

| Variant | Deception Method |
| --- | --- |
| **Iframe overlay** | Places the target iframe beneath a fake button or content |
| **Opacity/visibility trick** | Makes the iframe nearly transparent while still receiving clicks |
| **UI misalignment** | Offsets position, size, or page scroll so clicks land on a different control |
| **Cursorjacking** | Renders the cursor offset from the actual interaction position |
| **Likejacking** | Tricks users into clicking like/follow buttons or social engagement actions |
| **Drag-and-drop redress** | Exploits drag-and-drop gestures to exfiltrate data or trigger unintended actions |
| **Touch/double-click redress** | Exploits how users tap or click multiple times on touch devices |
| **Nested-frame redress** | Uses multiple iframe layers to obscure the origin and interaction target |

Variants can be combined with phishing, social engineering, or spoofed interfaces. Defense requires controlling page embedding while designing appropriate confirmations for sensitive actions.

## 5. CSP `frame-ancestors`: Controlling Who Can Embed the Page

The `frame-ancestors` directive in Content Security Policy specifies which origins are allowed to act as ancestors (ancestors in the frame chain) of the current document.

If the application does not need to be embedded:

```http
Content-Security-Policy: frame-ancestors 'none'
```

If only same-origin pages are allowed to embed:

```http
Content-Security-Policy: frame-ancestors 'self'
```

If a specific partner portal must be allowed:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.partner.example
```

Meaning:

- `'none'`: does not allow any origin to embed the document.
- `'self'`: allows only ancestors with the same origin as the document.
- Listed origins: allows pages whose origin matches a declared source.

Use a specific origin allowlist. Do not use broad wildcards just for quick integration; an origin permitted to embed a page can become an exploitation point if it is compromised or allows user-controlled content.

### `frame-ancestors` Checks the Entire Ancestor Chain

If a page is nested through multiple iframes, the browser checks every ancestor in the chain. For example, if the policy allows only `https://portal.partner.example`, yet that portal is itself embedded inside `https://attacker.example.net`, the ancestor chain fails the policy and the browser blocks rendering.

This is critical when integrating across multiple layers of portals, widgets, or admin systems.

### `frame-ancestors` Is Not `frame-src`

The two directives control opposite directions:

| Directive | Controls |
| --- | --- |
| `frame-ancestors` | Who is allowed to embed **the current page** into a frame |
| `frame-src` | Where the current page is allowed to load iframes/frames from |

For example, `frame-src 'self' https://video.example` restricts which frames your page loads. It does not prevent other websites from embedding your page. To prevent clickjacking, you need `frame-ancestors` on the response of the page to protect.

**Note:** `frame-ancestors` does not inherit from `default-src`. If you want to control embedding, you must declare this directive explicitly.

## 6. `frame-ancestors` Must Be Sent via HTTP Response Header

Example response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: frame-ancestors 'none'
```

Do not rely on a `<meta>` element:

```html
<!-- Has no effect for setting frame-ancestors -->
<meta
  http-equiv="Content-Security-Policy"
  content="frame-ancestors 'none'"
>
```

`frame-ancestors` is not supported via meta CSP. Configure it at the application, reverse proxy, or CDN so the actual HTML response carries the header.

If the system already has a CSP, integrate the directive into the existing policy in a centralized manner. Multiple enforcing CSP headers apply simultaneously; a new policy can narrow embedding permissions. Do not accidentally create a second header with conflicting values or overwrite a policy containing other protective directives.

## 7. `X-Frame-Options`: Compatibility Layer for Older Browsers

Before CSP `frame-ancestors` became widespread, applications commonly used the `X-Frame-Options` (XFO) header:

```http
X-Frame-Options: DENY
```

Two widely used values:

| Value | Meaning |
| --- | --- |
| `DENY` | Disallows displaying the page in a frame, even same-origin |
| `SAMEORIGIN` | Allows framing only from the same origin |

XFO is a response header of the page to protect. Do not set it via a `<meta>` tag.

The `ALLOW-FROM` value was once proposed to allow a specific origin, but it is deprecated and not consistently supported by modern browsers. Use CSP `frame-ancestors` to declare multi-origin allowlists.

### CSP and `X-Frame-Options` Coexisting

In modern browsers supporting CSP `frame-ancestors`, this directive takes precedence over XFO when determining framing permissions. XFO remains useful as a compatibility layer for older browsers.

Choose a configuration according to your needs:

- Disallow embedding: `frame-ancestors 'none'` and `X-Frame-Options: DENY`.
- Allow only same-origin: `frame-ancestors 'self'` and `X-Frame-Options: SAMEORIGIN`.
- Allow a cross-origin partner: declare specific origins in `frame-ancestors`. XFO cannot represent this allowlist; if `SAMEORIGIN` is set, older browsers relying on XFO may block even legitimate partners. Clearly determine compatibility requirements and test on target browsers.

Do not use `ALLOW-FROM` as a reliable fallback for partners.

## 8. Configurations by Application Type

### Standard Applications Not Needing Iframes

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Frame-Options: DENY
```

This is an appropriate default for login pages, account pages, and admin pages without valid embedding requirements.

### Applications Embedded Only Within the Same Origin

```http
Content-Security-Policy: frame-ancestors 'self'
X-Frame-Options: SAMEORIGIN
```

Use only when same-origin pages share compatible trust levels and embedding is genuinely necessary.

### Widgets Embedded by Verified Partners

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.partner.example https://admin.partner.example
```

List only verified origins. Review the entire ancestor chain, the partner's governance policies, and which pages on the partner side can embed the widget.

Do not grant permission to an entire partner subdomain without a specific requirement. Subdomains may be managed by different teams, different tenants, or user-content systems.

## 9. Server Configuration Examples

### Node.js/Express

Example middleware for an application disallowing framing:

```js
app.use((req, res, next) => {
  // In an application with an existing CSP, integrate this directive
  // into the current policy instead of overwriting other directives.
  res.setHeader(
    "Content-Security-Policy",
    "default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
  );
  res.setHeader("X-Frame-Options", "DENY");
  next();
});
```

If the application already has CSP middleware, update the CSP configuration in a single place. Do not let another middleware overwrite it or emit multiple unexpected policies.

### Nginx

Example configuration for a page disallowing embedding:

```nginx
add_header Content-Security-Policy "frame-ancestors 'none'" always;
add_header X-Frame-Options "DENY" always;
```

If CSP is already configured upstream or at another layer, merge the directives and verify the final response. Nginx can emit headers in multiple `location`/`server` blocks; check inheritance settings and actual headers using DevTools or an HTTP client.

## 10. Why Is JavaScript Frame-Busting Not Enough?

Some legacy applications use JavaScript to detect whether they are inside an iframe:

```js
if (window.top !== window.self) {
  window.top.location = window.self.location;
}
```

This is a **frame-busting script**. It has multiple limitations:

- It can be affected by the `sandbox` attribute on the iframe.
- Browsers may block top-level navigation without user activation or corresponding permissions.
- Code runs after part of the page has loaded or interaction may have already occurred.
- It can fail in nested frames or complex navigation flows.
- The logic can be disabled by JavaScript errors or other scripts.

Frame-busting can serve as a secondary signal in certain legacy applications, but it does not replace `frame-ancestors` or XFO response headers. Let the browser enforce the framing policy before the page is rendered.

## 11. SameSite Cookies and CSRF Do Not Replace Anti-Framing

`SameSite=Strict` or `Lax` cookies can prevent session cookies from being sent in certain cross-site requests inside an iframe. This helps mitigate some impact, but it is not a reliable anti-clickjacking measure:

- `SameSite=None; Secure` cookies can still be sent if the browser allows third-party cookies.
- A sibling subdomain page can be same-site yet cross-origin.
- Third-party cookie policies vary by browser and user settings.
- The user may interact with a feature that does not require cookies or relies on different state.

CSRF tokens also do not prevent clickjacking on their own. A user can be deceived into clicking a valid form or button that carries a valid CSRF token. Clickjacking is an issue of **the user being deceived about the UI and intent**, whereas a CSRF token verifies that the request carries a matching token.

Combine anti-framing with CSRF protection and server-side authorization.

## 12. When Should Embedding Be Allowed?

Some products have legitimate requirements:

- An enterprise dashboard embedding reports from an internal application.
- A payment or authentication widget embedded in a partner-managed flow.
- A support page or admin tool needing display inside a corporate portal.
- A SaaS application providing widgets for tenants.

Before allowing another origin to embed:

1. Identify exactly which origins need to embed and why.
2. Verify who administers those origins, who can publish content, and how compromises are handled.
3. Allow only necessary origins in `frame-ancestors`.
4. Check the entire ancestor chain; do not inspect only the immediate frame.
5. Use an explicit communication protocol if parent and child exchange data.
6. Do not rely on parent-supplied data to grant sensitive permissions without server-side verification.
7. Test whenever partners change domains, redirects, or portal structure.

If multi-tenant support is required, design a controlled allowlist management process with domain ownership verification and revocation procedures. Never take an arbitrary origin from a query parameter and reflect it into CSP.

## 13. `iframe sandbox`: Limiting Capabilities of Embedded Content

The `sandbox` attribute on an iframe allows the **embedding page** to restrict the capabilities of content inside the iframe:

```html
<iframe
  src="https://widget.partner.example/"
  title="Partner widget"
  sandbox="allow-scripts"
></iframe>
```

`sandbox` can restrict scripts, form submission, popups, navigation, or origin access depending on granted tokens. Do not add tokens if the feature does not need them.

Distinguish between:

- `frame-ancestors` on your application's response controls **who is allowed to embed your application**.
- `sandbox` placed by the parent page on an iframe controls **what the child iframe is allowed to do**.

`sandbox` does not stop other websites from embedding your page. If you provide a widget for partners, `sandbox` is a supplementary layer controlled by the embedder; the `frame-ancestors` policy is still decided by the widget page.

Do not arbitrarily combine `allow-scripts` and `allow-same-origin` for untrusted content sharing the same origin as the parent page; this configuration can weaken sandbox goals and allow content to bypass certain restrictions.

## 14. `postMessage` in Iframe Integrations

When an application allows partners to embed a widget and both sides need to exchange data, `postMessage` can be used. Both origin, source, and data structure must be verified:

```js
const partnerOrigin = "https://portal.partner.example";
const partnerFrame = document.querySelector("#partner-frame");

window.addEventListener("message", (event) => {
  if (event.origin !== partnerOrigin) return;
  if (event.source !== partnerFrame.contentWindow) return;
  if (!event.data || event.data.type !== "WIDGET_READY") return;

  markWidgetReady();
});

partnerFrame.contentWindow.postMessage(
  { type: "INITIALIZE", version: 1 },
  partnerOrigin
);
```

Do not use `*` as target origin for sensitive data. Do not assume that because an origin is allowed to embed, every message from that origin is valid. Messages must be validated for schema and business permissions.

## 15. Protecting Sensitive Actions from UI Redress

Blocking framing is the primary layer to prevent clickjacking, yet applications should still design sensitive actions so users clearly understand what is about to happen:

- Clearly display the target object, amount, permissions, or scope of change before confirmation.
- For critical transactions, require a separate confirmation step or re-authentication.
- Bind confirmation to specific transaction details; avoid a generic "Agree" button.
- Do not allow a simple click on an inconspicuous control to immediately grant long-lived permissions.
- Log audit events for sensitive operations.
- Maintain server-side authorization and state checks.

Re-authentication does not replace frame protection; it is an impact-reduction layer when the UI is abused or when the user legitimately performs a high-risk operation.

## 16. Anti-Clickjacking Testing

Perform this in a lab environment with two origins you control. Do not embed third-party login pages, accounts, or applications without authorization.

### Step 1 — Inspect Response Headers

Open DevTools → Network and select the HTML response of the page to protect. Check:

- Is there a `Content-Security-Policy` with `frame-ancestors`?
- Is `X-Frame-Options` present with an appropriate value?
- Are there multiple CSP headers?
- Are headers present on all sensitive routes, including login, account, settings, and error pages?

Inspect the final response after any CDN/reverse proxy; source configuration alone does not guarantee the browser received the proper header.

### Step 2 — Try Embedding from an Unauthorized Origin

Create a lab page on a test attacker origin:

```html
<!doctype html>
<html lang="vi">
  <meta charset="utf-8">
  <title>Frame policy test</title>
  <iframe
    src="https://app.example.test/lab"
    title="Target page in lab"
  ></iframe>
</html>
```

When the target page returns `frame-ancestors 'none'` or only allows a different origin, the browser must block rendering in the frame and log a CSP error in the Console.

### Step 3 — Test Same-Origin and Allowed Partners

If the policy uses `'self'` or a partner allowlist, verify:

- Are same-origin pages embedded as expected?
- Can the allowed partner origin embed the page?
- Are origins outside the allowlist blocked?
- If nested iframes exist, is every ancestor in the allowlist?

### Step 4 — Inspect `X-Frame-Options`

For applications disallowing embedding, verify `DENY`. For applications allowing only same-origin, verify `SAMEORIGIN`. If partner embedding is required, verify differences between modern browsers supporting CSP and legacy browsers relying on XFO.

### Step 5 — Check All Sensitive Routes

Login, settings, payments, and confirmation pages may be served from different routes or subdomains. Check each response; do not assume a header on the homepage automatically protects every route.

## 17. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Page does not display in a same-origin iframe | `frame-ancestors 'none'` or XFO `DENY` | Choose appropriate policy; allow `'self'` only if truly needed |
| Allowed partner is still blocked | Origin mismatch, unauthorized intermediate ancestor, or XFO `SAMEORIGIN` in older browsers | Check entire ancestor chain and XFO header |
| Header has `default-src 'none'` yet page is still embedded | `frame-ancestors` does not fall back from `default-src` | Declare `frame-ancestors` explicitly |
| Meta CSP does not prevent iframe | `frame-ancestors` does not work via meta | Send directive via HTTP response header |
| JavaScript frame-busting fails to run | `sandbox`, blocked top-level navigation, or code runs too late | Use `frame-ancestors`/XFO |
| Same-site yet cross-origin still sends cookies | `SameSite` is based on site, not origin | Do not use `SameSite` instead of framing protection |
| Valid CSRF token yet clickjacking still occurs | User is tricked into clicking a valid control | Block framing and design action confirmations |
| Only some routes are protected | Header was added on only one route or overwritten by proxy | Inspect every HTML response and edge configuration |

## 18. UI Redress Defense Checklist

- Use `Content-Security-Policy: frame-ancestors 'none'` by default if the application does not need embedding.
- If only same-origin is allowed, use `frame-ancestors 'self'` and consider XFO `SAMEORIGIN` for older browsers.
- If allowing partners, list exact origins and verify the entire ancestor chain.
- Send `frame-ancestors` via HTTP response headers; do not use meta CSP.
- Do not confuse `frame-ancestors` with `frame-src`; they control opposite directions.
- Do not rely on XFO `ALLOW-FROM` or JavaScript frame-busting.
- Verify CSP and XFO across all sensitive pages, all responses, and behind CDN/reverse proxies.
- Use `iframe sandbox` to restrict untrusted widgets when you are the embedder; do not treat it as a defense against others embedding you.
- With `postMessage`, verify origin, source, schema, and `targetOrigin`.
- Do not treat `SameSite` or CSRF tokens as anti-framing protections.
- For sensitive actions, display clear details, require appropriate confirmation, and enforce server-side authorization.
- Test on target browsers, including nested frames and valid partner cases.

## 19. Self-Check Questions

1. How do UI redress and clickjacking differ?
2. Why does SOP not prevent other websites from displaying an application inside an iframe?
3. Does an attacker need to read the cross-origin DOM to carry out clickjacking?
4. How do `frame-ancestors 'none'` and `frame-ancestors 'self'` differ?
5. Why must `frame-ancestors` be sent via HTTP response headers?
6. In which control direction does `frame-ancestors` differ from `frame-src`?
7. What common values does `X-Frame-Options` support and why is `ALLOW-FROM` no longer appropriate?
8. Why must every ancestor in a nested iframe chain be checked?
9. Why do SameSite cookies and CSRF tokens not replace anti-framing policies?
10. When partner embedding is needed, what must be verified before adding an origin to the allowlist?

**Remember:** Clickjacking is a form of UI redress: users think they are interacting with one interface while the actual click affects an embedded page underneath. SOP does not prohibit framing, so control embedding with CSP `frame-ancestors` and `X-Frame-Options` for compatibility. Allow only genuinely necessary origins, inspect the entire ancestor chain, and protect sensitive actions with explicit confirmation alongside server-side authorization.
