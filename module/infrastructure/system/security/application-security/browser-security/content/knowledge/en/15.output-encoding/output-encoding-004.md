# JavaScript encoding

> **Chapter:** Output encoding  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

When the server generates HTML containing JavaScript, dynamic data can be placed into a block of code being parsed by the browser. If data is concatenated directly into source code, characters in the input can alter JavaScript structure or break out of the intended string position. This is a common path leading to **Cross-Site Scripting (XSS)**.

**JavaScript encoding** is the practice of representing untrusted data so that the JavaScript parser interprets it as a data value in a specific context rather than new syntax or statements. However, when JavaScript resides inside HTML `<script>`, the data also passes through the HTML parser before the JavaScript parser. Therefore, escaping quotes according to JavaScript syntax alone does not necessarily protect the entire context.

The preferred principle is **do not concatenate untrusted data into JavaScript source**. Pass data through JSON/APIs, DOM text, or a safely serialized data channel. When embedding data in HTML is unavoidable, you need a serializer that understands both JavaScript/JSON and the raw-text boundaries of HTML.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the JavaScript context and why encoding depends on where data is inserted.
2. Distinguish JavaScript string literals, expressions, template literals, inline event handlers, and script blocks.
3. Explain why the HTML parser can terminate `<script>` before the JavaScript parser processes a string.
4. Distinguish JavaScript string escaping from JSON serialization and HTML-safe JSON serialization.
5. Recognize the risks of using `eval`, `Function`, string timers, and `javascript:` URLs.
6. Choose safe data-passing methods instead of JavaScript string concatenation.
7. Verify output encoding using test cases and DevTools in a lab environment.

## 2. What is a JavaScript context?

A JavaScript context is the position in source code where data is inserted and interpreted by the JavaScript parser. A value may sit inside:

- A string literal using single or double quotes.
- A template literal using backticks.
- An expression or position expecting a JavaScript value.
- An object/array literal or JSON-like data.
- An inline event handler such as `onclick`.
- A script block embedded in HTML.
- A code region dynamically executed via `eval` or `Function`.

Example:

```js
const displayName = "USER_VALUE"; // String literal
const message = `Hello ${USER_VALUE}`; // Template literal
const settings = { theme: USER_VALUE }; // Expression/value
```

These positions have different syntax rules. An encoder for a string literal cannot turn arbitrary input into a safe expression. A properly escaped string inside quotes can still be unsafe if placed into a template literal, an HTML attribute, or an HTML script region in a different manner.

**Context is determined by the syntax surrounding the data.** Variable names like `userName`, data sources like a database, or the fact that data was validated do not change the output context.

## 3. Priority rule: keep data separate from code

Instead of generating JavaScript source from data, pass data through an API and handle it with static JavaScript:

```js
const response = await fetch("/api/page-data");
const pageData = await response.json();

document.querySelector("#welcome").textContent = pageData.displayName;
```

In this approach:

- JavaScript source is static code controlled by the application.
- The JSON parser converts the response into data.
- `textContent` sets the value as a text node, without parsing as HTML.
- Data is not executed as code merely because it contains quotes or special characters.

If you need to pass a server-rendered value to the frontend, consider a JSON endpoint, framework hydration with a safe serializer, or properly HTML-attribute-encoded data attributes. Avoid constructing `<script>` blocks by string concatenation.

## 4. JavaScript string literal context

A common interpolation pattern:

```html
<script>
  const displayName = 'USER_VALUE';
</script>
```

If the data contains a closing quote, backslash, newline, or control character, it can alter the syntax. JavaScript string literals have their own escaping rules; HTML entity encoding is not a JavaScript encoder.

For example, if data contains a single quote and is concatenated inside single quotes without encoding, the parser can treat what follows as code instead of string content. Escaping only `'` is also insufficient: backslashes, control characters, line terminators, and other parser boundaries must be handled.

### 4.1 Characters to watch out for

In a string literal, the serializer must handle at minimum:

- The string delimiter in use (`'` or `"`).
- Backslash `\\`.
- Newline, carriage return, tab, and control characters.
- Line separator and paragraph separator (`U+2028`, `U+2029`) when compatibility with the target environment must be guaranteed.
- Characters capable of changing parser context when the script is embedded in HTML, especially `<` which starts `</script`.

Do not write your own character-replacement function based on a few examples. JavaScript has escape sequences, Unicode escapes, surrogate pairs, and specific parser rules. Use a serializer/encoder explicitly designed for the output context, or avoid interpolation.

## 5. JavaScript expression context

An expression context is a place where JavaScript expects a value or expression:

```js
const userId = USER_VALUE;
const options = { enabled: USER_VALUE };
```

There is no generic "JavaScript string escape" that can turn arbitrary input into a safe expression. If you want to pass a string, it must be serialized into a valid string literal; if you want to pass an object/array, an appropriate data serializer is needed. Do not place raw input into an expression position.

For example, instead of:

```html
<script>
  const pageConfig = USER_JSON_TEXT;
</script>
```

fetch the data via an API:

```js
const pageConfig = await fetch("/api/page-config").then((r) => r.json());
```

Or if a server-rendered architecture needs to embed data, use a serialization mechanism that protects the HTML script context as described in section 8. Do not rely on "alphanumeric only" validation to make an expression safe; JavaScript syntax is much broader.

## 6. Template literal context

Template literals use backticks and allow interpolated expressions via `${...}`:

```js
const greeting = `Hello ${displayName}`;
```

If data is concatenated into template literal source, backticks, backslashes, and the sequence `${` can alter the structure. An encoder built for double-quoted strings is not automatically safe inside a template literal.

Do not construct template literal source by concatenating strings from input. Write the template in static code and pass data via variables:

```js
const greeting = `Hello ${pageData.displayName}`;
document.querySelector("#welcome").textContent = greeting;
```

Here `${pageData.displayName}` is an expression written ahead of time in code; the data is only read as a runtime value and is not re-parsed as source code.

## 7. Inline event handlers and JavaScript inside HTML attributes

Attributes such as `onclick`, `onerror`, and `onload` contain JavaScript compiled by the browser within an HTML attribute context. Example:

```html
<button onclick="showMessage('USER_VALUE')">Open</button>
```

This is **two nested contexts**:

1. HTML quoted attribute context.
2. JavaScript source context inside the event handler.

A single pass of HTML attribute encoding does not fully address the inner JavaScript syntax. Conversely, JavaScript string escaping alone does not protect the outer HTML attribute syntax. Attempting to apply multiple layers of manual escaping easily gets the order wrong or causes double encoding.

**The best approach is to eliminate inline event handlers.** Use event listeners in a static JavaScript file:

```html
<button id="open-message">Open</button>
```

```js
const button = document.querySelector("#open-message");
button.addEventListener("click", () => {
  showMessage(pageData.message);
});
```

Handler code is not generated from input. Data is passed as a runtime value. This approach also makes deploying a strict CSP easier because it does not rely on inline event handlers.

## 8. The boundary between HTML `<script>` and the JavaScript parser

This is a detail especially easy to overlook when discussing JavaScript encoding.

When the browser reads HTML, **the HTML parser processes `<script>` content as raw text**. It searches for the script-closing token `</script` according to HTML rules before the JavaScript parser parses the entire content as code. Consequently, a JavaScript string containing `</script>` can still terminate the script element at the HTML parser layer, even when those characters lie inside JavaScript quotes.

Example illustrating the vulnerable structure:

```html
<script>
  const text = "DATA_CONTAINING_SCRIPT_CLOSE_SEQUENCE";
</script>
```

Standard JavaScript string escaping does not necessarily handle this HTML boundary. If a serializer only escapes quotes while leaving `<` intact, the HTML parser can still recognize the start of a script closing tag.

**Preferred solution:** do not embed untrusted data into executable scripts. If serializing data inside `<script>` is mandatory, use a serializer that understands the HTML script raw-text context, typically representing `<` with the Unicode escape `\u003c` in JSON output so that `</script` never appears literally in the HTML source. Line separators must also be handled per compatibility requirements.

## 9. JSON serialization does not equate to HTML-safe JSON

`JSON.stringify` produces a valid JSON string for JavaScript data. However, **valid JSON is not necessarily safe when embedded directly into HTML**.

Example:

```js
const json = JSON.stringify({ message: userInput });
```

If `json` is placed directly into `<script>` or `<script type="application/json">`, the HTML parser still recognizes the closing sequence `</script>`. `type="application/json"` turns the script element into a data block instead of executable JavaScript, but **does not change the HTML parser rule for finding the script end tag**.

Thus, there are two distinct layers of serialization:

| Layer | Goal | Example |
| --- | --- | --- |
| JSON serialization | Represent objects/arrays/strings as valid JSON syntax | `JSON.stringify(value)` |
| HTML-safe JSON serialization | Ensure JSON can sit inside HTML script raw-text without creating element-closing sequences or corrupting HTML | A framework JSON serializer that escapes `<` to `\u003c` and handles special characters properly |

Some server libraries provide HTML-safe JSON options such as `JSON_HEX_TAG` or equivalent mechanisms. Implementation details depend on the language/framework. Do not assume `JSON.stringify` or `JSON.stringify` plus normal HTML encoding is sufficient.

### 9.1 Example using a data block when server-side rendering is required

Markup can use a data block:

```html
<script id="page-data" type="application/json">
  {"title":"Title safely serialized for HTML script context"}
</script>
```

Then read the content as JSON:

```js
const dataElement = document.querySelector("#page-data");
const pageData = JSON.parse(dataElement.textContent);
document.querySelector("#title").textContent = pageData.title;
```

Mandatory condition: the server must generate the content using an **HTML-safe JSON serializer** before placing it into the data block. Do not insert raw JSON. When possible, a dedicated JSON endpoint remains easier to control.

## 10. JavaScript encoding differs from HTML encoding and URL encoding

Different types of encoding solve different parsers/grammars:

| Type | Goal | Does not replace |
| --- | --- | --- |
| JavaScript string encoding | Represent data as a literal in a JavaScript string context | HTML raw-text handling, URL validation |
| JSON serialization | Convert values to JSON | HTML-safe serialization when embedded in `<script>` |
| HTML text/attribute encoding | Protect HTML text/attribute syntax | JavaScript expression/string grammar |
| URL component encoding | Represent URL components such as query parameters | Scheme/host validation; HTML attribute encoding |
| CSS encoding/validation | Handle values per CSS context | JavaScript or HTML encoding |

For example, encoding `&` to `&amp;` is an HTML entity operation; the JavaScript parser does not treat `&amp;` as a general string escape. Conversely, `\\u003c` is a Unicode escape inside a JavaScript/JSON string, not an HTML attribute encoding. Choose the encoder based on the final context, not the data source.

## 11. `eval`, `Function`, and string-accepting timers

String-executing APIs turn data into source code:

```js
eval(userSuppliedText);
new Function(userSuppliedText)();
setTimeout(userSuppliedText, 1000);
```

If data can be controlled by users or external sources, these APIs create a direct code execution path. JavaScript string encoding cannot turn untrusted code into safe logic; string escaping only makes sense if the target is a string literal, not a program to execute.

Pass a function instead of a string:

```js
setTimeout(() => {
  refreshStatus();
}, 1000);
```

If an application needs dynamic expressions or rules, use a parser for a restricted data language, schema validation, and an allowlist of operations. Do not use a JavaScript evaluator to execute user-supplied configurations or expressions.

## 12. `javascript:` URLs are not a string escaping problem

A URL like `javascript:...` can be interpreted by the browser as code in certain navigation contexts. HTML-encoding or JavaScript-escaping the string does not turn this scheme into a safe URL.

When handling user-supplied links:

1. Parse with `URL` using an explicit base if relative URLs are permitted.
2. Allowlist required schemes, typically `https:` and possibly `http:` per policy.
3. Validate host/path if only internal destinations are permitted.
4. Assign the validated URL to `href` using a DOM property.
5. When rendering HTML server-side, still encode the URL value for the HTML attribute context.

Do not use simple regexes like `startsWith("https")` instead of a URL parser. `javascript:` must be rejected unless the application has a special requirement (typically none).

## 13. JavaScript encoding in server-side templates

A template engine may provide filters/encoders for the JavaScript context. Verify clearly **which string literal** the filter protects, whether it handles backslashes, quotes, control characters, and line separators, and whether it handles the HTML `<script>` boundary.

Do not assume the following filters are equivalent:

- HTML escape.
- JavaScript string escape.
- JSON serialize.
- HTML-safe JSON serialize.

Filter names in each framework can be misleading. Read the official documentation for the exact framework/version and test the actual HTML output. Avoid building custom filters out of ad-hoc replace calls.

A safer template typically uses external JavaScript and a data endpoint. If the server must render bootstrap data, use the helper designed by the framework to serialize data into an HTML script context, without manual string concatenation.

## 14. CSP and Trusted Types help, but do not replace encoding

**Content Security Policy (CSP)** can restrict inline scripts, event handlers, and allowed script sources. A policy using nonces/hashes helps reduce the likelihood of unauthorized script execution. However, CSP does not make concatenating data into JavaScript source safe; an already trusted script can still contain an injection flaw.

**Trusted Types** control certain DOM sinks that accept HTML/script-like strings, such as `innerHTML`. This mechanism is useful for DOM XSS, but it is not an encoder for the inline JavaScript context and does not automatically protect every place data is embedded into scripts.

Illustrative CSP example:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'none'
```

`{RANDOM_PER_RESPONSE}` is a placeholder; the server must generate a fresh random nonce per response and attach the same nonce to allowed scripts. Do not copy literal placeholders into production. Deploy CSP according to real script flows, testing in report-only mode before enforcing if the application has many integrations.

## 15. Choosing a safe data-passing method

| Need | Preferred approach | Notes |
| --- | --- | --- |
| Display text | JSON/API then `textContent` | Does not parse data as HTML |
| Frontend configuration | JSON endpoint | Keeps code and data separate |
| Small values in server-rendered HTML | Quoted `data-*` attribute with HTML attribute encoding | Read via `dataset`; do not use event handler attributes |
| Bootstrap object required inline | Framework HTML-safe JSON serializer | Handles `</script`, line separators, and parser context |
| Formatted HTML content | Dedicated sanitizer then pass to HTML sink | Only when markup is genuinely needed |
| UI actions | `addEventListener` with closure | Do not construct inline handlers from data |
| Timers/callbacks | Pass a function | Do not pass code strings to timers |
| User-entered URLs | URL parser + scheme/host allowlist | Then encode per context when rendering HTML |

## 16. JavaScript context review workflow

When you find data being rendered into JavaScript, follow these steps:

1. **Find the source:** does the data come from query string, form, API, database, cookie, storage, `postMessage`, or an external system?
2. **Identify the location:** string literal, expression, template literal, inline handler, executable script, or JSON data block?
3. **Check nested parsers:** is the JavaScript inside HTML `<script>` or a quoted attribute?
4. **Prefer separating code/data:** switch to a JSON API, data attribute, or DOM API.
5. **If serialization is required:** use the right serializer for JS/JSON and HTML raw-text context; do not escape manually.
6. **Eliminate dynamic execution:** search for `eval`, `Function`, string timers, and `javascript:` URLs.
7. **Check URLs separately:** parse and allowlist scheme/host before assigning.
8. **Add CSP:** restrict inline scripts/event handlers and script sources; apply Trusted Types to appropriate sinks.
9. **Test final output:** inspect HTML response, parsed DOM, Console, and browser behavior with boundary inputs.

## 17. Hands-on verification in a lab environment

Perform these exercises on a local application or lab page you manage, with dummy data. Do not test against external accounts or websites.

### Test A — String literals and quotes

Create a lab page accepting a `name` parameter, then compare two methods: concatenating directly into `<script>` source and fetching data from a JSON endpoint. Use inputs containing single/double quotes, backslashes, and newlines; observe response source and Console.

**Expected:** Direct concatenation can break syntax or alter script structure. Fetching JSON keeps data separate from source code.

### Test B — Template literals

On a lab page, pass data containing backticks and `${...}` into a template literal built from dynamic source; compare with a static template literal using a runtime variable.

**Expected:** Dynamic template literal source requires dedicated syntax handling; static templates merely interpolating runtime values do not cause data to be re-parsed as code.

### Test C — The `</script>` boundary

Create lab JSON data with a string containing `</script>` and render it first using raw JSON inside `<script type="application/json">` and then using an HTML-safe JSON serializer. Inspect the DOM in Elements and response body in Network.

**Expected:** Even data blocks are processed by the HTML parser under raw-text rules; a safe serializer must prevent the script-closing sequence from appearing literally in HTML source (e.g., escaping `<` to `\u003c`). Plain valid JSON alone is not enough.

### Test D — Inline event handlers and event listeners

Compare a button with `onclick` concatenated from data against a button using `addEventListener` in a static JavaScript file. Observe CSP when blocking inline handlers.

**Expected:** Event listeners separate code from data and fit better with strict CSP. Do not use user input as handler source.

### Test E — String-executing APIs

In the lab codebase, search for `eval`, `Function`, and string-accepting `setTimeout`/`setInterval`. Replace them with callbacks or a restricted data parser, then verify functionality still works.

**Expected:** Applications do not need to compile input into JavaScript source to perform ordinary UI tasks.

## 18. Common mistakes

| Wrong assumption/practice | Why it is unsafe | Remediation |
| --- | --- | --- |
| Using HTML escape for JavaScript strings | HTML entities are not JavaScript string escapes | Separate data from code or use a context-appropriate serializer |
| Escaping only quotes | Misses backslashes, newlines, control chars, and parser boundaries | Use a vetted serializer |
| Assuming `JSON.stringify` suffices for embedding in `<script>` | HTML parser still recognizes `</script>` | Use an HTML-safe JSON serializer or separate endpoint |
| Using a JavaScript encoder inside an HTML attribute | HTML parser runs first and has its own attribute syntax | Drop inline handlers; if mandatory, encode for each nested context |
| Concatenating input into template literal source | Backticks and `${` can alter structure | Static templates, runtime data |
| Using `eval` to read configuration | Turns data into executable code | `JSON.parse` and schema validation |
| Trusting a JavaScript-escaped URL | Escaping does not validate scheme/host | Parse URL and allowlist scheme/host |
| Using `javascript:` URLs | URL becomes a code execution path | Reject disallowed schemes |
| Disabling template auto-escaping | Data can become source code/markup | Use context-aware serializers/encoders |
| Assuming CSP fixes all injection | Trusted scripts can still contain flaws | Fix source/sink and encoding at the root |

## 19. JavaScript encoding review checklist

- [ ] Untrusted data is never concatenated directly into JavaScript source.
- [ ] String literals, expressions, template literals, inline handlers, and script blocks are distinguished.
- [ ] JSON endpoints or data channels separate from code are preferred.
- [ ] If serializing inline, a serializer aware of the HTML `<script>` raw-text context is used.
- [ ] Tested with `</script`, quotes, backslashes, newlines, and Unicode line separators.
- [ ] No `eval`, `Function`, or timers accepting untrusted strings.
- [ ] No `javascript:` URLs; URLs are parsed and scheme/host allowlisted.
- [ ] No inline event handlers generated from data.
- [ ] Verified which context template filters actually protect.
- [ ] CSP restricts inline scripts and Trusted Types are applied at appropriate sinks where possible.
- [ ] Tests verify the HTML response, final DOM, and browser behavior.
- [ ] No sensitive data is logged or placed into URLs/test artifacts.

## 20. Self-check questions

1. Why can JavaScript string encoding not protect every JavaScript expression context?
2. Why can `</script>` terminate a script even when inside JavaScript quotes?
3. How does valid JSON differ from HTML-safe JSON?
4. Why does `<script type="application/json">` still need handling for script-closing sequences?
5. Which nested contexts does an inline event handler contain?
6. Why do template literals require attention to backticks and `${`?
7. What risks do `eval` and string-accepting `setTimeout` introduce?
8. Why does JavaScript escaping not replace URL scheme validation?
9. Which defense layers do CSP and Trusted Types support, and what are their limits?

## 21. Takeaway

JavaScript encoding is only meaningful when you know whether data is being inserted into a **string literal, expression, template literal, or a context nested inside HTML**. In particular, the HTML parser processes `<script>` before the JavaScript parser and can recognize `</script>` even inside a JavaScript string. Therefore, `JSON.stringify` or simple quote escaping alone is not enough to safely embed data into HTML.

Prefer keeping code and data separate using JSON/APIs, DOM APIs, and `textContent`. If inline data is unavoidable, use a vetted HTML-safe serializer; avoid inline event handlers, `eval`, `Function`, and string timers; validate URLs independently; and add appropriate CSP and Trusted Types. **Data must be serialized for the final parser context so the browser always treats it as a value, never as unintended source code.**
