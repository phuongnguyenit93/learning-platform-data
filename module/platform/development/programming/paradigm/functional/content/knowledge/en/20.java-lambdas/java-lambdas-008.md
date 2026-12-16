# Bound vs. Unbound Instance Method References

In Java, a **method reference** is a concise way to represent a behavior as a value of a **functional interface**. The two expressions `customer::isActive` and `Customer::isActive` look nearly identical, yet have different semantics: the first **binds an existing receiver object** (*bound receiver*), whereas the second typically **expects that receiver object as its first parameter** (*unbound receiver*) when `isActive` is an instance method.

This lesson belongs to the **Lambdas in Java** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. We use method references to practice reasoning about functions as values, higher-order functions, and composing processing steps. At the same time, you should understand that concise syntax does not automatically turn a stateful or I/O method into a pure function: immutable data, explicit parameters, and controlling side effects remain deliberate design choices by the developer.

After this lesson, you will be able to:

- Distinguish `object::instanceMethod`, `Type::instanceMethod`, and `Type::staticMethod` through the functional interface's signature.
- Convert back and forth between a method reference and its equivalent lambda without confusing receiver parameters.
- Explain **which object is bound**, **when it is bound**, and why mutating the object's state can still affect results.
- Use method references effectively in `Stream`, `Predicate`, `Function`, `Supplier`, and `BiPredicate`.
- Recognize common mistakes involving parameter counts, `null`, overloading, checked exceptions, and side effects.

## 1. Starting from an Instance Method

Suppose class `String` has the instance method:

```java
int length()
```

This method takes no explicit arguments, yet always runs **on a `String` object**. With a regular call, the object appears to the left of the dot:

```java
String text = "hello";
int count = text.length(); // 5
```

When using a method reference, the receiving object (*receiver*) can be supplied in two ways:

| Syntax | Where does the receiver come from? | Matching functional interface type |
| --- | --- | --- |
| `text::length` | Known in advance: the `text` object itself | `Supplier<Integer>` |
| `String::length` | Unknown in advance: passed as the first argument when calling the function | `Function<String, Integer>` |

Standalone runnable code:

```java
import java.util.function.Function;
import java.util.function.Supplier;

public class BoundAndUnboundLength {
    public static void main(String[] args) {
        String text = "hello";

        Supplier<Integer> bound = text::length;
        Function<String, Integer> unbound = String::length;

        System.out.println(bound.get());           // 5
        System.out.println(unbound.apply("Java")); // 4
        System.out.println(unbound.apply(text));   // 5
    }
}
```

With `bound`, calling `get()` passes no string because `text` is already bound. With `unbound`, calling `apply("Java")` supplies the receiver string at application time.

You can read both cases as:

```text
Bound receiver:
    text::length            → () -> text.length()
    bound.get()             → text.length()

Unbound receiver:
    String::length          → (s) -> s.length()
    unbound.apply("Java")   → "Java".length()
```

This is a **semantic model**, not a claim that the compiler necessarily generates those exact lambda classes on the right.

## 2. The Functional Interface Determines the Shape of the Call

A method reference does not have a single fixed type usable everywhere independently. Java uses **target typing**: the functional interface type at the assignment or argument site determines which signature to adapt to and which method is selected.

A functional interface has exactly **one functional abstract method** (*single abstract method*, SAM). Common interfaces include:

| Interface | SAM method | Purpose |
| --- | --- | --- |
| `Supplier<R>` | `R get()` | No arguments, produces a result |
| `Function<T, R>` | `R apply(T value)` | One input, one result |
| `BiFunction<T, U, R>` | `R apply(T a, U b)` | Two inputs, one result |
| `Predicate<T>` | `boolean test(T value)` | Tests a condition |
| `BiPredicate<T, U>` | `boolean test(T a, U b)` | Tests a two-argument condition |
| `Consumer<T>` | `void accept(T value)` | Accepts a value, returns no result |
| `Runnable` | `void run()` | Takes no arguments and returns no result |

For instance, a method with no explicit parameters like `String.length()` can adapt to:

- `Supplier<Integer>` if the string object is already bound.
- `Function<String, Integer>` if the string object will be passed in at call time.

You cannot assign `String::length` to `Supplier<Integer>` because the receiver is missing; nor can you assign `text::length` to `Function<String, Integer>` because the method is already bound to an object and no longer accepts any parameter.

```java
String text = "hi";

Supplier<Integer> goodBound = text::length;
Function<String, Integer> goodUnbound = String::length;

// Does not compile: missing receiver:
// Supplier<Integer> wrong1 = String::length;

// Does not compile: bound method does not accept String:
// Function<String, Integer> wrong2 = text::length;
```

Notice `Integer` instead of `int` because `Supplier` and `Function` are generic interfaces. Java can **box** `int` to `Integer`; if avoiding boxing on very hot paths is needed, specialized interfaces such as `ToIntFunction<String>` and `IntSupplier` exist.

## 3. Bound Receiver: `expression::instanceMethod`

The general syntax is:

```text
receiverExpression::methodName
```

where `receiverExpression` evaluates to an object having the corresponding instance method. When building the method reference, Java **evaluates the receiver expression** and binds the resulting object to the reference. **Executing the method body** happens later, when the SAM is invoked.

Example with a one-argument method:

```java
import java.util.function.Function;

public class BoundRepeat {
    public static void main(String[] args) {
        String syllable = "ha";

        Function<Integer, String> repeatHa = syllable::repeat;

        System.out.println(repeatHa.apply(3)); // "hahaha"
        System.out.println(repeatHa.apply(1)); // "ha"
    }
}
```

`String.repeat(int)` is an instance method taking one `int`. Since the receiver `syllable` is already bound, `Function<Integer, String>` only needs to provide the repeat count.

Compare with a lambda equivalent in method-call semantics:

```java
String syllable = "ha";

Function<Integer, String> withLambda =
        times -> syllable.repeat(times);

Function<Integer, String> withReference =
        syllable::repeat;
```

For this simple case, both values behave identically on valid arguments. Still, **do not conclude that every similar-looking method reference and lambda are equivalent**: differences in receiver evaluation timing are explained in Section 6.

### A Familiar Bound Form: `System.out::println`

```java
import java.util.function.Consumer;

Consumer<String> printLine = System.out::println;
printLine.accept("Hello");
```

`printLine` is a `Consumer<String>`; it binds the current `PrintStream` object from `System.out`. When `accept` is called, it invokes `println` on the bound receiver with the passed string.

This is an **I/O side effect**, even though written as a method reference. Binding a receiver does not make a call pure. Moreover, if `System.out` is reassigned to a different stream after creating the reference, the old reference continues using the previously bound receiver.

## 4. Unbound Receiver: `Type::instanceMethod`

For an instance method reference **without a bound receiver**, the syntax is typically:

```text
TypeName::instanceMethod
```

The **first** argument of the SAM acts as the receiver; any remaining arguments are passed to the method.

Example:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

Function<String, Integer> length = String::length;
BiFunction<String, Integer, String> repeat = String::repeat;

System.out.println(length.apply("functional")); // 10
System.out.println(repeat.apply("go", 3));        // "gogogo"
```

`String::repeat` here means:

```java
BiFunction<String, Integer, String> repeatLambda =
        (receiver, times) -> receiver.repeat(times);
```

Compare with the bound form:

```java
String syllable = "go";

Function<Integer, String> bound = syllable::repeat;
BiFunction<String, Integer, String> unbound = String::repeat;

System.out.println(bound.apply(3));         // "gogogo"
System.out.println(unbound.apply("ha", 2)); // "haha"
```

The receiver sits at the reference-creation site in the `bound` case, whereas in the `unbound` case it is supplied at the `apply` call site.

### Unbound Can Be Used for Multi-Parameter Methods

```java
import java.util.function.BiPredicate;

BiPredicate<String, String> beginsWith = String::startsWith;

System.out.println(beginsWith.test("functional", "fun"));  // true
System.out.println(beginsWith.test("functional", "java")); // false
```

Here `String.startsWith(String prefix)` takes one explicit `prefix` argument, so `BiPredicate<String, String>` takes **two** arguments: receiver and prefix.

When a method has more parameters, the functional interface must match the argument count and types. Java does not provide a built-in `TriFunction` in `java.util.function`; when needed, you can define a custom functional interface.

## 5. Distinguishing Instance vs. Static References on a Class Name

The syntax `TypeName::methodName` **does not automatically mean unbound**. It can also reference a **static** method, which has no object receiver.

```java
import java.util.function.Function;

Function<String, Integer> parseNumber = Integer::parseInt;
Function<String, Integer> textLength = String::length;

System.out.println(parseNumber.apply("42")); // 42
System.out.println(textLength.apply("42"));  // 2
```

Comparison:

| Expression | Target method | Role of SAM arguments |
| --- | --- | --- |
| `Integer::parseInt` | Static `Integer.parseInt(String)` | String passed directly to static method |
| `String::length` | Instance `String.length()` | String is the **receiver** |
| `String::repeat` | Instance `String.repeat(int)` | First argument is receiver; second is `times` |
| `System.out::println` | Instance `PrintStream.println(String)` | Receiver already bound; argument is content to print |

The compiler selects the method based on **target type, parameter list, and overload resolution rules**. For overloaded method names, an explicit lambda or a concrete functional interface is sometimes needed to avoid confusion.

Besides instance and static forms, Java also has **constructor references** like `ArrayList::new`. That is a distinct kind of method reference used to create new objects, not a bound/unbound instance receiver case.

## 6. Receiver Binding Timing: An Important Difference from Lambdas

One of the easiest places to get confused is **when the expression to the left of `::` is evaluated**.

Suppose an object provider can return different receivers across calls. Consider the following Java code:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class CaptureTiming {
    static class Formatter {
        private final String prefix;

        Formatter(String prefix) {
            this.prefix = prefix;
        }

        String format() {
            return prefix + "-ok";
        }
    }

    static class Factory {
        private final AtomicInteger calls = new AtomicInteger();

        Formatter create() {
            int number = calls.incrementAndGet();
            return new Formatter("F" + number);
        }

        int callCount() {
            return calls.get();
        }
    }

    public static void main(String[] args) {
        Factory factory = new Factory();

        Supplier<String> bound = factory.create()::format;
        System.out.println(factory.callCount()); // 1

        Supplier<String> lambda = () -> factory.create().format();
        System.out.println(factory.callCount()); // still 1

        System.out.println(bound.get());  // "F1-ok"
        System.out.println(bound.get());  // "F1-ok"
        System.out.println(lambda.get()); // "F2-ok"
        System.out.println(lambda.get()); // "F3-ok"
    }
}
```

Explanation:

- `factory.create()::format` calls **`factory.create()` once immediately when creating the reference**, then binds the resulting receiver. Subsequent calls to `bound.get()` invoke `format()` on that same receiver.
- `() -> factory.create().format()` creates a lambda, with `factory.create()` **inside the lambda body**, so every call to `get()` executes it anew.
- In both cases, **`format()` does not run when creating the function**. The difference lies in the expression producing the receiver.

Therefore, you can only treat `expression::method` as equivalent to `() -> expression.method()` after accounting for **side effects, result, and evaluation timing of `expression`**.

In functional programming, prefer clear, stable, or explicitly passed receivers when reasoning about purity. If the receiver-producing expression performs I/O or mutates state, a method reference can obscure behavior if a reader assumes all execution is deferred.

## 7. Binding a Receiver Does Not Freeze Its State

A bound method reference holds the **receiver object**, without copying or freezing all data inside that object.

```java
import java.util.function.Supplier;

StringBuilder builder = new StringBuilder("A");
Supplier<String> currentText = builder::toString;

System.out.println(currentText.get()); // "A"

builder.append("B");
System.out.println(currentText.get()); // "AB"
```

`currentText` remains bound to **the exact same `StringBuilder` object**, whose state was mutated. Hence the output changes even though `Supplier.get()` takes no parameters.

Contrast with immutable data processing:

```java
String text = "A";
Supplier<String> fixedText = text::toString;

String another = text + "B"; // creates a new string
System.out.println(fixedText.get()); // "A"
System.out.println(another);         // "AB"
```

In the second example, the `String` receiver is immutable so its internal state cannot change. Both cases "bind a receiver," yet only the second is easy to reason about in pure functional style.

**Also do not confuse binding a receiver with caching the result.** Each SAM invocation still executes the method body; if the method reads a clock, increments a counter, writes a file, or queries a service, those side effects can still happen every time.

## 8. Differences When the Receiver Is `null`

For a **bound** reference, the receiver expression must evaluate to a non-`null` object when the method reference is created. If it is `null`, Java throws `NullPointerException` **immediately upon creating the reference**, before the SAM is ever called.

```java
import java.util.function.Function;
import java.util.function.Supplier;

String missing = null;

// Throws NullPointerException immediately on the reference creation line:
// Supplier<Integer> bound = missing::length;

Function<String, Integer> unbound = String::length;

// Reference creation succeeds, yet invoking with null throws:
// int count = unbound.apply(null);
```

This is an observable difference:

| Case | When `NullPointerException` occurs |
| --- | --- |
| `missing::length` | When **creating** the bound reference because receiver is `null` |
| `String::length` then `apply(null)` | When **invoking** the unbound reference with a `null` receiver |

Do not rely on method references as a substitute for `null` input validation. In data streams, add explicit handling steps, such as:

```java
import java.util.Objects;

List<String> nonNullNames = names.stream()
        .filter(Objects::nonNull)
        .toList();
```

This example assumes `names` is a list of strings. `Objects::nonNull` is a **static method reference**; it takes the string directly for checking, rather than being an unbound instance method.

## 9. Complete Domain Example: Order Selection Policy

Let us write a standalone Java 17+ example. Sample rule: an order qualifies for priority handling if its amount is **500,000 VND** or higher. Each `Order` is a `record` holding immutable data at the field level; `OrderPolicy` stores the threshold as a `final` field.

```java
import java.util.List;
import java.util.function.BiPredicate;
import java.util.function.Function;
import java.util.function.Predicate;

public class OrderMethodReferences {

    record Order(String id, long amountVnd) {}

    static final class OrderPolicy {
        private final long minimumVnd;

        OrderPolicy(long minimumVnd) {
            this.minimumVnd = minimumVnd;
        }

        boolean isPriority(Order order) {
            return order.amountVnd() >= minimumVnd;
        }
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("A", 600_000),
                new Order("B", 150_000),
                new Order("C", 900_000)
        );

        OrderPolicy standardPolicy = new OrderPolicy(500_000);
        OrderPolicy strictPolicy = new OrderPolicy(800_000);

        // Bound: policy is already fixed at the creation site.
        Predicate<Order> priorityForStandard =
                standardPolicy::isPriority;

        // Unbound: the policy itself is passed as the first argument.
        BiPredicate<OrderPolicy, Order> priorityForAnyPolicy =
                OrderPolicy::isPriority;

        // Unbound accessor: takes an Order and reads amountVnd.
        Function<Order, Long> getAmount = Order::amountVnd;

        List<Long> priorityAmounts = orders.stream()
                .filter(priorityForStandard)
                .map(getAmount)
                .toList();

        System.out.println(priorityAmounts);
        // [600000, 900000]

        System.out.println(
                priorityForAnyPolicy.test(
                        strictPolicy,
                        orders.get(0)
                )
        );
        // false: 600000 < 800000

        System.out.println(
                priorityForAnyPolicy.test(
                        strictPolicy,
                        orders.get(2)
                )
        );
        // true: 900000 >= 800000
    }
}
```

**Why are there two styles?**

- `standardPolicy::isPriority` fits `Predicate<Order>`: a specific policy is locked in, and the order is supplied when calling `test(order)`.
- `OrderPolicy::isPriority` fits `BiPredicate<OrderPolicy, Order>`: the caller chooses **which policy** to use for each check.
- `Order::amountVnd` fits `Function<Order, Long>`: the receiver is a passed `Order`; `amountVnd()` takes no explicit parameters.
- `Order` is a `record`, so Java's generated accessors are instance methods; they work in method references like any other instance method.

This is an example where method references help distinguish **which data is fixed** at a processing boundary from what callers continue to supply.

**Note on purity:** `OrderPolicy.isPriority` reads a `final` field of the policy and a field of `Order`; given objects like those in the example, results depend stably on inputs. However, `policy::method` in another design could read mutable state or perform I/O. The `Predicate` type does not impose pure-function constraints on its own.

## 10. A `Stream` Pipeline Combining Three Reference Forms

Suppose we want normalized role codes belonging to the `admin` group, case-insensitively. The input list may contain `null` values:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class RoleFiltering {
    public static void main(String[] args) {
        List<String> rawRoles = Arrays.asList(
                "  admin  ",
                null,
                "USER",
                "ADMIN",
                " guest "
        );

        List<String> admins = rawRoles.stream()
                .filter(Objects::nonNull)
                .map(String::strip)
                .filter("admin"::equalsIgnoreCase)
                .toList();

        System.out.println(admins); // [admin, ADMIN]
    }
}
```

The pipeline uses three forms:

1. `Objects::nonNull` — **static method reference**: checks the passed value, with no instance receiver.
2. `String::strip` — **unbound instance method reference**: each `String` element of the stream becomes the receiver.
3. `"admin"::equalsIgnoreCase` — **bound instance method reference**: the string `"admin"` is pre-bound, while the stream element is passed as the comparison argument.

Step order matters greatly. If `map(String::strip)` ran before filtering `null`, `strip()` would be called on `null` and throw an error. Method references do not replace arranging steps in the right order.

With intermediate operations like `filter` or `map`, streams generally **defer execution** until reaching a terminal operation, here `toList()`. Creating a bound method reference still follows receiver evaluation rules; method invocations inside the pipeline occur when the stream is consumed.

## 11. When Should You Keep an Explicit Lambda?

These two forms can be equivalent in a simple case:

```java
Function<String, Integer> viaReference = String::length;
Function<String, Integer> viaLambda = value -> value.length();
```

Yet a method reference is **not automatically more readable**. A lambda is clearer when you need to:

- **Transform arguments:** `s -> s.strip().toLowerCase(Locale.ROOT)` does more than invoke a single method.
- **Add conditions or combine computations:** `order -> order.isPaid() && order.amountVnd() > 0`.
- **Clarify an implicit receiver:** if `Type::method` makes readers puzzle over why the first parameter is the receiver, `(policy, order) -> policy.isPriority(order)` can be more intuitive.
- **Handle exceptions intentionally:** `path -> { try { ... } catch (...) { ... } }` when required by the contract.
- **Name data at the usage site:** an expression taking multiple parameters of the same type may need a lambda to avoid mixing up order.

Example in a domain context:

```java
import java.util.function.BiPredicate;

BiPredicate<OrderPolicy, Order> reference =
        OrderPolicy::isPriority;

BiPredicate<OrderPolicy, Order> explicit =
        (policy, order) -> policy.isPriority(order);
```

Both express the same intent, yet the lambda explicitly displays each parameter's position. When reading APIs with many generics, naming `policy` and `order` can reduce cognitive load compared to saving a few characters.

Conversely, `orders.stream().map(Order::amountVnd)` is usually clean and concise when the meaning is obvious.

## 12. Overloading, Generics, and Checked Exceptions

### 12.1. Overloaded Methods Are Selected by Target Type

`System.out.println` has multiple overloads. The statements:

```java
import java.util.function.Consumer;

Consumer<String> printString = System.out::println;
Consumer<Integer> printInteger = System.out::println;
```

resolve according to `Consumer<String>` or `Consumer<Integer>` at the assignment site. When multiple overloads apply and none is most specific, the compiler reports an **ambiguous method reference**. In such cases, supply a clearer target type, cast appropriately, or use a lambda with explicit parameter types.

Do not view method references as dynamic name lookup like reflection. Java checks SAM compatibility **at compile time**.

### 12.2. Generics Do Not Remove Receiver Rules

Example:

```java
import java.util.function.Function;
import java.util.function.Supplier;

String text = " FP ";

Function<String, String> unboundTrim = String::trim;
Supplier<String> boundTrim = text::trim;
```

Generic type arguments in `Function<String, String>` describe the SAM's input and output. `Supplier<String>` has only an output because the receiver is already bound. Generics do not change when the receiver is evaluated.

### 12.3. Checked Exceptions Must Match the SAM

Method references do not swallow exceptions automatically. If the target method declares a checked exception, the SAM must permit that exception, or an adapter must handle/translate the error.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

@FunctionalInterface
interface FileReader {
    String read(Path path) throws IOException;
}

// Valid because FileReader.read permits IOException.
FileReader readText = Files::readString;

// Invalid: Function.apply does not declare IOException.
// Function<Path, String> wrong = Files::readString;
```

If a system uses `Result`/`Either` to represent expected failures, place exception translation at the **I/O boundary** rather than hiding errors by catching everything and returning a default value. Method references are syntax connecting a call to a functional interface; they do not replace error-handling design.

## 13. Side Effects, Ordering, and Parallelism

In Java, a method reference still invokes the **underlying method** with all of its behavior. Example:

```java
import java.util.List;

List<String> names = List.of("Lan", "Minh", "An");
names.forEach(System.out::println);
```

`System.out::println` is a bound reference with a side effect. In an ordinary sequential stream, readers observe printed lines in traversal order. However, changing to `parallelStream().forEach(System.out::println)` can **alter output order**; `forEach` makes no promise to preserve encounter order in parallel pipelines.

If you genuinely need side effects in encounter order of an ordered stream, `forEachOrdered` exists; however, it is still I/O and carries coordination overhead. In functional design, it is usually better to **transform pure data first**, then perform writing, sending, or storage at a clear boundary.

Examples to consider:

| Reference | Behavior | Notes |
| --- | --- | --- |
| `String::length` | Reads length of `String` | Easy to reason about because `String` is immutable |
| `Order::amountVnd` | Reads data of a `record` | Suitable for `map` |
| `StringBuilder::append` | Mutates receiver | Not a pure function even as an unbound reference |
| `System.out::println` | I/O | Should not be used as a pure data transformation |
| `AtomicInteger::incrementAndGet` | Mutates counter | Result depends on state across calls |

**Bound vs. unbound does not determine purity.** What matters is whether the invoked method depends on mutable state, causes effects, or relies on changing external data.

## 14. Common Misunderstandings

**"A class name before `::` always means static."** False. `String::length` is an unbound instance reference, while `Integer::parseInt` is a static reference. Examine the method signature and target functional interface.

**"A bound method reference always precomputes its result."** False. It only fixes the receiver; the method body still executes on every SAM invocation, and can produce different results if the receiver has mutable state.

**"`object::method` and `() -> object.method()` are always identical."** False if `object` is an expression with side effects, returns different objects, or can be `null`. A bound reference evaluates the receiver when creating the reference; the lambda body evaluates the receiver expression when the lambda is called.

**"`Type::method` adds a receiver parameter for every kind of method."** Only unbound instance methods use the first argument as receiver. Static methods need no receiver.

**"Bound references take no arguments."** False. If the underlying method still has parameters after binding the receiver, the functional interface must supply them; for instance, `"ha"::repeat` takes the repeat count.

**"Methods are safer with `null` when using `::`."** False. A bound reference with a `null` receiver throws `NullPointerException` upon creation; an unbound reference can throw when applied to a `null` receiver.

**"Method references are pure functions."** False. `System.out::println` and `AtomicInteger::incrementAndGet` still have side effects; only the notation differs.

**"Using a method reference is always better than a lambda."** False. When a lambda clarifies variable names, argument order, error handling, or a sequence of transformations, it can be more readable and less error-prone.

## 15. Practice Exercises

**Exercise 1 — Predict Signatures.** Using `String.substring(int)`, write a bound reference for the string `"functional"` and an unbound reference taking the receiver when invoked. Pick the right functional interfaces from `Function<Integer, String>` and `BiFunction<String, Integer, String>`. Test the output at index `4`.

Hint:

```java
String text = "functional";
// Bound: takes index
// Unbound: takes String and index
```

Expected output for both calls with receiver `"functional"` and index `4` is `"tional"`.

**Exercise 2 — Read Target Types.** Identify which method reference is bound, unbound, or static, and explain each argument:

```java
Function<String, Integer> a = String::length;
Supplier<Integer> b = "hello"::length;
Function<String, Integer> c = Integer::parseInt;
BiPredicate<String, String> d = String::startsWith;
Consumer<String> e = System.out::println;
```

Answer: `a` unbound (`String` is receiver), `b` bound (receiver is already `"hello"`), `c` static (`String` is argument to `parseInt`), `d` unbound (first `String` is receiver, second is prefix), `e` bound (receiver is `System.out`).

**Exercise 3 — Evaluation Timing.** A function `nextService()` increments a counter and returns an object with an `execute()` method. Compare `nextService()::execute` and `() -> nextService().execute()` regarding how many times `nextService` is called before and after three SAM runs. Identify where side effects occur at reference-creation time.

**Exercise 4 — Mutable Receiver.** Given `StringBuilder builder = new StringBuilder("a")` and `Supplier<String> snapshot = builder::toString`. After `builder.append("b")`, what will `snapshot.get()` return? Explain why the name `snapshot` is misleading, then rename it to reveal that it reads **current state**.

**Exercise 5 — Improving Pipeline Quality.** Given a list of strings possibly containing `null`, whitespace, and mixed casing, write a pipeline using `Objects::nonNull`, `String::strip`, and a bound reference such as `"active"::equalsIgnoreCase` to extract valid items. Predict what happens if `map(String::strip)` is placed before `filter(Objects::nonNull)`.

**Exercise 6 — Domain Design.** Based on the `OrderPolicy` example, compare two APIs:

```java
Predicate<Order> boundToStandard = standardPolicy::isPriority;
BiPredicate<OrderPolicy, Order> parameterized = OrderPolicy::isPriority;
```

When should `standardPolicy` be fixed, and when should `OrderPolicy` be passed per check? Consider readability, policy mutability, and purity of the policy object.

**Self-Check Question:** Why is `String::length` typically used with `Function<String, Integer>`, whereas `"abc"::length` is used with `Supplier<Integer>`? **Answer:** in the unbound form, the string must be passed as the receiver of `length()`; in the bound form, `"abc"` is already attached so the SAM needs no arguments.

## 16. Design Takeaways

When reading a method reference, ask yourself in exact order:

1. **Is the target a static method or an instance method?**
2. **If instance, is the receiver already on the left of `::` or passed when calling the SAM?**
3. **Which arguments still need to be passed to the method after the receiver?**
4. **Is the receiver expression evaluated when creating the reference or when applying a replacement lambda?**
5. **Does the method have side effects, mutable state, error potential, or execution ordering requirements?**

Answering these five questions helps you pick the right `Supplier`, `Function`, `BiFunction`, or other interface, without accidentally changing semantics when refactoring lambdas into method references. In functional programming style, method references shine brightest when they make **data transformation flow and business intent easier to read**, while all state dependencies and I/O remain explicitly accounted for.
