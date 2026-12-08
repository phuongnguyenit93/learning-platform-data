# Navigation Policy: Controlling Navigation in the Browser

## 1. Why Is Navigation a Security Concern?

*Navigation* is the action that causes a browsing context to open or transition to another document. Users can click links, submit forms, open popups, or type URLs; JavaScript can also instruct the browser to change pages via `location.assign()`, `window.open()`, or related APIs. Servers can likewise return HTTP redirects sending the browser to a subsequent URL.

Navigation is normal web operation, yet it introduces real security risks:

- An untrusted iframe may try to navigate the main tab to a spoofed page.
- An external link may open a new tab and manipulate its opening page if a `window.opener` relationship remains.
- A redirect endpoint accepting arbitrary URLs can become an **open redirect**, aiding phishing or breaking OAuth flows.
- Cross-site forms can send requests carrying session cookies, creating CSRF exposure.
- Navigating from HTTPS to HTTP can downgrade transport protection without proper policies.
- A page can leak internal URLs or tokens via the `Referer` header when navigating to another origin.

**Navigation policy** is the set of browser and application rules deciding who may navigate which context, which destinations are permitted, and what information accompanies navigation. These policies connect directly to origin boundaries, iframes, popups, sandboxing, CSP, Referrer-Policy, HSTS, and CSRF defenses.

After this lesson, you will be able to distinguish navigation types, understand navigation rights across windows, configure appropriate sandboxes and response headers, and test for common redirect vulnerabilities.

## 2. Navigation Types and Target Contexts

Browsers support multiple navigation mechanisms. Determine **who initiated it**, **which context will navigate**, and **what the target is** before assessing permissions.

| Navigation Method | Example | Context Typically Navigated |
| --- | --- | --- |
| User clicks link | `<a href="/profile">Profile</a>` | Frame containing the link or frame specified by `target`. |
| Form submission | `<form action="/orders" method="post">` | Frame containing the form or frame specified by `target`. |
| JavaScript navigation | `location.assign("/login")` | Current document/window. |
| Opening popup/tab | `window.open("https://pay.example.net")` | New browsing context if permitted by the browser. |
| HTTP redirect | Server returns `301`, `302`, `303`, `307`, or `308` with `Location`. | Context awaiting the response transitions to the new URL. |
| Meta refresh | `<meta http-equiv="refresh" content="5;url=/next">` | Current document after the declared delay. |
| Parent/top frame navigation | `window.top.location = "/home"` | Top-level frame if permissions and policies allow. |

### 2.1 Top-Level and Nested Browsing Contexts

- A **top-level browsing context** is the primary tab or window visible to the user.
- A **nested browsing context** is typically an iframe embedded inside another document.
- A page can contain multiple iframes, each with its own document and origin.
- A popup created via `window.open()` is a new top-level browsing context.

Diagram:

```text
Main tab (top-level)
┌──────────────────────────────────────────────┐
│ https://app.example.com                      │
│                                              │
│  iframe A: https://widget.example.net        │
│    └─ iframe A1: https://content.example.org │
│                                              │
│  iframe B: https://help.example.com          │
└──────────────────────────────────────────────┘
       │
       └── window.open() ──> Payment popup
                             https://pay.example.net
```

Navigating an iframe does not necessarily navigate the main tab. Conversely, top-level navigation can replace the entire application the user is viewing. Therefore, a frame's ability to navigate **itself** and its ability to navigate an **ancestor/top-level** must be evaluated separately.

## 3. Cross-Origin Navigation and the Limits of SOP

The Same-Origin Policy primarily restricts scripts from reading or manipulating data belonging to cross-origin documents. It does not prohibit all cross-origin navigation.

For example, a page can open a partner website:

```html
<a href="https://docs.example.net/" target="_blank" rel="noopener">
  Open partner docs
</a>
```

JavaScript can also initiate navigation:

```javascript
// Navigates the current document.
window.location.assign("https://docs.example.net/");

// Replaces the current entry in session history.
window.location.replace("https://docs.example.net/");
```

These two methods differ in how they affect history:

- `location.assign(url)` navigates to the new URL and typically adds a new session history entry; the Back button can return to the previous page.
- `location.replace(url)` replaces the current entry; users generally cannot return to the replaced page using Back.
- `location.href = url` behaves similarly to `assign()` for navigation.

**Permission to navigate is not permission to read.** A script may be allowed to request that another window navigate under certain conditions while still being blocked from reading that window's DOM or full URL. Browsers may enforce extra limits on cross-origin frames, popups, sandboxes, and top-level navigation.

### 3.1 Same-Document Navigation

Not every URL change loads a new document:

```javascript
// Fragment change: usually only jumps to a location within the same document.
location.hash = "#security";

// History API URL update without loading a new document.
history.pushState({ tab: "settings" }, "", "/settings");
```

`history.pushState()` and `history.replaceState()` modify the current document's session history, requiring URLs to obey the History API's same-origin constraint. They are not mechanisms for reading or navigating an arbitrary cross-origin document.

## 4. Navigating from an Iframe: Sandbox and Top-Navigation Permissions

Iframes are widely used to embed ads, widgets, documents, or partner content. If untrusted content can navigate the main tab, it can replace the application UI with a spoofed page. The `sandbox` attribute narrows what embedded content is allowed to do.

### 4.1 Default Sandbox

```html
<iframe
  title="Untrusted preview"
  sandbox=""
  srcdoc="<h2>Preview content</h2>">
</iframe>
```

With `sandbox=""`, the browser enforces broad restrictions, blocking scripts, form submission, popups, and top-level navigation per the corresponding sandboxing flags. Embedded content also receives an opaque origin unless `allow-same-origin` is granted.

Individual capabilities can be unlocked via tokens:

| Token | Granted Capability | Security Considerations |
| --- | --- | --- |
| `allow-scripts` | Allows scripts in the frame to run. | Scripts remain bound by all remaining sandbox restrictions. |
| `allow-forms` | Allows form submission from the frame. | Review form destinations, CSRF, and submitted payloads. |
| `allow-same-origin` | Preserves the real origin instead of forcing an opaque origin. | Can weaken isolation; especially dangerous alongside scripts on same-origin content. |
| `allow-popups` | Allows the frame to open popups. | Popups can introduce phishing surfaces or opener issues. |
| `allow-popups-to-escape-sandbox` | Opened popups need not inherit the frame's sandbox flags. | Grant only when popup flows truly require it. |
| `allow-top-navigation` | Allows the frame to navigate top-level. | Powerful permission; the frame can replace the page the user is viewing. |
| `allow-top-navigation-by-user-activation` | Allows top-level navigation when appropriate transient user activation is present. | Prevents automated redirects without user interaction. |
| `allow-downloads` | Allows certain download operations. | May be further restricted by browser policies and user interaction. |

Example permitting scripts while still blocking top-level navigation:

```html
<iframe
  title="Interactive widget"
  sandbox="allow-scripts"
  src="https://widget.example.net/">
</iframe>
```

If a widget must open a popup after a user clicks a button, consider `allow-popups`. Never add `allow-top-navigation` merely to silence a navigation error without understanding the required flow.

### 4.2 Top-Level Navigation with User Activation

A frame may need to direct users to an authentication or payment page. The `allow-top-navigation-by-user-activation` token permits top-level navigation when the frame holds valid transient user activation, such as from a direct click.

```html
<iframe
  title="Authentication portal"
  sandbox="allow-forms allow-scripts allow-top-navigation-by-user-activation"
  src="https://login.example.net/">
</iframe>
```

Do not assume every JavaScript event counts as user activation. The browser manages user interaction state; activation can expire or be consumed by another API. Triggering navigation from timers, promises, or synthetic events may fail the requirement.

### 4.3 CSP `sandbox`

Servers can also enforce sandbox restrictions on a document via a response header:

```http
Content-Security-Policy: sandbox allow-forms allow-scripts
```

This applies sandbox flags to the document via CSP. Grant only needed tokens; never use it as a substitute for server-side authorization and authentication.

## 5. Popups, `target`, and `window.opener`

Popups are common in login, payment, and partner integrations. When one page opens another, the `opener` relationship may let the new page reference the window that opened it.

```javascript
// Should be called directly from a user action such as a click.
const popup = window.open(
  "https://pay.example.net/checkout",
  "checkout",
  "width=520,height=700"
);

if (!popup) {
  // The browser may have blocked the popup.
  console.log("Could not open payment window.");
}
```

If `opener` remains intact, a cross-origin popup page may retain limited capabilities against its parent window, including the risk of navigating the opener window. This underlies *reverse tabnabbing*.

### 5.1 Use `noopener` When Reverse Communication Is Unneeded

For external links:

```html
<a
  href="https://external.example.net/"
  target="_blank"
  rel="noopener noreferrer">
  Open external page
</a>
```

- `noopener` prevents the new page from receiving a `window.opener` reference.
- `noreferrer` suppresses referrer information and also has the effect of `noopener`.

Modern browsers generally default to `noopener` behavior for many `target="_blank"` links, yet declaring it explicitly clarifies intent and ensures compatibility with older environments.

If a popup flow must return results to its opener, you cannot enable `noopener` and still expect `window.opener` to work. Design an alternative result mechanism or a `postMessage` protocol verifying origin, source, and request ID.

### 5.2 Popups and User Activation

Browsers normally require `window.open()` to be invoked within a direct user-interaction handler:

```javascript
document.querySelector("#pay").addEventListener("click", () => {
  // Open immediately inside the click handler.
  const popup = window.open(
    "https://pay.example.net/start",
    "_blank",
    "noopener"
  );
  if (!popup) console.log("Popup may have been blocked.");
});
```

Calling `window.open()` after a delay, timer, or asynchronous chain can lose transient user activation and get blocked by popup blockers. Exact behavior depends on the browser and user settings.

## 6. Form Navigation, CSRF, and Destination Policies

Forms are a primary mechanism for navigation and submitting requests:

```html
<form action="https://api.example.com/profile" method="post">
  <input name="displayName" value="Nguyen">
  <button type="submit">Save</button>
</form>
```

On submission, the browser sends a request to `action`. Even if the target is cross-origin, the request can still be sent; SOP/CORS mainly control whether scripts can read the response. Session cookies may be attached depending on domain, `SameSite`, credentials, and browser policy.

Consequently, a malicious site can trick a logged-in user's browser into submitting a form to another application. If the endpoint mutates state without CSRF defenses, unintended actions can occur even when the initiating page cannot read the response.

### 6.1 CSP `form-action`

The `form-action` directive restricts where forms in the document may submit:

```http
Content-Security-Policy: form-action 'self'
```

If the app needs to submit to an external payment gateway, declare the specific target origin:

```http
Content-Security-Policy: form-action 'self' https://pay.example.net
```

`form-action` does not govern all navigation types; it focuses strictly on form submission targets. Combine it with CSRF tokens, backend authorization, and proper HTTP method design.

### 6.2 Never Mutate State via GET

A link or GET navigation can be triggered by users, iframes, crawlers, or prefetchers. Never use GET to delete data, transfer funds, change email addresses, or execute sensitive operations.

State-changing actions require appropriate methods (typically POST/PUT/PATCH/DELETE via APIs), authorization checks, CSRF protection, and server-side input validation. HTTP method choice alone does not prevent CSRF.

## 7. Redirects and Open Redirects

Navigation can span multiple steps. Servers frequently issue redirects:

```http
HTTP/1.1 302 Found
Location: https://login.example.com/
```

Common redirect codes:

| Code | General Meaning | Post-Redirect Method |
| --- | --- | --- |
| `301` | Permanent redirect. | Browsers/clients may convert POST to GET per historical behavior; do not rely on preserving method. |
| `302` | Temporary redirect. | Many clients may convert POST to GET. |
| `303` | Redirect to another resource to retrieve the result. | Followed with GET (or corresponding HEAD). |
| `307` | Temporary redirect preserving method and body. | Preserves method/body. |
| `308` | Permanent redirect preserving method and body. | Preserves method/body. |

### 7.1 What Is an Open Redirect?

An endpoint might be structured like:

```text
https://app.example.com/redirect?next=https://trusted.example.net/
```

If the server takes `next` and redirects to any URL, an attacker can send a link featuring a trusted hostname that ultimately lands the victim on a spoofed site:

```text
https://app.example.com/redirect?next=https://attacker.example/phishing
```

Users may trust the initial hostname and miss the subsequent redirect. Open redirects can also subvert login flows, expose authorization codes/tokens via faulty callbacks, or assist phishing chains.

### 7.2 How to Handle Redirects Safely

Prefer these options:

1. Use **destination keys** instead of arbitrary URLs, such as `next=dashboard` or `next=orders`.
2. If URLs must be accepted, parse with a standard URL parser, validate scheme/host/port, and match an exact allowlist.
3. Permit only normalized relative paths when only internal navigation is needed; handle double slashes, backslashes, encoding, and protocol-relative URLs carefully.
4. Never validate hostnames with `includes()` or unanchored suffix regexes.
5. For OAuth/OIDC, match `redirect_uri` strictly against registered URIs; use `state` and PKCE per the applicable flow.

Example server-side destination validation (illustrative Node.js code):

```javascript
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://pay.example.net"
]);

function safeRedirectTarget(input) {
  try {
    const target = new URL(input, "https://app.example.com");

    if (target.protocol !== "https:") return null;
    if (!allowedOrigins.has(target.origin)) return null;
    return target.href;
  } catch {
    return null;
  }
}
```

This example fits only when an application genuinely needs an allowlist of target origins. When only redirecting within the app's own pages, mapping destination keys to fixed routes without accepting arbitrary URLs from requests is simpler and safer.

### 7.3 Redirects Are Not CORS

HTTP redirects are executed by the browser as part of navigation. CORS is not a global allowlist of where a tab is allowed to navigate. CORS controls script access to cross-origin responses in APIs like `fetch`/XHR; it does not stop users from clicking links or prevent browsers from following navigation redirects.

## 8. `Referrer-Policy`: Controlling Information Sent During Navigation

When page A navigates to or loads resources from page B, the browser may send a `Referer` header telling B the source URL. Source URLs sometimes contain sensitive paths or query parameters, such as password-reset tokens, internal IDs, or search terms.

You can set the response header:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

General behavior of common values:

| Value | Behavior |
| --- | --- |
| `no-referrer` | Sends no referrer. |
| `same-origin` | Sends referrer only for same-origin requests. |
| `origin` | Sends only the origin, omitting path/query. |
| `strict-origin` | Sends origin; omits when downgrading HTTPS to HTTP. |
| `origin-when-cross-origin` | Full URL for same-origin; origin-only for cross-origin. |
| `strict-origin-when-cross-origin` | Full URL for same-origin; origin-only for cross-origin; omits on HTTPS→HTTP downgrade. |
| `no-referrer-when-downgrade` | Sends source URL unless downgrading HTTPS to HTTP; legacy default offering less path privacy. |

Policy can also be set per link:

```html
<a href="https://external.example.net/" rel="noreferrer">
  Open external site without sending referrer
</a>
```

Never store tokens in URLs assuming `Referrer-Policy` protects them. URLs still appear in history, server logs, screenshots, and analytics. Avoid placing secrets in queries/fragments whenever possible; use short-lived, single-use tokens sent through appropriate channels.

## 9. HTTPS, HSTS, and Secure Navigation

Navigating from HTTPS down to HTTP strips encryption and server authentication. **HTTP Strict Transport Security (HSTS)** lets sites instruct browsers to automatically upgrade future HTTP visits to HTTPS:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

- `max-age` specifies how long (in seconds) the browser caches the policy.
- `includeSubDomains` extends the policy to eligible subdomains; enable only when all subdomains support HTTPS.
- `preload` is a mechanism to register a domain in browser preload lists; merely adding the token to the header does not automatically preload the site.

Browsers generally accept HSTS only over secure HTTPS responses. It mitigates downgrade attacks and certain SSL-stripping techniques once the browser knows the policy; the very first HTTP visit remains vulnerable unless the domain is preloaded or already cached HSTS state.

Do not confuse HSTS with CSP `upgrade-insecure-requests`: they have different goals and scopes. HSTS is a host transport policy; the CSP directive upgrades insecure resource URLs declared within a document. Neither replaces proper HTTPS deployment on the server.

## 10. CSP and Frequently Confused Policies

Several headers govern distinct aspects of navigation:

| Header/Directive | Controls | Does Not Fully Control |
| --- | --- | --- |
| CSP `form-action` | Form submission targets. | Link clicks, location assignments, or arbitrary redirects. |
| CSP `frame-ancestors` | Who may embed the current document. | Where the current document may navigate. |
| CSP `sandbox` | Document capabilities, including navigation limits via sandbox flags. | Application authentication/authorization. |
| `Referrer-Policy` | How much referrer data is sent. | Whether a target URL is permitted. |
| `Strict-Transport-Security` | Enforces HTTPS for the host per stored policy. | Redirect allowlists or frame permissions. |
| `Cross-Origin-Opener-Policy` | Opener relationships / browsing context groups. | Arbitrary request sending or SOP DOM read rules. |

### 10.1 Caution with CSP `navigate-to`

The `navigate-to` directive was proposed to restrict URLs a document could navigate toward. However, browser support is not uniform enough to rely on it as a primary production control. **Do not treat `default-src` or `navigate-to` as a universal navigation allowlist**; use well-supported per-flow mechanisms such as sandboxing, `form-action`, `frame-ancestors`, server-side URL validation, and safe route design.

## 11. Checklist for Designing and Testing Navigation Policy

When building an app with links, iframes, popups, or redirects, verify:

1. **Navigation destinations:** Do URLs come from fixed code, trusted config, or user input? Are dangerous schemes or non-allowlisted hostnames blocked?
2. **Target contexts:** Is navigation targeting self, iframe, parent, or top-level? Does a frame genuinely need ancestor navigation privileges?
3. **User activation:** Are popups and top-level navigations tied to valid user interactions?
4. **Sandbox:** Are untrusted iframes restricted to minimal scripts, forms, popups, and top-navigation rights?
5. **Opener:** Do new tabs need an opener reference? If not, use `noopener`/`noreferrer`.
6. **Forms and CSRF:** Which origins can forms submit to? Does the server enforce CSRF tokens and authorization? Does GET ever mutate state?
7. **Redirects:** Are there server open redirects? Do OAuth callbacks match strictly?
8. **Referrer:** Could source URLs hold tokens or sensitive data? Is `Referrer-Policy` configured properly?
9. **Transport:** Do all sensitive pages serve HTTPS? Is HSTS enabled once hosts and subdomains are ready?
10. **Framing:** Do sensitive pages need to be framed? Is `frame-ancestors` configured?

### Browser Practice Exercises

**Exercise A — Observing Top Navigation in a Sandbox**

Create a parent page and iframe:

```html
<iframe
  title="Test iframe"
  sandbox="allow-scripts"
  srcdoc="
    <button id='go'>Go to external site</button>
    <script>
      document.querySelector('#go').addEventListener('click', () => {
        top.location.href = 'https://example.com/';
      });
    </script>
  ">
</iframe>
```

Try clicking the button. Because the iframe lacks `allow-top-navigation` and `allow-top-navigation-by-user-activation`, the browser blocks the top-level navigation attempt under sandbox flags. Then add `allow-top-navigation-by-user-activation` and retry. Inspect Console for sandbox violation messages.

**Exercise B — Comparing `noopener`**

Create two links opening a new tab, one with `rel="noopener"` and one without. On the destination page, run:

```javascript
console.log(window.opener);
```

Observe the difference, noting that modern browsers may default `noopener` for `target="_blank"`. You can test `window.open` inside a click handler to compare, without using a real third-party site for navigation manipulation tests.

**Exercise C — Detecting Open Redirects**

In a lab environment, create an endpoint accepting `next` and observe behavior when passing:

- `/orders`
- `https://attacker.example/phishing`
- `//attacker.example/phishing`
- `javascript:alert(1)`

Never deploy an arbitrary URL-reflecting endpoint to production. Fix the design to map permitted keys to fixed routes or use a parsed URL allowlist checking scheme, host, and port.

**Exercise D — Checking `Referrer-Policy`**

Serve a source page with path/query mimicking sensitive data, navigate to a cross-origin server you control, and inspect the `Referer` request header in Network. Test `no-referrer` and `strict-origin-when-cross-origin` to see how transmitted details change.

## 12. Summary

**Navigation policy** determines which contexts can navigate, which destinations are permitted, and what information is transmitted during page transitions. SOP does not prohibit all cross-origin navigation; sandboxing constrains an iframe's ability to navigate top-level; user activation and popup policies prevent unexpected automated transitions; `noopener` reduces opener risks; `form-action`, CSRF defenses, and redirect checks protect data-submission flows; and `Referrer-Policy` and HSTS protect source metadata and transport.

No single header governs all navigation. Identify the specific navigation mechanism and apply appropriate controls in both the browser and the server. In particular, the backend must authenticate and authorize sensitive actions, validate redirect targets, and enforce CSRF defenses, while browser mechanisms provide complementary protection for users and documents.
