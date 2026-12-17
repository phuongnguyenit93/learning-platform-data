# Framework type coercion can create bypasses

## Goal and scope

APIs receive data in multiple formats, and frameworks often convert types automatically for developer convenience. A query parameter that starts as a string may be converted to a number; the value `"false"` may evaluate as truthy in JavaScript; a JSON field may be coerced from string to integer by a framework; a parameter appearing multiple times may become an array or resolve to its first or last element. When validation, authorization, and business logic disagree on data types, a sender can make the application interpret the same input in multiple ways.

Type coercion is the process of converting a value from one type to another, sometimes implicitly. Coercion is not always wrong: query APIs often need to convert the string `page=3` into an integer. Risk arises when a framework performs conversions before or after validation without the application controlling grammar, boundary values, and handling of unexpected types.

This lesson belongs to the **API Data** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain guides designing controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, and JSON contexts. In APIs, a clear type contract must be maintained from the parser through domain logic to prevent coercion from creating bypasses of authentication, authorization, validation, or resource limits.

Core principles:

- Specify data types according to the endpoint's media type and schema; do not rely on truthiness or loose equality.
- Disable implicit coercion in validation frameworks when possible; if type conversion is needed, perform it explicitly after checking grammar.
- Distinguish missing fields, `null`, empty strings, `0`, `false`, arrays, and objects.
- Define how duplicate query parameters and duplicate JSON keys are handled.
- Use DTO allowlists, strict schemas, and authorization independent of client-sent values.
- Test with equivalent and anomalous representations, not just the happy path.

## 1. Where does coercion occur in an API flow?

A request can pass through several stages before business logic uses a value:

```text
HTTP bytes
   │
   ▼
Content-Type / body parser / query parser
   │
   ▼
Framework request object
   │
   ▼
Binding / deserialization / type coercion
   │
   ▼
Schema validation
   │
   ▼
Business rules + authorization
   │
   ▼
Database / cache / downstream API / output sink
```

Coercion can occur in the query parser, model binder, JSON deserializer, validation library, ORM, or application code itself. If one layer treats a value as a string while a later layer treats it as a boolean, number, or array, a security check may inspect one value while the operation acts on another.

For example, an endpoint validates `isAdmin` with a schema accepting only booleans, yet the controller subsequently reads the raw field directly from the request. A string value like `"false"` can evaluate as truthy in JavaScript. As a result, validation and usage do not operate on the same validated source value.

### 1.1. Data types on the wire

JSON has basic types: object, array, string, number, boolean, and `null`. In JSON, `"12"` is a string whereas `12` is a number; `"false"` is a string whereas `false` is a boolean. They should not be treated as equivalent simply because the application can convert them.

Query strings and `form-urlencoded` bodies generally carry values as strings. For example, `?limit=12` does not automatically become an integer; frameworks may return a string, an array, or a nested structure depending on the parser and configuration.

| Input on the wire | Initial type | Meaning not to infer automatically |
| --- | --- | --- |
| JSON `12` | number | Number 12, not string `"12"`. |
| JSON `"12"` | string | String containing two digit characters. |
| JSON `false` | boolean | Boolean value false. |
| JSON `"false"` | string | Text string, not boolean false. |
| JSON `null` | null | Explicitly transmitted null value. |
| Field omitted | absent/missing | Not identical to `null` or an empty string. |
| Query `?enabled=false` | string | Query parsers usually provide the string `false`. |
| Query `?tag=a&tag=b` | multiple values | May become an array or have one value picked by the parser. |

The endpoint schema must explicitly define which types are accepted. If an API accepts JSON, a boolean field should be a JSON boolean. If an API accepts query parameters, the contract can specify exact strings `true` or `false`, then convert to boolean after parsing.

## 2. Coercion in JavaScript

JavaScript has numerous implicit conversion rules. While convenient in UI code, these rules easily produce incorrect conditions in security controls.

### 2.1. Truthiness is not boolean parsing

In JavaScript, non-empty strings are truthy, including `"false"` and `"0"`. Arrays and objects are also truthy, including empty arrays and empty objects.

```js
Boolean("false"); // true
Boolean("0");     // true
Boolean(0);        // false
Boolean([]);       // true
Boolean({});       // true
```

Therefore, do not write:

```js
// Wrong: the string "false" is still truthy.
if (req.body.enabled) {
  enableFeature();
}
```

Instead, the schema must require a real boolean:

```ts
if (typeof input.enabled !== "boolean") {
  throw validationError("enabled_must_be_boolean");
}

if (input.enabled === true) {
  enableFeature();
}
```

If an endpoint accepts query strings, parse an explicitly specified set of representations:

```ts
function parseBooleanQuery(value: string | null): boolean | undefined {
  if (value === null) return undefined;
  if (value === "true") return true;
  if (value === "false") return false;
  throw validationError("invalid_boolean");
}
```

Do not automatically accept `yes`, `1`, `on`, `TRUE`, empty strings, or other variants unless permitted by the contract. If supporting multiple representations, enumerate them explicitly and normalize them into a single boolean before business logic runs.

### 2.2. Loose comparison and numeric conversion

The `==` operator can coerce types before comparing. Expressions like `"1" == 1` or `0 == false` can evaluate to `true`. Use strict equality `===` after validation has confirmed the types.

Numeric conversion functions also behave differently:

```js
Number("");       // 0
Number("  ");     // 0
Number(null);     // 0
parseInt("12abc", 10); // 12
parseInt("1e3", 10);   // 1
```

If an endpoint expects a positive integer, do not simply call `parseInt()` and accept the result. Validate the full grammar first:

```ts
function parsePositiveInteger(value: string): number {
  if (!/^[1-9][0-9]*$/.test(value)) {
    throw validationError("invalid_integer");
  }

  const parsed = Number(value);
  if (!Number.isSafeInteger(parsed) || parsed > 1000) {
    throw validationError("integer_out_of_range");
  }
  return parsed;
}
```

The regex verifies that the entire string matches the chosen decimal format; `Number.isSafeInteger` avoids accepting integers beyond JavaScript's precision range; the business limit blocks overly large values. For large numbers or currency, use decimal/string representations and exact-arithmetic libraries instead of binary `Number`.

### 2.3. Null, missing, empty, and zero

Do not use `value || defaultValue` when `0`, `false`, or an empty string is a valid meaningful value:

```js
// May replace 0 or false with the default.
const pageSize = req.query.pageSize || 20;

// Distinguishes missing/null from falsy values.
const pageSize = req.query.pageSize ?? 20;
```

`??` only distinguishes `null`/`undefined` from other values; it does not replace validation. If the query parser can return an array or object, type validation is still required first.

For PATCH, specify:

- Missing field: leave the current field unchanged.
- `null`: clear the value or disallow, depending on contract.
- Empty string: either a valid empty value or a validation error.
- `0` and `false`: real values, not treated as missing.

If a framework model binder converts missing fields into default values, the application can unintentionally overwrite data. Use DTOs with presence tracking or check field presence before mapping.

## 3. Query parsers and duplicate parameters

Query strings are a common source of unstable data types. Depending on the framework/parser, a query parameter can become a string, an array, a nested object, or the first/last value when a key appears multiple times.

Examples:

```text
/api/items?limit=10&limit=1000
/api/report?admin=false&admin=true
/api/search?filter[status]=active
```

A proxy might inspect the first value while the backend uses the last value. One parser might return `"10"`, while another returns `["10", "1000"]`. If validation checks one value while business logic uses another, a bypass can occur.

### 3.1. Defining cardinality

For each query parameter, define whether it is:

- **Single-valued**: may appear only once or at most once.
- **Multi-valued**: repeatable, and the application processes the full list per schema.
- **Optional**: may be absent, but if present must have the right type.

For sensitive fields such as `tenant`, `role`, `accountId`, `redirect`, `price`, `limit`, or `sort`, it is usually better to reject duplicates rather than letting the framework pick first/last.

```ts
const params = new URL(request.url).searchParams;
const limits = params.getAll("limit");

if (limits.length > 1) {
  throw validationError("duplicate_limit");
}

const limit = limits.length === 0
  ? 20
  : parsePositiveInteger(limits[0]);
```

`URLSearchParams.get()` returns the first value; `getAll()` allows cardinality checking. If the framework already parsed the query earlier, verify parser behavior and use the equivalent API to detect duplicates.

### 3.2. Nested queries and parser configuration

Some query parsers support bracket/dot notation to build objects or arrays. For example, `filter[role]=...` can become a nested object. If an endpoint only expects flat strings, do not enable unnecessary extended parser features.

Verify the configuration:

- Which parser is used in production and its exact version?
- Does it support nested objects, arrays, prototype-related properties, or dot notation?
- What are the depth, parameter count, and array length limits?
- Are unknown parameters ignored or rejected?
- Are duplicate keys kept, merged, resolved first, or resolved last?

Do not rely on object structures generated by a parser if the endpoint has no matching schema. Validate types and structure after parsing; ideally disable unneeded parser features.

## 4. Coercion in JSON deserialization and model binding

Frameworks often bind JSON into DTOs/classes for convenience. Some libraries convert scalar strings into numbers/booleans or handle enums/dates using custom rules; others are stricter. Behavior depends on the framework, version, and configuration, so verify against the actual runtime being deployed.

### 4.1. Never assume all JSON parsers behave alike

Differences to verify:

- Is a numeric string like `"42"` bound into an integer field?
- Is a decimal like `42.7` rounded, truncated, or rejected?
- Is a boolean string `"false"` converted to `false`?
- Is `null` in a non-nullable field rejected or turned into a default?
- Are unknown fields ignored or do they raise an error?
- Are duplicate JSON object keys rejected, or is the first/last value retained?
- Are enums case-sensitive or do they accept numeric ordinals?
- Does the date parser accept missing timezones, ambiguous formats, or locale-dependent forms?

Never rely on framework defaults without tests. Framework upgrades or parser swaps can change coercion behavior.

### 4.2. Strict mode and schemas

Prefer strict parsing/validation settings:

- Accept only the declared JSON types.
- Reject scalar coercion unless required by the endpoint.
- Reject unknown fields on sensitive DTOs to catch typos and mass assignment.
- Reject duplicate keys if the parser supports it; otherwise choose a parser with clear behavior or detect duplicates at the token layer.
- Limit nesting depth, number length, string length, array length, and total body size.
- Pin rules for date/time, decimals, enums, and Unicode.

Example using Zod in TypeScript:

```ts
import { z } from "zod";

const updateSchema = z.object({
  displayName: z.string().min(1).max(80),
  enabled: z.boolean(),
  pageSize: z.number().int().min(1).max(100)
}).strict();

const parsed = updateSchema.safeParse(req.body);
if (!parsed.success) {
  throw validationError("invalid_request");
}

const input = parsed.data;
```

This schema requires `enabled` to be a JSON boolean and `pageSize` to be an integer JSON number. Do not use `z.coerce.boolean()` when the contract requires a real boolean; JavaScript truthiness can turn the string `"false"` into `true`. After parsing succeeds, use only `parsed.data`; never go back to reading `req.body`.

### 4.3. Unknown fields and mass assignment

If a DTO or ORM model is bound directly from a request, a client can send extra fields not displayed in the UI, such as `isAdmin`, `ownerId`, `tenantId`, `balance`, or `approvalStatus`. If the framework binds these fields or coercion turns them into accepted types, this poses a mass assignment/property injection risk.

Controls:

- Use separate request DTOs containing only fields the client is permitted to update.
- Enable strict/forbid unknown fields on sensitive endpoints.
- Map each validated field to the domain model; never `Object.assign(entity, req.body)`.
- Never accept role, owner, tenant, or permissions from the client as authoritative.
- Compute privileged fields from the server-side principal and policy.

Unknown fields may be ignored in some APIs for compatibility; if chosen, guarantee they are never bound to models or influence side effects. For endpoints altering permissions or money, rejecting extra fields is generally easier to audit.

## 5. Coercion across common ecosystems

There is no universal rule that a given framework is always strict or always coercive. Inspect the specific runtime configuration and lock down behavior with tests.

| Ecosystem | Behavior to watch | Control |
| --- | --- | --- |
| JavaScript/Node.js | Truthiness, `==`, `Number()`, `parseInt()`, query parsers returning strings/arrays/objects | Strict equality, `typeof` checks, strict schemas, explicit parsing. |
| PHP | Request values are often strings/arrays; truthiness and `empty()` have quirks, e.g., `"0"` is considered empty | Explicit filters/parsers, distinguish missing/null/empty, check array vs. scalar. |
| Python | `bool("false")` is `True`; Pydantic or model layers may coerce depending on mode/version | Strict field types or strict mode; never use `bool()` to parse text input. |
| Java/Jackson/Spring | Scalar coercion, enum/date binding, and unknown property behavior depend on config/version | Explicit coercion configuration, separate DTOs, bean validation, integration tests. |
| .NET model binding | Query/form binding converts strings to target types via binders; JSON formatters have their own rules | Check `ModelState`, format/range, custom binders as needed, DTO allowlists. |
| Go `encoding/json` | Mismatched JSON types typically error; unknown fields may be silently ignored unless strict option is enabled | `DisallowUnknownFields`, body size limits, check for trailing data. |

### 5.1. PHP: `empty` and scalar/array types

In PHP, `empty()` is not equivalent to checking whether a field exists or holds boolean `false`. The string `"0"` is also considered empty. Request parameters can arrive as strings or arrays if the client sends multiple values or bracket syntax.

Do not use:

```php
if (empty($_POST['enabled'])) {
    // Cannot fully distinguish missing, "0", false, and other forms.
}
```

Instead, check presence, type, and grammar:

```php
if (!array_key_exists('enabled', $_POST) ||
    !is_string($_POST['enabled'])) {
    throw new InvalidArgumentException('enabled is required');
}

if ($_POST['enabled'] !== 'true' && $_POST['enabled'] !== 'false') {
    throw new InvalidArgumentException('invalid enabled');
}

$enabled = $_POST['enabled'] === 'true';
```

This example applies to `form-urlencoded`; JSON endpoints should parse JSON and require an actual JSON boolean.

### 5.2. Python: `bool` is not a boolean parser

In Python, `bool("false")` is `True` because the string is non-empty. If using Pydantic or a model-binding library, check the strict mode of the deployed version. For APIs requiring an actual boolean, the schema must reject strings and numbers rather than coercing them.

Explicit logic example:

```python
def require_json_bool(value):
    if type(value) is not bool:
        raise ValueError("expected JSON boolean")
    return value
```

`type(value) is bool` is used here to avoid treating integers `0`/`1` as booleans due to Python's type hierarchy. With model libraries, configure strict fields and test `true`, `false`, `"false"`, `0`, `1`, and `null`.

### 5.3. Go: strict decoding and unknown fields

With Go `encoding/json`, you can configure the decoder to reject fields missing from the struct:

```go
decoder := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBodyBytes))
decoder.DisallowUnknownFields()

var input UpdateRequest
if err := decoder.Decode(&input); err != nil {
    writeBadRequest(w)
    return
}

if err := decoder.Decode(&struct{}{}); err != io.EOF {
    writeBadRequest(w)
    return
}
```

The second decode checks that no second JSON value or trailing content remains after the first object. `DisallowUnknownFields` does not itself resolve duplicate object keys; know parser behavior and add checks if duplicate keys are within your threat model. With `interface{}`/`any`, consider `UseNumber()` to avoid converting every JSON number to `float64` when numeric precision must be preserved.

## 6. Canonicalization before validation

Input can have multiple representations with the same meaning: whitespace around numbers, uppercase/lowercase in enums, composed/decomposed Unicode, percent-encoding in URLs, or locale separators. If validation and business logic canonicalize differently, bypasses can arise.

The pipeline should be:

1. Parse according to media type using a standard parser.
2. Determine raw types and structure per schema.
3. Canonicalize according to published per-field rules, if needed.
4. Validate type, grammar, value domain, and business relationships on the canonical value.
5. Use the exact validated/canonical value for authorization and business logic.

Do not arbitrarily canonicalize every field. For example, do not automatically trim passwords, do not lowercase case-sensitive identifiers, and do not normalize signed tokens or opaque codes if the contract requires byte-exactness.

### 6.1. Numeric values

For numbers, define:

- Are `+` signs allowed, or only positive digits?
- Are negative signs, decimals, exponents, or leading zeros allowed?
- Is leading/trailing whitespace accepted?
- Is the unit an integer, decimal, currency minor unit, or floating point?
- What are the min/max bounds and maximum precision?

For currency, typically use fixed-precision decimals or integer minor units. Never use binary floating point to govern balances, prices, or permissions.

### 6.2. Date/time

Dates and times become ambiguous if timezones are missing or formats depend on locale. Use an explicit API format—typically ISO 8601/RFC 3339 per contract—specify timezone rules, and reject invalid dates. Never let server locale decide whether `01/02/2026` means January 2 or February 1.

### 6.3. Enums and identifiers

Enums should use an allowlisted value set and explicit case rules. Identifiers should have defined grammars and lengths; if the system is case-sensitive, do not auto-lowercase. Apply Unicode normalization only when identifiers have a normalization contract and all downstream systems share the exact same rule.

## 7. Which controls can coercion bypass?

### 7.1. Boolean authorization flags

If code relies on truthiness or coercive comparisons, the string `"false"`, number `1`, arrays, or objects can make conditional branches execute unexpectedly. However, client-sent fields such as `isAdmin` or `canApprove` must never be used as an authorization source in the first place.

Proper design:

- The client sends only the business request, e.g., `action=approve` if permitted to request that action.
- The server derives the principal from the verified session/token.
- The server checks permissions against the resource and tenant.
- If the request includes privilege fields such as `isAdmin`, `role`, or `ownerId`, reject or ignore them per contract; never use them to grant privileges.

Strict boolean validation does not replace authorization. A real JSON boolean `true` still does not prove the caller has permission.

### 7.2. Numeric limits and quotas

If an endpoint accepts `limit`, `amount`, `quantity`, or `pageSize`, loose coercion can turn an empty string into `0`, truncate decimals, or accept numeric prefixes. This can bypass limits, produce unexpected quantities, or trigger calculation errors.

Validate full grammar, number/int type, range, precision, and overflow. For quotas, calculate with exact integers/decimals; never trust framework-coerced values without validation.

### 7.3. Duplicate keys and parser disagreement

If the gateway, validation layer, and business handler select different duplicate parameters, an attacker can make the inspection layer see one value while the execution layer uses another. A similar issue arises with duplicate JSON keys when parsers disagree.

Choose one authoritative parser boundary, reject duplicates for single-valued fields, and do not re-parse raw requests with a different library in downstream layers.

### 7.4. Null and PATCH semantics

If missing and `null` collapse into a default, a PATCH request can unintentionally clear or alter a field. Conversely, if validation treats `null` as absent while the persistence layer treats `null` as a deletion value, policy can be bypassed.

Explicitly define per-field semantics and test all three states: missing, `null`, and value. Use DTOs with presence tracking or explicit patch operations.

### 7.5. Mass assignment and extra fields

Frameworks may bind fields not shown in forms if the DTO/entity has matching properties. Coercion can help extra fields fit into target types unanticipated by developers. Use separate DTOs, strict unknown-field policies, and explicit mapping.

## 8. Building a strict validation pipeline

An endpoint should have a clear contract for media type, schema, coercion, and errors.

JSON request example:

```json
{
  "displayName": "An",
  "enabled": false,
  "pageSize": 25
}
```

Contract:

- `displayName`: string, 1–80 characters under the chosen Unicode rules.
- `enabled`: JSON boolean, rejecting strings and integers.
- `pageSize`: integer JSON number, from 1 to 100.
- Unknown fields: reject.
- Duplicate object keys: reject if the parser supports detection.
- `null`: invalid for these fields unless specified by the schema.

Handling example:

```ts
const parsed = updateSchema.safeParse(req.body);
if (!parsed.success) {
  return res.status(422).json({ code: "validation_failed" });
}

const input = parsed.data;
await updateProfile({
  displayName: input.displayName,
  enabled: input.enabled,
  pageSize: input.pageSize
});
```

Crucially, every subsequent step uses the parsed/validated `input`. Never validate `parsed.data` and then revert to reading `req.body` or merging the request object into an entity.

### 8.1. Strict schemas do not check business rules automatically

A schema can verify `pageSize` is an integer in `1–100`, yet it cannot verify the user has permission to view that data. After schema validation, still enforce:

- Resource ownership/tenant checks.
- Quota and rate limit checks.
- Workflow state checks.
- Cross-field relationship checks.
- Field-level modification permissions.

### 8.2. Do not use coercion as a global convenience

Avoid enabling a global coercion mode that converts all strings into numbers/booleans/dates automatically. Endpoints have different contracts; a field may be a string ID on one endpoint and a number on another.

If conversion is needed for query strings, do it in the boundary adapter/DTO for that endpoint, validate thoroughly, and construct explicit domain types. Do not mutate original values globally or let middleware convert types indiscriminately across routes.

## 9. Error handling and logging

Validation errors should inform the client which field failed and with a stable error code, without leaking parser internals or sensitive data.

Example:

```json
{
  "code": "validation_failed",
  "errors": [
    { "field": "pageSize", "reason": "integer_out_of_range" },
    { "field": "enabled", "reason": "boolean_required" }
  ]
}
```

Do not return stack traces, class names, binder internals, SQL, raw payloads, or secret values. Internal logs may record parser/version, endpoint, request ID, error code, and redacted metadata. Never log passwords, tokens, or entire request bodies just to debug coercion.

Status codes should follow the API contract: `400` for unparseable syntax/requests, `415` for unsupported media types, `413` for oversized bodies, and `422` if the contract uses it for parsed data failing schema/validation. Use them consistently; never return `500` for invalid input.

## 10. Testing coercion and parser behavior

Tests must lock down the real behavior of the deployed framework. Do not unit-test conversion helpers alone; send real HTTP requests through the actual parser, middleware, model binder, and controller.

### 10.1. Boolean matrix

| Input | When field requires JSON boolean | When query contract accepts `true`/`false` |
| --- | --- | --- |
| `true` | Accept boolean `true` | String `true` accepted |
| `false` | Accept boolean `false` | String `false` accepted |
| `"true"` | Reject as string | Accepted if query string matches grammar |
| `"false"` | Reject as string | Accepted if query string matches grammar |
| `1` / `0` | Reject as number | Reject if contract only accepts literal `true`/`false` |
| `"1"` / `"0"` | Reject as string | Reject if contract only accepts literal `true`/`false` |
| `null` | Reject if non-nullable | Not applicable; query may be absent or empty string |
| `""` | Reject as string | Reject; do not treat as `false` |
| `[]` / `{}` | Reject as wrong type | Reject if parser produces array/object |

### 10.2. Numeric matrix

Test:

- `0`, negative numbers, positive integers, decimals, and exponents.
- `"12"`, `"12abc"`, `" 12 "`, `""`, `"+12"`, `"01"`.
- Numbers exceeding `Number.MAX_SAFE_INTEGER` or domain limits.
- `null`, booleans, arrays, and objects.
- Repeated query parameter values and nested objects.
- Decimal precision for currency or quotas.

Tests must verify the post-parser type, schema result, and the actual value consumed by business logic.

### 10.3. Object and parameter matrix

- Missing, `null`, empty, and default fields.
- Unknown fields such as `isAdmin`, `ownerId`, `tenantId`, or internal fields.
- Duplicate query keys and duplicate JSON object keys.
- Nested bracket/dot notation queries.
- Arrays sent to single-valued fields and scalars sent to array fields.
- Enums with different casing, numeric ordinals, and out-of-allowlist values.
- Dates without timezones, locale formats, and non-existent dates.
- Trailing JSON data, wrong `Content-Type` bodies, and malformed JSON.

### 10.4. Integration and regression tests

For each sensitive endpoint:

1. Send a contract-compliant payload and verify success.
2. Send the same meaning under a different type and verify rejection if the contract is strict.
3. Send duplicate fields and verify no parser disagreement occurs.
4. Send unknown privileged fields and verify domain state is unchanged.
5. Verify audits/logs contain no secrets or raw bodies.
6. Upgrade frameworks/parsers in the test matrix and verify coercion behavior does not change unexpectedly.

Do not assert only the status code. Inspect database state, authorization decisions, emitted events, and downstream requests to confirm invalid input triggers no side effects.

## 11. Common implementation pitfalls

| Mistake | Impact | Fix |
| --- | --- | --- |
| Using truthiness to read booleans | Strings like `"false"` or objects evaluate as `true`. | Require real booleans or parse grammar explicitly. |
| Using `==` in permission checks | Runtime coerces types before comparing. | Strict equality after schema validation. |
| Using `parseInt()` without full-string check | Numeric prefixes are accepted despite invalid suffixes. | Validate full grammar, range, and safe integer bounds. |
| Enabling global coercion | Endpoints may accept out-of-contract representations. | Explicit per-field/per-endpoint conversion. |
| Not distinguishing missing, `null`, empty, and `0` | PATCH/defaults can overwrite or erase data unexpectedly. | Presence tracking and explicit per-field semantics. |
| Ignoring duplicate query keys | Proxy and backend may pick different values. | Explicit cardinality; reject duplicates for single-valued fields. |
| Not checking duplicate JSON keys | Different parsers may select different values. | Use a parser with clear policy or detect duplicates. |
| Binding requests directly to ORM entities | Mass assignment and privileged field updates. | Allowlist DTOs and manual mapping. |
| Validating one object while using the original | Coercion/transforms differ between the two objects. | Use only the parsed/validated result after validation. |
| Trusting default enum/date parsers | Case, locale, or timezone can cause alternate interpretations. | Explicit formats and allowlists. |
| Testing only conversion helper units | Misses real parser, middleware, and binder behavior. | Integration tests across the full HTTP stack. |
| Using output encoding to fix input types | HTML escaping does not fix coercion or authorization. | Parse, canonicalize, validate, and authorize separately. |

## 12. Review checklist

- [ ] Endpoints specify media types, JSON/query/form contracts, and per-field types.
- [ ] Framework/parser versions and coercion configs are known, controlled, and tested.
- [ ] Booleans are not inferred via truthiness; JSON booleans and query-string booleans are distinguished.
- [ ] Numbers are checked for grammar, integer/decimal, range, precision, and overflow.
- [ ] Loose equality or prefix-parsing of numbers is not used in security conditions.
- [ ] Missing, `null`, empty, `0`, and `false` have distinct semantics, especially for PATCH.
- [ ] Query parameters have explicit cardinality; duplicate keys on single-valued fields are rejected.
- [ ] Nested query parsers enable only required features and enforce depth/parameter limits.
- [ ] JSON deserializers enforce strict types; unknown fields and duplicate keys have explicit policies.
- [ ] DTOs contain only client-permitted fields; requests are not bound directly to entities/domain models.
- [ ] Authorization obtains the principal from verified credentials and server policy, never reading role/owner/tenant from requests.
- [ ] After validation, code uses only the parsed/validated object and never reverts to the original request object.
- [ ] Canonicalization is defined per field and runs consistently prior to validation/business logic.
- [ ] Date/time, enums, Unicode, and decimals have explicit format/normalization contracts.
- [ ] Error responses do not leak stack traces, raw payloads, or sensitive data.
- [ ] Integration tests cover coercion, duplicate keys, unknown fields, null/missing, and framework upgrades.

## Conclusion

Framework type coercion can cause the same input to be interpreted as a string, number, boolean, array, or default value differently across parsers, validators, and business logic. Define wire data types, use strict schemas and DTO allowlists, reject duplicate/unknown fields on sensitive endpoints, and distinguish missing, `null`, empty, `0`, and `false`. When queries must convert strings into domain types, validate the full grammar first and convert explicitly; after validation, use only the validated object. Authorization must always rely on server-side principals and policies. Integration tests across the real HTTP stack lock down coercion behavior whenever frameworks or parsers are upgraded.
