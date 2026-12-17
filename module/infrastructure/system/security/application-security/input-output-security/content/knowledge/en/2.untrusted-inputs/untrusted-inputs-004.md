# User data stored in the database

## Objectives

Data written to a database remains untrusted data. A value may have passed validation when the record was created, yet later be read on a different screen, used in a new query, placed into a URL, exported to a file, written to logs, or passed to an operating system process. Each usage point has its own context and security rules.

After this lesson, you can:

- Explain why data retrieved from a database cannot be considered safe merely because it was already stored.
- Distinguish validation, canonicalization, sanitization, and output encoding.
- Choose appropriate controls when rendering data, building API responses, handling files, writing logs, or invoking system commands.
- Identify stored XSS, second-order injection, and data-leakage risks that arise after the time of initial input.

## 1. The database is not a trust boundary

A database is responsible for storing and retrieving data. It does not verify that the contents of every column are safe to place into HTML, JavaScript, URLs, SQL statements, logs, or shell commands.

A record can originate from many sources: user forms, external APIs, mobile apps, bulk import files, synchronization systems, admin tools, older application versions, or a compromised account. Data might also have been created before the system enforced its current validation rules. Therefore, even if the application validated data at write time, components reading that data must still treat it as untrusted input.

For example, a user saves a display name containing HTML tags. When the profile page displays the name using a template's auto-escaping mechanism, the string is rendered as text. If an admin page later inserts the same value into a raw HTML area, that content can become executable code in the browser. The record and value did not change; the usage context changed.

Common scenarios:

| Source or usage | Potential risk |
| --- | --- |
| Stored comment content displayed on another page | Stored cross-site scripting (stored XSS) |
| Stored value concatenated into dynamic SQL in a report | Second-order SQL injection |
| Filename or path retrieved from a record used to open a file | Path traversal or accessing the wrong file |
| User content written into logs | Log injection, log line forging, or sensitive data exposure |
| Data passed into a shell command | Command injection |
| API returning the entire record instead of allowed fields | Exposure of personal information, secrets, or internal data |

**Principle:** evaluate data based on its provenance, access permissions, and current usage context. Being stored in a database does not change its trust level.

## 2. Protecting data across the entire lifecycle

A safe processing flow typically includes the following steps:

1. **Ingestion:** authenticate identity and authorization to perform the action; validate type, format, length, value domain, and business rules.
2. **Canonicalization:** convert data into a consistent representation before comparing or checking representation-dependent rules.
3. **Storage:** use parameterized queries, database constraints, and least-privilege access.
4. **Retrieval:** treat data read from the database as untrusted input, including data created by legacy systems or internal actors.
5. **Usage:** apply measures suited to the destination, such as output encoding when rendering HTML, serialization when producing JSON, or allowlists when selecting SQL column names.
6. **Observability and export:** limit data in logs, reports, and exported files; control read permissions and prevent untrusted content from altering output structure.

No single check replaces all the others. Validation does not replace output encoding; output encoding does not replace access control; HTML sanitization does not make a string safe for SQL or shells.

## 3. Distinguishing four critical techniques

### 3.1. Input validation — verifying input data

Validation determines whether data satisfies the contract accepted by the application. Prefer an **allowlist**: explicitly define valid types, formats, value domains, and limits, rather than trying to enumerate all dangerous strings.

Examples:

- `quantity` must be an integer within the allowed business range.
- `email` must match supported formats and system length limits.
- `sort` may accept only one of `created_at`, `name`, or `price`.
- Comment content has a length limit and must not contain control fields unsupported by the API.

Checks must run on the server side. Browser-side checks help user experience but can be bypassed. Type and length checks also need to be repeated at appropriate boundaries, because legacy data, background jobs, or other APIs may not pass through the same form.

Validation does not mean stripping all special characters. Quotes, brackets, or `<` characters can be legitimate content in names, articles, or code snippets shared by users. Decide what content is valid by business rules, then protect the exact context where it is used.

### 3.2. Canonicalization — normalizing representation

Canonicalization converts equivalent representations into one consistent form so comparisons, checks, and policy enforcement are not fooled by representational differences.

Examples:

- Normalizing Unicode to a uniform form, such as NFC, when business rules require consistent text comparison.
- URL-decoding exactly once at a defined protocol boundary before validating the decoded value.
- Normalizing paths using the platform's path library before confirming they lie inside the allowed directory.
- Normalizing letter casing if an identifier is defined as case-insensitive.

Order matters: define the canonical form to use, canonicalize, and then validate on that canonical form. Avoid repeated decoding across multiple layers. A value like `%252e%252e%252f` can become `%2e%2e%2f` after one decode and `../` after the next. If layers decode inconsistently, checks in an earlier layer can miss values that a later layer interprets differently.

Canonicalization does not make data safe by itself. It only ensures that validation checks and policy enforcement see the same representation.

### 3.3. Sanitization — cleaning content by policy

Sanitization removes or transforms disallowed content within a format that the application intentionally supports. This technique fits when a product needs to accept a subset of structured content, such as rich text allowing certain HTML tags.

If allowing HTML, use a maintained sanitizer library with a real HTML parser and configure explicit allowlists for tags, attributes, and URL protocols. For instance, a product might allow paragraphs, lists, and links, while stripping scripts, event attributes like `onerror`, embedded content, and URLs with dangerous protocols. Do not use simple regular expressions to attempt to filter HTML.

Sanitization must match the exact format. An HTML filter is not a SQL, JavaScript, or shell filter. When the sanitizer policy changes, consider re-processing stored content or applying the new sanitizer upon reading. If storing sanitized HTML, clearly record which policy it conforms to and still insert it only into HTML slots designed to receive that content.

### 3.4. Output encoding — context-aware output encoding

Output encoding transforms syntactically meaningful characters into ordinary data forms for a specific context. The goal is to prevent the interpreter or browser from treating user content as control syntax.

Encoding must be chosen at the **output point**, based on the exact context. HTML encoding cannot substitute for JavaScript, URL, or JSON encoding. Nor should you store pre-HTML-escaped strings in the database for use everywhere: the same data might be rendered in HTML, returned via an API, or placed in an email, and each destination needs different handling.

| Technique | Question to answer | Suitable example |
| --- | --- | --- |
| Validation | Is the value valid according to the business contract? | Accepting `sort` only from an allowed list |
| Canonicalization | Have equivalent representations been brought to the same form? | Normalizing Unicode or paths before checks |
| Sanitization | What safe subset can structured content be restricted to? | HTML sanitizer with tag and attribute allowlists |
| Output encoding | How do we ensure data is interpreted as data in the target context? | HTML-escaping text before rendering in HTML |

## 4. Specific pitfalls when reading data from the database

### 4.1. Stored XSS

Stored XSS occurs when untrusted content is saved and later interpreted by a browser as executable code or structures when another user views the content. The danger is that victims can be administrators or support staff, even though they never entered the malicious data themselves.

Easy-to-miss locations include admin dashboards, data tables, search pages, notifications, preview panes, HTML emails, and moderation screens. Use auto-escaping template mechanisms by default and avoid raw HTML insertion APIs like `innerHTML` unless explicitly required. When only text needs to be displayed in the DOM, use `textContent` or the framework equivalent.

For example, a comment stores the string `Hello <img src=x onerror=alert(1)>`. When displayed as text, the tag is escaped and viewers see only the text content. When inserted directly into HTML, the browser can parse it as an element and execute the event attribute. The same value requires different handling depending on where it is displayed.

### 4.2. Second-order SQL injection

Second-order SQL injection arises when user-controlled data is stored safely, but another workflow reads it back and concatenates that data into dynamic SQL. Using parameters in the initial `INSERT` statement does not protect statements constructed later.

Use prepared statements or parameterized query APIs for all values:

```sql
SELECT id, display_name
FROM users
WHERE account_id = ?;
```

Table names, column names, and sort keywords generally cannot be passed as bind values. If dynamic selection is required, map the input to a fixed list of identifiers defined by the application:

```text
allowedSortColumns = {
  "created": "created_at",
  "name": "display_name"
}

column = allowedSortColumns.get(request.sort)
if column is missing:
    reject request

query = "SELECT id, display_name FROM users ORDER BY " + column
execute query with bound values for all user-supplied data
```

In this example, the part concatenated into SQL can only be a fixed identifier from the allowlist. Never concatenate strings retrieved from the database directly into statements, even if those strings have existed for a long time.

### 4.3. Unauthorized data or overly broad API scope

A query safe from SQL injection can still return data to the wrong user or expose too many fields. When reading a record by ID, verify access permissions for that specific object. Do not assume an authenticated user has permission to view every record.

Create DTOs or response schemas containing only publicly allowed API fields. Avoid serializing entire ORM objects if they might contain private emails, tokens, internal metadata, admin flags, or other sensitive data. Read permissions and allowed field lists must be checked per endpoint and per user type.

## 5. Choosing handling by output context

A string properly protected in one context can still be dangerous in another. Identify where the data will be interpreted before choosing a technique.

| Context | Recommended handling | What to avoid |
| --- | --- | --- |
| HTML text content | Use auto-escaping templates or text-context HTML escaping | Concatenating strings into raw HTML |
| HTML attribute | Place values inside quoted attributes and use attribute encoding; validate URLs separately if attribute is `href` or `src` | Placing data into event attributes like `onclick` or uncontrolled attributes |
| JavaScript | Avoid embedding untrusted data in script code; pass data via API or use a serializer safe for script context | Concatenating strings into JavaScript code, using `eval`, or generating code from data |
| URL | Parse URL with a library, check scheme/host per policy, then encode individual URL components when building URLs | Treating URL encoding as protocol validation; arbitrarily accepting `javascript:` or unlisted hosts |
| JSON API | Use framework JSON serializer and set `Content-Type: application/json` | Manually concatenating JSON strings or using HTML escaping instead of JSON serialization |
| SQL | Use prepared statements for values; allowlists for dynamic identifiers | Concatenating database-stored data into SQL |
| Shell | Avoid calling shells; use process APIs taking a separate argument array | Concatenating data strings into shell commands |
| Log | Use structured logging, enforce length limits, handle control characters, and mask sensitive data | Logging arbitrary content or secrets directly |

### HTML and HTML attributes

In HTML, text and attributes have different parsing rules. Use a template engine with context-aware auto-escaping. For links, in addition to escaping attributes, parse the URL and accept only protocols/destinations permitted by the product. HTML escaping does not turn a malicious URL into a safe URL.

### JavaScript

Do not insert data retrieved from the database into JavaScript code by string concatenation. A more controllable approach is loading data from a JSON endpoint and assigning it to elements using text-only APIs. If embedding data into an HTML document is unavoidable, use a serializer designed specifically for the script position and follow framework rules; standard JSON serialization is not inherently safe when placed directly inside a `<script>` tag.

### URLs

Distinguish validating a URL from encoding URL components. If users are allowed to supply target URLs, parse the URL, restrict protocols such as `https`, and check the host against product policy. When building query strings, encode each value individually using a URL library. Afterward, if the URL is placed inside an HTML attribute, HTML attribute escaping is still required.

### JSON

When returning data through an API, use a standard JSON serializer to handle quotes, slashes, and control characters. Send the proper content type. Clients must continue treating JSON fields as untrusted data when placing them into the DOM, URLs, SQL, or other commands. A valid JSON response does not automatically make the client's usage of its content safe.

## 6. Files and stored content

Filenames, extensions, MIME types, paths, and metadata stored in the database can all be user-controlled. Do not rely solely on filenames or client-sent `Content-Type` to determine file type.

When accepting files:

- Limit size, count, processing time, and decompressed size.
- Validate extensions against an allowlist and verify content type using libraries or file signatures appropriate for supported formats.
- Generate random storage names or server-managed identifiers; do not use client-sent names as physical paths.
- Canonicalize and validate paths after full resolution; ensure the final path stays inside the allowed storage area.
- Store files in an area that cannot be executed directly by the web server; scan for malware when appropriate for the system type and risk.

When serving files for download, verify access permissions for both the record and file object. Set an appropriate `Content-Type`, consider `Content-Disposition: attachment` for content that does not need inline browser rendering, and enable `X-Content-Type-Options: nosniff`. If previewing HTML or complex formats is required, use a sandbox or a separate origin with appropriate security policies.

## 7. Logs, reports, and exported data

Logs are typically read by operators, alerting tools, and analytics systems. Untrusted content can contain newlines or control characters to forge log entries, break formatting, or mislead investigations. Use structured logging, record values as data fields, enforce length limits, and strip or safely represent control characters.

Do not log passwords, access tokens, session IDs, secret keys, or full personal data unless clearly necessary. Mask or reduce detail on sensitive fields; restrict log read access and retention periods. When tracing is needed, prefer correlation identifiers over copying entire request payloads.

When exporting CSV for opening in spreadsheets, check for formula injection risks. A cell starting with characters such as `=`, `+`, `-`, or `@` may be interpreted as a formula by some spreadsheet applications. Use safe export rules appropriate to the target application while preserving valid CSV formatting, and do not assume CSV quoting alone prevents formula execution.

## 8. Example of a safe processing flow

Suppose an application stores user comments. On write, the server checks permission to create comments, limits length, normalizes data according to product text rules, and uses a parameterized query:

```text
body = normalizeText(request.body)
validateLength(body, minimum = 1, maximum = 2000)

execute(
  "INSERT INTO comments (author_id, body) VALUES (?, ?)",
  [currentUser.id, body]
)
```

When reading comments to display, the application still treats `body` as untrusted data. If displaying only text, use the template's default escaping or a text-setting DOM API. If the product allows HTML formatting, apply an HTML sanitizer with a defined allowlist, then display the result in the exact content area designed for sanitized HTML.

If the same comment is returned via an API, use a JSON serializer. If the content is logged, record it as a structured field, limit its length, and mask sensitive info. If the content is used in a SQL statement for reporting, bind it as a value. Each path requires controls matching its destination.

## 9. Testing and review

When reviewing a data flow reading from the database, trace the value from the write point to every read and output point. Do not check only the initial form.

- Find user screens, admin pages, emails, notifications, and previews that display the same data field.
- Check legacy data created by previous versions, file-imported data, and data synced from external systems.
- Look for dynamic SQL queries, filters, reports, search statements, and column names selected from stored data.
- Confirm APIs check per-object authorization and return only allowed fields.
- Test content containing quotes, angle brackets, HTML tags, equivalent Unicode characters, and multi-encoded URL strings.
- Test logs with newlines, control characters, and sensitive data.
- Test files with mismatched extensions and content, path-containing names, large sizes, or anomalous compressed content.
- Test CSVs in the target spreadsheet application to confirm content is not interpreted as formulas.

Key review questions:

1. Who originated this value, under which rule version was it created, and who can modify it?
2. After reading from the database, which interpreter or format is the value passed into?
3. Is there a dedicated library or API for that context?
4. Are there object-level access control checks and output field restrictions?
5. Can legacy data travel through a different processing path than new data?

Document output sinks in the design and test them as independent security boundaries. Validation on input is a useful defensive layer; safety at the time of use determines whether data can cause harm in a specific context.
