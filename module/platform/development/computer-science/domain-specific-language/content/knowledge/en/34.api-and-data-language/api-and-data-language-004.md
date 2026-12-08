# Input Constraints

In a system whose APIs and data are described using a Domain-Specific Language (DSL), **input constraints** are the conditions specifying which data is allowed to enter the system, what structure and types that data must have, within what bounds it must lie, and which business rules it must satisfy. Constraints allow the system to reject invalid data right at the appropriate boundary, protect model consistency, and make API behavior predictable.

An API can receive data from a JSON body, query parameters, path parameters, headers, forms, file uploads, or messages from another system. Regardless of the source, data must be checked before use. For example, a `quantity` field might be required to be a positive integer, `email` must match the email format, `startDate` must not be after `endDate`, and `customerId` must reference an existing customer that the caller has permission to use.

Input constraints are more than type checking. A strong contract combines structure, requiredness, value ranges, formats, relationships across fields, domain rules, resource limits, and access permissions. An API and data DSL should express these conditions clearly so they can be checked statically, generate schemas or validation code, and be applied consistently across multiple data ingress points.

## 1. Why Are Input Constraints Needed?

Input data typically originates from clients, users, integrated systems, or external files. Such data cannot be assumed to always be correct. An invalid request can cause:

- Runtime errors from type casting or accessing non-existent fields.
- Missing or malformed data stored in the database.
- Violations of business invariants.
- Incorrect calculations caused by out-of-range values.
- Injection attacks or resource-limit exhaustion.
- Difficult troubleshooting because errors surface only in a deep processing step.
- Behavioral divergence across APIs, batch imports, and message consumers.

Example of an order-creation API:

~~~json
{
  "customerId": "C-1024",
  "items": [
    { "productId": "P-88", "quantity": 2 }
  ],
  "deliveryDate": "2027-01-10"
}
~~~

Input conditions may include:

- `customerId` is a non-empty string referencing a valid customer.
- `items` must contain at least one element.
- Each `productId` must exist and be eligible for sale.
- `quantity` is an integer greater than 0, not exceeding the purchase limit.
- `deliveryDate` must be a valid date within a deliverable window.
- The caller is authorized to place orders for the specified customer.

Without a contract, each service may validate differently. A DSL can centralize constraints to generate consistent API schemas, validators, form metadata, documentation, and test cases.

## 2. Input Constraints as Part of the API Contract

An API contract describes how clients interact with the server: endpoints, methods, sent data, returned data, errors, authentication, and semantics. Input constraints are the part that defines the valid data domain of a request.

An input contract typically describes:

| Component | Question to answer |
|---|---|
| Shape | Is the request an object, array, scalar, or file? |
| Requiredness | Must the field appear? |
| Type | What type does the value belong to? |
| Nullability | Is `null` accepted? |
| Cardinality | What are the minimum/maximum elements in a collection? |
| Range | Within what bounds must numbers or dates fall? |
| Format | What format must a string conform to? |
| Enumeration | From which set is the value selected? |
| Relationship | What relationships hold between fields? |
| Domain rule | Is the value valid within the business domain? |
| Access | Does the caller have permission to use that value? |
| Resource limit | Are size, depth, or counts bounded? |

Illustrative DSL declaration example:

~~~text
api POST "/orders" {
    input CreateOrder {
        customerId: CustomerId required
        items: List<OrderItem> minItems 1 maxItems 100
        deliveryDate: LocalDate optional
    }

    constraints {
        items mustNotBeEmpty
        deliveryDate mustBeAfter(today())
    }
}
~~~

The syntax is illustrative only. An actual DSL may use annotations, constraint blocks, or schema declarations. What matters is that the contract can be read and verified without inferring it from the implementation.

## 3. Constraint Layers

Constraints can be divided into layers to determine the right place to check each one:

1. **Structural constraints:** object, field, and collection structure.
2. **Type constraints:** data types and convertibility.
3. **Presence constraints:** required, optional, nullable, and default.
4. **Value constraints:** `min`, `max`, length, pattern, enum, and range.
5. **Cross-field constraints:** relationships among multiple fields in the same request.
6. **Domain constraints:** business rules depending on the model or system state.
7. **Authorization constraints:** whether the caller has permission to act on the referenced data.
8. **Resource constraints:** limits on size, depth, count, and processing time.

These layers are typically enforced at different tiers. Parsers or deserializers handle structure and types; validators check values; domain services check business invariants; the authorization layer checks permissions; the API gateway or transport layer bounds request sizes.

Do not collapse all errors into a generic message like "Invalid request." The system must identify which condition failed and return an error specific enough for the client to fix.

## 4. Data Type Constraints

A type constraint specifies what type a value must belong to. Examples:

- `String`: sequence of characters.
- `Integer`: whole number.
- `Decimal`: exact decimal per precision/scale.
- `Boolean`: `true` or `false`.
- `LocalDate`: date without timezone.
- `Instant`: absolute point in time.
- `UUID`: identifier per UUID standard.
- `Enum`: a value from a set of choices.
- `Object`: structure with defined fields.
- `List<T>`: list of elements of type `T`.
- `Map<K,V>`: mapping from keys `K` to values `V`.

Example:

~~~text
input RegisterUser {
    username: String
    age: Integer
    active: Boolean
    joinedAt: Instant
    role: UserRole
}
~~~

The DSL type checker can verify that the declaration is valid, and the generator can produce the corresponding validator. When receiving JSON, the deserializer must define how JSON tokens convert to model types.

Do not treat all JSON numbers as the same type. The values `1`, `1.0`, and `"1"` can have different semantics. The contract must state whether numeric strings or automatic conversions are accepted.

## 5. Required, Optional, and Nullable

These three concepts must be distinguished:

- **Required:** the field must appear in the request.
- **Optional:** the field may be omitted.
- **Nullable:** the field may appear with a `null` value.

A field can be optional yet non-nullable: the client can omit the field, but if sent, must supply a valid value. A required and nullable field must appear, though its value may be `null`.

Illustrative table:

| Declaration | Field omitted | Field has value `null` | Field has valid value |
|---|---|---|---|
| required, non-null | Error | Error | Accepted |
| optional, non-null | Accepted | Error | Accepted |
| required, nullable | Error | Accepted | Accepted |
| optional, nullable | Accepted | Accepted | Accepted |

DSL example:

~~~text
input ProfileUpdate {
    displayName: String required
    nickname: String optional
    middleName: String nullable
    bio: String optional nullable
}
~~~

The illustrative syntax should be read according to the DSL's rules. Some languages use a question mark for optional or `T?` for nullable. Avoid using a single notation for both meanings if doing so leaves clients unsure whether to omit the field or send `null`.

## 6. Default Values

A default value is applied when a field is not supplied according to a defined rule. Example:

~~~text
input SearchRequest {
    page: Integer default 1
    pageSize: Integer default 20
    sortDirection: SortDirection default ASC
}
~~~

When `page` is absent, the system uses `1`. However, it must be specified whether the default applies when the client sends `null`. Typically, missing and explicit `null` are two distinct states.

Defaults should:

- Have a type compatible with the field.
- Be published in the schema or documentation if clients need to know them.
- Be deterministic.
- Be applied at a single consistent layer.
- Be recorded into the normalized request if they affect results.
- Be versioned if changing a default alters API semantics.

Avoid defaults that depend on current time or global state without explicit injection. For example, a default `createdAt = now()` should be applied at the service/domain layer with a controlled clock if replayability is needed.

## 7. Numeric Range Constraints

Numbers typically require limits to prevent nonsensical data or calculation errors.

Common constraints:

- `min`: minimum value.
- `max`: maximum value.
- `exclusiveMin` and `exclusiveMax`: bounds excluding the endpoints.
- `multipleOf`: value must be a multiple of a given number.
- `precision`: total number of digits.
- `scale`: number of digits after the decimal point.
- `positive`, `nonNegative`, `negative`.
- `finite`: rejects `NaN` or infinity if the runtime type can represent them.

Example:

~~~text
input ProductPrice {
    amount: Decimal min 0.01 max 1000000000
    quantity: Integer min 1 max 500
    discountRate: Decimal min 0 max 1
}
~~~

For monetary amounts, `Decimal` is usually more suitable than floating-point. If two decimal places are required, `scale 2` or `multipleOf 0.01` can be specified. It must be decided whether values with more decimal places are rejected, rounded, or normalized. Silent rounding can make the total differ from what the client submitted.

Numeric constraints need explicit units. `100` could be currency units, percent, seconds, or bytes. A domain type such as `Money<VND>`, `Percentage`, or `Duration` reduces unit confusion.

## 8. String Constraints

Strings commonly have the following conditions:

- `minLength` and `maxLength`.
- `pattern` or regular expression.
- `format` such as email, URI, UUID, or postal code.
- `allowedValues` or enum.
- Not empty or whitespace-only.
- Unicode or whitespace normalization.
- Prefix/suffix or character rules.
- Case-sensitivity policy.

Example:

~~~text
input CreateAccount {
    username: String minLength 3 maxLength 32
        pattern "^[a-zA-Z0-9_]+$"

    email: String format email
    countryCode: String pattern "^[A-Z]{2}$"
}
~~~

`minLength` must specify whether it counts bytes, Unicode code points, UTF-16 code units, or grapheme clusters. One visible user character may consist of multiple code points. Counting UTF-8 bytes is not the same as counting displayed characters.

Regexes also need complexity limits or safe engines to prevent expressions that cause excessive backtracking. Do not use a simple regex as a substitute for a parser of a complex sub-language.

## 9. Formats and Specialized Validation

Format constraints check whether a string properly represents a known format. Examples:

- Email.
- URI/URL.
- UUID.
- Date and date-time.
- Phone number.
- IP address.
- Locale.
- Currency code.
- Country code.
- Business-specific identifiers.

Format validation does not necessarily confirm that a value is real or usable. A string may be structurally valid as an email while the mailbox does not exist. A URL may be syntactically valid yet unreachable.

Distinguish:
- **Syntactic format:** valid string shape.
- **Existence check:** whether the resource or identifier exists.
- **Reachability check:** whether the service is reachable.
- **Business eligibility:** whether the value is allowed for use in the business process.

External checks are often slow and volatile, so they should not all be embedded inside synchronous structural validators.

## 10. Enums and Allowed Value Sets

An enum restricts a field to a known set of values:

~~~text
enum OrderStatus {
    DRAFT
    SUBMITTED
    APPROVED
    REJECTED
}

input UpdateOrder {
    status: OrderStatus
}
~~~

Enums catch typos and enable IDE completion. However, when an API adds a new enum value, older clients may fail to handle it. It must be decided whether clients are required to ignore unknown values, preserve raw strings, or upgrade versions.

For value sets that change frequently, reference data can be used instead of a closed enum. For example, a list of product categories managed in a database. Validation must then verify that the code exists and is active at processing time.

## 11. Collection Constraints

Lists or arrays need cardinality and content constraints:

- `minItems`, `maxItems`.
- `uniqueItems`.
- Type of each element.
- Nested constraints.
- Limits on null elements.
- Whether order is meaningful.
- Whether empty collections are allowed.

Example:

~~~text
input BulkUpdate {
    productIds: List<UUID> minItems 1 maxItems 500 uniqueItems
    tags: List<String> maxItems 20
}
~~~

If a collection requires uniqueness, element equality must be defined. For objects, uniqueness might be based on the whole object or on a key such as `id`. Do not assume two objects with the same ID are duplicates unless the contract states so.

Collection constraints should be checked before batch processing to avoid executing part of a batch only to discover the last element is invalid. For very large batches, streaming validation and batch-level error reporting may be necessary.

## 12. Nested Object Constraints

Requests often contain nested objects. Each child object has its own schema and constraints.

~~~text
input CreateOrder {
    customer: CustomerReference required
    shippingAddress: Address required
    billingAddress: Address optional
    items: List<OrderItem> minItems 1
}

input Address {
    line1: String required maxLength 200
    city: String required maxLength 100
    postalCode: String optional maxLength 20
    country: CountryCode required
}

input OrderItem {
    productId: UUID required
    quantity: Integer min 1 max 500
}
~~~

Validators must traverse nested structures and produce accurate error paths, such as `items[2].quantity`. If a child object can be `null`, specify whether nested validation runs.

A reusable schema like `Address` lets multiple APIs share rules. However, do not force all contexts onto the same input model if business requirements differ. A shipping address may require a phone number while a billing address does not.

## 13. Cross-Field Constraints

Some conditions can only be verified by examining multiple fields together.

Examples:

- `startDate` must be before `endDate`.
- `password` and `confirmPassword` must match.
- If `paymentMethod = CARD`, `cardToken` must be present.
- If `deliveryType = PICKUP`, `deliveryAddress` must not be sent.
- `minPrice` must not exceed `maxPrice`.
- Only one of `email` or `phone` may be sent.

A DSL can express this:

~~~text
input BookingRequest {
    startDate: LocalDate required
    endDate: LocalDate required
    paymentMethod: PaymentMethod required
    cardToken: String optional
    pickupPointId: UUID optional
}

constraints {
    startDate mustBeBefore endDate

    when paymentMethod == CARD {
        cardToken mustBePresent
    }

    when paymentMethod == CASH_ON_PICKUP {
        pickupPointId mustBePresent
    }
}
~~~

Cross-field constraints should be attached to the input object or a named validator rather than scattered across controllers. Errors should point to the relevant field or group of fields.

## 14. Dependencies and One-Of Conditions

Some requests have mutually exclusive or interdependent groups of fields.

Common patterns:

- **Required together:** if A is present, B must also be present.
- **One-of:** exactly one of A, B, or C must be provided.
- **At-least-one:** at least one field must be provided.
- **Mutually exclusive:** two fields must not be provided simultaneously.
- **Conditional required:** a field is required when another condition holds.
- **Dependent schema:** object structure varies by discriminator.

Example:

~~~text
input ContactRequest {
    email: String optional format email
    phone: String optional format phone
}

constraints {
    exactlyOneOf(email, phone)
}
~~~

For polymorphic payloads, a discriminator can be used:

~~~text
input PaymentMethod {
    kind: PaymentKind

    variants {
        CARD -> CardPayment
        BANK_TRANSFER -> BankTransferPayment
        CASH -> CashPayment
    }
}
~~~

When `kind = CARD`, the validator applies the `CardPayment` schema. This approach is safer than an object with dozens of optional fields where it is unclear which fields apply in each case.

## 15. Reference and Existence Constraints

A field may have the right type yet reference a non-existent resource.

For example, `customerId` is a valid UUID, but no corresponding customer exists. This is a reference constraint or existence constraint.

We can distinguish:

- **Format:** the ID has a valid shape.
- **Existence:** the record exists.
- **State:** the record is in an allowed state.
- **Relationship:** the resource belongs to the right parent or tenant.
- **Authorization:** the caller has permission to access the resource.

Example:

~~~text
input CreateInvoice {
    customerId: UUID required
    orderId: UUID required
}

domainConstraints {
    customerId references Customer where status == ACTIVE
    orderId belongsTo customerId
}
~~~

These checks usually require querying data and must be performed in the service/domain layer. If existence is checked at the API layer before writing to the database, data could change between those two points in time. Database foreign keys or transactional constraints remain necessary to protect integrity.

## 16. Domain Constraints

Domain constraints express business invariants or rules that data must satisfy.

Examples:
- Order quantity does not exceed allocatable inventory.
- Contract start date is not after end date.
- Locked accounts cannot transact.
- Available credit limit suffices for the new transaction.
- A coupon code applies only to eligible products.
- Sum of allocation lines must equal the requested total.

These conditions may depend on the current system state, not only the request body. Therefore, pure DTO validators cannot replace domain services.

One way to organize this:

1. Validate shape and types.
2. Validate independent values.
3. Load necessary aggregates/domain state.
4. Check business invariants inside an appropriate transaction.
5. Execute the command if all conditions still hold.

Do not invoke domain rules before authenticating and authorizing access to the resources to be read.

## 17. Database Constraints and Integrity

API validation helps return friendly errors, but the database still needs to protect data because there can be multiple write paths: APIs, batches, migrations, admin tools, or message consumers.

Database constraints typically include:

- `NOT NULL`.
- `CHECK`.
- `UNIQUE`.
- `PRIMARY KEY`.
- `FOREIGN KEY`.
- Database-specific exclusion or custom constraints.

SQL example:

~~~sql
CREATE TABLE order_item (
    id UUID PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(18, 2) NOT NULL CHECK (unit_price >= 0),
    order_id UUID NOT NULL REFERENCES orders(id)
);
~~~

API validation and database constraints serve different purposes:
- API validation catches errors early and explains them to clients.
- Domain validation checks business rules.
- Database constraints protect stored state against race conditions and other write paths.

Do not rely solely on API validation for uniqueness. Two concurrent requests could both pass a "does not exist yet" check and both insert. A database unique constraint is the final line of defense; constraint errors should be translated into meaningful responses.

## 18. Data Normalization

Normalization converts data into a canonical form before comparison, storage, or processing. Examples:

- Trim leading/trailing whitespace.
- Normalize Unicode.
- Normalize country codes to uppercase.
- Normalize emails per policy.
- Normalize phone numbers to E.164.
- Normalize timezones or timestamps.
- Map enum aliases to canonical values.

Distinguish normalization from validation. Validation determines whether data is valid; normalization converts a valid representation into a standard form.

Example:

~~~text
raw username: "  Linh_Nguyen  "
normalized:   "Linh_Nguyen"
~~~

Not every field should be automatically lowercased or trimmed. Passwords may treat whitespace as significant; business identifiers may be case-sensitive. If normalization alters user-submitted data, publish the semantics and consider returning the normalized value in the response.

A typical pipeline is:

~~~mermaid
flowchart TD
    A[Raw request] --> B[Decode and parse]
    B --> C[Structural and type validation]
    C --> D[Normalize permitted fields]
    D --> E[Value and cross-field validation]
    E --> F[Domain and authorization checks]
    F --> G[Execute command]
~~~

The exact order depends on the contract. For instance, length checks may need to run after normalization if limits apply to the normalized value.

## 19. Coercion and Type Conversion

Coercion is automatically converting a value from one type to another, such as converting the string `"42"` to integer `42` or a date string to `LocalDate`.

Coercion is convenient for clients, but can introduce ambiguity:
- Could `"01"` be the number `1` or a code with a leading zero?
- Does converting `1.9` to an integer truncate or reject?
- Is `"true"` case-sensitive?
- Is an empty string treated as `null`?
- Which timezone interprets a timestamp without a timezone?

A good API contract picks an explicit policy:
- Strict: reject incorrect types.
- Controlled coercion: allow only published, safe conversions.
- Lenient: accept multiple forms and normalize, while avoiding ambiguity.

For IDs, postal codes, account numbers, or product codes, keep them as strings rather than converting to numbers, because leading zeros may be meaningful.

## 20. Processing Order and Validation Pipelines

Validation can be organized into a pipeline:

1. Check transport: method, content type, request size.
2. Parse payload: JSON/XML/form or binary envelope.
3. Check schema and structure.
4. Convert types per policy.
5. Apply defaults and normalization.
6. Check value constraints.
7. Check cross-field constraints.
8. Authenticate identity and check access permissions.
9. Check domain constraints inside a transaction.
10. Execute command and persist data.

Not every system follows this exact sequence. Authentication often needs to occur before reading sensitive resources; authorization may depend on parsed data. The key is that the pipeline must have a deterministic order, avoiding domain lookups on payloads whose size and structure have not been checked.

Processing can stop at the first error to save resources, or collect multiple independent errors in one pass. For form validation, returning multiple errors is usually helpful. For very large data or sensitive operations, fail-fast may be more appropriate.

## 21. Fail-Fast and Collect-All Validation

Two common strategies:

- **Fail-fast:** stop immediately upon encountering the first error.
- **Collect-all:** continue checking independent fields and return multiple errors.

Collect-all example:

~~~json
{
  "errors": [
    {
      "path": "email",
      "code": "FORMAT_EMAIL",
      "message": "Email address is invalid"
    },
    {
      "path": "age",
      "code": "MIN_VALUE",
      "message": "Age must be at least 18"
    }
  ]
}
~~~

Collect-all lets users fix multiple fields at once. However, do not run every validator regardless of state. If parsing a field fails, validators depending on the parsed value may not be safe to execute.

Validators can be split into independent and dependent groups. Only run cross-field validators once the required fields have valid values.

## 22. Error Model for Input Constraints

Validation errors should have a stable structure, not just a free-form string.

An error item may include:

- `path`: path to the field.
- `code`: stable error code.
- `message`: human-readable message.
- `rejectedValue`: rejected value if safe to display.
- `constraint`: name or kind of constraint.
- `expected`: expected condition.
- `source`: body, query, path, header, or file.
- `correlationId`: request tracing ID.

Response example:

~~~json
{
  "type": "https://api.example.com/problems/validation",
  "title": "Request validation failed",
  "status": 400,
  "detail": "One or more input constraints were violated.",
  "errors": [
    {
      "path": "items[1].quantity",
      "code": "MIN_VALUE",
      "message": "Quantity must be at least 1",
      "constraint": "min",
      "expected": 1
    },
    {
      "path": "deliveryDate",
      "code": "DATE_RANGE",
      "message": "Delivery date must be in the future"
    }
  ]
}
~~~

Error codes should be more stable than messages because messages may be localized or revised. Clients can use codes to highlight fields while users read messages.

Do not return stack traces, SQL errors, table names, or internal details. Also avoid echoing passwords, tokens, or sensitive data in `rejectedValue`.

## 23. HTTP Statuses and Validation Errors

APIs typically use:
- `400 Bad Request` for requests that cannot be parsed or fail to meet the contract.
- `422 Unprocessable Content` for payloads that are syntactically valid but violate content rules, if the API adopts these semantics.
- `401 Unauthorized` when unauthenticated.
- `403 Forbidden` when lacking permission.
- `404 Not Found` when a referenced resource does not exist or the API wishes to conceal its existence.
- `409 Conflict` when the request conflicts with current state.
- `413 Content Too Large` when the request exceeds size limits.
- `415 Unsupported Media Type` when the content type is unsupported.

What matters is picking a consistent convention and documenting it. Do not use `400` for every business error, because clients need to distinguish malformed requests from state conflicts or missing permissions.

## 24. Constraints on Body, Path, Query, and Headers

Each request source has its own characteristics.

### 24.1. Path parameters

Paths typically hold identifiers or segments:

~~~text
GET /customers/{customerId}
~~~

`customerId` needs a valid format. Afterward, the service checks existence and access permissions.

### 24.2. Query parameters

Queries typically hold filters, pagination, and sorting:

~~~text
GET /orders?page=1&pageSize=50&status=PAID
~~~

Bound `page >= 1`, keep `pageSize` within allowed limits, restrict sort fields to an allowlist, and validate filter enums. Never concatenate sort fields directly into SQL.

### 24.3. Headers

Headers can hold locale, idempotency keys, versions, or conditional request tokens. Validate formats and sizes, while distinguishing proxy-managed headers from client-controlled headers.

### 24.4. Body

Bodies typically hold complex objects or collections. Require schema validation, nesting caps, size limits, element limits, and cross-field rules.

A DSL can declare constraints per source to avoid confusing fields with identical names but different semantics.

## 25. Create, Replace, and Partial Update

Input constraints can differ by operation type.

- **Create:** required fields must be present to construct a valid object.
- **Replace (PUT):** typically describes the complete new state; omitted fields may be treated as cleared or defaulted per contract.
- **Partial update (PATCH):** only sent fields change; omitted fields generally remain unchanged.
- **Command/action:** payload describes an action, not necessarily an object snapshot.

Example:

~~~text
input CreateUser {
    name: String required
    email: String required format email
}

input PatchUser {
    name: String optional
    email: String optional nullable format email
}
~~~

In `PATCH`, distinguish:
- Omitting `email`: keep existing.
- Sending `email: null`: clear email if allowed.
- Sending `email: ""` (empty string): empty string, which may be rejected.

Do not reuse a Create schema as-is for PATCH simply by making every field optional without defining `null` and default semantics.

## 26. File Upload and Binary Input Constraints

File uploads require dedicated limits:

- Maximum size.
- Number of files.
- Allowed extensions.
- Declared MIME type.
- Actual content or magic bytes.
- File name and path characters.
- Extraction limits.
- Virus/malware scanning per environment.
- Storage quota and retention.

Do not trust client-supplied `Content-Type` or file extensions. The server should inspect actual content when appropriate.

For archives, defend against zip bombs and path traversal. When extracting, output paths must stay within the allocated storage area. For large files, streaming validation avoids holding the entire file in memory.

## 27. Size and Resource Constraints

A request can be schema-valid yet still consume excessive resources. Examples include arrays with millions of items, huge strings, or objects nested thousands of levels deep.

Limits should include:

- Maximum request body size.
- Maximum string length.
- Maximum collection size.
- Maximum nesting depth.
- Maximum number of object properties.
- Maximum file upload size.
- Maximum batch size.
- Maximum validation time.
- Rate limits per caller or tenant.
- Maximum number of external lookups per request.

Limits must be enforced early at transport/parser layers to avoid parsing an oversized payload completely before rejecting it. API gateways, web servers, and application validators can apply complementary layers of limits.

## 28. Security Constraints and Injection Prevention

Input validation is part of security, but not the only mechanism. A string matching a pattern can still carry dangerous content if passed unsafely into SQL, shell commands, HTML, or templates.

Principles:

- Use parameterized queries for SQL.
- Never concatenate input strings into shell commands.
- Escape output according to HTML/JavaScript/URL context.
- Validate allowlists for enums and identifiers.
- Restrict paths and file access.
- Check authorization on resource references.
- Bound payloads and nested structures.
- Do not log secrets or tokens.
- Do not trust client-declared tenant/role values.
- Separate user data from executable expressions or code.

For example, `sortBy` should only accept published fields such as `createdAt`, `amount`, or `status`. Accepting arbitrary strings and interpolating them into SQL creates SQL injection vulnerabilities.

## 29. Tenant and Ownership Constraints

An existing, valid ID does not imply the caller is allowed to use it. In multi-tenant systems, confirm the resource belongs to the appropriate tenant.

Example:

~~~text
input UpdateProject {
    projectId: UUID required
    name: String optional maxLength 100
}

authorization {
    caller mayUpdate projectId
    projectId mustBelongTo caller.tenant
}
~~~

Tenant IDs should generally come from the authenticated identity/context rather than trusting a field sent in the body. If an API allows acting on behalf of another tenant, verify the corresponding permissions.

Do not check resource existence and return distinct errors for every case if doing so leaks another tenant's resources. Returning the same response for "does not exist" and "not permitted to view" may be needed depending on the threat model.

## 30. Asynchronous Constraints and External Validation

Some validations require calling external systems:
- Checking whether a coupon code is still valid.
- Checking a payment account.
- Validating a shipping address.
- Checking credit/quota limits.
- Checking whether a username is not yet taken.

These checks incur latency and can fail due to network issues. Distinguish:
- Invalid: data is definitively invalid.
- Unavailable: cannot verify yet because a dependent service is unavailable.
- Conflict: data is valid, but state has changed.
- Unauthorized: caller lacks permission.

Checking uniqueness with a query prior to insert still leaves a race condition. Database unique constraints or reservations/transactions are the final arbiter.

Do not turn a dependency outage into a `400` validation error. Clients cannot fix their payload to resolve an external service failure.

## 31. Constraint Composition and Reuse

A DSL can allow defining reusable constraints:

~~~text
constraint PositiveQuantity {
    value: Integer
    min 1
    max 500
}

constraint EmailAddress {
    value: String
    format email
    maxLength 254
}

input OrderItem {
    quantity: Integer uses PositiveQuantity
}
~~~

Reusable constraints reduce duplication and let multiple APIs share semantics. Multiple constraints can be composed:

~~~text
input CreateUser {
    username: String uses [
        NonBlank,
        UsernameLength,
        UsernameCharacters
    ]
}
~~~

Execution order, error combination, and overriding rules must be defined. If a constraint is shared across contexts with different limits, parameterize it instead of creating near-duplicate copies.

Do not allow overrides to inadvertently weaken security constraints or core invariants.

## 32. Constraint Metadata and Schema Generation

A DSL can generate JSON Schema, OpenAPI, or form metadata from input declarations. Example:

~~~text
input CreateProduct {
    name: String required minLength 1 maxLength 120
    price: Decimal required min 0
    sku: String required pattern "^[A-Z0-9-]+$"
}
~~~

Can map to an equivalent schema:

~~~json
{
  "type": "object",
  "required": ["name", "price", "sku"],
  "properties": {
    "name": {
      "type": "string",
      "minLength": 1,
      "maxLength": 120
    },
    "price": {
      "type": "number",
      "minimum": 0
    },
    "sku": {
      "type": "string",
      "pattern": "^[A-Z0-9-]+$"
    }
  },
  "additionalProperties": false
}
~~~

Not every domain constraint can be expressed in JSON Schema. For example, inventory checks or ownership checks require runtime context. Generators must distinguish static schema constraints from runtime validation rules, avoiding claiming that the schema describes all behavior when it does not.

## 33. Unknown Fields and Forward Compatibility

When a request contains undefined fields, the API must choose a policy:

- **Reject unknown fields:** reject to catch typos and prevent unintended data.
- **Ignore unknown fields:** ignore to support newer clients sending extensions to older servers.
- **Preserve unknown fields:** keep in an extension map or metadata if the contract supports it.

Rejecting keeps contracts strict and safe. Ignoring can aid compatibility, though typos may pass silently. Preserving fits plugin/extensible systems, but requires size and namespace limits.

Policies can vary by endpoint and version. For sensitive commands, rejecting unknown fields is generally easier to govern.

## 34. Versioning Input Contracts

Input schemas change over time. An API must manage compatibility when:
- Adding required fields.
- Changing types.
- Decreasing `max` or increasing `min`.
- Changing enum values.
- Changing defaults.
- Changing `null` semantics.
- Adding cross-field constraints.
- Changing formats or normalization.
- Removing old fields.

Adding optional fields is usually more compatible than adding required fields. However, changing a default can cause older clients to produce different outcomes even with an unchanged request.

API versions, schema versions, or media-type versions can be used. Specify which version is selected and which validator applies. If version is selected from a header/path, validate the format and support of the version before parsing the body against the corresponding schema.

## 35. Error Localization and Client Experience

Validation messages should be understandable, translatable, and independent of the server's internal language.

A stable error code can have localized messages:

~~~json
{
  "path": "deliveryDate",
  "code": "DATE_MUST_BE_FUTURE",
  "message": "Delivery date must be in the future"
}
~~~

Clients can:
- Display errors next to fields.
- Focus the first field with an error.
- Display form-level errors for cross-field constraints.
- Use the code to select appropriate guidance.
- Send the correlation ID to support.

Path formats must be consistent. JSON Pointer, dot notation, or a documented custom format can be used. For collections, paths must specify the index or item key.

## 36. Java Example: Models and Validation

A Java DTO can represent request structure:

~~~java
record CreateOrderRequest(
    @NotNull UUID customerId,
    @NotEmpty List<@Valid OrderItemRequest> items,
    @Future LocalDate deliveryDate
) {}

record OrderItemRequest(
    @NotNull UUID productId,
    @Min(1) @Max(500) int quantity
) {}
~~~

Validation frameworks support annotations for common constraints. Cross-field rules can be implemented via class-level validators:

~~~java
record DateRange(
    @NotNull LocalDate startDate,
    @NotNull LocalDate endDate
) {}

boolean isValid(DateRange range) {
    return range.startDate() != null
        && range.endDate() != null
        && range.startDate().isBefore(range.endDate());
}
~~~

Illustrative examples must be adapted to the actual framework. Annotation validation typically handles structure and independent values; domain rules requiring repositories, transactions, or authorization context should remain in the service/domain layer.

## 37. Example: API Pipeline with Input Constraints

A booking-creation endpoint can use a contract:

~~~text
api POST "/bookings" {
    input CreateBooking {
        customerId: UUID required
        startDate: LocalDate required
        endDate: LocalDate required
        guests: Integer required min 1 max 12
        roomType: RoomType required
        specialRequest: String optional maxLength 1000
    }

    constraints {
        startDate mustBeOnOrAfter today()
        startDate mustBeBefore endDate
        endDate mustBeWithin 365 days
    }

    authorize {
        caller mayCreateBookingFor customerId
    }

    handle {
        bookingService.create(normalizedInput)
    }
}
~~~

Processing steps:

1. Check content type and request size.
2. Parse JSON into the input model.
3. Check required fields and types.
4. Apply defaults/normalization per contract.
5. Check min/max and cross-field constraints.
6. Authenticate caller and check permission for customer.
7. Check availability inside a transaction.
8. Create the booking.
9. Return response or structured error.

`today()` requires an explicit business timezone. Availability can change concurrently, so it must be verified and reserved inside a transaction or appropriate synchronization mechanism.

## 38. Testing Input Constraints

A constraint needs testing for valid cases, invalid cases, and boundary values.

### 38.1. Type and presence tests

- Required field omitted.
- Optional field omitted.
- Nullable field receives `null`.
- Non-null field receives `null`.
- Wrong JSON type.
- Permitted and rejected coercions.

### 38.2. Boundary tests

With `min 1` and `max 10`, test:
- `0`: invalid.
- `1`: valid.
- `10`: valid.
- `11`: invalid.

For exclusive bounds, test the boundary value itself and values adjacent to it. For `Decimal`, test precision/scale and rounding.

### 38.3. String and Unicode tests

- Empty string.
- Whitespace-only.
- Unicode characters.
- Combining characters.
- Emoji.
- Strings exceeding max length.
- CPU-expensive regex inputs.
- Accented strings or differing normalization forms.

### 38.4. Collection and nested object tests

- Empty collection.
- Fewer than `minItems`.
- More than `maxItems`.
- Duplicate elements.
- `null` elements.
- Nested object missing fields.
- Errors at specific indices.

### 38.5. Cross-field and domain tests

- Start date equals end date.
- Min price greater than max price.
- One-of with no fields provided.
- One-of with multiple fields provided.
- Non-existent reference.
- Resource belonging to another tenant.
- State changing between validation and commit.

### 38.6. Error and security tests

- Stable error codes.
- Paths pointing to exact fields.
- No leaked secrets or stack traces.
- Oversized requests rejected early.
- Unknown fields handled per policy.
- SQL/shell injections do not alter queries or commands.
- Authorization enforced before returning sensitive data.

## 39. Property-Based and Fuzz Testing

Beyond handwritten test cases, property-based testing can generate diverse inputs and verify invariants.

Examples:
- For any valid `quantity`, `quantity` is always greater than 0.
- Normalization does not alter values already in canonical form.
- Parsing and serializing a valid input preserves semantics.
- Validators do not crash on Unicode strings or deep nesting within limits.
- Every input exceeding `maxItems` is rejected.
- Same input and same context produce the same validation result.

Fuzz testing is useful for parsers, regexes, deserializers, and nested structures. Bound execution time, memory, and data sizes so tests do not become a denial-of-service in the CI pipeline itself.

## 40. Performance and Validation Order

Validation also consumes resources. A request with thousands of elements where each element calls an external API can trigger thousands of sub-requests.

Optimizations may include:

- Check size and structure first.
- Use pure, I/O-free validators for simple constraints.
- Batch lookups for references.
- Deduplicate IDs before querying.
- Cache reference data with appropriate version/TTL.
- Limit concurrency.
- Stop early when a request exceeds quotas.
- Do not run cross-field validators if prerequisite fields are invalid.
- Cap the number of errors returned for very large payloads.

Do not trade correctness for lower cost. For example, cached inventory status can be stale; if the final decision depends on inventory, re-verify inside a transaction or reservation.

## 41. Constraints in Batch and Message Processing

Inputs do not come only from HTTP. Batch imports, event streams, and message queues also need validation.

For batches:
- Records can be validated individually with per-row reports.
- Specify all-or-nothing vs. partial success.
- Limit records per batch.
- Record source file, row number, and error code.

For messages:
- Check schema version.
- Check event ID and idempotency.
- Validate envelope before payload.
- Route invalid messages to a dead-letter queue per policy.
- Do not infinitely retry messages with permanent data errors.

Sharing schemas and domain validators gives APIs and message consumers consistent semantics, even though error transports differ.

## 42. Distinguishing Validation from Authorization and Business Conflict

These concepts are related yet distinct:

| Category | Example | Typical outcome |
|---|---|---|
| Validation | `quantity` must be >= 1 | Invalid request |
| Authorization | Caller cannot modify this order | Permission denied |
| Domain invariant | Cannot cancel a delivered order | Action invalid for current state |
| Conflict | Resource version has changed | Must refresh or retry with control |
| Dependency failure | External verification service did not respond | Temporarily unable to process |

Some systems lump all of these under validation, but distinguishing them helps the API return accurate statuses and remediation steps. Do not report "field invalid" when the actual issue is lack of permission or data modified by another request.

## 43. Workflow for Implementing Input Constraints in a DSL

Can be implemented in steps:

1. **Model inputs:** identify request shapes, data sources, and types.
2. **Define presence:** required, optional, nullable, and defaults.
3. **Define value constraints:** range, length, format, enum, and cardinality.
4. **Define cross-field rules:** dependent conditions and one-of rules.
5. **Separate domain rules:** identify conditions requiring database or context.
6. **Separate authorization:** identify resource ownership and caller permissions.
7. **Define normalization/coercion:** specify allowed conversions.
8. **Define error contract:** path, code, message, and HTTP semantics.
9. **Generate schemas/validators:** reuse DSL metadata where possible.
10. **Set resource limits:** body, collection, depth, timeout, and batch.
11. **Integrate database constraints:** protect integrity at the storage layer.
12. **Version the contract:** manage changes to requiredness, types, defaults, and semantics.
13. **Test:** boundaries, Unicode, nesting, cross-field, security, and concurrency.
14. **Observe production:** monitor error rates by code without logging sensitive data.

## 44. Design Principles

- **Publish clear contracts:** clients need to know the accepted structure and value domain.
- **Distinguish missing, null, and default:** these three states have different semantics.
- **Use appropriate domain types:** currency, date/time, and identifiers should not be arbitrarily simplified.
- **Define inclusive/exclusive bounds:** `min`/`max` need clear rules.
- **Separate format from existence:** a syntactically valid string does not guarantee a real resource.
- **Separate validation from authorization:** valid data does not imply permission to use it.
- **Place domain invariants at the right tier:** check inside transactions when state can change concurrently.
- **Normalize intentionally:** do not silently alter sensitive data or whitespace-significant fields.
- **Control coercion:** avoid ambiguous conversions like string-to-number or timezone-less times.
- **Bound sizes early:** protect parsers, validators, and downstream services.
- **Return structured errors:** stable codes, accurate paths, and understandable messages.
- **Use database constraints as the final guard:** API validation does not eliminate race conditions.
- **Version contract changes:** especially required fields, enums, defaults, and `null` semantics.
- **Reuse constraints while preserving context:** shared schemas should not erase business differences.
- **Test both boundary and concurrency cases:** data valid at check time may no longer be valid at commit time.
- **Do not treat validation as the sole security mechanism:** parameterized queries, escaping, and authorization remain essential.

Input constraints turn external data into a verifiable contract before the system consumes it. When a DSL clearly describes types, presence, value domains, nested structures, cross-field relationships, and domain rules; when the pipeline distinguishes validation, authorization, and conflict; and when the error model, resource limits, database constraints, and tests are designed consistently, the API can reject bad data early, explain why, and keep internal data trustworthy.
