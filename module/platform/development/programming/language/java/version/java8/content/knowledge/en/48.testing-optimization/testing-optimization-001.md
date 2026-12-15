# Testing Lambdas via Functional Interfaces in Java

A lambda expression provides an implementation for a **functional interface**. When testing a lambda, we need to identify the contract declared by the interface: what inputs are accepted, what results must be returned, what side effects are allowed to occur, and what exceptions are propagated. Then we verify the behavior with intentional inputs.

A lambda is not a separate API that can be tested by inspecting hidden compiler-generated class names. **The target type of a lambda is a functional interface**; therefore, tests should work with the interface and its behavior. This approach applies to custom interfaces and standard types in `java.util.function` such as `Predicate`, `Function`, `Consumer`, `Supplier`, and `UnaryOperator`.

This article uses lambda syntax from Java 8, a standalone program that runs on Java 8+, and modern testing examples using JUnit Jupiter 6.1.3 for a Java 17+ runtime. The core part does not depend on a testing framework. The examples focus on return values, boundary conditions, side effects, exceptions, composition, closures, and passing lambdas into services.

## 1. Functional interfaces as the testing contract

A functional interface is an interface with exactly **one abstract method** serving as its functional method. The interface can still have default methods, static methods, or methods corresponding to public methods of `Object` without losing its functional nature. The `@FunctionalInterface` annotation expresses design intent and helps the compiler report an error if an extra abstract method is accidentally added to the interface.

~~~java
@FunctionalInterface
interface DiscountPolicy {
    BigDecimal discountFor(Order order);
}
~~~

Lambda:

~~~java
DiscountPolicy tenPercent =
        order -> order.getSubtotal().multiply(new BigDecimal("0.10"));
~~~

The variable `tenPercent` has type `DiscountPolicy`. The functional method is `discountFor`; when calling `tenPercent.discountFor(order)`, the lambda receives the order and returns the discount amount.

### 1.1. Lambdas are tested through their target type

The compiler needs to know the functional interface type to infer parameter and result types:

~~~java
Predicate<String> nonEmpty = text -> !text.isEmpty();
Function<String, Integer> length = text -> text.length();
Consumer<String> printer = text -> System.out.println(text);
Supplier<String> greeting = () -> "Hello";
~~~

These four lambdas have four different functional interfaces. Tests should declare a variable with an explicit target type and then invoke the functional method, or pass the lambda into a method that accepts that exact interface.

A standalone lambda cannot be declared without a target type in every context. When encountering a compile error or overload ambiguity, check the parameter type of the method accepting the lambda before modifying the lambda body.

### 1.2. Common functional interfaces

| Interface | Functional method | Shape | Used to test |
|---|---|---|---|
| `Predicate<T>` | `test(T)` | T → boolean | Conditions, validation, filtering |
| `Function<T,R>` | `apply(T)` | T → R | Transformations, calculations |
| `Consumer<T>` | `accept(T)` | T → void | Side effects, recording events |
| `Supplier<T>` | `get()` | () → T | Values produced on invocation |
| `UnaryOperator<T>` | `apply(T)` | T → T | Same-type transformation |
| `BiFunction<T,U,R>` | `apply(T,U)` | (T,U) → R | Calculations from two inputs |
| `BiPredicate<T,U>` | `test(T,U)` | (T,U) → boolean | Conditions with two inputs |
| `BinaryOperator<T>` | `apply(T,T)` | (T,T) → T | Combining two values of the same type |

Primitive variants such as `IntPredicate`, `IntUnaryOperator`, `ToIntFunction<T>`, and `LongSupplier` help avoid boxing/unboxing on hot or suitable code paths. Choose the interface matching the business shape; do not use `Function<T,Boolean>` when `Predicate<T>` expresses the contract more clearly.

### 1.3. Why use @FunctionalInterface?

~~~java
@FunctionalInterface
interface TaxCalculator {
    BigDecimal calculate(BigDecimal amount);

    default BigDecimal calculateWithMinimum(
            BigDecimal amount, BigDecimal minimum) {
        BigDecimal result = calculate(amount);
        return result.max(minimum);
    }
}
~~~

The interface remains valid because it has only one abstract method; default methods do not create additional functional methods. The annotation helps the compiler enforce the design intent. It is **not a test framework annotation**, and it does not automatically run tests or verify lambda logic.

## 2. Test the contract first, not the lambda's implementation details

There are three common testing scopes:

1. **Testing the lambda directly:** create the lambda with a functional interface, pass inputs, and check the result/side effects.
2. **Testing a component that uses a lambda:** pass a lambda into a constructor or method, then check the component's behavior.
3. **Integration testing:** wire the component with real implementations, such as a repository, filesystem, HTTP client, or framework callback.

Each scope answers a different question. Direct lambda tests verify the rule's logic; component tests verify that the component invokes the rule at the right time and handles the result properly; integration tests verify that real adapters work with external dependencies.

### 2.1. Testing a Predicate directly

~~~java
Predicate<Integer> isPositive = value -> value > 0;

assertTrue(isPositive.test(5));
assertFalse(isPositive.test(0));
assertFalse(isPositive.test(-3));
~~~

The test covers three regions: positive, zero, and negative. If business requirements specify greater than or equal to 0, testing at the boundary will catch the bug of using `>` instead of `>=`.

### 2.2. Testing a Function

~~~java
Function<String, Integer> countCharacters =
        text -> text.length();

assertEquals(Integer.valueOf(5), countCharacters.apply("hello"));
assertEquals(Integer.valueOf(0), countCharacters.apply(""));
~~~

For transformation functions, test normal, empty, boundary, and null data if the contract specifies null handling. Do not assume a lambda must accept null; define upfront what the interface is allowed to receive.

### 2.3. Testing a Consumer by observing side effects

~~~java
List<String> sent = new ArrayList<String>();
Consumer<String> sender = message -> sent.add(message);

sender.accept("order-created");

assertEquals(Collections.singletonList("order-created"), sent);
~~~

`Consumer` returns void, so the observable outcome is its side effect. Tests should verify the recorded content, invocation count, and order if order is part of the contract. Do not merely assert that the test does not throw an exception.

### 2.4. Testing a Supplier and execution timing

~~~java
AtomicInteger calls = new AtomicInteger();
Supplier<String> value = () -> {
    calls.incrementAndGet();
    return "ready";
};

assertEquals(0, calls.get());
assertEquals("ready", value.get());
assertEquals(1, calls.get());
~~~

A `Supplier` only produces a result when `get()` is called. Tests can verify laziness and invocation count. Do not assume every `get()` call must return a new object; the `Supplier` contract does not require a new or distinct result on each invocation.

## 3. Designing components to accept lambdas

A testable component can accept functional interfaces via its constructor or methods. For example, checkout needs three independent rules:

- `Predicate<Order>` decides whether an order is eligible.
- `DiscountPolicy` calculates the discount amount.
- `Consumer<Order>` records the order after valid processing.

~~~java
@FunctionalInterface
interface DiscountPolicy {
    BigDecimal discountFor(Order order);
}

final class Checkout {
    private final Predicate<Order> eligible;
    private final DiscountPolicy discountPolicy;
    private final Consumer<Order> audit;

    Checkout(Predicate<Order> eligible,
             DiscountPolicy discountPolicy,
             Consumer<Order> audit) {
        this.eligible = eligible;
        this.discountPolicy = discountPolicy;
        this.audit = audit;
    }

    BigDecimal total(Order order) {
        if (!eligible.test(order)) {
            throw new IllegalArgumentException("order is not eligible");
        }
        BigDecimal discount = discountPolicy.discountFor(order);
        if (discount.signum() < 0
                || discount.compareTo(order.getSubtotal()) > 0) {
            throw new IllegalStateException("invalid discount");
        }
        BigDecimal total = order.getSubtotal().subtract(discount);
        audit.accept(order);
        return total;
    }
}
~~~

This is an **illustrative code snippet**; the `Order` class and imports are provided in the complete program in section 10. Constructor injection allows each test to provide small, deterministic rules. There is no need to initialize a database, network client, or framework if the test only needs to verify checkout logic.

### 3.1. Testing a component with fake lambdas

~~~java
List<String> audit = new ArrayList<String>();

Checkout checkout = new Checkout(
        order -> order.isActive(),
        order -> new BigDecimal("5.00"),
        order -> audit.add(order.getId()));
~~~

This is a simple test double: the lambdas describe the exact behavior the test needs. For single-method interfaces, a lambda is often easier to read than a verbose mock class.

### 3.2. Do not confuse testing the lambda with testing the component

Suppose the predicate is wrong due to an eligibility condition. Testing the predicate separately verifies the rule. If the predicate is right but checkout still invokes audit when the order is invalid, that is a component bug; the checkout test must catch that bug.

| Test | Controlled input | What to verify |
|---|---|---|
| Direct rule | Order | Predicate/discount returns the right result |
| Checkout | Order + injected rules | Calls the right rules in the right order |
| Audit adapter | Event/order | Stores/sends the event properly |
| Integration | Real DB/network | Adapter and external system interact properly |

## 4. Categories of cases to test

### 4.1. Normal values and boundary conditions

For a fee-calculating lambda, test at least normal values, 0, the maximum supported value, negative numbers, and points immediately before/after thresholds. Using concrete data helps tests express business rules.

~~~java
Predicate<BigDecimal> freeShipping =
        amount -> amount.compareTo(new BigDecimal("500000")) >= 0;

assertFalse(freeShipping.test(new BigDecimal("499999")));
assertTrue(freeShipping.test(new BigDecimal("500000")));
assertTrue(freeShipping.test(new BigDecimal("500001")));
~~~

For monetary amounts, use `BigDecimal` and specify appropriate scale/rounding. Do not use `double` for monetary comparisons if the contract requires decimal precision.

### 4.2. Side effects and invocation counts

When a lambda is a `Consumer` or callback, check:

- Whether it was called.
- Whether it was called the exact number of times.
- Whether it received the right arguments.
- Whether the order is right if required.
- That it is not called when validation fails.

~~~java
List<String> events = new ArrayList<String>();
Consumer<String> record = events::add;

record.accept("created");
record.accept("paid");

assertEquals(Arrays.asList("created", "paid"), events);
~~~

The method reference `events::add` has the same target type `Consumer<String>` as the equivalent lambda. Both lambdas and method references can be tested against the same contract.

### 4.3. Exceptions and error conditions

A lambda can throw unchecked exceptions; callers usually receive that exception directly unless there is a catch/translation layer. Tests must specify the expected exception type and important message details, while also verifying that side effects do not occur after an error.

~~~java
Predicate<String> validCode = code -> {
    if (code == null) {
        throw new IllegalArgumentException("code is required");
    }
    return !code.isEmpty();
};

IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> validCode.test(null));
assertEquals("code is required", error.getMessage());
~~~

This is JUnit Jupiter syntax. The lambda passed to `assertThrows` is itself a JUnit functional interface for executing code that may throw an exception.

### 4.4. Null and input contracts

Functional interfaces in `java.util.function` do not impose a null policy on their own. For example, `Predicate<String>` might return false, throw `NullPointerException`, or handle null depending on the lambda. Tests must follow the application contract rather than assuming every functional method accepts null.

If null is invalid, verify the error is reported at the proper boundary. If null is a valid business value, test its behavior explicitly. Avoid writing implicit tests that rely on compiler implementation details.

### 4.5. Composition

Many functional interfaces have default methods for composing behaviors:

~~~java
Predicate<Order> active = Order::isActive;
Predicate<Order> highValue =
        order -> order.getSubtotal().compareTo(limit) >= 0;

Predicate<Order> eligible = active.and(highValue);

assertTrue(eligible.test(activeHighValueOrder));
assertFalse(eligible.test(inactiveHighValueOrder));
~~~

You can test each predicate individually and then test the composition. `Predicate.and` and `or` short-circuit; `Function.andThen`/`compose` chain transformations; `Consumer.andThen` performs two side effects in order. Test the order when it is part of the contract.

### 4.6. Closures and captured variables

A lambda can capture `final` or effectively `final` local variables:

~~~java
BigDecimal minimum = new BigDecimal("100.00");
Predicate<Order> eligible =
        order -> order.getSubtotal().compareTo(minimum) >= 0;
~~~

Tests should verify behavior with specific captured values. If a lambda captures mutable state such as a `List` or `AtomicInteger`, tests must initialize separate state per test to avoid execution-order dependencies. Do not share mutable captures across parallel tests without appropriate synchronization.

## 5. Testing lambdas in Streams and callbacks

### 5.1. Streams are lazy: a terminal operation is required

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");
Predicate<String> startsWithB = name -> name.startsWith("B");

List<String> result = names.stream()
        .filter(startsWithB)
        .collect(Collectors.toList());

assertEquals(Collections.singletonList("Binh"), result);
~~~

Calling `filter` only builds the pipeline; the lambda is typically executed when a terminal operation such as `collect`, `count`, or `forEach` runs. If a test only creates a stream and stops, the predicate might never be called. Assert the final result or observable side effects per the contract.

### 5.2. Do not depend on parallel stream order

With parallel streams, do not assume lambda execution order or side-effect order unless guaranteed by the API. Do not write to a regular `ArrayList` from multiple threads; use an appropriate collector or thread-safe structure when needed. For business logic, prefer pure, stateless lambdas so tests remain reproducible.

### 5.3. Asynchronous callbacks

If a functional interface is invoked in an executor or callback, avoid using `Thread.sleep` to wait in tests. Use `CompletableFuture`, `CountDownLatch`, or an appropriate synchronization API with a bounded timeout. Tests need to verify that the callback completes, results/exceptions are propagated properly, and there are no race conditions.

## 6. Checked exceptions and custom functional interfaces

Standard interfaces like `Function`, `Predicate`, and `Consumer` do not declare checked exceptions on their functional methods. If a lambda needs to call an API that throws a checked exception, you can handle it inline or define a custom interface.

~~~java
@FunctionalInterface
interface IOFunction<T, R> {
    R apply(T value) throws IOException;
}

IOFunction<Path, String> readText =
        path -> Files.readString(path);
~~~

This is a **JDK 11+ illustrative snippet** because `Files.readString` was introduced in Java 11; if targeting Java 8, use a file API compatible with that version. Tests need to verify both the success path and `IOException` when a file does not exist or cannot be read. Do not wrap every checked exception into a `RuntimeException` if the contract requires the caller to handle I/O errors.

If an adapter translates checked exceptions into unchecked ones, test the translation separately: the new exception type, original cause, and required context information.

## 7. Modern testing with JUnit Jupiter

JUnit 6.1.3 is the current release in the documentation used for this article. JUnit 6 requires Java 17 or higher at runtime; it can still run tests against code compiled with an older JDK. Therefore, the core section below still compiles on Java 8, while the JUnit 6 examples target test projects running on Java 17+.

Minimum Maven dependency:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>6.1.3</version>
    <scope>test</scope>
</dependency>
~~~

### 7.1. @Test for verifying component behavior

~~~java
@Test
void appliesDiscountAndAuditsOrder() {
    List<String> audit = new ArrayList<String>();
    Checkout checkout = new Checkout(
            order -> order.isActive(),
            order -> new BigDecimal("12.00"),
            order -> audit.add(order.getId()));

    Order order = new Order("ORD-1", new BigDecimal("120.00"), true);

    assertEquals(0,
            new BigDecimal("108.00").compareTo(checkout.total(order)));
    assertEquals(Collections.singletonList("ORD-1"), audit);
}
~~~

The test verifies both the return value and side effect. Compare `BigDecimal` using `compareTo` when scale is not part of the contract; if scale is required, use an appropriate check to verify the exact representation.

### 7.2. @ParameterizedTest for checking multiple values

~~~java
@ParameterizedTest
@CsvSource({
    "99.99, false",
    "100.00, true",
    "100.01, true"
})
void eligibilityUsesInclusiveThreshold(
        String subtotal, boolean expected) {
    Predicate<Order> eligible = order ->
            order.isActive()
            && order.getSubtotal().compareTo(
                    new BigDecimal("100.00")) >= 0;

    Order order = new Order(
            "ORD-TEST", new BigDecimal(subtotal), true);

    assertEquals(expected, eligible.test(order));
}
~~~

Parameterized tests help run the same contract across multiple input sets. Include cases at the boundary, immediately below, and immediately above the threshold; add negative/null cases if specified by the contract.

### 7.3. assertThrows for checking exceptions and side effects

~~~java
@Test
void invalidDiscountFailsBeforeAudit() {
    List<String> audit = new ArrayList<String>();
    Checkout checkout = new Checkout(
            order -> true,
            order -> new BigDecimal("-1.00"),
            order -> audit.add(order.getId()));

    Order order = new Order("ORD-2", new BigDecimal("120.00"), true);

    IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> checkout.total(order));

    assertEquals("discount is outside the valid range",
            error.getMessage());
    assertTrue(audit.isEmpty());
}
~~~

`assertThrows` takes a lambda executing the action and returns the exception so you can verify its message/cause. Use `assertThrowsExactly` only when the contract requires the exact exception class and rejects subclasses.

### 7.4. assertAll for grouping related assertions

~~~java
assertAll(
        () -> assertEquals(expectedTotal, actualTotal),
        () -> assertEquals(1, audit.size()),
        () -> assertEquals("ORD-1", audit.get(0))
);
~~~

`assertAll` helps check multiple conditions on the same outcome and reports all assertion failures in a single run. Do not use it to group operations with interdependent side effects; prepare the data first and then assert on the resulting state.

## 8. Use a mock or a fake lambda?

For a simple functional interface, a fake lambda is usually enough:

~~~java
Predicate<Order> alwaysEligible = order -> true;
Consumer<Order> noAudit = order -> { };
~~~

These are test doubles with deterministic behavior. There is no need to create a mock just to return `true` or to append an argument to a list.

A mocking framework is useful when a dependency has multiple methods, needs to simulate complex failures, or requires verifying interactions with a boundary. However, if a test only checks whether a lambda returns the right result, call its functional method directly.

Do not mock data/value object classes just to test a calculation. Do not mock the lambda itself by comparing hidden class names or object addresses. A lambda may be created or reused by the runtime in implementation-specific ways; lambda identity is not part of the Java contract.

### 8.1. When you need to verify callback arguments

You can use a capturing list or Mockito's `ArgumentCaptor` depending on complexity. For simple callbacks, a list is often clearer:

~~~java
List<Order> received = new ArrayList<Order>();
Consumer<Order> callback = received::add;

service.process(order, callback);

assertEquals(1, received.size());
assertSame(order, received.get(0));
~~~

If the object may be copied or transformed, check its fields per the contract instead of requiring the same reference.

## 9. Common lambda testing mistakes

**1. Testing the hidden class of a lambda.** Class name/identity is a runtime detail, not part of the contract.

**2. Omitting the target type.** The compiler needs the functional interface for type inference.

**3. Testing only a single normal input.** Misses boundaries, null, and error paths.

**4. Checking only the return value of a Consumer.** `Consumer` returns void; check side effects instead.

**5. Forgetting to call Supplier.get().** Creating a `Supplier` does not mean the lambda has run.

**6. Calling Stream.filter without a terminal operation.** A lazy pipeline may not have executed yet.

**7. Testing shared mutable captures.** Results may depend on execution order or concurrency.

**8. Using Thread.sleep to wait for callbacks.** Prone to flakiness; use synchronization primitives and timeouts.

**9. Mocking a functional interface just to return a constant.** A fake lambda is usually simpler.

**10. Verifying unnecessary method calls.** Focus on the contract and meaningful side effects.

**11. Not checking exception cause/message when required by the contract.** The test only knows an error occurred, not whether it was the right error.

**12. Ignoring short-circuiting of Predicate.and/or.** If a side effect occurs inside a predicate, tests need to verify whether the second predicate is called.

**13. Using BigDecimal.equals when scale is not required.** Compare numerically with `compareTo`; if scale is part of the contract, test it separately.

**14. Assuming lambdas are always stateless.** Lambdas can capture state; check state lifecycle and concurrency.

**15. Testing implementation details instead of behavior.** Do not require a lambda to have a specific class or synthetic method.

**16. Using a functional interface with the wrong shape.** `Predicate` for booleans; `Function` for values; `Consumer` for side effects; `Supplier` for zero-argument values.

**17. Forgetting exceptions in custom checked functional interfaces.** Clearly define whether checked exceptions are propagated or translated.

**18. Running JUnit 6 tests on JDK 8.** JUnit 6 requires a Java 17 runtime; keep core code Java 8-compatible and choose an appropriate test runtime.

**19. Async tests without timeouts.** Tests may hang indefinitely if a callback never runs.

**20. Writing side effects into a non-thread-safe collection during parallel execution.** Use a collector/concurrent collection or avoid shared mutation.

## 10. Complete Java program and stdout

Create **`LambdaFunctionalInterfaceDemo.java`**. The program uses only the standard JDK and compiles on Java 8. It verifies:

- The custom functional interface `DiscountPolicy`.
- A `Predicate` checking eligibility and an inclusive threshold of exactly 100.
- A `Consumer` recording audit events.
- `Checkout` invoking the right rules and skipping audit when an order is rejected.
- Invalid discounts throwing an exception.
- A `Supplier` executing only when `get()` is called.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;
import java.util.function.Predicate;
import java.util.function.Supplier;

public class LambdaFunctionalInterfaceDemo {
    @FunctionalInterface
    interface DiscountPolicy {
        BigDecimal discountFor(Order order);
    }

    static final class Order {
        final String id;
        final BigDecimal subtotal;
        final boolean active;

        Order(String id, BigDecimal subtotal, boolean active) {
            this.id = Objects.requireNonNull(id, "id");
            this.subtotal = Objects.requireNonNull(subtotal, "subtotal");
            if (subtotal.signum() < 0) {
                throw new IllegalArgumentException("subtotal must not be negative");
            }
            this.active = active;
        }
    }

    static final class Checkout {
        private final Predicate<Order> eligible;
        private final DiscountPolicy discountPolicy;
        private final Consumer<Order> audit;

        Checkout(Predicate<Order> eligible,
                 DiscountPolicy discountPolicy,
                 Consumer<Order> audit) {
            this.eligible = Objects.requireNonNull(eligible, "eligible");
            this.discountPolicy = Objects.requireNonNull(discountPolicy, "discountPolicy");
            this.audit = Objects.requireNonNull(audit, "audit");
        }

        BigDecimal total(Order order) {
            Objects.requireNonNull(order, "order");
            if (!eligible.test(order)) {
                throw new IllegalArgumentException("order is not eligible");
            }

            BigDecimal discount = discountPolicy.discountFor(order);
            if (discount == null || discount.signum() < 0
                    || discount.compareTo(order.subtotal) > 0) {
                throw new IllegalStateException("discount is outside the valid range");
            }

            BigDecimal total = order.subtotal.subtract(discount);
            audit.accept(order);
            return total;
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectThrows(
            Class<? extends RuntimeException> expected,
            Runnable action,
            String message) {
        try {
            action.run();
        } catch (RuntimeException actual) {
            if (expected.isInstance(actual)) {
                return;
            }
            throw new AssertionError(message + ": wrong exception "
                    + actual.getClass().getName(), actual);
        }
        throw new AssertionError(message + ": no exception was thrown");
    }

    public static void main(String[] args) {
        List<String> auditEntries = new ArrayList<String>();

        Predicate<Order> eligible = order ->
                order.active
                && order.subtotal.compareTo(new BigDecimal("100.00")) >= 0;

        DiscountPolicy tenPercent = order ->
                order.subtotal.multiply(new BigDecimal("0.10"));

        Consumer<Order> audit = order -> auditEntries.add(order.id);

        Checkout checkout = new Checkout(eligible, tenPercent, audit);
        Order order = new Order("ORD-1", new BigDecimal("120.00"), true);

        BigDecimal total = checkout.total(order);
        check(total.compareTo(new BigDecimal("108.0000")) == 0,
                "10 percent discount should produce 108.0000");
        check(auditEntries.size() == 1 && "ORD-1".equals(auditEntries.get(0)),
                "audit consumer should receive the processed order");
        System.out.println("Eligible order total: " + total.toPlainString());
        System.out.println("Audit recorded: " + auditEntries.get(0));

        Order boundary = new Order("ORD-2", new BigDecimal("100.00"), true);
        check(eligible.test(boundary), "threshold must be inclusive");
        System.out.println("Boundary eligible: " + eligible.test(boundary));

        Order inactive = new Order("ORD-3", new BigDecimal("150.00"), false);
        expectThrows(IllegalArgumentException.class,
                () -> checkout.total(inactive),
                "inactive order must be rejected");
        check(auditEntries.size() == 1,
                "rejected order must not be audited");
        System.out.println("Rejected order: IllegalArgumentException");

        Checkout invalidCheckout = new Checkout(
                eligible,
                ignored -> new BigDecimal("-1.00"),
                audit);
        expectThrows(IllegalStateException.class,
                () -> invalidCheckout.total(order),
                "negative discount must be rejected");
        check(auditEntries.size() == 1,
                "invalid discount must not be audited");
        System.out.println("Invalid discount: IllegalStateException");

        AtomicInteger supplierCalls = new AtomicInteger();
        Supplier<String> lazyValue = () -> {
            supplierCalls.incrementAndGet();
            return "ready";
        };
        int before = supplierCalls.get();
        String supplied = lazyValue.get();
        check(before == 0 && supplierCalls.get() == 1,
                "supplier should run only when get is called");
        System.out.println("Supplier calls: " + before + " -> "
                + supplierCalls.get() + " (" + supplied + ")");
        System.out.println("All checks passed");
    }
}
~~~

Compile on JDK 8 or a current JDK:

~~~bash
javac -encoding UTF-8 LambdaFunctionalInterfaceDemo.java
java LambdaFunctionalInterfaceDemo
~~~

If using JDK 9+, you can verify Java 8 compatibility with:

~~~bash
javac -Xlint:-options --release 8 -encoding UTF-8 LambdaFunctionalInterfaceDemo.java
java LambdaFunctionalInterfaceDemo
~~~

Verified stdout:

~~~text
Eligible order total: 108.0000
Audit recorded: ORD-1
Boundary eligible: true
Rejected order: IllegalArgumentException
Invalid discount: IllegalStateException
Supplier calls: 0 -> 1 (ready)
All checks passed
~~~

The program uses `BigDecimal.compareTo` to verify monetary values independently of scale. The line `Boundary eligible: true` confirms that the 100 threshold is inclusive. The two exception lines confirm that invalid orders and negative discounts are rejected. The audit list retains only the one valid order; the `Supplier` is called exactly once when `get()` runs.

## 11. Recommended test matrix

| Category | Input | What to assert |
|---|---|---|
| Normal values | Valid data | Expected result |
| Boundary | Just below/at/just above threshold | Exact condition |
| Empty values | Empty collection/string | Clear contract |
| Null | Allowed/forbidden null | Right result or exception |
| Side effects | Consumer/callback | Arguments and invocation count |
| Order | Multiple callbacks | Order per contract |
| Exceptions | Failing rule | Type, message/cause, no unintended side effects |
| Composition | and/or/compose/andThen | Chained behavior outcome |
| Closure | Captured variable | Correct value and lifecycle |
| Supplier | Uncalled/called | Lazy evaluation and call count |
| Stream | With terminal operation | Lambda actually executes |
| Async | Callback/executor | Result, timeout, context |
| Parallel | Multiple threads | No race or invalid mutation |
| Precision | BigDecimal | Scale/rounding per contract |
| Integration | Real adapter | External boundary works |

## 12. Practice exercises

1. How many abstract methods does a functional interface have?
2. Does a default method make an interface lose its functional nature?
3. What does `@FunctionalInterface` help the compiler check?
4. Why does a lambda need a target type?
5. What are the functional methods of `Predicate`, `Function`, `Consumer`, and `Supplier`?
6. Why should a `Consumer` be tested via side effects rather than its return value?
7. When does a `Supplier` execute?
8. When should you define a custom functional interface?
9. Which inputs are needed to test a predicate with a threshold of 100?
10. Why test both immediately below and right at the threshold?
11. How do you verify a callback was invoked exactly once?
12. How do you verify a lambda throws the right exception?
13. Conceptually, what kind of functional interface parameter does `assertThrows` accept?
14. Why should you not compare the class names of two lambdas?
15. Why does a `Stream` need a terminal operation to test a filter?
16. Why should a parallel stream not write into a regular `ArrayList`?
17. When should you use a fake lambda instead of Mockito?
18. How do you verify a `Supplier` is lazy?
19. If a lambda captures an `AtomicInteger`, what must tests be careful about?
20. What is the minimum Java runtime required by JUnit 6?
21. Why can the core demo still compile with Java 8?
22. When a functional interface needs a checked exception, how should it be designed?
23. When testing a component that accepts a lambda, what must be verified beyond the output?
24. Why should you not test a lambda using reflection or synthetic class names?

**Answer hints:** (1) One functional abstract method. (2) No. (3) Protects the single abstract method intent. (4) To infer parameter and result types. (5) `test`, `apply`, `accept`, `get`. (6) Because it returns void and acts on state/boundaries. (7) When `get` is called. (8) When a business name, checked exception, or specific contract needs clear expression. (9) 99.99, 100, and 100.01. (10) Catches incorrect use of `>` or `>=`. (11) Count/capture callback invocations. (12) `assertThrows` and check type/message/cause. (13) `Executable`, a functional interface representing code that can throw `Throwable`. (14) Class identity is an implementation detail. (15) Because pipelines are lazy. (16) Because `ArrayList` is not thread-safe for concurrent writes. (17) When the dependency only needs a small, deterministic behavior. (18) Count calls before and after `get`. (19) Reset separate state and avoid sharing across tests. (20) Java 17. (21) The core only uses Java 8 APIs/syntax. (22) Create a custom functional interface declaring `throws`. (23) That the rule is called at the right time, side effects, exceptions, and order. (24) They are not part of the lambda's public contract.

## Summary

Testing lambdas via functional interfaces means verifying the **behavioral contract of the functional method**. Use `Predicate` for conditions, `Function` for transformations, `Consumer` for side effects, `Supplier` for values provided on call, and custom functional interfaces when business logic needs dedicated names or checked exceptions. Test normal inputs, boundaries, nulls, exceptions, invocation counts, ordering, and side effects. When lambdas are injected into services, test both the rules and how the service uses them. Use JUnit Jupiter parameterized tests for multiple datasets, keep tests deterministic, and avoid relying on hidden classes or lambda identity. The core Java demo remains Java 8-compatible; current JUnit 6 requires Java 17+.

### Current official documentation

- [Oracle Java SE 26 — java.util.function package](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/package-summary.html)
- [Java Language Specification SE 26 — Functional Interfaces](https://docs.oracle.com/javase/specs/jls/se26/html/jls-9.html#jls-9.8)
- [Oracle Java SE 26 — Predicate](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Predicate.html)
- [Oracle Java SE 26 — Function](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Function.html)
- [Oracle Java SE 26 — Consumer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Consumer.html)
- [Oracle Java SE 26 — Supplier](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Supplier.html)
- [JUnit 6.1.3 — User Guide](https://docs.junit.org/6.1.3/_exports/junit-user-guide-6.1.3.html)
- [JUnit 6.1.3 — Release Notes](https://docs.junit.org/6.1.3/release-notes)
- [JUnit 6.1.3 — Parameterized Tests](https://docs.junit.org/6.1.3/writing-tests/parameterized-classes-and-tests.html)
