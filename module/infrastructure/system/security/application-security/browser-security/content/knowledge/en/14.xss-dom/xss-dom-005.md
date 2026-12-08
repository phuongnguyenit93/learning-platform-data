# HTML context

> **Chapter:** XSS and DOM  
> **Unit:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

When an application inserts user data into HTML, the browser does not treat the entire response as plain text. The HTML parser interprets data according to **syntactic context**: text between two tags, attribute values, URLs, JavaScript, CSS, comments, or raw-text areas such as `script` and `style`. The exact same string can display harmlessly as text in one context yet become HTML structure or executable code in another.

This is why **output encoding must match the output context**. Generic HTML escaping, filtering a few characters, or replacing `<` with an entity everywhere is not a reliable XSS defense. Understand which context the parser is in, use the appropriate API/encoder, and prefer inserting data into the DOM as text rather than constructing markup from untrusted strings.

## 1. Learning objectives

After this lesson, you can:

1. Explain HTML context and why the same input can carry different meanings depending on placement.
2. Distinguish HTML text, quoted attribute, URL attribute, JavaScript, CSS, comment, and raw-text contexts.
3. Choose safe output encoding or DOM APIs for each context.
4. Identify dangerous DOM sinks such as `innerHTML`, `document.write`, `eval`, and `srcdoc`.
5. Distinguish encoding, validation, sanitization, and Trusted Types.
6. Understand the limits of auto-escaping in template engines and frameworks.
7. Verify XSS contexts in a lab environment using DevTools.

## 2. What is HTML parser context?

HTML is a structured language. The browser uses a parser to turn the response into a DOM. When the parser encounters a sequence of characters, its interpretation depends on the current position and parser state.

For example, the same `userInput` value can be placed into:

```html
<p>USER_INPUT</p>
<input value="USER_INPUT">
<a href="USER_INPUT">Open link</a>
<script>const message = "USER_INPUT";</script>
<style>.card::after { content: "USER_INPUT"; }</style>
```

These are not five locations that can share the same escape function. Each location has its own syntax and interpretation rules. A string safe in HTML text can break out of a quoted attribute; an HTML-encoded string can still be dangerous if placed into JavaScript or a URL with an executable scheme.

```mermaid
flowchart TD
    A["Untrusted data"] --> B{"Which context?"}
    B --> C["HTML text"]
    B --> D["HTML attribute"]
    B --> E["URL attribute"]
    B --> F["JavaScript / CSS"]
    B --> G["HTML markup"]
    C --> H["Text API or HTML text encoding"]
    D --> I["Quoted attribute + attribute encoding"]
    E --> J["Parse/validate URL + attribute encoding"]
    F --> K["Avoid interpolation; use separate data"]
    G --> L["Dedicated sanitizer if markup is needed"]
```

Key principle: **context is determined by where data is inserted, not by variable name or data origin**. Data from a database can also be untrusted if originally supplied by a user.

## 3. HTML text context

HTML text context is the ordinary text region between tags, for example:

```html
<p>Hello, USER_INPUT</p>
<h2>Title: USER_INPUT</h2>
```

If untrusted data is inserted directly as markup, special characters can cause the parser to create elements or attributes instead of displaying text. The safe approach is proper **HTML text encoding** or using a DOM API that sets text.

In JavaScript:

```js
const name = new URLSearchParams(location.search).get("name") ?? "";
document.querySelector("#greeting").textContent = `Hello, ${name}`;
```

`textContent` creates text content; the browser does not parse the string as HTML markup. When the server renders HTML, the template engine must auto-escape in the HTML text context, and escaping must not be disabled via raw/trusted HTML syntax for untrusted data.

Characters that typically need encoding in HTML text include `&`, `<`, and `>`; general HTML encoders also commonly encode quotes to reduce the risk of context misuse. Use a proven encoder library rather than manual string replacement.

**Do not use HTML encoding as an input filter.** Keep raw data in your model; encode at the final rendering point according to the exact context. Encoding too early and encoding again causes users to see entities like `&amp;` instead of the intended character (double encoding).

## 4. Quoted HTML attribute context

Attribute values are commonly enclosed in double quotes:

```html
<input value="USER_INPUT">
<div title="USER_INPUT">Content</div>
```

If data is not properly encoded, a quote can terminate the attribute value early and the remainder will be interpreted by the parser as another attribute. Therefore:

- Always enclose values in **quotes**; avoid unquoted attributes.
- Use **HTML attribute encoding** appropriate for quoted attributes.
- Do not let users control attribute names.
- Do not place untrusted data into event-handler attributes such as `onclick`, `onerror`.
- Do not use the `style` attribute to hold arbitrary CSS.

DOM example:

```js
const label = userSuppliedLabel;
const input = document.querySelector("#display-name");
input.setAttribute("value", label);
```

For ordinary text attributes such as `value`, `title`, `aria-label`, `setAttribute` sets the value as an attribute rather than parsing a new HTML string. However, **not every attribute is safe just because `setAttribute` is used**: `href`, `src`, `srcdoc`, `style`, and event handlers carry special semantics. You must evaluate the attribute type and value before assigning.

### 4.1 Attribute names are also a boundary

Do not construct attribute names from user input:

```js
// Avoid: attribute name is decided by untrusted data.
element.setAttribute(userSuppliedName, userSuppliedValue);
```

Use a fixed mapping from a known set of options:

```js
const allowedAttributes = {
  title: "title",
  label: "aria-label",
};

const attributeName = allowedAttributes[fieldType];
if (attributeName) {
  element.setAttribute(attributeName, userSuppliedValue);
}
```

In this example, the attribute name comes from an allowlist in code; the value must still be handled according to the attribute's semantics.

## 5. URL attribute context

Attributes such as `href`, `src`, `action`, `formaction`, and certain SVG attributes can hold URLs. HTML attribute encoding only protects HTML syntax; it **does not verify the URL scheme or destination**.

Example:

```html
<a href="USER_INPUT">Open link</a>
<img src="USER_INPUT" alt="Image">
```

A URL with an inappropriate scheme such as `javascript:` can carry execution semantics in certain positions. Therefore, two independent steps are needed:

1. **Parse and validate the URL:** accept only schemes/hosts/paths matching business requirements, such as `https:` and possibly `http:` in appropriate environments; reject `javascript:`, `data:`, or unneeded schemes.
2. **Encode when placing into an HTML attribute:** after producing a valid URL, still encode the value for the quoted HTML attribute context.

Example validating external links in JavaScript:

```js
function getSafeExternalUrl(input) {
  try {
    const url = new URL(input);
    if (url.protocol !== "https:") return null;
    return url.href;
  } catch {
    return null;
  }
}

const safeUrl = getSafeExternalUrl(userProvidedUrl);
if (safeUrl) {
  const link = document.querySelector("#external-link");
  link.href = safeUrl;
  link.textContent = "Open external site";
}
```

This is a policy allowing only absolute HTTPS URLs. If the application needs relative URLs or internal domains, parse with a defined base URL and validate host/path against an allowlist. Do not merely check whether the string starts with `https://`, as the parser can interpret a URL differently from a naive string check.

When constructing a query string, use `URL`/`URLSearchParams` or an equivalent API to encode **URL components**. URL encoding does not replace HTML attribute encoding if the result is embedded into HTML.

## 6. JavaScript context in HTML

A high-risk location is interpolating data into inline scripts:

```html
<script>
  const displayName = "USER_INPUT";
</script>
```

The JavaScript parser has its own rules for quotes, slashes, newlines, comments, and expressions. Meanwhile, the HTML parser treats content inside `script` as raw text; a closing `</script>` sequence can terminate the element at the HTML parser level even when those characters sit inside a JavaScript string. Therefore, HTML encoding alone or JavaScript string escaping alone may be insufficient.

**Best option:** do not insert untrusted data directly into JavaScript code. Deliver data via an API/JSON response and handle it as data:

```js
const response = await fetch("/api/page-data");
const pageData = await response.json();
document.querySelector("#title").textContent = pageData.title;
```

If data must be passed from server-rendered HTML to JavaScript, you can place it in a quoted, HTML-attribute-encoded data attribute and read it via `dataset`:

```html
<main id="page" data-display-name="ATTRIBUTE_ENCODED_VALUE">
  <h1 id="heading"></h1>
</main>
```

```js
const root = document.querySelector("#page");
document.querySelector("#heading").textContent = root.dataset.displayName;
```

If the architecture strictly requires embedding JSON inside a `script` element, use a serializer specifically built for the **HTML script raw-text context** that safely escapes closing `</script>` sequences (typically escaping `<` to its Unicode escape along with other needed characters), not plain `JSON.stringify` alone. Prefer framework/library helpers designed for this context and test parser behavior; do not hand-roll a serializer.

### 6.1 Event handler attributes are a JavaScript context

Avoid writing:

```html
<button onclick="doSomething('USER_INPUT')">Run</button>
```

The `onclick` attribute holds JavaScript code, not an ordinary text attribute. HTML attribute encoding does not turn data into a safe JavaScript value. Use `addEventListener` and pass data via properties/closures:

```js
const button = document.querySelector("#submit-button");
const recordId = pageData.recordId;

button.addEventListener("click", () => {
  openRecord(recordId);
});
```

## 7. CSS context

CSS also has its own syntax and resource-referencing capabilities. Do not interpolate arbitrary input into CSS declarations, selectors, or `<style>` blocks:

```html
<style>
  .profile { background-image: url("USER_INPUT"); }
</style>
```

HTML encoding is not CSS encoding. JavaScript string escaping also does not protect every CSS position. Safe practices are:

- Do not construct CSS rules from user strings.
- Use fixed class names and map allowed values.
- If a dynamic value like a color is needed, validate it with a strict syntax parser/allowlist and assign via the appropriate CSSOM property.
- For URLs in CSS, apply URL checks and resource policies; do not let arbitrary input construct `url(...)`.

Color mapping example:

```js
const themeColors = {
  blue: "#2457a7",
  green: "#18794e",
  gray: "#555555",
};

const selectedColor = themeColors[userChoice] ?? themeColors.gray;
document.querySelector("#badge").style.color = selectedColor;
```

Here, the value comes from a fixed map rather than arbitrary user-supplied CSS.

## 8. HTML comment and raw-text contexts

Do not place untrusted data into HTML comments:

```html
<!-- USER_INPUT -->
```

Comments have their own syntax and can be terminated prematurely by data containing delimiter characters. If notes or metadata are needed, use a text node or a properly encoded data attribute.

Elements such as `script` and `style` have raw-text regions; some other elements have special parsing rules. Do not assume a string escaped for HTML text remains safe when moved into these regions. Similarly, `textarea` and `title` have distinct parsing modes; use a context-aware template engine or DOM APIs instead of concatenating HTML strings.

## 9. HTML markup context: when is a sanitizer needed?

Sometimes a product must allow users to format content using a restricted subset of HTML, such as comments with bold text, links, or lists. In that case, the data needs to become **HTML markup** rather than plain text. This is a different requirement from the HTML text context.

Do not attempt to manually delete tags like `script` or filter keywords. HTML has many elements, attributes, namespaces, and browser error-recovery behaviors for malformed markup. A hand-written filter typically misses execution paths.

Use a proven, maintained HTML sanitizer with an appropriate element/attribute/protocol allowlist. Illustrative example with DOMPurify:

```js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"],
});

document.querySelector("#comment").innerHTML = cleanHtml;
```

This is a guiding example; inspect the sanitizer's URL/protocol configuration, library version, product requirements, and plugins. Do not enable `style`, event handlers, `srcdoc`, or complex namespaces without an evaluated justification. Sanitized HTML should be treated as **trusted output with a specific scope**, not a string safe for every context.

If the product only needs to display text, using `textContent` is simpler and safer than a sanitizer.

## 10. DOM sinks: where data becomes structure or code

A **source** is where untrusted data originates, such as URLs, forms, APIs, `postMessage`, storage, or user content. A **sink** is the API/property where data is used. DOM-based XSS typically occurs when data from a source reaches a dangerous sink without proper handling.

| Sink/API | Risk | Replacement or control |
| --- | --- | --- |
| `innerHTML` | Parses string as HTML | `textContent`; or a sanitizer when HTML is genuinely required |
| `outerHTML` | Replaces element with parsed markup | Node-creating DOM APIs; sanitizer if markup is required |
| `insertAdjacentHTML` | Parses string as HTML at specified position | `insertAdjacentText` or create nodes |
| `document.write` / `writeln` | Writes strings into document/parser | DOM APIs; avoid with untrusted data |
| `iframe.srcdoc` | Parses string as a separate HTML document | Avoid raw data; sanitize and sandbox/origin-isolate when needed |
| `eval`, `Function` | Interprets string as JavaScript | Never execute code from data; use JSON/schema-validated data |
| `setTimeout("...")` / `setInterval("...")` | String is interpreted as code | Pass a function callback |
| `element.href` / `src` | URL may use unsafe scheme or host | Parse, validate scheme/host, then assign |
| `setAttribute` | Semantics depend on attribute name | Use fixed, appropriate attributes only; validate URL/style/event contexts |
| CSSOM / `style` | Value can affect CSS/URLs | Map or validate against strict syntax |

Example using node APIs:

```js
const item = document.createElement("li");
item.textContent = untrustedLabel;
document.querySelector("#results").append(item);
```

Here, the data becomes only a text node. There is no step parsing the input string into markup.

## 11. Encoding, validation, and sanitization are different

Three techniques are frequently confused:

| Technique | Question it answers | Example |
| --- | --- | --- |
| **Output encoding** | How do we represent data as a literal in a specific context? | HTML text encode, attribute encode, URL component encode |
| **Validation** | Does data satisfy accepted business/format rules? | Allow only numeric IDs, HTTPS scheme, color enum |
| **Sanitization** | How do we strip dangerous structure/semantics while keeping permitted markup? | HTML sanitizer with tag/attribute allowlist |

None of the three fully replaces the other two. For example, validating a username's length does not make it safe to insert into HTML; output encoding does not prove a URL is HTTPS; an HTML sanitizer is not how you encode data for JavaScript.

### 11.1 Encode at the point of output

One piece of data can appear in multiple contexts:

```text
Username
  → HTML text on profile page
  → quoted attribute in tooltip
  → JSON response for frontend
  → email template
```

Each context requires its own representation. Store raw data and encode at the final sink. Do not store an HTML-encoded version in the database and reuse it across every output.

### 11.2 Avoid double encoding and wrong-order decoding

Encoding twice causes users to see literal entity strings. Decoding an already-encoded value and passing it into a dangerous sink can reintroduce XSS risk. Do not use `decodeURIComponent`, HTML entity decoding, or a generic "unescape" step as a cleaning mechanism. Identify the raw data, the final context, and encode exactly once at rendering time.

## 12. Auto-escaping in template engines and frameworks

Many modern template engines automatically escape variables when rendering HTML text or certain quoted attribute contexts. UI frameworks also default to creating text nodes when rendering expressions.

However, auto-escaping does not protect every position:

- Raw HTML syntax such as `dangerouslySetInnerHTML`, `v-html`, `{@html ...}`, or `|safe` generally bypasses auto-escaping.
- Interpolating into JavaScript, CSS, URLs, event-handler attributes, or HTML comments requires separate rules.
- Server-rendered templates later hydrated on the client can follow different data paths.
- Third-party libraries/plugins may internally call `innerHTML` or dangerous sinks.
- A template engine may escape HTML text without knowing scheme allowlists for `href`.

Review rule: know exactly which contexts your template engine escapes; inspect every escape-disabling point; avoid building HTML strings via concatenation; and verify the final DOM behavior in the browser.

## 13. Trusted Types and CSP support context protection

**Trusted Types** helps govern passing strings into certain dangerous DOM sinks. When supported by the browser and enforced by policy, sinks like `innerHTML` can require a `TrustedHTML` value instead of an arbitrary string.

Example header:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

The application must create the `app-html` policy with appropriate control logic, typically integrating a vetted sanitizer. Do not create a "trust any string" policy, as that defeats the mechanism's purpose.

**CSP** can restrict script sources, inline scripts, and resource-loading behaviors. A tight CSP using nonces/hashes helps reduce the impact of some XSS flaws, but CSP does not replace output encoding or sanitizers. Permitted scripts can still contain logic bugs or act as gadgets leading to unintended execution.

These two mechanisms are defense in depth:

- Fixing sinks/sources and encoding for the right context are the root defense.
- Trusted Types reduces arbitrary strings entering certain DOM sinks.
- CSP restricts which scripts and resources can execute.
- `HttpOnly` reduces the ability to read authentication cookies if XSS occurs.

No single mechanism alone proves an application is free of XSS.

## 14. HTML context and data in SVG/MathML

HTML documents can contain SVG and MathML. When the parser switches namespaces, some elements and attributes carry different semantics from standard HTML. Consequently, an HTML text encoder or a simple tag list should not be used to conclude that arbitrary SVG/MathML markup is safe.

If the product does not need user-supplied SVG/MathML, exclude those namespaces from the sanitizer allowlist. If needed, use a sanitizer supporting the respective namespaces, keep versions updated, and test in browsers. Do not let untrusted data control event attributes, URLs, or embedded content inside SVG.

## 15. Process for choosing context-appropriate handling

When reviewing a place where data enters the DOM, follow these steps in order:

1. **Locate the source:** does data come from URL, form, API, database, `postMessage`, storage, or a third party?
2. **Identify the sink:** does data enter a text node, attribute, URL, script, CSS, or HTML parser?
3. **Determine parser context:** is it HTML text, quoted attribute, URL attribute, JavaScript, CSS, comment, raw text, or markup needing a sanitizer?
4. **Pick the safest approach:** prefer `textContent`, `createElement`, safe properties/attributes, and separated data; use a sanitizer only if markup must be accepted.
5. **Validate semantically:** verify URL scheme/host, enum, ID, or business rules before assigning to sensitive properties.
6. **Encode at the sink:** use a context-matched encoder when server-rendering HTML strings.
7. **Add defense in depth:** CSP, Trusted Types, `HttpOnly`, and dependency controls per threat model.
8. **Verify actual DOM:** inspect elements/attributes after parsing, test edge inputs, and check the browser console.

## 16. Synthesis example: safely rendering a user profile

Suppose the API returns:

```json
{
  "displayName": "Minh Anh",
  "bio": "Loves learning web security",
  "website": "https://portfolio.example.test"
}
```

The frontend does not need to concatenate HTML strings. It can construct the DOM:

```js
const profile = await fetch("/api/profile").then((r) => r.json());

const heading = document.createElement("h1");
heading.textContent = profile.displayName;

const biography = document.createElement("p");
biography.textContent = profile.bio;

const website = document.createElement("a");
website.textContent = "Personal website";

try {
  const url = new URL(profile.website);
  if (url.protocol === "https:") {
    website.href = url.href;
    website.rel = "noopener noreferrer";
  } else {
    website.textContent = "Website not supported";
  }
} catch {
  website.textContent = "Invalid URL";
}

const container = document.querySelector("#profile");
container.replaceChildren(heading, biography, website);
```

In this example:

- `displayName` and `bio` are placed into text nodes.
- `website` is parsed and checked for scheme before setting `href`.
- No HTML strings are built from API data.
- If the product needs to render `bio` with HTML formatting, a dedicated sanitizer pipeline is required rather than changing `textContent` directly to `innerHTML`.

## 17. Hands-on verification in a lab environment

Perform these on a local page or lab app you manage, using dummy data. Never test payloads on external websites or someone else's account.

### Test A — Same input, two contexts

Create a page receiving query parameter `q`, rendering once with `textContent` and once with `innerHTML` in the lab. Use a string with HTML characters such as:

```text
<b>demo</b>
```

**Expected:** `textContent` displays the literal string; `innerHTML` creates a `<b>` element. This demonstrates that the same data has different meanings depending on the sink.

### Test B — Quoted attribute

Accept input as the `title` of an element. Compare template auto-escape/attribute encoding with manual HTML string concatenation. Inspect the DOM in the Elements panel to see what attributes the browser creates.

**Expected:** Values placed in quoted attributes and properly encoded do not create unexpected extra attributes. Do not use event-handler attributes in this test.

### Test C — URL scheme validation

Build a lab form accepting URLs and allowing HTTPS only. Test a valid HTTPS URL, HTTP, a relative URL, an unparseable string, and schemes outside the allowlist. Observe the `element.href` value after assignment.

**Expected:** Only policy-compliant URLs are assigned; HTML attribute encoding alone does not replace scheme checking.

### Test D — DOM sink inventory

In the lab code, search for uses of `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc`, `eval`, `Function`, and `setTimeout` with strings. For each occurrence, document the data source and sink context; replace with DOM APIs or a sanitizer as needed.

**Expected:** You can map out the source → transform → sink flow and identify what needs fixing. Not every occurrence of an API is a vulnerability; you must evaluate incoming data and how it is handled.

### Test E — Sanitizer and Trusted Types

In the lab, enable a sanitizer for a content area with restricted formatting. Test allowed markup and stripped markup. In a supporting browser, enable Trusted Types in report-only or enforced mode per test procedure; check the Console to identify which sinks still receive plain strings.

**Expected:** The sanitizer preserves the allowed markup set; Trusted Types helps detect/govern sinks per policy. Do not create a policy that returns raw input as trusted HTML.

## 18. Common thinking errors

| Misconception | Correct understanding |
| --- | --- |
| "HTML-escaping once makes it safe everywhere." | Each parser context requires separate handling; URL, JS, and CSS follow different rules from HTML text. |
| "Data from the database is already trustworthy." | Data may originate from users and persist long-term; it still must be encoded on render. |
| "Using `setAttribute` is safe for every attribute." | `href`, `src`, `style`, `srcdoc`, and event handlers carry special semantics. |
| "An HTML-encoded URL is a safe URL." | Scheme and host must be parsed/validated first, then encoded for the attribute context. |
| "`JSON.stringify` is always safe when embedded in `<script>`." | The HTML raw-text parser can close the script at `</script>`; a dedicated safe serializer or avoiding inline data is needed. |
| "A sanitizer is the same as an output encoder." | A sanitizer produces permitted markup; an encoder represents literal data within a context. |
| "CSP replaces fixing XSS." | CSP is a mitigation layer; sinks/sources and encoding must still be fixed properly. |
| "Trusted Types sanitizes automatically." | Trusted Types controls values entering sinks; policies must implement safe logic. |
| "`textContent` and `innerHTML` are just syntax variants." | `textContent` creates text; `innerHTML` parses markup. |

## 19. HTML context review checklist

- [ ] Identify sources and sinks for all untrusted data.
- [ ] Accurately classify HTML text, attribute, URL, JavaScript, CSS, comment, raw-text, or markup contexts.
- [ ] Prefer `textContent`, `createElement`, `append`, and data APIs over HTML string concatenation.
- [ ] Quote attributes and use an appropriate encoder when server-rendering.
- [ ] Never let users control attribute names, event handlers, or arbitrary CSS.
- [ ] Parse and allowlist-validate URL schemes, hosts, and paths before assigning.
- [ ] Do not interpolate untrusted data into scripts, styles, or comments.
- [ ] Sanitize user-supplied HTML with an appropriate allowlist.
- [ ] Do not use raw HTML syntax for uncontrolled data.
- [ ] Verify library/template auto-escaping and all escape-disabling points.
- [ ] Deploy CSP and Trusted Types as supplemental layers, not replacements for fixing sinks.
- [ ] Include tests for boundary inputs, final DOM, and real browsers.

## 20. Self-check questions

1. Why can the same string be safe in HTML text yet dangerous inside a quoted attribute?
2. Is HTML attribute encoding enough to protect `href`? Why must URL schemes be validated?
3. Why is `</script>` a special case when embedding JSON in an inline script?
4. Distinguish output encoding, validation, and sanitization with examples.
5. When should `textContent` be used, and when is a sanitizer required?
6. Why does `setAttribute("href", value)` still require URL validation?
7. At which layers do Trusted Types and CSP reduce XSS risk?
8. How do you trace source → sink in a DOM-based XSS flow?

## 21. Key takeaways

**HTML context governs how the browser parses data.** Determine whether data sits in HTML text, quoted attribute, URL, JavaScript, CSS, comment, raw-text, or markup context before choosing a handling method. No single escape function is safe across all positions.

Prefer inserting data into the DOM as text via `textContent` and DOM APIs; validate URLs by scheme/host; accept HTML markup only through a dedicated sanitizer; and use context-matched output encoders in server-rendered templates. CSP and Trusted Types are supplemental defense layers. **The goal is to ensure untrusted data is always treated by the browser as data, never turning into unintended structure or executable code.**
