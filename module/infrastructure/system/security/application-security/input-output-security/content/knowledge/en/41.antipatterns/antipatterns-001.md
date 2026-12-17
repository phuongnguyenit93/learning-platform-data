# Using a Single Generic Regex Filter to Prevent All Injections

## Goal and Scope

A generic regex filter is typically written to strip out strings considered dangerous, such as quotes, angle brackets, semicolons, script keywords, or certain special characters. The application then applies this filter to every input before storing or processing it. This approach looks simple but fails to establish a reliable security boundary: injection depends on the target language, parser, and the exact position where data enters. A string that is safe when displayed as plain text can be dangerous when concatenated into SQL, HTML, JavaScript, a URL, a shell command, or a log record.

Regex has a useful role in checking the grammar of a field with a narrow format, such as a postal code, slug, or identifier. However, a general-purpose regular expression cannot replace parameterized queries, contextual output encoding, HTML sanitization, URL parsing, shell argument separation, or structured logging. The same character may be valid in one piece of data yet dangerous in another context; stripping it out can corrupt valid data while still leaving injection paths open.

This lesson belongs to the **Anti-pattern** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain covers controlling untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. The lesson focuses on recognizing the anti-pattern of using a single generic regex filter, understanding why it fails, and replacing it with proper controls at each boundary.

Core principles:

- Identify the parser/sink and grammar before choosing a defense mechanism.
- Validate input against a schema and business rules; do not try to turn every input into a single "clean" string.
- Keep data separate from code: bind SQL parameters, pass shell arguments separately, and serialize JSON with a library.
- Encode output for the exact context and at the point where the output is generated.
- Only sanitize when the product genuinely allows a sub-language such as rich HTML; use a dedicated parser and allowlist.
- Canonicalize according to the field's rules before comparing/validating, avoiding inconsistent multi-pass decoding or normalization.
- Use regex for simple grammars with length limits and avoid ReDoS-prone patterns; do not use regex as a parser for HTML/SQL/shell.

## 1. Anti-pattern: One Filter for Every Type of Data

A common implementation is creating a function like `sanitizeInput()` and calling it in every controller:

```java
String safe = input
        .replaceAll("[<>\\\"'`;]", "")
        .replaceAll("(?i)script", "")
        .replaceAll("(?i)union|select|drop", "");
```

Or using a large denylist regex to match keywords, special characters, or payload-like strings. The application then treats the result as safe everywhere.

This approach is flawed in several ways:

1. **No context awareness**: the regex does not know whether the value will go into HTML text, an HTML attribute, a JavaScript string, a URL component, a SQL value, a shell argument, or a log field.
2. **Incomplete denylist**: target languages have many representations, escapes, syntax forms, and parser behaviors; a list of forbidden characters cannot cover every interpretation.
3. **False positives**: valid characters in personal names, addresses, natural language text, product codes, or rich text content may be stripped.
4. **Data mutation**: the post-filter string is no longer the value the user submitted; data may be distorted, cause identifier collisions, or break signatures.
5. **False sense of security**: developers may skip encoding/parameterization at the sink because they assume the input has already been cleaned.
6. **Does not handle parser differentials**: proxies, frameworks, browsers, databases, and libraries may canonicalize or parse differently.
7. **Hard to test and maintain**: changing the regex to fix one bug can open a vulnerability in another context or break unrelated features.

### 1.1. Example of a Filter Breaking Data

Suppose a filter strips single quotes and double quotes from every input. It can break:

- Personal names, place names, or multilingual text containing valid apostrophes or quotes.
- Quoted text or user-generated articles.
- CSV/JSON values that must be preserved verbatim for import/export.
- Passwords or passphrases where quote characters are a valid part.
- Valid filenames that need to be displayed, even when the filename is not used as a filesystem path.

Meanwhile, stripping quotes does not prevent SQL injection in every position, does not prevent XSS via URLs/event handlers, does not protect shell arguments, and does not protect headers. The filter both corrupts data and creates a false sense of security.

### 1.2. Example of Bypass by Design

Suppose a regex only removes the keyword `script`. That does not prove HTML is safe because XSS does not rely on a single element or a single execution path. An HTML parser interprets elements, attributes, URLs, namespaces, entities, and malformed structures according to its own rules. Similarly, SQL injection does not depend solely on the `SELECT` keyword; shell injection does not depend solely on a semicolon; log injection does not depend solely on a literal newline.

There is no point looking for a more complex regex. The problem lies in the assumption that a character pattern can describe the full grammar and every interpretation across multiple distinct languages.

## 2. Injection Depends on Context

Injection occurs when data is interpreted as syntax or code by the target parser. To choose the right control, you must answer:

- Which parser will the data enter?
- Where in the grammar is it placed?
- Does the parser support escaping, parameter binding, or a dedicated typed API?
- Are there any decoding, normalization, template expansion, or redirect steps before the parser processes it?
- Will the output be rendered or written further into another sink?

| Sink/context | Typical risk | Primary control |
| --- | --- | --- |
| SQL value | Input alters predicate or statement | Prepared statements / parameter binding. |
| SQL identifier/structure | Input selects table, column, operator, or fragment | Allowlist mapped to fixed structures; do not bind identifiers. |
| HTML text/attribute | Input is parsed into markup/attribute | Template auto-escaping or proper HTML-context encoder. |
| Rich HTML | Users are allowed to author a subset of markup | Parser-based and allowlist-based HTML sanitizer. |
| JavaScript | Input becomes source code or a string inside a script | Avoid code generation; use a data channel / safe JSON serialization for script context. |
| URL | Input alters scheme, host, path, or query component | URL parser, scheme/origin allowlist, and per-component encoding. |
| Shell/process | Input alters command or option/argument | API passing executable and arguments separately; option/argument allowlist. |
| Log | Input creates forged records/lines/fields or inflates events | Structured logging, serializer, field limits, and control-character handling. |
| HTTP header | Input alters header value or response structure | Header API, grammar validation, and reject CR/LF. |
| XML | Input affects structure, entities, or external resources | Secure XML parser, disable DTD/external entities when unneeded, schema validation. |

No single replace/escape operation fits every row in the table. A string encoded for HTML cannot be used as a SQL parameter; a SQL parameter cannot be used as a URL; a percent-encoded URL component is not HTML-safe.

## 3. Distinguishing Validation, Canonicalization, Sanitization, and Output Encoding

These four concepts are often lumped together as "sanitize input", leading to hard-to-review code and controls placed at the wrong layer.

| Control | Question answered | Example | Does not replace |
| --- | --- | --- | --- |
| Input validation | Does the value match the type, grammar, range, and business rules? | `pageSize` is an integer from 1 to 100. | Output encoding or SQL binding. |
| Canonicalization | Are there multiple representations for the same value, and what is the canonical form? | Parse URL, normalize identifier per contract before comparison. | Validation or sanitizer. |
| Sanitization | Does the product allow a subset of a language/markup? | Keep `p`, `strong`, `a` per HTML allowlist and strip dangerous attributes. | Output-context encoding. |
| Output encoding | How do we ensure the target parser treats the data as data rather than syntax? | HTML text encoder or URL component encoder. | Authorization, validation, or parameter binding. |

### 3.1. Input Validation

Validation should describe valid fields rather than trying to strip everything that looks dangerous. For example, `quantity` must be a positive integer within range; `countryCode` must belong to the supported code set; `displayName` must have a reasonable length and contain no control characters disallowed by the product.

Example:

```java
int parsePageSize(String raw) {
    if (raw == null || !raw.matches("[1-9][0-9]{0,2}")) {
        throw new ValidationException("invalid_page_size");
    }

    int value = Integer.parseInt(raw);
    if (value > 100) {
        throw new ValidationException("page_size_out_of_range");
    }
    return value;
}
```

Here, the regex checks the narrow grammar of a decimal integer query field. It is not a general injection filter. You must enforce a length limit before running regex, check range after parsing, and handle overflow.

### 3.2. Canonicalization

Canonicalization converts an input into a standard representation according to the field's semantics. For example, a URL needs to be parsed into scheme/host/path/query; an email may have specific normalization rules; a Unicode identifier may have a product-defined normalization form.

Only canonicalize when there is a clear contract. Do not URL-decode multiple times, do not trim passwords, do not lowercase every identifier, and do not normalize opaque tokens if integrity depends on exact bytes.

Typical order:

1. Parse with a parser appropriate for the format.
2. Canonicalize according to defined rules.
3. Validate grammar/range/policy on the canonical form.
4. Use that exact validated value in subsequent steps.

### 3.3. Sanitization

Sanitization is appropriate when the product intentionally accepts a sub-language. For instance, an editor allows rich HTML while keeping only a safe set of elements, attributes, and protocols. You must use a maintained HTML parser and sanitizer with a feature-specific allowlist.

Do not use regex to remove tags or attributes. HTML has entities, comments, nesting, malformed markup, SVG/MathML, and parser recovery; regex cannot model how a browser constructs the DOM. Sanitized HTML should also only be considered suitable for a specific HTML sink/policy, not safe data for JavaScript, CSS, SQL, or shell.

### 3.4. Output Encoding

Output encoding is applied at the point where data enters the sink, based on the actual context. If the same display name is used in HTML, JSON, a URL, and a log, each output needs its own serialization/encoding. Do not store an HTML-escaped copy and reuse it everywhere.

Example:

```js
// HTML text: data is created as a text node.
element.textContent = displayName;

// JSON: use a serializer.
const body = JSON.stringify({ displayName });
```

Do not replace `textContent` with `innerHTML` just to preserve special characters. If rich HTML is genuinely required, sanitize it according to policy and render it in a sink designed for HTML.

## 4. SQL Injection: Use Parameter Binding, Not Regex

A SQL parser understands many literals, identifiers, comments, operators, and dialect-dependent syntax. A regex that removes words like `OR`, `UNION`, quotes, or hyphens cannot prove a query is safe. It can also block valid words that appear as part of a name or content.

Unsafe:

```java
String filtered = input.replaceAll("(?i)union|select|drop|--|'", "");
String sql = "SELECT id FROM users WHERE email = '" + filtered + "'";
```

Safer:

```java
String sql = "SELECT id FROM users WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, emailFromRequest);
    try (ResultSet result = statement.executeQuery()) {
        // Process results.
    }
}
```

Parameter binding keeps values separate from SQL syntax. You still need to validate the email against the contract and enforce authorization/tenant scope.

### 4.1. Dynamic Identifiers Are Not Parameters

SQL placeholders only represent values, not table names, column names, operators, or `ASC`/`DESC`. If dynamic sorting is needed, map the client's choice to a fixed set of literals:

```java
String column = switch (requestedSort) {
    case "created" -> "created_at";
    case "email" -> "email";
    default -> throw new ValidationException("invalid_sort");
};

String direction = descending ? "DESC" : "ASC";
String sql = "SELECT id, email FROM users ORDER BY " + column + " " + direction;
```

Every value concatenated into the query comes from a server-defined allowlist. Do not use a raw identifier after merely stripping punctuation or checking with a generic regex.

## 5. XSS/HTML Injection: Encode for the Specific HTML Context

HTML has multiple contexts: text nodes, quoted attributes, URL-valued attributes, script elements, style elements, and other namespaces. Replacing `<` or removing the keyword `script` cannot protect every context.

### 5.1. HTML Text and Attributes

For text nodes, use a template engine with auto-escaping or DOM `textContent`. For attributes, use a context-aware template engine and place the value inside a quoted attribute. Do not concatenate input into HTML source.

```html
<p>{{ displayName }}</p>
<input value="{{ displayName }}">
```

This template snippet is only safe if the engine actually HTML-escapes according to context and does not use raw/unescaped interpolation. For JavaScript DOM manipulation, prefer:

```js
const node = document.createElement("p");
node.textContent = displayName;
container.append(node);
```

### 5.2. Rich HTML

If a feature requires users to format content, plain text validation will break functionality. Use a dedicated sanitizer with an allowlist of elements, attributes, and URL schemes. For example, a policy might allow paragraphs, headings, emphasis, lists, and links while disallowing scripts, event handlers, embedded objects, or inappropriate URL schemes.

The sanitizer must run on the server before content is published; previews and exports also need an appropriate policy. Do not treat a client-side sanitizer as a security boundary.

### 5.3. Do Not Embed Data into Scripts via String Replacement

Do not build JavaScript source by replacing quotes or stripping `<`:

```html
<script>
  const name = 'USER_VALUE';
</script>
```

Instead, use a JSON endpoint or a serializer designed for script context. Best of all, keep data and code in separate resources. Plain JSON serialization does not automatically protect you if the JSON is embedded into an HTML script context without following that context's safety rules.

## 6. URLs: Parse and Encode Per Component

A URL has a scheme, authority/host, port, path, query, and fragment. A regex searching for `javascript:` or removing colons is insufficient to determine whether a URL is allowed. Browsers, proxies, and URL libraries may parse ambiguous forms differently.

Design:

- Parse with a standard URL parser.
- Allowlist the scheme, typically `https`/`http` or relative URLs as required.
- Check host/origin if redirects or fetches are only permitted to a specific set of targets.
- Encode each path/query component with the appropriate API; do not encode the entire URL as a single string.
- Do not decode repeatedly or validate before decoding and use after decoding.
- Avoid putting tokens/secrets in URLs whenever possible.

Example:

```js
const target = new URL(userProvidedUrl, "https://app.example/");
if (target.protocol !== "https:" || target.origin !== "https://app.example") {
  throw new Error("redirect_target_not_allowed");
}

response.setHeader("Location", target.pathname + target.search);
```

This example illustrates a policy that only permits the application's own origin. In practice, decisions on whether to allow relative URLs, specific ports, fragments, or specific queries must be explicitly defined. Use the header API rather than concatenating raw input into `Location`.

## 7. Command Injection: Pass Arguments Separately

A shell has its own grammar for quoting, expansion, substitution, redirection, and control operators. A regex removing `;`, `&`, `|`, `$`, or backticks cannot cover every shell and every platform. Some characters are valid data for filenames or search terms; escaping rules depend on the shell.

Prefer APIs that execute the binary directly and pass each argument separately instead of invoking a shell to parse a command string:

```java
ProcessBuilder builder = new ProcessBuilder(
        "/usr/bin/grep",
        "--fixed-strings",
        "--",
        validatedSearchTerm,
        validatedFilePath
);
Process process = builder.start();
```

`ProcessBuilder` passes the executable and argument vector separately; `--` helps some programs end option parsing before operands, though not every executable supports it identically. You still need to validate paths, file permissions, and output/time limits, and never let users pick arbitrary executables.

If shell syntax is genuinely needed, do not concatenate strings from input. Use fixed commands, an argument API, or a heavily restricted parser/DSL; evaluate specifically for the target OS/shell and run with least privilege.

## 8. Logs and HTTP Headers: Sink-Specific Serializers

### 8.1. Logs

Do not strip newlines with a regex and concatenate input into a log line. Prefer structured logging:

```ts
logger.warn({
  event: "login_failed",
  requestId: validatedRequestId,
  accountRef: opaqueAccountReference,
  reason: "invalid_credentials"
}, "Login attempt rejected");
```

The logger must serialize fields in the proper format, enforce byte/field count limits, redact secrets, and handle control characters according to policy. Do not serialize entire request or exception objects.

### 8.2. HTTP Response Headers

Do not put input into header names or concatenate raw strings into `Location`, `Content-Disposition`, or `Set-Cookie`. Use the framework's header/cookie API, validate grammar, and reject forbidden CR/LF/control characters. Filenames must be built according to `Content-Disposition` rules; redirect targets must be parsed and allowlisted separately.

Frameworks may reject CR/LF, but test the response after serialization and through proxies. Do not rely on a controller-level newline-filtering regex.

## 9. Inconsistent Canonicalization Creates Bypasses

A common bug is filtering one representation while using another:

```text
Raw input
   │
   ├── Filter checks form A
   │
   ▼
Decode/normalize in middleware
   │
   ▼
Parser or sink uses form B
```

If the filter does not account for middleware percent-decoding, Unicode normalization, or duplicate parameter parsing, the check and the usage can become misaligned. The same happens when a proxy and backend pick different first/last parameter values.

Rules:

- Identify the exact order of parsers and canonicalization in the stack.
- Decode only the number of times and at the locations specified by the protocol.
- Validate after canonicalization on the exact representation that business logic uses.
- Reject ambiguous representations if different layers could interpret them differently.
- Do not re-parse the same data with another parser that has incompatible semantics.
- Use the same canonical/validated value throughout; do not fall back to raw input in a later layer.

Canonicalization does not mean decoding everything multiple times. Over-decoding can turn data that was originally a literal into syntax at a later step.

## 10. Where Is Regex Still Useful?

Regex is well-suited for checking small, well-defined, bounded grammars. Examples:

- Internal codes consisting only of uppercase letters and digits of a fixed length.
- Slugs consisting only of lowercase letters, digits, and hyphens.
- Query parameters that are unsigned decimal integers.
- Enum fields that must belong to a small set of literals.

Example:

```java
private static final Pattern ORDER_REFERENCE =
        Pattern.compile("^[A-Z0-9]{8,20}$");

boolean validOrderReference(String value) {
    return value != null
            && value.length() <= 20
            && ORDER_REFERENCE.matcher(value).matches();
}
```

This regex only confirms the grammar of a reference code. It does not prove the code belongs to the current user; authorization must still be checked separately.

### 10.1. Using Regex Safely

- Anchor the entire string when validating identifiers (`^...$` or the appropriate full-match API).
- Cap input length before running the regex.
- Avoid nested quantifiers and backtracking patterns prone to Regular Expression Denial of Service (ReDoS).
- Use a regex engine with timeouts or linear-time behavior where appropriate.
- Test valid inputs, invalid inputs, length boundaries, and Unicode.
- Keep regex grammar checks separate from output encoding/sanitization.

Do not use regex to parse HTML, SQL, JavaScript, shell commands, or full URLs. Use the parser/AST/API of the target language.

## 11. Building a Proper Control Pipeline

A general pipeline should place controls at each boundary, without relying on a single input filter:

```text
Request bytes
    │
    ▼
Protocol parser + request size limits
    │
    ▼
Typed schema validation
    │
    ▼
Field-specific canonicalization
    │
    ▼
Business validation + authorization
    │
    ▼
Domain values
    │
    ├── SQL: parameter binding
    ├── Shell: executable + argument vector
    ├── HTML: contextual encoding / HTML sanitizer
    ├── URL: parse + component encoding + allowlist
    ├── JSON: serializer
    ├── Log: structured serializer + redaction + limits
    └── Header: framework API + field-specific validation
```

### 11.1. Do Not Mutate Input In-Place for All Purposes

Keep parsed/validated domain values separate from output representations. A display value may need HTML encoding; that same value in JSON needs JSON serialization; when used in a URL query, it needs component encoding.

Do not store an HTML-escaped value in the database and reuse it for APIs or emails. This causes double encoding or causes another sink to misinterpret the value. Store data according to domain semantics; encode at the output boundary.

### 11.2. Independent Authorization

No regex filter can verify that the caller is permitted to access a record. A grammatically valid ID may still belong to another user or tenant. Authorization must rely on the authenticated principal and server-side policy, checked per object/action.

### 11.3. Fail Closed When Input Cannot Be Understood

If a parser cannot parse, the schema is unclear, or canonicalization yields an ambiguous result, reject the request according to the contract. Do not fall back to the raw string, and do not swallow parser errors and keep processing.

## 12. Testing the Anti-pattern and Regressions

Tests must prove each sink is protected by the appropriate control, and verify that a generic filter is not relied upon as the sole layer of defense.

### 12.1. Testing That Valid Data Is Not Corrupted

Prepare valid fixtures containing:

- Quotes, hyphens, periods, commas, and Unicode characters.
- Personal names, addresses, quoted text, and multilingual content.
- Passwords/passphrases containing punctuation characters.
- Valid filenames and accented document titles.
- Rich text content permitted by policy.

Assert that data retains its exact semantics after parsing, storing, reading, and rendering. A security filter that distorts valid data is a regression that must be caught.

### 12.2. Per-Sink Tests

| Sink | Test | Assertion |
| --- | --- | --- |
| SQL | Values with quotes, comment-like text, Unicode, and long strings | Query structure stays fixed; values are bound; no out-of-scope read/write. |
| HTML | Text containing markup characters; rich HTML per allowlist | DOM only contains permitted nodes/attributes; text displays as text. |
| JavaScript | Data with quotes, newlines, and source-like strings | Not interpolated into code; uses data channel/serializer. |
| URL | Scheme, host, percent-encoding, and Unicode | Parser/allowlist decides destination; component encoding round-trips properly. |
| Shell | Filenames/search terms with punctuation and option-like prefixes | Argument remains a single argument; executable is fixed; option parsing is controlled. |
| Log | CR/LF, control characters, and secret canaries | One input does not forge records; secrets are not logged; events parse cleanly. |
| Header | CR/LF in filename/redirect/correlation values | Input is rejected or handled safely; no unintended headers appear. |

### 12.3. Canonicalization and Parser Differential Tests

- Percent-encoded and literal representations with identical semantics are handled per contract.
- No repeated decoding or validating prior to another decoding step.
- Duplicate query parameters are rejected or handled according to defined cardinality.
- Proxies and backends do not pick different values for the same request.
- Unicode normalization is applied consistently to identifiers if required by the contract.
- Malformed HTML/URL/JSON/XML is handled by the parser per policy, not via string-fixing regexes.

### 12.4. Regex Abuse and ReDoS Tests

For every validation regex:

- Check input length before matching.
- Test near-matching inputs that fail at the end of the string.
- Measure execution time at the maximum expected length boundary.
- Avoid patterns with catastrophic backtracking.
- Use timeouts or an appropriate engine if regex runs on untrusted input.

There is no need to fuzz a generic regex meant to stop all injections, since that goal is unachievable; tests must align with the field's grammar and target parser.

### 12.5. Architecture Tests

Review source code and integration tests to verify:

- No `sanitizeAll()` helper is used as the sole control across controllers.
- SQL queries taking input all use parameter binding.
- HTML output uses auto-escaping or a sanitizer appropriate for the content type.
- Shell execution never receives a command string concatenated from input.
- URLs/headers/logs are constructed via dedicated APIs.
- All validation/parser failures halt processing before side effects occur.
- Logs do not contain sensitive raw inputs.

## 13. Common Implementation Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Stripping special characters from all inputs | Corrupts valid data while missing context-specific injections. | Per-field validation and proper sink controls. |
| Denylisting keywords `script`, `select`, `union`, `drop` | Misses alternative syntax/representations; blocks legitimate text. | HTML sanitizer or SQL parameter binding, respectively. |
| HTML-escaping input and storing it as canonical data | Double encoding and wrong representation at other sinks. | Store domain data; encode on output. |
| Using regex to strip HTML tags | Fails to model browser parsers; misses malformed/namespaced markup. | Parser-based sanitizer with allowlist. |
| Using regex to escape SQL | Depends on dialect/charset/SQL mode. | Prepared statements / ORM parameter binding. |
| Escaping shell metacharacters and concatenating commands | Quoting differs by shell/OS and option injection still exists. | Pass executable and argument vector separately. |
| Only filtering `javascript:` strings in URLs | Parser may interpret other schemes/encodings; redirect host remains unchecked. | URL parser, scheme/origin allowlist, and component encoding. |
| Validating before canonicalization but using after decoding | Validation and sink see different representations. | Canonicalize once, then validate and use that exact value. |
| Using backtracking regex on unbounded input | ReDoS drives CPU usage up. | Input length cap, simple/linear-time regex, or timeout. |
| Assuming filtered input needs no authorization | A valid ID may still belong to someone else. | Server-side authorization by principal/resource/action. |

## 14. Review Checklist

- [ ] Parser/sink identified for each field: SQL, HTML, JS, URL, shell, log, header, XML, or other context.
- [ ] No single generic regex/filter is relied upon as the defense against all injections.
- [ ] Validation checks type, grammar, length, range, and business rules per field.
- [ ] Canonicalization has a clear contract and runs consistently before validation/use.
- [ ] Rich HTML uses a parser-based sanitizer and allowlist; no regex tag stripping.
- [ ] SQL uses prepared statements/parameter binding; dynamic identifiers come from an allowlist.
- [ ] Shell execution passes executable and arguments separately; no command string concatenation from input.
- [ ] HTML/attribute/URL/JavaScript output uses context-appropriate encoders or serializers.
- [ ] URLs are parsed, scheme/host/origin checked, and encoded per component.
- [ ] Logs use a structured serializer, redaction, control-character handling, and byte limits.
- [ ] Headers are built with framework APIs; CR/LF/control characters are rejected; redirect/filename/cookie follow dedicated policies.
- [ ] Domain data is not stored pre-encoded for a single output context.
- [ ] Authorization is independent of input validation and based on server-side principal/policy.
- [ ] Regex is only used for narrow grammars, inputs have length caps, and patterns are evaluated for ReDoS.
- [ ] Tests cover valid data preservation, per-sink defenses, canonicalization/parser differentials, and regressions.
- [ ] No fallback to raw input when validation, sanitization, or serialization fails.

## Conclusion

Using a single generic regex filter to prevent all injections is an anti-pattern because injection is governed by the target parser and context, not a shared list of dangerous characters. A generic filter both corrupts legitimate data and misses alternative interpretations in SQL, HTML, JavaScript, URLs, shells, logs, and headers. Validate against schemas, canonicalize per contract, sanitize with dedicated parsers when rich content is allowed, and encode/serialize directly at the output sink. Use parameter binding for SQL, argument vectors for processes, URL/header APIs for HTTP, and structured logging for logs. Regex remains useful for narrow grammars with length bounds and ReDoS checks; it does not replace context-specific parsers or safe APIs.
