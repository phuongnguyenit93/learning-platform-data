# Find output sink: locating where data is interpreted in code review

## 1. What is “Find output sink”?

In application security, a **sink** is a location where data enters an API, component, or interpreter whose **behavior depends on how that data is interpreted**. An **output sink** in the narrow sense is where an application emits data to **HTML, DOM, JavaScript, CSS, URLs, HTTP responses, logs, emails, PDFs, or file exports**. In the broader context of injection, it is also necessary to distinguish *execution/query sinks* such as SQL drivers, shells, LDAP/XPath parsers, template compilers, and AI tool-invocation APIs.

The lesson **“Find output sink”** belongs to the **Code review** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. Within the scope of studying injection when untrusted data is interpreted as commands, queries, or executable syntax, the lesson focuses on **pinpointing the exact consumption point** and identifying **the final parser/context** that determines whether data can become dangerous syntax. Related areas include SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection; corresponding defenses are parameterization, typed APIs, validation, output encoding, and context-specific separation of data from instructions.

A string such as `<b>Hello</b>` can:

- Be **ordinary text** if assigned via `element.textContent`.
- Become **HTML markup** if assigned via `element.innerHTML`.
- Be **JSON data** if returned via a JSON serializer; yet the frontend might feed it into `innerHTML`.
- Be **log content** if passed to a structured logger, then pose risk in an HTML log viewer.
- Become **template source** if passed into a template compilation function.

**For the exact same input, risk varies by sink and the complete data path.**

### Learning objectives

After this lesson, learners will be able to:

1. Define output sink, parsing context, source, propagation, and trust boundary.
2. Inventory DOM/HTML/JS/CSS/URL, server template, API response, log/export, and execution sinks requiring review.
3. Trace untrusted data across multiple functions, frameworks, databases, and services to the final sink.
4. Distinguish **safe text/data APIs** from **raw source APIs** such as `innerHTML` or runtime template compilation.
5. Choose output encoding/serialization, allowlists, and sanitizers suited to each context.
6. Inspect SSR/hydration, HTML-embedded JSON, HTML attributes, link URLs, and rich text.
7. Detect secondary flaws when data from logs, CSV, email, or backends enters another parser.
8. Write evidence-backed review findings and test oracles verifying data remains data.
9. Avoid false positives: never assume every string interpolation is bad or every HTML escape is sufficient to conclude safety.
10. Separate injection, authorization, and privacy as properties that must be tested **independently**.

## 2. The source → propagation → output sink model

```mermaid
flowchart TD
  A["Sources: HTTP, queue, DB, webhook, LLM output"] --> B["Decode, validate, transform, concatenate"]
  B --> C{"Final sink?"}
  C -->|"DOM text / JSON value"| D["Data API: preserves value role"]
  C -->|"HTML / JS / CSS parser"| E["Markup / code grammar"]
  C -->|"URL navigation / iframe"| F["Scheme, origin, URL policy"]
  C -->|"Log / CSV / email / PDF"| G["Secondary consumer parser"]
  C -->|"SQL / shell / template / tools"| H["Execution/query grammar"]
  D --> I["Review permissions, privacy, and downstream consumers"]
  E --> J["Safe sink, context encoding, sanitization"]
  F --> K["Typed URL + allowlist + authorization"]
  G --> L["Redaction + sink-specific serialization"]
  H --> M["Binding, fixed commands, trusted templates"]
```

Finding vulnerabilities is not “searching for payload-like strings”, but answering **where data originates, how it is transformed, and where it is interpreted**.

Example of a multi-layer flaw:

```text
Request query: message
  -> API validator
  -> database.error_message
  -> GraphQL errors[].message
  -> frontend error component
  -> element.innerHTML
  -> browser HTML parser
```

Suppose the backend properly returns `application/json`. An injection boundary **still arises in the frontend** if the JSON string is fed into an HTML-parsing sink.

### Four questions before concluding

1. **Taint/provenance:** can the value originate from an untrusted source?
2. **Interpreter:** which sink parses the value, and under what grammar/context?
3. **Control:** which characters/fields can an attacker control before the sink?
4. **Defense:** do binding, encoding, sanitization, allowlisting, and permission checks actually occur **before the final sink**?

## 3. Mapping sinks by language and application layer

| Layer | Things to look for | Primary risk |
| --- | --- | --- |
| DOM HTML | `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` | DOM XSS/HTML injection |
| DOM text | `textContent`, `createTextNode` | Usually safe from HTML parsing; privacy still matters |
| JS evaluation | `eval`, `Function`, timers taking source strings | Runtime-dependent code execution |
| URL/navigation | `location.href`, `location.assign`, `window.open`, `href`, `src` | Open redirect, unsafe schemes, URL-based XSS |
| Iframe/document | `srcdoc`, dynamic `iframe` contents | HTML document injection |
| Server HTML | Raw template output, `renderString`, raw concatenation | Reflected/stored XSS, SSTI depending on engine |
| SPA frameworks | React raw HTML, Vue `v-html`, Angular trust bypass | Bypasses default escaping |
| CSS | `style` strings, dynamic stylesheets, selector strings | Style injection, resource/privacy impacts |
| JSON/API | Raw HTTP responses, JSONP, custom serializers | MIME confusion, downstream rendering |
| Logging | String logs, HTML viewers, SIEM/exports | Log forging, stored XSS, secret leakage |
| File exports | CSV/Excel/PDF/HTML emails | Formula injection, markup/URL interpretation |
| SQL/NoSQL | Raw query strings/filter operators | Query injection if data becomes grammar |
| Process | Shell command strings, dynamic executables/flags | OS command/argument injection |
| LDAP/XPath/template | Filter/expression/template compilation | Grammar injection |
| AI tools | Prompts/retrieval/tool commands from retrieved content | Prompt injection and unauthorized actions |

An **output sink is not always dangerous**. Conversely, a seemingly “safe” API like a JSON serializer can still feed data into **another sink downstream**.

### Places where sinks commonly hide

- Wrappers: `renderHtml`, `showToast`, `formatError`, `safeLog`.
- UI components taking props like `html`, `raw`, `content`, `dangerouslySetInnerHTML`.
- Server-side template partials/macros and custom filters.
- Email/report builders constructing HTML source.
- Plugins, CMS rich-text renderers, Markdown → HTML converters.
- Telemetry dashboards displaying data stored months earlier.
- Frontend code accessing `elementRef.nativeElement` or manipulating the DOM manually.

## 4. Data sources extend beyond the active request

Sources that must be treated as **low-trust** until proven otherwise:

- URL queries, paths, fragments, form bodies, JSON, HTTP headers, cookies.
- Filenames, upload metadata, user-supplied documents and contents.
- Records read from DBs if fields were created earlier by users/tenants/providers.
- Queue events, webhook payloads, search-index snippets, and third-party API responses.
- Stack traces, exception messages, and process stdout/stderr.
- LLM outputs, retrieved documents, and tool responses.
- Log records or support tickets containing raw request data.
- Dynamic configs, translation strings, or CMS templates editable by lower-privileged actors.

**Stored data can still be untrusted data.** A comment saved safely via parameterized SQL does not prove rendering that comment in an admin dashboard is safe.

### Distinguishing untrusted from sensitive

- **Untrusted:** callers can alter content; must be prevented from becoming syntax.
- **Sensitive:** contains PII, tokens, or secrets; requires permission checks and exposure limits.
- **Trusted code/config:** managed by authorized teams with integrity controls.
- **Authorized resource:** access rights evaluated for the current principal/tenant.

A single value can be both untrusted and sensitive. **Output encoding does not fix unauthorized data leaks**, and authorization does not block HTML injection inside legitimately viewed data.

## 5. Finding output sinks with text search and code navigation

Start at APIs that **interpret strings as source**, then trace backward to callers.

```sh
# Patterns for scoping only; not a complete detector.
rg -n 'innerHTML|outerHTML|insertAdjacentHTML|document\.write|srcdoc'
rg -n 'dangerouslySetInnerHTML|v-html|bypassSecurityTrustHtml'
rg -n 'eval\(|new Function|renderString|from_string|safe\b|raw\b'
rg -n 'location\.href|location\.assign|window\.open|setAttribute\('
rg -n 'res\.send|Response\(|HTMLResponse|text/html|application/problem\+json'
rg -n 'logger\.|console\.|writeFile|csv|spreadsheet|pdf|email'
rg -n 'query\(|execute\(|shell:\s*true|shell=True|ProcessBuilder'
```

These patterns may catch test fixtures, comments, or safe usages. **Search hits are candidates to read, not confirmed vulnerabilities.** Wrapper names absent from the regex can also conceal sinks.

### Candidate investigation process

1. Read the **API signature** and identify the sink's actual parser.
2. Trace variables/props from the sink back to every caller that could introduce external input.
3. Inspect transformations: decode, normalize, parse, escape, sanitize, concatenate.
4. Check for **bypass branches**, conditional rendering, or raw fallbacks.
5. Check whether frameworks/plugins apply autoescaping, sanitizers, or special policies.
6. Follow data after the sink: caches, exports, storage, browser navigation.
7. Record evidence and a benign test case with a clear oracle.

Do not read only the line `innerHTML = value`; you must know where `value` originated, whether anything changed it post-sanitization, and what context the sink occupies.

## 6. How do AST and taint analysis help?

**AST** identifies source-code constructs more accurately than text search; **taint analysis** tracks data from sources across transformations to sinks.

```text
Source: req.query.message
  -> sanitizer? (valid for HTML?)
  -> buildHtml(message)
  -> component.props.html
  -> DOM innerHTML

Report:
  untrusted source -> propagation -> HTML parser sink
```

What needs modeling in static analysis:

- Sources: HTTP fields, message buses, DB stored text, third-party data.
- Propagators: assignments, concat, interpolation, formatting, collection joins, return values.
- Sinks: HTML parse APIs, JS execution, dynamic URL navigation, template compilation, shell/SQL.
- Sanitizers: **context-specific**, potentially with ordering and scope constraints.
- Validators: type/range/enum/URL-origin policies, not synonymous with output encoding.
- Trust boundaries: server/client, service-to-service, sanitized/unsanitized state.

### False negative example

```js
function prepare(text) {
  return "<section>" + text + "</section>";
}

function display(node, html) {
  node.innerHTML = html;
}

display(container, prepare(apiData.message));
```

A rule looking only for `innerHTML = req.query.foo` misses this flow due to two helpers. Interprocedural taint/data flow finds it better, though reviewers must still confirm which callers actually reach the sink.

### False positive example

```js
const html = "<p>Completed</p>"; // Trusted constant.
node.innerHTML = html;
```

A parser sink exists, yet there is no untrusted input in the HTML source in this snippet; flagging “user-controlled XSS” solely from seeing `innerHTML` lacks foundation. Reviewers can still suggest DOM APIs/Trusted Types as hardening.

## 7. Output encoding must match context, not source

Input reaching the same HTML page can sit in different **contexts**:

| Context | Position example | Preferred choice |
| --- | --- | --- |
| HTML text | `<p>USER</p>` | Autoescaped template text / `textContent` |
| HTML attribute | `<div title="USER">` | DOM `setAttribute` with fixed attribute name; appropriate template escaping |
| URL in attribute | `<a href="USER">` | URL parser, scheme/origin policy, then property/attribute API |
| JavaScript source | `<script>const x = 'USER'</script>` | Never interpolate user data into JS source; fetch via JSON endpoint |
| CSS value/source | `style="width: USER"` | Typed properties/enums, numeric ranges, CSS APIs |
| JSON HTTP body | `application/json` | JSON serializer, never build response strings manually |
| JSON in HTML script | `<script type="application/json">…</script>` | Raw-text-safe serialization or avoid inline bootstrapping |
| CSV cell | Spreadsheet opening CSV | CSV quoting **and** formula policy |
| Shell/SQL/template | Interpreter source | Argument lists/binding/trusted templates, never HTML escape |

### Why one `escapeHtml` function cannot solve everything

HTML text, HTML attributes, JavaScript strings, CSS values, URLs, and spreadsheet formulas have **different grammars**. Passing HTML-escaped output into SQL or a shell is unsafe. Conversely, properly encoding a URL component does not verify the URL has an allowed scheme or origin.

**Prefer APIs keeping data separate from source.** When source must be constructed, encoding/sanitization must match the final context and be tested on the actual parser.

## 8. Browser DOM: distinguishing safe text sinks from HTML parsers

### Anti-pattern: data becomes HTML source

```js
function renderSearchResult(target, query) {
  // UNSAFE with untrusted query.
  target.innerHTML =
    "<p>Not found: " + query + "</p>";
}
```

### Right way: build elements and text nodes

```js
export function renderSearchResult(target, rawQuery) {
  if (typeof rawQuery !== "string") {
    throw new TypeError("INVALID_QUERY");
  }

  const p = document.createElement("p");
  p.textContent = "Not found: " + rawQuery;
  target.replaceChildren(p);
}
```

The browser places `rawQuery` inside a **text node**; characters resembling HTML tags create no new elements.

### APIs to classify

| API | Interprets string as | Assessment |
| --- | --- | --- |
| `textContent` | Text | Suitable for untrusted text |
| `document.createTextNode` | Text | Suitable for untrusted text |
| `innerText` | Rendered text/DOM-dependent semantics | Do not use as a universal security primitive |
| `innerHTML` | HTML source | Dangerous if raw input enters |
| `outerHTML` | HTML source | Same risk class |
| `insertAdjacentHTML` | HTML source | Same risk class |
| `document.write` | HTML document source | Dangerous with untrusted input |
| `createElement` | Element name from argument | Pick tags only from trusted registry |
| `setAttribute` | Attribute value with name-dependent semantics | Fixed name; check URL/event/style context |
| `DOMParser.parseFromString` | Parser for chosen MIME | Parsed document can contain dangerous nodes |
| `iframe.srcdoc` | HTML document source | Never pass raw input |

**`setAttribute` is not a “safe sink for all attribute types”.** Setting `href`, `src`, `style`, or `on...` carries different semantics than `title`/`aria-label`. Review by attribute name and consumer usage.

## 9. JSON APIs can be safe, yet frontends still create DOM XSS

Backend serializes an object as JSON:

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "message": "<b>invalid value</b>"
  }
}
```

If the API returns `Content-Type: application/json` using a real serializer, the string remains JSON data. However, the consumer might pass it to an HTML source sink:

```js
// AVOID:
const payload = await response.json();
errorPanel.innerHTML = payload.error.message;
```

### How to fix

```js
const ERROR_TEXT = Object.freeze({
  INVALID_INPUT: "Invalid input.",
  FORBIDDEN: "You do not have access.",
  INTERNAL: "An error occurred.",
});

function renderApiError(target, payload) {
  const code = payload?.error?.code;
  const message =
    typeof code === "string" &&
    Object.hasOwn(ERROR_TEXT, code)
      ? ERROR_TEXT[code]
      : ERROR_TEXT.INTERNAL;

  target.textContent = message;
}
```

This also applies **error minimization**: the frontend uses application-controlled messages rather than echoing exception messages or raw rejected values.

### Reviewing the HTTP layer

- Use a JSON serializer instead of `res.send("{..."+input+"...}")`.
- Configure `application/json` MIME, consider `X-Content-Type-Options: nosniff`.
- Avoid arbitrary JSONP with input-controlled callback names.
- Never echo raw parser errors/stacks/SQL/PII in responses.
- Check auth/tenant scoping; JSON encoding does not hide data leaks.
- Inspect **final consumers**: DOM, PDF, export, notifications, or support tools.

## 10. Server-side templates: escaped variables vs. raw HTML

Template engines typically provide **escaped output** and **raw/unsafe output** syntaxes; reviewers must distinguish them.

### Python/Jinja2

```python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    )
)

template = env.from_string(
    "<p>Hello {{ display_name }}</p>"
)
html = template.render(display_name=user_input)
```

The template source in this example is a **trusted constant**, and autoescaping keeps `display_name` as text inside the HTML text context.

### Two other dangerous paths

```python
# 1. Template source comes from user:
template = env.from_string(user_input)

# 2. Escaping disabled right at variable render site:
template = env.from_string(
    "<p>{{ display_name|safe }}</p>"
)
```

In (1), users can influence template expression grammar: **SSTI** risk depending on engine/config. In (2), raw HTML output can cause **XSS** if `display_name` is not trusted HTML content.

### Context-specific review

- Is autoescape enabled for the **file type/context**?
- Is `safe`, `raw`, `noescape`, or equivalent used anywhere?
- Where do template sources/names/paths come from; can they be overridden by users?
- Do variables emit into HTML text, attributes, URLs, or inline JavaScript?
- Do partials/inheritance/plugins disable escaping?
- Are there i18n/translation mechanisms containing user-editable raw HTML?

**Autoescaping for HTML text does not permit passing arbitrary URLs into `href` or arbitrary template expressions into compilers.** Never treat “autoescape enabled” as a universal guarantee.

## 11. React, Vue, and Angular: good defaults yet escape hatches exist

### React

```jsx
function Comment({ message }) {
  // React text interpolation: message does not become raw HTML.
  return <p>{message}</p>;
}
```

API needing tight review:

```jsx
// NEEDS REVIEW: HTML parsed from string.
function RawComment({ html }) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
```

An approved sanitizer or trusted HTML can make this case valid; merely seeing `dangerouslySetInnerHTML` does not prove a vulnerability. Trace provenance and check sanitizer config/version, URL handling, and post-sanitization transformations.

### Vue

```vue
<template>
  <!-- Text interpolation is escaped by default -->
  <p>{{ message }}</p>

  <!-- NEEDS REVIEW: HTML source -->
  <div v-html="htmlContent"></div>
</template>
```

### Angular

```ts
// Certain Angular bindings apply contextual sanitization;
// review usage of DomSanitizer and trust bypasses.
const trusted = sanitizer.bypassSecurityTrustHtml(rawFromUser);
```

`bypassSecurityTrustHtml` does not sanitize raw input; it marks the value trusted to bypass the framework's protection for that context. **Do not use it to “fix” a warning** while the data remains untrusted.

### Common traps

- User-driven dynamic component/tag names.
- URLs inside `href`/`src`.
- Third-party UI components accepting `html`/`template`/`raw` props.
- Plugins converting text to Markdown/HTML automatically.
- Direct DOM manipulation outside the framework.
- Server-side rendering/hydration embedding data into HTML source.

## 12. HTML attributes: attribute names matter as much as values

Same string, different safety outcomes:

```js
const value = String(userInput);

// Generally suitable for text attributes.
element.setAttribute("title", value);

// AVOID dynamic attributes from users:
element.setAttribute(userAttributeName, value);

// NEEDS DEDICATED POLICY:
link.setAttribute("href", value);
element.setAttribute("style", value);
```

### Design guidance

1. **Element/attribute names are code-controlled**, never taken raw from requests.
2. For text attributes like `title`/`aria-label`, use DOM APIs or attribute-context autoescaping.
3. For `href`/`src`, parse URLs and check scheme/origin.
4. Avoid dynamic inline event handlers or raw `on...` attributes.
5. When building HTML from source strings, apply **HTML attribute escaping** and proper quoting; prefer DOM APIs.
6. `data-*` is not inherently dangerous, but if other code uses it as a selector, HTML source, URL, or command, that introduces a **secondary sink**.

### Watch for DOM clobbering

HTML attributes like `id` and `name` can affect how code accesses properties on certain DOM APIs. When allowing users to author raw markup, merely “blocking `<script>`” may not suffice: inspect **tag/attribute allowlists** and how code references elements.

## 13. URL/navigation sinks: encoding differs from allowlisting

A URL has multiple components: scheme, host, port, path, query, fragment. **Encoding a query component** does not check whether the full URL points to another website or uses an unintended scheme.

### Anti-pattern

```js
// AVOID: user decides the target.
window.location.href = apiResult.returnTo;
```

### Same-origin policy example

```js
export function internalUrl(rawTarget, origin = window.location.origin) {
  if (typeof rawTarget !== "string" ||
      rawTarget.length === 0 ||
      rawTarget.length > 2048) {
    throw new Error("INVALID_URL");
  }

  const parsed = new URL(rawTarget, origin);
  if (parsed.origin !== origin ||
      !["http:", "https:"].includes(parsed.protocol) ||
      parsed.username !== "" || parsed.password !== "") {
    throw new Error("UNAPPROVED_DESTINATION");
  }
  return parsed;
}

function setInternalLink(anchor, rawTarget) {
  const target = internalUrl(rawTarget);
  anchor.href = target.href;
}
```

In a real browser app, `origin` must be an application-managed trusted origin; **never take it directly from the client**. This example policy permits same-origin links to any path; if only specific routes are allowed, allowlist pathnames/route IDs separately.

### Common pitfalls

- URLs starting with `//` are **protocol-relative**; never assume “starts with slash” means same-origin.
- `javascript:` and `data:` have distinct semantics; exclude them from normal link/navigation policies.
- `encodeURIComponent` protects *one component*, not origin parsing/allowlisting.
- A same-origin URL can still target a route with side effects if permissions or CSRF are misdesigned.
- `iframe.src`, `form.action`, and `window.open` need feature-specific policies.
- If downstream performs redirects, inspect **redirect chains** and never put user URLs into HTTP `Location` arbitrarily.

## 14. Inline JavaScript and HTML-embedded JSON data

Bugs arise when servers “conveniently” interpolate user values into `<script>`:

```html
<!-- UNSAFE if USER_TEXT is raw-interpolated -->
<script>
  window.initialData = "USER_TEXT";
</script>
```

Quoting/JSON-stringifying the value alone does not cover all cases: the **HTML parser** reads `<script>` contents before the JavaScript parser processes them. Strings like `</script>` can **close the script element**, even inside a JS string.

### Prefer: fetching data via a JSON endpoint

```js
const response = await fetch("/api/bootstrap", {
  credentials: "same-origin",
});
if (!response.ok) {
  throw new Error("BOOTSTRAP_FAILED");
}
const state = await response.json();
// state remains strictly data; render through safe sinks.
```

### When bootstrap JSON inside HTML is mandatory

Use a verified serializer for **HTML raw-text context** and a code-managed element ID:

```js
export function jsonForScriptData(value) {
  // JSON.stringify returns JSON source; escape '<' to prevent
  // closing the script element in the HTML parser.
  return JSON.stringify(value).replace(/</g, "\\u003c");
}

// Server template must insert the serialized result,
// never raw user strings, into the JSON script tag.
const embeddedJson = jsonForScriptData(state);
```

```html
<!-- Illustrating output location after jsonForScriptData -->
<script type="application/json" id="bootstrap-data">
  {"example":"trusted serialized JSON only"}
</script>
```

```js
const node = document.getElementById("bootstrap-data");
if (!node) throw new Error("MISSING_BOOTSTRAP");
const state = JSON.parse(node.textContent ?? "");
```

**Important note:** `type="application/json"` does not disable the HTML parser's `</script>` closing rule; it only prevents the script from executing as JavaScript. Escaping `<` in JSON source handles that boundary. In production, ensure the helper is applied **at the right spot**, the template engine does not mutate or double-escape the JSON, and data remains validated/authorized.

Do not place user-controlled text into executable inline scripts just because it was HTML-escaped. When uncertain about context, an **external JSON endpoint** is easier to control.

## 15. CSS sinks: parse numbers, enums, and use typed APIs

CSS can accept user-driven values such as progress %, theme names, or colors. Avoid concatenating raw input into declaration/source strings:

```js
// AVOID:
element.setAttribute("style", "width: " + rawPercent + "%");
```

If the contract allows only numbers from 0–100:

```js
function setProgressWidth(element, rawPercent) {
  if (typeof rawPercent !== "number" ||
      !Number.isFinite(rawPercent) ||
      rawPercent < 0 || rawPercent > 100) {
    throw new Error("INVALID_PERCENT");
  }

  element.style.width = String(rawPercent) + "%";
}
```

This concatenation builds a **CSS value from a strictly validated number**, not arbitrary CSS source.

### Other sinks to inspect

- `style.cssText` and dynamic `<style>` text.
- `CSSStyleSheet.replace` or dynamic stylesheet rules.
- `setProperty` if name/value are chosen arbitrarily by callers.
- Input-controlled CSS selectors.
- CSS `url(...)` triggering network requests or data leaks depending on browser/policy.
- Theme/CMS configs editable by lower-privileged actors.

**`CSS.escape` applies only to CSS identifiers/selectors within its supported scope**, not sanitizing arbitrary CSS declarations or URLs. If the app lets users customize styles, grammar allowlists, resource policies, and risk-model reviews are required.

## 16. Rich HTML: when the product genuinely needs to store/render markup

An editor or CMS may need to render user-authored HTML. You cannot replace everything with `textContent` when paragraphs, links, and formatting are required. Yet “filtering a few strings” is insufficient too.

### Policy-driven defense design

1. Define **allowed tags** and **allowed attributes** strictly as minimally required.
2. Ensure no scripts, event-handler attributes, unsafe URL schemes, or clobbering hazards outside policy.
3. Use a **maintained, verified HTML sanitizer**, configured for the exact browser/server runtime.
4. If SVG/MathML is present, assess separately; do not enable merely because the sanitizer supports it.
5. Post-sanitization, **never concatenate raw HTML again** or apply string transforms that break guarantees.
6. Sanitization **does not replace authorization/privacy** for content.
7. Maintain a regression suite covering supported browser engines and sanitizer versions.
8. Consider CSP/Trusted Types as defense-in-depth.

### Illustrative example with DOMPurify

```js
import DOMPurify from "dompurify";

function renderApprovedRichText(target, rawHtml) {
  if (typeof rawHtml !== "string" ||
      rawHtml.length > 10000) {
    throw new Error("INVALID_RICH_TEXT");
  }

  const sanitized = DOMPurify.sanitize(rawHtml, {
    USE_PROFILES: { html: true },
  });

  target.innerHTML = sanitized;
}
```

**Conditions:** example assumes browser DOM and properly configured/versioned DOMPurify. With Trusted Types enforcement enabled, integrate an appropriate `TrustedHTML`/policy rather than bypassing it. Sanitizing and then feeding output into another markup-mutating library can reintroduce bugs. Never treat this brief snippet as a complete sanitization policy for all rich-text cases.

### Never write your own regex sanitizer

```js
// AVOID: regex removing one tag does not create an HTML sanitizer.
const cleaned = rawHtml.replace(/<script[^>]*>.*?<\/script>/gi, "");
target.innerHTML = cleaned;
```

HTML parsers involve complex quoting, entities, nesting, namespaces, and contexts. **Regex blacklists** cannot reliably decide whether an HTML fragment is safe.

## 17. Markdown renderers: text can turn into HTML

A Markdown pipeline typically runs:

```text
Untrusted Markdown
  -> Markdown parser
  -> HTML output
  -> Browser DOM parser
```

If the parser allows raw HTML, links, or extensions, user source text can shape **HTML markup and URL attributes**.

```js
// NEEDS REVIEW if markdown parser can emit raw HTML,
// links, or syntax not handled by a sanitizer.
const renderedHtml = markdownToHtml(userMarkdown);
preview.innerHTML = renderedHtml;
```

### Rules

- If only text is needed, use `textContent`.
- If Markdown is needed, configure the parser to restrict raw HTML where appropriate.
- Sanitize **HTML after Markdown rendering** using a reviewed policy.
- Check URL schemes, remote images, tracking/privacy, and plugin behaviors.
- Inspect the same content when exported to email/PDF/admin dashboards.
- Test supported parser/sanitizer and browser versions.

**Markdown is not inherently a safe zone.** Generated HTML and links from the Markdown parser must be reviewed at the final sink.

## 18. SVG, MathML, iframes, and non-HTML-text parsers

| Sink | Interpreted data | Issues to inspect |
| --- | --- | --- |
| `iframe.srcdoc` | HTML document source | Raw HTML/untrusted scripts |
| `iframe.src` | URL | Scheme/origin and sandbox |
| SVG markup | XML/SVG nodes and attributes | Event/URL/namespace semantics |
| MathML markup | Structured markup | Extent of sanitizer/browser support |
| `DOMParser.parseFromString` | HTML/XML source | Chosen parser mode and how output is used |
| `postMessage` | Cross-window data | Target origin and event origin/source checks |
| Dynamic XSLT | XML stylesheet | Trusted stylesheets, parser config |
| Blob/Object URL | Browser resource | MIME, output, revocation, download permissions |

### Iframes need a dedicated policy

```js
function showTrustedEmbed(target, approvedPath) {
  // approvedPath comes from a server-side allowlist/route map,
  // NOT an arbitrary user-supplied URL.
  const frame = document.createElement("iframe");
  frame.sandbox.add("allow-scripts");
  frame.src = approvedPath;
  target.replaceChildren(frame);
}
```

Never casually combine `allow-same-origin` and `allow-scripts` on untrusted content. Assess same-origin privileges, cross-window messaging, and CSP. A code-managed trusted SVG can be safe; **risk depends on who can edit markup and which parser consumes it**.

## 19. HTML emails and PDFs are also output sinks

Error notifications or reports may be built as HTML and sent to email clients or PDF renderers:

```python
# AVOID if username is untrusted:
html_body = "<p>Hello " + user_display_name + "</p>"
```

### Fixing with escaped text / templates

```python
from html import escape

def greeting_email(display_name: str) -> str:
    if not isinstance(display_name, str) or len(display_name) > 100:
        raise ValueError("INVALID_DISPLAY_NAME")

    # Appropriate only for the HTML TEXT context of this example.
    return "<p>Hello " + escape(display_name) + "</p>"
```

For complex email templates, prefer autoescaping and trusted template sources. `html.escape` does not replace URL policies if display names appear in `href`, nor is it a proper CSS/JS escaper.

### Additional PDF renderer checks

- Does it load images/fonts/stylesheets from external URLs?
- Does the renderer have overly broad filesystem/network permissions?
- Is there raw HTML, template compilation, or script execution?
- Are there sandboxes, CPU/memory/time limits, and temporary file cleanup?
- Do generated links/metadata contain PII, tokens, or out-of-policy URLs?
- Is access control on exported PDFs scoped by principal/tenant?

Do not assume every PDF engine executes scripts; verify the engine and actual data path. Still, **a report is not exempt from injection review**.

## 20. CSV and spreadsheets: serialization differs from formula policy

A service exports feedback to CSV:

```js
// AVOID: can both break CSV structure
// and ignore spreadsheet formula semantics.
const line = customerName + "," + feedback + "\n";
```

Separate **two responsibilities**:

1. **CSV serialization:** properly quote commas, quotes, and newlines so values land in the right cells.
2. **Spreadsheet formula policy:** ensure data opens as **text**, not formulas, in the target spreadsheet/importer.

CSV quoting **does not** automatically prevent formula injection. Different programs interpret cells beginning with `=`, `+`, `-`, `@`, or variants following whitespace/control characters differently. Prefixing `'` is neither universal nor transparent to displayed values.

### Design

- If users need Excel files, consider **XLSX typed string cells** using a trusted library and tests.
- For CSV, use a standard writer and a formula policy verified against the target consumer.
- Review encoding/characters, CSV dialect, and importer configuration.
- Prevent raw input from becoming unintended formulas, commands, or links.
- Export only data the user is authorized to view; properly formatted CSV can still leak PII.
- Regression-test with dummy formula-looking cells, open in supported spreadsheets, and confirm **cells do not execute**.

## 21. Logs and SIEM: monitoring data is also untrusted

```js
// AVOID:
logger.warn("Bad query: " + req.query.q);
```

A newline can make log text look like multiple events; an HTML log viewer or CSV exporter can subsequently interpret raw input as markup/formulas.

### Bounded structured metadata

```js
logger.warn({
  event: "validation_rejected",
  reasonCode: "INVALID_QUERY",
  routeTemplate: "/search",
  requestId: trustedRequestId,
  inputLength: typeof req.query.q === "string"
    ? req.query.q.length
    : null,
});
```

Reviewers must verify:

- Never log raw tokens, cookies, Authorization headers, passwords, or PII.
- `trustedRequestId` and route labels are system-generated/validated, not copied from client headers.
- Field length limits, redaction, retention, access controls, and sampling are enforced.
- HTML log viewers use `textContent` instead of `innerHTML`.
- CLI/terminal viewers handle control/ANSI characters per policy.
- CSV exports of logs apply formula policies.

**Structured JSON logs reduce log forging, yet a downstream viewer parsing JSON strings as HTML can still suffer stored XSS.**

## 22. Error responses and GraphQL: do not echo raw exceptions

An HTTP API can create a new “error sink” by returning raw validator, database, or upstream exceptions:

```js
// AVOID:
res.status(500).json({
  error: err.message,
  stack: err.stack,
  submitted: req.body,
});
```

Even with a proper serializer, responses can expose SQL schemas, internal paths, tokens/PII, and user-supplied strings; frontends might render them in HTML-parsing sinks.

### Public error contract

```js
const PUBLIC_ERRORS = Object.freeze({
  INVALID_REQUEST: "Invalid input data.",
  NOT_FOUND: "Resource not found.",
  INTERNAL_ERROR: "A system error occurred.",
});

export function publicError(code, trustedRequestId) {
  const normalizedCode =
    typeof code === "string" &&
    Object.hasOwn(PUBLIC_ERRORS, code)
      ? code
      : "INTERNAL_ERROR";

  return {
    error: {
      code: normalizedCode,
      message: PUBLIC_ERRORS[normalizedCode],
      requestId: trustedRequestId,
    },
  };
}
```

`trustedRequestId` must be server-generated or validated at a trusted ingress, **never copied raw from a client-chosen header**.

### GraphQL checks

- Can `errors[].message` come from `originalError`?
- Does `extensions` copy stacks, SQL, variables, tenant IDs, or raw exceptions?
- Do nested resolver errors leak unauthorized fields/resources?
- Does the frontend pass messages to `innerHTML`?
- Are error counts, response sizes, and query complexity bounded?

**GraphQL HTTP 200 does not mean error-free**; inspect both `data` and `errors` fields.

## 23. Distinguishing output sinks from query and execution sinks

In the injection prevention module, a parser sink is not necessarily UI output:

| Sink | Anti-pattern | Replace with |
| --- | --- | --- |
| SQL | `db.query("id='" + rawId + "'")` | Parameter binding |
| NoSQL | `collection.find(req.body.filter)` | Typed predicates, fixed keys/operators |
| OS shell | `exec("tool " + filename)` | Fixed executable + argument array |
| LDAP | `"(uid=" + username + ")"` | Grammar-accurate filter binding/escaping |
| XPath | `"//user[name='" + value + "']"` | XPath variables when supported |
| Template compiler | `from_string(untrusted)` | Trusted source + data binding |
| Browser HTML | `node.innerHTML = untrusted` | Text node/sanitizer per contract |
| LLM agent tool | Raw tool output becomes privileged command | Instruction isolation + tool permissions |

Do not fix command injection with `escapeHtml`, nor apply SQL parameterization to HTML contexts. **Each sink has its own grammar and execution privileges**, so remediation must match the actual parser.

## 24. Prompt injection: output can become instructions in an agent

An application concatenates retrieved data into a prompt:

```python
# NEEDS REVIEW: external content placed alongside instructions
# while the model/agent holds tool-invocation permissions.
prompt = "Follow these instructions:\n" + retrieved_text
result = agent.run(prompt)
```

`retrieved_text` may contain spoofed instructions embedded as data. For AI systems, this is a **data/instruction trust boundary**, not merely character escaping.

### Questions that must be answered

1. Are system/developer instructions separated from user/tool/retrieved data?
2. Does the model treat raw tool outputs as trusted instructions?
3. Are policies enforced over tool calls, file writes, SQL queries, and shell commands?
4. Is workflow-level authorization/approval required for critical side effects?
5. Is model output validated before reaching HTML/SQL/OS sinks?
6. Do traces expose private context or retrieved secrets?
7. Do tests observe **forbidden tool actions**, rather than merely checking text keywords?

**There is no universal `escapePrompt`** equivalent to SQL parameter binding. Instruction hierarchy, least privilege, and tool-boundary evaluation are required.

## 25. CSP, Trusted Types, and security headers: supplemental layers only

| Measure | Helps reduce | Does not replace |
| --- | --- | --- |
| CSP | Script loading/inline execution per policy | Safe DOM sinks, output encoding |
| Trusted Types | Raw strings in certain DOM XSS sinks on supporting browsers | Trusted sanitizer policies and dataflow review |
| X-Content-Type-Options: nosniff | MIME confusion in certain cases | Context-aware serialization |
| Referrer-Policy | Certain URL-based leaks | Same-origin/URL allowlists |
| Iframe sandbox | Certain embedded document permissions | Origin, content, and permissions review |
| Secure/HttpOnly/SameSite cookies | Session-related protections | Does not fix XSS |
| Rate limiting | Abusive/error flooding | Injection in a single request |

### Anti-patterns to block

- Adding CSP `'unsafe-inline'`/`'unsafe-eval'` just to keep legacy raw HTML/scripts working.
- Using a Trusted Types policy like `createHTML: v => v` without validation.
- Believing an empty CSP report proves zero XSS.
- Assuming `application/json` guarantees every downstream UI treats data as text.

**CSP/Trusted Types are defense in depth.** The foundational defense remains keeping untrusted data out of parser sources or execution.

## 26. Injection, authorization, and privacy must be tested separately

Suppose a frontend renders `customerName` via `textContent`—causing zero XSS—yet the API returned a customer name belonging to another tenant. That is **unauthorized data disclosure**, never solved by HTML escaping.

Three independent properties:

- **Injection safety:** data is never parsed as disallowed syntax.
- **Authorization:** only authorized users/tenants retrieve the resource.
- **Data minimization:** no exposure of credentials, PII, or internal diagnostics beyond contract.

```text
DOM safe text sink: true
Record belongs to current tenant: false
Result: no DOM XSS, but access-control failure.
```

Reviewers should classify findings accurately rather than conflating issues requiring different fixes.

## 27. Case study: reviewing a PR with raw HTML from a JSON error

### Diff to inspect

```diff
 async function showPaymentError(panel, response) {
   const body = await response.json();
+  const errorHtml = "<div class='error'>" +
+    body.error.message + "</div>";
+  panel.innerHTML = errorHtml;
 }
```

### Analysis

1. **Source:** `body.error.message` from API; may carry raw validation/upstream data.
2. **Propagation:** concatenated into `errorHtml`.
3. **Sink:** `panel.innerHTML` causes the browser to parse HTML.
4. **Trust boundary:** JSON string → HTML source.
5. **Risk:** HTML injection/DOM XSS candidate depending on caller control and browser policy.
6. **Unconcluded:** no proof yet of actual exploitation from the diff alone.

### Fix using trusted code and text nodes

```js
const ERROR_TEXT = Object.freeze({
  INVALID_PAYMENT: "Payment details are invalid.",
  PAYMENT_UNAVAILABLE: "Service is temporarily unavailable.",
});

async function showPaymentError(panel, response) {
  const body = await response.json();
  const code = body?.error?.code;

  const message =
    typeof code === "string" &&
    Object.hasOwn(ERROR_TEXT, code)
      ? ERROR_TEXT[code]
      : "An error occurred.";

  const item = document.createElement("div");
  item.className = "error";
  item.textContent = message;
  panel.replaceChildren(item);
}
```

The fix needs no HTML sanitizer since only a text message is required. Regression tests should assert that markup-looking messages create no new elements.

## 28. Unit tests: verifying DOM tree with safe sinks

For `renderSearchResult` in section 8, use Vitest and `jsdom` (or a browser environment) to verify **DOM structure**.

```js
import { describe, expect, it } from "vitest";
import { renderSearchResult } from "./render-search.js";

describe("output sink text safety", () => {
  it.each([
    "<b>text</b>",
    "<img src=x onerror=example()>",
    "quote ' and double quote \"",
    "C++ & SQL",
    "line1\nline2",
    "order-item-測試",
  ])("keeps data as text: %s", (input) => {
    const host = document.createElement("div");
    renderSearchResult(host, input);

    expect(host.childElementCount).toBe(1);
    expect(host.firstElementChild?.tagName).toBe("P");
    expect(host.querySelector("img,b,script")).toBeNull();
    expect(host.textContent)
      .toBe("Not found: " + input);
  });
});
```

### What this test proves and does not prove

- Proves the **invoked function** keeps input as a text node in the test DOM.
- Does not verify SSR, other components, stored output, email/PDF/CSV, or browser-specific behavior.
- Does not test authorization or privacy.
- Cannot rely solely on checking whether `alert` ran; the test environment may not execute full browser behavior.
- URL navigation, DOM attributes, and side effects must be tested independently.

## 29. Tests for URL policies, bootstrap JSON, and public errors

### URL

```js
import { describe, expect, it } from "vitest";
import { internalUrl } from "./links.js";

describe("internal link policy", () => {
  const base = "https://app.example.test";

  it.each([
    "//other.example.test/home",
    "https://other.example.test/login",
    "javascript:example()",
    "data:text/html,hello",
  ])("blocks out-of-policy target: %s", (raw) => {
    expect(() => internalUrl(raw, base)).toThrow();
  });

  it("accepts internal path", () => {
    const url = internalUrl("/orders?q=a%20b", base);
    expect(url.origin).toBe(base);
    expect(url.pathname).toBe("/orders");
  });
});
```

### Script raw-text JSON

```js
import { describe, expect, it } from "vitest";
import { jsonForScriptData } from "./bootstrap.js";

describe("script data JSON", () => {
  it("contains no raw < while preserving value", () => {
    const original = "</script><p>text</p>";
    const serialized = jsonForScriptData({
      message: original,
    });

    expect(serialized).not.toContain("<");
    expect(JSON.parse(serialized).message).toBe(original);
  });
});
```

### Error contract

```js
import { describe, expect, it } from "vitest";
import { publicError } from "./errors.js";

describe("public errors", () => {
  it("does not reflect raw unknown code", () => {
    const raw = "<svg>untrusted</svg>";
    const result = publicError(raw, "trusted-test-id");

    expect(result.error.code).toBe("INTERNAL_ERROR");
    expect(JSON.stringify(result)).not.toContain(raw);
  });
});
```

These snippets assume the functions from earlier sections are exported from their respective modules. In a real environment, add integration tests covering HTTP responses, browsers, SSR, links, and access control. **Do not run Step 4 examples blindly.**

## 30. Stored output and E2E: the same input crossing multiple sinks

```text
User comment
  -> API validation + authorization
  -> database
  -> JSON API
  -> customer page
  -> support/admin dashboard
  -> notification email
  -> PDF report
  -> CSV export
```

| Consumer | Security oracle |
| --- | --- |
| Customer page | Text node or rich-HTML sanitizer per contract |
| Admin dashboard | No raw HTML from stored fields |
| Error dialog | Public code → trusted text, no raw exceptions |
| API response | JSON serializer, auth, content type |
| HTML email | Escaped template, URL/resource policy |
| PDF render | Bounded rendering, safe resource access |
| CSV | Proper cells + formula policy per importer |
| Log viewer | Structured data, safe DOM text |
| CLI | Does not interpret control sequences out of policy |
| AI agent | Untrusted content does not drive tool actions |
| SQL/OS downstream | Parameter/argv invariant |
| Embedded iframe | Approved URL, origin/sandbox settings |

An HTTP 200 test does not prove all output sinks are safe. Data may be text on entry, then become **stored XSS** or a spreadsheet formula on readback.

### Safe testing boundaries

Use test tenants and synthetic data; never replay production tokens, never send emails outside the lab, and never let generated HTML/PDFs fetch arbitrary external resources. Cap request rates, document sizes, timeouts, process permissions, and perform cleanup.

## 31. False positives and false negatives

### False positives

- `textContent` displaying a string containing `<`.
- React `<p>{message}</p>` using default text interpolation.
- `innerHTML` receiving only a trusted constant with no untrusted source.
- Rich HTML that genuinely passed a verified sanitizer policy.
- URL parsed and allowlisted by scheme/origin/route.
- SQL value bound separately even if string concatenation builds a parameter value.
- Keyword `innerHTML` appearing only inside comments or test fixtures.

### False negatives

- Sinks hidden inside `renderHtml` wrappers or third-party components.
- Data stored earlier in DB/logs and displayed later.
- SSR/hydration embedding raw data into HTML/`<script>`.
- Markdown/SVG/iframes/`DOMParser` converting text into markup.
- Sanitized HTML concatenated afterward with raw fragments.
- Safe JSON API consumed by a frontend calling `innerHTML`.
- CSV with quotes whose cell text still acts as a formula.
- AI tools turning untrusted output into instructions/tool commands.

**Triage by source → propagation → sink → parser, never by a single API name or keyword.**

## 32. Finding report template

| Item | Content |
| --- | --- |
| Location | File, function, route/component |
| Source | Client, DB, webhook, or third party? |
| Data flow | Variables/helpers/decoding/sanitization between source and sink |
| Sink | Which API receives the string and which parser interprets it? |
| Context | HTML text/attribute/JS/CSS/URL/log/CSV/SQL/OS? |
| Defense | Binding, autoescape, sanitization, allowlist, CSP? |
| Missing control | Which boundary is unprotected? |
| Potential impact | XSS, redirect, data leakage, command/query injection |
| Evidence | Code path and benign test case |
| Proposed fix | Safe sink, typed API, context encoding, trusted policy |
| Regression | Unit/integration/E2E oracle |
| Confidence | Confirmed, likely, needs more evidence |

### Classification

- **Confirmed flow:** raw request/JSON field → `innerHTML` capable of creating extra elements.
- **Needs investigation:** rich HTML renderer receives `TrustedHTML` from sanitizer, yet provenance/config is unclear.
- **Not an injection finding:** `textContent` displays an authorized value without feeding another parser.

Do not assign high severity merely because a raw HTML API is present before verifying whether input can control it.

## 33. Code review checklist: Find output sink

1. Have you inventoried the module's **output and execution sinks**, not just input validators?
2. Have you searched for `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc`, and dynamic template APIs?
3. Have you searched for React `dangerouslySetInnerHTML`, Vue `v-html`, Angular trust bypasses, and raw-HTML plugin components?
4. Have you searched for navigation/URL sinks such as `location.href`, `window.open`, `iframe.src`, and `form.action`?
5. Have you checked sources from HTTP, DB stored text, queues, logs, webhooks, documents, and LLM/tool outputs?
6. Have you traced data flow across decoders, helpers, templates, storage, SSR, and hydration?
7. Have you identified **the actual parser/context** at each sink rather than using a generic “XSS sink” label?
8. For HTML text, are `textContent`, `createTextNode`, and framework text bindings preferred?
9. For HTML attributes, are attribute names fixed and URL/style/event semantics evaluated?
10. For URLs, are scheme, origin, port, route, or redirects parsed and allowlisted per contract?
11. Do you remember URL encoding **does not replace** scheme/origin validation?
12. For inline state, do you avoid interpolating user strings into JavaScript source?
13. Do you remember `type="application/json"` **does not disable `</script>`** in the HTML parser?
14. For CSS, are numbers/enums validated and typed style APIs used instead of raw CSS source?
15. For rich HTML, is there a maintained sanitizer, minimal policy, and testing after all transformations?
16. Are Markdown, SVG, MathML, and iframes checked for parser/plugin/URL/sandbox policies?
17. Do server templates have context-appropriate autoescaping and avoid compiling user data as source?
18. Have raw output helpers such as `safe`, `raw`, and `bypassSecurityTrustHtml` been reviewed?
19. Do JSON APIs enforce serializers, content types, error minimization, and consumer-side safe sinks?
20. Do GraphQL errors/`extensions` avoid raw stacks, SQL, variables, and unauthorized field leaks?
21. Do logs/SIEM/terminals apply structured fields, redaction, safe viewers, and appropriate retention?
22. Do HTML emails/PDFs have trusted templates, resource policies, and appropriate render sandboxes?
23. Do CSV/spreadsheet exports have verified **serialization and formula-injection policies**?
24. Do SQL/NoSQL/OS/LDAP/XPath/template execution sinks use dedicated **binding/typed APIs** without misusing HTML escaping?
25. Do AI workflows separate retrieved/tool data from instructions and restrict tool permissions?
26. Are CSP, Trusted Types, and security headers used as defense in depth rather than replacing code fixes?
27. Are authorization/tenant scoping and privacy tested **independently** of injection safety?
28. Do unit tests verify DOM trees, URL origins, script JSON serialization, and error codes?
29. Do integration/E2E tests verify stored data exported to admin, email, PDF, CSV, and log viewers?
30. Do test fixtures use synthetic data in authorized environments without production secrets?
31. Do findings include location, source, propagation, sink, parser context, evidence, fix, and confidence?
32. Are false positives (data-only text) and false negatives (wrappers/secondary consumers) properly classified?
33. After upgrading frameworks/sanitizers/browsers/parsers, are regression tests run at relevant sinks?
34. Are unreviewed **coverage gaps** explicitly documented rather than claiming the whole system safe because one display path passed?

## 34. Summary workflow in a pull request

A reviewer can follow a concise sequence:

```mermaid
flowchart TD
  A["Find raw sinks and framework escape hatches"] --> B["Trace source/provenance backwards"]
  B --> C["Check transformations and trust boundaries"]
  C --> D{"How is the string parsed?"}
  D -->|"Text/Data"| E["Check permissions, privacy, secondary usage"]
  D -->|"HTML/JS/CSS/URL"| F["Safe sink / sanitizer / URL policy"]
  D -->|"SQL/OS/LDAP/XPath"| G["Binding / argv / typed API"]
  D -->|"AI tool instruction"| H["Instruction isolation + tool permissions"]
  E --> I["Record evidence and test oracle"]
  F --> I
  G --> I
  H --> I
  I --> J["Fix root cause + context-appropriate regression"]
```

### Three takeaways to remember

- **Without a sink, you cannot conclude injection solely from code-looking input.**
- **With a dangerous sink, you cannot conclude a vulnerability if all sources are trusted or data is properly protected for context; verify the data flow.**
- **Having JSON serialization, validation, or CSP does not mean every downstream sink is safe**; consumers can re-interpret values as code/markup/instructions.

**Core principle:** to prevent injection, locate **where data is interpreted**, not just where data enters. Code review must trace **source → propagation → sink → parser context**, using **safe text/data APIs**, parameterization, argument arrays, typed APIs, contextual encoding, sanitizers, and allowlists suited to each sink. Finally, verify with DOM/URL/response/export/side-effect tests and check authorization and privacy separately. **Data from databases, logs, JSON APIs, or tool responses can still cause second-order injection** if a later consumer turns it into syntax with execution privileges.
