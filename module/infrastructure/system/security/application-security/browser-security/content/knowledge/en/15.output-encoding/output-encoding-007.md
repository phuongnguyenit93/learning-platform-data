# Encoding does not replace validation

## 1. Two mechanisms answer two different questions

In web applications, user data can pass through forms, URLs, APIs, databases, or external systems before being displayed in the browser. A common mistake is thinking that either **input validation** alone or **output encoding** alone is enough for security. In reality, these two mechanisms protect different boundaries.

**Validation** answers: *Does this value have the right type, format, and compliance with business rules accepted by the application?*

**Output encoding** answers: *When placing a value into a specific context, how must characters be represented so that the context's parser does not interpret data as unintended structure or code?*

For example, a user enters a display name. The string `<img src=x>` may not be a valid name under product rules. Validation can reject it for containing disallowed markup. Yet even a valid name like `An & Bình` must still be properly output-encoded when rendered in HTML. Conversely, HTML encoding can render a markup string as text, but it does not prove the data is valid under business rules.

| Mechanism | Goal | Example |
| --- | --- | --- |
| Validation | Accept or reject values based on data/business rules | Age must be an integer within an allowed range |
| Output encoding | Protect the parser where data is output | The `<` character in HTML text is represented as data |
| Sanitization | Retain an allowed subset of structured content and remove dangerous parts | Allow rich text against an HTML allowlist |

In the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module, this distinction is especially important for XSS, DOM, URLs, cookies, CORS, and browser boundaries. Output encoding is a core XSS defense layer, whereas validation controls data quality and semantics before the application uses it.

### Learning outcomes

After this lesson, the learner will be able to:

1. Explain why validation does not replace output encoding and vice versa.
2. Choose encodings for HTML text, HTML attribute, URL, JavaScript, CSS, and JSON contexts.
3. Distinguish encoding, escaping, validation, normalization, and sanitization.
4. Design a data-processing pipeline from request to database and browser.
5. Avoid double encoding, repeated decoding, and blacklist-based string checks.
6. Verify with test cases that valid data remains usable and untrusted data does not become executable code.

## 2. A value can be valid and still need encoding

Suppose an application receives the display name `An & Bình`. This value may be valid under product rules, yet it requires different representations in different places:

| Data | HTML text | URL query value | JSON string |
| --- | --- | --- | --- |
| `An & Bình` | `An &amp; Bình` | `An+%26+B%C3%ACnh` in form-urlencoded | `"An & Bình"` |
| `a=b&c` | `a=b&amp;c` | `a%3Db%26c` | `"a=b&c"` |
| `<admin>` | `&lt;admin&gt;` | `%3Cadmin%3E` | `"<admin>"` |

These representations follow different rules. HTML entities are not percent-encoding; percent-encoding is not JSON serialization; JSON serialization does not automatically make a string safe when inserted into an HTML script.

There is no single encoded string safe everywhere. The same data may need different representations depending on which parser consumes it.

## 3. Validation: checking semantics and business rules

Validation should be performed at the data ingestion boundary and repeated on the server before executing sensitive actions. Client-side validation helps user experience, but it can be bypassed or modified; the server is the final authority.

### 3.1. Common types of validation

| Type | Question | Example |
| --- | --- | --- |
| Data type | Is the value the right type? | ID must be an integer, do not accept an object instead of a string |
| Format | Does the value have the right structure? | Email, postal code, date in a supported format |
| Value domain | Is the value within an allowed set? | Status can only be `draft`, `published`, `archived` |
| Limits | Are length, size, or quantity reasonable? | Name max 80 characters, page from 1 to 1000 |
| Business rules | Is the value valid in the account/resource context? | Users can only edit their own profile |
| Data relationships | Are fields consistent with one another? | End date cannot precede start date |
| Authorization | Does the subject have permission to perform the action? | User cannot submit `role=admin` to escalate privileges |

Validation is not merely checking whether a string contains special characters. A person's name can validly contain Vietnamese diacritics, apostrophes, or hyphens; a comment can validly contain `<` as text. Define rules according to business requirements rather than banning characters arbitrarily.

### 3.2. Prefer allowlists and explicit data types

For fields with small value domains, use an allowlist:

```js
const allowedStatuses = new Set(["draft", "published", "archived"]);

function validateStatus(value) {
  if (typeof value !== "string") {
    throw new TypeError("status must be a string");
  }
  if (!allowedStatuses.has(value)) {
    throw new Error("invalid status");
  }
  return value;
}
```

For numbers, parse and check the valid range:

```js
function validatePage(value) {
  const page = Number(value);
  if (!Number.isInteger(page) || page < 1 || page > 1000) {
    throw new Error("page must be an integer from 1 to 1000");
  }
  return page;
}
```

For text data, specify length limits, Unicode form, and content rules actually required by the product:

```js
function validateDisplayName(value) {
  if (typeof value !== "string") {
    throw new TypeError("Display name must be a string");
  }

  const normalized = value.normalize("NFC").trim();
  const length = [...normalized].length;

  if (length < 1 || length > 80) {
    throw new Error("Display name must be between 1 and 80 characters");
  }

  return normalized;
}
```

The example above illustrates Unicode NFC normalization and code point count limits. A product that needs to count grapheme clusters (user-perceived characters) may require a more suitable Unicode library. Do not apply a single universal length limit to every data type.

### 3.3. Validation is not authorization

A syntactically valid value can still request a privilege the sender does not hold:

```js
// Do not trust role sent by the client.
const requestedRole = req.body.role;
```

The fact that `role` is a valid string does not prove the user has permission to grant that role. The server must derive permissions from the authenticated identity/session and check authorization per resource and action. Validation and authorization are two separate steps.

### 3.4. Avoid blacklists and string-replacement regexes

A blacklist such as "strip `<script>`", "block the word `javascript`", or "remove quotes" cannot cover all parser contexts and alternative representations. It can also corrupt valid data. Instead:

- Use an allowlist when the set of valid values can be clearly defined.
- Validate types, limits, and business rules.
- For HTML rich text, use an HTML-aware sanitizer instead of regexes.
- For URLs, parse with a URL parser and then validate protocol/host.
- For output, encode per context even when data has already passed validation.

## 4. Output encoding: protecting the parser at the point of use

Output encoding converts data characters into safe representations for a specific context. It does not change the business meaning of the data; it prevents the parser from treating data as unintended structure or syntax.

### 4.1. HTML text context

When placing text between HTML tags, characters with structural meaning must be encoded for the HTML text context:

```html
<p>An &amp; Bình</p>
<p>&lt;admin&gt;</p>
```

In JavaScript, prefer DOM APIs:

```js
const message = "An & Bình";
document.querySelector("#message").textContent = message;
```

`textContent` creates a text node without parsing the string as HTML. When using a template engine, verify auto-escaping is enabled and variables are rendered with escaped syntax. Never use raw HTML syntax for untrusted data.

### 4.2. HTML attribute context

When rendering values into HTML attributes, use quoted attributes and an appropriate attribute encoding mechanism:

```html
<input value="An &amp; Bình">
```

Prefer setting DOM properties:

```js
const input = document.createElement("input");
input.value = userDisplayName;
container.replaceChildren(input);
```

Do not concatenate strings to build attributes:

```js
// Unsafe: data can break attribute structure.
container.innerHTML = '<input value="' + userDisplayName + '">';
```

HTML attribute contexts still vary by attribute type. `title` and `value` are ordinary data attributes; `href`, `src`, `action`, `style`, and `onerror` have special semantics. HTML attribute encoding does not validate URL schemes and does not make event-handler attributes safe.

### 4.3. URL context

URLs have multiple components. If data enters a query parameter or path segment, encode that specific component using URL APIs:

```js
const url = new URL("https://search.example.com/");
url.searchParams.set("q", userQuery);
url.searchParams.set("page", "1");
```

If data is placed into `href`, two steps are required:

1. Parse/validate the URL per feature requirements: protocol, hostname, port, and potentially origin.
2. Place the validated URL into a DOM property or use template auto-escaping for the HTML attribute context.

Example:

```js
function parseSafeLink(raw) {
  let url;
  try {
    url = new URL(raw);
  } catch {
    return null;
  }

  if (url.protocol !== "https:") return null;
  if (url.username || url.password) return null;
  return url;
}

const safeUrl = parseSafeLink(userProvidedUrl);
if (safeUrl) {
  const link = document.createElement("a");
  link.href = safeUrl.href;
  link.textContent = "Open documentation";
  link.rel = "noopener noreferrer";
  link.target = "_blank";
  container.append(link);
}
```

Percent-encoding does not replace URL validation. A string like `%6aavascript%3a...` may be decoded at another layer; therefore, parse using a proper URL parser and check the scheme after parsing. Do not call `encodeURIComponent()` on an entire URL; that function is meant for one component, not a full URL.

### 4.4. JavaScript context

Avoid embedding untrusted data into inline scripts:

```html
<script>
  const displayName = "USER_VALUE";
</script>
```

Even a JSON-serialized string can still require special handling when placed inside HTML `<script>`, because the HTML parser can recognize a script closing tag before the JavaScript parser interprets the string. Characters such as `<`, `>`, `&`, U+2028, and U+2029 must also be handled according to the serializer and runtime environment.

Prefer:

- Loading data through a JSON endpoint with `Content-Type: application/json`.
- Reading the response via `response.json()` and rendering with safe DOM APIs.
- Using a framework/template serializer designed for that context if bootstrapping data is unavoidable.
- Avoiding `eval`, `Function`, and string-accepting `setTimeout`/`setInterval`.

### 4.5. CSS context

Do not concatenate untrusted data into arbitrary CSS:

```js
// Avoid: placing user strings into CSS.
element.setAttribute("style", userStyle);

// Better: validate a value against an allowlist.
const allowedColors = new Set(["red", "blue", "green"]);
if (allowedColors.has(userColor)) {
  element.style.color = userColor;
}
```

If a product allows style customization, define the list of permitted properties and value types; validate each property individually. Do not allow users to submit free-form CSS without an appropriate threat model and isolation mechanism.

### 4.6. JSON response context

When an API returns JSON, use the framework's JSON serializer and declare the proper content type:

```js
res.status(200).json({
  displayName: validatedDisplayName
});
```

The client reads JSON as data:

```js
const response = await fetch("/api/profile");
const profile = await response.json();
document.querySelector("#name").textContent = profile.displayName;
```

Do not turn a JSON response into HTML using `innerHTML`. JSON is a data format; if a JSON field is inserted into HTML, URL, or script contexts, the rules of the target context still apply.

## 5. Context-based mechanism selection table

| Target context | Example | Validation to consider | Safe encoding/data-handling approach |
| --- | --- | --- | --- |
| HTML text | Paragraph content | String type, length, business rules | Template auto-escape or `textContent` |
| Regular HTML attribute | `title`, `value` | Type and length | Attribute encoding; DOM property |
| URL query value | `?q=...` | Query limits, parameter type | `URLSearchParams` |
| URL path segment | `/users/{id}` | ID format, access rights | Encode each segment; router must handle consistently |
| URL navigation | `href`, `location` | Scheme, host, port, origin | Parse URL + allowlist + pass to safe sink |
| JavaScript | Bootstrap data | Schema and data types | Avoid inline scripts; use JSON endpoint/context-aware serializer |
| CSS | Style values | Property and value allowlists | DOM style property with validated value |
| JSON response | API payload | Schema, view permissions | JSON serializer + content type; client renders via safe sink |
| HTML rich text | Content needing a subset of markup | Product markup policy | Dedicated HTML sanitizer; not just string encoding or validation |

## 6. Encoding does not replace validation

### 6.1. Encoding does not check business rules

Suppose an endpoint receives a product quantity:

```js
const quantity = req.body.quantity;
```

If an output encoder makes a string HTML-safe, the value `-1000000` can still be a validly encoded number while being invalid under business rules. The server must validate integer type, value range, and inventory before updating the order.

Similarly, encoding a URL does not prove the URL belongs to an allowed host; encoding an email does not prove the email is well-formed or belongs to the account being updated; encoding a `role` does not grant permission to the sender.

### 6.2. Validation does not replace encoding

Suppose an application only accepts names containing letters, spaces, and hyphens. A valid value might still contain `&` or quotes if product rules allow them. When rendered in HTML, those characters must still be encoded for the exact context.

You cannot rely on validation to assume all special characters were stripped. Moreover, the same value may travel to multiple places:

- HTML text on a profile page.
- An HTML attribute in an edit form.
- A URL query in a share link.
- A JSON response for a mobile client.
- An HTML email.

Each place has its own parser and encoding requirements.

### 6.3. Sanitization also does not replace validation

An HTML sanitizer can strip disallowed markup or attributes, but it does not verify:

- Whether the user has permission to publish the post.
- Whether the content exceeds size limits.
- Whether links point to permitted resources.
- Whether fields have the right types and business relationships.

If the product allows rich text, both schema validation and an appropriate sanitizer are needed. If the product only needs plain text, do not turn input into HTML; keep the data as text and render it via `textContent`.

## 7. Order of processing: parse, normalize, validate, store, and encode

A reference pipeline:

```mermaid
flowchart TD
    A["Request / external data"] --> B["Parse per protocol"]
    B --> C["Normalize per chosen rules"]
    C --> D["Validate type, format, range, and business rules"]
    D --> E{"Valid?"}
    E -->|No| F["Reject / return error"]
    E -->|Yes| G["Store structured data"]
    G --> H["Read for intended use"]
    H --> I["Select output context"]
    I --> J["Encode or sanitize for exact context"]
    J --> K["Target browser / parser"]
```

These steps should be adapted to the protocol and architecture:

1. **Parse:** interpret input structure using an appropriate parser, such as a JSON parser or URL parser.
2. **Normalize:** apply necessary normalization before comparison/validation, such as Unicode normalization or URL canonicalization. Do not decode arbitrarily and do not decode repeatedly.
3. **Validate:** verify type, domain, schema, bounds, and business rules on the value interpreted under consistent rules.
4. **Authorize:** verify the subject has permission to perform the action on the resource.
5. **Store:** persist data according to its business meaning, not an HTML-escaped copy meant for a single screen.
6. **Encode at output:** at render time, choose the encoder matching the exact final context. The same data may need different encodings in different places.

Not every application needs a separate normalization step. Normalize only when there is an explicit rule and all relevant layers share the same interpretation. For URLs/paths, align parser behavior and decode counts across proxy, server, and router; for Unicode, pick a standard form matching the product's search/identifier needs.

**Encode as close to the sink as possible.** If you encode before storing, data can become double-encoded when rendered in another context or become awkward to reuse across APIs. Store normalized data per the business model, then encode for each output.

## 8. Double encoding and inconsistent decoding

### 8.1. Double encoding breaks display

Example original data:

```text
An & Bình
```

After HTML encoding:

```text
An &amp; Bình
```

If encoded once more:

```text
An &amp;amp; Bình
```

The browser displays the literal `&amp;` instead of the intended `&`. This is a double encoding bug. It typically happens when one layer encodes before storing and another encodes again at render time.

### 8.2. Repeated decoding can create new structures

Suppose the input is:

```text
%252e%252e%252fadmin
```

Decoding once yields:

```text
%2e%2e%2fadmin
```

Decoding a second time yields:

```text
../admin
```

If a proxy validates before decoding while the application decodes another time, the layers can interpret the path differently. This is a source of parser differentials and path traversal.

Principles:

- Parse strictly per protocol at the ingestion boundary.
- Decode the exact number of times specified by the protocol.
- Never call `decodeURIComponent()` in a loop until a string "looks normal."
- Validate values after they have been interpreted under the same rules as the consuming layer.
- Test end-to-end across CDN, reverse proxy, web server, and application router.

## 9. Template engines and frameworks

Frameworks typically provide auto-escaping mechanisms, but developers can inadvertently disable them or invoke APIs that insert raw HTML.

| Technology | Common default mechanism | Areas to audit |
| --- | --- | --- |
| React JSX | Text interpolation is escaped | `dangerouslySetInnerHTML`, URL attributes, and HTML rendering libraries |
| Angular | Bindings have context-aware sanitization | `bypassSecurityTrust...`, direct DOM APIs |
| Vue | `{{ value }}` displays escaped text | `v-html`, custom directives, and URL sinks |
| Handlebars | `{{value}}` escapes HTML; `{{{value}}}` is raw | Triple braces and helpers returning raw HTML |
| Jinja | Autoescape depends on config/environment | `safe`, `Markup`, templates with autoescape disabled |
| Other server-side templates | Depends on engine and config | Verify escaping per context, not just by framework name |

### 9.1. Template example

With an engine supporting HTML auto-escaping:

```html
<p>{{ displayName }}</p>
```

Do not use raw syntax for user data:

```html
<p>{{{ displayName }}}</p>
```

Exact syntax depends on the template engine. Read your engine's documentation and inspect the actual output. Auto-escaping for HTML text does not validate URL schemes, does not sanitize rich HTML, and does not guarantee data safety when embedded in JavaScript or CSS.

### 9.2. Bypass APIs are boundaries requiring control

APIs such as `dangerouslySetInnerHTML`, `v-html`, `bypassSecurityTrustHtml`, or `safe` helpers signal that the application is bypassing default escaping. Using them is not always wrong, but requires:

- Identifying where the data comes from.
- Invoking a tested sanitizer when rendering untrusted HTML is necessary.
- Minimizing the number of places allowed to produce raw HTML.
- Reviewing policy and running regression tests whenever the sanitizer is updated.

## 10. HTML rich text: encoding or sanitization?

Two product requirements call for different handling:

| Need | Suitable approach |
| --- | --- |
| Display plain text, even when users type `<` | `textContent` or HTML text encoding |
| Display application-generated HTML from structured data | Build DOM via safe APIs or auto-escaping templates |
| Display user-generated rich text | Dedicated HTML sanitizer with an allowlist |
| Accept an external URL | URL parser + protocol/host allowlist, then place in a safe URL sink |

If using a sanitizer such as DOMPurify, configuration must match the feature:

```js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  USE_PROFILES: { html: true }
});
container.innerHTML = cleanHtml;
```

This is an example for a basic HTML profile. If the product needs links, images, or extra attributes, evaluate the URL and attribute allowlists separately. Do not enable all of SVG, MathML, `style`, or custom elements merely to keep formatting without analyzing the risks.

A sanitizer does not replace schema validation, size limits, or authorization. It also needs to be updated and tested across version changes.

## 11. Nested contexts requiring attention

Some positions involve multiple parser layers. Example:

```html
<a href="/search?q=VALUE">Search</a>
```

`VALUE` sits inside a **URL query component**, while the entire URL sits inside an **HTML attribute**. Encode the query value first using URL APIs, then pass the complete URL into a DOM property or template HTML attribute auto-escaping. HTML-escaping the value alone does not ensure the query is structurally valid; percent-encoding the value alone also does not protect if the full URL is concatenated into raw HTML.

Similarly, JSON placed inside HTML `<script>` undergoes both JSON/JavaScript parsing and HTML script-element parsing. Avoid nesting contexts whenever possible; using a separate JSON endpoint is usually easier to control.

Practical rules:

1. Identify the **final parser** that will read the value.
2. If contexts are nested, handle each layer in order from the inner data outward to the outer context.
3. Prefer structured APIs that let the browser construct DOM/URLs instead of string concatenation.
4. Never use a single generic encoder for every context.

## 12. CSP and Trusted Types are complementary layers

Output encoding and validation are the foundational layers. They can be reinforced with:

- **Content Security Policy (CSP):** restricts which scripts/resources are allowed to load or execute. Prefer nonces/hashes and avoid `'unsafe-inline'` whenever possible.
- **Trusted Types:** in supporting browsers, forces sensitive DOM sinks to accept trusted types created via policies. Policies must actually sanitize; Trusted Types do not clean strings automatically.
- **Cookie flags:** `HttpOnly`, `Secure`, and `SameSite` help mitigate certain impacts if XSS occurs, though they do not stop same-origin scripts from calling APIs.

Do not use CSP to replace output encoding. CSP can be configured too broadly, and browsers may not support every mechanism uniformly. Treat it as defense in depth.

## 13. Hands-on: one input, multiple contexts

Create a local lab page to compare how the browser handles data:

```html
<!doctype html>
<meta charset="utf-8">
<title>Validation and output encoding</title>
<h1>Output context lab</h1>
<label>
  Content:
  <input id="value" value="An & Bình">
</label>
<button id="render">Render</button>
<section>
  <h2>Text sink</h2>
  <p id="text"></p>
  <h2>HTML sink in lab</h2>
  <div id="html"></div>
</section>
<script>
  const input = document.querySelector("#value");
  document.querySelector("#render").addEventListener("click", () => {
    const value = input.value;
    document.querySelector("#text").textContent = value;
    // Used only to observe the parser in the lab; never use with real data.
    document.querySelector("#html").innerHTML = value;
  });
</script>
```

Test the following values:

| Input | Result in `textContent` | Result in `innerHTML` |
| --- | --- | --- |
| `An & Bình` | Displayed literally | Parser interprets characters as HTML |
| `<strong>Hello</strong>` | Angle brackets displayed as text | Creates a `strong` element |
| `<em>Browser</em>` | Displayed as text | Creates an `em` element |

This lab observes the difference between a text sink and the HTML parser. Do not submit executable payloads to live websites. After observing, replace `innerHTML` with `textContent` and confirm both areas display data as text.

### 13.1. Practicing separate validation

Add a display name validation function:

```js
function validateName(value) {
  if (typeof value !== "string") return null;
  const normalized = value.normalize("NFC").trim();
  const length = [...normalized].length;
  if (length < 1 || length > 80) return null;
  return normalized;
}
```

Test empty values, overly long strings, numbers, objects, and a valid name with Vietnamese diacritics. After validation, still render using `textContent`. Test a string with markup characters: validation outcome depends on product rules, but if accepted as text it must still be rendered through a text sink.

### 13.2. Test matrix

| ID | Test | What to prove |
| --- | --- | --- |
| OUT-01 | Valid name with Vietnamese diacritics | Validation accepts; output displays accurately |
| OUT-02 | String containing `&`, `<`, `>` allowed as text | Output is not parsed as markup |
| OUT-03 | Name exceeding limit | Validation rejects before storing |
| OUT-04 | Query value containing `&` or `=` | `URLSearchParams` preserves a single value |
| OUT-05 | URL using disallowed protocol | URL validation rejects even though it can be encoded |
| OUT-06 | Rich text containing non-allowlisted elements | Sanitizer strips disallowed elements/attributes |
| OUT-07 | Same data rendered in HTML and JSON | Each output uses the appropriate serializer/context |
| OUT-08 | Double encoding | Test catches unintended `&amp;` display |
| OUT-09 | Repeated decoding | Layers do not interpret URL/path differently |
| OUT-10 | Request bypassing client validation | Server still rejects invalid data |

## 14. Capstone scenario: comments and share links

**Context:** an application lets users post comments and attach reference links. Comments are stored in the database and displayed on article pages, admin pages, and JSON APIs. Links are rendered as `<a>` tags.

Pipeline design:

1. Parse the request and validate schema: `comment` is a string with length and payload size limits.
2. Validate business rules: user is authorized to comment, the article exists, and its status permits comments.
3. Store text content in its normalized original data form; do not store HTML-escaped text for one specific screen.
4. When displaying comments, use `textContent` or HTML template auto-escaping.
5. Parse links using `new URL()`, allow only appropriate protocols (e.g., HTTPS), and validate hosts if the product requires an allowlist.
6. Pass the validated URL into `link.href` via a DOM API; set the link label using `textContent`.
7. JSON APIs use a JSON serializer and JSON content type; the client never inserts JSON into `innerHTML`.
8. Admin pages and HTML emails apply separate output handling for their respective contexts.

### Report template

| Flow | Validation | Output handling | Evidence |
| --- | --- | --- | --- |
| Form → database | Type, length, posting permission | Not HTML-encoded | Request and stored record |
| Database → article | Data matches schema | `textContent`/auto-escape | DOM displaying text |
| URL → link | Protocol, host, credentials | URL parser + DOM property | Target link after parsing |
| Database → API | Schema and authorization | JSON serializer | JSON response |
| Database → HTML email | Data rules | Dedicated HTML context encoding | Email preview |

### Completion criteria

The design meets requirements when:

- Server rejects data violating schema, domain, or business rules.
- Valid data preserves its exact meaning.
- Every sink uses the proper encoder or structured API.
- URLs undergo semantic validation before entering navigation sinks.
- Rich text, if supported, is sanitized against an allowlist.
- Data is never pre-encoded into the database or repeatedly decoded in later layers.
- Tests prove client-side validation can be bypassed while the server still enforces checks.

## 15. Common mistakes

- Once validated, encoding is unnecessary: false, valid data can still contain characters special in the target context.
- Once encoded, validation is unnecessary: false, encoding does not check types, domains, permissions, or business logic.
- HTML escaping works for URLs, JavaScript, and CSS: false, each parser context needs dedicated handling.
- Percent-encoding makes a URL trustworthy: false, parsing and protocol/host allowlisting are still required.
- JSON serialization makes data safe everywhere: false, JSON does not protect itself when embedded into HTML scripts.
- A sanitizer replaces validation: false, sanitizers handle markup; validation enforces schema and business rules.
- Encode only upon receiving data: false, encode at output for the final context.
- Decode in a loop until the string looks readable: false, repeated decoding can expose new syntactic structures.
- Client validation is enough to protect the server: false, the server must validate and authorize independently.
- CSP replaces all other layers: false, CSP is defense in depth.

## 16. Implementation checklist

- [ ] Identify sources, storage, and every sink for the data.
- [ ] Validate types, schemas, bounds, and business rules on the server.
- [ ] Check authorization separately; do not trust client-sent roles or user IDs.
- [ ] Normalize according to explicit rules before comparison/validation.
- [ ] Do not use character blacklists in place of validation or encoding.
- [ ] Store data by its business meaning, not pre-encoded for one context.
- [ ] Encode appropriately for HTML text, attribute, URL, JavaScript, CSS, or JSON contexts.
- [ ] Use DOM APIs like `textContent`, `.value`, and `createElement` whenever possible.
- [ ] Parse and validate URLs before placing them in `href`, `src`, or navigation calls.
- [ ] Use a dedicated sanitizer for rich HTML; do not use regexes.
- [ ] Avoid double encoding and repeated decoding.
- [ ] Test across the full path: browser, proxy, server, and router.
- [ ] Add CSP/Trusted Types as mitigation layers.

### Takeaway

**Validation decides whether data is permitted to enter business logic; output encoding decides how data is safely represented in the final parser context.** A value can be valid yet still need encoding; an encoded string can still violate business rules or point to a disallowed URL. Parse and normalize consistently, validate on the server, check authorization separately, store data with its original meaning, and encode close to the sink for the exact context. For rich HTML, use a dedicated sanitizer. CSP and Trusted Types strengthen protection but do not replace these foundational steps.
