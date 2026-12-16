# Detecting Invalid States Before Execution Begins

## Objectives

After this lesson, you can:

- Explain why invalid data and states must be detected before running business logic or producing side effects.
- Distinguish parsing, schema validation, domain validation, and execution-time condition checks.
- Design data validation pipelines at ingestion boundaries.
- Use data types, smart constructors, enums, and algebraic data types to constrain representable states.
- Combine static checks, runtime validation, and database constraints.
- Choose between fail-fast and collecting multiple errors depending on context.
- Build structured error messages so callers can fix data.
- Guard invariants against race conditions and concurrent updates.
- Test boundary values, schemas, state transitions, and error paths.
- Identify when validation must re-run because external state may have changed.

## 1. Why detect invalid states early?

A system receives data from many sources: HTTP requests, message brokers, files, databases, environment variables, deployment configs, or other internal components. Input data can miss fields, carry wrong types, use invalid formats, or violate business rules.

For example, a money transfer request might contain:

~~~json
{
  "fromAccount": "A-100",
  "toAccount": "A-100",
  "amount": -50,
  "currency": "XYZ"
}
~~~

The JSON is syntactically valid, yet the request is invalid business-wise:

- Source and destination accounts are identical.
- The amount is negative.
- The currency code is unsupported.

If the application detects errors only after writing to the ledger, sending commands to a payment service, or emitting events, recovery becomes complicated. Some side effects cannot be rolled back with a database transaction.

Therefore, systems should validate data at the ingestion boundary and before performing work with side effects.

~~~text
Untrusted input
      |
      v
Parse / decode
      |
      v
Structural schema validation
      |
      v
Domain value validation
      |
      v
Business invariant checks
      |
      v
Authorized command
      |
      v
Execute transaction / side effects
~~~

Each step checks a distinct class of conditions. Do not lump everything into one giant validation function that conflates syntax, structure, value domains, and current state.

### 1.1. The cost of late detection

The later an error is detected, the wider the blast radius:

- Invalid data can be persisted and spread across multiple tables.
- Invalid messages can cause consumers to fail repeatedly.
- A job can consume resources before failing.
- External side effects may have already occurred.
- Logs and traces become harder to trace back to the root cause.
- Repairing historical data may require migrations or reconciliation.

Early detection lowers error-handling cost and clarifies which component is responsible for enforcing the data contract.

### 1.2. "Before execution" does not mean checking only once

A request may be structurally and value-valid, yet business conditions change before commit.

For example, inventory has 1 unit left when a user submits a request. While the request is being processed, another transaction orders that last unit. Checking inventory at the start of the request is insufficient to guarantee stock can be deducted safely.

Therefore:

- Check syntax and schemas early at boundaries.
- Check domain invariants when constructing objects.
- Re-check conditions depending on current state inside a transaction with appropriate concurrency control.

Early validation stops bad data from penetrating deep into the system; transactions and constraints guard conditions that can change concurrently.

## 2. Distinguishing parsing, schema validation, and domain validation

These steps are often grouped under the word "validation," yet serve different purposes.

| Step | Question to answer | Example error |
|---|---|---|
| Parsing / decoding | Can data be read into a structure? | JSON missing brace, unparseable number |
| Schema validation | Do structure and field types match contract? | Missing `orderId`, `amount` is string instead of number |
| Domain validation | Do values make sense in the business domain? | Malformed email rule, negative amount |
| State / business validation | Is the operation valid given current state? | Order already cancelled yet payment requested |
| Authorization | Is the subject allowed to perform the action? | User accessing another user's order |

Authorization is a separate permission check. Valid data does not mean the sender is authorized to use it.

### 2.1. Parsing

Parsing converts an external representation into a structure the program understands.

For example:

~~~java
Object value = jsonParser.parse(requestBody);
~~~

A parser can catch malformed JSON syntax. Yet successfully parsed JSON does not guarantee the data conforms to the schema.

A value such as an object with `amount` equal to `-50` can be completely valid JSON.

### 2.2. Schema validation

Schemas describe structure:

- Which fields are required?
- Which fields are optional?
- What is the type of each field?
- Do any fields accept only a fixed set of values?
- Are there min/max limits or patterns?
- Are unknown fields permitted?

Schema validation is well suited to rejecting out-of-contract payloads before converting them into domain commands.

### 2.3. Domain validation

Domain validation checks value meaning after parsing.

Examples:

- Amount must be greater than 0.
- End date must not precede start date.
- Emails must be normalized per application policy.
- Currency codes must belong to the supported set.
- Both accounts in a transfer command must differ.

Some rules can be expressed in a schema, yet multi-field rules or domain-specific knowledge usually fit better in the domain layer.

### 2.4. State-dependent validation

Some rules can be verified only against current state:

- Is the order in a state permitting payment?
- Does the user have remaining quota?
- Does the document version match the version the client read?
- Is inventory sufficient at write time?

These checks must be coupled with read/write operations and proper concurrency control. Checking outside a transaction before updating yields stale results.

## 3. Data types help constrain representable states

A data type is not just a way to store bits or strings. It can express the valid value set that part of a program accepts.

For example:

~~~java
String status;
~~~

`status` can hold any string: `"PENDING"`, `"DONE"`, `"banana"`, empty string, or `null`.

Using an enum:

~~~java
enum OrderStatus {
    DRAFT,
    PENDING,
    CONFIRMED,
    CANCELLED
}
~~~

Now Java code can only assign one of the defined enum constants, aside from `null` or external data not yet parsed into the enum.

Narrower types help the compiler catch bugs and clarify contracts.

### 3.1. Primitive obsession

If every concept uses `String`, `int`, or `long`, code can accidentally swap values:

~~~java
void transfer(String fromAccount, String toAccount, long amount) {
    // ...
}
~~~

Both accounts are `String`. Callers can swap argument order without the compiler noticing.

Domain types can be introduced:

~~~java
record AccountId(String value) {}
record Money(long minorUnits, Currency currency) {}

void transfer(AccountId from, AccountId to, Money amount) {
    // ...
}
~~~

Dedicated types distinguish account identifiers from arbitrary strings, and monetary amounts from unitless integers.

However, plain records do not automatically guarantee valid values. Constructors or factories must enforce invariants.

### 3.2. Smart constructors

A smart constructor creates values through a function or constructor that validates conditions before returning an object.

~~~java
public record PositiveQuantity(int value) {
    public PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be greater than zero"
            );
        }
    }
}
~~~

Once the object is created, trusted code can assume `value` is greater than 0, provided no alternate creation path bypasses the check.

For external data, convert constructor failures into structured validation errors at the boundary rather than letting internal exceptions turn into opaque HTTP 500 responses.

### 3.3. Separating parsing from creating domain values

A factory can clearly express converting untrusted strings into domain types:

~~~java
public record EmailAddress(String value) {
    public EmailAddress {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Email is required");
        }

        value = value.trim();

        if (!value.contains("@")) {
            throw new IllegalArgumentException("Email is invalid");
        }
    }
}
~~~

This is only a minimal check for illustration; production email validation requires appropriate policies and libraries rather than relying solely on `@`.

The main point is that the constructor guards `EmailAddress`'s invariant. Every creation site must pass through the same rule.

## 4. Using types to make illegal states unrepresentable

A weak model can represent many invalid combinations.

For example:

~~~java
class Payment {
    boolean pending;
    boolean approved;
    boolean rejected;
    boolean refunded;
    String authorizationId;
    String rejectionReason;
}
~~~

It becomes possible to have:

- `pending` and `approved` both `true`.
- `rejected` and `refunded` both `true`.
- `approved` without an `authorizationId`.
- `pending` with a `rejectionReason`.

Independent fields allow contradictory combinations to exist.

### 4.1. Using enums for mutually exclusive states

~~~java
enum PaymentStatus {
    PENDING,
    APPROVED,
    REJECTED,
    REFUNDED
}
~~~

Enums eliminate two statuses being `true` simultaneously. Yet they cannot enforce state-dependent fields.

### 4.2. Using sealed hierarchies for variants with differing data

With Java sealed classes and records:

~~~java
sealed interface PaymentState
    permits Pending, Approved, Rejected, Refunded {}

record Pending(Instant createdAt) implements PaymentState {}

record Approved(String authorizationId)
    implements PaymentState {}

record Rejected(String reason) implements PaymentState {}

record Refunded(String refundId, Money amount) implements PaymentState {}
~~~

Each variant carries exactly the data it needs. `Approved` cannot exist without `authorizationId` if its constructor rejects missing values.

This applies a sum type: a value is one of several defined variants.

### 4.3. Product types and sum types

- Product types combine multiple coexisting values, e.g., `Address` with `street`, `city`, and `postalCode`.
- Sum types represent one of several options, e.g., `PaymentState` is `Pending` or `Approved` or `Rejected`.

Different languages provide records, structs, sealed classes, tagged unions, enums, or discriminated unions to model these concepts.

When value domains are clear in the types, downstream code needs fewer scattered boolean checks and creates fewer contradictory states.

### 4.4. Typestate

Typestate is a technique using distinct types to represent valid stages of an object or workflow.

For example:

~~~java
record DraftOrder(List<OrderLine> lines) {}

record ValidatedOrder(List<OrderLine> lines) {}

record ConfirmedOrder(String orderId, List<OrderLine> lines) {}
~~~

A function can require `ValidatedOrder` instead of accepting an arbitrary `DraftOrder`:

~~~java
ConfirmedOrder confirm(ValidatedOrder order) {
    // ...
}
~~~

This makes the validation step a precondition to calling `confirm`. Typestate is helpful when workflows have strict stages that must not be skipped.

Conversely, having too many state types can complicate APIs. Use it where state boundaries bring clear correctness value.

## 5. Static checking and runtime validation

Static checks and runtime checks complement each other.

| Mechanism | Timing | Best at catching |
|---|---|---|
| Static type checker | Compilation or code analysis | Type mismatches, missing members, unhandled cases depending on language |
| Compiler constraints | Compilation | Language rule violations or annotation/compiler checks |
| Schema validation | Runtime boundary or build | Wrong structure, types, and declared bounds |
| Domain constructor | When creating domain values | Value invariant violations |
| Business validation | When handling commands | Context- and state-dependent rules |
| Database constraint | When writing data | Storage integrity violations |

### 5.1. Static checks cannot know all runtime data

The compiler knows a variable has type `EmailAddress`, yet incoming HTTP data is merely bytes or strings until parsed and validated.

Never blindly cast untrusted data:

~~~java
EmailAddress email = (EmailAddress) request.get("email");
~~~

Casting only checks the object's runtime class; it does not verify string contents form a valid email.

Parse and validate first, then instantiate domain types.

### 5.2. Runtime validation does not replace the type system

If every method accepts `Map` or `String` and re-validates internally, checks get duplicated everywhere.

Once data is validated at the boundary, convert it into explicit domain types so inner code operates on guarded contracts.

### 5.3. Static types can express richer invariants

Some languages or type systems support:

- Non-null types.
- Union or sum types.
- Generic constraints.
- Refinement types.
- Dependent types.
- Compile-time schema generation.

These mechanisms shift more rules into compilation. Still, they cannot verify external data or concurrently changing state on their own.

## 6. Boundary schema validation

Schemas verify structure before converting payloads into domain objects.

JSON Schema example:

~~~json
{
  "type": "object",
  "required": ["fromAccount", "toAccount", "amount", "currency"],
  "properties": {
    "fromAccount": {
      "type": "string",
      "minLength": 1
    },
    "toAccount": {
      "type": "string",
      "minLength": 1
    },
    "amount": {
      "type": "number",
      "exclusiveMinimum": 0
    },
    "currency": {
      "type": "string",
      "enum": ["USD", "EUR", "VND"]
    }
  },
  "additionalProperties": false
}
~~~

This schema can catch:

- Missing required fields.
- `amount` is not a number.
- `amount` is not greater than 0.
- `currency` outside the allowed set.
- Unrecognized fields when `additionalProperties` is `false`.

The schema does not verify `fromAccount` differs from `toAccount` across all dialects/configs, nor does it verify accounts exist or have sufficient funds. Those conditions belong to domain/business validation.

### 6.1. Schemas are not execution logic

JSON Schema describes structure and verifiable assertions. A validator is the component that reads the schema and evaluates instances.

~~~text
JSON payload + JSON Schema
          |
          v
      Validator
          |
      +---+---+
      |       |
    Valid   Invalid
      |       |
      v       v
 Domain     Validation errors
 command
~~~

Without invoking a validator, a schema is merely documentation. Just like Java annotations, declarative metadata needs a consumer to enforce rules.

### 6.2. Closed or open schemas?

A schema can:

- Reject unknown fields.
- Allow extension fields.
- Ignore unrecognized fields.
- Store extension fields in a dedicated map.

Closed schemas catch typos and restrict out-of-contract payloads. Open schemas help when extensibility is needed or consumers must tolerate new fields.

Choose the policy by system boundary. For sensitive commands, rejecting unknown fields can be safer. For event consumers needing forward compatibility, ignoring unknown fields may work if specified in the contract.

### 6.3. Format validation and semantics

A schema can declare formats like `date-time`, `email`, or `URI`. How validators enforce formats depends on dialect and configuration; in some cases `format` is only an annotation or requires explicitly enabling assertions.

Do not assume declaring `format` in a schema ensures all validators check identically. Test with your actual validator and version.

## 7. Bean Validation in Java

Jakarta Bean Validation provides annotations to declare constraints on fields, properties, parameters, or types.

For example:

~~~java
public record CreateAccountRequest(
    @NotBlank String accountName,
    @NotNull @Positive BigDecimal initialBalance,
    @NotBlank String currency
) {}
~~~

Common constraints:

- `@NotNull`: value is not null.
- `@NotBlank`: string is non-null and has at least one non-whitespace character.
- `@NotEmpty`: string, collection, or array is non-empty.
- `@Positive`: number greater than 0.
- `@PositiveOrZero`: non-negative number.
- `@Size`: size bounds.
- `@Min` and `@Max`: integer bounds.
- `@Pattern`: matches regular expression.
- `@Email`: validates email format per provider.

Annotations declare constraints; a `Validator` or framework integration must execute them.

### 7.1. Triggering validation in Spring MVC

For example:

~~~java
@PostMapping("/accounts")
public ResponseEntity<?> create(
        @Valid @RequestBody CreateAccountRequest request) {
    // Process after request validation succeeds
    return ResponseEntity.ok().build();
}
~~~

With proper Spring MVC configuration, `@Valid` triggers validation for the request body. On error, the framework returns binding/validation errors before invoking controller logic under the normal flow.

Exact exceptions and method validation depend on Spring version, argument types, and configuration. Standardize error responses so the API has a stable contract.

### 7.2. Cascade validation

If an object contains nested objects, `@Valid` instructs the validator to recurse:

~~~java
public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderLineRequest> lines
) {}

public record OrderLineRequest(
    @NotBlank String productId,
    @Positive int quantity
) {}
~~~

Without cascade validation, constraints inside nested objects may not be checked when validating the parent object.

### 7.3. Cross-field validation

Some rules involve multiple fields:

- `startDate` must precede `endDate`.
- `fromAccount` differs from `toAccount`.
- At least one of `phone` or `email` must be provided.
- If `paymentMethod` is `CARD`, `cardToken` is required.

Class-level constraints, custom validators, or domain constructors can check these.

Avoid cramming complex rules into unreadable regexes or annotations. Business rules should have clear names, messages, and dedicated tests.

## 8. Domain validation and business validation

Domain validation protects values and objects from nonsensical states.

`Money` example:

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        if (amount == null || currency == null) {
            throw new IllegalArgumentException("Money is incomplete");
        }
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }
}
~~~

Business validation checks a command in business context:

~~~java
public TransferResult transfer(
        Account source,
        Account target,
        Money amount) {

    if (source.id().equals(target.id())) {
        throw new InvalidTransferException("Accounts must differ");
    }

    if (!source.currency().equals(amount.currency())) {
        throw new InvalidTransferException("Currency mismatch");
    }

    if (source.balance().compareTo(amount.amount()) < 0) {
        throw new InsufficientFundsException();
    }

    // Apply mutation inside an appropriate transaction
    return TransferResult.accepted();
}
~~~

This example lacks full production concurrency control. Checking balance and then writing must be guarded by transactions, atomic updates, or appropriate locking/versioning.

### 8.1. Domain invariants belong near the data

If `Money` can never be negative in the domain, enforce that rule inside `Money` rather than repeating it in every service.

If `OrderLine` quantity is always greater than 0, `OrderLine`'s constructor or factory should guard that invariant.

These rules should apply across all domain object creation paths, not just one controller.

### 8.2. Business rules can depend on time or external data

For example, expired coupons, exhausted quotas, or locked accounts are conditions that change over time.

Do not encode dynamic conditions into immutable types if they must be re-checked when executing commands. Distinguish:

- Values provably valid upon object creation.
- Conditions that must be checked against latest state.
- Conditions requiring verification from external services.

## 9. Fail-fast or collect multiple errors?

Not every situation should stop at the first error.

### 9.1. Fail-fast

Fail-fast stops immediately upon encountering an error that prevents safely continuing.

Suited when:

- JSON cannot be parsed.
- Required configuration is missing.
- Dependencies do not exist.
- Data types cannot be converted.
- A core invariant is violated, rendering subsequent steps meaningless.

For instance, if a request body cannot be parsed into a structure, there is no point validating business fields.

### 9.2. Collecting multiple errors

For forms, users usually want to see all invalid fields in a single submission:

~~~json
{
  "errors": [
    {
      "field": "email",
      "code": "INVALID_FORMAT",
      "message": "Email format is invalid"
    },
    {
      "field": "quantity",
      "code": "OUT_OF_RANGE",
      "message": "Quantity must be greater than 0"
    }
  ]
}
~~~

Collecting multiple errors reduces fix-and-retry loops. However, do not run every validator if an earlier failure makes downstream checks meaningless or unsafe.

### 9.3. Structured validation results

Instead of returning only a boolean, you can represent:

- Success carrying the normalized value.
- Failure carrying an error list with field paths, codes, and messages.
- System errors distinct from validation errors.

Conceptual model:

~~~text
ValidationResult<T>
    |
    +--> Valid(value)
    |
    +--> Invalid(errors[])
~~~

This helps callers separate fixable input errors from infrastructure or programming failures.

### 9.4. Do not turn exceptions into accidental API contracts

Internal exceptions can contain stack traces, table names, SQL, or sensitive details. Never return raw exceptions to clients.

Translate them into stable error codes and suitable messages. Internal logs can retain correlation IDs and technical root causes per security policy.

## 10. Canonicalizing data before creating domain objects

Some data needs canonicalization so equivalent representations are handled consistently.

Examples:

- Trim whitespace from emails or identifiers if policy allows.
- Uppercase country or currency codes.
- Normalize Unicode when comparing strings per policy.
- Convert timestamps to `Instant` or a canonical timezone.
- Standardize decimal scale and rounding mode.

~~~text
Raw value
   |
   v
Parse
   |
   v
Canonicalize
   |
   v
Validate canonical form
   |
   v
Create domain value
~~~

Exact ordering depends on data kind. Do not alter data in ways that change its meaning, such as stripping characters or changing case when values are case-sensitive.

Canonicalization should be defined as part of the contract, not an untested implicit side step.

## 11. Database constraints are the final guard for stored data

Application validation improves error messages and catches problems early. Yet multiple writers may write to the same database:

- Web APIs.
- Background workers.
- Batch imports.
- Admin tools.
- Other services.
- Operational scripts.

If rules are checked only in one controller, other write paths can bypass them.

Database constraints protect integrity at storage.

~~~sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    sku VARCHAR(64) NOT NULL UNIQUE
);
~~~

These constraints protect:

- `product_id` is unique.
- `quantity` is non-null and non-negative.
- `sku` is non-null and unique.

### 11.1. Database constraints and application validation serve different roles

| Layer | Role |
|---|---|
| API schema | Reject out-of-contract payloads |
| Domain type | Guard value invariants |
| Business service | Check context-dependent rules |
| Database constraint | Guard data across all writers |
| Concurrency control | Prevent concurrent transactions from breaking invariants |

Never remove database constraints just because the application validates. The two layers complement each other.

### 11.2. Check-then-act race condition

The following pattern breaks under concurrency:

~~~text
1. SELECT quantity
2. If quantity > 0, proceed
3. UPDATE quantity = quantity - 1
~~~

Two transactions can both read `quantity = 1`, both believe stock remains, and both decrement.

An atomic conditional update can be used:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42
  AND quantity > 0;
~~~

Check the updated row count. If 0, stock is depleted or no matching row exists.

For more complex invariants, use transaction isolation, row locks, version checks, or other concurrency mechanisms. Validating at the start of a request never replaces concurrency control.

### 11.3. Cross-row constraints

Standard `CHECK` constraints fit single-row conditions. An invariant such as total reservations across multiple rows not exceeding a quota may require:

- A quota table with atomic conditional updates.
- Unique/exclusion constraints if supported by the database and model.
- Triggers or stored procedures.
- Serializable transactions.
- Locking a parent row representing the invariant.

Choose database protections based on your specific engine and test them with concurrent transactions.

## 12. Validation in declarative pipelines

A pipeline can express validation steps as a chain of transformations:

~~~text
Request bytes
    |
    v
Decoder
    |
    v
Schema validator
    |
    v
Normalizer
    |
    v
Domain parser / smart constructor
    |
    v
Business validator
    |
    v
Authorization check
    |
    v
Transaction with concurrency control
    |
    v
Commit
    |
    v
Publish side effect
~~~

Each step has clear inputs and outputs. Downstream steps receive only data that met the preceding step's contract.

This structure can be implemented via:

- Middleware or request pipelines.
- Functional composition.
- Bean Validation and service layers.
- Type constructors.
- DSLs or rule engines.
- Constraint solvers.
- Database constraints.

Its declarative nature lies in describing validity conditions and letting validators/engines check them against the contract.

### 12.1. Keep validation free of side effects

A validator should return results or diagnostics. It should not send emails, create orders, deduct funds, or mutate external state.

If validation queries a database, clarify whether it is merely a pre-check or part of protecting an invariant inside a transaction. A pre-check outside a transaction can go stale.

### 12.2. Separate pure validation from infrastructure-dependent validation

Pure validation:

- Is the string empty?
- Is the amount positive?
- Is start date before end date?
- Are two IDs identical?

Infrastructure-dependent validation:

- Does the account exist?
- Does the coupon have remaining uses?
- Does the user have permission on the resource?
- Is current inventory sufficient?

Pure validation can run early; state-dependent validation runs inside transactions or appropriate services.

## 13. Invalid states in configuration and desired state

Configuration is also input data and must be validated before an engine applies it.

For example:

~~~yaml
worker:
  replicas: -3
  concurrency: 0
  retryLimit: -1
~~~

These values may be valid YAML syntax yet invalid per schema:

- `replicas` must be `>= 0` or `>= 1` depending on semantics.
- `concurrency` must be positive.
- `retryLimit` must be non-negative.

Desired-state configurations can also have cross-field invariants:

- If TLS is enabled, a certificate reference must be provided.
- If storage mode is persistent, a storage class must be specified.
- If `replicas > 1`, the workload must support shared state or proper partitioning.

Engines should validate configuration before creating or updating resources. In continuously reconciling systems, validation must apply to every new desired-state version as well.

### 13.1. Admission validation and runtime reconciliation

In orchestration platforms, configuration can pass through:

1. Parse manifest.
2. Validate schema.
3. Validate policies and resource relationships.
4. Store desired state.
5. Controller reads desired state.
6. Controller reconciles with actual state.

A structurally valid manifest is not guaranteed to succeed at execution: resource quotas, access permissions, or runtime dependencies may be unready.

Separating validation errors from reconciliation errors aids diagnosing the right stage.

## 14. Message and event schema validation

Messages from brokers are also untrusted data from a consumer's perspective. Producers may use different schema versions, have bugs, or send duplicates.

Consumers should check:

- Is the event type supported?
- Is the schema version readable?
- Are required fields present?
- Are IDs and timestamps valid?
- Does the payload match the event type?
- Does the message stay within size limits?

If a message is invalid:

- Record a structured error.
- Run no business side effects.
- Retry only transient failures.
- Route poison messages to a dead-letter queue per policy.
- Retain correlation/event IDs for investigation.

Never infinitely retry a schema-invalid message, because every attempt fails identically and can block partitions or queues.

## 15. Validation and authorization do not replace each other

A request can be completely valid in schema and domain yet still be unauthorized.

Examples:

- `orderId` exists.
- Order status is `PENDING`.
- `CancelOrder` command is structurally valid.
- The sender does not own the order and lacks administrative permissions.

Authorization must verify identity and access rights in the appropriate context. Never use validation messages to leak the existence of resources the caller has no permission to know about.

For permissions depending on resource state, consider race conditions between checking permissions and executing mutations.

## 16. Testing invalid-state detection

A solid test suite tests valid data, boundary data, and error paths.

### 16.1. Boundary tests

Construct payloads with:

- Missing required fields.
- `null` fields.
- Empty or whitespace-only strings.
- Wrong types.
- Negative numbers, 0, and extreme values.
- Unrecognized enums.
- Disallowed fields.
- Oversized or deeply nested payloads.

Verify parsers, schema validators, and error responses behave properly.

### 16.2. Domain type tests

For smart constructors:

- Valid values create objects.
- Boundary values behave properly.
- Invalid values cannot instantiate objects.
- Canonicalization produces deterministic results.
- Equality and serialization preserve semantics.

### 16.3. Property-based testing

Property-based testing generates many inputs to verify general properties.

For example, with `PositiveQuantity`:

- Every accepted value is greater than 0.
- Every value not greater than 0 is rejected.

With `Money`:

- Adding two amounts in the same currency preserves that currency.
- Adding different currencies without explicit conversion is disallowed.
- Rounding obeys defined policy.

This uncovers edge cases that hand-picked examples miss.

### 16.4. Fuzz testing

Fuzzing feeds randomized or mutated inputs into parsers and validators to uncover crashes, resource exhaustion, or unexpected code paths.

Test:

- Unusual Unicode.
- Very long strings.
- Deeply nested objects.
- Out-of-range numbers.
- Truncated or extra-byte payloads.
- Malformed data structures.

Validators must bound size and depth appropriately to prevent denial of service.

### 16.5. Concurrency tests

For invariants depending on current state:

- Initialize data near the threshold.
- Use barriers to coordinate two transactions.
- Have both read and attempt to write simultaneously.
- Verify only one succeeds or the invariant still holds.
- Verify deadlocks/serialization failures are handled properly.

Do not use fixed sleeps to orchestrate thread order; use synchronization primitives so tests are repeatable.

### 16.6. Schema evolution tests

Test:

- Old version payloads.
- New version payloads.
- New optional fields.
- Deprecated old fields.
- Enums with new values.
- Old consumers encountering unknown fields.
- Historical data migrations.

Schema validators should run under the deployed dialect/version and compatibility policy.

## 17. Designing actionable validation errors

A useful error helps callers understand:

- Which field or path failed?
- Which rule was violated?
- What is the stable error code?
- How can it be fixed?
- Is the error retryable?

Example:

~~~json
{
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "path": "items[2].quantity",
      "rule": "POSITIVE",
      "message": "Quantity must be greater than 0"
    },
    {
      "path": "currency",
      "rule": "SUPPORTED_VALUE",
      "message": "Currency code is not supported"
    }
  ],
  "correlationId": "req-82a1"
}
~~~

Never expose stack traces or internal SQL in responses. For errors involving sensitive data, do not echo entire input values.

### 17.1. Error classification

You can separate:

- Syntax errors: unparseable payload.
- Schema errors: wrong structure or type.
- Domain errors: meaningless value.
- State conflicts: current state forbids the operation.
- Authorization errors: insufficient permissions.
- Infrastructure errors: dependency or service unavailable.

Clear classification helps clients know whether to fix the payload, refresh state, request access, or retry later.

### 17.2. Validation errors are not system exceptions

Bad user data is usually a predictable business outcome, not an unexpected program bug.

Return `ValidationResult` or typed domain errors. Reserve unchecked exceptions for truly exceptional conditions and handle them at appropriate boundaries.

## 18. Common misconceptions

**"Successful JSON parsing means the request is valid."** Incorrect. Parsing checks syntax only; schemas and domain rules still need verification.

**"Using enums makes invalid states impossible."** Not completely. Enums bound values, yet `null`, deserialization errors, or invalid transitions can still happen.

**"Static typing eliminates the need for runtime validation."** Incorrect. External data only becomes a valid domain type after parsing and validation.

**"Frontend validation is enough."** Incorrect. Clients can be tampered with or bypassed; servers and databases must still enforce contracts.

**"Checking balance right before writing is enough."** Insufficient if another transaction can modify balance between the two operations. Use atomic updates, locking, versioning, or appropriate isolation.

**"Database constraints replace all application validation."** Incorrect. Constraints protect integrity but do not produce rich domain error messages or express all complex rules.

**"Fail-fast is always better than collecting errors."** Incorrect. Parsers or startup configs may need fail-fast; forms are usually much better served by returning all errors at once.

**"Annotations mean validators run automatically."** Incorrect. Frameworks or `Validator` instances must be invoked and configured properly.

**"Every error should be retried."** Incorrect. Schema failures and constraint violations do not fix themselves on retry; only transient errors or eligible concurrency conflicts should retry.

**"Checking once at request start guarantees invariants until commit."** Incorrect. State can change concurrently; verify and protect inside transactions.

**"Valid schema means the operation will succeed."** Incorrect. Permissions, current state, quotas, dependencies, and runtime resources can still block execution.

## 19. Workflow for detecting invalid states

When designing a command, message, or configuration, follow this sequence:

1. **Identify the boundary**: does data arrive from HTTP, files, queues, databases, or configs?
2. **Parse safely**: check syntax, size limits, and nesting depth.
3. **Validate schema**: required fields, types, enums, ranges, unknown fields, and versions.
4. **Canonicalize**: normalize data per published contract.
5. **Create domain types**: use constructors or factories guarding invariants.
6. **Validate business context**: check current state and business rules.
7. **Authorize**: verify subject permissions on the resource.
8. **Start an appropriate transaction**: read and write protected state.
9. **Control concurrency**: atomic updates, version checks, locks, or isolation.
10. **Commit before external side effects**: use outbox or appropriate workflows when needed.
11. **Return structured diagnostics**: separate fixable input errors, conflicts, permissions, and infrastructure errors.
12. **Test edge cases**: schemas, domain rules, concurrency, retries, and compatibility.

## Conclusion

Detecting invalid states before execution is central to declarative design. Schemas describe structure and value domains; type systems bound representable program states; validators and domain constructors transform untrusted data into values backed by clear contracts.

No single validation layer suffices for every scenario. Parsing checks syntax, schemas check structure, domain validation guards meaning, business validation checks current state, authorization checks permissions, and database constraints guard data across all writers. Conditions subject to concurrent changes must be protected with transactions and concurrency control.

Place validation at the right boundaries, use types to eliminate nonsensical states, return structured errors, and defer side effects until required conditions are verified. Testing both boundary data and concurrent interleavings enables engines to execute declarative specifications over controlled, predictable states.
