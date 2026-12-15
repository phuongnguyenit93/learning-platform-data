# Consumer.andThen and Execution Order in Java 8

## 1. Objectives

`java.util.function.Consumer<T>` is a **functional interface** with the abstract method `void accept(T value)`: it *receives a value and performs an action*, producing no return value. Since Java 8, `Consumer` provides the default method `andThen` to chain **two sequential actions** into a new Consumer. This remains a standard API, still widely used in modern Java.

After this lesson, you will be able to:

- Explain `Consumer<T>`, `accept`, and `andThen` accurately per their contract.
- Identify which action runs first and which runs next in a chain `a.andThen(b).andThen(c)`.
- Distinguish **constructing a composed Consumer** from **actually executing** it via `accept`.
- Accurately predict behavior when the first or second step throws an exception and when the `after` argument is `null`.
- Understand the impact of side effects, shared mutable state, passing the same argument across steps, and limits of sequential operations.
- Apply `Consumer.andThen` in callbacks and Streams without inferring incorrect inter-element ordering or multithreaded safety.

## 2. Contract of `Consumer<T>` and `andThen`

In the standard API:

```java
@FunctionalInterface
public interface Consumer<T> {
    void accept(T t);

    default Consumer<T> andThen(Consumer<? super T> after) {
        // Standard definition specifies: accept the same t,
        // execute the current Consumer then the after Consumer.
        // This is a behavioral description, not JDK source code.
    }
}
```

The declaration above is **only an outline of signature and semantics**, not code allowed to compile verbatim since the method has a block without returning a value. The essential signature is `Consumer<T> andThen(Consumer<? super T> after)`.

Given two Consumers `first` and `second`:

```java
Consumer<String> composed = first.andThen(second);
composed.accept("A");
```

This is an illustrative snippet, assuming `first` and `second` are already declared in the same scope. When `composed.accept("A")` is called, the guaranteed order is:

1. `first.accept("A")`.
2. If step 1 completes normally, `second.accept("A")`.
3. `composed.accept("A")` finishes after both steps, or throws the exception at the failing step.

The word `andThen` in the method name emphasizes **the left action first, the `after` action second**. This is not a parallel execution operator, creates no transaction, and adds no automatic retries.

### Important note: composing is not executing

`first.andThen(second)` only creates a composed `Consumer`. The two callbacks **do not run immediately** when `andThen` is called. They run when `accept` is invoked on the composed Consumer, or when another API such as `forEach` invokes it.

Do not confuse this with calling `first.accept(value)` followed by `second.accept(value)`: those two calls run **immediately at the call site**. A composed Consumer packages the same sequence to be passed around and executed later.

### The same argument is passed along

Both actions receive the **exact same input reference `t`**, with no automatic copy:

```java
Consumer<StringBuilder> addPrefix = text -> text.insert(0, "pre-");
Consumer<StringBuilder> print = text -> System.out.println(text);
Consumer<StringBuilder> both = addPrefix.andThen(print);

both.accept(new StringBuilder("value")); // Prints: pre-value
```

Both Consumers see the same `StringBuilder`. `addPrefix` mutates the object before `print` observes it. If an API requires immutable input, never assume `andThen` protects the data; design immutable data or copy intentionally.

## 3. Execution order in multi-Consumer chains

`andThen` can be chained repeatedly:

```java
Consumer<String> pipeline = validate.andThen(save).andThen(log);
pipeline.accept("order-17");
```

Assuming those three callbacks were created earlier, the execution order on `accept` is:

```text
validate("order-17")
save("order-17")
log("order-17")
```

Writing `validate.andThen(save).andThen(log)` is equivalent in **callback execution order** to `validate`, then `save`, then `log`, assuming no exceptions and no contract-breaking interference in the actions.

**What you must not infer:** `andThen` does not automatically manage atomicity. If `save` writes data successfully yet `log` fails, `save` is not automatically undone. If `validate` mutates state and then throws an error, state may already be modified. Callback order and **committing a transaction** are two separate concepts.

| Expression | Order when `accept(x)` is called | Notes |
| --- | --- | --- |
| `a.andThen(b)` | a → b | b runs only if a completes normally. |
| `a.andThen(b).andThen(c)` | a → b → c | Each later step depends on earlier steps not throwing. |
| `b.andThen(a)` | b → a | Reversing can change results when side effects exist. |
| `a.andThen(b).andThen(a)` | a → b → a | a runs twice; there is no deduplication mechanism. |
| `a.andThen(b)` (without calling `accept`) | Neither a nor b executes | Only creates the composed Consumer. |

## 4. Complete, runnable Java example

This example uses three steps—`validate`, `store`, `audit`—to demonstrate success and failures at different positions. Create the file **`ConsumerOrderDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;

public class ConsumerOrderDemo {
    public static void main(String[] args) {
        List<String> events = new ArrayList<>();

        Consumer<String> validate = value -> {
            events.add("validate:" + value);
            if (value == null || value.trim().isEmpty()) {
                throw new IllegalArgumentException("blank");
            }
        };
        Consumer<String> store = value -> events.add("store:" + value);
        Consumer<String> audit = value -> events.add("audit:" + value);

        Consumer<String> process = validate.andThen(store).andThen(audit);
        process.accept("A-7");
        System.out.println("success=" + events);

        events.clear();
        try {
            process.accept("");
        } catch (IllegalArgumentException ex) {
            System.out.println("error=" + ex.getMessage());
        }
        System.out.println("afterFailure=" + events);

        events.clear();
        Consumer<String> failsInMiddle = validate
                .andThen(value -> {
                    events.add("storeAttempt:" + value);
                    throw new IllegalStateException("storage offline");
                })
                .andThen(audit);
        try {
            failsInMiddle.accept("B-9");
        } catch (IllegalStateException ex) {
            System.out.println("middleError=" + ex.getMessage());
        }
        System.out.println("middleTrace=" + events);

        try {
            process.andThen(null);
        } catch (NullPointerException ex) {
            System.out.println("nullAfter=rejected");
        }

        Consumer<String> show = value -> System.out.println("seen=" + value);
        Arrays.asList("x", "y").forEach(
                show.andThen(value -> System.out.println("logged=" + value))
        );
    }
}
```

Compile and run with JDK 17+ (all APIs in the program also exist in Java 8):

```bash
javac ConsumerOrderDemo.java
java ConsumerOrderDemo
```

**Exact stdout:**

```text
success=[validate:A-7, store:A-7, audit:A-7]
error=blank
afterFailure=[validate:]
middleError=storage offline
middleTrace=[validate:B-9, storeAttempt:B-9]
nullAfter=rejected
seen=x
logged=x
seen=y
logged=y
```

### Result analysis

- For `"A-7"`, all three steps finish; `events` records the exact order **validate → store → audit**.
- For the empty string, `validate` records one event and throws `IllegalArgumentException`; `store` and `audit` are never called. Thus the list only contains `[validate:]`.
- For `"B-9"`, `validate` succeeds; `storeAttempt` records one event and throws `IllegalStateException`; `audit` does not run. The recorded `storeAttempt` **is not automatically rolled back**.
- `process.andThen(null)` throws `NullPointerException` when constructing the composition, before any new `accept` call. That is `andThen`'s contract when `after == null`.
- `Arrays.asList("x", "y").forEach(...)` passes each element into the **same composed Consumer**. With this list and sequential `List.forEach`, `seen=x` precedes `logged=x`, followed by the pair for `y`.

The example uses `events` on a single thread with log-recording steps to make order visible. In real applications, `store` might write to a database or send a message; in that case you need dedicated transaction, retry/idempotency, and error-handling policies rather than attributing that responsibility to `andThen`.

## 5. Exceptions: execution and propagation rules

The `Consumer.andThen` API documentation states clearly: if **either action throws an exception**, that exception is propagated out of the composed Consumer; if the **first action** throws, the `after` action is not executed.

Consider `a.andThen(b).andThen(c)`:

| Case | Executed | Not executed | Outcome |
| --- | --- | --- | --- |
| No errors | a, b, c | None | `accept` completes. |
| a throws | a (may have created side effects) | b, c | Exception from a propagates. |
| b throws | a, b (b may have created side effects) | c | Exception from b propagates. |
| c throws | a, b, c | No callbacks after c | Exception from c propagates. |
| `after == null` when composing | No callbacks run | N/A | `andThen(null)` throws NPE immediately at composition. |

**Do not mistake b or c not running for rollback.** Side effects from already executed steps may still persist.

### Be careful when putting `try/catch` inside individual callbacks

When a callback catches and **swallows an exception**, to the composition it has "completed normally", so the downstream Consumer **still runs**. Illustrative example:

```java
Consumer<String> safeLog = value -> {
    try {
        sendOptionalLog(value); // An application-defined method.
    } catch (RuntimeException ex) {
        recordMetric(ex);       // An application-defined method.
    }
};
```

This snippet is **purely illustrative**: `sendOptionalLog` and `recordMetric` are not part of the JDK and are not declared here. To run it, you must implement them yourself. The point is: a callback can decide which errors are handled internally; `andThen` only observes whether `accept` completes or throws.

When an error represents a mandatory business failure (such as validation or recording a transaction), never silently swallow it and let subsequent steps run as if everything succeeded. Define failure, retry, and compensation policies clearly at the business layer.

## 6. Side effects and why order matters

`Consumer` is commonly used for **side effects**: logging, updating an object, sending notifications, recording metrics, or mutating a result. Because steps operate sequentially on the same input reference, changing `a.andThen(b)` to `b.andThen(a)` can alter behavior.

Example:

```java
Consumer<StringBuilder> trim = value -> {
    String normalized = value.toString().trim();
    value.setLength(0);
    value.append(normalized);
};
Consumer<StringBuilder> report = System.out::println;

StringBuilder input = new StringBuilder("  hello  ");
trim.andThen(report).accept(input); // Prints "hello".
```

This snippet works inside a method with `import java.util.function.Consumer;`. The `report` Consumer observes state **after** `trim` modifies the object. Reversing to `report.andThen(trim)` prints the content before normalization; swapping the order does not preserve the contract.

To avoid bugs, consider:

1. **Separate validation from side-effecting actions** and ensure validation runs first.
2. **Limit input mutation** if other callbacks also receive the same object; use immutable values where possible.
3. **Keep callbacks short with clear semantics**. When a pipeline needs error handling, transactions, or intermediate results between steps, a structured service method may fit better than pure `andThen`.
4. **Design for idempotency** when a callback may be retried by another layer; `andThen` itself does not guarantee system-wide "exactly-once" execution.
5. **Do not rely on side effects inside Stream operations to drive external logic** when pure data transformations (`map`, `filter`, `collect`) are clearer.

## 7. Combining `Consumer.andThen` with `forEach` and Stream

In modern Java, a composed Consumer can process each element:

```java
List<String> items = java.util.Arrays.asList("A", "B");
Consumer<String> first = x -> System.out.println("first:" + x);
Consumer<String> second = x -> System.out.println("second:" + x);

items.forEach(first.andThen(second));
```

This is an illustrative snippet **inside a method** with `import java.util.List;` and `import java.util.function.Consumer;`. With normal `List.forEach` on `Arrays.asList` and no concurrent modifications, output is:

```text
first:A
second:A
first:B
second:B
```

`forEach` invokes the composed Consumer for each element. For **each** `accept(x)` call, `andThen` preserves the order **first(x) before second(x)**.

### Boundaries of ordering guarantees

`Consumer.andThen` only defines the **order of two actions within a single `accept` call**. It **does not define** which element is processed first in a collection or stream.

- `List.forEach` on an ordered list like the example processes elements in iteration order when there are no errors or concurrent modifications.
- `Stream.forEach` on a parallel stream may execute elements on different threads and does not guarantee encounter order. Action pairs for multiple elements can interleave.
- If encounter order must be preserved on an ordered stream, `forEachOrdered` provides an element-ordering contract. It does not replace the need to protect shared mutable state outside Stream's contract.
- `andThen` creates no locks or transactions. If multiple threads concurrently invoke the same composed Consumer, callbacks must be designed to be safe in that context.
- When a callback throws in `forEach`, error propagation may abort traversal; in a parallel stream, other elements may already have been processed or be running. Do not rely on the count of occurred side effects to infer rollback.

**Practical rule:** distinguish **intra-element order** (`andThen`) from **inter-element order** (collection/stream execution policy).

## 8. `Consumer.andThen` vs. `Function.andThen`

Both APIs have `andThen` yet serve different purposes:

| Criterion | `Consumer<T>.andThen` | `Function<T,R>.andThen` |
| --- | --- | --- |
| Input data | T | T |
| Public return type | `void` | A value `V` |
| What does the next callback receive? | **The same argument T** as the previous callback. | **The result R** of the previous function. |
| Goal | A chain of actions/side effects. | A pipeline of data transformations. |
| Error handling | Exception propagates; later does not run if earlier throws. | Exception from transformation propagates per function invocation logic. |

Conceptual comparison example:

```java
Consumer<String> a = x -> System.out.println("A:" + x);
Consumer<String> b = x -> System.out.println("B:" + x);
// a.andThen(b).accept("x"): A:x then B:x; b still receives "x".

java.util.function.Function<String, Integer> length = String::length;
java.util.function.Function<Integer, String> explain = n -> "len=" + n;
// length.andThen(explain).apply("abcd") returns "len=4".
```

This is an illustration inside the same method that imported `Consumer`. Do not use `Consumer.andThen` if the second step needs the **value produced by the first step**; in that case `Function` or an explicit coordinating method is appropriate.

## 9. `Consumer<? super T>` and `BiConsumer.andThen`

The actual signature `Consumer<T> andThen(Consumer<? super T> after)` uses the wildcard `? super T` because `after` is a **consumer of T**. For instance, a Consumer accepting `Object` can still be chained after a Consumer accepting `String`:

```java
Consumer<String> printText = text -> System.out.println(text);
Consumer<Object> auditAny = value -> System.out.println(value);
Consumer<String> combined = printText.andThen(auditAny);
```

`auditAny` can accept a `String` because `String` is an `Object`. This is an application of **Consumer Super** in the PECS (Producer Extends, Consumer Super) principle. Do not view the wildcard as a cast; the compiler proves that `accept(T)` is valid.

Besides `Consumer<T>`, `BiConsumer<T,U>` also has `andThen(BiConsumer<? super T, ? super U> after)`; both actions receive **the same pair of arguments** and run sequentially. If the first action throws an exception, the second does not run. Choose `BiConsumer` when the callback contract genuinely needs two inputs.

These standard functions remain present in modern Java; there is no need for custom callback APIs or legacy libraries to achieve this mechanism.

## 10. Common mistakes and how to avoid them

1. **Expecting `andThen` to run immediately.** Only calling `accept` or an API calling `accept` triggers execution.
2. **Assuming each Consumer receives the previous Consumer's output.** `Consumer.accept` returns `void`; steps receive **the same T**. Use `Function` when a result-transforming pipeline is needed.
3. **Reordering arbitrarily.** `a.andThen(b)` and `b.andThen(a)` usually differ when side effects or exceptions exist.
4. **Assuming the next step always runs.** If the previous step throws an exception, later steps are skipped. If the previous step catches and swallows the error, later steps may still run.
5. **Thinking composed Consumers form a transaction.** There is no automatic rollback; side effects prior to an exception persist.
6. **Assuming `andThen(null)` only fails on `accept`.** Actually `NullPointerException` is thrown immediately when calling `andThen` with `after == null`.
7. **Expecting parallel Streams to preserve element order.** `andThen` preserves order within each pair of actions, not order across elements.
8. **Using a shared `ArrayList` or mutable counter across concurrent callbacks.** Risks races/data corruption; consider concurrent collections, synchronization, or shared-nothing design.
9. **Mixing optional logging with mandatory business logic without defining failures.** If `audit` is mandatory, its failures must surface; if logging is auxiliary, it needs its own error handling so it does not corrupt business outcomes.
10. **Using `andThen` instead of explicit control flow for complex logic.** When branching, retries, compensation, intermediate values, or transactions are needed, use a method/service with transparent control flow.

## 11. Testing `andThen` behavior

Do not check only invocation counts; verify **exact order** and **what executed before a failure**. For example, a simple test can use a trace list:

```java
List<String> steps = new java.util.ArrayList<>();
Consumer<String> one = value -> steps.add("one:" + value);
Consumer<String> two = value -> steps.add("two:" + value);

one.andThen(two).accept("ok");
if (!steps.equals(java.util.Arrays.asList("one:ok", "two:ok"))) {
    throw new AssertionError("Unexpected order: " + steps);
}
```

This test snippet runs in a method importing `List` and `Consumer`. In a real project, use JUnit 5 or an appropriate test framework to write dedicated tests for: all steps succeeding, first step throwing, second step throwing, `after == null`, shared mutable references, and multiple ordered elements. For multithreaded work, tests must examine the ordering contract of the API calling the Consumer and the synchronization mechanism used.

The result of `andThen` can be invoked multiple times. Verify whether callbacks are **idempotent** when re-invoked, especially for database writes, emails/messages, or counter increments. `andThen` does not deduplicate side effects.

## 12. Key takeaways

`Consumer<T>.andThen(after)` creates a new Consumer that, when `accept(t)` is called, **executes the current Consumer first, then `after` with the same argument t**. If the first step throws an exception, the next step does not run; if `after` is `null`, `andThen` throws `NullPointerException` immediately upon composition. Sequential execution within one call does not imply rollback, does not guarantee ordering across parallel stream elements, and does not automatically make side effects thread-safe.

To design safe callbacks, order actions intentionally, know which steps are mandatory, test traces/exceptions, manage mutation, and choose `Function` when passing results along. These principles apply directly to modern Java.

**Official references:** [Java SE Consumer — `andThen`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Consumer.html#andThen(java.util.function.Consumer)), [`BiConsumer.andThen`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/BiConsumer.html#andThen(java.util.function.BiConsumer)), [Stream API — `forEach` and `forEachOrdered`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html), [`Function.andThen`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html#andThen(java.util.function.Function)).
