# Validate requests by type, requiredness, and limits

In the **API contract and schema** chapter of the `SECURITY_API_SECURITY` module, request validation is the input verification layer that ensures an API only accepts data with the right structure, right types, within published bounds, and compliant with business rules. A request with valid JSON can still contain wrong values, disallowed fields, oversized data, or information the caller is not permitted to provide. Therefore, the contract needs to specifically define data types, required fields, value ranges, lengths, item counts, nested structures, and how unknown fields are handled.

Validation is part of API security design per endpoint, data object, and business flow. It helps defend against injection, mass assignment, and resource abuse, while giving clients consistent errors. However, validation does not replace authentication, object authorization, property-level permission checks, or business state checks. A properly formatted `orderId` can still belong to someone else; a syntactically valid URL can still point to an internal network.

## 1. Determining where validation sits in request processing

A request typically passes through several steps before producing a data change:

```mermaid
flowchart TD
    A[Receive request] --> B[Enforce size and content type limits]
    B --> C[Parse path, query, headers, and body]
    C --> D[Validate schema and data types]
    D --> E[Validate constraints and cross-field relationships]
    E --> F[Authenticate identity]
    F --> G[Authorize function, object, and property]
    G --> H[Validate state and business rules]
    H --> I[Execute operation in an appropriate transaction]
    I --> J[Return response per contract]
    D -->|Invalid| X[Return validation error]
    E -->|Invalid| X
    F -->|Invalid| Y[Return authentication error]
    G -->|Not permitted| Z[Return authorization error]
    H -->|Business conflict| Q[Return business error]
```

The exact order may vary depending on the framework and system policy. For example, some APIs authenticate tokens before parsing the entire body to avoid consuming resources for unauthenticated requests. What must remain consistent is never performing business side effects before required checks complete, and never allowing validation errors to leak internal data.

Validation can be divided into layers:

| Layer | Purpose | Example |
|---|---|---|
| Request-ingestion limits | Protect parsers and resources | Limit body size, headers, multipart count, and read timeout |
| Syntax validation | Verify data can be parsed | Valid JSON, valid encoding, supported content type |
| Schema validation | Verify structure, types, and constraints | `quantity` is a positive integer; `email` does not exceed max length |
| Cross-field validation | Verify relationships across multiple fields | `endDate` is not before `startDate` |
| Business validation | Verify use-case conditions | Allow order cancellation only if not yet shipped |
| Authorization | Verify the caller has permission on the data | Order belongs to the right account or tenant |

Do not lump everything into a single undifferentiated `validate()` function. Separating layers clarifies where an error occurred, helps select the appropriate HTTP status code, and makes tests more precise.

## 2. Designing contracts for every input location

A request does not consist only of a JSON body. Each endpoint may receive data from multiple locations, and each location needs clear rules.

| Location | Example | What must be defined |
|---|---|---|
| Path parameter | `/orders/{orderId}` | Type, format, length, and handling of invalid IDs |
| Query parameter | `?page=2&pageSize=50` | Type, default value, min/max, occurrence count, and repeated parameter handling |
| Header | `Idempotency-Key`, `If-Match` | Format, length, requiredness, and scope of applicability |
| Body | Order creation JSON | Schema, required fields, optional fields, types, and limits |
| Cookie | Session cookie | Name, format, signature, and cookie attributes; do not trust cookie data just because a browser sent it |
| Multipart | Files and metadata | File count, per-file size, total size, content type, and filename |
| Webhook | Partner payload | Signature, timestamp, replay protection, schema, and payload limits |

Specify which `Content-Type` values the endpoint accepts. If an endpoint only supports `application/json`, requests sending XML or form data must be rejected consistently. Do not let parsers guess the format when the contract does not allow it. For JSON data, specify accepted encodings and reject content with invalid encoding.

Repeated parameters need clear rules. For example, `?role=user&role=admin` might be interpreted by a parser as the first value, the last value, or a list depending on the framework. Discrepancies between a gateway, framework, and application can lead to checking one value while processing another. If a parameter is not a list, reject requests when it appears multiple times.

## 3. Defining strict data types

Data types in the contract should describe both the wire representation and the valid value domain. Do not rely on programming language type coercion to implicitly accept data.

### 3.1. Strings

For strings, define:

- Minimum and maximum length, measured using a consistent rule.
- Whether empty strings, whitespace-only strings, or newline characters are allowed.
- Required character set or format, if any.
- Normalization rules for Unicode, whitespace, and case sensitivity.
- Whether the string is used as an identifier, path, filename, or query value.

For example, a display name may accept Unicode and spaces, whereas a currency code must match a list of supported codes. Do not apply a single ASCII regex across all fields, as it may reject valid names or create confusing rules.

Calling `trim()` is also a business decision. For a display name field, trimming leading and trailing whitespace may make sense. For passwords or signatures, silently trimming or changing encoding can alter the data the user sent. Normalize only when the contract specifies it clearly.

Do not use regex as a substitute for all validation. Regex is suited for simple formats with length limits; complex expressions can consume exponential CPU if backtracking occurs. Enforce length limits before applying regex and prefer dedicated parsers for complex formats.

### 3.2. Integers and decimals

For numbers, specify the value range, sign, precision, and representation. If `quantity` must be a positive integer, do not accept `2.5`, the string `"2"`, or oversized values just because a library can coerce types.

For currency, use a decimal type with defined precision or represent amounts in the smallest currency unit as an integer if appropriate for the business logic. Avoid binary floating point for monetary calculations because certain decimal numbers cannot be represented accurately. The contract should specify currency, scale, limits, and rounding rules.

Example:

```json
{
  "quantity": 3,
  "unitPrice": "125000.00",
  "currency": "VND"
}
```

In this example, `quantity` is an integer; `unitPrice` is represented as a decimal string to avoid depending on how clients serialize floating-point numbers. If choosing JSON number for money, the contract must state precision and handling across all clients and servers.

Always check for overflow during type conversion. A value exceeding the `int` or `long` range must not silently wrap around, truncate, or fall back to a default value.

### 3.3. Booleans, enums, and choice values

Booleans should have strictly two JSON values: `true` and `false`. Do not implicitly accept strings like `"yes"`, `"1"`, `"on"`, or the number `1` unless allowed by the contract. For query parameters, which are inherently strings, define conversion rules explicitly.

Enums should use an allowlist of published values:

```json
{
  "status": "PENDING"
}
```

If only `PENDING`, `CONFIRMED`, and `CANCELLED` are supported, other values must be rejected. Do not map unknown values to higher privileges, default states, or undefined execution branches. When extending an enum, evaluate compatibility with older clients.

### 3.4. Dates, times, and timezones

Clearly define date and timestamp formats. A calendar date such as a birth date can use `YYYY-MM-DD`. A system-wide point in time should include an offset or be standardized in UTC, such as `2026-11-18T10:30:00Z`.

Do not interpret timestamps lacking a timezone using the server's default timezone unless explicitly stated in the contract. Doing so can cause different results across environments. Also validate against nonexistent calendar values, such as February 30, and valid business date ranges.

### 3.5. UUIDs, IDs, and external identifiers

If an ID uses UUID format, the contract can require valid UUID syntax. If an ID is an opaque string issued by the system, validate only against the published format. Do not infer authorization from an ID being hard to guess. Random UUIDs still do not replace object-level permission checks.

Identifiers from partners should have a clear namespace or issuer to avoid confusion with internal IDs. Do not allow clients to pass internal owner, tenant, or creator IDs if those values must be derived from the authenticated identity.

## 4. Distinguishing required, optional, null, and default values

This is one of the most error-prone areas of an API contract. These four states are not the same:

| State | Common meaning | Example |
|---|---|---|
| Missing field | Client did not send the property | `{}` |
| Explicit `null` | Client explicitly sent a null value | `{"nickname": null}` |
| Empty string | Client sent a zero-length string | `{"nickname": ""}` |
| Has value | Client sent a specific value | `{"nickname": "An"}` |

The contract must specify which fields are required, which allow `null`, and which allow empty strings. An optional field does not automatically mean a nullable field. For example, `nickname` may be omitted, but if present it must be a non-empty string.

Default values also need clear rules: is the default sent by the client or applied by the server when the field is absent? For security- or permission-sensitive fields, never take defaults from the client. For example, `role`, `ownerId`, `tenantId`, `approved`, and `isAdmin` must be managed by the server or an authorized workflow.

### 4.1. Rules for PATCH

For `PATCH`, define the semantics of omitted fields, `null` fields, and valued fields. For example:

- Omitting `phone`: keep the existing phone number.
- Sending `phone: null`: clear the phone number if business rules allow.
- Sending `phone: "..."`: update the phone number after required validation and verification.

If the API uses JSON Merge Patch or JSON Patch, follow the semantics of that format and publish the corresponding media type. Do not mix semantics across endpoints without explanation. For partial updates, check property-level permissions on each modified field.

## 5. Validating object and collection structures

### 5.1. Nested objects

The schema must specify whether child objects are required, which fields are allowed, and the maximum nesting depth. Do not accept an arbitrary object and convert it straight into a map for processing if the business logic only needs fixed fields.

Example:

```json
{
  "customer": {
    "name": "Nguyen An",
    "email": "an@example.test"
  },
  "shippingAddress": {
    "city": "Da Nang",
    "postalCode": "550000"
  }
}
```

The contract must clearly specify the valid fields for `customer` and `shippingAddress`, field length bounds, and whether additional properties are accepted.

### 5.2. Arrays

For arrays, define:

- Minimum and maximum item counts.
- Type and schema of each element.
- Whether duplicate elements are permitted.
- Whether ordering is required.
- Total size or total processing cost limits.

For example, an order creation API may limit requests to at most 50 line items. Each line needs a valid `productId` and a `quantity` within the allowed range. Limiting only the item count without bounding the lookup cost per product can still generate heavy load; consider both query count and total processing volume.

If an array represents a set of values, consider deduplicating or rejecting requests with duplicate elements per the contract. If an array represents a processing order, do not silently reorder it.

### 5.3. Rejecting unknown properties

For request objects, choose a policy for undeclared properties:

- **Reject:** reject the request if an unknown property appears.
- **Ignore:** ignore the unknown property.
- **Preserve:** retain the unknown property for forwarding or storage.

For endpoints receiving commands that modify sensitive data, `Reject` typically catches client bugs easily and reduces mass assignment risk. `Ignore` can aid compatibility in some APIs, provided components do not interpret the payload differently. `Preserve` is only appropriate when there is a clear requirement, bounded scope, and permission control; it should not be the default.

If the gateway rejects unknown fields while the service accepts them, or vice versa, system behavior becomes unpredictable. Rules must be consistent across contract checks and business execution.

## 6. Cross-field constraints and business rules

Schemas can validate individual fields, but many conditions require comparing across fields or checking the current state of a resource.

Examples:

- `startDate` must be less than or equal to `endDate`.
- `discount` must not exceed the total order value.
- `currency` must be supported by the selected payment method.
- `shippingAddress` is required when the delivery method is courier shipping.
- `quantity` must not exceed available stock.
- State transitions from `PENDING` to `CONFIRMED` are only allowed if business conditions are satisfied.

Distinguish pure data constraints from state-dependent constraints. Checking that `endDate` is after `startDate` can be done on the request alone. Checking inventory stock requires reading system state and handling concurrency so two requests do not both pass validation and oversell inventory.

Do not rely on API-layer validation to guarantee invariants in environments with multiple services or concurrent writes. Critical invariants must be protected by transactions, database constraints, or appropriate synchronization mechanisms. Early validation gives friendly errors; storage-layer controls protect integrity under contention.

## 7. JSON Schema and OpenAPI examples

JSON Schema helps express types, required properties, limits, and nested structures. The example below describes a request to create a shipping address:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["recipientName", "phone", "addressLine", "city", "countryCode"],
  "properties": {
    "recipientName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 120
    },
    "phone": {
      "type": "string",
      "minLength": 7,
      "maxLength": 20
    },
    "addressLine": {
      "type": "string",
      "minLength": 1,
      "maxLength": 300
    },
    "city": {
      "type": "string",
      "minLength": 1,
      "maxLength": 100
    },
    "countryCode": {
      "type": "string",
      "pattern": "^[A-Z]{2}$"
    },
    "postalCode": {
      "type": "string",
      "maxLength": 20
    },
    "deliveryNote": {
      "type": "string",
      "maxLength": 500
    }
  }
}
```

The schema above requires five fields, rejects undeclared properties, and sets length bounds on strings. `postalCode` and `deliveryNote` are optional; because the schema does not declare `null` in the type, sending `null` makes the request invalid. `minLength: 1` does not automatically exclude whitespace-only strings; if the contract requires semantics like `@NotBlank` in the Java example, the schema validator also needs an equivalent rule or custom validation. The `countryCode` pattern only checks for two uppercase letters; whether that country is supported by the system is an additional business check.

This schema can be referenced in OpenAPI 3.1 to publish the request body:

```yaml
openapi: 3.1.0
paths:
  /v1/addresses:
    post:
      operationId: createShippingAddress
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateShippingAddressRequest'
      responses:
        '201':
          description: Address created
        '400':
          description: Request validation failed
        '401':
          description: Authentication required
        '403':
          description: Operation not permitted
components:
  schemas:
    CreateShippingAddressRequest:
      type: object
      additionalProperties: false
      required:
        - recipientName
        - phone
        - addressLine
        - city
        - countryCode
      properties:
        recipientName:
          type: string
          minLength: 1
          maxLength: 120
        phone:
          type: string
          minLength: 7
          maxLength: 20
        addressLine:
          type: string
          minLength: 1
          maxLength: 300
        city:
          type: string
          minLength: 1
          maxLength: 100
        countryCode:
          type: string
          pattern: '^[A-Z]{2}$'
        postalCode:
          type: string
          maxLength: 20
        deliveryNote:
          type: string
          maxLength: 500
```

A schema describes structure and part of the constraints; it does not enforce itself inside the service unless the application runs a matching validator. Nor can OpenAPI alone express full object permissions, property permissions, gateway resource limits, or business state. Those conditions must be recorded in descriptions or policies linked to the operation.

## 8. Illustrating validation in Java

In Java with Jakarta Bean Validation, constraints can be placed on request DTOs so the framework checks them before calling business logic. The following example illustrates a shipping address creation request:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreateShippingAddressRequest(
        @NotBlank
        @Size(max = 120)
        String recipientName,

        @NotBlank
        @Size(min = 7, max = 20)
        String phone,

        @NotBlank
        @Size(max = 300)
        String addressLine,

        @NotBlank
        @Size(max = 100)
        String city,

        @NotBlank
        @Pattern(regexp = "^[A-Z]{2}$")
        String countryCode,

        @Size(max = 20)
        String postalCode,

        @Size(max = 500)
        String deliveryNote
) {}
```

The controller can trigger body validation using `@Valid`:

```java
@RestController
@RequestMapping("/v1/addresses")
class ShippingAddressController {

    private final ShippingAddressService service;

    ShippingAddressController(ShippingAddressService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<ShippingAddressResponse> create(
            @Valid @RequestBody CreateShippingAddressRequest request,
            Authentication authentication) {

        ShippingAddressResponse response = service.create(request, authentication);
        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
```

The snippet assumes the application has Spring MVC and a Jakarta Bean Validation provider configured. Spring imports and response/service types are omitted to focus on request validation. `@NotBlank` rejects `null`, empty strings, and whitespace-only strings; `@Size` bounds length; `@Pattern` checks the country code format.

If a DTO contains nested objects, place `@Valid` on the nested property to trigger recursive validation of inner constraints:

```java
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;

public record CreateOrderRequest(
        @NotBlank
        String customerReference,

        @NotEmpty
        @Size(max = 50)
        List<@Valid OrderLineRequest> lines
) {}

public record OrderLineRequest(
        @NotBlank
        String productId,

        @NotNull
        @Positive
        Integer quantity
) {}
```

The `@Valid` constraint on the element requires recursive validation of each `OrderLineRequest`. In addition, the service must still check whether the product exists, whether it is allowed to be sold to the current tenant, and whether stock is sufficient.

### 8.1. Do not bind requests directly to entities

Avoid accepting persistence entities as `@RequestBody`:

```java
// Do not use an entity as the request DTO for public update operations.
@PutMapping("/{id}")
void update(@PathVariable Long id, @RequestBody UserEntity entity) {
    repository.save(entity);
}
```

Entities may contain `role`, `tenantId`, `ownerId`, `createdAt`, internal state, or fields not meant for clients. Direct binding increases mass assignment risk and can overwrite data the caller is not authorized to modify.

Instead, define a DTO containing only the updatable fields, then have the service fetch the existing object within the caller's scope and apply permitted changes:

```java
public record UpdateProfileRequest(
        @Size(max = 80) String displayName,
        @Size(max = 300) String bio
) {}
```

The service must distinguish omitted fields from `null` fields if the endpoint supports PATCH. With regular records or DTOs, field types may need a dedicated wrapper to represent three states: absent, explicit null, and value. Do not assume every framework preserves that distinction automatically.

## 9. Request limits to prevent resource abuse

Schema validation must be paired with request-ingestion limits. If the application reads the entire body into memory before checking `maxLength`, an attacker can still exhaust resources with a large payload.

Define limits across multiple levels:

| Resource | Limits to consider |
|---|---|
| Request line and URL | Path length, query string length, and parameter count |
| Headers | Total size, header count, size of each value |
| Body | Maximum size per endpoint and content type |
| JSON | Object depth, property count, item count, and string length |
| Multipart | File count, per-file size, total size, and metadata |
| Parser | Parse time, nesting depth, and token count |
| Business processing | Query count, concurrency, timeouts, quotas, and rate limits |

For file uploads, do not trust the client-supplied `Content-Type` or file extension. Inspect actual content with an appropriate library, limit sizes, store files outside the web root, and use server-generated storage names. If uploaded files are parsed or transformed, enforce resource limits on that step as well.

If compressed requests are supported, limit the decompressed size as well. A small compressed payload can expand into huge data. Consider rejecting unsupported content encodings and setting limits on decompression ratio or total decompressed size.

`pageSize` limits must be enforced on the server even if the client sends UI-valid values. Negative, zero, above-max, or oversized values must be handled per the contract. Do not let clients supply arbitrary column names, filter expressions, or sort expressions; use an allowlist for selectable query fields.

## 10. Validation does not replace other security controls

Avoid these common misconceptions:

| Misconception | Why it is insufficient | Additional control needed |
|---|---|---|
| A valid UUID ID means access is allowed | Format does not prove ownership | Per-object and per-tenant authorization |
| A valid token means the request is valid | A token only covers identity and claims | Schema, function, object, and property permissions |
| A string without special characters is safe | Injection depends on usage context | Parameterized queries, context-aware encoding, and allowlists |
| A well-formatted URL is safe to fetch | A URL can resolve to internal IPs or redirect elsewhere | SSRF defense, DNS/IP checks, redirect handling, and egress policy |
| A JSON schema item limit is enough | Processing cost per item can still be huge | Query limits, concurrency, timeouts, and quotas |
| Hiding fields in the UI is enough | Clients can craft raw requests | Server-side DTOs and response filtering |
| Ignoring unknown fields is always safe | Another component may interpret the field | Consistent unknown field policy, preferring reject for sensitive commands |

For SQL, use parameterized queries instead of string concatenation. For column names or sort directions that cannot be bound as values, use a fixed allowlist. For HTML or JavaScript, encode according to output context when rendering. For file paths, use safe path APIs, canonicalize, and verify the path stays within the allowed directory. Validation reduces anomalous inputs; it does not replace safe data handling.

For SSRF, a URL string passing a regex still needs scheme, hostname, DNS, resolved IP, redirect, and connection restriction checks. Do not use format validation as the sole basis for allowing a service to make network requests.

## 11. Standardizing validation errors

Clients need to know which field failed and how to fix it, without the response leaking internal data or sensitive values. A consistent error structure such as Problem Details (RFC 9457) or an equivalent published format can be used.

Example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Request validation failed",
  "status": 400,
  "detail": "One or more request fields are invalid.",
  "code": "REQUEST_VALIDATION_FAILED",
  "errors": [
    {
      "field": "quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "quantity must be greater than zero"
    }
  ],
  "traceId": "01J..."
}
```

The contract should standardize:

- HTTP status codes for syntax, schema, authentication, authorization, and business conflict errors.
- Stable error codes so clients can handle errors without parsing message text.
- Representation of field paths, including nested objects and arrays.
- Maximum number of errors returned to avoid oversized responses.
- Language and detail level of messages.
- Correlation ID or trace ID to assist investigation.

Do not echo secret values or entire payloads in error messages. Do not return stack traces, internal class names, SQL statements, server file paths, tokens, or configuration details. Internal logs may record filtered, access-controlled context; do not copy entire sensitive requests into logs.

Choosing between `400` and `422` depends on the contract and API semantics. What matters is that the same error category is handled consistently. `401` is for authentication issues; `403` is for authenticated callers lacking permission; `409` fits state conflicts. Do not turn every error into `400`, as that makes client handling harder and blurs security boundaries.

## 12. Boundary testing for validation

For each field, test valid values, boundary values, and invalid values. Do not test only a single generic failure case.

Example for `quantity` with a range of 1 to 100:

| Value | Expected outcome |
|---|---|
| `1` | Accept |
| `100` | Accept |
| `0` | Reject because below min |
| `101` | Reject because above max |
| `-1` | Reject |
| `1.5` | Reject because not an integer |
| `"1"` | Reject if contract requires JSON number |
| `null` | Reject if required and non-nullable |
| Missing field | Reject if required |
| Type-overflow number | Reject; do not overflow or truncate |

For objects, test missing fields, extra fields, `null`, wrong-type nested objects, depth exceeding limits, and duplicate property keys in JSON. For arrays, test empty, exact min/max, above max, wrong-type items, duplicate items, and total processing cost. For strings, test Unicode, control characters, whitespace, boundary-length strings, and pathological regex inputs.

A solid test suite includes:

1. **DTO/schema unit tests:** verify individual constraints and cross-field errors.
2. **Integration tests:** send requests through the real HTTP stack to verify parsers, binding, validation, and error mapping.
3. **Contract tests:** compare the implementation against the published OpenAPI document or schemas.
4. **Negative security tests:** send `role`, `ownerId`, `tenantId`, repeated parameters, and oversized payloads; verify no unauthorized data changes occur.
5. **Fuzz/property-based tests:** generate boundary inputs, Unicode, nested structures, and unusual strings to uncover unexpected parser or validator behavior.
6. **Bounded load tests:** verify valid requests near thresholds do not cause abnormal degradation and over-limit requests are blocked early.

For every rejected request, also verify side effects: no data written, no messages emitted, no external services called, and no excessive resource consumption. Checking the response status code alone does not prove the request was properly blocked.

## 13. Contract validation review checklist

Before implementing or releasing an endpoint, reviewers can use the following checklist:

- [ ] Listed all input locations: path, query, header, body, cookie, files, and webhooks.
- [ ] Published accepted content types and encodings.
- [ ] Every field has a clear data type, format, value range, and limits.
- [ ] Distinguished required, optional, nullable, empty, and default values.
- [ ] Defined semantics for PATCH and partial updates.
- [ ] Defined object/array structures, depth limits, and maximum item counts.
- [ ] Selected a policy for unknown properties and applied it consistently.
- [ ] Removed server-managed sensitive fields from request DTOs.
- [ ] Checked cross-field constraints and business conditions.
- [ ] Limited body, headers, URL, files, parser, execution time, and concurrency.
- [ ] Defined stable error codes and error structure without leaking sensitive data.
- [ ] Added test cases for valid, boundary, wrong-type, missing, and over-limit values.
- [ ] Tested mass assignment, repeated parameters, cross-object access, and side effects.
- [ ] Ensured validation is not used as a substitute for authentication, authorization, or SSRF defense.

## Conclusion

A good API contract states precisely what a request may contain, what type and limits each field has, when a field is required or nullable, and how the system responds when data is invalid. Validation must be applied across all input locations, combined with resource limits at the parser layer and business checks at the service layer. When schemas, DTOs, authorization policies, and test suites all reflect the same contract, the API becomes easier to integrate, easier to verify, and significantly less exposed to unexpected input processing risks.
