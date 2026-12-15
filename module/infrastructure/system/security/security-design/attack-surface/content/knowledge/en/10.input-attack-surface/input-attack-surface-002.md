# JSON input: secure ingestion, parsing, and validation

JSON (JavaScript Object Notation) is a widely used data interchange format in APIs, webhooks, configurations, and web services. A JSON request may contain profile details, orders, access permissions, search filters, configurations, or instructions for a workflow. Because data originates from browsers, mobile apps, partners, or other services, the server must treat the entire JSON content as untrusted data until it is parsed and verified against a contract.

**JSON input** is part of the input attack surface: where external data enters the application and can influence decisions, queries, files, URLs, background jobs, or system state. Syntactically valid JSON can still contain wrong-typed values, disallowed fields, oversized data, overly deep structures, or parameters leading to unauthorized actions. A successful parse only proves that the content can be read as JSON syntax; it does not prove that the data is safe or business-valid.

In the `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE` module, it is necessary to inventory endpoints that accept JSON, their senders, schemas, trust boundaries, transformation steps, and downstream data consumers. The goal is to determine what data is accepted, who is allowed to supply it, which resources it can affect, and how to detect anomalous changes.

## 1. JSON is a data format, not proof of trust

JSON has a few basic data types: object, array, string, number, boolean, and null. For example:

```json
{
  "customerId": "cus_12345",
  "quantity": 2,
  "active": true,
  "note": null,
  "items": [
    {"sku": "BOOK-01", "quantity": 1},
    {"sku": "PEN-02", "quantity": 1}
  ]
}
```

This is a syntactically valid JSON structure. However, the application must still verify that `customerId` belongs to the current user, `quantity` is an integer within business limits, the SKUs exist, and the caller is permitted to order those items. JSON has no native data types for dates/times, currency, UUIDs, large integers, or identities; these values are typically represented as strings or numbers and require explicit API conventions.

Some fundamental principles:

- Client data does not automatically become trusted simply because it is sent over HTTPS or comes from an official app.
- Successful JSON parsing does not replace schema validation, authorization, or business validation.
- Fields omitted by the client should not be automatically inferred from other data if doing so affects permissions or ownership.
- Data after validation still needs safe handling when passed into SQL, shell, HTML, templates, URLs, file paths, or other systems.
- Each transformation step can alter the meaning of data; the source, type, and validation state of each field must remain clear.

## 2. Identifying JSON ingestion points and trust boundaries

JSON can enter an application through many paths:

- REST APIs accepting `application/json` from browsers or mobile applications.
- Webhooks receiving payloads from providers or partners.
- GraphQL mutations, RPCs, or API gateways forwarding JSON.
- Message queues, event buses, and workers processing JSON messages.
- Configuration files, import/export, JSON uploads, or migration data.
- Internal services receiving JSON from other workloads.

An endpoint may receive data across multiple layers: CDN/WAF, reverse proxy, API gateway, HTTP framework, JSON parser, middleware, controller, domain service, database, and queue. You must know which layer enforces size limits, which parses, which validates, and which can persist data.

### 2.1. Cataloging JSON-accepting endpoints

For each endpoint or consumer, record at minimum:

| Field | Information to record |
|---|---|
| Endpoint/consumer ID | Identifier of the route, queue consumer, or import feature |
| Sender | User, application, webhook provider, service account, or internal system |
| Method and content type | HTTP method, media type, version, or message format |
| Schema | Accepted schema/version and compatibility rules |
| Authentication | Mechanism for identifying the caller |
| Authorization | Permissions for action, tenant, and resource |
| Size/depth limits | Byte limits, element counts, depth, and parse time |
| Parser/runtime | Framework, library, and parser configuration |
| Downstream | Databases, queues, files, URL fetchers, templates, or called services |
| Data classification | Data type and sensitivity level |
| Owner | Team owning the API or consumer |
| Evidence | Configurations, schemas, redacted logs, and verification date |

Do not inventory only public routes. An internal message queue may also receive data from multiple producers; if one producer is compromised, the consumer can become a propagation path to other systems. "Internal" describes network location, not proof that data has been validated.

### 2.2. Mapping the data flow

For critical endpoints, describe the path from source to impact:

```mermaid
flowchart LR
    Client["Client / Partner"] --> Gateway["API Gateway\nTLS, size limit, rate limit"]
    Gateway --> Parser["JSON parser"]
    Parser --> Schema["Schema + type validation"]
    Schema --> Authz["Authorization + business rules"]
    Authz --> Service["Application service"]
    Service --> DB["Database"]
    Service --> Queue["Message queue"]
    Service --> External["External API / file / URL"]
    Gateway --> Telemetry["Redacted logs and metrics"]
    Service --> Telemetry
```

Mark where data becomes more trusted, where permissions are checked, where data is normalized, and where impact can occur. If JSON data is forwarded to a queue or another service, ensure the consumer continues to validate the contract and appropriate permissions; never implicitly trust every message simply because it comes from an internal queue.

## 3. Verifying media type, encoding, and syntax

Before parsing, the application needs to verify the content type and input data limits.

### 3.1. Content-Type

JSON-accepting APIs should explicitly specify supported media types, usually `application/json`, optionally allowing charset parameters per contract. Do not parse any body as JSON just because the client sends an arbitrary header. If an endpoint only supports JSON, reject mismatched media types with a clear and consistent error response.

A client-sent `Content-Type` header does not prove the body actually matches that format. The parser must verify syntax. At the same time, avoid sniffing or automatically trying multiple parsers on the same body if doing so creates behavioral discrepancies between layers.

### 3.2. UTF-8 and text data

JSON exchanged over the network is typically UTF-8 encoded. Use a standards-compliant parser, reject invalid byte sequences per contract, and avoid ambiguous transcoding steps. Do not auto-repair malformed data in ways that cause two systems to interpret it differently.

Unicode allows certain characters to be represented by multiple visually equivalent code point sequences. If a field serves as an identifier, username, resource name, or lookup key, define consistent normalization and comparison policies. Do not arbitrarily normalize passwords, signatures, tokens, or data where byte-level representation is significant.

### 3.3. Never use eval to parse JSON

JSON must be parsed using the language or framework's JSON parser, such as `JSON.parse` in JavaScript or `json.loads` in Python. Never use `eval`, `Function`, or expression evaluation mechanisms to read JSON content. Executing input data can turn data into code running with the application's privileges.

A standard parser only converts JSON text into data structures; it does not automatically verify permissions, business types, or content. Those steps must be performed separately after parsing.

## 4. Schema validation: verifying structure and data types

A schema defines the allowed structure of a request: required fields, types, limits, enums, nested structures, and policy for unknown fields. JSON Schema is a common way to describe contracts, though equivalent validators in a framework or language can be used.

Example simple schema for an order creation request:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["items"],
  "properties": {
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 50,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["sku", "quantity"],
        "properties": {
          "sku": {"type": "string", "minLength": 1, "maxLength": 40},
          "quantity": {"type": "integer", "minimum": 1, "maximum": 20}
        }
      }
    },
    "note": {"type": "string", "maxLength": 500}
  }
}
```

This schema restricts basic structure and types. It does not yet prove the SKU exists, the user is authorized to purchase that item, the price is valid, or stock is available. Those conditions belong to business validation and authorization.

### 4.1. Data types must be exact

Do not automatically coerce every value. For example, `"quantity": "5"` is a string, not an integer. If the API requires an integer, reject it instead of silently converting. Type coercion can create discrepancies between the parser, validator, and business logic.

Explicitly verify:

- String: min/max length, format, encoding, and allowed character/value set.
- Number: integer vs. floating point, min/max bounds, finite values, and precision.
- Boolean: accept only `true` or `false` per schema; do not treat the string `"false"` as boolean.
- Array: maximum element count, element types, and whether duplicates are allowed.
- Object: required fields, optional fields, unknown fields, and nesting depth.
- Null: whether allowed and how it differs from omitting the field.

### 4.2. Unknown fields and mass assignment

A common mistake is mapping the entire JSON object directly onto a model/database entity. A client may send additional fields such as `role`, `isAdmin`, `ownerId`, `balance`, `tenantId`, or `approved` even if the API did not intend to allow them. If the application automatically binds these fields, users can modify properties they should not control. This is mass assignment or over-posting.

Use a request DTO or field allowlist for each operation. For example, a display name update endpoint only accepts `displayName`; it does not accept the entire `User` object. Server-managed fields such as owner, role, tenant, payment status, and permissions must come from the authenticated identity or server-side business logic.

For unknown fields, choose an explicit policy:

- Reject the request if the contract requires a strict schema.
- Or ignore unsupported fields in an API with a defined compatibility strategy.
- Never silently map unfamiliar fields onto internal models.
- Record safe metrics or logs on schema mismatches to detect outdated clients, integration bugs, or probing behavior.

`additionalProperties: false` in the schema example is a strict choice. For APIs needing versioned extensibility, allow a dedicated extension object with clear namespacing and limits rather than allowing arbitrary fields at the root level.

## 5. Distinguishing missing fields, null, empty strings, and default values

These states can carry different business meanings:

| JSON form | Possible meaning | Must specify |
|---|---|---|
| Field omitted | Caller did not provide it or requested no change | Keep existing, use default, or reject? |
| `"field": null` | Caller explicitly sent null | Clear value, denote unknown, or invalid? |
| `"field": ""` | Empty string | Is it accepted? |
| `"field": 0` | Zero | Valid value or confused with missing data? |
| `"field": false` | Boolean false | Explicit value that must be preserved? |

Do not use generic truthy/falsy checks to determine whether a field was sent. In JavaScript, `0`, `false`, `""`, `null`, and `undefined` behave differently; other languages also have their own rules. Check key presence first, then check type and value.

This is especially important for `PATCH`. Depending on the API contract, an omitted field may mean "no change", whereas `null` may mean "clear value". With JSON Merge Patch, `null` typically denotes removing a member; with JSON Patch, changes are expressed as a separate list of operations. Do not apply a single rule blindly to every endpoint; document the semantics and check permissions for each field.

## 6. Ambiguous JSON cases requiring consistent handling

### 6.1. Duplicate object keys

A JSON object can be sent with duplicate member names, for example:

```json
{
  "role": "user",
  "role": "admin"
}
```

Member names in a JSON object should be unique. When duplicate keys appear, different parsers may keep the first value, keep the last value, reject, or handle them differently. If the WAF, gateway, validator, and application disagree, the same request can be interpreted differently across layers.

For sensitive data, use a parser or validation step capable of detecting and rejecting duplicate keys before forwarding data. Do not rely on field ordering or assume every library retains the same value.

### 6.2. Large numbers and precision

Some JavaScript runtimes represent JSON numbers using a floating-point `Number` type. Integers larger than the safe precision limit (2^53 − 1) may be rounded during parsing. If an API uses 64-bit integers, large IDs, or financial values, specify an appropriate representation, typically a formatted string or an exact numeric type on both sides.

Do not use standard binary floating point for monetary calculations when decimal precision is required. Amounts can be represented as integers in the smallest unit (such as cents) or decimal strings per contract using an appropriate decimal library. The server must check limits, currency, and rounding rules.

### 6.3. Unicode and visually similar characters

Two strings can look identical yet have different code points, such as Latin letters and similar Cyrillic characters, or accented characters in decomposed vs. precomposed forms. This can cause confusion in account names, hostnames, file names, and lookup keys.

For identifiers, choose an allowed character set, normalization rules, and consistent comparison rules. For hostnames, use domain-standard parsers/validators and handle IDNs explicitly. Do not automatically lowercase or normalize every string if the contract forbids it, as doing so can alter data or invalidate signatures.

### 6.4. Deep nesting and anomalous structures

JSON allows nested objects and arrays. A body with extreme depth, many nodes, many fields, or very long strings can consume parser/validator CPU, memory, and stack. Limiting body bytes is necessary but insufficient; a small payload can still contain many nesting levels or vast numbers of short elements.

Set limits on depth, node count, element count, field count, string length, key count, and processing time. Use parsers with appropriate limits or streaming validation when payloads are large. Reject structures exceeding thresholds before passing them to resource-intensive steps.

## 7. Prototype pollution and object manipulation in JavaScript

`JSON.parse` creates JavaScript objects from input data. When an application merges untrusted objects into other objects using unsafe merge functions or handles keys such as `__proto__`, `constructor`, and `prototype` specially, prototype pollution can occur. The impact depends on the library and how the application uses affected objects; it can alter property lookup behavior or open paths to authorization flaws and code execution in certain exploit chains.

Example of a payload that must be treated as untrusted data:

```json
{
  "__proto__": {
    "isAdmin": true
  },
  "constructor": {
    "prototype": {
      "isAdmin": true
    }
  }
}
```

Mitigation measures:

- Do not merge arbitrary JSON objects into configuration objects or prototype-sensitive objects.
- Use a schema allowlist and copy only allowed fields.
- When appropriate, use prototype-less objects (`Object.create(null)`) for maps holding user-controlled keys.
- Explicitly reject or handle dangerous keys such as `__proto__`, `constructor`, and `prototype` in vulnerable structures.
- Keep merge, template, and utility libraries updated with vendor patches.
- Do not use `in` or inherited property checks instead of own-property checks when permission logic depends on field presence.
- Test across parsing, merging, cloning, and serialization paths; bugs may arise after parsing rather than inside `JSON.parse`.

Not every occurrence of `__proto__` in JSON automatically causes prototype pollution. Risk arises when the application or a library processes the object unsafely. Inspect specific data flows and object operations.

## 8. Resource limits and denial-of-service prevention

A JSON endpoint can be abused with large bodies, deeply nested structures, very long arrays, huge strings, expensive regex validation, or high request volume. Successful parsing does not mean processing the payload is resource-safe.

Limits should be designed around business requirements:

- **Body size:** limit bytes at the gateway and application; do not trust `Content-Length` alone because requests may use chunked transfer or traverse proxies.
- **Depth:** limit object/array nesting depth.
- **Node/member count:** limit total elements and fields.
- **String length:** limit per-field and total text data.
- **Array length:** limit lists, batch sizes, and child object counts.
- **Numeric range:** bound values to avoid numeric overflow or oversized operations.
- **Parse/validation time:** appropriate timeouts and CPU limits.
- **Request rate/concurrency:** limit per client, identity, endpoint, and system-wide.
- **Downstream work:** limit queries, queue tasks, URL fetches, files, and invoked services.

Do not set a single body limit for every API if requirements differ. Metadata upload endpoints, small webhooks, and batch imports have different valid sizes. Each endpoint should have use-case-based limits, alerts when approaching thresholds, and defined handling for clients exceeding limits.

For batches, process in bounded chunks with backpressure rather than loading the entire payload into memory and spawning millions of tasks. If streaming is supported, still enforce total byte, element, and time limits to prevent an unbounded stream.

## 9. JSON input and downstream injection

JSON does not inherently cause SQL injection, command injection, or XSS. Risk arises when the application uses values inside JSON to build statements, queries, markup, paths, or requests without safe mechanisms.

### 9.1. SQL/NoSQL injection

Do not concatenate JSON field values into SQL statements. Use parameterized queries or prepared statements; dynamic table names, column names, and sort directions must be chosen from an allowlist because not every position in a SQL statement can be bound as a value.

For NoSQL, avoid passing client-submitted objects directly as query filters. A payload such as `{"$ne": null}` can act as an operator in some query APIs. Construct queries from allowed fields and validated data types, never allowing clients to specify arbitrary operators.

### 9.2. Command and template injection

Do not pass strings from JSON into shell commands, expression evaluators, or templates as executable code. If external programs must be invoked, use execution APIs with separate arguments, allowlisted commands and arguments, and restricted process privileges. With templates, keep data separate from expressions and use context-aware escaping.

### 9.3. XSS and output encoding

A JSON field containing HTML or strings with special characters may be stored and later rendered on an admin or user page. Parsing JSON does not remove XSS. When displaying data, apply output encoding for HTML, attribute, URL, or JavaScript context; avoid passing data into `innerHTML` or unsafe inline scripts. If HTML is intentionally allowed, use an appropriate sanitizer with an explicit allowlist and policy.

### 9.4. Path traversal and file operations

If JSON contains `fileName`, `path`, `template`, or an object key, do not concatenate that value directly into system paths. Normalize paths, restrict to an allowed root directory, reject traversal, and check symlinks/race conditions per environment. Better yet, use internal resource IDs instead of letting clients choose absolute paths.

### 9.5. SSRF via URLs in JSON

A field such as `callbackUrl`, `imageUrl`, or `importUrl` can cause the backend to send requests to caller-controlled addresses. Without restrictions, the application may reach loopback, private networks, link-local addresses, or metadata services. Allow only required schemes/hosts, verify DNS and redirects, restrict ports, timeouts, and sizes, and execute fetches in an environment with egress policies.

For every JSON field capable of triggering downstream actions, document the consuming system and corresponding controls. Syntactic validation or URL format regexes are insufficient to prevent SSRF.

## 10. Authorization must be tied to resources and actions

Schema validation answers "is the data structurally valid?"; authorization answers "does the caller have permission to perform this action on this resource?". The two steps do not replace each other.

Example request:

```json
{
  "accountId": "acct_9002",
  "ownerId": "user_77",
  "role": "admin",
  "displayName": "Lan"
}
```

If the user is only allowed to change their own `displayName`, the server should obtain the account/user identity from the verified session or access token, check permission on the resource, and update only the allowed field. Never trust `ownerId` or `role` in the body to determine permissions.

Questions to verify:

- Is the caller authenticated and where is the identity derived from?
- Does the caller have permission for this exact tenant, account, or object?
- Which fields are caller-controlled and which may only be modified by the server?
- Is current state checked before state transitions?
- Is a valid ID belonging to another user rejected?
- Can price, balance, payment status, or permissions be altered by changing fields in JSON?
- Are permissions re-checked in workers when messages are processed asynchronously?

Do not use hard-to-guess IDs as a substitute for authorization. UUIDs or random IDs can still be leaked, shared, or guessed in certain contexts; the server must always enforce resource-level permissions.

## 11. JSON Patch, Merge Patch, and partial updates

Partial update APIs commonly use `PATCH`. Two popular formats have different semantics:

- **JSON Patch** (`application/json-patch+json`) expresses a list of operations such as `add`, `remove`, `replace`, `move`, `copy`, and `test` on JSON Pointer paths.
- **JSON Merge Patch** (`application/merge-patch+json`) expresses an object of changes; a member with value `null` typically means deleting the corresponding member.

Because patches can alter multiple fields and paths, they require strict controls:

- Allowlist permitted operations and paths.
- Reject modifications to server-managed fields such as owner, role, tenant, balance, or approval status unless the caller holds specific privileges.
- Check permissions on both the target object and every modified path/field.
- Limit operation count, path length, patch size, and depth.
- Explicitly define semantics for `null`, omitted fields, and array replacements.
- Handle `test` operations and concurrency control to prevent overwriting newer updates.
- Apply transactions or optimistic concurrency when multiple clients can update the same resource.

Do not apply arbitrary patches directly to domain objects or ORM entities. Translate the patch into permitted changes and check permissions and business rules before persisting.

## 12. Error handling and safe responses

When JSON is invalid or fails schema checks, return structured, consistent errors without leaking internal details. You may provide the field name and error type sufficient for the client to fix the request, but avoid returning stack traces, system paths, table names, queries, secrets, or another user's data.

Illustrative response:

```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Request does not meet the required structure.",
    "details": [
      {"field": "items[0].quantity", "reason": "must_be_integer"}
    ],
    "requestId": "req_example_01"
  }
}
```

Error details should match the API's exposure level. For authentication or authorization errors, do not disclose the existence of sensitive resources if policy requires generic responses. Record technical details in access-controlled internal logs, linked by request ID for investigation.

Distinguish error categories at the contract level:

- Invalid JSON syntax.
- Unsupported media type or encoding.
- Size or structural limits exceeded.
- Schema/type validation failure.
- Caller unauthenticated or unauthorized.
- Structurally valid data violating business rules.
- Transient error in a dependent system.

Do not use differing error messages to inadvertently expose sensitive data or enable probing of internal schemas. However, responses should be clear enough that legitimate clients can fix errors without knowing implementation details.

## 13. Logging and monitoring JSON input

Logs help detect anomalous requests, schema drift, and attacks. However, JSON bodies can contain passwords, access tokens, API keys, personal data, payment information, or private content. Logging full bodies by default can create a new repository of sensitive data.

Log at the necessary metadata level:

- Request ID, endpoint, method, content type, and timestamp.
- Authenticated caller/client ID in an appropriate form.
- Body size, depth, field count, or element count as needed.
- Schema version and validation outcome.
- Error code, normalized field path, and error type.
- Authorization outcome and action type, without recording secret data.
- Rate-limit signals, parse time, queue latency, and downstream errors.
- Parser/schema version and related configuration changes.

Do not log passwords, tokens, cookies, API keys, secrets, sensitive personal data, or full payloads by default. If partial bodies must be retained for investigation, redact according to schema, encrypt, restrict access, set retention, and control data exports. Do not redact only in the application; inspect the gateway, WAF, APM, distributed tracing, crash reports, and request replay tools.

Signals to monitor:

- Spikes in JSON parse errors or schema validation failures.
- Unusual numbers of unfamiliar fields, duplicate keys, or anomalous data types.
- Payloads exceeding byte, depth, array length, or parse-time limits.
- Rising rate of authorization-rejected requests.
- A client sending sensitive fields outside the contract.
- An endpoint beginning to receive a new schema version or content type.
- Increase in requests triggering abnormal downstream queries, URL fetches, or queue tasks.

An erroneous request is not necessarily an attack; it may be an outdated client or implementation bug. Combine frequency, identity, source, and impact to prioritize investigation.

## 14. Controlled JSON input review process

A review engagement can follow these steps:

1. **Lock scope:** identify APIs, webhooks, queue consumers, file imports, and environments authorized for review.
2. **Collect contracts:** gather OpenAPI specs, JSON Schemas, DTOs, parser configs, and versioning docs from authoritative sources.
3. **Map data flows:** identify parsers, validators, authorization, domain services, databases, queues, and external systems called.
4. **Inspect parsers:** verify library, version, UTF-8 handling, duplicate-key behavior, number handling, and resource limits.
5. **Inspect schemas:** required fields, types, ranges, lengths, enums, nesting depth, array counts, and unknown-field policy.
6. **Verify permissions:** test server-managed fields, cross-tenant IDs, sensitive fields, and out-of-allowlist patch paths in an approved environment.
7. **Inspect downstream handling:** verify parameterized queries, output encoding, path/URL allowlists, and safe object handling.
8. **Inspect errors and telemetry:** confirm responses do not leak internals, logs do not contain secrets, and alerts detect anomalous behavior.
9. **Prioritize and remediate:** link findings to assets, owners, impact, evidence, and remediation deadlines.
10. **Re-verify:** test both valid requests and rejected requests after updating schemas or code.

Only perform active testing on endpoints and data within the authorized scope. Use test accounts, payloads without real data, and rate limits. Never send payloads that modify production data without approval and a recovery plan.

## 15. Example: user profile update endpoint

An API receives a request:

```json
{
  "displayName": "Mai Anh",
  "email": "mai@example.test",
  "role": "admin",
  "tenantId": "tenant-02",
  "isVerified": true
}
```

The endpoint is designed for users to update their display name. If the controller binds the entire JSON into the `User` object, the `role`, `tenantId`, and `isVerified` fields can create a mass assignment vulnerability. If `email` can be changed, that operation also requires a separate verification workflow. If `tenantId` is trusted from the body, a user might attempt to write to another tenant.

Safer design:

- The endpoint schema allows only `displayName` (and fields genuinely belonging to this feature).
- The server derives `user ID` and `tenant ID` from the authenticated identity.
- The server verifies the caller has permission to update the corresponding profile.
- The backend constructs an update DTO containing only allowed fields and enforces length/character limits.
- `role`, `tenantId`, and `isVerified` are managed through separate, higher-privilege workflows.
- If email is updated at a different endpoint, the system sets a pending-verification state and does not use the new email as a recovery channel before verification.
- Logs record request ID, caller ID, changed fields, and outcome; unnecessary sensitive data is not logged.

This example illustrates that a JSON request can be valid in syntax and overall schema yet still not be permitted to perform every change. Contracts must match the purpose of each endpoint rather than sharing one large `User` schema across all operations.

## 16. Testing checklist

Execute in an approved test environment and in-scope endpoints:

| Case | Expected outcome |
|---|---|
| Schema-valid JSON | Accepted if caller is authorized and data is business-valid |
| Malformed JSON syntax or encoding | Rejected before business processing |
| Unsupported Content-Type | Rejected per contract |
| Wrong-type or out-of-range field | Schema validation fails |
| Extra server-managed field sent | Rejected or ignored per explicit policy; no permission/resource change |
| Duplicate object key | Rejected or handled consistently per published parser policy |
| Integer exceeding runtime safe precision | Not silently rounded; handled per specified data type |
| Oversized body or overly deep structure | Bounded before causing resource exhaustion |
| Array/string exceeding limits | Rejected in a controlled manner |
| `null`, missing field, `false`, `0`, and empty string | Follow exact contract semantics |
| `__proto__` or special keys in object | Do not alter prototypes or permissions unexpectedly |
| Cross-tenant ID | Authorization rejects |
| JSON values used in SQL/HTML/path/URL | Handled with context-appropriate safe mechanisms |
| JSON Patch path outside allowlist | Rejected |
| Logs and traces | Contain no secrets or out-of-policy sensitive payloads |

Retain redacted sample requests, schema versions, endpoints, timestamps, and outcomes. Also test valid cases to ensure protections do not break required functionality.

## 17. Common mistakes

- **Treating successful JSON parsing as safe data:** parsers only confirm syntax.
- **Using eval to read JSON:** turns data into executable code.
- **Checking only Content-Type:** headers do not prove the body matches the format.
- **Missing or overly broad schemas:** applications accept unexpected fields and types.
- **Binding full objects to models:** creates mass assignment and modification of server-managed fields.
- **Using truthy/falsy to check fields:** confuses `false`, `0`, `null`, empty strings, and missing fields.
- **Ignoring duplicate keys:** gateway and application may interpret the same request differently.
- **Failing to handle large numbers accurately:** IDs or monetary values may be rounded.
- **Limiting only body byte size:** deep payloads or high node counts can still exhaust resources.
- **Merging untrusted objects:** can introduce prototype pollution in certain libraries/usages.
- **Trusting schema instead of authorization:** properly typed data can still belong to someone else's resource.
- **Concatenating data into queries, commands, HTML, or URLs:** creates downstream injection.
- **Logging entire bodies:** creates storage of tokens, passwords, and personal data.
- **Testing only synchronous APIs:** misses queue consumers and internal messages that may receive external data.

## 18. Self-check

1. Why can syntactically valid JSON still lead to security flaws or business-rule violations?
2. How do schema validation and authorization answer two different questions?
3. When does mass assignment occur, and why do DTOs/field allowlists reduce the risk?
4. How can duplicate keys and large integers create discrepancies between parsers or runtimes?
5. Why must body size limits be paired with depth, node count, and array length limits?
6. Which object-processing steps after JSON parsing does prototype pollution depend on?
7. How can a `callbackUrl` field in JSON introduce SSRF risk?
8. When reviewing a PATCH endpoint, what must be verified regarding paths, fields, `null`, permissions, and update concurrency?

Once you can answer these questions, you can inventory JSON ingestion points, trace data paths, verify syntax and schemas, handle ambiguous cases, enforce resource limits, and protect data-consuming systems. Secure JSON input requires combining appropriate parsers, explicit validation, resource-level authorization, safe downstream handling, and controlled monitoring to reduce the attack surface of applications and APIs.
