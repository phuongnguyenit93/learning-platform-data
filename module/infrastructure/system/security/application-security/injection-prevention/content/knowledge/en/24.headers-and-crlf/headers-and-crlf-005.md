# Header Encoding: Encoding and Controlling Data in HTTP Headers

> **Chapter:** Headers and CRLF  
> **Lesson:** Header encoding  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — studying injection vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax. Scope covers SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defense.

## Learning Objectives

After this lesson, learners can:

1. Explain **HTTP header encoding** according to **each field's semantics**, distinct from HTML escaping, URL percent-encoding, and email/MIME header encoding.
2. Distinguish **header name**, **header value**, **field-specific grammar**, **message framing**, and **CRLF**; trace the path source → header sink → HTTP client/proxy/browser.
3. Understand why passing `\r`/`\n` from external sources into a field value can cause **header injection/HTTP response splitting** on misconfigured systems or intermediary layers.
4. Design defenses that **reject control characters**, enforce **allowlists/typed values**, **use framework APIs**, and **serialize per field** rather than relying on a single "escape every header" function.
5. Safely handle special cases: `Content-Disposition` with Unicode filenames, `Location`, `Set-Cookie`, `Content-Type`, `Link`, `Cache-Control`, `CSP`, and `CORS`.
6. Recognize differences between **HTTP/1.x** and **HTTP/2/3**, proxy/gateway layers, log forging, email header injection, and response splitting.
7. Write unit, integration, HTTP wire/proxy, and browser tests, including negative tests with CR, LF, CRLF, percent-encoding, Unicode, duplicate parameters, and header size limits.

## 1. What Is Header Encoding?

In HTTP, **header fields** carry metadata controlling how clients, servers, proxies, and browsers handle a request/response. A field has a **name** and a **value**; for instance:

```http
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store
Location: /dashboard
Content-Disposition: attachment; filename="report.txt"
```

**Header encoding** in application development does not mean "pass every string through HTML escape." It means ensuring **data is transformed into a valid and safe representation for the exact HTTP field**, unable to alter framing or out-of-contract semantics.

Differing examples:

- `Content-Type` should be built from an **approved MIME type** and valid parameters.
- `Location` is a **URI reference** with a destination policy, not free-form text.
- `Content-Disposition` must handle **quoted parameters** and Unicode filenames; it has `filename*` syntax under the relevant standards.
- `Set-Cookie` has its own cookie grammar, security attributes, and multi-field emission rules unlike ordinary headers.
- `Cache-Control`/`CSP` have **directives**; characters like semicolons/commas can control structure without CRLF.

The goal is to **separate untrusted data from HTTP syntax and control authority**, analogous to prepared statements in SQL or context-aware output encoding in HTML, but tailored to HTTP parsers and individual fields.

## 2. Why Does CRLF Matter for HTTP Headers?

In the traditional **HTTP/1.x** representation, a header line typically takes the form:

```text
Field-Name: field-value\r\n
```

A **CRLF** sequence consists of:

- **CR** (carriage return): `\r`, byte `0x0D`.
- **LF** (line feed): `\n`, byte `0x0A`.

Header lines end with CRLF; a blank line separates the header section from the message body. Diagram:

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
Cache-Control: no-store\r\n
\r\n
Body content
```

If a system lets untrusted data **escape its field value bounds** and be treated as a line delimiter, the HTTP client/proxy may perceive a **message structure different from the application's intent**.

**Having the two characters backslash `\` and `r` does not automatically mean CRLF.** In code, `"\\r\\n"` contains visible characters, whereas `"\r\n"` typically represents two control characters. Tests must distinguish the **runtime value** from how it is written in source code.

## 3. Flaw Mechanism: From Data to Header Field

```text
HTTP request / database / proxy header
                 |
                 v
        Application receives string
                 |
                 | format/concat/decode
                 v
   setHeader("X-Notice", rawUserValue)
                 |
                 v
        HTTP library / gateway
                 |
    +------------+--------------+
    |                           |
    v                           v
Reject/serialize          Improper serializer
per field grammar         or buggy intermediary
    |                           |
    v                           v
Header kept within        CR/LF may become an
its boundary              unintended delimiter
    |                           |
    +-------------+-------------+
                  |
                  v
     Browser / proxy / cache / HTTP client
```

A risk arises when:

1. **Source**: the value can be modified by callers or less-trusted sources.
2. **Transformation**: the application URL-decodes, normalizes strings, concatenates text, or transcodes.
3. **Sink**: the value is passed to an HTTP field API, manual response byte assembly, or through a proxy.
4. **Interpreter**: the HTTP parser/client/proxy interprets characters according to **framing and grammar**.
5. **Consequence**: fields are modified, unintended fields are added, the response body boundary breaks, or cache/browser behavior diverges.

Many modern HTTP libraries **reject CR/LF in header values**. This is an important layer of defense, yet it does not allow applications to **skip semantic validation** or assume every proxy/framework version behaves identically.

## 4. Header Injection, Response Splitting, and Request Smuggling Differ

| Term | Focus | Relationship to Encoding |
|---|---|---|
| **Header injection** | Data can alter one or more HTTP fields unintentionally | Prevent data from becoming field syntax |
| **HTTP response splitting** | Data interferes with header/body boundaries or creates new response parts in a flawed stack | CRLF/framing is key in H1 |
| **HTTP request smuggling** | Parsers/proxies disagree on **message boundaries**, often due to framing ambiguity | Not identical to header value injection |
| **Log injection/forging** | Data contains newlines/tokens corrupting log record structure | Same control-character source, sink is the logger |
| **Open redirect** | Caller can choose an out-of-policy destination via `Location` or navigation API | Can occur **without CRLF** |
| **Cookie injection** | Data affects `Set-Cookie` via grammar or field insertion | Cookie API + structural controls |

**Header injection is not always synonymous with response splitting.** A value valid at the HTTP framing level can still **alter the semantics** of a field when the application concatenates it with broken grammar.

**Request smuggling** has a different threat model: two parties in the request processing chain disagree on framing. Rejecting CR/LF in user-generated fields is good practice, but **does not by itself prove** the whole system is safe from request smuggling.

## 5. Illustrating CRLF with a Harmless Marker

Suppose a legacy system manually builds responses using strings:

```javascript
// Illustrative anti-pattern: DO NOT construct HTTP response bytes this way.
const headerLine = "X-Search-Term: " + searchTerm + "\r\n";
```

If `searchTerm` contains **actual CRLF**, the assembled text may take the form:

```text
X-Search-Term: demo\r\n
X-Demo-Marker: unexpected\r\n
```

Here, `X-Demo-Marker` is merely a **marker name used to understand the mechanism**, not instructions to modify cookies, access files, or cause real harm.

Key characteristics:

- Risk arises when the **sink serializer allows** control characters to escape the field value.
- A maintained runtime/framework may **throw/reject** before the response is sent.
- If the program calls socket APIs directly or a gateway/proxy normalizes improperly, behavior can differ.
- An error message like "invalid character in header" is proof that **one blocking layer works on that path**, not proof that other header sinks are safe.
- Do not send test strings to unauthorized websites; unit tests on pure functions or local fixtures suffice to verify most rules.

**The lesson is not about finding ways to inject extra fields.** It is about ensuring callers can only supply **bounded valid values**, while HTTP framing belongs to a trusted library/protocol stack.

## 6. Header Names and Field Values Follow Different Rules

A header field consists of a **field name** and a **field value**. They do not share the same syntax:

| Component | Example | Control Approach |
|---|---|---|
| Field name | `X-Request-Id` | Server chooses **constant name or allowlist**, never accepts arbitrary names |
| Token field value | `private`, `no-store` | Validate enum/token per field |
| Quoted parameter field value | `filename="report.txt"` | Serializer understands quoting/escaping per field grammar |
| URI field value | `/dashboard` | URL parser + origin/route policy |
| Structured list/dictionary | Some HTTP structured fields | Builder/serializer per relevant standard |
| Multiple field instances | Multiple `Set-Cookie` | Use dedicated framework API, do not concatenate lines |

HTTP field names must follow **token grammar** in HTTP standards; in practice, using **standard fixed ASCII names** is simplest. Never allow requests to supply field names to construct `Set-Cookie`, `Location`, or `Content-Security-Policy`.

For values, some fields permit broader text, while others require tokens, numbers, URIs, quoted-strings, or structured syntax. **There is no single set of "allowed characters" accurate for every field**.

## 7. Rejecting CR/LF Is Necessary, Not the Whole Solution

When an application genuinely needs a field containing short caller-supplied text, check:

- The value has the right **type**.
- Appropriate length/byte count.
- Contains no CR (`\r`), LF (`\n`), NUL (`\0`), or out-of-policy control characters.
- Value matches **field semantics**: token, enum, number, URL, filename, quoted parameter...
- Contains no delimiter capable of creating unintended grammar if that field forbids them.
- No normalization/encoding discrepancy before vs. after validation.

You can write a helper **exclusively for custom ASCII tokens**:

```javascript
function safeAsciiHeaderToken(value) {
  if (typeof value !== "string" ||
      value.length < 1 || value.length > 64 ||
      /[^A-Za-z0-9_-]/.test(value)) {
    throw new Error("Invalid header token");
  }
  return value;
}
```

This helper suits an application field with a contract like `X-View-Mode: compact`. It is **not** an encoder for Unicode filenames, URLs, CSP, or cookies, and should not be relaxed to "allow every byte without CRLF."

**Prefer validating against a contract** instead of "sanitizing" control chars with `replace` and accepting the altered string: the resulting string may differ from user intent and introduce business bugs.

## 8. Lone CR, Lone LF, and Other Control Characters

Do not test only `"\r\n"`. Some systems may handle these inconsistently:

- Lone CR `\r`.
- Lone LF `\n`.
- CRLF `\r\n`.
- Repeated combinations or sequences split across steps.
- NUL `\x00`.
- TAB `\t` and other C0 controls.
- DEL `\x7F`.
- Percent-encoded escape sequences in requests.
- Control characters produced after **URL decoding** or transcoding.

HTTP field-value grammar permits **HTAB (horizontal tab)** in some contexts, yet **an application that does not need tabs can and should reject** them under a narrow contract.

Unicode characters like line separator `U+2028` or paragraph separator `U+2029` are not HTTP/1.x **wire CR/LF bytes**. They can affect **other sinks** such as JavaScript/logging after conversion; do not call every Unicode newline an "HTTP CRLF." Testing must match the actual serializer/parser.

## 9. HTTP/2 and HTTP/3 Do Not Use CRLF Lines Like HTTP/1.x

In **HTTP/2**, header fields are transmitted in encoded frame structures (HPACK); **HTTP/3** uses the corresponding mechanism over QUIC (QPACK). Header names/values are represented as fields, not `Name: value\r\n` line strings on the wire as in HTTP/1.x.

That **does not make header injection disappear**:

1. Applications still construct **header values** with their own grammar.
2. HTTP/2/3 enforce **field validity** requirements; invalid control characters do not become valid merely because framing changed.
3. Reverse proxies/gateways can **translate H2/H3 ↔ H1**, introducing another parser/serializer.
4. Fields like `Location` remain vulnerable to **open redirect** if targets are unchecked, regardless of HTTP version.
5. Cookies/CSP/Cache-Control can still have their semantics altered by improper field-value concatenation.

Do not attempt to "defend" by blocking literal `"\r\n"` strings only on H1 connections while letting the same data flow over H2. Enforce policy at the **application boundary** and verify behavior behind proxies.

## 10. Proper Encoding Workflow: Grammar First, Serializer Second

A sound implementation workflow:

```text
Untrusted input
        |
        v
Parse request / read data
        |
        v
Schema + type + authorization
        |
        v
Field-specific construction
  - enum / typed value / URL policy
  - filename / cookie / CSP builder
        |
        v
HTTP framework header API
        |
        v
Reverse proxy / H1-H2-H3 serializer
        |
        v
Client/browser
```

Ideally, **data does not dictate field syntax**. For example, the server picks `Cache-Control: no-store` from a policy enum instead of accepting `cacheDirective` from the request.

If a field must contain user-supplied text/filename parts, use a **serializer designed for that field's grammar**, along with path/filename/URL checks before serialization.

**Never manually assemble a header line with `"Field: " + value + "\r\n"`.** Let the HTTP library generate framing; business logic only produces valid typed field values.

## 11. HTTP Header Encoding Differs from HTML Output Encoding

HTML parsers understand entities like `&lt;` and `&amp;`; HTTP header parsers have **no general rule** to "decode HTML entities in every field."

Example:

```text
Input: A&B <C>
HTML text output: A&amp;B &lt;C&gt;
HTTP X-Demo-Token: no reason to use this HTML-entity string
```

If you put `escapeHtml(input)` into a header:

- It does not prove CR/LF are rejected or handled per HTTP standards.
- It can corrupt filenames, URLs, or value semantics.
- Browsers/clients do not automatically turn `&amp;` back into `&` in every header field.

**HTML output encoding is a defense for browser HTML/JS/DOM contexts**, not a header encoding API. Conversely, a properly serialized header value still requires HTML escaping if displayed inside a web page.

## 12. HTTP Header Encoding Differs from URL Percent-Encoding

URLs have their own grammar: scheme, authority, path, query, and fragment. `encodeURIComponent` is typically used to encode **a URL component**, not to "prevent CRLF for every header."

Example:

```javascript
const q = encodeURIComponent("Báo cáo & tổng hợp");
const path = "/search?q=" + q;
```

This builds a URL query component, **not an arbitrary HTTP field**.

A common mistake:

```text
raw query has %0D%0A
        |
        v
HTTP request parser decodes into CR/LF
        |
        v
App validates initial raw URL instead of actual value
        |
        v
Decoded value is passed into header API
```

The outcome depends on the framework/proxy and decoding order. Therefore:

- Check the **actual value passed into the sink**, not just the initial raw URL string.
- Do not decode multiple times yourself and use a different representation when writing.
- For `Location`, check the **parsed destination URI**, not only CRLF.
- For `Content-Disposition filename*`, percent-encoding has **specialized syntax**; do not infer it from generic URL query encoding.

**Percent-encoding only carries meaning when the field grammar defines it.** `%0D%0A` may be literal percent/digit/letter characters on the wire for one field, yet become CR/LF if the app or a downstream component decodes at the wrong time.

## 13. Header Encoding Differs from Email/MIME Header Encoding

Email message headers and HTTP headers both have line/field concepts, yet **do not share the exact same grammar**.

In email/MIME, mechanisms such as **RFC 2047 encoded-word** may be used to represent non-ASCII text where permitted (e.g., certain mail headers).

In HTTP, **do not take `=?UTF-8?...?=` and stick it into every field** expecting browsers/clients to decode it properly. Download filenames, for example, have their own standard mechanism via `Content-Disposition` and `filename*` per the relevant RFCs.

Comparison table:

| Context | String to Represent | Approach |
|---|---|---|
| HTML text | Display name | Contextual HTML escaping |
| URL query | Query value | Percent-encode URL component |
| HTTP `Content-Disposition` | Unicode filename | Filename validation + RFC 8187-style `filename*` |
| HTTP `Location` | Navigation target | URL parser + route/origin allowlist |
| HTTP custom token | ID/enum | ASCII token allowlist |
| Email subject | Unicode subject | Email/MIME library supporting relevant RFCs |
| SQL query | Parameter value | Bind/prepared statement |

An **email header injection** may involve CRLF to add mail fields, yet its RFC/serializer mechanism differs from HTTP; use dedicated **mail libraries and recipient APIs**, not HTTP header helpers applied to SMTP.

## 14. There Is No `escapeHeader()` That Works for Every Field

Suppose a developer writes:

```javascript
function escapeHeader(value) {
  return String(value)
    .replace(/\r/g, "")
    .replace(/\n/g, "");
}
```

Even after removing two control chars, this function remains problematic:

- Coercing objects/arrays to strings can produce out-of-contract values.
- Silently deleting CR/LF alters data instead of reporting an error.
- Does not restrict size, NUL, or other controls.
- Does not check whether `Location` has a safe scheme/origin.
- Does not validate `Content-Type`, `CSP`, or `Cache-Control` directives.
- Does not properly serialize quoted filenames or Unicode.
- Does not properly handle `Set-Cookie`, which has attributes and distinct multi-field semantics.

A better approach: **each field has its own constructor/policy**. When data is invalid, return a controlled error or choose a **server-determined constant default**, rather than guessing caller intent via `replace`.

## 15. Content-Disposition: Why Are Filenames Harder Than Tokens?

A file-download HTTP response might use:

```http
Content-Disposition: attachment; filename="report.txt"
```

`Content-Disposition` has a grammar consisting of a **disposition type** and **parameters**. `filename` is a common parameter, often formatted as a quoted-string. A filename may contain:

- Spaces.
- Quotes/special characters significant inside a quoted-string.
- Vietnamese/Unicode characters.
- Dots or file extensions.
- Slashes or backslashes carrying path meaning in an OS.
- Control characters if input is malformed or intentionally invalid.

Avoid:

```javascript
// Unsafe: concatenating filename into a quoted-string.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + userFilename + '"'
);
```

A filename containing `"` can alter parameter structure; CR/LF might be blocked by the library, yet the application still lacks **field-specific validation**.

The usual solution is **not accepting user-supplied paths**, accepting only valid display names, and using the framework's `Content-Disposition` API. For Unicode, consider `filename*` and an ASCII fallback.

## 16. RFC 6266 and RFC 8187: `filename` and `filename*`

One way to represent a Unicode filename in `Content-Disposition`:

```http
Content-Disposition: attachment; filename="download.txt"; filename*=UTF-8''B%C3%A1o%20c%C3%A1o.txt
```

Meaning:

- `attachment`: suggests downloading the content rather than displaying inline, depending on the client.
- `filename="download.txt"`: ASCII fallback for clients not handling extended parameters.
- `filename*=UTF-8''...`: extended parameter containing charset, optional language, and percent-encoded value bytes per **RFC 8187 syntax**, typically UTF-8.
- In the example, `B%C3%A1o%20c%C3%A1o.txt` corresponds to "Báo cáo.txt".

Points to remember:

1. `filename*` is not an **absolute URL**; percent-encoding occurs within **header parameter grammar**.
2. RFC 6266 describes `Content-Disposition` in HTTP; RFC 8187 specifies the corresponding extended parameter format.
3. Do not emit multiple duplicate parameter names ambiguously; clients may handle them differently.
4. Never let `filename` become a **path**: clients should treat it as a suggested filename, while the server validates upfront.
5. Clients/browsers may alter/sanitize filenames due to OS policies. Never treat response filenames as server write permissions.
6. Never force users to download a dangerous extension just because they sent an arbitrary name; the server determines media type and extension based on content/function.
7. Test real browsers, especially when serving multilingual users.

**Do not confuse `filename*` with MIME RFC 2047 encoded-word**. They are different mechanisms.

## 17. Node.js: Creating Content-Disposition for Unicode Titles

Example of a dedicated helper for an endpoint downloading only **`.txt` text files**:

```javascript
function safeReportTitle(input) {
  if (typeof input !== "string") {
    throw new TypeError("Report title must be a string");
  }

  const title = input.normalize("NFC");

  // Allow only letters, numbers, combining marks, spaces,
  // underscores/hyphens; reject paths or controls.
  const characters = Array.from(title);
  if (characters.length < 1 || characters.length > 80 ||
      !/^[\p{L}\p{N}]/u.test(title) ||
      /[^\p{L}\p{N}\p{M} _-]/u.test(title)) {
    throw new Error("Invalid report title");
  }

  return title;
}

function encodeRfc8187Value(input) {
  return encodeURIComponent(input).replace(
    /['()*]/g,
    ch => "%" + ch.charCodeAt(0).toString(16).toUpperCase()
  );
}

function reportDisposition(rawTitle) {
  const title = safeReportTitle(rawTitle);
  const filename = title + ".txt";

  return "attachment; filename=\"download.txt\"; filename*=UTF-8''" +
    encodeRfc8187Value(filename);
}
```

Why does this example have clear constraints?

- The filename is **not a raw path**; the `.txt` extension is assigned by the feature.
- The regex allows only a narrow set of title characters. For business rules needing other punctuation/extensions, design an appropriate policy.
- Checking via a **negated character class over the entire string** and code point limits avoids relying on JavaScript's regex `$`, which can match right before a trailing newline. You must **reject both `"a\n"` and `"a\r"`**, not only mid-string newlines.
- `normalize("NFC")` primarily preserves/canonicalizes Unicode representation; it **does not replace** control/path checks.
- `encodeURIComponent` UTF-8-encodes; the extra replacement of `['()*]` aligns better with the character set permitted in extended parameters.
- `encodeURIComponent` can throw on malformed Unicode; accept only already-checked/validly formatted strings.
- The fallback `download.txt` is an ASCII constant, not an arbitrary truncation/sanitization of the title.
- The HTTP library remains the component performing **header serialization**.
- This is a **helper dedicated to `Content-Disposition`**, inapplicable to `Location` or other headers.

You can use a dedicated `Content-Disposition` library instead of manually implementing extended parameters; prefer maintained libraries/frameworks and test behavior on the actual deployed version.

## 18. Express: Using a Helper and Calling `setHeader` per Field

Demo endpoint:

```javascript
app.get("/reports/example", (req, res) => {
  const rawTitle = req.query.title ?? "Bao cao";

  let disposition;

  try {
    disposition = reportDisposition(rawTitle);
  } catch {
    return res.status(400).json({
      error: { code: "INVALID_REPORT_TITLE" }
    });
  }

  res.setHeader("Content-Type", "text/plain; charset=utf-8");
  res.setHeader("Content-Disposition", disposition);
  res.setHeader("Cache-Control", "no-store");

  return res.status(200).send("Sample report content.\n");
});
```

In a real application, the report body must be generated/authorized per user/tenant and contain no out-of-scope secrets. This snippet illustrates header construction only, not an entire reporting system.

**Never place exception messages or raw input into another response header when a helper rejects it**. If the header builder rejects due to CRLF, handle the error with a generic code in the JSON body rather than reflecting raw title into `X-Error-Message`.

Supported versions of Node's HTTP server check header values and may throw on control chars. **The application must still validate semantics** and not rely on a framework happening to reject every payload.

## 19. Python/Flask: Using `send_file` Instead of Manual Header Assembly

Flask/Werkzeug provides APIs for file download responses. Example exporting a small text file from memory:

```python
from io import BytesIO
import re
import unicodedata

from flask import Flask, abort, request, send_file

app = Flask(__name__)

def validated_filename_title(raw):
    if not isinstance(raw, str):
        abort(400)

    title = unicodedata.normalize("NFC", raw)

    if not re.fullmatch(r"[\w-]{1,60}", title):
        abort(400)

    return title + ".txt"

@app.get("/reports/example")
def example_report():
    title = request.args.get("title", "report")
    name = validated_filename_title(title)

    return send_file(
        BytesIO("Sample data\n".encode("utf-8")),
        mimetype="text/plain",
        as_attachment=True,
        download_name=name,
        max_age=0
    )
```

Explanation:

- `download_name` is the framework API for handling filename/content-disposition within the library's capabilities; do not manually concatenate `filename="..."`.
- The validator here is **intentionally narrow**: word characters/`-` only, max length 60, and server-defined extension.
- Python's `\w` depends on Unicode semantics and **does not automatically define a cross-OS filename allowlist**; production policies must be designed accordingly.
- Never use `download_name` as a filesystem path; in this example, bytes are created in memory.
- If using real files, the server must select the file via ID/authorization and a controlled path.
- Framework behavior for Unicode/fallbacks/headers must be tested on the deployed Werkzeug version.

A valid filename string does not permit the caller to download arbitrary files. **Filename presentation** and **file authorization/path handling** are distinct privileges.

## 20. Java/Spring: `ContentDisposition` Builder and Data Control

Spring provides APIs modeling `Content-Disposition` instead of raw string concatenation. Example controller returning sample content:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

public ResponseEntity<byte[]> downloadReport(String title) {
    if (title == null || !title.matches("[A-Za-z0-9_-]{1,50}")) {
        throw new IllegalArgumentException("Invalid title");
    }

    String filename = title + ".txt";

    ContentDisposition disposition =
        ContentDisposition.attachment()
            .filename(filename, StandardCharsets.UTF_8)
            .build();

    byte[] body = "Example\n".getBytes(StandardCharsets.UTF_8);

    return ResponseEntity.ok()
        .contentType(MediaType.TEXT_PLAIN)
        .header(
            HttpHeaders.CONTENT_DISPOSITION,
            disposition.toString()
        )
        .body(body);
}
```

Notes:

- The example restricts to ASCII so it does not show full Unicode handling. `filename(..., UTF_8)` illustrates Spring's typed API; exact serialization depends on version.
- When Vietnamese names are needed, validate Unicode separately and test `Content-Disposition` output and browser behavior on your Spring version.
- `ContentDisposition` does not replace file/path authorization.
- If responses contain dangerous files/active content, separate policies for media type, download behavior, and access rights are needed.
- For other headers, use the corresponding builders/APIs; never treat `ContentDisposition` as a universal encoder.

**When the framework already provides a serializer for a header, generally prefer it** over reimplementing quoting/percent-encoding repeatedly across the project.

## 21. Location: URL Policy Matters More Than Escaping

`Location` commonly appears in redirect responses:

```http
HTTP/1.1 303 See Other
Location: /dashboard
```

If an application lets input select the entire `Location`:

```javascript
// Anti-pattern: raw target from query dictates redirect.
app.get("/continue", (req, res) => {
  res.redirect(req.query.next);
});
```

it can create an **open redirect**, even if the framework already rejects CR/LF and the header is completely valid syntactically.

A better approach is accepting a **route ID**:

```javascript
const NEXT_ROUTES = new Map([
  ["home", "/home"],
  ["orders", "/orders"],
  ["profile", "/account/profile"]
]);

app.get("/continue", (req, res) => {
  const choice = req.query.to ?? "home";

  if (typeof choice !== "string") {
    return res.sendStatus(400);
  }

  const destination = NEXT_ROUTES.get(choice);

  if (!destination) {
    return res.sendStatus(400);
  }

  return res.redirect(303, destination);
});
```

If business logic requires accepting a URL, you must **parse the URL, allowlist scheme/origin/path**, and handle protocol-relative `//host`, userinfo, ports, normalization, and redirect chains. **Never use `encodeURIComponent(next)` in place of URL validation**, as it may merely turn an out-of-policy URL into a different string.

A `Location` value satisfying field grammar can still violate **security semantics**.

## 22. Set-Cookie: Use the Cookie API, Not User-String Concatenation

`Set-Cookie` has its own grammar:

```http
Set-Cookie: session=opaque; Secure; HttpOnly; SameSite=Lax; Path=/
```

Attributes such as `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, and `Max-Age` carry security meaning. Do not build cookies from raw requests:

```javascript
// Anti-pattern: raw value and attributes from input.
res.setHeader("Set-Cookie", "session=" + rawValue);
```

Issues beyond CRLF:

- Cookie values must be encoded/serialized according to **cookie grammar**.
- Cookie name, domain, path, SameSite, and expiry should not be freely decided by users.
- A cookie can be a secret/token; never put it into URLs/logs/secondary headers.
- Separate cookies are sent via **multiple `Set-Cookie` fields**, and should not be joined into a single comma-separated string like some list fields.
- A value containing `;` can alter **cookie attribute interpretation** when concatenated raw, even without line breaks.
- Cookie prefixes like `__Host-` have browser-enforced conditions; configure strictly per standard.

Express example using the dedicated API:

```javascript
res.cookie("session", sessionToken, {
  httpOnly: true,
  secure: true,
  sameSite: "lax",
  path: "/",
  maxAge: 15 * 60 * 1000
});
```

This illustrates only how to set the cookie. `sessionToken` must be generated by a **trusted authentication system**, not taken from raw input. Configure HTTPS, session management, CSRF protections, and cookie policies per application.

## 23. Multiple Headers and Field Combination

HTTP defines certain rules for combining field values; however, **not every field may be joined with commas**.

Example:

```http
Set-Cookie: a=one; Path=/
Set-Cookie: b=two; Path=/
```

Do not convert this into:

```text
Set-Cookie: a=one; Path=/, b=two; Path=/
```

assuming browsers will understand them as two independent cookies. This is an important exception in HTTP field handling.

Similarly:

- A list header such as `Vary` has its own semantics.
- HTTP structured fields have their own grammar.
- Some proxies/frameworks may **normalize, combine, or drop** fields under different rules.
- Duplicate `Content-Length`, `Transfer-Encoding`, or framing fields must be handled by the HTTP implementation properly, not manually concatenated by the app.

**Safe header serialization must preserve both field count and order/grammar where meaningful**, not merely strip line breaks.

## 24. Content-Type: Specify via Constant or Approved MIME Type

`Content-Type` determines how the client interprets the body:

```http
Content-Type: application/json; charset=utf-8
```

For JSON-only APIs, use the corresponding framework API:

```javascript
res.type("json").json({ message: userMessage });
```

Instead of:

```javascript
// Anti-pattern: client chooses MIME type for an internal response.
res.setHeader("Content-Type", req.query.contentType);
res.send(userMessage);
```

Harm goes beyond CRLF. If a client can select `text/html` for a body containing external data, browsers may parse it as HTML; this is **content-type confusion** and can relate to XSS depending on context.

Defenses:

- The server determines MIME type from **function and actual content type**.
- Allow a restricted enum when the feature genuinely supports multiple formats.
- Add `X-Content-Type-Options: nosniff` where appropriate to reduce certain MIME sniffing risks.
- Do not use `nosniff` as a substitute for contextual output encoding when the body is HTML.
- Do not put raw content-type from uploaded file metadata into responses without mapping/validation.

**A CRLF-safe header can still cause the body to be processed by the wrong browser parser.**

## 25. Cache-Control and Vary: Prevent Data from Altering Cache Policy

`Cache-Control` affects response storage and reuse, for instance:

```http
Cache-Control: no-store
```

If an endpoint requires `no-store` for sensitive data, never let input dictate:

```text
Cache-Control: public, max-age=31536000
```

via an arbitrary request string. CRLF is not needed to cause harm if developers concatenate **cache directives** with improper grammar.

Good pattern: map from **business policy** to header constants:

```javascript
function applyCachePolicy(res, classification) {
  if (classification === "sensitive") {
    res.setHeader("Cache-Control", "no-store");
    return;
  }

  if (classification === "public-asset") {
    res.setHeader("Cache-Control", "public, max-age=3600");
    return;
  }

  throw new Error("Unsupported cache classification");
}
```

`classification` must be determined by the server based on content/authorization, not a raw flag a caller can elevate.

For `Vary`, verify caching by `Origin`, language, or actual request headers. Cache configuration at proxies/CDNs must match; setting the header in code alone may not suffice if upstream/downstream rewrites it.

## 26. CSP Is a Field Containing Its Own Directive Language

`Content-Security-Policy` (CSP) contains directives:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'
```

Characters such as `;`, spaces, and tokens play structural roles. An anti-pattern:

```javascript
// Anti-pattern: origin from query concatenated into CSP source list.
res.setHeader(
  "Content-Security-Policy",
  "script-src 'self' " + req.query.extraSource
);
```

Even if `extraSource` contains no CRLF, the caller can affect the **enforced policy** under CSP grammar. No generic HTML/URL escape function replaces **choosing script sources trustworthily**.

Solution:

- CSP is a **server-owned policy**; review against your threat model.
- Permit only origins/directives from trusted configuration.
- For per-request nonces, generate nonces from cryptographically secure randomness per workflow, never from clients.
- Use an appropriate CSP library/middleware and test the **actual HTTP header**.
- Verify behavior behind proxies, CDNs, and across response paths.
- Never use `'unsafe-inline'` to "fix" a blocked component without understanding why it was blocked.

CSP mitigates the impact of some XSS, yet **does not replace output encoding and does not prevent all HTML injection**.

## 27. CORS: `Access-Control-Allow-Origin` Is Not a Place for Arbitrary Echoing

`Access-Control-Allow-Origin` (ACAO) is a header with authority over browser cross-origin access. A common bug:

```javascript
// Needs review: reflecting any Origin without a policy.
res.setHeader(
  "Access-Control-Allow-Origin",
  req.headers.origin || "*"
);
```

Even without CRLF, this can be wrong because browsers enforce **CORS trust policy** based on this field. When combined with `Access-Control-Allow-Credentials: true`, arbitrary origin reflection can be especially dangerous depending on how the API authenticates and handles data.

Good pattern: an origin allowlist parsed/determined strictly by policy; never compare raw substrings:

```javascript
const TRUSTED_ORIGINS = new Set([
  "https://portal.example.test",
  "https://admin.example.test"
]);

function applyCors(res, origin) {
  if (typeof origin !== "string" ||
      !TRUSTED_ORIGINS.has(origin)) {
    return;
  }

  res.setHeader("Access-Control-Allow-Origin", origin);
  res.setHeader("Vary", "Origin");
}
```

This is a small example; real systems must handle existing `Vary` values, preflight, allowed methods/headers, credentials, `null` origins, and subdomains per business policy.

**Header encoding does not replace CORS authorization**; CORS policy must be controlled via a typed allowlist.

## 28. Link and Refresh: Header Values Containing URLs

Some headers carry URLs, for example:

```http
Link: </assets/app.css>; rel=preload; as=style
```

`Link` has its own grammar for URI references and parameters. Do not concatenate raw user strings into it:

```javascript
res.setHeader("Link", "<" + req.query.href + ">; rel=preload");
```

Besides CRLF, delimiter characters like `>` and `;`, or out-of-policy URLs, can alter structure or cause clients to fetch other resources.

For `Refresh`, actual behavior varies across clients; if the app uses this field for navigation, validate destinations similarly to `Location`, forbidding arbitrary URLs.

Defenses:

- Use **asset IDs/route IDs** and build URLs from trusted configuration.
- Do not let clients select URLs triggering privileged preloads/requests.
- Serialize parameters according to the header's proper grammar.
- When dynamic headers are unnecessary, use constants.
- For links in HTML, apply separate URL policies and contextual attribute encoding.

## 29. Authentication and Security Headers Must Be Generated Server-Side

Headers such as `Authorization`, `WWW-Authenticate`, `Strict-Transport-Security`, `X-Frame-Options`, and `Referrer-Policy` carry sensitive semantics.

Examples:

- `Authorization` is a request field holding credential scheme/parameters; tokens must be handled by an auth library and never echoed into responses.
- `WWW-Authenticate` is a challenge; realm/parameters have their own grammar—never use raw usernames or request data as challenge text.
- `Strict-Transport-Security` should be configured by deployment/security policy, not per caller query.
- `X-Frame-Options` or CSP `frame-ancestors` are browser security policies, not free-form user options.
- `Referrer-Policy` controls referrer information and should use an approved enum.

**Correct header encoding is not synonymous with correct security policy.** A response with a valid `Strict-Transport-Security` header whose `max-age=0` was chosen by a client is a logic risk if the app permits that value.

## 30. X-Forwarded-* and Host: Risk of Trusting the Wrong Source

In applications behind a reverse proxy, fields like:

```text
Host
Forwarded
X-Forwarded-Host
X-Forwarded-Proto
X-Forwarded-For
```

may be used to build absolute URLs, audit IPs, redirects, or links in emails.

Avoid:

- Trusting raw `X-Forwarded-Host` from any Internet request.
- Using client-sent `Host` values to generate password-reset links without a host allowlist.
- Enabling overly broad `trust proxy` settings allowing attackers to control scheme/host/IP trusted by the app.
- Concatenating forwarded headers directly into `Location`, `Link`, or CSP.
- Logging raw request headers without escaping/size limits.

Design:

1. Use a **public base URL constant** whenever possible.
2. Trust forwarded headers only when generated or normalized by a **properly configured proxy**.
3. Validate `Host` against an allowlist at edge/app.
4. Keep URL validation logic at the point of use.
5. Test proxy-bypass paths, multiple proxy hops, and duplicate headers.

**Host header poisoning can cause redirect poisoning or link poisoning without CRLF**, so header encoding is only one defensive layer.

## 31. Unicode and Byte Encoding in HTTP Header Fields

Many assume "HTTP headers are always UTF-8 strings." That understanding is **overly simplistic**:

- HTTP/1.x transmits field values as octets conforming to grammar; non-ASCII octets have implementation- and field-dependent handling/interoperability.
- Different HTTP fields have distinct Unicode representations; there is no universal rule automatically transmitting raw UTF-8 directly in every field.
- A library may restrict header values to Latin-1/ASCII, reject Unicode, or serialize it uniquely.
- HTTP/2/3 transmit field blocks per protocol representation; **field semantics remain governed by HTTP field definitions**.
- Visually identical characters can have different Unicode normalizations.

For Vietnamese filenames, use a **field-specific encoding** like `filename*=UTF-8''...` or the corresponding framework serializer.

For custom machine-readable ID fields, an **ASCII token/UUID** is usually best—do not put Unicode display names into HTTP headers without a clear requirement. Display names belong in JSON/HTML bodies encoded for those formats.

**Do not treat byte-level acceptance as semantic validity**. A string may pass the HTTP parser yet be misunderstood by the client.

## 32. Quoted-String: Escaping Quotes Is Not Enough Against CRLF

Some field parameters use quoted-strings:

```text
parameter="value"
```

Quotes `"` or backslashes may require escaping per field grammar. However:

- Escaping quotes **does not address CR/LF**.
- Rejecting CR/LF **does not prevent closing a quoted parameter or adding a `;` separator** if concatenated improperly.
- Each field definition has different constraints.
- A URL inside quotes still requires a **URL allowlist**.
- A filename inside quotes still requires a **filename/path policy** and appropriate Unicode encoding.
- Some clients behave differently with backslashes or percent sequences, so test interoperability.

Flawed example:

```javascript
const value = rawName.replace(/"/g, '\\"');
// Insufficient: only escapes quotes, while CR/LF, path,
// length, Unicode, and header grammar remain uncontrolled.
```

**Prefer specialized serializers** rather than patching a few characters sequentially.

## 33. Structured Fields: Typed Syntax Still Requires Validation

Some newer HTTP fields use **Structured Field Values** (e.g., the RFC 8941 rule set), providing syntax for items, lists, and dictionaries.

This mechanism helps applications **transmit typed data**, reducing errors from manual concatenation:

```text
token
integer
boolean
string
list
dictionary
```

Still:

1. Not every HTTP field uses structured fields.
2. Never apply a structured-fields encoder to `Set-Cookie` or `Content-Disposition` simply because they also have parameters.
3. **Business validation and authorization** remain necessary: a valid boolean/integer does not mean the caller has permission to change policy.
4. Libraries/parsers/serializers must follow the spec and handle limits and duplicates properly.
5. Test both valid and invalid data per field definition.

**Structured parsers** beat string concatenation, yet application policy still determines which fields are emitted and which values are permitted.

## 34. Log Injection: CRLF Is Not Only Dangerous on the HTTP Wire

Request headers like `User-Agent`, `Referer`, or `X-Forwarded-For` may be written to audit/logs:

```javascript
// Needs review if the logger prints raw single-line text.
logger.info("agent=" + req.headers["user-agent"]);
```

If the value contains newlines or misleading text, a text-based logging system can suffer **log line forging**, corrupting incident investigations or dashboards.

Defenses:

- Structured logging with an explicit data field, never concatenating raw log lines.
- Escape/encode control characters at the appropriate log sink.
- Truncate/limit size before logging.
- Never log `Authorization`, cookie/session secrets, reset tokens, or sensitive data.
- If logs are displayed in a browser, use `textContent`/HTML output encoding.
- If logs are sent to a search/query system, preserve data/query separation at that sink.

**Do not share a single generic "remove CRLF" helper for both HTTP and logs** when requirements differ. In HTTP header values, controls should usually be rejected; in logs, you may want to **record a clearly escaped representation** for investigation without letting data create fake lines.

## 35. Response Splitting via Proxies and Normalization Layers

An application might believe it validated properly in the controller, yet responses pass through several components:

```text
Application logic
       |
       v
HTTP framework header API
       |
       v
Reverse proxy / ingress
       |
       v
CDN / cache / WAF
       |
       v
HTTP/1.x, H2, or H3 client
```

Points to inspect:

- Proxies adding/removing/overwriting `Location`, `Set-Cookie`, or security headers.
- H2/H3-to-H1 reserialization and field validity.
- Duplicate fields being combined or handled differently.
- `Content-Length`/`Transfer-Encoding` framing handled by the HTTP stack.
- Percent-decoding/normalization potentially happening at the gateway before the app.
- Caches storing responses under keys missing tenant/cookie/Origin.
- Differing header size limits and truncation across hops.

A `safeHeaderValue()` unit test is necessary, yet **insufficient** when headers are actually added or rewritten at the proxy/edge. Integration tests across a representative deployment path are required.

**Do not manually write HTTP framing via string concatenation** in apps or proxy plugins when standard-compliant protocol/header APIs exist.

## 36. HTTP Request Headers Can Cause Injection in Two Ways

From the server's perspective, request headers pose two distinct risks:

1. **Wire/proxy parsing issue**: a malformed request causes HTTP components to interpret differently. This is a protocol parser/framing flaw, potentially related to request smuggling.
2. **Application trust issue**: the app accepts a valid header yet **uses it as trusted data** in another sink: `Host` into a reset link, `User-Agent` into HTML, `X-Forwarded-*` into audit identity.

Example:

```text
Untrusted request header "X-Display-Name"
             |
             v
App reads req.headers
             |
             v
Returns HTML error page: "<p>" + header + "</p>"
             |
             v
Reflected XSS/HTML injection if unencoded
```

Even if the HTTP parser rejected CR/LF, the **HTML sink still needs output encoding**, and browser URL sinks still need URL policy.

This is the overarching principle of the injection module: **data safe for parser A is not automatically safe for parser B**.

## 37. Header Size, Performance, and Quotas

A field value can be character-valid yet still too large. Systems must limit:

- Length of **each field** per use case.
- Number of header fields.
- Total size of request/response header sections.
- Cookie count and cookie size.
- Number of redirects/chains if emitting sequential `Location` headers.
- Number of custom metadata fields.
- Length of filenames/URIs/CSP policies if dynamically generated.
- Memory/CPU used to parse/serialize header values.
- Limits at reverse proxies, CDNs, and upstream/downstream services.

Servers/proxies have default limits, yet applications should enforce explicit **business limits** for data they actively place into headers.

For example, for a report title, a 80-code-point limit and fixed extension are much safer than taking a multi-kilobyte document title and stuffing it into `Content-Disposition`.

If a header is rejected/truncated by a proxy, client behavior can become inconsistent; test failure cases and never rely on truncation as a security control.

## 38. Caching Systems and Response Splitting: Why Can Impact Spread?

A response with broken field boundaries can affect more than just the current caller:

- Shared caches/CDNs may store responses under a **cache key**.
- Headers like `Cache-Control` or `Vary` control how content is shared.
- A response containing an improper `Set-Cookie` or `Location` can affect other clients if passing through a flawed cache.
- Some HTTP intermediaries have rules differing from the application server.
- An error/redirect page might be cached unexpectedly if policies conflict.

This is why risk severity must be evaluated along the **proxy/cache transmission path**, not just from a payload adding a field in a test environment.

**Do not conclude cache poisoning** merely because a request produced a marker in a response. You must understand the cache key, caching eligibility, controls, and cross-user impact.

Defense remains **preventing input from altering header semantics**, configuring cache/security headers per policy, and testing public/private paths accordingly.

## 39. Node.js Unit Tests: Validating Tokens and Filename Encoding

Assuming the helpers from Sections 7 and 17 are exported from a separate module:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

test("custom header token only accepts an approved alphabet", () => {
  assert.equal(safeAsciiHeaderToken("compact"), "compact");
  assert.equal(safeAsciiHeaderToken("request_42"), "request_42");

  for (const bad of [
    "hello world", "a;b", "a\r\nX-Marker: demo",
    "a\r", "a\n", "a\0b", "Đà Nẵng", "",
    null, [], {}, "x".repeat(65)
  ]) {
    assert.throws(() => safeAsciiHeaderToken(bad));
  }
});

test("Unicode filename is expressed using filename-star", () => {
  const actual = reportDisposition("Báo cáo");

  assert.match(actual, /^attachment; filename="download\.txt"; /);
  assert.ok(actual.includes("filename*=UTF-8''"));
  assert.ok(actual.includes("B%C3%A1o%20c%C3%A1o.txt"));
});

test("header filename policy rejects path and controls", () => {
  for (const bad of [
    "../secret", "a/b", "a\\b", "a\r\nb",
    "a\nb", "a\n", "a\r", "a\0b", "", "x".repeat(100)
  ]) {
    assert.throws(() => reportDisposition(bad));
  }
});
```

Testing notes:

- Use only harmless marker strings; do not spin up privileged real servers.
- For Unicode filenames, test **field-specific encoding**, not just seeing Vietnamese text in a raw header string.
- For invalid inputs, the oracle is **throw/reject**, not replace and continue.
- Test the ASCII fallback and server-owned extension separately.
- Test on the actual runtime/library version because Unicode/parser behavior can change across versions.

These tests verify the **helpers**, not whether every controller actually calls the right helper.

## 40. Property-Based Tests: Blocking Control Characters per Contract

A property-based test can generate numerous variants:

```text
Candidate = arbitrary Unicode string with bounded length

If input is accepted as a custom ASCII token:
  - Only [A-Za-z0-9_-]
  - Length in [1, 64]
  - No CR, LF, NUL, TAB, DEL
  - Field structure cannot change

If input is rejected:
  - No dynamic response header written
  - No fallback to raw concatenation
  - No raw input leaked into error headers
```

Test data should include:

- `\r`, `\n`, `\r\n`, and repetitions.
- `\u0000`, `\u001F`, `\u007F`.
- Spaces, tabs, and Unicode.
- `%0D%0A` and case variants.
- `"`, `;`, `,`, `=` which play grammatical roles in some headers.
- Wrong types: number, list, object, null.
- Empty strings and oversized strings.
- Different encodings/normalizations.
- Vietnamese accented text to test fields that **genuinely support standard Unicode**.

**Do not enforce an ASCII-token policy on every header** and assume the system is safer. Policies and properties must match the **type of the field under test**.

## 41. Integration Tests: Observing Real HTTP Headers Without Following Redirects

An application with endpoint `GET /reports/example` can be tested with **Supertest** in Node:

```javascript
const request = require("supertest");
const assert = require("node:assert/strict");

// Assumes app has the route and helpers above.
async function testDownload() {
  const ok = await request(app)
    .get("/reports/example")
    .query({ title: "Báo cáo" });

  assert.equal(ok.status, 200);
  assert.match(
    ok.headers["content-disposition"],
    /filename\*=UTF-8''/
  );

  const rejected = await request(app)
    .get("/reports/example")
    .query({ title: "a\r\nX-Marker: demo" });

  assert.equal(rejected.status, 400);
  assert.equal(rejected.headers["x-marker"], undefined);
}

testDownload();
```

Illustrative example; run under an appropriate test runner, construct `app`, and handle promise/async errors per project conventions. It performs no exploit; the goal is proving the API **does not let data alter field structure**.

Beyond framework tests:

1. Observe **raw headers behind the proxy** and the real response protocol.
2. Check each field appears the right number of times with the right value.
3. Check H1/H2/H3 deployment paths if the app uses multiple protocols.
4. Do not look only at body or status code.
5. Check error responses and redirects.
6. Compare behavior when the request has decoded control chars vs. literal percent sequences.
7. Never automatically follow `Location` to an external URL in the test harness.
8. Block external network egress in local/staging when running negative URL tests.

## 42. Flask Pytest: Valid and Invalid Filenames

For the route in Section 19:

```python
import pytest

def test_filename_unicode_support(app):
    client = app.test_client()
    response = client.get(
        "/reports/example",
        query_string={"title": "Baocao"}
    )

    assert response.status_code == 200
    disposition = response.headers["Content-Disposition"]

    assert "attachment" in disposition.lower()
    assert "Baocao" in disposition

@pytest.mark.parametrize("title", [
    "a\r\nX-Marker: demo",
    "a\nb",
    "a\rb",
    "../secrets",
    "a\\b",
    "a/b",
    "",
    "x" * 100
])
def test_invalid_filename_is_rejected(app, title):
    client = app.test_client()
    response = client.get(
        "/reports/example",
        query_string={"title": title}
    )

    assert response.status_code == 400
    assert "X-Marker" not in response.headers
```

The `app` fixture must be provided by the project; do not assume the snippet is a standalone runnable module. The `"Baocao"` case uses ASCII to test the happy path. True **Unicode tests** must add Vietnamese filenames matching the product's validator, potentially requiring regex adjustment since `\w` does not share the same character set across all titles.

Verify both `Content-Disposition` **on the wire** and filename behavior in browsers if downloading is an important feature.

## 43. Browser Tests: HTTP Headers and Actual Impact

E2E browser tests are useful for:

- `Location`: does the browser actually navigate to the right origin/route?
- `Content-Disposition`: which filename does the browser suggest?
- `Set-Cookie`: how do cookie attributes and session state behave?
- `CSP`: does the browser enforce the policy or only report violations?
- `Content-Type`/`nosniff`: how does the browser process the body?
- `CORS`: how do preflight/actual requests and credentials behave per policy?

Playwright TypeScript example reading only response headers of a local endpoint:

```typescript
import { test, expect } from "@playwright/test";

test("download header is built by the server", async ({ request }) => {
  const response = await request.get(
    "http://127.0.0.1:3000/reports/example?title=report"
  );

  expect(response.status()).toBe(200);

  const disposition = response.headers()["content-disposition"];
  expect(disposition).toContain("attachment;");
  expect(disposition).toContain("filename*=");
});
```

For UI downloads, you can use `page.waitForEvent("download")` and check `suggestedFilename()`. Browsers may sanitize filenames per OS; expected results must reflect target behavior rather than assuming every browser displays the exact header bytes verbatim.

**Run tests only against authorized local/staging instances.** There is no need to navigate to any real external domain to confirm the server emits no out-of-policy headers.

## 44. Testing Behind Reverse Proxies and Multi-Layer Normalization

A strong integration test suite should include these scenarios:

| Layer | Test | Expectation |
|---|---|---|
| HTTP request parser | Query with control chars after URL decode | App rejects or handles per schema |
| Application | Custom token with CR/LF | Rejected before creating dynamic response header |
| HTTP library | Invalid header value | Does not emit unintended field |
| Reverse proxy | H1 response from app | Header framing accurate behind proxy |
| HTTP/2/3 gateway | Header values and field rules | No parser mismatch |
| CDN/cache | Response for private user | No cache mixing/poisoning |
| Browser | UTF-8 `Content-Disposition` | Filename displayed/downloaded per contract |
| CORS | Origin outside allowlist | Not granted unintended data access |
| Login redirect | Out-of-policy return target | No external `Location` |
| Error handling | Invalid header input | Does not leak raw input/stack trace into fields/HTML body |
| Log dashboard | Value with newlines/markup | No forged lines or HTML XSS |
| Runtime upgrade | New HTTP library/framework version | Regression tests preserve behavior |

**In practice, never send raw malformed HTTP requests or resource-exhaustion payloads to production**. Wire/proxy-level tests require controlled environments and bounded datasets.

## 45. False Positives and False Negatives in Header Injection Testing

### False Positives

A test sees the string `X-Marker: demo` inside the response **body** and concludes a response header was injected. That inference is wrong. You must inspect the **parsed header map** or raw HTTP framing, not just text found in the body.

Other confusions:

- Framework logs an exception message containing CRLF notation in escaped form.
- A header line appears inside an **HTML/code block example** on the page.
- Browser DevTools displays a value decoded/normalized by the UI.
- The test harness itself added `X-Marker` to the request/response.

### False Negatives

A test using only `"\r\n"` sees no new field, yet:

- The system has **semantic header injection** via `;`, `,`, or URI grammar.
- Another controller manually concatenates headers bypassing the helper.
- A header is modified at the proxy or CDN after the application.
- Input is **decoded one more time** downstream.
- The header API blocks CRLF, yet `Location` still has an open redirect.
- Tests ran only on HTTP/2 while an HTTP/1.x path is vulnerable.
- The flaw occurs only on file downloads/login/error handling, not the tested endpoint.

Accurate conclusions must trace **source → sink → serializer → field semantics → client/proxy behavior**.

## 46. Case Study: Downloading Reports with User-Specified Names

### 46.1. Background

An application lets users save report titles in Vietnamese and download text files. The first version manually constructed:

```javascript
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + report.title + '.txt"'
);
```

`report.title` comes from the database and was previously editable by users.

### 46.2. Problem Analysis

1. A value in the DB is **not automatically trusted** for HTTP header grammar.
2. A quoted parameter was concatenated raw without checking `"`, controls, paths, or filename length.
3. Unicode lacked stable serialization across browsers/clients.
4. If the HTTP framework rejects invalid chars, the endpoint throws an error instead of serving the file — still an availability/UX issue.
5. If another layer manually serializes headers, framing flaws can have further impacts.
6. File downloads may contain sensitive data; `Cache-Control` and authorization must be controlled separately.

### 46.3. Improved Design

```text
Report title in DB
        |
        v
Server checks owner/tenant and report access
        |
        v
Title validation + Unicode NFC
        |
        v
Server decides extension/content type
        |
        v
Content-Disposition builder:
  fallback filename="download.txt"
  filename*=UTF-8''...
        |
        v
Framework HTTP header serialization
        |
        v
Browser download
```

If the report title is invalid per policy, use a **server-determined constant default name** or return a clear error; never silently strip characters and never use the raw value as a path.

### 46.4. Regression Tests

| Test | Expectation |
|---|---|
| `Baocao` | File downloads with valid name |
| `Báo cáo` | Valid `filename*`, browser displays Unicode as supported |
| `a"b` | Rejected or handled via dedicated policy, without breaking parameters |
| `a\r\nb` | Rejected, no new field created |
| `a\nb` / `a\rb` | Rejected |
| `../secret` or backslash path | Rejected per filename policy |
| Title exceeding quota | Rejected/fallback per contract |
| Duplicate response fields | No undesigned fields emitted |
| Download from another tenant | 403/404 per authorization, file not served |
| Error response | No unencoded raw title in HTML/headers |
| H1/H2 behind proxy | Valid and consistent headers |
| Multi-platform browsers | Reasonable filename, no path leaked |

### 46.5. Lesson

**Proper SQL parameterization when saving a title does not guarantee proper HTTP header encoding when downloading the file.** Every time data enters a new parser, apply **field-specific serialization**, validation, and permission checks at the point of use.

## 47. Common Misconceptions

### "Once CRLF is removed, any header is safe"

No. `Location` still needs URL policy, `CSP` has directive grammar, `Set-Cookie` has cookie attributes, `Content-Disposition` has quotes/Unicode/paths, and `Cache-Control` has caching semantics.

### "HTML escaping is how you encode headers"

No. HTML entities belong to the HTML parser. Header fields require their own grammar/serializers.

### "Percent-encoding the entire string is enough"

No. Percent-encoding carries meaning per specific URL/extended parameter grammar. It does not verify a destination or change authorization.

### "HTTP/2 doesn't use CRLF so there is no header injection"

No. Field validity, semantic injection, and proxy conversion still require evaluation. H1/H2/H3 have different wire representations, yet application header policy remains critical.

### "Node/Spring/Flask reject newlines automatically so validation isn't needed"

No. Runtimes may reject control chars yet still accept values that are **byte-valid and semantically wrong**; meanwhile, code may use different proxies/low-level libraries.

### "Download filenames are just UI, unrelated to security"

No. `Content-Disposition` requires proper serialization, filename policy, extension/media type controls, and must never turn filenames into unintended filesystem paths.

### "`Set-Cookie` can be joined like ordinary list headers"

No. Multiple `Set-Cookie` fields must preserve separate semantics rather than being comma-joined like some list headers.

### "Data stored via prepared statements is safe for headers"

No. User-stored data remains untrusted to the HTTP serializer; re-validate at the sink.

### "A marker in the response proves response splitting"

No. You must observe the marker as an **actual field on the wire or in the parsed header map**, not text in the body/logs.

### "Disabling the network prevents header injection"

No. Header injection is primarily a **data → HTTP metadata** trust boundary, requiring no external network beyond the app's own targets. Network policy is a separate impact-reduction layer.

### "Log injection and header injection have the exact same fix"

Not entirely. Header values generally reject controls; logs may need structured escaping to preserve evidence without allowing forged log lines.

## 48. Codebase Review Process

1. **Inventory header sinks**: `setHeader`, `res.set`, `addHeader`, cookie APIs, redirect APIs, response builders, reverse proxy rules.
2. **Inventory sources**: query/path/body, upload filenames, databases, queues, API integrations, HTTP request headers, logs, and agent/tool outputs.
3. **Verify field names** are selected by code/allowlists.
4. **Attach field-specific contracts**: enum, URI, cookie, filename, CSP, Content-Type, integer, structured list...
5. **Eliminate raw concatenation** of header lines/values, replacing with typed builders or framework APIs.
6. **Reject controls** and enforce size limits right at field entry.
7. **Check URL policies** for `Location`, `Link`, `Refresh`, `Host`-derived URLs, and CSP sources.
8. **Check Cookie/CORS/cache/security policies**, never letting callers grant themselves permissions.
9. **Check `Content-Disposition`** for Unicode, quotes, paths, extensions, and browser compatibility.
10. **Check status/method/body semantics** on redirects, avoiding unintended forwarding of sensitive POST bodies.
11. **Evaluate decoding/normalization steps**, ensuring validation runs on the actual value entering the sink.
12. **Evaluate H1/H2/H3 and proxy/CDN behavior**, especially rewrites and duplicated fields.
13. **Add unit/integration/browser regression tests** per field and real flow.
14. **Check error paths** do not reflect raw input into headers, HTML, logs, or email.
15. **Measure resource limits**, oversized headers, cookie counts, redirect counts, and concurrency.
16. **Re-review when upgrading frameworks/runtimes/proxies**, never assuming all defaults remain identical.

For automated code review, searching for `setHeader`/`Content-Disposition`/`Location` is only the first step; you need **taint analysis from source to actual value**, including inside helpers named "safe."

## 49. Header Encoding Implementation Checklist

- [ ] Distinguished **header name**, **field-value syntax**, and **wire framing**.
- [ ] Never manually concatenated `Field: value\r\n` strings to build HTTP responses.
- [ ] Header names are decided by code/allowlists; callers cannot select arbitrarily.
- [ ] Data is checked for **type, length, controls, and semantics** before setting headers.
- [ ] Rejected CR, LF, NUL, and out-of-policy controls; never only matched visible `"\\r\\n"`.
- [ ] Avoided using HTML escape or URL encoding as a generic "header sanitizer."
- [ ] Avoided silently deleting newlines and continuing with out-of-contract data.
- [ ] Header tokens/enums are validated with explicit grammars/allowlists.
- [ ] `Content-Disposition` uses a builder/serializer supporting quoted filenames, Unicode, and `filename*`.
- [ ] Filenames cannot become filesystem paths or dictate dangerous extensions.
- [ ] `Location` accepts route IDs/configured targets, or URIs after parsing and origin/path checks.
- [ ] `Set-Cookie` uses a cookie API with `Secure`/`HttpOnly`/`SameSite`/`Path`/`Domain` policies.
- [ ] Multiple `Set-Cookie` headers are never joined into one comma-separated field.
- [ ] `Content-Type` is determined by the server and uses `nosniff` where appropriate.
- [ ] `Cache-Control`/`Vary` are determined by cache policy and data permissions.
- [ ] CSP directives and CORS allowed origins cannot be overridden out of policy by requests.
- [ ] `Link` headers and URL-bearing fields are built from trusted URLs or allowlists.
- [ ] `Host`/`X-Forwarded-*` from clients are never trusted without a proxy trust policy.
- [ ] Credentials/tokens/raw PII are not placed into response headers or logs unnecessarily.
- [ ] HTTP/1.x and HTTP/2/3/proxy conversions are tested for actual field validity.
- [ ] Limits exist on total header size, field length, field count, and cookie count.
- [ ] Unit tests cover CR, LF, CRLF, NUL, controls, Unicode, quotes, semicolons, and wrong types.
- [ ] Integration tests verify exact headers/status and absence of unintended fields.
- [ ] Browser tests verify filenames, cookies, CSP, CORS, and redirects functionally.
- [ ] Error responses do not print raw input into HTML/headers and do not expose parser exceptions.
- [ ] Log viewers handle escaped/structured input to avoid log forging and HTML XSS.
- [ ] Regression tests run when changing HTTP libraries, reverse proxies/CDNs, or protocol config.
- [ ] Changes to security/cache/cookie policies are reviewed as privilege changes.

## 50. Relation to Other Injection Classes

Header encoding is an example of **untrusted data being interpreted by a parser or grammar as control syntax**. Defensive techniques must fit the context:

| Class | Sink / Parser | Primary Defense |
|---|---|---|
| **Header/CRLF injection** | HTTP field framing and field grammar | Reject controls, typed fields, header serializers |
| **Open redirect** | `Location` / navigation URL | Route ID, URL parse, origin/path allowlist |
| **XSS / HTML injection** | Browser HTML/JS/DOM | Contextual output encoding, safe DOM APIs |
| **SQL injection** | Database SQL parser | Prepared statements, bind values |
| **NoSQL injection** | Filter/update operators | Schema/DSL allowlist |
| **OS command injection** | Shell command parser | Avoid shell concatenation; use executable/argv |
| **Argument injection** | CLI option grammar | Option allowlist, validate operands |
| **LDAP injection** | LDAP filter/DN grammar | Filter arguments, DN builder |
| **XPath/XQuery injection** | XML expression evaluator | Variable binding, query templates |
| **Template injection/SSTI** | Server template engine | Trusted template sources, context data |
| **XML/XXE** | XML entity/DTD processor | Reject DTD/external entities, resource limits |
| **Prompt injection** | LLM/agent/tool orchestration | Source separation, tool schemas, authorization |

A single request string can traverse a **URL parser**, **HTTP header serializer**, **browser HTML parser**, and **application logs** in the same flow. Each parser has **different rules/permissions**. Safety at one sink does not guarantee safety at the next sink.

## 51. Summary

**Header encoding** in web applications means keeping a clear boundary between **application-controlled HTTP metadata** and **untrusted data**. CR/LF are especially critical for header line presentation in HTTP/1.x and systems that may serialize improperly; however, merely blocking CRLF **is not enough** if a field value still lets callers alter the semantics of cookies, redirects, CSP, CORS, or cache policy.

The defensive order should be: **define per-field contracts → validate type/size/control chars → construct values per grammar via dedicated APIs → let the HTTP framework serialize → verify across real proxies/clients**. For Unicode filenames, use proper `Content-Disposition`/`filename*` mechanisms; for `Location`, use URL/route policies; for `Set-Cookie`, use cookie APIs.

Testing must prove **no unintended fields appear, no out-of-policy privilege/caching/navigation changes occur, valid values still work properly, and invalid ones fail safely**. That is how Header encoding is treated as part of context-aware injection prevention, rather than a single-character replacement trick.
