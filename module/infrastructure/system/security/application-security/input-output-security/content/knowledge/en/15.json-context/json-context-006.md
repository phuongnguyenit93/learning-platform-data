# Do Not Trust Field Types Just Because the Client Declares Them

JSON has explicit data types: string, number, boolean, null, object, and array. However, an application must not trust a type field sent by the client to decide how to deserialize, which class to instantiate, which permissions to grant, or which validation rules to bypass. A request can claim its data is an integer, admin, trusted, or a specific object type; that is merely sender-controlled data.

The server must select schemas and processing rules based on the endpoint, API version, and internal configuration. After parsing JSON with a standard parser, the server validates the actual runtime type of each value, object structure, value range, and business relationships. A client-sent type field may only act as a discriminator within an explicitly defined contract, never as a source of trust or a directive for the server to load arbitrary types.

## Learning Outcomes

After this lesson, you will be able to:

- Distinguish actual JSON types from client-declared type fields or Content-Type headers.
- Design server-side schemas and validate types without relying on arbitrary coercion.
- Explicitly handle missing fields, null, empty strings, numbers, integers, and numeric strings.
- Avoid unsafe polymorphic deserialization, type confusion, mass assignment, and prototype pollution.
- Control nested objects, duplicate fields, out-of-schema fields, and JSON size.
- Test requests with mismatched types, forged discriminators, out-of-range numbers, and ambiguous structures.

## 1. A Declared Type Does Not Prove the Actual Type

An API may receive an object such as:

~~~json
{
  "type": "integer",
  "value": "42"
}
~~~

The type field here is a client-supplied string. The JSON parser does not automatically turn value into an integer just because type says integer. The actual value remains a string. If the application trusts type and casts loosely, different layers can interpret the data differently.

Another example:

~~~json
{
  "type": "AdminUser",
  "id": "u-123",
  "permissions": ["read", "write", "manage"]
}
~~~

A client can declare AdminUser and send arbitrary permissions. That does not make the caller an administrator, nor does it prove the object was created by the server. Identity, roles, and permissions must come from server-side authentication and policies.

Separate three concepts:

- **JSON type:** The syntactic type produced by the JSON parser, such as string, number, boolean, null, object, or array.
- **Application schema:** The server-defined contract for an endpoint, such as quantity being a positive integer, status belonging to an enum, or address being an object with specific fields.
- **Client discriminator:** A field such as type, kind, or variant that may select one branch from a set of choices published by the server. It must not choose arbitrary classes or expand privileges.

A client may send data conforming to the schema or not. The server always decides which schema applies and whether the request is accepted.

## 2. Content-Type Does Not Validate the Contents

The Content-Type header describes the body format the client claims to send, such as application/json. It helps the server choose a parser, but it does not guarantee the body is valid or that values have the right business types.

A JSON endpoint must:

1. Accept only published media types, with explicit handling of charset parameters.
2. Bound actual bytes read, nesting depth, element count, and parse time.
3. Use a standard, up-to-date, and securely configured JSON parser.
4. Reject malformed JSON syntax, duplicate keys, or oversized structures per policy.
5. Validate the parsed object against a server-managed schema.

Do not try multiple parsers sequentially until one accepts the body. Proxies, gateways, and applications must agree on how requests are interpreted. If an endpoint accepts only JSON, do not silently accept form or other formats.

For example, the header might state application/json while the actual body is:

~~~text
{"quantity": "12"}
~~~

This is valid JSON, yet quantity is a string. If the schema requires a number or integer, the server must reject it or apply explicitly defined conversion rules. Do not treat every numeric string as a number automatically.

## 3. Validating Actual JSON Types

JSON has six basic value categories. Endpoint schemas must specify exactly which type is accepted for each field.

| JSON value | Actual type | Example |
|---|---|---|
| String | Unicode string | "hello" |
| Number | JSON number | 12, 12.5, -3, 1e3 |
| Boolean | Boolean | true, false |
| Null | null value | null |
| Object | Key/value collection | {"name":"Lan"} |
| Array | Ordered list | ["a","b"] |

These types are not arbitrarily interchangeable. The string "false" is not the boolean false; the string "12" is not the number 12; null is not the same as a missing field; an object is not an array.

### Validate via Schema, Do Not Guess from Field Names

Suppose an endpoint receives an order:

~~~json
{
  "quantity": 3,
  "giftWrap": false,
  "note": null
}
~~~

The server-side schema may specify:

- quantity is required and must be an integer from 1 to 20.
- giftWrap is required and must be a boolean.
- note may be null or a string of at most 500 characters.
- Out-of-contract fields are rejected.

A validator should inspect actual types after parsing, not just check whether fields exist. Pseudocode:

~~~text
requireObject(payload)
rejectUnknownFields(payload, ["quantity", "giftWrap", "note"])

requireInteger(payload.quantity)
requireRange(payload.quantity, 1, 20)

requireBoolean(payload.giftWrap)

if payload.note is not null:
    requireString(payload.note)
    requireMaxLength(payload.note, 500)
~~~

In real implementations, use a schema validation library suited to your language and framework. Keep server-side schemas in controlled code or configuration and version them alongside the API.

### Missing, null, and Empty Are Distinct

In JSON, the following cases have distinct semantics:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"nickname": ""}
~~~

~~~json
{"nickname": "An"}
~~~

- A missing field may mean do not update the value.
- null may mean clear the value or represent no data, if permitted by the contract.
- An empty string is a string with length zero.
- A non-empty string is a text value.

Do not automatically turn null into an empty string or missing fields into default values if doing so changes business meaning. For PATCH requests, distinguishing omitted fields from fields explicitly sent as null is especially important.

## 4. Number Does Not Equal Integer

JSON has only a single number type. JSON does not separately define integer, decimal, float, or bigint types. Application schemas must specify numeric ranges and precision.

### Integers and Decimals

If quantity requires an integer, values like 2.5 must be rejected. A validator can check that the number is finite and has no fractional part under the runtime representation. If the contract requires a specific decimal lexical form, the parser must preserve the original token or the API should pass IDs/large numbers as strings with an explicit grammar.

Do not use parseInt to verify that a string is a valid integer:

~~~javascript
parseInt("12items", 10); // Returns 12
~~~

That function accepts a leading prefix. Validate the entire string before converting types, or require a JSON number if the schema specifies number.

### NaN, Infinity, and Large Values

Standard JSON forbids NaN, Infinity, or -Infinity as number literals. Standard parsers must reject them. However, some libraries or conversion steps can produce non-finite values after parsing; check Number.isFinite when handling numbers in JavaScript.

JavaScript Number only represents all integers accurately up to 9007199254740991 (2^53 - 1). IDs or 64-bit integers exceeding this limit can be rounded. When exact bigint precision is needed, transmit them as decimal strings and validate the entire string against the published grammar and numeric range.

~~~json
{
  "recordId": "9223372036854775000"
}
~~~

Here recordId is a string per the API contract. Clients must preserve the string rather than parsing it into a Number and re-serializing it. The backend uses an exact integer type and checks bounds before querying or storing.

### No Silent Coercion

Automatic conversions can produce unpredictable behavior:

- The string "0" may be treated as false under some coercion rules, yet it remains a string in JSON.
- Boolean true may be converted to the number 1.
- null may be converted to 0 or the string "null" depending on the language.
- An empty string may be converted to 0 by some parsing functions.
- Arrays or objects may be converted into unexpected strings.

If an API needs to accept multiple compatible forms, specify each form precisely, convert in a single controlled step, and verify the result. Do not rely on implicit runtime coercion.

## 5. Do Not Let Clients Choose Arbitrary Deserialization Classes or Types

A serious risk arises when frameworks support polymorphic deserialization: JSON carries type metadata such as type, class, @type, or $type, and the library uses it to decide which class to instantiate.

Example payload:

~~~json
{
  "$type": "Some.Runtime.Type",
  "value": "..."
}
~~~

If the server enables mechanisms allowing clients to choose arbitrary class names, input data can cause the application to instantiate objects unintended by the endpoint. In certain libraries and configurations, object instantiation or handling can trigger dangerous behavior, access resources, or form gadget chains leading to code execution. Risk severity depends on the serializer, runtime, classpath, and configuration.

### Security Rules

- Disable unsafe polymorphic deserialization or broad default typing for untrusted data.
- Never load classes by client-supplied names.
- Never allow clients to select internal constructors, modules, packages, or handlers.
- Use fixed DTOs/schemas per endpoint.
- If multiple variants are needed, use a discriminator within a small server-defined allowlist.
- Map discriminators to specific handlers via a static lookup table; reject unknown values.
- Never let a discriminator determine role, tenant, owner, or permissions.

Example of safe mapping:

~~~javascript
const handlers = Object.freeze({
  card: handleCardPayment,
  bankTransfer: handleBankTransfer
});

if (
  typeof payload.paymentMethod !== "string" ||
  !Object.hasOwn(handlers, payload.paymentMethod)
) {
  throw new Error("Unsupported payment method");
}

const handler = handlers[payload.paymentMethod];
return handler(validatedPayment);
~~~

The server supports only the two published choices. Before invoking the handler, you must still validate the variant-specific schema, verify identity and permissions, and construct an internal command from permitted fields. Do not use the client-sent object directly as a domain object or persistence entity.

## 6. Valid Discriminators Still Require Schemas and Authorization

An API may define a tagged union, such as a payment method with two variants. The paymentMethod field is a valid discriminator because the server defines the allowed set of values and the schema for each branch.

~~~json
{
  "paymentMethod": "card",
  "card": {
    "lastFour": "4242",
    "token": "provider-token"
  }
}
~~~

The server must:

1. Check that paymentMethod is a string belonging to the published enum.
2. Select the server-defined schema for the card branch.
3. Reject out-of-schema fields and invalid structures.
4. Validate the token per the provider's protocol; do not trust lastFour to verify payment.
5. Verify the actor is authorized to perform the transaction and enforce business limits.
6. Construct internal objects solely from validated data.

If paymentMethod is bankTransfer yet the request still includes a card object, the server must handle it under an explicit contract: reject unrelated fields or ignore them per the published schema. Do not automatically try multiple branches until one deserializes successfully.

A discriminator selects a data variant, not privileges. A value such as admin, superuser, or internal cannot elevate the sender's permissions.

## 7. Type Fields Are Not Authorization Fields

Fields like role, permissions, ownerId, tenantId, isAdmin, or accountStatus often carry security impact. Do not accept them from clients and assign them directly onto entities.

Unsafe example:

~~~javascript
const user = await database.findUser(payload.userId);
Object.assign(user, payload);
await database.save(user);
~~~

If payload contains role or isAdmin, assigning the whole object can create mass assignment. The client chose which fields and values to write into internal properties.

Instead, use a DTO allowing only the right fields:

~~~javascript
const input = validateProfileUpdate(payload);

const user = await database.findUserForActor(
  validatedUserId,
  authenticatedActor
);

authorize(authenticatedActor, "updateProfile", user);

user.displayName = input.displayName;
user.locale = input.locale;

await database.save(user);
~~~

This example updates only fields permitted by the endpoint. Identity and permissions come from authenticatedActor verified by the server. If business logic permits administrators to change roles, that must be a separate endpoint with explicit authorization and auditing.

## 8. Duplicate Fields, Unknown Fields, and Ambiguous Structures

### Duplicate JSON Keys

A JSON object can contain repeated keys:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

The JSON ecosystem does not agree uniformly on how all parsers handle duplicate keys; some parsers keep the last value, others may keep the first or apply custom behavior. If gateways and backends differ, one may inspect one value while the other enforces a different value.

For fields affecting routing, authorization, data types, or policies, use a parser capable of detecting and rejecting duplicate keys. Do not try to resolve it by picking the first/last value after the parser has already discarded duplicate information.

### Unknown Fields

Schemas must specify whether unfamiliar fields are rejected or ignored. For data-writing or behavior-controlling requests, rejecting out-of-contract fields helps catch mismatched client versions and reduces mass assignment. If an API requires extensible compatibility, ignore unfamiliar fields only under a published policy, and never map them automatically onto internal models.

### Prototype Pollution in JavaScript

JSON objects can contain special keys such as __proto__, constructor, or prototype. JSON.parse creates objects according to JSON rules, yet risk can arise in subsequent merge, copy, or object-processing steps if libraries and code use unsafe patterns.

Do not deep-merge untrusted objects into configuration objects or prototype-sensitive objects. Use schema allowlists, construct new target objects from permitted fields, consider Maps or null-prototype objects when appropriate, and use maintained merge libraries with prototype-pollution protections. Explicitly reject special keys if the endpoint has no business reason to accept them.

## 9. Server-Side Schema Validation

A schema should be defined alongside the endpoint and controlled in internal source/configuration. Clients may receive a schema description to generate forms or perform early checks, but the server must never treat a client-sent schema as the basis for accepting a request.

Illustrative JSON Schema example:

~~~json
{
  "type": "object",
  "properties": {
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 20
    },
    "giftWrap": {
      "type": "boolean"
    },
    "note": {
      "type": ["string", "null"],
      "maxLength": 500
    }
  },
  "required": ["quantity", "giftWrap"],
  "additionalProperties": false
}
~~~

The schema must be enforced by a server-side validator. Verify the JSON Schema version and the behavior of the library in use, especially regarding format, coercion, and default values. Some validators treat format as merely an annotation unless validation mode is enabled. Some libraries offer options to auto-coerce types or populate defaults; do not enable these behaviors if they silently alter the contract.

### Schemas Should Align with Domain Models Without Being Entities

A request DTO is a communication contract, whereas a domain entity is an internal model. The two structures may relate, yet they should not be identical. The DTO contains only fields the client is allowed to send; the domain model may contain owner, internal state, audit metadata, and server-determined permissions.

Proper flow:

~~~text
rawBody
  -> strict JSON parser
  -> endpoint request schema
  -> validated DTO
  -> authentication and authorization
  -> domain command built by server
  -> business rules
  -> persistence
~~~

Do not deserialize requests straight into entities or classes with side-effect-bearing constructors and setters. Constructing internal commands from validated fields gives clear control over which data can alter state.

## 10. Resource and Parser Limits

A valid JSON document can still exhaust resources. A sender can construct deeply nested objects, huge arrays, many keys, giant strings, or large numbers of small fields.

Set per-endpoint limits:

- Actual bytes of the request body.
- Nesting depth of objects/arrays.
- Keys per object and total node count.
- Array element count.
- Length of strings and key names.
- Parse and validation time.
- Concurrent requests and rate limits.

Do not trust Content-Length alone; bound actual bytes read. Parsers should be kept updated and configured to reject structures exceeding thresholds before deep application processing.

Do not use regex to parse JSON. Regex cannot replace a parser that understands string escaping, nesting, numbers, and delimiters. After parsing, the schema validator checks types and business rules.

## 11. Output JSON Must Also Follow the Contract

When returning JSON, the server must serialize with a standard library and build a response DTO containing only publicly allowed fields. Do not return an entire internal entity just because the serializer can convert it to JSON.

For example, a response might contain:

~~~json
{
  "id": "order-123",
  "status": "processing",
  "quantity": 3
}
~~~

Do not automatically return internal roles, password hashes, access tokens, secrets, debug fields, or unpublished properties. JSON serialization ensures valid JSON structure; it does not replace authorization or disclosure controls.

Set an appropriate Content-Type, typically application/json; charset=utf-8. When the client receives the response, still handle values according to context: JSON.parse produces data, yet placing strings into innerHTML can still cause XSS. HTML/JavaScript output encoding must be applied at the corresponding sink.

Error messages should point out which field or rule needs correction without exposing stack traces, SQL queries, internal paths, or parser internals. Use structured logging and avoid storing secrets inside payloads.

## 12. Example of a Safe JSON Endpoint

The pseudocode below outlines a profile update endpoint:

~~~text
requireMediaType(request, "application/json")
rawBody = readBodyWithByteLimit(request, MAX_BODY_BYTES)

payload = parseJsonStrict(
    rawBody,
    maxDepth = MAX_DEPTH,
    rejectDuplicateKeys = true
)

input = validateAgainstServerSchema(
    payload,
    allowedFields = ["displayName", "locale"],
    rejectUnknownFields = true,
    rejectTypeCoercion = true
)

actor = authenticate(request)
profileId = parseRouteProfileId(request.route.profileId)

profile = loadProfileWithinActorScope(profileId, actor)
authorize(actor, "updateProfile", profile)

command = UpdateProfile(
    displayName = input.displayName,
    locale = input.locale
)

applyBusinessRules(profile, command)
save(profile)

return serializeJson(toPublicProfileResponse(profile))
~~~

Key steps:

- Parser and schema are chosen by the server; the client does not select classes or schemas.
- Type coercion is disabled or explicitly defined.
- Only public fields in the request schema are mapped into the command.
- Route IDs are parsed and validated per contract.
- Authorization is enforced on resources within the actor's scope.
- The response is built from a public DTO and serialized with a JSON serializer.

Pseudocode is framework-agnostic. In real implementations, use the corresponding parser, validator, authentication, and persistence APIs.

## 13. Common Mistakes and Fixes

| Mistake | Why it is unsafe | Remediation |
|---|---|---|
| Trusting client-sent type fields | Clients can declare any type or role | Server-side schemas determine actual types |
| Trusting Content-Type as proof of a valid body | The header is only a format declaration | Parse strictly and validate after parsing |
| Using parseInt or implicit coercion | Can accept partial strings or change meaning | Validate type and entire grammar before converting |
| Deserializing classes by $type/@type | Clients can choose unexpected classes or behaviors | Fixed DTOs and discriminator allowlists |
| Assigning the entire payload onto an entity | Mass assignment, altering roles or owners | Explicitly map permitted fields to commands |
| Accepting duplicate keys | Proxies/parsers may interpret different values | Strict parsers rejecting repeated keys |
| Automatically merging nested objects | Can cause prototype pollution or overwrite config | Schema allowlists and safe merging |
| Using a client-supplied schema | Clients can relax or alter the schema | Keep authoritative schemas internally on the server |
| Assuming numbers are always exact | Bigints can lose precision in JavaScript | Decimal strings or exact integer types |
| Deserializing directly into entities | Can trigger setters/constructors and update sensitive fields | Separate request DTOs and domain commands |

## 14. Design and Code Review Checklist

- [ ] Endpoints publish media types and JSON schemas managed by the server.
- [ ] The server checks Content-Type while still parsing bodies strictly.
- [ ] The JSON parser rejects malformed syntax, duplicate keys, and oversized structures.
- [ ] Actual types are validated after parsing; client type fields or hints are never trusted.
- [ ] Missing, null, empty string, and default values have clear semantics.
- [ ] Number, integer, decimal, and bigint have defined ranges and precision.
- [ ] Out-of-contract coercion or partial string parsing is not used.
- [ ] Arbitrary polymorphic deserialization and unsafe default typing are disabled.
- [ ] Discriminators only select one branch from a server-defined allowlist.
- [ ] Roles, permissions, owners, and tenants are determined by the server; never taken from client fields to grant privileges.
- [ ] Request DTOs are separated from entities; only permitted fields map into domain commands.
- [ ] Unfamiliar fields and special keys are handled per schema; untrusted objects are not deep-merged.
- [ ] The JSON Schema validator has explicit configuration for format, coercion, and defaults.
- [ ] Body size, depth, key count, array length, string length, and parse time are bounded.
- [ ] JSON responses use public DTOs, standard serializers, and do not expose secrets.
- [ ] Tests cover type mismatches, forged discriminators, duplicate keys, bigints, null/missing values, and prototype pollution.

## Conclusion

Not trusting field types merely because the client declared them is a core principle when receiving JSON. Clients only send data; the server decides the schema, actual types, execution branch, and privileges. Use strict parsers, server-side schema validation, reject ambiguous coercion, bound resources, and map DTOs to domain commands using allowlists. A discriminator selects a published variant; it must never select arbitrary classes or grant privileges. JSON serialization produces valid responses, while authorization, data-exposure controls, and output encoding at sinks must still be enforced separately.
