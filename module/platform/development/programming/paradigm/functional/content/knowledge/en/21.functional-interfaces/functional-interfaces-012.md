# Designing Domain Functional Interfaces When Built-in Types Lack Intent

Java provides many **functional interfaces** in `java.util.function`: `Function<T,R>`, `Predicate<T>`, `Consumer<T>`, `Supplier<T>`, `BiFunction<T,U,R>`, and specialized variants. They are sufficient for most simple transformations or callbacks. However, as a program grows, types like `Function<Order, Boolean>` or `Predicate<Customer>` sometimes **fail to tell readers which business rule the behavior represents**, whether a special error contract is needed, or whether side effects are permitted.

In such cases, a **domain-specific functional interface** can express intent clearly: `OrderEligibilityRule`, `PaymentAuthorizer`, `CustomerLookup`, or `ShippingQuoteCalculator`. Each name becomes part of the project's shared domain language. Java still allows **lambdas** and **method references**, while the target type now explicitly states responsibilities and constraints rather than merely the mathematical shape of a function.

This lesson sits in the **Java Functional Interfaces** chapter of the **Functional Programming** module. The focus is not on creating as many interfaces as possible, but knowing **when built-in interfaces suffice, when a custom type adds genuine value**, and how to design it while upholding pure functions, immutable data, lawful composition, and clear side-effect boundaries.

Examples favor **Java 8** to explain fundamentals. Each snippet presents part of an example; class and interface names introduced in earlier snippets may be reused in later ones.

## Learning Objectives

After this lesson, you will be able to:

1. Recognize when `Function`, `Predicate`, `Consumer`, and standard interfaces suffice, and analyze when a **domain-specific type name** is warranted.
2. Design an interface with a **single abstract method** (*single abstract method*, SAM) and use `@FunctionalInterface` to verify the contract.
3. Name the interface, SAM method, parameters, return type, and exceptions to reflect the **true meaning** of the computation.
4. Distinguish a **boolean rule**, a **reasoned decision**, an **I/O task**, and cases where errors should be returned as data.
5. Add `default`/`static` methods for composition when clear laws exist, avoiding distortion of domain semantics.
6. Avoid pitfalls of **overloading**, **generics**, **boxing**, **capture**, side effects, and checked exceptions.
7. Test functional interfaces at the functional, business-contract, and implementation-substitutability levels.

## 1. Why Can a Signature-Correct Function Type Still Lack Meaning?

Consider two callbacks:

```java
import java.util.function.Predicate;

Predicate<Order> canReceiveCoupon;
Predicate<Order> canBeShipped;
```

Both have type `Predicate<Order>`, meaning they take `Order` and return `boolean`. Yet they describe **two distinct business questions**. If a method accepts a generic `Predicate<Order>`, you could accidentally pass the shipping rule where the coupon rule was expected. The compiler accepts it because the type shapes are identical.

One improvement is naming **parameters and methods** clearly:

```java
void calculateCoupon(
        Order order,
        Predicate<Order> couponEligibility
) {
    // Use condition couponEligibility.test(order).
}
```

This can be **good enough** for small APIs where everyone understands the `Predicate`'s role. However, if rules are stored, passed across layers, implemented in multiple ways, carry extra contracts, or appear repeatedly at module boundaries, specialized types add value.

Example:

```java
@FunctionalInterface
interface CouponEligibility {
    boolean permits(Order order);
}

@FunctionalInterface
interface ShippingEligibility {
    boolean permits(Order order);
}
```

The two interfaces share **the same SAM shape**, yet are **two distinct nominal types**. Java does not automatically treat `CouponEligibility` and `ShippingEligibility` as interchangeable. That reduces accidental rule mix-ups while making public signatures speak the domain's language.

> A custom domain type does not by itself prove a lambda obeys the rule. It clarifies **what is being requested** and creates an anchor for documentation, tests, exception conventions, or composition rules. Correctness still depends on the implementation.

## 2. Before Creating a New Interface, Check Whether Built-ins Suffice

Standard interfaces are widely recognized:

| Standard interface | Abstract method | Typical role |
|---|---|---|
| `Function<T,R>` | `R apply(T value)` | Transformation `T → R` |
| `Predicate<T>` | `boolean test(T value)` | Condition check |
| `Consumer<T>` | `void accept(T value)` | Action taking `T` |
| `Supplier<T>` | `T get()` | Supplying value with no parameters |
| `UnaryOperator<T>` | `T apply(T value)` | Transformation `T → T` |
| `BinaryOperator<T>` | `T apply(T left,T right)` | Combining two `T`s into one `T` |
| `BiFunction<T,U,R>` | `R apply(T left,U right)` | Transforming two values |
| `Comparator<T>` | `int compare(T a,T b)` | Defining ordering relation |

For instance, if a small computation simply lowercases a username, do not create `UserNameLowercaser` just to replace `Function<String,String>`:

```java
import java.util.Locale;
import java.util.function.UnaryOperator;

UnaryOperator<String> lowercase =
        value -> value.toLowerCase(Locale.ROOT);
```

In a pure pipeline, the type and variable name already express behavior adequately. Creating extra interfaces can make code verbose and harder to discover.

### 2.1. Signs You Should Stick with Built-in Interfaces

- The callback is a **general technical transformation** without domain-specific rules.
- The function is used **locally**, just one or a few lines, and variable/parameter names convey intent clearly.
- API consumers already expect standard conventions: `map` taking `Function`, `filter` taking `Predicate`.
- No custom exception contract, lifecycle constraint, or domain-meaningful composition methods are needed.
- Built-in interfaces already provide `and`/`or`, `compose`/`andThen`, or primitive variants meeting your needs.

### 2.2. Signs You Should Consider a Domain Functional Interface

- Multiple behaviors **share the same signature yet must never be confused**.
- You need a **stable type name** appearing in public APIs or domain documentation.
- The result is not merely `boolean`/`void`, but a domain-specific decision or error payload.
- The contract involves specific **checked exceptions**, cancellation hooks, or preconditions.
- Multiple implementations share promises regarding **purity**, side-effect bounds, ordering, and edge-case behavior.
- You want to offer domain-meaningful **default methods** for composition or **static factories** encoding clear rules.

**Decision question:** does a custom interface provide clarity and error-prevention **beyond** what a well-named `Predicate<Order>` parameter already gives?

## 3. SAM Rules and `@FunctionalInterface`

Java accepts a lambda as an implementation of a **functional interface**: an interface whose abstract methods, after applying inheritance rules and `Object`-equivalent method rules, can be represented by **one functional method**.

```java
@FunctionalInterface
interface OrderEligibilityRule {
    boolean allows(Order order);
}

OrderEligibilityRule minimumAmount =
        order -> order.getTotalCents() >= 100_000L;
```

The `@FunctionalInterface` annotation instructs **the compiler to verify** that the interface satisfies this contract. It is syntactically optional, yet strongly recommended because it catches accidental addition of a second abstract method.

### 3.1. `default` and `static` Do Not Break SAM Status

```java
import java.util.Objects;

final class Customer {
    private final String id;
    private final boolean active;

    Customer(String id, boolean active) {
        this.id = Objects.requireNonNull(id, "id");
        this.active = active;
    }

    String getId() {
        return id;
    }

    boolean isActive() {
        return active;
    }
}

@FunctionalInterface
interface CustomerRule {
    boolean accepts(Customer customer);

    default CustomerRule negate() {
        return customer -> !this.accepts(customer);
    }

    static CustomerRule acceptAll() {
        return customer -> true;
    }
}
```

`accepts` is the single abstract method. `negate` is a `default` method with a body; `acceptAll` is a `static` method with a body. Thus, the interface remains a functional interface.

Interfaces can also contain `private` helper methods in supported Java versions (Java 9+), which does not change the SAM criteria.

### 3.2. Adding a Second Abstract Method Breaks the Contract

```java
// INVALID under @FunctionalInterface:
// @FunctionalInterface
// interface BrokenRule {
//     boolean accepts(Customer customer);
//     String describe(Customer customer);
// }
```

A single lambda cannot simultaneously implement two unimplemented behaviors. If you want to attach a description, consider **separate metadata**, a semantically valid `default` method, or a **full strategy object** that need not be a functional interface.

### 3.3. The SAM Name Should Express Its Responsibility

Compare:

```java
@FunctionalInterface
interface CustomerEligibility {
    boolean isEligible(Customer customer);
}

@FunctionalInterface
interface CustomerFormatter {
    String format(Customer customer);
}
```

`isEligible` and `format` help readers understand invocation semantics. When a callback carries domain meaning, do not default to naming it `apply` or `accept` just to mimic `Function`.

Still, a name like `validate` must match its return type: returning only `boolean` gives callers no **reason for failure**. If business logic requires explanations, design a `Decision` or `Result` return type rather than merely renaming the method.

## 4. Running Example: Order Approval Rules

Suppose a system checks whether an order can proceed to packing. We use a simple class that is immutable at the reference and primitive-attribute level, compatible with Java 8:

```java
final class Order {
    private final long totalCents;
    private final boolean customerActive;
    private final int itemCount;

    Order(long totalCents, boolean customerActive, int itemCount) {
        if (totalCents < 0 || itemCount < 0) {
            throw new IllegalArgumentException("Negative order data");
        }
        this.totalCents = totalCents;
        this.customerActive = customerActive;
        this.itemCount = itemCount;
    }

    long getTotalCents() {
        return totalCents;
    }

    boolean isCustomerActive() {
        return customerActive;
    }

    int getItemCount() {
        return itemCount;
    }
}
```

Because all fields are `final` and hold primitive types, this class permits no state mutation via its declared API. If fields contain `List`s or mutable objects, defensive copies or proper immutable structures are also required.

### 4.1. First Option: `Predicate<Order>`

```java
import java.util.function.Predicate;

Predicate<Order> customerActive = Order::isCustomerActive;
Predicate<Order> hasItems = order -> order.getItemCount() > 0;
Predicate<Order> meetsMinimum =
        order -> order.getTotalCents() >= 100_000L;

Predicate<Order> canPack =
        customerActive.and(hasItems).and(meetsMinimum);

Order example = new Order(150_000L, true, 2);
boolean allowed = canPack.test(example); // true
```

If the rule is used inside one local method, this is **clear and sufficient**. `Predicate.and` already implements logical AND combination, avoiding reimplementing common combinators.

### 4.2. When the Rule Becomes a Cross-Module Contract

Suppose rules pass between the order-policy layer, packing orchestration, and a testing library. We can give them dedicated names:

```java
@FunctionalInterface
interface PackingEligibility {
    boolean allows(Order order);
}

@FunctionalInterface
interface CouponEligibility {
    boolean allows(Order order);
}

final class PackingService {
    boolean check(Order order, PackingEligibility rule) {
        return rule.allows(order);
    }
}
```

Now a variable of type `CouponEligibility` **cannot automatically** be passed to a `PackingEligibility` parameter, even though both take `Order` and return `boolean`. Java's nominal type system enforces using the right concept.

```java
PackingEligibility activeAndNonEmpty =
        order -> order.isCustomerActive()
                && order.getItemCount() > 0;

PackingService service = new PackingService();
boolean result = service.check(
        new Order(40_000L, true, 3),
        activeAndNonEmpty
); // true
```

The benefit lies not in extra syntax, but in **the contract between modules**: it is specifically a *packing* rule, not an arbitrary condition.

## 5. When Boolean Is Not Enough: Returning a Reasoned Decision

A new requirement arrives: if an order is rejected, the UI must show why. `boolean` does not carry enough information; keeping `Predicate<Order>` and recalculating reasons elsewhere risks duplicated logic or inconsistent results.

We transition to a meaningful result type:

```java
final class Decision {
    private final boolean allowed;
    private final String reason;

    private Decision(boolean allowed, String reason) {
        this.allowed = allowed;
        this.reason = reason;
    }

    static Decision allow() {
        return new Decision(true, "");
    }

    static Decision reject(String reason) {
        if (reason == null || reason.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing rejection reason");
        }
        return new Decision(false, reason);
    }

    boolean isAllowed() {
        return allowed;
    }

    String getReason() {
        return reason;
    }
}

@FunctionalInterface
interface PackingPolicy {
    Decision evaluate(Order order);
}
```

A lambda now returns a **reasoned decision**:

```java
PackingPolicy policy = order -> {
    if (!order.isCustomerActive()) {
        return Decision.reject("Customer is inactive");
    }
    if (order.getItemCount() == 0) {
        return Decision.reject("Order has no items");
    }
    return Decision.allow();
};

Decision outcome = policy.evaluate(
        new Order(200_000L, false, 2)
);

// outcome.isAllowed() == false
// outcome.getReason() holds the rejection reason.
```

**Key design point:** using `PackingPolicy` is not merely renaming `Predicate`. It **changes the return domain** to express the real contract: "evaluate an order and return a decision."

### 5.1. When Should You Not Automatically Combine Two `Decision`s?

For booleans, `A && B` is straightforward. For `Decision`, you must also answer:

- If both rules reject, **keep only the first reason** or **accumulate all reasons**?
- If one rule has higher priority, should later rules be skipped?
- Are these rules pure and independent, or do they involve I/O?
- Does evaluation order affect user messages or computation cost?

Do not add `default PackingPolicy and(PackingPolicy other)` before defining those policies clearly. Meaningful composition laws are part of **business semantics**, not merely shorter call syntax.

## 6. Default Methods for Lawfully Composable Rules

For **pure boolean-returning rules**, we can design an interface supporting composition:

```java
import java.util.Objects;

@FunctionalInterface
interface OrderRule {
    boolean accepts(Order order);

    default OrderRule and(OrderRule other) {
        Objects.requireNonNull(other, "other");
        return order -> this.accepts(order)
                && other.accepts(order);
    }

    default OrderRule or(OrderRule other) {
        Objects.requireNonNull(other, "other");
        return order -> this.accepts(order)
                || other.accepts(order);
    }

    default OrderRule negate() {
        return order -> !this.accepts(order);
    }

    static OrderRule allowAll() {
        return order -> true;
    }

    static OrderRule denyAll() {
        return order -> false;
    }
}
```

This definition remains a **functional interface** because it has one abstract method `accepts`. `and`, `or`, and `negate` return **`OrderRule`**, keeping composition inside the domain type rather than degrading to `Predicate<Order>`.

```java
OrderRule active = Order::isCustomerActive;
OrderRule nonEmpty = order -> order.getItemCount() > 0;
OrderRule affordable =
        order -> order.getTotalCents() <= 500_000L;

OrderRule eligible = active.and(nonEmpty).and(affordable);

boolean accepted = eligible.accepts(
        new Order(120_000L, true, 2)
); // true
```

### 6.1. Laws That Should Hold for Pure Functions

For any valid order `x`, if `a`, `b`, and `c` are pure boolean rules, we expect:

\[
\begin{aligned}
(a\land b)(x) &= a(x)\land b(x),\\
((a\land b)\land c)(x) &= (a\land(b\land c))(x),\\
(a\land\mathrm{allowAll})(x) &= a(x).
\end{aligned}
\]

These are laws on **boolean values**. In Java, `&&` is **short-circuiting** AND: if the left side returns `false`, the right side is not called. Regrouping `a.and(b).and(c)` into `a.and(b.and(c))` still evaluates rules in order `a`, `b`, `c` under the defined `and` semantics. However, if an `OrderRule` logs, reads the clock, or mutates data, **reordering rules**, dropping a call, or duplicating a call can change side effects even if the final boolean stays the same.

Therefore, the API should explicitly document a **purity contract** if callers are expected to apply algebraic transformations. Never infer that `@FunctionalInterface` grants purity on its own.

### 6.2. Why Not Simply `extends Predicate<Order>`?

You could write:

```java
@FunctionalInterface
interface QuickOrderRule extends java.util.function.Predicate<Order> {
}
```

This is still a functional interface because it inherits `test(Order)` as its SAM. However, `Predicate.and(...)` returns **`Predicate<Order>`**, not `QuickOrderRule`. Pipelines lose the specialized domain type after composition.

If the API must keep returning its own type, define custom composition methods (like `OrderRule.and` above) or add clearly named adapter methods. Extending a standard interface aids reuse, yet requires carefully evaluating **return types**, **compatibility**, and everywhere callers might pass arbitrary `Predicate<Order>`s.

## 7. Checked Exceptions: A Practical Reason to Define a Custom SAM

`Function<T,R>.apply` declares no checked exceptions. A data-loading callback that can throw `IOException` cannot be passed directly to `Function` without catching, converting, or wrapping the error.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

// In Java 11+:
// Function<Path, String> reader = Files::readString;
// INVALID directly because Files.readString may throw IOException.
```

A specialized interface can make the error contract explicit:

```java
import java.io.IOException;
import java.nio.file.Path;

@FunctionalInterface
interface TextFileReader {
    String read(Path path) throws IOException;
}

// Java 11+:
// TextFileReader reader = java.nio.file.Files::readString;
```

`throws IOException` states **a technical failure mode** that the caller is responsible for handling or propagating. It does not make file reading pure; I/O remains a side effect.

### 7.1. Generic Interface for Checked Errors

If the same pattern appears across many boundaries:

```java
@FunctionalInterface
interface CheckedFunction<T, R, E extends Exception> {
    R apply(T input) throws E;
}
```

`CheckedFunction<Path,String,IOException>` expresses the same file-reading capability. However, it **communicates less domain intent** than `TextFileReader`. Depending on the API, weigh the trade-off:

| Design | Pros | Cons |
|---|---|---|
| `Function<Path,String>` | Standard, works directly with Stream | Cannot directly throw checked `IOException` |
| `CheckedFunction<Path,String,IOException>` | Widely reusable, explicit error type | Generic name; callbacks cannot be passed directly to all standard APIs |
| `TextFileReader` | Explicitly states behavior and exception | Increases number of types to manage |

### 7.2. Do Not Use `throws Exception` Indiscriminately

Putting `throws Exception` on every interface makes it hard for callers to distinguish data errors, network errors, and programmer bugs. When expected failure types are known, declare **specific types** or use a **typed result** like `Result<Data,ReadError>`.

If a data outcome like "customer not found" is a normal state, `Optional<Customer>` may fit. If multiple failure reasons must be conveyed, a `Result` or `Either` type is clearer than throwing exceptions for every branch.

## 8. Naming to Avoid Confusing Pure Computations with I/O Tasks

An interface name should indicate whether it represents a **data computation** or an **interaction with the external environment**:

```java
@FunctionalInterface
interface ShippingCostCalculator {
    long calculateCents(Order order);
}

@FunctionalInterface
interface ShippingLabelPublisher {
    void publish(Order order) throws java.io.IOException;
}
```

`calculateCents` suggests a computation over inputs; `publish` suggests an action sending or writing shipping labels to an external system. Both SAMs can be implemented with lambdas, yet **their side-effect contracts differ**.

### 8.1. Do Not Promise "Purity" by Name Alone

```java
ShippingCostCalculator badCalculator = order -> {
    long externalRate = System.currentTimeMillis() % 100;
    return order.getItemCount() * externalRate;
};
```

This compiles, yet depends on the clock. The same order at two different moments can get different prices. If a varying shipping rate is needed, **read the configuration at the boundary** and pass it in as data:

```java
@FunctionalInterface
interface ShippingQuoteCalculator {
    long calculateCents(Order order, long pricePerItemCents);
}

ShippingQuoteCalculator pureCalculator =
        (order, pricePerItemCents) ->
                order.getItemCount() * pricePerItemCents;
```

In production usage, add constraints on monetary amounts and `long` overflow checks. The purpose of the updated signature is making **the rate dependency** an explicit parameter rather than hidden state.

If the rate stays constant for an entire processing session, you can specialize a calculator:

```java
static ShippingCostCalculator calculatorFor(long centsPerItem) {
    return order -> order.getItemCount() * centsPerItem;
}

ShippingCostCalculator localPolicy = calculatorFor(2_000L);
```

This is **partial application via closure**: fixing configuration and returning a function taking an order. It fits higher-order functional style, provided `centsPerItem` is valid and held stable per contract.

## 9. Distinguishing Multiple Callbacks of the Same Shape

Suppose a method accepts **two distinct rules** that both have signature `Order → boolean`:

```java
import java.util.function.Predicate;

static boolean prepareOrder(
        Order order,
        Predicate<Order> canPack,
        Predicate<Order> canReceiveCoupon
) {
    return canPack.test(order)
            && canReceiveCoupon.test(order);
}
```

Swapping the two `Predicate<Order>` arguments still compiles while silently changing meaning. When both rules play genuinely distinct roles, custom interfaces catch that mistake:

```java
static boolean prepareOrderSafely(
        Order order,
        PackingEligibility packing,
        CouponEligibility coupon
) {
    return packing.allows(order)
            && coupon.allows(order);
}
```

Call site:

```java
PackingEligibility pack = order -> order.getItemCount() > 0;
CouponEligibility coupon =
        order -> order.getTotalCents() >= 100_000L;

boolean result = prepareOrderSafely(
        new Order(120_000L, true, 1),
        pack,
        coupon
);
```

Passing a **typed variable** of `CouponEligibility` into the `PackingEligibility` slot triggers a compile-time incompatibility error. This is the benefit of **nominal typing**.

**Important limitation:** when writing inline lambdas directly at the call site, a developer can still supply **the wrong business logic** to the right parameter type:

```java
prepareOrderSafely(
        new Order(50_000L, true, 1),
        order -> order.getTotalCents() > 0, // Matches PackingEligibility type.
        order -> order.getItemCount() > 0    // Matches CouponEligibility type.
);
```

Java cannot know whether those two boolean expressions match the parameter names. Custom interfaces prevent a **class of type-level mix-ups**, but cannot replace documentation and logic tests.

## 10. Target Typing and Overloading: Domain Types Have Pitfalls Too

Lambdas in Java have no standalone type; the **target type** is determined from the variable, parameter, or cast.

```java
PackingEligibility packing = order -> order.getItemCount() > 0;
CouponEligibility coupon = order -> order.getItemCount() > 0;
```

Two identical-looking lambdas compile against **two different functional interfaces**. An untyped lambda expression does not automatically become `Predicate<Order>` or any specific function type.

### 10.1. Do Not Overload Solely on Two SAMs with Identical Signatures

```java
class PolicyRegistry {
    void register(PackingEligibility rule) {}
    void register(CouponEligibility rule) {}

    void example() {
        // Ambiguous: both overloads take Order -> boolean.
        // register(order -> order.getItemCount() > 0);
    }
}
```

Having **two distinct business types** does not guarantee an inline lambda gives the compiler enough information to pick an overload.

Clearer alternatives:

```java
class ClearPolicyRegistry {
    void registerPackingRule(PackingEligibility rule) {}
    void registerCouponRule(CouponEligibility rule) {}
}

ClearPolicyRegistry registry = new ClearPolicyRegistry();
registry.registerPackingRule(
        order -> order.getItemCount() > 0
);
```

Or keep overloads and pass **explicitly typed variables**, whose types disambiguate the overload. For public APIs, distinct method names per responsibility are generally easier to use than forcing callers to cast lambdas.

### 10.2. Do Not Arbitrarily Expand a Published SAM

Once a library publishes `PackingEligibility` as a functional interface, adding a **second abstract method** breaks lambda compatibility and can break downstream builds. You may add a `default` method when semantics and compatibility fit, yet API additions must still check name clashes, behavioral contracts, and versioning plans.

Treat the SAM signature as a **stable library contract**, not a dumping ground for every new feature request.

## 11. Generic Interfaces, Primitives, and Boxing Cost

A generic functional interface:

```java
@FunctionalInterface
interface Transformer<A, B> {
    B transform(A value);
}
```

Shape-wise, it closely mirrors `Function<A,B>`. Without adding domain meaning, laws, exceptions, or distinct usage rules, this new type may just be a **duplicate of the standard API**.

### 11.1. Avoid Creating Generic Interfaces Just to Rename

For example, a `Mapper<T,R>` with `R map(T value)` and no extra contract forces developers to choose unnecessarily between `Mapper`, `Function`, and `UnaryOperator`. Domain type names should clarify **genuinely distinct responsibilities**, not merely rename `apply` to `map`.

### 11.2. When Working with Primitive Types

`Function<Integer,Integer>` involves **boxing/unboxing**, whereas `IntUnaryOperator` directly takes and returns `int`:

```java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

Function<Integer, Integer> boxed = n -> n + 1;
IntUnaryOperator primitive = n -> n + 1;

int a = boxed.apply(5);
int b = primitive.applyAsInt(5);
```

In loops processing very large counts, primitive interfaces like `IntPredicate`, `LongUnaryOperator`, or `ToIntFunction<T>` avoid unnecessary boxing. Still, **do not invent** `InvoiceCentsOperator` everywhere purely for speculative optimization: measure performance, weigh domain semantics, and check numeric bounds.

If `long` represents money, timestamps, and IDs alike, meaningful wrappers such as `Money` or `Duration` may matter more than avoiding boxing. This is a **trade-off between domain type safety and runtime overhead**.

### 11.3. Two Parameters Might Belong Together as One Input Object

Instead of growing a SAM's parameter count indefinitely:

```java
@FunctionalInterface
interface TaxFunction {
    long calculate(long subtotalCents, int taxBasisPoints);
}
```

you can define an explicit data object when inputs belong together as one concept:

```java
final class TaxInput {
    final long subtotalCents;
    final int basisPoints;

    TaxInput(long subtotalCents, int basisPoints) {
        if (subtotalCents < 0
                || basisPoints < 0
                || basisPoints > 10_000) {
            throw new IllegalArgumentException("Invalid TaxInput");
        }
        this.subtotalCents = subtotalCents;
        this.basisPoints = basisPoints;
    }
}

@FunctionalInterface
interface TaxCalculator {
    long calculateCents(TaxInput input);
}
```

`TaxInput` models **two values that always travel together**. Production code still needs rounding policies, overflow checks, and numeric domain invariants. Moving to one parameter makes APIs easier to compose with unary functions, though that is not the sole reason to introduce a value object.

## 12. Complete Example: Functional Core and Imperative Shell

Suppose a service processes an order in two phases:

1. **Evaluate** packing rules using available data.
2. If allowed, **dispatch a request** to the label-publishing service.

We can separate these two responsibilities into two differently named functional interfaces:

```java
@FunctionalInterface
interface PackingPolicy {
    Decision evaluate(Order order);
}

@FunctionalInterface
interface LabelPublisher {
    void publish(Order order) throws java.io.IOException;
}
```

In a real Java file, only **one declaration** of `PackingPolicy` is needed; this snippet repeats the signature to show the relationship, not to require duplicating the earlier declaration.

Orchestration layer:

```java
import java.io.IOException;

final class PackingWorkflow {
    private final PackingPolicy policy;
    private final LabelPublisher publisher;

    PackingWorkflow(PackingPolicy policy, LabelPublisher publisher) {
        this.policy = java.util.Objects.requireNonNull(policy);
        this.publisher = java.util.Objects.requireNonNull(publisher);
    }

    Decision process(Order order) throws IOException {
        Decision decision = policy.evaluate(order);
        if (!decision.isAllowed()) {
            return decision;
        }

        publisher.publish(order);
        return decision;
    }
}
```

`PackingPolicy` can be designed as a **pure computation** (order in, decision out), easy to test. `LabelPublisher` is the **side-effect boundary**: it can talk to the network and throw `IOException`. Separating names, types, and responsibilities prevents callers from mistaking an I/O call for a pure data transformation.

### 12.1. Testing Business Logic Without Network Calls

```java
PackingPolicy simplePolicy = order ->
        order.getItemCount() > 0
                ? Decision.allow()
                : Decision.reject("Empty cart");

Order empty = new Order(0L, true, 0);
Decision denied = simplePolicy.evaluate(empty);

if (denied.isAllowed()) {
    throw new AssertionError("Empty order must be rejected");
}
```

We can feed many `Order` values through the same policy and verify `Decision` outputs **without opening any connections**. That is how we test the pure core via inputs and outputs.

### 12.2. Testing Orchestration with a Fake Publisher

```java
final class FakePublisher implements LabelPublisher {
    int called = 0;

    @Override
    public void publish(Order order) {
        called++;
    }
}

FakePublisher fake = new FakePublisher();
PackingWorkflow workflow = new PackingWorkflow(simplePolicy, fake);

Decision deniedAgain = workflow.process(empty);

if (deniedAgain.isAllowed() || fake.called != 0) {
    throw new AssertionError("Must not publish label for empty order");
}
```

The fake holds mutable state **solely to record calls in tests**. That does not make business logic mutable, and it verifies that orchestration skips side effects when the order is rejected. In real systems, also test paths where `publish` throws `IOException` and ensure retries do not create duplicate labels.

### 12.3. Domain Interfaces Do Not Automatically Guarantee Transaction Semantics

A `void publish` method does not prove a label was created **exactly once** in an external system. If operations can retry, cancel, or fail mid-way, the business contract may require **idempotency keys**, typed results, controlled retries, or durable transactions.

Designing functional interfaces should express behavior clearly, **without treating the name `publish` or `@FunctionalInterface` as a guarantee of atomicity or I/O reliability**.

## 13. Testing Contracts and Substitutability of Implementations

When multiple lambdas, method references, and classes implement the same functional interface, callers expect a **shared contract**. Tests should cover:

| Contract aspect | Verification question | Example |
|---|---|---|
| Input domain | Which values are accepted vs rejected? | `Order` with non-negative total |
| Result meaning | What do `true`/`false` or `Decision` signify? | Rejection must include a reason |
| Purity | Do identical inputs yield identical outputs? | No `currentTimeMillis` inside policy |
| Immutability | Does the implementation mutate `Order`? | Never alters cart items |
| Exceptions | Which failures cross the boundary? | `LabelPublisher` throws `IOException` |
| Composition structure | Do `and`, `or` short-circuit as specified? | Does not evaluate right rule once decided |
| Side effects | What happens on retry or cancellation? | Does not create duplicate labels |
| Substitutability | Do implementations honor the same contract? | Fake and production publishers play the same role |

### 13.1. Example: Testing the Identity Law of `and`

With `OrderRule` from Section 6:

```java
OrderRule hasItems = order -> order.getItemCount() > 0;
OrderRule unchanged = hasItems.and(OrderRule.allowAll());

Order a = new Order(0L, true, 0);
Order b = new Order(20_000L, true, 2);

if (unchanged.accepts(a) != hasItems.accepts(a)) {
    throw new AssertionError("Law failed on empty order");
}
if (unchanged.accepts(b) != hasItems.accepts(b)) {
    throw new AssertionError("Law failed on non-empty order");
}
```

Finite test cases catch bugs, though they do not **prove the law for all inputs**. Defining `and` with pure boolean logic enables stronger general reasoning. If rules have side effects, also test **call order** and decide whether composition refactoring remains permitted.

## 14. Ineffective Designs to Avoid

### 14.1. Custom Interface That Merely Clones `Function`'s Shape

```java
@FunctionalInterface
interface MyFunction<T, R> {
    R apply(T value);
}
```

Without adding meaning beyond `Function<T,R>`, this complicates the API without preventing errors. New type names should **carry domain semantics or a distinct contract**, not duplicate standard tools.

### 14.2. Creating Too Many Nearly Identical Policy Types

If every tiny condition spawns a new interface, type count and adapter conversions explode. Reserve custom interfaces for **durable domain concepts**, not one-off lambdas. Local logic can keep using `Predicate`, `Function`, and small named helper methods.

### 14.3. Interface Name Suggests One Thing While Returning Another

A `CustomerValidator` returning `boolean` misleads callers who expect a list of validation errors. A `PaymentProcessor` returning `String` leaves unclear whether it returns a transaction ID, status, or message. Design the **return type first** before finalizing the interface name.

### 14.4. Mixing Pure Computation with State Mutation

```java
OrderRule unsafe = order -> {
    auditLog.add("checked"); // Out-of-scope side effect.
    return order.getItemCount() > 0;
};
```

If `auditLog` is a mutable list, `unsafe`'s behavior depends on environment and call count. When short-circuit `and` runs, later rules may **not execute**, altering audit counts unpredictably. If auditing is mandatory, separate it from a rule promising purity.

### 14.5. Leaving `null` and Failure Handling Unspecified

A `CustomerLookup` returning `Customer` that might return `null` makes it hard for callers to know whether "not found" is valid or an error. Consider:

```java
@FunctionalInterface
interface CustomerLookup {
    java.util.Optional<Customer> findById(String id);
}
```

`Optional<Customer>` expresses **presence/absence of a result**. If permission or network failure reasons are needed, `Optional` alone is insufficient; use a structured error type or async API. Likewise, never use `Optional` to silently swallow infrastructure exceptions.

### 14.6. Expecting Annotations to Enforce Business Rules

`@FunctionalInterface` only verifies **interface shape**; it does not check that lambdas are pure, avoid mutating data, skip network calls, or avoid unchecked exceptions. Those guarantees rely on documentation, code review, testing, and clean I/O boundaries.

## 15. Process for Designing Domain Functional Interfaces

A workflow to follow before publishing an API:

1. **Write usage scenarios.** Who supplies the callback? When is it called? Which domain values go in and out?
2. **Try standard interfaces first.** Try `Predicate<Order>`, `Function<A,B>`, or `Consumer<T>` to see if method and parameter names suffice.
3. **Identify gaps.** Is there risk of mixing up two identically shaped callbacks? Are there checked exceptions, reasoned decisions, or domain-specific composition rules?
4. **Name the concept.** Pick `PackingPolicy` over `OrderFunction` if it represents a packing rule.
5. **Define the minimal SAM.** A method like `evaluate(Order) -> Decision` should state its exact job and require only parameters genuinely belonging to the computation.
6. **Clarify errors and side effects.** Return `Optional`, `Result`, or declare `throws` per semantics; do not disguise I/O inside a pure-looking computation.
7. **Add default methods only with clear laws.** For predicates, `and`/`or` may fit; for multi-reason `Decision`s, decide error-accumulation policy first.
8. **Check call-site ergonomics.** Test lambdas, method references, implementing classes, overloads, naming, and type inference.
9. **Test the contract and edge cases.** Cover invalid data, side-effecting callbacks, missing values, and implementation substitution.
10. **Preserve evolvability.** Avoid adding a second abstract method or changing the SAM signature once an API is widely used.

**The desired outcome** is not having more interfaces, but **readers understanding responsibilities accurately and the compiler catching important mix-ups**.

## 16. Self-Check Exercises

**Question 1.** When does `Predicate<Order>` suffice, and when should you define a separate `PackingEligibility`? State two benefits and one cost of a custom type.

**Question 2.** Write an `InvoiceApprover` interface with a single SAM taking `Invoice` and returning `boolean`. Name the method to reflect business behavior and annotate with `@FunctionalInterface`.

**Question 3.** Why can an interface with one abstract method, two `default` methods, and one `static` method still be a functional interface?

**Question 4.** A new requirement asks to return **the reason an order was rejected**. Should you keep returning `boolean` or define a `Decision`/`Result` type? Why?

**Question 5.** Write a default `negate` method for an interface with SAM `boolean accepts(Order order)`. When does rule purity become important?

**Question 6.** Why doesn't `Function<Path,String>` directly accept `Files::readString` in Java 11 without extra handling? Propose an appropriate custom SAM signature.

**Question 7.** Both `PackingEligibility` and `CouponEligibility` have `boolean allows(Order order)`. Does declaring them prevent every business-logic mix-up?

**Question 8.** Why can overloading `register(PackingEligibility)` and `register(CouponEligibility)` make `register(order -> true)` ambiguous? Propose an API fix.

**Question 9.** What are the pros and considerations of `OrderRule extends Predicate<Order>` when calling `and`?

**Question 10.** Why shouldn't `ShippingCostCalculator` read `System.currentTimeMillis()` to compute prices if advertised as pure? How should the contract change?

**Question 11.** Explain why `LabelPublisher` cannot guarantee by type name alone that requests won't be sent twice on retries.

**Question 12.** A project creates `MyFunction<T,R>` merely to rename `apply` to `transform`, adding no other contract. Evaluate this choice.

**Question 13.** If using `OrderRule.and(...)` with callbacks logging to an external list, why can't you assume `a.and(b)` can be replaced by `b.and(a)` or `a.and(a)` simplified to `a` solely because boolean outputs match?

<details>
<summary>Suggested answers</summary>

1. `Predicate<Order>` suffices for local technical conditions. `PackingEligibility` helps when the rule is a cross-module contract needing protection against mix-ups with same-signature callbacks. The trade-off is maintaining extra types and adapters.
2. Example: `@FunctionalInterface interface InvoiceApprover { boolean approves(Invoice invoice); }`.
3. Because only **one abstract method** needs implementation by a lambda; `default` and `static` methods supply their own bodies and do not add to the SAM count.
4. Use a structured `Decision` or `Result` type when callers need reasons. `boolean` only expresses yes/no, carrying no explanatory data.
5. `default OrderRule negate() { return order -> !this.accepts(order); }`. When callbacks have side effects, applying logical laws and refactoring pipelines can change observable outcomes.
6. `Files.readString` can throw checked `IOException`, which `Function.apply` does not declare. Example: `@FunctionalInterface interface TextFileReader { String read(Path path) throws IOException; }`.
7. No. They prevent **passing typed variables to the wrong parameter**, yet a lambda with wrong logic can still be passed to any interface with a matching SAM.
8. An untyped lambda matches both SAMs. Use distinct method names `registerPackingRule` and `registerCouponRule`, or pass explicitly typed variables.
9. Inheriting provides access to `Predicate`'s built-in methods. However, `Predicate.and` returns `Predicate<Order>`, which loses the `OrderRule` domain type.
10. Reading the clock makes identical inputs yield varying outputs. Read the timestamp or rate at the boundary and pass it as data/configuration into the calculation.
11. Publishing labels is I/O; retries can duplicate effects. Idempotency protocols, durable persistence, retry policies, and integration tests with external systems are required.
12. Without extra semantics, it merely duplicates `Function<T,R>` and adds complexity. Prefer standard interfaces unless a genuine domain contract is needed.
13. `a.and(b)` and `b.and(a)` can call callbacks in **different orders** and short-circuit different branches; `a.and(a)` can invoke `a` twice, whereas `a` runs once. Logs, state, or exceptions may therefore differ. To apply algebraic laws over **observable behavior**, rules must be pure with explicit contracts.

</details>

## Key Takeaways

- **Prefer `java.util.function` when clear enough**: `Function`, `Predicate`, `Consumer`, and standard variants keep APIs concise, familiar, and composable.
- **Define domain functional interfaces when the type name adds a real contract**: domain meaning, preventing same-signature callback mix-ups, error types, I/O, or custom composition.
- **`@FunctionalInterface` checks the SAM contract**, without automatically guaranteeing purity, immutability, concurrency safety, or error handling.
- **Method names and return types must match intent**: `boolean` for simple conditions; `Decision`/`Result` when reasons and error policies are needed.
- **Default methods** can compose rules when semantics are clear; avoid defining `and` on complex decisions until multi-reason policies are specified.
- **Avoid over-engineering and ambiguous overloads**: custom types only add value when they make APIs clearer and harder to misuse, not because every lambda needs its own custom interface.
