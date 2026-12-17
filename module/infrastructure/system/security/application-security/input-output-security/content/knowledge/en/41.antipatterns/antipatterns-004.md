# Using innerHTML, eval, or String-Based Event Handlers

This lesson falls under the scope of SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, in the **Anti-pattern** chapter. This scope designs controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. These controls prevent injection, XSS, unsafe file handling, and data leaks via logs, APIs, and shells.

A common anti-pattern is turning data into code or markup and instructing the browser to execute or interpret it. Typical examples include assigning data to `innerHTML`, calling `eval`, passing strings to `setTimeout`/`setInterval`, or attaching event handlers with strings like `onclick="..."`. These APIs blur the boundary between data and code. If the value originates from a request, database, URL, file, message, or external service, an attacker can cause script execution under the application's origin.

The replacement principle is **keep data as data**: render text with `textContent`, construct DOM nodes via structured APIs, register behavior via function references using `addEventListener`, parse JSON with `JSON.parse` followed by schema validation. If business requirements genuinely demand rich HTML, use a dedicated HTML sanitizer with an allowlist and clear policy before passing content to an HTML sink. Never use regex, manual encoding, or CSP as an excuse to continue feeding arbitrary data into dangerous sinks.

## 1. The Boundary Between Data and Code

The browser interprets data differently depending on where it is used:

- In a text node, a string is rendered as text.
- In HTML markup, certain strings can create new elements, attributes, or structures.
- In JavaScript, a string placed in a code position can become an expression or statement.
- In a URL, the scheme and destination can determine browser navigation or special actions.
- In CSS, a string can become a CSS value or syntax.

A value that is safe in one context is not automatically safe in another. For instance, HTML entity encoding is not how you encode JavaScript strings; URL encoding does not make a string HTML-safe. Before choosing an API, decide whether the data should be displayed as text, used as a URL, or truly needs to create markup.

An XSS flow typically has three components:

1. **Source:** where untrusted data enters, such as query parameters, fragments, forms, storage, `postMessage`, APIs, or databases containing user-generated content.
2. **Transformation:** intermediate processing such as decoding, string concatenation, templating, or serialization.
3. **Sink:** an API that causes the browser to parse HTML, execute JavaScript, or navigate, such as `innerHTML`, `eval`, or event-handler attributes.

Stored XSS can pass through a database and surface on an admin page; reflected XSS can echo data in a response; DOM-based XSS can occur entirely client-side. Having been stored or passed through a backend does not make data trustworthy.

## 2. Why Is innerHTML a Dangerous Sink?

`innerHTML` instructs the browser to parse a string as HTML and mutate the DOM. If the string contains markup or behavioral attributes, the browser can create unintended structures. Do not use this API to display user text:

~~~js
// Unsafe: comment may contain markup or event handlers.
const comment = new URLSearchParams(location.search).get("comment");
document.querySelector("#result").innerHTML = comment;
~~~

Once data enters the HTML parser, characters with syntactic significance are no longer mere text. An attacker can craft elements, attributes, or URLs with behavior to run scripts or alter the UI. Checking only for specific strings like `<script>` is insufficient because many execution paths and interpretations exist.

APIs with similar semantics that require review:

- `outerHTML` and `insertAdjacentHTML`.
- `document.write` and `document.writeln`.
- `Range.createContextualFragment`.
- `DOMParser.parseFromString` when the content is inserted into an active document.
- Wrappers such as jQuery `.html()` or framework helpers accepting raw HTML.

Not every use of `innerHTML` automatically creates a vulnerability; static HTML strings controlled by code carry different risk than strings concatenated from untrusted data. Even so, prefer safe DOM construction APIs to prevent future changes from feeding user input into the same sink.

## 3. Use textContent to Render Text

If the goal is to display content as text, use `textContent`:

~~~js
const comment = new URLSearchParams(location.search).get("comment") ?? "";
document.querySelector("#result").textContent = comment;
~~~

The browser creates a text node and does not parse the string as HTML. A string containing angle brackets, tags, or event-handler text renders literally as text.

For multiline content, use CSS such as `white-space: pre-wrap` on the display element rather than converting newlines into HTML tags and assigning `innerHTML`.

Comparison of APIs:

| API | Behavior | Usage |
|---|---|---|
| `textContent` | Sets text node, does not parse as HTML | Preferred for displaying text |
| `innerText` | Reads/sets text accounting for layout and visibility | Use when rendered text semantics are needed; not an HTML sink |
| `innerHTML` | Parses string into markup | Avoid with untrusted data |
| `insertAdjacentHTML` | Parses HTML string at a specified position | Avoid with untrusted data |
| `setAttribute` | Sets an attribute value | Use only for known attributes with context-checked values |

`textContent` also removes existing child nodes when assigned a new value; target the exact element and avoid assigning onto containers holding controls that must be preserved.

## 4. Construct DOM with Structured APIs

When elements must be created, build nodes and assign content and attributes separately:

~~~js
const item = document.createElement("li");
const label = document.createElement("span");
label.textContent = userSuppliedName;
item.append(label);
document.querySelector("#items").append(item);
~~~

This keeps data in a text node without asking the browser to parse strings as markup. For attributes, use fixed code-controlled names and values appropriate for the attribute:

~~~js
const image = document.createElement("img");
image.alt = "Profile image";
image.src = validatedImageUrl;
document.querySelector("#profile").append(image);
~~~

`validatedImageUrl` must be produced after parsing the URL and verifying scheme/origin or image source against policy. Assigning via a property does not automatically make a URL like `javascript:...` safe. Avoid letting users control attribute names, as another attribute may carry execution or resource-loading semantics.

Never call `setAttribute("onclick", userInput)` or create attributes starting with `on`. Event handlers should be attached using function references:

~~~js
button.addEventListener("click", () => {
  submitSelectedItem(itemId);
});
~~~

## 5. eval and String-Execution APIs

`eval` interprets a string as JavaScript in the current scope. If untrusted data reaches `eval`, an attacker can control code executing with the page's privileges:

~~~js
// Unsafe: input is interpreted as JavaScript.
const expression = new URLSearchParams(location.search).get("expression");
const result = eval(expression);
~~~

APIs or patterns with similar risk:

- `new Function(source)` or `Function(source)`.
- `setTimeout("someCode()", delay)` and `setInterval("someCode()", delay)`.
- `javascript:` URLs when assigned or navigated to from untrusted data.
- Expression/template engine libraries capable of compiling or evaluating strings.
- Scripting tools or plugins accepting code from users.

Do not replace `eval` with `Function` and treat it as a security measure. Both turn strings into code. Do not build DIY sandboxes by deleting a few globals; JavaScript offers many paths to access the environment, and a sandbox must be designed as a true isolation boundary.

If computation or action selection from input is needed, use a parser restricted to business grammar, an enum, a fixed function map, or a purpose-built sandboxed expression language. Never build an expression parser by stripping "dangerous" characters and calling `eval`.

## 6. Use JSON.parse Instead of eval to Read JSON

JSON is a data format, not JavaScript source. Do not parse JSON by wrapping the string in parentheses and calling `eval`:

~~~js
// Unsafe: non-JSON content can be executed.
const object = eval("(" + responseText + ")");
~~~

Use the JSON parser:

~~~js
const object = JSON.parse(responseText);

if (
  object === null ||
  typeof object !== "object" ||
  Array.isArray(object) ||
  typeof object.displayName !== "string"
) {
  throw new Error("Invalid response shape");
}
~~~

`JSON.parse` only parses JSON syntax; it does not execute JavaScript in the string and does not prove the object satisfies the business contract. After parsing, still validate types, required fields, sizes, value domains, and permissions. For nested objects, validate the schema at every required level.

Do not pass the parsed object into the DOM via `innerHTML` or an execution sink. A safe parser does not guarantee safe downstream usage.

## 7. String-Based Event Handlers Are an Anti-pattern

Do not attach behavior by putting a JavaScript string into an HTML attribute:

~~~js
// Unsafe: string is interpreted as handler code.
button.setAttribute("onclick", "submitItem('" + itemId + "')");
~~~

Do not generate markup with inline handlers:

~~~html
<!-- Unsafe if itemId comes from input or external data -->
<button onclick="submitItem('USER_VALUE')">Submit</button>
~~~

Replace with an event listener and closure:

~~~js
button.addEventListener("click", () => {
  submitItem(itemId);
});
~~~

For lists of items, create each button through DOM APIs and attach a callback referencing the validated ID. Do not concatenate IDs into code strings. Closures hold data in JavaScript variables so the browser never has to parse data as code.

Comparison of handler attachment approaches:

| Approach | Assessment |
|---|---|
| `element.onclick = function (event) { ... }` | Function reference; safer than inline strings, though it can overwrite other handlers |
| `element.addEventListener("click", handler)` | Preferred; supports multiple listeners and clean lifecycle management |
| `setAttribute("onclick", "code")` | String-based handler; avoid |
| `onclick="code"` in HTML | Inline handler; avoid |
| `setTimeout(callback, delay)` | Passes a function reference; appropriate |
| `setTimeout("code", delay)` | String is compiled as code; avoid |

## 8. URLs and Attributes Still Require Separate Validation

DOM APIs help avoid HTML parsing, but they do not automatically validate URL or attribute semantics. For example, setting `href` from input can create links using unwanted schemes. Parse URLs and allowlist schemes, hosts, or origins as required:

~~~js
function safeExternalUrl(value) {
  let url;
  try {
    url = new URL(value, window.location.origin);
  } catch {
    throw new Error("Invalid URL");
  }

  if (url.protocol !== "https:" && url.protocol !== "http:") {
    throw new Error("Unsupported URL scheme");
  }

  return url.href;
}

const link = document.createElement("a");
link.textContent = linkLabel;
link.href = safeExternalUrl(userProvidedUrl);
link.rel = "noopener noreferrer";
document.querySelector("#links").append(link);
~~~

If only internal links are permitted, verify the origin matches the application's origin exactly, or use route identifiers mapped to fixed URLs. If only specific partner domains are allowed, use an explicit hostname/origin allowlist. Do not rely on substring checks such as `url.includes("trusted.example")`.

Attributes such as `src`, `href`, `action`, `formaction`, `style`, and event attributes all have different semantics. No single encoding works for all of them. Prefer dedicated properties/APIs and purpose-specific validation; avoid setting arbitrary attributes from client-supplied key/value pairs.

## 9. When Rich HTML Is Truly Required

Some features must let users format content such as articles, descriptions, or rich text comments. In those cases, `textContent` does not meet requirements; the application needs a dedicated, maintained HTML sanitizer configured with an allowlist.

Process:

1. Identify elements to support, such as paragraphs, lists, links, and text formatting.
2. Identify permitted attributes; strip event handlers and unnecessary attributes by default.
3. Control URLs in `href`/`src` by scheme and host policy.
4. Remove scripts, forms, embeds, objects, SVG, or active components unless explicitly needed.
5. Use a reputable, regularly updated sanitizer library with a minimal allowlist.
6. Pass sanitizer output only to the designated HTML sink.
7. Test XSS payloads in a browser and after all transformation steps.

Illustrative example with DOMPurify:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedRichText, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

richTextContainer.innerHTML = cleanHtml;
~~~

This is an intentional use of an HTML sink after sanitization. Manage DOMPurify versions, URL configuration, and hooks; never expand the allowlist casually. Do not modify the string after sanitizing by concatenating additional HTML or attributes, as those mutations can break the protection.

Never write a sanitizer using regex or manual replacements of strings like `<script>`. HTML parsers have complex rules, malformed markup recovery, and multiple contexts; simple string filtering cannot guarantee removal of all dangerous behavior.

## 10. Template Engines and Frameworks Are Not an Excuse to Ignore Context

Modern template engines typically auto-escape when rendering text in HTML. Keep this mode enabled and avoid APIs that mark strings as raw/trusted HTML unless data comes from a properly processed source.

Signals requiring review:

- Helpers like `raw`, `safe`, `html`, or syntax that disables escaping.
- Bindings that parse HTML from strings.
- Components accepting props like `dangerouslySetInnerHTML`.
- Directives or pipes that bypass the default sanitizer.
- Templates generating inline event handlers or injecting data into JavaScript blocks.

React example:

~~~jsx
function Comment({ text }) {
  return <p>{text}</p>;
}
~~~

React renders strings as text in JSX. Avoid:

~~~jsx
function Comment({ html }) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
~~~

Only use raw HTML mechanisms if the content has gone through an appropriate sanitizer and the component has an explicit contract. Framework auto-escaping does not automatically protect contexts like URLs, CSS, JavaScript, special HTML attributes, or manually invoked DOM APIs.

## 11. Trusted Types and Content Security Policy

Trusted Types help reduce passing arbitrary strings into certain DOM XSS sinks by requiring values to be created through configured policies. They can be combined with CSP:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

Policies must be designed carefully. If a policy's `createHTML` simply returns its input unchanged, it becomes a bypass named "trusted" that performs no sanitization. Only reviewed policies should be allowed to create `TrustedHTML`/`TrustedScriptURL` as needed; avoid overly broad default policies.

CSP can restrict inline scripts, `eval`, and script loading sources. For example, disallow `'unsafe-eval'` and avoid `'unsafe-inline'` in script policies when the application can operate without them. However:

- CSP is defense-in-depth, not a replacement for output encoding or safe DOM APIs.
- An overly permissive policy can still allow XSS.
- Report-Only helps observe violations without blocking behavior.
- Review reports and progressively eliminate inline handlers/eval before enforcing a strict policy.

Do not add `'unsafe-eval'` just to keep the application running when string evaluation can be replaced with function references or data parsers.

## 12. Turning Anti-patterns into Safe Practices

| Anti-pattern | Preferred replacement | Reason |
|---|---|---|
| `element.innerHTML = userText` | `element.textContent = userText` | Displays text without parsing markup |
| Concatenating HTML strings to build a list | `createElement`, `textContent`, `append` | Structured DOM construction |
| `eval(jsonText)` | `JSON.parse(jsonText)` followed by validation | Parses data without executing code |
| `new Function(userText)` | Enum/fixed function map or bounded parser | Does not compile input into JavaScript |
| `setTimeout("doWork()", delay)` | `setTimeout(doWork, delay)` | Passes a function reference |
| `setAttribute("onclick", code)` | `addEventListener("click", handler)` | Does not use strings as event handlers |
| `href = userUrl` | Parse URL, allowlist scheme/origin, then assign | Controls destination |
| Raw rich HTML | Dedicated sanitizer + allowlist + Trusted Types when applicable | Preserves only permitted business markup |
| Raw template helper | Default auto-escaping and text components | Maintains context-appropriate output encoding |

## 13. Common Mistakes

| Mistake | Why it is unsafe | Remediation |
|---|---|---|
| Blocking only `<script>` strings | XSS uses many elements, attributes, URLs, and parser contexts | Avoid HTML sinks; if rich HTML is needed, use a sanitizer |
| HTML-encoding and passing into JavaScript | Wrong-context encoder can break escaping or produce code | Never build code from data; use data channels and a JSON parser |
| Assuming database data is trusted | Content may originate from users or integrations | Maintain taint/trust boundaries across all layers |
| Using `eval` to parse JSON | JSON does not require JavaScript execution | Use `JSON.parse` and schema validation |
| Switching `eval` to `Function` | Still compiles strings into code | Use static logic or a bounded parser |
| Passing strings to `setTimeout` | Browser executes the string as code | Pass a callback function |
| Using inline `onclick` for convenience | Data can enter JavaScript context | `addEventListener` with closure |
| Hand-rolled regex sanitizer | Does not fully understand HTML syntax and browser parsing | Use a maintained sanitizer library |
| Sanitizing then concatenating HTML strings | Can break sanitization guarantees | Finish all processing before sanitizing; do not mutate afterward |
| Relying on CSP to skip safe sinks | CSP may be overly broad or not yet enforced | Layer safe DOM APIs, validation, encoding, and CSP together |

## 14. Testing for DOM XSS and String Execution

Testing must verify that untrusted data is always treated as data and never becomes markup or code. Execute tests in a test environment with harmless fixtures; never run payloads against real users.

Test matrix:

| Case | Expected result |
|---|---|
| Text containing angle brackets and tag strings | Displayed literally as text; no new elements created |
| Input containing quotes and attribute text | No new attributes or handlers created |
| URL using disallowed scheme | Rejected before assigning `href`/`src` |
| JSON containing JavaScript-like strings | `JSON.parse` returns data; nothing executes |
| `eval`/`Function`/string timers detected | Static analysis or code review requires replacement |
| String-based `onclick` | No handlers generated from strings; `addEventListener` used |
| Sanitized rich HTML | Only allowlisted elements/attributes remain |
| Rich HTML with invalid URL | URL stripped or normalized per policy |
| Template raw helper | Used only at reviewed sites with sanitized data |
| Trusted Types enforcement | Sinks reject arbitrary strings; policies only produce controlled content |
| CSP disallowing `unsafe-eval` | Application does not depend on `eval` or `Function` |
| User logs/comments in admin view | Dashboard renders as text; no stored XSS |

Combine:

- Static search/linting for `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `Function`, string timers, and inline handlers.
- Source-to-sink code reviews to trace actual data flows.
- Unit tests for sanitizers, URL policies, and schema validation.
- Browser integration tests verifying the DOM tree, navigation, and CSP/Trusted Types.
- Regression tests for components rendering comments, profiles, notifications, search results, and logs.

Static search only surfaces indicators; it does not prove every occurrence is vulnerable or that every dangerous flow has been found. Contextual review and browser testing remain essential.

## 15. Review Checklist

- [ ] Untrusted data is never passed directly into `innerHTML`, `outerHTML`, or `insertAdjacentHTML`.
- [ ] User text is displayed using `textContent` or safe text bindings.
- [ ] DOM is constructed with `createElement` and structured APIs.
- [ ] No `eval`, `Function`, or string-based timers with external data.
- [ ] No inline event handlers or `setAttribute` for attributes starting with `on`.
- [ ] Events are registered via `addEventListener` and function references.
- [ ] URLs are parsed and scheme/origin/host checked against an allowlist before use.
- [ ] Rich HTML uses a dedicated sanitizer with a minimal, up-to-date allowlist.
- [ ] HTML is not modified or concatenated after sanitization.
- [ ] Template auto-escaping is enabled; raw HTML bypasses are reviewed.
- [ ] Trusted Types/CSP are used as defense-in-depth, not replacing validation and safe sinks.
- [ ] `'unsafe-eval'` is not enabled just to keep string evaluation working.
- [ ] JSON is parsed with `JSON.parse` followed by schema validation.
- [ ] Tests cover source-to-sink flows, browser DOM, URLs, sanitizers, CSP, and log viewers.

## Conclusion

`innerHTML`, `eval`, and string-based event handlers are anti-patterns because they turn data into markup or code inside the browser. For text, use `textContent`; for the DOM, use node-creation APIs; for events, use `addEventListener` and function references; for JSON, use `JSON.parse` along with schema validation. When rich HTML is necessary, a dedicated allowlist-based sanitizer must run right before the sink without subsequent mutation. Validate URLs by scheme/origin, preserve template auto-escaping, and apply CSP/Trusted Types as an additional layer of defense. Most importantly, trace source-to-sink flows to ensure untrusted data can never become unintended code.
