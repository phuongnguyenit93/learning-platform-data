# Primitive Types and Domain Types

In the type system of a Domain-Specific Language (DSL), a data type indicates what kind of value something is, which operations it can participate in, and where it can be used. **Primitive types** represent basic values such as integers, floating-point numbers, and boolean values. **Domain types** represent a meaningful concept in the domain that the DSL serves, such as customer ID, currency, product quantity, email address, order status, or time duration.

Distinguishing these two groups of types helps a DSL have both a simple computational foundation and the ability to express the meaning of data. A field `age: Integer` indicates the data is an integer; a field `CustomerId` indicates that the value is a customer identifier and cannot be arbitrarily used in place of an order ID. When modeled properly, the DSL compiler or checker can detect many errors before the program runs, and readers clearly understand what the data represents.

## 1. What Is a Primitive Type?

Primitive types are basic types provided by a programming language. In Java, primitive types include:

| Type | Meaning | Example |
|---|---|---|
| `byte` | 8-bit signed integer | `byte retryCount = 3;` |
| `short` | 16-bit signed integer | `short portOffset = 12;` |
| `int` | 32-bit signed integer | `int quantity = 5;` |
| `long` | 64-bit signed integer | `long timestamp = 1730000000L;` |
| `float` | 32-bit floating-point number | `float ratio = 0.5f;` |
| `double` | 64-bit floating-point number | `double temperature = 36.5;` |
| `char` | 16-bit UTF-16 code unit | `char initial = 'A';` |
| `boolean` | True or false value | `boolean enabled = true;` |

These types are suitable for basic operations and usually have a compact representation. They are a natural choice for values such as retry counts, enable/disable flags, or a loop counter, if domain semantics do not require additional rules.

However, primitive types mainly describe the form of representation. `int` does not tell whether the integer is an age, an area code, a quantity of goods, or a number of seconds. Two variables of the same `int` type can carry completely different meanings and the compiler cannot distinguish them on its own.

## 2. Reference Types and Wrapper Classes in Java

Java has wrapper classes corresponding to most primitive types:

| Primitive Type | Wrapper Class |
|---|---|
| `byte` | `Byte` |
| `short` | `Short` |
| `int` | `Integer` |
| `long` | `Long` |
| `float` | `Float` |
| `double` | `Double` |
| `char` | `Character` |
| `boolean` | `Boolean` |

Wrapper classes are reference types, can be used in generics, and can hold `null`. Java supports boxing and unboxing to automatically convert between primitive values and wrapper classes in many contexts:

```java
int count = 3;
Integer boxedCount = count; // boxing
int value = boxedCount;     // unboxing
```

This convenience does not mean the two kinds of types are identical. Unboxing a `null` value causes a `NullPointerException`; wrapper classes can also incur additional object and allocation overhead in some situations. In a DSL, a field that must always have a numeric value should be clearly distinguished from a field that can be absent.

For example, `int retryCount` usually represents an integer that always has a value, whereas `Integer retryCount` might use `null` to represent an undeclared state if the API allows it. However, using `null` for multiple different meanings easily causes confusion; it should be clearly specified when a value is missing, unknown, or not applicable.

## 3. Primitive Types in a DSL

A DSL usually needs a set of basic types to describe literals and properties. For example:

```text
service "catalog" {
    replicas = 3
    enabled = true
    timeoutSeconds = 30
    displayName = "Product Catalog"
}
```

The type checker can infer:

- `replicas` is an integer.
- `enabled` is a boolean.
- `timeoutSeconds` is an integer.
- `displayName` is a string.

Primitive types provide the foundation for expressions and operations. A DSL can support addition, subtraction, comparison, logic, string concatenation, or other operations depending on its purpose. However, the fact that two fields share the integer type does not mean they are interchangeable. `replicas` and `timeoutSeconds` may both be stored as `int`, yet adding a timeout duration to a replica count is a meaningless operation in the domain.

Therefore, primitive types should be treated as the basic representation layer. When a value has its own meaning or rules, domain types help elevate how it is modeled.

## 4. What Is a Domain Type?

A domain type is a type defined to represent a concept in a specific domain. It can be:

- **Value object:** a value defined by its content, such as `Money`, `EmailAddress`, or `DateRange`.
- **Entity:** an object with its own identity and lifecycle, such as `Customer`, `Order`, or `Product`.
- **Enumeration:** a finite set of values, such as `OrderStatus` or `PaymentMethod`.
- **Composite type:** a structure consisting of multiple related components, such as `Address` containing street, city, and postal code.
- **Unit-representing type:** `Duration`, `Distance`, `Temperature`, or `Quantity`.

Domain types add meaning that primitive types cannot express. For example, `CustomerId` and `OrderId` may both hold a UUID, but they represent two different kinds of identifiers. A well-typed API will prevent accidentally passing an order ID where a customer ID is required.

## 5. The Primitive Obsession Problem

Primitive obsession is the overuse of primitive types or general-purpose strings to represent domain concepts that have distinct meaning. For example:

```java
void transfer(String fromAccount, String toAccount, double amount) {
    // Perform money transfer
}
```

This signature does not tell which string is the source account and which is the destination account; what currency `amount` uses; whether negative values are valid; or how monetary precision is handled.

It can be improved with domain types:

```java
void transfer(
    AccountId fromAccount,
    AccountId toAccount,
    Money amount
) {
    // Perform money transfer
}
```

The new signature expresses the meaning more clearly. `Money` can validate the amount and currency, while `AccountId` distinguishes account identifiers from other strings.

Not every primitive variable needs to be wrapped in its own class. A local counter variable used only in a loop can simply remain `int`. Domain types are especially useful when a value crosses module boundaries, appears in an API, has validation rules, units, or specific operations, or is easily confused with another value sharing the same representation.

## 6. Value Objects and Invariant Rules

A value object is an object defined by the values of its attributes, usually without an independent lifecycle identity. It is suitable for representing domain concepts such as money, email, quantity, or date range.

For example, an email type can validate data upon creation:

```java
import java.util.Objects;

public record EmailAddress(String value) {
    public EmailAddress {
        Objects.requireNonNull(value, "value");
        if (value.isBlank() || !value.contains("@")) {
            throw new IllegalArgumentException("Invalid email address");
        }
    }
}
```

This is a simple check to illustrate protecting invariants. A real system may need more appropriate email validation rules. The important point is that once an `EmailAddress` is successfully created, other components can rely on the contract that the value has passed basic checks.

With records, Java automatically provides `equals`, `hashCode`, and component-based accessors. This fits immutable value objects. If a value needs to change, a new value object is typically created rather than mutating the existing object.

## 7. Domain Types for Identifiers

Identifiers are often stored as `long`, `UUID`, or `String`. If the same type is used directly for every kind of ID, it is easy to pass the wrong one:

```java
void cancelOrder(long orderId) { }

long customerId = 1001L;
cancelOrder(customerId); // Still compiles even though the wrong ID kind is passed
```

Dedicated types can be created:

```java
import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        if (value == null) {
            throw new IllegalArgumentException("OrderId is required");
        }
    }
}

public record CustomerId(UUID value) {
    public CustomerId {
        if (value == null) {
            throw new IllegalArgumentException("CustomerId is required");
        }
    }
}

void cancelOrder(OrderId orderId) { }
```

Now, a `CustomerId` cannot be passed to `cancelOrder` without an explicit conversion. Dedicated ID types are especially useful in query DSLs, relationship definitions, configurations, and business APIs.

A domain identifier does not have to use UUID. It can wrap `long`, `String`, or another type. The internal representation can change without exposing that detail across the entire program.

## 8. Domain Types for Money and Measurements

### 8.1. Money

Money is a classic example showing that a primitive type is insufficient to express meaning. `double` should not be used arbitrarily for monetary calculations because floating-point numbers cannot accurately represent many decimal fractions.

Java provides `BigDecimal` to represent exact base-10 decimals. A `Money` type can be created to hold both amount and currency:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(amount.add(other.amount()), currency);
    }
}
```

This type prevents directly adding two monetary amounts of different currencies. In real applications, rounding rules, decimal scale, taxes, exchange rates, and handling of negative amounts according to business rules must also be defined. Those rules should belong to the contract of the domain type or the related business service.

When constructing `BigDecimal`, decimal strings such as `new BigDecimal("0.1")` should be used rather than `new BigDecimal(0.1)`, because the input `double` value may already carry binary rounding error.

### 8.2. Measurements and Units

A value `double distance = 5.0` does not tell whether the unit is meters, kilometers, or miles. If a DSL supports measurement calculations, units must be represented explicitly:

```text
distance = 5 km
elapsed = 30 s
```

A model can store a normalized value along with its unit:

```java
public enum LengthUnit {
    METER,
    KILOMETER
}

public record Length(double value, LengthUnit unit) {
    public Length {
        if (!Double.isFinite(value) || value < 0) {
            throw new IllegalArgumentException("Length must be finite and non-negative");
        }
    }

    public double inMeters() {
        return switch (unit) {
            case METER -> value;
            case KILOMETER -> value * 1000.0;
        };
    }
}
```

This is a simple model. For scientific or financial systems requiring high precision, appropriate numeric types and conversion rules must be chosen. The key point is not to compare or add values of different units unless a conversion has been defined.

## 9. Enums and Domain Value Sets

When a property accepts only a finite set of values, an enum is usually clearer than a string:

```java
public enum OrderStatus {
    DRAFT,
    PENDING_PAYMENT,
    PAID,
    SHIPPED,
    DELIVERED,
    CANCELLED
}
```

If `String status` is used, unintended values such as `"PAID"`, `"paid"`, `"Payed"`, or `"DONE"` can appear. An enum restricts choices and gives IDEs the ability to suggest valid values.

However, an enum only restricts the set of values; it does not automatically ensure every state transition is valid. For example, an order cannot transition directly from `DRAFT` to `DELIVERED` if the workflow requires payment and shipping first. State transition rules need to be checked separately.

In a DSL, an enum can be represented with a literal:

```text
order.status = PAID
```

The name resolver confirms `PAID` belongs to `OrderStatus`. If the DSL allows enum values to be written as strings, it must specify how to distinguish ordinary strings from enum constant names.

## 10. Structured Types and Composite Domain Types

A domain concept often consists of multiple properties. For example, an address can consist of street, city, province, and postal code:

```java
public record Address(
    String street,
    String city,
    String province,
    String postalCode
) {
    public Address {
        if (street == null || street.isBlank()) {
            throw new IllegalArgumentException("Street is required");
        }
        if (city == null || city.isBlank()) {
            throw new IllegalArgumentException("City is required");
        }
    }
}
```

In a DSL, instead of declaring four separate strings in multiple places, users can write:

```text
customer.address {
    street = "12 Nguyen Hue"
    city = "Ho Chi Minh City"
    province = "Ho Chi Minh City"
    postalCode = "700000"
}
```

The `Address` model groups related fields and can enforce shared rules. Structured types help a DSL represent nested data and avoid duplicating validation logic.

## 11. Domain Types and Entities

An entity is an object with a stable identity and its own lifecycle. Two entities with the same attributes can still be two different objects because their IDs differ. For example, two customers with the same name and address are still two different `Customer` instances if their customer IDs differ.

Value objects are typically compared by value; entities are typically identified by ID. This distinction affects how a DSL handles references:

```text
order.customer = CustomerId("C-104")
```

A reference to a customer should be resolved to the corresponding entity or a domain reference type, rather than copying all customer data into the order.

In DSL design, not every structure needs to be an entity. A `Money` or `Address` can usually be a value object; an `Order` with its own lifecycle and identity is typically an entity.

## 12. Primitive Types, Domain Types, and the DSL Type System

A DSL can define a layered type system:

1. **Primitive types:** `Integer`, `Decimal`, `Boolean`, `String`, `Date`, `Instant`.
2. **Domain types:** `OrderId`, `Money`, `EmailAddress`, `Quantity`, `Address`.
3. **Composite types:** lists, sets, maps, records, or optional types.
4. **Reference types:** references to other objects or declarations in the domain model.

Example hypothetical type declarations:

```text
type OrderId = UUID

type Money {
    amount: Decimal
    currency: CurrencyCode
}

entity Order {
    id: OrderId
    total: Money
    status: OrderStatus
}
```

Here, `UUID` and `Decimal` are underlying types; `OrderId` and `Money` are domain types; `Order` is an entity. Exact syntax depends on the DSL, but the type system must clearly specify the relationship between underlying types and domain types.

## 13. Type Compatibility and Conversion

Two types having the same storage representation does not mean they are compatible. `OrderId` and `CustomerId` may both hold a `UUID`, but they should be treated as two distinct types. Similarly, `Meters` and `Seconds` may both store floating-point numbers, but they cannot be added directly.

A DSL type system needs to specify:

- **Exact compatibility:** two expressions of the same type can be used where that type is required.
- **Subtype compatibility:** a subtype can be used where a supertype is needed if the model supports subtyping.
- **Implicit conversion:** whether the DSL allows automatic type conversion in safe cases.
- **Explicit conversion:** the writer must request a conversion when there is a risk of losing information or changing meaning.
- **Operations between domain types:** which additions, comparisons, or combinations are allowed for each type.

For example, converting `Integer` to `Decimal` may be considered safe in a DSL if no information is lost under its arithmetic conventions. Converting `Decimal` to `Integer` may lose the fractional part, so it should require an explicit conversion or be rejected.

With domain types, conversions must preserve meaning. Converting `Money` from USD to VND is not simply changing the currency label; it requires an exchange rate and effective timestamp. Converting `Duration` from minutes to seconds can be safe if the rules and precision are defined.

## 14. Missing Values, Null, and Optional Types

A field missing from a DSL document can carry several meanings:

- The user wants to use a default value.
- The value is unknown at the time of declaration.
- The property does not apply to this object.
- The user intentionally clears the value.

All cases should not be collapsed into `null` without a convention. A DSL can support optional types such as `Optional<T>` or dedicated syntax:

```text
middleName: Optional<String>
```

In Java, `Optional<T>` is usually suitable for return values that may be absent; it does not necessarily have to be used for every field and property. In a domain model, explicit types such as `OptionalValue<T>`, `Unknown<T>`, or dedicated states can be used if distinguishing `missing`, `null`, `unknown`, and `not applicable` is necessary.

If `null` is used, it must be clearly defined how the type checker and runtime handle it. An operation on a potentially absent value needs rules such as rejecting it, propagating the missing state, using a default value, or requiring a prior check.

## 15. Primitive Types in Java Generics and Collections

Java generics do not directly accept primitive types as type arguments. For example:

```java
List<Integer> quantities = new ArrayList<>();
quantities.add(3);
```

Here `Integer` is used, not `int`. Java performs autoboxing when adding primitive values. With arrays, primitive types can be used directly:

```java
int[] quantities = {3, 5, 8};
```

This difference affects mapping DSL types to Java. A list of integers can be represented with `List<Integer>`, while high-performance arrays can use `int[]`. With domain types, `List<OrderId>` or `List<Money>` can be used to preserve the meaning of each element.

`List<Object>` should not be used for all DSL values if specific typing is possible. Specific types enable the compiler to check elements, IDEs to suggest appropriate operations, and unsafe casts to be reduced.

## 16. Parsing Literals and Mapping Types from Syntax

When the parser reads literals, the system must convert tokens into appropriately typed values. For example:

| DSL Syntax | Model Type | Java Example |
|---|---|---|
| `42` | `Integer` | `Integer.valueOf(42)` |
| `3.14` | `Decimal` | `new BigDecimal("3.14")` |
| `true` | `Boolean` | `Boolean.TRUE` |
| `"hello"` | `String` | `"hello"` |
| `2026-11-15` | `Date` | `LocalDate.parse(...)` |
| `10 km` | `Length` | `new Length(10, KILOMETER)` |
| `C-104` in a customer ID position | `CustomerId` | `new CustomerId(...)` |

The parser can recognize literal syntax, while the semantic analyzer determines the target type based on context. For example, the string `"C-104"` by itself is just a `String`; when assigned to the `customerId` field, the system can validate its format and convert it to `CustomerId`.

Every string that looks like an ID should not be automatically turned into a domain type. Conversion should rely on the target type or explicit syntax to avoid incorrect guesses.

## 17. Domain Types and Validation

Data types and validity checks are related but not identical. A value can have the right type yet violate domain rules.

| Value | Type | Type-valid? | Applicable Domain Rule |
|---|---|---|---|
| `-3` | `Integer` | Yes | Quantity must be greater than 0 |
| `0` | `Money` | Yes | A specific transaction may not allow zero amount |
| `"abc"` | `EmailAddress` upon creation | Can be rejected at instantiation | Must match email format policy |
| `PAID` | `OrderStatus` | Yes | May only transition to `PAID` after payment confirmation |
| `5 km` | `Length` | Yes | Delivery distance must be within service limits |

Type checking verifies that a value is used in the right kind of place. Invariant checking or business rule validation verifies whether that value is permitted in the current context. For example, `-3` is still a valid integer type-wise, but not a valid item quantity.

Static checks should be performed whenever possible, such as field types and literal types. Conditions depending on runtime data, permissions, current state, or external services must be validated at execution time.

## 18. Guidelines for Choosing Between Primitive Types and Domain Types

It is not necessary to create a separate class for every variable. Consider a domain type when one or more of the following hold:

- The value has clear business meaning and is easily confused with another type.
- The value has specific units, precision, or conversion rules.
- The value has invariants that must be protected upon creation.
- The value appears in a public API or crosses multiple modules.
- Valid operations on the value differ from basic operations.
- A stable identifier or reference to a domain object is needed.
- The DSL needs to display type names close to the language of domain experts.

Keep primitive types when the value only serves simple local calculations, has no distinct meaning to protect, and creating a wrapper would only make the API heavier.

## 19. Comprehensive Example: Order Model

A sales DSL might declare:

```text
entity Order {
    id: OrderId
    customer: CustomerId
    quantity: Quantity
    total: Money
    status: OrderStatus
    deliveryAddress: Address
}
```

The corresponding Java model can use records and enums:

```java
public record OrderId(String value) { }
public record CustomerId(String value) { }

public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}

public enum OrderStatus {
    DRAFT,
    PENDING_PAYMENT,
    PAID,
    SHIPPED,
    CANCELLED
}

public record Order(
    OrderId id,
    CustomerId customer,
    Quantity quantity,
    Money total,
    OrderStatus status,
    Address deliveryAddress
) { }
```

Here:

- `OrderId` and `CustomerId` distinguish two kinds of identifiers.
- `Quantity` protects the positive quantity invariant.
- `Money` carries both amount and currency.
- `OrderStatus` restricts valid statuses.
- `Address` groups address fields into a single domain concept.
- `Order` is an entity with an identity and lifecycle.

The model can be constructed from a DSL document after the parser analyzes the structure, the name resolver links IDs, and the semantic checker verifies types and domain rules. The runtime can then use the validated model to execute order operations.

## 20. Design Principles for a DSL Type System

A type system that effectively combines primitive types and domain types should follow these principles:

- **Use primitive types for basic data:** counts, boolean flags, and simple local calculations.
- **Give domain names to meaningful values:** `OrderId` is clearer than `String`, `Money` is clearer than `double`.
- **Protect invariants:** validate values in constructors or factories so objects are valid as soon as they are created.
- **Separate identifiers from display values:** names and IDs serve different roles.
- **Specify units and precision:** avoid adding or comparing values of different units without conversion.
- **Restrict choice sets:** use enums or variant types when the domain has a defined set of values.
- **Design missing states explicitly:** distinguish default, unknown, not applicable, and empty/null values when the business requires it.
- **Apply static and runtime checks in the right places:** the compiler checks type relationships; the runtime checks actual data and state.
- **Keep DSL mappings consistent:** literals, fields, Java types, and serializers must all interpret a domain type under a single contract.
- **Avoid overusing wrappers:** create a domain type only when it brings real meaning, rules, or control benefits.

Primitive types provide the basic building blocks for computation; domain types place those blocks into the proper business context. A DSL that uses both judiciously can express data clearly, control operations, prevent passing the wrong values, and bring important rules close to where data is created. As a result, the type system not only helps the parser and compiler verify programs, but also becomes part of the domain model that DSL users can understand and trust.
