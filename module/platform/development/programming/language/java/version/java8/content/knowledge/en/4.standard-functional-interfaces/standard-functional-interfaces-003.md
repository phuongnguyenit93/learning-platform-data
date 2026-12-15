# Consumer and Void-Returning Operations in Java

`Consumer<T>` is a standard **functional interface** in `java.util.function`, used to express an operation that **accepts a value of type `T` and returns no result to the caller**. Its functional method is `void accept(T value)`. Because it produces no return value, `Consumer` is typically suited for tasks with explicit **side effects**: logging, emitting events, updating a target object, displaying data, or calling an action-oriented API.

A lambda matching `Consumer` expresses **what to do with data**, unlike `Function<T,R>` which expresses **what value to transform data into**. Choosing the right interface makes API design clearer and avoids bugs where computed results are discarded.

The principles here date back to Java 8 and **still apply in modern Java**; examples compile on JDK 17 without relying on deprecated mechanisms.

## 1. The contract of `Consumer<T>`

Key signature:

~~~java
@FunctionalInterface
public interface Consumer<T> {
    void accept(T value);
    default Consumer<T> andThen(Consumer<? super T> after) { /* ... */ }
}
~~~

This is an **abbreviated signature outline** for learning, not code to re-implement or define in place of the standard library. `andThen` has an actual body provided by the JDK. Use it by importing:

~~~java
import java.util.function.Consumer;
~~~

And writing:

~~~java
Consumer<String> print = message -> System.out.println(message);
print.accept("Hello");
~~~

The two lines after `import` are an **illustrative code snippet inside a method**. `message` is inferred as `String` from `Consumer<String>`. Calling `accept("Hello")` performs the action of printing the string. `accept` itself returns `void`: there is no value to assign to a variable, pass to `map`, or use in a subsequent expression.

That **does not mean** `Consumer` "does nothing": its useful outcome can be an external effect, such as a queue receiving an event, a counter incrementing, a file being written, or a list being modified.

### Compared with other functional interfaces

| Interface | Abstract method | Intended use |
| --- | --- | --- |
| `Consumer<T>` | `void accept(T t)` | Takes 1 argument, performs an action, returns no result |
| `BiConsumer<T,U>` | `void accept(T t, U u)` | Takes 2 arguments, performs an action |
| `Function<T,R>` | `R apply(T t)` | Transforms T into R and keeps the result |
| `UnaryOperator<T>` | `T apply(T t)` | Transforms T into the same type T |
| `Predicate<T>` | `boolean test(T t)` | Tests a condition |
| `Supplier<T>` | `T get()` | Creates or supplies a value, takes no arguments |
| `Runnable` | `void run()` | Action taking no arguments and returning no result |

`Runnable` also returns `void`, but accepts no input data. When an API needs to pass an object to a callback, `Consumer<T>` is more suitable. When you only need to signal "run this action" with no arguments, `Runnable` is the common choice.

## 2. Three ways to create a Consumer

### 2.1. Expression lambda

~~~java
Consumer<String> print = value -> System.out.println(value);
Consumer<String> normalizeAndLog =
        value -> System.out.println(value.trim());
~~~

The second form calls `trim()` and then prints the trimmed value. **Merely calling `value -> value.trim()` as a Consumer is not equivalent**: `trim()` creates a new string whose result is discarded, because `accept` returns `void`.

### 2.2. Block lambda

~~~java
Consumer<String> printNonBlank = value -> {
    if (value == null || value.isBlank()) {
        return;
    }
    System.out.println(value.trim());
};
~~~

This illustrative snippet uses `String.isBlank()` (Java 11+), suitable for JDK 17+ projects. `return;` exits only the **current lambda invocation**. It does not exit the enclosing method and returns no data. When `accept` receives null or a blank value per the check rule, the callback finishes without printing.

With a block body assigned to `Consumer`, you can let the block finish naturally or write `return;`. **You cannot write `return expression;`** because the target type returns `void`:

~~~java
// WRONG – intentionally non-compiling example:
Consumer<String> wrong = text -> {
    return text.trim();
};
~~~

If you need the normalized string, use `Function<String,String>` and `return text.trim();` in a block, or `text -> text.trim()` as an expression.

### 2.3. Method reference

~~~java
Consumer<String> print = System.out::println;
Consumer<String> addToList = names::add;
~~~

`names::add` assumes `names` has been declared as a `List<String>`. This is an **illustrative snippet**, not a standalone program.

Notable point: `List.add(E)` **returns `boolean`**, yet the method reference still works with `Consumer<String>` because an invocation targeting `void` is allowed to discard the return value. If you need to know whether the operation modified the list, do not discard the `boolean`: choose a functional interface with a return value, such as `Function<String,Boolean> added = names::add;`, while also considering the implications of mutating state.

## 3. Why can a value-returning method still fit inside a Consumer?

For a **lambda expression body**, Java allows a `void` target when the right-hand side of `->` is a **statement expression**, which includes method invocations, assignments, increments/decrements, and object creation. If a statement expression returns a value, that value can be discarded.

~~~java
Consumer<List<String>> clear = values -> values.clear();   // clear returns void
Consumer<List<String>> addOne = values -> values.add("X"); // add returns boolean, discarded
Consumer<Integer> computeAndDiscard = n -> Math.abs(n);    // abs returns int, discarded
~~~

All of these lambdas can be valid. However, `computeAndDiscard` **delivers no computed value to the caller**; without a meaningful side effect, computing and discarding a result is very likely a logic bug.

Not every arbitrary expression can stand in a `void` lambda:

~~~java
// WRONG – addition is not a statement expression:
Consumer<Integer> wrong = n -> n + 1;

// RIGHT if transformation is needed:
Function<Integer, Integer> plusOne = n -> n + 1;

// RIGHT if action is needed:
Consumer<Integer> printPlusOne = n -> System.out.println(n + 1);
~~~

`Function` in the snippet above requires `import java.util.function.Function;`.

When using a **block body**, statements like `values.add("X");` can still discard the result, but `return values.add("X");` is invalid for `Consumer`. These typing rules are part of the **Java Language Specification `15.27.2 and `15.27.3** and continue to apply.

## 4. `andThen`: chaining actions in order

`Consumer<T>` provides a default method:

~~~java
Consumer<T> andThen(Consumer<? super T> after)
~~~

It creates a new Consumer that executes sequentially:

1. `this.accept(value)`.
2. `after.accept(value)`.

**Both actions receive the same input argument**, not the output of the preceding action. Because `Consumer` returns no result, `andThen` here **chains side effects**, unlike `Function.andThen` which feeds the previous function's output as input to the next function.

~~~java
Consumer<String> validate = value -> {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException("missing value");
    }
};

Consumer<String> print = System.out::println;
Consumer<String> validateThenPrint = validate.andThen(print);
validateThenPrint.accept("OK");
~~~

This is an illustrative snippet inside a method, using Java 11+'s `String.isBlank()`. If validation reports an error, the print statement does not run.

### Exceptions and `andThen`

According to the `Consumer` API:

- If the **first** operation throws an exception, the exception is propagated to the caller; the **second** operation does not execute.
- If the second operation throws an exception, the first operation has already executed; the exception is also propagated to the caller.
- Passing `null` as the `after` Consumer to `andThen(null)` throws `NullPointerException` at composition time.
- `andThen` **does not automatically roll back** state changes that occurred before an exception. It does not create a transaction or compensating mechanism.

Ordering example:

~~~java
Consumer<String> first = s -> System.out.println("first: " + s);
Consumer<String> second = s -> System.out.println("second: " + s);
first.andThen(second).accept("A");
~~~

Stdout of the illustrative snippet above:

~~~text
first: A
second: A
~~~

The case where the first throws an error is tested in the complete program later. In real systems, when calling two services or persisting data across steps, you must manage transactions, retries, idempotency, or per-step failures according to business rules; `andThen` merely chains invocations.

## 5. `Consumer` in Collection and Stream

### 5.1. `Iterable.forEach`

`List` implements `Iterable`; since Java 8, `Iterable.forEach(Consumer<? super T>)` invokes the action for each element. On a normal sequential `List`:

~~~java
List<String> names = Arrays.asList("Lan", "An");
Consumer<String> log = System.out::println;
names.forEach(log);
~~~

This is code inside a method, requiring `import java.util.*;` and `import java.util.function.*;`. The action receives each `String` and does not create a new list.

### 5.2. `Stream.forEach` is a terminal operation

~~~java
List<String> names = Arrays.asList("  Lan ", "  An ");
names.stream()
     .map(String::trim)
     .filter(s -> !s.isEmpty())
     .forEach(System.out::println);
~~~

`map` and `filter` prepare the transformation/condition; `forEach` is the **terminal operation** that triggers the pipeline and invokes `Consumer`. With a **sequential** stream from a `List` as shown, the output is normally:

~~~text
Lan
An
~~~

`Stream.forEach` has return type `void`. After it, there is no Stream left to call `map` on. If you want to **obtain transformed results**, use the terminal operation `toList()` (Java 16+) or an appropriate collector instead of `forEach`.

~~~java
List<String> normalized = names.stream()
    .map(String::trim)
    .filter(s -> !s.isEmpty())
    .toList(); // Java 16+: unmodifiable list
~~~

Avoid:

~~~java
// Anti-pattern – illustrative, not recommended:
List<String> result = new ArrayList<>();
names.stream().map(String::trim).forEach(result::add);
~~~

The latter may work in a sequential pipeline, but pushing side effects into an external collection makes code less clear and prone to race conditions if switched to a parallel stream. Use `map(...).toList()` or `collect(Collectors.toCollection(ArrayList::new))` if you need a mutable `ArrayList`.

### 5.3. Ordering and parallel streams

- `Iterable.forEach` follows the iteration order defined by the Iterable type, if that type has a defined order. A `List` normally iterates in order.
- `Stream.forEach` **does not guarantee encounter order** on a parallel stream. Callbacks may run on different threads and observed order may differ from source order.
- `Stream.forEachOrdered` ensures the action is applied in **encounter order if the stream has an encounter order**. It can reduce parallelism benefits and **does not automatically ensure thread safety of state outside the pipeline**.
- Sources like a `HashSet` have no reliable encounter order, so `forEachOrdered` will not "invent" a business order for them.

~~~java
List<Integer> values = Arrays.asList(3, 1, 2);
values.parallelStream()
      .forEachOrdered(System.out::println);
~~~

Output in the `List` encounter order:

~~~text
3
1
2
~~~

The snippet above demonstrates ordered action execution, not that all preceding steps also ran sequentially on the same thread. When side effects require strict ordering or update shared variables, consider a dedicated processing model rather than relying solely on `forEachOrdered`.

### 5.4. Be careful with `peek`

`Stream.peek(Consumer<? super T>)` also accepts a `Consumer` but is an **intermediate operation**, commonly used for debugging observation. Because a stream may optimize or short-circuit, never place mandatory business side effects inside `peek` expecting it to always be called once for every element.

~~~java
long count = names.stream()
    .peek(System.out::println) // Should not be treated as a mandatory business operation
    .count();
~~~

Some pipelines can compute `count` without traversing elements, so do not rely on printing occurring. For logging or guaranteed persistence, design an explicit step outside transformations or use an appropriate terminal operation.

## 6. `BiConsumer<T,U>` and specialized Consumers

When an operation needs **two arguments**, use `BiConsumer<T,U>`:

~~~java
BiConsumer<String, Integer> printScore =
    (name, score) -> System.out.println(name + "=" + score);
printScore.accept("Lan", 90);
~~~

`BiConsumer` has `void accept(T,U)` and `andThen(BiConsumer<? super T, ? super U>)`. It frequently appears in `Map.forEach`:

~~~java
Map<String, Integer> scores = new LinkedHashMap<>();
scores.put("Lan", 90);
scores.put("An", 85);
scores.forEach((name, score) -> System.out.println(name + "=" + score));
~~~

A `BiConsumer<Map<String,Integer>,Order>` can take both a target map and an order to update it. If the goal is to **compute a resulting map from a Stream**, consider `Collectors.toMap`/`groupingBy` or an appropriate collector instead of mutating an external map inside a parallel stream.

Variants for primitives or mixed primitive-object usage are also useful:

| Interface | Data-receiving signature | Example role |
| --- | --- | --- |
| `IntConsumer` | `void accept(int value)` | Accepts `int`, avoids boxing |
| `LongConsumer` | `void accept(long value)` | Processes `long` values |
| `DoubleConsumer` | `void accept(double value)` | Operates on `double` |
| `ObjIntConsumer<T>` | `void accept(T object, int value)` | Accepts an object and an `int` |
| `ObjLongConsumer<T>` | `void accept(T object, long value)` | Accepts an object and a `long` |
| `ObjDoubleConsumer<T>` | `void accept(T object, double value)` | Accepts an object and a `double` |

Example:

~~~java
IntConsumer printDouble = n -> System.out.println(n * 2);
printDouble.accept(7);
~~~

A `Consumer<Integer>` typically incurs boxing/unboxing when working with primitives. Not all code needs micro-optimization: choose `IntConsumer`/`IntStream` when a primitive data path is genuinely appropriate, readable, and meaningful for performance.

Note that `ObjIntConsumer`, `ObjLongConsumer`, and `ObjDoubleConsumer` do not necessarily have the same set of default methods as `Consumer`; check the Javadoc instead of assuming they all have `andThen`.

## 7. Complete, compilable, and runnable example

Scenario: record an audit tag and amount for each order, accumulate total amounts by order ID using a `BiConsumer`, print a message via method reference, handle a primitive using `IntConsumer`, and demonstrate that `andThen` stops when the first action throws an error.

Save the following code as **ConsumerDemo.java**. The program runs on JDK 17+ and mostly uses APIs available since Java 8:

~~~java
import java.util.*;
import java.util.function.*;

public class ConsumerDemo {
    static final class Order {
        final String id;
        final int amount;

        Order(String id, int amount) {
            this.id = id;
            this.amount = amount;
        }
    }

    public static void main(String[] args) {
        List<Order> orders = Arrays.asList(
                new Order("A1", 120),
                new Order("B2", 250)
        );

        List<String> events = new ArrayList<>();
        Consumer<Order> audit = order -> events.add("audit:" + order.id);
        Consumer<Order> metric = order -> events.add("amount:" + order.amount);
        Consumer<Order> record = audit.andThen(metric);
        orders.forEach(record);
        System.out.println(events);

        BiConsumer<Map<String, Integer>, Order> accumulate =
                (map, order) -> map.merge(order.id, order.amount, Integer::sum);
        Map<String, Integer> totals = new LinkedHashMap<>();
        orders.forEach(order -> accumulate.accept(totals, order));
        System.out.println(totals);

        Consumer<String> display = System.out::println;
        display.accept("complete");

        IntConsumer printDouble =
                n -> System.out.println("double=" + (n * 2));
        printDouble.accept(7);

        List<String> trace = new ArrayList<>();
        Consumer<String> first = s -> {
            trace.add("first");
            throw new IllegalStateException("broken");
        };
        Consumer<String> second = s -> trace.add("second");
        try {
            first.andThen(second).accept("x");
        } catch (IllegalStateException expected) {
            System.out.println("trace=" + trace);
        }
    }
}
~~~

Run from the directory containing the file:

~~~bash
javac --release 17 -encoding UTF-8 ConsumerDemo.java
java ConsumerDemo
~~~

Exact stdout (actually compiled and run):

~~~text
[audit:A1, amount:120, audit:B2, amount:250]
{A1=120, B2=250}
complete
double=14
trace=[first]
~~~

### Output analysis

1. `Consumer<Order> audit` and `metric` both call `events.add(...)`. `List.add` returns `boolean`, but `Consumer.accept` returns `void` so the boolean value is discarded. The side effect of adding elements still executes.
2. `audit.andThen(metric)` calls **audit before metric for the same order**; `orders.forEach(record)` iterates the `List` sequentially so the event list order is audit/amount for A1, then audit/amount for B2.
3. `BiConsumer<Map<String,Integer>,Order>` takes two parameters and executes `Map.merge`. `merge` returns a value that is discarded in the `void` callback; the map still gets entries `A1=120` and `B2=250`. `LinkedHashMap` preserves insertion iteration order in this case.
4. `System.out::println` is a method reference satisfying `Consumer<String>`. `IntConsumer` uses `int` to print `14`.
5. `first` records `"first"` and then throws `IllegalStateException`. `andThen` does not run `second`; `catch` prints only `trace=[first]`. The element added by `first` is not rolled back.
6. The mutations to `ArrayList` and `LinkedHashMap` in the example occur **sequentially on a single thread**. Do not copy this approach into `parallelStream()` or concurrent callbacks without a thread-safety strategy.

The program also illustrates the difference between **syntactically valid** and **fit for purpose**: `events.add` is called for its needed side effect; computing `Math.abs(n)` and discarding it inside a Consumer would have little value without another action.

## 8. Null, checked exceptions, and input contracts

### Null input

Generic `Consumer<T>` **does not automatically forbid null**. A Consumer may accept null by contract, or reject it:

~~~java
Consumer<String> rejectNull = value -> {
    Objects.requireNonNull(value, "value");
    System.out.println(value);
};
~~~

This is an illustrative snippet inside a method, requiring `import java.util.Objects;` and `import java.util.function.Consumer;`. Define the null policy at the API: whether "null means no data" or "null is a caller error". Never assume every Consumer is null-safe.

### Checked exceptions

`Consumer.accept` **does not declare `throws` checked exceptions**. Therefore a lambda assigned to `Consumer` cannot throw an uncaught or unhandled `IOException` or `SQLException`, even if the body's logic performs I/O.

~~~java
Consumer<java.nio.file.Path> readAndLog = path -> {
    try {
        System.out.println(java.nio.file.Files.readString(path));
    } catch (java.io.IOException ex) {
        throw new java.io.UncheckedIOException(ex);
    }
};
~~~

This is an illustrative snippet inside a method on **JDK 11+** because `Files.readString` is from Java 11; `UncheckedIOException` has been available since Java 8. Wrapping an error into an unchecked exception is **an API decision** to weigh carefully; do not swallow errors just to make a lambda match the signature. If an API truly must propagate checked exceptions to the caller, design a dedicated functional interface with `throws` or handle errors at the appropriate boundary.

### A Consumer receiving a mutable object

Even when a captured local variable is `final` or *effectively final*, the object it references can still be mutated:

~~~java
List<String> log = new ArrayList<>();
Consumer<String> append = value -> log.add(value);
append.accept("A");
~~~

`log` is not reassigned, yet elements are added to the list. This is a normal side effect in sequential examples, and also why concurrency must be considered.

## 9. Consumer in callbacks and asynchronous APIs

Besides Collection/Stream, many modern APIs take `Consumer` as a callback:

- `Optional.ifPresent(Consumer<? super T>)`: calls the action only when a value is present; returns no result from the action.
- `Optional.ifPresentOrElse(Consumer<? super T>, Runnable)` (Java 9+): the value-present branch uses Consumer, the empty branch uses Runnable.
- `Map.forEach(BiConsumer<? super K,? super V>)`: executes the action on each key/value pair.
- `CompletableFuture<T>.thenAccept(Consumer<? super T>)`: executes the action when the previous stage **completes normally**, receiving the result and returning a `CompletableFuture<Void>` representing completion of the callback step.
- `CompletableFuture<T>.thenApply(Function<? super T,? extends U>)`: by contrast, **transforms the result** into a value of a new type.
- `CompletableFuture<T>.thenRun(Runnable)`: calls an action without needing the previous stage's result.

Illustrative `Optional` example:

~~~java
Optional<String> maybeName = Optional.of("Lan");
maybeName.ifPresent(name -> System.out.println("found=" + name));
~~~

Requires `import java.util.Optional`. With `Optional.empty()`, the callback is not called.

Illustrative `CompletableFuture` example:

~~~java
CompletableFuture<String> stage =
        CompletableFuture.completedFuture("READY");

CompletableFuture<Void> logged =
        stage.thenAccept(System.out::println);

logged.join();
~~~

Requires `import java.util.concurrent.CompletableFuture`. `thenAccept` **does not return the String itself**; it returns a `Void` stage to track completion or failure. If the source stage fails, the Consumer callback does not run on the normal-completion path; the error propagates to subsequent stages. With async callbacks, do not guess the execution thread: choosing `thenAccept`, `thenAcceptAsync`, and an `Executor` affects where execution occurs and concurrency conditions. Logging or notification tasks inside callbacks need their own exception and idempotency policies when retries occur.

Do not use Consumer to hide a transformation that actually needs a return value. In that case, `thenApply`/`map` or a corresponding data-returning API expresses intent more clearly.

## 10. Side effects, ordering, and safe design

`Consumer` is intentionally associated with side effects, but **side effects do not imply safety**. Three situations must be distinguished:

1. **Local, sequential data:** Writing to a private list inside a method, as in `ConsumerDemo`, is simple and predictable.
2. **Multiple threads writing concurrently:** `ArrayList` or `HashMap` are not automatically protected just because they are accessed via a Consumer; you need synchronization, concurrent structures, or reduced reliance on shared state.
3. **External systems:** Calling payment APIs, sending notifications, or writing to a database involves network errors, potential duplicate calls, and separate transactions. `Consumer` only describes a signature; it does not guarantee "exactly once", rollback, transactions, or retries.

If you need to compute or gather data from a Stream, choose value-returning operations or collectors to avoid having multiple lambdas mutate external state:

~~~java
List<String> ids = orders.stream()
    .map(order -> order.id)
    .toList();
~~~

Here `orders` is the list of `Order` objects from the example; the code lives inside a method. `Stream.toList()` was introduced in Java 16 and returns an unmodifiable list. Using `Function` via `map` fits because the goal is a **new list of ids**; no `Consumer` is needed.

If you only need to notify for each element and accept the execution conditions, `forEach(Consumer)` makes sense. If you must guarantee that an action per record is applied exactly once across an environment with retries, design the corresponding business mechanism outside `Consumer`.

### A practical checklist

- **Do I need to return a value to the caller?** If yes, consider `Function`, `Predicate`, or `Supplier`.
- **Do I have exactly one argument?** `Consumer<T>` takes one; `BiConsumer<T,U>` takes two; `Runnable` takes zero.
- **Does the action have a useful, intentional side effect?** If it just computes a value and discards it, that is usually the wrong abstraction.
- **Do the actions depend on order?** `andThen` is ordered within a single invocation; parallel streams require separate evaluation of encounter order and concurrency.
- **If an action fails, how is it handled?** `andThen` does not run the subsequent step if the earlier step throws; it does not roll back the earlier step.
- **Can it receive null?** Document the contract clearly and validate at boundaries.
- **Will the API be used by multiple threads?** Avoid assuming "uses a lambda" implies thread-safe.
- **Is a processed result needed?** Use stream `map` + `toList`/collectors when transforming collections.

## 11. Common mistakes

| Code or pattern | Issue | Better approach |
| --- | --- | --- |
| `Consumer<String> c = s -> s.trim();` expecting the original string to be trimmed | `String` is immutable; the `trim()` result is discarded | `Function<String,String> f = String::trim;` and use the result |
| `Consumer<Integer> c = n -> n + 1;` | Addition expression is not a statement expression for a void target | Use `Function` to return a number, or a method call with an effect |
| `Consumer<T> c = x -> { return transform(x); };` | Block body with void target does not allow `return expression;` | Choose `Function`; or invoke an action and use `return;` if appropriate |
| `list.stream().forEach(...)` followed by `.map(...)` | `forEach` is a terminal operation returning `void` | Call `map` before the terminal operation or create a new stream from the source |
| `list.parallelStream().forEach(log::add)` | `ArrayList` is not thread-safe; order is also not guaranteed | Use a collector to gather data; manage concurrency if side effects are required |
| `stream.peek(sendNotification)` to force sending events | `peek` is intermediate; the pipeline may not invoke the callback as expected | Separate the business step clearly and handle errors/idempotency |
| `first.andThen(second)` expecting second to run when first throws | `andThen` does not execute after if first fails | Catch/recover explicitly if business logic requires it |
| `first.andThen(null)` | API rejects a null `after` callback | Pass a valid Consumer or branch explicitly |
| `Consumer<T> c = ...` expecting `accept` to produce new data | `accept` returns `void` | Choose `Function`/`BiFunction` for transformations |
| Using Consumer to call I/O throwing checked exceptions without handling | `accept` does not declare checked throws | Handle/translate errors per contract, or declare a suitable interface |
| Calling `forEachOrdered` on a source without encounter order expecting fixed order | There is no source order to preserve | Sort/define an order beforehand if business logic requires it |
| Using side effects inside `map`/`filter` | Behavior is hard to reason about, especially with pipeline optimizations or parallelism | Use pure transformations and perform side effects at clear boundaries |

## 12. Self-check exercises

1. Write a `Consumer<String>` that prints an uppercase string. Why does `Consumer<String> c = String::toUpperCase;` compile yet neither print nor mutate the original String object?
2. Write two Consumers: one checking non-null input, one logging. Chain them with `andThen` and predict the behavior if the check throws an exception.
3. Given a `List<String>`, create a new list containing trimmed strings. Why use `map(String::trim).toList()` instead of `forEach(s -> s.trim())`?
4. `List.add` returns a boolean. Why can the method reference `list::add` still be assigned to `Consumer<String>`? When is discarding the boolean problematic?
5. Compare `Consumer<Integer>` and `IntConsumer`: how do their signatures differ, and when is the primitive form suitable?
6. Given `Map<String,Integer>`, write `map.forEach((key,value) -> ...)` to print each pair; explain why the lambda takes two parameters.
7. A `parallelStream()` calls `forEach` writing to a shared `ArrayList`. Analyze two issues: thread safety and encounter order.
8. Distinguish `CompletableFuture.thenAccept`, `thenApply`, and `thenRun` by callback type and input/return data types.
9. If `Consumer.andThen` has a first action writing data and a second action throwing an error, is the written state automatically rolled back? What additional mechanism is needed when business logic requires atomicity?
10. Why should `peek` not contain a mandatory operation like "debit account balance" inside a pipeline?

## API and specification references

- [Java SE 17 – Consumer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/Consumer.html)
- [Java SE 17 – BiConsumer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/BiConsumer.html)
- [Java SE 17 – java.util.function](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/function/package-summary.html)
- [Java SE 17 – Stream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html)
- [Java SE 17 – CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Java Language Specification – Lambda Body (`15.27.2)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.27.2)

**Main takeaway:** `Consumer<T>` describes an **action accepting one argument and returning no result**, suitable for callbacks with controlled side effects. `andThen` orders two actions sequentially, `forEach` runs a Consumer over a dataset, `BiConsumer` supports two arguments, while `Function` should be chosen when transformed results must be retained. Understanding the `void` return type, discarding method invocation results, and error/ordering rules makes Consumer a clear, safe, and maintainable API.
