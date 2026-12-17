# Do not insert data into raw HTML unless necessary

Raw HTML is a string passed to a browser or HTML parser to be parsed into elements, attributes, and content. When an application concatenates untrusted data into an HTML string and passes that string into a sink like `innerHTML`, the data can break out of its text role and become markup or active content. The simplest and most effective defense for most UI rendering is not to build HTML from strings: create elements with DOM APIs and set data with `textContent`.

In application input/output security controls, choosing between plain text and raw HTML is a trust-boundary decision. If a feature only needs to display names, descriptions, comments, or messages, data should be treated as text. Markup should only be permitted when the product genuinely needs formatted HTML content, and even then an HTML sanitizer following a defined policy must be applied.

## 1. Raw HTML turns data into syntax

The HTML parser cannot tell which strings came from users and which were created by the application. When receiving raw HTML, the parser interprets the entire string according to HTML syntax. If user data is inside that string, characters such as tag-opening brackets, quotes, or event attributes can alter the intended structure.

Unsafe example:

~~~js
const cardHtml = `<p class="name">${userDisplayName}</p>`;
container.innerHTML = cardHtml;
~~~

If `userDisplayName` contains markup, the browser will parse that markup instead of merely displaying the characters. When active content executes in a viewer's session, the outcome can be cross-site scripting (XSS).

The issue does not only occur when input is reflected immediately upon submission. Content can be stored in a database, cache, support ticket, or profile and displayed to other users later. A value that initially looks like ordinary data can still become stored XSS when an admin console or reporting page passes it into raw HTML.

## 2. Prefer DOM APIs to build UI

When displaying text, create elements and assign `textContent`. This API creates a text node; the browser renders characters instead of parsing them as markup.

~~~js
const paragraph = document.createElement('p');
paragraph.className = 'name';
paragraph.textContent = userDisplayName;
container.replaceChildren(paragraph);
~~~

Complex structures can be built with fixed elements and data populated into each node:

~~~js
const item = document.createElement('li');
const title = document.createElement('strong');
const description = document.createElement('span');

title.textContent = product.name;
description.textContent = product.description;

item.append(title, description);
list.append(item);
~~~

The HTML structure is controlled by the application; the values `product.name` and `product.description` are always added as text. This approach also separates UI construction logic from data, making code easier to inspect and maintain.

Other suitable APIs include `document.createTextNode`, `append`, `appendChild`, `replaceChildren`, and form properties like `input.value`. For content that needs to be displayed verbatim, `textContent` is usually the clearest choice.

### Sinks to identify

| API or usage pattern | How the browser handles it | Recommendation |
|---|---|---|
| `textContent` | Sets text content | Preferred for text data |
| `createTextNode` | Creates a text node | Safe for inserting text into the DOM |
| `innerHTML` | Parses string as HTML | Avoid with untrusted data |
| `outerHTML` | Parses and replaces element with HTML | Do not concatenate input into string |
| `insertAdjacentHTML` | Parses string as HTML at specified position | Avoid unless markup is needed |
| `document.write` | Writes string into the document HTML stream | Avoid in modern applications |
| `Range.createContextualFragment` | Parses string into a contextual fragment | Only use with controlled and sanitized HTML |

Do not search solely for the exact property name `innerHTML`. UI libraries, template helpers, and wrappers can hide these sinks beneath higher-level APIs. During review, trace data to the final point where an HTML parser receives the string.

## 3. DOM properties also require proper semantics

Not every DOM operation is safe simply because `innerHTML` is avoided. You must distinguish properties that accept text from properties with special semantics.

- Use `textContent` for displayed text content.
- Use `value` for input or textarea values.
- Use `classList.add/remove/toggle` for application-controlled classes.
- Use `addEventListener` to register event handlers; do not build `onclick` attributes from strings.
- For `href`, `src`, or navigation URLs, parse the URL and validate scheme/host against policy before assigning.
- Do not allow arbitrary data to determine attribute names, tag names, event handlers, or CSS.

Example of setting a link:

~~~js
const link = document.createElement('a');
link.textContent = label;

const target = new URL(userProvidedUrl);
if (target.protocol !== 'https:' || target.hostname !== 'docs.example.com') {
  throw new Error('URL is not allowed');
}

link.href = target.href;
~~~

Assigning `href` via the property avoids building an HTML string, but the URL itself must still pass policy checks. HTML encoding cannot turn a dangerous scheme into a permitted URL.

Similarly, do not pass input into `style`, CSS selectors, event attributes, or properties capable of triggering resource loads without semantic controls. If a display style needs to be selected, map an allowlisted enum value to a fixed CSS class.

## 4. Template engines: keep templates static, pass data separately

Server-side template engines typically have auto-escaping mechanisms to encode data when placed into HTML text or certain supported attribute positions. Use the default escaping mode and pass data via template variables:

~~~text
render('profile-template', {
  displayName: user.displayName
});
~~~

Application-controlled templates can contain fixed markup, while `displayName` is escaped by the engine according to the supported context. Avoid concatenating input into template source and then compiling that template; doing so can cause data to be interpreted as template expressions or directives.

Do not disable auto-escaping just to display curly braces or HTML tags in a field. If text containing special characters needs to be shown, default escaping will render them as text. If a subset of HTML needs to be allowed, use a policy-driven sanitizer and mark only the result as safe HTML at the exact sink.

Auto-escaping does not always understand every nested context. Data placed in JavaScript, CSS, URLs, JSON, or special attributes requires separate handling. Avoid embedding data directly into inline scripts; prefer JSON endpoints and DOM APIs.

## 5. When the product genuinely needs user-supplied HTML

Some features have legitimate requirements for formatted content, such as article editors, descriptions with lists, or comments supporting links. In such cases, stripping all HTML may break functionality. You must define an allowed HTML subset and use a sanitizer library built on an HTML parser to strip disallowed constructs.

The sanitizer policy should explicitly specify:

- Allowed tags, e.g., `p`, `strong`, `em`, `ul`, `ol`, `li`, `blockquote`, and `a`.
- Allowed attributes per tag; strip event handlers like `onclick`, `onerror`, and unnecessary attributes.
- Allowed URL schemes in `href`; reject executable schemes or schemes outside policy.
- Whether images, iframes, SVG, CSS, embedded media, or forms are permitted; each expands the attack surface.
- How malformed markup, comments, namespaces, and nested content are handled.
- Library version, configuration, and update process when new bypasses are discovered.

Do not write a sanitizer using regexes or by finding and removing strings like `script`. HTML has complex parsing, entity, attribute, and namespace rules. A custom text filter routinely misses how actual parsers interpret input.

Example with DOMPurify:

~~~js
import DOMPurify from 'dompurify';

const cleanHtml = DOMPurify.sanitize(userProvidedHtml, {
  ALLOWED_TAGS: ['p', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title']
});

container.innerHTML = cleanHtml;
~~~

This example illustrates a small allowlist. Production policies must validate link URLs, configure per library version, and test across supported browsers. Only use the sanitizer output for an HTML fragment at the designed sink. Do not reuse the sanitized string as JavaScript, CSS, URL, SQL, or shell input.

Sanitization is not universal output encoding. A sanitized HTML fragment must still be kept in the right HTML context; if placed into an HTML attribute, script, or another language, the rules of that new context must be applied.

## 6. Store data semantically, process at output time

Do not HTML-encode all inputs upon receipt and store escaped strings in the database. A value may be used in HTML, JSON, emails, reports, or mobile apps; each place has a different context. Premature encoding can cause double-encoding, hinder search, and couple data to a single output format.

Normally, store data according to business semantics after necessary parsing, canonicalization, and validation. When outputting, select the API or encoder matching the sink:

| Destination | Handling |
|---|---|
| HTML text content | `textContent` or template auto-escaping |
| Formatted HTML fragment | Allowlist HTML sanitizer, used only at HTML fragment sink |
| JSON response | Standard JSON serializer; control allowed returned fields |
| URL query/path | URL API and per-component encoder; validate scheme/host when used as destination URL |
| JavaScript | Avoid string concatenation into scripts; pass JSON data via safe embedding or separate endpoint |
| SQL | Prepared statements or parameterized queries |
| Shell | Fixed executable and separate argument list; avoid shell command strings |

A string validated for length or format is still not inherently safe for HTML. Validation verifies the data contract; DOM APIs, sanitizers, and output encoding keep data in the appropriate role for the output context.

## 7. XSS can occur at multiple stages

Avoiding raw HTML reduces risk across all three common forms of XSS:

- **Reflected XSS:** input in a request is immediately reflected in an HTML response. Use template auto-escaping or DOM APIs to render as text.
- **Stored XSS:** input is persisted and later displayed to other users. Every display point must use safe sinks, including admin pages, dashboards, email previews, and reports.
- **DOM-based XSS:** client-side JavaScript reads data from URLs, fragments, storage, messages, or APIs and passes it into an HTML sink. Avoid `innerHTML` and HTML-parsing APIs for that data.

A field cleaned on an input screen can still become dangerous when another screen uses raw HTML. Controls must sit at the final point of use, because an application can have many data output paths.

## 8. Defense in depth

The following layers help reduce impact if an unsafe HTML sink remains:

- **Content Security Policy (CSP):** restricts allowed script sources and script behaviors; configure nonces or hashes suited to the architecture.
- **Trusted Types:** in supporting browsers, requires data passed to certain DOM XSS sinks to pass through a defined policy, helping detect and control HTML string assignments.
- **Sandboxing and origin isolation:** serve potentially active user-uploaded content from a separate origin, restricting access to the main application's cookies and resources.
- **Dependency hygiene:** keep sanitizers, template engines, and UI libraries updated; audit helpers that mark HTML as "safe".

These layers complement proper API usage. CSP does not make `innerHTML` safe; Trusted Types does not replace validation or sanitizers; an outdated sanitizer may still have bypasses.

## 9. Common implementation mistakes

| Anti-pattern | Risk | Proper approach |
|---|---|---|
| Concatenating input into a template string and assigning `innerHTML` | Input can become markup or active content | Create nodes with DOM APIs and assign `textContent` |
| Using `innerHTML` just to update a text snippet | Invokes the HTML parser when the feature only needs text | Use `textContent`, `value`, or `createTextNode` |
| Using regexes to strip tags or the word `script` | Misses syntax and alternative parser interpretations | Use an HTML parser-based sanitizer with an allowlist |
| Disabling auto-escaping in templates | Untrusted data can become HTML | Keep auto-escaping; sanitize if rich HTML is truly needed |
| Trusting all DOM properties to be safe | `href`, `src`, `style`, and event handlers have distinct semantics | Use appropriate properties, allowlists, and URL validation |
| Sanitizing once and reusing everywhere | Output is only appropriate for one specific HTML context | Handle at each sink according to its exact context |
| HTML-encoding data upon storage | Double-encoding and coupling data to output formats | Store semantically, encode on output |
| Checking only end-user pages | Admin pages or other jobs may render the same data unsafely | Audit all source-to-sink paths |

## 10. Testing and review

For every untrusted field, list where the data is displayed. Check both server-rendered responses and client-created DOM, including internal screens and persisted data flows.

Useful test categories:

- Text containing `<`, `>`, `&`, single/double quotes, and HTML-tag-like strings must render verbatim when the feature only needs text.
- Stored content must continue rendering as text when opened by another account or an admin page.
- Check all sinks such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, and library wrappers.
- Test URLs in `href`/`src`, event handlers, style attributes, and dynamic attribute names against policy.
- For rich HTML, test tags, attributes, URL schemes, malformed markup, entities, and nested content through the sanitizer.
- Verify templates have auto-escaping enabled and do not allow input to control template source or privileged helpers.
- Test CSP and Trusted Types in appropriate reporting/enforcement modes to discover uncontrolled sinks.

During code review, ask: does the feature genuinely need HTML? If not, why use an HTML parser instead of a text API? If yes, what markup does the policy permit, which sanitizer library is responsible, and to which exact sink does the output flow? Answers must tie back to specific data paths.

## 11. Implementation checklist

- [ ] Untrusted data is rendered by default using `textContent`, text nodes, or template auto-escaping.
- [ ] Avoid concatenating data into `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `document.write`.
- [ ] Create fixed elements and attributes with DOM APIs; do not let input dictate tags, event handlers, or attribute names.
- [ ] Validate scheme/host before assigning URLs to `href` or `src`.
- [ ] Keep template sources application-controlled with auto-escaping enabled.
- [ ] Accept rich HTML only when there is an explicit product requirement; use a parser-based sanitizer with an allowlist.
- [ ] Use sanitized HTML only at the designated HTML fragment sink; do not reuse it in other contexts.
- [ ] Store data semantically; encode or sanitize at the appropriate output point.
- [ ] Audit every place stored data is displayed, including admin pages, emails, and reports.
- [ ] Consider CSP, Trusted Types, and origin isolation as additional defense layers.
- [ ] Test sinks, Unicode/special-character content, stored/reflected/DOM XSS, and markup variants.

When the UI only needs text, use text APIs so the browser does not have to parse input as HTML. When a feature genuinely requires rich HTML, constrain the markup subset and clean it with a dedicated sanitizer. This decision preserves a clear boundary between data and syntax, substantially reduces the XSS surface, and ensures every data output point can be reviewed in its proper context.
