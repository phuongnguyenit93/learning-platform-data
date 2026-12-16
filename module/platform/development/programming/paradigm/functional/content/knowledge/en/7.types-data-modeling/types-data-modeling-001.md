# Types as Value Sets and Transformation Contracts

## 1. Why Do Types Determine How We Reason About Functions?

When reading a function signature:

```java
static int calculatePrice(int value) {
    return value * 2;
}
```

We know the method takes an `int` and returns an `int`. However, we do not know whether `value` represents **a price, a quantity, a discount rate, or a temperature**. Nor do we know whether the valid domain allows negative numbers, zero, or integer overflow. For the business domain, this signature is missing a great deal of information.

Compare it with a domain-oriented API:

```java
static TotalPrice calculateTotal(
    UnitPrice unitPrice,
    Quantity quantity
) {
    // ...
}
```

Now the parameter and result types communicate **the conditions for valid data**. If `UnitPrice` and `Quantity` only allow appropriate values to be constructed, the code inside will have fewer cases to handle. If `TotalPrice` has a clear model for overflow or failure, callers can also reason about its behavior more accurately.

That is the core focus of this lesson: **viewing a data type as a set of possible values, and viewing a function as a transformation with a contract from one set to another**.

This lesson belongs to the **Types and Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal of the module is to master functional programming thinking at the language-model level—from pure functions, immutable data, higher-order functions, composition, recursion, and lazy evaluation to reasoning about side effects, Functor/Monad, and the trade-offs of applying functional style to software design.

The examples primarily use **Java 17**, modeling values with `record`, `sealed interface`, `Optional`, functional interfaces, and typed results. The mathematical illustrations are **mental models**, not claims that every detail of the JVM can be completely described by set theory.

### Learning Objectives

After this lesson, you can:

1. Interpret a type as a **set of values** and recognize the limits of this intuition.
2. Distinguish between static type, representable value set, and **valid business domain**.
3. Read `f : A → B` as an input/output contract, not merely as syntax.
4. Distinguish between **total functions** and **partial functions**, exceptions, and errors modeled as values.
5. Understand **product types**, **sum types**, and the number of representable states.
6. See how `record`, `sealed`, `Optional`, and `Result` model data.
7. Use constructor invariants to **eliminate invalid states at the boundary**.
8. Identify the limitations of Java `null`, `final`, aliasing, generics, overflow, and mutable state.
9. Compose transformations in accordance with types and error policies.
10. Write tests based on type contracts, value domains, boundary data, and laws.
11. Explain why "good types" support but **do not automatically guarantee** purity, security, or performance.
12. Evaluate when a wrapper type clarifies the domain and when it only adds complexity.

## 2. A Type Can Be Visualized as a Set

In a simple model, a type `A` corresponds to the set of values that an expression of type `A` can represent:

```text
A = {a₁, a₂, ..., aₙ}

f : A → B
```

Examples of small sets:

```text
Boolean = {false, true}

TrafficLight = {RED, YELLOW, GREEN}
```

In Java:

```java
enum TrafficLight {
    RED, YELLOW, GREEN
}
```

We can consider the type `TrafficLight` as having **three declared enum constants**, and a reference variable of this type can be assigned one of those three constants.

However, Java allows:

```java
TrafficLight current = null;
```

Therefore, we must distinguish between **the set of valid instances of a type** and **the values that can appear in a Java reference variable**, which include `null`. If we ignore `null`, the claim "there are strictly three cases" can be incomplete.

### 2.1. The Mathematical Model Is an Abstraction

In real-world Java, there are also:

- `null` for reference-type variables.
- Exceptions and computations that do not complete normally.
- Mutable objects and instance identity.
- Heap, thread, and resource state.
- Runtime values whose subtypes are compatible with the static type.
- Class loading, reflection, serialization, and frameworks.

When reasoning in terms of value sets, we must state the **scope**: normally we consider **valid, non-null, immutable values observed by content**. Factors outside that scope must be modeled or controlled at boundaries.

## 3. Primitive Types: Countable, Yet Not Synonymous With the Business Domain

`boolean` has two logical values:

```text
|boolean| = 2
```

`byte` has 256 values:

```text
byte = {-128, -127, ..., 126, 127}

|byte| = 2^8
```

`int` in Java has \(2^{32}\) bit representations, corresponding to integers from `Integer.MIN_VALUE` to `Integer.MAX_VALUE`:

```text
-2^31 <= int <= 2^31 - 1

|int| = 2^32
```

However, an `int` representing a **ticket count** might only accept positive numbers not exceeding 10,000. If stored in a raw `int`, the static type **still allows** negative numbers, zero, and billions.

### 3.1. Representable Set and Valid Set

```text
Representable(int)
    = all 32-bit Java integers

ValidTicketCount
    = {1, 2, ..., 10000}

ValidTicketCount ⊂ Representable(int)
```

When designing a dedicated type with a validating constructor, we try to bring the **valid domain** closer to the **set of values the program can construct**.

### 3.2. Do Not Treat Primitives as Unbounded Mathematical Integers

```java
int x = Integer.MAX_VALUE;
int y = x + 1;

// y == Integer.MIN_VALUE
```

Standard `int` addition overflows according to Java semantics. Mathematical integer addition is not bounded this way. To detect overflow, use `Math.addExact`; to represent integers not bounded by 32/64 bits, use `BigInteger` with an appropriate resource-limit policy.

**Which mathematical laws apply depends on the specific type, representation, and computation domain.**

## 4. Static Type, Runtime Type, and Business Constraints Are Three Different Layers

Consider:

```java
Object item = "Java";
```

- **Static type of variable `item`**: `Object`.
- **Runtime type of the referenced object**: `String`.
- **Business meaning**: unknown; the string could be a name, a code, or content.

A broad static type can hold many kinds of actual values. Using a cast:

```java
String text = (String) item;
```

does not create a new String; it asks the runtime to check whether the object is compatible with `String`. If not, Java throws `ClassCastException`.

### 4.1. Do Not Confuse Subtyping With "Subset in Every Sense"

Java's subtyping relation allows assigning a subtype object to a supertype variable according to language rules. However, Java's model also involves generic invariance, array covariance, and nullable references. The phrase "a subtype is a subset" is only an intuition about values satisfying assignability; it **does not replace concrete type-checking rules**.

### 4.2. Business Types Are Chosen to Restrict Meaning

```java
record UserId(String value) {
    UserId {
        java.util.Objects.requireNonNull(value);

        if (value.isBlank()) {
            throw new IllegalArgumentException(
                "UserId must not be blank"
            );
        }
    }
}
```

A `UserId` should not be confused with an `OrderId` just because both use a `String` internally. Encapsulating meaning into a type helps the compiler distinguish data that serves different purposes.

## 5. A Function Is a Mapping From Domain to Codomain

In the notation:

```text
f : A → B
```

`A` is the **domain**, and `B` is the **codomain**.

A total mathematical function assigns **exactly one value in B** to **every value in A**.

For example:

```text
square : Int → Int
square(x) = x × x
```

If `Int` is understood as mathematical integers, this formula always produces a result. If understood as Java `int`, multiplication can overflow; semantics appropriate to the contract must be chosen.

Java represents function types with functional interfaces:

```java
java.util.function.Function<String, Integer>
    length = String::length;
```

We read this as:

```text
String → Integer
```

However, the Java signature **does not directly express** the condition "the string is non-null" and does not forbid the implementation from throwing an exception. Thus, the signature is an important part of the contract, **not yet the entire contract**.

### 5.1. Domain and Codomain Differ From the Actual Result Set

```java
Function<Integer, Integer> abs =
    Math::abs;
```

The codomain is `Integer`, yet not every output value is necessarily reached when considering only certain inputs. Moreover, `Math.abs(Integer.MIN_VALUE)` returns `Integer.MIN_VALUE` itself because the positive absolute value of the smallest integer cannot be represented.

The **image/range** of a function is the set of values it actually produces over a domain. The **codomain** is the result type set permitted by the signature. They are not necessarily equal.

## 6. Total Functions and Partial Functions

A **total function** on A has a valid result for every `a ∈ A` in the defined model.

A **partial function** does not have a valid result for some elements of A.

Mathematical example:

```text
reciprocal : Real \ {0} → Real
reciprocal(x) = 1/x
```

If we write the domain as all real numbers, division at 0 is undefined under ordinary real arithmetic.

In Java:

```java
static int divide(int numerator, int denominator) {
    return numerator / denominator;
}
```

The method is declared to accept any `int`, but when `denominator == 0`, it throws `ArithmeticException`. Meanwhile, `Integer.MIN_VALUE / -1` in Java does not produce an overflow error; instead it yields `Integer.MIN_VALUE` under the special semantics of integer division.

### 6.1. One Way to Totalize When an API Must Not Throw for Expected Errors

```java
static OptionalInt divideIfNonZero(
    int numerator,
    int denominator
) {
    if (denominator == 0) {
        return OptionalInt.empty();
    }

    return OptionalInt.of(
        numerator / denominator
    );
}
```

Then every pair of `int` values is handled into **an `OptionalInt` value**, ignoring abnormal JVM/environment failures. The empty branch models "cannot divide because the denominator is zero," yet **does not state the cause** if the API later has multiple failure reasons. When errors must be distinguished, use `Result` with an error type.

### 6.2. Totality Also Relates to Termination

A function might not throw an exception yet **fail to terminate** on certain inputs:

```java
static int loopForever(int x) {
    while (true) {
        // does not return a value
    }
}
```

Under the mathematical model "every input maps to an output," this is not a total function. Standard Java type checkers do not prove termination.

## 7. Three Ways to Handle Invalid Domains

Suppose a calculation requires `denominator != 0`.

**Approach A — Check and throw an error at runtime:**

```java
static int divide(int a, int b) {
    if (b == 0) {
        throw new IllegalArgumentException(
            "denominator is zero"
        );
    }

    return a / b;
}
```

**Approach B — Return a type that may be absent:**

```java
static OptionalInt divide(int a, int b) {
    return b == 0
        ? OptionalInt.empty()
        : OptionalInt.of(a / b);
}
```

**Approach C — Turn the precondition into a validated type:**

```java
record NonZeroInt(int value) {
    NonZeroInt {
        if (value == 0) {
            throw new IllegalArgumentException(
                "must not be zero"
            );
        }
    }
}

static int divide(int a, NonZeroInt b) {
    return a / b.value();
}
```

In Approach C, the method only accepts denominators that have passed the constructor check. **Constructing `NonZeroInt` from raw input can still fail**, but once a valid instance exists, the method does not need to recheck for zero at every call site.

### 7.1. There Is an Important Trade-Off

- For a local operation, a simple check can be more readable than creating many wrapper types.
- For an invariant that appears across many functions and is critical, a dedicated type prevents invalid state from propagating deeply.
- For user-input errors, a `Result<NonZeroInt,Error>` is usually more appropriate than throwing exceptions for normal control flow.

Not every condition needs a new type. Choose where values carry business meaning and where *invalid state* carries high cost.

## 8. Product Types: Combining Multiple Components With "And"

A *product type* models a value that holds components **simultaneously**.

Example:

```java
record Point(int x, int y) {}
```

Every `Point` has an `x` **and** a `y`.

In set notation:

```text
Point = Int × Int
```

If `A` has `m` elements and `B` has `n` elements, then:

```text
|A × B| = |A| × |B|
```

A Boolean has two values; a pair of Booleans in a non-null model has four combinations:

```text
(false, false)
(false, true)
(true, false)
(true, true)
```

### 8.1. Records Express Product Types in Java

```java
record Credentials(
    String username,
    String password
) {}
```

The data has both username and password. At the API level, however, the default constructor can accept null, blank, or unusually long data; to represent valid values, validation and sensitive-data protection policies must be added.

### 8.2. Product Types Can Create Many Invalid States

A struct with four nullable fields:

```java
record PaymentData(
    String cardNumber,
    String bankAccount,
    String walletId,
    String cashReceipt
) {}
```

allows many nonsensical states: all fields null at once, or multiple payment methods present simultaneously. If the business requires **exactly one method**, that is a sign you need a **sum type**, not a product type with many optional fields.

## 9. Sum Types: Choosing One of Multiple Cases

A *sum type* models **one of several value forms**.

Payment example:

```text
PaymentMethod
    = Card(CardDetails)
    | BankTransfer(BankDetails)
    | CashOnDelivery
```

Ideally, if the three cases are disjoint and the number of values in each case is `a`, `b`, and `c`:

```text
|PaymentMethod| = a + b + c
```

One way to represent this in Java 17:

```java
sealed interface PaymentMethod
    permits CardPayment, BankTransfer, CashOnDelivery {
}

record CardPayment(String token)
    implements PaymentMethod {}

record BankTransfer(String accountId)
    implements PaymentMethod {}

record CashOnDelivery()
    implements PaymentMethod {}
```

`sealed` permits only the listed subtypes (and enforces corresponding inheritance rules); a record is implicitly `final`, so it can serve as a leaf case.

### 9.1. Sum Types Eliminate "Both Present at Once" States

Every `PaymentMethod` value is a concrete subtype. There is no need for an object holding both `cardNumber` and `bankAccount` fields and then trying to check that "only one field is filled."

### 9.2. Null Still Needs Management

One can still write:

```java
PaymentMethod method = null;
```

In Java, a `sealed interface` does not automatically forbid `null` for reference variables. Therefore, **API design must actively reject `null`** at boundaries if the invariant requires "there is a payment method."

### 9.3. Do Not Arbitrarily Put Sensitive Card Info Into Demo Records

The `CardPayment(String token)` example uses an **illustrative token**, not a real card number. In real systems, tokens, access control, logging, PCI DSS, and data lifecycle require dedicated design; type modeling does not replace security rules.

## 10. How Do Products and Sums Combine?

An order has:

```text
Order =
    OrderId × Amount × PaymentMethod
```

And the payment method is:

```text
PaymentMethod =
    Card | Bank | Cash
```

Combined:

```text
Order =
    OrderId × Amount × (Card + Bank + Cash)
```

Considering only the number of representable states in a finite model:

```text
|Order|
    = |OrderId| × |Amount|
      × (|Card| + |Bank| + |Cash|)
```

**Product types** describe components present together. **Sum types** describe choices among data shapes. These are the two key building blocks of **algebraic data types (ADT)**.

### 10.1. Why Are They Called "Algebraic"?

Because we can compute and transform **the number of states** via addition/multiplication on type cardinalities. This helps reveal whether a design can represent too many invalid states before writing a single line of algorithm.

### 10.2. Limits of Counting

For types containing `String`, `List`, and objects with identity, the actual state space is huge or infinite in a simple mathematical model. Counting is most useful when analyzing **finite** cases, optional flags, or small records. Do not confuse ideal cardinality with the actual number of objects allocatable on the JVM.

## 11. Optional: Turning "Present or Absent" Into an Explicit Choice

In the algebraic model:

```text
Maybe<A> = None | Some(A)

|Maybe<A>| = 1 + |A|
```

In Java:

```java
Optional<String> email =
    Optional.of("user@example.test");

Optional<String> missing =
    Optional.empty();
```

`Optional` represents **having a value or lacking a value** without requiring callers to pass `null` to express absence.

### 11.1. Optional Is Not a Complete Error Model

```java
Optional<Integer> parsePositive(String text) {
    // empty could be due to non-numeric text,
    // negative number, zero, or overflow.
}
```

If an API returns empty for all errors, the caller does not know the cause. For lookups where "not found" is a normal situation, `Optional` is usually appropriate. For validation that needs to report "invalid format" or "out of range," use **Result with an error type**.

### 11.2. Optional Is Not a Cure-All for Null

`Optional.of(null)` throws `NullPointerException`; `Optional.ofNullable(null)` returns empty. However, **an `Optional` variable itself is still a Java reference type and can be assigned `null`**:

```java
Optional<String> unexpected = null;
```

This is why contracts need to require **never returning a null `Optional`** and must enforce/test this at boundaries.

## 12. Result: Success or a Meaningful Error

A simple `Result` type:

```text
Result<A,E> = Ok(A) | Err(E)

|Result<A,E>| = |A| + |E|
```

This is a sum type: a result is either `Ok` with a success payload, or `Err` with an error payload.

In Java 17:

```java
sealed interface Result<T, E>
    permits Ok, Err {
}

record Ok<T, E>(T value)
    implements Result<T, E> {}

record Err<T, E>(E error)
    implements Result<T, E> {}
```

This is a *minimal model*; it does not yet have constructor checks or `map`/`flatMap`. Complete examples later will add invariants and handling.

### 12.1. Why Must There Be an Error Type?

```text
parseQuantity :
    String → Result<Quantity, QuantityError>
```

The signature states: the input is a string, and the output is **always a clearly distinguished state** between a valid value and an expected error, rather than forcing callers to guess via `null` or generic exceptions.

### 12.2. Result Does Not Make Infrastructure Failures Impossible

Even an API returning `Result` can encounter `OutOfMemoryError`, programming bugs, concurrency errors, or unexpected runtime exceptions. When we say "total function" with `Result` in this lesson, we mean **total with respect to modeled business errors under normal operating conditions**, not a guarantee of infallibility across all JVM states.

## 13. The Unit Type: A Value With Strictly One Case

In the mathematical model, a **unit type** has a single value:

```text
Unit = {unit}

|Unit| = 1
```

Java does not have a universal `Unit` value type like some FP languages. However, we can illustrate it:

```java
enum Unit {
    INSTANCE
}
```

Or an empty record:

```java
record Done() {}
```

By content, every `new Done()` instance has the same empty component set, and `equals` on the empty record treats them as equal by value; by **Java object identity**, multiple instances can still exist. `Unit.INSTANCE` represents a single enum value in normal scope.

### 13.1. Why Is Unit Useful?

A result that only needs to report **success without a payload**:

```text
Result<Unit, SaveError>
```

This differs from implicitly using `null` to signify success.

### 13.2. `void` Differs From Unit

A `void` method has no result expression that can be used as a `Unit` value in Java. To return success/failure information as data, a result wrapper containing `Unit` enables type-safe composition. Do not treat `void` and `Unit` as completely interchangeable in Java's type system.

## 14. The Empty Type: Expressing "No Valid Value"

At the theoretical level, an **empty type** has cardinality 0:

```text
Never = ∅

|Never| = 0
```

In some languages, this type describes a code path that **cannot return successfully** or an unreachable state.

Java can illustrate the idea with a sealed hierarchy having no implementations if the declaration structure is permitted by language rules, yet ordinary Java does not have a dedicated bottom type usable in every context the way other FP languages provide. In Java 17, treat `Never` as **a modeling concept** rather than trying to construct an invalid hierarchy to "mimic" syntax.

### 14.1. "Cannot Have a Value" Differs From Null

`null` is a reference sentinel in Java, not an element declared as belonging to a mathematical empty type. If an API uses `null` to mean "unreachable case," there is no guarantee from the type checker that nobody accesses it mistakenly.

### 14.2. When Design Requires Unreachable States

Put conditions into constructors or sum types. For example, separate `UnvalidatedOrder` and `ValidatedOrder` so no invalid `ValidatedOrder` instance can be created via a public constructor, instead of setting an `isValid` flag and hoping every method remembers to check it.

## 15. From Multiple Booleans to a Clear Sum Type

Consider:

```java
record ConnectionState(
    boolean connecting,
    boolean connected,
    boolean closed
) {}
```

Three Booleans yield:

```text
2 × 2 × 2 = 8 states
```

Yet a connection is typically in **one of three phases**:

```text
Connecting
Connected
Closed
```

Five out of the eight Boolean combinations are meaningless if the rule requires strictly one flag to be true.

### 15.1. Converting From Product Flags to a Sum Type

```java
enum ConnectionPhase {
    CONNECTING,
    CONNECTED,
    CLOSED
}
```

If state-specific payloads are needed:

```java
sealed interface ConnectionState
    permits Connecting, Connected, Closed {}

record Connecting(String endpoint)
    implements ConnectionState {}

record Connected(String sessionId)
    implements ConnectionState {}

record Closed(String reason)
    implements ConnectionState {}
```

Now each instance has a clear branch, with no more "`connecting=true, closed=true`" inside the same record. Each record's constructor still needs to check for null/blank/payload validity if the domain requires it.

### 15.2. Strictly One State Does Not Mean Every Transition Is Valid

`Connected → Connecting` may be forbidden by the workflow, yet a sum type alone **does not model all state-transition rules**. To validate transitions, use a function:

```text
transition :
    ConnectionState × Event
    → Result<ConnectionState, TransitionError>
```

Functions and typed errors bring the workflow into the model.

## 16. Valid Subsets via Record Invariants

A requirement: quantity must be in the range 1..1000.

```java
record Quantity(int value) {
    Quantity {
        if (value < 1 || value > 1_000) {
            throw new IllegalArgumentException(
                "quantity must be 1..1000"
            );
        }
    }
}
```

Thanks to the constructor, `new Quantity(0)` cannot be created via ordinary constructor calls.

We have modeled:

```text
Quantity =
    { n ∈ int | 1 ≤ n ≤ 1000 }
```

In Java, this is a **refinement type simulated via a wrapper and a runtime check**, not a native refinement type where the compiler proves arbitrary predicates automatically.

### 16.1. Protect Every Value Construction Path

If a class exposes a setter or another constructor without checks, the invariant is breached. With a record:

- Component fields are `private` and `final`.
- The compact constructor can check conditions.
- However, a component with a mutable type can still be mutated via an internal alias.
- Serialization/reflection/frameworks must be managed according to system requirements.

Do not claim a wrapper is "infallible in all circumstances" solely from a single constructor check.

### 16.2. Parsing Into Quantity Is a Fallible Transformation

```text
String
  │ parse number
  ▼
int
  │ check within [1,1000]
  ▼
Quantity
```

A `String` does not always contain a valid `Quantity` representation. Converting from raw data to a domain value needs an explicit error model.

## 17. Encoding Measurement Units Into Types

```java
record PriceCents(long value) {
    PriceCents {
        if (value < 0) {
            throw new IllegalArgumentException(
                "negative price"
            );
        }
    }
}

record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
    }
}
```

These two wrappers prevent mistakes such as:

```java
// All are long/int, easy to pass in the wrong order:
calculate(quantity, price, discount);

// Dedicated types:
calculate(new PriceCents(100L), new Quantity(2));
```

If a method requires `PriceCents`, a `Quantity` cannot be passed in its place just because both hold integers.

### 17.1. Understanding "Make Illegal States Unrepresentable" Correctly

A common slogan is **making invalid states unrepresentable**. In Java, we can **significantly reduce** invalid states using dedicated types and constructor checks, yet there remain:

- `null` in reference-type variables.
- Reflection/frameworks that can violate assumptions if misused.
- Nested mutable data.
- Overflow during transformations.
- Errors depending on DB/time/context that an internal value type alone cannot solve.

The pragmatic goal is to **enforce invariants at boundaries and make the right path easier than the wrong path**.

## 18. Product Types: Using Records With Invariants to Build "Trustworthy Values"

An order line consists of a product code, unit price, and quantity:

```java
record OrderLine(
    String sku,
    PriceCents unitPrice,
    Quantity quantity
) {
    OrderLine {
        java.util.Objects.requireNonNull(
            sku, "sku"
        );

        java.util.Objects.requireNonNull(
            unitPrice, "unitPrice"
        );

        java.util.Objects.requireNonNull(
            quantity, "quantity"
        );

        if (sku.isBlank()) {
            throw new IllegalArgumentException(
                "sku must not be blank"
            );
        }
    }
}
```

Model:

```text
OrderLine =
    ValidSku × PriceCents × Quantity
```

Here `sku` is still a `String` checked for blankness in the `OrderLine` constructor, so there is not yet a dedicated `ValidSku` type. If SKUs are used widely across many places, consider wrapping them.

### 18.1. Once a Valid OrderLine Exists, Processing Functions Become Simpler

```java
static long lineTotal(OrderLine line) {
    return Math.multiplyExact(
        line.unitPrice().value(),
        (long) line.quantity().value()
    );
}
```

We do not need to check `quantity <= 0` or negative price **every time** if the wrappers are validly constructed, yet we still must check **overflow on multiplication**. Input invariants do not automatically guarantee that every subsequent computation has a representable result.

## 19. Immutability and Aliasing: Records Do Not Freeze the Object Graph

The record:

```java
record DraftOrder(List<OrderLine> lines) {}
```

is a product type with a `List` component, yet **it does not automatically copy the List**:

```java
List<OrderLine> original =
    new ArrayList<>();

DraftOrder order = new DraftOrder(original);

original.add(line);
```

The contents of `order.lines()` change through the `original` alias.

### 19.1. Defensive Copy in the Constructor

```java
record Order(List<OrderLine> lines) {
    Order {
        lines = List.copyOf(lines);
    }
}
```

`List.copyOf` prevents mutations to **the source list's structure** after creation from altering the structure of `Order.lines`, and forbids mutating operations through the returned `List`.

Because `OrderLine`, `PriceCents`, and `Quantity` in this example are records containing only `String`/primitives or immutable wrappers, element values do not expose mutable state in the domain under consideration.

### 19.2. Shallow vs. Deep

`List.copyOf` is a **shallow copy of elements**. If `OrderLine` contains `List<MutableTag>`, copying the outer list does not make `MutableTag` immutable. Do not treat `record` or `final` as proof of **deep immutability**.

### 19.3. Why Does This Matter for FP?

A mathematical function `f : Order → Total` assumes the input is a stable value. If the object graph changes between two calls, the same `order` reference could produce two different results. Blocking aliasing at the boundary makes **referential transparency** and law-based testing achievable.

## 20. Types Enable Safe Composition of Transformations

Given two operations:

```text
parse : String → Result<Quantity, QuantityError>

price : Quantity → TotalPrice
```

We cannot arbitrarily chain them as `String → TotalPrice` while ignoring the error branch; we must choose how to handle `Result`.

In the case of two pure functions without contextual effects:

```text
f : A → B
g : B → C

g ∘ f : A → C
```

In Java:

```java
Function<String, String> normalize =
    String::strip;

Function<String, Integer> length =
    String::length;

Function<String, Integer> composed =
    normalize.andThen(length);
```

The compiler ensures the `String` output of `normalize` matches the `String` input of `length`. If `length` were replaced by a `Function<Long, Boolean>`, the composition would fail type checking.

### 20.1. Type Safety Is Necessary, Not Sufficient

Two functions both have type `Function<String,String>`, yet one returns an SKU while the other returns a security token. The compiler still allows composing them with wrong business meaning because both are `String`.

Use wrappers like `Sku`, `Token`, and other domain types when you need **compiler assistance to distinguish meanings**.

## 21. Types Also Express Stage Ordering

A registration processing pipeline:

```text
RawRegistration
       │ validate
       ▼
ValidatedRegistration
       │ price
       ▼
PricedRegistration
       │ authorize
       ▼
AuthorizedRegistration
```

If each stage has specific input/output types:

```java
ValidatedRegistration validate(
    RawRegistration input
);

PricedRegistration price(
    ValidatedRegistration input
);

AuthorizedRegistration authorize(
    PricedRegistration input
);
```

then code cannot call `authorize(raw)` directly without first having a `PricedRegistration` value.

### 21.1. Typestate: Encoding Part of a Workflow in Types

This technique is often called **typestate**: distinct state phases are modeled as separate types. The compiler prevents certain invalid phase transitions.

Limitation: a real system also has runtime conditions such as user permissions, timeouts, inventory, or DB transactions. Even if an `AuthorizedRegistration` has been built, authorization may be revoked later. Type safety does not replace consistency and security.

### 21.2. Do Not Create Dozens of Types Just Because There Are Many Small Methods

If a stage introduces no new invariant and only reformats data temporarily, creating an extra record can make code harder to read. Favor dedicated types when they represent an **important domain commitment** or block a realistic error path.

## 22. Null: A Gap in Treating Reference Types as Non-Empty Sets

In Java:

```java
String name = null;
Order order = null;
Result<String, String> result = null;
```

all compile. Therefore, a reference variable's type does not let us conclude "there is always a valid instance."

### 22.1. Pragmatic Solutions

- Check `Objects.requireNonNull` in constructors/boundaries.
- Use `Optional` when absence of a value is a meaningful state.
- Use `Result` when validation can fail with a specific reason.
- Use nullability annotations and static analysis in the project if available, **without treating annotations as absolute proof**.
- Never return `null` from a method specified to always return `Optional` or `Result`.

### 22.2. Does `Optional.ofNullable` Lose Information?

```java
Optional<String> maybe =
    Optional.ofNullable(raw);
```

If `raw == null`, we get `Optional.empty`. This makes sense if `null` means **missing**. However, if `null` means "broken configuration," turning it into empty can **mask a programming bug**. The contract determines how it should be handled.

### 22.3. Java Lacks Universal Non-Null Reference Types in Standard Syntax

Unlike some languages that distinguish `String`/`String?` in the type system, Java 17 does not enforce non-null for all references via standard syntax. Practicing "types as value sets" must acknowledge this limitation.

## 23. Generics: A Type Parameterized by Another Type

`List<String>` and `List<Integer>` share the same generic class but constrain different element types.

```java
List<String> names =
    List.of("Lan", "Minh");

List<Integer> ages =
    List.of(21, 30);
```

Generic parameters help the compiler prevent putting an `Integer` into a `List<String>` through properly typed APIs.

### 23.1. Generics Invariance

In Java:

```java
List<Integer> ints = new ArrayList<>();

// Invalid:
// List<Number> numbers = ints;
```

If this assignment were allowed, a caller using `numbers` could add a `Double`, causing `ints` to hold a non-Integer element. Therefore, generic `List<T>` does not automatically have a subtype relationship following its type parameter.

### 23.2. Wildcards by Role

```java
static double sumNumbers(
    List<? extends Number> values
) {
    double total = 0.0;

    for (Number n : values) {
        total += n.doubleValue();
    }

    return total;
}
```

`? extends Number` allows **reading** `Number` from a list of a subtype, while forbidding adding arbitrary `Number` values into the source.

```java
static void addDefaults(
    List<? super Integer> destination
) {
    destination.add(0);
    destination.add(1);
}
```

`? super Integer` is suitable when **writing** `Integer` into a collection whose element type is `Integer` or an appropriate supertype.

The mnemonic is **PECS: Producer Extends, Consumer Super**. Use it according to the API role, without treating wildcards as a cure for mutability or runtime errors in every collection.

## 24. Function Types Have Input/Output Direction: Explaining Variance via Java `Function`

A function:

```text
f : A → B
```

**takes** A (input consumer position) and **produces** B (output producer position). Thus, in composable generic APIs, Java often expresses:

```java
Function<? super A, ? extends B>
```

Example:

```java
static <A, B> List<B> transform(
    List<A> source,
    Function<? super A, ? extends B> f
) {
    return source.stream()
        .map(f)
        .toList();
}
```

Why:

- `? super A`: the mapper can accept `A` or a supertype of `A`.
- `? extends B`: the mapper can return `B` or a subtype of `B`.

### 24.1. Generic Constraints Do Not Replace Domain Meaning

A `Function<Object,String>` can be used to process `String` because `Object` accepts `String`. However, if the implementation internally assumes every `Object` is an `Order` and casts it, it can still fail at runtime. A fitting type signature cannot rescue **an implementation with an invalid hidden precondition**.

## 25. Result Types and Errors: Fulfilling Contracts Instead of Returning Sentinels

A legacy API:

```java
static int parseQuantity(String raw) {
    try {
        return Integer.parseInt(raw);
    } catch (NumberFormatException ex) {
        return -1;
    }
}
```

The error value is `-1`. Yet when a caller only sees type `int`, it does not know what `-1` means and might pass it into multiplication or summation.

A clear `Result` type:

```text
parseQuantity :
    String → Result<Quantity, ParseQuantityError>
```

Benefits:

- Success always carries a validated `Quantity`.
- Errors have clearly named kinds.
- Callers must distinguish `Ok` and `Err` when handling completely.
- Sentinels are never accidentally treated as valid quantities.
- `map`/`flatMap` operations can be defined with a consistent error policy.

### 25.1. No Standard Generic Result in Java 17

Java 17 has `Optional`, but no standard `Result<T,E>` as in some FP languages. You can build one using `sealed interface` and `record` or use a library matching project conventions.

### 25.2. Error Design Is Also Type Modeling

Not only success data types carry meaning. Error cases such as:

```text
BlankQuantity
NotANumber
OutOfRange
```

form a **sum type** of error cases. When callers need to emit exact error codes, distinguishing error cases by type/enum avoids depending on a free-form `String` message that might change with localization.

## 26. Types Only Reduce Invalid States If Invariants Are Preserved Across All Transformations

A valid `Quantity` with `1 ≤ value ≤ 1000` does not guarantee that adding two `Quantity` values remains valid:

```text
Quantity(900) + Quantity(200) = 1100
```

`1100` falls outside the chosen domain.

If we want:

```text
add : Quantity × Quantity → Quantity
```

then the function is **not total** over all pairs of `Quantity` in business terms. Options include:

1. Change the codomain to `Result<Quantity,QuantityError>`.
2. Choose a broader result type, such as `TotalUnits`.
3. Restrict the input domain with a condition the type system can express or runtime validation.
4. Define a saturating operation `min(1000,a+b)`, **but only if that is a genuine policy**, not just a way to hide errors.

**Type design must consider whether the value set is closed under the provided operations.**

## 27. Pure Transformations and Referential Transparency

A *pure function* produces the same result for the same input values and causes no observable side effects beyond its result within the model.

```java
static boolean isLarge(Quantity quantity) {
    return quantity.value() >= 500;
}
```

When `Quantity` is immutable and has no external dependencies, callers can replace the call with the precomputed result in an equivalent context (**referential transparency**).

However, the signature:

```java
Function<Quantity, Boolean>
```

**does not guarantee** that a callback is pure. Java allows:

```java
AtomicInteger calls = new AtomicInteger();

Function<Quantity, Boolean> impure =
    quantity -> {
        calls.incrementAndGet();
        return quantity.value() >= 500;
    };
```

Both lambdas have the **same type** and can return the same `Boolean`, yet their side-effect behavior differs.

### 27.1. Purity Is a Behavioral Contract, Not Proven by Java Types Alone

Types can help prevent passing the wrong data, but side effects, clocks, I/O, randomness, and shared mutable state must be analyzed separately. In the imperative shell, such behaviors may be legitimate; what matters is **placing them at boundaries with clear contracts**.

## 28. "Preserving the Same Type" Can Still Break Transformation Contracts

Two functions both have:

```text
String → String
```

For example:

```java
Function<String, String> normalize =
    String::strip;

Function<String, String> token =
    s -> "TOKEN:" + s;
```

Having the same type does not mean having the same meaning. Swapping the order can produce a different result. A transformation needs a contract covering:

- Input conditions.
- Expected output results.
- Invariants to preserve.
- Ordering/timing if applicable.
- Error policy.
- Side effects or a commitment to no side effects.

### 28.1. Using Domain Types to Block Wrongly Ordered Transformations

```text
RawSku → NormalizedSku → DisplayLabel
```

If each kind is a distinct wrapper, the compiler can prevent passing a `DisplayLabel` where a `RawSku` is required. This is why "types as sets" matters for **transformation contracts**, not just for naming data.

## 29. Value-Set and Valid-State Modeling: Decision Table

| Situation | Usually Suitable Model | Notes |
| --- | --- | --- |
| Two components always present together | `record A(B,C)` | Constructor checks null/invariants |
| Strictly one of several cases | `sealed interface` + records | Avoid multiple nullable flags |
| Value present or absent | `Optional<T>` | Carries no error reason |
| Success or structured error | `Result<T,E>` | Needs `Ok`/`Err` branches defined |
| Quantity 1..1000 | `record Quantity(int)` | Validated at construction |
| Monetary price in cents | `record PriceCents(long)` | Choose overflow/rounding policy |
| Distinct domain IDs both stored as String | Wrapper types | Prevent mixing them up |
| Data mutated continuously internally | Mutable state with clear ownership | Snapshot when crossing to pure core |
| List of immutable values | `List.copyOf` + immutable elements | Shallow copy per element |
| A fallible transformation stage | `A → Result<B,E>` | Chain with `flatMap`/bind |
| A pure stage with no expected error | `Function<A,B>` | Does not automatically guarantee purity |
| Multiple independent checks accumulating errors | Validation/Applicative | Do not conflate with fail-fast |

## 30. Case Study: From Quantity Text to a Typed Quote

An API receives a quantity from a form:

```text
rawQuantity : String
unitPrice   : PriceCents
```

Requirements:

- Quantity is a decimal integer after stripping leading/trailing whitespace.
- Valid quantity belongs to **1..1000**.
- Unit price is a non-negative integer in **cents**.
- Line total equals unit price multiplied by quantity.
- If multiplication exceeds `long`, return an error code, **no wraparound**.
- Expected form errors must be typed, without using `-1`/`null` as sentinels.
- All core transformations must not write to a DB or read global state.

Desired contract:

```text
parseQuantity:
    String → Result<Quantity, DomainError>

lineTotal:
    PriceCents × Quantity
        → Result<TotalCents, DomainError>

quote:
    String × PriceCents
        → Result<TotalCents, DomainError>
```

### 30.1. Diagram of Value Sets

```text
               Raw text
                  │
                  ▼
             parseQuantity
                  │
         ┌────────┴────────┐
         ▼                 ▼
   Ok(Quantity)      Err(DomainError)
         │
         ▼
  lineTotal(PriceCents)
         │
    ┌────┴─────┐
    ▼          ▼
 Ok(Total)   Err(Overflow)
    │
    ▼
  UI / application shell
```

With a fail-fast `Result`, the price multiplication step runs only if parsing succeeds. This contract differs from a direct `String × long` calculation lacking domain constraints.

### 30.2. Worked Example by Hand

```text
rawQuantity = " 3 "
unitPrice   = 2500 cents

parse:
    " 3 " → Quantity(3)

multiply:
    2500 × 3 = 7500 cents

result:
    Ok(TotalCents(7500))
```

Error cases:

| Input | Result According to Spec |
| --- | --- |
| `null` | `MISSING_QUANTITY` |
| `""` or all whitespace | `MISSING_QUANTITY` |
| `"abc"` | `INVALID_INTEGER` |
| `"1.5"` | `INVALID_INTEGER` |
| `"0"` | `QUANTITY_OUT_OF_RANGE` |
| `"-2"` | `QUANTITY_OUT_OF_RANGE` |
| `"1001"` | `QUANTITY_OUT_OF_RANGE` |
| `"3"` and price 2500 | `Ok(TotalCents(7500))` |
| `"2"` and price `Long.MAX_VALUE` | `MULTIPLICATION_OVERFLOW` |

**Specific policy:** if a string contains digits whose value exceeds the `int` range, `Integer.parseInt` also reports a parse error and we classify it as `INVALID_INTEGER`. If the business wants to distinguish "valid integer format but larger than range," parse with `BigInteger` first and then apply bounds.

## 31. Defining Domain Value Sets With Records

Three wrappers:

```java
public record Quantity(int value) {
    public Quantity {
        if (value < 1 || value > 1_000) {
            throw new IllegalArgumentException(
                "quantity must be 1..1000"
            );
        }
    }
}

public record PriceCents(long value) {
    public PriceCents {
        if (value < 0L) {
            throw new IllegalArgumentException(
                "negative price"
            );
        }
    }
}

public record TotalCents(long value) {
    public TotalCents {
        if (value < 0L) {
            throw new IllegalArgumentException(
                "negative total"
            );
        }
    }
}
```

In these three records, each type has a distinct invariant:

```text
Quantity
    = { n ∈ int | 1 ≤ n ≤ 1000 }

PriceCents
    = { n ∈ long | n ≥ 0 }

TotalCents
    = { n ∈ long | n ≥ 0 }
```

`PriceCents` and `TotalCents` have the same arithmetic domain in the demo, yet **different roles**. Do not pass a total value to a parameter expecting a unit price just because both are `long`.

### 31.1. Data Is a Value; Operations Are Transformations

Do not put a payment-gateway call inside `PriceCents`. Value records should hold stable data. Computations belong in pure functions; I/O behavior belongs in the shell.

### 31.2. When Negative Values Have Separate Meaning

Refunds, reversals, or adjustments can have negative numbers. Do not break the invariant of `PriceCents` just to accommodate refunds. Design a `SignedDeltaCents`/`Adjustment` type with an appropriate contract.

## 32. The Set of Errors Is Also a Type

For the case study, we use a finite enum:

```java
enum DomainError {
    MISSING_QUANTITY,
    INVALID_INTEGER,
    QUANTITY_OUT_OF_RANGE,
    MULTIPLICATION_OVERFLOW
}
```

At the model level:

```text
DomainError =
    Missing
    + InvalidInteger
    + OutOfRange
    + Overflow
```

Four cases have clear tags. The UI can map error codes to Vietnamese or other localized messages without parsing exception text.

### 32.1. Error Codes Are Not All Error Information

If field location, sanitized input value, or detailed errors are needed, use a sum type with payloads:

```java
sealed interface QuantityError
    permits Missing, Invalid, OutOfRange {
}

record Missing()
    implements QuantityError {}

record Invalid(String reason)
    implements QuantityError {}

record OutOfRange(int min, int max)
    implements QuantityError {}
```

For sensitive data, do not place raw passwords/tokens into error payloads or logs. Error parameters must comply with security and access-control policies.

### 32.2. Error Cases Can Grow

Adding a new error affects UI mapping, metrics, and API contracts. Use an enum when errors are small and uniform; use a sealed hierarchy when branches carry different payloads and behaviors.

## 33. Why Is `Result<T,E>` a Better Contract Than `T` or `null`?

Suppose:

```text
parseQuantity : String → Quantity
```

A string `"xyz"` has no corresponding `Quantity`. We are forced to:

- Throw an exception.
- Return null.
- Use a sentinel value.
- Or change the result type to a **sum set** with an error branch.

Choosing:

```text
Result<Quantity, DomainError>
    = Ok(Quantity) | Err(DomainError)
```

Then every ordinary input has an outcome within the `Result` type (according to the modeled business domain). Callers handle branches explicitly.

### 33.1. Do Not Overuse Result for Every Computation

A `Quantity.value()` simply returns an already valid `int`; wrapping it in `Result<Integer,Error>` is redundant if there is no failure reason. The purpose of `Result` is to express **expected failure**, not to force every Java call to allocate an error object.

### 33.2. Do Not Mix Data Errors With Infrastructure Failures

Parse/quantity/overflow errors are domain outcomes. A network timeout while saving a quote is a different category requiring its own error type/handling policy at the I/O boundary.

## 34. Complete Java 17 Program: Value Types and Typed Results

Place the code below in `TypedValueContractDemo.java` in a separate Java 17 practice project. This is a **self-contained** example requiring no libraries outside the JDK and creating no new files in the lesson module.

```java
import java.util.Objects;
import java.util.function.Function;

public final class TypedValueContractDemo {
    private TypedValueContractDemo() {}

    // Value domain: [1, 1000].
    public record Quantity(int value) {
        public Quantity {
            if (value < 1 || value > 1_000) {
                throw new IllegalArgumentException(
                    "quantity must be 1..1000"
                );
            }
        }
    }

    // Non-negative unit price, in cents.
    public record PriceCents(long value) {
        public PriceCents {
            if (value < 0L) {
                throw new IllegalArgumentException(
                    "negative unit price"
                );
            }
        }
    }

    // Non-negative total amount, in cents.
    public record TotalCents(long value) {
        public TotalCents {
            if (value < 0L) {
                throw new IllegalArgumentException(
                    "negative total"
                );
            }
        }
    }

    // Errors declared as business outcomes.
    public enum DomainError {
        MISSING_QUANTITY,
        INVALID_INTEGER,
        QUANTITY_OUT_OF_RANGE,
        MULTIPLICATION_OVERFLOW
    }

    // Sum type with two cases:
    // Ok(T) or Err(E).
    public sealed interface Result<T, E>
        permits Ok, Err {

        <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        );

        default <U> Result<U, E> map(
            Function<? super T, ? extends U> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");

            return this.<Result<U, E>>fold(
                error -> new Err<>(error),
                value -> new Ok<>(
                    Objects.requireNonNull(
                        mapper.apply(value),
                        "mapped value"
                    )
                )
            );
        }

        default <U> Result<U, E> flatMap(
            Function<? super T,
                     ? extends Result<U, E>> next
        ) {
            Objects.requireNonNull(next, "next");

            return this.<Result<U, E>>fold(
                error -> new Err<>(error),
                value -> Objects.requireNonNull(
                    next.apply(value),
                    "flatMap result"
                )
            );
        }
    }

    public record Ok<T, E>(T value)
        implements Result<T, E> {

        public Ok {
            Objects.requireNonNull(
                value, "ok value"
            );
        }

        @Override
        public <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        ) {
            Objects.requireNonNull(
                onError, "onError"
            );
            Objects.requireNonNull(
                onSuccess, "onSuccess"
            );

            return onSuccess.apply(value);
        }
    }

    public record Err<T, E>(E error)
        implements Result<T, E> {

        public Err {
            Objects.requireNonNull(
                error, "error"
            );
        }

        @Override
        public <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        ) {
            Objects.requireNonNull(
                onError, "onError"
            );
            Objects.requireNonNull(
                onSuccess, "onSuccess"
            );

            return onError.apply(error);
        }
    }

    // String -> Result<Quantity, DomainError>.
    public static Result<Quantity, DomainError>
    parseQuantity(String raw) {
        if (raw == null || raw.isBlank()) {
            return new Err<>(
                DomainError.MISSING_QUANTITY
            );
        }

        final int parsed;
        try {
            parsed = Integer.parseInt(
                raw.strip()
            );
        } catch (NumberFormatException ex) {
            return new Err<>(
                DomainError.INVALID_INTEGER
            );
        }

        if (parsed < 1 || parsed > 1_000) {
            return new Err<>(
                DomainError.QUANTITY_OUT_OF_RANGE
            );
        }

        return new Ok<>(
            new Quantity(parsed)
        );
    }

    // Accepts only already-validated domain values.
    public static Result<TotalCents, DomainError>
    lineTotal(
        PriceCents unitPrice,
        Quantity quantity
    ) {
        Objects.requireNonNull(
            unitPrice, "unitPrice"
        );
        Objects.requireNonNull(
            quantity, "quantity"
        );

        try {
            long cents = Math.multiplyExact(
                unitPrice.value(),
                (long) quantity.value()
            );

            return new Ok<>(
                new TotalCents(cents)
            );
        } catch (ArithmeticException ex) {
            return new Err<>(
                DomainError.MULTIPLICATION_OVERFLOW
            );
        }
    }

    // Calls lineTotal only when parsing succeeds.
    public static Result<TotalCents, DomainError>
    quote(
        String rawQuantity,
        PriceCents unitPrice
    ) {
        Objects.requireNonNull(
            unitPrice, "unitPrice"
        );

        return parseQuantity(rawQuantity)
            .flatMap(quantity ->
                lineTotal(unitPrice, quantity)
            );
    }

    // Presentation boundary, performs no domain transformation.
    public static String render(
        Result<TotalCents, DomainError> result
    ) {
        Objects.requireNonNull(result, "result");

        return result.fold(
            error -> "ERR:" + error.name(),
            total -> "OK:" + total.value()
        );
    }

    public static void main(String[] args) {
        PriceCents price =
            new PriceCents(2_500L);

        Result<TotalCents, DomainError> result =
            quote(" 3 ", price);

        String actual = render(result);

        if (!actual.equals("OK:7500")) {
            throw new AssertionError(
                "unexpected result: " + actual
            );
        }

        String invalid = render(
            quote("0", price)
        );

        if (!invalid.equals(
            "ERR:QUANTITY_OUT_OF_RANGE"
        )) {
            throw new AssertionError(
                "unexpected error: " + invalid
            );
        }

        System.out.println(actual);
        System.out.println(invalid);
    }
}
```

Expected output:

```text
OK:7500
ERR:QUANTITY_OUT_OF_RANGE
```

### 34.1. What Do the Types Express?

- `Quantity` always has a value from 1 to 1000 when validly constructed.
- `PriceCents` and `TotalCents` express two distinct domain meanings.
- `parseQuantity` declares the possibility of failure via `Result`.
- `lineTotal` accepts **already-validated price and quantity**.
- `quote` uses `flatMap` to chain two fallible computations.
- `render` uses `fold` to handle both branches explicitly.

### 34.2. What Do the Types Not Guarantee?

- Input data elsewhere can still be `null`, requiring boundary checks.
- The Java compiler does not prove the 1..1000 invariant; the constructor checks it at runtime.
- Generic `Result` can still be misused via raw types, unchecked casts, or frameworks.
- `Result` does not automatically catch all exceptions/runtime failures.
- The code does not include currency, tax policies, DB transactions, or multilingual display formatting.
- Large systems require handling transaction volume/aggregation and consistency separately.

### 34.3. Why Use `fold` Instead of Pattern-Switch?

Java 17 has sealed classes/interfaces and pattern matching for `instanceof`, but pattern-matching `switch` on sealed types **is not yet a default stable feature** in Java 17. `fold` handles every branch via two callbacks and is compatible with Java 17 without enabling preview features.

## 35. Correctness of `flatMap`: Preserving the Error Branch

With:

```java
Result<Quantity, DomainError> parsed =
    parseQuantity("abc");
```

the result is `Err(INVALID_INTEGER)`.

Calling:

```java
Result<TotalCents, DomainError> finalResult =
    parsed.flatMap(quantity ->
        lineTotal(new PriceCents(2500), quantity)
    );
```

The `lineTotal` callback **is not invoked** on the `Err` branch. In the example program, `Err.fold` runs only `onError`; the result of `flatMap` remains `Err(INVALID_INTEGER)`, but with the success generic parameter updated to `TotalCents`.

### 35.1. How Does It Differ From `map`?

`map` transforms:

```text
Result<A,E> + (A → B)
    → Result<B,E>
```

`flatMap` transforms:

```text
Result<A,E> + (A → Result<B,E>)
    → Result<B,E>
```

If we use `map` with a callback that already returns `Result`, we obtain a **nested `Result` inside a `Result`** rather than chaining outcomes.

### 35.2. Unifying the Error Type Contract

The example code uses the same `DomainError` for parsing and price multiplication. In larger systems, steps may have different error types; they must be unified via a sum type or explicit mapping rather than unchecked casts.

## 36. Result Types Also Have Testable Laws

With `Ok`/`Err` having value-based equality, familiar Functor/Monad laws can help verify `map`/`flatMap` implementations when callbacks are **pure, total, and non-null-returning**.

**Functor identity:**

```text
result.map(id) = result
```

**Functor composition:**

```text
result.map(f).map(g)
    = result.map(f.andThen(g))
```

**Monad right identity:**

```text
result.flatMap(Ok::new) = result
```

**Monad left identity:**

```text
Ok(x).flatMap(f) = f(x)
```

**Monad associativity:**

```text
result.flatMap(f).flatMap(g)
    = result.flatMap(x -> f(x).flatMap(g))
```

In Java 17, the generic method reference `Ok::new` may need a type witness depending on context; in exercises you can write an explicitly typed lambda instead of forcing the compiler to infer complex nested generics.

### 36.1. These Laws Require an Appropriate Function Domain

If a mapper throws an unexpected exception, returns `null`, or writes external state, we cannot apply value-based equational reasoning unconditionally. The `Result` model in this lesson intentionally rejects `null` in `Ok`/`Err` and `flatMap` results, so callbacks must obey that contract.

### 36.2. Correctness Does Not Come From Monad Laws Alone

If `parseQuantity("0")` returned `Ok(Quantity(0))` by bypassing the constructor somehow, the `map`/`flatMap` laws could still hold while the **Quantity domain contract is broken**. Both constructor invariants and **business semantics** must be tested.

## 37. JUnit 5: Testing Boundaries and Result Contracts

Place tests in `TypedValueContractDemoTest.java` in the same package as the sample program and add JUnit Jupiter 5 to the practice project.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class TypedValueContractDemoTest {

    @Test
    void validInputProducesTypedTotal() {
        var result =
            TypedValueContractDemo.quote(
                " 3 ",
                new TypedValueContractDemo.PriceCents(
                    2_500L
                )
            );

        assertEquals(
            "OK:7500",
            TypedValueContractDemo.render(result)
        );
    }

    @Test
    void missingInputIsExplicitError() {
        var price =
            new TypedValueContractDemo.PriceCents(
                2_500L
            );

        assertEquals(
            "ERR:MISSING_QUANTITY",
            TypedValueContractDemo.render(
                TypedValueContractDemo.quote(
                    null, price
                )
            )
        );

        assertEquals(
            "ERR:MISSING_QUANTITY",
            TypedValueContractDemo.render(
                TypedValueContractDemo.quote(
                    "  ", price
                )
            )
        );
    }

    @Test
    void invalidIntegerIsNotSentinel() {
        var result =
            TypedValueContractDemo.parseQuantity(
                "one"
            );

        assertEquals(
            new TypedValueContractDemo.Err<
                TypedValueContractDemo.Quantity,
                TypedValueContractDemo.DomainError
            >(
                TypedValueContractDemo.DomainError
                    .INVALID_INTEGER
            ),
            result
        );
    }

    @Test
    void outOfRangeHasDifferentErrorCode() {
        var result =
            TypedValueContractDemo.parseQuantity(
                "1001"
            );

        assertEquals(
            new TypedValueContractDemo.Err<
                TypedValueContractDemo.Quantity,
                TypedValueContractDemo.DomainError
            >(
                TypedValueContractDemo.DomainError
                    .QUANTITY_OUT_OF_RANGE
            ),
            result
        );
    }
}
```

### 37.1. Testing That One Error Branch Does Not Mask Another

Testing `"one"` and `"1001"` expects **two distinct error codes**. This verifies that parsing and range checking are not collapsed into a single ambiguous sentinel.

### 37.2. Tests Do Not Require Object Identity Comparison

Records have component-wise `equals`; `Err` instances with the same error code are compared by value. Do not use `assertSame` when the contract only requires content equality.

## 38. JUnit 5: Invariants and Overflow

```java
@Test
void invalidDomainValuesCannotBeConstructed() {
    assertThrows(
        IllegalArgumentException.class,
        () -> new TypedValueContractDemo
            .Quantity(0)
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> new TypedValueContractDemo
            .Quantity(1001)
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> new TypedValueContractDemo
            .PriceCents(-1L)
    );
}

@Test
void arithmeticOverflowIsTypedFailure() {
    var price =
        new TypedValueContractDemo.PriceCents(
            Long.MAX_VALUE
        );

    var result =
        TypedValueContractDemo.quote(
            "2", price
        );

    assertEquals(
        "ERR:MULTIPLICATION_OVERFLOW",
        TypedValueContractDemo.render(result)
    );
}

@Test
void zeroPriceIsValidButZeroQuantityIsNot() {
    var price =
        new TypedValueContractDemo.PriceCents(
            0L
        );

    assertEquals(
        "OK:0",
        TypedValueContractDemo.render(
            TypedValueContractDemo.quote(
                "5", price
            )
        )
    );

    assertEquals(
        "ERR:QUANTITY_OUT_OF_RANGE",
        TypedValueContractDemo.render(
            TypedValueContractDemo.quote(
                "0", price
            )
        )
    );
}
```

### 38.1. Two Types Both Containing Zero With Different Contracts

- `PriceCents(0)` is valid: free items.
- `Quantity(0)` is invalid: the demo rules require at least one unit.

That is why domain wrappers are more meaningful than making every parameter a raw `long` or `int`.

### 38.2. Overflow Errors Are Part of the Transformation

Even when both inputs are valid, the result can exceed the `long` range. Therefore `lineTotal` returns `Result` instead of always returning `TotalCents`.

## 39. Testing `map` and `flatMap` Laws on Both Branches

```java
@Test
void mapIdentityPreservesResult() {
    TypedValueContractDemo.Result<
        TypedValueContractDemo.Quantity,
        TypedValueContractDemo.DomainError
    > ok =
        TypedValueContractDemo.parseQuantity("3");

    var error =
        TypedValueContractDemo.parseQuantity("bad");

    assertEquals(
        ok,
        ok.map(java.util.function.Function.identity())
    );

    assertEquals(
        error,
        error.map(
            java.util.function.Function.identity()
        )
    );
}

@Test
void flatMapSkipsContinuationForError() {
    var parsed =
        TypedValueContractDemo.parseQuantity(
            "bad"
        );

    var invoked =
        new java.util.concurrent.atomic.AtomicInteger();

    var result = parsed.flatMap(quantity -> {
        invoked.incrementAndGet();

        return TypedValueContractDemo.lineTotal(
            new TypedValueContractDemo.PriceCents(
                2_500L
            ),
            quantity
        );
    });

    assertEquals(0, invoked.get());

    assertEquals(
        "ERR:INVALID_INTEGER",
        TypedValueContractDemo.render(result)
    );
}
```

### 39.1. Why Using AtomicInteger in Tests Does Not Make Domain Logic Stateful

The counter here is **test instrumentation** to observe whether the callback is invoked erroneously. The main domain function remains designed purely; do not put such a counter in production callbacks and assume the type system guarantees purity.

### 39.2. Stronger Property Tests

Generate many valid `Quantity` values and many `PriceCents` values, and verify that:

- If `price × quantity` fits in `long`, `quote` returns the value matching the oracle.
- If it exceeds `long`, `quote` returns `MULTIPLICATION_OVERFLOW`.
- For unparseable inputs, the pricing callback does not run.
- `map(identity)` preserves both `Ok` and `Err`.
- `flatMap` preserves `Err` and only invokes the continuation on `Ok`.

Law tests do not replace business tests; they add another form of evidence.

## 40. Property-Based Testing: Generating Data From Value Sets

If we view types as sets, we can design generators in two groups.

**Generator for valid values:**

```text
Quantity:
  1
  2
  100
  999
  1000

PriceCents:
  0
  1
  2500
  Long.MAX_VALUE
```

**Generator for raw out-of-domain data:**

```text
null
""
"  "
"abc"
"1.5"
"0"
"-1"
"1001"
"99999999999999999999999"
" 3 "
```

### 40.1. Input Partitioning Finds Bugs Effectively

Do not merely generate random numbers between 1 and 1000. Tests need meaningful partitions:

- Clearly valid values in the middle of the domain.
- Values right at the lower and upper boundaries.
- Values one unit outside the domain.
- Empty and blank text.
- Non-numeric text.
- Numbers exceeding parser range.
- Overflow on multiplication.
- Valid price 0.
- Locale/Unicode policy if the product supports multilingual data.

### 40.2. Shrinking Counterexamples

A property-based framework can shrink a long failing input down to `"0"`, `"-1"`, or a minimal overflowing pair of numbers according to how the generator is defined. That evidence is far easier to understand than merely reporting "100,000 tests passed."

## 41. An Example of Testing Laws via Value-Set Partitioning

For a parse function:

```text
parseQuantity : String → Result<Quantity,Error>
```

we can partition strings into groups:

```text
S_missing:
    null, blank

S_invalid:
    cannot be represented as int under the rules

S_out_of_range:
    representable integer, but outside 1..1000

S_valid:
    represents a number in 1..1000
```

Under the demo policy, each ordinary input belongs to **one group** and has one expected outcome. Note that **`null` is not a `String` instance**, yet it can still enter a Java reference parameter; we include it in the runtime input set controlled at the boundary.

### 41.1. Do Not Collapse All Cases Into One

If `"abc"`, `"0"`, and `null` all return `Optional.empty()`, tests only distinguish Success/Failure and cannot verify **error codes**. When the contract needs error information, `Result` expresses the specific groups.

### 41.2. Checking Coverage and Non-Overlap

Proper validation should define conditions in a clear order:

1. Null/blank → missing.
2. Parse failure → invalid integer.
3. Parsed but out of range → out of range.
4. Otherwise → valid `Quantity`.

Thanks to this ordering, a blank string is not arbitrarily reported as "invalid integer" in the current implementation.

## 42. Types and Transformations in a Functor: Preserving Context

A function:

```text
f : A → B
```

can be applied to a value **inside a context**:

```text
map(f) : Optional<A> → Optional<B>
```

Example:

```java
Optional<String> maybeName =
    Optional.of(" Lan ");

Optional<Integer> length =
    maybeName.map(String::strip)
        .map(String::length);
```

If `Optional` is empty, the mapper is not called to produce `B`. That is the semantics of `Optional`.

### 42.1. Two Functor Laws

**Identity**

```text
fa.map(id) = fa
```

**Composition**

```text
fa.map(f).map(g)
    =
fa.map(f.andThen(g))
```

for appropriate pure, non-null functions when reasoning extensionally.

### 42.2. Why Not Use `map` to Turn Errors Into Success?

With `Result`, `map` on `Err` keeps `Err`. To handle error recovery, use an operation with a dedicated contract such as `recover`/`orElse`, rather than calling `map` and expecting the callback to run on the error branch.

## 43. Monad and Chaining Fallible Transformations

When:

```text
parse : String → Result<Quantity,Error>
total : Quantity → Result<TotalCents,Error>
```

the function `String → Result<TotalCents,Error>` is built using **`flatMap`**.

```java
return parseQuantity(raw)
    .flatMap(quantity ->
        lineTotal(price, quantity)
    );
```

Not:

```java
parseQuantity(raw)
    .map(quantity ->
        lineTotal(price, quantity)
    );
```

because the second form has type:

```text
Result<Result<TotalCents,Error>,Error>
```

if type parameters are inferred accordingly.

### 43.1. Monad Laws Support Refactoring

If `f` and `g` are transformations returning the same `Result` context and compatible error type, the associativity law of `flatMap` allows regrouping computation chains without changing the value when preconditions hold.

### 43.2. Do Not Conflate Fail-Fast Monad With Error-Accumulating Applicative

`Result.flatMap` in the demo **stops at the first error**. If validating email, name, and password independently and you want to collect **all errors** in one pass, you need a `Validation`/Applicative model with an error-combining operation. That is a **different contract**, not achievable merely by renaming `flatMap`.

## 44. "Pure Functions" and "Immutable Data" Complement Each Other, Yet Are Not Identical

With:

```java
record Counter(int value) {}

static Counter increment(Counter counter) {
    return new Counter(
        Math.addExact(counter.value(), 1)
    );
}
```

`Counter` is an immutable value object by content; `increment` does not mutate the old `Counter`. This is a good model for reasoning:

```text
Counter(3) → Counter(4)
```

Yet `increment` can still throw `ArithmeticException` at `Integer.MAX_VALUE`. To make the function total over all `Counter` values, we would need to:

- Choose a wider result type.
- Choose an intentional saturating/wraparound policy.
- Return `Result<Counter,Overflow>`.
- Or narrow the input domain.

### 44.1. A Function Over Immutable Data Can Still Be Impure

```java
static long nextVersion(Counter counter) {
    return System.currentTimeMillis();
}
```

The input is immutable, yet the result depends on the clock. Practicing "types as value sets" must not lead one to automatically infer that every function on a record is pure.

### 44.2. Conversely, Local Mutation Can Keep an API Pure

```java
static long sumQuantities(
    List<Quantity> quantities
) {
    long total = 0L;

    for (Quantity quantity : quantities) {
        total = Math.addExact(
            total, quantity.value()
        );
    }

    return total;
}
```

The variable `total` is reassigned locally and does not escape. Given stable input and non-failing domain values, the function produces no external side effects. FP does not mean forbidding every mutable local variable.

## 45. Data Types and Performance Trade-Offs

Creating a record for each unit can cause allocation/boxing and GC pressure. Common trade-offs:

| Choice | Strengths | Trade-Offs |
| --- | --- | --- |
| `int`/`long` primitive | Compact and fast | Little domain meaning |
| `record Quantity(int)` | Clear invariants and domain name | Wrapper/object |
| `OptionalInt` | No `Integer` boxing for missing `int` | Carries no error reason |
| `Optional<Quantity>` | Easy to compose with objects | Possible allocation, carries no error |
| `Result<Quantity,Error>` | Typed outcome, clear error code | More objects/branches |
| `sealed` + records | Clear multi-case modeling | More cases/types to maintain |
| `BigInteger` | Exact arbitrary-size integers | Higher allocation/CPU than primitives |
| `List.copyOf` | Structural snapshot | Can copy in O(n) |

### 45.1. Correctness First, Benchmarks Second

If the domain requires overflow detection, do not replace `Math.multiplyExact` with wraparound `*` just to save CPU without changing the specification. For heavy workloads, run representative benchmarks and consider value wrappers, batch processing, primitive collections, or suitable representations.

### 45.2. Do Not Assume Fixed Object Costs Across All JVMs

The JIT can inline and eliminate some allocations in specific situations. Likewise, having many wrappers in heap does not automatically dictate actual latency. Use a profiler/JMH if performance is a requirement.

## 46. Readability: When Is Adding a Dedicated Type Too Much?

An extreme design:

```text
UserNameInput
UserNameTrimmed
UserNameNormalized
UserNameValidated
UserNameStored
UserNameDisplayed
...
```

can produce dozens of types that barely do more than rename things, complicating the API. Ask:

1. Does the new type carry a new **invariant** or **trust level**?
2. Does it prevent a parameter-swap bug that has happened or is likely to happen?
3. Is it used across multiple places?
4. Can the constructor enforce a clear invariant?
5. Do we need a distinct error policy for that stage?
6. Does the value cross a public API needing long-term stability/documentation?

If it is just a small formatting step inside a local method, a well-named `Function<String,String>` may suffice.

### 46.1. Types Do Not Replace Ubiquitous Business Language

`record Id(String value)` is less clear than `record ProductId(String value)` when `UserId` and `OrderId` also exist. Name types after the domain so readers understand **what set of values is represented**, not just that a primitive is wrapped.

## 47. A Bad Design Example: Multiple Flags Instead of a Sum Type

```java
record ApiResponse(
    boolean success,
    String payload,
    String errorCode
) {}
```

This type allows:

- `success=true`, yet `payload=null`.
- `success=false`, yet `errorCode=null`.
- `success=true` while `errorCode` also has a value.
- `success=false` while `payload` also has a value.

If the business only has **success carrying payload** or **failure carrying error**, a better model is:

```java
sealed interface ApiResponse
    permits ApiSuccess, ApiFailure {}

record ApiSuccess(String payload)
    implements ApiResponse {}

record ApiFailure(String code)
    implements ApiResponse {}
```

Add constructor checks so `payload`/`code` are non-null and non-blank if the contract requires it.

### 47.1. A Single Optional Field Is Not Necessarily Wrong

There are cases that genuinely may or may not exist, such as a nickname. `Optional<String>` at a boundary or an optional field depending on policy can be appropriate. What to avoid is **multiple optional fields with complex coupled constraints** that the model fails to express.

## 48. Another Bad Design Example: Overly Broad Type for Transition States

Suppose an API accepts:

```java
static void ship(Order order) {
    if (!order.isPaid()) {
        throw new IllegalStateException(
            "not paid"
        );
    }
}
```

If shipping is only valid for **paid** orders, we can consider:

```text
UnpaidOrder
    │ pay
    ▼
PaidOrder
    │ ship
    ▼
ShippedOrder
```

When:

```java
static ShippedOrder ship(PaidOrder order)
```

the compiler prevents callers from passing `UnpaidOrder` directly.

### 48.1. Yet the External World Still Changes

A payment can be refunded, charged back, or change status in an external system. A `PaidOrder` snapshot does not guarantee the real account is still in its latest state. In the imperative shell, consistency checks, transactions, and idempotency policies are still needed.

## 49. Data Types Are a Contract Across Layers

An application typically has:

```text
HTTP JSON / Database / CLI
          │
          ▼
      Raw values
          │ parse / validate
          ▼
    Domain values
          │ pure transforms
          ▼
  Result / domain events
          │
          ▼
Persistence / UI / messaging
```

At the **boundary**, untrusted data may be null, malformed, or missing fields. In the **core**, we work with domain types that uphold invariants.

### 49.1. Do Not Reuse Database Entities as Every Type

An ORM entity with setters, lazy loading, and DB lifecycle is usually ill-suited to be treated as an immutable value object. Projecting into value records at the boundary frees computations from external state and clarifies contracts.

### 49.2. Do Not Confuse Domain Contracts With Serialization Schemas

A Java record with invariants does not automatically ensure every HTTP payload is rejected properly or that errors return exact status codes. JSON parsing adapters, enum/version mapping, and error formatting are a separate layer that must be tested.

## 50. Checklist for Evaluating Type-Based Transformations

Before writing or refactoring a function, answer:

| Question | Desired Evidence |
| --- | --- |
| What is the input domain? | Description of the valid value set |
| What is the output codomain? | Result type and postconditions |
| Which inputs are invalid? | Boundary validation/constructors |
| Can values be null? | Clear contract, boundary checks |
| Is the function total over its domain? | Every valid input yields a declared outcome |
| Are there overflow/precision risks? | Explicit arithmetic policy |
| What happens on failure? | `Result`, `Optional`, or meaningful exception |
| Are product and sum confused? | Only valid cases are representable |
| Is there aliasing? | Snapshot/ownership discipline |
| Is the function pure? | No I/O or mutable global dependency |
| Do compositions type-check cleanly? | No unchecked casts needed |
| Will new cases break consumers? | Versioning/exhaustiveness plan |
| Are boundaries and invalid states tested? | Null, blank, range, overflow tests |
| Are laws tested? | Identity, composition, `Result` laws |
| Do type names reflect the domain? | Distinguish IDs/units/phases |
| Is the cost acceptable? | Benchmark when needed |

### 50.1. "Correct" Must Come From Requirements

An API accepting `Quantity(0)` is not inherently wrong; it is wrong **in this demo's specification**, where `Quantity` is defined as 1..1000. If the business allows empty carts, you may need `NonNegativeQuantity` or a separate type for available stock.

There is no "correct" value set out of context: **the business domain chooses the invariant; types help enforce that invariant**.

## 51. Step-by-Step Practice Exercises

### Exercise 1 — Value Sets of Boolean and Enum

Write the value set of `boolean` and a three-constant enum. Count cardinality without considering `null`; then explain why Java reference variables can still be `null`.

### Exercise 2 — Types and Business Domains

Given an `int` representing participant count from 1 to 100, write the valid value set and a `ParticipantCount` record enforcing the invariant.

### Exercise 3 — Product Type

Design `record Point2D(int x,int y)`. If each coordinate is restricted to 0..9, how many valid value pairs exist?

### Exercise 4 — Three Booleans

A status has `draft`, `published`, `archived`. Count the 8 combinations, identify valid business states, and replace them with an enum or sealed hierarchy.

### Exercise 5 — Sum Type With Payloads

Model `PaymentMethod = Card(token) | Bank(account) | Cash`. Add constructor checks for meaningful data, and test each branch.

### Exercise 6 — Nullable Fields

A record holds nullable `cardToken` and `bankAccount`. List the invalid states and compare with a two-branch sum type.

### Exercise 7 — Total vs. Partial Functions

Consider division `a/b`. Analyze the denominator domain, division-by-zero errors, and write an `OptionalInt` version.

### Exercise 8 — Result With Typed Error

Write `Result<ParsedPort,PortError>` to parse a port string in 1..65535. Distinguish `Missing`, `InvalidNumber`, and `OutOfRange`.

### Exercise 9 — Invariant Broken by Addition

Create `Quantity` constrained to 1..1000. Compute 900+200 and explain why `Quantity×Quantity→Quantity` is not total.

### Exercise 10 — Choosing an Appropriate Codomain

Change the addition in Exercise 9 to return `Result<Quantity,OverflowError>` or `TotalUnits`. Compare the two contracts clearly.

### Exercise 11 — Unit Wrappers

Create `Meters` and `Seconds`, both wrapping `long`. Write a function taking `Meters` and `Seconds` in order to compute velocity with a clear division-by-zero policy.

### Exercise 12 — Optional and Result

Implement a user lookup by ID returning `Optional<User>`, and an ID parser returning `Result<UserId,ParseError>`. Explain why the two failure branches have different meanings.

### Exercise 13 — Records and Aliasing

Create a record containing `List<Line>`, demonstrate that mutating the source list alters its contents. Fix it using `List.copyOf` and immutable `Line`.

### Exercise 14 — Generic Invariance

Explain why `List<Integer>` cannot be assigned to `List<Number>`. Write one function reading `List<? extends Number>` and one writing into `List<? super Integer>`.

### Exercise 15 — Raw Type Bypass

Use a raw `List` in a practice environment to observe heap pollution/`ClassCastException` risks. Do not use unchecked operations in production.

### Exercise 16 — Function Composition

Write `String→QuantityText→Quantity` using clear domain types. Distinguish fallible steps from non-fallible steps.

### Exercise 17 — Java 17 Result

Copy `TypedValueContractDemo` into a practice project. Test that `quote(" 3 ", PriceCents(2500))` produces `Ok(7500)`.

### Exercise 18 — Overflow

Use `PriceCents(Long.MAX_VALUE)`, `Quantity(2)`. Test `MULTIPLICATION_OVERFLOW`, rejecting wraparound.

### Exercise 19 — Null Policy

Test `parseQuantity(null)`, `parseQuantity("")`, and `new PriceCents(-1)`. Point out the difference between raw-input errors and constructor invariants.

### Exercise 20 — map and flatMap

Write two chains from `parseQuantity` to `lineTotal` using `map` and `flatMap`. Compare the result types and explain why flattening is needed.

### Exercise 21 — Functor Laws

Test `Result.map(identity)` on `Ok` and `Err`, then verify composition with two pure mappers.

### Exercise 22 — Monad Laws

Test left identity, right identity, and associativity of `flatMap` on both `Ok` and `Err`, using functions that always return non-null `Result`.

### Exercise 23 — Boundary Data Testing

Create property tests for `Quantity` covering 1, 1000, 0, 1001, -1, unparseable strings, and strings with whitespace.

### Exercise 24 — Typestate Design

Model `DraftOrder`, `ConfirmedOrder`, and `ShippedOrder`. Write functions accepting only valid types for each phase; compare with a record holding multiple flags.

### Exercise 25 — Reviewing a Real API

Pick a method with three primitive parameters of the same type. Evaluate risks of argument swapping, invalid states, sentinels/null, and runtime failures. Propose domain types, `Result`, or a simpler alternative with justification.

## 52. Self-Assessment Questions

1. What mental model is "types as value sets"?
2. What does the value set of `boolean` in Java consist of?
3. How many values does `byte` have?
4. How many bit representations does `int` have and what are its bounds?
5. Distinguish between the representable set and an application's valid domain.
6. Why is a raw `int` insufficient for a quantity in 1..1000?
7. What does `f : A→B` state about domain and codomain?
8. How does image/range differ from codomain?
9. How does a total function differ from a partial function?
10. Why is `parseInt` not total over all `String` values?
11. Can a non-terminating function be considered total in the mathematical sense?
12. What are three ways to represent expected errors at boundaries?
13. Does a product type mean "and" or "or"?
14. What is the cardinality of `A×B` for finite sets?
15. Does a sum type mean "and" or "or"?
16. What is the cardinality of `A+B` for two disjoint sets?
17. When do multiple Boolean flags cause invalid states?
18. How does `sealed interface` support sum-type modeling?
19. How can `record` model product types?
20. Are Java records automatically deeply immutable?
21. What limitation does `null` impose on reference-type modeling?
22. How many outcome kinds does `Optional<T>` have, and does it carry an error cause?
23. What does `Optional.ofNullable(null)` return?
24. Can an `Optional<T>` variable itself be `null`?
25. How does `Result<T,E>` differ from `Optional`?
26. Are `Ok` and `Err` products, sums, or both across layers?
27. When should `Unit` be used instead of `null` as a success result?
28. Why is `void` not completely identical to a `Unit` type?
29. How does an empty type differ from `null`?
30. How does typestate block wrong-phase operations?
31. Why do constructor invariants not prove every subsequent computation is valid?
32. How does `Math.multiplyExact` handle overflow?
33. Why should `PriceCents` and `Quantity` be separate types?
34. Why does `List.copyOf` not freeze mutable elements?
35. How can mutable aliases affect pure functions?
36. Are Java generics invariant?
37. Why does `List<Integer>` not automatically become `List<Number>`?
38. Is `? extends Number` suitable for a producer or a consumer?
39. When is `? super Integer` suitable?
40. Why does `Function<? super A,? extends B>` express input/output variance?
41. Which error kinds are distinguished in the parse-quantity case study?
42. What two errors do `"0"` and `"abc"` receive?
43. How does the demo program handle overflow?
44. How does `Result.map` differ from `Result.flatMap`?
45. Why can `map` with a `Result`-returning callback produce nested `Result`?
46. How are Functor identity and composition stated?
47. What does Monad associativity of `flatMap` mean?
48. Why do Monad laws not replace business invariant tests?
49. Why does Java type checking not automatically guarantee purity?
50. Why can immutable record values still be computed by impure clock-reading functions?
51. Where does the functional core / imperative shell model place validation?
52. Does an immutable snapshot guarantee the DB is always up to date?
53. When is a dedicated type useful and when does it only add complexity?
54. Why must unit tests check both outputs and errors?
55. What matters more than a "pretty type" when designing transformation contracts?

## 53. Concept Map Connecting to Other FP Concepts

```text
TYPE AS VALUE SET
        │
        ├── Product / Sum types
        │         │
        │         ├── record / sealed
        │         └── algebraic data types
        │
        ├── Domain / Codomain
        │         │
        │         ├── Function composition
        │         └── Higher-order functions
        │
        ├── Optional / Result
        │         │
        │         ├── Functor: map
        │         ├── Monad: flatMap
        │         └── Applicative: independent validation
        │
        ├── Constructor invariants
        │         │
        │         ├── Immutability
        │         └── Fewer invalid states
        │
        └── Runtime reality
                  │
                  ├── null / exceptions
                  ├── overflow / precision
                  ├── aliasing / concurrency
                  └── side effects / I/O
```

A good type helps **define which values are permitted to exist**. A good transformation helps **define which valid values map to which results**, which cases return errors, and whether any side effects occur.

Together they form a design style: **bring data from raw representations into trustworthy domain types, compute over stable values, and handle I/O at boundaries**.

## 54. Summary: From Type Names to Transformation Commitments

Thinking of "types as value sets" is not merely for counting states. It provides a practical design workflow:

```text
1. Identify the set of business-meaningful data.
                   │
                   ▼
2. Choose appropriate product/sum/wrapper types.
                   │
                   ▼
3. Enforce invariants when constructing values.
                   │
                   ▼
4. Write function signatures with clear domain/codomain.
                   │
                   ▼
5. Model expected errors with Optional/Result
   or exceptions per policy.
                   │
                   ▼
6. Ensure functions preserve invariants and purity
   within the core scope.
                   │
                   ▼
7. Test valid/invalid partitions,
   overflow, null, and map/flatMap laws.
```

Key takeaways:

- **Static types** help the compiler verify part of a contract, but are not completely synonymous with the **valid business value set**.
- **Product types** express "both together"; **sum types** express "one of the cases."
- **`record`** and **`sealed interface`** are useful Java 17 tools for expressing product/sum types, though `null`, aliasing, and invariants still need handling.
- **`Optional`** fits presence/absence; **`Result`** fits success/meaningful error; do not swap one for the other if error details must be preserved.
- **Total functions on a domain** require specifying input conditions and appropriate outcomes; a Java type signature alone does not prove termination, purity, or all runtime cases.
- **Function composition** requires matching output/input types; transformations with error context use `map`/`flatMap` according to contract.
- **Invariants can be broken by subsequent operations**, such as summing quantities past the domain limit or multiplying money into overflow. Result types must reflect that possibility.
- **Purity and immutability** are supported by data modeling, yet require effect discipline, ownership, and testing.

**Final question before accepting a function signature:** "Does every value permitted by the input type truly belong to the transformation's domain; if not, where is invalid data blocked, and which output or error accurately expresses the contract?" When the answers are expressed through types, invariants, and evidence-backed tests, code becomes easier to understand, easier to compose, and less burdened by invalid states.
