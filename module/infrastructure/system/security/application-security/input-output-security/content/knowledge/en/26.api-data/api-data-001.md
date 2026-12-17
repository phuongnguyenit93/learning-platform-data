# Schema validation for requests and responses

In the SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY module, schema validation determines whether API data conforms to the structure, types, and limits published by an endpoint. Request schemas help block malformed payloads, extra fields, unexpected data types, and out-of-range values before data reaches deeper into the domain. Response schemas help ensure the server only emits a contract-compliant representation without accidentally returning internal fields or drifting from the data types the client relies on.

Schema validation is a control layer at the API boundary. It does not replace authentication, authorization, domain validation, canonicalization, output encoding, or file content inspection. A request may be valid according to JSON Schema and still not be permitted to execute; a response may conform to its schema and still contain secret data or unsafe strings if schema and projection design are flawed.

This lesson guides you through building schemas for both requests and responses, determining the order of parsing/canonicalizing/validating, handling optional fields and PATCH, controlling object properties, enforcing resource limits, generating safe validation errors, validating responses before sending, and testing contracts across API versions.

## 1. What schema validation solves

A schema describes the data shape permitted at a boundary. For a JSON API, a schema typically specifies:

- Root types: object, array, string, number, integer, boolean, or null.
- Required and optional fields.
- Nested types and schemas for each field.
- String length, item count, and minimum/maximum value limits.
- Allowed enum values or patterns.
- Policy for undeclared properties.
- Sub-data structures, unions/discriminators, and schema references.
- Format constraints supported by the validator.

For example, a profile creation endpoint might accept an object with `displayName`, `email`, and `bio`. The schema can require `displayName` to be a length-bounded string, `email` to be a string matching a configured format, `bio` to be an optional string, and forbid any other properties.

Schemas help the server reject payloads where `displayName` is an array, `email` is a boolean, an object is nested too deeply, or an out-of-contract `isAdmin` field is supplied. As a result, business logic code does not have to guess data types, and mass assignment risk is reduced.

A schema does not prove that data is valid from a business perspective. A syntactically valid email may still be unverified; a well-formed `accountId` may still belong to another tenant; a `quantity` within bounds may still exceed the caller's quota. These require separate domain rules and authorization.

## 2. Distinguishing control layers at the API boundary

A request typically passes through multiple layers. Each layer has a distinct purpose:

| Layer | Question to answer | Example |
|---|---|---|
| Transport parsing | Do the bytes form a valid request? | HTTP framing, multipart boundary, JSON syntax |
| Schema validation | Does the data match the API structure and types? | `quantity` is an integer within the allowed range |
| Canonicalization | Which canonical form are equivalent representations normalized to? | Parsing URLs, normalizing Unicode per field policy |
| Domain validation | Are the values valid in the current business context? | End date is after start date |
| Authentication | Who is calling? | Valid session or access token |
| Authorization | Does the actor have permission to perform the operation on this resource? | User can only edit profiles belonging to their tenant |
| Output encoding/serialization | Is the data safely represented at the target sink? | JSON serializer, HTML auto-escaping |

Do not collapse these layers into a single generic validation function without distinguishing the outcomes. For instance, schema validation should report `INVALID_TYPE`; the domain layer may report `INSUFFICIENT_QUOTA`; authorization may report `FORBIDDEN`. Each category has different semantics, status codes, and presentation.

A passing schema only confirms shape. Never treat a schema-passing request as proof that the user is authorized to update every field in the payload.

## 3. Designing schemas from endpoint contracts

Start by describing the request/response of each operation rather than using persistence objects or ORM entities as the API contract.

For each endpoint, specify:

- HTTP method and route.
- Supported request media types.
- Which path parameters, query parameters, headers, and cookies are used.
- Request body schema.
- Corresponding response statuses and schemas.
- Required, optional, nullable, and read-only fields.
- Size, length, item count, and depth limits.
- Sensitive fields that must not be accepted or returned.
- Compatibility rules when adding or removing fields across API versions.

An endpoint often has multiple schemas rather than just one: `CreateProfileRequest`, `UpdateProfileRequest`, `ProfileResponse`, `ValidationProblemResponse`, and potentially `ProfileListResponse`. Separating schemas by operation prevents a broad schema from allowing a field valid in one flow to be mistakenly accepted in another.

Do not reuse database schemas for the API. A database may contain `tenantId`, `ownerId`, `role`, `isAdmin`, `storageKey`, `passwordHash`, `createdAt`, or internal status fields; these fields should not automatically appear in requests/responses just because the entity has them.

## 4. Validating every part of a request

A request consists of more than just a JSON body. Depending on the endpoint, validate each component:

| Component | Common input type | Control |
|---|---|---|
| Path parameter | String in route | Parse according to ID/slug format, enforce length limits |
| Query parameter | String or multiple values | Schema by cardinality, explicit number/date parsing |
| Header | Client-sent string | Allowlist used headers, limit length and syntax |
| Cookie | String or token | Dedicated parser, verify signature/session |
| JSON body | Object/array/primitive | Parse JSON then validate schema |
| Form body | String fields, file parts | Form schema and separate file pipeline |
| Multipart metadata | Text fields and files | Limit part count, size, field names, and file content |

Path parameters and query parameters usually arrive as strings, even when business logic expects an integer or boolean. Do not rely on the validator's implicit coercion. Parse strictly per contract, rejecting ambiguous strings like `12abc`, out-of-range numbers, or repeated values if the endpoint only accepts a single value.

For example, the query `?page=2&page=9` may be represented by a parser as an array, or take the first or last value depending on the framework. The contract must specify cardinality and the server must enforce it consistently; do not allow proxies, routers, and the application to interpret it differently.

## 5. Parse JSON first, validate schema second

A schema validator operates on values produced by a parser; it does not replace a parser for handling raw bytes. Basic pipeline:

1. Check method, route, `Content-Type`, and request body limits.
2. Decode transport exactly once according to the supported charset/protocol.
3. Parse JSON using a standard parser; reject malformed JSON.
4. If needed, use a parser capable of detecting duplicate object keys and rejecting them.
5. Canonicalize fields according to published rules.
6. Validate the schema against the defined representation.
7. Run domain validation and authorization.
8. Map data to a typed command/DTO for business processing.

Ordinary JSON parsers may accept objects with duplicate property names and keep only one value depending on implementation rules. JSON Schema running after parsing typically can no longer see duplicate keys. For sensitive fields such as `role`, `amount`, signature metadata, or policy flags, consider a strict parser that rejects duplicate member names to prevent different system components from interpreting them differently.

Do not parse JSON with regex or by manually splitting on commas/braces. The parser must handle escapes, Unicode, numbers, and nested structures according to the JSON grammar.

## 6. Controlling Content-Type and size before parsing

Before reading the entire body, verify the media type supported by the endpoint. If an endpoint only accepts JSON, do not silently parse XML, text, or multipart as JSON. Return the appropriate status code per the API contract when the media type is unsupported.

Limits must be enforced before and during parsing:

- Total body size after decompression.
- Size of individual fields and strings.
- Nesting depth of objects/arrays.
- Number of elements in arrays.
- Number of properties in objects.
- Number of parts in multipart requests.
- Parse and processing time.
- Request rate by appropriate actor/IP/quota.

Limits at the reverse proxy are useful but do not replace limits in the application server; requests may arrive via multiple ingress paths or internal calls. For compressed bodies, enforce decompressed size limits to prevent compression bombs. Do not allow massive payloads simply because the schema is capable of checking them.

Schemas should use `maxLength`, `maxItems`, `maxProperties`, `minimum`, `maximum`, and other appropriate constraints. Nevertheless, the application still needs byte and resource limits at the transport/parser layer because the validator only runs after data has been read and parsed.

## 7. Object schemas and undeclared properties

One of the most important decisions is how to handle unknown properties. For request objects, there are three common approaches:

1. **Reject unknown properties:** return a validation error if the client sends a field outside the schema.
2. **Ignore unknown properties:** disregard unknown fields and do not use them.
3. **Strip unknown properties:** the validator mutates the object, removes unknown fields, and continues.

For write operations or operations with sensitive permissions, rejecting typically helps catch out-of-contract clients and reduces mass assignment. Ignoring may be appropriate when an API needs backward or forward compatibility, provided the server guarantees unknown fields are never passed down to the domain/persistence layer. Stripping can be convenient but creates subtle side effects; a client may assume a field was saved when it was actually discarded.

Do not enable automatic field removal or automatic coercion without understanding the consequences. If the validator silently converts `true` to `1`, or strips `isAdmin`, the caller may not realize the data was altered.

JSON Schema example:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["displayName", "email"],
  "properties": {
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "email": {
      "type": "string",
      "maxLength": 254,
      "format": "email"
    },
    "bio": {
      "type": "string",
      "maxLength": 2000
    }
  }
}
```

This schema disallows properties outside the three declared fields. `additionalProperties: false` must be used intentionally; when combining `$ref`, `allOf`, or schema composition, understand the property evaluation scope. With JSON Schema 2020-12, `unevaluatedProperties: false` may be more appropriate in certain schema compositions if the validator supports the dialect properly.

Do not let a request schema accept `tenantId`, `ownerId`, `role`, `isAdmin`, `storageKey`, or internal state simply because the response or persistence model contains them. The server derives tenant/owner from the authenticated context and only permits fields that the operation is authorized to modify.

## 8. Required, optional, and nullable are not the same

These three states must be distinguished:

- **Required:** the property must be present.
- **Optional:** the property may be absent.
- **Nullable:** the property is present, but its value may be `null`.

In JSON Schema, `required` determines property presence; `type` determines accepted values. An optional field is not automatically nullable.

Example:

```json
{
  "type": "object",
  "properties": {
    "nickname": {
      "type": ["string", "null"],
      "maxLength": 60
    },
    "bio": {
      "type": "string",
      "maxLength": 2000
    }
  },
  "additionalProperties": false
}
```

With the schema above, both `nickname` and `bio` are optional because neither is in `required`. If `nickname` is present, it may be a string or `null`; if `bio` is present, it must be a string. If business logic needs to distinguish between "omitting a field" and "clearing a field", define the semantics clearly in the domain layer.

This is especially important for PATCH:

- Absent field: retain the current value.
- Field with value: update.
- Field set to `null`: may clear/delete if the contract permits.
- Empty field: may be a valid value or rejected according to field policy.

Do not share a single update schema for both PUT and PATCH if their semantics differ. PUT typically describes a full representation of the resource; PATCH describes a partial change according to a specific media type/contract. Validation must accurately reflect those semantics.

## 9. Data types and coercion

Schemas must define types explicitly. JSON has `number`, but lacks dedicated date, decimal, UUID, or binary types. Values such as dates, money, IDs, and timestamps are typically represented as strings or numbers per the contract.

Guidelines:

- UUID/ULID identifiers: string matching a specific grammar; parse into an internal type after validation.
- Timestamps: explicitly define ISO 8601, timezone, and precision.
- Money: use integer minor units or a governed decimal representation; avoid binary floating-point for financial calculations.
- Booleans: accept only JSON booleans when the contract requires it; do not automatically treat `"false"`, `"0"`, or `0` as `false`.
- Integers: check both runtime safe limits and business ranges.
- Enums: define an explicit value set with a versioning plan.
- Arrays: limit element count, and specify uniqueness and ordering if important.

Do not enable `coerceTypes` or automatic type conversion by default for sensitive APIs. Coercion can cause `"0"`, `0`, `false`, and an empty string to be treated identically in one layer while differently in another. If a query parameter requires parsing a number from a string, perform an intentional parsing step, validate the result, and return an error when the string does not match completely.

## 10. String constraints, Unicode, and regex

String schemas should constrain both length and semantics. `minLength`/`maxLength` count according to the validator's definition (typically based on Unicode code points in JSON Schema), whereas databases, UIs, and runtime languages may count bytes, UTF-16 code units, or grapheme clusters. If the length limit has product significance, specify the unit and test with accented Vietnamese text, combining characters, emojis, and multi-code-point strings.

Canonicalization must be designed on a per-field basis. For example, Unicode NFC normalization might be applied to a display name before checking uniqueness, but you should not automatically normalize every string, password, token, signature, or opaque identifier. For identifiers, normalization can alter meaning or collapse two distinct values into one.

Regexes in schemas must be simple and bounded. Avoid expressions with complex backtracking on long strings because they can cause Regular Expression Denial of Service (ReDoS). Do not use a massive regex to validate emails, URLs, or HTML; prefer dedicated parsers/libraries, bound length first, and apply separate domain policies.

A `format` such as `email`, `date-time`, or `uri` may only be treated as an annotation depending on the validator/dialect. Verify whether the validator enables format assertion and has the corresponding plugin installed. If the application requires formats to be enforced, configure it explicitly and write tests proving it; never assume declaring `format` automatically rejects malformed data.

## 11. Arrays, nested objects, and schema composition

For arrays, set `minItems`, `maxItems`, `items` schema, and `uniqueItems` when appropriate. For nested objects, each level needs a clear schema and overall depth/size limits. Never let a client send arbitrary objects and pass them straight to an ORM.

Example:

```json
{
  "type": "object",
  "required": ["items"],
  "additionalProperties": false,
  "properties": {
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 50,
      "items": {
        "type": "object",
        "required": ["productId", "quantity"],
        "additionalProperties": false,
        "properties": {
          "productId": {
            "type": "string",
            "minLength": 1,
            "maxLength": 64
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100
          }
        }
      }
    }
  }
}
```

Schema composition (`oneOf`, `anyOf`, `allOf`, `not`, `$ref`) must be designed to avoid ambiguous branches and excessive validation cost. `oneOf` may require the validator to evaluate multiple branches to confirm exactly one matches; recursive schemas or large multi-branch compositions can escalate cost. Use a discriminator or an explicit `version`/`type` field whenever possible.

Do not take schemas from user-supplied URLs or requests, and do not let the validator dynamically fetch `$ref` over the network. Schemas protecting an API must be managed artifacts deployed alongside the application; `$ref` should point to a trusted local schema or registry. If the validator supports remote references, disable network resolution or strictly restrict sources, caching, and access rights to prevent SSRF and unintended contract changes.

## 12. Request schemas do not replace domain validation and authorization

Example accepted schema:

```json
{
  "type": "object",
  "required": ["quantity", "productId"],
  "additionalProperties": false,
  "properties": {
    "productId": { "type": "string", "minLength": 1, "maxLength": 64 },
    "quantity": { "type": "integer", "minimum": 1, "maximum": 100 }
  }
}
```

A payload with `productId` as `item-42` and `quantity` as `3` may pass the schema. However, the server must still verify:

- The product exists and is currently for sale.
- The product belongs to a catalog/tenant the actor is allowed to use.
- Sufficient inventory is in stock.
- The actor has permission to create an order.
- Prices and discounts are calculated from server-side data, never trusting client-sent prices.
- Quotas, transaction limits, and account status requirements are met.

Do not include `price`, `ownerId`, `tenantId`, `approved`, `role`, or `isAdmin` in the request model if the client is not authorized to set them. Even if a schema allows a field, the domain command must still only accept attributes required by the operation. Separating request DTOs from entities is a critical control against mass assignment.

## 13. Intentional ordering of canonicalization and validation

Schema validation must operate on a well-defined representation. For data with multiple representations, explicitly define which boundary decodes, which parser constructs values, and which canonicalizations are permitted.

Reference pipeline:

1. Limit bytes and verify media type.
2. Decode transport exactly once; reject malformed or ambiguous encodings.
3. Parse according to the formal grammar (JSON, URL, form, multipart).
4. Reject duplicate keys or representation ambiguities if required by the field/operation.
5. Canonicalize fields that have an explicit policy.
6. Validate the schema against the canonical form expected by the domain contract.
7. Validate domain invariants and authorization.
8. Store data in its domain representation, not in an output-encoded form.

Do not repeatedly decode to "clean" `%252e%252e` into `..` after a prior layer has already validated. Do not normalize passwords, secrets, or tokens with rules not permitted by the protocol. For file paths, a schema may constrain `filename` to a string and length; path safety still requires server-generated internal storage keys and dedicated path policies.

If canonicalization modifies a value, define which canonical value the application returns to the client and how it is audited. Do not allow proxies, gateways, and the application to canonicalize differently, as the same request could be interpreted in two different ways.

## 14. Response schemas are as important as request schemas

Request validation protects incoming data. Response validation protects the outgoing data contract and helps catch server bugs.

A response schema can check:

- Required fields are present.
- Data types and enums are correct.
- No out-of-contract fields are returned.
- `null` is not returned when the client expects a non-null value.
- Nested objects and arrays are properly structured.
- Pagination, metadata, and error envelopes are consistent.
- Fields have been redacted/projected according to the public DTO.
- Response version is compatible with the client.

Response schema example:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["id", "displayName", "createdAt"],
  "additionalProperties": false,
  "properties": {
    "id": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    },
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "createdAt": {
      "type": "string",
      "format": "date-time"
    }
  }
}
```

A response schema can detect if a controller accidentally returns `passwordHash`, `internalNotes`, `storageKey`, or debug fields when `additionalProperties` is disallowed. However, a schema does not replace projection: construct a response DTO containing only public fields before serializing. If you take a broad entity and delete a few fields via a denylist, newly added fields can leak if no one remembers to update the denylist.

## 15. Response validation is not output encoding or authorization

A schema-compliant response can still be unsafe or unauthorized:

- `displayName` is a valid string, yet may contain HTML markup; when rendering in a browser, the client needs text APIs or template auto-escaping.
- `downloadUrl` matches the URI format, yet may point to a disallowed host.
- `accountId` matches the pattern, yet the response may expose an account belonging to another user.
- `message` is a valid string, yet may contain exception details or secrets.
- `htmlContent` is a string, yet that does not mean it is sanitized HTML.

Schemas check shape and constraints. Output encoding/serialization handles how data is represented at the sink. Authorization decides whether an actor is allowed to view the data. Data minimization decides which fields belong in the response. Do not conflate these four concerns.

For HTML responses, use template auto-escaping and context-appropriate encoders. For JSON, use a JSON serializer; the frontend must not pass fields into `innerHTML`. For URLs, parse and enforce destination policies if the URL can drive navigation or server-side fetches. For logs, use structured logging and redact secrets.

## 16. Response projection and DTO allowlisting

Construct response DTOs by explicitly selecting public fields:

```typescript
type ProfileResponse = {
  id: string;
  displayName: string;
  createdAt: string;
};

function toProfileResponse(profile: ProfileEntity): ProfileResponse {
  return {
    id: profile.publicId,
    displayName: profile.displayName,
    createdAt: profile.createdAt.toISOString()
  };
}
```

After projection, validate the DTO against the response schema before serialization in appropriate environments. Never directly serialize ORM entities, domain objects, or request objects. DTO allowlisting lets reviewers see the exact data leaving the service.

For collections, every item must pass through the same projection; pagination metadata also has a schema. For error responses, use a dedicated error DTO and do not include internal causes in the object. For streaming/large responses, validate per record/chunk or validate the contract in integration tests depending on stream characteristics; do not buffer entire massive payloads solely to validate if doing so introduces out-of-memory risk.

## 17. Implementation example with JSON Schema and Ajv

The TypeScript example below illustrates configuring a strict validator and separating request validation from domain logic. Syntax may vary depending on the Ajv version and dialect in use; pin versions and test configurations within the project.

```typescript
import Ajv2020 from "ajv/dist/2020";
import addFormats from "ajv-formats";

const ajv = new Ajv2020({
  strict: true,
  allErrors: false,
  coerceTypes: false,
  removeAdditional: false,
  useDefaults: false
});

addFormats(ajv);

const createProfileSchema = {
  $schema: "https://json-schema.org/draft/2020-12/schema",
  type: "object",
  required: ["displayName", "email"],
  additionalProperties: false,
  properties: {
    displayName: {
      type: "string",
      minLength: 1,
      maxLength: 80
    },
    email: {
      type: "string",
      maxLength: 254,
      format: "email"
    },
    bio: {
      type: "string",
      maxLength: 2000
    }
  }
};

const validateCreateProfile = ajv.compile(createProfileSchema);

function parseCreateProfile(body: unknown) {
  if (!validateCreateProfile(body)) {
    return {
      ok: false,
      code: "VALIDATION_FAILED",
      errors: (validateCreateProfile.errors ?? []).map((error) => ({
        path: error.instancePath,
        code: error.keyword
      }))
    };
  }

  return { ok: true, value: body };
}
```

Key points to note:

- `body` is typed as `unknown` until the schema passes; do not cast upfront and trust the result.
- `coerceTypes: false` prevents the validator from automatically converting types.
- `removeAdditional: false` avoids silently mutating the payload.
- `useDefaults: false` prevents the validator from injecting unintended default values.
- `allErrors: false` bounds work by stopping at the first error; if multiple errors must be returned, bound both error count and body size.
- `addFormats` configures required formats; format assertion still needs testing.
- Do not return raw validator messages/params if they contain input data; map them to controlled public codes/paths.
- In TypeScript, use a type guard or verified schema-to-type integration to narrow the type after validation; the compiler does not automatically know `body` matches the type solely because the validator returned `true`.

In production, compile schemas once at startup or module load, not per request. Schemas are static artifacts managed by the application, never accepted from the client.

## 18. Safe validation error handling

Validation errors must be helpful enough for clients to fix requests, without reflecting sensitive data or exposing internal structure.

An error response might look like:

```json
{
  "code": "VALIDATION_FAILED",
  "message": "Request contains invalid fields.",
  "errors": [
    {
      "field": "displayName",
      "code": "TOO_LONG"
    }
  ],
  "correlationId": "req-7f31"
}
```

Guidelines:

- `field` must only come from server-side schema/path mappings, never echoing unbounded raw property paths.
- `code` comes from a stable, API-defined code set.
- `message` is a public message containing neither exceptions nor verbatim invalid values.
- Limit the number of returned errors, message length, and total response size.
- Never return raw input, tokens, passwords, cookies, or secrets.
- Never return the full internal schema if it contains non-public field names or logic.
- Use status codes per contract; typically `400` or `422` for payloads valid at transport level but failing schema validation.
- Error responses must also be serialized with a JSON serializer and validated against an error schema if applicable.

Do not let validator exceptions fall through to a default debug page. Schema errors caused by developer misconfiguration differ from client input errors: a schema compilation failure is a deployment/server error requiring internal alerting, not something returned to the client as a validation error.

## 19. Schema versioning and compatibility

Schemas are part of the API contract and require versioning. Schema changes can impact clients in two directions:

**Request schemas:**
- Adding a required field can break older clients.
- Tightening `maxLength` or an enum can reject previously accepted requests.
- Starting to reject unknown properties can affect clients sending extension fields.
- Changing nullable/optional semantics can alter PATCH behavior.
- Changing coercion/canonicalization can cause legacy data to be rejected.

**Response schemas:**
- Removing or renaming a field can break clients.
- Changing a string to a number or nullable to non-null can cause parse errors.
- Adding a field is usually compatible with tolerant clients, though strict clients may reject it.
- Narrowing an enum can leave clients unable to handle new values.
- Removing an internal field accidentally relied upon by clients may require migration.

Do not automatically assume every schema change is backward-compatible. Use API versioning, changelogs, and contract tests. If adding response fields, consider whether clients ignore unknown properties. If tightening requests, publish the policy and version so clients are not caught off guard.

Do not modify an old schema in place while the older API version is still served and stability is promised. Store versioned schemas alongside source code or release artifacts; migrations must include consumer testing.

## 20. OpenAPI and JSON Schema

OpenAPI describes endpoint contracts: parameters, `requestBody`, `responses`, media types, status codes, schemas, and security requirements. JSON Schema describes data structures. The two standards are related, yet not all OpenAPI versions support the same dialects or keywords.

- OpenAPI 3.1 is based on JSON Schema 2020-12 with its own integration rules.
- OpenAPI 3.0 uses a different subset/schema model; do not assume all JSON Schema 2020-12 keywords are valid.
- `format` may be treated as an annotation or an assertion depending on tooling.
- `readOnly`/`writeOnly` help document usage direction but do not replace server-side request/response validation.
- Security schemes in OpenAPI describe the authentication contract; they do not enforce authorization automatically.
- Generated client/server code still requires runtime validation at trust boundaries; compile-time types do not inspect bytes received over the network.

Keep schemas and API documentation synchronized. You can generate OpenAPI from schemas or generate validators from contracts, but avoid two independently edited sources of truth. CI should detect drift between route implementations, schemas, and documentation.

## 21. Upstream responses are also untrusted input

A service calling another service does not mean the received response is trustworthy. An upstream service may be buggy, compromised, version-shifted, or return out-of-contract data.

When receiving a response from a dependency:

1. Verify TLS/service identity and endpoint per configuration.
2. Bound response bytes, timeouts, and decompression.
3. Verify `Content-Type`.
4. Parse according to the supported format.
5. Validate against the schema of the dependency version in use.
6. Check domain invariants and authorization context.
7. Forward only needed fields through the current service's DTO.
8. Handle upstream errors per the public error contract; do not relay raw bodies/stack traces to the client.

Do not use upstream responses to construct HTML, SQL, commands, or URLs without context-appropriate handling. Passing a schema only proves structural compliance with the contract; a `redirectUrl` field still needs a URL policy, `html` still needs a sanitizer if allowed to render, and `userId` still requires authorization.

## 22. Testing request and response schemas

Test suites must verify valid cases, invalid schemas, boundaries, and unintended behaviors.

### Request tests

- Valid payloads matching the schema are accepted.
- Missing required fields are rejected.
- Wrong types such as an array instead of a string or a string instead of an integer are rejected.
- Undeclared properties are rejected/ignored according to the chosen policy.
- Empty, too-short, too-long, and boundary Unicode strings are handled properly.
- Negative, fractional, oversized, and out-of-range numbers are rejected.
- Out-of-list enum values are rejected.
- Empty/oversized arrays and invalid nested objects are rejected.
- `null`, absent, and empty values are properly distinguished.
- PATCH preserves semantics between absent fields and `null`.
- Repeated query parameters are handled per the cardinality contract.
- Malformed JSON, duplicate keys (if policy rejects), wrong `Content-Type`, and oversized bodies are handled safely.
- Unintended coercion or default insertion does not occur.

### Response tests

- Valid DTOs pass the response schema.
- Fields outside the response schema do not appear.
- Sensitive fields such as password hashes, tokens, internal notes, and storage keys are not returned.
- Required fields are always present with the right types.
- Nullability, enums, date/time, and pagination match the contract.
- Error responses also conform to their schema and contain no exception details.
- Response schema failures are logged internally and clients receive a generic error.
- Out-of-contract upstream responses are not passed through verbatim.

### Property-based and fuzz tests

- Generate random values around min/max bounds, Unicode, nested arrays, and object keys.
- Verify the parser does not hang on deep or large payloads within limits.
- Verify regexes do not trigger excessive backtracking.
- Test duplicate keys, number boundaries, and ambiguous encoded representations.
- Verify multiple schema versions do not introduce out-of-contract differences.

Tests should assert status, `Content-Type`, error codes, and side effects. Schema-invalid requests must not write data or create objects before validation passes. Schema-invalid responses must not transmit partial sensitive data before an error is detected if the architecture can validate prior to committing the response.

## 23. Validator performance and operations

Schema validation runs on every request; misconfiguration can create CPU or memory pressure.

- Compile schemas once and reuse compiled validators.
- Limit body bytes, nesting depth, array length, and property count.
- Keep schemas static; never compile client-supplied schemas.
- Bound the number of returned errors.
- Avoid complex regexes and overly deep schema compositions.
- Cache local schemas/references with explicit versions; do not fetch arbitrary `$ref`s.
- Monitor validation failure rates by endpoint/error code without logging raw payloads.
- Alert on abnormal failure spikes, avoiding sensitive data in metric labels.
- Pin validator versions and update in a controlled manner.
- Performance-test with maximum permitted payloads and worst-case schema paths.

If a schema fails to compile, treat it as a configuration/deployment failure. Fail startup or fail readiness depending on the architecture to avoid serving endpoints without a working validator. Never fall back to skipping validation when the validator fails.

## 24. Common design pitfalls

- Validating only the request body while ignoring path, query, headers, cookies, and multipart metadata.
- Treating TypeScript interfaces or generated types as runtime validation.
- Using database/entity schemas directly as request schemas.
- Allowing additional properties on sensitive objects without a policy.
- Enabling coercion or `removeAdditional` without verifying side effects.
- Confusing optional with nullable; sharing a single schema for PUT and PATCH.
- Checking `format` only on paper without configuring format assertions.
- Using complex regexes for emails, URLs, or long strings.
- Failing to limit body size, nesting depth, array length, and property count.
- Letting the validator load remote `$ref`s from untrusted input.
- Treating schema passage as authorization or domain validation.
- Serializing ORM entities directly and hoping the response schema strips sensitive fields.
- Validating only requests while ignoring responses and upstream data.
- Returning raw validator errors, raw input, or exception details to clients.
- Compiling schemas per request or bypassing validation when schema compilation fails.
- Modifying active schemas without evaluating compatibility and contract tests.

## 25. Implementation checklist

- [ ] Each endpoint has its own request/response contract tied to method, route, and media type.
- [ ] Path, query, headers, cookies, body, and multipart metadata are validated against the contract.
- [ ] Body bytes, decompressed size, nesting depth, array/property count, and processing time are bounded.
- [ ] JSON is parsed with a standard parser; duplicate keys are handled according to policy.
- [ ] Static schemas are server-managed; no schemas or remote `$ref`s are fetched from clients.
- [ ] Object schemas explicitly specify `required`, `additionalProperties`, or `unevaluatedProperties`.
- [ ] Optional, nullable, absent, and empty have distinct semantics, especially for PATCH.
- [ ] Coercion, default insertion, and removal of unknown fields are not enabled implicitly.
- [ ] Strings, numbers, arrays, enums, Unicode, and formats have tested limits.
- [ ] Domain validation and authorization run after schema validation in the proper context.
- [ ] Request DTOs prevent mass assignment; the server populates owner/tenant/role/internal fields.
- [ ] Response DTOs are projected via allowlists prior to serialization.
- [ ] Response schemas validate shape; output encoding and authorization are still enforced separately.
- [ ] Error responses follow a schema, use stable codes, limit error counts, and do not reflect sensitive data.
- [ ] Upstream responses are bounded, parsed, and validated before use.
- [ ] Validators compile once, versions are pinned, and schema failures make endpoints fail closed.
- [ ] OpenAPI/JSON Schema and implementations are checked for drift in CI.
- [ ] Contract, boundary, fuzz, performance, and backward-compatibility tests are maintained.

Schema validation for requests and responses establishes a clear contract in both directions of an API. Request schemas constrain what data may enter; response schemas check what data may leave the service. Parse protocols accurately, enforce resource limits, canonicalize per field policy, validate schemas, proceed to domain/authorization checks, and then construct response DTOs via allowlists and serialize in the right context. Never treat schema passage as proof that data is unconditionally safe: every subsequent boundary must still enforce controls appropriate for its intended use.
