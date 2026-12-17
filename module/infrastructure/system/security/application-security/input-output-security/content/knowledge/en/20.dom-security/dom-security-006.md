# Do Not Trust Encoded Values When Crossing Contexts

In the SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY module, output encoding must match the exact context where the data will be used. An encoded string does not become universally safe everywhere. HTML text encoding protects an HTML text node; it does not turn a string into a JavaScript literal, a valid URL, a CSS value, a JSON document, an SQL parameter, or a shell argument. When transferring an encoded value from one sink to another, escape characters can be interpreted differently, decoded, double-encoded, or alter syntax.

The core principle is to store and pass data with its original domain semantics, and then apply controls specific to the final sink. Never attach a generic label like "safe string" to data merely because it passed through an encoder. Treat an encoded output as a representation bound to one specific context with a narrow scope. If data leaves its original context, return to the original domain value (if available) and re-process it for the destination context; never reuse or decode an encoded string arbitrarily.

## 1. Encoding is context-dependent

Each parser has its own grammar. The exact same string can be ordinary text in one place while becoming syntax in another. An encoder only guards how its corresponding parser interprets the data.

| Target context | Example | Appropriate control |
|---|---|---|
| HTML body text | Content inside a `<p>` tag | HTML text encoding or DOM text API |
| HTML attribute | `title` value on a `<div>` tag | Attribute encoding, placed in quotes; prefer DOM API |
| URL component | A query parameter value | URL component encoding and URL parser |
| URL destination | `href` or `src` | Parse URL, allowlist scheme/host/destination; then serialize into attribute |
| JavaScript string/value | Data inside a script | Avoid interpolation; use JSON serializer / safe data channel |
| CSS property value | Color or spacing | Typed value, property allowlist, CSSOM |
| JSON | API response/body | JSON serializer |
| SQL | Query value | Parameterized query / prepared statement |
| Shell/process | Program arguments | Argument-array process API; avoid shell strings |
| Log | Structured field | Structured logging and log-format escaping |

For example, an HTML text encoder may turn a less-than sign into a character reference. Inside an HTML text node, the browser parses the character reference into a visible character. However, the resulting string is not an escaped JavaScript string. If placed into a script, ampersands and semicolons remain literal characters inside the JavaScript string; an HTML encoder does not handle quotes, backslashes, line terminators, or JavaScript rules.

Similarly, URL-encoding a query value does not validate the destination URL. JSON serialization does not verify object access permissions. Manual SQL escaping does not replace prepared statements. There is no single universal encoding function that protects every sink.

## 2. Encoded values are valid only in the chosen context

Distinguish three concepts:

- **Raw/domain value:** the value in its business meaning, such as a display name or user note.
- **Context-encoded representation:** a representation generated for insertion into a specific location, such as an HTML text node or URL component.
- **Trusted structure:** structure controlled by the application, such as tag names, properties, SQL statements, or executable commands.

Consider an input string containing angle brackets and a tag name:

```text
<notice>Hello</notice>
```

When rendered as HTML body text, an encoder can produce:

```html
&lt;notice&gt;Hello&lt;/notice&gt;
```

This is an appropriate representation for the HTML parser to construct a text node containing the original string. If the application treats this encoded string as domain data and feeds it into another HTML template, an encoder may encode the ampersand again and users will see literal entities. If the application HTML-decodes the string before assigning it to a raw HTML sink, the markup can be restored and parsed into elements.

You cannot conclude "encoded once, therefore safe." You need to know:
1. Which encoder was used?
2. Which context was it designed for?
3. Is the value currently raw or encoded?
4. Which parsers or decoders has it passed through since?
5. What is the current final sink?

If you cannot answer these questions, treat the string as untrusted data and re-process it from a verified domain source.

## 3. Do not store encoded state as business data

Ordinarily, databases and domain models should store values in their original semantics after parsing, canonicalization, and contract validation. Do not HTML-encode every input before saving just to reuse it on the web.

Storing encoded data creates several problems:

- The same field may be rendered in HTML, email, JSON APIs, mobile apps, and logs; each destination needs its own handling.
- Users may see literal entities when encoded data is passed to `textContent` or a plain-text format.
- An auto-escaping template may encode it again, causing double encoding.
- A decoding layer added to "fix display" may restore syntax before data reaches a raw sink.
- A string encoded for HTML text may be mistakenly reused in an attribute, JavaScript, or URL.
- Querying, comparison, searching, and uniqueness checks may operate on the escaped representation rather than the domain value.

You may store a rendered export or snapshot if the product requires immutable documents. However, clearly separate rendered artifacts from domain data, record format/context/version explicitly, and never reuse that artifact as raw input in another sink.

For example, a comments table should store comment text; HTML pages encode on render; JSON APIs serialize objects; logs record controlled IDs and metadata. There is no need to simultaneously store a `commentHtmlEscaped` field and treat it as the primary data source.

## 4. When crossing from HTML text to DOM APIs

If data has been HTML-encoded for a text node and is then assigned to the DOM via `textContent`, the browser will display the entity characters literally as text. This is a context-crossing bug: a string encoded for the HTML parser is fed into an API expecting raw text.

Example:

```javascript
const rawComment = "<notice>Hello</notice>";
const htmlEncoded = "&lt;notice&gt;Hello&lt;/notice&gt;";

// Incorrect if the goal is to display the original data verbatim:
element.textContent = htmlEncoded;

// Correct: DOM API accepts raw text and keeps it as a text node:
element.textContent = rawComment;
```

With `textContent`, prior HTML-encoding is unnecessary. The DOM API creates a text node and does not parse the string as HTML. Likewise, use `document.createTextNode(rawValue)` when inserting text into a specific node.

Conversely, if the application generates HTML source strings, it must use an encoder appropriate for HTML text/attribute positions or a verified auto-escaping template engine. Never reuse the same encoded variable for both `innerHTML` and `textContent`; the two APIs have different semantics.

## 5. HTML text, attributes, and URLs are distinct contexts

HTML body text and HTML attributes both belong to an HTML document, yet they have different parser states. An attribute value can also contain a URL, thus requiring multiple layers of control.

Example:

```html
<p>USER_TEXT</p>
<div title="USER_ATTRIBUTE">...</div>
<a href="USER_URL">Open link</a>
```

- For `USER_TEXT`, encode for an HTML text node or assign via `textContent`.
- For `USER_ATTRIBUTE`, use an appropriate attribute encoder, always enclose values in quotes, and prefer DOM APIs for non-executable attributes like `title`.
- For `USER_URL`, parse and validate the URL first; permit only business-supported schemes, hosts, ports, and paths. Only then place the accepted URL into `href`/`src` and let the HTML serializer/attribute encoder handle the outer HTML layer.

HTML-attribute encoding can prevent a value from closing quotes and creating new attributes, but it does not reject dangerous schemes. URL component encoding can protect a piece of data placed in a query parameter, but it does not verify the destination. A URL can be properly attribute-encoded and still point to a disallowed target.

When using DOM APIs, `setAttribute` avoids parsing strings as HTML source, but it does not replace URL validation. Example:

```javascript
function setProfileLink(anchor, candidate) {
  const parsed = new URL(candidate, window.location.origin);
  const allowedOrigins = new Set([
    window.location.origin,
    "https://profiles.example.test"
  ]);

  if (parsed.protocol !== "https:") {
    throw new Error("Unsupported URL scheme");
  }
  if (!allowedOrigins.has(parsed.origin)) {
    throw new Error("Unsupported URL destination");
  }
  if (parsed.username || parsed.password) {
    throw new Error("Credentials are not allowed in profile links");
  }

  anchor.setAttribute("href", parsed.href);
}
```

This example uses an explicit origin allowlist and accepts only HTTPS. Adjust the list per product policy; if only same-origin links are allowed, remove external origins. Never use `startsWith` on a URL string to verify a host because hostnames can contain misleading prefix strings.

## 6. Do not pass HTML-encoded strings into JavaScript

An HTML encoder is not a JavaScript string encoder. A string that is safe inside HTML body text must not be blindly embedded into a JavaScript literal.

Error-prone design example:

```html
<script>
  const displayName = "HTML_ENCODED_VALUE";
</script>
```

Even when less-than signs have been converted to entities, the string can still contain quotes, backslashes, line terminators, or content that breaks out of the JavaScript string. Moreover, the HTML parser processes `<script>` element contents under special rules; HTML character references are not processed the same way inside raw-text `<script>` elements as they are in regular text nodes.

A better approach is to avoid interpolating untrusted data into script source. Deliver data through JSON endpoints, properly context-handled data attributes, or DOM APIs after page load. If JSON must be embedded in HTML, use serializers and framework mechanisms designed to protect both JSON syntax and HTML `<script>` element boundaries. Never manually concatenate JSON strings and place them into scripts.

Browser fetch example:

```javascript
const response = await fetch("/api/profile");
if (!response.ok) {
  throw new Error("Unable to load profile");
}

const profile = await response.json();
document.querySelector("#display-name").textContent = profile.displayName;
```

The JSON parser builds an object from the response; the DOM text API inserts the display name into a text node. There is no need to HTML-decode or HTML-encode JSON fields before assigning `textContent`.

## 7. Do not pass HTML-encoded strings into CSS

HTML entity encoding is neither CSS escaping nor validation of CSS property values. If an HTML-encoded string is placed into a `style` attribute or stylesheet source, entities may be decoded at the HTML layer before the CSS parser receives the value, or produce malformed values that the application mistakenly assumes are safe.

Do not do the following:

```javascript
const encodedColor = htmlEncode(userColor);
styleElement.textContent = ".card { color: " + encodedColor + "; }";
```

Instead, keep the CSS structure static and permit only tokens or typed values:

```javascript
const colorTokens = {
  ocean: "#176b87",
  forest: "#28734a"
};

function applyAccent(element, requestedColor) {
  const color = colorTokens[requestedColor];
  if (!color) {
    throw new Error("Unsupported color");
  }

  element.style.setProperty("--accent-color", color);
}
```

CSSOM prevents input from becoming a new stylesheet block, yet properties and values must still be restricted per business rules. For URLs inside CSS, enforce a dedicated URL policy; never treat CSS escaping or HTML encoding as scheme/host verification.

## 8. Do not turn URL-encoded data into a destination URL

Percent-encoding is used to represent bytes within a URL component. It is not a URL validator and should not be applied to an entire URL as a way to "sanitize" it.

For example, if a field is a search keyword, encode it as a query parameter via the `URL` API:

```javascript
const target = new URL("/search", window.location.origin);
target.searchParams.set("q", rawSearchTerm);

window.location.assign(target.href);
```

The `URL` API handles components according to proper rules. Do not percent-encode an entire URL string and assign it to `href`; doing so can corrupt the scheme, host, separators, and query structure. Never decode a query parameter multiple times because data can transform into delimiters or syntax after validation.

When accepting a complete URL from users, parse the URL and verify protocol, origin/host, port, credentials, and destination against policy. Encoding a component does not prove the URL is permitted.

## 9. Do not pass JSON-encoded strings as HTML or JavaScript source

JSON serialization protects JSON structure: quotes, backslashes, control characters, and data types are represented according to JSON grammar. The output is not automatically safe for HTML text, HTML attributes, JavaScript source, or URLs.

JSON response example:

```javascript
const responseBody = JSON.stringify({
  displayName: rawDisplayName
});
```

This is how JSON payloads are produced for APIs. If values need to be displayed, the client parses the JSON and passes values into the appropriate sink. Never take an entire JSON string and concatenate it into `innerHTML`. Never treat strings produced by a JSON serializer as HTML-safe.

If JSON is embedded inside HTML, use a framework/serializer mechanism designed for that slot, handling special HTML parser boundaries. Preferably keep JSON in a separate response or use safe data binding. Client-side JSON parsing does not replace schema validation, authorization, or output encoding at the next sink.

## 10. SQL, shell, and logs are not protected by HTML encoding

Another design mistake is taking an HTML-encoded string and assuming it is safe when passed to a database or process.

**SQL:** HTML entities have no protective meaning in SQL syntax. Use prepared statements / parameterized queries so data is passed as parameters rather than concatenated into query strings. Table names, column names, or sort directions usually cannot be bound as value parameters; if dynamic selection is needed, use a fixed identifier allowlist.

**Shell/process:** HTML encoding does not protect command lines. Prefer calling process APIs with a fixed executable and an argument array instead of invoking a shell with an input-concatenated command string. Validate each argument against program semantics and restrict process privileges.

**Log:** HTML encoding does not prevent log injection. Use structured logging, keep data fields separate, handle CR/LF and control characters according to the log format, bound lengths, and redact secrets. Do not pass an HTML-encoded payload into logs and assume it is safe.

For example, a string containing newlines might render harmlessly in HTML yet forge a fake log line if written raw into text logs. The exact same raw value can require three different treatments depending on the sink.

## 11. Do not decode an encoded value for arbitrary reuse

A common fix when display looks wrong is to decode entities or percent-encoding until the string "looks right." This is dangerous because each decoding pass can introduce new structural characters after validation.

Conceptual illustration:

| Stage | Representation | Meaning |
|---|---|---|
| Raw input | Original domain string | Data to validate against schema |
| HTML text output | Character references for HTML parser | Used solely to construct a text node from HTML source |
| DOM text API | Raw domain string | Passed directly; no HTML entity encoding needed |
| URL component | Percent-encoded bytes | Strictly for components within a URL |
| JavaScript/JSON | Serialized value | Used strictly per corresponding parser/serializer |

Do not run HTML entity decoding, URL decoding, or JSON unescaping on a string merely because it contains encoding-like characters. Decode only when the schema or protocol explicitly specifies that the data is currently at that encoding layer and the current component owns decoding. Bound the number of decoding layers and order by contract; reject malformed or ambiguous representations.

If the provenance of a legacy value is unknown, do not automatically decode repeatedly to "recover raw." Determine which version, encoder, and sink produced the data and apply a controlled migration policy.

## 12. DOM APIs help keep structure separate from data

DOM APIs are generally safer than HTML string concatenation because data is passed as node values or attribute values rather than being interpreted as new structure by the HTML parser.

Example:

```javascript
const card = document.createElement("section");
card.className = "profile-card";

const heading = document.createElement("h2");
heading.textContent = profile.displayName;

const note = document.createElement("p");
note.textContent = profile.note;

card.append(heading, note);
container.appendChild(card);
```

The name and note are added as text nodes. The class name is an application-controlled constant. No input is concatenated into HTML source.

DOM APIs still require choosing the right method:

- `textContent` for text.
- `createTextNode` for standalone text nodes.
- `setAttribute` for non-executable attributes, with application-controlled attribute names.
- `URL` API to parse and validate URLs before assigning `href`/`src`.
- CSSOM and property/value allowlists for styles.
- Avoid `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `document.write` with untrusted data.
- Avoid placing data into event handler attributes or script sources.

Trusted Types can help restrict raw string assignment to DOM XSS sinks by requiring `TrustedHTML`/`TrustedScript`/`TrustedScriptURL` per policy. However, Trusted Types do not sanitize data automatically; policies producing trusted values must still contain correct logic and apply only to the exact sink type. `TrustedHTML` is not a safe URL, `TrustedScriptURL` is not an HTML fragment, and a trusted value must never be arbitrarily reused in a different context.

## 13. Types and APIs help prevent misuse of encoded strings

In large codebases, bugs frequently occur when every value is represented as a plain `string`. A raw string, an HTML-encoded string, and a validated URL look identical at the type level, so callers can accidentally pass the wrong one.

Separate wrappers/types can clarify state:

```typescript
type RawUserText = {
  readonly kind: "RawUserText";
  readonly value: string;
};

type ValidatedHttpsUrl = {
  readonly kind: "ValidatedHttpsUrl";
  readonly value: string;
};

type HtmlTextOutput = {
  readonly kind: "HtmlTextOutput";
  readonly value: string;
};

function renderPlainText(value: RawUserText, node: HTMLElement): void {
  node.textContent = value.value;
}

function setValidatedLink(value: ValidatedHttpsUrl, anchor: HTMLAnchorElement): void {
  anchor.href = value.value;
}
```

This example illustrates the concept of type boundaries; type wrappers do not prove data validity by themselves. Constructors/factories producing `ValidatedHttpsUrl` must parse the URL and enforce policy; do not export raw constructors arbitrarily to all callers. `HtmlTextOutput` should only be consumed by APIs generating HTML source in a text context—never passed to DOM `textContent`, URLs, or JavaScript.

In languages without strong type systems, use variable naming, module boundaries, object wrappers, and dedicated APIs. The goal is to make data state explicit and reduce the chance of passing an encoded string to the wrong sink.

## 14. Testing context crossings

Tests should simulate the path of the same value across multiple sinks. Do not test encoders in isolation only; verify that data is never misused after being encoded.

| Source | First context | Crossed to another context | Expected outcome |
|---|---|---|---|
| Raw username | HTML text | DOM `textContent` | Use raw domain value; displays correctly, creates no elements |
| Raw username | HTML text source | JavaScript string | Do not reuse HTML-encoded output; use JSON/data channel |
| URL component | Query parameter | `href` destination | Parse/validate full URL; do not treat component encoding as URL policy |
| Color | HTML text display | CSS property | Use token/typed CSS value; do not reuse HTML text output |
| JSON field | API JSON response | HTML body | Parse JSON then render field via text API / template escaping |
| Log field | Structured log | HTML dashboard | Dashboard must encode for HTML context; log escaping does not replace HTML escaping |

Context-crossing tests should include:

- Data containing less-than/greater-than signs, ampersands, single/double quotes, backslashes, and newlines.
- Data containing literal entities such as `&lt;` and percent sequences such as `%2F`.
- Multilingual Unicode, combining characters, and emoji.
- Data rendered repeatedly across templates, partials, and components.
- HTML-encoded strings passed to `textContent`; tests confirm encoded representations are not used when raw display is required.
- Percent-encoded URL values with disallowed schemes/hosts; URL policy must reject them.
- JSON strings with quotes/backslashes and control characters; parsed and rendered properly.
- Values passing through caches, queues, or databases; no undeclared automatic encode/decode layers.
- DOM tests confirming exact text, exact attributes, and no unintended elements or scripts created.

Tests should track both raw values and output values in fixtures without logging sensitive payloads in production logs. Use synthetic markers and assert DOM structure rather than only comparing HTML strings.

## 15. Code review and locating context-crossing points

During review, search for APIs that accept strings and can parse or interpret them:

- HTML: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, template `raw`/`safe` helpers.
- DOM text/attributes: `textContent`, `setAttribute`, `createTextNode`; verify the right sink is used.
- URL: `href`, `src`, `URL`, `URLSearchParams`, redirect helpers.
- JavaScript: `eval`, `Function`, script sources, event handlers, JSON embedded in HTML.
- CSS: `cssText`, `style.setProperty`, style element content, `insertRule`.
- JSON: `JSON.stringify`, framework serializers, nested parsing.
- SQL: query string builders and parameter binding.
- Shell: process invocations, command strings, argument arrays.
- Log: formatters, multiline fields, structured logging.

Search for function names like `htmlEncode`, `escapeHtml`, `urlEncode`, `decodeURIComponent`, `unescape`, `sanitize`, `safe`, `raw`, and trusted wrappers. The objective is to trace data flow: which source produced the value, which encoder was called, which parser processes the output, and what the final sink is. Function names alone do not prove the context is right; inspect both the implementation and all callers.

One area requiring careful review is helpers returning an encoded string. Determine whether the helper is designed for HTML text, attributes, or another specific context, and inspect every caller. If a helper is used across multiple sinks, split the API by context or return typed values so it cannot be misused.

## 16. End-to-end example: user profile rendered across web and API

Suppose a system stores a user's display name, note, and profile URL. The same data is used in the web UI, API, email, and logs.

**At the API boundary:** parse the request, verify types, and enforce length limits. Do not HTML-encode fields before passing them into the domain model.

**At the domain layer:** store the name and note as text; parse the profile URL into a typed URL and check scheme/host against policy. Authorization verifies the user has permission to update the profile.

**At the HTML UI:** the template engine auto-escapes for the exact context, or the browser uses `textContent`. Never use an HTML-encoded string stored in the database.

**At links:** use the validated URL; the attribute serializer handles the HTML layer. Do not confuse URL component encoding with URL destination validation.

**At the JSON API:** the serializer builds the JSON response from the domain object. The client parses JSON and uses DOM text APIs to display it. Do not HTML-decode JSON fields.

**At email:** HTML email templates use auto-escaping; plain-text emails use the text representation. Do not reuse rendered HTML source for plain text.

**At logs:** record user ID, action, and result; redact secrets, handle newlines/control characters per log format. Dashboards encode fields when displaying them in HTML.

This flow preserves raw/domain data as the source of truth and applies dedicated handling at each sink.

## 17. Common mistakes

- Believing HTML-encoded strings are safe in JavaScript, CSS, URLs, SQL, or shell.
- Passing HTML-encoded output to DOM `textContent`, causing entities to render literally.
- Putting JSON strings into `innerHTML` or script sources without handling outer context boundaries.
- Percent-encoding an entire URL and considering it validated.
- HTML-encoding a URL without checking scheme/host.
- Using CSS escaping or HTML escaping instead of property/value allowlists.
- Storing encoded data and decoding it multiple times across services.
- Calling entity decode to fix double encoding without identifying the source and sink.
- Using a single `safeString` helper for multiple output contexts.
- Treating `setAttribute` as sufficient protection for URL or event handler attributes.
- Treating Trusted Types as an automatic sanitizer.
- Using HTML encoding to prevent SQL injection, command injection, or log injection.
- Checking only output source strings without inspecting the actual DOM, URL, process, or query.

## 18. Design checklist

- [ ] Domain values are stored and passed with original semantics after parsing, canonicalization, and validation.
- [ ] Every encoder is bound to one explicit target context.
- [ ] HTML-encoded strings are never reused in JavaScript, CSS, URLs, JSON, SQL, shell, or logs.
- [ ] When crossing contexts, retrieve the raw/domain value and apply controls appropriate for the new sink.
- [ ] Never decode an encoded value simply because it contains encoding-like characters; decode per schema/protocol at the proper boundary.
- [ ] HTML text uses `textContent` or an HTML text encoder; attributes use an appropriate attribute mechanism.
- [ ] URLs are parsed and validated for scheme/host/destination; URL component encoding applies only to components.
- [ ] JavaScript source does not receive arbitrary interpolated strings; prefer JSON/data channels and DOM APIs.
- [ ] CSS structure is controlled by the application; properties/values use tokens or typed CSSOM.
- [ ] JSON is produced via a serializer; clients parse and handle each field per sink.
- [ ] SQL uses parameterized queries; processes use argument arrays; logs use structured logging.
- [ ] Raw/safe wrappers and Trusted Types policies have controlled scope, sources, and sinks.
- [ ] Tests trace data flows across multiple contexts, including DOM assertions and regressions for repeated encode/decode.
- [ ] Code reviews trace from source through encoders/parsers to the final sink.

Do not trust encoded values when crossing to another context because encoding does not create a universal safe state. Each encoder protects only one specific context and insertion point. Keep domain data meaningful, validate against contract, and serialize/encode or use structured APIs at the final sink. When data moves across HTML, DOM, URL, JavaScript, CSS, JSON, SQL, shell, or logs, apply the target context's controls and test the entire path to prevent bypasses, double encoding, and injection.
