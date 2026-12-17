# Event handler attributes are a dangerous context

This lesson falls within the scope of `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, in the **HTML context** chapter. This scope designs controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. These controls help prevent injection and XSS, handle dangerous files, and limit data leakage through logs, APIs, and shells.

An ordinary HTML attribute like `title` normally holds data for the browser to display. Event attributes such as `onclick`, `onerror`, `onload`, or `onfocus` have different semantics: their values are processed by the browser as **JavaScript code attached to an event**. Consequently, an event-handler attribute is a dangerous context. If untrusted data is placed into the value of such an attribute, the data can become executable code when the event fires.

A common point of confusion is that event-handler attributes still reside within HTML syntax, yet the inner value is interpreted according to JavaScript syntax. HTML attribute encoding can protect the HTML attribute boundary, but it does not turn untrusted JavaScript code into harmless data. The best defense is to never put data into event-handler attributes; register behavior with application-controlled JavaScript via `addEventListener()`.

## 1. Why are event-handler attributes a dangerous context?

The browser parses the HTML document first, then processes the value of an event-handler attribute as JavaScript program content. This is a nested context:

1. The HTML parser identifies the attribute name and the boundaries of the attribute value.
2. Character references within the HTML attribute are decoded according to HTML rules.
3. The value of the event-handler attribute is compiled/processed as JavaScript code for the corresponding event.
4. When the event triggers, the handler executes in the context of the page.

The example below illustrates a pattern to avoid; `untrustedValue` is data controlled by a user or external system:

```html
<button onclick="{{ untrustedValue }}">Execute</button>
```

The template engine may HTML-escape the value to prevent it from breaking out of quotes or attribute structure. However, the browser decodes HTML character references before processing the handler. The value remains JavaScript content. Therefore, auto-escaping for HTML attributes is insufficient to make an event-handler attribute containing untrusted data safe.

Putting quotes around the value does not solve the problem either. Quotes define the HTML attribute boundary; they do not change the fact that the content of an event handler is JavaScript code. Likewise, URL encoding, JSON serialization, or a generic HTML escape function is not a solution for embedding data inside handlers.

## 2. Identifying event handler locations

HTML has many event-handler attributes, usually starting with `on`. Some common examples:

| Event group | Example attributes | Elements where found | Risks to note |
|---|---|---|---|
| User interaction | `onclick`, `ondblclick`, `onfocus`, `onblur` | Buttons, inputs, links, and interactive elements | Code runs when user interacts or element receives focus |
| Input | `oninput`, `onchange`, `onsubmit` | Forms and controls | Code runs during form input or submission flows |
| Load and lifecycle | `onload`, `onerror`, `onpageshow` | Images, media, window, and certain other elements | Code may run on load completion or when an error occurs |
| Media | `onplay`, `onpause`, `onended` | Audio, video | Code runs when media playback state changes |
| SVG | Corresponding event handlers on SVG elements | Inline SVG or SVG documents | SVG can also contain handlers and active structures |

The list above is illustrative, not an exhaustive allowlist. Event names and support depend on the element, browser version, and document context. In security controls, treat every event attribute recognizable by the parser as a dangerous context; do not try to maintain a denylist by searching for a few popular names.

Do not only search for the string `onclick`. Attributes can appear with mixed casing, be generated via templates, added via DOM APIs, or reside inside SVG. Audit everywhere data enters HTML, everywhere the application creates dynamic attributes, and every sink that can interpret content as code.

## 3. Why HTML attribute encoding does not protect JavaScript inside handlers

Output encoding must match the final parser. For an ordinary attribute like `title`, the goal is to keep the value within the HTML attribute boundary. For `onclick`, after the HTML parser processes the attribute, the browser continues interpreting the content as JavaScript. These are two distinct syntax layers.

| Location | How the browser interprets the value | Appropriate control |
|---|---|---|
| HTML text node | Text between tags | `textContent` or template auto-escape for HTML text |
| Ordinary attribute like `title` | Attribute value | Fixed attribute, quoted, HTML attribute encoding or appropriate DOM API |
| Event-handler attribute like `onclick` | JavaScript code bound to an event | Do not insert data; register handler with `addEventListener()` |
| URL attribute like `href` | URL interpreted per navigation policy | Parse URL, check scheme/host, encode components, and HTML-attribute encode |
| HTML rich text | HTML structure parsed by the browser | Parser-based HTML sanitizer with a strict allowlist |

A string escaped for an HTML attribute can still carry meaning in JavaScript once the browser decodes character references. Conversely, JavaScript string escaping does not protect the outer HTML delimiters if that string is improperly embedded in markup. Nested contexts make custom encoders error-prone.

Do not attempt to solve the problem by stripping quotes, parentheses, or a few "suspicious" characters. JavaScript has a broad syntax, and a character denylist does not fully model how the parser handles expressions. Nor should you use regexes to turn an arbitrary string into "safe JavaScript".

## 4. Do not pass data into event handler attributes

Keep markup static and attach behavior using application-controlled JavaScript. HTML example:

```html
<button id="save-button" type="button">Save</button>
```

JavaScript in an application module or file:

```js
const saveButton = document.querySelector("#save-button");

saveButton.addEventListener("click", () => {
  saveRecord();
});
```

`addEventListener()` accepts a function reference. It does not require the application to turn data strings into JavaScript code. The handler function is defined in application code, reviewed, and tested like the rest of the program.

Do not use the following equivalents with untrusted data:

```js
// Unsafe: assigning a string as handler content.
element.setAttribute("onclick", untrustedValue);

// Unsafe: turning a string into a program.
element.onclick = new Function(untrustedValue);
```

Assigning a function reference to the DOM `onclick` property is one way to register a handler in application code, though `addEventListener()` is generally clearer and supports multiple listeners as well as better lifecycle management. What must be avoided is assigning untrusted strings to handlers or compiling strings into code.

## 5. Use data attributes as data, not as code

Sometimes the UI needs to attach an action identifier to an element so JavaScript can act based on configuration. You can use `data-*` attributes with identifier values belonging to an allowlist. This value remains data; JavaScript selects a predefined function.

HTML:

```html
<button type="button" data-action="save">Save</button>
<button type="button" data-action="cancel">Cancel</button>
```

JavaScript:

```js
const actions = new Map([
  ["save", saveRecord],
  ["cancel", cancelEdit]
]);

document.querySelectorAll("button[data-action]").forEach((button) => {
  const actionName = button.dataset.action;
  const handler = actions.get(actionName);

  if (handler) {
    button.addEventListener("click", handler);
  }
});
```

The application accepts only known action names and maps them to existing function references. Do not use `eval`, `Function()`, or a similar mechanism to execute `data-action` values. If values come from the server or user, allowlist validation is still required; `data-*` is not automatically trustworthy just because it sits in HTML.

If user-supplied content needs to be displayed alongside the element, set the content using `textContent`. You can use `data-*` for identifiers or fixed choices, but never store JavaScript snippets, HTML, or expressions to be executed inside them.

## 6. Frameworks and template engines: understand auto-escaping boundaries

Frameworks typically provide their own event registration mechanisms. Pass function references or callbacks according to the framework's API. For instance, in a component framework, passing a callback generally looks like:

```jsx
function SaveButton() {
  function handleSave() {
    saveRecord();
  }

  return <button type="button" onClick={handleSave}>Save</button>;
}
```

Here `onClick` is a framework prop accepting a function reference per the framework's contract; it is not a string interpolated into an HTML event-handler attribute. Do not replace callbacks with strings from APIs or user content. Avoid escape hatches like `dangerouslySetInnerHTML` unless there is a clear need and content has passed an appropriate sanitizer.

Server-side template engines usually auto-escape variables when placed in HTML text or ordinary attributes. That mechanism does not make an event-handler attribute a safe place to embed dynamic JavaScript. Do not assume the template engine understands and protects every nested syntax layer. Keep handlers inside application-controlled JavaScript files or modules.

With frameworks supporting directive syntax such as `@click`, `v-on`, or similar event bindings, handler expressions must be code defined in the application. Do not compile user-supplied templates and do not place data strings in expression positions. Template compilation can turn template content into executable code.

## 7. Rich HTML and sanitizers

If the product needs to let users author rich-text content—such as paragraphs, bold text, or links—use a parser-based HTML sanitizer and an allowlist policy. The policy must strip event-handler attributes, script-capable elements, and dangerous attributes. Do not write custom regexes to remove names starting with `on`, because HTML has complex syntax, normalization, and error-recovery rules.

Example using DOMPurify with a restricted set of tags and attributes:

```js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

contentElement.innerHTML = cleanHtml;
```

This example assumes DOMPurify is installed, up to date, and properly configured for the environment. Because `onclick` and other event-handler attributes are not in the allowlist, they will not be retained. URL policies for `href` must also be checked; the sanitizer must reject disallowed schemes. Only pass the output into HTML contexts supported by the library.

Do not modify the HTML string after sanitization by concatenating more data or manually adding attributes. Post-sanitizer operations can reintroduce event handlers or dangerous constructs. If the DOM needs changes afterward, use DOM APIs and place data into text nodes or safe fixed attributes.

Sanitization is strictly for cases where a subset of markup must be allowed. If only text needs to be displayed, `textContent` or auto-escaping is simpler and reduces the bug surface.

## 8. Content Security Policy as an additional defense layer

Content Security Policy (CSP) can help reduce the impact of XSS by restricting which scripts are allowed to execute. A strict policy typically avoids allowing inline scripts and inline event handlers; it uses nonces or hashes for necessary scripts and allows only controlled sources.

High-level example policy:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{per-response-random-value}'; object-src 'none'; base-uri 'self'
```

The nonce value must be randomly generated, cryptographically strong, and unique per response; the example above is a placeholder and must not be used literally. Actual configurations must be tested with the application, resources, and deployment requirements. Avoid enabling `unsafe-inline` to make event handlers work; doing so undermines the goal of blocking inline scripts. CSP can block certain handler execution paths, but does not replace eliminating dangerous contexts and handling data properly.

You can deploy CSP in report-only mode first to observe violations, then transition to enforcement once legitimate dependencies are handled. Monitor reports without logging or storing sensitive data from requests.

## 9. Adjacent sinks that also need auditing

Event-handler attributes are not the only places that can turn data into behavior. When reviewing HTML contexts, also audit:

| Sink | Why attention is needed | Handling |
|---|---|---|
| `innerHTML` / `outerHTML` | Parser builds DOM from HTML string | Use `textContent`; if rich HTML is needed, use a maintained sanitizer |
| `insertAdjacentHTML` | Inserts string and parses as HTML | Use DOM APIs; sanitizer for rich HTML |
| Event-handler attribute | Value is processed as JavaScript | Do not insert data; use `addEventListener()` |
| `href` / `src` | Browser navigates or loads resources by URL | Parse and allowlist scheme/host; encode components and HTML attribute |
| `srcdoc` | Value is parsed as a separate HTML document | Avoid untrusted data; if mandatory, sandbox and sanitize under strict policy |
| `style` / `<style>` | CSS has syntax and can contain URLs | Use fixed/allowlisted values and specific style APIs; avoid CSS concatenation |
| Inline SVG | Can contain event attributes and active structures | Dedicated sanitizer or rasterize; control source and origin |

Do not pass untrusted data into a sink merely because it has been HTML-escaped. You must understand the parser and behavior of the final sink.

## 10. Audit and refactoring example

Suppose an application stores user-supplied display names and renders a welcome button. An unsafe implementation places data into an event handler to create dynamic behavior:

```html
<!-- Do not use data to construct handler content. -->
<button onclick="{{ userControlledHandler }}">Open profile</button>
```

Separate display data from behavior:

```html
<button id="open-profile" type="button">Open profile</button>
<span id="welcome-name"></span>
```

```js
const name = await loadDisplayName();
document.querySelector("#welcome-name").textContent = name;

document.querySelector("#open-profile").addEventListener("click", () => {
  openCurrentProfile();
});
```

In the safe example, the display name goes into a text node, while button behavior is defined in application JavaScript. No user string is interpreted as code. If the button needs to open a specific profile, take a validated identifier, verify authorization on the server, and invoke the appropriate API; do not turn the identifier into a handler code snippet.

## 11. Testing the event-handler context

Testing must cover server rendering, client-side DOM, and content update flows after page load. Checking only the initial HTML response can miss handlers added dynamically by JavaScript or component frameworks.

Cases to check:

- No user data is placed into `onclick`, `onerror`, `onload`, `onfocus`, or other event-handler attributes.
- Strings with special characters rendered into HTML text or ordinary attributes still display properly and create no unintended structure.
- Data from APIs is placed only into text nodes or fixed attributes via appropriate APIs.
- `data-*` values only select actions in an allowlist and are never evaluated as code.
- Rich HTML has event handlers, script-capable elements, and disallowed URL schemes stripped.
- The DOM contains no `on*` attributes created from data; check both HTML elements and SVG if SVG is supported.
- CSP disallows inline handlers in production configuration; violation reports are monitored.
- Error routes, admin pages, email templates, notifications, and database-rendered content follow the same rules.

Useful automated checks:

1. **Static search/code review:** search for event-handler attributes in templates and assignments to `.onclick`, `setAttribute` with `on...` names, `innerHTML`, `insertAdjacentHTML`, `eval`, and `Function()`; trace data sources entering each sink.
2. **DOM integration test:** after rendering test data, traverse the DOM for attribute names starting with `on` and confirm no handlers originate from data.
3. **Browser test:** confirm UI behavior still works via listeners registered in code; test invalid HTML content and rich text cases.
4. **CSP test:** confirm inline handlers are blocked under production policy and legitimate scripts still run via nonces/hashes or allowed sources.
5. **Regression test:** preserve cases that previously exposed dangerous contexts to re-run when changing template engines, frameworks, or sanitizers.

## 12. Common pitfalls

| Pitfall | Why it is unsafe | Remediation |
|---|---|---|
| HTML-escaping then placing in `onclick` | HTML parser decodes character references before processing JS handler | Do not place data in event-handler attributes |
| Only putting value in quotes | Quotes only protect the HTML attribute boundary | Remove dynamic handlers; register listeners with function references |
| Stripping a few characters with regex | Does not fully model JavaScript and parser rules | Do not generate code from data; use safe APIs |
| Assigning a string to `.onclick` | Browser may interpret the string as handler code | Assign a function reference or use `addEventListener()` |
| Using `data-action` then `eval()` | Turns identifier data into executable code | Map action names to fixed functions |
| Trusting template auto-escaping | HTML attribute auto-escaping does not make JS context safe | Do not embed data in event handlers |
| Sanitizing then concatenating strings | Can reintroduce dangerous attributes or constructs | Do not modify strings after sanitizing; use DOM APIs |
| Relying solely on CSP | CSP is a mitigation layer and can be misconfigured | Eliminate dangerous sinks and apply strict CSP as defense in depth |

## 13. Review checklist

- [ ] No untrusted data inside event-handler attributes.
- [ ] Behavior is registered via `addEventListener()` or function references per framework API.
- [ ] No data strings are converted into code via `eval`, `Function()`, or equivalent mechanisms.
- [ ] HTML text uses `textContent` or template auto-escaping.
- [ ] Ordinary HTML attributes use fixed attribute names and context-appropriate encoders.
- [ ] URLs are parsed and checked for scheme/host against policy.
- [ ] `data-*` carries only data values or allowlisted action codes.
- [ ] Rich HTML uses a parser-based sanitizer; event handlers and dangerous URLs are stripped.
- [ ] HTML strings are not modified after sanitization in ways that recreate dangerous markup.
- [ ] CSP restricts inline scripts/handlers and is tested in enforcement mode.
- [ ] DOM/browser tests exist for content from APIs, databases, uploads, and templates.

## Conclusion

Event-handler attributes are a dangerous context because their values are processed by the browser as JavaScript after the HTML parser processes the attribute structure. HTML attribute encoding, quoting, or character validation does not turn an untrusted handler string into safe data. Keep event handlers in application code and register them with `addEventListener()` or function references; place user content in text nodes; use `data-*` solely as allowlisted data; and use an HTML sanitizer when rich text is genuinely needed. Strict CSP helps mitigate residual flaws, but the primary control remains avoiding dangerous contexts for data and testing every sink where the browser can interpret data as code.
