# Same-Origin Frame: Understanding Iframe Access Permissions and Clickjacking Defense

Web applications frequently embed another page using the **iframe** element: payment pages, video players, dashboards, previews, or internal UI components. When the parent document and the document inside the iframe share the same origin, the browser allows them to interact much more broadly than two cross-origin documents. This permission is useful for applications, yet it also means a same-origin iframe is not a security isolation boundary.

In the context of **clickjacking**, two questions must be distinguished: whether your page can be embedded inside another website's frame, and how far a parent page can access its iframe's content. The Same-Origin Policy (SOP) restricts read/write access across origins; mechanisms like CSP **frame-ancestors** control who is allowed to embed a document. SOP does not automatically prevent users from clicking UI overlaid by an iframe.

This lesson belongs to the **Clickjacking** chapter, within the scope of **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyzing security boundaries between the browser, origin, cookies, and web applications; understanding the Same-Origin Policy, CORS, and isolation mechanisms; and practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and real-world behavior verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Determine whether two documents share the same origin based on scheme, host, and port.
2. Describe access permissions between a parent document and a same-origin iframe.
3. Distinguish SOP restrictions from embedding capabilities and mouse/keyboard interactions.
4. Explain why SOP does not automatically defend against clickjacking.
5. Distinguish **frame-ancestors**, **frame-src**, and **X-Frame-Options**.
6. Use **sandbox** and understand the risks of combining **allow-scripts** with **allow-same-origin**.
7. Design secure **postMessage** communication when exchanging data with a cross-origin frame.
8. Test framing policies and same-origin/cross-origin behavior using DevTools.

## 2. How Is an Origin Determined?

The origin of a URL consists of three components:

- **Scheme:** e.g., `https` or `http`.
- **Host:** domain name or IP address.
- **Port:** connection port; default ports are normalized per scheme.

Two URLs share the same origin only when all three corresponding components match after normalization:

| URL A | URL B | Same Origin? | Reason |
| --- | --- | --- | --- |
| `https://app.example.com/a` | `https://app.example.com/b` | Yes | Different paths do not change the origin. |
| `https://app.example.com` | `http://app.example.com` | No | Different scheme. |
| `https://app.example.com` | `https://api.example.com` | No | Different host. |
| `https://app.example.com:443` | `https://app.example.com` | Yes | Port 443 is the default port for HTTPS. |
| `https://app.example.com:8443` | `https://app.example.com` | No | Different port. |
| `http://localhost:3000` | `http://localhost:5173` | No | Different port. |

**Same-site is not synonymous with same-origin.** Two subdomains may belong to the same site under cookie/SameSite rules while still having different origins. Do not use SameSite to infer that a parent can read an iframe's DOM.

## 3. What Does a Same-Origin Iframe Allow?

When the parent page and iframe share the same origin, SOP allows JavaScript to access the DOM and certain properties of the other document. For example, the parent page can retrieve `contentDocument` or `contentWindow.document` of a same-origin iframe:

```html
<iframe id="settings-frame" src="/settings/panel.html"></iframe>
```

```js
const frame = document.querySelector('#settings-frame');
const frameDocument = frame.contentDocument;
const heading = frameDocument.querySelector('h1');

console.log(heading.textContent);
```

Because the two documents share the same origin, parent code can read the DOM inside the iframe under SOP. Conversely, scripts inside the same-origin iframe can also access `parent.document` and permitted same-origin objects.

### Same Origin Means Same Trust Boundary

If a same-origin child page has XSS, malicious scripts can gain broad access to the parent page's DOM and same-origin resources permitted by SOP. Separating UI into a same-origin iframe does not automatically isolate its scripts from the main application.

For example, if `app.example.com` embeds `app.example.com/legacy-widget.html`, that widget still sits in the same origin. An XSS flaw in the widget can impact the main page. To establish an origin boundary, use a separate host/subdomain and deliberately design authentication, CORS, cookies, and inter-side communication.

### Same-Origin Iframes and Cookies

Requests sent by an iframe to the same origin can carry cookies matching host, path, `Secure`, and `SameSite`. JavaScript inside a same-origin iframe can access DOM resources allowed by SOP; `HttpOnly` cookies remain unreadable via `document.cookie`, even when the frame is same-origin.

Do not confuse DOM access permissions with cookie reading permissions. `HttpOnly` is a cookie-specific restriction; SOP is an access boundary between documents/origins.

## 4. Cross-Origin Iframe: SOP Restricts Reading, Not Embedding

A page can embed a document from another origin:

```html
<iframe
  src="https://payments.example.net/checkout"
  title="Checkout">
</iframe>
```

If the parent is at `https://shop.example.com`, the parent's JavaScript cannot freely read the DOM inside the cross-origin iframe:

```js
const frame = document.querySelector('iframe');
console.log(frame.contentWindow.document.body); // Blocked by SOP
```

The browser typically throws a `SecurityError` when code attempts to access restricted DOM properties. The parent can still hold a reference to `contentWindow`, control certain permitted properties, and send messages via `postMessage`; those operations do not grant cross-origin DOM read access.

### SOP Does Not Prevent Clickjacking

SOP protects confidentiality and restricts script interaction between origins. It does not guarantee that the user sees the actual UI they are interacting with.

A malicious website can place a target page inside a cross-origin iframe, make the iframe transparent or partially hidden, and place a fake button at the corresponding coordinates. When the user thinks they are clicking a "Watch prize" button, the actual interaction can hit the "Confirm" button on the target page.

An attacker does not need to read the iframe's content to exploit the user's click. Therefore, `contentWindow.document` being blocked by SOP is not proof that a page is protected from clickjacking.

## 5. Clickjacking and UI Redressing

**Clickjacking** is a technique that tricks users into interacting with a UI that is hidden, overlaid, or positioned off-target from what they believe they are clicking. The broader term is **UI redressing**.

A common scenario:

1. The attacker creates a page with an enticing button or content.
2. The target page is embedded in an iframe layered above or below the fake UI.
3. The iframe is given low opacity, cropped, or positioned so the real button aligns right where the user intends to click.
4. The user clicks or presses a key without realizing the true target.
5. The target page executes the action under the victim's valid logged-in session.

```mermaid
flowchart TD
    A["User opens page with fake UI"] --> B["Malicious page displays decoy button"]
    B --> C["Iframe containing target page is stacked over it"]
    C --> D["User clicks decoy button position"]
    D --> E["Actual interaction reaches UI inside iframe"]
    E --> F["Action may execute under victim's session"]
```

The diagram illustrates only the principle. Not every transparent iframe is an attack; the key point is that users are deceived into interacting with content different from what they see.

### Conditions Increasing Risk

- The page has sensitive features such as changing email, changing passwords, granting permissions, payments, or confirming transactions.
- Users are typically logged in and the browser automatically sends authentication cookies.
- The page allows embedding from untrusted websites.
- The interface does not require re-confirmation or intent checks for critical actions.
- The feature relies solely on a click without additional server-side confirmation.

`SameSite` can reduce certain cross-site requests carrying cookies, yet it is not a complete anti-clickjacking solution. Framing policies and sensitive action confirmations must be addressed separately.

## 6. Defense with CSP `frame-ancestors`

**`frame-ancestors`** specifies which parent origins are allowed to embed the current document via `frame`, `iframe`, `object`, or `embed`. It is one of the primary measures for defending against clickjacking.

### Block All Websites from Embedding the Page

```http
Content-Security-Policy: frame-ancestors 'none'
```

The page cannot be embedded in a frame by any origin. Use for pages with no need to be embedded, especially admin pages or sensitive actions.

### Allow Only Same Origin

```http
Content-Security-Policy: frame-ancestors 'self'
```

Only same-origin documents are allowed to act as ancestors. This is appropriate if the application needs to embed an internal page within the same origin.

Note: `frame-ancestors 'self'` permits same-origin frames. It does not protect against a compromised same-origin page or XSS; same-origin pages share the same trust boundary.

### Allow Specific Portals

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com
```

Only ancestors matching one of the source expressions are allowed. Declare exact origins and add only portals that are genuinely needed. Do not use broad wildcards like `https:` or `*` just for quick integration.

### Every Ancestor in the Frame Tree Must Be Allowed

If a page sits inside multiple nested iframes, the browser checks the ancestor chain. If even one ancestor does not match the policy, embedding is blocked. Do not check only the immediate parent.

For example: the target page allows `https://portal.example.com`, yet the portal is embedded inside an unauthorized page. The ancestor chain can prevent the final document from rendering in the frame.

### `frame-ancestors` Does Not Fall Back from `default-src`

`frame-ancestors` does not use `default-src` as a fallback. The policy:

```http
Content-Security-Policy: default-src 'none'
```

does not automatically stop other websites from embedding your document. To block framing, declare it explicitly:

```http
Content-Security-Policy: default-src 'none'; frame-ancestors 'none'
```

### Must Be Sent via HTTP Response Header

`frame-ancestors` is not supported via a `<meta>` CSP tag. Configure it on the HTTP response of the document to protect itself:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Do not set a policy only on the parent page expecting it to replace the child document's policy. The target page must declare for itself who is allowed to embed it.

## 7. `X-Frame-Options` and Compatibility

`X-Frame-Options` is a legacy anti-framing header:

| Value | Behavior |
| --- | --- |
| `DENY` | Disallows embedding the page in a frame. |
| `SAMEORIGIN` | Allows embedding only from the same origin per browser implementation. |
| `ALLOW-FROM` | Legacy mechanism, inconsistently supported; should not be used. |

Example:

```http
X-Frame-Options: DENY
```

Or:

```http
X-Frame-Options: SAMEORIGIN
```

For modern browsers, prefer CSP `frame-ancestors` because it supports allowlisting multiple specific origins. `X-Frame-Options` can be maintained as a compatibility layer for older browsers, but avoid conflicting configurations and test on target browsers. `ALLOW-FROM` is not a reliable replacement for `frame-ancestors`.

In browsers supporting CSP, when a response carries both `frame-ancestors` and `X-Frame-Options`, `frame-ancestors` is used to decide embedding permissions. `X-Frame-Options` can still be helpful for older browsers that do not understand this CSP directive. Avoid sending conflicting configurations, such as `frame-ancestors 'self'` alongside `X-Frame-Options: DENY`, because older browsers may block same-origin embedding that the application requires.

`X-Frame-Options` and `frame-ancestors` control whether a page may be embedded. They differ from `frame-src`, which controls where the current page is allowed to load frame content from.

## 8. Distinguishing `frame-ancestors` and `frame-src`

The two directives have similar names yet control opposite directions:

| Directive | Controls | Question |
| --- | --- | --- |
| `frame-ancestors` | Who is allowed to embed the current document | Which websites may put my page in an iframe? |
| `frame-src` | Which iframe sources the current document is allowed to load | From which websites is my page allowed to embed iframes? |

Example of an application page allowed to be embedded only in a same-origin portal while only allowed to embed a payment page from one provider:

```http
Content-Security-Policy: default-src 'self'; frame-ancestors 'self'; frame-src 'self' https://payments.example.net
```

`frame-ancestors` protects the application page from being embedded by external websites. `frame-src` controls iframes that the application itself creates. Declaring `frame-src` does not replace `frame-ancestors`.

## 9. Using `iframe sandbox` for the Right Purpose

The `sandbox` attribute restricts the capabilities of the document inside an iframe. When present without permission tokens, the browser applies numerous restrictions, such as blocking scripts, form submission, popups, top-level navigation, and certain other capabilities.

Example:

```html
<iframe
  src="https://preview.example.net/document"
  sandbox
  title="Document preview">
</iframe>
```

Add only necessary tokens:

| Token | Permission Granted |
| --- | --- |
| `allow-scripts` | Allows scripts in the frame to run. |
| `allow-forms` | Allows form submission. |
| `allow-popups` | Allows opening popups. |
| `allow-downloads` | Allows certain download operations. |
| `allow-same-origin` | Preserves the document's real origin instead of giving it an opaque origin. |
| `allow-top-navigation` | Allows broad top-level navigation privileges. |
| `allow-top-navigation-by-user-activation` | Allows top-level navigation when appropriate user activation is present. |

Token names and behaviors should be verified against target browsers; grant only privileges genuinely needed.

### Be Careful with `allow-scripts` and `allow-same-origin`

Do not combine `allow-scripts` and `allow-same-origin` for untrusted content sharing the same origin as the parent page. When a frame is same-origin and can execute scripts, content inside the frame can access the parent DOM; in many cases it can even manipulate the parent to remove the `sandbox` attribute and reload the document, defeating the isolation developers expect.

If untrusted content must be run:

- Host the content on a separate origin that does not share authentication cookies with the main application.
- Use `sandbox` with minimal privileges.
- Do not grant `allow-same-origin` when opaque origin isolation is needed.
- Enable `allow-scripts` only when truly needed and communication is controlled.
- Do not grant top navigation, popups, or forms unless the feature requires them.

`sandbox` is a frame privilege-reduction mechanism; it does not replace `frame-ancestors` for preventing your page from being embedded by others.

## 10. Cross-Frame Communication with `postMessage`

When a parent and a cross-origin iframe need to exchange data, use `window.postMessage()` rather than attempting to access the cross-origin DOM.

### Sending Messages with a Specific `targetOrigin`

```js
const frame = document.querySelector('#payment-frame');
const paymentOrigin = 'https://payments.example.net';

frame.contentWindow.postMessage(
  {
    type: 'checkout:init',
    orderReference: 'ORDER-DEMO-001'
  },
  paymentOrigin
);
```

Do not use `'*'` as `targetOrigin` for sensitive data. Using a wildcard can allow the message to be delivered to a different document if the frame navigates to an unexpected origin prior to delivery.

### Verify Origin, Source, and Schema When Receiving

```js
const paymentOrigin = 'https://payments.example.net';
const paymentFrame = document.querySelector('#payment-frame');

window.addEventListener('message', (event) => {
  if (event.origin !== paymentOrigin) return;
  if (event.source !== paymentFrame.contentWindow) return;

  const message = event.data;
  if (
    !message ||
    typeof message !== 'object' ||
    message.type !== 'checkout:complete' ||
    typeof message.orderReference !== 'string'
  ) {
    return;
  }

  handleCheckoutComplete(message.orderReference);
});
```

Check `event.origin` to verify the sending origin, `event.source` to verify the exact browsing context, and validate schema/data types before processing. Do not trust content merely because it comes from an iframe displayed on the page.

If receiving messages from a frame capable of navigating, account for navigation state and re-verify origin on every message. Never pass `event.data` directly into `innerHTML`, `eval`, URLs, or sensitive commands.

## 11. Protecting Sensitive Actions

A frame policy reduces the likelihood that another website overlays UI on top of your page. However, sensitive actions still need server-side controls and appropriate intent confirmation.

For operations like transferring funds, changing email, granting permissions, or deleting accounts:

- Use `POST`/`PUT`/`DELETE` appropriately; do not perform state changes via `GET`.
- Protect cookie-based endpoints against CSRF.
- Require explicit confirmation of action details, especially values/recipients.
- For high-risk transactions, require re-authentication or out-of-band confirmation per the product model.
- Enforce server-side authorization on every action.
- Do not rely on disabled button state or JavaScript UI as proof that the user confirmed.

Clickjacking and CSRF can combine: an iframe induces the user to accidentally trigger an action, while the browser automatically attaches cookies. `frame-ancestors` and CSRF tokens address two distinct parts of the risk.

## 12. Hands-On: Verifying Same-Origin Frames and Clickjacking Defense

Practice in a local/staging environment under your control. Use dummy data; do not embed third-party websites or test against real accounts.

### 12.1. Prepare Two Same-Origin Pages

Run a local server and create two paths under the same origin:

- `/parent.html`: the parent page.
- `/child.html`: the document embedded in the iframe.

In `parent.html`:

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<title>Same-origin parent</title>
<h1>Parent</h1>
<iframe id="child" src="/child.html" title="Child frame"></iframe>
<script>
  const frame = document.querySelector('#child');
  frame.addEventListener('load', () => {
    const childTitle = frame.contentDocument.querySelector('h1').textContent;
    console.log('Read from same-origin child:', childTitle);
  });
</script>
</html>
```

In `child.html`:

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<title>Same-origin child</title>
<h1>Child content</h1>
<p>Test content</p>
</html>
```

Load `parent.html`. Open DevTools Console and confirm the parent can read the heading from the same-origin iframe.

### 12.2. Move the Child to a Different Origin

Serve the same child content on a different port, e.g. `http://localhost:5174/child.html`, while the parent remains on port `5173`. Change the iframe `src` to that URL.

Attempt to read `frame.contentDocument`. The browser will block cross-origin DOM access. Observe the `SecurityError` in Console. The fact that the iframe still renders does not mean the parent is allowed to read its content.

### 12.3. Observe Clickjacking in the Lab

Create a lab target page with a non-impactful button, e.g., "Toggle test color". On another demo page you manage, embed the target page in an iframe and position a decoy button at the same coordinates. Use only harmless actions and dummy accounts/data.

Observe that users can interact with the button inside the iframe even though the parent cannot read the cross-origin frame's DOM. This is the distinction between SOP and clickjacking.

### 12.4. Enable `frame-ancestors`

On the target page's response, test sequentially:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Then:

```http
Content-Security-Policy: frame-ancestors 'self'
```

And finally, if the lab has a trusted portal:

```http
Content-Security-Policy: frame-ancestors 'self' http://localhost:5173
```

Reload the parent and observe the frame being blocked/allowed. The header must be sent on the target page's response. When testing `frame-ancestors 'self'`, only same-origin frames are permitted; a different port is still cross-origin.

### 12.5. Compare `frame-src`

On the parent page, set:

```http
Content-Security-Policy: frame-src 'self'
```

Observe that the parent cannot load the child from a different port. Try adding the specific lab origin to `frame-src` to allow loading again. This controls which frames the parent loads; it does not alter the target page's authority to decide who may embed it.

### 12.6. Test `X-Frame-Options`

On the target page's response, try:

```http
X-Frame-Options: DENY
```

Observe the browser blocking embedding. Then test `SAMEORIGIN` with a same-origin parent and a cross-origin parent. Compare with CSP `frame-ancestors` and record differences across target browsers.

### 12.7. Test `sandbox`

Try an iframe with an empty `sandbox`, then grant only `allow-scripts` and try accessing the parent DOM. Next, use a separate origin for the child and try granting `allow-scripts` without `allow-same-origin`. Observe that the frame still executes scripts yet receives an opaque origin, restricting access to the parent.

Do not run untrusted same-origin content with `allow-scripts allow-same-origin`. Experiments should use only harmless local pages.

### 12.8. Evidence to Record

| Evidence | What to Confirm |
| --- | --- |
| Same-origin parent/child | Parent reads same-origin child DOM. |
| Cross-origin parent/child | Parent cannot read cross-origin child DOM even when iframe renders. |
| Click interaction lab | Clicks can reach a cross-origin frame without parent reading DOM. |
| Target response headers | `frame-ancestors` or `X-Frame-Options` is sent from the page needing protection. |
| `frame-src` | Parent only loads iframes from sources allowed by policy. |
| `sandbox` | Frame permissions are reduced per granted tokens; check opaque origin when appropriate. |

## 13. Implementation Checklist

| Item | Review Question | Expected Result |
| --- | --- | --- |
| Origin boundary | Have scheme/host/port of parent and child been identified? | Do not confuse same-site with same-origin. |
| Trust boundary | Does iframe content share the application's trust level? | If not, use a separate origin and appropriate `sandbox`. |
| Framing policy | Does the page need to be embedded? | `frame-ancestors 'none'` or a specific allowlist. |
| Legacy header | Is older browser support required? | Appropriate `X-Frame-Options`; do not use `ALLOW-FROM`. |
| Direction | Have `frame-src` and `frame-ancestors` been distinguished? | Both are declared in the proper direction. |
| Meta CSP | Is `frame-ancestors` mistakenly placed in `<meta>`? | Sent via HTTP response header of the target document. |
| Sandbox | Are `sandbox` tokens minimal? | No excessive permissions; avoid `allow-scripts allow-same-origin` for untrusted same-origin content. |
| `postMessage` | Are origin, source, and schema checked? | Use specific `targetOrigin`, validate messages before handling. |
| Sensitive actions | Do sensitive actions have confirmation and server-side authorization? | CSRF defense, re-authentication/confirmation when needed. |
| Regression | Have frame tree and target browsers been tested? | Network, Console, and UI behavior evidence exists. |

## 14. Self-Check Questions

1. Do two URLs with different paths but the same scheme, host, and port share the same origin?
2. Why is a same-origin iframe not an isolation boundary between two applications?
3. What can a parent do with a same-origin iframe that it cannot do with a cross-origin iframe?
4. Why does SOP not prevent clickjacking even when the parent cannot read the cross-origin iframe's DOM?
5. Which pages does `frame-ancestors 'self'` allow to embed the current document?
6. Why must `frame-ancestors` be in an HTTP response header and why does it not fall back from `default-src`?
7. In which control direction does `frame-src` differ from `frame-ancestors`?
8. Which `X-Frame-Options` values remain appropriate and why should `ALLOW-FROM` not be used?
9. What is the risk of combining `allow-scripts` and `allow-same-origin` with same-origin content?
10. When using `postMessage`, why must `event.origin`, `event.source`, and the schema of `event.data` be checked?

**Completion criteria:** learners can accurately analyze the same-origin/cross-origin boundary of iframes, explain why SOP does not prevent clickjacking, deploy appropriate `frame-ancestors` and `X-Frame-Options`, distinguish `frame-src`, configure `sandbox` with least privilege, and demonstrate parent/child frame behavior using DevTools.
