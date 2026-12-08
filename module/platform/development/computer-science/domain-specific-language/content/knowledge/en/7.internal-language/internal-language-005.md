# Leveraging Java's Type System

When building an embedded Domain-Specific Language (embedded DSL) in Java, Java's type system is an important tool for turning many DSL rules into constraints verified right at compile time. Instead of leaving every construct as raw strings and checking everything at runtime, a DSL API can use classes, interfaces, enums, generics, records, and lambdas to represent domain concepts. The Java compiler then helps detect type mismatches, missing data, invalid operations, or wrong object types being passed.

Leveraging the type system does not mean trying to encode every business rule into data types. Conditions that depend on live data, time, user permissions, or external systems still must be checked at runtime. The goal is to shift errors that can be caught early into compilation while keeping the DSL readable and natural for its users.

Examples in this article use modern Java syntax, primarily Java 17 and above where `record` and `sealed interface` are available. The `switch` example with pattern matching on sealed types requires Java 21 or later; on Java 17, a chain of `instanceof` checks can be used instead. Foundational ideas such as interfaces, enums, generics, and lambdas also apply to older Java versions with corresponding class declarations.

## 1. Why Does the Type System Matter for Embedded DSLs?

An embedded DSL is typically implemented as a library API. Users write DSL programs using Java syntax itself, while the methods and types provided by the library form the domain vocabulary.

For example, a simple API might allow writing:

```java
Order order = orderService.find(orderId);

if (order.status() == OrderStatus.PENDING_PAYMENT) {
    paymentService.requestPayment(order);
}
```

If the DSL only accepted strings like `"PENDING_PAYMENT"`, typos or nonexistent status names might only be caught at runtime. Using `OrderStatus` as an enum lets the compiler restrict allowed values and enables IDEs to suggest valid constants.

The type system brings several benefits:

- **Early error detection:** a `Customer` cannot be passed to a method expecting an `Order` if the API is properly typed.
- **Better API discoverability:** IDEs can suggest valid methods, types, and values.
- **In-code documentation:** method signatures express inputs and results.
- **Structural reuse:** generics let you write shared components while preserving concrete types.
- **Restricting invalid states:** domain types and staged APIs can prevent certain invalid operations right at compile time.
- **Safer refactoring:** renaming or changing types is generally flagged by the compiler and IDE at affected call sites.

## 2. Using Domain Types Instead of Primitives

A common design mistake is representing all data with `String`, `int`, `long`, or `double`. That is easy to start with, yet loses domain meaning. A string could be an order ID, customer ID, email, or product name; the compiler cannot distinguish them if all are `String`.

You can create dedicated types to express the meaning of data:

```java
import java.util.UUID;

record OrderId(UUID value) {
    public OrderId {
        if (value == null) {
            throw new IllegalArgumentException("OrderId must not be null");
        }
    }
}

record CustomerId(UUID value) {
    public CustomerId {
        if (value == null) {
            throw new IllegalArgumentException("CustomerId must not be null");
        }
    }
}
```

Both types wrap a `UUID`, yet they cannot be passed interchangeably by mistake:

```java
void cancelOrder(OrderId orderId) {
    // Handle order cancellation
}

OrderId orderId = new OrderId(UUID.randomUUID());
CustomerId customerId = new CustomerId(UUID.randomUUID());

cancelOrder(orderId);     // Valid
// cancelOrder(customerId); // Compile error
```

Domain types such as `OrderId`, `CustomerId`, `EmailAddress`, `Quantity`, or `Money` help a DSL API express meaning rather than merely storage representation. They are also an appropriate place to put basic validations that can run when creating a value.

### 2.1. Encapsulating Values with Units

Do not use `double` for currency or unitless integers for durations. A `Money` type can hold both the amount and currency while validating additions:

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

When a DSL API accepts `Money`, users cannot accidentally pass a string or a timestamp where currency is expected. Checking that two values share the same currency is a runtime check because the concrete currency is only known when data is present. Types clarify structure, while value-compatibility rules are still enforced at runtime.

## 3. Using Enums and Sealed Types to Constrain Choices

### 3.1. Enums for Finite Value Sets

When a concept has a fixed set of choices, an `enum` is usually a good fit:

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

An API can accept `OrderStatus` instead of strings:

```java
boolean canShip(OrderStatus status) {
    return status == OrderStatus.PAID;
}
```

Enums prevent typos and make the list of options explicit. However, an enum only guarantees that a value belongs to the declared set. It does not by itself enforce valid state transitions; for instance, moving from `DRAFT` to `DELIVERED` still requires separate validation rules.

### 3.2. Sealed Interfaces for Controlled Variants

When a concept has a fixed set of variants carrying different data, a sealed interface paired with records can express the structure cleanly:

```java
sealed interface PaymentMethod
        permits CardPayment, BankTransfer {
}

record CardPayment(String token) implements PaymentMethod {
}

record BankTransfer(String bankCode, String accountNumber)
        implements PaymentMethod {
}
```

A method can accept any supported payment method:

```java
void charge(PaymentMethod method, Money amount) {
    switch (method) {
        case CardPayment card -> chargeCard(card, amount);
        case BankTransfer bank -> chargeBank(bank, amount);
    }
}
```

With a closed set of subtypes, the compiler can check exhaustiveness in `switch` expressions when using appropriate pattern matching. Sealed types are useful when a DSL needs a well-managed set of variants, such as data sources, payment methods, or condition kinds. If external plugins need to freely add new variants, a regular open interface may be more suitable.

## 4. Using Generics to Preserve Types Across a DSL API

Generics allow an API to work uniformly across many data types while keeping concrete types intact. If a query DSL returns `Object`, users must cast and may hit runtime errors. Generics preserve the exact result type:

```java
public interface Repository<T, ID> {
    T findById(ID id);
    void save(T entity);
}

Repository<Order, OrderId> orders = orderRepository;
Order order = orders.findById(orderId);
```

Here, `T` represents the entity type and `ID` is the corresponding identifier type. An order repository will not accept a `CustomerId` if declared with `OrderId`.

### 4.1. Generics in DSL Expressions

A filtering DSL can parameterize fields and conditions by type:

```java
import java.util.function.Predicate;

record Field<T, V>(String name) {
}

record ConditionExpression<T>(Predicate<T> test) {
    public boolean matches(T value) {
        return test.test(value);
    }
}
```

A fuller API can define comparisons based on the value type:

```java
public interface ComparableField<T, V extends Comparable<V>> {
    V get(T source);

    default ConditionExpression<T> greaterThan(V expected) {
        return new ConditionExpression<>(source ->
            get(source).compareTo(expected) > 0
        );
    }
}
```

With `ComparableField<Order, Integer>`, the comparison parameter type stays tied to the field. To compare `Money`, a DSL should define a comparator that accounts for currency and domain rules rather than assuming all monetary values are directly comparable; the example above merely illustrates the generic mechanism.

### 4.2. Constraining Types with Bounded Type Parameters

Generics can be bounded to accept only types satisfying a contract:

```java
interface Identifiable<ID> {
    ID id();
}

interface Store<T extends Identifiable<ID>, ID> {
    T find(ID id);
}
```

`T extends Identifiable<ID>` requires entities to expose an identifier of type `ID`. This constraint lets a DSL or framework work with many entity types without unsafe casts to a common base class.

## 5. Using Lambdas and Functional Interfaces for Domain Rules

Java provides functional interfaces such as `Predicate<T>`, `Function<T, R>`, `Consumer<T>`, and `Supplier<T>`. They are very useful when a DSL needs to let users pass conditions or actions as lambdas.

Example of an order-checking rule:

```java
import java.util.function.Predicate;

Predicate<Order> highValueOrder = order ->
    order.total().amount().compareTo(new BigDecimal("2000000")) >= 0;
```

To make the API read closer to the domain, you can define custom functional interfaces:

```java
@FunctionalInterface
interface RulePredicate<T> {
    boolean matches(T value);
}

record RuleDefinition<T>(String name, RulePredicate<T> rule) {
    public boolean evaluate(T value) {
        return rule.matches(value);
    }
}
```

Users can declare:

```java
RuleDefinition<Order> freeShipping = new RuleDefinition<>(
    "free-shipping",
    order -> order.total().amount()
        .compareTo(new BigDecimal("2000000")) >= 0
);
```

The generic `RulePredicate<Order>` ensures the condition receives an `Order`. Passing a lambda that accesses a property belonging only to `Customer` causes the compiler to catch the type error when the expression does not match.

### 5.1. Separating Conditions from Actions

A DSL can represent conditions and actions with two distinct functional types:

```java
@FunctionalInterface
interface Condition<T> {
    boolean test(T context);
}

@FunctionalInterface
interface Action<T> {
    void execute(T context);
}

record Rule<T>(
    String name,
    Condition<T> condition,
    Action<T> action
) {
    public void apply(T context) {
        if (condition.test(context)) {
            action.execute(context);
        }
    }
}
```

Example:

```java
Rule<Order> markPriority = new Rule<>(
    "priority-order",
    order -> order.total().amount()
        .compareTo(new BigDecimal("5000000")) >= 0,
    order -> order.markPriority()
);
```

This separation clarifies the rule's input and the effect executed when the condition holds. For critical business systems, `void` can be replaced with a result type such as `Decision` or `Result<T, E>` to represent errors and rejections explicitly.

## 6. Using Types to Guide DSL Construction Order

An ordinary builder may allow calling `build()` before required fields are supplied, discovering the error only at runtime. Staged interfaces (a staged builder) can expose only the operations valid at each step.

Example of a pipeline-building DSL requiring users to supply name, source, target, and retry count before completion:

```java
public record Pipeline(
    String name,
    String source,
    String target,
    int retries
) {}

interface PipelineStart {
    PipelineNamed name(String value);
}

interface PipelineNamed {
    PipelineSource source(String value);
}

interface PipelineSource {
    PipelineTarget target(String value);
}

interface PipelineTarget {
    PipelineOptions retries(int value);
}

interface PipelineOptions {
    Pipeline build();
}

final class Pipelines {
    static PipelineStart pipeline() {
        return new Builder();
    }

    private static final class Builder implements
            PipelineStart, PipelineNamed, PipelineSource,
            PipelineTarget, PipelineOptions {
        private String name;
        private String source;
        private String target;
        private int retries;

        public PipelineNamed name(String value) {
            this.name = value;
            return this;
        }

        public PipelineSource source(String value) {
            this.source = value;
            return this;
        }

        public PipelineTarget target(String value) {
            this.target = value;
            return this;
        }

        public PipelineOptions retries(int value) {
            this.retries = value;
            return this;
        }

        public Pipeline build() {
            if (retries < 0) {
                throw new IllegalArgumentException("retries must be >= 0");
            }
            return new Pipeline(name, source, target, retries);
        }
    }
}
```

Users write:

```java
Pipeline pipeline = Pipelines.pipeline()
    .name("daily-import")
    .source("orders")
    .target("warehouse")
    .retries(3)
    .build();
```

After calling `pipeline()`, the return type only exposes `name`. After `name`, the API returns `PipelineNamed`, which only offers `source`, and similarly for the remaining steps. Consequently, calling `build()` too early or skipping a required step will not compile.

A staged builder is useful when operation order is an important part of the DSL. However, each stage increases the number of interfaces and API complexity. If fields can be declared in multiple orders or most are optional, a standard builder with build-time validation may be easier to understand.

## 7. Using Result Types to Represent Failure

A method that returns `null` or throws exceptions for every situation can make it hard for users to understand which outcomes are expected. A DSL can use result types to represent success and failure.

Simple example:

```java
sealed interface ValidationResult
        permits Valid, Invalid {
}

record Valid() implements ValidationResult {
}

record Invalid(String message) implements ValidationResult {
}
```

A validator can return `ValidationResult`:

```java
ValidationResult validate(Order order) {
    if (order.items().isEmpty()) {
        return new Invalid("Order must contain at least one item");
    }
    return new Valid();
}
```

The result type forces callers to handle the defined branches. For multiple errors, `List<ValidationError>` can be used; for operations that return data on success, a generic `Result<T, E>` can be designed. The representation should fit the DSL's semantics, avoiding building an overly complex type framework for a small API.

## 8. Data Types, Type Inference, and Readability

Java supports local variable type inference with `var` and type-argument inference in many generic calls. This keeps DSL APIs concise, though type meaning should not be obscured at critical points.

Example:

```java
var orderId = new OrderId(UUID.randomUUID());
var order = orderRepository.findById(orderId);
```

The variable types remain `OrderId` and `Order` even when not written explicitly. However, in public APIs or tutorial examples, explicit type declarations sometimes help readers grasp the domain model faster.

Type and method names are also part of the DSL language. `Money`, `Quantity`, `OrderId`, and `CustomerId` convey meaning better than `BigDecimal`, `int`, and `String` when readers are working with business logic. Choose names from the domain language and avoid creating too many wrappers that add no extra meaning.

Java does not support arbitrary operator overloading. Consequently, embedded DSLs typically use named methods such as `greaterThan`, `isEqualTo`, `and`, `or`, `plus`, or `within`. Explicit method names are usually readable and avoid misleading expressions.

## 9. Limitations of Java's Type System

The type system helps check many conditions, yet cannot replace all validation and business rules.

### 9.1. Rules Depending on Runtime Data

The compiler cannot know inventory levels in stock or whether an account has sufficient balance at transaction time. These conditions must be checked at runtime, close to the data source and decision point.

### 9.2. Null and Untrusted Data

Java lacks full nullability tracking in its core language type system. A reference variable can be `null` unless the API or external tools enforce conventions. You can use `Objects.requireNonNull`, `Optional` for certain possibly absent values, annotations, and static analysis tools, yet input validation remains necessary.

### 9.3. Type Erasure

Java generics are primarily checked at compile time, and most type-parameter information is erased at runtime (type erasure). `T` cannot always be queried directly at runtime. If a framework needs the concrete type to decode data or register handlers, passing `Class<T>`, `Type`, or a custom type token may be required.

### 9.4. Unsafe Casts and Raw Types

Using raw types, unchecked casts, or overly broad `@SuppressWarnings` undermines the guarantees generics provide. A DSL API should avoid requiring manual casts from users and preserve concrete types throughout call chains.

### 9.5. Types Do Not Guarantee Every Invariant

A `Money` value may be structurally valid, yet a negative amount may be invalid for a given transaction type. A valid `OrderStatus` does not guarantee a valid state transition. Such invariants require constructor checks, domain methods, or appropriate validators.

### 9.6. Complex Overloads and Type Inference

Many overloads accepting lambdas, nested generics, or unclear target types can make calls ambiguous. When a DSL API is hard for the compiler to infer, users must add casts or explicit type arguments, reducing readability. Favor clear method signatures, genuinely distinct overloads, and examples compiled inside the test suite.

## 10. Combining the Type System with Runtime Checks

A sound design splits checks into two groups:

| Checks Enforceable at Compile Time | Checks Usually Needed at Runtime |
|---|---|
| Passing the right kind of object | Account balance at payment time |
| Using valid enums or sealed variants | Current order status in the database |
| Calling builder steps in proper order | Actual permissions of the current user |
| Lambda input and output types | Data arriving from external services |
| Generic bounds and type relationships | Remaining stock quantity limits |
| Certain statically verifiable structures and results | Time- or environment-dependent conditions |

For instance, an API can ensure `ship` only accepts a `PaidOrder`, yet verifying that the order still has inventory and a valid shipping address must still happen at processing time. State types can be combined with runtime validation to both clarify workflow in code and safeguard real data.

## 11. Principles for Designing DSL APIs That Leverage Java's Type System

When designing an embedded DSL, consider these principles:

- **Use meaningful domain types:** create dedicated types for identifiers, currency, quantities, and concepts with distinct rules.
- **Prefer concrete types over strings:** use enums, sealed interfaces, or value objects when the value set and meaning are well defined.
- **Preserve generics throughout:** avoid returning `Object` or requiring casts when concrete types can be expressed.
- **Use lambdas with clear contracts:** choose `Predicate`, `Function`, or custom domain-named functional interfaces.
- **Constrain order only when truly needed:** staged builders prevent missing required steps, but should only be used when the benefit outweighs the complexity.
- **Represent errors and outcomes explicitly:** consider result types instead of `null` or exceptions for expected business outcomes.
- **Keep the API readable:** method names should express domain meaning; avoid deeply nested generics and ambiguous overloads.
- **Combine static checks with runtime checks:** do not assume the compiler knows external data and state.
- **Test DSL examples:** compile guide snippets to verify API signatures and type inference behave as documented.

## 12. Process for Applying the Type System When Designing a DSL

You can start from a small DSL and progressively increase type guarantees:

1. **List domain concepts:** identify entities, identifiers, values, states, and operations.
2. **Create domain types:** use records or classes for value objects, enums for finite choices, and sealed types for controlled variants.
3. **Define API contracts:** select concrete parameter and return types; avoid `Object` and arbitrary strings at core points.
4. **Add generics:** maintain type relationships across data, conditions, actions, and results.
5. **Use functional interfaces:** let users supply expressions or behaviors via typed lambdas.
6. **Consider staged APIs:** encode operation order in types only when it is an important and stable requirement.
7. **Place runtime checks:** validate external data, state-dependent invariants, and execution permissions.
8. **Compile realistic examples:** use tests or sample programs to confirm the API is both well typed and readable.

Java's type system can turn a library API into a guided, checkable domain language. Domain types clarify data, enums and sealed types constrain choices, generics maintain type relationships, lambdas express conditions and actions, and staged builders can walk users through valid steps. Combining these mechanisms in moderation makes an embedded DSL discoverable, safer to refactor, and close to the business language it aims to express.
