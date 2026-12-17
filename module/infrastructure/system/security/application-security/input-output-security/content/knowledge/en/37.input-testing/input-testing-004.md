# Testing type confusion and unknown fields

Input testing does more than verify that data matches a format. An application must also interpret data with the exact types, structures, and set of fields permitted by the API contract. Two commonly overlooked bug classes are **type confusion** and **unknown fields** (attributes not defined in the schema).

Type confusion occurs when a parser, validator, or business logic interprets a value differently from what the contract requires. For instance, an API expects an integer but receives a numeric string; expects a boolean but receives the string `"false"`; expects an object but receives an array; or two components parse the same JSON in two different ways. Unknown fields occur when a request includes properties not declared in the current schema version. If an application silently accepts and forwards these properties, the data can trigger unintended behavior, overwrite sensitive attributes, or create discrepancies between services.

Within input/output data controls, testing must span from request parsing to when data enters models, queries, messages, or responses. The goal is to ensure every processing layer agrees on types and allowed fields, rejects ambiguous data, and never reflects dangerous input into logs or error responses.

## 1. What is type confusion?

Type confusion is a situation where a value is interpreted as a type or structure that violates the data contract. It can arise at multiple layers:

- A parser converts text into data types according to its own rules.
- A validator automatically coerces types before checking.
- Framework binding maps requests into objects while ignoring type differences.
- Business logic assumes types have been validated but receives data that bypassed the schema.
- A serializer or downstream consumer re-interprets the same payload under different rules.

For example, the contract requires `quantity` to be a positive integer. The following payloads are not equivalent:

~~~json
{"quantity": 3}
{"quantity": "3"}
{"quantity": 3.0}
{"quantity": true}
{"quantity": null}
{"quantity": [3]}
{"quantity": {"value": 3}}
~~~

Some libraries may coerce `"3"` to `3` or treat `3.0` as an integer; others reject them. In some languages, booleans share inheritance or internal representation close to integers, leading loose type checks to accept `true` as `1`. Never rely on implicit language or framework behavior to define the API contract.

Common confusion patterns:

| Category | Example | Risk |
|---|---|---|
| String and number | `"100"` instead of `100` | Inconsistent coercion, wrong comparisons or bounds |
| Integer and float | `4.0` instead of `4` | Rounding, overflow, or precision loss |
| Boolean and string | `"false"`, `"0"`, `"off"` | Non-empty strings may be treated as truthy |
| Null and missing | `null` instead of omitting the field | Overwriting data with null or bypassing validation |
| Object and array | `[]` instead of `{}` | Parser/framework handles structure unexpectedly |
| Scalar and collection | `1` instead of `[1]` | Logic processes only one item or applies wrong permissions |
| Enum and arbitrary string | `"ADMIN"` or unknown value | Unexpected branch execution, default bypass |
| Discriminator and subtype | `type=invoice` with a different schema body | Deserializing wrong subtype or invoking unintended logic |
| Large and small numbers | `9007199254740993` or negative values | Precision loss, overflow, broken range checks |

## 2. What are unknown fields and why test them?

Unknown fields are properties absent from the schema or contract version handled by the endpoint. For example, a profile update endpoint allows only `displayName` and `locale`, yet the request adds `isAdmin` or `accountOwnerId`.

~~~json
{
  "displayName": "Lan",
  "locale": "vi",
  "isAdmin": true,
  "accountOwnerId": "other-user"
}
~~~

If the application binds the entire request to an entity or persistence object, out-of-contract properties may inadvertently be written to the model. This is a form of mass assignment/over-posting. Even when an unknown field does not directly modify data, it can still cause:

- Discrepancies between the gateway, API, and downstream services: outer layers ignore the field while inner layers use it.
- Validation bypass: the validator checks known fields while the deserializer or mapper preserves extra properties.
- Overwriting sensitive fields such as `owner`, `role`, `tenant`, `status`, or `price`.
- Expanded attack surface when a newer version adds fields that older clients or proxies do not yet understand.
- Hidden integration bugs: clients send misspelled field names that the server silently drops, making the operation silently ineffective.
- Data inconsistency when messages are forwarded across multiple schema versions.

Unknown fields do not always have to be rejected. Some protocols intentionally permit forward-compatible extensions and require consumers to ignore unknown fields. What matters is documenting that decision per endpoint and schema version. Unknown fields must never automatically become effective properties.

## 3. Defining the type contract and unknown field policy

Before writing tests, determine the authoritative schema and expected behavior. A test cannot assert pass/fail without knowing whether an endpoint requires strict validation or forward compatibility.

For each field, the contract should specify:

- Field name and location: path, query, header, cookie, or body.
- Exact type: string, integer, number, boolean, object, array, or enum.
- Required, optional, nullable, or conditionally allowed.
- Limits on length, value range, element count, and nesting depth.
- Coercion rules: whether numeric strings are converted to numbers; if so, at which layer and in which format.
- Unknown field policy: reject, ignore, or preserve per contract.
- Repeated field rules, duplicate keys, and field name case sensitivity.
- Versioning rules and discriminator or subtype handling.
- Update permissions: which fields are client-editable vs. server-managed.

The unknown field policy can be expressed as:

| Policy | Behavior | When to use |
|---|---|---|
| Reject | Reject the request if unknown fields are present | Command/update APIs, sensitive data, contracts needing to catch client mistakes |
| Ignore | Ignore unknown fields and continue | Protocols requiring forward compatibility where ignoring is well-defined |
| Preserve | Keep extension fields in a bounded extension area | Plugin systems or envelopes with explicitly designed extension points |

Reject is typically suited for state or permission update endpoints. Ignore can suit event envelopes or public APIs needing version compatibility, provided ignored fields cannot influence business decisions. Preserve should apply only to a dedicated extension area with clear size limits, namespaces, access control, and serialization rules. Do not arbitrarily preserve top-level properties and merge them into business entities.

## 4. Type confusion test matrix

Build a test matrix from the schema rather than trying a few random strings. For a field with an expected type, test these value groups:

| Expected type | Valid values | Values to test for rejection or explicit handling |
|---|---|---|
| String | `"hello"` | `1`, `true`, `null`, `[]`, `{}`, overly long strings |
| Integer | `0`, `1`, `-1` if range allows | `"1"`, `1.5`, `true`, `null`, out-of-range numbers |
| Number | `1`, `1.25` | `"1.25"`, `NaN`/`Infinity` if parser supports them, overly large numbers |
| Boolean | `true`, `false` | `"false"`, `"true"`, `0`, `1`, `null`, `[]` |
| Object | `{"name":"A"}` | `[]`, `"text"`, `1`, `null`, deeply nested objects |
| Array | `["a","b"]` | `{}`, `"a"`, `1`, `null`, overly long arrays |
| Enum | A declared value | Different casing, near-match values, newly added/unreleased values |
| Date/time | String with valid format and timezone per contract | Numeric timestamps, non-existent dates, missing or invalid timezones |

For each value, check three outcomes:

1. **Validation:** is the request accepted or rejected accurately per schema?
2. **Interpretation:** if accepted, does the parsed value have the expected type and value?
3. **Side effects:** were databases, queues, files, or business operations altered unexpectedly?

For example, if the contract accepts only JSON integers, `"1"` must be rejected. If coercion is permitted, tests must prove only documented string formats convert—rejecting whitespace, thousands separators, or unsupported numeric notations. Do not let separate layers make independent coercion decisions.

## 5. Testing null, missing, empty, and default separately

These four states are frequently conflated:

~~~json
{}
{"nickname": null}
{"nickname": ""}
{"nickname": " "}
~~~

- **Missing:** the field does not appear. May mean keeping the old value in `PATCH` or using a default on creation.
- **Null:** the field is present with value `null`. May mean clearing the value, but only if the schema allows nullable.
- **Empty string:** zero-length string; not equivalent to `null`.
- **Whitespace:** string containing only whitespace. May become empty after canonicalization, but the rule must be explicit.

Test per operation. In `PUT`, the contract may require the full object with required fields present. In `PATCH`, missing usually means unchanged, whereas `null` may mean clear the field. If the backend applies defaults indiscriminately on missing or `null`, an update request may unintentionally erase data or reset defaults.

Suggested test table for `PATCH`:

| Payload | Expected result if `nickname` is nullable |
|---|---|
| `{}` | Do not change `nickname` |
| `{"nickname": null}` | Clear `nickname` |
| `{"nickname": ""}` | Store empty string if contract permits; otherwise validation error |
| `{"nickname": "   "}` | Per published trim/validation rule |
| `{"nickname": 7}` | Reject due to wrong type |

Tests must read back state after the request to verify side effects, not just check the status code.

## 6. Testing unknown fields and mass assignment

For create or update endpoints, try injecting fields absent from the schema at multiple levels:

~~~json
{
  "displayName": "Lan",
  "profile": {
    "bio": "Hello",
    "isVerified": true
  },
  "isAdmin": true,
  "tenantId": "tenant-other"
}
~~~

Test:

- Unknown fields on the root object.
- Unknown fields nested inside child objects.
- Names close to valid fields, e.g., `displayname` instead of `displayName`.
- Different casing, underscores, or unpublished aliases.
- Sensitive server-managed fields such as `role`, `ownerId`, `tenantId`, `verified`, `balance`, or `status`.
- Unknown fields inside array elements.
- Unknown fields combined with valid types on legitimate fields.
- Many unknown fields, very long field names, or deeply nested structures.
- Unknown fields holding large objects/arrays to check resource limits.

Do not observe only the response. Inspect stored data, emitted events, audit logs, and permission state after the request. Under an `ignore` policy, tests must prove the field is completely ignored and not forwarded downstream. Under a `reject` policy, tests must prove no partial side effects occurred.

Example test verifying `isAdmin` cannot be updated via a public payload:

~~~python
def test_update_profile_rejects_server_managed_fields(client, user, db):
    response = client.patch(
        "/api/profile",
        json={
            "displayName": "Lan",
            "isAdmin": True,
            "tenantId": "another-tenant",
        },
    )

    assert response.status_code == 422
    db.refresh(user)
    assert user.is_admin is False
    assert user.tenant_id == "tenant-current"
~~~

The code above assumes the API uses a reject policy for unknown fields and returns 422. If the contract uses `ignore`, change the response assertion to the appropriate success status while still verifying `isAdmin` and `tenantId` did not change. Do not use database entities directly as input schemas; define request DTOs or allowlists of client-editable fields.

## 7. Testing parsers, duplicate keys, and cross-layer differences

A JSON object can contain the same key multiple times:

~~~json
{"role": "user", "role": "admin"}
~~~

Some parsers take the first value, some take the last, and some reject or preserve lists. If the API gateway, WAF, validator, and backend behave differently, the same request could be checked as `role=user` yet processed as `role=admin`.

Test duplicate keys on sensitive fields such as `role`, `tenant`, `amount`, `destination`, and discriminators. If the parser strips duplicates before the validator sees the data, test at the raw parse layer or configure the parser to detect conflicts. Never rely on JSON key order for authorization decisions.

Beyond duplicate keys, test:

- `Content-Type` mismatching body.
- JSON with invalid encoding or BOM per parser policy.
- Repeated query parameters, e.g., `role=user&role=admin`.
- Repeated headers or header names differing in casing per protocol.
- The same value sent simultaneously in both query and body.
- Gateway normalizing one type while backend parses another.
- Numeric values overflowing or losing precision across JavaScript numbers, database decimals, or different languages.
- Unicode normalization or lookalike characters making two field names appear identical while having different bytes.

Boundary layers must share unified rules. If a value has multiple interpretations, reject the request instead of choosing the most convenient interpretation.

## 8. Testing polymorphism, discriminators, and deserialization

Some APIs accept multiple subtypes at a single endpoint—for example, a payment method that can be a card or bank transfer. A discriminator field such as `type` selects the subschema.

~~~json
{
  "type": "card",
  "cardNumber": "4111111111111111",
  "amount": 100
}
~~~

Test these cases:

- Missing, `null`, wrongly typed, or unknown discriminator values.
- Valid discriminator paired with fields belonging to a different subtype.
- Discriminator is `"card"`, yet the object lacks required card fields.
- Two discriminator fields or conflicting aliases.
- Disallowed or overly deep nested subtypes.
- Payloads containing client-controlled class/type names, if the framework supports polymorphic deserialization.
- Newer schema versions sending a subtype unsupported by older consumers.

Map discriminators only through a fixed allowlist to registered types. Never let clients supply class, module, or runtime type names for a deserializer to load dynamically. For unknown subtypes, return a stable error code without echoing the raw payload. If the contract supports extensions, place extensions in a dedicated data area rather than allowing arbitrary subtypes.

## 9. Schema validation and strict configuration example

JSON Schema can specify types, value ranges, required properties, and unknown field policies. Example:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["displayName", "age"],
  "properties": {
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "age": {
      "type": "integer",
      "minimum": 0,
      "maximum": 130
    },
    "marketingOptIn": {
      "type": "boolean"
    }
  }
}
~~~

With this schema, objects may contain only declared fields; unknown fields are rejected by **`additionalProperties: false`**. `age` must be a JSON integer between 0 and 130. Do not enable coercion mode if the contract forbids it. Some validators offer options to auto-coerce types or strip unknown fields; configure and test that behavior explicitly.

If the schema uses composition keywords like `allOf`, `oneOf`, or `anyOf`, check the unknown field policy carefully. One subschema can reject a field declared in another subschema if `additionalProperties` is placed at the wrong level. Write tests for each valid and invalid branch rather than checking just one example.

For objects with extension points, declare the extension area explicitly:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "eventType": { "type": "string" },
    "extensions": {
      "type": "object",
      "maxProperties": 10,
      "additionalProperties": {
        "type": ["string", "number", "boolean"]
      }
    }
  },
  "required": ["eventType"]
}
~~~

This example still bounds extension types and counts; the system forbids free-form unknown fields at the root. Cap the size and depth of extensions in the validator or parser if the schema does not fully express resource bounds.

## 10. Testing across application layers

Type confusion and unknown fields often surface at component boundaries. A unit test on a validator does not prove the entire API is safe.

| Layer | What to verify |
|---|---|
| HTTP parser / framework | `Content-Type`, JSON parsing, duplicate keys, body limits |
| API gateway / WAF | Query/header rules, coercion, normalization, and differences from backend |
| Request schema | Exact types, required, nullable, enums, unknown fields |
| DTO / model binding | No binding of server-managed fields; no unintended retention of unknown properties |
| Business logic | Whether assumed types and invariants actually hold |
| Database | No writing of wrongly typed values, overflows, or unauthorized attributes |
| Message producer/consumer | Schema versions, unknown fields, and subtype compatibility |
| Response serializer | No returning of raw input, internal objects, or sensitive diagnostics |

Design end-to-end integration tests: send real HTTP requests through middleware and validators, run the operation, then read back database state or inspect emitted messages. Inspect response bodies, headers, and logs to verify errors do not reflect raw input.

## 11. Property-based testing and fuzzing

Handwritten test cases are helpful but struggle to cover all combinations of types, depths, and field names. Property-based testing generates diverse inputs strategically, while fuzzing finds inputs that cause abnormal parser or validator failures.

Properties to verify:

- For any value outside the schema type, the validator must reject or handle it per published coercion rules.
- For any unknown field in `reject` mode, the request must fail before side effects.
- In `ignore` mode, changing unknown field values must not change business outcomes.
- For any rejected request, the response must not contain sent input markers.
- Parsing and serializing valid data must not alter the meaning of critical fields.
- Gateway and backend layers must make the same decision for supported request sets.

Conceptual property test example:

~~~python
@given(unknown_value=arbitrary_json_value())
def test_unknown_field_never_changes_role(client, user, unknown_value):
    response = client.patch(
        "/api/profile",
        json={
            "displayName": "Lan",
            "isAdmin": unknown_value,
        },
    )

    assert response.status_code in (200, 422)
    user.refresh_from_db()
    assert user.is_admin is False
~~~

The example assumes the policy may be either `reject` or `ignore` for unknown fields. The key property is that the privilege attribute remains unchanged in every case. In a real test suite, pin the expected status per endpoint policy and use independent fixtures to avoid stateful coupling between tests.

Parser fuzzing requires timeouts, memory limits, and an isolated environment. Save failing input seeds for reproduction. Do not put raw fuzz payloads into public logs or reports; record fingerprints, error types, and seeds in a controlled test repository.

## 12. Error responses and logging for mistyped input

Validation errors should help clients fix mistakes without echoing the offending value. Suitable response example:

~~~json
{
  "code": "INVALID_REQUEST",
  "errors": [
    {
      "field": "age",
      "code": "EXPECTED_INTEGER"
    },
    {
      "field": "body",
      "code": "UNKNOWN_FIELD"
    }
  ],
  "requestId": "req_a81k3"
}
~~~

Do not return messages like `"age=abc is invalid"` if the value might contain secrets or attack payloads. Do not dump the validator's full internal error object into responses, as it may contain raw input, internal schemas, or stack traces.

Logs may record request ID, route template, error code, known field name, general received data type, and schema version. Avoid logging raw bodies, tokens, passwords, or full client-supplied key names. If an unknown field name is logged for troubleshooting, cap its length, escape control characters, and never use it directly as a metric label.

## 13. Pre-release testing checklist

- [ ] Schema defines exact type, required, nullable, default, and coercion rules per field.
- [ ] String/number/integer/float/boolean/object/array/enum and out-of-range values are tested.
- [ ] Missing, `null`, empty string, and whitespace are tested separately.
- [ ] Unknown fields at root, nested objects, and arrays follow the reject/ignore/preserve policy.
- [ ] Server-managed fields like `role`, `owner`, `tenant`, `balance`, and `status` cannot be mass-assigned.
- [ ] Duplicate JSON keys, repeated query parameters, repeated headers, and body/query conflicts are tested.
- [ ] Discriminators and polymorphic subtypes map only to registered types.
- [ ] Gateway, validator, model binding, and backend share a consistent interpretation.
- [ ] Tests verify zero partial side effects when requests are rejected.
- [ ] Tests confirm responses, headers, and logs neither echo input nor leak sensitive data.
- [ ] Property-based tests or fuzzing exist for critical parsers/schemas with resource bounds.
- [ ] Validation errors use stable codes and do not expose exceptions, internal schemas, or raw payloads.
- [ ] Schema/version changes include compatibility tests between producers and consumers.

A strong test suite turns type and field contracts into observable behavior: valid data is understood accurately, ambiguous data is rejected, out-of-contract fields cannot alter sensitive state, and errors do not leak input. Testing across parsers, validators, model binding, and side effects uncovers type confusion and unknown field bugs before they become production vulnerabilities or regressions.
