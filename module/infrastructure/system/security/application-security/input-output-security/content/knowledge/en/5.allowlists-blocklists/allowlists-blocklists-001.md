# Allowlists Are Suited for Fields with Well-Defined Value Domains

In the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` module, input validation is a critical control layer to prevent untrusted data from altering how an application behaves. For fields with a well-defined value domain, an allowlist is the appropriate choice: the application predefines the accepted values and rejects every value outside that set. This approach is especially useful for fields that control behavior or processing structure such as operation type, status, mode, sort field name, sort direction, export format, method, and resource type.

Allowlists help reduce the attack surface because data can only select from options the application actively supports. However, an allowlist does not replace identity authentication, authorization, canonicalization, parameterized queries, or output encoding. A syntactically valid value on the list may still not be permitted for the current user or may be unsafe when placed into an inappropriate output context.

## 1. What an allowlist is and when to use it

An allowlist explicitly defines the set of accepted values for a field. That set can be finite, such as `asc` or `desc`, or defined by a clearly bounded domain, such as integers from 1 to 100, identifiers following a fixed format, or dates within an allowed business range.

A field with a well-defined value domain typically has one or more of the following characteristics:

- Has a small set of options predefined by the product or protocol, for example `status = pending | approved | rejected`.
- Has a specific data type and numeric range, for example `page` is a positive integer not exceeding a limit.
- Has a standard format that can be clearly described, for example a UUID, a country code from a supported set, or a currency code configured by the application.
- Controls a business branch or structural choice, for example `reportType`, `sortField`, `sortDirection`, `exportFormat`.

An allowlist fits when the application can answer the question: “Which values are actually supported for this field?”. If the answer is simply a small set or a well-defined domain, validate against that exact domain instead of trying to find and strip strings that look dangerous.

| Field | Value domain to define | Typical validation |
|---|---|---|
| `direction` | `asc`, `desc` | Exact match against enum |
| `status` | States in the state machine | Enum and business state transition check |
| `sort` | Field names permitted for sorting | Mapping from public key to fixed column name |
| `format` | `csv`, `pdf`, or product-supported formats | Enum; separate data export authorization check |
| `limit` | Integer from 1 to the system limit | Integer type and min/max |
| `countryCode` | Set of country codes supported by the product | Maintained list and normalization rules |
| `action` | Operations supported by the endpoint | Enum and per-operation authorization |

For free-form text such as comments, display names, or descriptions, an overly narrow character allowlist is usually inappropriate. These fields may need to support multiple languages, punctuation, and Unicode characters. Validate type, length, business rules, and resource limits; handle content appropriately for each sink on output. Do not turn validation into forbidding every character the designer did not anticipate.

## 2. Why blocklists are usually weaker

A blocklist attempts to enumerate values or patterns considered dangerous and then remove or reject them. This approach can be useful as a detection layer or supplementary policy, but it is difficult to rely on as the primary barrier for a control field.

A blocklist commonly fails because:

- It cannot enumerate every representation of harmful data, especially with differing encodings, Unicode, separators, or parsers.
- Filtering rules may only remove one syntactic form, while downstream consumers interpret another form.
- New values or new features may introduce cases not yet added to the blocklist.
- Stripping characters may transform invalid input into another value that the user did not intend to send.
- A string containing no blocked characters can still cause harm when used in the wrong context.

For example, if the `sort` field is used to decide an SQL column, forbidding semicolons or quotes does not guarantee the remaining value is a valid column name. The application should accept only public keys such as `createdAt` and `name`, and map them to server-defined SQL identifiers.

| Approach | How decisions are made | Limitations or strengths |
|---|---|---|
| Blocklist | Reject patterns known to be unwanted | Must anticipate and maintain all variants; easy to miss cases |
| Allowlist | Accept only the defined value domain | Clear, easy to review, and suited for control fields with finite domains |
| Structural validation | Parse then check type, schema, length, and range | Suited for objects or structured text; requires a proper parser and resource limits |

It is not always an either-or choice. A blocklist can be used to detect or block certain known patterns, but the decision to accept data should still be based on schema, value domain, and business rules.

## 3. Define the value domain before writing checks

A good allowlist starts from the feature's data contract, not from an arbitrary regex. Before implementing, determine:

1. **Field meaning:** does this field represent data or control behavior? Does it affect permissions, queries, routing, formatting, or resources?
2. **Data type:** string, integer, decimal, boolean, enum, date, UUID, or an object with a schema?
3. **Valid set or range:** what exact values are supported? Are there min/max limits, lengths, element counts, or a set of choices?
4. **Canonical representation:** is it case-sensitive? Is whitespace allowed? How are encoding and Unicode handled?
5. **Source of truth:** does the value set come from code, managed configuration, a constrained database, or a business catalog? Who is permitted to update it?
6. **Behavior on invalid input:** reject the request, return a validation error, use a documented default, or ignore an optional field? Do not silently alter a value in a way that changes the meaning of the operation.
7. **Additional controls:** after validation, what authorization, state checks, parameterization, encoding, or quotas are still required?

The valid domain must reflect business requirements and be managed as part of the API contract. Do not include values that “seem common” without confirming that the product actually supports them.

## 4. Common allowlist patterns

### Enums and finite choices

For enums, match exactly against the defined values. Do not automatically accept case variants or whitespace unless the contract specifies it.

For example, an endpoint only supports report statuses `queued`, `running`, `completed`, and `failed`. Requests sending `complete`, `done`, or `RUNNING` must be handled according to clear API rules. If the API defines statuses as case-sensitive, variants must be rejected; if there is a normalization rule, apply it exactly once before matching.

An enum that is syntactically valid is not necessarily valid under business rules. A record in `completed` state must not transition back to `running` merely because both values exist in the enum. Check state transitions against the current state and the principal's permissions.

### Integers and numeric ranges

For numeric values, validate type, finiteness, integrality, and min/max bounds. Do not rely on loose conversions like `parseInt` on arbitrary strings, because a string with trailing invalid characters can still be parsed into a valid number.

For example, `limit` can be defined as an integer from 1 to 100. Values like `0`, `-1`, `1.5`, `101`, `NaN`, infinity, or non-numeric strings are all invalid. If data comes from a query string, specify the exact accepted decimal numeric syntax before converting to a number.

For monetary amounts or quantities requiring decimal precision, use an appropriate decimal/fixed-point type instead of relying on unbounded binary floating-point numbers. Clearly define units, decimal places, and business limits.

### Identifier formats

UUIDs, order IDs, or reference codes may have a well-defined format. Parse them using an appropriate library or validator, check length and structure, and then use the canonical value in subsequent steps. A well-formed ID does not prove the caller has permission to access the resource; object-level authorization is still required.

Do not infer an identifier from a prefix or suffix of a string unless the protocol defines that behavior. If the system treats IDs as case-insensitive, normalize according to a single rule before lookup; if case-sensitive, preserve that exact rule.

### Dates, times, and intervals

Dates and times require clear format, timezone, and valid range definitions. Parse using a time library, reject nonexistent dates or ambiguous formats, determine the timezone according to the contract, and check maximum intervals. For example, a report may only allow a maximum date range of 90 days; this limit protects both business rules and query resources.

Do not compare dates as strings if the format does not guarantee lexicographical order matches chronological order. Do not assume the server's timezone is the timezone the client intended.

### Booleans and feature flags

Booleans should have a clearly defined representation. With JSON, require an actual boolean value; the string `"false"` is not boolean false. With query strings, you can specify accepting only lowercase `true` and `false`. Avoid treating any value other than `true` as false because invalid input could unintentionally trigger the default branch.

Feature flags or special privileges should not be trusted from user payloads. A client might send `isAdmin: true`, but the server must determine roles from identity and an authoritative permission data source.

## 5. Allowlists for structural control fields

Structural control fields typically carry higher risk than plain text data because they can affect queries, resource names, operations, or routing.

### Sort field names and SQL identifiers

Prepared statement placeholders are generally intended for values, not table names, column names, or SQL keywords. Therefore, if an API allows sorting by certain fields, map public keys to fixed server-side identifiers.

```typescript
const sortColumns = {
  createdAt: "created_at",
  name: "display_name",
  status: "status"
} as const;

const rawSort = request.query.sort ?? "createdAt";

if (typeof rawSort !== "string" || !Object.hasOwn(sortColumns, rawSort)) {
  throw new ValidationError("Unsupported sort field");
}

const column = sortColumns[rawSort as keyof typeof sortColumns];

const rawDirection = request.query.direction ?? "asc";
const direction = rawDirection === "asc"
  ? "ASC"
  : rawDirection === "desc"
    ? "DESC"
    : null;

if (direction === null) {
  throw new ValidationError("Unsupported sort direction");
}

// column and direction can only come from server-side constants.
// limit and data values must still be passed via placeholders.
const rows = await db.query(
  `SELECT id, display_name, status FROM records ORDER BY ${column} ${direction} LIMIT ?`,
  [validatedLimit]
);
```

In this example, user data only selects a key in a map; the actual identifier and sort direction are taken from server constants. Query values still use parameterized queries. Never interpolate `request.query.sort` or `request.query.direction` directly into an SQL string, even after stripping some characters.

### Operation types and handlers

If an endpoint accepts `action`, define the set of supported operations and map them to specific handlers. After determining the operation, still verify the caller's permissions and the resource state. Do not allow input to directly select function names, class names, modules, file paths, or commands to execute.

For example, a document management endpoint might support `preview`, `archive`, and `export`. Each action has its own parameter schema and permission requirements. Do not use the action string as a method name via reflection or concatenate it into an OS command.

### Export formats and Content-Type

If the application only supports `csv` and `pdf`, accept strictly those two values and map them to fixed generators and `Content-Type` values. Do not use a client-supplied MIME string as the output `Content-Type`. Export permissions, data limits, and target-format content handling still need to be checked separately.

## 6. Allowlists for URLs, protocols, and connection destinations

A URL can be syntactically valid yet point to a disallowed protocol or host. When users supply a URL for the application to access, parse the URL with a standard library and check each component against policy: scheme, host, port, credentials, path, and resolved DNS address when applicable.

- Allow only necessary schemes, typically `https` and occasionally `http` per product requirements; reject executable schemes such as `javascript:` or file protocols if unsupported.
- If only specific services may be called, use a host or service-identity allowlist; avoid naive string suffix matching.
- Check both DNS resolution results and destination addresses to reduce SSRF risk; handle redirects under the same policy and limit redirect count.
- Block loopback, link-local, private, or metadata endpoint addresses when the application has no legitimate reason to access them.
- Limit ports, connection timeouts, read timeouts, and response sizes.

For internal URLs selected from a fixed set of endpoints, it is better for the client to send a key such as `invoiceService` and have the server map it to a configured URL. Do not let clients arbitrarily choose the destination URL if the business flow only needs to pick among a few services.

## 7. Allowlists for files and content types

When receiving file uploads, an extension allowlist is a useful initial check, but it is not sufficient to prove that the content actually belongs to that format. A client can send an extension and MIME header that do not match the bytes inside the file.

A file policy should combine:

1. Extension allowlist per feature, normalizing filenames by clear rules and rejecting invalid names.
2. Checking format signatures and parsing with an appropriate library; do not trust client-supplied `Content-Type` alone.
3. Limits on size, file count, upload time, page/frame/object count, and decompressed size.
4. Storing under a server-generated name in an isolated area outside the web root and without execute permissions.
5. Checking access permissions on download; setting appropriate `Content-Type` and `Content-Disposition`; avoiding serving active content from a high-privilege origin.

The file type allowlist must match actual needs. If the application only needs JPEG and PNG images, do not widen it to all image or document formats. If multiple formats must be supported, each format must have an appropriate parser, resource limits, and handling policy.

## 8. Canonicalization before allowlist matching

A value can have multiple representations: leading/trailing whitespace, uppercase/lowercase, combining Unicode characters, percent-encoding, or protocol-level encoding. If one layer checks one representation while another layer uses a different representation, the allowlist can be bypassed.

The workflow should be clearly defined:

1. Parse data using the protocol's parser.
2. Apply canonicalization required by the data domain, such as trimming whitespace if the contract permits or normalizing Unicode per policy.
3. Check the type and match the allowlist on the canonical representation.
4. Use the exact validated value or mapped key; avoid re-decoding or re-normalizing differently in downstream layers.

Do not automatically lowercase every field. For tokens, passwords, signatures, case-sensitive codes, or identifiers with specific rules, conversion can alter meaning. Do not decode URLs multiple times. Canonicalization must fit the field's semantics and be performed consistently where data is parsed/consumed.

For example, if the API specifies `direction` accepts only exact `asc` or `desc`, do not arbitrarily trim or lowercase and accept variants unless that is the published contract. Implicit normalization behavior can cause surprises across services and create discrepancies in logs, cache keys, or signatures.

## 9. Allowlists do not replace other security layers

A value passing an allowlist only answers whether the value lies within the accepted set for that field. It does not answer all remaining security questions.

| Control | Question addressed | Example |
|---|---|---|
| Allowlist / validation | Does the value belong to the supported domain? | `format` is only `csv` or `pdf` |
| Authentication | Who is sending the request? | Valid token or session |
| Authorization | Is the principal allowed to perform this action on this resource? | User has permission to export a report belonging to their tenant |
| Canonicalization | Are different representations unified? | Normalize codes per published rules before matching |
| Parameterization | Can the value be interpreted as query syntax? | Prepared statement for SQL values |
| Output encoding | Is data kept in its proper role in the target context? | HTML text encoding or JSON serializer |
| Resource limits | Does the operation consume resources within budget? | Limit exported row count and processing time |

For example, `documentId` may have a valid UUID format, yet the caller may still lack permission to read the document. `sort = createdAt` may be on the allowlist, yet the query still needs to parameterize filter values. `format = csv` is valid, yet CSV cell data still needs handling to prevent spreadsheets from interpreting content as formulas. `url` may have an allowlisted scheme, yet the host may still point to a prohibited internal destination.

## 10. Handling invalid input

When input falls outside the valid domain, behavior must be consistent and predictable:

- Return a clear validation error, such as HTTP 400 or 422 per the API contract, with the field name and general rule that can be corrected.
- Do not echo dangerous payloads verbatim into HTML or logs without appropriate encoding/escaping.
- Do not silently strip characters or transform an unfamiliar value into another valid value, unless the feature explicitly defines that normalization.
- Do not apply defaults for required fields or fields affecting permissions if doing so could alter the meaning of the operation.
- Log the error type and necessary request identifiers; avoid logging secrets or full user data.
- For optional fields, use the published default value when the field is absent; clearly distinguish “not sent” from “sent an invalid value”.

Do not expose internal details such as SQL statements, stack traces, system filenames, or parser configurations in responses. Internal error codes can distinguish reasons for operations and monitoring.

## 11. Testing allowlists

Tests must prove both accepted and rejected values, while verifying that downstream layers use the exact validated value.

- **Positive cases:** every enum value, min/max boundaries, standard formats, and documented options.
- **Negative cases:** near-matches, typos, wrong types, out-of-range values, empty values, excessive lengths, negative numbers, numbers exceeding limits, unknown fields, and duplicate values.
- **Canonicalization cases:** whitespace, casing, Unicode, encoding, and equivalent representations strictly per contract.
- **Authorization cases:** valid value but caller lacks permission; resource belongs to another tenant; state does not permit the action.
- **Sink cases:** allowlist key mapped to a fixed identifier; query values use placeholders; output encoded per context.
- **Regression cases:** when adding a new option, confirm only permitted endpoints and roles can use it.

For example, for `direction`, verify `asc` and `desc` are accepted; `ASC`, `descending`, empty strings, arrays instead of strings, and arbitrary values are handled per contract. For `limit` from 1 to 100, test 1 and 100, then 0, 101, decimals, strings with trailing characters, and oversized values. For `sort`, test every mapped key and confirm no string from the request is concatenated directly into SQL.

## 12. Design checklist

- [ ] Field has a clear value domain and the rationale for using an allowlist is established.
- [ ] Data type, enum, min/max, length, format, and representation rules are documented in the contract.
- [ ] Value set is maintained from an authoritative source and expanded only when business rules permit.
- [ ] Structural control fields are mapped to server-side constants; input is never used directly as an SQL identifier, function name, command, or destination URL.
- [ ] Canonicalization is clearly specified and performed consistently before matching.
- [ ] Invalid values are rejected with a consistent response; not stripped or silently transformed outside the contract.
- [ ] Authorization is checked independently of whether a value is on the allowlist.
- [ ] SQL values are parameterized; HTML/JavaScript/URL/JSON are handled according to context.
- [ ] File types are verified by appropriate parsers/signatures, resource-limited, and stored in a safe area.
- [ ] Positive, negative, boundary, canonicalization, authorization, and sink tests exist; regression tests cover enum changes.
- [ ] Error logs do not expose sensitive payloads or reflect unsafe content.

Allowlists work best when applied to fields with a well-defined value domain and a trustworthy source of truth. Describe the exact type, value set, or bounds; normalize per published rules; reject out-of-domain values; then continue checking permissions and using safe APIs at the point of consumption. Blocklists can supplement detection of known patterns, but cannot replace clear data contracts and allowlist checks.
