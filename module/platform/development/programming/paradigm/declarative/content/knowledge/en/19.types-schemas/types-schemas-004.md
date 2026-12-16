# Representing Choices, Optional Data, and Error Cases

A data contract often has more than one valid shape. A user may choose to pay by card or bank transfer; a profile may or may not have a phone number; an operation may succeed, fail due to invalid input, or fail because an external system is down. Representing these cases with an object full of nullable fields, empty strings, or sentinel values makes it easy for the program to produce contradictory states and forces every call site to guess the intended meaning.

Good type and schema design clarifies which states are permitted, which fields are required, which choices are mutually exclusive, and which errors are part of the result. In Java, you can use classes/records, enums, `Optional`, sealed interfaces, and `Result` types. At data exchange boundaries, JSON Schema, OpenAPI, Avro, or Protocol Buffers describe structures so parsers, validators, code generators, and other services share a common understanding.

This is a core part of declarative programming: schemas describe valid data shapes, the type system constrains the states code can represent, and runtime validators plus application logic verify necessary conditions. This lesson focuses on representing choices, optional data, and error cases so their meanings are explicit, checkable, and safe to evolve.

## 1. Product types and sum types

Two fundamental structures help describe data: product types and sum types.

A **product type** combines multiple components; a single value holds all those fields simultaneously. A Java record is an example:

```java
public record Customer(
    String id,
    String name,
    String email
) {}
```

A `Customer` consists of `id`, `name`, and `email`. You can view this as a product of its component types: one value holding a `String` `id`, a `String` `name`, and a `String` `email`.

A **sum type** represents a value belonging to exactly one of several variants. For example, a payment method can be either a card or a bank transfer:

```java
public sealed interface PaymentMethod
        permits CardPayment, BankTransfer {}

public record CardPayment(
    String token,
    String lastFourDigits
) implements PaymentMethod {}

public record BankTransfer(
    String bankCode,
    String accountReference
) implements PaymentMethod {}
```

A `PaymentMethod` is either a `CardPayment` or a `BankTransfer`. Each variant has its own fields, making it impossible to accidentally construct an object carrying both a card token and bank transfer details inside a single flat nullable structure.

Sealed types restrict the allowed variants, yet Java references can still be `null` and records can hold `null` fields if constructors do not check them. If values are required, use constructor invariants, validation, or appropriate non-null analysis. Type shapes reduce invalid states, though they do not enforce every data rule on their own.

Product types fit when components coexist. Sum types fit when data takes mutually exclusive forms. Real-world models typically combine both: each variant of a sum type is itself a product type.

## 2. Why many nullable fields easily produce invalid states

A less clear representation might look like:

```java
public record PaymentRequest(
    String method,
    String cardToken,
    String bankCode,
    String accountReference
) {}
```

This object can fall into many states:

- `method` is `CARD` and only `cardToken` is populated.
- `method` is `BANK` and only `bankCode`/`accountReference` are populated.
- `method` is `CARD` yet `cardToken` is `null`.
- `method` is `BANK` yet `cardToken` is also populated.
- `method` is unrecognized yet other fields contain data.
- All fields are `null` or empty.

If there are three distinct boolean or nullable fields, the number of combinations grows rapidly while only a few are actually valid. Every consumer must re-check combination rules.

Sum types reduce the number of representable states. With sealed interfaces and records, the compiler helps identify known variants; validators must still inspect the contents of each variant, but the overall structure already eliminates many contradictory combinations.

## 3. Enums fit closed, simple sets of choices

If a choice is simply one of a few values without variant-specific payloads, an enum is an appropriate representation:

```java
public enum OrderStatus {
    PENDING,
    CONFIRMED,
    CANCELLED,
    COMPLETED
}
```

The `status` field of `Order` can only hold one of the defined constants rather than arbitrary strings:

```java
public record OrderSummary(
    String orderId,
    OrderStatus status
) {}
```

Enums prevent mistakes such as misspelling `CONFIMED` or using an empty string to mean an undetermined state. They also help IDEs autocomplete and compilers check handling branches.

However, enums do not express differing data across options. If `CARD` requires a token while `BANK_TRANSFER` requires `bankCode` and `accountReference`, an enum paired with several nullable fields expresses the contract less clearly than a sum type.

When serializing enums to JSON or storing them in a database, pick a stable representation such as constant names or explicit codes. Avoid defaulting to ordinals because adding or reordering constants changes the meaning of historical data.

## 4. Sealed interfaces and records represent typed choices

Java sealed types restrict which classes may directly implement an interface or extend a class. Combined with records, you can model immutable, clearly named data variants.

```java
public sealed interface ShippingOption
        permits HomeDelivery, StorePickup {}

public record HomeDelivery(
    String addressId,
    String deliveryWindow
) implements ShippingOption {}

public record StorePickup(
    String storeId
) implements ShippingOption {}
```

Calling code can branch by variant:

```java
if (option instanceof HomeDelivery home) {
    scheduleDelivery(home.addressId(), home.deliveryWindow());
} else if (option instanceof StorePickup pickup) {
    reserveAtStore(pickup.storeId());
}
```

This example uses pattern matching for `instanceof` (available since Java 16). Sealed classes/interfaces arrived in Java 17. Pattern matching for `switch` was finalized in Java 21; if using switch patterns in a project, confirm the appropriate Java toolchain.

Sealed types let the compiler and readers see the permitted variant set within the module/package per declaration rules. When a new variant is added, exhaustive handlers may require updates. This helps when evolving the model: the compiler helps flag locations that do not yet handle the new case.

## 5. Discriminated unions at JSON boundaries

When sending a sum type over JSON, a discriminator is needed to identify the variant. For example:

```json
{
  "kind": "card",
  "token": "tok_123",
  "lastFourDigits": "4242"
}
```

Or:

```json
{
  "kind": "bankTransfer",
  "bankCode": "VCB",
  "accountReference": "acct_789"
}
```

The `kind` field distinguishes the two schemas. This is a discriminated union: the parser reads the discriminator and selects the corresponding variant type.

Declaring a `sealed interface` in Java does not automatically add a `kind` field to JSON. Serializers/deserializers must be configured with polymorphic type handling, custom mapping, or separate DTOs to read and write the discriminator matching the published schema.

An illustrative JSON Schema:

```json
{
  "oneOf": [
    {
      "type": "object",
      "properties": {
        "kind": { "const": "card" },
        "token": { "type": "string", "minLength": 1 },
        "lastFourDigits": {
          "type": "string",
          "pattern": "^[0-9]{4}$"
        }
      },
      "required": ["kind", "token", "lastFourDigits"],
      "additionalProperties": false
    },
    {
      "type": "object",
      "properties": {
        "kind": { "const": "bankTransfer" },
        "bankCode": { "type": "string", "minLength": 1 },
        "accountReference": { "type": "string", "minLength": 1 }
      },
      "required": ["kind", "bankCode", "accountReference"],
      "additionalProperties": false
    }
  ]
}
```

In JSON Schema, `oneOf` requires an instance to match exactly one subschema. If it matches zero or more than one subschema, the data is invalid. A discriminator helps parsers and tools route variants unambiguously; in OpenAPI, you can declare `discriminator` `propertyName` along with `mapping` if needed.

Do not rely purely on field presence to guess the variant if two variants share fields or the schema may expand. A stable discriminator makes the contract clearer.

## 6. Optional represents a value that may be absent

In Java, `Optional<T>` represents a value that may or may not be present:

```java
Optional<String> nickname = findNickname(customerId);


String displayName = nickname.orElse("Customer");
```

You can view `Optional` similarly to a sum type:

```text
Optional<T> = Empty | Present(T)
```

`Optional` encourages callers to handle absence explicitly rather than dereferencing `null` and encountering `NullPointerException`. Common operations include `isPresent`, `ifPresent`, `map`, `flatMap`, `orElse`, `orElseGet`, and `orElseThrow`.

Java designed `Optional` primarily for return types that may lack a result. Using `Optional` as fields, collection elements, or method parameters warrants care because serializers, ORMs, and frameworks vary in support. DTOs or API schemas usually need explicit representation of absent/`null` aligned with the protocol.

`Optional` does not replace validation. `Optional.empty()` may be valid if a field is optional; it is an error if the use case requires that field. Requiredness belongs to the schema or boundary validation.

## 7. Null, missing, and empty are three different states

At data boundaries, distinguish:

| State | Meaning |
|---|---|
| Missing | Field does not appear in payload or data source |
| Null | Field is present with value explicitly set to `null` |
| Empty string | Field is a string of length 0 |
| Empty collection | Field is present and holds an empty collection |
| Present value | Field holds a concrete value |

JSON examples:

```json
{}
```

No `nickname` field.

```json
{ "nickname": null }
```

`nickname` field is present with value `null`.

```json
{ "nickname": "" }
```

`nickname` field is an empty string.

```json
{ "tags": [] }
```

`tags` field is an empty collection, not missing.

Parsers or binders may map several of these states to the same Java value unless configured specifically. If business logic needs to distinguish them, schemas and DTOs must preserve the distinction.

## 8. Optional and nullable are not synonymous

In JSON Schema, a property may be omitted from `required` while still being allowed. If the property has type `string`, `null` is not automatically valid.

Example of an optional but non-nullable property:

```json
{
  "type": "object",
  "properties": {
    "nickname": { "type": "string" }
  }
}
```

Because `nickname` is not in `required`, payloads may omit the field. If present, it must be a string.

To allow `null`, the schema must express it explicitly:

```json
{
  "type": "object",
  "properties": {
    "nickname": {
      "type": ["string", "null"]
    }
  }
}
```

Thus, optional asks whether the field must appear; nullable asks whether `null` is a valid value. These two axes are independent.

In OpenAPI 3.1, schemas follow JSON Schema and allow type unions as above. OpenAPI 3.0 uses `nullable: true` according to its dialect. When writing schemas, match the OpenAPI version and code generation tooling in use.

## 9. Optional collections vs. empty collections

A list field can carry different meanings:

- Missing: caller did not provide a list, which may mean no change requested.
- Null: caller explicitly sent `null`, if allowed by schema.
- Empty list: caller supplied an empty list, which may mean clear everything or select nothing.
- Non-empty list: caller supplied specific elements.

Do not automatically normalize all cases into `List.of()`. If missing and empty carry different meanings, early normalization destroys information.

In Java, `Optional<List<T>>` can express absent vs. present collections, yet you must still determine whether `null` is allowed and how serializers/deserializers behave. If data crosses `PATCH` or needs three states, an explicit update type is usually clearer.

## 10. PATCH needs to distinguish omitting a field from clearing a field

For partial-update APIs, three states often need representation:

1. Field omitted: keep the current value.
2. `null` sent: clear or set value to `null` if the contract allows.
3. Value sent: update to the new value.

Example of a user updating a profile:

```json
{}
```

Do not change email.

```json
{ "email": null }
```

Clear email if business rules allow.

```json
{ "email": "new@example.com" }
```

Set a new email.

If the binder maps both missing and `null` to `Optional.empty()`, the application cannot tell whether the caller wants to keep or clear the value. Use a representation supporting tri-state—such as a dedicated wrapper, `JsonNullable`, or an update DTO deserialized with field-presence tracking.

## 11. Tri-state types for partial updates

Three states can be modeled explicitly with a sealed interface:

```java
import java.util.Objects;

public sealed interface FieldPatch<T>
        permits Unchanged, Clear, SetValue {}

public record Unchanged<T>() implements FieldPatch<T> {}

public record Clear<T>() implements FieldPatch<T> {}

public record SetValue<T>(T value) implements FieldPatch<T> {
    public SetValue {
        Objects.requireNonNull(value);
    }
}
```

Meanings:

- `Unchanged`: do not update the field.
- `Clear`: clear the current value.
- `SetValue(value)`: replace with the new value.

This type makes the caller's intent explicit at the application layer. Deserializing JSON into `FieldPatch` requires a custom deserializer or library support; do not assume Jackson understands tri-state semantics from a sealed interface alone.

When applying:

```java
Objects.requireNonNull(patch);

if (patch instanceof Unchanged<?>) {
    // Keep unchanged.
} else if (patch instanceof Clear<?>) {
    profile.clearEmail();
} else if (patch instanceof SetValue<?> set) {
    // patch has type FieldPatch<String>, so value here must be a String.
    profile.changeEmail((String) set.value());
}
```

The wildcard patterns here avoid non-reifiable parameterized types in `instanceof`. Because `patch` has type `FieldPatch<String>`, casting `value` to `String` relies on the compile-time type invariant; do not pass raw types or break the generic contract elsewhere.

## 12. Default values are not the same as Optional

A field with a default is one for which the system supplies a value when the caller omits it. An optional field can be absent while the application preserves the absent state.

For example:

```java
int pageSize = request.pageSize().orElse(20);
```

Here, `Optional` indicates whether the request supplied `pageSize`; the application chooses default 20 when absent. The default is a policy of the use case or schema, not an intrinsic property of `Optional`.

Do not use defaults to hide invalid data. If `pageSize` is `-5`, do not silently substitute 20 unless the contract explicitly publishes clamping rules. Usually you should validate the value domain and return an appropriate error.

For configuration, distinguish schema defaults, binder defaults, and application-code defaults. If multiple layers set defaults, define their precedence and source of truth.

## 13. Sentinel values often obscure meaning

Some programs use special values to represent missing data:

```java
int age = -1;              // -1 means unknown?
String phone = "";         // empty string means absent?
OrderStatus status = null; // undetermined or error?
```

Sentinel values save creating a data type, yet their meaning usually lives only in implicit conventions. One place may treat `-1` as not entered; another may treat it as invalid data; a calculation may accidentally use `-1` as a valid number.

Represent absence with `Optional` or a dedicated type, unknown state with a named variant, and errors with an appropriate error type. If `-1` could ever be a valid domain value, it is especially dangerous to use it for absence.

## 14. Result/Either represents success or failure as data

`Optional` only distinguishes having a value from having no value. It does not explain why none is present. For operations with multiple outcomes, use `Result` or `Either`:

```java
import java.util.Objects;

public sealed interface Result<T, E>
        permits Success, Failure {}

public record Success<T, E>(T value) implements Result<T, E> {
    public Success {
        Objects.requireNonNull(value);
    }
}

public record Failure<T, E>(E error) implements Result<T, E> {
    public Failure {
        Objects.requireNonNull(error);
    }
}
```

A use case can return:

```java
Result<Order, PlaceOrderError> placeOrder(PlaceOrderCommand command);
```

`PlaceOrderError` can be a sum type:

```java
public sealed interface PlaceOrderError
        permits InvalidOrder, ProductUnavailable, CreditLimitExceeded {}

public record InvalidOrder(String reason) implements PlaceOrderError {}

public record ProductUnavailable(String productId)
        implements PlaceOrderError {}

public record CreditLimitExceeded(String customerId)
        implements PlaceOrderError {}
```

The result indicates the operation either succeeded with an `Order` or failed with a defined error. Callers must handle both branches rather than assuming a result is always present.

`Result`/`Either` is not a built-in JDK type with this exact API; this is an illustrative model you can define yourself or obtain from an appropriate functional library.

## 15. Distinguishing absent from error

Not finding data may be a normal result or an error depending on context:

- Looking up an optional nickname: having no nickname can be valid, fitting `Optional`.
- Looking up an order by ID for a detail page: not finding it may be a `NotFound` business error.
- Looking up a user for login: not finding them may map to a generic authentication error to avoid revealing whether an account exists.

Use `Optional` only when "nothing found" carries enough information for the caller. If the caller needs to know the reason, error kind, or next step, use `Result`/`Either` or typed exceptions.

Do not turn every error into `Optional.empty()`. Doing so can make database errors, timeouts, or programming bugs look like "no data."

## 16. Expected errors and exceptions

Failures can be broadly grouped into two categories:

**Predictable failure outcomes** are part of the use case contract—for example, invalid data, out-of-stock products, or insufficient credit. They can be represented using `Result`/`Either` or a response with a discriminated union.

**Unexpected or infrastructure failures** such as database unavailability, network timeouts, configuration errors, or bugs are typically represented with exceptions, error channels, or equivalent framework mechanisms.

The boundary is not absolute. A library might represent timeouts via `Result`; an application might use typed exceptions for business errors. What matters is that callers know which cases to handle as normal branches and which to retry, log, or propagate to a boundary.

Do not catch all exceptions and convert them to `null`. That discards the cause and can turn system outages into missing data.

## 17. Structured error types let callers handle failures clearly

An error type should carry a stable code and data needed for handling, not just a message string:

```java
import java.time.Duration;

public sealed interface PaymentError
        permits CardDeclined, PaymentProviderUnavailable,
                InvalidPaymentRequest {}

public record CardDeclined(String providerCode)
        implements PaymentError {}

public record PaymentProviderUnavailable(Duration retryAfter)
        implements PaymentError {}

public record InvalidPaymentRequest(String field, String code)
        implements PaymentError {}
```

Callers can handle each case:

```java
if (result instanceof Failure<?, ?> failure) {
    PaymentError error = (PaymentError) failure.error();

    if (error instanceof CardDeclined declined) {
        // Ask user to choose another method.
    } else if (error instanceof PaymentProviderUnavailable unavailable) {
        // May retry according to retryAfter and idempotency policy.
    } else if (error instanceof InvalidPaymentRequest invalid) {
        // Return validation error for the corresponding field.
    }
}
```

Error codes should be more stable than prose messages so clients can react without parsing localized text. Never expose stack traces, SQL, tokens, or internal details in public error payloads.

## 18. Validation checks data against a schema

A schema describes data shape and certain constraints: required fields, types, bounds, enums, patterns, or variants. A validator checks whether an instance conforms to that schema.

Java example:

```java
public record CreateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @Email
    String email,

    @Min(0)
    @Max(130)
    Integer age
) {}
```

Bean Validation can check declared constraints when invoked via a `Validator` or framework integration. However, an annotation like `@Email` does not verify the email actually exists; `@Min` does not prove the user is authorized to act.

Validation should happen at boundaries to reject bad payloads before entering use cases. The domain model must still guard core invariants because objects may be created through multiple paths besides HTTP.

## 19. JSON Schema and OpenAPI describe interchange structure

JSON Schema can describe objects, required properties, data types, limits, patterns, and schema compositions. OpenAPI uses schemas to describe API requests/responses while adding paths, operations, security, and response statuses.

Common combinators:

| Keyword | Meaning |
|---|---|
| `allOf` | Instance must satisfy all subschemas |
| `anyOf` | Instance must satisfy at least one subschema |
| `oneOf` | Instance must satisfy exactly one subschema |
| `not` | Instance must not satisfy the subschema |
| `enum` | Value must belong to the allowed list |
| `const` | Value must equal a fixed value |
| `required` | Listed properties must be present |
| `additionalProperties` | Controls properties not explicitly declared |

Schemas enable clients, servers, code generators, and test tools to share one contract. However, not all business rules express cleanly in JSON Schema. Conditions depending on database state, permissions, or runtime still require application/domain logic.

## 20. Designing HTTP error responses as a contract

APIs should return structured errors with stable codes and appropriate status codes. For example:

```json
{
  "type": "https://api.example/problems/validation",
  "title": "Invalid request",
  "status": 400,
  "errors": [
    {
      "field": "email",
      "code": "INVALID_FORMAT",
      "message": "Email format is invalid"
    }
  ]
}
```

An error response can distinguish:

- Validation error: payload violates structure or value domain.
- Not found: resource does not exist or may not be disclosed.
- Conflict: current state does not permit the operation.
- Unauthorized/Forbidden: missing authentication or permissions.
- Rate limited: request limit exceeded.
- Internal/Unavailable: technical failure requiring system-level handling.

Do not map every failure to HTTP 400. Client errors, business errors, authorization errors, and infrastructure errors have different meanings. Also do not return 500 for ordinary validation errors.

## 21. SQL NULL and three-valued logic

SQL uses `NULL` to represent unknown or inapplicable data in certain contexts. Comparing against `NULL` normally yields `UNKNOWN` rather than `TRUE`/`FALSE`:

```sql
SELECT *
FROM customer
WHERE email = NULL;
```

That condition is not the right way to find null values; use:

```sql
SELECT *
FROM customer
WHERE email IS NULL;
```

Because SQL has three-valued logic, a `WHERE` expression keeps a row only when the condition evaluates to `TRUE`; both `FALSE` and `UNKNOWN` are excluded. This differs from Java's two-valued booleans and can be surprising when combining `NOT`, `AND`, and `OR`.

If a schema permits `null`, define whether `null` means unknown, not provided, or not applicable. Do not use `NULL` for every missing state or error. For database relationships and constraints, understand your specific DBMS semantics—for example, how `UNIQUE` treats multiple `NULL` values varies across databases.

## 22. Schema evolution and compatibility

Schemas are contracts between producers and consumers. Schema changes can affect older clients, stored data, and services deployed at staggered versions.

Common changes:

| Change | Compatibility risk |
|---|---|
| Add optional field | Usually compatible if consumers ignore unknown fields |
| Add required field | Old consumers or old producers may fail to satisfy it |
| Rename field | Can break old clients |
| Change field type | Parsers and generated code may break |
| Add enum value | Exhaustive consumers or old enum parsers may fail |
| Add sum type variant | Old consumers may not know how to handle it |
| Narrow value domain | Previously valid data may be rejected |
| Change null/default semantics | Can alter behavior even without structural changes |

Adding a variant to a sealed union can be a breaking change for consumers assuming only the old variant set. For protocols requiring long-term compatibility, plan an unknown-variant strategy, versioning, or rules requiring consumers to ignore/preserve unrecognized kinds if supported by the format.

## 23. Forward compatibility and backward compatibility

**Backward compatibility** asks: can a new version read/understand data produced by an old version?

**Forward compatibility** asks: can an old consumer continue processing data produced by a new producer?

For example, an old consumer reads a `status` enum by parsing names into a Java enum. If a new producer sends an unknown status, the parser may fail. Another strategy stores raw strings and has an `UNKNOWN` branch, though that requires extra handling in a safer type model.

For sum types, you can define an `Unknown` variant holding raw payload or an unrecognized discriminator if the protocol and libraries support it. This lets proxies or intermediate consumers preserve data they do not understand without dropping content.

Do not arbitrarily assign a default known variant for unrecognized cases if doing so misleads clients about business meaning. Keep `Unknown` as a separate state rather than pretending it is a known variant.

## 24. Versioning and migration

When contracts undergo major changes, you can:

- Use versioned endpoints such as `/v1` and `/v2`.
- Use a version field inside messages/events.
- Create a new schema and support dual reads during migration.
- Add new fields first, deploy consumers that understand them, then have producers emit them.
- Run batch data migrations with verification and rollback capability.

For event schemas, account for historical data that may be replayed in the future. New consumers may need to read old events; old consumers may receive new events during rolling deployments.

A schema registry or compatibility checker can validate changes before publishing. Yet checker results depend on the chosen policy (`BACKWARD`, `FORWARD`, `FULL`, or platform variants); no single compatibility label fits every system.

## 25. Choosing a representation by business meaning

| Need | Typically suitable representation |
|---|---|
| Small set of states, no variant-specific payload | `enum` |
| One of several variants with distinct data | Sealed interface/record and discriminated union |
| Value may not exist, reason not needed | `Optional<T>` |
| Update field with keep/clear/set states | Tri-state patch type |
| Success or typed error | `Result<T,E>`/`Either` |
| Unexpected infrastructure failures | Exceptions or error channels |
| JSON/API contract | JSON Schema/OpenAPI |
| Storage constraints | Database constraints and migrations |
| Optional data with default | Optional field paired with explicit default policy |

Before choosing types, write down valid states in business terms. If an object has many field combinations yet only a few are valid, consider a sum type. If missing and `null` must be distinguished, verify serializer and schema capabilities. If callers need failure reasons, `Optional` may not suffice.

## 26. Testing choices, optionality, and error cases

Tests should cover contract branches and boundaries:

1. Every sum type variant is parsed and handled properly.
2. Missing, invalid, or unsupported discriminators are handled per policy.
3. Missing required fields produce errors.
4. Missing optional fields preserve proper semantics.
5. `null`, empty strings, and empty collections are distinguished when the contract requires it.
6. `PATCH` omitting a field, sending `null`, and sending a value produce three correct behaviors.
7. Unrecognized enum values are handled safely.
8. `Result` success and every error variant are handled completely.
9. Error responses do not leak sensitive data.
10. Old and new schemas are compatibility-tested per policy.
11. SQL `NULL` is tested against actual queries and constraints.
12. Consumers can handle unknown variants according to contract.

Property-based testing can generate diverse data combinations to uncover invalid cases missed by single examples. Contract tests between producers and consumers catch schema drift before deployment.

## 27. Common design mistakes

- Using multiple nullable fields to represent mutually exclusive choices.
- Using free-form strings instead of enums or discriminators without validation.
- Using `null`, empty strings, or sentinel numbers for multiple meanings.
- Treating optional and nullable as identical concepts.
- Using `Optional.empty()` to mask technical or business errors.
- Using `Optional<List<T>>` without defining how absent and empty differ.
- Using a `PATCH` DTO that loses field-presence information.
- Using one generic exception for all failure modes.
- Returning internal messages or sensitive invalid values to clients.
- Adding enum/union variants without checking old consumers.
- Changing defaults or `null` semantics without versioning the contract.
- Assuming schema validation replaces domain invariants or database constraints.

## 28. How to read a type and schema contract

When reviewing a DTO, record, sealed interface, or schema, ask:

1. Is the data a product type or a sum type?
2. Which fields are required and which may be absent?
3. Is `null` valid, and what does it mean?
4. How do empty strings or empty collections differ from missing?
5. Is there a stable discriminator for each variant?
6. Does any variant have its own required fields?
7. Is `Optional` expressive enough or is tri-state needed?
8. Is a failure represented as absent, `Result`/`Either`, or an exception?
9. Are error codes stable and informative enough for callers to act on?
10. Does the schema check the right types, value domains, and combinators?
11. Do the domain model and database guard key invariants?
12. Are schema changes compatible with older producers/consumers?

Representing choices, optional data, and error cases well eliminates ambiguous states right at the contract level. Product types describe coexisting components; sum types describe mutually exclusive variants; `Optional` expresses absence; tri-state preserves `PATCH` intent; `Result`/`Either` expresses typed failure; schemas specify interchange structure and validation checks real data. When every state has an explicit name and meaning, compilers, validators, engines, and consumers can collaborate to detect errors early and evolve contracts safely.
