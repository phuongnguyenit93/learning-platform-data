# Type Constraints vs. Value Constraints vs. Business Rules

When describing data with types and schemas, we frequently encounter several kinds of conditions: a field must be a string, quantity must be greater than 0, an email must match a format, or a customer may only place an order when their account is active. These conditions look similar because any of them can reject data, yet they describe different aspects.

**Type constraints** define what kind or structure of value a data slot can hold. **Value constraints** restrict the concrete values accepted within that type. **Business rules** determine whether data or an action aligns with the meaning, policies, and state of the application domain.

The three layers can overlap. For instance, "quantity must be positive" can be expressed via a refinement type, a validator, or a database `CHECK` constraint. Choosing where to place a condition depends on its purpose, scope of use, data needed to evaluate it, and which layer can enforce it reliably.

## 1. Three questions to distinguish

Use the following three questions to classify a condition:

1. **Type:** What kind of value is it and what structure does it have? E.g., integer, string, an object with `id` and `quantity`, or a `Money` type.
2. **Value:** Does the specific value lie within the accepted domain? E.g., positive integer, string up to 100 characters, code from an allowed set.
3. **Business:** Is the value or action valid in the current context? E.g., account has sufficient balance, user is authorized to refund, product is still available for sale.

Example order request:

```json
{
  "customerId": "C1024",
  "quantity": 3,
  "currency": "VND",
  "shippingAddressId": "ADDR-8"
}
```

| Condition | Constraint category | Rationale |
| --- | --- | --- |
| `customerId` is a string | Type | Defines the kind of data. |
| `quantity` is an integer | Type | Distinguishes integers from strings or decimals. |
| `quantity > 0` | Value | Restricts the accepted integer range. |
| `currency` is in `VND`, `USD` | Value/contract | Restricts codes accepted by the API. |
| `customerId` must exist | Business/domain data | Requires looking up customer state. |
| Customer is allowed to buy this product | Business/authorization | Depends on policy and subject-resource relationship. |
| Product is in stock when reserving | Business/concurrent state | Depends on mutable state. |

A request can have valid types yet invalid values; valid types and values yet still violate business rules.

## 2. Type constraints define data shape and kind

A data *type* describes the set of values a variable, field, or expression can represent, together with valid operations on them in the language or schema.

For example:

```java
String customerId = "C1024";
int quantity = 3;
BigDecimal unitPrice = new BigDecimal("125000");
boolean active = true;
```

Here:

- `customerId` has type `String`.
- `quantity` has type `int`.
- `unitPrice` has type `BigDecimal`.
- `active` has type `boolean`.

The Java compiler can catch certain type errors before runtime, such as assigning a string into an `int` variable or calling a method that does not exist on the declared type.

### 2.1. Types can describe structure

An object or record type describes fields and each field's type:

```java
public record OrderItem(
    String productId,
    int quantity,
    BigDecimal unitPrice
) {}
```

This type requires `productId` to be `String`, `quantity` to be `int`, and `unitPrice` to be `BigDecimal`. It does not guarantee non-empty strings, positive quantities, or non-negative prices.

### 2.2. Types constrain allowable operations

If a variable has type `LocalDate`, the compiler and API help distinguish it from `String` or `BigDecimal`. Date operations can be expressed more clearly, preventing certain wrongly typed computations.

However, `LocalDate` only represents a calendar date. It does not assert that the date is a business day, a supported delivery date, or within a contract term.

### 2.3. Nominal types vs. structural types

Under **nominal typing**, two types are distinguished by declaration or type identity even when their internal representations match. For example, `CustomerId` and `OrderId` may both wrap strings yet represent distinct concepts.

Under **structural typing**, compatibility can rely on member structure. Two objects with matching shapes may be treated as compatible per language rules.

Each approach has trade-offs. Nominal types prevent confusing concepts sharing the same representation; structural types are convenient when working with shape-compatible data.

## 3. Value constraints restrict the valid domain inside a type

A type typically contains more values than the application domain wants to accept.

For example:

- `int` includes negative numbers, 0, and positive numbers.
- `String` can be empty, huge, or contain inappropriate characters.
- `BigDecimal` can represent negative numbers or unwanted scales.
- `LocalDate` can be a valid calendar date yet unsuitable for business rules.

A *value constraint* selects a subset of the type's domain.

```text
int
  |
  +---- all representable integers
          |
          v
      quantity > 0
          |
          +---- accepted positive integers
```

Example conditions:

- `quantity >= 1`.
- `discount` lies between 0 and 100.
- `name` length is between 1 and 80 characters.
- `currency` belongs to a set of supported codes.
- `postalCode` matches a specific market's pattern.
- `startDate` is not after `endDate`.

These conditions do not necessarily need database access or the current user. They can be evaluated solely from input values and the data contract.

### 3.1. Quantitative constraints

Common bounds include:

| Kind | Example |
| --- | --- |
| Minimum/maximum | `quantity >= 1`, `age <= 120` |
| Length | `name.length` from 1 to 80 |
| Collection size | List must contain at least one element |
| Precision/scale | Price has at most two decimal digits per contract |
| Cardinality | Choice set must contain exactly one element |

### 3.2. Value-set constraints

A field may accept only specific choices:

```json
{
  "type": "string",
  "enum": ["PENDING", "APPROVED", "REJECTED"]
}
```

This is the allowed value set in the schema. Yet a request sending `"APPROVED"` may still be invalid business-wise if the invoice has not been submitted for approval or the caller lacks approval authority.

### 3.3. Format constraints

A string may need to match a pattern or format, such as email, postal code, or standardized identifier.

Do not confuse "matches pattern" with "exists" or "permitted." A string shaped like an email does not prove the mailbox exists; a customer code matching a pattern does not prove the customer is registered.

## 4. Business rules depend on meaning and context

A *business rule* expresses a condition belonging to the application domain. It can depend on:

- Current state of an aggregate or resource.
- Identity, role, and permissions of the actor.
- Stored data or external services.
- Time, market, contract, or currently active policies.
- Transaction history or relationships among multiple objects.
- Actions that have already occurred or are occurring concurrently.

Examples:

- Only `ACTIVE` accounts may withdraw funds.
- Users may cancel an order only before it transitions to `SHIPPED`.
- VIP customers receive custom discount tiers.
- Products ship only to regions with delivery coverage.
- Order total cannot exceed remaining credit limit.
- An invoice can only be approved by someone with sufficient approval authority.

These rules typically require a domain model/service or policy layer to evaluate. Some conditions must also be guarded at the database or transaction level to prevent race conditions.

### 4.1. The same value can be valid in one context and invalid in another

Quantity `5` is a positive integer, so it passes basic type and value constraints. Yet:

- Product A has only 2 units left.
- Product B has a maximum limit of 4 units per customer.
- The current customer has purchasing restrictions.

Thus `quantity = 5` is rejected in those contexts even though type and general value domain are valid.

### 4.2. Rules can change over time

A policy may set a purchase limit to 5 today and 10 next month. The `int` data type does not change; the schema may also remain unchanged if the limit is an internal policy. Business rules change by version or effective date.

This is why dynamic policies should not all be hardcoded into static types or schemas.

## 5. Non-absolute boundaries: classifying by purpose and scope

A condition can be expressed across multiple layers. For example, `quantity > 0` can be described using:

- A `PositiveInt` refinement type.
- `@Positive` annotation in Java Bean Validation.
- JSON Schema `minimum: 1`.
- SQL `CHECK (quantity > 0)`.
- A check inside a domain constructor.

These representations complement one another. They do not necessarily replace each other because each layer protects a different boundary.

To decide where to place a check, ask:

1. Does this condition belong to the general data contract or domain-specific policy?
2. Can it be determined from values alone, or does it need state/context?
3. Which consumers need to know this condition?
4. Which layer can enforce it reliably across all write paths?
5. Does the condition vary over time or across tenants?
6. On violation, should it produce a type error, validation error, or business error?

## 6. Refinement types: describing a subset of a type

A refinement type describes a base type paired with a *predicate* that values must satisfy.

Conceptual example:

\[
PositiveInt = \{x \in Integer \mid x > 0\}
\]

`PositiveInt` is the set of positive integers. Every `PositiveInt` is an integer, though not every integer is a `PositiveInt`.

Refinement types express conditions close to the type, reducing repeated checks and clarifying data contracts. However, support depends on the language, compiler, and libraries.

### 6.1. Simulating refinements in Java with value objects

Java lacks general-purpose refinement types in its standard type system. Value objects can be built to allow constructing only valid values:

```java
public record PositiveQuantity(int value) {
    public PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "quantity must be greater than zero"
            );
        }
    }
}
```

Once instantiated, `PositiveQuantity` carries the contract that the inner value is positive, provided no access path breaks the invariant.

Usage:

```java
PositiveQuantity quantity = new PositiveQuantity(3);
```

If constructed with 0 or a negative number, the constructor rejects it. Any function receiving `PositiveQuantity` can rely on that invariant instead of re-checking it everywhere, though input boundaries still need validation.

### 6.2. Smart constructors

A smart constructor checks conditions before creating a value and can return a result type instead of throwing exceptions:

```java
public record EmailAddress(String value) {
    public static Optional<EmailAddress> parse(String raw) {
        if (raw == null || !looksLikeEmail(raw)) {
            return Optional.empty();
        }
        return Optional.of(new EmailAddress(raw));
    }
}
```

This example illustrates shape checking only; regex or `looksLikeEmail` does not prove an address exists. Smart constructors centralize value creation checks and clarify parse/validation outcomes.

### 6.3. Types can make invalid states harder to represent

Instead of using one string for multiple identifier kinds:

```java
void transfer(String sourceId, String targetId, String amount) { ... }
```

dedicated types can be defined:

```java
record AccountId(String value) {}
record Money(BigDecimal amount, Currency currency) {}

void transfer(AccountId source, AccountId target, Money amount) { ... }
```

This design reduces confusing fields that share `String` or `BigDecimal` representations. Still, value object constructors must guard invariants and `transfer` must check permissions, balance, and account status.

## 7. Static types and runtime validation have different responsibilities

Static types are checked by the compiler before the program runs. Runtime validation checks real data when receiving requests, reading files, deserializing, or accessing systems.

| Mechanism | Timing | Example catchable errors |
| --- | --- | --- |
| Static type checking | Compile time | Assigning `String` to `int`; calling method with wrong types. |
| Schema validation | When parsing/receiving data | Missing fields, wrong JSON types, values outside declared bounds. |
| Value object constructor | When instantiating objects | `PositiveQuantity(0)` rejected. |
| Domain validation | When handling use cases | Insufficient account balance or disallowed state. |
| Database constraint | When writing data | Unique key violation, foreign key violation, or check constraint violation. |

Compile-time type checking cannot guarantee incoming external JSON data is valid. The compiler does not know future request contents.

### 7.1. Deserialization is not complete validation

A JSON library can convert a string into a Java object if field types match. That does not guarantee:

- Strings are non-empty.
- Numbers fall within business ranges.
- Identifiers reference existing objects.
- The caller is authorized to perform the action.
- Data remains valid at write time.

Separate parse/decode from schema/value validation and domain validation so errors can be categorized accurately.

## 8. Java example: Bean Validation restricts values

Java Bean Validation allows declaring constraints on fields, properties, parameters, or objects using annotations and corresponding validators.

```java
public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderItemRequest> items,
    @NotNull @Pattern(regexp = "VND|USD") String currency
) {}

public record OrderItemRequest(
    @NotBlank String productId,
    @Positive int quantity,
    @DecimalMin("0.00") BigDecimal unitPrice
) {}
```

These annotations describe presence, format, and value-domain conditions. They do not verify that the customer exists or that the product is in stock.

A use case can follow up with domain checks:

```java
public Order placeOrder(CreateOrderRequest request, User actor) {
    Customer customer = customerRepository.findById(request.customerId())
        .orElseThrow(CustomerNotFoundException::new);

    authorization.requireCanOrder(actor, customer);

    return orderService.createWithAvailableInventory(customer, request.items());
}
```

Here, schema/DTO validation handles the input contract; the domain service checks state and executes the action. Inventory checks must be protected at the reservation point to avoid two concurrent requests consuming the same stock.

### 8.1. Class-level constraints for cross-field relationships

Some conditions compare multiple attributes, such as `startDate` not after `endDate`. A class-level constraint with a custom validator can be used:

```java
@ValidDateRange
public record BookingRequest(
    LocalDate startDate,
    LocalDate endDate
) {}
```

The validator reads both fields and evaluates their relationship. This condition can belong to the data contract or business logic depending on scope: if every API consumer must obey it, it can be request validation; if it depends on business calendars or booking policies, additional domain validation is required.

## 9. JSON Schema: types and value bounds in data contracts

JSON Schema describes shape and certain conditions over JSON. For example:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "customerId": {
      "type": "string",
      "minLength": 1
    },
    "quantity": {
      "type": "integer",
      "minimum": 1
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD"]
    }
  },
  "required": ["customerId", "quantity", "currency"],
  "additionalProperties": false
}
```

In this example:

- `type` describes kind and structure.
- `minimum` bounds numeric values.
- `minLength` bounds string length.
- `enum` restricts the choice set.
- `required` specifies properties that must be present.
- `additionalProperties` controls undeclared properties.

The schema can check these conditions without database access. It cannot verify whether the customer is active or whether inventory has sufficient stock.

### 9.1. Type, nullable, and missing must be distinguished

For JSON objects:

```json
{}
```

differs from:

```json
{ "note": null }
```

and differs from:

```json
{ "note": "" }
```

The first case has the property absent; the second has it present with value `null`; the third is an empty string. Schemas and API contracts must state what each case means.

In JSON Schema, `required` checks property presence. To allow `null`, the schema must permit the null type according to the appropriate dialect/keywords. Do not assume declaring a property automatically makes it required or nullable.

### 9.2. Formats are not always strictly enforced

Formats like `date-time` or `email` may be handled differently by validators depending on configuration and dialect. Check whether your validator enables format assertions. Even when enforced, format only checks shape/representation—not external business state.

## 10. SQL: column types, value constraints, and data relationships

Databases also distinguish column types from data constraints.

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id),
    FOREIGN KEY (order_id) REFERENCES orders(id),
    FOREIGN KEY (product_id) REFERENCES products(id)
);
```

Classification:

- `INTEGER`, `DECIMAL`, `BIGINT`: column data types.
- `NOT NULL`: forbids null values.
- `CHECK`: constrains values by expression.
- `PRIMARY KEY`: guarantees unique, non-null identity per database semantics.
- `FOREIGN KEY`: guarantees references point to valid records.

Database constraints protect integrity across all write paths, even when application code has bugs. Yet they do not replace all business rules, such as whether the caller is allowed to buy or which pricing policy is active.

### 10.1. `CHECK` has limited scope

`CHECK` usually suits single-row conditions or expressions supported by the database. Rules needing multi-row queries, external calls, or actor awareness may require other constraints, carefully designed triggers, or the application/domain layer.

Exact `CHECK` behavior—especially when expressions yield `UNKNOWN` due to null—depends on SQL semantics and the DBMS. To forbid nulls, combine `NOT NULL` instead of relying solely on `CHECK (value > 0)`.

### 10.2. Database constraints help handle race conditions

Checking in application code that `email` does not exist before inserting can race: two transactions both see `email` absent. `UNIQUE(email)` in the database protects the invariant at write time.

Applications can still check upfront for friendly errors, while the database constraint acts as the final guard for uniqueness.

## 11. Business rules and domain invariants

A domain invariant is a condition that must always hold for the valid state of an object or domain.

Examples:

- Account balance must not fall below the overdraft limit.
- A shipped order cannot revert to `DRAFT`.
- Total budget allocations cannot exceed the approved budget.
- An invoice can be paid only once.

Invariants can be guarded across multiple layers:

- Value objects prevent creating invalid values.
- Domain aggregates control state transitions.
- Application services coordinate use cases and authorization.
- Database constraints protect data against concurrent writes.
- Transactions or conditional updates protect conditions at commit time.

What matters is having an authoritative enforcement point. UI or API client checks only offer early feedback; they do not protect the system from forged requests or other processes writing data.

### 11.1. State-dependent rules are not mere data types

An order may have type `Order` and status enum `PENDING`, `PAID`, `SHIPPED`, `CANCELLED`. The enum bounds the representable status values.

However, the enum does not prevent invalid transitions. The rule "only `PAID` may transition to `SHIPPED`" must be enforced inside a domain transition or command handler.

```java
public void markShipped() {
    if (status != OrderStatus.PAID) {
        throw new InvalidOrderTransitionException(status, "SHIPPED");
    }
    status = OrderStatus.SHIPPED;
}
```

The enum ensures the status belongs to the declared value set; the domain method ensures transitions follow rules.

### 11.2. Authorization is a subject-and-resource rule

A request with valid types and in-bounds data may still be rejected because the sender lacks permission. Authorization needs a trusted actor, resource, action, and policy.

Never treat a client-sent `role: "ADMIN"` field as proof of authority. Permissions must come from a trusted security context or authoritative source and be checked server-side.

## 12. Choosing the right layer for each condition

| Condition | Typically appropriate layer | Rationale |
| --- | --- | --- |
| `quantity` is an integer | Type/schema | Describes data kind. |
| `quantity > 0` | Value object, schema, Bean Validation, DB `CHECK` | Value domain determinable from the data. |
| String has maximum length | Schema/DTO validation | Input contract limit. |
| `currency` in API-supported list | Schema if stable; domain/policy if dynamic | Depends on list scope and lifecycle. |
| `startDate <= endDate` | Cross-field validator or domain | Can be structural contract or domain rule. |
| Customer exists | Domain/application service, plus FK if stored relation needs guarding | Requires looking up domain data. |
| User allowed to edit profile | Authorization/policy | Depends on actor and resource. |
| Sufficient balance at withdrawal | Domain + transaction/conditional update | State changes concurrently. |
| Unique email | Early check and unique constraint | Must guard invariant against race conditions. |
| Order moves only `PAID` to `SHIPPED` | Domain transition and write-point check | Stateful transition rule. |

No single layer solves everything. The same condition may be checked early on the client, at the API boundary, and authoritatively guarded in the domain/database.

## 13. Avoiding two extremes in constraint design

### 13.1. Relying only on base types

If everything is `String`, `int`, or `BigDecimal`, code can accept many inappropriate values. Every call site must remember to check, leading to duplicated logic and missed checks.

For instance, using `String` for `CustomerId`, `OrderId`, and `CurrencyCode` makes passing arguments in the wrong order easy. Value objects or dedicated types help the compiler catch some mix-ups.

### 13.2. Cramming every policy into schemas or types

If a schema attempts to express every condition about permissions, inventory, limits, and external state, it grows complex and hard to reuse. Policy changes might force releasing new schemas even when payload structure has not changed.

Let schemas describe stable data contracts, value constraints restrict value domains, and domain/policy layers handle context-dependent conditions.

### 13.3. Repeating the same condition without a canonical source

If `quantity <= 10` is checked in the frontend, backend, batch jobs, and database with different values, behavior becomes inconsistent.

Identify the canonical rule source and distinguish UX-supporting checks from authoritative enforcement points. Schemas can be generated or validators reused where appropriate, yet the server/domain must still guard key invariants.

## 14. Designing data to express true meaning

Good data types not only prevent technical bugs; they clarify domain meaning.

### 14.1. Currency

Do not use `BigDecimal` alone for monetary values while omitting currency. `Money` usually needs both amount and currency:

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }
}
```

This type helps prevent directly adding two amounts in different currencies. Rules on scale, rounding, negative money, or transaction limits still need to be defined by domain and policy.

### 14.2. Units of measurement

A `double` can represent 5, yet does not say whether 5 is kilograms, meters, or liters. Unit-bearing types or dedicated value objects reduce unit conversion and comparison errors.

### 14.3. Null, optional, and default values

`null`, omitted fields, empty strings, and default values can carry distinct meanings. The API must specify:

- Is the field required or optional?
- If omitted, keep old value, use default, or error?
- If `null` is sent, clear the value?
- Are empty values valid?

Do not let frameworks apply defaults automatically without understanding their impact on contracts and updates.

## 15. Testing by constraint layer

Each layer has appropriate test techniques.

### 15.1. Type checking

- Compile with expected data types.
- Verify the API prevents mixing up identifiers if using nominal/value-object types.
- Use appropriate static analysis or compiler warnings.

### 15.2. Value constraints

Test:

- Minimum and maximum valid values.
- Values immediately below/above bounds.
- Empty strings, `null`, invalid patterns, or overly long strings.
- Unsupported enums.
- Cross-field relationships.
- Constructors or smart constructors rejecting invalid values.

### 15.3. Business rules

Test by state and context:

- Active and locked accounts.
- Users with and without permissions.
- In-stock and out-of-stock products.
- Allowed and disallowed state transitions.
- Policies before and after effective dates.
- Two concurrent requests competing for a resource.

### 15.4. Database constraints

Integration tests should confirm `NOT NULL`, `CHECK`, `UNIQUE`, and foreign keys are genuinely enforced by the database. Test race conditions with competing transactions; mocked repositories cannot prove constraint atomicity.

## 16. End-to-end example: money transfer

A transfer command can be modeled as:

```java
public record TransferCommand(
    AccountId source,
    AccountId destination,
    PositiveMoney amount,
    String reference
) {}
```

Constraint layers:

**Type:**

- `AccountId` is the account identifier type.
- `PositiveMoney` represents money with amount and currency, with positive amount.
- `reference` is a string.

**Value:**

- `reference` is non-empty and within length limits.
- `currency` belongs to system-supported currencies.
- `source` and `destination` must differ if the data contract can check it.

**Business:**

- Both accounts exist and are active.
- Actor has permission to transfer from the source account.
- Currencies between accounts match conversion policies.
- Available balance covers amount and fees.
- Transaction has not already been processed.

**Write-point protection:**

- Update balances via transactions/conditional updates.
- Guard non-negativity or overdraft limits with appropriate invariants and constraints.
- Use idempotency keys to handle retried requests.
- Record transfer entry and outbox event transactionally.

A type-valid and value-valid `TransferCommand` does not itself prove the transaction is allowed. The domain service must evaluate context, and execution must protect conditions at commit time.

## 17. Common misconceptions

| Misconception | More accurate view |
| --- | --- |
| `int` guarantees a positive quantity. | `int` permits negative numbers and 0; separate value constraints are needed. |
| Email-formatted string means mailbox exists. | Format checks shape only; verifying the address is a separate step. |
| Valid schema means the action is permitted. | Schemas lack full knowledge of permissions, state, and domain policies. |
| All conditions belong in the domain service. | Type conditions and structural contracts should be checked early at appropriate boundaries. |
| All business rules belong in the schema. | Rules depending on actor, state, or external services need domain/policy layers. |
| Enums prevent all invalid state transitions. | Enums restrict state values; domain logic controls transitions. |
| `@Positive` protects the database from all write paths. | Bean Validation runs only when invoked; database constraints guard other write paths. |
| Checking before insert guarantees unique email. | Two transactions can race; a database unique constraint is needed. |
| Refinement types replace authorization. | Refinements restrict values; permissions depend on actor, resource, and policy. |
| A validated value stays valid forever. | State can change; re-check and guard invariants at write time. |

## 18. Constraint design workflow

When modeling a field or action, follow these steps:

1. **Choose meaningful types:** identify appropriate primitives, records, enums, identifiers, or value objects.
2. **Define value domains:** minimum, maximum, length, pattern, enum, precision, or cross-field relationships.
3. **Separate context-dependent conditions:** actor, state, time, external data, and policy.
4. **Choose enforcement locations:** type/schema, DTO validator, value object, domain service, policy, or database.
5. **Identify the authoritative source:** which layer guards invariants across all write paths?
6. **Design errors:** distinguish wrong type, wrong value, business violation, lack of permission, and state conflict.
7. **Account for changes over time:** which policies need versions/effective dates?
8. **Test each layer:** boundary values, state, permissions, concurrency, and database constraints.
9. **Document the contract:** state null/missing/default semantics, units, currency, and applicability scope.

## Conclusion

Type constraints specify data kind and structure; value constraints select valid value domains within a type; business rules evaluate the meaning of data or actions in domain context. A value can pass the first two layers yet still be rejected due to state, permissions, or policy.

Good design uses types and value objects to clarify meaning, schemas/validators to check input contracts, domain/policy layers to protect contextual rules, and database constraints/transactions to preserve invariants at write time. Layers may repeat certain checks because they guard different boundaries. What matters is identifying the canonical rule source and final authority so declarative data remains both expressive and trustworthy.
