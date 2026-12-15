# URL Scheme Validation — Controlling Protocols and URL Destinations Across CSS, HTML, and Application Contexts

> **Chapter:** CSS and URLs  
> **Lesson:** URL scheme validation  
> **Scope:** Application Security — Injection Prevention

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a **URL scheme** is and why `https:`, `javascript:`, `data:`, `blob:`, `file:`, `mailto:`, and custom schemes carry very different meanings at different sinks.
2. Identify the **source → parse → validate → use** boundary when URLs originate from requests, query strings, QR codes, HTML/CSS, databases, emails, webhooks, or AI outputs.
3. Build an **intentional scheme allowlist**, combined with checks on `origin`, `hostname`, `port`, `username/password`, path, and intended purpose.
4. Use **standard URL parsers** instead of naive regex/prefix checks; recognize canonicalization, percent encoding, scheme-relative URLs, backslashes, IDN, and parser discrepancies.
5. Write URL validation functions for **HTML links, JavaScript navigation, images, iframes, CSS `url()`, forms, HTTP redirects**, and server-side network requests.
6. Distinguish **URL scheme validation** from HTML escaping, CSS escaping, open redirect prevention, SSRF prevention, CSP, Trusted Types, and authorization.
7. Build a test matrix covering valid cases, disallowed schemes, spoofed hosts, relative URLs, multi-step redirects, multi-decoded data, and stored-then-reused URLs.

## 1. What Is a URL Scheme?

An absolute URL typically has the form:

```text
scheme://authority/path?query#fragment

https://docs.example.test:443/guide?id=42#intro
^^^^^   ^^^^^^^^^^^^^^^^^^^^^^^^ ^^^^^  ^^^ ^^^^^
scheme        authority             path query fragment
```

The **scheme** (protocol/URI scheme identifier) is the part **before the first colon** in an absolute URL. It tells the browser or application which mechanism should interpret the remainder.

Examples:

```text
https://docs.example.test/guide
mailto:support@example.test
tel:+84900000000
data:text/plain,hello
blob:https://app.example.test/opaque-id
javascript:some-expression
file:///etc/example.conf
```

All of the strings above may be URLs/URIs in some sense, yet they do **not share the same trust level or behavior**.

An application that only needs to open web documents has no reason to accept `javascript:`, `file:`, `data:`, and arbitrary custom schemes all at once. Therefore, **URL scheme validation** checks whether a URL **belongs to the schemes permitted at a specific sink** before allowing it to be used.

### Syntactically Valid URL Does Not Equal Permitted URL

A parser may parse `javascript:...` into a URL with a valid scheme. Yet valid syntax **does not mean** the URL fits a document-linking policy. Conversely, `mailto:` may be an intentional choice for a "Send email" button, yet inappropriate as `img.src` or a backend HTTP request URL.

**Security decisions are business- and sink-specific decisions**, not the question "does this string look like a URL?".

## 2. How Do URL Schemes Relate to Injection?

In application security, untrusted data becomes dangerous when passed to an **interpreter/sink** that treats it as syntax or behavior.

Example:

```javascript
// DISCOURAGED: client picks the entire destination and scheme of a link.
const raw = new URLSearchParams(location.search).get("next");
document.querySelector("#continue").href = raw ?? "";
```

For a link, the browser may handle the scheme via navigation, launching external applications, or in certain contexts creating script execution risk. With `window.location`, impact depends on the navigation mechanism. With server-side `fetch`, it can also mean **SSRF or internal resource access**.

A URL can also pass through a **CSS parser**:

```css
.avatar {
  background-image: url("https://cdn.example.test/avatar.png");
}
```

When an application lets users determine the contents of `url(...)` or a large stylesheet, they can control where the browser fetches resources, affecting privacy, UI content, or data leakage in some designs. Exploitation paths vary by browser and policy; **do not claim every CSS URL executes JavaScript**.

### Three Impact Categories to Distinguish

| Impact | Example surface | Security question |
| --- | --- | --- |
| **XSS / code execution in browser** | Certain URLs used at navigation/HTML/JS sinks | Can the scheme turn data into script or active content? |
| **Open redirect / phishing** | `Location` redirect, `window.location`, link | Is the destination within the user-expected set? |
| **SSRF / unauthorized resource access** | Server-side HTTP client, image proxy, PDF converter | Are the final URL and network address after resolution/redirects allowed? |

The same `["http:", "https:"]` allowlist **can eliminate some dangerous schemes**, yet it is **insufficient** to stop redirects to untrusted hosts or SSRF against internal addresses.

## 3. Security Model: Parse, Validate, Then Use

```mermaid
flowchart TD
    A[URL from HTTP/DB/API/CSS/AI] --> B[Check type/size/control characters]
    B --> C[Environment-appropriate URL parser]
    C --> D{Is scheme in sink allowlist?}
    D -->|No| X[Reject safely]
    D -->|Yes| E{Are origin/host/port/credentials valid?}
    E -->|No| X
    E -->|Yes| F{Do path/resource/redirect match contract?}
    F -->|No| X
    F -->|Yes| G[Use approved canonical URL]
    G --> H[Corresponding AuthZ/CSP/egress/monitoring]
```

A sound workflow:

1. **Identify the sink:** link, image, iframe, CSS resource, HTTP redirect, or server fetch.
2. **Define the permitted URL set:** scheme, authority, port, path, network targets, and data type.
3. **Constrain input:** data type, length, whitespace, and control characters per contract.
4. **Parse with the environment's URL API:** never use `split(":")`, `startsWith`, or homegrown URL regexes instead of a parser.
5. **Inspect parsed fields:** `protocol`, `origin`, `hostname`, `port`, userinfo, path, and relevant fields.
6. **Use the exact validated value:** avoid validating one string and assigning/navigating with another.
7. **Apply downstream controls:** authorization, network ACLs, redirect policies, quotas, CSP, logs, and browser tests.

**No single allowlist fits every sink.** For instance, `mailto:` may be permitted for a contact button, but not for a backend HTTP client.

## 4. Map of Common URL Sinks

| Sink | Example | Typically appropriate policy |
| --- | --- | --- |
| HTML anchor | `a.href`, `<a href>` | HTTP(S) by origin/host; `mailto:`/`tel:` only when needed by feature |
| JS navigation | `location.assign`, `window.open` | Usually same-origin path or approved redirect key |
| Image | `img.src`, `picture/source.srcset` | HTTP(S) from approved CDN or asset key |
| Iframe/document | `iframe.src`, `iframe.srcdoc` | Trusted origin + sandbox/permissions; HTML source per policy |
| Form | `form.action`, `formAction` | Defined action endpoint, typically same-origin |
| CSS resource | `url()`, `@import`, font `src` | Static asset map, CSS policy, trusted host |
| Browser Fetch/XHR | `fetch`, `XMLHttpRequest` | Permitted endpoints, CORS/CSRF/credentials policy |
| Server HTTP client | HTTP client/image proxy/URL preview | Scheme + host + IP/network egress + redirects + DNS |
| HTTP redirect | `Location` header or framework redirect | Internal route or trusted allowlist |
| Embedded/custom scheme | `mailto:`, `tel:`, app links | Specific feature only; validate data separately |

**This table does not claim every sink executes code.** Each sink has distinct logic, browser restrictions, and consequences. A URL valid for `a.href` is not automatically valid for backend fetching or embedding in CSS.

## 5. Common Schemes: No One-Size-Fits-All Policy

| Scheme | Primary meaning | Approach |
| --- | --- | --- |
| `https:` | Web/resource over TLS | Generally preferred; still check destination |
| `http:` | Unencrypted transport web/resource | Allow only if business/setup requires; often forbid in production |
| `javascript:` | URL mechanism carrying script expressions in some navigation contexts | Reject from untrusted input at URL sinks |
| `data:` | Content embedded directly inside the URL | Deny by default; consider separate policy for tightly bounded media |
| `blob:` | Runtime-created object URL tied to a Blob resource | Do not accept arbitrary raw blob URLs; manage lifecycle and origin |
| `file:` | File resource access, platform/browser dependent | Never allow client-chosen URLs; especially dangerous for server-side file reads |
| `mailto:` | Opens email client | Use only for contact links; validate address, headers, and length |
| `tel:` / `sms:` | Device/app communication | Allow only when calling/messaging feature exists |
| `ftp:` | FTP access | Usually unneeded; deny by default |
| `ws:` / `wss:` | WebSocket | Dedicated WebSocket endpoint policy, do not treat as HTTP link |
| `about:` | Special browser resource | Disallow in raw user-controlled links |
| Custom schemes | `myapp:`, `intent:`, deep links | Dedicated policy; can launch external apps |

### There Is No "Always Bad Scheme in Every Context"

`data:` has valid uses such as application-**generated** media resources; `blob:` is useful for downloading client-generated files; `mailto:` supports contact functionality. The security principle is **not granting every input access to those schemes at every sink**.

Conversely, an `https:` URL can still point to a phishing page, an internal host, or an out-of-contract endpoint. **A scheme allowlist is a necessary condition, yet often insufficient on its own.**

## 6. Why Character or Prefix Blocklists Are the Wrong Model

Common mistakes:

```javascript
// UNSAFE: only blocks strings containing this literal.
if (!rawUrl.includes("javascript:")) {
  link.href = rawUrl;
}
```

```javascript
// INSUFFICIENT: starting with "https" does not verify protocol/host.
if (rawUrl.startsWith("https")) {
  link.href = rawUrl;
}
```

```javascript
// INSUFFICIENT: host prefix may not be the actual authority.
if (rawUrl.startsWith("https://docs.example.test")) {
  link.href = rawUrl;
}
```

Reasons:

- URL parsers have canonicalization rules; input strings can contain whitespace/control characters or alternative representations.
- `https://docs.example.test.evil.test` is not the host `docs.example.test`.
- An authority can contain **userinfo** and `@`; text before `@` is not the hostname.
- Hosts and schemes can be case-insensitive per relevant standards.
- Relative URLs, scheme-relative URLs, and backslashes follow parser-specific rules.
- A valid URL can **redirect** to another destination.
- A URL may be decoded or handed to a different parser after validation.

**Do not replace a policy with a blocklist of a few words or punctuation characters.** Parse the URL, inspect the parsed fields, and decide using an explicit allowlist.

## 7. WHATWG URL Parser in Browsers and Node.js

Modern browsers and Node.js support the `URL` API following the WHATWG URL model:

```javascript
const u = new URL(
  "https://docs.example.test:443/guide?lang=vi"
);

console.log(u.protocol);  // "https:"
console.log(u.hostname);  // "docs.example.test"
console.log(u.origin);    // "https://docs.example.test"
console.log(u.pathname);  // "/guide"
console.log(u.search);    // "?lang=vi"
```

It separates `scheme`, `host`, `port`, `path`, `query`, and `fragment` according to real URL rules instead of handwritten regexes.

### Absolute vs. Relative URLs

```javascript
const absolute = new URL("https://docs.example.test/guide");
const relative = new URL("/account", "https://app.example.test");
const protocolRelative = new URL(
  "//outside.example.test/path",
  "https://app.example.test"
);
```

Results:

- `absolute` has an explicit scheme/host.
- `relative` uses the base and can become a same-origin URL.
- `protocolRelative` inherits the scheme from the base yet **chooses a different host**.

Therefore, never assume every string "starting with `/`" is an internal path. A string starting with `//` is a **network-path reference** that can point to a different host.

### First Rule: Define the Base Intentionally

`new URL(raw, base)` is helpful when allowing relative URLs, yet **does not automatically enforce same-origin**. You must check `origin` after parsing.

If the feature only allows absolute URLs, **do not pass a base**, requiring the parser to accept only URLs with a valid scheme.

## 8. JS Example: HTTP(S) Same-Origin Only

This utility is for **same-origin navigation**:

```javascript
function parseSameOriginWebUrl(raw, currentOrigin) {
  if (typeof raw !== "string" || raw.length < 1 || raw.length > 2048) {
    throw new TypeError("Invalid URL");
  }
  if (raw !== raw.trim() || /[\u0000-\u001F\u007F]/.test(raw)) {
    throw new TypeError("Invalid boundary whitespace or control characters");
  }

  const base = new URL(currentOrigin);
  if (!["http:", "https:"].includes(base.protocol)) {
    throw new TypeError("Base origin is not HTTP(S)");
  }

  let u;
  try {
    u = new URL(raw, base.origin);
  } catch {
    throw new TypeError("Unable to parse URL");
  }

  if (!["http:", "https:"].includes(u.protocol)) {
    throw new TypeError("Scheme not allowed");
  }
  if (u.origin !== base.origin) {
    throw new TypeError("Only same-origin allowed");
  }
  if (u.username || u.password) {
    throw new TypeError("URL must not contain credentials");
  }
  return u;
}

function setAccountLink(anchor, raw) {
  const url = parseSameOriginWebUrl(raw, window.location.origin);
  anchor.href = url.href;
  anchor.textContent = "View account";
}
```

Advantages:

1. Input must be a string within length bounds.
2. Rejects leading/trailing whitespace and control characters to avoid ambiguous interpretations.
3. The parser handles URL parsing and canonicalization.
4. `protocol` is strictly HTTP(S); `javascript:`, `data:`, `file:` are rejected.
5. `origin` must match exactly, covering scheme, host, and effective port.
6. Userinfo is rejected.
7. Assigns the **validated `url.href`**, not the raw string.

**Limitation:** This function permits **any path on the same origin**. If an API only permits `/account` or `/docs`, you also need a **route allowlist/resource-ID mapping**. Never rely on a simple path-prefix check to authorize file or object access, because backend routing, percent encoding, and path normalization can differ. Authorization must remain on the server.

### Same Host Does Not Mean Same Origin

`https://app.example.test` and `http://app.example.test` share a hostname yet have **different origins**. Likewise, a different port produces a different origin. `origin` is the right comparison for same-origin policies; comparing `hostname` alone is insufficient.

## 9. JS Example: HTTPS Allowlist to Approved Hosts

If a feature only permits documentation links from a few hosts, define an allowlist:

```javascript
const ALLOWED_DOC_HOSTS = new Set([
  "docs.example.test",
  "help.example.test"
]);

function parseApprovedDocsLink(raw) {
  if (typeof raw !== "string" || !raw ||
      raw.length > 2048 || raw !== raw.trim() ||
      /[\u0000-\u001F\u007F]/.test(raw)) {
    throw new TypeError("Invalid URL");
  }

  let u;
  try {
    u = new URL(raw); // Require absolute URL.
  } catch {
    throw new TypeError("Invalid absolute URL");
  }

  if (u.protocol !== "https:") {
    throw new TypeError("Only HTTPS accepted");
  }
  if (!ALLOWED_DOC_HOSTS.has(u.hostname)) {
    throw new TypeError("Host not approved");
  }
  if (u.username || u.password || u.port !== "") {
    throw new TypeError("Invalid credentials or port");
  }
  return u;
}

function setApprovedDocLink(anchor, raw) {
  const u = parseApprovedDocsLink(raw);
  anchor.href = u.href;
  anchor.target = "_blank";
  anchor.rel = "noopener noreferrer";
  anchor.textContent = "Open documentation";
}
```

The example requires **HTTPS on the default port**; in WHATWG `URL`, default port 443 is typically canonicalized to `u.port === ""`. If a deployment allows other ports, explicitly list permitted ports rather than checking `hostname` alone.

### Exact Hostname vs. Suffix Matching

`docs.example.test.attacker.test` is not in the set above. If the business allows **certain subdomains**, define a clear domain boundary—such as exact hosts or a **dot-separated** suffix rule for domains under the organization's governance.

Do not allow arbitrary subdomains if other users can register subdomains or host scripts on them. **A host allowlist is meaningful when the trust boundary of those hosts aligns with application privileges.**

## 10. `mailto:` and `tel:` — Allow Only for Specific Features

A "Contact support" button may use `mailto:`; a "Call" button may use `tel:`. Yet they should not be opened across **all** `link` fields under a broad, purpose-blind allowlist.

Example **preferring constructing the URI from validated data**, rather than accepting raw `mailto:...`:

```javascript
function setSupportEmailLink(anchor, email) {
  if (typeof email !== "string" ||
      email.length < 3 || email.length > 254 ||
      /[\r\n\u0000]/.test(email)) {
    throw new TypeError("Invalid email");
  }

  // Example accepts only a preconfigured mailbox.
  const APPROVED = new Set(["support@example.test"]);
  if (!APPROVED.has(email.toLowerCase())) {
    throw new TypeError("Email not approved");
  }

  anchor.href = "mailto:" + email;
  anchor.textContent = "Contact support";
}
```

When permitting arbitrary user email addresses, use a **proper email address validation library** and control parts that can become mailto headers/queries (`subject`, `body`, additional recipients). Checking merely for an `@` sign is insufficient for a complete email policy.

For phone numbers:

```javascript
function setSupportPhoneLink(anchor) {
  // Number defined by the application; do not accept raw URI from client.
  anchor.href = "tel:+84900000000";
  anchor.textContent = "Call support";
}
```

If business logic takes numbers from users, enforce phone formatting and dedicated `tel:` feature policies; do not implicitly accept custom schemes, `sms:`, or arbitrary characters.

## 11. `javascript:`, `data:`, and Active Content

### `javascript:`

In certain navigation contexts, browsers can interpret `javascript:` as a script expression. Therefore, it **does not belong in the allowlist** for links or redirects accepting untrusted data.

```javascript
// DISCOURAGED: accepting an arbitrary raw URL for a link.
link.href = userProvidedUrl;
```

Replacing with `link.textContent = userProvidedUrl` only addresses text display; if the raw URL is still assigned to `href`, a dedicated policy check is still required.

### `data:`

`data:` carries embedded content inside the URL. Target use, MIME type, browser restrictions, and context determine risk. Some media types have valid use cases, yet **arbitrary raw `data:` URLs should not be allowed in `href`, `iframe.src`, or CSS**.

If the application needs to display small system-generated images, prefer:

- Images from an approved CDN/asset server.
- Blobs generated by the app from MIME- and size-checked bytes.
- Dedicated policies for image type, size, and rendering; do not equate "data URL" with "safe image".

**Do not assert that every `data:` causes XSS**: browsers enforce varying origin mechanics and navigation restrictions. The defensive policy remains disallowing unneeded schemes.

## 12. `blob:` — Object URLs Require Origin and Lifecycle Management

`blob:` is typically created by `URL.createObjectURL` on a `Blob` or `MediaSource`. It is not a standard HTTP(S) web URL.

Example where the app creates a downloadable text file:

```javascript
const blob = new Blob(["Sample report"], {
  type: "text/plain;charset=utf-8"
});
const objectUrl = URL.createObjectURL(blob);

const a = document.createElement("a");
a.href = objectUrl;
a.download = "report.txt";
a.textContent = "Download report";

// Only use an objectUrl created by an approved flow.
document.querySelector("#downloads").append(a);

// When this URL is no longer needed:
// URL.revokeObjectURL(objectUrl);
```

Notes:

1. Do not accept raw `blob:` from requests as an arbitrary resource URL.
2. Do not infer a blob URL belongs to the right principal just by inspecting its prefix string.
3. Check data type, size, and purpose when creating a `Blob`.
4. Manage lifecycle: call `revokeObjectURL` when the resource is genuinely no longer needed, **never revoking before the user downloads it**.
5. When using blobs as HTML documents, iframes, or downloads, check MIME/filename/origin/sandbox and active content.
6. An app-created object URL can still contain unauthorized data if the backend returned the wrong data.

**Scheme policies should tie to how URLs are generated**, not merely the `blob:` string.

## 13. Internal Links: Route Builders Are Better Than Raw URL Validators

If a UI button only needs to open a report by ID, a better contract is:

```json
{
  "reportId": "report-481"
}
```

The application builds the link from the route:

```javascript
function makeReportHref(reportId) {
  if (typeof reportId !== "string" ||
      !/^report-[0-9]{1,8}$/.test(reportId)) {
    throw new TypeError("Invalid report ID");
  }

  // Interpolate path segment only after validating the ID.
  return "/reports/" + encodeURIComponent(reportId);
}

anchor.href = makeReportHref("report-481");
```

This eliminates the user's ability to choose a scheme, origin, or arbitrary host. Even so, the **API `GET /reports/:id`** must still check authorization on the resource.

**Do not use `encodeURIComponent` as a "scheme validator".** It encodes a URL component, not verifying where a full URI is allowed to go. When a resource ID is already available, a route builder has a much narrower option set and is far easier to review.

## 14. `img.src`, `video.src`, and Media URLs

Media URLs are typically inserted into the DOM with:

```javascript
image.src = userAvatarUrl;
video.src = mediaUrl;
```

Protection goals usually are:

- Load resources only from a **CDN / trusted origin**.
- Avoid generating requests to tracking or out-of-policy hosts.
- Avoid loading oversized files or inappropriate formats/file types.
- Avoid using media URLs as an access path to cross-tenant data.
- Avoid opening a browser document/iframe with the same URL without re-validating for that sink.

An `https:` URL is not guaranteed to be a valid image. **Scheme validation does not validate MIME/byte content**. When images are proxied through the server, backend SSRF/egress/size/content-type checks are also required.

### Selecting an Asset Key

```javascript
const AVATARS = new Map([
  ["guest", "/assets/avatars/guest.png"],
  ["support", "/assets/avatars/support.png"]
]);

function setAvatar(img, key) {
  if (!AVATARS.has(key)) {
    throw new TypeError("Avatar not approved");
  }
  img.src = AVATARS.get(key);
  img.alt = "Avatar";
}
```

Trusted server/client mapping often eliminates the need to validate free-form URLs.

### `srcset` and Multiple URLs in One Attribute

`srcset` is not a single URL, but a **list of candidate image sources with width/density descriptors**. Do not use:

```javascript
// UNSAFE if rawSrcset is client-constructed data.
img.srcset = rawSrcset;
```

If business logic needs responsive images, construct **each candidate** from approved asset URLs and assemble `srcset` in an application-owned structure. Do not naively split raw `srcset` by commas assuming each token is a URL, because media URL and data URL grammars can be complex.

## 15. `iframe.src`, `form.action`, and Sinks More Sensitive Than Links

### Iframe

`iframe.src` can load an external document into an embedded region. For user-supplied documents, evaluate:

- Which schemes and origins are permitted.
- Required `sandbox` permissions.
- `allow` policy for browser features.
- `postMessage` mechanisms and origin checks.
- Access to application cookies/sessions and resources.
- Cross-origin isolation where needed.

**A same-origin iframe is not inherently safer** if user-authored iframe content can run scripts. For untrusted HTML previews, use a separate origin and appropriate sandboxing rather than only checking HTTPS.

### Form Action

`form.action` or a submit button's `formaction` attribute decides where form data is submitted. Do not let clients pick the endpoint:

```javascript
// DISCOURAGED:
form.action = urlFromMessage;
```

If a form only submits a report, set `action` to a fixed route or map an operation key to an approved URL. **Scheme/origin validation does not replace CSRF protection, authorization, and sensitive-data handling policies.**

### Document/Base URL

If an attacker can inject `<base href=...>`, relative URL resolution can be altered. HTML sanitizers need an appropriate tag policy; CSP `base-uri` can restrict permitted base values.

When parsing navigation URLs, pass a **trusted base** like `window.location.origin` when same-origin is intended, rather than accidentally relying on `document.baseURI`, which markup could influence.

## 16. CSS `url()`: URLs Pass Through the CSS Parser Before Resource Loading

CSS uses `url()` in multiple places:

```css
.profile {
  background-image: url("/assets/profile.png");
}

@font-face {
  font-family: "AppFont";
  src: url("/assets/fonts/app.woff2") format("woff2");
}

.badge {
  mask-image: url("/assets/mask.svg");
}
```

Some features also use `@import` or other CSS properties with resource references. Therefore, if CSS is built from arbitrary input:

```javascript
// DISCOURAGED if rawUrl can contain CSS syntax.
el.style.cssText = "background-image: url(" + rawUrl + ")";
```

the issue is not solely the URL scheme: **the raw value is also being fed into CSS grammar**. Checking only that the string starts with `https` does not address quoting/delimiters and other CSS constructs.

**Do not describe CSS `url(javascript:...)` as a universal JS execution vector in modern browsers.** The practical focus is out-of-policy resource loading, CSS injection, contextual data leaks, UI impact, and browser/legacy-specific paths. HTML/JS sinks must still be protected separately.

## 17. Choosing Classes or Asset Maps Instead of Raw CSS URLs

If the UI only has a few themes or backgrounds:

```javascript
const CLASS_BY_THEME = new Map([
  ["default", "theme-default"],
  ["sea", "theme-sea"],
  ["dark", "theme-dark"]
]);

function applyTheme(element, theme) {
  const allowedClass = CLASS_BY_THEME.get(theme);
  if (!allowedClass) throw new TypeError("Invalid theme");
  element.className = allowedClass;
}
```

Developer-defined stylesheet:

```css
.theme-default { background-image: url("/assets/bg/default.png"); }
.theme-sea { background-image: url("/assets/bg/sea.png"); }
.theme-dark { background-image: url("/assets/bg/dark.png"); }
```

If picking an image asset from a large set, map `assetId` to a backend-managed URL and assign the **CSSOM property** via an app-constructed structure, without accepting raw `cssText` or stylesheets. Prefer **CSS classes** for simple cases.

### `CSS.escape` Is Not URL Validation

`CSS.escape` helps escape an identifier used in a CSS selector, such as an ID containing special characters. It is **not meant to validate URL schemes/hosts**, and cannot replace CSS sanitizers or URL parsers.

Similarly, `encodeURIComponent` encodes a URL component, whereas HTML escaping handles characters in markup. **Do not swap techniques across contexts.**

## 18. CSS `@import`, Fonts, SVG, and External Resources

A stylesheet can reference other resources:

```css
@import url("https://styles.example.test/base.css");

@font-face {
  font-family: "Body";
  src: url("https://fonts.example.test/body.woff2");
}
```

When users control raw CSS or these resource URLs, consider:

- To which origins will the browser send requests?
- Can imported CSS content in turn reference further URLs?
- Are appropriate CSP `style-src`, `font-src`, `img-src`, and network policies in place?
- Do resources depend on credentials/cookies or referrer?
- Is there risk of tracking, leaking data via URLs/queries, or deceptively altering the UI?
- Is SVG used as an image or as a document? The two contexts have different capabilities and restrictions.
- Are CSS URLs allowed to point to CSS source on external hosts? If so, who can modify content on those hosts?

**CSP is a complementary defense layer**; it does not verify whether a URL matches the intended business resource. An asset URL still needs a feature-specific allowlist or mapping from an asset ID.

If the application only lets users change a background image, do not grant them `@import` over entire stylesheets. Separate **data choices** from **interpreted CSS syntax**.

## 19. HTML URL Attributes, SVG Links, and DOM Sinks

URL-bearing attributes go beyond `a`'s `href`:

```html
<a href="...">Open</a>
<img src="..." alt="...">
<iframe src="..."></iframe>
<form action="..."></form>
<video poster="..."></video>
<source srcset="...">
```

SVG can also contain linking or resource-referencing attributes like `href` in elements with distinct semantics. When sanitizing rich HTML/SVG:

1. Do not allow arbitrary attributes merely because their values look like URLs.
2. Define policies by **tag + attribute + URL type**.
3. Do not enable SVG/MathML by default if the feature only needs basic HTML.
4. Check URL schemes and namespaces appropriately.
5. Do not add raw attributes after sanitization.
6. Test parser/mutation behavior on target browsers.

An HTML sanitizer can eliminate many dangerous URLs, yet **business-specific host allowlists** and navigation permissions still must be explicitly managed.

## 20. Redirects: URL Scheme Validation Differs from Open Redirect Prevention

HTTP redirects typically return a `Location` header with a URL or relative reference.

Anti-pattern:

```javascript
// Server pseudocode: DISCOURAGED to redirect raw next from client.
const next = request.query.next;
response.redirect(next);
```

Even if you allow only `https:`, a user can pick a host outside the organization. They can abuse the application's legitimate domain as a bounce point to a spoofed page.

### Preferred Approach: Redirect by Route Key

```javascript
const REDIRECTS = new Map([
  ["dashboard", "/dashboard"],
  ["reports", "/reports"],
  ["profile", "/account/profile"]
]);

function approvedRedirectDestination(key) {
  const path = REDIRECTS.get(key);
  if (!path) throw new TypeError("Redirect destination not allowed");
  return path;
}
```

The server returns only a fixed relative path. If dynamic redirect URLs are unavoidable, a parser and a policy enforcing **same-origin or approved external origins** are required—not merely checking the scheme.

**A server-generated redirect still does not replace authorization.** A same-origin `/reports/secret` path does not imply the caller is authorized to view the resource there.

## 21. Server-Side URL Fetch and SSRF: Scheme Validation Is Only Step One

When the backend fetches a client-supplied URL to generate previews, import CSVs, download images, or convert documents to PDF, the primary risk is not only XSS. **Server-Side Request Forgery (SSRF)** can cause the process to send requests to unauthorized addresses or services.

Anti-pattern example:

```javascript
// UNSAFE if proxy endpoint allows arbitrary raw URLs.
const raw = req.body.url;
const response = await fetch(raw);
```

Enforcing `url.protocol === "https:"` is still insufficient: the hostname may be an internal service, DNS may resolve to a disallowed address, or the server may follow a redirect to another address.

**A complete SSRF policy must govern:**

1. **Scheme:** usually `https:` only, or `http:` when business requirements explicitly justify it.
2. **Business destination:** approved hostname/origin or mapping a resource ID to a fixed endpoint.
3. **Port:** only required ports.
4. **Credentials:** do not accept arbitrary userinfo or send internal credentials to untrusted hosts.
5. **DNS/IP:** validate post-resolution addresses and handle DNS rebinding; block loopback, link-local, metadata, private networks, and disallowed ranges without explicit authorization.
6. **Redirects:** revalidate every redirect target or disable automatic following.
7. **Egress network policy:** restrict which networks the process can connect to.
8. **Response:** timeout, body size, content type, connection count, decompression ratio, quotas.
9. **Proxy/cookies/headers:** never forward server tokens/cookies/`Authorization` to user-selected destinations.
10. **Logging:** do not expose URLs containing secrets/tokens or internal topology.

**A host allowlist is necessary yet not an absolute guarantee if DNS, proxies, redirects, or HTTP client layers behave uncontrollably.** Enforce policy at the connection/network layer matching the threat model, not only in string expressions.

## 22. Node.js Example: Allowlisted Endpoint Selection, No Raw URLs

An API that only needs to fetch a partner's resource should accept a **resource ID**:

```json
{
  "partner": "catalogA",
  "resourceId": "item-482"
}
```

The server builds the URL from trusted configuration:

```javascript
const ENDPOINTS = new Map([
  ["catalogA", "https://api.partner.example.test/v1/items/"]
]);

function buildPartnerUrl(partner, resourceId) {
  if (typeof partner !== "string" || !ENDPOINTS.has(partner)) {
    throw new TypeError("Unsupported partner");
  }
  if (typeof resourceId !== "string" ||
      !/^item-[0-9]{1,8}$/.test(resourceId)) {
    throw new TypeError("Invalid resource ID");
  }

  const base = ENDPOINTS.get(partner);
  // Server owns both host and path structure.
  return new URL(encodeURIComponent(resourceId), base);
}

async function fetchApprovedPartnerItem(partner, resourceId) {
  const url = buildPartnerUrl(partner, resourceId);
  const response = await fetch(url, {
    method: "GET",
    redirect: "error",
    signal: AbortSignal.timeout(3000)
  });

  if (!response.ok) {
    throw new Error("Partner request failed");
  }

  return response;
}
```

This example illustrates **eliminating raw URL input entirely** and refusing to follow redirects automatically. It is **not yet a complete SSRF-hardened HTTP client**: real deployments also need total response byte caps, content-type validation, concurrency/egress limits, DNS/IP/proxy controls, credential handling, and stream-reading cutoffs. The principal's access to `partner`/`resourceId` must also be checked at the API.

**Do not check a hostname before connecting and assume the post-DNS-resolution address remains safe.** For strong SSRF defense, the network/HTTP connector layer must govern the actual connection destination, including redirects and DNS changes.

## 23. Multi-Step Redirects: Validate Every Hop or Block Redirects

An initial request may hit an allowed URL yet receive an HTTP redirect:

```text
https://api.partner.example.test/start
        |
        | HTTP 302 Location: ...
        v
https://another.example.test/next
        |
        | HTTP 302 Location: ...
        v
[Final destination]
```

If the client follows redirects automatically, a policy checking only the initial URL cannot prove the **final destination** is permitted.

Two strategies:

### Do Not Follow Redirects

When business logic does not require redirects, configure the HTTP client **not to follow automatically** and treat 3xx as a classified response. This is usually the simplest and most auditable approach.

### Controlled Following

If following is necessary:

1. Cap the hop count.
2. Parse `Location` with the current URL as base.
3. Reapply scheme/host/port/credential policies at **every destination**.
4. Check DNS/IP and egress for **every connection**.
5. Strip/restrict `Authorization` and sensitive headers on cross-origin hops per policy.
6. Review HTTP methods and handle 301/302/303/307/308 properly to avoid forwarding write bodies to unintended targets.
7. Block loops and excessive redirect counts.
8. Enforce time/resource budgets across the **entire chain**, not unlimited per hop.

**An allowed URL at the first hop does not authorize subsequent hops.** This is a critical boundary when the backend fetches external resources.

## 24. DNS Rebinding, IP Addresses, and Limits of Hostname Validation

A hostname may pass parser validation yet DNS returns a disallowed address, such as loopback, link-local, private networks, or metadata services.

Ranges to evaluate per system:

- Loopback and host-local addresses.
- Link-local addresses, including addresses used by metadata services in certain environments.
- Corporate, container, VPC, or cluster private networks.
- IPv4, IPv6, and alternative address representations.
- DNS names returning multiple A/AAAA records.
- Changes in DNS results between **check time** and **connect time**.
- Proxies, service discovery, and NAT altering the actual destination.

Do not write a custom regex to "block internal IPs" and trust it to solve SSRF. Notably, HTTP clients and URL parsers may interpret IP addresses under differing rules.

### Better Model for Sensitive Services

- Do not accept arbitrary URLs when the feature needs only specific partner endpoints.
- Enforce egress firewall/network policies allowing connections only to approved destinations.
- Use resolvers/connectors ensuring the address actually connected still lies in the permitted set.
- Never trust user-supplied proxy settings/headers.
- Never send service credentials to user-selected URLs.
- Monitor and test in cloud/VPC environments matching production.

**Scheme validation is one layer of SSRF protection, not a synonym for SSRF protection.**

## 25. Canonicalization: Validate the Parsed URL, Do Not Compare Raw Strings

URLs can vary in representation:

```text
HTTPS://DOCS.EXAMPLE.TEST/guide
https://docs.example.test:443/guide
https://docs.example.test/guide
https://user@docs.example.test/guide
https://docs.example.test.evil.test/guide
https://docs.example.test@evil.test/guide
//evil.test/path
/relative/path
```

On WHATWG-compatible parsers, schemes/hostnames are canonicalized per specific rules; default ports may be stripped from canonical output. However, some RFC 3986 libraries have different semantics.

**Cases to recognize:**

| String or form | Key question |
| --- | --- |
| Mixed-case scheme/host | How does the parser normalize them? |
| Port `:443` in HTTPS | Is it canonicalized to the default port? |
| `user@host` | Is userinfo permitted? |
| `trusted@evil` | What is the actual host after `@`? |
| `trusted.evil` | Is it actually the trusted host? |
| `//host/path` | Is it a reference selecting a new host? |
| Backslashes in URL | Do browser/parser normalize them to separators? |
| Unicode/IDN hosts | Do Punycode and display names differ? |
| IPv6 literals | Are host/port/address handled properly? |
| Encoded slashes/dots | Does backend routing decode differently? |

**Approach:** parse with the API used at the final sink, apply the allowlist to post-parse fields, and use the approved canonical output. When URLs cross multiple parsers, understand discrepancies and **avoid accepting ambiguous representations**.

## 26. Userinfo and `@`: The Host Is Not at the Prefix

In the URL:

```text
https://someone@example.test/path
```

`someone` is the **username**, while `example.test` is the host. A string:

```text
https://docs.example.test@evil.test/path
```

does not point to host `docs.example.test`.

Therefore:

```javascript
// UNSAFE: string matching before parsing.
const ok = raw.startsWith("https://docs.example.test");
```

Correct approach for a specific documentation host:

```javascript
const url = new URL(raw);
if (
  url.protocol !== "https:" ||
  url.hostname !== "docs.example.test" ||
  url.username !== "" ||
  url.password !== ""
) {
  throw new TypeError("URL not approved");
}
```

Even when the final host is trusted, many features have no need for **userinfo in URLs**. Rejecting `username`/`password` prevents ambiguity and credential leakage.

Nevertheless, a parsed URL is only part of the picture. **Resource access permissions**, redirects, HTTPS certificates, DNS/egress, and response content still require dedicated policies.

## 27. Encoded Paths, Queries, and Fragments: Do Not Replace Authorization with Prefixes

A URL can contain encoded characters in the path or query:

```text
https://app.example.test/reports/item-1
https://app.example.test/reports/%2e%2e/private
https://app.example.test/route?next=%2Faccount
https://app.example.test/page#section-1
```

Do not conclude a URL is authorized to access a resource simply because:

```javascript
url.pathname.startsWith("/reports/")
```

This checks only a **path string from the current URL parser**, without guaranteeing that the backend router, reverse proxy, filesystem, or middleware handle percent encoding and path traversal identically.

A better model:

- The API accepts a **resource ID**, and the server maps the ID to the authorized route/resource.
- If a path allowlist is needed, verify how the **final parser and backend router** handle canonicalization.
- Do not decode repeatedly or "decode until unchanged" and treat the result as a trusted path.
- For queries, validate each field with `URLSearchParams`/typed schemas; do not build expressions/queries/HTML from raw queries.
- Fragments are mainly processed in the browser; if frontend code reads a fragment and passes it to an HTML sink, treat it as untrusted input.
- Never treat same-origin as sufficient: **authorization** still governs viewing/modifying every resource.

**Path validation and scheme validation are two separate checks.** Same origin does not mean every route and object within that origin is authorized.

## 28. URL Parser Differences Across Browsers, Python, Java, and Go

Libraries follow different standards or parser models:

- **Browser/Node WHATWG URL**: follows canonicalization rules for "special schemes" like HTTP(S).
- **Python `urllib.parse`**: splits URL components yet does not certify trustworthiness or match all WHATWG behavior.
- **Java `java.net.URI`**: URI parser with its own rules; `URI` is not automatically equivalent to `URL` or browser navigation parsers.
- **Go `net/url`**: URI parsing per Go's standard library; does not guarantee identical normalization to browsers across all inputs.
- **Reverse proxies / HTTP clients**: may normalize paths/headers and follow redirects per their own policies.

If a system flows:

```text
Client URL parser → API gateway → Java backend → HTTP client → proxy
```

then **a single URL may be interpreted multiple times**. Do not assume a frontend regex guarantees the backend understands the same meaning.

Design guidance:

1. Avoid passing raw arbitrary URLs across multiple layers whenever possible.
2. Pass only resource IDs or endpoint keys across APIs.
3. Enforce allowlists at the **final sink itself**.
4. Reject ambiguous URLs with backslashes, control chars, or unneeded representations.
5. Run cross-parser tests on URL forms the system genuinely accepts.
6. Enforce egress/authorization at the backend, never delegating responsibility to client-side JavaScript.

## 29. Python: `urllib.parse` + Narrow Scheme/Authority Allowlist

The following Python example is for **creating HTTPS documentation links** to a fixed host. It is **not for protecting arbitrary server-side fetches**.

```python
from urllib.parse import urlsplit, urlunsplit

APPROVED_HOST = "docs.example.test"

def approved_docs_url(raw: object) -> str:
    if not isinstance(raw, str) or not 1 <= len(raw) <= 2048:
        raise ValueError("Invalid URL")
    if raw != raw.strip() or any(
        ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw
    ):
        raise ValueError("Invalid URL characters")

    try:
        parts = urlsplit(raw)
        # Exact netloc match rules out unexpected userinfo/port.
        if parts.scheme.lower() != "https":
            raise ValueError("Scheme not allowed")
        if parts.netloc.lower() != APPROVED_HOST:
            raise ValueError("Authority not allowed")
        if parts.username is not None or parts.password is not None:
            raise ValueError("URL must not contain credentials")
        if parts.hostname != APPROVED_HOST or parts.port is not None:
            raise ValueError("Invalid host/port")
    except ValueError:
        raise ValueError("URL not allowed") from None

    # Output uses the fixed authority instead of raw netloc.
    return urlunsplit((
        "https",
        APPROVED_HOST,
        parts.path or "/",
        parts.query,
        parts.fragment,
    ))
```

**Benefits:** Accepts only absolute URLs with the HTTPS scheme and **exact authority** `docs.example.test`, with no arbitrary userinfo or ports.

**Limitations to understand:**

- `urllib.parse` is a component parser; it does not perform security validation or guarantee browser parity.
- The example permits any path/query/fragment on the approved host; controlling specific resources requires route/resource mapping.
- A path with percent encoding or non-ASCII characters may undergo further processing by HTTP clients/browsers; test when passing to another sink.
- When the server **fetches** a URL, DNS/IP, redirects, egress, response-size, timeout, and credential policies are still mandatory.

For an API that only selects documents by ID, a narrower design builds the URL from a fixed host and path template rather than accepting and validating raw URLs.

## 30. Java: Using `URI` with Scheme and Authority Checks

Java example for **absolute HTTPS links to a single host**:

```java
import java.net.URI;
import java.net.URISyntaxException;

public final class ApprovedLinks {
    public static URI docsLink(String raw) {
        if (raw == null || raw.isEmpty() || raw.length() > 2048) {
            throw new IllegalArgumentException("Invalid URL");
        }

        for (int i = 0; i < raw.length(); i++) {
            char ch = raw.charAt(i);
            if (Character.isISOControl(ch)) {
                throw new IllegalArgumentException("Control character");
            }
        }
        if (!raw.equals(raw.trim())) {
            throw new IllegalArgumentException("Boundary whitespace");
        }

        try {
            URI uri = new URI(raw).parseServerAuthority();
            if (!"https".equalsIgnoreCase(uri.getScheme()) ||
                !"docs.example.test".equalsIgnoreCase(uri.getHost()) ||
                uri.getRawUserInfo() != null ||
                uri.getPort() != -1 ||
                uri.isOpaque()) {
                throw new IllegalArgumentException("URL outside policy");
            }

            return uri;
        } catch (URISyntaxException e) {
            throw new IllegalArgumentException("Invalid URL syntax", e);
        }
    }
}
```

**Limitations:** `URI` does not verify that the network destination is safe, nor does it prevent redirects or SSRF. The example also rejects explicit `:443` via `getPort() != -1`; this is an intentionally strict policy to minimize allowed representations, not a universal requirement.

Depending on the flow, Java HTTP clients/proxies may treat URLs differently from browsers. **Do not pass raw input across multiple parsers assuming a single check suffices**.

## 31. Go: `net/url` and a Narrow Allowlist

Go provides package `net/url` for URI parsing:

```go
package links

import (
    "errors"
    "net/url"
    "strings"
)

func ApprovedDocsLink(raw string) (string, error) {
    if len(raw) == 0 || len(raw) > 2048 ||
        strings.TrimSpace(raw) != raw {
        return "", errors.New("url invalid")
    }

    for _, ch := range raw {
        if ch < 0x20 || ch == 0x7F {
            return "", errors.New("url invalid")
        }
    }

    u, err := url.Parse(raw)
    if err != nil {
        return "", errors.New("url invalid")
    }

    if !strings.EqualFold(u.Scheme, "https") ||
        !strings.EqualFold(u.Hostname(), "docs.example.test") ||
        u.User != nil || u.Opaque != "" ||
        u.Port() != "" {
        return "", errors.New("url outside policy")
    }

    return u.String(), nil
}
```

This Go snippet illustrates **link validation**, not a complete SSRF defense. If requests go to an HTTP client, add network policy, redirect checks, and actual resolution checks. If only internal resources are needed, accept a **resource ID** and build the URL on the server.

Go `net/url` is not a full drop-in replacement for the browser WHATWG URL parser. Test interactions across frontend, API gateway, and backend whenever URLs traverse multiple runtimes.

## 32. URL Schemes and HTML Sanitizers

Rich-text content may contain:

```html
<p>Read the documentation <a href="https://docs.example.test/guide">here</a>.</p>
```

A good **HTML sanitizer** decides which tags and attributes are allowed. When permitting `href` or `src`, a URL scheme policy is also needed.

Example with **browser** DOMPurify, restricting tags/attributes:

```javascript
import DOMPurify from "dompurify";

function sanitizeRichText(html) {
  if (typeof html !== "string" || html.length > 20000) {
    throw new TypeError("Invalid HTML");
  }

  return DOMPurify.sanitize(html, {
    ALLOWED_TAGS: ["p", "br", "strong", "em", "a"],
    ALLOWED_ATTR: ["href", "title"],
    RETURN_DOM_FRAGMENT: true
  });
}

function renderRichText(target, html) {
  const fragment = sanitizeRichText(html);

  for (const link of fragment.querySelectorAll("a[href]")) {
    try {
      const raw = link.getAttribute("href");
      const u = parseApprovedDocsLink(raw);
      link.href = u.href;
      link.rel = "noopener noreferrer";
    } catch {
      link.removeAttribute("href");
    }
  }

  target.replaceChildren(fragment);
}
```

In this example, `parseApprovedDocsLink` is the JS function from section 9 (available in the module if used). Invoke the URL policy **before inserting the fragment into the DOM**. Real applications may allow same-origin links or `mailto:`; each type requires its own handler.

**An HTML sanitizer does not automatically know which hosts belong to your business.** Scheme validation likewise does not replace an HTML sanitizer, because HTML strings can still contain event attributes, SVGs, or syntax unrelated to URLs.

When sanitizing server-side, inspect the DOM/parser library in use; browser and server versions do not necessarily share identical security behavior.

## 33. CSS Sanitization and URL Schemes: Two Independent Layers

Suppose an application allows customizable CSS themes. Blocking `javascript:` inside a CSS string does not ensure arbitrary CSS declarations are safe:

```css
/* CSS source can affect presentation or load resources. */
.banner {
  background-image: url("https://outside.example.test/track");
}
```

Risks here can include browser requests to out-of-policy hosts, using CSS to alter the UI, or CSS-based data leakage per the threat model. **Do not automatically treat every CSS `url()` as JavaScript execution**.

Measures:

- **Best:** users select a theme enum/class or asset ID, and the application owns all CSS source.
- **If custom CSS must be allowed:** use a parser and **property/value allowlist**, restricting `url()`/`@import`, size, selector scope, and resources.
- Apply dedicated scheme/origin/host policies for permitted resource URLs.
- CSP `style-src`, `img-src`, and `font-src` provide defense in depth, not a replacement for allowlists.
- Do not use CSS escaping or `CSS.escape` as a substitute for URI scheme validation.
- Do not "sanitize CSS" and then concatenate raw user CSS afterward.

### Style Properties from Typed Data

```javascript
const BANNER_COLORS = new Map([
  ["blue", "#2563eb"],
  ["orange", "#ea580c"],
  ["gray", "#6b7280"]
]);

function setBannerColor(el, key) {
  const color = BANNER_COLORS.get(key);
  if (!color) throw new TypeError("Invalid color");
  el.style.backgroundColor = color;
}
```

There is no need to let users pick `url()` or entire CSS strings in this example.

## 34. CSP, HSTS, and Trusted Types: Do Not Replace URL Policies

**Content Security Policy (CSP)** helps restrict resource origins and script behavior in browsers, for example:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; img-src 'self' https://cdn.example.test; font-src 'self'; connect-src 'self'
```

This is an **illustrative example** that must be tailored to real functionality and tested for browser support. CSP can mitigate the impact of unexpected URLs, yet it does not verify whether an `https:` link matches business intent.

- **`form-action`**: restricts form submission targets as supported by browser policy.
- **`img-src`, `font-src`, `style-src`**: govern respective resource origins.
- **`connect-src`**: restricts script-initiated connections such as fetch/WebSocket.
- **`base-uri`**: helps prevent unintended `<base>` elements from altering URL resolution.
- **`frame-src`**: limits which frames may be embedded.

**HSTS** instructs browsers to prefer HTTPS for configured hosts, but does not replace host/path allowlists or server-side SSRF controls. **Trusted Types** targets specific DOM injection sinks such as HTML/script-related sinks in supporting browsers; it is not a complete validator for every `href`, `src`, CSS URL, or server-side HTTP client.

**Never use CSP as an excuse to continue passing raw untrusted URLs to sinks.** Fix the boundary first, then apply CSP/HSTS/Trusted Types as additional layers.

## 35. Authorization, Private Data, and Signed URLs

A URL may point to sensitive resources: invoices, profiles, downloadable files, private images, or token-bearing links.

**An allowed URL scheme and host do not imply access is authorized.** Examples:

- A same-origin link pointing to another tenant's data.
- A signed URL with a token logged in analytics or sent via `Referer`.
- A private image served at an unexpiring public URL.
- A redirect forwarding a signed URL to an out-of-policy host.
- A CSS/font/image load sending requests with a sensitive referrer.

Principles:

1. Resource access must be **authorized on the server**.
2. If using signed URLs, set appropriate expiration, scope, and distribution channels.
3. Do not log full URLs containing tokens or sensitive query strings.
4. Review `Referrer-Policy` and query-string design.
5. Never expose another tenant's private URLs into the context/DOM.
6. When opening external links, consider `rel="noopener noreferrer"` and an appropriate `referrerpolicy`.
7. Do not reuse cached URLs across tenants/principals outside policy.

Likewise, a frontend may validate `https:` flawlessly while the backend supplies an unauthorized resource URL: that is an independent authorization bug.

## 36. Stored URLs and Second-Order Injection

A system may let a user enter a URL when saving settings, which a worker or frontend uses hours later:

```text
User enters URL in form
     ↓
Database stores string
     ↓
Background worker / email renderer / frontend reads it back
     ↓
URL used in href, CSS, redirect, or server fetch
     ↓
Browser/network interprets scheme and destination
```

At save time, the string may look harmless; risk emerges when it reaches a **privileged sink**. This is **second-order injection**.

Requirements:

- Store **URL type and purpose**, not merely a free-form string.
- Prefer storing `resourceId` or `partnerKey` instead of raw URLs.
- Re-validate at the **final sink**, because policies, origins, permissions, and DNS can change.
- Do not reuse a validator written for `a.href` to protect backend fetches.
- Migrate or reject saved URLs that no longer comply with policy after version upgrades.
- Never trust URLs from DBs, queues, CSVs, or documents simply because another system produced them.
- Enforce quotas and auditing on jobs making outbound requests.

## 37. AI Tools and URLs Suggested by External Content

An AI assistant may be asked to "preview a URL", "send a report via webhook", or "attach an image from a link in a document". External content can contain URLs or instructions attempting to alter a tool's target.

Do not create an unprivileged, unrestricted catch-all tool:

```json
{
  "tool": "fetch_any_url",
  "arguments": {
    "url": "arbitrary input",
    "headers": {"Authorization": "arbitrary"},
    "followRedirects": true
  }
}
```

For business logic needing only partner integrations, design:

```json
{
  "tool": "fetch_partner_resource",
  "arguments": {
    "partnerKey": "catalogA",
    "resourceId": "item-482"
  }
}
```

The server checks keys, resources, and permissions, then constructs the URL and configures the HTTP client and egress itself. Text from emails, documents, or model outputs **must not be permitted to alter schemes, credentials, hosts, redirect policies, or HTTP headers**.

**Prompt injection and URL injection are two separate boundaries.** Tool schemas and authorization must operate independently of prompts; URL scheme and destination policies must operate independently of model-stated intent.

## 38. URL Scheme Validation Test Matrix

| Input/scenario | Sink/policy | Expected result |
| --- | --- | --- |
| `https://docs.example.test/guide` | External docs link | Accepted |
| `HTTPS://DOCS.EXAMPLE.TEST/guide` | WHATWG parser | Canonicalized then checked against policy |
| `https://docs.example.test:443/guide` | Default HTTPS port | Decided per canonical URL/policy |
| `http://docs.example.test/guide` | HTTPS-only | Rejected |
| `javascript:...` | Link/navigation | Rejected |
| `data:text/html,...` | Link/frame | Rejected under typical policy |
| `blob:...` from request | Link/frame | Rejected; if needed, only app-generated object URLs |
| `file:///...` | Browser/backend | Rejected |
| `ftp://...` | Web link | Rejected unless FTP feature exists |
| `mailto:support@example.test` | Email-only sink | Accepted only via email policy |
| `tel:+...` | Phone-only sink | Accepted only via phone policy |
| `//evil.test/path` | Same-origin relative | Rejected due to different origin |
| `/account` | Same-origin relative | Accepted if route is permitted |
| `https://app.example.test@evil.test` | Host allowlist | Rejected |
| `https://user@docs.example.test` | No-userinfo | Rejected |
| `https://docs.example.test.evil.test` | Exact hostname | Rejected |
| `https://other.test` | Host allowlist | Rejected |
| URL with leading/trailing whitespace | Input policy | Rejected |
| URL with control chars | Input policy | Rejected |
| URL with backslash in authority | Cross-parser policy | Rejected or verified against final browser/parser |
| Unicode/IDN host | Host canonicalization | Compared per approved rules |
| Private or loopback IPv4/IPv6 | Server fetch | Blocked outside egress policy |
| DNS changes between check and connect | SSRF hardening | Connected target must still match policy |
| Allowed URL redirects to external host | Redirect policy | Blocked or hop-revalidated |
| Allowed URL redirects to internal IP | SSRF | Connection blocked |
| CSS `url(...)` with external host | CSS resource | Accept only approved assets |
| User-submitted raw `@import` | CSS injection | Disallowed/stripped |
| Multi-candidate `srcset` | Image URL policy | Validate each candidate per grammar |
| Arbitrary `form.action` | Form action | Fixed route/action |
| Saved URL in DB | Second-order | Re-validated on use |
| Cross-tenant signed URL | Authorization | Not issued or accessible |
| Unusual AI-suggested URL | Tool policy | Cannot alter target/behavior |

Tests must run in the **right context**. A test on `a.href` does not prove a server fetch of the same URL is safe against SSRF.

## 39. JS Unit Tests: Accept Only the Right Protocol and Origin

Given `parseSameOriginWebUrl` and `parseApprovedDocsLink`:

```javascript
import { describe, it, expect } from "vitest";

describe("same-origin URL policy", () => {
  const origin = "https://app.example.test";

  it("allows relative path on the same origin", () => {
    const u = parseSameOriginWebUrl("/account", origin);
    expect(u.href).toBe("https://app.example.test/account");
  });

  it("allows absolute URL on the same origin", () => {
    const u = parseSameOriginWebUrl(
      "https://app.example.test/reports", origin
    );
    expect(u.origin).toBe(origin);
  });

  it.each([
    "javascript:alert(1)",
    "data:text/html,hello",
    "file:///etc/example",
    "//evil.test/path",
    "https://app.example.test.evil.test/",
    "https://user@app.example.test/",
    "http://app.example.test/",
    " https://app.example.test/",
    "https://app.example.test/\nnext"
  ])("rejects out-of-policy URL: %s", (candidate) => {
    expect(() => parseSameOriginWebUrl(candidate, origin)).toThrow();
  });
});

describe("approved docs URL policy", () => {
  it("allows exact HTTPS host", () => {
    expect(
      parseApprovedDocsLink("https://docs.example.test/guide").hostname
    ).toBe("docs.example.test");
  });

  it.each([
    "http://docs.example.test/guide",
    "https://docs.example.test.evil.test/",
    "https://docs.example.test@evil.test/",
    "https://other.test/",
    "https://user@docs.example.test/",
    "ftp://docs.example.test/",
    "/relative"
  ])("rejects non-allowlisted link: %s", (candidate) => {
    expect(() => parseApprovedDocsLink(candidate)).toThrow();
  });
});
```

These tests focus on **parser conditions and allowlists**. When unusual URL forms appear, add regression cases against real browsers/runtimes. If another sink permits custom ports, `mailto:`, or relative URLs, use a **dedicated test suite for that sink** rather than loosening the shared helper.

## 40. Python Tests and Redirect APIs

Example for `approved_docs_url` from section 29:

```python
import pytest

@pytest.mark.parametrize("url", [
    "http://docs.example.test/guide",
    "https://docs.example.test.evil.test/guide",
    "https://docs.example.test@evil.test/guide",
    "https://user@docs.example.test/guide",
    "javascript:example",
    "file:///etc/example",
    "//docs.example.test/guide",
    "/guide",
    " https://docs.example.test/guide",
    "https://docs.example.test:443/guide",
])
def test_disallowed_urls(url):
    with pytest.raises(ValueError):
        approved_docs_url(url)

def test_approved_docs_link():
    assert (
        approved_docs_url("https://docs.example.test/guide")
        == "https://docs.example.test/guide"
    )
```

In this Python example, explicit `:443` is rejected because the policy requires an exact `netloc`. The JS WHATWG function in section 9 may normalize the default port and accept it. **That is an intentional difference between the two illustrative policies**; when a URL traverses both frontend and backend, establish a **shared contract** (such as resource keys or backend-issued canonical forms) instead of assuming two parsers agree.

### Integration Tests for Redirects and SSRF

In an authorized test environment, set up a fake partner server and fake redirect endpoint:

1. Initial URL belongs to the host allowlist.
2. Server returns 302 to an unapproved host.
3. An HTTP client configured with `redirect: "error"` or a policy-enforcing redirect handler **never sends a request** to the external host.
4. Redirect loops exceeding the hop limit terminate.
5. Oversized or slow responses terminate per quota.
6. Logs never record raw credentials/secret URLs.
7. Egress policy blocks connections to unauthorized networks.

There is no need to hit real metadata services or real private hosts during testing. Use isolated local fixture servers/networks built specifically for tests.

## 41. Browser Testing with Playwright

A browser test confirms the **UI creates links strictly according to policy**:

```javascript
import { test, expect } from "@playwright/test";

test("documentation link points only to approved host", async ({ page }) => {
  await page.goto("/docs-demo");

  // Assumes UI has #linkInput input and #applyLink button.
  await page.locator("#linkInput").fill(
    "https://docs.example.test/guide"
  );
  await page.locator("#applyLink").click();

  await expect(page.locator("#documentLink")).toHaveAttribute(
    "href",
    "https://docs.example.test/guide"
  );
});

test("out-of-allowlist URL is not assigned to link", async ({ page }) => {
  await page.goto("/docs-demo");

  await page.locator("#linkInput").fill(
    "https://docs.example.test.evil.test/"
  );
  await page.locator("#applyLink").click();

  const href = await page.locator("#documentLink").getAttribute("href");
  expect(href).not.toBe(
    "https://docs.example.test.evil.test/"
  );
});
```

This is an **illustrative test**, assuming corresponding routes and selectors exist. You should also assert the UI displays an appropriate error and does not navigate away from the app. Tests never need to click unapproved hosts or access external websites.

For browser CSP, verify the actual `Content-Security-Policy` header and behavior in target browsers. Do not rely solely on mocked DOM tests to conclude CSP or URL navigation is properly enforced.

## 42. Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| "URL parser accepted it, so the URL is safe." | Valid syntax differs from permissions and destination policy. |
| "HTTPS alone stops XSS and SSRF." | Host/port/path/redirects/DNS/IP/permissions still require checks. |
| "Blocking `javascript:` via `includes` suffices." | Requires a parser, scheme allowlist, and sink-specific policy. |
| "A string starting with `/` is surely same-origin." | `//host` can designate a new host. |
| "A host starting with `docs.example.test` is trusted." | Can be a lookalike domain or userinfo. |
| "`https://trusted@evil` has a trusted host." | The actual host after `@` is `evil`. |
| "Calling `encodeURIComponent` validates the scheme." | It only encodes a single URL component. |
| "HTML escaping blocks `javascript:` in `href`." | URL scheme validation is a separate layer. |
| "`CSS.escape` fixes URLs in CSS." | `CSS.escape` is for selector identifiers. |
| "Every CSS `url()` with `javascript:` executes JS in modern browsers." | Behavior depends on engine/sink; do not overgeneralize. |
| "`data:` and `blob:` must always be banned in every app." | Valid use cases exist, but require dedicated policies and provenance. |
| "Same origin means equal access to every resource." | Object/tenant authorization remains mandatory. |
| "A host allowlist stops SSRF." | DNS/IP/egress/redirect/credential/response controls are also needed. |
| "Validating the first URL suffices for a redirect chain." | Every hop needs policy enforcement or redirects must be blocked. |
| "Frontend validated the URL, so backend doesn't need to." | Backend is an independent sink with different privileges/network access. |
| "Python/Java/Go parse URLs just like browsers." | Parsers and normalization differ. |
| "CSP makes raw URLs safe at any sink." | CSP is defense in depth, not an allowlist replacement. |
| "A URL from the DB is more trusted than one from a request." | Stored URLs can cause second-order injection. |
| "Signed URLs use HTTPS so they can be logged in full." | Queries can hold bearer tokens or private data. |
| "One HTML sanitizer covers all `href`, `src`, and CSS." | Tag, scheme, host, and business policies are still needed. |
| "One generic URL regex is enough." | URL parsing is complex; policy must be per-sink. |

## 43. Comprehensive Scenario: App Displaying Docs, Images, and Webhooks

A multi-tenant application has these features:

- Open product guides on a documentation host.
- Display avatars from a CDN.
- Let users choose a CSS theme.
- Export reports and download files via signed URLs.
- Connect webhooks to several partners.
- Create a "Go back" link after login.

### Safe Design by Feature

1. **Docs link:** HTTPS only to `docs.example.test` or `help.example.test`, no userinfo/non-default ports.
2. **Avatar:** Client sends an asset ID, backend returns a CDN URL from permission-checked metadata; frontend does not accept arbitrary image URLs.
3. **Theme:** Enum `default/sea/dark` maps to CSS classes; disallow raw `@import` or `url()`.
4. **Report download:** Server verifies report and tenant, issues short-lived signed URLs or streams files via an authorized API.
5. **Webhook:** If integrating fixed providers, use a partner key; if custom URLs are permitted, apply strong SSRF hardening including DNS/IP/redirects/egress.
6. **Post-login redirect:** Use route keys or same-origin policy, disallowing arbitrary HTTPS URLs.
7. **HTML rich text:** Sanitizer strips disallowed tags/attributes; all links undergo scheme and host verification per policy.
8. **Browser:** CSP/Trusted Types, referrer policy, and iframe sandboxes are configured as needed without replacing server checks.
9. **Jobs:** Workers re-validate saved URLs before using them.
10. **Testing:** Browser, frontend unit, backend URL policy, and network/redirect integration tests each have dedicated cases.

```mermaid
flowchart LR
    A[Request / saved URL / AI output] --> B[Typed schema + AuthZ]
    B --> C{What is the URL used for?}
    C -->|Docs link| D[HTTPS + host allowlist]
    C -->|Avatar| E[Asset ID → CDN URL]
    C -->|Theme| F[Enum → CSS class]
    C -->|Redirect| G[Route key / same-origin]
    C -->|Server fetch| H[Partner key / SSRF egress]
    D --> I[Validate before use]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J[Browser / HTTP client / audit]
```

**Never use a single generic `isSafeUrl` flag for all data types.** A documentation URL allowed to open in a browser may not be safe to fetch from a server; a CDN image is not a form action; a CSS theme should not contain raw stylesheet source.

## 44. URL Scheme Validation Review Checklist

- [ ] Identified whether URLs originate from requests, queries/hashes, `postMessage`, DBs, queues, CMS, APIs, webhooks, or AI tools?
- [ ] Identified the actual sink: `href`, `src`, `srcset`, CSS `url()`, iframe, form, browser navigation, HTTP redirect, or server fetch?
- [ ] Does every sink have a **dedicated scheme allowlist**, rather than merely blacklisting `javascript:`?
- [ ] If only a resource ID or route key is needed, can raw URL input be eliminated?
- [ ] Is the URL parsed using the standard API of the exact runtime that will consume it?
- [ ] Are type, length, leading/trailing whitespace, and control characters checked?
- [ ] Is the parsed scheme in the allowlist, distinguishing HTTP vs. HTTPS per policy?
- [ ] Are origin/hostname/port matched precisely rather than using `startsWith`?
- [ ] Is unneeded userinfo/credentials rejected?
- [ ] Are relative, scheme-relative, backslashes, IDN, IPv6, and canonicalization accounted for?
- [ ] Are parser differences understood across browsers, backends, proxies, and HTTP clients?
- [ ] Are paths/queries/fragments validated per business rules rather than using string prefixes for authorization?
- [ ] Is the approved canonical URL itself passed to the sink, avoiding checking one value and using another?
- [ ] Do `mailto:`/`tel:`/`data:`/`blob:` have feature-specific policies instead of blanket allowances?
- [ ] Do images, iframes, forms, and CSS have semantically tailored URL policies?
- [ ] Are `srcset` and stylesheet imports controlled as multi-URL constructs?
- [ ] Can CSS user customization be expressed as enums/classes or asset IDs?
- [ ] Does the rich HTML sanitizer enforce tag/attr/scheme policies plus host allowlists where needed?
- [ ] Is raw URL/HTML/CSS concatenation avoided after validation/sanitization?
- [ ] Does the browser enforce appropriate CSP and boundaries like iframe sandbox and referrer policy?
- [ ] Do HTTP redirects prevent open redirects via route keys and target verification?
- [ ] Do backend fetches enforce DNS/IP/egress/redirect/credential/response-size/timeout controls?
- [ ] Is every redirect hop revalidated or auto-following disabled?
- [ ] Are object/tenant data and signed URLs covered by authorization, scopes, TTLs, and log redaction?
- [ ] Are saved URLs from DBs/queues re-validated at time of use?
- [ ] Do AI tools prevent external prompts/content from choosing URLs, headers, or service privileges?
- [ ] Are there per-sink unit tests, browser and HTTP test-server integration tests, and regression tests when upgrading parsers?
- [ ] Do error responses, logs, and APM avoid leaking raw URLs containing tokens, credentials, or network topology?

## 45. Takeaways

**URL scheme validation** verifies **which kinds of URLs may be used at a specific sink**, by parsing the URL and applying allowlists to the scheme and necessary components such as **origin, hostname, port, credentials, path, and business destination**. Allowing `https:` alone does not protect every flow; `javascript:`, `data:`, `blob:`, `file:`, `mailto:`, and custom schemes must be handled according to **explicit purpose**.

For links and navigation, prefer **route/resource IDs** or a URL parser with a same-origin/approved-hosts policy. For CSS, prefer **class/asset allowlists**, avoiding user-supplied raw `url()`/`@import`. For backend fetches, apply **SSRF hardening** covering DNS/IP/egress, redirects, and resource limits. **HTML escaping, CSS escaping, CSP, HSTS, Trusted Types, and sanitizers are distinct layers and do not substitute for one another.**

**Core invariant:** Users may only request **an authorized action or resource**; they must not dictate the **protocol, host, internal resource, navigation target, or network privileges** exercised by the browser and server.
