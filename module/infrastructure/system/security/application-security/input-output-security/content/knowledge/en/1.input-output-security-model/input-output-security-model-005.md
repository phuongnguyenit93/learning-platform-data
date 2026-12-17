# The Goal Is to Keep Data as Data Rather Than Code

This lesson falls within the scope of `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, in the chapter **Input Output Security Model**. The goal of this scope is to design controls for untrusted data entering and leaving an application. We must clearly distinguish **input validation**, **canonicalization**, **sanitization**, and **output encoding** in the exact HTML, JavaScript, URL, or JSON context. These controls help reduce the risk of injection and XSS, handle uploaded files safely, and limit data leakage through logs, APIs, and shells.

The overarching principle is: **data provided by users or external systems must continue to be treated as data and must never inadvertently become syntax or executable commands**. A character string can be harmless in plain text yet dangerous when concatenated into an SQL statement, shell command, JavaScript code, or HTML attribute. Therefore, there is no single "input cleaning" function usable everywhere. Controls must be tied to where the data is used.

## 1. Tracking data across trust boundaries

Applications typically receive data from forms, URLs, cookies, webhooks, uploaded files, message queues, databases, or third-party services. Data already stored in a database can also become untrusted: it may have been created by an older version of the application, imported from an external source, or modified by a lower-privileged account.

Treat data as untrusted whenever it crosses a boundary that the application does not fully control. Labeling it "stored in database" or "passed frontend" does not make data safe. Frontend validation primarily improves user experience; the server must still enforce all security and business rules.

A typical processing flow consists of the following steps:

1. **Ingestion and parsing:** limit request size, verify content type, use an appropriate parser, and reject malformed structures.
2. **Representation normalization:** convert data to the canonical form consistently used by the application, avoiding multiple representations for the same value.
3. **Validation:** check type, length, value range, format, and business rules on the canonicalized representation.
4. **Processing via safe APIs:** use query parameters, filesystem APIs, and process APIs that separate data from command syntax.
5. **Context-aware data output:** serialize data in the proper format and encode at the point where data enters HTML, JavaScript, URLs, or another syntactic context.
6. **Restriction and logging:** apply least privilege, resource limits, structured logging, and strip secrets from logs.

These steps complement each other. Validation does not replace output encoding; output encoding does not replace parameterized queries; HTML sanitization does not make a string safe to run in a shell.

## 2. Distinguishing four core techniques

| Technique | Question to answer | Purpose | Example |
|---|---|---|---|
| Input validation | Is this value permitted under the data and business contract? | Accept data with valid type, domain, and limits | Age is an integer within an allowed range; country code belongs to the supported list |
| Canonicalization | Are there multiple ways to represent the same value? | Convert data to canonical representation before comparing or validating | Unicode NFC normalization; URL-decode exactly once at the parser boundary |
| Sanitization | If a portion of structured content must be kept, which parts are allowed to exist? | Remove or transform disallowed structures under a specific policy | Allow a set of text-formatting HTML tags using an HTML sanitizer |
| Output encoding | Which syntactic position is the data about to be placed into? | Prevent data characters from being interpreted as syntax by the target interpreter | Encode text when rendering into an HTML text node |

### Input validation: checking the data contract

Validation determines whether data meets field and business requirements. Prefer **allowlists**: clearly describe valid types, formats, lengths, value ranges, and choice sets. Denylists frequently miss new variants and struggle to cover every representation of malicious data.

For example, a `displayName` field might accept a Unicode string up to 80 code points long, containing no control characters and not consisting solely of whitespace. A `role` field should accept a value from the server-supported set of roles rather than trusting a role name sent by the client. For monetary amounts, check numeric type, precision, limits, and units; do not accept an arbitrary string and silently coerce it.

Validation should check both structure and semantics. A syntactically valid email address does not prove the sender owns that address. A validly formatted product code still requires access permission and existence checks. Authorization rules must be enforced on the server, on the specific resource and action.

Illustrative example in JavaScript:

```js
function validateDisplayName(value) {
  if (typeof value !== "string") {
    throw new Error("displayName must be a string");
  }

  // Limit early to avoid processing an oversized input.
  if (value.length > 256) {
    throw new Error("displayName exceeds input limit");
  }

  const normalized = value.normalize("NFC").trim();
  const hasControlCharacter = /[\u0000-\u001F\u007F]/u.test(normalized);

  const codePointLength = Array.from(normalized).length;

  if (
    codePointLength < 1 ||
    codePointLength > 80 ||
    hasControlCharacter
  ) {
    throw new Error("displayName is invalid");
  }

  return normalized;
}
```

This is only an example for a specific field. Character rules must suit actual languages and business needs; do not apply a regex restricted to ASCII letters to international usernames. Also do not use validation to mechanically strip all special characters: quotes, `<`, or `&` can be valid data in some fields. They must be handled safely where used.

### Canonicalization: unifying representation

Two strings can look identical yet have different byte or code point representations. A path can be URL-encoded, contain dots, or use separators in multiple ways. If a filter checks one form while a downstream component interprets another form, an attacker can bypass the control.

Canonicalization converts data to a canonical form before applying comparisons and related rules. For example:

- Normalize Unicode according to a consistent policy, such as NFC, when business logic needs to compare Unicode strings.
- Parse URLs with a URL library rather than manually splitting strings; decode exactly once at the boundary responsible for decoding.
- Normalize paths using filesystem APIs before verifying that the path lies within a permitted directory.
- Normalize letter case only when field semantics specify case-insensitive comparison.

Processing order must be explicitly designed. Raw size can be checked first to limit resources, followed by canonicalization, and then validation on the canonicalized value. Do not repeatedly decode a value across multiple layers. For example, if a proxy layer has already decoded a URL, the application layer should not decode it again using a different rule. Double decoding can turn an apparently harmless string into a separator or path segment with special meaning.

Canonicalization does not equate to sanitization. Unicode normalization does not strip HTML code; path normalization does not prove the user has permission to read the file; lowercasing does not make an SQL statement safe. After normalization, the application must still validate and use safe APIs.

### Sanitization: keeping structured content under policy

Sanitization is appropriate when the product intentionally allows users to provide a subset of structured content, such as articles with bold formatting, links, or lists. Instead of writing custom regexes to strip suspicious strings, use a maintained sanitizer library capable of parsing HTML into a syntax tree and applying an allowlist to tags, attributes, and URL protocols.

A sanitizer policy must clearly define:

- Permitted tags, such as `p`, `strong`, `em`, and `ul`.
- Permitted attributes on each tag; disallow event attributes such as `onerror` or `onclick`.
- Accepted URL protocols; strip executable protocols or those inappropriate for the product.
- How to handle malformed syntax, unusual nested elements, and unrecognized attributes.
- How to update the library and test when the policy changes.

Example using DOMPurify on the browser side for rich-text HTML content:

```js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

contentElement.innerHTML = cleanHtml;
```

This example assumes the application has configured and updated DOMPurify appropriately for the deployment environment. Check URL policies and library configuration according to the documentation for the version in use. Only insert sanitizer output into the exact HTML context supported by the library. Do not use `cleanHtml` as an SQL statement, JavaScript, shell command, or arbitrary URL content.

If the product only needs to display text, keep the text as plain text and use `textContent` or a template engine's auto-escaping mechanism. Sanitization increases complexity because the application must maintain an allowed sub-language; use it only when formatted content truly needs to be supported.

### Output encoding: protecting per target context

Output encoding converts characters with syntactic meaning into forms that the target interpreter treats as data. Encoding must happen close to the output point, after the application has identified the exact context. The same string can require different encoding in HTML text, HTML attributes, JavaScript, URLs, or JSON.

Do not write one generic escape function and use it for every context. Use template engines and libraries capable of context-aware encoding, or browser APIs that avoid source-code string concatenation.

## 3. Choosing handling by output context

### HTML text and HTML attributes

When rendering data such as names, comments, or titles in HTML content, let the template engine auto-escape and do not disable escaping for untrusted data. In the DOM, `textContent` puts a string into a text node without parsing it as HTML:

```js
nameElement.textContent = userSuppliedName;
```

If a value must be assigned to an HTML attribute, use fixed attribute names and appropriate DOM APIs. Do not construct attribute names from untrusted data, do not assign data to event-handling attributes like `onclick`, and do not concatenate strings to build HTML tags. When using templates, ensure data is inside a quoted attribute and encoded properly for the attribute context.

A dangerous example is directly concatenating a username into a markup string and assigning it to `innerHTML`. Characters meant to be data can close the attribute or create new elements, causing the browser to parse them into executable structures. For regular text, `textContent` is the simpler and safer choice.

### JavaScript

Do not concatenate user data into JavaScript code, expressions, variable names, or inline script blocks. The preferred approach is to load data through a JSON API and handle it as JavaScript values:

```js
const response = await fetch("/api/profile");
if (!response.ok) {
  throw new Error("Failed to load profile");
}

const profile = await response.json();
nameElement.textContent = profile.displayName;
```

`JSON.stringify()` produces valid JSON, yet inserting the result directly inside a `<script>` tag still requires handling HTML parser specifics. The sequence `</script>` can terminate the script element at the HTML layer even if it appears inside a JavaScript string. Therefore, avoid embedding untrusted data into inline scripts. If architecture strictly requires embedding, use a verified serializer designed specifically for the HTML-script context; do not manually concatenate `JSON.stringify()` and assume it is enough.

### URLs and navigation attributes

URLs have multiple components with different encoding rules. Use URL APIs to build URLs and encode individual query parameters, rather than encoding or concatenating an entire URL string with an arbitrary function:

```js
const target = new URL("/search", window.location.origin);
target.searchParams.set("q", userSearchTerm);
searchLink.href = target.toString();
```

If users are permitted to supply a destination URL, check `protocol` and potentially `origin` or hostname against the product's allowlist. Simply encoding characters is insufficient to prevent open redirects or URLs using dangerous protocols. For example, a URL may be syntactically valid yet disallowed from redirecting outside trusted domains. If a URL is inserted into HTML as a string, it must still be encoded for the HTML attribute context after passing URL policy checks.

### JSON

When returning API data, use the framework's JSON serializer and set the proper `Content-Type: application/json; charset=utf-8`. Do not build JSON via string concatenation:

```js
res.status(200).type("application/json").json({
  displayName: profile.displayName,
  accountId: profile.publicAccountId
});
```

JSON serialization ensures valid JSON structure and keeps values as data. However, JSON is not a universal output encoding for all locations. A client may receive valid JSON and then insert a field into `innerHTML`; XSS can still happen on the client side. The client must continue selecting output APIs matching the usage context.

Do not automatically return entire ORM objects or internal records. Create DTOs/response schemas with an allowlist of fields, check read permissions per field, and strip tokens, passwords, internal keys, personal data, or unnecessary operational details.

## 4. Keeping data separate from commands and interpreters

Output encoding protects certain display contexts. For other interpreters, the preferred control is an API that separates data from syntax.

### SQL and database queries

Do not concatenate input values into SQL statements. Use prepared statements or parameterized queries so the driver sends the statement and values as two separate parts:

```js
const result = await db.query(
  "SELECT id, display_name FROM users WHERE email = ?",
  [email]
);
```

Placeholders and parameter syntax depend on the driver or library. For table names, column names, or sort directions that cannot be passed as parameter values, choose from an application-defined allowlist; do not insert client-sent strings directly. Validation remains useful for checking email format and business rules, but parameterization is the mechanism that keeps values separate from SQL syntax.

### Shell and OS processes

Avoid constructing a shell command string by concatenating parameters from users. If an external program must be called, prefer APIs that run an executable with a separate argument list and disable the shell:

```js
import { execFile } from "node:child_process";

execFile(
  "image-converter",
  [inputFilePath, outputFilePath],
  { shell: false, timeout: 10_000 },
  (error) => {
    if (error) {
      // Log controlled error code; do not return internal details to client.
    }
  }
);
```

The executable name should be fixed or chosen from an allowlist. Arguments still need validation against the invoked program's contract; separating arguments prevents the shell from interpreting semicolons, pipes, or command substitution characters as shell syntax, but does not automatically guarantee the target program handles every argument safely. Do not let users arbitrarily control command-line flags, execution paths, or environment variables. Apply timeouts, resource limits, and least OS privileges to the process.

### Logs and system observability data

Logs are also a risky output. If data containing newlines or control characters is written verbatim, an attacker can forge additional records or hinder analysis. If tokens, passwords, cookies, API keys, or excessive personal data are logged, logs become a data leakage point.

Prefer structured logging with fixed field names; use loggers with serializers that handle control characters, limit lengths, and avoid recording secret contents:

```js
logger.warn({
  event: "login_failed",
  accountId: publicAccountId,
  reasonCode: "INVALID_CREDENTIALS"
});
```

Do not log passwords, access tokens, refresh tokens, session cookies, secret keys, or entire request bodies by default. If needed for investigation, log correlation identifiers and categorized error codes. Log read permissions, retention periods, encryption at rest/in transit, and deletion workflows are also part of data control.

## 5. Handling uploaded files as untrusted data

Filenames, extensions, MIME types, and file contents are all controlled by the sender to varying degrees. Do not trust extensions or `Content-Type` headers in requests alone to decide a file is safe. An upload workflow must combine multiple layers:

1. Limit request size, file size, file count, and processing time.
2. Check extensions against the feature's allowlist; verify MIME and file signatures with an appropriate library. These checks are supporting signals, not absolute proof.
3. Parse contents with an up-to-date parser running in a restricted-privilege environment with limits on CPU, memory, time, and decompressed size.
4. Assign a random server-generated storage filename; do not use the raw user filename as a filesystem path.
5. Store outside the web root or in separate storage; disallow execution of uploaded files. Provide downloads only through an access-controlled endpoint.
6. Consider malware scanning or content disarm and reconstruction when file type and risk level require it.

For paths, canonicalize using filesystem APIs and verify the result remains inside the permitted root directory. Do not rely on simple string checks like `includes("..")`, because separators, encodings, and OS rules can differ. The storage directory must be protected from arbitrary symlink creation; a one-time path check does not eliminate all race conditions if another process can alter directory structure between check time and open time.

When returning files to the browser, set the proper `Content-Type`, consider `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`. HTML, SVG, or formats that can contain active content require separate delivery policies, such as serving from an isolated origin. Never render uploaded content directly as trusted HTML.

## 6. Common mistakes and fixes

| Mistake | Why it is unsafe | Proper handling |
|---|---|---|
| Validate only on the frontend | Requests can be sent directly to the API | Repeat necessary checks on the server and enforce authorization at the resource |
| Use one escape function everywhere | Each parser has different syntactic rules | Encode at the sink per exact context; use safe APIs |
| Strip special characters from all inputs | Corrupts valid data and still misses attack variants | Business allowlist validation, parameterization, and context-aware encoding |
| Decode URLs multiple times | Data can change meaning after passing filters | Designate a single layer responsible for decoding; canonicalize consistently |
| Use regex to clean HTML | HTML has nested syntax and complex parser rules | Use a parser-based HTML sanitizer with an allowlist |
| Assume `JSON.stringify` is always safe in script tags | The HTML parser has its own script-closing rules | Avoid inline scripts; use JSON APIs or safe serializers for embedded contexts |
| Concatenate strings into SQL or shell | Data can be interpreted as command syntax | Prepared statements; process APIs with separate arguments |
| Trust client-sent filenames and MIME | Metadata can be spoofed and contents can be malicious | Multi-layer checks, server-side renaming, separate storage, and bounded processing |
| Log entire requests | Can allow log forging or secret leakage | Structured logging, select necessary fields, mask or strip sensitive data |

## 7. Testing and completion criteria

Testing must trace both the data path and the target context. For each input field, identify the source, parser, canonicalization step, validation rules, storage location, and all sinks that may receive that value. Test at least the following cases:

- Wrong-type, empty, oversized, out-of-range values, control characters, or overly deep structures.
- Equivalent Unicode representations and encoded URL/path forms; confirm the application normalizes and decodes under a single consistent rule.
- Strings with special characters rendered literally in HTML text and valid attributes without creating executable elements or attributes.
- Rich-text HTML retaining only tags, attributes, and protocols on the allowlist.
- Queries with data containing quotes still handled as parameter values; input cannot alter SQL statement structure.
- Process arguments containing shell characters still passed as a single data argument; users cannot select executables or disallowed flags.
- Files with mismatched extensions, MIME, or signatures; oversized files, archives with anomalous decompressed sizes, and disallowed files.
- Logs that do not allow forged entries via newlines and do not contain tokens, passwords, or sensitive data outside policy.
- API responses containing only role-permitted fields; clients rendering string fields with safe APIs.

You can self-review a data flow with these questions:

1. Where does the data come from and where is the trust boundary?
2. Which layer parses and decodes the data? Is there a risk of repeated decoding?
3. Which canonicalized value is used for validation, comparison, and authorization?
4. Is data passed via parameters or APIs separate from syntax?
5. Is the final sink HTML text, an HTML attribute, JavaScript, URL, JSON, SQL, shell, filesystem, or log?
6. Is there a dedicated serializer, encoder, sanitizer, or API for that exact sink?
7. Are appropriate size, time, access control, and retention policies in place?

## Conclusion

Keeping data as data requires proper control at every stage. Canonicalization unifies representation; validation decides whether a value fits the contract and business logic; sanitization keeps only permitted structures when the product needs formatted content; output encoding protects data in a specific display context. For SQL, shells, filesystems, logs, and APIs, use structured APIs, separate data from syntax, limit privileges, and output only necessary fields. No single cleaning step solves every type of injection; secure design comes from understanding the exact parsers and sinks that data passes through.
