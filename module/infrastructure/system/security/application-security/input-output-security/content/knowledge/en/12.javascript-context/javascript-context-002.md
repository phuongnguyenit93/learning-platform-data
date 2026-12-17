# Serialize Data as Script-Safe JSON

## Goal and Scope

Applications often need to pass a subset of data from the server to JavaScript in the browser, such as UI configuration, current user info, or page initialization data. A seemingly simple approach is calling `JSON.stringify()` and inserting the result into HTML. However, a JSON serializer only guarantees JSON syntax; it does not automatically protect data when JSON is placed inside an HTML document, particularly inside the content of a `script` element.

A data string can contain `</script>`. The HTML parser recognizes the closing script tag even when that string appears inside a JSON string or a `script` element with `type="application/json"`. If the data closes the script element prematurely, the remainder can be interpreted as unintended HTML or JavaScript. This is a source of XSS when untrusted data is embedded into a page.

This lesson belongs to the **JavaScript context** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain guides the design of controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. The focus here is serializing data into safe JSON when JSON is embedded in a script context, while maintaining a clear boundary between JSON serialization and HTML/JavaScript output encoding.

Three core principles:

- Prefer transferring data through a dedicated JSON API and letting the client parse it with a JSON parser.
- If data must be embedded in HTML, use a serializer tailored for the script context to ensure characters capable of closing the `script` tag are represented using JSON escapes.
- Send only a DTO containing permitted fields to the browser; safe JSON serialization does not replace authorization or secret protection.

## 1. JSON Serialization and JavaScript Context Are Two Different Things

JSON is a data format. `JSON.stringify()` converts a JavaScript value into JSON text. For example:

```js
const data = {
  displayName: "An & Bình",
  active: true,
  count: 3
};

const json = JSON.stringify(data);
// {"displayName":"An & Bình","active":true,"count":3}
```

The output is valid JSON. However, if the JSON text is inserted into an HTML document, the HTML parser processes the document according to HTML rules before the JavaScript or JSON parser consumes that content. Inside a `script` element, the HTML parser operates in raw text/script data mode; it still scans for the closing `</script` tag inside the content regardless of whether that sequence lies inside JSON quotes.

Dangerous example:

```js
const userData = {
  name: "Mai</script><img src=x onerror=alert(1)>"
};
const json = JSON.stringify(userData);
// The JSON still contains the literal </script> sequence.
```

If `json` is placed directly inside a `script` element in HTML, the `</script>` sequence can terminate the element. The remaining HTML is processed by the parser as markup. An attacker can exploit this to inject elements, attributes, or script content.

**Valid JSON does not mean safe to embed in HTML.** Both the parser that ingests the document first (the HTML parser) and the parser that consumes the data afterward (the JSON parser or JavaScript engine) must be considered.

## 2. Why `script` Tags Still Pose Risks with JSON

### 2.1. `script` Elements with `type="application/json"`

A common pattern for embedding initialization data is:

```html
<script id="page-data" type="application/json">
{"name":"Mai"}
</script>
```

With `type="application/json"`, the content is not executed as JavaScript. The client can read `textContent` and call `JSON.parse()`. However, the element is still a `script` element to the HTML parser. A `</script>` sequence appearing in the content can still terminate the element before the JSON parser runs.

Therefore, switching from an executable script to a JSON data block reduces direct execution but does not automatically eliminate HTML parsing risks. The content still needs to be serialized safely for a script element.

### 2.2. JSON Quotes Do Not Protect Against a Closing Script Tag

JSON strings are enclosed in quotes, but the HTML parser does not parse JSON syntax to know it is inside a string. Upon seeing a character sequence matching the `script` end tag, the parser can transition to closing the element. Escaping `"` according to JSON rules does not resolve `</script>`.

For example, the JSON:

```json
{"message":"</script><script>alert(1)</script>"}
```

may be completely valid JSON, yet unsafe when placed verbatim inside a `script` element. A serializer built for the script context needs to escape `<` into the JSON escape form `\u003C`, so the HTML parser no longer sees the opening character of a closing tag.

### 2.3. HTML Entities Are Not a Solution for Script Data

Do not use an HTML entity encoder such as `&quot;` or `&lt;` to encode JSON placed inside `script` content. Script content is processed under raw-text/script-data rules; HTML character references are not decoded as they are in an ordinary text node. The JSON parser may receive literal `&quot;` and report invalid JSON, or the application may receive unexpected data.

Use a JSON serializer combined with script-context-safe escaping rules, not an HTML text encoder as a substitute.

## 3. The Safest Approach: Do Not Embed Data in Scripts

If the architecture allows, serve data through a separate JSON endpoint:

```http
GET /api/page-bootstrap
Accept: application/json
```

The server returns a DTO using the framework's JSON serializer:

```ts
app.get("/api/page-bootstrap", async (req, res) => {
  const actor = requireAuthenticatedPrincipal(req);
  const dto = await buildPageBootstrapDto(actor);
  res
    .type("application/json")
    .json(dto);
});
```

The client fetches the data and parses it with a standard API:

```js
const response = await fetch("/api/page-bootstrap", {
  credentials: "same-origin",
  headers: { Accept: "application/json" }
});

if (!response.ok) throw new Error("Unable to load page data");
const pageData = await response.json();
renderPage(pageData);
```

Here, JSON is transferred as a standalone response with `Content-Type: application/json`; the browser does not parse the response body as HTML. When rendering received fields into the UI, you must still use safe rendering APIs such as `textContent`, template auto-escaping, or appropriate URL APIs.

The JSON endpoint still requires authentication, authorization, CORS/CSRF protections appropriate for the authentication mechanism, a cache policy, and a DTO allowlist. Do not include tokens, secrets, or internal fields in the response simply because the JSON serializer handles syntax.

## 4. When JSON Must Be Embedded in HTML

Server-rendered pages sometimes need initial data directly in the HTML to avoid an extra round trip. In that case, a serializer aware that the JSON will be placed inside `script` element content is required.

### 4.1. Escaping Characters Sensitive to Script Elements

A common strategy is to serialize with a standard JSON serializer and then replace characters that can affect HTML/JavaScript parsing with valid JSON Unicode escapes. At a minimum, literal `<` must be prevented from appearing so `</script>` cannot be formed. Additionally, `>`, `&`, U+2028, and U+2029 can be escaped to improve compatibility and reduce ambiguity.

Illustrative TypeScript example:

```ts
function serializeJsonForScript(value: unknown): string {
  const json = JSON.stringify(value);
  if (json === undefined) {
    throw new TypeError("Value cannot be serialized as JSON");
  }

  const escapes: Record<string, string> = {
    "<": "\\u003c",
    ">": "\\u003e",
    "&": "\\u0026",
    "\u2028": "\\u2028",
    "\u2029": "\\u2029"
  };

  return json.replace(/[<>&\u2028\u2029]/g, (char) => escapes[char]);
}
```

In the source code above, values such as `\u003c` are six-character JSON escapes (backslash, `u`, four hex digits), not the literal `<` character. When `JSON.parse()` reads the JSON, it restores the original string value.

In production, prefer a helper provided and maintained by your framework or a dedicated serialization library. If you implement a helper yourself, test it with byte/string tests for `</script>`, upper/lower case variants, quotes, slashes, `&`, U+2028, and U+2029; do not treat the illustrative snippet as a reason to skip review.

### 4.2. Embedding into an `application/json` Data Block

The server builds an explicit DTO, serializes it using the script-element-safe helper, and places the output into a controlled raw slot in the template:

```ts
const bootstrapDto = {
  displayName: actor.displayName,
  featureFlags: allowedFeatureFlags(actor)
};

const bootstrapJson = serializeJsonForScript(bootstrapDto);
res.render("page", { bootstrapJson });
```

Template example (raw interpolation syntax depends on the template engine):

```html
<script id="page-data" type="application/json">
  {{{ bootstrapJson }}}
</script>
```

Raw interpolation must only be used for the output produced by `serializeJsonForScript()` after the DTO has been restricted. Do not pass user-submitted strings directly into a raw slot. If the template engine lacks a controlled raw slot, use the engine's official helper or choose a separate JSON endpoint.

The client reads the data block:

```js
const node = document.getElementById("page-data");
if (!node) throw new Error("Missing page data");

const pageData = JSON.parse(node.textContent ?? "");
renderPage(pageData);
```

Inside the data block, `JSON.parse()` restores characters represented as `\u003c`, `\u0026`, and similar escapes. The returned data is the original value; it must still be rendered as data and never passed directly into `innerHTML` or executed.

### 4.3. If Placing JSON Inside an Executable Script

Avoid generating JavaScript source by concatenating strings from input:

```ts
// Unsafe: data is concatenated directly into source code.
const script = `window.pageData = ${JSON.stringify(userData)};`;
```

`JSON.stringify()` here does not stop the HTML parser from recognizing `</script>` when the script string is embedded in HTML. Nor should you construct JavaScript string literals by manually replacing quotes or backslashes; JavaScript string escaping and HTML script parsing are two separate syntax layers.

If a legacy architecture forces embedding data inside an executable script, use a serializer explicitly designed for the JavaScript/HTML script context, back it with dedicated tests, and insert the result only in the intended data position. Do not reuse an HTML text encoder, URL encoder, or ordinary JSON serializer as if they were equivalent.

Typically, a JSON data block with safe JSON serialization or a separate JSON endpoint is easier to control and review than dynamically generating JavaScript source.

## 5. A JSON Serializer Is Not an Input Validator

A serializer transforms typed data into JSON; it does not decide whether that data is allowed to be sent to the browser. Before serializing, construct an allowlisted DTO:

```ts
const pageDto = {
  displayName: actor.displayName,
  locale: profile.locale,
  canEdit: policy.canEditProfile(actor, profile)
};

const json = serializeJsonForScript(pageDto);
```

Do not serialize entire ORM entities, session objects, or request objects directly. They may contain password hashes, access tokens, refresh tokens, private emails, internal permissions, payment details, or server-only fields. A schema change could also accidentally expose additional properties.

Check every field:

- Is it necessary to render the page?
- Is the current user authorized to view that field?
- Does the value contain secrets or personal data?
- Have the data type and size been bounded?
- Is any client-controlled field being used as a permission or identity?

JSON serialization also has type behaviors to keep in mind: `undefined` in objects is usually omitted; `undefined` in arrays serializes to `null`; `NaN` and `Infinity` become `null`; `BigInt` can cause `JSON.stringify()` to throw; `Date` is typically converted via `toJSON()`. Therefore, define explicitly typed DTOs and handle serialization errors rather than relying on coercion to shape the API contract.

## 6. Do Not Confuse Encoding Layers

| Technique | Purpose | Where to Use | Not a Substitute For |
| --- | --- | --- | --- |
| JSON serialization | Produce valid JSON text from typed data | JSON APIs, JSON data blocks | Script-safe escaping when embedding in HTML. |
| Script-safe JSON serialization | Keep JSON valid and avoid characters that can close a script element or create ambiguity in script context | JSON inside HTML script/data blocks | Validation, authorization, or output encoding for other sinks. |
| HTML encoding | Protect HTML text/attribute contexts | Text nodes, quoted attributes | JSON serialization or JavaScript string encoding. |
| URL component encoding | Protect a path/query component according to URL rules | Query parameters, path segments | Checking scheme/host or script-safe JSON. |
| Sanitization | Retain only permitted content structure | Allowlisted rich text HTML | JSON or script-context encoding. |
| Input validation | Verify type, schema, value range, and business rules | Request ingestion boundary | Output encoding or authorization. |

For example, if a URL is placed inside an HTML `href`, the URL API handles query components; then the template engine handles the HTML attribute. If JSON is placed inside a `script` data block, the JSON serializer produces JSON text and the script-safe serializer handles characters affecting HTML script parsing. Do not use a single `escape()` function for all cases.

## 7. Content Security Policy and Additional Defense Layers

Content Security Policy (CSP) can restrict which scripts are allowed to run. A strict policy, per-response randomly generated nonces, or static script hashes help reduce the likelihood of rogue scripts executing. However:

- CSP does not make JSON embedded in a script syntactically valid or safe to parse.
- A nonce does not stop the HTML parser from closing a script element prematurely; it only participates in deciding which scripts execute under the policy.
- Do not use CSP as an excuse to skip script-safe serialization or to place input into inline scripts.
- Avoid `unsafe-inline` whenever possible; use nonces/hashes according to the architecture and test the actual policy in browsers.
- Generate sufficiently random nonces per response, do not reuse them across responses, and do not let client input determine the nonce.

Prefer eliminating unnecessary inline data/scripts and using JSON endpoints and static scripts with an appropriate CSP. When bootstrap data in HTML is still required, maintain proper serializers and template boundaries as described in the sections above.

## 8. Common Mistakes

| Mistake | Why It Is Dangerous or Wrong | Remediation |
| --- | --- | --- |
| Using `JSON.stringify()` and inserting verbatim into `script` | A JSON string can contain `</script>`, causing the HTML parser to close the element early. | Use a script-safe JSON serializer or a separate JSON endpoint. |
| Thinking `type="application/json"` removes the risk | The HTML parser still processes the script element and recognizes the end tag. | Escape script-sensitive characters even inside JSON data blocks. |
| HTML-escaping the entire JSON | HTML entities are not decoded like text nodes inside script raw text; JSON can break. | Use a JSON serializer with script-safe escaping. |
| Escaping only quotes/backslashes | Does not prevent literal `</script>` from appearing. | Escape `<` as a JSON Unicode escape; use a dedicated helper. |
| Concatenating input into JavaScript source | Input can break syntax and produce executable code. | Separate data from code; use JSON/APIs or safe data blocks. |
| Using `innerHTML` to read/display JSON data | Content can be interpreted as markup. | Read `textContent`, parse JSON, and render with safe DOM APIs. |
| Serializing entire entities/sessions | Can expose tokens, internal permissions, or personal data. | Build a minimal allowlisted DTO. |
| Relying on CSP nonces instead of safe serialization | CSP does not change how the HTML parser reads `</script>`. | Combine CSP with context-appropriate serialization. |
| Not checking data types before serialization | `undefined`, `BigInt`, `NaN`, or `Date` can produce unexpected results. | Define DTOs and handle serialization errors explicitly. |

## 9. Testing Script-Safe JSON

Testing must verify both stages: whether the HTML parser preserves the data block intact, and whether the JSON parser restores the exact original values.

### 9.1. Test Dataset

| Value in DTO | Expected in HTML Source After Script-Safe Serialization | Result After `JSON.parse()` |
| --- | --- | --- |
| `Mai` | `Mai` | `Mai` |
| `</script>` | No literal `<` character; takes form `\u003c/script>` | `</script>` |
| `</ScRiPt>` | No literal `<` character | Restores the exact original string. |
| `<img src=x onerror=alert(1)>` | `<`/`>` represented with Unicode escapes | Restores the exact string; creates no element. |
| `A & B` | `&` can be represented as `\u0026` per policy | `A & B` |
| U+2028 and U+2029 | Represented as `\u2028` and `\u2029` | Restores the exact code points. |
| Quotes, backslashes, newlines | Properly escaped by JSON serializer | Restores the exact string. |

### 9.2. Round-Trip Testing

Unit tests for the helper should verify round-trip behavior:

```ts
const samples = [
  "</script>",
  "</ScRiPt><img src=x>",
  "A & B",
  'quotes: \\" and slash: /',
  "line 1\nline 2",
  "\u2028separator\u2029"
];

for (const sample of samples) {
  const encoded = serializeJsonForScript({ value: sample });
  if (encoded.includes("<")) throw new Error("Raw < must be escaped");
  const decoded = JSON.parse(encoded);
  if (decoded.value !== sample) throw new Error("Round-trip mismatch");
}
```

Integration tests should render real HTML and verify:

- The HTML parser still creates exactly one `script` data block element.
- Content does not terminate early when containing `</script>` in any upper/lower-case form.
- `JSON.parse` succeeds and restores the exact data.
- Data does not create unintended elements, event handlers, or executable scripts.
- The template engine does not additionally HTML-escape the JSON or raw-render a value that bypassed the helper.
- The DTO does not contain sensitive fields or properties outside the allowlist.

Browser tests should confirm `textContent`/DOM APIs display the data as plain text. Test CSP separately to verify policy enforcement; do not conflate CSP results with serialization testing.

## 10. Review Checklist

- [ ] Can a separate JSON endpoint be used instead of embedding data in HTML?
- [ ] If embedded, is JSON serialized using a helper built for the HTML script context rather than `JSON.stringify()` alone?
- [ ] Does the serializer prevent `</script>` sequences and handle script-sensitive characters according to the chosen policy?
- [ ] Does the rule apply to `script type="application/json"` data blocks as well?
- [ ] Does the template raw slot receive only output from the safe serializer, never raw client input?
- [ ] Is the JSON data block free from HTML-escaping that would corrupt JSON raw text?
- [ ] Does the client read `textContent`, call `JSON.parse()`, and render using safe APIs?
- [ ] Is input kept out of JavaScript source concatenation, inline event handlers, and `innerHTML`?
- [ ] Does the DTO include only necessary fields, with permissions checked and no secrets leaked?
- [ ] Is there an explicit policy for special data types and serialization errors (`BigInt`, `undefined`, `NaN`, `Date`)?
- [ ] Is CSP configured as a defense-in-depth layer rather than a replacement for the serializer?
- [ ] Are there unit, integration, and browser tests for `</script>`, case variants, HTML-like input, Unicode separators, and round-trip integrity?

## Conclusion

A JSON serializer produces valid JSON data but does not by itself make JSON safe when embedded into an HTML `script` context. The HTML parser still recognizes closing `</script>` tags even inside a JSON string or a `script type="application/json"` element. Prefer a dedicated JSON endpoint; if embedding is required, use a script-safe JSON serializer to escape characters like `<` into Unicode escapes, place the output in the proper data slot, and read it with `textContent` and `JSON.parse()`. Combining DTO allowlists, validation, authorization, safe DOM APIs, and CSP prevents page initialization data from becoming an XSS or information-disclosure vector.
