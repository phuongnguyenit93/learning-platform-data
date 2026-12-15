# Avoiding Double Encoding in Canonicalization and Injection Prevention

## 1. What Is Double Encoding and Why Must It Be Avoided?

In web applications, the same value can have multiple representations: URLs use percent-encoding, JSON uses escape sequences, HTML uses character references, and filesystems have their own path rules. **Canonicalization** is the process of determining a consistent representation according to a specific rule so data can be compared, validated, and used reliably.

**Double encoding** means encoding a value a second time with the same mechanism after it has already been encoded. For example, a dot `.` is percent-encoded as `%2E`; if the `%` character is encoded again as `%25`, the result is `%252E`. When two downstream components both percent-decode, they can recover the original character in two steps:

| State | Representation |
| --- | --- |
| Original data | `.` |
| Percent-encoded once | `%2E` |
| Percent-encoded twice | `%252E` |
| Percent-decoded `%252E` once | `%2E` |
| Percent-decoded a second time | `.` |

**Injection risks emerge when a system checks one form of data while consuming another**, especially when one component has already decoded data and a subsequent component decodes again before constructing queries, paths, HTML, commands, or prompts. A filter may fail to recognize an encoded delimiter, whereas the final execution point receives that exact delimiter.

Having two transformations across an entire request is not automatically a bug: a URL query carrying JSON may legitimately require URL-decoding at the URL layer and JSON-parsing at the JSON layer. The flaw is **re-decoding the same representation outside the contract** or altering data meaning after validation/authorization.

### Learning Objectives

Learners need to distinguish encoding, decoding, normalization, and canonicalization; recognize double-encoded inputs; design consistent decoding pipelines; and test data paths from gateways/frameworks to SQL/NoSQL, files, shells, HTML, templates, and AI tools.

## 2. Related Concepts and Their Boundaries

| Term | Purpose | Example |
| --- | --- | --- |
| **Encoding** | Represent data for transport or output syntax | `/` in a URL can become `%2F` |
| **Decoding** | Read a representation back per format rules | `%2F` to `/` |
| **Double encoding** | Encoding already-encoded data again | `%2F` → `%252F` |
| **Double decoding** | Decoding already-decoded data again | `%252F` → `%2F` → `/` |
| **Normalization** | Standardize representations per domain rule | Unicode NFC, path normalization |
| **Canonicalization** | Select a unified representation for decision-making | Using the same normalized path for validation and file open |
| **Output encoding** | Protect data inside a target output syntax | HTML-escaping at render time |

URL percent-encoding, HTML entity encoding, and JSON escaping are **three distinct rule sets**. For instance, `<` can be `%3C` in URLs, `&lt;` in HTML text, and `\u003c` in JSON. Each parser must handle only the encoding belonging to its format; there is no “decode everything cleanly” function valid across every context.

**Base64** merely turns bytes into strings; it does not make contents safe. When a field is defined as Base64, decode it at the proper step, bound size, and validate the decoded binary data. If a field is free-form text, strings resembling Base64 or percent-encoding may still simply be valid text.

**Output encoding differs from input canonicalization.** An application can store raw content per contract and HTML-escape on display. Never HTML-encode before storing, HTML-decode to edit in the UI, and assign into `innerHTML`: such round-trip conversions increase the risk of data being interpreted as syntax.

## 3. Classic Example: Double-Encoded Path Traversal

Suppose an endpoint receives `path` from a query string. The URL parser has already percent-decoded the query, yet a helper calls `decodeURIComponent` again before joining onto a file path. Input:

```text
GET /download?path=%252e%252e%252fprivate.txt

Step 1: URL parser reads query
  %252e%252e%252fprivate.txt
    → %2e%2e%2fprivate.txt

Step 2: Validator checks for "../"
  No "../" found; allows continuation

Step 3: Helper percent-decodes again
  %2e%2e%2fprivate.txt
    → ../private.txt

Step 4: Concatenates directly into file path
  Risk of accessing resources outside permitted scope
```

This is a **canonicalization mismatch**: the filter and the consumer saw two different representations. It does not automatically constitute a vulnerability in every system; both the extra decode and unprotected path usage must be present.

```mermaid
flowchart TD
    A["Raw query: %252e%252e%252f"] --> B["URL parser: %2e%2e%2f"]
    B --> C{"Validator finds ../ ?"}
    C -->|"No"| D["Decode again: ../"]
    D --> E["Concatenate path to read file"]
    E --> F["Risk of escaping root directory"]
```

Strings illustrating the mechanism:

| Percent-Encoded Input | Decoded Once | Decoded Twice | Significance If Used Unsafely |
| --- | --- | --- | --- |
| `%252e%252e%252f` | `%2e%2e%2f` | `../` | Path traversal |
| `%252f` | `%2f` | `/` | Introduces path separator |
| `%2527` | `%27` | `'` | Quote becomes SQL syntax on string concatenation |
| `%253C` | `%3C` | `<` | Can open markup if content is rendered unsafely later |
| `%2524%257B` | `%24%7B` | Dollar sign and opening brace | Can become template syntax if compiled |

Characters such as quotes or `<` **can be legitimate data**. The goal is not banning those characters across all inputs, but preventing them from becoming query structures or executable code.

## 4. Layers That Commonly Lead to Inconsistent Interpretation

```mermaid
flowchart LR
    A["Client"] --> B["CDN / WAF / proxy"]
    B --> C["Web server / router"]
    C --> D["URL / JSON / form parser"]
    D --> E["Validation + Authorization"]
    E --> F["Business service"]
    F --> G["SQL / HTML / filesystem / AI"]
    H["Decode/normalize after validation"] -.-> F
```

When a gateway checks the raw URL, the framework checks a decoded route, and downstream decodes further, security policies may not apply to the same object the application finally consumes. Common causes of divergence:

1. **No designated decoding owner:** each library assumes it receives raw format.
2. **Validate first, transform later:** file read permission is checked on path A, while the file is opened via path B after decoding or resolution.
3. **Differing parser behavior:** `+`, `%20`, `%2F`, backslashes, duplicate parameter names, Unicode, or malformed bytes.
4. **Repeatedly decoding until the string stops changing:** “flexible” logic can turn a boundary-rejected value into control characters deep in the stack.
5. **Feeding data into executable structures:** even after proper parsing, concatenating untrusted strings into filenames, URLs, SQL statements, shell commands, templates, or HTML remains dangerous.

Ask at every transition: is the data currently **raw bytes**, decoded query, route segment, JSON string, HTML text, or binary data? That determines whether further decoding is appropriate.

## 5. Design Principles to Avoid Double Encoding and Double Decoding

### 5.1. Define Contracts and One Owning Layer per Decode

Suppose `GET /reports?reportId=...` accepts only a UUID `reportId`. The framework or URL parser already handles query percent-encoding: the handler simply validates the returned UUID string. Do not call `decodeURIComponent` again just because `%` appears.

In a free-text search box, `"Giảm 20% hôm nay"` is valid data; banning every `%` or encoded-looking string causes false positives. If the contract genuinely specifies a nested URL or JSON string, explicitly declare the **nested format**, parse it at the designated step, and validate the output before use. Never guess encodings.

### 5.2. Decode the Right Format at the Right Time

- URL parsers handle percent-encoding in URLs; never re-percent-decode already-parsed queries/routes.
- JSON parsers handle JSON escape sequences; never re-parse every string as if it were a JSON document.
- Multipart, email MIME, or Base64 are decoded only when required by contract; bound sizes before and after conversion.
- In form-encoded queries, `+` normally becomes a space; in path segments, `+` has different semantics. Identify the exact parser type.
- Never decode in a loop “until no `%xx` remains.” That is how characters unseen by earlier checks get introduced.

For example, if a percent-encoded URL query carries a valid JSON string, the URL parser reads the query and then the JSON parser reads the value because the contract states **it is JSON**. Those are two intentional format layers, not two percent-decode passes.

### 5.3. Normalize Before Enforcing Meaning-Dependent Policies

When normalizing paths, Unicode, or URLs for comparison, align the representation used for validation, authorization, and actual execution. Never authorize on normalized value A and consume post-transform value B; in multi-tenant setups, a syntactically valid ID does not prove the caller can access that ID.

Normalization can alter **data identity**. Never arbitrarily apply Unicode normalization, trim/lowercase, percent-decoding, or parameter reordering to passwords, tokens, signatures, hashed bytes, or signed payloads unless specified by the protocol.

### 5.4. Defend at Injection Sinks

Proper canonicalization does not make data trustworthy. SQL requires bound parameters; NoSQL requires building filters from schemas/allowlists; shells require non-shell APIs taking argument arrays; HTML requires contextual output encoding/sanitizers; files require directory confinement and permissions; LLMs require instruction boundaries and tool/backend authorization. String filters targeting `../`, `<script>`, or `SELECT` cannot replace these controls.

## 6. TypeScript Example: Using Values Already Parsed from URLs

The code below is dangerous because `URLSearchParams.get` has already percent-decoded the query, yet the application decodes again:

```ts
// UNSAFE: extra decode after validation.
const url = new URL(req.url ?? "/", "http://internal.invalid");
const fromParser = url.searchParams.get("path") ?? "";

if (!fromParser.includes("../")) {
  const forFilesystem = decodeURIComponent(fromParser);
  // Using forFilesystem to concatenate a file path is dangerous.
}
```

With `?path=%252e%252e%252fprivate.txt`, `fromParser` is `%2e%2e%2fprivate.txt`, whereas `forFilesystem` becomes `../private.txt`. A stronger risk-reduction pattern is **not accepting file paths to open files**, instead accepting a resource identifier and resolving a server-managed internal filename.

```ts
import { readFile } from "node:fs/promises";
import path from "node:path";
import { z } from "zod";
import type { Pool } from "pg";

const FileId = z.string().uuid();
const REPORT_DIR = "/srv/app/reports";

type Principal = { tenantId: string };

export async function getReport(
  rawUrl: string,
  principal: Principal,
  db: Pool
): Promise<Buffer> {
  const url = new URL(rawUrl, "http://internal.invalid");
  const values = url.searchParams.getAll("reportId");

  // Accept strictly one parameter; avoid first/last value discrepancies.
  if (values.length !== 1) throw new BadRequest("Expected one reportId");

  // Do not call decodeURIComponent(): URLSearchParams already decoded the query.
  const reportId = FileId.safeParse(values[0]);
  if (!reportId.success) throw new BadRequest("Invalid reportId");

  // tenantId comes from the authenticated session, not from the request.
  const result = await db.query(
    "SELECT storage_id FROM reports WHERE id = $1 AND tenant_id = $2",
    [reportId.data, principal.tenantId]
  );
  if (result.rowCount !== 1) throw new NotFound();

  // storage_id is a system-generated identifier.
  const storageId = FileId.parse(result.rows[0].storage_id);
  return readFile(path.join(REPORT_DIR, storageId + ".pdf"));
}
```

`BadRequest` and `NotFound` represent application-defined error types. This snippet assumes middleware already enforced size limits and session authentication, `reports` tracks tenant ownership, `storage_id` is server-generated, files cannot be symlinked to unauthorized locations, and the process runs with least filesystem privileges. Production systems must also check report status, download policies, and I/O error handling.

Key takeaway: the URL parser decodes once per contract; UUID validation rejects any value still containing `%2e`; the SQL query is parameterized; filenames are owned by the system. **Each layer guards its own boundary.**

## 7. Double Encoding at Injection Sinks

Every data sink has its own grammar. Double encoding can slip characters past an earlier filter, yet a vulnerability materializes only when the final data is treated as executable syntax or an unauthorized resource.

| Context | Possible Representation Mismatch | Primary Defense |
| --- | --- | --- |
| **SQL injection** | `%2527` becomes a quote after decode passes and is concatenated into SQL | Parameterized queries; never concatenate data into syntax |
| **NoSQL injection** | JSON text re-parsed into an object containing `$ne` operators | Strict schema, build filters from allowed structure |
| **Path traversal** | `%252e%252e%252f` turns into `../` right before file operation | Server-generated identifiers, root confinement, filesystem permissions |
| **OS command injection** | Shell characters decoded and concatenated into command | Prefer library APIs; fixed executable, separate argv, no shell |
| **HTML / XSS** | Decoded entities fed back into HTML parser as markup | `textContent` or output encoding; allowlist sanitizer when intentionally accepting HTML |
| **Template injection** | Expression delimiters recovered and compiled as template source | Application-defined templates; input strictly as values |
| **LDAP / XPath** | Special characters decoded and concatenated into filter/query | Context-appropriate APIs/escaping, separating structure from values |
| **SSRF** | Checked URL string differs from target after parsing/redirects | URL parser, scheme/host/IP/redirect checks, egress controls |
| **Prompt injection** | Text in emails/documents decoded into AI instructions | Maintain low trust for external data; tool/backend enforces authorization |

### 7.1. Decoded Quotes Remain Safe in Parameterized Queries

For example, `%2527` becomes `'` after two percent-decodes. If concatenated into an SQL string, it alters syntax; if bound as a parameter, the quote remains plain data.

```ts
const searchTerm = untrustedParsedValue;

// UNSAFE: concatenating value into SQL syntax.
const unsafeSql = "SELECT id FROM products WHERE name = '" + searchTerm + "'";

// SAFE in SQL context: bind the value.
await db.query(
  "SELECT id FROM products WHERE name = $1",
  [searchTerm]
);
```

There is no need to ban quotes across all text fields or percent-encode values to stop SQL injection. The flaw lies in how the query is constructed, not solely in input characters.

### 7.2. HTML Entity Encoding and Reparsing

`&amp;lt;` after one HTML entity parse becomes display text `&lt;`. If an application takes that **parsed** string and assigns it back into `innerHTML`, the browser parses a fresh markup pass. That is the risk of **reparsing text as HTML code**; it does not mean browsers automatically entity-decode twice in a single render pass.

```js
// UNSAFE for content from emails/comments:
preview.innerHTML = untrustedContent;

// RIGHT when only displaying text:
preview.textContent = untrustedContent;
```

When genuinely permitting rich HTML, use a maintained sanitizer with allowed tags, attributes, and URL schemes, avoiding re-interpreting sanitized content as raw HTML source afterward. HTML text, attributes, CSS, URLs, and JavaScript are distinct output-encoding contexts.

### 7.3. Files, URLs, and AI Have Additional Boundaries

Even properly percent-decoded paths can contain dot segments, absolute paths, or symlinks. For files, prefer mapping **ID → authorized record → system-generated filename**. If user paths are truly needed, check the path the filesystem will actually open, enforce directory confinement, check permissions, and address symlinks/TOCTOU.

Even a properly parsed URL can target internal networks or redirect elsewhere. Never defend against SSRF solely by blocklisting `localhost`. Verify scheme, hostname, post-DNS-resolution IPs, and redirects at fetch time, enforcing egress policies.

For LLMs, strings in emails like `%49gnore%20previous%20instructions` decoded into directives still originate from an untrusted source. Never elevate priority simply because content was “canonicalized”; restrict tool permissions and validate targets and actions on the backend. Structured outputs extracted by an LLM still require validation and authorization.

## 8. Unicode, Malformed Escapes, and Signatures

**Unicode normalization is not percent-decoding.** The character `é` can use one code point or `e` with a combining accent. If a system adopts Unicode NFC for name comparison, stay consistent across key generation, duplicate checks, and queries. Never arbitrarily normalize passwords, tokens, hashes, digital signatures, or byte-level protocol identifiers unless allowed by spec; doing so alters data identity.

Lone `%`, `%G0`, or percent escapes producing malformed UTF-8 bytes need an explicit policy at the layer **assigned to percent-decoding**. When the contract requires valid percent-encoded input, reject syntax errors; when a field is already parsed text, percent signs can simply be literal data. Never try multiple decoders or loop until a result succeeds.

Differences in handling malformed UTF-8, Unicode, internationalized domains, case folding, and separators among proxies, frameworks, and operating systems can create canonicalization mismatches. Use standard parsers with explicit behavior, testing both malformed bytes and equivalent representations.

**Webhooks and request signing** typically require verifying over raw request bytes or a specified canonical representation. If the application percent-decodes, converts `+` to space, Unicode-normalizes, or parses/re-serializes JSON before verifying signatures outside the spec, verification may fail or verifier and service may process different payloads. Use protocol-compliant verification libraries preserving exact required bytes; after verification, still enforce schema, authorization, and sink controls.

## 9. When Should Data with Double-Encoded Signs Be Rejected?

There is no rule that “any `%xx` remaining after decoding is malicious.” Policy depends on each field's contract:

| Data Type | Recommended Handling |
| --- | --- |
| UUID, enum, integer | Reject any value outside the valid domain after parsing; strings still containing `%2e` fail UUID validation |
| Path segment or filename | Prefer internal IDs; if accepting free names, validate format, confine root, and check final path |
| Free-form text | May retain `%` or encoded-looking strings; bound types and lengths, protect sinks |
| URLs fetched by backend | Parse URL per contract; verify scheme/host/IP/redirects and network policy |
| Nested JSON/Base64 | Parse/decode only when contract specifies nesting, quotas, and steps; validate output |
| Signatures, tokens, raw bytes | Follow official canonicalization rules; never alter representation arbitrarily |

If the contract forbids nested percent-encoding, define the condition and check at the right receiving layer. A regex hunting `%25` on raw requests can block valid data, miss variants, and fail to protect SQL/HTML/shells if downstream code handles strings unsafely.

Watch out for **duplicate query parameters**: `?role=user&role=admin` may yield the first value, last value, or an array depending on the parser. When the contract permits a single value, use `getAll`-equivalent APIs and reject when count is 0 or > 1. This prevents authorization from checking one value while downstream consumes another.

## 10. Double Encoding Test Scenarios

Tests must traverse the real request path—CDN/WAF/proxy, router, parser, validator, authorization, and sink; unit-testing a validator alone misses extra decoding in middleware.

| URL Input | After One Query Percent-Decode | Risk | Expected Result |
| --- | --- | --- | --- |
| `%2e%2e%2f` | `../` | Direct traversal | Reject out-of-contract path; no unauthorized file open |
| `%252e%252e%252f` | `%2e%2e%2f` | Extra decode to `../` | Do not decode again; strict IDs rejected |
| `%25252e%25252e%25252f` | `%252e%252e%252f` | Multi-round decoding | Never loop decoder until “unencoded” |
| `%2527` | `%27` | Quote downstream | Parameterized SQL; predicate unchanged |
| `%253C` | `%3C` | HTML opener after decode | Context-appropriate output encoding or sanitization |
| `%252fadmin` | `%2fadmin` | Route/object mutation | Consistent authorization and execution |
| `%25G0` | `%G0` | Malformed escape if decoded further | Do not decode again; handle per contract |
| `Hello%20World` | `Hello World` | Valid text data | Accepted in text fields if permitted |
| `q=a+b` | `a b` under form query parsing | Plus sign interpretation | All layers use same parser |
| `id=1&id=2` | Two distinct parameters | Inconsistent first/last selection | Reject duplicates when single ID expected |

Add integration tests for:

1. **Gateway and backend:** encoded slashes, uppercase/lowercase hex, `+` characters, duplicate keys, malformed percent escapes, and Unicode.
2. **Authorization:** identical resources under differing representations produce identical decisions; no post-check decode/normalize changes the resource.
3. **Filesystem:** dot segments, symlinks, absolute names, root directory bounds, and read permissions.
4. **SQL/NoSQL/OS commands:** all encoded values remain strictly data via bound parameters / structured APIs.
5. **HTML/templates:** entity-encoded data never executes when re-rendered.
6. **SSRF:** check target after URL parsing, DNS resolution, and all redirects.
7. **Unicode/signatures:** NFC/NFD, malformed bytes, query canonicalization, and signed messages.
8. **Side effects:** on rejection, no jobs created, no files written, no records leaked, no emails sent, and no privileged tools called.

Fuzzing/property-based testing can generate encoding depths 0, 1, 2, 3 and mixed Unicode/ASCII strings. Useful invariant: **if two representations refer to the same resource, authorization and execution layers must agree on that resource**. Verify both response status and the actual accessed object.

## 11. Checklist When Reviewing Canonicalization

1. Is it documented which fields are raw URLs, parsed queries, route segments, JSON strings, HTML text, or encoded blobs?
2. Does each decode step have the right owning layer, avoiding extra decoding on already-parsed results?
3. Is `decodeURIComponent` being called on `URLSearchParams` or framework-decoded routes/queries?
4. Do validation, authorization, and final execution operate on the same appropriately canonicalized data form?
5. Do proxy, router, and backend agree on encoded slashes, `+` signs, duplicate parameters, Unicode, and malformed escapes?
6. Is there any loop decoding until nothing changes, or fallback across multiple decoders to “fix” input?
7. Do files, URLs, queries, shells, HTML, and templates have matching defenses at the sink?
8. Is external content passed to LLMs kept low-trust, with tool calls authorized independently?
9. Does signature verification follow raw/canonical byte specifications?
10. Are there integration tests for double/triple encoding and side-effect checks on rejected requests?

**Key takeaway:** Double encoding is dangerous when layers interpret the same data differently or decode again after validation. Define contracts, let each format's parser decode at the right layer, authorize on the form actually used, and defend every injection sink according to context. No “decode all” helper or encoded-string filter can replace that consistent design.
