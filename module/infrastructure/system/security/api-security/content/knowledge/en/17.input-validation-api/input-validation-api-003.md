# Bounding strings, numbers, arrays, and nested objects

In the **Input validation API** chapter of module `SECURITY_API_SECURITY`, bounding input sizes and value domains is a critical security control. A request with valid JSON and a valid token can still exhaust CPU, memory, database connections, or external service quotas if the API accepts excessively long strings, unbounded numbers, arrays with millions of elements, or deeply nested objects.

Validation must be designed right into the API contract and enforced on the server before data enters business logic. For each endpoint, specify which fields are accepted, which data types are valid, maximum lengths/counts, value ranges, structural depth, and total request size. The goal is to accept only the necessary business data with predictable processing costs.

## 1. Why bound inputs?

Without limits, attackers can abuse seemingly normal requests:

- Sending strings hundreds of MB long, causing parsers, validators, logs, or databases to consume excessive memory.
- Sending numbers with millions of digits or huge exponents, causing conversion and computation to spike CPU.
- Sending arrays with hundreds of thousands of elements, forcing the server to create excessive objects, queries, or messages.
- Sending objects nested thousands of levels deep, causing stack overflows in JSON parsers, validators, or serializers.
- Sending arbitrary keys in metadata objects, bloating maps, indexes, and storage.
- Sending strings crafted to trigger prolonged regex backtracking, keeping a single request occupying CPU.
- Sending requests valid at the individual field level whose combined payload is too large, exceeding service capacity.

These cases can lead to denial of service, increased costs, degraded performance for other tenants, or inconsistent data. Input limits also protect downstream systems: databases, search engines, message brokers, email providers, and third-party APIs.

### 1.1. Validation is more than type checking

A data type answers the question "is this value a string or a number?". Validation must also answer:

- What are the minimum and maximum string lengths? Are whitespace, control characters, or specific Unicode ranges accepted?
- What is the numeric range? How many integer and fractional digits are allowed?
- What are the minimum and maximum array element counts? Are duplicate elements allowed?
- Which properties does an object have? Are undeclared properties permitted?
- How deep can nested objects be? Is there a limit on total node count?
- What are the maximum total request size, file count, and decompressed size?

A value can have the right type and still be invalid or overly expensive. For example, `pageSize` is an integer, but `2000000` is inappropriate; `comment` is a string, yet it holds 10 MB; `items` is a valid array, yet it contains 50,000 elements.

### 1.2. Distinguishing per-field limits from whole-request limits

Per-field limits do not replace whole-request limits. An object with 100 fields, each 10 KB long, can still create a large payload even though every individual field stays under its own threshold.

| Scope | Example limit | Goal |
|---|---|---|
| Single string | `displayName` max 120 characters | Bound processing and storage cost of the field |
| Single number | `quantity` from 1 to 1,000 | Prevent overflow or abnormal calculations |
| Single array | Max 50 line items | Bound loops, queries, and fan-out |
| Single object | Max 30 declared properties | Keep schema stable and avoid arbitrary metadata |
| Structural depth | Max 20 or 32 levels depending on use case | Prevent overly deep recursion in parsers/validators |
| Whole request | Max 1 MB for JSON endpoints | Bound body size before parsing |
| Upload | Max 20 MB/file and 50 MB/request | Control streaming, storage, and file processing |

Numbers in these examples are illustrative. Each endpoint must choose thresholds based on business needs, database limits, infrastructure, and downstream costs; do not copy one generic limit across every API.

## 2. Defining limits in the API contract

The contract must be the single source of truth for frontend, backend, testers, and integration partners. For each operation, clearly document the request schema, required fields, optional fields, value domains, size limits, and how undeclared fields are handled.

### 2.1. Common schema constraints

| Data type | Constraints | Meaning |
|---|---|---|
| String | `minLength`, `maxLength` | Minimum/maximum length |
| String | `pattern`, `enum`, `format` | Accepted structure or set of values |
| Number | `minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum` | Numeric bounds |
| Number | `multipleOf` | Valid step increment |
| Integer | `minimum`, `maximum` | Integer range |
| Array | `minItems`, `maxItems` | Number of elements |
| Array | `uniqueItems` | Disallow duplicate elements per schema semantics |
| Object | `required`, `properties` | Required fields and declared fields |
| Object | `minProperties`, `maxProperties` | Minimum/maximum property count |
| Object | `additionalProperties` | Policy for properties outside the schema |
| Nested schema | `$ref`, `items`, `properties` | Recursive constraints for sub-structures |

`format` values like `email`, `date-time`, or `uri` may act merely as annotations if the validator does not enable format assertion. Do not assume all OpenAPI tools enforce `format` identically. For security-critical rules, implement explicit server-side validation and corresponding tests.

### 2.2. The contract must define behavior when limits are exceeded

When data is invalid, the API should reject the entire request using a consistent error structure. Do not silently truncate strings, drop excess elements, or clamp numbers to bounds unless explicitly stated in the contract. Silent truncation can alter data meaning, create discrepancies between client and server, or corrupt signed content.

For bulk operations, explicitly specify all-or-nothing vs. partial success. If one element fails validation, the API can reject the entire batch or return per-element results according to the contract. Never leave implementation behavior dependent on arbitrary processing order.

## 3. Bounding strings

Strings are the most common data type in APIs: names, descriptions, identifiers, emails, addresses, filters, tokens, and notes. Effective string limits must account for length, encoding, normalization, allowed characters, and downstream usage.

### 3.1. Set minLength and maxLength per business logic

Do not set an arbitrary large limit like 1 MB for every string. Size each limit by field meaning:

| Field | Example limit | Notes |
|---|---:|---|
| Username | 3–40 | Character rules and uniqueness must be defined |
| Display name | 1–120 | May allow Unicode and spaces |
| SKU | 1–32 | Usually uses an ASCII character allowlist |
| Email | Max per contract/mail system | Align limits with database and mail provider |
| Search query | 1–200 | Also bound token count and query complexity |
| Comment | 0–2,000 | Check total payload and storage rules as well |
| Country code | Exactly 2 characters | Can use an enum or pattern per chosen standard |
| Callback URL | Separate length limit | After syntax validation, still enforce outbound/SSRF policy |

`minLength` and `maxLength` must reflect semantics. For required fields, combine with checks for non-empty/non-whitespace-only values. For optional fields, distinguish clearly between an omitted field, `null`, an empty string, and a whitespace-only string.

### 3.2. Characters, code points, graphemes, and bytes are not the same

"String length" can be measured in multiple ways:

- Bytes after UTF-8 encoding.
- Unicode code points.
- UTF-16 code units, which some runtimes use in `String.length()`.
- Grapheme clusters, which users perceive as single characters.

For instance, a single emoji may comprise multiple code points or code units; an accented character may be represented as a precomposed character or a base character plus combining mark. Therefore, a limit of 120 "characters" can yield different results across Java, JavaScript, databases, and JSON Schema validators unless the measurement unit is aligned.

In the API contract, clearly define how length is measured and enforce it consistently across components. JSON Schema measures `minLength`/`maxLength` in Unicode code points; Java's `String.length()` counts UTF-16 code units. For storage or transmission limits, set separate byte limits. For display limits, consider grapheme clusters. Do not substitute character limits for body byte limits.

### 3.3. Unicode normalization and whitespace

Two strings can look identical yet have different Unicode encodings. For usernames, lookup codes, or identifiers that require comparison, select an appropriate normalization form (commonly NFC) before checking uniqueness and storing. Validate lengths after normalization because normalization can alter length.

Do not arbitrarily normalize passwords, tokens, signatures, or opaque data, as doing so can alter the exact value the client sent. For passwords, do not trim or alter casing unless authentication policy explicitly specifies it.

For names and addresses, avoid stripping all diacritics or restricting to ASCII if the business supports Vietnamese and other languages. For technical codes such as SKUs, country codes, or enums, a narrow allowlist is generally more suitable.

### 3.4. Character allowlists by purpose

There is no single "anti-injection" regex applicable to every string. Define character sets by semantics:

- SKUs or internal codes: uppercase letters, digits, `_`, and `-` if needed.
- Country codes: enum or supported code set.
- Usernames: published Unicode/ASCII, space, and separator rules.
- Free-text: accept natural language, but bound length, control characters, and rendering context.
- URLs: parse with a URI library, then apply scheme/host allowlists and SSRF policies if the server will access the URL.

Do not reject all quotes, hyphens, or `<` characters as a generic defense against SQL injection or XSS. Data must be queried with parameterized queries and encoded per output context when rendered. Syntax validation does not replace output encoding or query parameterization.

### 3.5. Beware of regexes and ReDoS

Complex regexes can experience exponential runtime on specially crafted strings (Regular Expression Denial of Service). Avoid nested quantifiers and ambiguous branches such as `(a+)+` or `(.*a){n}`. Enforce length limits before running regexes, prefer simple patterns, and test with adversarial inputs.

Example simple SKU pattern:

```regex
^[A-Z0-9][A-Z0-9_-]{0,31}$
```

This pattern limits values to at most 32 characters within the allowed set. Do not reuse this same pattern for personal names or addresses, as it would reject valid data.

### 3.6. Format validation is not real-world verification

`@Email` or `format: email` only checks partial syntax. It does not prove the mailbox exists, belongs to the user, or can receive mail. Likewise, `format: uri` does not prove a URL is safe for the server to fetch. For phone numbers, a parser can normalize formatting, yet it cannot prove the number belongs to the caller.

Separate the steps: syntax validation, ownership or business relationship verification, and only then side effects such as sending email/SMS or making network requests.

## 4. Bounding numbers and integers

Numbers require bounds on range, precision, scale, and representation. Checking only "is a number" can allow negative values, huge numbers, numbers with thousands of digits, or calculations that overflow.

### 4.1. Set minimum and maximum

For each number, define:

- Minimum and maximum values per business logic.
- Whether negative numbers, zero, or decimals are accepted.
- Unit of measurement: VND, cents, bytes, seconds, percent, meters, or count.
- Whether scientific/exponential notation is allowed.
- Behavior on out-of-bounds values: reject, never clamp silently.

Examples:

| Field | Type | Example range |
|---|---|---|
| `quantity` | Integer | 1–1,000 |
| `pageSize` | Integer | 1–100 |
| `discountPercent` | Decimal | 0–100, max 2 decimal places |
| `timeoutSeconds` | Integer | 1–60 |
| `latitude` | Decimal | -90 to 90 |
| `longitude` | Decimal | -180 to 180 |
| `fileSizeBytes` | Integer | 0 to published upload limit |

These ranges are examples. Units must be explicit in field names or schemas; never let clients send `timeout=1000` without clarity on milliseconds vs. seconds.

### 4.2. Bound precision and scale

For decimals, specify integer digits and fractional digits. For instance, monetary amounts might allow up to 10 integer digits and 2 fractional digits. If the database column is `DECIMAL(12,2)`, the API must reject values exceeding precision/scale before insertion to avoid silent rounding or late failures.

Do not use binary floating-point for monetary calculations. In Java, prefer `BigDecimal` with defined precision/scale and rounding modes. Integer minor units (such as cents) can also be used if range and currency rules permit. Never allow clients to submit arbitrary scale and then silently round.

### 4.3. Prevent overflow and oversized numbers

`Integer.MAX_VALUE + 1` can overflow when cast; `quantity * unitPrice` can also overflow if an insufficiently wide numeric type is used. Check bounds before computation and use appropriate types. For large integers, also limit the number of input digits to avoid parsing huge numeric strings.

Standard JSON does not represent `NaN` or `Infinity`, though some parsers or extended formats may accept non-finite values. If your stack permits them, reject them explicitly. Never let `NaN` enter comparisons, as many comparisons with `NaN` behave unexpectedly.

### 4.4. Use integers for counts and money in minor units

Quantities, page sizes, byte counts, and retry counts should generally be integers. Money can be represented as integers in minor units:

```json
{
  "currency": "VND",
  "unitPriceMinor": 125000,
  "quantity": 2
}
```

The name `unitPriceMinor` must accompany currency definitions and unit rules. For VND, the minor unit in the application model may be dong; for other currencies, it may be cents or another unit. Never assume all currencies have two decimal places.

### 4.5. Avoid silent coercion or clamping

Do not turn `-1` into `0`, oversized numbers into `maximum`, or high-scale decimals into a default scale without a contract. Silent changes can mislead clients or cause monetary discrepancies. Return validation errors with field paths and stable error codes.

## 5. Bounding arrays

Arrays can create massive fan-out in services: each element may trigger a database query, permission check, message, or provider call. Array bounds must cover element count, per-element size, total size, and processing cost.

### 5.1. Use minItems and maxItems

For every array, define minimum and maximum element counts. Examples:

| Array | Example limit | Rationale |
|---|---|---|
| `order.items` | 1–50 | Control line items and calculations |
| `recipientIds` | 1–100 | Bound notification fan-out |
| `tags` | 0–20 | Prevent unbounded metadata |
| `sort` | Max 3 criteria | Limit query planner and API complexity |
| `filters` | Max 10 criteria | Bound search queries |
| `attachmentIds` | 0–10 | Bound file and permission lookups |

Do not allow an excessively high `maxItems` merely because the database can store many records. For large lists, use pagination, bulk jobs, or streaming protocols with quotas instead of accepting everything in a single request.

### 5.2. Validate every element

`items` may bound the number of elements, yet each item still requires its own schema: required fields, string lengths, numeric ranges, and nested validation. An array of 10 elements can still be dangerous if each element holds deeply nested objects or huge strings.

For ID arrays, validate format and count before querying. Then check permissions for every object within the tenant scope. A syntactically valid ID does not mean the caller may act on that object.

### 5.3. Handling duplicate elements

Decide whether an array allows duplicates. If not, check uniqueness after value normalization. `uniqueItems: true` in JSON Schema compares by JSON semantics; it does not replace business-key uniqueness checks after normalization.

For example, `ABC-1` and `abc-1` may be the same code if the system is case-insensitive. Likewise, phone numbers can be written in multiple ways yet normalize to the same number. Deduplicate on canonical values before counting against quotas or fan-out.

### 5.4. Bulk operations need clear limits and semantics

For bulk create/update/delete, define:

- Maximum number of IDs in a batch.
- Whether partial success or all-or-nothing applies.
- Whether one failing element rolls back the entire batch.
- Whether the response returns per-element results.
- Whether quotas are billed per request or per element.
- Whether batch retries can repeat side effects.

Do not accept tens of thousands of IDs in one request and process them synchronously. Use asynchronous jobs with status tracking, job limits, and separate quotas. Workers must enforce tenant and authorization policies at the point specified in the contract.

### 5.5. Pagination is part of array bounding

List endpoints must cap `pageSize` on the server, even if the client sends a large value. Do not blindly trust `limit` or `size` from the client. Cursors must be bound to the query, tenant, and permission scope; never allow an old cursor to bypass filters. For offset pagination, cap the offset or switch to cursors if large offsets cause expensive queries.

## 6. Bounding objects and nested objects

Objects can contain many properties, nested objects, arrays, or maps. Top-level controls are insufficient if sub-structures lack bounds.

### 6.1. Declare allowed fields

For request objects, explicitly declare `properties` and `required`. If arbitrary metadata expansion is not needed, set `additionalProperties: false` or an equivalent mechanism to reject undeclared fields.

This helps prevent mass assignment. For example, a profile update endpoint only allows `displayName` and `phone`; if a client adds `role`, `tenantId`, `ownerId`, or `isAdmin`, it must be rejected or ignored strictly per contract. For server-managed fields, never bind requests directly to persistence entities.

If dynamic extension fields are needed, place them inside a dedicated object with `maxProperties`, key length limits, value type restrictions, total byte limits, and namespace allowlists. Do not let metadata maps contain arbitrary unbounded objects.

### 6.2. Limit property counts and map sizes

`maxProperties` bounds the number of keys in an object. However, it does not limit the length of each key or value; separate constraints are needed for property names and values. Dynamic maps should limit:

- Maximum number of keys.
- Maximum key length and valid character set.
- Accepted value types.
- Object/value depth.
- Total encoded byte size.
- Number of elements inside array values.

Do not use generic maps for all data simply for convenience. Explicit schemas provide better permission control, validation, migration, and storage safety.

### 6.3. Limit nested object depth

JSON allows nested objects and arrays. Recursive parsers and validators can exhaust stack or CPU when depth grows too large. Set maximum depth per use case, such as 10 levels for filters or 20 levels for tree structures. Actual depth must be checked in the parser or a pre-check step before invoking recursive validators.

Schemas using recursive `$ref` must have explicit depth bounds. Do not assume `maxItems` automatically limits depth or `maxLength` automatically limits node counts.

### 6.4. Bound total node count and total structural size

A JSON payload can have shallow depth yet contain millions of nodes at the same level. Conversely, an object can have few nodes yet huge strings. Combine multiple limits simultaneously:

- Max body bytes.
- Max nesting depth.
- Max object properties.
- Max array items.
- Max string length.
- Max numeric token length.
- Max total nodes/tokens if supported by the parser.

Together, these limits form a structural budget. Do not bound individual dimensions while neglecting total resource consumption.

### 6.5. Validate nested relationships and permissions

Nested objects are more than data structures. For example, an order creation request has `customerId`, `warehouseId`, and `items[].productId`. The server must verify that each ID belongs to the tenant and the caller is authorized to use it in business operations. Do not assume a valid parent object implies all child objects are valid.

For nested patches, clarify replace vs. merge semantics. Never let clients send nested objects to update disallowed fields. Use use-case-specific request DTOs and enforce property-level authorization for every field.

## 7. Whole-request and parser limits

Validation annotations run after the framework has already read and parsed the body. If the body is huge or the JSON is too deep, resources may already be exhausted before Bean Validation starts. Therefore, limits must be enforced across multiple layers.

### 7.1. Body limits at gateway and application

- Configure maximum request body size at the API gateway/reverse proxy.
- Configure matching limits in the application server and framework.
- Apply tailored limits for JSON, upload, and bulk endpoints.
- Reject oversized requests before buffering the entire body when infrastructure supports streaming.
- Limit body read timeouts and upload rates to mitigate slow requests.
- Do not rely solely on `Content-Length`; streaming/chunked requests still require counting actual bytes.

Gateway limits do not replace service limits because internal calls may bypass the gateway. Conversely, service limits do not prevent the gateway from buffering a huge body before forwarding. Configure layers consistently.

### 7.2. JSON parser limits

Parsers should limit nesting depth, string token length, numeric token length, token count, or node count if the library supports them. Parser limits must be configured for the exact library version in use and applied to every parse path, including message queues and internal APIs.

Do not inspect JSON only after parsing into a `Map` or `JsonNode`, as memory for the entire structure has already been allocated by then. Use streaming parsers or parser constraints to fail early when appropriate.

### 7.3. Content-Type and content encoding

Accept only content types supported by the endpoint, such as `application/json` for JSON APIs. Reject unsupported content types and never guess data formats. If gzip or other content encodings are supported, limit both compressed bytes and decompressed bytes to guard against decompression bombs.

For multipart requests, limit total request size, part count, per-file size, per-field size, and header/filename sizes. File uploads must stream, verify magic bytes, enforce allowed file types, and bound downstream extraction/previewing.

### 7.4. Processing time and complexity limits

Even a small payload can trigger a very expensive query. Limit filter count, expression depth, sort conditions, join count, or GraphQL query complexity. Set timeouts for validation, database queries, and downstream calls. Never let clients submit arbitrary regexes or expressions that the service executes directly.

## 8. Example OpenAPI schema with explicit limits

The example below defines an order creation request with bounded strings, integers, arrays, and nested objects. `unitPriceMinor` is an integer in the smallest currency unit defined by the contract, avoiding floating-point arithmetic for money.

```yaml
openapi: 3.1.0
paths:
  /v1/orders:
    post:
      operationId: createOrder
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created
        '400':
          description: Request validation failed
        '413':
          description: Request body too large
components:
  schemas:
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required: [reference, items, shippingAddress]
      properties:
        reference:
          type: string
          minLength: 1
          maxLength: 40
          pattern: '^[A-Z0-9][A-Z0-9_-]{0,39}$'
        items:
          type: array
          minItems: 1
          maxItems: 50
          items:
            $ref: '#/components/schemas/OrderLineRequest'
        shippingAddress:
          $ref: '#/components/schemas/ShippingAddressRequest'
    OrderLineRequest:
      type: object
      additionalProperties: false
      required: [productId, quantity, unitPriceMinor]
      properties:
        productId:
          type: string
          minLength: 1
          maxLength: 64
        quantity:
          type: integer
          minimum: 1
          maximum: 1000
        unitPriceMinor:
          type: integer
          minimum: 0
          maximum: 100000000
    ShippingAddressRequest:
      type: object
      additionalProperties: false
      required: [recipient, line1, countryCode]
      properties:
        recipient:
          type: string
          minLength: 1
          maxLength: 120
        line1:
          type: string
          minLength: 1
          maxLength: 200
        line2:
          type: string
          maxLength: 200
        countryCode:
          type: string
          pattern: '^[A-Z]{2}$'
```

This schema bounds item count and individual fields, but body bytes, parser depth, total node count, and permissions on `productId` must still be enforced. The country code pattern only checks two uppercase letters; if only a subset of countries is supported, use an explicit enum/allowlist. `unitPriceMinor` in the example must match the currency definition, and client-supplied prices must not be trusted if prices should come from the server catalog.

`additionalProperties: false` applies to the declared objects. If a schema uses composition like `allOf`, `oneOf`, or `$ref`, verify closed-object semantics under JSON Schema 2020-12/OpenAPI 3.1 and your actual validator; test runtime behavior to ensure out-of-schema fields do not slip through.

## 9. Java/Spring Bean Validation example

Bean Validation places constraints directly on request DTOs. Use dedicated request DTOs and never bind JSON directly to JPA entities.

```java
public record CreateOrderRequest(
        @NotBlank
        @Size(max = 40)
        @Pattern(regexp = "^[A-Z0-9][A-Z0-9_-]{0,39}$")
        String reference,

        @NotEmpty
        @Size(max = 50)
        List<@NotNull @Valid OrderLineRequest> items,

        @NotNull
        @Valid
        ShippingAddressRequest shippingAddress
) {}

public record OrderLineRequest(
        @NotBlank
        @Size(max = 64)
        String productId,

        @NotNull
        @Min(1)
        @Max(1000)
        Integer quantity,

        @NotNull
        @Min(0)
        @Max(100000000)
        Long unitPriceMinor
) {}

public record ShippingAddressRequest(
        @NotBlank
        @Size(max = 120)
        String recipient,

        @NotBlank
        @Size(max = 200)
        String line1,

        @Size(max = 200)
        String line2,

        @NotBlank
        @Pattern(regexp = "^[A-Z]{2}$")
        String countryCode
) {}
```

Controller triggering validation:

```java
@RestController
@RequestMapping("/v1/orders")
public class OrderController {
    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal CurrentPrincipal principal) {
        OrderResponse response = orders.create(request, principal);
        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
```

`@AuthenticationPrincipal` retrieves the principal from the authenticated security context; `CurrentPrincipal` is an application-specific principal type. Imports and Spring Security configuration are omitted for brevity. If the application uses a custom argument resolver, obtain the principal from that resolver and never accept tenant/user identity from the request body.

These annotations have distinct meanings:

- `@NotNull` rejects `null`; for wrapper types like `Integer`, use it when the field is required.
- `@NotBlank` rejects `null`, empty strings, and whitespace-only strings.
- `@Size` bounds `CharSequence` length, collection element count, array length, or map entry count; `null` remains valid, so pair with `@NotNull` when required.
- `@Pattern` checks strings against a regex; `null` remains valid, so pair with `@NotBlank` or `@NotNull` when required. It does not replace length limits or business verification.
- `@Min`/`@Max` check integer bounds; for decimals, use `@DecimalMin`/`@DecimalMax` and optionally `@Digits`.
- `@Valid` triggers validation for nested objects and annotated collection elements; it does not make fields required on its own, so add `@NotNull` or `@NotEmpty` as appropriate.

`@Size(max = 50)` on `items` limits element count, not total JSON bytes or nested object size. `@Size` on Java `String` typically relies on `CharSequence.length()` (UTF-16 code units); check and align this with OpenAPI/database length semantics if the system accepts Unicode.

### 9.1. Custom validation for limits without built-in annotations

Some requirements need custom validators, such as UTF-8 byte limits, total node count, total map size, or cross-field relationships. Keep custom validators simple, bound their inputs, and avoid unbounded regexes or recursion.

Example UTF-8 byte check:

```java
public final class Utf8Length {
    private Utf8Length() {}

    public static boolean isWithin(String value, int maxBytes) {
        if (value == null) {
            return true;
        }
        return value.getBytes(StandardCharsets.UTF_8).length <= maxBytes;
    }
}
```

This helper illustrates semantics; for very large strings, allocating a new byte array adds memory overhead. On hot paths, count bytes via streaming or enforce limits before copying/encoding. Custom constraints must be tested for `null`, Unicode, boundaries, and large inputs.

### 9.2. Cross-field validation

A request can have constraints spanning fields: `startDate` must precede `endDate`, `minPrice` must not exceed `maxPrice`, or `currency` must match monetary units. Use intentional class-level constraints or service validation and attach errors to the relevant fields. Do not duplicate divergent business logic across multiple controllers.

## 10. Validation order in the request pipeline

Validation order affects resource consumption and data leakage. A general pipeline:

```mermaid
flowchart TD
    A[Receive request] --> B[Check method, Content-Type, and headers]
    B --> C[Enforce body bytes / upload size limits]
    C --> D[Parser constraints: depth, tokens, strings, numbers]
    D --> E[Schema validation: types, lengths, ranges, counts]
    E --> F[Canonicalization per semantics]
    F --> G[Business validation and authorization]
    G --> H[Quota, cost, and concurrency checks]
    H --> I[Execute business logic]
    I --> J[Response DTO and output encoding]
```

Exact ordering can vary by system. Some canonicalization must happen before uniqueness checks; some authorization checks must occur before querying details to prevent data leakage. The principle is to enforce cheap limits early before expensive steps, while ensuring validation never leaks information about objects the caller is not permitted to view.

### 10.1. Multi-layer validation

- **Gateway/reverse proxy:** bounds on body size, headers, timeouts, uploads, and coarse rate limits.
- **Parser/framework:** limits on depth, tokens, and string/number sizes before building object graphs.
- **DTO/schema:** checks on types, fields, lengths, ranges, element counts, and unknown properties.
- **Service/domain:** checks on business rules, data relationships, tenant, and authorization.
- **Database:** constraints such as `NOT NULL`, `CHECK`, `UNIQUE`, and foreign keys to protect data integrity.

Do not treat frontend validation as a security control. Clients can be modified or bypassed; the server must re-enforce all critical conditions.

### 10.2. Do not turn validation into a generic sanitizer

Validation determines whether data conforms to the contract. Sanitization/encoding prepares data for a specific usage context, such as HTML output, SQL parameters, or shell arguments. There is no single "sanitize everything" function safe for every context.

For database queries, use prepared statements/ORM parameter binding. For HTML, apply context-aware output encoding or safe template engines. For server-fetched URLs, apply allowlists and SSRF controls. For logs, apply redaction and length limits. A string passing `@Size` can still carry XSS or SQL injection payloads if used unsafely.

## 11. Standardizing validation errors

Errors should help clients fix requests without revealing implementation details, sensitive data, or full payloads. A structure you can use:

```json
{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Request validation failed",
  "status": 400,
  "code": "VALIDATION_ERROR",
  "errors": [
    {
      "field": "items[0].quantity",
      "code": "OUT_OF_RANGE",
      "message": "Value must be within the allowed range"
    },
    {
      "field": "items",
      "code": "TOO_MANY_ITEMS",
      "message": "List exceeds the maximum number of elements"
    }
  ]
}
```

Rules:

- Use stable error codes so clients do not have to parse free-form messages.
- Return the field path and publishable limits.
- Do not echo full input values, tokens, passwords, or personal data.
- Do not return stack traces, class names, SQL, file paths, or internal exception details.
- Cap the number of errors in the response; a request with thousands of invalid fields must not generate a huge error response.
- Do not differentiate errors in ways that reveal the existence of users, tenants, or objects if policy requires hiding them.

`400` is typically suitable for invalid request schemas; `413` is suitable when the body exceeds transport limits. Status code choices must remain consistent across the API contract.

## 12. Testing limits and boundary cases

Do not test only one valid value and one oversized value. For every limit, test just below the bound, on the bound, and just above the bound. For strings and Unicode, test length measurement rules; for arrays/objects, test overall structure as well.

### 12.1. Test matrix by data type

| Type | Cases to test | Expected result |
|---|---|---|
| String | `null`, empty, whitespace-only, `min-1`, `min`, `max`, `max+1` | Matches required/optional and boundary semantics |
| String | Precomposed/combining Unicode, emoji, control characters | Consistent length/normalization, no encoding errors |
| String | Valid pattern, invalid pattern, regex stress input | Fast rejection, no CPU spike |
| Number | `min-1`, `min`, `max`, `max+1` | Rejected/accepted right at boundaries |
| Number | Negatives, large exponents, oversized tokens, excess decimal scale | No overflow, no silent rounding |
| Array | Empty, `min-1`, `min`, `max`, `max+1` | Exact element count bounds enforced |
| Array | `null` elements, invalid item schema, duplicates after normalization | Rejected or handled per contract |
| Object | Missing required fields, unknown fields, too many properties | Rejected per schema |
| Nested | Max depth, `max+1` depth, many nodes at the same level | Parser/validator rejects within resource limits |
| Request | Body at exact max bytes and above max bytes | Accepted at bound; returns `413` when exceeded |
| Encoding | Small gzip expanding to huge output | Decompressed size limit enforced |

### 12.2. Property-based testing and fuzzing

Property-based testing generates numerous values across domains and around boundaries to catch bugs manual examples miss. Fuzzing parsers/schemas helps uncover crashes, stack overflows, or discrepancies across validators. Bound test runtime and input size so the test suite itself does not exhaust resources.

For every validator, define the invariant: if a request exceeds max string length, max array items, or max nesting depth, it must be rejected before the service triggers any side effects. Use spies/mocks on services/providers to verify no downstream calls occur when validation fails.

### 12.3. Checking consistency between contract and runtime

Write contract tests comparing the OpenAPI schema with actual error/success responses. Check for common discrepancies:

- OpenAPI allows `null` while the DTO does not handle it, or vice versa.
- Schema `maxLength` differs from `@Size` due to Unicode semantics.
- `format` is declared, yet the runtime validator does not enforce it.
- `additionalProperties: false` is in the schema, yet Jackson silently ignores unknown fields.
- API gateway and application have mismatched body limits.
- Database columns are shorter than API limits, causing errors only during inserts.

Keep limits aligned across gateway, parser, DTO, and database. If one layer requires a lower threshold for infrastructure reasons, document and test consistent behavior.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only data types | Strings/arrays/numbers can still be huge | Add length, range, count, depth, and body limits |
| Using one `maxLength` for all fields | Too loose or blocks valid data | Set thresholds per use case and storage |
| Validating only after parsing | Parser has already consumed memory/CPU | Bound body and parser before DTO validation |
| Bounding only the outer array | Nested arrays remain massive | Validate recursively and bound total structure |
| Not bounding digit count | Parsing/computing spikes CPU or overflows | Bound max numeric token, range, precision, and scale |
| Complex regexes | ReDoS | Simple patterns, length limits, and stress tests |
| Assuming `format` is automatically enforced | Runtime may treat it only as annotation | Explicit validators and real tests |
| Binding requests to entities | Mass assignment and internal field updates | Field-allowlisted DTOs and explicit mapping |
| Silently truncating or clamping values | Data corruption and signature mismatches | Reject per contract; do not modify silently |
| Trusting frontend validation | Clients can bypass checks | Server-side validation on all entry paths |
| Ignoring unknown properties | Clients send unexpected fields | Reject or handle per published policy |
| Returning all errors and inputs | Data leakage, oversized responses | Bound error counts and avoid echoing sensitive values |

## 14. Pre-release review checklist

- [ ] Every field has defined type, required/optional status, and value domain.
- [ ] Strings have min/max lengths, byte limits where needed, normalization, and character policies.
- [ ] Regexes are simple, input-length-bounded before running, and stress-tested.
- [ ] Numbers have min/max, precision/scale, units, and appropriate storage types.
- [ ] Counts use integers; money avoids binary floating-point for exact calculations.
- [ ] Arrays have min/max items, per-element validation, and uniqueness semantics.
- [ ] Bulk operations have clear limits, quotas, and all-or-nothing/partial semantics.
- [ ] Objects declare field allowlists and unknown-property policies.
- [ ] Nested objects bound depth, property count, node count, and total bytes.
- [ ] Request bodies, multipart uploads, compressed/decompressed sizes, and parsers have early limits.
- [ ] Gateway and application enforce compatible limits.
- [ ] Request DTOs are separated from persistence entities, with `@Valid` and appropriate constraints.
- [ ] Business validation and authorization run on the server before side effects.
- [ ] Database constraints protect data integrity.
- [ ] Error responses are consistent and never echo secrets or sensitive payloads.
- [ ] Tests cover below-bound, at-bound, over-bound, Unicode, nested, concurrency, and fuzz inputs.
- [ ] Validation failures never call providers, enqueue jobs, or write business data.

## Conclusion

Bounding strings, numbers, arrays, and nested objects turns the API contract into a guard rail controlling both data and resources. Define thresholds per business logic, publish them clearly in the schema, enforce them in parsers and server-side DTOs, and re-check them in services and databases. Combining per-field limits with body, depth, and total structure budgets prevents resource-exhaustion payloads; boundary and contract testing ensures every processing layer enforces the same rules.
