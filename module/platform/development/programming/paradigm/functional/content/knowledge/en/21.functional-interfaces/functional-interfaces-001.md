# Functional Interfaces and the Meaning of a Single Abstract Method

In Java, we can pass **behavior** into a method, store it in a variable, and compose multiple transformations. For example, a filter receives a product selection rule, a pipeline receives a data transformation rule, and a scheduler receives an action to run. Java represents such behaviors using a **functional interface** — an interface with a single functional **abstract method** (*single abstract method*, abbreviated **SAM**).

The significance of a SAM is not merely that it is a "short interface." It provides a **type contract** for lambdas and method references: what parameters the behavior takes, what result it returns, and what checked exceptions it may throw. As a result, Java supports higher-order functions while preserving static type checking and its familiar interface system.

This lesson belongs to the **Java Functional Interfaces** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will move from the language model to practical application: pure functions, immutable transformations, callback composition, managing side effects, and the trade-offs of using a functional style in Java.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. State precisely what a **functional interface** and **SAM** are, and understand why the number of *functional abstract methods* matters more than the total number of methods in an interface.
2. Distinguish **abstract**, **default**, **static** methods, and methods corresponding to public methods of `Object` when identifying a functional interface.
3. Explain the role of the `@FunctionalInterface` annotation and the cases where the annotation catches design errors.
4. Create and use functional interfaces via **lambdas**, **method references**, **anonymous classes**, and explicitly typed variables.
5. Choose the right standard interfaces: `Predicate`, `Function`, `Consumer`, `Supplier`, `UnaryOperator`, `Comparator`, `Runnable`, and their corresponding variants.
6. Explain **target typing**, parameter types, return types, checked exception rules, and common overload pitfalls.
7. Use higher-order functions and compose callbacks without confusing the presence of lambdas with purity.
8. Design readable, testable callbacks and avoid creating custom interfaces or overly generic abstractions unnecessarily.

## 2. The Problem: How to Pass Behavior as a Parameter?

Suppose we have a list of product prices. We want to use the same list-processing function while varying the pricing **rule** in each case.

Writing without callbacks usually requires hardcoding the rule:

```java
import java.util.ArrayList;
import java.util.List;

class HardCodedPricing {
    static List<Integer> addFee(List<Integer> prices) {
        List<Integer> result = new ArrayList<>();
        for (int price : prices) {
            result.add(price + 10_000);
        }
        return result;
    }
}
```

If another time we need to apply a discount, multiply by a factor, or convert to a display label, we end up writing a similar loop again. The **higher-order function** mindset separates two concerns:

- **Traversing the list:** the fixed, reusable part.
- **Transforming each element:** behavior supplied from the outside.

Java provides `Function<T,R>` for this purpose:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

class HigherOrderExample {
    static <A, B> List<B> mapList(
            List<A> source,
            Function<? super A, ? extends B> transform) {
        List<B> result = new ArrayList<>();
        for (A item : source) {
            result.add(transform.apply(item));
        }
        return result;
    }

    public static void main(String[] args) {
        List<Integer> prices = java.util.Arrays.asList(
            100_000, 200_000
        );

        List<Integer> withFee =
            mapList(prices, price -> price + 10_000);

        List<String> labels =
            mapList(prices, price -> price + " VND");

        System.out.println(withFee); // [110000, 210000]
        System.out.println(labels);  // [100000 VND, 200000 VND]
    }
}
```

The `mapList` method **receives a behavior** through `Function`. This is a direct application of functional programming in Java, even though the language still uses interfaces and objects.

In typical applications, you should use `List`/`Stream.map` directly when appropriate rather than implementing `mapList` yourself. The example above is only meant to expose the callback mechanism.

## 3. SAM Is the Contract of a Behavior

Consider a custom interface:

```java
@FunctionalInterface
interface PriceRule {
    int apply(int originalPrice);
}
```

The `apply` method describes a mapping:

\[
\text{PriceRule}: int \rightarrow int
\]

We can create values of `PriceRule` using lambdas:

```java
PriceRule addFee = price -> price + 10_000;
PriceRule tenPercentOff = price ->
    price - price / 10;

int first = addFee.apply(100_000);       // 110000
int second = tenPercentOff.apply(100_000); // 90000
```

The **SAM** here is `int apply(int originalPrice)`. Java looks at it to determine:

1. The lambda needs **one parameter**.
2. The parameter type is `int`.
3. The result must be compatible with `int`.
4. The lambda will be invoked through the `PriceRule.apply` method.

An interface with multiple independent abstract methods **cannot** give Java a single behavioral contract corresponding to a lambda.

```java
interface NotFunctional {
    int calculate(int price);
    boolean isEligible(int price);
}

// Invalid: NotFunctional has two different abstract methods.
// NotFunctional rule = price -> price + 1;
```

Why can't a single object represent both `calculate` and `isEligible` with just one lambda expression? There is no rule to specify which method the lambda body is supposed to implement.

### A Precision Note on the Definition

The phrase "single abstract method" is a very convenient mnemonic, but **it does not mean merely counting lines with `abstract` declarations**. Java determines a *functional method* according to rules regarding abstract methods, inherited methods, signature equivalence (*override-equivalent*), and the public methods of `Object`.

For example, two parent interfaces declaring override-equivalent methods can still form a functional interface:

```java
interface CanRunA {
    void run();
}

interface CanRunB {
    void run();
}

@FunctionalInterface
interface CombinedRun extends CanRunA, CanRunB {
    // Both inherited declarations are override-equivalent in signature.
}

class Demo {
    static void example() {
        CombinedRun action = () -> System.out.println("OK");
        action.run();
    }
}
```

Instead of just counting lines, identify the **final functional abstract contract** that a lambda must fulfill.

## 4. Default and Static: Having Multiple Methods Can Still Be a Functional Interface

A functional interface can contain methods that already have implementations.

```java
@FunctionalInterface
interface TextRule {
    String apply(String input);

    default String applyTrimmed(String input) {
        return apply(input.trim());
    }

    static TextRule identity() {
        return text -> text;
    }
}
```

In this example:

- `String apply(String input)` is the **functional abstract method**.
- `applyTrimmed` is a `default` method with a body.
- `identity` is a `static` method belonging to the interface.
- The interface can still be used with a lambda.

```java
TextRule uppercase = text -> text.toUpperCase();

System.out.println(uppercase.apply("java"));          // JAVA
System.out.println(uppercase.applyTrimmed(" java ")); // JAVA

TextRule unchanged = TextRule.identity();
System.out.println(unchanged.apply("abc"));            // abc
```

Key takeaways:

| Method kind | Contributes an independent SAM? | Role |
| --- | --- | --- |
| Abstract with a distinct functional signature | Yes | Contract that the lambda must implement |
| Default | No | Provides shared behavior |
| Static | No | Utility or factory function attached to the interface |
| Private with body in interface (Java 9+) | No | Shares internal implementation logic |
| Method corresponding to public `Object` method | Handled specially, not counted as an independent SAM | Basic object behavior |

### Regarding Private Methods in Interfaces

Starting in **Java 9**, an interface can contain `private` methods with bodies to support the implementation of other methods.

```java
// Requires Java 9+.
@FunctionalInterface
interface MessageRule {
    String transform(String input);

    default String transformNormalized(String input) {
        return transform(normalize(input));
    }

    private String normalize(String input) {
        return input.trim();
    }
}
```

The `normalize` method does not add an abstract contract, so it does not break the functional interface property.

**Version distinction:** Lambdas and default/static methods in interfaces were introduced in **Java 8**; private interface methods are supported from **Java 9**. When a project uses Java 8, do not copy this `private` example without adjusting the design.

## 5. `Object` Methods Do Not Increase the SAM Count

A detail that often surprises learners: `Comparator<T>` is a functional interface even though its API declares `equals(Object)` alongside `compare`.

Methods corresponding to **public methods of `Object`**, such as `equals(Object)`, are not counted as separate functional abstract methods when determining whether an interface is functional.

```java
@FunctionalInterface
interface Describer {
    String describe(int value);

    boolean equals(Object another);
    int hashCode();
    String toString();
}
```

The interface above is still a functional interface because its **functional method** is `String describe(int value)`. The declarations of `equals`, `hashCode`, and `toString` correspond to public methods of `Object`.

```java
Describer asText = value -> "Number: " + value;
System.out.println(asText.describe(5)); // Number: 5
```

Conversely:

```java
interface ObjectMethodsOnly {
    boolean equals(Object other);
}

// Not considered a functional interface:
// ObjectMethodsOnly x = other -> true;
```

Because `equals(Object)` does not contribute an independent SAM, this interface has no functional abstract method for a lambda to implement.

**Do not overgeneralize this rule:** A new method such as `boolean equals(String s)` does not have the same signature as `Object.equals(Object)`. It is a different contract and can cause an interface to lose its functional status if added alongside another abstract method.

## 6. What Does `@FunctionalInterface` Do and Not Do?

This annotation is a **constraint for the interface designer**:

```java
@FunctionalInterface
interface Validator<T> {
    boolean isValid(T value);
}
```

The compiler verifies that the interface has a valid functional method contract. If someone later adds an incompatible new abstract method:

```java
// Invalid when @FunctionalInterface is present.
@FunctionalInterface
interface BrokenValidator<T> {
    boolean isValid(T value);
    String explanation(T value);
}
```

the compiler will report an error. This is an important maintenance benefit: anyone modifying the interface is warned that the change breaks the lambda-compatible contract.

### The Annotation Is Optional

```java
interface Checker {
    boolean test(String text);
}

Checker nonEmpty = text -> !text.isEmpty(); // Valid.
```

`Checker` is still a functional interface even without the annotation. Conversely, adding `@FunctionalInterface` cannot "turn" an interface with two independent SAMs into a valid functional interface.

### The Annotation Does Not Make a Callback Pure

`@FunctionalInterface` does not:

- Automatically make objects immutable.
- Prevent a lambda from logging, updating variables, or making network calls.
- Guarantee that the callback satisfies associativity or algebraic identities.
- Automatically generate `map`, `flatMap`, or `compose`.
- Replace testing business conditions.

It protects the **type contract shape** of the callback. Purity and functional laws remain separate design responsibilities.

## 7. From Anonymous Classes to Lambdas

Before Java 8, Java developers typically passed behavior using anonymous classes:

```java
import java.util.function.Predicate;

Predicate<String> nonBlank = new Predicate<String>() {
    @Override
    public boolean test(String text) {
        return text != null && !text.trim().isEmpty();
    }
};
```

Using a lambda:

```java
Predicate<String> nonBlank =
    text -> text != null && !text.trim().isEmpty();
```

Both provide a `Predicate<String>` with a `test(String)` method. The lambda eliminates boilerplate about the class name and method name, emphasizing **the rule to execute**.

However, lambdas and anonymous classes **are not completely the same mechanism**:

- In a lambda, `this` refers to the **enclosing scope**, not a new anonymous class instance.
- Lambdas have their own variable capture rules and runtime characteristics.
- You should not rely on the implementation class name or reference identity of lambda values for business logic.

### Is a Lambda Just Shorter Syntax?

Not just that. When behavior becomes a **value with an interface type**, we can:

- Pass it to another method.
- Return it from a method.
- Store it as a field in an object or configuration.
- Compose it or replace it with another behavior.
- Test the rule separately from where it is executed.

However, applying these capabilities must be balanced with readability and side-effect management.

## 8. Target Typing: Java Uses the SAM as the Target Type for a Lambda

A Java lambda does not have a standalone function type that can always be inferred prior to context. It is a **poly expression**, type-checked against a **target type** that is a suitable functional interface.

```java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

IntUnaryOperator plusOne = x -> x + 1;
Function<Integer, Integer> boxedPlusOne = x -> x + 1;
```

In the first case:

- `x` has type `int`.
- The method to implement is `applyAsInt(int)`.
- The result is `int`.

In the second case:

- `x` has type `Integer`.
- The method to implement is `apply(Integer)`.
- The expression `x + 1` requires unboxing `Integer`, and the result is boxed back into `Integer`.

The lambda syntax is nearly identical, yet the **invocation contract and boxing behavior** differ.

### Without a Target Type, There Is Not Enough Information

```java
// Invalid: no functional-interface target.
// var f = x -> x + 1;

// Invalid: Object is not a functional interface.
// Object f = () -> 10;

// Valid:
java.util.function.Supplier<Integer> ten = () -> 10;
Object asObject = ten;
```

`Object` can hold a reference to an already-created callback object, but it **cannot directly provide a SAM** for a lambda on assignment.

Since Java 11, `var` can appear in a **lambda parameter list** if a target type is present:

```java
import java.util.function.BiFunction;

// Java 11+.
BiFunction<Integer, Integer, Integer> sum =
    (var left, var right) -> left + right;
```

This differs from using `var` to declare a local variable without a target type. `(var left, var right)` is still checked against `BiFunction<Integer,Integer,Integer>`.

### Target Types Can Come from Many Contexts

```java
import java.util.function.Supplier;

class TargetContexts {
    static void run(Runnable action) {
        action.run();
    }

    static Supplier<String> factory() {
        return () -> "Hello"; // Target from return type.
    }

    static void demo() {
        Runnable assigned = () -> System.out.println("A");
        run(() -> System.out.println("B")); // Target from parameter.
        Runnable casted =
            (Runnable) () -> System.out.println("C");
    }
}
```

Always ask: "**Which interface is expected at this lambda position? What is its SAM?**" This is usually the first step in reading compiler errors in callback-based APIs.

## 9. The SAM Return Type Determines the Meaning of the Lambda Body

The same method invocation can match both a value-returning interface and a `void`-returning interface.

```java
import java.util.function.Consumer;
import java.util.function.Function;

Function<String, String> trimAsValue =
    text -> text.trim();

Consumer<String> trimAsAction =
    text -> text.trim();

System.out.println(trimAsValue.apply("  Java  ")); // Java
trimAsAction.accept("  Java  "); // Returns no value.
```

Why is the second line still valid?

- `Function<String,String>.apply` requires returning a `String`, so the value of `text.trim()` is used.
- `Consumer<String>.accept` returns `void`. A **method invocation** is a *statement expression*, so `text.trim()` can be called and its result **discarded**.

`String` is immutable; calling `trim` without using the result does not modify the input string. Therefore, `trimAsAction` is syntactically valid but makes little business sense.

Conversely, not every expression returning a number can be used as a `void`-returning lambda:

```java
import java.util.function.Supplier;

// Valid: Supplier<Integer>.get() returns a value.
Supplier<Integer> three = () -> 1 + 2;

// Invalid: pure addition is not a statement expression.
// Runnable bad = () -> 1 + 2;
```

### Expression Body and Block Body

```java
import java.util.function.Function;

Function<String, Integer> lengthA = text -> text.length();

Function<String, Integer> lengthB = text -> {
    return text.length();
};
```

For block lambdas:

- If the SAM requires a value, every normal-completion path must produce a compatible result.
- If the SAM returns `void`, you cannot `return` with a value.
- A block containing only `throw` can match certain SAM forms because it does not complete normally, though checked exceptions must still be compatible.

Distinguish the **SAM return type** from the **type of an expression inside the lambda body** to avoid mispredicting behavior.

## 10. Common Standard Functional Interfaces

Java provides many interfaces in `java.util.function`. Choosing the right interface makes the API self-documenting regarding the **purpose** of the callback.

| Interface | SAM | Meaning |
| --- | --- | --- |
| `Predicate<T>` | `boolean test(T value)` | Checks a condition |
| `Function<T,R>` | `R apply(T value)` | Transforms a value |
| `Consumer<T>` | `void accept(T value)` | Consumes/acts on a value |
| `Supplier<T>` | `T get()` | Supplies a value |
| `UnaryOperator<T>` | `T apply(T value)` | Transformation preserving the type |
| `BinaryOperator<T>` | `T apply(T left, T right)` | Combines two values of the same type |
| `BiFunction<T,U,R>` | `R apply(T left, U right)` | Transforms two inputs |
| `BiPredicate<T,U>` | `boolean test(T left, U right)` | Condition on two inputs |
| `BiConsumer<T,U>` | `void accept(T left, U right)` | Consumes two inputs |

Outside that package, there are also widely used interfaces:

| Interface | SAM | Purpose |
| --- | --- | --- |
| `Runnable` | `void run()` | Runs an action with no parameters |
| `Callable<V>` | `V call() throws Exception` | Runs a computation with a result and checked exception |
| `Comparator<T>` | `int compare(T a, T b)` | Defines ordering between two values |
| `java.util.concurrent.Executor` | `void execute(Runnable command)` | Accepts a task to execute |

### Example Using the Four Basic Interfaces

```java
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.Supplier;

class CommonInterfaces {
    static void demo() {
        Predicate<Integer> positive = n -> n > 0;
        Function<Integer, String> label = n -> "Number: " + n;
        Consumer<String> print = System.out::println;
        Supplier<Integer> defaultAmount = () -> 100;

        int amount = defaultAmount.get();
        if (positive.test(amount)) {
            print.accept(label.apply(amount)); // Number: 100
        }
    }
}
```

Distinguish **semantic intent** from **compiler guarantees**. The compiler checks that the SAM signature matches; it does not prove that a `Supplier` is pure, that a `Consumer` must cause a side effect, or that a `Predicate` does not read mutable variables.

## 11. Primitive Specializations: Choosing the Right Type to Avoid Boxing

Generic interfaces like `Function<Integer,Integer>` operate on **wrapper `Integer` objects**, not directly on primitive `int`. In pipelines processing many elements, boxing/unboxing can incur significant cost.

Java provides specialized interfaces:

```java
import java.util.function.IntPredicate;
import java.util.function.IntUnaryOperator;
import java.util.function.IntConsumer;
import java.util.function.IntSupplier;
import java.util.function.ToIntFunction;

class PrimitiveInterfaces {
    static void demo() {
        IntPredicate even = n -> n % 2 == 0;
        IntUnaryOperator doubleIt = n -> n * 2;
        IntConsumer printNumber = System.out::println;
        IntSupplier zero = () -> 0;
        ToIntFunction<String> countChars = String::length;

        printNumber.accept(doubleIt.applyAsInt(5)); // 10
        System.out.println(even.test(zero.getAsInt())); // true
        System.out.println(countChars.applyAsInt("java")); // 4
    }
}
```

| Generic type | A primitive option |
| --- | --- |
| `Predicate<Integer>` | `IntPredicate` |
| `Function<Integer,Integer>` | `IntUnaryOperator` |
| `Consumer<Integer>` | `IntConsumer` |
| `Supplier<Integer>` | `IntSupplier` |
| `Function<String,Integer>` | `ToIntFunction<String>` |

Specializing is not always better: an API using `Stream<Integer>` differs from `IntStream`, and converting back and forth can introduce boxing. Use primitive variants when they **fit the actual data and hot paths**, after weighing performance and readability.

### Arithmetic Note

`IntUnaryOperator` operates on `int`; addition/multiplication can suffer **32-bit integer overflow** according to Java semantics. Using a primitive interface does not automatically increase precision or validate business errors.

## 12. Functional Interfaces Enable Function Composition

`Function<T,R>` provides `andThen` and `compose` methods to combine transformations.

```java
import java.util.function.Function;

class CompositionExample {
    static void demo() {
        Function<String, String> normalize =
            text -> text.trim().toUpperCase();

        Function<String, Integer> size = String::length;

        Function<String, Integer> normalizeThenLength =
            normalize.andThen(size);

        Function<String, Integer> lengthAfterNormalize =
            size.compose(normalize);

        System.out.println(normalizeThenLength.apply("  java ")); // 4
        System.out.println(lengthAfterNormalize.apply("  java ")); // 4
    }
}
```

Both forms express:

\[
\operatorname{size}(\operatorname{normalize}(x))
\]

The difference is readability:

- `normalize.andThen(size)`: runs `normalize` first, then `size`.
- `size.compose(normalize)`: also runs `normalize` first, then `size`, but reads from the outer/result function backward.

### Predicate Also Has Composition Operations

```java
import java.util.function.Predicate;

Predicate<String> notEmpty = s -> !s.isEmpty();
Predicate<String> shortText = s -> s.length() <= 12;

Predicate<String> acceptable =
    notEmpty.and(shortText);

System.out.println(acceptable.test("Java")); // true
System.out.println(acceptable.test(""));     // false
```

`Predicate.and` uses **short-circuit evaluation**: if the first condition is false, the second condition does not need to run. If callbacks have side effects or may throw exceptions, changing the order can alter observable behavior.

### Consumer Can Chain Actions

```java
import java.util.function.Consumer;

Consumer<String> first = value -> System.out.println("A: " + value);
Consumer<String> second = value -> System.out.println("B: " + value);
Consumer<String> both = first.andThen(second);

both.accept("item");
// A: item
// B: item
```

`Consumer.andThen` expresses **sequencing of actions**, not a pure transformation. If the first action throws an exception, the second action does not run. This is a clear example that **a functional API does not mean every behavior is side-effect-free**.

## 13. Higher-Order Functions and Domain-Specific Custom Functional Interfaces

A functional interface can provide **domain language** rather than a generic signature.

Suppose a system has order validation rules:

```java
final class Order {
    private final int quantity;
    private final int unitPrice;

    Order(int quantity, int unitPrice) {
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    int quantity() { return quantity; }
    int unitPrice() { return unitPrice; }
}

@FunctionalInterface
interface OrderRule {
    boolean test(Order order);

    default OrderRule and(OrderRule other) {
        return order -> test(order) && other.test(order);
    }

    default OrderRule or(OrderRule other) {
        return order -> test(order) || other.test(order);
    }
}
```

Creating and combining rules:

```java
OrderRule quantityPositive =
    order -> order.quantity() > 0;

OrderRule nonNegativePrice =
    order -> order.unitPrice() >= 0;

OrderRule validOrder = quantityPositive.and(nonNegativePrice);

System.out.println(validOrder.test(new Order(2, 100)));  // true
System.out.println(validOrder.test(new Order(0, 100)));  // false
```

Here, a custom `OrderRule` names the **order rule** concept accurately. However, if no custom behavior or contract is needed, you can use `Predicate<Order>` and `Predicate.and` directly without defining another interface.

### When Should You Choose a Custom Interface?

Create one when one or more of the following hold:

- You need a **clearer domain name and meaning** than the standard interface provides.
- You need a specific declared **checked exception**.
- There are **default methods** carrying domain meaning that are reused in multiple places.
- You want an independent, easily testable contract supplied by other modules.
- You need to distinguish two roles that should not be passed by mistake, even if their functional signatures match.

Avoid creating `MyFunction`, `CustomPredicate`, or `AwesomeCallback` merely to rename a standard interface without adding meaning. More types also add maintenance cost.

## 14. Generic Type Inference and Wildcards in Callbacks

A generic method often declares callbacks with wildcards to accept type variants safely.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

class GenericMapping {
    static <A, B> List<B> map(
            List<A> source,
            Function<? super A, ? extends B> converter) {
        List<B> result = new ArrayList<>();
        for (A item : source) {
            result.add(converter.apply(item));
        }
        return result;
    }

    static void demo() {
        List<String> words =
            java.util.Arrays.asList("Java", "FP");

        List<Integer> sizes =
            map(words, String::length);

        System.out.println(sizes); // [4, 2]
    }
}
```

Type explanation:

- `? super A` allows the callback to **accept type `A` or a suitable supertype**.
- `? extends B` allows the callback to return `B` or a subtype of `B`.
- `String::length` is checked against the function context from `String` to a compatible numeric result.

This is a variant of the **consumer takes wider types, producer returns narrower types** (*PECS*) principle applied to `Function` parameter positions.

### A Very Common Type Error

```java
import java.util.function.Function;

Function<Object, String> stringify = Object::toString;
Function<String, String> normalize =
    s -> s.trim().toUpperCase();

// Both can be used for strings.
// But if an earlier pipeline step turns Stream<String> into
// Stream<Object>, a later callback cannot assume elements are String.
```

In a Java pipeline, lambda parameter types can be inferred from **generic types in earlier steps**. If you encounter a "cannot find symbol" error inside a lambda, check the types of the enclosing collection, stream, or generic method as well.

## 15. Overloading and Two SAMs with the Same Shape

A method with two overloads accepting two different functional interfaces that share the same SAM contract can make a lambda call **ambiguous**.

```java
@FunctionalInterface
interface UserCheck {
    boolean test(String value);
}

@FunctionalInterface
interface OrderCheck {
    boolean test(String value);
}

class OverloadExample {
    static void verify(UserCheck check) {
        System.out.println("UserCheck");
    }

    static void verify(OrderCheck check) {
        System.out.println("OrderCheck");
    }

    static void demo() {
        // Ambiguous: both overloads match.
        // verify(text -> !text.isEmpty());

        UserCheck userRule = text -> !text.isEmpty();
        verify(userRule); // Selects verify(UserCheck).

        verify((OrderCheck) text -> !text.isEmpty());
    }
}
```

The two interfaces have different business names, yet the **same** shape `String → boolean`. An untyped lambda cannot pick an overload on its own.

Ways to resolve this:

1. Create a callback variable with a **specific interface type**.
2. Use an **explicit cast** where needed.
3. Design **two differently named methods** instead of overloading if they represent two distinct business behaviors.

### Explicit Parameter Types May Not Solve It

```java
// Still ambiguous because both interfaces take String -> boolean.
// verify((String text) -> !text.isEmpty());
```

Writing `(String text)` only clarifies the parameter type; it gives no precedence between `UserCheck` and `OrderCheck`.

### Do Not Overload Only by Generic Type Arguments

```java
import java.util.function.Function;

class InvalidOverload {
    // These two methods will collide in signature after type erasure:
    // static void use(Function<String, Integer> rule) {}
    // static void use(Function<Integer, Integer> rule) {}
}
```

This is a **name clash due to type erasure**, distinct from an **ambiguous overload call**. Do not treat both with the same workaround. In public APIs, prefer clear method names and appropriate callback types over unpredictable overloads.

## 16. Method References Still Need a Target Functional Interface

A method reference `::` is often used when a lambda simply delegates to an existing method.

```java
import java.util.function.Function;
import java.util.function.ToIntFunction;

ToIntFunction<String> lengthAsInt = String::length;
Function<String, Integer> lengthBoxed = String::length;

System.out.println(lengthAsInt.applyAsInt("Java")); // 4
System.out.println(lengthBoxed.apply("Java"));      // 4
```

The same `String::length` differs depending on the target type: `ToIntFunction<String>` returns `int`, whereas `Function<String,Integer>` returns the wrapper `Integer`.

Common method reference forms:

| Syntax | Example | Simple interpretation |
| --- | --- | --- |
| Static method | `Integer::parseInt` | Calls static method with parameters |
| Instance method of an existing receiver | `System.out::println` | Receiver is already fixed |
| Instance method whose receiver is a parameter | `String::length` | First parameter acts as receiver |
| Constructor reference | `ArrayList::new` | Creates a value via matching constructor |

Constructor references also depend on the SAM:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

Supplier<List<String>> listFactory = ArrayList::new;

List<String> items = listFactory.get();
items.add("Java");
```

`Supplier<List<String>>` has a zero-argument `get()`; the `new ArrayList<>()` constructor matches this requirement. However, target types and constructor overloads can still affect method selection.

**Note:** A method reference does not automatically eliminate side effects. `System.out::println` is still an I/O action, even though the syntax looks like a function value.

## 17. Checked Exceptions Are Part of the SAM Contract

Java uses checked exceptions; the target interface can restrict which checked errors a lambda body is allowed to throw.

```java
import java.io.IOException;
import java.util.concurrent.Callable;

class ThrowsExample {
    static void demo() {
        Callable<String> callable = () -> {
            throw new IOException("Cannot read data");
        };

        // Runnable.run() does not declare throws IOException:
        // Runnable invalid = () -> {
        //     throw new IOException("Cannot read data");
        // };
    }
}
```

`Callable<V>.call()` declares `throws Exception`, so it accepts a lambda that can throw `IOException`. `Runnable.run()` declares no checked exceptions; an `IOException` cannot escape directly from that lambda body.

### Custom Functional Interface for I/O with Checked Exceptions

```java
import java.io.IOException;

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}
```

Using it in an orchestration class:

```java
import java.io.IOException;

class IOExecutor {
    static void perform(IOAction action) throws IOException {
        action.run();
    }

    static void demo() throws IOException {
        perform(() -> {
            System.out.println("Reading data");
            // Can call methods throwing IOException here.
        });
    }
}
```

A custom interface makes the **error contract** clearer. However, if the application already uses `Callable` or a reliable error-handling abstraction, there is no need to create a new type just to pick a different name.

### Exceptions and Result

A method can use a **result type** to represent expected business errors, such as a custom `Result<T,E>`; that is a different strategy from `throws`. A functional interface only shapes **how the callback is invoked** — it does not decide on its own whether the program throws or returns errors as data.

## 18. Capture, Immutability, and Side Effects

Java allows lambdas to capture local variables that are **final or effectively final**:

```java
import java.util.function.IntUnaryOperator;

class CaptureExample {
    static IntUnaryOperator addOffset(int offset) {
        return value -> value + offset;
    }

    static void demo() {
        IntUnaryOperator addFive = addOffset(5);
        System.out.println(addFive.applyAsInt(10)); // 15
    }
}
```

`offset` is never reassigned, so capturing it is valid. Invalid example:

```java
int offset = 5;
offset = 6;

// Invalid: local variable has been reassigned.
// java.util.function.IntUnaryOperator add = n -> n + offset;
```

However, **not reassigning a reference** is different from **not mutating the object's state**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> log = new ArrayList<>();
Consumer<String> record = value -> log.add(value);

record.accept("A");
record.accept("B");
System.out.println(log); // [A, B]
```

The `log` variable is effectively final, yet the lambda still **mutates the contents of the list**. This is an observable side effect.

Distinguish:

- **Functional interface:** a type contract with a single SAM.
- **Lambda:** an expression providing an implementation of the SAM.
- **Purity:** given the same inputs and immutable dependencies, produces the same result with no observable side effects.
- **Immutability:** data cannot be modified after creation, according to the contract in use.

A callback received through a functional interface **may be pure or may have effects**. To apply composition laws such as regrouping, fusing transformations, or parallel evaluation, you must check purity and side-effect ordering, not just look at the name `Function`.

## 19. Functional Interfaces in Stream, Optional, and Async Code

Java APIs routinely accept callbacks via standard functional interfaces. Reading the callback signature makes it easier to understand a pipeline.

### Stream: Filter, Transform, Consume

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class StreamPipeline {
    static void demo() {
        List<String> words =
            Arrays.asList("a", "java", "functional", "fp");

        List<Integer> lengths = words.stream()
            .filter(word -> word.length() >= 3)
            .map(String::length)
            .collect(Collectors.toList());

        System.out.println(lengths); // [4, 10]
    }
}
```

- `filter` takes `Predicate<String>`: keeps or discards a value.
- `map` takes `Function<String,Integer>` in this generic context: transforms an element to a new type.
- `collect` aggregates the results according to the corresponding collector.

Do not use `map` merely to log and discard the result, or assume a Stream is an already-materialized list. A Stream pipeline has its own evaluation model; intermediate operations are typically **lazy** and only execute when a terminal operation runs.

### Optional: Transform If Present

```java
import java.util.Optional;

Optional<String> nickname = Optional.of("  An  ");

Optional<Integer> length = nickname
    .map(String::trim)
    .map(String::length);

System.out.println(length); // Optional[2]
```

`Optional.map` takes a `Function<? super T, ? extends U>`. If the callback returns `Optional<U>`, `flatMap` is appropriate to avoid an extra nesting layer.

This connects to the **Functor/Monad** mindset, though the current topic is the **functional interface** contract that enables `map` and `flatMap` to accept typed callbacks.

### CompletableFuture: Choosing the Right Composition

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> input =
    CompletableFuture.completedFuture("java");

CompletableFuture<Integer> length =
    input.thenApply(String::length);

System.out.println(length.join()); // 4
```

`thenApply` takes `Function<? super T,? extends U>`. If the callback returns another `CompletionStage<U>`, `thenCompose` is usually appropriate to avoid nested async structures.

Similarly, a `thenApply` callback may run at a different time from when it was defined; Java checking the SAM **does not guarantee** that the callback produces no side effects or runs on a specific thread.

## 20. Designing APIs Around Roles and Effect Boundaries

When a method takes a callback, make it clear to readers **what the callback is for**, **when it is called**, and **how many times it can be called**.

Example of an API taking a pure `Function` for price calculation:

```java
import java.util.function.IntUnaryOperator;

class Pricing {
    static int adjustPrice(int amount, IntUnaryOperator rule) {
        return rule.applyAsInt(amount);
    }

    static void demo() {
        int withFee = adjustPrice(100_000, x -> x + 10_000);
        System.out.println(withFee); // 110000
    }
}
```

If performing I/O:

```java
import java.util.function.Consumer;

class NotificationService {
    static void notifyUser(
            String message,
            Consumer<String> delivery) {
        delivery.accept(message);
    }
}
```

`Consumer` hints at a consuming operation, but it does not fully declare **invocation timing, ordering, error handling, or retry behavior**. APIs in critical systems should document these conditions:

- Is the callback invoked synchronously or asynchronously?
- Can it be called again on retries?
- If the callback throws an exception, how does the method handle it?
- May the callback write to shared mutable objects?
- If executed in parallel, must the callback be thread-safe?
- Is the callback result used, potentially ignored, or potentially invoked multiple times?

### Instead of Passing an Overly Generic Callback

Sometimes having numerous `Function<Object,Object>` parameters makes everything "look functional" while losing the type contract. Using domain-meaningful names and types, or a custom interface when needed, is usually better.

On the other hand, do not generate `MyPredicate`/`MyConsumer` interfaces when callbacks simply reflect standard roles and require no additional contract.

## 21. Testing Functional Interfaces and Key Laws

A functional interface does not generate a testing mechanism on its own. However, because callbacks are replaceable values, it is easy to isolate rules and supply fake implementations.

```java
import java.util.function.Function;

class TestableFormatter {
    static String buildLabel(int amount, Function<Integer, String> format) {
        return "Price: " + format.apply(amount);
    }

    static void demo() {
        Function<Integer, String> simple = amount -> amount + " VND";
        String actual = buildLabel(150_000, simple);

        if (!"Price: 150000 VND".equals(actual)) {
            throw new AssertionError("Wrong label");
        }
    }
}
```

`buildLabel` does not need to know locale or formatting configuration details because the rule is supplied externally. Still, note that the `format` callback can return different results across calls if it reads mutable state.

### Verifying Composition for Pure Functions

For a pure `Function`:

\[
(g \circ f)(x) = g(f(x)).
\]

`Function.andThen` and `Function.compose` help build composition in that order. When replacing:

```java
Function<Integer, Integer> addOne = x -> x + 1;
Function<Integer, Integer> triple = x -> x * 3;

int a = addOne.andThen(triple).apply(4);
int b = triple.apply(addOne.apply(4));

// a == b == 15
```

equivalence is in terms of **results and permitted observable behavior**. If `addOne` or `triple` logs, reads a clock, updates state, or throws context-dependent exceptions, you should not assume every refactoring preserves the side-effect trace.

### Distinguishing SAM Contract Verification from Business Testing

- **Compile-time check:** Java verifies whether a lambda matches the SAM signature.
- **Value testing:** The callback implements the business rule accurately for given inputs.
- **Interaction testing:** Is the callback invoked at the right time/count, with the right values?
- **Effect testing:** Are network, log, file, and database operations managed properly?

Annotations and the compiler only cover the first part; the rest still requires an appropriate testing strategy.

## 22. Common Misconceptions and Pitfalls

| Misconception / Pitfall | Reality | How to handle |
| --- | --- | --- |
| "A functional interface can only have one method" | It can have multiple `default`, `static`, and `Object`-equivalent methods | Identify the **functional SAM**, do not count every method |
| "Without the annotation, lambdas cannot be used" | The annotation is optional | Use `@FunctionalInterface` so the compiler guards the contract |
| "Adding the annotation makes any interface functional" | The interface must satisfy Java's definition | Fix the abstract contract |
| "A lambda can be assigned directly to Object" | Object does not provide a SAM | Assign to a functional interface first |
| "`var x = () -> 1` infers a function type" | The lambda lacks a target type | Declare `Supplier<Integer>` or cast appropriately |
| "Consumer and Function always have different lambda syntax" | A method invocation can match both `void` and value targets | Check the SAM return type |
| "`Predicate` is always pure" | It can read/write external state | Manage and test effects |
| "Effectively final capture means immutable" | The captured object can still be mutated | Distinguish reference from state |
| "Two overloads taking similar interfaces will pick one" | A lambda can cause an ambiguous overload | Use typed variable, cast, or distinct method names |
| "Two overloads differing only in `Function<String,...>` and `Function<Integer,...>` are valid" | They may clash due to type erasure | Change signature or API name |
| "Functional interfaces automatically catch checked exceptions" | Checked exceptions follow the SAM's `throws` clause | Catch errors or use a compatible interface |
| "Method references have no side effects" | It is just syntax referencing a method | Inspect the behavior of the referenced method |
| "A callback executes exactly once" | Invocation count depends on the API and execution conditions | Read the contract of the method taking the callback |
| "Using lambdas is always faster than loops" | Performance depends on optimization and data | Measure on realistic workloads |

## 23. Workflow for Reading and Designing a Functional Interface

When encountering code with a lambda, follow this sequence:

1. **Identify the target type:** `Predicate<T>`, `Function<T,R>`, a custom interface, or an unresolved overload?
2. **Find the SAM:** method name, parameter count, parameter types, return type, and checked exceptions.
3. **Match the lambda body:** expression/block, `return`, `void`/value compatibility.
4. **Check generics and wildcards:** element types from `Stream<T>` or a list; what the callback receives and returns.
5. **Check capture:** are local variables effectively final; are captured objects mutable?
6. **Identify effects:** does the callback perform I/O, throw errors, or potentially run multiple times or in parallel?
7. **Check API intent:** is the callback meant to test, transform, supply, or perform an action?
8. **Evaluate abstraction:** is a standard interface enough, or is a named domain type needed?
9. **Test:** test pure rules separately, and test interactions with effect boundaries if present.

In particular, when a compile error appears **inside a lambda body**, the cause may lie in the **target type**, the **generics of an earlier step**, or an **outer method overload**. Avoid adding random casts before identifying the SAM contract.

## 24. Practice Exercises

### Exercise 1 — Basic Functional Interface

Given:

```java
@FunctionalInterface
interface Convert {
    String apply(int value);
}
```

Write a lambda that turns `42` into the string `"Number 42"`, then identify the parameter type and return type.

**Answer:**

```java
Convert convert = number -> "Number " + number;
System.out.println(convert.apply(42)); // Number 42
```

The parameter `number` is `int`, and the return type is `String` according to `Convert.apply`.

### Exercise 2 — With Multiple Methods, Is It Still a SAM?

Is the following interface a functional interface?

```java
@FunctionalInterface
interface Rule {
    boolean test(String text);

    default boolean testTrimmed(String text) {
        return test(text.trim());
    }

    static Rule alwaysTrue() {
        return value -> true;
    }
}
```

**Answer:** Yes. Only `test(String)` is a functional abstract method; `testTrimmed` is `default` and `alwaysTrue` is `static`, neither of which creates an independent SAM.

### Exercise 3 — Object Methods

Interface:

```java
interface Action {
    void execute();
    boolean equals(Object other);
}
```

Can you write `Action a = () -> System.out.println("OK");`?

**Answer:** Yes. `execute` is the functional method; `equals(Object)` corresponds to a public method of `Object`, so it is not counted as another SAM.

### Exercise 4 — Not Every Expression Is Compatible with `void`

Which line is valid?

```java
java.util.function.Supplier<Integer> a = () -> 1 + 2;
// Runnable b = () -> 1 + 2;
```

**Answer:** `a` is valid because `Supplier.get()` requires an `Integer` value. `b` is invalid because addition `1 + 2` is not a *statement expression* usable as a `void`-returning lambda body.

### Exercise 5 — Choosing Standard Interfaces

Match each role to an appropriate interface: (a) check if a number is even, (b) format a date to a string, (c) generate a new ID, (d) write a message to a log, (e) compare two products.

**Suggested answer:** (a) `IntPredicate` or `Predicate<Integer>`; (b) `Function<LocalDate,String>`; (c) `Supplier<String>` or `Supplier<UUID>`; (d) `Consumer<String>`; (e) `Comparator<Product>`. Generating IDs or logging can have side effects, even when using functional interfaces.

### Exercise 6 — Lambda Capturing a Mutable Variable

```java
java.util.List<Integer> nums = new java.util.ArrayList<>();
java.util.function.Consumer<Integer> add = n -> nums.add(n);
```

Is the lambda valid? Is it pure?

**Answer:** Valid if the `nums` reference is never reassigned (effectively final). Not pure because `nums.add` mutates an external list.

### Exercise 7 — Target Typing

Why does the following fail to compile?

```java
// var f = x -> x + 1;
```

**Answer:** There is no functional-interface target to determine the SAM and the type of `x`. You can write `IntUnaryOperator f = x -> x + 1;` or use `Function<Integer,Integer>` depending on needs.

### Exercise 8 — Two Ambiguous Overloads

Given two interfaces:

```java
interface CheckA { boolean test(String s); }
interface CheckB { boolean test(String s); }
```

and two overloads `check(CheckA)` / `check(CheckB)`. Why is `check(s -> s.isEmpty())` ambiguous? Propose fixes.

**Answer:** Both interfaces have the same SAM shape, so the lambda matches both; overload resolution has no clear winner. Use a typed variable `CheckA` or cast `(CheckA)`; for public APIs, consider using distinct method names.

### Exercise 9 — Checked Exceptions

Can a lambda directly throwing `IOException` be assigned to `Callable<String>`? Can it be assigned to `Supplier<String>`?

**Answer:** `Callable.call` declares `throws Exception`, so it is compatible if the body returns a result or fails by throwing. `Supplier.get` declares no checked exceptions, so it cannot allow `IOException` to be thrown directly out.

### Exercise 10 — Composing Transformations

Given:

```java
java.util.function.Function<String, String> trim = String::trim;
java.util.function.Function<String, Integer> size = String::length;
```

Write a `String -> Integer` function that runs `trim` then `size`, without creating a new interface.

**Answer:**

```java
java.util.function.Function<String, Integer> trimThenSize =
    trim.andThen(size);

System.out.println(trimThenSize.apply("  java  ")); // 4
```

### Exercise 11 — Performance and Primitive Specializations

A loop processes millions of `int` values using `Function<Integer,Integer>`. Is there a more suitable option in `java.util.function`?

**Suggested answer:** `IntUnaryOperator` with `applyAsInt`, or a primitive stream API like `IntStream` if appropriate. This can avoid boxing/unboxing; still measure real performance and check for `int` overflow.

### Exercise 12 — Distinguishing Interface from Execution

A `Supplier<Order>` is passed to an API and may be invoked multiple times. Can you assume it only creates a single order?

**Answer:** No. `Supplier<T>.get()` describes a no-argument contract returning `T`; it **does not guarantee invocation count**, purity, caching, or result identity. The API receiving the callback must specify when and how many times it invokes `get()`.

## 25. Summary

**A functional interface is a contract that allows Java to treat behavior as a typed value.** At its core is a **single functional abstract method (SAM)**: lambdas and method references derive their parameter count, parameter types, return type, and checked exception contract from that method.

An interface can have `default`, `static`, and `Object`-equivalent methods and still be a functional interface; `@FunctionalInterface` lets the compiler guard the contract, but it is optional and does not create purity. When using an API, inspect the **target type and SAM first**, then analyze the lambda body. Choose `Predicate` to test, `Function` to transform, `Consumer` to consume, and `Supplier` to supply values; use primitive specializations or custom interfaces when there is a clear reason.

In functional design, the biggest benefit is not replacing every anonymous class with `->`, but the ability to **decouple rules from call sites**, compose understandable transformations, and test them independently. At the same time, remember that **a functional interface does not automatically turn a callback into a pure function**: mutable state, I/O, errors, and execution order must still be managed with clear contracts and boundaries.
