# JavaScript Scheme: Preventing `javascript:` URLs from Becoming Script Execution Paths

## 1. Concept and Security Boundary

The **JavaScript scheme** refers to the **`javascript:` URL scheme**, a special URL form where, in certain **browser-supported navigation contexts**, the portion after the colon can be evaluated as JavaScript source rather than a normal resource address. Illustrative example:

~~~text
javascript:alert(1)
~~~

This string is **not an HTTP/HTTPS address**. It can carry the meaning of **executing JavaScript within a browsing context** when placed in a suitable navigation sink, when not blocked by browser policy/CSP, and when the corresponding trigger occurs. Merely appearing in text data, logs, or query parameters **does not cause code to execute**.

A vulnerability arises when an application intends to handle a **user-supplied or untrusted path or link**, yet passes its raw content into a **URL-bearing sink** capable of interpreting `javascript:` as code. This is a **data → browser interpreter** boundary commonly associated with cross-site scripting (XSS).

This lesson belongs to the **CSS and URLs** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, whose overall scope covers injection via SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-appropriate defense. Here, the focus is on **URL parsers, scheme policies, specific sinks, and keeping data from turning into executable browser behavior**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `javascript:` from `https:`, `http:`, fragments, relative URLs, and text containing the same characters.
2. Explain **source → URL parsing → sink → browser behavior** and identify dangerous locations.
3. Understand that an `<a href>` link can have different semantics from `<img src>`, CSS `url()`, or text content.
4. Use the JavaScript `URL` API and **scheme/origin/path allowlists** tailored to the use case.
5. Explain why **HTML escaping, URL encoding, and regex blocklists** do not replace URL scheme validation.
6. Eliminate `href="javascript:void(0)"` designs in favor of semantically proper buttons/links.
7. Combine server-side output encoding, HTML sanitizers, CSP, Trusted Types, authorization, and testing.
8. Distinguish related risks such as **open redirect, SSRF, CSS injection, XSS, and UI redress**.

## 2. What Does a URL Scheme Mean?

A typical URL consists of a scheme and other parts depending on the URL type:

~~~text
https://docs.example.test/help?topic=security#intro
^^^^^  ^^^^^^^^^^^^^^^^^
scheme authority (host)
~~~

`https:` specifies how a resource is accessed over HTTPS. URLs may use other schemes such as `mailto:`, `tel:`, `data:`, or `javascript:`; **each scheme carries different semantics depending on the API where it is used**.

For `javascript:`:

~~~text
javascript:alert(1)
^^^^^^^^^^ ^^^^^^^^
scheme     JavaScript source string
~~~

In supporting contexts, the browser does not handle this URL like loading an HTTP webpage. Exact behavior depends on the **navigation API, browser version, browsing context, CSP, sandboxing, and other restrictions**. A `javascript:` URL in a link attribute can become a script execution path when a user activates the link; do not assume every DOM attribute evaluates that string identically.

### 2.1. A JavaScript URL Is Not a Function Call in Application Source Code

Compare:

~~~javascript
// Developer hardcodes the action in code:
showHelp();

// A string; no behavior if merely stored or displayed:
const urlText = "javascript:alert(1)";
document.querySelector("#value").textContent = urlText;
~~~

In the second snippet, `urlText` is **merely text data**. Risk arises if it later reaches a sink with navigation/execution semantics:

~~~javascript
// RISKY: an externally controlled string becomes a link.
anchor.href = urlText;
~~~

Security analysis must identify **where the URL is actually used**, rather than simply searching for the word `javascript:` in a repository.

### 2.2. Normalization Does Not Imply Authorization

Browsers perform URL parsing and normalization. Scheme casing, whitespace, control characters, encoding, or host syntax may be handled differently from manual string comparisons. Therefore, never infer from leading characters whether a URL does or does not have a scheme.

An application should:

- Parse the URL with a **context-appropriate standard parser**.
- Check the `protocol` resolved by the parser.
- Select permitted schemes based on **business functionality**.
- Where required, verify `origin`, credentials, port, hostname, path, and resource permissions.
- Pass only policy-compliant URLs to the corresponding sink.

## 3. DOM-Based XSS Model from URL Source to Sink

A realistic example: users share a link allowing an arbitrary "help link" selection.

~~~text
GET /help?next=<untrusted URL>
             |
             v
URLSearchParams(location.search).get("next")
             |
             v
link.href = next
             |
             v
Viewer activates the link
             |
             v
Browser applies scheme + CSP/navigation policy
             |
             v
If javascript: and context allows:
Unintended JavaScript may execute
~~~

~~~mermaid
flowchart TD
    S["Source: query, message, API, CMS, storage"] --> P["URL parser and normalization"]
    P --> D{"Does app enforce a scheme policy?"}
    D -->|"No / flawed raw string check"| U["URL reaches navigation-capable sink"]
    U --> N{"Scheme and browser policy"}
    N -->|"javascript: handled as script"| X["XSS / script execution"]
    N -->|"Other or blocked"| O["Navigation or rejection"]
    D -->|"Use-case allowlist"| V["Verify https, origin, path, permissions"]
    V -->|"Pass"| L["Assign approved URL to sink"]
    V -->|"Fail"| R["Reject / safe fallback"]
~~~

**A `javascript:` URL does not execute automatically merely by being present in HTML.** With normal links, an interaction such as a click or corresponding navigation action is needed. Conversely, never rely on "the user has to click" to consider supplying script-executing links safe: attackers can lure victims into activating content, and UI flows may navigate automatically in certain paths.

### 3.1. Sources That Can Introduce Untrusted URLs

| Source | Example | Who can control it? |
| --- | --- | --- |
| URL query | `?redirect=...`, `?link=...` | Link creator or sharer. |
| URL fragment | `location.hash` | Link creator, router. |
| Form | "My website" input field | User filling out the form. |
| API/JSON | `profile.website`, `helpLink` | May be data saved by another user or aggregated by backend. |
| Database/CMS | Article links, footer, rich text | Editors, tenants, partners. |
| Browser storage | `localStorage.getItem("returnUrl")` | Same-origin scripts, state from prior sessions. |
| Cross-window message | `event.data.url` | Authenticated or unverified widgets/iframes/frames. |
| Markdown/HTML import | Links from uploaded documents | Document authors or content senders. |

**Data returned from a server API does not mean a URL is approved.** The backend might be echoing back a value a client submitted last week; the link consumer still needs to enforce the contract.

## 4. `javascript:` Across Different HTML Contexts

There is no rule saying "every place accepting a URL is a JavaScript execution sink." Review each element/attribute individually.

| Context | Example | Security note |
| --- | --- | --- |
| Link navigation | `<a href="javascript:...">` | A context capable of interpreting JavaScript URLs on activation, depending on browser/CSP. |
| Navigation API | `location.assign(untrustedUrl)` | Needs scheme/origin policy; some navigation contexts can handle `javascript:`. |
| Open window | `window.open(untrustedUrl)` | Caller controls the URL; browser restrictions vary by context; avoid out-of-policy schemes. |
| Form action | `<form action="...">` | Restrict destination and scheme; risk of sending data elsewhere; semantics vary by browser. |
| Frame navigation | `<iframe src="...">` | Especially sensitive to URLs/schemes carrying active content; behavior depends on browser/sandbox/CSP. |
| Image source | `<img src="javascript:...">` | Do not claim JavaScript URLs execute like links; modern browsers generally do not execute scripts from image sources. Still need an image URL policy. |
| CSS background image | `background-image: url("javascript:...")` | **Do not assume this executes JavaScript in modern browsers**; see dedicated CSS section. |
| Text display | `element.textContent = value` | Content renders as text; does not create a link or run JavaScript. |
| Rich HTML | `innerHTML = importedHtml` | Can create multiple elements and URL-bearing attributes; requires policy/sanitizer for the entire HTML. |

Key takeaway: **browser context and sink** determine behavior. Do not extrapolate "images don't execute scripts" to conclude `<a href>` or untrusted CMS HTML is safe.

### 4.1. Example of an HTML Link with a Disallowed Scheme

~~~html
<!-- UNSAFE if href comes from an unchecked user. -->
<a href="javascript:alert(1)">Open help</a>
~~~

`alert(1)` is solely an illustrative expression in a test environment; the point is showing how a **URL can become a JavaScript source**. In production, help links should point to internal pages or approved HTTPS addresses.

### 4.2. Do Not Confuse with Event Handlers

~~~html
<!-- Also risky, but this is an event-handler attribute, not a URL scheme. -->
<a href="/help" onclick="alert(1)">Help</a>
~~~

`onclick` is an **HTML event-handler sink**. `javascript:` is a **URL scheme**. Both can lead to script execution depending on policy, yet their **mechanisms and controls differ**.

### 4.3. Do Not Confuse with Script Tags or `eval`

~~~javascript
eval(untrustedText);
new Function(untrustedText)();
~~~

These are JavaScript code-evaluation sinks that **do not require a URL scheme**. If the product has no reason to execute dynamic code, eliminate them; scheme filtering does not address these sinks.

## 5. `javascript:` in the CSS and URLs Chapter: Understanding Practical Limits

This chapter covers **CSS and URLs**, yet one must not conclude that every `url(...)` syntax in CSS can execute `javascript:` code.

### 5.1. CSS `url()` in Modern Browsers

Example:

~~~css
/* Example of an invalid string for background images; discouraged. */
.card {
  background-image: url("javascript:alert(1)");
}
~~~

In **modern browsers**, CSS `url("javascript:...")` inside a property like `background-image` **is not executed as JavaScript code** via link navigation mechanics. Historical notes about legacy IE proprietary `expression()` or outdated engines **must not be mechanically applied to modern browsers**.

However, **that does not make user-controlled CSS safe**. CSS can still:

- Control layout, colors, sizing, overlays → **UI redress/phishing**.
- Cause the browser to request resources from external URLs under applicable conditions → **tracking or contextual information leaks**.
- Break layout, hide warnings, or create misleading click targets.
- Interact with HTML/DOM or other processing engines (such as HTML-to-PDF renderers) with their own resource policies.

**Recommendation:** If a feature only needs colors/backgrounds/images, use **class/theme tokens, asset IDs, or URL allowlists**; never accept raw stylesheets/CSS source from untrusted sources.

### 5.2. Distinguishing CSS URLs from HTML Link URLs

| Syntax | Primary interpreter | Primary defenses |
| --- | --- | --- |
| `<a href="...">` | URL/navigation parser | Scheme/destination allowlist, output context, complementary CSP. |
| `background-image: url(...)` | CSS parser + resource loader | Asset/URL policy, restricted CSS capabilities, resource/network policy. |
| `element.style.backgroundImage` | CSS property parser | Disallow raw declarations; map approved assets. |
| `innerHTML` with links and styles | HTML parser, then URL/CSS subcontexts | Structured rendering or HTML sanitizer + URL/CSS policies. |
| `textContent` | DOM text node | Literal display; never feed output back into another parser. |

**Common mistake:** seeing the `url` token in the CSS parser and lumping it together with `location.assign`. They are **two distinct execution contexts**.

## 6. Why Does HTML Escaping Not Block `javascript:`?

A developer might use a server-side template:

~~~html
<a href="{{userSuppliedUrl}}">Website</a>
~~~

A template engine configured for HTML-escaping protects quotes, `<`, and `>` from breaking attribute syntax in many situations. Yet if the value is:

~~~text
javascript:alert(1)
~~~

it does not need to insert quotes or new HTML tags. It is already a **URL with a disallowed scheme**.

| Measure | What does it protect? | What does it NOT protect? |
| --- | --- | --- |
| HTML attribute escaping | Keeps data from escaping attribute syntax during HTML serialization. | Does not decide whether a scheme is permitted to navigate. |
| `encodeURIComponent` | Encodes a query/path **component** according to its position. | Not a validator for an entire URL. |
| `CSS.escape` | Escapes selector identifiers/fragments per CSS grammar. | Does not function as a URL scheme allowlist. |
| URL parser | Identifies normalized scheme, host, origin, path. | Does not grant permission; requires policy over the parsed fields. |
| Scheme + origin allowlist | Accepts only URLs matching feature rules. | Does not replace resource authorization, redirect checks, or HTML output context. |
| CSP/Trusted Types | Reduces impact in supporting browsers/sinks. | Does not replace URL design and validation. |

**Proper defense combines both boundaries:** encode **correctly when serializing into an HTML attribute**, and validate **URL semantics for the intended purpose**.

### 6.1. Do Not Decode HTML Entities Yourself and Treat the Result as an Approved URL

HTML parsers decode entities inside attribute values before passing values into the DOM. If one validation layer inspects raw HTML strings while the browser consumes the value **after HTML entity decoding**, the two layers can disagree.

Do not build URL policies by matching raw HTML source. **Parse HTML structure properly**, extract URL values via sanitizer/DOM APIs, and check them with a URL parser at the usage boundary.

### 6.2. Do Not "Escape to Allow Every Scheme"

A `javascript:` URL does not become safe by quoting it, HTML-encoding a few characters, or assigning it to a JavaScript variable. If the application has no valid use case for that scheme, **reject it outright** and require a supported scheme.

## 7. Anti-Pattern: Blocklisting the String `javascript:`

An unreliable approach is:

~~~javascript
// DISCOURAGED: filtering substrings on raw input.
function looksSafe(rawUrl) {
  return !rawUrl.toLowerCase().includes("javascript:");
}
~~~

This fails to distinguish:

- Whether `javascript:` is the **scheme** or merely appears in the path/query/text.
- How the URL is parsed and normalized.
- Whether schemes **other than** `javascript:` suit the feature.
- Whether the URL sends users to an unauthorized origin or route.
- Whether input contains encoding, control characters, or whitespace handled specially by parsers.

For example, `https://docs.example.test/article?q=javascript%3Aalert` can be a **valid HTTPS address** merely containing a question about `javascript:` in its query string. Blocking every URL containing that substring breaks legitimate data.

Conversely, **blocklisting a single scheme is insufficient**: if the feature allows only HTTPS help links, then `data:`, `file:`, `blob:`, `ftp:`, and unsupported schemes all must be evaluated/rejected per policy.

### 7.1. Safer Alternative: Positive Allowlisting

For a "help documentation link" feature, define:

~~~text
Allowed scheme: https:
Allowed origins:
  https://docs.example.test
  https://support.example.test
Reject credentials in URL.
Reject URL longer than policy limit.
Optionally restrict path prefixes when product needs.
~~~

A **business-defined allowlist** is much easier to test than a blocklist trying to guess every potentially dangerous URL form.

## 8. JavaScript URL API: Checking Scheme and Origin Properly

JavaScript's `URL` API parses URLs and exposes properties like `protocol`, `origin`, `hostname`, `username`, `password`, `pathname`, and `searchParams`.

### 8.1. Example Allowing HTTPS to Specific Origins

~~~javascript
const ALLOWED_HELP_ORIGINS = new Set([
  "https://docs.example.test",
  "https://support.example.test"
]);

function parseHelpUrl(raw) {
  if (typeof raw !== "string" ||
      raw.length === 0 ||
      raw.length > 2048) {
    throw new TypeError("Invalid help URL");
  }

  let url;
  try {
    // No base: require caller to supply an absolute URL.
    url = new URL(raw);
  } catch {
    throw new TypeError("Malformed help URL");
  }

  if (url.protocol !== "https:") {
    throw new TypeError("Unsupported URL scheme");
  }
  if (!ALLOWED_HELP_ORIGINS.has(url.origin)) {
    throw new TypeError("Unapproved URL origin");
  }
  if (url.username !== "" || url.password !== "") {
    throw new TypeError("Credentials in URL are not allowed");
  }

  return url.href;
}

function setHelpLink(anchor, rawUrl) {
  const safeUrl = parseHelpUrl(rawUrl);
  anchor.href = safeUrl;
  anchor.textContent = "Open guide";
}
~~~

This is an example policy **allowing only HTTPS at two hypothetical origins**, not a rule forcing every product to use only two hosts.

**Strengths:**

1. `new URL(raw)` parses URLs per standard browser API, avoiding custom regex scheme parsers.
2. `url.protocol` is resolved by the parser; only `https:` is permitted.
3. `url.origin` includes normalized scheme + host + effective port; compared against an **origin allowlist**.
4. `username` and `password` are rejected to avoid misleading or credential-leaking URLs.
5. `href` assignment happens only **after validation**.
6. Link text is set via `textContent`, avoiding HTML parsing.

**Limitations:** URL parser + allowlist do not inspect **server-side redirects**, path-specific business contracts, or whether destination page content is trustworthy. If an allowlisted origin has an open redirect, the app might still route users through it to an unintended page. Threat-model against real behavior.

### 8.2. Why Not Use `hostname.includes` or Unbounded `endsWith`?

~~~javascript
// INSUFFICIENT: string checks can accept unintended hosts.
if (raw.includes("example.test")) {
  anchor.href = raw;
}
~~~

A URL merely **containing the text** "example.test" in its query, path, or userinfo does not mean the host belongs to that domain. Comparing `url.origin` against an allowlist is clear when only specific origins are permitted. If subdomains must be supported, write a hostname policy enforcing **DNS label boundaries** and handling ports/schemes/IDN properly; **do not broaden the default policy unless the product needs it**.

### 8.3. URL Userinfo and the Illusion of the "Right Domain"

A URL with an authority form:

~~~text
https://docs.example.test@other.example.test/path
~~~

has an actual hostname of `other.example.test`; `docs.example.test` sits in **userinfo**. A raw string prefix check can be fooled. `new URL(...)` provides parser-resolved `hostname`/`origin`, so the example policy rejects it.

## 9. Internal Routes: Pick Only Paths Within the Application

If the application only needs to navigate between internal screens, letting users submit raw absolute URLs is usually **excessively broad**. Prefer **route key → fixed path**.

~~~javascript
const ROUTES = Object.freeze({
  home: "/",
  account: "/account",
  help: "/help"
});

function navigateByKey(key) {
  if (!Object.hasOwn(ROUTES, key)) {
    throw new TypeError("Unsupported route");
  }
  location.assign(ROUTES[key]);
}
~~~

Users only choose `"account"`, never `javascript:` or external origins. **However**, a frontend route allowlist does not replace server authorization on `/account` or the APIs that page calls.

### 9.1. If Controlled Relative Routes Must Be Supported

~~~javascript
function parseInternalRoute(rawPath) {
  if (typeof rawPath !== "string" ||
      rawPath.length === 0 ||
      rawPath.length > 1024) {
    throw new TypeError("Invalid route");
  }

  const base = location.origin; // Origin of the current app.
  const parsed = new URL(rawPath, base);

  if (parsed.origin !== base ||
      (parsed.protocol !== "http:" &&
       parsed.protocol !== "https:") ||
      parsed.username !== "" ||
      parsed.password !== "") {
    throw new TypeError("External or unsupported route");
  }

  // Prefer restricting to real application routes/paths.
  const allowedPaths = new Set(["/", "/account", "/help"]);
  if (!allowedPaths.has(parsed.pathname)) {
    throw new TypeError("Unknown route");
  }

  return parsed.pathname + parsed.search + parsed.hash;
}
~~~

`new URL(rawPath, base)` can parse relative URLs, absolute URLs, or scheme-relative forms. The origin/policy check stops it from navigating to disallowed schemes. The path check demonstrates a **narrow route catalog**, while query/hash must be parsed per contract on the target page.

**Production note:** If the app runs behind a reverse proxy, subpath, or multiple origins, derive a trusted base origin from deployment configuration. Do not assume `document.baseURI` is always a fixed base if untrusted HTML can influence `<base>`.

### 9.2. Distinguish "Internal URL" from "Safe Action"

Even a same-origin URL can point to a sensitive or state-changing endpoint. If an action requires privileges, **the server must validate actor, target, method, and CSRF policy** for that context. Same-origin URLs are not proof of authorization.

## 10. `javascript:void(0)` Is a UI Design Anti-Pattern

In legacy frontend code, you may encounter:

~~~html
<a href="javascript:void(0)" onclick="openDialog()">
  Open dialog
</a>
~~~

`javascript:void(0)` was commonly used to stop a link from navigating when a developer only wanted a JavaScript action. This is a **design that should be replaced**, not automatic proof of XSS when the source is completely static and developer-controlled. Nevertheless, it mixes **URL/navigation semantics** with **UI actions**, complicates code review, can be blocked by CSP, and misuses semantic HTML.

### 10.1. Fix by Using a Button for Actions

~~~html
<button type="button" id="openDialog">
  Open dialog
</button>
~~~

~~~javascript
document.querySelector("#openDialog").addEventListener(
  "click",
  () => openDialog()
);
~~~

This is appropriate when an element **triggers an in-page action** rather than navigating. `<button>` provides keyboard and accessibility semantics, while the handler is a **fixed application-defined function**, not code fetched from a URL.

### 10.2. If the Element Navigates, Use a Real Link

~~~html
<a href="/help">Read guide</a>
~~~

A link should have a real destination. Do not replace every link with a button when the element's purpose is **navigating to a page**, as doing so breaks open-in-new-tab, copy-link, and expected accessibility behavior.

### 10.3. Avoid Client-Selected Handler Strings

Do not replace `javascript:void(0)` with a helper like:

~~~javascript
// DISCOURAGED: caller chooses which JS code runs.
function triggerAction(codeFromRequest) {
  new Function(codeFromRequest)();
}
~~~

If dynamic action selection is needed, use an **allowlisted enum/dispatch table**, plus actor/target/action authorization:

~~~javascript
const ACTIONS = Object.freeze({
  openHelp: () => openHelpPanel(),
  closeHelp: () => closeHelpPanel()
});

function triggerAction(name) {
  if (!Object.hasOwn(ACTIONS, name)) {
    throw new TypeError("Unsupported action");
  }
  ACTIONS[name]();
}
~~~

## 11. DOM Sinks: Assigning Links via Properties vs. Text

A URL may arrive from a profile, CMS, or message and get assigned directly to the DOM:

~~~javascript
// RISKY: href can receive javascript: or another origin.
const externalUrl = profile.website;
document.querySelector("#siteLink").href = externalUrl;
~~~

Fix:

~~~javascript
const link = document.querySelector("#siteLink");
link.href = parseHelpUrl(externalUrl);
link.textContent = "Approved website";
~~~

In this code, `parseHelpUrl` is a **very narrow policy for help links**; if handling a "personal website" across arbitrary HTTPS domains, use an appropriately evaluated policy rather than a misleading function name. The shared rule is **never assign raw URLs without validating scheme/destination**.

### 11.1. `setAttribute` Is Not Automatically Safe for Every Attribute

~~~javascript
// Still a URL sink, not a safe text sink.
link.setAttribute("href", raw);
~~~

`setAttribute("title", text)` has different semantics from `setAttribute("href", url)`. And `setAttribute("onclick", code)` is a distinct **event-handler sink** that should not receive external data. **Safety depends on attribute name, data contract, and the interpreter handling the value.**

### 11.2. Avoid Letting Clients Choose Attribute Names

~~~javascript
// Discouraged if attrName and value are client-chosen:
node.setAttribute(attrName, value);
~~~

If the goal is adding a tooltip, code selects `title`; if a link, code selects `href` and enforces URL policy; if a class/theme, use a class allowlist. **Clients must not choose arbitrary interpreter contexts.**

### 11.3. `innerHTML` Can Create Dangerous Links Even Without `<script>` Tags

~~~javascript
// DISCOURAGED: raw HTML from editor/CMS enters the HTML parser.
container.innerHTML = cmsHtml;
~~~

The HTML string can contain `<a href="...">`, event handlers, and other active attributes. Stripping literal `<script>` is insufficient. If rich HTML is truly required, use a sanitizer enforcing link URL and tag/attribute policies; even better, store a **structured document** and render via DOM APIs.

## 12. URL Query Data Differs from URL Destinations

Suppose a website lets users enter the search term "javascript scheme" and navigates to a search page. If you construct the URL using a **query parameter API**:

~~~javascript
const searchUrl = new URL("/search", location.origin);
searchUrl.searchParams.set("q", userQuery);
location.assign(searchUrl.href);
~~~

then `userQuery = "javascript:alert(1)"` stays inside a **query parameter value**. The destination URL's scheme remains `http:`/`https:` on the site's origin. This differs sharply from:

~~~javascript
// UNSAFE: user picks the entire navigation URL.
location.assign(userQuery);
~~~

**Do not apply a regex banning the word `javascript` to every text input.** If the feature searches security documentation, users may legitimately search for the exact string `javascript:alert(1)` as a query.

### 12.1. Which Layer Does `encodeURIComponent` Address?

`encodeURIComponent` is suitable for encoding a **URL component**, though with `URLSearchParams` the API handles serialization per query grammar automatically. It is not a **scheme validator** for complete URLs.

~~~javascript
const u = new URL("/search", location.origin);
u.searchParams.set("q", userQuery);
// No need to call encodeURIComponent manually before searchParams.set.
~~~

Encoding manually first and letting `URLSearchParams` encode again causes **double encoding** and parser mismatches when the backend decodes.

### 12.2. When Users Enter an External Link

That is a different use case. Do not pass the entire input through `encodeURIComponent` and call it sanitized; **parse it as a URL, verify scheme/destination**, and serialize the approved result.

## 13. Markdown and CMS: Link Syntax Also Produces URL-Bearing Attributes

Many systems let users write descriptions, articles, or guides in Markdown:

~~~markdown
[View guide](https://docs.example.test/help)
~~~

A Markdown renderer can output:

~~~html
<a href="https://docs.example.test/help">View guide</a>
~~~

If authors can choose arbitrary links, they can also enter:

~~~markdown
[Link to block](javascript:alert(1))
~~~

**Actual behavior depends on the Markdown library, version, sanitization settings, and browser.** Some renderers reject dangerous schemes; never assume every Markdown parser permits or blocks correctly in all cases.

### 13.1. Markdown Is a Structured Source, Not Merely Plain Text

A Markdown renderer can produce **links, images, and HTML**. If raw HTML is enabled, the surface expands to event attributes, iframes, and other tags. Recommended processing pipeline:

~~~text
Markdown user input
  -> Markdown parser / AST
  -> Link URL policy (scheme, origin, path)
  -> HTML component allowlist / sanitizer
  -> DOM or context-encoded HTML
~~~

For apps needing only basic formatting, convert AST nodes into **fixed DOM nodes**, keeping labels as text nodes and validating URLs at link/image nodes. There is no need to let users author full HTML.

### 13.2. Separate Policies for Links and Images

| Type | Common sink | Policy to consider |
| --- | --- | --- |
| Help link | `a[href]` | HTTPS to approved documentation origins. |
| External profile link | `a[href]` | HTTPS with scheme filtering, external-link notice if needed. |
| Contact link | `a[href]` with `mailto:`/`tel:` | Allow only if use case permits; validate contact info. |
| Image | `img[src]` or CSS background image | Asset catalog or HTTPS image origins, type/size limits. |
| Media embed | `iframe[src]` | Origin allowlist, sandbox/permissions/resource policies. |

A scheme valid in a **contact link** is not automatically valid in an **iframe, image, or form action**. Each sink has distinct semantics.

### 13.3. A Valid URL Is Not Necessarily a Permitted URL

A link with the `https:` scheme can still point to an out-of-policy site, phishing page, or private-data API. If the feature is "open help page," restrict origin/path rather than only blocking `javascript:`. If users write posts linking externally, define an explicit **policy for external links**.

## 14. CSS Injection and CSS `url()`: Practical Boundaries

In modern browsers, `background-image: url("javascript:...")` **is not a JavaScript execution vector equivalent to `<a href="javascript:...">`**. Do not carry outdated claims about legacy engines into modern browser security guidance.

Still, letting users customize raw CSS can cause:

- **CSS injection:** data alters CSS grammar, adding unintended properties or selectors.
- **UI redress:** obscuring notices, spoofing buttons, and changing layouts.
- **Resource requests/tracking:** loading external images/fonts depending on browser/CSP conditions.
- **Performance or accessibility issues:** complex selectors/layouts/animations degrading user experience.
- **Non-browser renderer risks:** PDF/email engines may have distinct resource capabilities.

### 14.1. Avoid Concatenating User Input into Stylesheets

~~~javascript
// DISCOURAGED: raw string becomes a CSS declaration.
styleElement.textContent =
  ".card { background: url(" + userValue + "); }";
~~~

Regardless of whether `javascript:` executes, this remains a **data → CSS syntax** path. When the feature needs only colors or background images, avoid dynamic CSS source.

### 14.2. Theme Tokens / Asset Catalog

~~~javascript
const THEMES = new Set(["light", "dark", "contrast"]);

function setTheme(root, theme) {
  if (!THEMES.has(theme)) {
    throw new TypeError("Unsupported theme");
  }

  root.classList.remove(
    "theme-light", "theme-dark", "theme-contrast"
  );
  root.classList.add("theme-" + theme);
}
~~~

~~~css
.theme-light { background-color: #ffffff; color: #111111; }
.theme-dark { background-color: #111111; color: #ffffff; }
.theme-contrast { background-color: #000000; color: #ffff00; }
~~~

Users pick only an **allowlisted theme name**, not arbitrary CSS properties, URLs, or selectors. For background images, map an asset ID to an app-managed URL inside a stylesheet or fixed component.

### 14.3. `CSS.escape` Is Not a URL Validator

`CSS.escape` protects **identifier fragments** when building CSS selectors. It does not check for `javascript:` or validate hostnames, and does not make an untrusted URL safe as a CSS value. Choose solutions per **exact interpreter**: CSS selector, CSS declaration, or URL/navigation.

## 15. Server-Side HTML: Attribute Escaping and Scheme Filtering

An HTML template might contain:

~~~html
<a href="{{userWebsite}}">Website</a>
~~~

If the template engine autoescapes properly for the HTML attribute context, it stops the value from breaking out of the attribute. However, `javascript:alert(1)` **needs no attribute breakout** to be interpreted as a scheme.

A safe workflow needs both:

1. **Parse and validate URL semantics** when accepting the value or right before passing it to the sink.
2. **Encode for the HTML attribute context** when serializing into HTML, or assign DOM properties after validation.

### 15.1. Data-First Instead of Raw String Concatenation

If an API returns:

~~~json
{
  "displayName": "Alice",
  "helpUrl": "https://docs.example.test/about"
}
~~~

the frontend can do:

~~~javascript
function renderHelpCard(target, model) {
  const section = document.createElement("section");
  const label = document.createElement("span");
  label.textContent = model.displayName;

  const anchor = document.createElement("a");
  anchor.href = parseHelpUrl(model.helpUrl);
  anchor.textContent = "Guide";

  section.append(label, anchor);
  target.replaceChildren(section);
}
~~~

Here `parseHelpUrl` is the allowlist function from section 8. **Link label and destination each have their own contract**. If the program must build HTML strings on the server, HTML escaping at serialization time is still mandatory—never concatenate raw external strings.

### 15.2. HTML Entity Decoding and Normalization

HTML parsers decode entities inside attribute values before the browser evaluates the URL. If one layer filters raw HTML source while the browser applies entity parsing and URL normalization at another layer, the two views can diverge.

Do not search/strip `javascript:` with regexes on HTML source. When permitting user HTML, use a **context-aware HTML parser/sanitizer** and a **URL policy** for valid attributes.

## 16. Sanitizers for Rich HTML: Controlling URL-Bearing Attributes

If HTML from a CMS/WYSIWYG editor must be accepted, a maintained HTML sanitizer can strip dangerous tags and attributes per policy. Illustrative DOMPurify example:

~~~javascript
import DOMPurify from "dompurify";

function sanitizeArticleHtml(raw) {
  if (typeof raw !== "string" || raw.length > 10000) {
    throw new TypeError("Invalid HTML");
  }

  return DOMPurify.sanitize(raw, {
    USE_PROFILES: { html: true },
    ALLOWED_TAGS: ["p", "strong", "em", "ul", "li", "a"],
    ALLOWED_ATTR: ["href"]
  });
}
~~~

This illustrates only a **narrow tag and attribute allowlist**. Permitting `href` also depends on the **sanitizer's URL scheme policy** in its version/configuration. If the product accepts help links only at two specific origins, add an **extra origin allowlist**, ideally via AST/DOM processing or a vetted hook.

**Never invent a "safe" regex for all HTML/URL syntax.** Do not enable flags allowing arbitrary URIs or unsafe attributes merely because valid content was rejected.

### 16.1. Never Concatenate Raw HTML After Sanitization

~~~javascript
// DISCOURAGED: new untrusted value appended after sanitizer.
container.innerHTML =
  sanitizeArticleHtml(cmsHtml) +
  "<p>" + userCaption + "</p>";
~~~

Fix using DOM construction for the caption:

~~~javascript
const caption = document.createElement("p");
caption.textContent = userCaption;
container.append(caption);
~~~

If using `innerHTML` for sanitized rich text, also account for **Trusted Types enforcement** and mutation risks after sanitization. When only plain text is needed, `textContent` remains superior.

### 16.2. Structured Content Is a Stronger Option

Instead of letting editors write arbitrary HTML:

~~~json
{
  "blocks": [
    {"type": "text", "value": "Read "},
    {"type": "link", "label": "guide", "target": "help"}
  ]
}
~~~

The application maps `target="help"` to `/help` or an approved origin, creates `<a>`, and uses a text node. Editors cannot pick arbitrary schemes or HTML grammar.

## 17. CSP Helps Reduce the Impact of JavaScript URLs

**Content Security Policy (CSP)** restricts script sources and other browser capabilities. In supporting contexts/browsers, `javascript:` URLs are treated as a form of **inline script execution** subject to `script-src` and active policy.

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'
~~~

This is an **illustrative policy**, not a complete production configuration. If `script-src` disallows `'unsafe-inline'` and the browser enforces the policy, many JavaScript URL executions from links are blocked.

**Do not add `'unsafe-inline'` merely to make a `href="javascript:void(0)"` button work again.** Fix the UI structure: use a `<button>` with an event listener in authorized script.

### 17.1. Relevant CSP Directives

| Directive | Role |
| --- | --- |
| `script-src` | Restricts script sources/execution, including inline JS per policy. |
| `base-uri` | Restricts setting a base URL for relative resource resolution. |
| `form-action` | Restricts form submission targets. |
| `img-src` | Limits image sources. |
| `font-src` | Limits font sources. |
| `style-src` | Limits stylesheet sources and certain inline styles. |
| `frame-src` / `frame-ancestors` | Controls embedding in both directions. |

No directive in this table **verifies roles/tenants, allows or denies paths per business logic**, or replaces scheme/origin parsing.

### 17.2. Report-Only and Browser Verification

If an app has legacy inline handlers, deploying CSP may need a Report-Only phase to discover code string-evaluation dependencies, followed by enforcement tested across target browsers. CSP reports can contain URLs/referrers tied to personal data: **minimize what gets logged**.

## 18. Trusted Types Is Not a Validator for Every Link

**Trusted Types** helps curb passing raw strings into a set of DOM injection sinks—such as HTML/script-related sinks—in enforcing browsers, requiring values from policies like `TrustedHTML` or `TrustedScriptURL` depending on the sink and API.

However, do not assume:

- Trusted Types automatically rejects every `anchor.href = "javascript:..."`;
- a weak policy creating `TrustedHTML` can replace business URL allowlists;
- a DOM sink accepting a "trusted" value means the user is authorized for the resource;
- CSP/Trusted Types share identical support and coverage across every browser.

**Combined strategy:** URL parser + scheme/origin allowlist for links; sanitizer or structured rendering for HTML; CSP/Trusted Types as defense-in-depth at applicable sinks.

## 19. Other Schemes: Do Not Block Only `javascript:`

If a feature allows only HTTPS, reject **every scheme outside the allowlist**, not just one string.

| Scheme | Common use case | Policy decision |
| --- | --- | --- |
| `https:` | Web link | Allow when matching origin/path, permissions, and destination policy. |
| `http:` | Non-TLS web | Reject if product requires HTTPS. |
| `javascript:` | Script via URL in supporting navigation contexts | Do not accept from untrusted links; use fixed code actions. |
| `data:` | Content embedded in URL | Inspect MIME/type and sink; disallow broadly in navigation/iframes. |
| `blob:` | Blob resources, file previews | Evaluate blob provenance, content type, lifetime, sandbox. |
| `file:` | File resources | Typically reject in ordinary web apps. |
| `mailto:` | Compose email | Allow only in contact link features; validate contact. |
| `tel:` | Place phone call | Allow only if product requires it and validate number per contract. |
| Custom schemes | Deep links to other apps | Evaluate separately, allowlist explicitly, never accept implicitly. |

### 19.1. `data:` and `blob:` Depend on Embedding Context

`data:` can carry HTML, images, or other data types. The same content behaves differently inside `<img>` versus an iframe/navigation. `blob:` likewise does not guarantee safety if the blob source or rendering context permits execution. Check **scheme + MIME + sink + browser behavior**.

### 19.2. Allow Email or Phone Links Per Field

An "official website" field may require HTTPS; a "contact email" field may allow `mailto:`. Never write a single catch-all `isSafeUrl` helper across all components. Function names and policies should reflect **concrete use cases**, such as `parseHelpUrl`, `parseContactLink`, and `parseAvatarUrl`.

## 20. Open Redirect, SSRF, and UI Redress: Adjacent Risks

### 20.1. Open Redirect Differs from JavaScript-Scheme XSS

~~~text
https://app.example.test/redirect?next=https://untrusted.example.test
~~~

If server/frontend redirects fail to constrain destinations, users can be routed to out-of-policy sites. Without controls, this is an **open redirect**. It **does not automatically equal script execution**, yet it can assist phishing or bypass link rules.

Even an allowlisted HTTPS origin can expose a redirect endpoint leading elsewhere; depending on the use case, inspect redirect chains, restrict to route catalogs, or display external-link warnings.

### 20.2. SSRF Occurs Only When the Backend Fetches URLs

If a user supplies a URL to a metadata, image-fetching, or HTML-to-PDF service, the value goes to a **server HTTP client**, not browser navigation. That demands SSRF controls: scheme, DNS/IP/resolution, redirects, network ACLs, and process privileges. Do not claim the backend HTTP client "executes `javascript:` like a browser"; the interpreters differ.

### 20.3. CSS UI Redress Must Also Be Evaluated

User-controlled CSS can hide warnings, create fake layouts, or reposition buttons. This can constitute **UI redress** even when JavaScript URLs inside CSS do not execute. Use component/theme catalogs, restrict CSS capabilities, and inspect output in real browsers/PDF clients.

## 21. Frontend Frameworks: Text Escaping Differs from URL Policies

Safe-by-default text interpolation in many frameworks does not mean every URL binding complies with business policy.

### 21.1. React

~~~jsx
function HelpLink({ inputUrl }) {
  const approved = parseHelpUrl(inputUrl);
  return <a href={approved}>Open guide</a>;
}
~~~

Frameworks may apply certain URL guardrails depending on version, yet **the application still must enforce origin/path/scheme per use case**. If `inputUrl` comes from an API/route/user profile, never skip validation merely because the prop passes through JSX.

### 21.2. Vue

~~~vue
<template>
  <a :href="approvedHelpUrl">Open guide</a>
</template>
~~~

`approvedHelpUrl` must come from a URL policy rather than copying raw queries. With `v-html` or WYSIWYG data, also add an HTML sanitizer/structured renderer.

### 21.3. Angular

Angular applies built-in sanitization to several binding contexts, yet **bypass trust** APIs can mark untrusted data as safe. Never call bypass methods such as `bypassSecurityTrustUrl` on raw user URLs just to silence warnings. Verify framework version and destination policies independently.

### 21.4. Svelte and Other Libraries

An `href` attribute, `window.open`, or raw HTML feature may receive values via props/stores. During review, trace **source → state → component → URL sink**. Router/link helpers may parse URLs without knowing **which origins the business approves**.

## 22. Test Matrix for Schemes, Normalization, and Contexts

| Test case | Input / location | Expected |
| --- | --- | --- |
| Valid HTTPS | `https://docs.example.test/help` | `parseHelpUrl` accepts. |
| Disallowed origin | `https://other.example.test/help` | Rejected. |
| URL with userinfo | `https://docs.example.test@other.example.test/path` | Rejected; parser sees true host. |
| JavaScript scheme | `javascript:alert(1)` | Rejected before `href`/navigation. |
| Mixed-case scheme | `JaVaScRiPt:alert(1)` | Rejected after URL parsing. |
| Unsupported schemes | `data:`, `file:`, `ftp:` | Rejected under HTTPS allowlist. |
| Relative URL | `/help` passed to absolute-URL-only validator | Rejected; handled by separate internal route policy. |
| Scheme-relative | `//other.example.test/path` | Cannot bypass internal origin check. |
| String in query | `https://docs.example.test/help?q=javascript%3A` | Not rejected merely for keyword in query, if destination policy allows. |
| Domain in userinfo | `https://docs.example.test@other.example.test/` | Do not use raw prefix checks. |
| HTML-entity-like string | URL inside HTML attribute/Markdown | HTML parser and URL policy handle respective layers. |
| Oversized value | Thousands of characters | Rejected per field limit. |
| Asset from CSS | `url(javascript:...)` in background | Do not label as browser JS execution without proof; check CSS/resource policy. |
| Markdown link | User authors `javascript:` link | Renderer produces no out-of-policy executable link. |
| CSP test | Script link in test fixture | Appropriate policy blocks in supporting browsers; do not drop URL validation. |
| Cross-tenant | Internal link picks another tenant's resource | Backend denies via authorization. |
| Redirect | Allowed origin redirects to external page | Redirect chain/notification policy enforced. |

### 22.1. Unit Testing the URL Allowlist Function

~~~javascript
function mustReject(input) {
  let didReject = false;
  try {
    parseHelpUrl(input);
  } catch (error) {
    if (error instanceof TypeError) didReject = true;
  }
  if (!didReject) {
    throw new Error("URL should have been rejected");
  }
}

function testHelpUrlPolicy() {
  const good = parseHelpUrl("https://docs.example.test/help");
  if (good !== "https://docs.example.test/help") {
    throw new Error("Unexpected normalization");
  }

  for (const bad of [
    "javascript:alert(1)",
    "JaVaScRiPt:alert(1)",
    "data:text/html,hello",
    "https://other.example.test/help",
    "https://docs.example.test@other.example.test/help",
    "/help",
    "//other.example.test/help"
  ]) {
    mustReject(bad);
  }
}
~~~

This test verifies the **policy function** without executing any JavaScript URL. Pair it with real browser integration tests to verify link DOM, CSP enforcement, and CMS/Markdown paths.

### 22.2. Text Containing `javascript:` Remains Valid Data

~~~javascript
function testSearchQueryIsData() {
  const query = "javascript:alert(1)";
  const url = new URL("/search", "https://app.example.test");
  url.searchParams.set("q", query);

  if (url.protocol !== "https:") {
    throw new Error("Scheme changed");
  }
  if (url.searchParams.get("q") !== query) {
    throw new Error("Query changed");
  }
}
~~~

This demonstrates **avoiding false positives**: users can search for a URL scheme without navigating to that scheme.

### 22.3. Browser Tests Must Verify Real Policy, Not Just Absence of Alerts

In Playwright or a browser test harness, feed a disallowed URL into a fixture and verify:

- The link **does not exist** or holds only an allowlisted `href`.
- No unintended navigation/events happen on interaction.
- Browser CSP enforcement matches configuration on target browsers.
- URLs inside Markdown/HTML rich text are processed by the sanitizer.
- Text containing `javascript:` still displays verbatim via `textContent`.
- No side effects affect routes, authz, or another tenant's resources.

Never test against unauthorized systems; use isolated fixtures and mock data.

## 23. Code Review Workflow

A reviewer can follow this diagram:

~~~text
Input source (URL / form / CMS / API / DB / postMessage)
       |
       v
Parse URL per contract
       |
       v
Scheme allowlist + destination/origin/path checks
       |
       v
Authorization for action/resource if needed
       |
       v
HTML attribute encoding / DOM property assignment
       |
       v
Browser navigation or resource loading
       |
       v
CSP / monitoring / regression tests
~~~

Key questions:

1. Is the input a **URL destination** or merely **text/query** containing URL-like words?
2. Can the source be modified by another user or lower-privileged editor?
3. Is it parsed with `new URL` instead of regex/raw string prefixes?
4. Is `protocol` checked strictly, allowlisting only schemes actually required?
5. Are origin, credentials, port, path, and redirects checked per contract?
6. Are links serialized with HTML escaping and without raw `innerHTML`?
7. Do CMS/Markdown pipelines generate URL-bearing attributes through another renderer?
8. Are links, images, iframes, forms, CSS images, and server-side fetches differentiated?
9. Can `javascript:void(0)` be replaced by a semantic button?
10. Are CSP/Trusted Types genuinely enforced on product-supported browsers?
11. Are database-stored links re-checked when scheme policies change?
12. Does the server enforce authorization on resources referenced by URLs?

**When fixing a sink, inspect every call path sharing the helper.** A URL validated in controller A does not guarantee worker B or component C reuses it safely in another context.

## 24. Common Misconceptions

**"Every string containing `javascript:` is XSS."** No. A string inside text or a query parameter is not automatically a navigation URL scheme.

**"HTML escaping already solves `href`."** No. It preserves HTML structure, not whether a scheme is allowed to execute.

**"Just `encodeURIComponent` the whole URL."** No. That is an encoder for URL components, not a scheme validator.

**"A regex blocking literal `javascript:` is enough."** No. Let a URL parser resolve the scheme, enforce origin/path allowlists, and handle normalization.

**"CSS `background-image: url(javascript:...)` runs JS like `href`."** Not in modern browser models. CSS carries different risks and should not be mislabeled.

**"Every `src` is like `href`."** No. Image, iframe, script, and navigation URLs have distinct sink semantics.

**"`javascript:void(0)` is the standard way to make a button."** Discouraged. A `<button>` with an event listener is cleaner semantic UI.

**"CSP replaces URL validation."** No. CSP reduces impact in some cases; it does not validate destinations, authorization, or all browsers.

**"Trusted Types automatically validates `anchor.href`."** Do not treat it as a general scheme validator.

**"HTTPS URLs are automatically safe."** Untrusted origins, redirects/phishing, tracking, or backend SSRF can still pose problems.

**"Markdown only contains text."** Markdown parsers can emit HTML links; policies for link destinations and raw HTML are needed.

**"A sanitizer decides every link's permissions."** Sanitizers target HTML safety; business permissions belong to the application.

**"If a test doesn't trigger `alert`, there's no risk."** You must test the right sink/context, CSP enforcement, link destinations, and side effects.

## 25. Pre-Merge Checklist

1. **Source inventory:** URLs from queries, forms, CMS, databases, Markdown, APIs, storage, messages?
2. **Type/usage:** Display text or URL for navigation/resource loading?
3. **Parser:** Using a URL API matching the base/absolute URL contract?
4. **Scheme:** Positive allowlist, denying `javascript:` by default for user links?
5. **Origin/path:** Explicitly constrained per business purpose?
6. **Credentials/port:** URL userinfo and ports rejected or explicitly governed?
7. **String semantics:** Text `javascript:` in queries distinguished from URL schemes?
8. **HTML escaping:** Properly encoded for attribute context when rendered server-side?
9. **DOM:** `href` receives only approved URLs; labels use text nodes?
10. **CSS:** Theme/asset allowlists used instead of user-supplied raw CSS?
11. **Markdown/rich text:** Parser/sanitizer checks link schemes and active HTML?
12. **CSP:** Appropriate script/resource policy without enabling `unsafe-inline` for legacy links?
13. **Trusted Types:** No trust-bypass policies or treating TT as a global URL filter?
14. **Frameworks:** Props/stores traced to `href`/navigation/raw HTML sinks?
15. **External redirects:** Policy in place if an allowlisted origin redirects to another domain?
16. **SSRF/PDF:** If server fetches URLs, dedicated network/file/resolver policies?
17. **Authorization:** Server verifies actor/tenant/resource/action, not trusting internal URLs?
18. **Tests:** Allowed/denied schemes, mixed case, userinfo, protocol-relative, and text cases covered?
19. **Failures:** On URL parse failure, reject rather than falling back to raw input?
20. **Monitoring:** Auditing/telemetry on CSP/URL rejections without logging secrets?
21. **Browser matrix:** Behavior verified across real target browsers and engines?
22. **Stored data:** Legacy stored links re-validated at point of use?

## 26. Self-Assessment Questions

**Question 1.** Why can `<a href="javascript:alert(1)">` be an XSS risk while a text node with the same string is not?

**Answer:** Link `href` carries navigation semantics; in supporting browser/policy contexts, `javascript:` can be evaluated as script when activated. `textContent` renders characters strictly as plain text.

**Question 2.** Does HTML attribute escaping automatically block `javascript:`?

**Answer:** No. `javascript:...` needs no quotes or HTML syntax breakout. A URL parser and scheme allowlist are required.

**Question 3.** Why should CSS `url(javascript:...)` not be called a JS execution path equivalent to links in modern browsers?

**Answer:** CSS image resource loading and link navigation are distinct sinks. Modern browsers do not execute JavaScript URLs via CSS `background-image` the way links do; CSS injection, resource loading, and UI redress still need controls.

**Question 4.** Is `new URL(raw).protocol === "https:"` sufficient to assign `href` on a help documentation link?

**Answer:** Not if the product permits only specific help origins/paths. Origin/credentials/port/path policies—and potentially redirect chains—are also needed.

**Question 5.** Why does `raw.includes("example.test")` not prove the hostname is valid?

**Answer:** That string can appear in the query, path, or userinfo. Use a URL parser to extract `hostname`/`origin` and compare against an allowlist.

**Question 6.** What should replace `href="javascript:void(0)"` for a button opening a modal?

**Answer:** `<button type="button">` with an event listener invoking a fixed function. If real navigation is intended, use a link to a valid URL.

**Question 7.** Should users be forbidden from searching for `javascript:alert(1)` in a search box?

**Answer:** Not by default. If it is query text serialized via `URLSearchParams`, the destination URL's scheme is unchanged. Render results using safe sinks.

**Question 8.** Can a Markdown renderer produce a `javascript:` link without a `<script>` tag?

**Answer:** Potentially, depending on engine/configuration. Inspect URL-bearing attributes and sanitize per HTML/link policy; stripping `<script>` alone is insufficient.

**Question 9.** CSP blocks JavaScript URLs on the test browser; is that enough to drop URL validation?

**Answer:** No. CSP is defense in depth; it does not check origin/path/authorization and can vary by browser/policy.

**Question 10.** Backend uses HTTPS to fetch a URL preview; what risk differs from browser XSS?

**Answer:** That is a server-side request boundary requiring SSRF controls and network/file permissions. Do not assume an HTTP client evaluates JavaScript URLs like browser navigation.

## 27. Takeaways

**`javascript:` is a special URL scheme capable of carrying JavaScript source into certain browser navigation contexts.** The risk lies not in the string appearing in text, logs, or queries, but in the **path from untrusted data to a navigation/URL sink capable of interpreting it as code**. Distinguish this clearly from CSS `url()` in modern browsers.

**Effective defense is URL parsing + use-case scheme/destination allowlisting before assigning values to sinks**, combined with HTML attribute escaping, safe DOM/Markdown rendering, CSP, Trusted Types, resource bounds, and authorization. For UI actions, prefer **`<button>` + event listener** over `href="javascript:void(0)"`. The guiding principle of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** is **never letting data from less-trusted sources decide execution syntax, navigation destinations, or interpreter privileges**.
