# Choosing a Standard Functional Interface vs. Defining a Domain-Specific Interface

When passing a lambda or method reference in Java, the practical question is not only "how do I use the `->` syntax?" but also **should I use a built-in functional interface from the JDK or create a custom interface?** Both options are valid in modern Java. The better choice depends on the method signature, return type, business semantics, checked-exception contract, and clarity of the API for callers.

**Foundational principle:** prefer a standard functional interface when it expresses **the exact behavior to be passed** and the type name does not obscure important meaning. Define a custom functional interface when you need a **specialized contract** that standard interfaces do not express clearly enough—such as a domain-specific name, special primitive parameter types, checked-exception rules, or critical API constraints. You do not need to create a new interface just to rename `Function` in every situation.

This lesson focuses on design decisions, usage examples, and trade-offs that continue to apply from Java 8 onward.

## 1. A functional interface is the target type of a lambda

A functional interface is an interface with **one abstract method** according to Java's *single abstract method* (SAM) rules. It may also contain `default` methods, `static` methods, and methods whose signatures match `Object` without losing its functional interface status. The `@FunctionalInterface` annotation is the recommended way to let the compiler check your intent, even though it is not required for an interface to count as functional.

```java
@FunctionalInterface
interface NameFormatter {
    String format(String rawName);

    default String description() {
        return "Định dạng tên";
    }

    static boolean isValidInput(String rawName) {
        return rawName != null;
    }
}
```

`NameFormatter` remains a functional interface because only `format` is an abstract method requiring implementation. Compatible lambda:

```java
NameFormatter formatter = rawName -> rawName.trim();
String value = formatter.format("  Java  ");
```

In the snippet above, `value` equals `"Java"`. The interface assigned to the lambda is the **target type**, telling the compiler the parameters, result, and permitted exceptions.

Do not casually add another abstract method to an interface already used with lambdas without evaluating the impact: if it has two independent abstract methods, it no longer satisfies the functional interface contract. If an object genuinely has multiple distinct responsibilities, you may need an ordinary interface or multiple small interfaces.

## 2. Start from the signature and behavioral semantics

Before choosing an interface, answer these questions in order:

1. **How many inputs are there?** Zero, one, two, or a composite input object holding multiple fields?
2. **Is a result needed?** A data value, a `boolean` flag, or no return value (`void`)?
3. **Is there a special relationship between input and output types?** For instance, a `T -> T` transformation fits `UnaryOperator<T>` better than `Function<T,T>`.
4. **Are inputs/outputs primitive?** Use specialized interfaces when avoiding boxing is meaningful.
5. **Can the callback body throw a checked exception?** The SAM's `throws` signature is a real constraint, not mere documentation.
6. **Does the behavior have a clear domain name that should appear in the API?** For example, `ShippingFeePolicy.calculateFee` can be clearer than `BiFunction<Integer,Boolean,Integer>.apply` at a public API boundary.

There is no rule stating "standard interfaces are always better" or "custom interfaces are always better." When both solve the problem, prefer the one that helps **readers understand the contract** and **callers use it safely**.

## 3. Key standard interfaces in the JDK

Most of the types below belong to `java.util.function`, introduced in Java 8 and still widely used. `Runnable` is in `java.lang`, `Callable` is in `java.util.concurrent`, and `Comparator` is in `java.util`.

| Behavior | Functional interface | Primary SAM | When to choose |
| --- | --- | --- | --- |
| No input, produces a result | `Supplier<T>` | `T get()` | Lazy value, factory, fallback value |
| One input, transforms to a result | `Function<T,R>` | `R apply(T)` | Conversion, mapping, data transformation |
| One input and output of the same type | `UnaryOperator<T>` | `T apply(T)` | Normalization, updating a value of the same type |
| Two inputs, produces a result | `BiFunction<T,U,R>` | `R apply(T,U)` | Combining two values |
| Two inputs of the same type, same-type result | `BinaryOperator<T>` | `T apply(T,T)` | Merging, summing, picking max/min of the same type |
| One input, returns no result | `Consumer<T>` | `void accept(T)` | Logging, sending notifications, side-effect actions |
| Two inputs, returns no result | `BiConsumer<T,U>` | `void accept(T,U)` | Processing key/value pairs |
| One input, returns a condition | `Predicate<T>` | `boolean test(T)` | Filtering, validating conditions, checking rules |
| Two inputs, returns a condition | `BiPredicate<T,U>` | `boolean test(T,U)` | Condition depending on two values |
| No input, returns no result | `Runnable` | `void run()` | Task or callback producing no result |
| No input, produces a result, allows checked exceptions | `Callable<V>` | `V call() throws Exception` | Value-returning task when an API accepts `Callable` |
| Compares two objects | `Comparator<T>` | `int compare(T,T)` | Sorting, defining ordering |

Syntax examples (illustrative snippets requiring imports of the corresponding interfaces):

```java
Supplier<String> greeting = () -> "Xin chào";
Function<String, Integer> length = String::length;
UnaryOperator<String> trim = String::trim;
BiFunction<Integer, Integer, Integer> sum = (a, b) -> a + b;
BinaryOperator<Integer> larger = Integer::max;
Consumer<String> print = System.out::println;
Predicate<String> nonEmpty = s -> !s.isEmpty();
BiPredicate<String, Integer> atLeast = (s, n) -> s.length() >= n;
Runnable task = () -> System.out.println("Đã chạy");
Comparator<String> byLength = Comparator.comparingInt(String::length);
```

These snippets illustrate selection by signature; a complete program appears in Section 8.

### 3.1. Choose interfaces by intent, not merely because types compile

For a string-to-string transformation, `Function<String,String>` works. However, `UnaryOperator<String>` directly expresses "takes and returns the same type":

```java
UnaryOperator<String> normalize = s -> s.trim().toLowerCase();
```

For a condition, use `Predicate<String>` instead of `Function<String,Boolean>` when it is a test:

```java
Predicate<String> present = s -> !s.trim().isEmpty();
```

`Predicate.test` returns primitive `boolean` and provides combinators `and`, `or`, and `negate`. `Function<String,Boolean>` can express the same computation, yet it does not communicate that it is a predicate and can incur `Boolean` boxing.

For a task with no result, use `Consumer<T>` or `Runnable` instead of forcing the action into `Function<T,Void>` and returning `null`. Using `Void` generally makes signatures harder to read and yields a meaningless return value.

### 3.2. Distinguishing `Supplier`, `Runnable`, and `Callable`

All three accept zero-parameter lambdas yet carry different contracts:

```java
Supplier<Integer> counter = () -> 10; // Returns a result; no checked exceptions declared.
Runnable log = () -> System.out.println("Start"); // void.
Callable<Integer> task = () -> 10; // Returns a result; call() throws Exception.
```

Do not substitute `Callable` for `Supplier` just because the body performs I/O if the existing API only accepts `Supplier`. The target type is dictated by the API. When designing a new API, pick `Callable` if the context is a task and `throws Exception` truly fits; if a specific checked exception is needed, a custom interface may be more precise.

### 3.3. `Comparator` is already a functional interface

You do not need to declare a `CompareItems` interface just to pass a sorting rule:

```java
Comparator<String> order =
        Comparator.comparingInt(String::length)
                  .thenComparing(Comparator.naturalOrder());
```

`Comparator` provides rich helpers such as `comparing`, `thenComparing`, `reversed`, `nullsFirst`, and `nullsLast`. Even though it has other methods, the SAM contract used for lambdas is `compare`. Inherited methods or declarations matching `Object` methods do not take away its functional nature.

## 4. Primitive-specialized interfaces: avoiding unnecessary boxing

`Function<Integer,Integer>` works in many situations. However, when iterating heavily over primitive data, auto-boxing/unboxing can introduce unnecessary overhead. The JDK provides specialized interfaces:

| Need | Type to consider | SAM |
| --- | --- | --- |
| `int -> int` | `IntUnaryOperator` | `int applyAsInt(int)` |
| `int,int -> int` | `IntBinaryOperator` | `int applyAsInt(int,int)` |
| `int -> boolean` | `IntPredicate` | `boolean test(int)` |
| `int -> void` | `IntConsumer` | `void accept(int)` |
| `() -> int` | `IntSupplier` | `int getAsInt()` |
| `T -> int` | `ToIntFunction<T>` | `int applyAsInt(T)` |
| `int -> R` | `IntFunction<R>` | `R apply(int)` |
| `T,int -> void` | `ObjIntConsumer<T>` | `void accept(T,int)` |

The JDK also includes corresponding families for `long` and `double`; choose based on the actual signature rather than assuming every type combination has a built-in interface.

```java
IntUnaryOperator doubleValue = n -> n * 2;
ToIntFunction<String> textLength = String::length;
IntPredicate positive = n -> n > 0;
```

Primitive-specialized interfaces have been available since Java 8. **Do not claim by default that they are always faster in every application**: for ordinary code, prioritize API clarity first, and measure performance gains when needed.

## 5. When should you prefer standard interfaces?

### 5.1. Data transformation, filtering, and processing with universal semantics

The Stream API is a classic example. `map` accepts `Function`, `filter` accepts `Predicate`, and `forEach` accepts `Consumer`. Using standard types enables direct interoperability with the JDK ecosystem:

```java
UnaryOperator<String> normalize =
        s -> s.trim().toLowerCase(Locale.ROOT);
Predicate<String> nonEmpty = s -> !s.isEmpty();

List<String> cleaned = source.stream()
        .map(normalize)
        .filter(nonEmpty)
        .collect(Collectors.toList());
```

The snippet above assumes `source` has type `List<String>` and that `Locale`, `List`, and `Collectors` are imported. It is an illustrative snippet, not a standalone file.

There is no need for a custom `MyMapper` or `MyFilter` with the exact same signature, forcing you to write adapters just to pass them into `map` and `filter`. If a custom type adds no real contract information, it only adds boilerplate.

### 5.2. Wanting built-in composition methods

Many standard interfaces provide very handy `default`/`static` methods:

```java
Function<String, String> trim = String::trim;
Function<String, Integer> length = String::length;

Function<String, Integer> normalizedLength =
        trim.andThen(length); // trim first, length second.

Predicate<String> hasText = s -> !s.trim().isEmpty();
Predicate<String> shortEnough = s -> s.length() <= 20;
Predicate<String> acceptable = hasText.and(shortEnough);
```

`Function.andThen` applies the current function first and the next function afterward; `compose` runs the passed-in function first. `Predicate.and`/`or` use short-circuit logic following Java semantics. Naming each step clearly helps avoid ordering mistakes.

`Consumer.andThen` also supports chaining two actions in sequence, though with side-effecting actions remember that an exception in the first step may prevent the second step from running.

### 5.3. When the callback is purely an internal technical policy

If a method only needs a callback to choose a calculation or condition within an internal pipeline, a standard signature usually suffices:

```java
static <T> List<T> retain(List<T> input, Predicate<T> criterion) {
    return input.stream()
            .filter(criterion)
            .collect(Collectors.toList());
}
```

`retain` is an illustrative declaration requiring `java.util.List`, `java.util.function.Predicate`, and `java.util.stream.Collectors`. The method describes a general filtering operation; the name `Predicate` is already clear enough.

**Litmus test:** if users look at `Function<T,R>`, `Predicate<T>`, or `Consumer<T>` and immediately understand the callback's exact role without extra rules, there is no strong reason to invent a new interface.

## 6. When should you define a custom functional interface?

### 6.1. Needing a domain name and specific meaningful behavior

Suppose a shipping-fee calculation API takes weight and an express-delivery flag:

```java
BiFunction<Integer, Boolean, Integer> calculator =
        (weightKg, express) ->
                10 + weightKg * 2 + (express ? 15 : 0);
```

This code runs, yet the signature `BiFunction<Integer,Boolean,Integer>` does not tell you **the fee unit**, the meaning of the two arguments, or the policy being applied. A dedicated interface communicates the contract much better:

```java
@FunctionalInterface
interface ShippingFeePolicy {
    // Result is in the application's integer fee units.
    int calculateFee(int weightKg, boolean express);

    default String policyName() {
        return "standard";
    }
}
```

Usage:

```java
ShippingFeePolicy feePolicy =
        (weightKg, express) ->
                10 + weightKg * 2 + (express ? 15 : 0);

int fee = feePolicy.calculateFee(3, true); // 31
```

The names `ShippingFeePolicy` and `calculateFee` make the API much more expressive. The signature uses `int` and `boolean` directly, avoiding `Integer`/`Boolean` boxing. The `default` method does not affect its functional status.

This formula is a simplified model for learning callback design, not a real-world pricing rule. Real monetary systems normally require explicit money/currency types, rounding rules, and input validation.

### 6.2. Needing a specific checked exception in the contract

Common interfaces like `Function`, `Consumer`, `Supplier`, and `Predicate` **do not declare checked exceptions** on their SAMs. If a callback is permitted to propagate `IOException` to its caller, consider a custom contract when you control the API:

```java
@FunctionalInterface
interface FileContentReader {
    String read(Path path) throws IOException;
}
```

Then:

```java
FileContentReader reader =
        path -> new String(
                Files.readAllBytes(path),
                StandardCharsets.UTF_8);
```

These two snippets are illustrative and require importing `Path`, `Files`, `IOException`, and `StandardCharsets`. `Files.readAllBytes` remains a supported API. Read failures can throw `IOException` under the `read` contract, making the caller responsible for catching or declaring it appropriately.

Conversely, the following declaration **does not compile** unless the checked exception is caught inside the lambda:

```java
// INVALID: Function.apply does not declare IOException.
// Function<Path, String> reader = path ->
//         new String(Files.readAllBytes(path),
//                 StandardCharsets.UTF_8);
```

You cannot fix this by adding `throws IOException` to the method that **creates** the `Function`: checked-exception validation depends on the **target SAM**. If constrained by an API that requires `Function`, handle the error inside the body or convert it into an appropriate unchecked exception such as `UncheckedIOException` while preserving the `cause`.

### 6.3. Business contracts with custom rules requiring clear naming so callers are not misled

Reasonable examples:

- `AccessPolicy` with `boolean mayAccess(User user, Resource resource)`, when access control is a core domain concept.
- `RetryDecision` with `boolean shouldRetry(Failure failure, int attempt)`, when an explicit policy contract is needed.
- `ValidationRule` with `ValidationResult validate(Command command)` if the result needs rich error details rather than just `boolean`.
- `FileContentReader` with `throws IOException`, when callers must explicitly see I/O errors as part of the contract.

Types like `User`, `Resource`, `Failure`, `Command`, and `ValidationResult` here are **hypothetical application types**, not built-in classes in the Java SDK. They illustrate API naming; they do not form a standalone Java program.

If an API truly requires an **object with multiple mandatory methods**, use a regular interface instead of cramming unrelated responsibilities into one SAM.

### 6.4. Keeping public APIs stable and self-explanatory

For a public callback in a library or internal framework, a dedicated interface lets you attach Javadoc specifying argument semantics, result units, null policies, pre/postconditions, error rules, and readable method names.

For instance, `FeePolicy.calculateFee(Shipment)` can be richer in meaning than `Function<Shipment, BigDecimal>.apply`. Still, **creating a custom interface does not automatically enforce all business rules**: you must still validate inputs, write documentation, pick proper data types, and implement policies consistently.

## 7. When should you NOT create a custom interface?

Avoid creating one in the following cases unless there is an extra requirement:

- A `MyFunction<T,R>` that merely declares `R apply(T input)` identical to `Function<T,R>` with no additional contract.
- A `MyPredicate<T>` used solely with `Stream.filter`, forcing you to write adapters like `rule::test` without adding meaning.
- A dedicated interface for every one-off lambda inside an internal method.
- An interface with too many type parameters or a vague `apply` method where a domain name would be clearer.
- Writing a custom `TriFunction` just because there are three arguments, when those arguments actually describe one meaningful composite input object.

**There is no universal `TriFunction` in `java.util.function`.** If logic genuinely needs three independent arguments, a custom interface can make sense; if those parameters collectively describe a single business request, consider encapsulating them into a `Request` type and using `Function<Request,Result>` or a domain-named interface. Do not pack everything into `Object[]` to avoid declaring types: that destroys type checking and causes runtime errors.

## 8. Complete Java program: combining standard and domain types

The example below uses **Java 8-compatible syntax/APIs**, compiles on JDK 17+, and is compatible with Java 8 source level. It demonstrates when to pick `UnaryOperator`, `Predicate`, `Function`, `Supplier`, `BiPredicate`, `IntUnaryOperator`, and `Consumer`, and when the domain interface `ShippingFeePolicy` adds value.

Create the file **`FunctionalInterfaceChoiceDemo.java`**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.function.BiPredicate;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;
import java.util.function.Predicate;
import java.util.function.Supplier;
import java.util.function.UnaryOperator;
import java.util.stream.Collectors;

public class FunctionalInterfaceChoiceDemo {

    @FunctionalInterface
    interface ShippingFeePolicy {
        int calculateFee(int weightKg, boolean express);

        default String policyName() {
            return "standard";
        }
    }

    public static void main(String[] args) {
        List<String> raw =
                Arrays.asList("  Java ", " ", " Lambda ");

        UnaryOperator<String> normalize =
                text -> text.trim().toLowerCase(Locale.ROOT);
        Predicate<String> nonEmpty = text -> !text.isEmpty();

        List<String> words = raw.stream()
                .map(normalize)
                .filter(nonEmpty)
                .collect(Collectors.toList());

        System.out.println("Danh sách: " + words);

        Function<String, Integer> length = String::length;
        Function<String, Integer> normalizedLength =
                normalize.andThen(length);
        System.out.println("Độ dài: "
                + normalizedLength.apply("  Java  "));

        Supplier<String> fallback = () -> "không có";
        String missing = words.stream()
                .filter(text -> text.startsWith("z"))
                .findFirst()
                .orElseGet(fallback);
        System.out.println("Dự phòng: " + missing);

        BiPredicate<String, Integer> minLength =
                (text, minimum) -> text.length() >= minimum;
        System.out.println("Tối thiểu 5: "
                + minLength.test("lambda", 5));

        ShippingFeePolicy policy =
                (weightKg, express) ->
                        10 + weightKg * 2 + (express ? 15 : 0);
        int fee = policy.calculateFee(3, true);
        System.out.println("Cước: " + fee);
        System.out.println("Chính sách: " + policy.policyName());

        IntUnaryOperator doubleFee = amount -> amount * 2;
        System.out.println("Cước gấp đôi: "
                + doubleFee.applyAsInt(fee));

        Consumer<String> audit =
                message -> System.out.println("Audit: " + message);
        audit.accept("đã tính cước");
    }
}
```

Compile and run:

```bash
javac FunctionalInterfaceChoiceDemo.java
java FunctionalInterfaceChoiceDemo
```

**Exact expected stdout:**

```text
Danh sách: [java, lambda]
Độ dài: 4
Dự phòng: không có
Tối thiểu 5: true
Cước: 31
Chính sách: standard
Cước gấp đôi: 62
Audit: đã tính cước
```

**Output explanation:**

1. `UnaryOperator<String>` transforms a string into a string, while `Predicate<String>` drops empty strings after `trim`; the result is `[java, lambda]`.
2. `normalize.andThen(length)` applies normalization before computing length; `"  Java  "` becomes `"java"`, whose length is 4.
3. No string starts with `"z"`, so `Optional.orElseGet` invokes the `Supplier` to obtain `"không có"`. The fallback value is only produced when the `Optional` is empty.
4. `BiPredicate` checks `"lambda".length() >= 5`, yielding `true`.
5. `ShippingFeePolicy` models fee calculation by weight and express delivery. For 3 kg with express: `10 + 3 * 2 + 15 = 31`; the `default policyName()` method returns `standard`.
6. `IntUnaryOperator` doubles the `int` value from 31 to 62.
7. `Consumer` performs the action of printing a message, returning nothing. In real systems, side effects should be controlled so they remain testable and observable.

Only **one** custom interface is defined, dedicated to the contract carrying business semantics. Other general operations are expressed directly using JDK functional interfaces.

## 9. An API design example: standard type or domain contract?

Suppose a system needs to check whether an order qualifies for a promotion. If you are simply filtering a list by a straightforward condition, `Predicate<Order>` fits well:

```java
// Order is an application type; this snippet is illustrative only.
Predicate<Order> eligible =
        order -> order.totalAmount() >= 100;
```

Assume `totalAmount()` is an application-defined method returning a number in a defined unit. In real monetary systems, use a numeric/money type with appropriate precision.

If this condition becomes a **business policy** shared across modules—needing rejection reasons, customer context, policy versioning, or a dedicated test contract—a named interface such as `PromotionEligibilityPolicy` may be better. For example:

```java
@FunctionalInterface
interface PromotionEligibilityPolicy {
    boolean isEligible(Order order, Customer customer);
}
```

`Order` and `Customer` in this example are application classes that must be defined separately. When an API simply needs a pair of inputs returning a boolean with no extra semantics, `BiPredicate<Order,Customer>` remains a valid choice. **A domain name only helps when it captures a contract worth protecting**, not because custom interfaces are inherently superior.

You can also choose a middle ground: keep internal operations as standard `Predicate`/`Function` types and introduce a custom interface only at API boundaries where domain naming/contracts add value.

## 10. Trade-offs when publishing an API

### 10.1. Compatibility with library APIs

`java.util.function.Function`, `Predicate`, and `Consumer` are accepted directly by many standard APIs; a custom interface is generally not interchangeable automatically even if its SAM has the same signature:

```java
@FunctionalInterface
interface TextTransform {
    String change(String input);
}

TextTransform transform = String::trim;

// Function<String, String> function = transform; // INVALID: different types.
Function<String, String> adapted = transform::change; // Valid.
```

Two interfaces may accept equivalent lambdas yet **are not automatically subtypes of one another**. The method reference adapter `transform::change` converts the behavior to the right target type; that is a small but real design cost.

Do not create a custom interface only to adapt it back and forth at every Stream call when that interface adds no extra information.

### 10.2. Generics and type inference

Standard interfaces use generics to support multiple types:

```java
Function<String, Integer> countCharacters = String::length;
Predicate<Integer> positive = n -> n > 0;
```

Overly broad declarations such as `Function<Object,Object>` throw away useful type information. Conversely, an overly narrow domain interface for a common technical operation can hinder reuse.

Lambdas normally require an explicit target-type context:

```java
Function<String, Integer> f = String::length;

// INVALID: Cannot infer target functional interface from a lambda alone.
// var f2 = text -> text.length();
```

The `var` line illustrates an error: `var` for local variables was introduced in Java 10, yet initializing it **with a bare lambda lacking a target type** remains invalid. Java 11+ has `(var x) -> ...` inside a **lambda parameter list**, which is a different concept from `var local = lambda`.

### 10.3. Overloading with functional interfaces

When two overloads accept different functional interfaces and a lambda is compatible with both, the call can become ambiguous. Avoid exposing public APIs with multiple overloads distinguished only by similar callbacks.

Illustrative snippet (not a standalone program):

```java
static void process(Predicate<String> p) { }
static void process(Function<String, Boolean> f) { }

// The following call may fail overload resolution:
// process(s -> s.isEmpty());
```

You can give the two methods distinct behavior-driven names, or declare a lambda variable with a concrete type beforehand:

```java
Predicate<String> empty = String::isEmpty;
process(empty);
```

Using an intermediate variable makes the target API clear to both the compiler and readers. You also cannot overload two methods differing only by generic type arguments that share the same erasure, such as `Function<String,String>` and `Function<Integer,Integer>`: those two signatures collide due to type erasure.

### 10.4. Nulls, thread safety, and side effects

A functional interface does not automatically guarantee that a callback is **pure**, **thread-safe**, **non-null**, or **idempotent**. Even `Function`/`Predicate` can capture and mutate external state; `Consumer` typically expresses side effects yet offers no built-in synchronization.

When using callbacks in parallel or asynchronous processing, document the contract clearly and inspect shared state. Captured local variables must be `final` or *effectively final*, yet that does not make the state of a captured object immutable.

Using a domain interface can help **document** constraints in names and Javadoc, though it does not replace testing, runtime validation, or immutable data design where needed.

## 11. Selection checklist before designing a callback

| Question | If the answer is… | Option to consider |
| --- | --- | --- |
| Only produce a value on demand? | No inputs, produces a result | `Supplier<T>` |
| Filtering/testing a condition? | `T -> boolean` | `Predicate<T>` |
| Transforming data? | `T -> R` | `Function<T,R>` |
| Same-type transformation? | `T -> T` | `UnaryOperator<T>` |
| Recording an event/performing an action? | `T -> void` | `Consumer<T>` |
| Operating on primitives on a hot path? | `int`/`long`/`double` | Matching primitive-specialized family |
| Sorting? | Two same-type values need an ordering rule | `Comparator<T>` |
| Running a result-returning task with an API taking `Callable`? | `() -> V`, may raise checked exceptions | `Callable<V>` |
| Need a clear domain policy name? | Public API with specific business rules | Domain-named functional interface |
| Need exact checked exceptions? | Standard SAM does not declare the desired `throws` | Custom interface with suitable `throws` |
| Need multiple mandatory abstract behaviors? | No longer one SAM | Regular interface/class |
| Multiple interdependent parameters? | Inputs form a cohesive business request | Consider a named input object |

### Mistakes to avoid

1. **Creating a custom interface with no contract value:** merely duplicating `Function.apply` or `Predicate.test` makes APIs harder to integrate.
2. **Using standard types against their intended semantics:** turning a `void` action into `Function<T,Void>` or a condition into `Function<T,Boolean>` without reason.
3. **Assuming SAMs with identical signatures are automatically compatible:** two independent interfaces do not convert to each other implicitly.
4. **Using `Callable` to dodge `Function`'s lack of `throws`:** if an API requires `Function`, you must satisfy that interface.
5. **Wrapping a checked exception and discarding the cause:** when an adapter is needed, preserve `cause` and document which unchecked exception may be thrown.
6. **Forcing boxed generics where primitives are the clear contract:** consider primitive-specialized interfaces when appropriate.
7. **Adding multiple abstract methods to a `@FunctionalInterface`:** triggers a compile error and leaves lambdas without a valid target SAM.
8. **Defining overly vague contracts:** a method named `apply` in a public domain API can be far less clear than `calculateFee` or `isEligible`.
9. **Prematurely micro-optimizing based on assumptions:** if boxing impact has not been measured, prioritize clean, maintainable design first.
10. **Designing callbacks without specifying nulls, errors, and side effects:** both standard and custom interfaces need explicit usage contracts.

## 12. Practical conclusion

Choose a **standard interface** when the behavior has a general-purpose signature and acts as a transformation, predicate, value supplier, or action. This leverages `java.util.function`, Streams, and built-in combinators.

Create a **custom functional interface** when doing so clarifies a domain boundary: a meaningful method name, concrete primitive types, `throws` failure rules, parameter constraints, or a contract that must remain stable for callers. Only introduce a new interface when it genuinely adds clarity or expressive power.

Either way, lambdas are checked against the **target type's SAM**: parameter types, return type, checked exceptions, and compatibility must all hold. This knowledge continues to apply in modern Java and does not rely on obsolete libraries.

### Standard reference documentation

- Java SE API: `java.util.function` — https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/package-summary.html
- Java SE API: `Comparator` — https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html
- Java SE API: `Callable` — https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html
- Java Language Specification: Lambda Expressions (`15.27`) — https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27
