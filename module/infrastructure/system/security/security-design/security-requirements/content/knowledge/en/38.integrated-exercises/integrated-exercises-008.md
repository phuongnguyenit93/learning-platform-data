# Designing an Input Validation Policy

## 1. Practice Exercise Objectives

A requirement like "the system must validate input" is insufficient to design, implement, or accept. It fails to state which inputs to check, which representations are accepted, where limits lie, and how to react when checks fail.

In this integrated practice exercise, you translate information security goals and threat models into an **input validation policy**: a policy defining conditions for data acceptance, how data is interpreted, and mandatory behavior when data fails requirements. The policy must trace from risks to requirements, enforcement locations, and test evidence.

After this lesson, you should be able to:

- Distinguish syntactic, semantic, access-control, and business-state validity checks.
- Specify data types, value domains, resource limits, normalization, and handling of missing or unknown fields.
- Write security requirements with IDs, conditions, behaviors, and measurable acceptance criteria.
- Identify which checks belong at the HTTP edge, parser, business layer, database, and file-processing pipeline.
- Design valid, invalid, boundary, adversarial, and concurrency tests; explain what evidence proves a requirement is met.

The exercise output is a specification package deliverable to developers, testers, and operators. Thresholds in the scenario below are exercise decisions, not security thresholds applicable to every system.

## 2. Scenario: Payment Request Creation API

An expense-management platform serves multiple enterprises, each enterprise being a tenant. Authorized employees can create payment requests for suppliers belonging to their enterprise. Records may attach documents already uploaded to the system.

Policy scope:

```http
POST /v1/payment-requests
Content-Type: application/json
Idempotency-Key: req-20261128-0001
```

Example valid body:

```json
{
  "supplier_id": "bd94ce6b-1cd6-4f24-93aa-3d61a617edc7",
  "currency": "VND",
  "amount": "1250000",
  "invoice_number": "INV-2026/008",
  "due_date": "2026-12-15",
  "description": "Thanh toán thiết bị cho văn phòng",
  "attachment_ids": [
    "ea8e3f54-8272-4ef8-944a-99c9c1b0c783"
  ]
}
```

To make examples and date test cases reproducible, pin the server clock at business date `2026-11-28`, in timezone `Asia/Ho_Chi_Minh`. In production, business date is taken from the server clock, never from the client.

### 2.1. Finalized Business Decisions

- Caller must be authenticated and hold `payment_request:create` permission in the current tenant.
- `tenant_id` and `requested_by` come from the server-verified authentication context.
- Initial `status` is server-assigned as `DRAFT`; this API neither transfers funds nor self-approves.
- Supplier must belong to the current tenant and be active.
- Each combination `(tenant_id, supplier_id, invoice_number)` may create at most one request within the exercise scope; canceling a request does not free this combination.
- Accept only `VND` and `USD`. The exercise uses limits `1..100000000` VND or `0.01..10000.00` USD per request.
- Due date falls within the closed interval from the current business date to 90 days later, inclusive of both ends.
- Attached files must belong to the caller's permitted scope, have finished inspection, and bind to immutable content.

If a business decision changes, policy and related test cases must change together. Do not leave implementers guessing limits, timezones, or rounding rules.

### 2.2. Assets and Trust Boundaries

Assets to protect include payment-request correctness, isolation between enterprises, invoice data, availability, and investigative trails.

Clients, hidden form fields, browser JavaScript, filenames, and uploader-supplied metadata are all untrusted sources. An internal service must also check data received across its boundary per the corresponding contract; an "internal" label does not prove inputs are valid.

Browser-side checks help users fix errors early. The server bears responsibility for final decisions. The database maintains invariants that must be protected against concurrent requests.

## 3. Identifying Risks Before Writing Rules

Start from behaviors that can cause harm, then identify rules that can prevent or bound them.

| Risk ID | Threat scenario or defect | Consequence to prevent |
| --- | --- | --- |
| R-01 | Huge JSON, deep nesting, or duplicate keys causing components to interpret differently | Resource exhaustion or checking one value while using another |
| R-02 | Client sends `tenant_id`, `requested_by`, `status`, or internal attributes | Assigning data to another tenant, spoofing creator, or bypassing approval flows |
| R-03 | Supplier or file ID is syntactically valid yet outside permissions | Unauthorized referencing and leaking object existence |
| R-04 | Negative amounts, floating-point numbers, ambiguous number formats, or exceeding limits | Financial value distortion and bypassing business limits |
| R-05 | Spoofed file types, unscanned files, or replaced content after checking | Using malicious or unapproved content |
| R-06 | Two requests both check "invoice does not exist yet" then both write | Duplicate records and duplicate downstream jobs |
| R-07 | Input concatenated into queries, HTML, or logs | Injection, browser script execution, or log forging |
| R-08 | Error messages or logs contain full payloads, tokens, or invoice data | Information leakage and expanded exposure of sensitive data |
| R-09 | Layers use different normalization or schemas | Inconsistent checks and hard-to-spot compatibility bugs |
| R-10 | Invalid requests repeat continuously or trigger expensive file processing | Exhausting processing budgets even though each request is below size limits |

Distinguish decision types clearly:

| Check type | Question to answer | Example |
| --- | --- | --- |
| Syntax and structure | Is it readable and well-shaped? | Body is a JSON object with no duplicate keys |
| Value domain | Is the value within the accepted set? | `currency` is only `VND` or `USD` |
| Cross-field semantics | Do fields make sense combined? | VND has no decimals; due date is not in the past |
| Authorization | Does the caller have permission to perform and reference? | Permitted to create and use specified files |
| State and invariants | Do conditions still hold at commit? | Supplier still active; unique invoice key unclaimed |

Input validation supports downstream layers without replacing them. A valid UUID does not prove access permissions; a valid text string does not guarantee safety when concatenated into HTML or SQL.

## 4. Contract at the HTTP Edge and Parser

Policy `IVP-PAYMENT-1.0` applies the following rules to the exercise endpoint.

| Component | Mandatory rule | Outcome on violation |
| --- | --- | --- |
| Method | Accept only `POST` at this endpoint | `405` |
| Content type | Accept `application/json`; no charset or charset UTF-8, case-insensitive label match | `415` if unsupported type or charset |
| HTTP content encoding | Accept only absent `Content-Encoding` or value `identity` | `415` for compressed payloads in this version |
| Body size | Maximum 16384 actual received body bytes, including JSON whitespace, excluding headers | `413` when exceeded |
| Character encoding | Valid UTF-8; reject invalid Unicode or unpaired surrogates after JSON decoding | `400` |
| Syntax | Exactly one complete JSON document with no trailing data | `400` |
| Root | Root must be an object, not an array, string, number, or `null` | `422` if valid JSON with wrong root type |
| Depth | Maximum 4 containers; root counts as 1, nested object or array adds 1 | `400` when parser hits limit |
| Property count | Each object has at most 20 property names | `400` when parser hits limit |
| Duplicate keys | Reject duplicate key names after JSON escape decoding, in any object | `400` |
| Unknown properties | Root has only the seven properties in Section 6's matrix | `422`; do not silently ignore |
| Idempotency header | Exactly one `Idempotency-Key`, 8–64 ASCII characters in `[A-Za-z0-9_-]`; case-sensitive comparison | `400` if missing or invalid |

Byte limits must be enforced while streaming, even if the client omits or falsifies `Content-Length`. Stop reading when exceeding the threshold; do not allocate the entire body before checking. Proxies, HTTP servers, and applications must align on this limit.

Depth and key-count limits protect resources inside the parser before constructing the full data tree. Checking only after parsing into an in-memory object fails this purpose.

The following example must be rejected, even if a framework defaults to keeping the first or last value:

```json
{
  "amount": "1000",
  "amount": "999999999"
}
```

Similarly, `"amount"` and `"\u0061mount"` count as the same key name. The policy does not allow proxies, schema validators, and object mappers to pick different values.

## 5. Normalization Rules and Interpretation Order

Normalization can alter data meaning and must therefore be specified per field. Do not apply one generic "sanitization" function to the whole payload.

1. Apply resource limits and HTTP/UTF-8/JSON decoding exactly once at the appropriate layer.
2. Verify JSON types and structure before transforming values.
3. Apply the exact permitted normalization for each field.
4. Check conditions on the normalized representation; convert to the chosen domain type.
5. Use that exact validated value and domain type for processing and storage.

Specific rules:

- `supplier_id` and each `attachment_id` must be canonical 36-character lowercase UUIDs with hyphens in standard positions. Do not trim, fix malformed IDs, or accept compact formats a parser library might tolerate.
- `currency` must match `VND` or `USD` exactly. Do not auto-uppercase lowercase strings.
- `amount` must be a JSON string matching the grammar in Section 6. Do not trim or accept thousands separators, plus signs, or scientific exponents.
- `invoice_number` uses ASCII as specified; do not auto-uppercase, strip spaces, or alter separators as that can change deduplication keys.
- `due_date` is parsed strictly into a calendar date, never auto-rolling a non-existent date to the next day.
- `description` converts CRLF or CR to LF, then applies Unicode NFC normalization. Measure length on this result. Do not trim; all-whitespace strings remain valid text in this scenario.
- Do not URL-decode strings again after extracting from JSON. Fields holding URLs or encoded data, if added later, need separate contracts.

For example, `amount = " 1000 "` is rejected rather than fixed to `"1000"`. For Vietnamese descriptions, canonically equivalent Unicode representations are normalized to NFC for consistent limit enforcement and storage.

Do not apply `description`'s NFC rule to passwords, tokens, signatures, or identifiers lacking a similar contract. Arbitrary normalization can break verification of such values.

## 6. Per-Field Validation Matrix

The five fields `supplier_id`, `currency`, `amount`, `invoice_number`, and `due_date` are required. `description` and `attachment_ids` are optional. For every permitted field, **explicitly sending `null` is rejected**; absent and null are not synonymous.

| Field | Type and rules | Missing, empty, and default |
| --- | --- | --- |
| `supplier_id` | Canonical lowercase UUID string; references an active supplier in tenant and within usage rights | Missing, `null`, empty: error |
| `currency` | String, one of `VND`, `USD` | Missing, `null`, empty: error |
| `amount` | String max 12 chars, full-match against pattern below and matching currency rules | Missing, `null`, empty: error; no default |
| `invoice_number` | ASCII string 1–40 chars, full-match against pattern below | Missing, `null`, empty: error |
| `due_date` | Exact 10-char `YYYY-MM-DD` string; valid calendar date, from business date through business date + 90 days | Missing, `null`, empty: error |
| `description` | String; after normalization max 1000 Unicode code points and 4096 UTF-8 bytes; disallow C0/C1 control chars except LF and TAB | Missing: `""`; sending `""`: valid; `null`: error |
| `attachment_ids` | Array of max 5 unique canonical UUID strings; per-file and total size meet Section 7 | Missing: `[]`; sending `[]`: valid; `null`: error |

Both patterns require **full-string matching**, not substring matching:

```text
amount:         (?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,2})?
invoice_number: [A-Z0-9][A-Z0-9/-]{0,39}
```

Digits in both patterns are ASCII `0..9`; do not replace with a character class that accepts Unicode digits. When embedding patterns into JSON, YAML, or source code, apply escaping rules for that exact format.

### 6.1. Monetary Amounts and Currencies

After syntax checks, parse using an exact decimal type, such as `BigDecimal` in Java. Never go through `float` or `double`, and never round an invalid value into a valid one.

| Currency | Input representation | Value domain | Canonical stored/returned representation in exercise |
| --- | --- | --- | --- |
| VND | Integer part only, no decimal point | `1 <= amount <= 100000000` | Integer string, e.g., `"1250000"` |
| USD | Integer part, or fractional part of 1–2 digits | `0.01 <= amount <= 10000.00` | Two decimal places, e.g., `"12.00"` |

Examples:

- `VND / "1"` is valid; `VND / "1.0"` is rejected per the chosen representation policy.
- `USD / "12.3"` is valid and stored/returned as `"12.30"` without altering value.
- `USD / "0.001"` is rejected; do not round to `"0.00"` or `"0.01"`.
- `"01"`, `"+1"`, `"1e3"`, `"1,000"`, and JSON number `1000` are rejected.
- `VND / "100000001"` is syntactically valid yet exceeds the limit and is rejected.

These are exercise input conditions. Approval limits, role-based spending caps, or anti-fraud rules, if any, must be specified as separate business/authorization conditions.

### 6.2. Dates and Length Measurements

`due_date` is a calendar date, not an instant. Do not accept timestamps like `2026-12-15T00:00:00Z` and slice the date off. Date decisions use one pinned business date for the request execution; do not read clocks piecemeal such that results shift right at midnight.

With fixture `2026-11-28`, the two valid boundaries are `2026-11-28` and `2027-02-26`. `2026-11-27` and `2027-02-27` lie outside the allowed interval.

"1000 characters" for `description` means 1000 Unicode code points after normalization, not 1000 bytes, 1000 UTF-16 code units, or 1000 visually perceived graphemes. A composite emoji can occupy multiple code points. The UI should use the same measurement algorithm as the server and explain limits accurately to users.

## 7. Policy for Referenced Objects and Files

ID checking comprises syntactic checking and checking the target object the ID points to. Passing the first step does not permit skipping the second.

### 7.1. Suppliers and Tenant Isolation

- Queries must scope by the tenant from the authentication context and the caller's usage permissions.
- The supplier must be active when invariants are checked and the new request is persisted.
- Non-existent suppliers and suppliers outside the caller's scope both return `404 REFERENCE_NOT_FOUND` once the request passes syntactic checks.
- Never return tenant names, supplier names, or real statuses of objects the caller is not permitted to see.

Uniform error messages reduce information leakage via responses. If the threat model covers timing or traffic inference, corresponding controls and tests are needed; identical status codes alone do not close all such channels.

### 7.2. Uploaded Files

The endpoint accepts file IDs only, never arbitrary URLs or filesystem paths. The service does not fetch content from client-supplied URLs in the payload.

Every accepted ID must satisfy all conditions:

1. Belongs to the current tenant and within usage permissions. Same tenant alone is insufficient if files have dedicated sharing policies.
2. Status is `READY`: inspection completed, not quarantined or revoked.
3. File type is PDF, JPEG, or PNG, determined by content and suitable parsers rather than file extension or client-sent `Content-Type`.
4. Each file does not exceed `5 * 1024 * 1024` bytes. Total files in the request do not exceed `20 * 1024 * 1024` bytes.
5. Content bound to the ID and inspected hash is immutable; content under the same ID cannot be replaced after moving to `READY`.

The upload flow isolates files prior to inspection, caps CPU/memory/time of processing tools, and runs hazardous-content detection layers per design. Malware scanning is one control layer; a clean scan does not render complex formats completely safe.

Non-existent or out-of-scope files return `404 REFERENCE_NOT_FOUND`. Authorized files not yet `READY` return `422 ATTACHMENT_NOT_READY`. Failing size/count/type rules returns corresponding value-domain errors; never silently drop invalid files to make the remainder succeed.

Filenames are display labels only, never storage paths. The file-serving layer needs authorization, isolation, and appropriate download/display headers. These architectural requirements cannot be replaced by a regex on `attachment_ids`.

## 8. Specifying Acceptable Security Requirements

A good requirement identifies the acting principal, inputs/conditions, mandatory behavior, outcomes, and verification method. Avoid words like "reasonable", "strong enough", or "sanitized" without measurable definitions.

### VAL-01 — Edge Representation and Resource Controls

The server must enforce the entire HTTP/parser contract in Section 4 before mapping the body into business objects. Bodies exceeding 16384 bytes, JSON with duplicate keys, or exceeding depth must not write business data, link files, or emit `PaymentRequestCreated` events.

**Acceptance:** send payloads right at and above thresholds through real ingress; verify status codes, stream read termination, and zero business side effects. Idempotency-header checks must also run when bodies are valid.

### VAL-02 — Closed Schema and Exact Data Types

The server must reject properties outside the seven public fields, all `null` values, and all type mismatches per the matrix. Do not coerce numbers to strings or strings to arrays. Missing optional fields receive only the exact specified defaults.

**Acceptance:** test each field with missing, `null`, empty, wrong type, and unknown properties; verify `tenant_id` or `status` cannot enter persisted objects via automatic binding.

### VAL-03 — Controlled Normalization and Exact Domain Values

The server must normalize per field per Section 5, using exact decimal types for amounts and calendar dates for due dates. Stored values must be the validated values. Never validate a normalized value then store the raw value into the same business field.

**Acceptance:** test Unicode normalization, post-normalization limits, prohibited number formats, currency boundaries, and date boundaries with a pinned clock.

### VAL-04 — Identity and System Attributes from Trusted Sources

The server must obtain tenant, creator, and permissions from the verified authentication context, and assign initial status itself. Clients have no right to supply or override these three attributes at the current endpoint.

**Acceptance:** unauthenticated requests return `401`, principals lacking create permission return `403`, bodies supplying system attributes return `422`; no requests are created in any of those cases.

### VAL-05 — Permission Checks on All Referenced Objects

All suppliers and files must be checked for both tenant scope and usage permissions. The API returns a uniform public reference message for non-existent and out-of-scope objects.

**Acceptance:** use well-formed IDs of another tenant and same-tenant unshared files; verify status codes, error codes, response structure, and absence of created links.

### VAL-06 — Eligible Files and Immutable Content

The server attaches only files meeting all of Section 7.2; one failing file fails the entire create request. `READY` status and usage permissions must remain true at link commit under the chosen consistency mechanism.

**Acceptance:** test files at the 5 MiB boundary, total at the 20 MiB boundary, quarantined files, and status changes mid-processing. Prove content cannot be overwritten after `READY` under the same ID.

### VAL-07 — Concurrency and Replay Protection

The system must maintain invoice uniqueness constraints and Section 10 idempotency semantics under concurrent load. Validation errors or conflicts must leave neither partial records nor consumable creation events.

**Acceptance:** send two concurrent requests with the same invoice, same key, same key with different content, and lost connection post-commit; verify record counts and logical events.

### VAL-08 — Structured Errors, Minimal Logs

Error responses comply with Section 11, reflecting no sensitive values, stack traces, or query details. Validation logs use allowed metadata only, capped at 10 field errors in a combined response/log per request.

**Acceptance:** send fake tokens, newlines, and invoice data in payloads; verify responses/logs contain neither raw payloads, descriptions, tokens, nor invoice numbers.

### VAL-09 — Protection at Data-Consumption Points

Validated data must pass into queries via parameters, into UIs via context-aware encoding, and into logs via structured data fields. Never treat validation as permission to omit these protection layers.

**Acceptance:** store descriptions containing quotes or HTML-like snippets as valid text; verify queries do not alter structure, UIs render text, and logs create no forged entries.

### VAL-10 — Consistent, Versioned Policy

Schemas, business validators, error contracts, ingress configs, and test fixtures must link to version `IVP-PAYMENT-1.0`. Every change to accept/reject behavior requires an approver, compatibility analysis, and test updates.

**Acceptance:** compare deployed config against spec and run the same contract suite at the published API boundary. Server policy remains enforced when bypassing the UI.

## 9. Allocating Requirements Across Architecture

Not every check belongs inside a regex or a DTO annotation.

| Layer | Responsibility in policy | Design evidence |
| --- | --- | --- |
| Ingress / HTTP server | Byte limits, content types/encodings, traffic shaping | Config and tests through real ingress |
| JSON parser | UTF-8/Unicode, syntax, depth, key count, duplicate keys | Parser config and raw payloads |
| DTO / schema | Field list, types, required, null, lengths, and arrays | Whitelist schema or DTO; contract cases |
| Normalizer and domain types | Description normalization, exact decimals, calendar dates | Field rules and input-to-stored fixtures |
| Business service | Cross-field rules, create rights, reference rights, object states | Permission matrix and decision diagram |
| Transaction / database | Invoice uniqueness, atomic writes, concurrency control, idempotency | Unique constraints, concurrency mechanism, rollback evidence |
| File store / file worker | Quarantine, content inspection, immutability, processing budget | File state machine and content-mutation rights |
| Rendering / logging | Context-aware output encoding, data-minimized logs | Rendering tests and log samples |

Multi-layer checks can coexist because they protect distinct boundaries. However, business rules must have one authoritative definition; do not let the UI accept three-decimal USD, the server auto-round, and reports use floats.

Reference flow, where replay returns the result of an already-committed request:

```text
Receive request
  -> transport / content type / encoding limits
  -> authenticate and check create permission
  -> check idempotency header, bounded JSON parse
  -> schema, normalization, domain types, and fixed representation rules
  -> look up committed idempotency record:
       if found: compare content, check current read permission, return replay
       if not found: continue new request
  -> dynamic business checks: date, limits, reference permissions/states
  -> chosen consistency/transaction mechanism:
       arbitrate key ownership and re-check under contention
       confirm invariants still hold, enforce unique constraint
       write request + file links + event record in one commit
  -> return result

Pre-commit failure
  -> no request, links, or creation event committed
  -> safe logs, metrics, or idempotency control record may exist
```

Transport errors may appear before authentication. Then proceed through auth/create permission, idempotency header, parser, schema, fixed representations, replay branch or dynamic checks for new requests, and write conflicts. When testing one rule, keep the rest of the request valid so earlier layers do not mask the error.

### 9.1. Traffic Budgets

The exercise decides on a token bucket per authenticated tenant–principal pair: capacity 10 tokens, steady refill 1 token/second, each endpoint call consumes 1 token. Sustained rate is thus 60 requests/minute with a max burst of 10 when full. Excess returns `429`; this sustained rate does not mean every 60-second window contains at most 60 requests.

Before authentication, ingress uses a bucket per source IP determined via trusted proxy chain: capacity 20, refill 2 tokens/second, 1 token per request. Never accept arbitrary client-supplied addresses in forwarding headers. This example config must be re-evaluated when many users share an IP or across distributed ingress nodes.

Deployment designs must coordinate budgets across instances or explicitly state partitioning so total budget does not multiply with replica count. Rate limits do not replace byte, depth, or file-worker budgets.

## 10. Transaction Invariants and Idempotency

### 10.1. Pre-Write Checks Alone Do Not Solve Races

Two requests can both see "no invoice yet" if doing `SELECT` then `INSERT` alone. Policy requires a unique constraint at the concurrent-write arbitrator on `(tenant_id, supplier_id, invoice_number)`.

Constraint violations map to `409 INVOICE_CONFLICT`, without exposing constraint names or SQL statements. Business changes belonging to that creation must roll back if commit fails.

For supplier or file states, the design must show how conditions stay true at commit: appropriate locking, version checks with atomic conditional writes, or equivalent guarantees. If data lives in another service, a local transaction does not cover it; use a coordination protocol or adjust commit boundaries.

### 10.2. Idempotency Rules

- Key scope is `(tenant_id, principal_id, endpoint, Idempotency-Key)`; never share keys across tenants.
- In-progress locks are held atomically; never allow two requests to own one creation.
- Upon success, store the idempotency result for at least 24 hours from commit.
- Content fingerprint is computed over normalized domain data, including default values. JSON property order has no effect; `attachment_ids` order is preserved and significant in this version.
- During retention, same key and same data return the committed result without creating another record. Same key with different data returns `409 IDEMPOTENCY_CONFLICT`.
- Duplicate key still in progress returns `409 REQUEST_IN_PROGRESS`; clients retry per contract keeping the old key.
- Pre-commit failures must never be marked succeeded. Reservations need a failed state or expiring lease to recover after crashes.

Before returning an old result, still authenticate and check create/read permissions under the current contract. If permissions were revoked, return the permission error; knowing the key does not grant reading results.

Exact-content retries of an already-succeeded creation do not re-run time-varying business conditions like date windows or supplier status. Parser, schema, and normalization resolve domain data first; then check committed results; only new requests continue to dynamic checks. If a new policy version changes normalization, maintain recognition of old results or provide a clear migration plan.

After retention expires, keys may be treated as new. The invoice unique constraint still prevents re-creating the same combination per exercise business rules.

If emitting asynchronous events, an outbox can share the transaction with the request. Workers may redeliver events; consumers deduplicate by event ID. "No duplicate business side effects" does not mean infrastructure delivers events exactly once.

## 11. Error Contract and Logging

### 11.1. Error Responses

Example schema/semantic error:

```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "request_id": "req_7e429d41",
    "details": [
      {
        "field": "amount",
        "code": "AMOUNT_SCALE_NOT_ALLOWED",
        "message": "Amount does not match allowed decimal places for the selected currency."
      }
    ]
  }
}
```

Return at most 10 field errors, ordered by the matrix fields and then array indices. Never reflect invalid values into `message`. For unknown properties, use body-level error `UNKNOWN_FIELD`; do not reflect arbitrary client-chosen key names into logs or messages.

| Status | Scenario | Typical public code |
| --- | --- | --- |
| `400` | JSON syntax/encoding, duplicate keys, parser limits, invalid idempotency header | `MALFORMED_REQUEST` |
| `401` | Lacks valid authentication | `AUTHENTICATION_REQUIRED` |
| `403` | Lacks create permission or permission to read replay result | `ACCESS_DENIED` |
| `404` | Non-existent or out-of-scope reference | `REFERENCE_NOT_FOUND` |
| `405` | Unsupported HTTP method | `METHOD_NOT_ALLOWED` |
| `409` | Duplicate invoice, conflicting key, or request in progress | `INVOICE_CONFLICT`, `IDEMPOTENCY_CONFLICT`, `REQUEST_IN_PROGRESS` |
| `413` | Body exceeds 16384 bytes | `PAYLOAD_TOO_LARGE` |
| `415` | Unsupported content type, charset, or content encoding | `UNSUPPORTED_REPRESENTATION` |
| `422` | Schema, value domain, cross-field; owned file/supplier in unsuitable state | `VALIDATION_FAILED` |
| `429` | Traffic budget exceeded | `RATE_LIMITED` |
| `503` | Unable to verify conditions due to dependency failure | `DEPENDENCY_UNAVAILABLE` |

Never return `422` when the database or file-inspection service drops connections. That is an availability failure, not evidence of invalid input. When mandatory conditions cannot be verified, do not create records via a check-skipping branch; return a retryable error and record no false success.

### 11.2. Logging and Observability

A validation log event may contain only:

```json
{
  "event": "input_validation_rejected",
  "request_id": "req_7e429d41",
  "route": "/v1/payment-requests",
  "policy_version": "IVP-PAYMENT-1.0",
  "error_code": "AMOUNT_SCALE_NOT_ALLOWED",
  "field": "amount",
  "http_status": 422
}
```

Do not log full bodies, tokens, descriptions, invoice numbers, or raw idempotency keys. If tenant/principal linkage is needed for investigation, use internal IDs or pseudonymized values per approved logging design, with matching access controls and retention.

Use only fixed-list routes, fields, and error codes as metric labels; never use input values that cause unbounded time-series cardinality. Client-controlled strings, if truly needed, must be length-bounded and logged as structured data.

Alert on spikes in duplicate keys, oversized requests, out-of-scope references, or dependency errors. Increased `422` rates post-release can also indicate client compatibility bugs; do not assume all validation errors are attacks.

## 12. Acceptance Test Suite

Use consistent fixtures: principal with create permission in tenant A; active supplier in A; supplier in B; file A `READY`; file A not `READY`; file A not shared with principal; and file in B. Each case uses a fresh key, except cases intentionally testing replay/conflict.

Dates use the pinned clock from Section 2. All unmentioned variants keep the sample valid request. For denied cases, check both responses and counts of committed business records/links/events.

| ID | Variation or test condition | Key expectation | Requirement |
| --- | --- | --- | --- |
| T-01 | Sample request, valid references | `201`, exact amount, `DRAFT` status, tenant/creator from context | VAL-03, VAL-04 |
| T-02 | Omit `description`, omit `attachment_ids`, then send `null` for each | Omitted uses defaults; `null` returns `422` | VAL-02 |
| T-03 | Include `tenant_id`, `requested_by`, `status`, `callback_url` | Each request returns `422`, internal attributes not overwritten | VAL-02, VAL-04 |
| T-04 | `amount` as number or `attachment_ids` as string | `422`, no type coercion | VAL-02 |
| T-05 | Complete JSON of 16384 bytes and 16385 bytes using whitespace for padding | Boundary passes byte check; over limit returns `413` | VAL-01 |
| T-06 | Stream without length header or mismatched length vs actual received bytes | Does not read past limit; anomalous requests blocked at proper layer | VAL-01 |
| T-07 | Duplicate `amount` keys, including one escaped as `\u0061mount` | `400`, no records created | VAL-01 |
| T-08 | JSON nested 4 containers deep and 5 containers deep | Depth 4 passes parser then may fail schema; depth 5 blocked by parser with `400` | VAL-01 |
| T-09 | Broken UTF-8, invalid JSON syntax, array root | First two `400`; syntactically valid array root returns `422` | VAL-01, VAL-02 |
| T-10 | VND with `"1"`, `"100000000"`, `"0"`, `"100000001"`, `"1.0"` | First two valid; last three `422` | VAL-03 |
| T-11 | USD with `"0.01"`, `"10000.00"`, `"0.001"`, `"10000.01"` | First two valid; last two `422` | VAL-03 |
| T-12 | Amounts `"01"`, `"+1"`, `"1e3"`, `"1,000"`, or with spaces | `422`, not auto-corrected or rounded | VAL-03 |
| T-13 | Both date boundaries, two out-of-range dates from Section 6.2, and `2026-02-30` | Two boundaries valid; out-of-range/non-existent date `422` | VAL-03 |
| T-14 | Description at 1000/1001 code points post-NFC, decomposed Vietnamese diacritics, composite emoji | Measured per definition; stored value is NFC | VAL-03 |
| T-15 | Description with `<script>alert(1)</script>`, quotes, or valid LF | Accepted as text; rendered safely and creates no forged logs | VAL-09 |
| T-16 | Well-formed ID of supplier B, non-existent ID, file B, unshared file A | Identical public response `404 REFERENCE_NOT_FOUND`, no object data leaked | VAL-05 |
| T-17 | File A not `READY`, quarantined, or supplier A inactive | `422` when caller is permitted to know object; no record/link created | VAL-05, VAL-06 |
| T-18 | Array of 5 valid IDs, 6 IDs, or duplicate ID | 5 IDs pass count; 6 IDs or duplicate returns `422` | VAL-02, VAL-06 |
| T-19 | File at 5 MiB and +1 byte; total at 20 MiB and +1 byte | Boundaries pass size; excesses return `422` | VAL-06 |
| T-20 | Two concurrent requests with same invoice, different keys | One record created; other returns `409 INVOICE_CONFLICT` | VAL-07 |
| T-21 | Same key, equivalent data post-normalization, different JSON key order | Same committed result, no extra records/logical events | VAL-07 |
| T-22 | Same key with changed amount; or same key while first request is processing | `409 IDEMPOTENCY_CONFLICT` or `409 REQUEST_IN_PROGRESS` as appropriate | VAL-07 |
| T-23 | Created successfully then retried after lost response; business date changed | Old result if still authorized and within retention, not re-created | VAL-07 |
| T-24 | Reference-check dependency fails; crash before/after commit | `503` when unverifiable; retry recovers cleanly with no partial records | VAL-06, VAL-07 |
| T-25 | Unauthenticated; missing permission; replay after permission loss | `401`/`403` per contract, stored result not exposed | VAL-04, VAL-07 |
| T-26 | Failing payload containing fake sensitive data and CR/LF | Max 10 errors, no raw payload, no log forging | VAL-08, VAL-09 |
| T-27 | File changes state or supplier deactivates between check and write | Maintains declared invariants at commit | VAL-05, VAL-06, VAL-07 |
| T-28 | Direct API calls bypassing UI; comparing fixtures on deployed build | Same server policy; version/config matches specification | VAL-10 |
| T-29 | Missing/duplicate/invalid key header; invalid content type/charset; compressed body | `400` for key; `415` for unsupported representations | VAL-01 |
| T-30 | Send request bursts against both specified buckets | Capacities, refill rates, and key scopes accurate; excess `429` | VAL-01, R-10 control |

Cases passing parser limits are not necessarily business-valid. Root allows only seven fields, so a 20-key object triggers unknown-field and schema errors; a 21-key object must be blocked early by the parser. Observe the rejection layer to prove the right control acted.

Add boundary cases for `invoice_number` at 1/40/41 characters, uppercase/compact IDs, forbidden control characters in descriptions, and >10 field errors. For valid Unicode, the 1000 code-point limit also keeps descriptions under 4096 UTF-8 bytes; you cannot craft a case exceeding the byte limit alone while satisfying the code-point limit. Understand relationships between constraints instead of trying to build impossible fixtures.

At the parser level, add 20/21-property objects, trailing data after JSON, and broken surrogates. For resource tests, record limits and observed metrics on actual deployment routes rather than merely showing a validator function returns `false`.

## 13. Traceability Dossier from Risks to Evidence

Evaluators need to see why rules exist and what evidence proves enforcement.

| Risk | Primary requirements | Enforcement points | Acceptance evidence |
| --- | --- | --- | --- |
| R-01 | VAL-01, VAL-02 | Ingress, parser, schema | T-05 through T-09; raw payloads with duplicate keys and parser limits |
| R-02 | VAL-02, VAL-04 | Closed schema, auth context, whitelist mapper | T-03, T-25, valid record T-01 |
| R-03 | VAL-05 | Business service, tenant/permission-scoped queries | T-16, principal–object matrix |
| R-04 | VAL-03 | Decimal/date domain types, cross-field validators | T-10 through T-14, exact stored values |
| R-05 | VAL-06 | File store, inspection pipeline, link commit | T-17 through T-19, T-27; content immutability |
| R-06 | VAL-07 | Unique constraint, idempotency, transaction/outbox | T-20 through T-24; record/logical-event counts |
| R-07 | VAL-09 | Query binding, rendering, structured logging | T-15, T-26; query structures and rendered DOM |
| R-08 | VAL-08 | Error mapper, logging pipeline | T-26, responses and log samples |
| R-09 | VAL-03, VAL-10 | Normalization, release configuration | T-14, T-28, version records |
| R-10 | VAL-01, VAL-06 | Byte/parser budgets, rate limits, file workers | T-05, T-19, T-30; configurations and resource metrics |

Each piece of evidence binds to the policy version and tested deployment build. A line saying "validator exists" or a UI error screenshot does not prove server checks, object permissions, or write-race protection.

## 14. Learner Tasks and Deliverables

### Task A — Finalize the Policy

Write `IVP-PAYMENT-1.0` as a requirements document for the engineering team, keeping the scenario's business decisions intact. Include scope, owners, trust sources, field matrix, normalization, errors, logs, and resource limits.

Business owners confirm limits/dates/invoice uniqueness; security owners confirm risks and trust boundaries; API team implements; QA gathers evidence; operations confirms configurations and rejection-layer observability.

### Task B — Allocate Across Architecture

Draw a data flow or sequence from ingress to commit. For each check, note whether it runs before or after normalization, at which layer, which error is returned, and what happens if the checking component fails.

Explain two scenarios: the same key is retried post-commit before receiving a response; file status changes between check and commit.

### Task C — Build a Test Plan

Select enough representative cases from Section 12 to cover all requirements and fill missing boundaries. Record fixtures, raw payloads where needed, HTTP expectations, stored values, and zero business side effects on rejection.

Separate schema, parser, and concurrency tests. Building requests with a programming language's map/object may drop duplicate keys before sending; in those cases, send raw JSON.

### Task D — Defend Design Decisions

Explain why unknown properties are rejected, why exact decimals are used, why descriptions are normalized separately, why every reference is checked, and why unique constraints are required. Identify compatibility impacts when changing limits or amount rules.

Deliverables include the policy, risk–requirement–test traceability table, enforcement-point descriptions, and test plan with fixtures. Building a full application is not required to prove security requirements were specified.

### Task E — Manage Policy Changes

Assume the next version adds `EUR` or lowers USD limits. Perform an impact analysis covering clients, schemas, domain types, existing data, idempotency results, and test suites. Do not assume a new input policy automatically invalidates records already accepted under the old version.

Propose an observable rollout: track error codes by version, update client contracts, and plan a consistent configuration rollback if bugs arise. Do not run in warn-only mode to bypass controls preventing cross-tenant access or invalid data creation; every exception must specify scope, duration, owner, and explicitly accepted risk.

## 15. Evaluation Criteria and Completion Conditions

| Criterion | Points | Signs of mastery |
| --- | --- | --- |
| Scope, assets, threat model | 15 | Clear untrusted sources, tenants, consequences to prevent |
| Data contract and normalization | 25 | Types, required/null/default, limits, cross-field, canonical forms |
| Permissions, state, files, concurrency | 20 | Separates syntax from permissions; commit invariants and replay |
| Measurable requirements and traceability | 15 | Each requirement has conditions, behaviors, tests, linked risks |
| Errors, logs, and recovery | 10 | No data leakage; separates bad input from dependency error; safe retries |
| Test plan, evidence | 15 | Covers valid, invalid, boundary, parser, concurrent, and real deployment |

A well-presented submission still fails completion if core flaws remain: client-decided tenant; valid UUID treated as permitted; floats rounded on input amounts; checks skipped on dependency failure; or deduplication attempted via pre-write queries alone.

Before handing off the specification, verify every rule answers: **what is checked, where, on which representation, with what threshold, how it fails, and what evidence confirms the outcome**. This bridges security goals, architectural design, and test criteria across the development lifecycle.
