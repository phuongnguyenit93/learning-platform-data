# Allowlist of Permitted Formats

## Objectives and Scope

An allowlist of permitted formats is a practice of explicitly defining the data structures a field or endpoint accepts, and rejecting every input outside that contract. Instead of trying to guess all dangerous strings, the application specifies valid data types, syntax, value domains, and business rules upfront. This approach reduces the attack surface and makes API behavior predictable and testable.

This lesson belongs to the **Input validation** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain focuses on designing controls for untrusted data entering and leaving an application; distinguishing input validation, canonicalization, sanitization, and context-aware output encoding for HTML, JavaScript, URLs, or JSON. Those controls help prevent injection, XSS, unsafe file handling, and data leaks via logs, APIs, or shells.

In this lesson, "format" is understood broadly: data types, syntactic patterns, allowed value sets, object structures, size limits, and cross-field rules. A string can match a regex yet remain semantically invalid; a well-formed value does not guarantee the sender is permitted to use it. Therefore, an allowlist must be part of a server-side input verification workflow alongside business checks and authorization.

## 1. An allowlist is an input contract

For each endpoint, clearly define:

- **Data source**: path, query string, header, cookie, form, JSON, multipart upload, or asynchronous message.
- **Type and structure**: string, integer, decimal, boolean, array, object, or a specific domain type.
- **Permitted syntax**: for example UUID, slug, postal code, ISO 8601 date, or an enum set.
- **Value domain**: length, numeric range, element count, nesting depth, units, and time limits.
- **Business rules**: for example, end date not before start date, positive quantity, valid status within the order lifecycle.
- **Extra data policy**: reject or ignore undeclared fields; never let extra fields accidentally update privileged data.

For example, a label creation endpoint may accept a Unicode string up to 60 characters, non-empty after applying published whitespace rules. An order status update endpoint accepts only one of `pending`, `approved`, or `cancelled`. These two fields need two different allowlists; there is no single "safe string" expression suitable for every input.

An allowlist must match the purpose of the field. Do not impose an ASCII-letters-only pattern on personal names, addresses, or multilingual content if the business requires Unicode. Conversely, do not accept arbitrary Unicode strings for a technical identifier that should only permit lowercase letters, digits, and hyphens.

### 1.1. Distinguishing syntax, semantics, and authorization

Three questions must be handled separately:

1. **Syntax**: does the data follow the format? For example, `2026-12-12` has the shape of an ISO date.
2. **Semantics**: does the value actually make sense in the business domain? For example, February 30 is not a valid date; a negative quantity is invalid for a stock receipt operation.
3. **Authorization**: is the current actor allowed to use that value on this resource? For example, a well-formed UUID can still point to someone else's profile.

Regexes usually address only part of syntax. Standard parsers or libraries read structure; business checks verify meaning; authorization checks access permissions. Do not merge these three concerns into a single string check.

### 1.2. Value allowlists and format allowlists

Value allowlists fit when the set of values is finite and stable, such as status enums or transaction type codes. Format allowlists fit when many values can be valid as long as they follow a grammar, such as UUIDs, slugs, or decimals with at most two digits after the decimal point.

| Allowlist type | Example | Primary control |
| --- | --- | --- |
| Finite value set | `draft`, `published`, `archived` | Exact comparison against a server-defined enum. |
| Syntactic pattern | UUID, slug, order ID | Parser or full-string check against an explicit grammar. |
| Data structure | JSON object with `name` and `quantity` | Schema covering types, required fields, extra fields, and nesting limits. |
| Numeric/date domain | Quantity from 1 to 1000; date in the future | Parse into the proper type, then check bounds and business rules. |
| Managed identifier list | Partner ID or supported country code | Look up in a server-managed catalog and verify current status. |

Do not confuse "looks validly formatted" with "accepted by the system." An alphanumeric partner code matching the pattern must still exist, be active, and be permitted within the current tenant.

## 2. Designing allowlists by data type

### 2.1. Strings and identifiers

For strings, specify minimum length, maximum length, whitespace policy, Unicode handling, and character sets appropriate to the purpose. For a URL slug, you might allow only ASCII lowercase letters, digits, and hyphens between segments. For a display name, you generally need accented letters, characters from multiple scripts, and valid punctuation.

Example of a simple grammar for a technical slug:

```text
slug := lowercase-letter-or-digit (lowercase-letter-or-digit | '-')*
```

In implementation, beyond checking the grammar, also bound length, reject empty slugs, avoid leading/trailing hyphens if required by the rules, and check duplicates after applying normalization rules. Never use a slug as proof of access permission.

For case-insensitive usernames or identifiers, explicitly define case-folding and Unicode normalization rules before checking uniqueness. Avoid arbitrarily using locale-dependent lowercasing across all languages. For sensitive identifiers, consider script policies and protection against visually confusable characters; display names should still preserve the form chosen by the user.

### 2.2. Integers, decimals, and money

Do not use loose type casting to convert arbitrary strings into numbers. Runtimes may interpret `"12abc"`, empty strings, exponent notation, thousand separators, or out-of-range values differently. Specify the numeric format in the API protocol, parse strictly, and then verify bounds and precision.

For example, if an API accepts a positive integer quantity, the contract can require an unsigned ASCII digit string, then parse it into an integer and check that it is between `1` and the business limit. If an API accepts monetary amounts, specify the unit and number of decimal places. Use a decimal type or integer minor units (e.g., cents) instead of binary floating-point numbers to avoid rounding errors.

Do not guess decimal separators by locale on machine-to-machine APIs. A client sending `1,25` might mean one point two five or one thousand two hundred fifty. Choose a single format, document it clearly in the API contract, and return an error if data deviates from that format.

### 2.3. Dates, times, and time zones

Calendar dates, instants, and durations are different concepts. Choose the corresponding input type:

- Date without time of day, e.g., date of birth: use a date type such as `YYYY-MM-DD` and verify the calendar date exists.
- Global instant: require an ISO 8601 timestamp with an offset or `Z`, parse into an instant, and store in UTC by convention.
- Local appointment time: requires date, time, and an IANA time zone such as `Asia/Ho_Chi_Minh`; do not assume the server time zone.
- Duration: use explicit units such as seconds or minutes, with bounds.

Do not validate dates with regex alone. The string `2026-02-31` matches `YYYY-MM-DD` but is not a valid calendar date. Use a strict parser and verify round-trip conversion or use a calendar-aware date type. For timestamps with offsets, validate the offset and business rules such as booking windows, deadlines, or past-date restrictions.

### 2.4. Email addresses, phone numbers, and addresses

Email formats involve far more rules and valid edge cases than common short regexes handle. Use a maintained library to parse according to product requirements, bound length, and verify the address through a code or link verification flow. Checking that an email has valid syntax does not prove the mailbox exists or that the sender owns it.

Phone numbers should be parsed with a region/country-aware library and normalized to a uniform storage representation such as E.164 when appropriate. Do not simply strip characters and guess country codes. Postal addresses vary by country; if structure is needed, collect appropriate fields and use maintained reference data. Do not impose a single country-specific regex on global users.

### 2.5. Enums, states, and server-managed choices

For fields with a finite value set, compare strictly against server-defined enums. Do not accept approximate values, prefixes, or unknown values and silently fall back to a default state. If a client sends an unsupported state, return a structured validation error.

Even a valid enum must be checked in context. For instance, `approved` may be a valid system state, yet ordinary users must not be able to transition an order directly into that state. A server-side state machine must decide which transitions are permitted from the current state and whether the actor has permission to perform them.

## 3. Structural allowlists for JSON and forms

For JSON, use a standard parser and a schema validator. The schema should define types, required fields, optional fields, string/number/array bounds, object depth, and the policy for undeclared properties.

For example, a product creation payload may allow only:

```json
{
  "name": "Water bottle",
  "quantity": 12,
  "category": "accessories"
}
```

The corresponding contract may specify that `name` is a Unicode string from 1 to 100 characters after whitespace rules, `quantity` is an integer from 1 to 1000, and `category` belongs to a server-managed enum. If `price`, `ownerId`, `isPublished`, or `role` are not in the schema, automatic binding mechanisms must never be allowed to update these fields.

For nested objects, define separate schemas for each object and bound element count, nesting depth, and total size. Avoid overly permissive schemas like "all properties are strings" or letting clients send an arbitrary object bound directly into an internal model. For partial-update APIs, clearly distinguish missing fields, `null`, empty strings, and default values.

**Reject or ignore extra fields?** For public APIs or sensitive operations, rejecting undeclared fields generally helps catch buggy clients and reduces mass assignment risk. Some extensible protocols may need to ignore extension fields; if so, document this clearly and ensure extra fields are never bound to business objects.

HTML forms, hidden fields, and query parameters also require server-side validation. `required`, `maxlength`, `type="number"`, or JavaScript checks only improve user experience; they can be bypassed by sending requests directly.

## 4. URLs, redirects, and routing parameters

A URL is a structure consisting of scheme, authority/host, port, path, query, and fragment. Do not validate URLs with a generic regex or by merely checking that a string starts with `https`. Parse with a standard URL library, then check each component according to its purpose:

- For external links, allow only required schemes, typically `https`; reject `javascript:`, `data:`, or unsupported schemes.
- For redirects, prefer accepting an internal destination key and mapping it to a server-managed URL. If an absolute URL is needed, check origin/host against an exact allowlist.
- For integration callback URLs, store registered URLs and match origin/path per policy; do not allow clients to pick arbitrary hosts.
- For query parameters, validate each value against its schema; do not use a raw query string to build commands or queries.
- For path segments, encode each segment via appropriate APIs and validate after the routing parser has handled encoding.

Host allowlist checks must avoid naive suffix matching. For example, checking `endsWith("example.com")` can accept `attackerexample.com`. Compare the parsed hostname for exact equality, or apply subdomain rules with explicit dot separators and a consistent IDN policy.

Do not treat a URL allowlist as sufficient XSS protection. A permitted URL in an `href` attribute still needs to be placed into HTML via auto-escaping templates or safe DOM APIs. Allowlists control navigation targets; output encoding protects the rendering syntax.

## 5. Filenames, MIME types, and upload content

For uploads, clients can freely specify filenames, extensions, and `Content-Type`. Those values are merely hints and do not prove content format. A file with a `.jpg` extension can contain other data; a submitted MIME type can be forged.

An upload policy should combine multiple layers:

1. Allow only the file types the feature actually needs, based on a server-managed list.
2. Check the extension against an allowlist after processing the filename with an appropriate library; do not rely on the client-declared extension as sole proof.
3. Check the MIME type and content signature (magic bytes) as additional signals; use specialized parsers to verify structure when risk requires it.
4. Limit file size, file count, decompressed size, entry count, and processing time.
5. Generate random storage names or server-issued IDs; keep the original name as controlled metadata and encode it when displayed.
6. Store outside the web root or in isolated storage without direct execution; enforce authorization on the download endpoint.
7. Quarantine or scan files according to risk; keep parsing libraries updated and handle parser errors safely.

For archives, block path traversal, absolute paths, symlinks, and duplicate entry names. After path normalization, verify every entry remains within the intended extraction directory. Limit total decompressed size to mitigate archive bombs.

Do not write a custom magic-byte list and assume it completely verifies a complex format. For example, office documents, images, and PDFs can contain active content or structures; inspection rigor must match how the application processes, displays, and shares files.

## 6. Canonicalization before applying allowlists

Canonicalization brings equivalent representations into a single uniform form for comparison and validation. This step is critical when data involves Unicode, percent-encoding, separators, casing, or multiple representations.

A safe pipeline should specify the parser and processing order for each protocol:

1. Enforce size limits and reject malformed encoding.
2. Parse at the exact protocol layer using standard libraries; do not split raw strings manually when a parser exists.
3. Decode exactly once according to protocol rules. Do not loop URL decoding or HTML decoding to "keep cleaning until safe."
4. Apply required canonicalization per field semantics, such as Unicode NFC or numeric format normalization.
5. Validate the allowlist on the canonical representation and perform semantic checks.
6. Use that exact verified representation for lookups, comparisons, and subsequent operations; avoid letting later layers re-parse under different rules.

Not every field should be normalized the same way. Lowercasing may fit case-insensitive usernames, but not passwords or free-form content. Trimming whitespace may be a good policy for a name field, but may alter meaningful data in another field. Every transformation must be documented and consistent.

Unicode NFC helps canonically equivalent combining sequences share the same representation, but it does not eliminate confusable characters. Two visually identical letters from different scripts can still have different code points. If identifiers require anti-spoofing, add script-restriction policies or confusable detection; do not silently substitute characters in display names.

For example, with a path parameter containing a resource ID, let the router parse the path segment exactly once, reject malformed encoding or invalid separators, normalize according to resource ID rules, and then check the grammar and enforce authorization. Do not decode a second time in the service layer, as that could introduce `/` or `..` sequences not checked by the router.

## 7. Allowlists do not replace output encoding and safe APIs

A value that passes an allowlist can still cause harm if used in the wrong context. A valid product name may contain quotes; a valid URL may contain characters requiring encoding when rendered; a valid slug string still must not be concatenated into a SQL query.

| Destination | Required control |
| --- | --- |
| HTML text/attribute | Auto-escaping template engine or DOM APIs like `textContent`; never concatenate directly into `innerHTML`. |
| JavaScript | Avoid embedding input into code; pass data via JSON/API and use an appropriate serializer if embedding is necessary. |
| URL | Parse the URL, check scheme/host against an allowlist, and encode each component; handle separately when rendering in HTML. |
| JSON | Use a JSON serializer and exact `Content-Type`; return only permitted fields. |
| SQL | Prepared statements / parameterized queries; column names or sort directions must map from an allowlist enum. |
| Shell | Prefer dedicated APIs; if spawning a process, pass separate arguments via a non-shell API and restrict executables/options. |
| Log | Structured logger, escape control characters, and mask tokens, cookies, passwords, and sensitive data. |

Sanitization is only appropriate when the application intentionally permits a subset of structured content, such as rich-text HTML. In that case, use a maintained sanitizer library configured with an allowlist of tags, attributes, and protocols. Do not use regexes to strip strings like `script`, quotes, or angle brackets as a substitute for output encoding.

## 8. Example of allowlist-based validation implementation

The example below illustrates an endpoint receiving a slug and a quantity. The parse/schema functions are illustrative names; in real applications, use maintained parsers and validators.

```ts
const slugPattern = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

function parseCreateRequest(body: unknown) {
  if (body === null || typeof body !== "object" || Array.isArray(body)) {
    throw validationError("body_must_be_object");
  }

  const input = body as Record<string, unknown>;
  const allowedKeys = new Set(["slug", "quantity"]);
  for (const key of Object.keys(input)) {
    if (!allowedKeys.has(key)) {
      throw validationError("unknown_field");
    }
  }

  if (typeof input.slug !== "string" || input.slug.length > 48) {
    throw validationError("invalid_slug");
  }
  const slug = input.slug;
  const slugMatch = slug.match(slugPattern);
  if (!slugMatch || slugMatch[0] !== slug) {
    throw validationError("invalid_slug");
  }

  if (typeof input.quantity !== "number" || !Number.isInteger(input.quantity)) {
    throw validationError("quantity_must_be_integer");
  }
  if (input.quantity < 1 || input.quantity > 1000) {
    throw validationError("quantity_out_of_range");
  }

  return { slug, quantity: input.quantity };
}
```

This example illustrates several principles: the body must be an object; unknown fields are rejected; the slug must match the entire string; and quantity must be an integer within the allowed domain. In practice, enforce body size limits at the HTTP layer before parsing JSON, use a consistent schema validator, handle errors in the API's standard format, and verify authorization before creating the resource.

Do not use the regex above as a template for every string. Regexes fit short, stable, bounded grammars; for emails, URLs, dates/times, complex Unicode, or file formats, specialized parsers and libraries are usually safer and more accurate.

## 9. Common mistakes when designing allowlists

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Blocking only a few "dangerous" strings | Misses encoded variants, Unicode, or alternative syntax. | Define a valid grammar/enum and reject everything else. |
| Unanchored regexes | A string with a valid substring plus trailing garbage is accepted. | Use a parser or full-input match; bound length. |
| Complex unbounded regexes | Can cause ReDoS when crafted input triggers backtracking. | Prefer linear-time parsers, simple regexes, size limits, and timeouts. |
| One pattern for all fields | Blocks valid data or accepts data unsuitable for its purpose. | Design allowlists per field semantics and endpoint. |
| Validating only in the browser | Direct requests bypass the checks. | Re-validate on the server before business operations. |
| Regex-only checks for dates/URLs/emails | Syntax matches, yet value is meaningless or destination is unsafe. | Parse with standard libraries, then enforce semantics and policies. |
| Trusting upload extensions or MIME types | Actual content can differ from client declarations. | Combine allowlists, signatures, parsers, bounds, and isolated storage. |
| Normalizing after validation but before use | Downstream components see a different value from what was validated. | Enforce parse/normalize/validate ordering and use the canonical value consistently. |
| Allowing extra JSON fields to bind to entities | Clients can update privileged properties (mass assignment). | Allowlist schemas, input DTOs, and explicit per-field mapping. |
| Assuming valid input equals safe output | Data can still trigger XSS, injection, or log forging at sinks. | Encode contextually and use safe query/process APIs. |

## 10. Testing allowlists

For every field, test both accepted data and data that must be rejected. Do not test only a single valid example and a single trivial invalid example.

Test categories to include:

- Boundary values: empty, whitespace-only, minimum length, maximum length, and one unit over the limit.
- Type mismatches: `null`, boolean instead of number, object instead of string, decimal instead of integer.
- Syntax errors: out-of-grammar characters, prefixes/suffixes, trailing newlines, extra separators, and truncated strings.
- Unicode: accented characters, NFC/NFD forms, confusable characters, control characters, and characters outside allowed scripts if script policies apply.
- Encoding: malformed percent-encoding, double encoding, encoded separators, and invalid charset sequences.
- Structure: extra fields, missing required fields, oversized arrays, overly deep objects, and duplicate keys where parsers may encounter them.
- Semantics: nonexistent dates, out-of-range numbers, deprecated enums, and referenced IDs that do not exist or are inactive.
- Authorization: valid ID belonging to another user/tenant; valid enum state that the actor is not permitted to transition into.
- Resources: oversized bodies, extremely long strings, CPU-intensive regex inputs, excessive item counts, and oversized archives.

For example, with a slug, beyond a valid `san-pham-moi`, test `-san-pham`, `san-pham-`, `san--pham`, uppercase letters if only lowercase is allowed, spaces, slashes, newlines, and strings exceeding the length limit. For dates, test both valid leap days and nonexistent dates. For redirect URLs, test exact host matches, spoofed suffix hosts, disallowed schemes, and unexpected relative URLs.

Property-based testing or fuzzing can help discover unusual inputs for parsers and validators. Keep size limits active during fuzzing; record acceptances, rejections, processing times, and unexpected errors. Never let internal exceptions or stack traces become public responses.

## 11. Reviewing an allowlist

When reviewing an endpoint, step through these questions in order:

1. What business purpose does this field serve, and who is permitted to send it?
2. Where does the data originate, which parser interprets it, and at which layer are request limits enforced?
3. Are grammar, enum, type, length, value domain, and cross-field rules fully specified?
4. Is canonicalization needed? If so, is the order of parsing, decoding, and normalization consistent across proxies, routers, applications, and storage?
5. Are the parser or libraries maintained? Are regexes simple, full-string anchored, and size-bounded?
6. How are extra fields and invalid values handled? Is there any mass assignment risk or fallback to a high-privilege value?
7. After validation, does the server verify state and authorization on the target resource?
8. By what context-safe mechanisms does the data reach HTML, JavaScript, URLs, JSON, SQL, shells, files, or logs?
9. Are there tests for boundaries, Unicode, encodings, semantically invalid values, unauthorized IDs, and resource limits?

Completion checklist:

- [ ] Every input field has a schema/grammar or enum defined according to its purpose.
- [ ] The server parses and validates data; client-side checks only support user experience.
- [ ] Limits on size, length, element count, nesting depth, and processing time are placed at appropriate layers.
- [ ] Values are checked on parsed and canonicalized representations under an explicit policy.
- [ ] Regexes, if used, are simple, size-bounded, and verify the entire string.
- [ ] Syntactic checks, business semantics, and authorization are enforced independently.
- [ ] Extra fields cannot update privileged attributes.
- [ ] Uploads are checked for content type, signature/parser, and limits; storage names are server-generated.
- [ ] Output is contextually encoded; SQL/processes/logs use safe APIs.
- [ ] Tests cover valid, invalid, boundary, Unicode, encoding, authorization, and resource exhaustion cases.

## Conclusion

An allowlist of permitted formats turns input requirements into a concrete contract for each field and endpoint. That contract must describe types, grammar, value domains, structure, and business rules, and be enforced on the server after proper parsing and canonicalization. Regex is only a tool for simple grammars, while complex formats should rely on specialized parsers or libraries. A value that passes an allowlist still requires authorization checks and must be handled through safe APIs or context-aware output encoding at every point of use.
