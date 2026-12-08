# innerHTML

> **Chapter:** DOM security  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

`innerHTML` is a DOM property that allows reading or replacing the HTML content inside an element. When assigning a string to this property, the browser **parses the string into DOM nodes**. Consequently, if the string contains untrusted data, the application can unintentionally turn data into elements, attributes, or executable content. This is one of the most common DOM sinks leading to **DOM-based Cross-Site Scripting (DOM XSS)**.

Point to remember: `innerHTML` does not merely display a string. It instructs the HTML parser to interpret the string in the context of the target element. The safest approach when you only need to display text is to use `textContent`; if the product needs to allow a limited set of HTML, you must use a dedicated sanitizer, manage the policy, and test the result after the browser parses it.

## 1. Learning Objectives

After this lesson, you can:

1. Explain `innerHTML` as an HTML parsing sink and why untrusted data can create unintended DOM structures.
2. Distinguish between `innerHTML`, `textContent`, `innerText`, `outerHTML`, and `insertAdjacentHTML`.
3. Identify the source → transform → sink flow in DOM XSS.
4. Understand the limitations of assuming that script elements inserted via `innerHTML` will or will not execute automatically.
5. Choose between node-creating DOM APIs, HTML sanitizers, and Trusted Types.
6. Design an HTML/attribute allowlist suited to product needs.
7. Explain the roles and limitations of CSP, Trusted Types, and DOMPurify.
8. Test `innerHTML` safely using dummy data in a lab environment.

## 2. How Does `innerHTML` Work?

`element.innerHTML` has two usage modes:

- **Read:** returns the serialization of child nodes as an HTML string.
- **Write:** parses the assigned string as an HTML fragment in the context of the target element, then replaces existing child nodes with the parsed result.

Example:

```html
<div id="message"></div>
```

```js
const message = document.querySelector("#message");
message.innerHTML = "<strong>Hello!</strong>";
```

The browser creates a `<strong>` element and a text node inside it. The updated DOM has an equivalent structure to:

```html
<div id="message">
  <strong>Hello!</strong>
</div>
```

This is the difference from `textContent`: `textContent` creates text content, whereas `innerHTML` instructs the browser to parse markup. If the data contains HTML syntax, the parser can create elements and attributes according to that syntax's meaning.

## 3. Why Is `innerHTML` an Injection Sink?

An *injection sink* is an API that accepts data and interprets it as structure or code with special meaning. `innerHTML` is a sink because it turns strings into DOM.

A DOM XSS flow typically looks like:

```text
Untrusted source
  → data processing/transformation
  → HTML parsing sink (innerHTML)
  → browser creates DOM
  → unintended structure or behavior
```

Untrusted data sources can include:

- Query strings or fragments in the URL.
- Form input, comments, display names, or product descriptions.
- API responses, database records originating from users.
- `postMessage` from another window/iframe.
- `localStorage`, `sessionStorage`, IndexedDB, or client-side caches.
- Third-party content or data imported from files.

Example of an unsafe approach:

```js
const params = new URLSearchParams(location.search);
const name = params.get("name") ?? "";

document.querySelector("#greeting").innerHTML = `Hello ${name}`;
```

`name` comes from the URL, so a user can control it. Template strings only concatenate strings; they do not HTML-encode. When assigning the result to `innerHTML`, the browser parses the entire string as markup.

If you only want to display the name:

```js
document.querySelector("#greeting").textContent = `Hello ${name}`;
```

Here, characters like `<`, `>`, or quotes in the name are displayed as data, not turned into HTML structure.

## 4. Distinguishing DOM Content APIs

| API | Behavior | Parses String as HTML? | Security Recommendation |
| --- | --- | --- | --- |
| `textContent` | Reads/writes text content of a node and descendants | No | Prefer when displaying text |
| `innerText` | Reads/writes text based on visual rendering/layout | Does not parse string as HTML on write | May trigger layout calculations; do not use to render markup |
| `innerHTML` | Reads/writes HTML inside an element | Yes | Use only for trusted static HTML or sanitized/TrustedHTML output |
| `outerHTML` | Reads/writes serialization of the element itself and descendants | Yes on write | Similar sink; can replace the current element |
| `insertAdjacentHTML` | Parses fragment and inserts at a specified position | Yes | Requires the same controls as `innerHTML` |
| `insertAdjacentText` | Inserts a text node | No | Safer choice when text is needed |
| `createElement` + `append` | Creates nodes and attaches them to the DOM | Does not parse string as HTML | Preferred for dynamic DOM |

Example using DOM APIs:

```js
const item = document.createElement("li");
item.textContent = userSuppliedLabel;
document.querySelector("#results").append(item);
```

In this case, `userSuppliedLabel` simply becomes a text node. No client-side HTML encoder is needed to make it safe markup.

## 5. `innerHTML` Is Not a Text-Creation Tool

If the content to display is plain text, use:

```js
const output = document.querySelector("#output");
output.textContent = untrustedText;
```

Do not use:

```js
output.innerHTML = untrustedText;
```

The difference is not just how it looks. `innerHTML` can create elements, attributes, URLs, or structures with special behavior. `textContent` does not invoke the HTML parser to interpret input.

Some applications need line breaks or text emphasis. You do not necessarily have to switch to `innerHTML`: you can create fixed `<br>` and `<strong>` nodes in code and set dynamic content with `textContent`.

```js
const message = document.createElement("p");
const label = document.createElement("strong");
label.textContent = userName;

message.append("Hello ", label, document.createElement("br"));
message.append(document.createTextNode(userMessage));
document.querySelector("#output").replaceChildren(message);
```

Markup is created by static code; user data is placed solely inside text nodes.

## 6. Misconceptions About Script Elements Inserted via innerHTML

An important point to understand accurately: **`<script>` elements created when assigning a string via `innerHTML` usually do not execute like scripts freshly loaded by the initial HTML parser**. However, this does not make `innerHTML` a safe API.

HTML injection can still lead to XSS through other constructs, such as event-handler attributes, URLs with dangerous schemes, SVG, or elements/attributes with browser-specific active behaviors. An attacker does not need to rely solely on `<script>` to execute code.

Therefore:

- Do not use the “script tags don't run” rule as an excuse to pass raw input into `innerHTML`.
- Do not build custom filters that only strip `<script>`; there are many ways to produce unintended behavior.
- Treat `innerHTML` as a sink requiring control even when a test payload does not trigger script execution.
- Inspect both the final DOM and browser behavior, not merely search for `<script>` strings in responses.

## 7. `innerHTML` Replaces Descendants and Can Affect the Application

When assigning `innerHTML`, the browser removes existing child nodes and creates new nodes from the string. This can:

- Lose event listeners attached directly to old child nodes.
- Lose input state, selection, focus, or widget state.
- Recreate elements with duplicate IDs or names that can affect DOM access.
- Trigger callbacks/lifecycle hooks of registered custom elements when corresponding nodes are created and connected.
- Alter DOM structure that other code is referencing.

If you need to update part of the UI, consider `replaceChildren`, `append`, `replaceWith`, or updating specific properties instead of serializing entire HTML blocks into strings and re-parsing them.

Do not reuse references to old nodes after replacing descendants. If a component holds state or uses event delegation, design DOM updates according to the framework's lifecycle.

## 8. Context Parsing and Namespaces

`innerHTML` parses fragments in the context of the target element. The same string can be processed differently when placed inside a `div`, `table`, `select`, or an element belonging to the SVG/MathML namespace.

For example, HTML tables have specific node insertion and arrangement rules. The browser may automatically create or move elements to repair invalid markup. SVG and MathML have namespaces and attribute semantics distinct from regular HTML.

This has two consequences:

1. Do not assume a string sanitized in one context is safe when moved to another context.
2. The sanitizer must support the exact markup types and namespaces accepted by the product.

If the application does not need user-supplied SVG/MathML, exclude them from the allowlist. If support is required, use a namespace-aware sanitizer and keep the library updated.

## 9. When Does a Product Actually Need innerHTML?

Some features must display formatted HTML content, for example:

- Articles or descriptions with paragraphs, headings, and lists.
- Comments supporting bold, italics, and links.
- Documentation content converted from Markdown to HTML.
- Emails or rich-text content edited via an editor.

In these cases, using only `textContent` would lose formatting functionality. However, you should not allow arbitrary HTML. You must define **a minimal set of markup** based on product requirements, then sanitize using a dedicated library.

For instance, a comment allowlist might only include `p`, `strong`, `em`, `ul`, `ol`, `li`, `a`, and a few necessary attributes such as `href` and `title`. Do not allow `style`, event handlers, `iframe`, `object`, `embed`, `srcdoc`, or custom elements by default.

## 10. Sanitization with DOMPurify

DOMPurify is a popular HTML sanitizer library. It parses markup and strips disallowed structures/attributes according to a policy. Example:

```js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"],
  FORBID_ATTR: ["style"],
});

document.querySelector("#comment").innerHTML = cleanHtml;
```

This is an illustrative example, not a configuration suitable for every product. You must verify URL/protocol policies, `target` and `rel` requirements, accessibility attributes, and the library version. If only HTTPS links are allowed, configure and validate URLs accordingly; do not assume a tag allowlist restricts all URL destinations per business rules.

### 10.1 A Sanitizer Is Not an Encoder

A sanitizer produces HTML markup conforming to a chosen policy. Output encoding represents data as a literal within a context. The two are distinct:

| Technique | When to Use | Example |
| --- | --- | --- |
| `textContent` | Displaying text only | Names, plain descriptions, notifications |
| Output encoding | Server rendering data into an HTML context | HTML text/attribute encoding |
| Sanitization | Needing to allow a subset of user-supplied HTML | Rich text/comments |
| URL validation | Data will become a URL | URL parsing, scheme/host allowlisting |

Do not use an HTML sanitizer to “clean” JavaScript, CSS, or URLs everywhere. Do not use an HTML encoder and then treat the output as safe HTML to parse.

### 10.2 Keep the Sanitizer and Configuration Up to Date

Parser bugs and sanitizer bypasses can be discovered over time. You should:

- Update DOMPurify through your dependency management process.
- Monitor advisories/security releases for the library.
- Use a minimal allowlist configuration and maintain regression tests.
- Never modify sanitized output using unsafe string concatenation.
- Never use homegrown regex-based sanitizers.
- If sanitizing server-side, use a supported, up-to-date DOM implementation; fake or outdated DOM environments can differ from real browsers.

## 11. Mutation XSS and Modifying Markup After Sanitization

Certain issues known as **mutation XSS (mXSS)** involve how browsers parse, serialize, and re-parse markup. A piece of HTML may have its structure altered by the parser; if an application takes serialized output or transforms markup after sanitization and passes it back into a sink, the final result may differ from the structure originally evaluated by the sanitizer.

To reduce risk:

- Use a modern, updated sanitizer supporting target browsers and namespaces.
- Avoid altering HTML strings after sanitization using regexes or appending attributes.
- Avoid sanitizing in one parser context and moving the output to another context without evaluation.
- Never take sanitized `innerHTML`, edit it arbitrarily, and reassign it to `innerHTML`.
- Test the post-parse DOM in target browsers and add regression cases for edge-case markup.

A sanitizer is not a license to process arbitrary HTML everywhere. The policy must be bound to the specific usage context.

## 12. Trusted Types Protects innerHTML

**Trusted Types** is a browser mechanism that helps control passing strings into certain injection sinks. When enforcement is enabled, sinks like `innerHTML` can require a `TrustedHTML` typed value instead of an arbitrary string.

Example response header:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

The application must create an allowed policy:

```js
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
      ALLOWED_ATTR: ["href", "title"],
      RETURN_TRUSTED_TYPE: false,
    });
  },
});

const trustedMarkup = htmlPolicy.createHTML(untrustedHtml);
document.querySelector("#comment").innerHTML = trustedMarkup;
```

In the `createHTML` callback, DOMPurify returns a string so the Trusted Types policy wraps it as `TrustedHTML`; that is why the example sets `RETURN_TRUSTED_TYPE: false`. Actual configuration must follow the DOMPurify version and the Trusted Types integration supported by the library.

**Trusted Types does not sanitize on its own.** The `createHTML` policy must contain safe logic. If a policy returns the input unchanged, every string gets labeled trusted and the mechanism loses its effectiveness. Never create a default policy that allows all strings just to silence console errors.

Trusted Types support varies across browsers. Have a compatibility strategy and test on target browsers; do not drop the sanitizer simply because some browsers do not support enforcement.

## 13. CSP Adds Defense in Depth

Content Security Policy can restrict script sources and ways of executing code. A strict policy can reduce the impact of certain XSS payloads, but it does not turn `innerHTML` into a safe sink.

Illustrative policy:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
```

`{RANDOM_PER_RESPONSE}` is a placeholder; the server must generate a sufficiently random nonce, unique per response, and attach the matching nonce to permitted scripts. Never put literal placeholders into production. CSP can block many inline event handlers and unauthorized scripts, yet other execution paths, trusted scripts, or flawed application logic can still pose risks.

Combining layers:

- `textContent`/safe DOM APIs treat data as data.
- Sanitizers handle cases requiring HTML markup.
- Trusted Types controls passing strings into sinks.
- CSP restricts script sources and behaviors.
- HttpOnly reduces the ability of scripts to read session cookies.

Each layer addresses a different piece; no single layer replaces all the others.

## 14. Other HTML Sinks to Review Alongside innerHTML

When auditing for DOM XSS, do not look only for `innerHTML`. The following APIs can also parse or create structure from strings:

| Sink/API | Behavior | How to Handle |
| --- | --- | --- |
| `outerHTML` | Parses and replaces the element | DOM APIs; sanitizer/TrustedHTML if markup is needed |
| `insertAdjacentHTML` | Parses fragment and inserts at a position | Same as `innerHTML` |
| `document.write` | Writes string into the document parser | Avoid with dynamic data; use DOM APIs |
| `iframe.srcdoc` | Parses string as an iframe document | Do not use raw input; consider sanitizer, sandbox, and separate origin |
| `Range.createContextualFragment` | Parses string into a fragment by context | Treat as an HTML injection sink |
| `DOMParser.parseFromString(..., "text/html")` | Parses string into an HTML document | Parsing is not sanitization; control before moving nodes to live DOM |
| `setHTMLUnsafe` | HTML parsing API capable of accepting unsanitized markup | Use only with appropriate protections and clear understanding of semantics |

Some browsers/APIs offer built-in HTML sanitization methods currently rolling out with varying support levels. Use them only after verifying compatibility, semantics, and policies. Do not mistake an API containing “HTML” or “parse” in its name for an automatic sanitizer.

## 15. DOM Clobbering and IDs/Names from Untrusted HTML

HTML injection does not only create scripts. Elements with `id` or `name` can affect how certain DOM properties are accessed, leading to **DOM clobbering**: markup shadows or alters values that application code expects to be existing objects/properties.

For example, legacy code relying on global named properties like `window.someForm` or `document.someElement` can be affected by elements created from untrusted HTML. This is one reason to control `id`, `name`, forms, and elements allowed in rich HTML.

Countermeasures:

- Do not rely on global named properties; query nodes explicitly with `querySelector` and check types/relationships.
- Do not allow arbitrary `id`/`name` attributes in rich-text content unless necessary.
- Use an appropriate sanitizer and allowlist.
- Do not treat HTML escaped in one place as trustworthy for all other DOM logic.

## 16. Reviewing Source → Transform → Sink

When you find `innerHTML`, trace the entire data flow:

```mermaid
flowchart LR
    A["Source: URL / API / storage / postMessage"] --> B["Transform: string concat / decode / sanitize"]
    B --> C{"Which sink?"}
    C -->|"innerHTML"| D["HTML parser creates DOM"]
    C -->|"textContent"| E["Creates text node"]
    D --> F["Check markup/attribute/URL and behavior"]
    E --> G["Displayed as plain text"]
```

Review questions:

1. Who controls the data? Can it be altered via URL, API, storage, or postMessage?
2. Is the data decoded or concatenated after sanitization?
3. Does the sink truly need HTML, or only text/DOM nodes?
4. If HTML is needed, does the allowlist restrict tags, attributes, URL schemes, and namespaces?
5. Does the sanitizer run immediately before the sink using an up-to-date version?
6. Is Trusted Types enforcement enabled? Does the policy actually sanitize or just return input?
7. Does CSP appropriately restrict scripts?
8. Are the final DOM and browser behavior tested with edge-case inputs?

Do not conclude every `innerHTML` is a vulnerability: static markup strings controlled by code may be legitimate. However, every dynamic data path entering a sink must be evaluated, even when data comes from a backend or database.

## 17. Lab Verification Practice

Perform this on a local application or lab page you manage, using dummy data. Do not test payloads on external websites or other people's accounts.

### Exercise A — Comparing innerHTML and textContent

Create two display areas:

```html
<div id="as-text"></div>
<div id="as-html"></div>
```

Run:

```js
const sample = "<strong>Lab demo</strong>";
document.querySelector("#as-text").textContent = sample;
document.querySelector("#as-html").innerHTML = sample;
```

**Expected:** The first area displays the literal character string; the second creates a `<strong>` element. You do not need a code-execution string to see the difference between text and markup.

### Exercise B — Observing Replaced Descendants

Create an element with child nodes and an event listener. Assign a new markup string to `innerHTML`, then check the old node reference, event listener, and focus.

**Expected:** Old descendants are replaced; the old reference no longer represents a node in the DOM. Note the UI impact before deciding to use `innerHTML` for partial updates.

### Exercise C — Sanitizer Allowlist

On a lab page with DOMPurify, test dummy rich-text content containing paragraphs, bold text, links, and tags/attributes outside the allowlist. Render the sanitizer output into a preview area.

**Expected:** Tags/attributes outside the policy are stripped; valid markup still renders. Check both link URLs and the final DOM, not just the string returned by the sanitizer.

### Exercise D — Trusted Types

In a browser supporting Trusted Types, enable CSP enforcement in the lab environment. Try assigning a string directly to `innerHTML`, then use a sanitizer-backed policy to create `TrustedHTML`.

**Expected:** Assigning a string not approved by a policy is blocked; values created by the policy are accepted. If the policy returns the input unchanged, the test does not prove the sanitizer is safe.

### Exercise E — Sink Inventory

Search for `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc`, `createContextualFragment`, and `DOMParser`. Record the source, transform, sink, data type, and business justification for needing markup. Replace text-only cases with DOM APIs.

**Expected:** Each sink has a clear decision: remove sink, use text API, or retain with sanitizer/Trusted Types and regression tests.

## 18. Common Mistakes

| Mistake/Assumption | Why It Is Problematic | Remediation |
| --- | --- | --- |
| Using `innerHTML` to display text | Browser parses input as markup | Use `textContent` |
| Stripping only `<script>` tags | Event handlers, URLs, and many other constructs remain | Use an allowlist-based HTML sanitizer |
| Assuming scripts inserted via innerHTML don't run so it's safe | Other HTML injection paths can still lead to XSS | Treat any dynamic data entering `innerHTML` as requiring control |
| Sanitizing with regex | HTML parsers are complex; regexes easily miss edge cases | Use DOMPurify or a proven sanitizer |
| Concatenating strings after sanitizing | Can break the applied policy | Do not modify output arbitrarily; sanitize right before the sink |
| Reusing the same output across all contexts | HTML contexts/namespaces differ | Bind the sanitizer to the usage context |
| Creating a Trusted Types policy that trusts all input | Every string gets labeled trusted | The policy must perform real sanitization/validation |
| Enabling only CSP | CSP does not fix DOM creation flaws and trusted scripts may exist | Fix source/sink, use sanitizer, TT, and CSP |
| Ignoring custom elements/IDs/names | Can trigger lifecycles or DOM clobbering | Restrict markup and inspect the DOM |
| Trusting HTML from the database | Stored data may originate from users | Evaluate by provenance and sanitize/encode at output |

## 19. innerHTML Review Checklist

- [ ] Locate all assignments to `innerHTML` and equivalent HTML sinks.
- [ ] Identify the source and whether users/external parties can control the data.
- [ ] If only text is needed, replace with `textContent`, `insertAdjacentText`, or DOM APIs.
- [ ] If markup is needed, define an allowlist of tags, attributes, URL schemes, and namespaces.
- [ ] Use an up-to-date, proven sanitizer; do not filter manually with regex.
- [ ] Do not alter sanitized output by string concatenation or moving to another context.
- [ ] Evaluate `id`, `name`, custom elements, forms, and DOM clobbering.
- [ ] Consider Trusted Types enforcement with a policy backed by a real sanitizer.
- [ ] Deploy an appropriate CSP as a defense-in-depth layer.
- [ ] Inspect the post-parse DOM, not just the pre-parse HTML string.
- [ ] Include regression tests for the sanitizer, URLs, SVG/MathML, and edge-case markup if supported.
- [ ] Monitor/update sanitizer dependencies and test on target browsers.

## 20. Self-Check Questions

1. Why is `innerHTML` called an HTML injection sink?
2. What is the security difference between `innerHTML` and `textContent`?
3. Why does the fact that `<script>` inserted via `innerHTML` usually does not execute fail to prove the sink is safe?
4. When does a product have a legitimate reason to use `innerHTML`?
5. What components besides tag names must a sanitizer control?
6. Why should you not edit or append strings after sanitization?
7. What does Trusted Types control and why must the policy still sanitize?
8. Does `Vary`/CSP replace sanitizers or safe DOM APIs?
9. How can DOM clobbering arise from untrusted HTML?
10. How do you verify that a source → transform → sink flow is safe?

## 21. Key Takeaways

`innerHTML` reads or replaces HTML inside an element by instructing the browser to parse a string into DOM. When the string contains untrusted data, the parser can create unexpected structures and attributes, leading to DOM XSS. The fact that a type of script element inserted via `innerHTML` usually does not execute on its own does **not** make this sink safe.

If displaying plain text, use `textContent` or node-creating DOM APIs. If rich HTML is needed, use a dedicated sanitizer with a minimal allowlist, keep the library updated, and inspect the final DOM. Trusted Types helps control sinks and CSP reduces unintended execution; both are complementary layers. **Pass only controlled markup into `innerHTML`, and always know where data comes from, how it is processed, and how the parser will interpret it.**
