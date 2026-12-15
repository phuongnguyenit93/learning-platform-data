# Behavior Parameterization (Java 8 Lambda)

## 1. Core Idea

A method typically takes **data**: a number, a string, a list, or an object. However, many problems share the same processing flow and differ only in their **processing rules**. For example, iterating over the same list of products while filtering by price in one case and by name in another; or sorting the same list of names by length in one case and alphabetically in another.

**Behavior parameterization** means designing a method to accept an object representing the behavior chosen by the caller. The method keeps the general processing flow, while the caller supplies the context-specific logic.

~~~text
General method: select(products, condition)
                                  |
                                  +-- price >= 80
                                  +-- price < 80
                                  +-- name.length() > 2
~~~

Since Java 8, lambda expressions and method references allow concise representation of behavior. These APIs remain part of modern Java.

An important distinction: **passing a lambda does not automatically execute the lambda**. The method receiving the callback must invoke it; the receiving method decides when, how many times, and on which thread to invoke it. A lambda itself does not create a thread or make code run asynchronously.

## 2. Why Do Functional Interfaces Make This Possible?

Java uses a **functional interface** as the target type of a lambda. It is an interface with exactly one abstract method to implement (Single Abstract Method — SAM). The interface may still have `default` methods, `static` methods, or redeclarations of `Object` methods. The `@FunctionalInterface` annotation lets the compiler check the SAM constraint and should be used on custom-defined interfaces.

~~~java
@FunctionalInterface
interface PriceRule {
    int apply(int originalPrice);
}
~~~

A method that accepts a rule:

~~~java
static int calculate(int originalPrice, PriceRule rule) {
    return rule.apply(originalPrice);
}
~~~

Illustrative calls:

~~~java
int discounted = calculate(200, p -> p - p / 10); // 180
int withFee = calculate(200, p -> p + 30);        // 230
~~~

`calculate` does not need to know in advance about "discount" or "fee". The argument `p -> ...` provides the body of `PriceRule.apply(int)`; `rule.apply(originalPrice)` is where the behavior is actually executed.

Lambdas undergo **target typing**: the parameter types, return type, and exceptions must be compatible with the SAM signature at the usage site. Therefore, `PriceRule rule = p -> p * 2;` is valid, whereas `var rule = p -> p * 2;` is invalid due to the lack of a target type. Java does not declare lambda parameters with an independent "function type"; the functional interface itself is the type contract of the behavior.

Commonly written forms:

~~~java
p -> p * 2
(p) -> { return p * 2; }
() -> System.out.println("Hello")
(a, b) -> Integer.compare(a, b)
~~~

These are **illustrative expressions depending on a target type**, not standalone declarations that can be placed directly inside a class. An expression body yields a return value matching the SAM; a block body requires `return` if the SAM expects a value.

## 3. Runnable Example: Passing Filter Conditions and Transformation Rules

Instead of writing separate `selectExpensive`, `selectCheap`, and `selectLongName` methods, write one `select` method that takes a `Predicate<T>` to test whether an element meets a condition. And a `transform` method that takes a `Function<T,R>` to decide how to convert each element.

Create the file **BehaviorParameterDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;
import java.util.function.Predicate;

public class BehaviorParameterDemo {
    static final class Product {
        private final String name;
        private final int price;

        Product(String name, int price) {
            this.name = name;
            this.price = price;
        }

        String getName() {
            return name;
        }

        int getPrice() {
            return price;
        }
    }

    static <T> List<T> select(
            List<T> items, Predicate<? super T> condition) {
        Objects.requireNonNull(items);
        Objects.requireNonNull(condition);

        List<T> result = new ArrayList<>();
        for (T item : items) {
            if (condition.test(item)) {
                result.add(item);
            }
        }
        return result;
    }

    static <T, R> List<R> transform(
            List<T> items, Function<? super T, ? extends R> mapper) {
        Objects.requireNonNull(items);
        Objects.requireNonNull(mapper);

        List<R> result = new ArrayList<>();
        for (T item : items) {
            result.add(mapper.apply(item));
        }
        return result;
    }

    public static void main(String[] args) {
        List<Product> products = Arrays.asList(
                new Product("Sach", 120),
                new Product("But", 30),
                new Product("Vo", 80)
        );

        List<Product> expensive =
                select(products, p -> p.getPrice() >= 80);
        List<Product> cheap =
                select(products, p -> p.getPrice() < 80);

        System.out.println(transform(expensive, Product::getName));
        System.out.println(transform(cheap, Product::getName));
    }
}
~~~

Run with JDK 17+ (the code only uses features available since Java 8):

~~~bash
javac BehaviorParameterDemo.java
java BehaviorParameterDemo
~~~

Output:

~~~text
[Sach, Vo]
[But]
~~~

Explanation:

1. `select` is only responsible for iterating, testing, and collecting results; it contains no hardcoded price condition.
2. `condition.test(item)` invokes the behavior passed by the caller at that call site; `p -> p.getPrice() >= 80` and `p -> p.getPrice() < 80` are two different behaviors.
3. `transform` invokes `mapper.apply(item)`; `Product::getName` is a method reference equivalent to `p -> p.getName()` in this context.
4. Generics `<T, R>` allow both methods to work across many data types. `? super T` allows a function accepting a supertype of T; `? extends R` allows results of a subtype of R. When starting out, you can begin with `Predicate<T>` and `Function<T,R>` and add wildcards when designing reusable APIs.

The example intentionally uses a loop to show exactly where the callback executes. In real-world programs, many filtering/transformation problems can use the built-in Stream API.

## 4. Functional Interfaces Still Frequently Used Today

| Type | SAM Method | Behavioral Meaning |
| --- | --- | --- |
| `Predicate<T>` | `boolean test(T value)` | Evaluates a condition; suitable for filtering |
| `Function<T,R>` | `R apply(T value)` | Transforms from T to R |
| `Consumer<T>` | `void accept(T value)` | Processes a value, returns no result |
| `Supplier<T>` | `T get()` | Supplies or creates a value when called |
| `UnaryOperator<T>` | `T apply(T value)` | Transforms a value while keeping the same type |
| `BiFunction<T,U,R>` | `R apply(T left, U right)` | Combines two arguments into one result |
| `Comparator<T>` | `int compare(T a, T b)` | Defines sorting order |
| `Runnable` | `void run()` | A task that returns no result |
| `Callable<V>` | `V call()` | A task that returns a result and allows checked exceptions |

For primitive data, specialized variants exist such as `IntPredicate`, `IntUnaryOperator`, `LongConsumer`, and `ToIntFunction<T>`. They help avoid unnecessary boxing/unboxing when working with many primitive values. There is no need to create a new functional interface if a standard interface already expresses the exact contract.

### 4.1. Sorting: Passing Rules via `Comparator`

Create the file **SortBehaviorDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public class SortBehaviorDemo {
    public static void main(String[] args) {
        List<String> names =
                new ArrayList<>(Arrays.asList("Lan", "An", "Binh", "Hoa"));

        Comparator<String> byLengthThenAlphabet =
                Comparator.comparingInt(String::length)
                          .thenComparing(Comparator.naturalOrder());

        names.sort(byLengthThenAlphabet);
        System.out.println(names);
    }
}
~~~

~~~bash
javac SortBehaviorDemo.java
java SortBehaviorDemo
~~~

~~~text
[An, Hoa, Lan, Binh]
~~~

`List.sort` performs the sorting operation; `Comparator` is the behavior that determines the order. `String::length` provides the primary key, and `thenComparing` breaks ties in length lexicographically. Swapping the comparator changes the rule without modifying the sorting algorithm.

### 4.2. Stream: Passing Multiple Behaviors into the Same Pipeline

Based on the `products` variable and `Product` class in section 3, this **illustrative snippet placed in `main`** produces the equivalent filtered and mapped names:

~~~java
List<String> names = products.stream()
        .filter(p -> p.getPrice() >= 80)
        .map(Product::getName)
        .collect(java.util.stream.Collectors.toList());

System.out.println(names); // [Sach, Vo]
~~~

`filter` takes a `Predicate<Product>`, `map` takes a `Function<Product,String>`, and `collect` consumes the stream and returns the result. Streams have **lazy evaluation** for intermediate operations: behaviors are stored in the pipeline and executed when a terminal operation such as `collect` runs. Do not assume that all APIs taking lambdas are lazy; that depends on the contract of the receiving method.

With Streams, prefer lambdas that do not produce external side effects, do not mutate the source collection, and do not rely on the order of side effects, especially when parallel processing is involved.

### 4.3. Passing Tasks for Later Execution

~~~java
Runnable task = () -> System.out.println("Xu ly don hang");
// Creates the behavior object: nothing printed yet.
task.run(); // Prints: Xu ly don hang
~~~

A `Runnable` can also be submitted to an executor; the executor determines the execution mechanism. Passing a lambda does not automatically create a thread, guarantee single execution, or guarantee immediate execution. The task-management API must define these guarantees.

## 5. Choosing How to Represent Behavior

- **Lambda** is suitable when the behavior is short and clearly expressed at the call site: `p -> p.getPrice() >= 80`.
- **Method reference** is suitable when simply calling an existing method: `Product::getName`, `System.out::println`, `String::length`.
- **A class implementing the interface** is suitable when the behavior needs a dedicated name, multiple fields of state, configuration, or systematic reuse. Functional interfaces can still be implemented by a named class or anonymous class; using a lambda is not mandatory.
- **A regular method** is suitable for fixed rules that callers do not need to vary. There is no need to turn every method into one that accepts a callback.

A callback should represent **a single responsibility expressible as a SAM**. If a workflow requires multiple related methods or a complex contract, a regular multi-method interface or a named strategy object may be needed instead of forcing everything into a long lambda.

## 6. Designing Methods That Accept Behavior with Clear Contracts

When creating an API, determine in order:

1. **The fixed part**: does the method iterate, sort, loop, retry, or manage resources?
2. **The variable part**: a condition (`Predicate`), transformation (`Function`), action (`Consumer`), value provider (`Supplier`), or a custom contract?
3. **Invocation timing**: is the callback invoked immediately, deferred, called once, or called multiple times?
4. **Execution context**: can it run on another thread or in parallel? Is ordering deterministic?
5. **Errors**: if the callback throws an exception, does the receiving method propagate, convert, or handle it?
6. **Preconditions**: is a `null` callback allowed? If not, validate with `Objects.requireNonNull` and fail fast.

For example, a `retry(operation)` API may invoke `operation` multiple times; callers must know this to avoid resending payments or causing duplicate side effects. A `processAsync(callback)` API must clearly state that the callback may run on another thread. A method name and SAM signature alone are not enough to infer invocation count or execution thread.

## 7. Variable Capture, Scope, and Side Effects

A lambda can use outer local variables, but captured local variables must be `final` or **effectively final** (assigned once and never reassigned):

~~~java
int threshold = 80;
java.util.function.IntPredicate expensive =
        price -> price >= threshold;

System.out.println(expensive.test(100)); // true
~~~

The following snippet **will not compile**:

~~~java
int threshold = 80;
java.util.function.IntPredicate rule = p -> p >= threshold;
threshold = 100; // No longer effectively final
~~~

The effectively final condition applies to the **local variable**, and does not make the object it points to immutable. A lambda can modify the contents of a captured collection or mutate an object's fields. If the callback is used across multiple threads, synchronization and shared state must be considered; effectively final does not guarantee thread safety.

Points to remember:

- Inside a lambda, `this` refers to the enclosing object; a lambda does not create its own `this` like an anonymous inner class does.
- `return` inside a block lambda body only exits the lambda, not the enclosing method.
- Side effects may be appropriate in a `Consumer`, but their impact and execution order must be clear; avoid side effects in `Stream.map` or `Stream.filter` steps.
- If a callback captures a large object or short-lived resource and is retained for a long time, consider the lifetime of those references.

## 8. Common Limitations and Pitfalls

### 8.1. Distinguishing Passing a Value from Passing Behavior

Suppose there is an API `execute(Runnable action)`. Calling `execute(doWork())` will **execute `doWork()` first** and pass its result; it will also fail to compile if `doWork` returns `void`. When you want to defer execution, use `execute(() -> doWork())` or an appropriate method reference. Be clear about where `action.run()` is actually invoked.

### 8.2. Choosing the Right SAM

`Predicate.test` returns `boolean`; `Function.apply` returns a value; `Consumer.accept` returns nothing; `Supplier.get` takes no input. Avoid forcing one kind of behavior into an interface with a different meaning just to make the code compile.

### 8.3. Checked Exceptions

`Function.apply`, `Predicate.test`, and `Consumer.accept` do not declare checked exceptions such as `IOException`. A lambda implementing them must handle checked exceptions itself or use a custom functional interface with a `throws` signature. Do not swallow errors and ignore them; define how exceptions are handled at the callback boundary. `Callable.call` has `throws Exception` and fits tasks that return a result, not a universal replacement for all APIs.

### 8.4. Target Types and Ambiguous Overloads

A lambda cannot be assigned directly to `Object` or declared with `var` without a target type. When a method name is overloaded with two functional interfaces having similar signatures, a call with a lambda may be ambiguous. Prefer clear method names or intentionally declare/cast the target type.

### 8.5. Side Behavior and Performance

A callback may be invoked many times, so avoid heavy operations or unintended I/O inside a predicate that runs on every element. With `Function<Integer,Integer>` in a large loop, boxing may occur; consider `IntUnaryOperator` when appropriate and measure performance before optimizing. Do not assume every lambda is "faster" than a regular object; the compiler and JVM decide the actual implementation and optimizations.

## 9. Practice Exercises

**Exercise 1 — Change the rule, keep the algorithm:** use `select` from section 3 to choose products whose name is longer than two characters; print the names of the results. With the sample data, the result is `[Sach, But]`. Show that the `select` method itself remains unchanged.

**Exercise 2 — Change the transformation:** use `transform(products, Product::getPrice)` to get the prices of all products. The result is a `List<Integer>` containing `[120, 30, 80]`. Explain why the getter returns `int` while the generic list holds `Integer` (boxing).

**Exercise 3 — Receiver controls invocation count:** write `repeat(int times, Runnable action)` that invokes `action.run()` the exact number of times requested. Define how `times < 0` and `action == null` should be handled; test `times = 0`, `1`, `3` with a lambda that prints a line of text.

## 10. Takeaways

**Behavior parameterization** separates variable processing logic from the fixed workflow. Java represents behavior as an object of a functional interface type; lambdas and method references make it concise and readable. More important than syntax is the **callback execution contract**: input/output types, invocation timing and count, side effects, exceptions, variable capture, and threading context. These principles still apply broadly in modern Java, from Collections and Streams to executors and various callback APIs.
