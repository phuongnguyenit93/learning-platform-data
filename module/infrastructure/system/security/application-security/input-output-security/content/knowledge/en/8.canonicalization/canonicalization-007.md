# Validate After Canonicalization but Encode for the Final Context

Untrusted data can have multiple representations carrying the same meaning. A path may contain percent-encoded separators; a Unicode string may use different character composition forms; a URL may contain queries, fragments, and schemes; a filename may contain encoded dots or separators. If an application validates one representation and then uses a different representation after decoding or normalization, validation can be bypassed.

The safe principle is to **canonicalize into the form the application will actually use, validate that exact canonical form, and then encode the data for the final context at the point of output**. Canonicalization ensures layers interpret a value consistently; validation decides whether the value is permitted by policy; output encoding keeps data strictly as data when consumed by the target parser. These three actions serve different purposes and cannot substitute for one another.

Within `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, this lesson belongs to the **Canonicalization** chapter and focuses on the processing order for untrusted data from ingestion to output. It helps mitigate path traversal, injection, XSS, validation bypasses caused by inconsistent decoding, and bugs from reusing a value across multiple contexts such as HTML, JavaScript, URLs, JSON, shells, or logs.

## 1. Three Operations, Three Different Questions

| Operation | Question | Purpose | Example |
|---|---|---|---|
| Canonicalization | Do these representations have the same meaning? | Convert a value into a canonical form per defined rules. | Decode a URL component once, normalize Unicode, resolve a file path. |
| Input validation | Is the canonical value permitted in business logic? | Accept or reject by type, domain, structure, allowlist, and policy. | Accept only filenames inside a permitted directory; allow only the HTTPS scheme. |
| Output encoding | How does the final parser treat the value strictly as data? | Encode characters per sink syntax immediately before output. | HTML-encode text; encode query parameters; use a JSON serializer. |

For example, `%2e%2e%2f` can represent `../private` after percent-decoding. If validation only looks for `../` in the raw string, the payload can slip through. Canonicalization decodes it into the form the application will use; validation checks whether the normalized path resides within the permitted area. When the name or path is displayed on an HTML page, the application must still encode it for the HTML context.

Similarly, a string shaped like a script tag may be valid as a display name or note. Business validation may allow that string if length and content are appropriate. When rendering inside an HTML text node, use `textContent` or an appropriate HTML encoder so it renders as plain text. There is no need to delete strings merely because they contain special characters if business logic allows them; maintaining the boundary between data and code belongs to output handling.

## 2. Safe Processing Order

A typical processing flow:

~~~mermaid
flowchart TD
    A["Raw data from untrusted source"] --> B["Enforce byte limits and parse protocol"]
    B --> C["Canonicalization per defined rules"]
    C --> D{"Is canonical representation valid?"}
    D -- "No" --> R["Reject"]
    D -- "Yes" --> E["Validate type, domain, and policy"]
    E --> F{"Permitted?"}
    F -- "No" --> R
    F -- "Yes" --> G["Business processing with canonical value"]
    G --> H{"Select final sink"}
    H --> I["Context-appropriate encoder / safe API"]
    I --> J["HTML, URL, JSON, shell, log..."]
~~~

The order must be understood accurately:

1. **Bound and parse input:** enforce size limits, pick the format-appropriate parser, and reject invalid syntax. These are necessary structural checks before a value exists to canonicalize.
2. **Canonicalize:** apply the exact decoding, Unicode, path, hostname, unit, or representation rules the application will use. Never normalize all data types with a single generic method.
3. **Validate after canonicalization:** check the canonical value against allowlists, value domains, authorization, and business rules. Verify security properties on the exact form that the consuming layer will see.
4. **Process and store canonical data:** retain business values in their defined canonical form; never pre-store HTML-encoded or URL-encoded values for reuse everywhere.
5. **Encode at the point of output:** identify the actual sink and use the API or encoder specific to that context. If the same data reaches multiple sinks, each output requires its own handling.

Not all validation must wait until after canonicalization. For instance, you must enforce byte limits and reject malformed JSON before parsing; field types or element counts can be checked at the parse/schema step. The critical rule is that checks depending on a value's semantics must run on the canonical representation, after any decoding or transformation affecting that semantics.

## 3. Canonicalization Must Be Consistent and Bounded

### 3.1. Define the Canonical Form Precisely

Each data type needs its own canonicalization rules. Examples:

- **URL:** parse into scheme, host, port, path, query, and fragment; encode or decode components individually per URL standards.
- **Unicode:** select the appropriate normalization form, such as NFC for identifier fields when business logic requires Unicode equivalence matching.
- **Paths:** normalize separators, resolve `.` and `..`, and determine the absolute path relative to the expected root directory.
- **Usernames or business keys:** specify explicitly whether case sensitivity, whitespace, Unicode diacritics, or equivalent characters are distinguished.
- **Numbers and timestamps:** parse using invariant formats, published units, and explicit timezones; never guess locales.

Do not apply a generic transformation such as `lowercase`, `trim`, URL-decoding, or Unicode normalization to every field. Some data is case-sensitive; some identifiers treat two Unicode forms as equivalent; some values must preserve exact bytes because they are digitally signed or used as checksums. Canonicalization must be driven by field semantics and communication contracts.

### 3.2. Avoid Repeated Decoding

Repeated decoding is a common source of validation bypasses. Example:

1. Raw data contains `%252e%252e%252f`.
2. The first layer decodes it to `%2e%2e%2f`.
3. A downstream layer decodes it again to `../`.
4. The inspection layer and consumption layer see two different values.

Applications should assign one layer to decode each encoding layer, track decoded values explicitly, and never re-decode downstream. If a protocol legitimately has multiple encoding layers, process them according to protocol structure and reject off-contract forms. Never decode in a loop until the string stops changing.

### 3.3. Re-Check After Any Meaning-Altering Transformation

If the application continues transforming data after initial validation, re-check all affected properties. For example, if a URL is decoded, a relative path is resolved, or a hostname is canonicalized after inspection, re-evaluate policy on the final result. Ideally, complete canonicalization before business validation and pass that exact canonical value to subsequent operations.

### 3.4. Do Not Use Encoders to Canonicalize

URL encoding, HTML encoding, and JavaScript escaping are not canonicalization. They change representation to protect an output context. Using HTML encoding to "sanitize" data before storage persists a sink-dependent representation and easily causes double encoding or corrupted display. Likewise, URL-encoding an entire path before checking it can obscure delimiters that policy needs to evaluate.

## 4. Validating on the Canonical Value

After canonicalization, validation must answer concrete questions:

- Does the value match the type and format accepted by the use case?
- Does the value fall within the permitted domain, including length and resource limits?
- Does the value belong to an allowlist of schemes, hosts, field names, file types, or enums?
- Does the path or identifier fall within the resource scope the actor is authorized to access?
- Does the value satisfy business rules and current state?
- Does canonicalization collapse two distinct identifiers into one or introduce ambiguity?

Validation is more than looking for dangerous characters. A URL without special characters can still use a disallowed scheme; a path without `../` can still escape a root directory via symlinks; an HTML-encoded string can still be an unsafe redirect URL. Check semantics, authorization, and value domains.

### 4.1. Example: Validating a URL After Parsing

Do not validate URLs with naive string comparisons. Use a URL parser to split components, then allowlist scheme and host:

~~~js
function validateExternalLink(rawValue) {
  const url = new URL(rawValue);
  const allowedHosts = new Set(["docs.example.com", "support.example.com"]);

  if (url.protocol !== "https:") {
    throw new Error("Only HTTPS is allowed");
  }
  if (!allowedHosts.has(url.hostname)) {
    throw new Error("Host is not allowed");
  }
  if (url.username !== "" || url.password !== "") {
    throw new Error("Credentials in URL are not allowed");
  }

  return url;
}
~~~

This example assumes only absolute URLs from a fixed host allowlist are accepted. If relative URLs are permitted by business logic, define the base URL and target origin before checking. Account for ports, IDNs, trailing dots on hostnames, and host rules applied by the URL parser. Never use `startsWith("https://trusted.example")`, because strings like `https://trusted.example.attacker.invalid` pass wrongly.

### 4.2. Example: File Path After Canonicalization

For user-supplied filenames, never concatenate them directly onto filesystem paths. Define a trusted root directory, normalize/resolve the path, and verify the result resides within that directory. Node.js example illustrating a lexical path check:

~~~js
import path from "node:path";

function resolveUploadTarget(uploadRoot, suppliedName) {
  if (typeof suppliedName !== "string" || suppliedName.length === 0) {
    throw new Error("Invalid filename");
  }

  const root = path.resolve(uploadRoot);
  const target = path.resolve(root, suppliedName);
  const relative = path.relative(root, target);

  if (
    relative === "" ||
    relative === ".." ||
    relative.startsWith(".." + path.sep) ||
    path.isAbsolute(relative)
  ) {
    throw new Error("Path lies outside storage area");
  }

  return target;
}
~~~

This demonstrates checking a path after resolution and does not eliminate every filesystem risk. If an attacker can create symlinks inside the storage area or modify the filesystem between check and open, lexical path checks are insufficient. Secure designs should use server-generated storage names, directories where users cannot create symlinks, least-privilege filesystem permissions, and safe file-opening APIs; when real-path guarantees are needed, check the real path after resolving symlinks and prevent TOCTOU between check and use.

## 5. Encoding for the Final Context

Once a value has been canonicalized and validated, the application must identify where the data will be interpreted. The encoder must match the final sink. There is no "escaped state that is safe everywhere."

| Final Context | Handling | Key Reminders |
|---|---|---|
| HTML text node | Use `textContent` or template auto-escaping. | Data is rendered strictly as text. |
| HTML attribute | Use template auto-escaping or proper DOM attribute APIs. | Attribute names must be fixed; separately check semantics of `href`, `src`. |
| JavaScript | Avoid interpolating data into scripts; pass via JSON/APIs or safe data mechanisms. | Inline scripts can create nested HTML and JavaScript contexts. |
| URL query/path component | Use URL APIs and encode each component. | Encoding does not tell you whether scheme/host is permitted. |
| JSON response | Use a standard JSON serializer. | JSON serialization is neither HTML encoding nor authorization. |
| CSS | Avoid concatenating data into CSS; set properties via APIs and value allowlists. | CSS has its own syntax and URL handling. |
| SQL | Use prepared statements/parameterized queries. | Never use HTML or URL encoding to prevent SQL injection. |
| Shell | Invoke a fixed executable with a separate argument list, shell disabled. | Command-string escaping is not a universal solution across shells. |
| Logs | Use a structured logger, handle control characters, and mask sensitive data. | Log viewers must also encode when displaying HTML. |

### 5.1. HTML Text and Attributes

For text content, prefer DOM APIs:

~~~js
const label = document.createElement("span");
label.textContent = canonicalDisplayName;
container.append(label);
~~~

`textContent` keeps the string as text. Avoid concatenating untrusted data into `innerHTML`. When using a template engine, rely on auto-escaping and emit raw HTML only when rich-text content has been processed by an appropriate sanitizer.

For attributes, attribute names must be controlled by the application. Never place untrusted data into `onclick`, `onerror`, `style`, or inline event handlers. If the attribute is `href` or `src`, validate the URL against an allowlist first; HTML attribute encoding only protects attribute syntax and does not make a dangerous scheme safe.

### 5.2. JavaScript and JSON Embedded in HTML

Never concatenate user strings into inline JavaScript. Script contexts involve nested parsing: the HTML parser identifies the `script` element, and then the JavaScript parser processes its content. A string can close the `script` tag before JavaScript ever parses it. Prefer fetching data via JSON endpoints and assigning into the DOM with safe APIs.

If data must be embedded into HTML, use a serialization mechanism designed specifically for that embedding position, handling characters capable of terminating or breaking the `script` element. Plain `JSON.stringify` alone should not be treated as a safe encoder for all HTML contexts. Standard JSON responses should be serialized by the framework and sent with the exact content type; clients must still handle data per context upon rendering.

### 5.3. URLs in HTML

When a URL appears in `href`, two layers must be handled:

1. Parse and validate the URL against scheme, host, port, and path policies.
2. Place the constructed URL into the HTML attribute via DOM APIs or template auto-escaping.

If user data goes into a query parameter, encode the value as a query component using `URLSearchParams` or an equivalent URL API. Never encode the entire URL as a single string because structural delimiters would also be altered.

~~~js
const searchUrl = new URL("/search", window.location.origin);
searchUrl.searchParams.set("q", canonicalSearchTerm);

const link = document.createElement("a");
link.href = searchUrl.href;
link.textContent = "Search results";
container.append(link);
~~~

In this example, the URL is built from the current origin and the query parameter is encoded individually. If the destination URL comes from external input, URL validation must still be applied prior to use.

## 6. Nested Contexts: Process Each Layer in the Right Order

A value can traverse multiple parsers. For example, a URL placed in an HTML `href` must be valid under URL policy while the attribute value must be HTML-encoded. A JSON document embedded in HTML must be valid JSON and safe within the surrounding HTML context.

Principles:

- Identify all syntax layers the data will traverse.
- Use the proper API for the inner layer, such as a URL builder or JSON serializer.
- Insert the result into the outer layer using a context-appropriate API or encoder, such as a DOM API or template auto-escaping.
- Never reuse a string encoded for one context in a different context.

Example of a URL rendered inside an attribute:

1. Parse the URL and check scheme/host.
2. Build the URL with the URL API; encode query/path components per their respective rules.
3. Assign `link.href = url.href` or render in the attribute using template auto-escaping.

Never HTML-encode a URL and then pass that string into a URL parser; never URL-encode an HTML snippet; never JavaScript-escape and assume the string is safe in HTML. Order depends on actual structure, yet each layer must use its proper handler.

## 7. In What Form Should Canonical Data Be Stored?

Generally, store business data in its parsed, validated canonical form—not pre-output-encoded. Examples:

- Store display names as canonical Unicode strings per field policy.
- Store URLs in parsed/normalized form if business logic needs a canonical URL, paired with destination policies.
- Store monetary amounts as decimals or minor units with an explicit currency.
- Store rich-text content per a sanitized model, tracking sanitizer version/policy if needed.

When data is read for rendering, encode for the context at the point of output. The same name might appear in HTML text, JSON APIs, HTML emails, and logs; each sink requires its own handling. Storing HTML-encoded data once and using it everywhere causes double encoding in one sink and XSS in another.

An exception may occur when a system must store an original copy for auditing or digital signatures. In that case, clearly distinguish raw representation, canonical value, and rendered output; restrict access to the raw copy, document its purpose, and never use raw values for security decisions without proper processing.

## 8. Common Design Mistakes

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Validate first, decode later | The consumption layer sees a different value than the check layer. | Canonicalize before semantic checks; never decode twice. |
| Decode in a loop until stable | Attackers can hide delimiters behind multiple encoding layers. | Assign decode layer counts and owning parsers; reject off-contract forms. |
| Use HTML encoding as a generic sanitizer | Only fits specific HTML positions; fails for URLs, JavaScript, shells, or business logic. | Use sanitizers for structured HTML content; dedicated encoders per sink. |
| Store HTML-encoded data | Causes double encoding and breaks other contexts. | Store canonical business values; encode at point of output. |
| URL-encode the entire URL | Alters delimiters and URL structure. | Encode each component with URL APIs. |
| Check HTTPS only via string prefix | Can miss hostnames, ports, or ambiguous URLs. | Parse URLs and allowlist required components. |
| Check paths only by searching for `../` | Misses encoding, alternate separators, or symlinks. | Resolve paths and verify containment under filesystem policies. |
| Assume validated data is safe for all sinks | Validation does not protect output-context syntax. | Encode for the final context at every output point. |
| Use a single generic escape function everywhere | Different parsers have different syntax rules. | Select specialized APIs for HTML, URLs, JSON, SQL, shells, and logs. |

## 9. Testing Canonicalization and Output Encoding

Tests must verify both the canonical value used in business logic and how the final sink interprets it. A test that merely checks whether a validate function returns `true` is insufficient.

| Area | Test Data | Expected Result |
|---|---|---|
| Percent-encoding | Separators encoded once and twice. | Decoded strictly per contract; no unintended downstream re-decoding. |
| Unicode | Composed/decomposed characters, confusables, and special whitespace. | Compared per normalization policy; distinct identifiers are not merged improperly. |
| Paths | `.` / `..`, encoded separators, absolute paths, symlinks. | Final path remains inside permitted area; no TOCTOU by design. |
| URLs | Unusual schemes, lookalike hosts, userinfo, ports, and redirects. | URLs rejected if outside allowlist. |
| HTML | Quotes, `<`, `>`, `&`, markup-like strings, or event handlers. | Rendered as literal data; no executable nodes or attributes created. |
| JavaScript | Quotes, newlines, and strings capable of closing `script` tags. | Data does not alter script/document structure. |
| JSON | Backslashes, quotes, control characters, and Unicode. | Serializer emits valid JSON; client receives the exact value. |
| Multiple sinks | Same value rendered in HTML, JSON, URLs, and logs. | Each sink applies its own handling; no double encoding or injection. |
| Round trip | Canonicalize, store, read, and re-render. | Business value is not altered outside policy; output remains safe. |

Run integration tests against the actual framework/template engine and parser. For URLs and filesystems, test the behavior of the deployed runtime, reverse proxy, operating system, and storage layer. When upgrading parser, sanitizer, or encoder libraries, re-run relevant regression suites.

## 10. Review Checklist

1. Are raw formats, parsers, and byte limits defined before canonicalization?
2. Are canonicalization rules specific to each field type and consistent across layers?
3. Is there any repeated decoding, or one layer checking raw values while another consumes decoded values?
4. Do semantic validations run on the exact canonical value the application actually uses?
5. Do URLs, paths, Unicode, numbers, and timestamps have appropriate allowlists/value domains?
6. Is business data kept in canonical form rather than output-encoded form?
7. Have the final sink and all nested context layers been identified?
8. Is the encoder or API appropriate for HTML text, attributes, JavaScript, URLs, JSON, CSS, SQL, shells, and logs?
9. Are appropriate DOM APIs, template auto-escaping, URL builders, JSON serializers, parameterized queries, or argument arrays used?
10. Do tests verify canonical values, validation results, output rendering, and intermediate layers?

Canonicalize according to proper semantics before validating, use that exact canonical value for business decisions, and encode close to the output point for the actual context. This separation prevents one layer from checking one representation while another consumes a different representation, and keeps data safely reusable regardless of where it will later be displayed or executed.
