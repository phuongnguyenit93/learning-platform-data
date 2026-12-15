# Link Target Policy: Controlling Where, How, and with What Privileges Links Open

## 1. Concept and Goals of a Link Target Policy

A **link target policy** is the set of rules an application uses to decide **which address a link navigates to**, **which browsing context it opens in** (current tab, new tab, or a frame), **whether it retains a relationship with the opener page**, and **what information is shared during navigation**. The policy typically governs `href`, `target`, `rel`, `referrerpolicy`, `window.open`, internal routes, and redirect paths.

Within the **CSS and URLs** chapter of the *Injection Prevention* module, the goal is not forbidding users from using links. The goal is preventing **untrusted data from becoming browser navigation directives or behaviors** exceeding what the feature was designed to permit.

Consider an application displaying links in comments. Several independent questions apply:

1. Does the URL match permitted **schemes, hosts, ports, and resource types**?
2. Is the user allowed to submit **external links**, or only select an internal path?
3. Should the link open in the current tab (`_self`), a new tab (`_blank`), parent (`_parent`), top-level (`_top`), or a named browsing context?
4. If opening a new tab, can the target tab interact back with the source page via `window.opener`?
5. Should the `Referer` header disclose the source page's path or metadata?
6. Will the browser treat the URL as **navigation**, **download**, **form submission**, or **script/HTML resource**?

Checking only `target="_blank"` is **insufficient**. Conversely, checking only that a URL starts with `https://` does not decide whether a page can open another tab, keep `opener`, leak referrers, or redirect to an out-of-policy target.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish **destination policy** (target address) from **browsing-context policy** (`target`), `rel`, and referrer policies.
- Explain risks of **reverse tabnabbing**, open redirects, URL-scheme injection, phishing, and unintended navigation.
- Use the `URL` parser and explicit allowlists instead of `startsWith` or `includes` string checks.
- Design safe link components and redirect handlers for internal links, documentation links, external links, and rich-text content.
- Understand limits of CSP, iframe sandboxing, `noopener`, and HTML sanitization.
- Write unit/integration tests covering tricky URLs, `target`, `rel`, `referrerpolicy`, and flows from stored data.

## 2. A Link Is a Trust Boundary, Not Just Plain Text

A string in a comment like `"https://docs.example.org/help"` is merely **data** until the application puts it into a clickable or navigable link:

```html
<a href="https://docs.example.org/help">Documentation</a>
```

From that point onward, the browser can **perform an action** based on `href`. If input goes straight into HTML source:

```js
// UNSAFE: untrusted data concatenated into HTML syntax.
container.innerHTML =
  '<a href="' + userProvidedUrl + '" target="_blank">Open</a>';
```

then beyond URL policy, **HTML attribute injection** risks arise from quotes and HTML control characters. Structured DOM creation eliminates markup concatenation risks, yet **still requires validating the URL**:

```js
function addLink(container, allowedUrl, label) {
  const a = document.createElement("a");
  a.href = allowedUrl;      // allowedUrl must be validated beforehand.
  a.textContent = label;   // Label is always plain text.
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  container.replaceChildren(a);
}
```

Assigning `a.href` via DOM APIs avoids *HTML string concatenation* bugs in this example, yet **does not automatically eliminate dangerous URL schemes**. A parser-valid URL can still violate product policy.

```mermaid
flowchart TD
    A["User / API / DB / CMS / LLM supplies link"] --> B["Parse URL and classify source"]
    B --> C{"Does destination match policy?"}
    C -->|"No"| D["Reject or display as text"]
    C -->|"Yes"| E["Select target per purpose"]
    E --> F["Attach appropriate rel + referrerpolicy"]
    F --> G["Create a element / navigate via safe API"]
    G --> H["Browser applies navigation, CSP, sandbox, and SOP"]
    C -.-> X["Never concatenate input into HTML/JS source"]
```

**Defense layers have distinct jobs:** parsers interpret URLs accurately; allowlists govern **where links may go**; `target` decides **where they open**; `noopener` severs window relationships; `noreferrer`/`referrerpolicy` control **navigation origin information**; output encoding protects HTML/DOM structure.

## 3. Understanding Values of the `target` Attribute

The `target` attribute on `<a>` selects the **browsing context** where the target opens. It does not check hosts, encode URLs, or prove the user is authorized to access the resource.

| `target` value | Typical behavior | Security question to ask |
| --- | --- | --- |
| `_self` | Opens in current browsing context | Does the URL take users off-app or to a dangerous scheme? |
| `_blank` | Creates a new tab/window | Are `window.opener` severed and referrer controlled? |
| `_parent` | Opens in parent context when inside an iframe | Should embedded content be permitted to navigate its parent container? |
| `_top` | Targets the top-level browsing context | Could a widget/iframe cause unintended top-level navigation? |
| Named like `reportWindow` | Uses a named browsing context per browser rules | Could it inadvertently reuse/control another window or frame? |
| Unset `target` | Normally defaults to `_self`; may be affected by `<base target>` | Could a `<base>` element set an unexpected default target? |

Exact frame navigation privileges can be constrained by the **same-origin policy, iframe sandboxing, browser configuration, and user activation**. Never claim an arbitrary frame can always navigate `_top` or `_parent`. Yet letting users supply `target` still **expands action capabilities** beyond the contract of a normal document link.

### Select `target` by Function, Never Raw from Requests

A simple policy table:

| Link type | Recommended default `target` | Rationale |
| --- | --- | --- |
| Internal SPA navigation | `_self` | Maintains predictable navigation/history |
| Permitted external documentation | `_blank` or `_self` per UX decision | If opening new tab, add `noopener`; review referrer privacy |
| User-posted link in comments | Component selects per policy, never arbitrary | Reduces tabnabbing and browsing-context phishing |
| Widget inside an iframe | Host/widget-specific navigation policy | Prevents untrusted content from choosing `_top` |
| Download link | Download/navigation policy by file type and permissions | `target` does not replace response headers/content policy |

There is no mandatory UX rule requiring `_blank` on all external links. Some apps open in the same tab for accessibility/navigation flow; others open a new tab to preserve workflow. **The vital policy is making an intentional, consistent choice instead of exposing raw `target` to users.**

## 4. Reverse Tabnabbing: Why `target="_blank"` Needs Attention to `opener`

When page A opens page B in another tab/window, browser mechanisms can establish a `window.opener` reference. If B is externally controlled and retains access to `opener`, B may be able to **navigate page A** to a spoofed or unrelated URL, even though the same-origin policy blocks B from reading A's data.

This is the **reverse tabnabbing** threat model: the user opens an apparently harmless link, and behind the scenes the original tab is navigated elsewhere. When the user switches back, they might mistake the spoofed UI and enter sensitive information.

### Writing Links Intentionally Opening a New Tab

```html
<a
  href="https://docs.example.org/guide"
  target="_blank"
  rel="noopener noreferrer"
>
  Open documentation
</a>
```

- `noopener` requests not providing a usable `window.opener` reference to the opened tab.
- `noreferrer` suppresses sending the source page's referrer on navigation and under current HTML semantics also implies `noopener`.
- `target="_blank"` only chooses where to open; it **is not a URL allowlist**.

Modern browsers typically enforce **implicit `noopener`** for many `target="_blank"` cases, yet **explicitly writing `rel="noopener"` remains valuable** to clarify intent, aid auditing, and cover legacy/varying environments. Never rely solely on browser defaults when building a security component.

### Should `noreferrer` Always Be Set?

**Not necessarily.** `noopener` directly addresses opener/tabnabbing; `noreferrer` also alters `Referer` transmission and can affect traffic analytics. If business needs permit sending appropriate referrers, `rel="noopener"` paired with a specific `referrerpolicy` works. If the source page URL contains sensitive paths or high privacy is desired when leaving, `noreferrer` or `referrerpolicy="no-referrer"` fits well.

Do not mistake `noreferrer` for an anonymity tool or complete leak stopper: the target URL itself can contain app-added tokens/tracking parameters, the user agent still exchanges network metadata, and other tracking mechanisms may still operate.

### Opener Relationship Diagram

```mermaid
flowchart LR
    A["Tab A: application"] -->|"target=_blank"| B["Tab B: external target"]
    B -. "When opener remains usable" .-> C["May request navigating Tab A"]
    A -->|"rel=noopener"| D["Tab B holds no usable opener"]
```

This diagram shows **a navigation capability under permitting browser conditions**, not that B can read A's DOM or session. The same-origin policy still holds; tabnabbing does not require reading A's data to spoof the interface.

## 5. `href` Policy and `target` Policy Must Be Checked Independently

A developer might correctly set `rel="noopener noreferrer"` while still letting `href` accept arbitrary strings from an API. That **does not block**:

- URLs with schemes invalid for navigation, such as `javascript:` in a script-executing sink.
- URLs leading to phishing sites or hosts outside the allowlist.
- URLs passing through an **open redirect** on the application's own domain.
- Links to admin pages or another tenant's resources that the caller lacks permission to access.
- Links to uploaded content interpreted by the browser as HTML/script on the app's origin.

Conversely, an allowlisted `https:` URL still requires **choosing `target`/`rel`/`referrerpolicy`** per context. The two checks complement one another:

```text
Raw link value
    ↓
URL parser + scheme/host/port/path policy
    ↓
Authorization + internal / external link classification
    ↓
Fixed target per link type
    ↓
rel + referrerpolicy + DOM output binding
    ↓
Navigation
```

**Do not use HTML escaping to enforce URL policies.** Escaping preserves HTML attribute/text syntax; it does not affect whether a URL is treated by the browser as a dangerous scheme, wrong host, or unauthorized target.

## 6. Validate URLs Using a Parser, Not Prefix Checks

A common anti-pattern treats a URL as safe if its string "looks like" a documentation path:

```js
// UNSAFE: a string with this prefix does not necessarily belong to that host.
function looksLikeDocs(raw) {
  return raw.startsWith("https://docs.example.org");
}
```

`https://docs.example.org.attacker.example/path` shares the exact same prefix yet has a **different hostname**. `https://docs.example.org@attacker.example/` puts the portion before `@` in userinfo; the true host is `attacker.example`. Checking `includes("docs.example.org")` is even weaker.

**Use a standard URL parser and inspect the parsed components**: `protocol`, `hostname`, `port`, `username`, `password`, `origin`, and `pathname` where required. Never extract hostnames manually by splitting on `/`, `:`, or `@`.

### Example: HTTPS Documentation Links to Approved Hosts

```ts
const ALLOWED_DOC_HOSTS = new Set([
  "docs.example.org",
  "support.example.org",
]);

function validateExternalDocsUrl(value: unknown): string {
  if (typeof value !== "string" ||
      value.length < 1 ||
      value.length > 2048) {
    throw new Error("INVALID_LINK");
  }

  // This API accepts absolute URLs only; do not supply a base URL.
  let url: URL;
  try {
    url = new URL(value);
  } catch {
    throw new Error("INVALID_LINK");
  }

  if (url.protocol !== "https:" ||
      !ALLOWED_DOC_HOSTS.has(url.hostname) ||
      url.port !== "" ||
      url.username !== "" ||
      url.password !== "") {
    throw new Error("LINK_NOT_ALLOWED");
  }

  return url.href;
}
```

This example enforces an intentionally **narrow** policy: HTTPS only to two configured hostnames, default port, and no userinfo. URL parsers normalize elements such as hostname and default port; `url.port === ""` for HTTPS accounts for default ports normalizing to empty strings. If the product allows non-default ports or subdomains, define that policy explicitly.

### Parser Test Cases

| Input string | Verdict under illustrative policy |
| --- | --- |
| `https://docs.example.org/guide` | Permitted if content/path matches contract |
| `https://support.example.org/help?q=link` | Permitted if feature supports queries |
| `http://docs.example.org/guide` | Rejected because not HTTPS |
| `https://docs.example.org.attacker.example/` | Rejected because hostname mismatches |
| `https://docs.example.org@attacker.example/` | Rejected because true hostname mismatches |
| `https://attacker.example/?to=docs.example.org` | Rejected; hostname inside query is not the destination |
| `javascript:alert(1)` | Rejected due to scheme |
| `data:text/html,...` | Rejected due to scheme and unsuitable purpose |
| `//attacker.example/path` | Rejected as absolute URL when calling `new URL(value)` with no base |
| `/help` | Not for **external absolute URL** API; handled by separate internal policy |
| `https://docs.example.org:8443/help` | Rejected because port is outside policy |
| `https://user:pass@docs.example.org/help` | Rejected because userinfo is present |

The examples use illustrative `example.org` hostnames and do not designate real production hosts.

### Why Suffix Matching Also Requires Care

If a requirement permits **all subdomains** of `example.org`, `hostname.endsWith("example.org")` would wrongly accept `notexample.org`. A structurally safer suffix check must respect DNS label boundaries:

```js
function isHostOrSubdomain(hostname, parent) {
  return hostname === parent ||
         hostname.endsWith("." + parent);
}
```

However, **matching syntax does not mean every subdomain is trustworthy**. A domain might let users create subdomains or host untrusted content. Allow suffix matching only when the entire subdomain space sits under the same governed trust boundary; prefer **explicit host allowlists** for sensitive links.

### Internationalized Domains, Trailing Dots, and Canonicalization

Internationalized domain names can normalize to ASCII/Punycode, casing may be normalized on hostnames, and hostnames can end with a trailing dot. Always **compare parser-normalized components against allowlists configured in matching canonical form**. Never manually decode repeatedly, alter strings with ad-hoc regexes, or strip characters and then navigate with a different version.

If the policy deliberately disallows trailing-dot hostnames or equivalent representations, an exact hostname allowlist actively rejects them. What matters is **zero parser mismatch between validation time and use time**.

## 7. Distinguishing Internal Links, External Links, and Free-Form Content Links

An application often handles **multiple link categories** and should not apply one broad rule to all of them.

### Internal Links: App-Owned Routes/Paths

If the UI only needs to open documentation pages inside the product, let clients pick a **page ID** or route key mapped by backend/frontend to a trusted path:

```ts
const INTERNAL_ROUTES = {
  help: "/help",
  settings: "/settings",
  support: "/support",
} as const;

type InternalRouteKey = keyof typeof INTERNAL_ROUTES;

function resolveInternalRoute(key: unknown): string {
  if (typeof key !== "string" ||
      !Object.prototype.hasOwnProperty.call(INTERNAL_ROUTES, key)) {
    throw new Error("UNKNOWN_ROUTE");
  }
  return INTERNAL_ROUTES[key as InternalRouteKey];
}
```

This maps by **business key**. Users never choose schemes, hostnames, or arbitrary pathnames. However, reaching `/settings` does not imply the user is authorized to read or modify data there; the server still must enforce authentication and resource authorization.

If business logic permits varied *relative paths*, verify input starts with a single `/`, never `//`, contains no backslashes, and after parsing stays within the **permitted origin and path scope**. Avoid complex path parsing whenever a route enum suffices.

### External Links on Product Pages

When permitting only approved partner/documentation links, enforce **host and scheme allowlists** as shown earlier. For permitted outbound links, the component selects same-tab vs. new-tab behavior and attaches appropriate `rel` attributes.

### User-Shared Links in Posts/Comments

A social network or forum may **intentionally permit broad external HTTPS links**. For that feature, a narrow host allowlist won't fit. Instead, policy can include:

- Allow only `https:` or `http:` per product requirements; reject schemes executable in the browser.
- Parse and canonicalize URLs with a standard parser.
- Display the **true destination domain** for outbound links; consider warnings and privacy UX.
- Open with `noopener` if using new tabs; pick referrer policy matching sensitivity.
- Rate limits, abuse reporting, and anti-phishing controls suited to the product.
- Never let user data control `target`, `rel`, or inject arbitrary HTML attributes.

**Permitting HTTPS across the Internet does not certify destinations as safe.** Phishing sites routinely use valid HTTPS. UI and trust indicators must reflect the product's actual trust model; never imply "verified" just because a URL parser accepted the string.

## 8. Building a Link Component with a Reviewable Policy

A well-designed component should not take raw `<a>` attributes from untrusted data. It should accept **link category and required data**, then determine destination, target, and protective attributes itself.

TypeScript example using DOM APIs:

```ts
type LinkSpec =
  | { kind: "internal"; route: "help" | "settings" | "support" }
  | { kind: "documentation"; url: string };

const ROUTES: Record<"help" | "settings" | "support", string> = {
  help: "/help",
  settings: "/settings",
  support: "/support",
};

function createPolicyLink(spec: LinkSpec, label: string): HTMLAnchorElement {
  const link = document.createElement("a");
  link.textContent = label;

  if (spec.kind === "internal") {
    link.href = ROUTES[spec.route];
    link.target = "_self";
  } else {
    link.href = validateExternalDocsUrl(spec.url);
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.referrerPolicy = "no-referrer";
  }

  return link;
}
```

`validateExternalDocsUrl` is the function defined earlier. Since runtime data can arrive from JSON/queues, **validate `kind`, `route`, and `url` at runtime** before calling this function. TypeScript unions help at compile time only and do not block forged JSON.

For `kind="internal"`, `route` must exist in `ROUTES`; casting an arbitrary object with `as LinkSpec` could feed an unknown route with unexpected results. **Never rely solely on type annotations as validation.**

### Why Not Accept Arbitrary HTML Attributes from Data?

Suppose a CMS sends:

```json
{
  "href": "https://docs.example.org/guide",
  "target": "_top",
  "rel": "opener",
  "onclick": "runSomething()"
}
```

If the component spreads all properties onto `<a>`, content authors gain control over **browsing context, opener, and event handlers**, even though the requirement was merely "create a documentation link." A safer design **enforces fixed link policies**: content provides only `href` and `label`; code chooses `target`, `rel`, and `referrerpolicy`.

In React, Vue, or other frameworks, apply the same principle: pass validated `href`, select `target` in application logic, avoid raw HTML strings, and never spread untrusted attribute objects onto DOM elements without an allowlist.

## 9. Referrer Policy: Limiting Outbound Information

When a user clicks a link, the browser may send a `Referer` header to the target server depending on policy and conditions. The source page address can reveal account paths, resource names, or sensitive query parameters. Link target policies should specify **whether navigation source information is shared**.

Common mechanisms:

```html
<!-- Suppress referrer for this specific link. -->
<a
  href="https://docs.example.org/guide"
  target="_blank"
  rel="noopener"
  referrerpolicy="no-referrer"
>View documentation</a>

<!-- noreferrer provides similar privacy and implies noopener. -->
<a
  href="https://docs.example.org/guide"
  target="_blank"
  rel="noreferrer"
>View documentation</a>
```

Beyond link attributes, apps can set the HTTP `Referrer-Policy` header page-wide. Modern browsers commonly default to policies like `strict-origin-when-cross-origin`, yet **do not assume defaults prevent all source leaks**. Pick policies matching content sensitivity and analytics requirements.

### Distinction Table

| Mechanism | Effect | Does NOT replace |
| --- | --- | --- |
| `rel="noopener"` | Severs usable relationship between opener and `window.opener` | URL scheme/host checks |
| `rel="noreferrer"` | Omits referrer; per HTML semantics also implies `noopener` | Navigation policies and resource permissions |
| `referrerpolicy="no-referrer"` | Suppresses referrer for this navigation | Preventing reverse tabnabbing if opener remains usable |
| `Referrer-Policy` header | Sets default referrer behavior for covered requests | Sanitizing URLs or link HTML |
| Keeping tokens out of URLs | Reduces secret leaks via URLs, logs, history, and sharing | Server-side authentication/authorization |

If a route carries tokens or account-recovery codes in the URL, **never rely on `noreferrer` alone**. Those URLs can still land in logs, browser history, screenshots, copy/paste, and tracking systems. Design short-lived, single-use tokens where suitable, avoid forwarding them across links, and apply protective headers.

### Do `nofollow`, `ugc`, and `sponsored` Prevent Tabnabbing?

No. Those `rel` values primarily communicate **link relationships** to browsers/search engines or ecosystems; they do not replace `noopener`, sanitizers, or URL policies. A link with `rel="nofollow"` can still open external pages and does not certify destination safety.

## 10. `window.open` and JavaScript Navigation Need the Same Policy

A page might lack `<a>` tags yet still navigate via buttons or popups:

```js
// UNSAFE: reading raw URL and raw target from query string.
const params = new URLSearchParams(location.search);
window.open(params.get("next"), params.get("target"));
```

This hands inputs control over **destination and browsing context**. The defense is not filtering a few URL characters, but validating URLs per link type, fixing targets, and opening only when authorized.

```ts
function openApprovedDocumentation(rawUrl: unknown): void {
  const approvedUrl = validateExternalDocsUrl(rawUrl);

  // Prefer calling from a handler bound to a valid user action.
  // Feature string passed explicitly per application policy.
  window.open(approvedUrl, "_blank", "noopener,noreferrer");
}
```

With `noopener` or `noreferrer` features, browsers may return `null` from `window.open` even after opening a tab, and popup blockers may block opens lacking user activation. Never treat the return value as proof navigation succeeded or as an authorization check.

### Avoid Opening First and Checking the URL Afterward

Anti-pattern:

```js
// UNSAFE: a window may already be created before validating destination.
const tab = window.open("about:blank", "_blank");
if (tab) tab.location = untrustedUrl;
```

Validate the destination and pick the target first. Never keep `window.opener` open merely to "update the new tab"; if cross-window communication is truly required, design a `postMessage` channel checking origin/source/schema rather than trading away opener isolation.

### `location.assign` and SPA Routers Are Also Navigation

```js
// UNSAFE if next is user-controlled without a destination policy.
location.assign(nextFromQuery);
```

`location.assign` does not involve `target="_blank"`, yet remains a **URL navigation** sink. Verify `nextFromQuery` is a permitted internal route or policy-compliant external URL. With SPA routers, clients may pick route names/parameters, yet **data-fetching APIs behind those routes must still enforce resource authorization**.

## 11. Open Redirect: A Permitted-Host URL Can Still Lead Externally

Suppose a website exposes:

```text
https://app.example.org/redirect?next=https://attacker.example/
```

The link looks like `app.example.org` when inspecting the initial URL, yet the **redirect endpoint** can emit an HTTP `Location` to an external site. This is a typical **open redirect** when the server fails to validate destinations.

Open redirects assist phishing because users see the application's domain in the initial URL; depending on context, they can also impact OAuth/callback flows or other trust workflows. Do not assume every open redirect automatically causes account takeover, yet address it per policy.

### Preventing Open Redirects on the Server

For returning inside the app, the simplest approach is **never accepting arbitrary absolute URLs**—accept only route keys or policy-checked internal paths.

```ts
const APP_ORIGIN = "https://app.example.org";

function validateReturnPath(value: unknown): string {
  if (typeof value !== "string" ||
      value.length < 1 || value.length > 1024 ||
      !value.startsWith("/") || value.startsWith("//") ||
      value.includes("\\")) {
    throw new Error("INVALID_RETURN_PATH");
  }

  const url = new URL(value, APP_ORIGIN);

  if (url.origin !== APP_ORIGIN ||
      url.protocol !== "https:" ||
      !url.pathname.startsWith("/account/")) {
    throw new Error("RETURN_PATH_NOT_ALLOWED");
  }

  return url.pathname + url.search + url.hash;
}

// Express route pseudocode:
app.get("/return", (req, res) => {
  try {
    const path = validateReturnPath(req.query.next);
    return res.redirect(303, path);
  } catch {
    return res.redirect(303, "/account/home");
  }
});
```

This is an **illustrative policy for paths under `/account/`**. In real deployments, prefer known route IDs or explicit mappings instead of permitting all pathnames under a prefix when unnecessary. Redirecting to an internal page does not replace per-page or per-API authorization.

### Limitations to Understand

- `new URL(value, base)` resolves relative references; if requiring paths starting with `/`, pre-check as shown above. `//host/path` can become a **protocol-relative URL**, requiring explicit rejection.
- Validate the path after parsing; avoid double-decoding and redirecting to a different string.
- Behind reverse proxies, base paths, or multiple hostnames, derive the **authoritative origin** from trusted configuration rather than raw, uncontrolled `Host`/forwarded headers.
- An allowlisted host can itself redirect to another host. **Checking the initial URL cannot guarantee every future redirect remains in policy**; where final destinations must stay allowlisted, control redirects on managed systems, pick trusted providers, or design dedicated navigation steps.
- Never use a user-controlled `next` parameter as an OAuth redirect URI unless it satisfies exact redirect-URI matching and state/PKCE rules for that flow.

### Displaying the True Destination to Users

When external links are allowed, the UI can display the URL-parser-extracted hostname, mark it as an "external link," and warn where appropriate. Even then, **the hostname in the initial link does not guarantee zero onward redirects**. Avoid reassuring messages like "destination verified safe" when only the initial scheme/host was checked.

## 12. `base target`, `base href`, and `formtarget`: Often-Overlooked Navigation Points

### `<base target>` Changes the Default Target

In an HTML document, `<base>` can set the base URL for relative links and the **default target** for links/forms lacking an explicit target:

```html
<head>
  <base href="https://app.example.org/help/" target="_blank" />
</head>
<body>
  <!-- Behavior can be affected by base href and base target. -->
  <a href="start">Start</a>
</body>
```

If an unchecked HTML fragment is allowed to insert a `<base>` element into the document at an effective position, relative links or default targets can behave unexpectedly. Do not let untrusted rich HTML create `<base>`, and keep layout/DOM structure owned by the application.

**CSP `base-uri`** can restrict the URLs `<base>` is permitted to declare in supporting browsers; it is an extra layer, not a replacement for sanitizers or controlling HTML source. `base-uri` governs the base URL, while **target policies still must be defined on components**; never treat this header as a validator for every `target` value.

### Forms Also Have `target`

```html
<form action="/account/settings" method="post" target="_self">
  <input name="displayName" />
  <button type="submit">Save</button>
</form>
```

Forms have `target`, and submit buttons can use `formtarget` to **override the form's target**. If user input can set `action`, `formaction`, or `formtarget`, the browser can submit data to unexpected browsing contexts or URLs.

**Never let untrusted data decide form `action` or `formtarget`**; submission destinations must come from authoritative application configuration. Even when form actions are internal, the server must enforce authentication, authorization, validation, and CSRF defenses.

### Named Targets and Iframe Embedding

Targets like `_top` or frame names carry special significance in iframe-embedded apps, dashboards, or widget systems. Policies should **disallow arbitrary targets** by default. When a special case is needed, use a named business enum mapped explicitly, and test embedding/sandbox behavior across supported browser versions.

## 13. How Do `iframe sandbox`, CSP, and Same-Origin Policy Help?

Link target policies can be reinforced with browser security mechanisms, though each addresses a different problem:

| Mechanism | Primary objective | Does NOT replace |
| --- | --- | --- |
| **Same-Origin Policy** | Restricts cross-origin data/script access | Stopping navigation requests via `opener` |
| `rel="noopener"` | Prevents exposing a usable opener to the opened tab | Validating URL destinations |
| **iframe sandbox** | Restricts capabilities of iframe content per flags | Host/URL policies when users create links |
| **CSP `base-uri`** | Restricts declared base URLs | `href` and `target` validation |
| **CSP `form-action`** | Restricts valid form submission targets | Form authentication/authorization |
| **CSP `frame-src`** | Restricts which frames a page may load | General link navigation policies |
| **CSP `frame-ancestors`** | Controls which pages may embed the current page | URL validation or `noopener` |
| **Referrer-Policy** | Controls referrer transmission | Preventing URL-scheme injection |

Sandbox flags like `allow-popups`, `allow-popups-to-escape-sandbox`, and `allow-top-navigation-by-user-activation` alter popup and top-navigation permissions differently. **Never enable broad flags merely because one widget needs an external link**. Pick least-privilege flags matching the embedding model and test on real browsers.

Some CSP references mention `navigate-to`, yet **browser deployment support is insufficient to treat it as a universal defense**. Never build a policy relying on `navigate-to` to filter link clicks or `window.open`; destination validation and component policies still must be enforced in application code.

### CSP Does Not Make Every URL Safe

CSP `script-src` reduces script execution avenues; `img-src`, `style-src`, `connect-src` restrict respective fetches when supported/enforced by the browser. **No single CSP directive ensures all navigation links belong to a business allowlist**. For user-supplied links, validate scheme/host/path and pick targets in code.

## 14. CSS `url()` and Navigation Targets Are Two Different Sinks

Because this lesson belongs to the **CSS and URLs** chapter, avoid conflating URLs in CSS with link navigation.

```css
.banner {
  background-image: url("/assets/banner.png");
}
```

Here `url(...)` typically causes the browser to **load a resource** for CSS, not open a tab like `<a href>`. Other CSS URLs appear in `@import`, `font-face src`, `cursor`, or style attributes, each subject to distinct resource-loading policies and browser restrictions.

**A URL safe for navigation is not automatically safe to place into CSS source.** If an application concatenates raw user input into `style` or CSS text:

```js
// UNSAFE: input concatenated into CSS source.
const css = ".card { background-image: url(" + rawUserUrl + "); }";
```

data can affect **CSS syntax** and browser resource loading. Even though schemes behave differently between CSS and HTML, never assume modern browser `url(...)` works like `href` with JavaScript payloads.

Context-appropriate defenses:

- When picking from a few backgrounds, use **allowlisted CSS classes or asset IDs**.
- When users choose image URLs, check scheme, host, content type, and permissions; set values via suitable APIs/style properties instead of concatenating raw stylesheets.
- Apply appropriate CSP resource directives, plus egress/fetch policies if the server processes URLs.
- Never accept raw user CSS source just to choose a color or image; if custom CSS is an intentional feature, it needs dedicated sandboxing and policies.

### Avoid Lumping CSS Risks into "JavaScript URLs Always Execute"

Modern browsers do not apply HTML anchor execution models to CSS `url()`. Impact depends on property, resource type, browser, and loading policy. **Verify against the real parser/sink**, rather than using one test URL to claim every CSS injection equals DOM XSS.

## 15. Rich Text, Markdown, and CMS: Sanitization Does Not Replace Link Policies

Editors may let users write Markdown or HTML with links. Converting Markdown to HTML can emit `<a>` tags from untrusted content. **HTML sanitization and link target policies have distinct goals**:

1. **HTML sanitization:** keeps disallowed tags, attributes, and structures out of the DOM.
2. **URL/destination policy:** decides whether `href` matches permitted schemes/hosts/paths.
3. **Target/rel/referrer policy:** decides how links open and tab relationships.
4. **Authorization:** ensures only authorized actors create, edit, view, or publish content/resources.

Never claim "Markdown was rendered, so the HTML is trusted." Markdown parsers may enable raw HTML, image links, or extensions. Furthermore, a sanitizer allowing `<a>` and `href` generally **does not enforce a product's specific documentation-domain policy**.

### Browser Example: Processing Sanitized HTML and Re-Applying Link Policy

The example below illustrates a product permitting comment links only to **two approved documentation hosts**. This is not a universal requirement for every forum.

```ts
import DOMPurify from "dompurify";

function renderCommentHtml(
  container: HTMLElement,
  rawHtml: string
): void {
  // In a browser test/runtime with a supported DOM implementation.
  const cleanHtml = DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS: ["p", "strong", "em", "ul", "li", "br", "a"],
    ALLOWED_ATTR: ["href", "title"],
  });

  const template = document.createElement("template");
  template.innerHTML = cleanHtml;

  for (const link of template.content.querySelectorAll("a")) {
    const candidate = link.getAttribute("href");
    try {
      link.href = validateExternalDocsUrl(candidate);
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.referrerPolicy = "no-referrer";
    } catch {
      // Keep text, prevent out-of-policy URLs from creating navigation.
      link.replaceWith(document.createTextNode(link.textContent || ""));
    }
  }

  container.replaceChildren(template.content);
}
```

This pattern **sanitizes first, then adjusts the DOM only via structured APIs**. Never concatenate HTML strings with raw user input at the end of the pipeline. In apps enforcing **Trusted Types**, assigning sanitized HTML to `template.innerHTML` must integrate with an approved `TrustedHTML` policy or equivalent API rather than disabling enforcement. When sanitizing on the server, use a supported, up-to-date DOM implementation and verify output independently.

**Assessing example limitations:** does not handle images, inline CSS, relative links, or other URL forms another product might require; those need dedicated policies. Also, the `textContent` of a stripped link can still carry misleading text; the UI can display an indicator for rejected links if needed.

### Never Trust User-Supplied HTML `target` Attributes

A post might contain:

```html
<a href="https://docs.example.org/help" target="_top">Read more</a>
```

If the feature only allows documentation links inside embedded content, authors **must not** pick `_top`. HTML sanitizers should strip unneeded attributes, and rendering should **assign `target` per application policy**. Not every sanitizer automatically adds `rel="noopener"` to `_blank` links; verify real policy/renderer behavior.

### Link Text Is Not HTML Source Either

The `label` inside `<a>` is normally plain text. If users place raw HTML into `label` and code concatenates it into `innerHTML`, HTML injection occurs **even when `href` is valid**. Use `textContent` or framework text interpolation for labels, and validate URLs separately.

## 16. Link Target Policies for Downloads, Uploads, and Sensitive Data

A link may lead to a **downloaded file**, **browser-previewed file**, or **user-uploaded content**:

```html
<a href="/files/receipt-123">View receipt</a>
```

The server must verify the principal is authorized to download `receipt-123`. Having an internal `href` and `target="_self"` **does not grant permission**.

### Downloads Differ from Navigation

- The `<a>` `download` attribute has origin/browser rules and limits. Never treat it as a security control guaranteeing content can only be downloaded.
- `Content-Disposition: attachment` can be used for file types that should not render inline; pair with appropriate `Content-Type` and `X-Content-Type-Options: nosniff` per architecture.
- For **HTML/SVG or untrusted user uploads**, consider serving from an isolated origin free of sensitive cookies/credentials rather than letting the browser interpret them on the main app origin.
- Displayed or suggested download filenames can be user-supplied; handle per contract and never use them as HTML source or arbitrary filesystem paths.
- Never use `/download?path=...` links allowing clients to read arbitrary server files; resolve files from authorized IDs on the server.

### Links Containing Tokens

For example, `https://app.example.org/invite?token=...` may need to be sent in an invitation. **Link policies cannot solve token copying or leakage by themselves**. When business logic puts bearer tokens in URLs, enforce short lifetimes, narrow scopes, revocation/one-time use where appropriate, HTTPS, minimized logging, and suitable referrer policies. Never forward tokens onto other links as query parameters merely to preserve state.

### Links Opening Another Tenant's Resources

Even when a URL contains only a valid ID on the same origin, **the server must enforce object-level authorization** at the endpoint. Never assume that because a link was rendered for a user, the user is authorized to access the target resource; permissions can change after page load or users can edit URLs.

## 17. Error Handling and Observability: Rejected URLs Must Not Open via Fallbacks

A URL value may fail parsing, miss the allowlist, use the wrong scheme, have an unapproved host/port, or name a nonexistent route. These cases must **fail closed** per contract:

| Situation | Recommended behavior |
| --- | --- |
| Unparseable URL | Reject, or render link label as plain text |
| Disallowed scheme | Do not create navigation to that scheme |
| Host outside docs link allowlist | Do not open; display error if UX permits |
| Raw `target` outside policy | Never copy to DOM; pick target from link category |
| Sanitizer failure | Never fall back to rendering raw input |
| Unauthorized internal route | Server returns unauthorized/forbidden per policy |
| Invalid redirect destination | Redirect to a **fixed** internal fallback, never raw input |
| Browser blocked popup | Notify or surface the validated link per UX; never skip validation |
| External docs service unreachable | Never auto-switch to an out-of-policy host |

**Never loosen URL allowlists or disable `noopener` after navigation fails.** Blocked popups, remote errors, or invalid redirects are never reasons to retry `window.open` with an unvalidated request URL.

### Logging Enough to Audit Policy

An appropriate audit event might contain:

```json
{
  "event": "link.navigation.rejected",
  "correlationId": "req-39b8",
  "linkKind": "documentation",
  "decision": "DENY",
  "reason": "HOST_NOT_ALLOWED",
  "policyVersion": "docs-links-v3"
}
```

Avoid logging raw URLs containing tokens, sensitive queries, emails, or user PII in general logs. Malformed URLs can also carry newlines and log-forging payloads; when detailed auditing is required, restrict data, viewer access, and retention. For metrics, use **policy type/error category** as labels rather than unbounded raw hostnames/URLs causing high cardinality.

### Policies Should Be Versioned

Whenever changing allowed hosts, external-link handling, or iframe permissions, record a **policy version** and maintain regression tests. When content saved under an older policy is re-rendered, still verify links against the **current policy or an explicitly approved version**, never carrying a permanent "trusted" tag forward.

## 18. Link Target Policy Test Matrix

Tests must verify the **URL parser**, **final DOM**, **tab-opening behavior**, and **destination permissions**. A URL passing a hostname check yet inserted via raw HTML concatenation remains unsafe.

| Case | Input/condition | Expectation |
| --- | --- | --- |
| Valid docs link | `https://docs.example.org/help` | Accepted; target/rel per policy |
| Spoofed prefix host | `https://docs.example.org.attacker.example/` | Rejected |
| Misleading userinfo | `https://docs.example.org@attacker.example/` | Rejected |
| Host appearing only in query | `https://attacker.example/?go=docs.example.org` | Rejected |
| HTTP scheme when HTTPS required | `http://docs.example.org/` | Rejected |
| `javascript:` | `javascript:alert(1)` | Rejected; no navigation or script execution |
| `data:` | `data:text/html,...` | Rejected if disallowed by link policy |
| Relative path sent to external validator | `/help` | Rejected; handled by internal route policy |
| Protocol-relative URL | `//attacker.example` | Not promoted to uncontrolled external URL |
| Unexpected port | `https://docs.example.org:8443/` | Rejected under default-port policy |
| Parser-valid userinfo | `https://user:pass@docs.example.org/` | Rejected per policy |
| Unicode/IDN/trailing dot | Hostname variations | Canonicalization and allowlist decide consistently |
| User-supplied `target` | `_top`, `_parent`, window name, `_blank` | Ignore raw target; choose from link kind |
| External link `_blank` | Valid host | Has `noopener` and referrer behavior per policy |
| Internal link | Key `help` or `settings` | Opens `_self`, fixed route map |
| Unknown route key | `admin-debug` | Rejected despite valid string syntax |
| Open redirect | `/redirect?next=external-url` | Server never redirects outside policy |
| HTML attribute injection | Link label/href with quotes/markup | Structured DOM creation; no extra attributes |
| Rich HTML sets `target=_top` | Comment containing anchor | Sanitizer/renderer strips unpermitted target |
| Rich HTML with dangerous `a[href]` | Script/data URLs | Stripped by sanitizer/URL policy |
| Link previously stored by queue/DB | Value under older policy | Re-validated at sink before rendering |
| Another tenant's same-origin resource | Valid internal URL | Backend authorization denies |
| Token in query/source URL | Link to private page | Proper privacy/referrer policy; no secrets logged |
| `window.open` with user URL | Click handler opening tab | URL validated first; fixed target/features |
| Iframe lacking top-navigation rights | Widget tries `_top` | Constrained by policy/sandbox/browser as designed |
| CSS `url()` with odd scheme/host | Out-of-allowlist background image | Handled by CSS resource policy, not link navigation policy |

### Distinguish Testing "URL Accepted" from "Destination Is Safe"

An `https://docs.example.org` URL passing the allowlist is valid at **parse time**, yet that remote server could change content or redirect later. Link policy tests should assert **"initial target belongs to the permitted set,"** not **"remote page content is always safe."** Trust models and governance of permitted hosts sit outside the URL parser itself.

## 19. Automated Tests: Catching Hostname, Target, and DOM Flaws

### 19.1. Node.js Unit Tests for URL Policy

Example using `node:test` and `node:assert/strict` verifying `validateExternalDocsUrl` from earlier:

```ts
import assert from "node:assert/strict";
import test from "node:test";

test("accepts approved hostname and scheme", () => {
  const normalized = validateExternalDocsUrl(
    "https://DOCS.EXAMPLE.ORG/help"
  );
  assert.equal(normalized, "https://docs.example.org/help");
});

test("does not trust hostname merely for valid prefix", () => {
  assert.throws(
    () => validateExternalDocsUrl(
      "https://docs.example.org.attacker.example/"
    ),
    /LINK_NOT_ALLOWED/
  );
});

test("does not confuse userinfo with hostname", () => {
  assert.throws(
    () => validateExternalDocsUrl(
      "https://docs.example.org@attacker.example/"
    ),
    /LINK_NOT_ALLOWED/
  );
});

test("rejects disallowed schemes, ports, and URLs", () => {
  for (const url of [
    "javascript:alert(1)",
    "data:text/html,hello",
    "http://docs.example.org/",
    "https://docs.example.org:8443/help",
    "//docs.example.org/help",
    "/help",
  ]) {
    assert.throws(() => validateExternalDocsUrl(url));
  }
});

test("rejects wrong types and oversized values", () => {
  assert.throws(() => validateExternalDocsUrl(null));
  assert.throws(() => validateExternalDocsUrl({ href: "x" }));
  assert.throws(() => validateExternalDocsUrl("x".repeat(3000)));
});
```

This is a **function test** example requiring no live Internet requests. In a real codebase, import `validateExternalDocsUrl` from the tested source module. Tests verify scheme/host conditions, not whether external pages redirect or serve harmful content.

### 19.2. Testing That `target` Is Chosen by Link Type

In a browser test after calling `createPolicyLink`:

```ts
const externalLink = createPolicyLink(
  { kind: "documentation", url: "https://docs.example.org/help" },
  "Documentation"
);

if (externalLink.target !== "_blank") {
  throw new Error("INCORRECT_EXTERNAL_TARGET");
}
if (!externalLink.relList.contains("noopener") ||
    !externalLink.relList.contains("noreferrer")) {
  throw new Error("MISSING_LINK_REL");
}
if (externalLink.referrerPolicy !== "no-referrer") {
  throw new Error("INCORRECT_REFERRER_POLICY");
}

const internalLink = createPolicyLink(
  { kind: "internal", route: "help" },
  "Help"
);
if (internalLink.target !== "_self") {
  throw new Error("INCORRECT_INTERNAL_TARGET");
}
```

This checks **DOM properties created by the application**, not that a browser tab opened. Only browser integration tests with user activation or suitable harnesses can verify popup behavior, `opener`, and referrer network headers.

### 19.3. Browser Integration Tests: Opener and Referrer

To test `noopener`, use **team-owned test pages and destinations**, actually click a `_blank` link, and observe that the target page holds no usable opener reference per policy. For `noreferrer` or `no-referrer`, inspect requests at the **target test server** to confirm expected referrer headers. Never test against third-party hosts or place real tokens in URLs.

A browser test should assert at minimum:

1. External links have final URLs verified by the **code's URL parser** before rendering.
2. Links carry `target`/`rel`/`referrerpolicy` matching their link category.
3. When clicked in an allowed context, the new tab cannot navigate the source tab via opener.
4. Internal links open in the same context if that is the configured policy.
5. User-supplied content cannot introduce event handler attributes or out-of-policy raw HTML.
6. Rich text saved in DB and reopened still passes through the sanitizer and link policy.

### 19.4. Testing Redirects and Server-Side Authorization

Tests for `/return?next=...` should:

- Send valid internal destinations and verify `Location` is constructed properly.
- Send `//attacker.example` or external absolute URLs and verify the server **never** emits `Location` to those targets.
- Send queries with paths outside route scope and verify the fixed fallback.
- Send URLs with encoded characters to ensure parser/canonicalization checks are not bypassed.
- Verify callers cannot access another tenant's documents simply by navigating via a well-formed internal URL.
- Confirm error responses never leak sensitive URLs/tokens/stack traces into headers or logs.

Testing via an HTTP test client on the server is far more valuable than only checking whether a frontend button is disabled: **any caller can hit a redirect endpoint directly**.

### 19.5. Testing Failure Paths

Do not test only happy paths. If a sanitizer fails, URL parsing throws, popups are blocked, or a sandbox blocks navigation, the application must provide a **controlled response**. Never reopen raw links with `target="_self"` just to "let the user proceed," as fallback behavior can bypass the policy being enforced.

## 20. Common Bugs and Review Scenarios

### Scenario A — `noopener` Present Without Checking `href`

Application generates:

```html
<a href="USER_VALUE" target="_blank" rel="noopener">Open</a>
```

**Analysis:** `noopener` mitigates opener risks, yet `USER_VALUE` can still specify an out-of-policy scheme or host. If built via raw HTML concatenation, attribute injection is also possible. Context-appropriate URL parsing/allowlisting and DOM binding are needed.

### Scenario B — HTTPS Present and Starts with Company Domain

Backend uses `url.startsWith("https://docs.example.org")` to allow external documentation links.

**Analysis:** A longer hostname like `docs.example.org.attacker.example` shares that prefix. Parse the URL, compare `hostname` and `protocol`, and check port, userinfo, and path intent.

### Scenario C — CMS Lets Authors Pick `target="_top"`

Iframe-embedded content accepts user HTML with `target="_top"`. Developer says "the HTML was sanitized so there are no scripts."

**Analysis:** Stripping scripts is one concern; **browsing-context navigation rights** are another. In rich text, let authors supply only policy-compliant link URLs/labels; `target` must be assigned by the renderer, with appropriate iframe sandbox restrictions.

### Scenario D — Open Redirect Used as a Trusted Link

A page creates `https://app.example.org/redirect?next=https://attacker.example`. Browsers show the app's domain, so users trust the click.

**Analysis:** Initial domain does not prove final destination. Server redirects need exact allowlists or internal route policies without accepting arbitrary `next` URLs. Also evaluate actual redirect chains; an allowlisted external host might itself redirect onward.

### Scenario E — App Uses `noreferrer` on Every Link

A team wants to stop tabnabbing and sets `rel="noreferrer"` on all `_blank` links. Analytics reports missing referrer data.

**Analysis:** `noreferrer` adds privacy suppression beyond severing opener. If business policy permits bounded referrers, use `noopener` plus an appropriate `referrerpolicy`. Never drop `noopener` just to preserve analytics.

### Scenario F — HTML Sanitizer Keeps Author-Set `target`

A comment passes the sanitizer with `target="_blank"` and no `rel`. Code renders the HTML verbatim.

**Analysis:** HTML sanitizers do not necessarily enforce a complete **link target policy**. Renderers should revalidate `href`, assign `target`/`rel`/referrer per rules, and prevent authors from dictating navigation attributes.

### Scenario G — CSS Background URL Checked as an External Link

User selects a background URL; developer runs the documentation-link validator and concatenates the value into a stylesheet.

**Analysis:** That is a **CSS resource sink**, not anchor navigation. Validate image type/host and apply styles via proper APIs/allowlists without letting input become CSS source. `target`/`noopener` rules have no meaning on `background-image`.

### Scenario H — Valid Link Yet User Lacks File Access

An internal link `/files/document-987` matches the route. User swaps the ID for another tenant's ID.

**Analysis:** URL syntax/target policies do not replace **object-level authorization**. The backend still must verify the principal can read file 987 and set response/content headers suited to the resource type.

### Scenario I — Chatbot Returns an HTML Anchor

An LLM produces `<a href="...">Learn more</a>`. The UI wants to pass it straight to `innerHTML` because an internal tool generated it.

**Analysis:** Model outputs can be influenced by external documents. Never treat model-generated HTML as trusted source. Prefer structured `{label, url, kind}` outputs, parse and validate URLs, construct anchors via DOM APIs or safe components, and apply `target`/`rel` per policy.

## 21. Link Target Policy Implementation Checklist

1. Are all link sources—requests, APIs, DBs, CMS, files, queues, and AI—treated as **untrusted data** until verified by policy?
2. Are **internal routes**, **approved external docs**, **general user links**, **downloads**, and **CSS resource URLs** handled distinctly?
3. Is a standard URL parser used instead of `startsWith`/`includes` or custom domain-splitting regexes?
4. Are permitted schemes explicit, rejecting `javascript:`, `data:`, and schemes unneeded by the feature?
5. Are hostnames matched exactly in canonical form alongside explicit subdomain governance policies?
6. Are ports, userinfo, relative/path-relative, and protocol-relative references handled per contract?
7. Are internal destinations mapped from route keys or app-scoped paths?
8. Are redirect endpoints governed so internal hosts cannot bridge out of policy?
9. Is `target` chosen by components according to link kind rather than taken raw from user HTML or APIs?
10. For `_blank`, are `noopener`/`noreferrer`/`referrerpolicy` configured for the intended privacy and supported browsers?
11. For iframes, are `_top`/`_parent`/named targets and sandbox flags minimized to feature needs?
12. Are `<base target>`, `<base href>`, `formtarget`, and `formaction` protected against modification by untrusted HTML?
13. When building links in JavaScript, is `innerHTML` avoided in favor of assigning validated DOM properties?
14. Do rich HTML/Markdown pipelines sanitize tags/attributes/URLs and normalize links afterward?
15. Are link labels rendered as plain text rather than concatenated into raw HTML source?
16. Do we avoid passing a navigation-validated URL onward to CSS `url()`, JavaScript, shells, or server fetches without sink-specific checks?
17. Does referrer policy account for sensitive paths/queries and avoid putting bearer tokens in URLs where possible?
18. Do internal resources, files, and routes enforce server-side authentication/authorization?
19. Do browser tests verify `target`, `rel`, opener, referrer, and rendered DOM output?
20. Do redirect/API tests directly submit parser-tricking URLs, raw targets, and cross-tenant IDs?
21. Do failure paths fail closed without opening raw links as fallbacks when parsers/sanitizers/popups fail?
22. Are host/target/referrer policies versioned and re-checked when legacy content renders in new contexts?

## 22. Conclusion

**A link target policy is more than adding `target="_blank"` or `rel="noopener"`.** A secure design addresses **navigation destination**, **browsing context**, **opener relationships**, **referrer sharing**, and **authorization for the opened resource**.

During implementation:

- **Parse URLs and enforce explicit policies** on scheme, hostname, port, path, and link category.
- **Never let untrusted data control `target`**, `rel`, or other navigation attributes; use structured components/DOM APIs.
- **Apply `noopener` when opening new tabs**, adding `noreferrer`/`referrerpolicy` per privacy and UX requirements.
- **Control redirects, `<base>`, form targets, and iframe sandboxes** rather than handling only `<a>` tags on a single page.
- **Keep navigation URLs, CSS resource URLs, and server-side fetch URLs separate**, as they have different interpreters and consequences.
- **Test with parser-tricking URLs, raw HTML, DB/AI-sourced links, and cross-tenant resources**, covering both browser behavior and server-side authorization.

**Takeaway:** *A safe link is one whose destination, opening behavior, and access rights are verified by the application at the exact boundary.* A well-formed URL or an anchor carrying `noopener` is not enough to prove navigation effects remain within policy.
