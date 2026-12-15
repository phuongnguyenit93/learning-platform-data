# Input Validation

> Chapter: Hardening controls  
> Topic: Input validation

## Learning Objectives

After this lesson, learners can:

- Explain the role of input validation in protecting the boundary between untrusted data and application logic.
- Design allowlist rules for data types, formats, lengths, value ranges, and structures.
- Distinguish validation, parsing, canonicalization, sanitization, output encoding, and authorization.
- Perform server-side checks before data causes side effects or enters downstream systems.
- Safely handle nested data, file uploads, URLs, Unicode, and specialized formats.
- Restrict size, depth, quantity, and processing time to mitigate resource consumption risks.
- Build positive, negative, boundary, fuzz, and regression tests for data ingestion points.

## 1. What Is Input Validation?

Input validation is the process of checking whether data received from external sources conforms to the technical contract and business rules permitted by the application. Untrusted data sources include browser requests, API clients, partners, message queues, file uploads, webhooks, imported data, environment variables, and results from other systems.

Applications cannot assume data is valid merely because the user interface performs checks. Callers can bypass the UI, send requests directly, alter parameters, replay messages, or craft payloads differing from documentation. Therefore, validation must occur on the server or at the trust boundary where data is received.

For example, an API accepts product quantity. The UI may allow only integers from 1 to 20, yet a caller can send `-5`, `999999999`, the string `"many"`, decimals, or an out-of-contract `isAdmin` field. The server must verify type, range, structure, and field modification permissions before processing.

Input validation helps:

- Reject malformed data before parsers or deeper logic process it.
- Reduce risks of injection, parser confusion, mass assignment, and data processing errors.
- Limit consumption of CPU, memory, storage, and connections.
- Protect business invariants and data integrity.
- Establish clear contracts between producers and consumers.
- Improve observability through structured validation errors.

Validation is one layer of defense. It does not replace parameterized queries, output encoding, authorization, file controls, SSRF defenses, or safe business processing.

## 2. Identifying Trust Boundaries and Input Sources

Before designing rules, list where data enters the system and its subsequent path.

| Source | Example | Checks to Consider |
|---|---|---|
| HTTP request | Path, query, header, cookie, body | Type, format, length, content type, count |
| Partner API | Webhook, callback, batch API | Schema, signature, replay, limits, and contract |
| Message queue | JSON event, binary message | Schema, version, size, producer identity |
| File upload | Image, PDF, CSV, archive | Size, file type, parser, malware, decompression |
| Data import | CSV, XML, spreadsheet | Encoding, delimiter, column count, row count, values |
| CLI/job | Arguments, config files, environment | Allowlist, type, path, access permissions |
| Database/legacy system | Old records, synced data | Migration, nullability, encoding, historical data |
| Internal service | Downstream responses | Do not trust by default solely because it is on an internal network |

Data from internal services can still be wrong due to bugs, misconfigurations, or compromised services. Every boundary between components requires appropriate contracts and checks.

For each source, document:

- Producer and producer identity.
- Protocol, parser, and content type.
- Accepted schemas or formats.
- Maximum size, timeouts, and element count limits.
- Where data is stored or forwarded.
- Potential side effects.
- Owner and error monitoring mechanisms.

## 3. Allowlists vs. Denylists

An **allowlist** explicitly defines the valid set of values, types, or structures. Data is accepted only when it matches the defined contract.

A **denylist** attempts to enumerate prohibited values or patterns. Denylists can be useful as a supplementary layer, but they are rarely sufficient because multiple representations or variants may evade the list.

For example, if a field accepts only two-uppercase-letter country codes from a supported catalog, validate against that exact catalog. Do not merely strip a few dangerous characters and accept every remaining string.

| Scenario | Appropriate Allowlist | Why a Standalone Denylist Falls Short |
|---|---|---|
| Order status | `pending`, `paid`, `cancelled` | May miss unexpected values or internal states |
| File type | Supported MIME/formats with content verification | File extensions can be spoofed |
| Resource name | Explicit character and length rules | Unicode or encoding variants may exist |
| Sort field | Set of permitted columns | Blocking a few SQL strings does not prevent all syntax |
| URL scheme | Only `https` or approved schemes | Blocking a few schemes misses other forms |

Do not use overly broad allowlists like all characters, all schemes, or all MIME types. Rules must match functionality and be tested.

## 4. Validating Types, Structures, and Ranges

A validation rule should define at least:

- **Type:** string, integer, decimal, boolean, object, array, date/time, or specialized types.
- **Required:** mandatory or optional field.
- **Nullability:** whether `null` is allowed; distinguish from missing fields.
- **Length/range:** string length, numeric bounds, element count, and size.
- **Format:** UUID, email, timestamp, identifier, or defined pattern.
- **Enum:** valid value set.
- **Object shape:** allowed properties and nested structures.
- **Uniqueness:** whether elements must be unique.
- **Cross-field rules:** relationships across multiple fields.
- **Resource limits:** depth, size, parse time, and operation counts.

For example, a refund request API might require:

- `orderId` is a valid UUID.
- `amount` is a positive decimal not exceeding the refundable amount.
- `reason` belongs to the accepted reason set.
- `currency` is in the supported currency list.
- `attachments` do not exceed allowed count and size.

Validating type and range does not prove the caller is authorized to refund. The server must still verify that the order belongs to the caller's tenant, the order status permits a refund, and the amount does not exceed business limits.

## 5. Server-Side Validation Before Side Effects

Client-side validation improves user input usability but does not establish a security boundary. All data arriving at the server must be validated before:

- Writing to a database.
- Creating files or objects.
- Calling downstream services.
- Executing commands or workflows.
- Sending messages to queues.
- Granting permissions, creating accounts, or changing states.
- Processing data with resource-intensive parsers.

Place validation at each service's boundary. A gateway may limit request sizes or check general schemas, yet each service still needs to validate data before using it. If the same message is processed by multiple consumers, each consumer must verify the contract and producer trust per its responsibilities.

For already stored data, do not assume it remains valid. Schemas can evolve, legacy data may be imported from elsewhere, and databases can contain malformed records. Re-verify critical invariants at the time of use.

## 6. Canonicalization and Data Normalization

Canonicalization converts equivalent representations into a canonical form for consistent comparison and validation. If checks occur before decoding or normalizing, applications may miss data represented via alternate encodings.

For example, a path may contain percent-encoding; filenames may contain combining Unicode characters; strings may have varying whitespace or delimiters. If proxy, gateway, and application layers decode a different number of times, they may interpret the same request differently.

The pipeline must define:

1. Which parser is responsible for protocol decoding.
2. Accepted encodings and charsets.
3. Valid number of decode passes.
4. Unicode normalization rules if required.
5. Canonical representation used for comparison and allowlists.
6. How to reject invalid encodings or ambiguous data.

Do not decode repeatedly until a string "looks clean." Doing so can turn initial input into dangerous syntax after validation has already passed. Maintain a unified processing pipeline across gateways, frameworks, and applications.

For paths, use OS path-handling APIs and validate the canonical path after resolution. Do not merely check whether a string contains `..`. For Unicode identifiers, define the normalization form and character policy based on business requirements.

## 7. Validating Numbers, Dates/Times, and Special Types

Numeric and temporal data are error-prone due to type coercion, precision issues, or format differences.

### Numbers

- Check types before use.
- Enforce min/max bounds and magnitude.
- Reject `NaN`, `Infinity`, and unsupported invalid representations.
- Use decimals or integer minor units for currency.
- Check for overflow before arithmetic.
- Do not silently truncate decimals or coerce strings.

Example:

```python
from decimal import Decimal, InvalidOperation

def parse_amount(raw):
    if not isinstance(raw, str):
        raise ValueError("amount must be a decimal string")

    try:
        amount = Decimal(raw)
    except InvalidOperation:
        raise ValueError("invalid amount")

    if not amount.is_finite() or amount <= 0 or amount > Decimal("100000"):
        raise ValueError("amount out of range")

    if amount.as_tuple().exponent < -2:
        raise ValueError("too many decimal places")

    return amount
```

This example uses decimal strings to avoid certain floating-point errors. Limits and decimal places must be defined by currency and business rules. Also check input string length so parsers do not process numbers with millions of digits.

### Dates and times

- Accept published formats, preferring timestamps with timezones.
- Validate valid time ranges.
- Distinguish absolute instants from local calendar dates.
- Do not assume the client's timezone.
- Handle leap years, daylight saving, and precision per contract.
- Limit query or scheduling time spans.

### Booleans and enums

Do not treat any truthy value as a valid boolean. For instance, `"false"` is a non-empty string and can evaluate to true in some languages. Parse against an accepted representation set and reject ambiguous values.

## 8. Validation for JSON and API Schemas

Use explicit schemas for requests and messages. Schemas should close objects or explicitly define how unknown fields are handled, while bounding depth, size, types, and ranges.

JSON Schema example:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["quantity", "productId"],
  "properties": {
    "productId": {
      "type": "string",
      "format": "uuid"
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 20
    },
    "note": {
      "type": "string",
      "maxLength": 300
    }
  }
}
```

This example restricts accepted fields and specifies types. Verify whether the actual validator enforces the `format` keyword in assertion mode or treats it merely as an annotation; do not assume every library validates UUIDs upon seeing `format`.

For APIs, maintain schemas per operation and version. Requests and responses have separate contracts. Schema validation does not replace authorization, business validation, or output encoding.

## 9. Unknown Fields, Mass Assignment, and Nested Data

Mass assignment occurs when an application binds an entire request object directly to an internal entity or model. Callers may supply extra fields such as `role`, `ownerId`, `tenantId`, `isAdmin`, `balance`, or system state.

Prevention:

- Use dedicated DTO/input models per operation.
- Allowlist fields the caller is permitted to modify.
- Map manually to domain models.
- Reject or ignore unknown fields per an explicit contract.
- Validate nested objects and array elements.
- Verify authorization per object.
- Do not accept internal fields simply because the model has those properties.

For example, a profile update API might allow `displayName` and `phone`, while preventing callers from setting `role` or `accountStatus`. If a child object contains sensitive fields, the rule must be applied at the child object as well; closing the root object does not automatically close every nested level.

## 10. Path and Filesystem Validation

Caller-controlled paths can cause path traversal, access files outside intended directories, or overwrite critical files.

Do not concatenate input directly into absolute paths. Use OS path APIs, resolve the canonical path, and verify the result remains inside the permitted root directory.

Python example:

```python
from pathlib import Path

BASE = Path("/srv/app/uploads").resolve()

def safe_upload_path(filename):
    candidate = (BASE / filename).resolve()

    if candidate == BASE or BASE not in candidate.parents:
        raise ValueError("path outside upload directory")

    return candidate
```

This illustrative example must be adapted to the operating system and symlink handling. In environments with concurrent file operations, mitigate race conditions between check and open; prefer APIs that safely open files relative to a directory handle when supported by the platform.

Beyond path traversal, check:

- Filename length limits.
- Control characters and OS-reserved names.
- Collisions and overwrites.
- Symlinks/hardlinks.
- Ownership and permissions.
- Storage capacity and file counts.
- Archive entry paths during extraction.

Do not use caller-supplied filenames as the sole storage name. Generate random server-side IDs and store the original name as validated metadata.

## 11. File Uploads and Content Inspection

File uploads require layered checks because filenames, extensions, and client-supplied `Content-Type` headers can all be spoofed.

Reference process:

1. Authenticate the caller and check upload permissions on the resource.
2. Limit request size, file size, and file count.
3. Allowlist supported business formats.
4. Check extension, MIME type, and file signature/magic bytes.
5. Parse with updated libraries and resource limits.
6. Scan for malware or sandbox per policy.
7. Rename the file to a server-generated ID.
8. Store outside the web root or in private storage.
9. Do not execute uploaded files; serve via a safe handler with appropriate `Content-Type`.
10. Record metadata, hash, and inspection status.

Do not rely on a single MIME check. Files can be polyglots containing multiple formats, archives can contain nested compression, or metadata can trigger parser bugs. For archives, limit entry count, depth, total decompressed size, and compression ratio to mitigate decompression bombs.

If the application generates previews or converts documents, run parsers in an isolated environment with restricted CPU/memory/time and filesystem/network permissions.

## 12. URLs, Redirects, and SSRF

When receiving URLs from callers, identify the intended use: creating a link, redirecting a browser, or server-side resource fetching. Each carries different risks.

For redirects:

- Prefer relative URLs or server-managed destination IDs.
- If external URLs are needed, check scheme and host against an allowlist.
- Do not merely check if the string starts with the desired domain; parse using a URL library.
- Handle redirect chains and post-redirect hostnames.
- Avoid userinfo-style URLs or confusing representations.

For server-side fetching, prevent SSRF:

- Allow only approved hosts or destinations.
- Block loopback, link-local, private networks, and metadata endpoints unless explicitly required.
- Resolve DNS and inspect IP addresses at every hop.
- Handle DNS rebinding and redirects.
- Restrict ports, protocols, response sizes, and timeouts.
- Use an egress proxy or network policy as an additional layer.
- Do not send internal credentials to caller-controlled URLs.

URL validation is only the first step; the server must verify the actual network path and destination IP before connecting.

## 13. Validation in SQL, Commands, and Templates

Input validation reduces malformed data but should not replace mechanisms that separate data from syntax.

### SQL

Use parameterized queries or prepared statements. If callers can choose sort fields or column names, map values through an identifier allowlist; parameter placeholders typically apply only to values, not table/column names.

```python
cursor.execute(
    "SELECT id, display_name FROM users WHERE tenant_id = %s AND id = %s",
    (tenant_id, user_id)
)
```

Do not concatenate user input into SQL statements. Validation can check UUID format or value ranges, while parameterization protects the boundary between data and SQL syntax.

### Commands

Avoid shell interpolation. Use APIs that pass the executable and argument list separately, validate each argument against an allowlist, and do not let callers choose arbitrary executables. Restrict working directory, environment, and process privileges.

### Templates/output

Valid input can still contain special characters. Encode output according to the rendering context. Do not rely on validation to strip every character that might cause XSS.

## 14. Parsers, Content-Type, and Resource Limits

Parsers are critical boundaries. Enforce limits before and during parsing.

Controls:

- Accept only supported `Content-Type` headers.
- Limit body size and header size.
- Limit field count, element count, and object depth.
- Limit parse time and CPU.
- Limit multipart boundaries and file counts.
- Reject invalid or ambiguous encodings.
- Configure XML parsers to disable external entities and unnecessary DTDs.
- Limit archive entries and decompressed sizes.
- Limit regex complexity and avoid catastrophic backtracking.
- Use maintained, updated parsers with secure configurations.

Do not read entire large payloads into memory if streaming is possible. Do not check size only after parsing, because parsers can exhaust resources before validation runs.

For JSON, limit depth and element counts. For XML, limit entity expansion and external resources. For images/documents, limit pixels, pages, objects, and processing time.

## 15. Unicode, Encoding, and Ambiguous Data

Unicode has multiple ways to represent visually identical characters. Strings can contain combining marks, control characters, invisible characters, or homoglyphs. This can cause confusion in usernames, domains, file paths, or identifiers.

Policies should define:

- Accepted charsets, typically UTF-8 for modern protocols.
- Unicode normalization forms for identifiers when needed.
- Character sets for usernames, slugs, or identifiers.
- Handling of control characters, null bytes, and bidi controls.
- Case-insensitive comparison rules if required by business logic.
- Display and auditing of values containing invisible characters.

Do not arbitrarily strip valid diacritics or language characters. Allowlists must support real languages and business needs. For domain names, apply proper IDNA processing and compare canonical forms.

Validation must align with database collations, filesystems, and downstream parsers so the same value is not treated as distinct at one layer yet equivalent at another.

## 16. Input Validation for Message Queues and Webhooks

Messages from queues or webhooks are also untrusted input. Internal producers can have bugs or be compromised; old messages can be replayed.

Controls:

- Verify webhook signatures or producer identities.
- Check timestamps, nonces, or idempotency keys to mitigate replay.
- Validate schemas and versions.
- Limit message size, array length, and nested depth.
- Verify tenant/resource ownership.
- Validate state transitions before side effects.
- Route failed messages to dead-letter queues per policy.
- Limit retries and backoff.
- Do not log full payloads if they contain secrets or personal data.
- Record correlation IDs and producer identities.

A schema-valid message can still be a replay or disallowed in the current state. Authentication, replay protection, and business validation must be performed separately.

## 17. Validation and Data Protection in Databases

Validation should exist at application boundaries and be reinforced by database constraints for invariants that must hold.

Examples:

- `NOT NULL` for required fields.
- `CHECK` constraints for value ranges.
- `UNIQUE` constraints for unique identifiers.
- Foreign keys for referential integrity.
- Transactions to protect related multi-step changes.
- Schema-level length and data type limits.

Database constraints protect data even when multiple applications write to the same database. However, constraints do not replace authorization or complex business logic.

When importing historical data, define how records failing the new schema are handled. Do not silently drop data or transform it in ways that alter meaning. Generate migration reports, quarantine invalid records, and store remediation evidence.

## 18. Error Messages and Logging

Validation error messages should be clear to callers without leaking internal details.

An appropriate response may include:

- Stable error code.
- Field name or error location.
- Violated rule at an appropriate level of detail.
- Correlation ID for lookup.
- No stack traces, secrets, SQL, filesystem paths, or sensitive values.

Do not echo back entire payloads in errors because requests may contain passwords, tokens, or personal data. Internal logs should capture source, operation, field path, rule ID, and correlation ID; limit logging raw values.

Distinguish routine validation errors from attack indicators. Many malformed requests, limit-exceeding payloads, or probing patterns can trigger alerts, whereas a single invalid request does not automatically prove malicious intent.

## 19. Testing Input Validation

Testing must cover valid, invalid, boundary, encoding-variant, and cross-field interaction cases.

| Category | Example | Expected Result |
|---|---|---|
| Positive | Request matching schema and business rules | Processed |
| Required | Missing required field | Rejected |
| Type | String sent instead of integer | Rejected |
| Range | Negative number or exceeding max | Rejected |
| Length | Overly long string | Rejected before side effects |
| Nullability | Sending `null` for non-nullable field | Rejected |
| Unknown field | Sending `role`/`isAdmin` outside schema | Not bound and does not alter privileges |
| Nested | Deeply nested object or oversized array | Blocked by limits |
| Unicode | Combining or control characters | Handled per unified policy |
| Path | Path traversal or symlinks | No access outside permitted area |
| Upload | Spoofed extension, mismatched MIME, archive bomb | Rejected or quarantined |
| URL | Out-of-allowlist scheme/host | Rejected |
| Parser | Wrong Content-Type or malformed payload | Fails safely without crashing |
| Replay | Repeated webhook timestamp/nonce | Rejected per policy |
| Resource | Oversized body or slow parse | Limits and timeouts take effect |

Additions:

- Boundary-value analysis for min, max, and near-boundary values.
- Property-based testing to generate diverse inputs satisfying invariants.
- Fuzz testing for high-risk parsers and endpoints.
- Regression tests for every fixed bug.
- Contract tests between services.
- Separate negative authorization tests to ensure validation is not confused with permissions.

Use test payloads within authorized environments. Resource-intensive parser fuzzing should run with timeouts, memory limits, and isolation.

## 20. Validation Implementation Process

A practical hardening workflow:

1. Inventory all input boundaries and parsers.
2. Define schemas and business invariants per operation.
3. Specify allowlists, types, formats, lengths, ranges, and resource limits.
4. Normalize data using a consistent rule set.
5. Select maintained parser/validator libraries.
6. Validate server-side before side effects.
7. Use parameterized queries, safe APIs, and output encoding at corresponding sinks.
8. Configure non-leaking error messages and logging.
9. Write positive, negative, boundary, fuzz, and regression tests.
10. Roll out service by service and monitor validation errors.
11. Measure rejection rates, top rules, and false positives.
12. Review schemas whenever APIs, data models, or dependencies change.

Every rule should have an owner, business justification, limit threshold, contract source, and tests. Avoid crafting ad-hoc regexes or rules without documentation and testing.

## 21. Illustrative Scenario: User List Import API

An API lets administrators import a list of users via CSV. The initial version only checks the `.csv` extension, reads the entire file into memory, and inserts each row directly into the database.

**Identified Risks**

- The file may not actually be a CSV.
- Large files can exhaust memory.
- A row may have too many columns or invalid characters.
- `role`/`tenant` fields could be supplied from the file.
- Data could contain spreadsheet formulas or malformed values.
- The import could create duplicate users or assign wrong tenants.

**Validation Design**

- Authenticate the uploader and verify import permission within the tenant.
- Limit file size, row count, column count, and processing time.
- Parse CSV with a standard library, enforcing encoding and delimiter.
- Verify headers against the schema and reject unsupported columns.
- Validate email, name, enums, and required fields.
- Server assigns tenant and role per policy; do not trust these fields from the file.
- Use transactions or staging tables to validate before committing.
- Quarantine bad rows and report errors by row number without echoing sensitive data.
- Record audit logs, import ID, and actor.

**Verification**

Test valid files, spoofed extensions, oversized files, missing columns, extra columns, wrong-type rows, duplicate emails, spoofed tenants, and invalid encodings. Confirm no partial out-of-policy side effects occur and no improper permissions are assigned.

## 22. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Validating only on the frontend | Direct requests bypass checks | Validate on the server |
| Using character denylists | Misses encoding and syntax variants | Schema- and business-driven allowlists |
| Checking type only | Values can still go out of range or exhaust resources | Add range, length, depth, and limits |
| Validating before canonicalization in wrong order | Data meaning changes after decode | Normalize in a unified pipeline |
| Binding entire request to entity | Mass assignment and altering sensitive fields | DTOs, allowlists, and manual mapping |
| Trusting data from internal services | Bugs or compromises propagate across trust boundaries | Validate at every service boundary |
| Using validation instead of SQL parameterization | Injection can still occur | Prepared statements and identifier allowlists |
| Checking only file extension | Spoofed files or parser exploits | MIME, magic bytes, parser, and sandbox |
| Not bounding body/depth | DoS via parsers and resource exhaustion | Size, depth, timeout, and concurrency limits |
| Complex regexes | Catastrophic backtracking | Simple regexes or dedicated parsers |
| Returning full payloads in errors | Leaks secrets and personal data | Minimal errors, correlation IDs |
| Not validating downstream responses | Bad data continues propagating | Contract validation and boundary checks |

## 23. Implementation Checklist

### Design and Boundaries

- [ ] All input sources and parsers are inventoried.
- [ ] Schemas and owners exist for each operation/message.
- [ ] Allowlists are used for type, format, range, and structure.
- [ ] Required, null, empty, and unknown fields are distinguished.
- [ ] Canonicalization and Unicode policies are defined.
- [ ] Server-side validation occurs before side effects.

### Limits and Safe Handling

- [ ] Body size, field length, array count, depth, and timeout limits are set.
- [ ] Parsers and libraries are up to date.
- [ ] File uploads undergo content inspection and are stored securely.
- [ ] Paths are resolved and checked against permitted root directories.
- [ ] URLs and server-side fetches have allowlists and SSRF controls.
- [ ] SQL uses parameterized queries.
- [ ] Commands avoid unsafe shell interpolation.
- [ ] Errors do not disclose stack traces or sensitive data.

### Testing and Maintenance

- [ ] Positive, negative, and boundary tests exist.
- [ ] Unknown field and mass assignment tests exist.
- [ ] Fuzz/property-based tests exist for applicable parsers.
- [ ] Regression tests exist for discovered bugs.
- [ ] Logs capture rule ID, correlation ID, and rejection rates.
- [ ] Schemas are versioned and reviewed on change.
- [ ] Owners and update processes exist for validation rules.

## 24. Hands-On Exercises

**Exercise 1: Schema Design**

Pick an API accepting user or order information. Write a schema covering required fields, types, ranges, formats, enums, nullability, and unknown-field policy. Identify which fields the server assigns itself.

**Exercise 2: Canonicalization Testing**

Create a test suite for URL paths or filenames containing percent-encoding, Unicode normalization, and control characters. Define the decode/normalize pipeline and demonstrate that the gateway and application do not interpret the same value differently.

**Exercise 3: File Upload Safety**

Design an image or document upload flow with size limits, MIME/signature checks, parser, sandbox, storage path, and response. Create tests for spoofed extensions, oversized files, and archives whose decompressed size exceeds thresholds.

**Exercise 4: Preventing Mass Assignment**

Construct a profile update request containing extra `role`, `tenantId`, and `accountStatus` fields. Write tests proving these fields are not bound from the client and object-level authorization is still checked.

**Exercise 5: Parser and Limit Testing**

Create valid, malformed, overly deep, oversized, and out-of-range numeric payloads. Record responses, resource usage, and logs, and confirm no side effects occur when validation fails.

**Completion Criteria**

Learners succeed when they identify input boundaries, build appropriate allowlists and schemas, validate server-side before side effects, enforce resource limits, handle ambiguous data, and prove through tests that invalid inputs are safely rejected.

## Glossary

- **Input validation:** Verifying incoming data against schemas and business rules.
- **Allowlist:** List or set of permitted values.
- **Denylist:** List of prohibited values or patterns.
- **Canonicalization:** Converting equivalent representations into a standard form.
- **Schema:** Contract describing data structure, types, and limits.
- **Mass assignment:** Blindly binding request properties onto internal models.
- **Parser:** Component that analyzes data according to a format.
- **Boundary value:** Value at or adjacent to a valid limit.
- **Fuzz testing:** Testing by generating diverse or malformed inputs.
- **SSRF:** Vulnerability causing a server to send requests to unintended destinations based on caller input.
- **Decompression bomb:** Small compressed file that expands into massive decompressed data.
- **Business invariant:** Business condition that must always remain true for data or system state.

Input validation establishes a clear boundary between untrusted data and application logic. When schemas are minimal, data is normalized consistently, resource limits are enforced before parsing, and tests cover anomalous cases, applications prevent many bugs stemming from bad or malicious data. Combining validation with authorization, parameterized queries, and output encoding protects the entire data processing pipeline.
