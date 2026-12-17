# UUID, Integer, and Opaque Identifiers

An ID (identifier) is a value used to identify a record, resource, or object in a system. Applications commonly receive IDs from routes, query parameters, request bodies, form fields, webhooks, or queue messages. Therefore, IDs are also untrusted input: clients can alter them, malform them, send out-of-range numbers, probe other users' IDs, or exploit differences between parsing layers.

UUIDs, integer IDs, and opaque identifiers have different representation characteristics. Selecting the right type makes APIs clearer, keeps storage consistent, and reduces risks such as coercion bugs, integer overflow, enumeration, and IDOR. However, no ID format grants access rights by itself. The server must still verify authorization on the requested resource for every operation.

## Learning Outcomes

After this lesson, you will be able to:

- Distinguish UUIDs, integer IDs, and opaque identifiers by representation, sortability, predictability, and storage requirements.
- Design strict parsing and validation rules for IDs arriving from routes, queries, bodies, and forms.
- Prevent type coercion bugs, overflow, precision loss, and inconsistent interpretation across clients, APIs, and databases.
- Canonicalize UUIDs consistently while preserving case sensitivity of opaque identifiers when required by contract.
- Enforce resource- and tenant-level authorization without relying on ID unpredictability.
- Log, serialize, and embed IDs in URLs or queries safely.

## 1. IDs are both input data and access boundaries

A request such as GET /api/accounts/12345 asks the server to look up an account. The 12345 segment is supplied by the client; it can be swapped for another ID even if the UI does not expose that option. Likewise, a long UUID or random-looking opaque string can still be submitted arbitrarily.

When receiving an ID, the server must answer two sets of questions:

**Does the ID conform to the contract?**

- Does it match the type and syntax published by the endpoint?
- Is it within the valid value domain?
- Does it exceed length limits, numeric ranges, or parser limits?
- Is it parsed once and consistently across every layer?

**Is the caller permitted to act on this resource?**

- Has the caller's identity been authenticated?
- Does the caller have permission to perform the requested action?
- Does the resource belong to the right tenant, organization, or owner?
- Does the resource's current state permit the operation?

ID validation only answers the first group of questions. The fact that an ID parses cleanly or is hard to guess does not prove the caller is authorized to access it.

### Common locations where IDs arrive

| Location | Example | Required controls |
|---|---|---|
| Route path | /users/42 or /documents/{uuid} | Parse path segment, validate syntax, and enforce authorization |
| Query parameter | ?ownerId=42 | Check type, occurrence count, defaults, and permissions |
| JSON body | {"projectId":"..."} | Schema validation, reject wrong types and out-of-contract fields |
| Form field | project_id=42 | Check duplicate fields, decode via form parser, and validate server-side |
| Header or webhook | X-Resource-Id: ... | Use only when protocol-defined; authenticate sender and validate ID |
| Message queue | resourceId in event | Verify producer, schema, version, and permission to process the event |

Never treat a client-supplied ID as proof of ownership. When a resource must be accessed on behalf of the current user, derive the actor from the authenticated session/token and query resources within the actor's authorized scope.

## 2. Comparing UUID, integer ID, and opaque identifier

| ID Type | Typical representation | Advantages | Limitations and considerations |
|---|---|---|---|
| Integer ID | 42, 9001 | Compact, easy to index, readable, and often efficient for internal primary keys | Often sequentially predictable; prone to enumeration if exposed in APIs; requires numeric range and precision controls |
| UUID | 550e8400-e29b-41d4-a716-446655440000 | Needs no central allocator; fits cross-service exchange; random UUIDs are harder to guess than sequential IDs | Longer; requires strict parsing; does not replace authorization; some variants leak timestamps or ordering |
| Opaque identifier | doc_7Kp3mQ... | Hides internal structure; supports custom namespaces and alphabets; can be randomly generated | Must specify alphabet, length, case sensitivity, and generator; unreadable strings are not automatically secure |

No single choice fits every system. A common design uses integer or bigint primary keys internally while exposing UUIDs or opaque identifiers on public APIs. This choice should weigh compatibility, index performance, distributed ID generation needs, and security policy.

### Integer ID

Integer IDs are generally convenient for databases and foreign-key relationships. Sequential IDs make new record insertion and querying efficient. However, sequential IDs can leak record counts or growth rates and let attackers probe adjacent IDs.

Never rely on an integer ID being hard to guess to protect resources. If an API exposes sequential IDs, authorization must still be enforced just like for any other ID.

### UUID

A UUID is a standardized structured identifier, typically represented as 32 hex digits and 4 hyphens in 8-4-4-4-12 groups. Example:

~~~text
550e8400-e29b-41d4-a716-446655440000
~~~

UUIDs have different versions and generation mechanisms. UUID v4 relies on random values; UUID v7 provides time-ordered sortability that can benefit indexing or creation ordering. UUID v7 can reveal relative creation time, so never assume all UUIDs conceal creation timestamps. Choose the version matching system requirements and use standard libraries to generate, parse, and validate them.

A UUID is not a secret token. A UUID leaked in URLs, logs, or referrers still requires authorization protection. When a secret granting access is required, issue a dedicated capability token with appropriate entropy, expiration, scope, and revocation.

### Opaque identifier

An opaque identifier is an ID that clients are instructed to treat as an identifier string carrying no inferable business meaning. Examples:

~~~text
usr_4x9Kq2mN7p
file_01J8Y2QH8R6M
order_A7pQ9xV3
~~~

A prefix can help with routing or distinguishing resource types. The value portion can be randomly generated or derived from a structured ID format. When an ID is advertised as opaque, clients should not split, modify, decode, or rely on internal contents to infer resource attributes.

Opaque does not mean secret. If an ID is built from a counter, timestamp, or predictable data, it remains guessable. If a case-sensitive alphabet is used, AbC and abc may denote two distinct IDs; never lowercase arbitrarily when parsing or storing.

## 3. Parsing and validation rules for integer IDs

Integer IDs must be validated as integers within the published domain, not as arbitrary strings that happen to coerce into numbers.

### Defining the value domain

For each endpoint, specify:

- Storage type: 32-bit signed, 64-bit signed, unsigned, or another type.
- Allowed range: e.g., positive integers, or whether a specific sentinel value is permitted.
- Wire representation rules: JSON number vs. decimal string.
- Handling of zero, negative numbers, plus signs, whitespace, and leading zeros.
- Behavior when the field is absent, empty, null, or duplicated.

Do not let the parser decide ambiguous cases on its own. If an ID is a positive integer, a strict contract may require a string of ASCII digits only, with no sign, whitespace, decimal point, or exponent, and no leading zeros except the value 0 if permitted.

For example, if an endpoint accepts positive decimal IDs:

~~~text
validIntegerIdText(value):
    return value matches "^[1-9][0-9]*$"
~~~

This is only the initial shape check. Afterward, parse into an appropriately sized numeric type and reject out-of-range values. If an API allows 0, negative IDs, or alternative forms, state those rules explicitly in the schema rather than relaxing checks implicitly.

### Avoiding ambiguous type coercion

The following inputs may be interpreted differently across languages or libraries:

| Input | Potential issue |
|---|---|
| "042" | One layer treats it as 42, another keeps it as a string or parses it as octal in legacy contexts |
| "+42" | One parser accepts the plus sign, another rejects it |
| "42 " | Trimmed automatically at one layer but not another |
| "4.2e1" | Coerced to 42 even though the contract requires a decimal integer |
| "42.0" | Contains a fractional representation even though mathematically integral |
| "-1" | May be converted to an unsigned type or cause invalid index access |
| Extremely long numeric string | Causes resource exhaustion or range overflow during parsing |

Never use a parsing function that reads until the first invalid character if it can accept a partial string. Require the entire value to match the contract before converting types, then verify the numeric range after parsing.

### Overflow and precision loss

Systems commonly use 64-bit integers in databases. JavaScript Number represents all integers accurately only up to \(2^{53}-1\), i.e., 9007199254740991. A 64-bit ID larger than this limit can be rounded when passing through JavaScript clients, JSON parsers, or middleware.

For example, two distinct large IDs can collapse into the same Number value after parsing. The server may then query the wrong record, or the client may send back a modified ID.

Mitigations:

- If IDs can exceed JavaScript's safe integer range, transmit them as decimal strings in JSON.
- Use 64-bit integer types or exact decimal/integer types on the backend; never pass through floating point.
- Validate signed/unsigned bounds before writing to the database.
- Keep the same representation rule across routes, API responses, events, and the database.
- Never coerce out-of-range values; return a clear validation error.

Example API response:

~~~json
{
  "id": "9223372036854775000",
  "name": "Example"
}
~~~

In this contract, the ID is a decimal string. Clients must preserve the string verbatim when sending it back, without parsing it into Number and re-serializing.

## 4. Parsing and validation rules for UUIDs

UUIDs must be parsed using a standard library or tested parser. Do not merely check that a string “looks like a UUID” and then pass the unnormalized string into database queries or authorization checks.

### Syntax and canonical form

A standard textual UUID has hex groups separated by hyphens in the 8-4-4-4-12 format. Hex digits may appear in uppercase or lowercase. If an API accepts both, parse and re-serialize to a single canonical form, typically lowercase with hyphens.

Example:

~~~text
Input:      550E8400-E29B-41D4-A716-446655440000
Canonical:  550e8400-e29b-41d4-a716-446655440000
~~~

Canonicalization must be applied consistently before comparing, storing, or building cache keys. Never use case-sensitive string comparison if the UUID contract treats those two spellings as the same ID.

### Syntax does not imply an allowed version

A string may match UUID syntax yet belong to a version the system does not accept. If the application expects server-generated UUID v4, validate version and variant using a standard library. If UUID v7 or externally generated UUIDs are accepted, document the valid versions explicitly.

Do not hardcode a single rigid version check across all applications. UUIDs may be issued by external services or come from historical data. Rules must follow the system's actual contract.

### Uniqueness and foreign-key checks

Syntax validation only verifies whether a string is a valid UUID. The database still needs unique constraints to prevent duplicate IDs and foreign keys to enforce data relationships. Never rely on low collision probability in place of storage constraints.

When a UUID serves as a public ID, enforce authorization on the resolved resource. A syntactically valid UUID that does not exist should be handled per API policy; a valid UUID belonging to another user must not grant access simply because the parser accepted it.

## 5. Rules for opaque identifiers

Opaque identifiers are commonly represented as strings with a prefix and a value segment:

~~~text
invoice_7Kp3mQ9rT2
~~~

To avoid conflicting interpretations across layers, define an explicit contract:

- **Prefix:** Is it required? Does it identify the resource type or format version?
- **Alphabet:** ASCII only or Unicode? Case-sensitive or not? Are hyphens or underscores permitted?
- **Length:** What are the minimum/maximum lengths? Is it fixed-length?
- **Generator:** Cryptographically secure random generator or structured allocator? Is uniqueness enforced in the database?
- **Comparison:** Byte-wise, exact string comparison, or another rule? Is Unicode normalization applied?
- **Versioning:** If the format evolves, how are old and new IDs distinguished?

If the contract permits only an ASCII alphabet, reject characters outside that alphabet. This reduces Unicode discrepancies and homoglyph risks. Never automatically trim, lowercase, Unicode-normalize, or decode opaque strings unless the contract explicitly mandates that operation.

If an opaque ID carries a prefix, verify that the prefix matches the endpoint. For example, a document endpoint must not accept an invoice-prefixed ID and feed it into a resource-type-agnostic query.

### Do not design weak generators

Never use Math.random(), bare timestamps, predictable counters, or email hashes to generate IDs advertised as unpredictable. Use a cryptographically secure random number generator or a vetted ID library. The database still needs unique constraints and collision-handling logic during ID generation.

Opaque IDs also must not embed sensitive data such as email addresses, phone numbers, tenant secrets, or permissions. IDs can appear in URLs, logs, analytics, browser history, and referrers.

## 6. Canonicalization and wire representation

A system should have exactly one rule for interpreting an ID across all layers. Subtle parsing differences can introduce access-control bypasses or look up the wrong record.

### Parse once at the right layer

- The HTTP framework handles URL paths and percent-encoding per its rules.
- The JSON parser handles JSON escapes.
- The form parser handles form-field encoding.
- Application code receives parsed values and should not decode them a second time unless the contract requires it.

For example, a path segment is percent-decoded at the routing layer. If application code calls URL decode again, the string can transform a second time and introduce delimiters or a different value than the validated ID.

Do not chain multiple decode/trim/replace steps without defining order and purpose. Parse into an internal ID type once, then pass the parsed type across layers rather than passing raw strings arbitrarily.

### Normalization by ID type

| Type | Appropriate canonicalization | What to avoid |
|---|---|---|
| Integer ID | Parse decimal string per defined domain; serialize in a single canonical form | Arbitrarily accepting signs, whitespace, exponents, or leading zeros |
| UUID | Parse UUID and serialize to canonical form; typically lowercase with hyphens | Inconsistent raw string comparisons |
| Opaque identifier | Preserve bytes/string per contract; handle only specified prefix or alphabet | Automatically lowercasing, trimming, or Unicode-normalizing and altering the ID |

Never canonicalize IDs by guesswork. For a case-sensitive opaque ID, lowercasing can turn one ID into another resource or cause two distinct IDs to collide.

## 7. IDs are not an authorization mechanism

A common mistake is assuming a UUID or opaque ID is hard enough to guess that anyone holding the ID may access the resource. This is an insecure design.

Attackers can obtain IDs from shared URLs, logs, emails, browser storage, API responses, or low-privilege accounts. A long ID does not stop a user from substituting another ID in a request. This flaw commonly leads to Insecure Direct Object Reference (IDOR) or Broken Object Level Authorization (BOLA).

### Authorizing on the exact resource

Insecure example:

~~~text
document = database.findDocumentById(request.documentId)
return document
~~~

Example enforcing user scope:

~~~text
document = database.findDocumentByIdAndTenant(
    parsedDocumentId,
    authenticatedActor.tenantId
)

if document is null:
    return notFound()

authorize(authenticatedActor, "read", document)
return toPublicDocumentResponse(document)
~~~

Function names are pseudocode; what matters is that queries and authorization bind the resource to the proper actor or tenant. If the system uses sharing models, group permissions, or roles, enforce those policies against the specific resource.

### IDs in the body do not identify the caller

Never take userId, ownerId, or tenantId from a request body and treat it as the current actor. Caller identity must come from server-verified authentication. Target IDs in the body identify resources to act upon and must be authorized.

When creating a resource, the server should determine owner/tenant from the authenticated actor or a verified business context. If an API allows specifying another owner, enforce explicit elevated permissions.

### Avoid leaking information through responses

Consider consistent responses for nonexistent resources and unauthorized resources. Some APIs return 404 for both cases to avoid confirming resource existence; others return 403 when policy permits. What matters is choosing an explicit policy and never leaking data inadvertently through error messages, timing differences, or metadata.

## 8. Storage, indexing, and data relationships

ID types must remain consistent from the API down to the database. Avoid letting the same ID be an integer in one place and a string in another, or letting each service parse it with different rules.

### Column types and constraints

- Use integer types matching the numeric domain; never store large integers as floating point.
- Use the database's native UUID type if supported, or a binary/canonical string form with explicit length and collation.
- For opaque IDs, pick column length, collation, and comparison rules matching the alphabet and case sensitivity.
- Add primary-key or unique constraints for IDs.
- Add foreign keys to ensure references point to existing records.
- Index according to real query patterns; account for index size and insert ordering when IDs are random or time-ordered.

Do not use a case-insensitive collation on a string column if opaque IDs are case-sensitive. Conversely, for UUIDs, standardize storage and comparison so uppercase/lowercase variants never create two representations of the same identifier.

### Internal IDs vs. public IDs

Some systems keep internal integer primary keys and add a public ID for APIs. This can reduce exposure of internal structure and aid data migrations, though it introduces a mapping to manage:

- The public ID must be unique and indexed.
- The mapping between public IDs and internal records must be protected.
- APIs return only public IDs when required by contract.
- Logs and events should label ID types clearly to avoid mixing fields.
- Ensure endpoints never accept an internal ID where a public ID is expected, or vice versa.

Name fields meaningfully—such as userId, publicDocumentId, or internalRecordId; avoid an ambiguous generic id field when multiple namespaces exist.

## 9. IDs in APIs, URLs, logs, and events

### API contract

Publish IDs using the right data type and format:

~~~json
{
  "userId": "550e8400-e29b-41d4-a716-446655440000",
  "legacyRecordId": "9223372036854775000",
  "documentId": "doc_7Kp3mQ9rT2"
}
~~~

This example uses strings for all three IDs to preserve exact, consistent representation across clients. An API may publish an integer JSON number if the ID range stays within the safe limits of all supported clients; document that limit explicitly.

Never silently change ID types across API versions. When migrating from integers to UUIDs or opaque IDs, version the API or provide a clear compatibility period, mapping, and deprecation timeline.

### URL paths and queries

Use your router/framework to construct URLs and encode each path segment or query parameter with standard APIs. Never concatenate unvalidated IDs into URLs or apply manual string replacements. For opaque IDs, a restricted alphabet reduces escaping needs, yet standard URL APIs must still be used.

Do not place secret tokens or personal information inside an ID merely because it travels in a URL. URLs can be captured in browser history, access logs, analytics, and referrers. If an ID acts as a capability token granting access, apply dedicated token policies: high entropy, minimal scope, expiration, revocation, and leak mitigation.

### Logs and traces

Log IDs in structured fields with explicit field names and resource types. Do not arbitrarily log entire requests. If an ID contract could allow control characters, represent it safely in logs; better yet, restrict the opaque ID alphabet.

IDs are not always benign: they can link a person's activity across systems. Minimize unnecessary logging of personal IDs, apply proper access controls and retention periods, and keep capability tokens out of traces.

### Events and message queues

Events should declare ID types and schema versions. Consumers must re-parse per contract, authenticate event sources, and enforce idempotency. Do not trust an ID simply because a message arrived from a queue; messages can be stale, duplicated, or emitted by a buggy producer.

If an event carries both tenantId and resourceId, verify their relationship when the consumer loads the resource. Never take tenant from the payload as proof of authorization if the producer is unauthenticated or policy forbids it.

## 10. Common mistakes and mitigations

| Mistake | Consequence | Control |
|---|---|---|
| Parsing bigint via JavaScript Number | Precision loss, querying wrong ID | Transmit decimal strings or use exact integer types |
| Accepting partial strings in integer parsing | Different layers interpret the same ID differently | Validate full syntax then parse strictly |
| Automatically lowercasing opaque IDs | Case-sensitive IDs mutate or collide | Preserve per contract; normalize only if specified |
| Treating UUIDs as secrets | ID exposure leads to unauthorized access without authorization | Enforce authorization on resources |
| Using timestamps or counters as hard-to-guess opaque IDs | Enumeration and inference of creation time/rate | Use CSPRNG or an appropriate ID library |
| Missing unique constraints | Duplicate IDs under race conditions or generator bugs | Add unique constraints and handle conflicts |
| Trusting tenantId from requests | Cross-tenant access | Derive actor from authentication and verify scope |
| Mixing internal IDs and public IDs | Querying wrong namespace, leaking internal structure | Clear naming, distinct types, and controlled mapping |
| Double URL decoding | Validated ID differs from used ID | Parse/decode exactly once at the designated layer |

## 11. Design and review checklist

When adding a new ID or reviewing an endpoint that accepts IDs, verify:

- [ ] The contract defines the ID kind, wire type, alphabet, length, and value domain.
- [ ] Routes, queries, bodies, and forms are parsed consistently; duplicate fields or wrong types are rejected.
- [ ] Integer IDs check full-string syntax, numeric bounds, overflow, and client precision limits.
- [ ] 64-bit integers exceeding JavaScript safe integer bounds are transmitted as strings or exact types.
- [ ] UUIDs are parsed with a standard library, version-checked if needed, and canonicalized to one form.
- [ ] Opaque IDs are not trimmed, lowercased, or Unicode-normalized outside the contract.
- [ ] ID generators use appropriate entropy/sources; unique constraints and foreign keys exist in the database.
- [ ] IDs are never treated as authentication evidence or access grants.
- [ ] Every resource access verifies authorization and tenant/owner scope.
- [ ] API responses return only permitted IDs and fields; errors do not leak resource metadata.
- [ ] URLs are built with standard APIs; logs and events use structured fields and omit secret tokens.
- [ ] Tests cover malformed values, numeric boundaries, invalid UUIDs, case-sensitive opaque IDs, missing IDs, and cross-tenant IDs.

## Conclusion

Integer IDs, UUIDs, and opaque identifiers differ in representation, storage behavior, and predictability. Define an explicit parsing contract, validate ranges and precision, canonicalize appropriately per ID type, and keep data types consistent between APIs and databases. Whether an ID is a long opaque string or a random UUID, authorization must still be enforced against the specific resource and the caller's tenant scope. An ID locates the target object; it never proves who is allowed to use it.
