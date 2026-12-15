# Runnable, Callable, and Comparator as Lambda Target Types in Java

## Learning objectives

When reading a lambda such as `() -> ...` or `(a, b) -> ...`, looking only at the arrow token is not enough to know its valid parameters, result, or exceptions. The **target type**, specifically a **functional interface**, determines the contract that the lambda must fulfill.

This lesson uses three common interfaces that remain widely used in modern Java: `Runnable`, `Callable<V>`, and `Comparator<T>`. After studying it, you will be able to:

- Identify the single abstract method of each interface and deduce the corresponding signature for a lambda.
- Distinguish a task that returns no result from a task that returns a result, as well as a behavior that compares two values.
- Understand the difference between **calling** the functional method **directly** and **submitting a task to an executor**.
- Use `Comparator` to sort properly, avoiding subtraction that can overflow and inconsistent comparators.
- Interpret compile errors involving parameter counts, return types, checked exceptions, type inference, and contexts lacking a target type.

The complete examples use only APIs available since Java 8, so they also run on JDK 17, 21, and newer JDKs. Newer JDK additions do not alter the target-typing principles explained here.

## 1. A lambda is always understood within a type context

A lambda expression describes an implementation of a functional interface's abstract method. It does not carry a standalone function type like `(int) -> String` that can stand alone in Java declaration syntax.

The same expression can fit multiple functional interfaces depending on the **target type**:

~~~java
Runnable first = () -> System.out.println("Chạy");
java.util.concurrent.Callable<String> second = () -> "Kết quả";
~~~

These are two illustrative snippets to place inside an appropriate method or class; they are not standalone programs. Both have **0 parameters**, yet `Runnable` requires a `void` result whereas `Callable<String>` requires a `String` result.

Target type information typically appears in:

1. **The left-hand side of an assignment or declaration:** `Runnable task = () -> ...;`
2. **A method parameter:** `executor.execute(() -> ...);` with `execute(Runnable)`.
3. **A return context:** a method declared to return `Comparator<String>` can `return (a, b) -> ...;`.
4. **An explicit cast:** `(Runnable) () -> ...` specifies the target when disambiguation is needed.

Therefore, the proper way to read one is: **identify the target interface → locate the single abstract method (SAM) → match parameter count, parameter types, return type, and permitted exceptions**.

Placing `@FunctionalInterface` on an interface you define makes the compiler verify the SAM contract. This annotation is not mandatory for interfaces that are already functional interfaces, but it is helpful when designing APIs.

## 2. Three contracts to remember

| Interface | Abstract method to implement | Lambda parameter count | Result | Checked exceptions |
| --- | --- | ---: | --- | --- |
| `java.lang.Runnable` | `void run()` | 0 | `void` | `run()` declares no `throws` |
| `java.util.concurrent.Callable<V>` | `V call() throws Exception` | 0 | Value of type `V` | `call()` is allowed to throw suitable checked exceptions |
| `java.util.Comparator<T>` | `int compare(T a, T b)` | 2 | Integer expressing ordering | `compare()` declares no checked exceptions |

**Runnable** describes a runnable action; **Callable** describes a computation that returns a result and can report errors; **Comparator** describes a rule for ordering two objects. Even though all three are functional interfaces, they are not interchangeable because their **SAM signatures differ**.

For `Callable<Integer>`, type `V` is `Integer`. The compiler accepts an expression producing `int` when the result can be boxed into `Integer`. For `Comparator<String>`, both parameters have type `String`, and the lambda must produce an `int` expressing the ordering relationship.

`Comparator` also defines `default` and `static` methods for composing comparators. Those methods **do not take away its functional-interface nature**. Methods matching `public` methods of `Object` also do not count as additional independent SAMs.

## 3. `Runnable` as a target type for zero-parameter, void-result lambdas

`Runnable.run()` takes 0 arguments and returns `void`. Consequently, lambdas typically look like:

~~~java
Runnable log = () -> System.out.println("Bắt đầu");
Runnable multiLine = () -> {
    System.out.println("Bước 1");
    System.out.println("Bước 2");
};
~~~

This snippet illustrates declarations inside a method. In block form, statements sit inside `{ }`; no value is returned.

**A very common misconception:** creating a `Runnable` does not mean the task has already run, nor does it mean the JVM automatically starts a thread. Only when someone calls `run()`, or an API like `Thread` or `Executor` calls `run()`, does the body execute.

~~~java
Runnable task = () -> System.out.println("Đã thực hiện");
task.run(); // Called directly on the current thread.
~~~

`task.run()` is an ordinary method call executing on the **current thread**. To hand the work off to an executor, you can use `executor.execute(task)` or `executor.submit(task)` depending on the API and whether you need completion status.

Because `Runnable.run()` declares no checked exceptions, a lambda assigned to `Runnable` cannot directly throw an unhandled checked exception like `IOException`. You must handle it inside, or use an API/interface suited to work that can throw checked errors.

For example, the following snippet **does not compile**:

~~~java
// Runnable invalid = () -> { throw new java.io.IOException("I/O"); };
~~~

This erroneous line is commented out for illustration. `IOException` is a checked exception; the `run()` signature does not permit `throws IOException`. Do not blindly convert every checked exception into `RuntimeException` without considering the application's error-handling contract.

### When is `Runnable` appropriate?

- Running a task that does not need to return a value, such as sending a notification or performing a controlled update operation.
- Submitting work to `Executor.execute(Runnable)` or creating a `Thread` when actually managing a thread is needed.
- Registering a callback where the API only cares that the action runs to completion.

When a result is needed or you want a contract permitting checked exceptions, `Callable<V>` is usually a better fit.

## 4. `Callable<V>` as a target type for zero-parameter, result-returning lambdas

`Callable<V>` resides in `java.util.concurrent`; its functional method is `V call() throws Exception`. The lambda still begins with `() ->`, but must produce a return value compatible with `V`.

~~~java
java.util.concurrent.Callable<Integer> count = () -> 40 + 2;

java.util.concurrent.Callable<String> buildMessage = () -> {
    String name = "Java";
    return "Xin chào " + name;
};
~~~

These are illustrative snippets; outside a demo they require an appropriate Java declaration context. Expression lambdas return a value implicitly; block lambdas use `return` on normal completion paths.

`call()` can be invoked directly, though calling it directly **does not automatically run on another thread**:

~~~java
java.util.concurrent.Callable<String> work = () -> "Xong";
String result = work.call(); // Runs synchronously on the calling thread.
~~~

Because `call()` declares `throws Exception`, a direct call must either handle the exception or occur inside a method with a suitable `throws` declaration.

A `Callable` can throw a checked exception inside:

~~~java
java.util.concurrent.Callable<String> read = () -> {
    throw new java.io.IOException("Không thể đọc");
};
~~~

This snippet only illustrates the exception-declaration capability; do not invoke it in a program without error handling. The return type `String` remains valid: the lambda always throws, so there is no normal completion path needing to return a value.

### When is `Callable` appropriate?

- A background task that needs to return a value: querying, computing, reading data, or building a report.
- A task that may throw a checked exception and you want to report the failure to whoever awaits the result.
- Submitting work via `ExecutorService.submit(Callable<V>)`, receiving a `Future<V>` to retrieve the value upon completion.

**`Callable` does not mean "asynchronous."** Asynchrony depends on how or where the task is scheduled. Merely declaring a `Callable` variable creates neither a thread nor background execution.

### How does `Callable<Void>` differ from `Runnable`?

When you want the `Callable` contract without a meaningful return value, you can use `Callable<Void>` and return `null`:

~~~java
java.util.concurrent.Callable<Void> save = () -> {
    System.out.println("Đã lưu");
    return null;
};
~~~

`Void` is not `void`: `Callable<Void>.call()` is still a method **returning a reference**, so a block lambda must return `null` on normal paths. If you only need an action with no result and do not need a checked-exception contract, `Runnable` is usually simpler.

## 5. `ExecutorService`: same task description syntax, different `Future` result

Java 8 provides `ExecutorService` for handing tasks to workers. When calling `submit(Runnable)`, you receive a `Future<?>` you can wait on for completion; after normal completion, `get()` returns `null` when using the single-parameter overload `submit(Runnable)`. When calling `submit(Callable<V>)`, you receive a `Future<V>` holding the value returned by `call()`.

Complete example **`RunnableCallableDemo.java`**:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class RunnableCallableDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Runnable log = () ->
                System.out.println("Runnable: đã chạy");

            Callable<Integer> calculate = () -> {
                int x = 6;
                int y = 7;
                return x * y;
            };

            Future<?> logDone = executor.submit(log);
            Future<Integer> answer = executor.submit(calculate);

            System.out.println("Runnable.get(): " + logDone.get());
            System.out.println("Callable.get(): " + answer.get());
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 RunnableCallableDemo.java
java RunnableCallableDemo
~~~

Output:

~~~text
Runnable: đã chạy
Runnable.get(): null
Callable.get(): 42
~~~

**Explanation:**

1. `newSingleThreadExecutor()` processes accepted tasks sequentially on a single worker, so the example has deterministic output order.
2. `executor.submit(log)` returns `Future<?>`. The task prints a message without returning a value.
3. `executor.submit(calculate)` returns `Future<Integer>`; `call()` returns 42.
4. `Future.get()` can **block the calling thread** until the task finishes. If the task throws an error, `get()` can throw `ExecutionException`; if interrupted while waiting, it can throw `InterruptedException`.
5. `shutdown()` instructs the executor to stop accepting new tasks and lets accepted tasks finish; it **does not mean waiting until all tasks finish**. In this program both `get()` calls already waited to completion before `shutdown()`.

In real applications, consider timeouts, task cancellation, pool sizing, and proper interruption handling. The example is intentionally simple to clarify **target type** and **result type**, not a guide to designing an entire background-processing system.

### Difference between `execute` and `submit`

| API | Accepts | Returns immediately to caller | Error/result observation point |
| --- | --- | --- | --- |
| `Executor.execute(Runnable)` | `Runnable` | `void` | No `Future` returned by this method; error reporting depends on executor/worker |
| `ExecutorService.submit(Runnable)` | `Runnable` | `Future<?>` | `get()` to wait and receive errors; normal result is `null` |
| `ExecutorService.submit(Callable<V>)` | `Callable<V>` | `Future<V>` | `get()` to wait, receive value `V` or error |

There is also the overload `submit(Runnable, T result)`: it returns `Future<T>` with the separately supplied result if the task completes normally. That **does not turn `Runnable.run()` into a method returning `T`**. The lambda's target type is still `Runnable`.

## 6. How does a checked exception travel from `Callable` to `Future`?

Complete example **`CallableFailureDemo.java`**:

~~~java
import java.io.IOException;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class CallableFailureDemo {
    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Callable<String> failing = () -> {
                throw new IOException("Thiếu dữ liệu");
            };
            Future<String> future = executor.submit(failing);

            try {
                System.out.println(future.get());
            } catch (ExecutionException ex) {
                System.out.println("Lỗi gốc: " +
                    ex.getCause().getClass().getSimpleName());
                System.out.println("Thông báo: " +
                    ex.getCause().getMessage());
            }
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 CallableFailureDemo.java
java CallableFailureDemo
~~~

Output:

~~~text
Lỗi gốc: IOException
Thông báo: Thiếu dữ liệu
~~~

`Callable.call()` allows throwing `IOException`. When submitted via `submit`, the exception is captured in the task result; `Future.get()` reports it via `ExecutionException`, and `getCause()` holds the original exception. Do not confuse `ExecutionException` with the exception type directly thrown by the lambda. A production program should also handle/cancel properly on interruption, and can use `get(timeout, unit)` if unbounded waiting is unacceptable.

**For a `Runnable` submitted via `submit`:** errors do not "vanish." They can be recorded in the `Future` and surface when calling `get()`. However, `Runnable` has no contract for returning a value or throwing checked exceptions directly.

## 7. `Comparator<T>`: target type for two-parameter, `int`-returning lambdas

`Comparator<T>` supplies an ordering rule between two values of type `T`. Its SAM is:

~~~java
int compare(T left, T right);
~~~

This is an illustrative signature, not a standalone Java class definition. When `T` is `String`, the lambda takes two `String` parameters and must return an `int`:

~~~java
java.util.Comparator<String> byLength =
    (left, right) -> Integer.compare(left.length(), right.length());
~~~

- **Negative** value: `left` comes before `right`.
- **0**: the two values are considered equivalent **under this comparison rule**, not necessarily `equals()`.
- **Positive** value: `left` comes after `right`.

There is no requirement to return specifically `-1`, `0`, or `1`; only the **sign** conveys ordering. When `Comparator` is used for sorting, the algorithm relies on that sign to order elements.

### Avoid subtraction when comparing integers

Writing `(a, b) -> a - b` can cause **integer overflow** when `a` and `b` differ greatly, flipping the result's sign. Use `Integer.compare(a, b)`, `Long.compare(a, b)`, or an appropriate comparator method.

Example:

~~~java
java.util.Comparator<Integer> safe =
    (a, b) -> Integer.compare(a, b);
~~~

When comparing a primitive key on an object, `Comparator.comparingInt(...)` both expresses intent clearly and avoids unnecessary boxing during key extraction.

### `Comparator` is an ordering rule, not a greater-than check

Do not write `(a, b) -> a > b` to assign to `Comparator<Integer>` because the expression returns **`boolean`**, whereas `compare` must return **`int`**. Nor can you use `Comparator<String>` with a zero-parameter lambda, since `compare` requires exactly two arguments.

## 8. Sorting with lambdas and the modern `Comparator` API

Complete example **`ComparatorTargetDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public class ComparatorTargetDemo {
    public static void main(String[] args) {
        List<String> words = new ArrayList<>(
            Arrays.asList("pear", "fig", "apple", "kiwi"));

        Comparator<String> byLength =
            (left, right) ->
                Integer.compare(left.length(), right.length());

        words.sort(byLength);
        System.out.println("Theo độ dài: " + words);

        Comparator<String> byLengthThenAlphabet =
            Comparator.comparingInt(String::length)
                      .thenComparing(Comparator.naturalOrder());

        words.sort(byLengthThenAlphabet);
        System.out.println("Độ dài + chữ cái: " + words);

        words.sort(byLengthThenAlphabet.reversed());
        System.out.println("Đảo thứ tự: " + words);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ComparatorTargetDemo.java
java ComparatorTargetDemo
~~~

Exact output:

~~~text
Theo độ dài: [fig, pear, kiwi, apple]
Độ dài + chữ cái: [fig, kiwi, pear, apple]
Đảo thứ tự: [apple, pear, kiwi, fig]
~~~

**Explanation:**

- `words.sort(byLength)` mutates the list in place in ascending length order. `List.sort` guarantees **stability**: if two elements are considered equivalent by the comparator, their original relative order is preserved. Hence `pear` stays before `kiwi` when both have length 4.
- `Comparator.comparingInt(String::length)` builds a comparator from an `int` length key.
- `thenComparing(Comparator.naturalOrder())` uses `String`'s natural alphabetical order when lengths are equal. `kiwi` comes before `pear`.
- `reversed()` reverses the **entire** composite rule, so length becomes descending and the alphabetical tie-breaker is also reversed when lengths match. If you only want descending length yet ascending alphabetical order, compose each criterion in its desired direction explicitly.

This is a Java 8 feature that remains valid on modern JDKs. On an unmodifiable list, calling `sort` may throw `UnsupportedOperationException`; use a modifiable list or make a copy before sorting.

### Comparing multiple fields in application code

A practical case is sorting users by age then name. Given a `Person` class with `getAge()` and `getName()`, you can construct the rule:

~~~java
// Illustrative snippet, requires an appropriate Person class:
Comparator<Person> byAgeThenName =
    Comparator.comparingInt(Person::getAge)
              .thenComparing(Person::getName);
~~~

The key point: the ordering choice comes from **`Comparator<Person>`** as the target type; the method references inside `comparingInt` and `thenComparing` also have their types inferred from the API signatures. In a real application, specify how null keys, case normalization rules, and criterion stability are handled.

## 9. The `Comparator` contract: consistent ordering is what matters

A comparator must provide a consistent ordering relation. The fundamental rules in the `Comparator.compare` contract are:

1. **Sign symmetry:** `sign(compare(a,b))` equals the opposite sign of `compare(b,a)`.
2. **Transitivity:** if `a` comes after `b` and `b` comes after `c`, then `a` must come after `c` (and similarly in reverse).
3. **Consistency across equivalence classes:** if `compare(a,b) == 0`, `a` and `b` must have the same comparison sign with any other element under the contract.
4. A comparator may treat two objects as equivalent even if `equals()` returns `false`. However, when used with `TreeSet` or `TreeMap`, this affects whether the data structure treats keys as duplicates. If compatibility with `Set`/`Map` semantics under `equals` is required, design the comparator to be consistent with `equals`.

Example comparing only by length:

~~~java
Comparator<String> byLength =
    (a, b) -> Integer.compare(a.length(), b.length());
~~~

`byLength.compare("cat","dog") == 0`, yet `"cat".equals("dog")` is `false`. If you insert both into a `TreeSet` using `byLength`, the set treats them as duplicates in ordering and keeps only one representative element. That is a consequence of the comparison rule, **not a bug in the lambda**.

**Do not mutate state that alters comparison criteria while an element resides in an ordering-based data structure**, especially inside `TreeSet` or `TreeMap`. Mutating keys can break the data structure's expected ordering behavior.

### `null` and `Comparator`

A comparator calling `left.length()` does not handle `null`. If data can be null and nulls should come first, Java 8 provides:

~~~java
Comparator<String> nullFirstByLength =
    Comparator.nullsFirst(Comparator.comparingInt(String::length));
~~~

This snippet is illustrative; it requires importing `Comparator` and placing it in a valid declaration context. `Comparator.nullsLast(...)` places nulls last. Note that `List.of` on JDK 9+ disallows null elements, whereas many other list sources may allow them; verify actual data conditions before choosing a rule.

## 10. Same lambda, different type contexts

### 10.1 No free-standing lambda when a target type is missing

Invalid:

~~~java
// Object job = () -> System.out.println("Chạy");
~~~

This line is commented out because `Object` is not a functional interface. A lambda is accepted only in a context compatible with a functional interface.

Correct form:

~~~java
Runnable job = () -> System.out.println("Chạy");
Object stored = job;
~~~

Here `stored` holds an object already created under the `Runnable` target type; `Object` cannot directly serve as the target type when creating the lambda.

### 10.2 The SAM's parameter count dictates syntax

| Expression | `Runnable` | `Callable<String>` | `Comparator<String>` |
| --- | --- | --- | --- |
| `() -> System.out.println("OK")` | Valid | Invalid (does not return `String`) | Invalid (missing two parameters) |
| `() -> "OK"` | Invalid | Valid | Invalid |
| `(a,b) -> a.compareTo(b)` | Invalid | Invalid | Valid |
| `() -> { return "OK"; }` | Invalid | Valid | Invalid |
| `() -> { System.out.println("OK"); }` | Valid | Invalid (does not return `String`) | Invalid |

Note: `Runnable` can accept a **method-invocation expression** that returns a value when used as a statement in certain void-compatible contexts; that does not give `run()` a return type other than `void`. For example, `() -> someList.size()` can be compatible with `Runnable` because a method call is a *statement expression*; its return value is discarded. Conversely, the **string literal** `() -> "OK"` is not a valid statement expression for a void body.

This matters when reading overloaded method calls accepting multiple functional interfaces: sometimes you must state the target type explicitly so both readers and the compiler understand your intent.

### 10.3 Disambiguating overloads with an intermediate variable

Suppose there are two overloads:

~~~java
void submitWork(Runnable task) { /* ... */ }
void submitWork(java.util.concurrent.Callable<String> task) { /* ... */ }
~~~

These are merely illustrative declarations for a class; **not a standalone runnable program**. Rather than relying on intricate inference rules when passing a lambda directly, you can write:

~~~java
Runnable log = () -> System.out.println("Đã ghi");
java.util.concurrent.Callable<String> load = () -> "Dữ liệu";

submitWork(log);  // Selects the Runnable overload.
submitWork(load); // Selects the Callable<String> overload.
~~~

Intermediate variables make the contract explicit. Certain lambdas compatible with multiple targets can make overloaded calls ambiguous or resolve to a different overload than a beginner expects. Inspect the specific compiler message and declare the exact type rather than guessing from parameter count alone.

### 10.4 Declaring parameter types explicitly when needed

With `Comparator<String>`, Java normally infers both parameter types:

~~~java
Comparator<String> leftFirst =
    (a, b) -> a.compareTo(b);
~~~

You can write them explicitly:

~~~java
Comparator<String> explicit =
    (String a, String b) -> a.compareTo(b);
~~~

Do not mix `(String a, b) -> ...` because the two parameters are not uniformly explicitly typed or inferred. Choosing clear variable names like `left` and `right` is often easier to read than `a` and `b` in complex comparators.

## 11. Method references also need a target type

The `::` syntax is a **method reference**, which can replace a lambda when an existing method matches the SAM signature. Like lambdas, method references require a target type context:

~~~java
Runnable printLine = System.out::println;
java.util.concurrent.Callable<Double> randomValue = Math::random;
Comparator<String> natural = String::compareTo;
~~~

These three lines are example declarations in an appropriate context (`Comparator` requires an import). Correspondingly:

- `System.out::println` selects the zero-parameter overload when the target type is `Runnable`: it calls `println()`, returning `void`.
- `Math::random` matches `Callable<Double>`: no parameters, returning `double` boxed into `Double`.
- `String::compareTo` can serve as an unbound instance method reference for two strings: the first parameter is the receiver of the call, the second parameter is the argument, and the result is `int`.

The example `Comparator.comparingInt(String::length)` illustrates a one-parameter method reference; the target type inside `comparingInt` is a functional interface extracting an `int` key. Do not deduce parameter count from `::` alone; check the target interface signature and how the receiver is bound.

A method reference cannot always replace a lambda—for example, when you need extra conditions, multiple operations, or exception handling inside a block. Choose whichever form is clearer to readers.

## 12. Choosing the right target type in real problems

**Case 1 — Perform an action needing no return value:** choose `Runnable` if the API takes `Runnable`. Your code runs when the API calls `run()`. If you merely call `run()` directly, it is a synchronous call on the current thread.

**Case 2 — Obtain a computed result from a task that may run on an executor:** choose `Callable<V>`; use `Future<V>` to wait for or retrieve the result. Choosing the executor, timeout mechanism, and error handling is the responsibility of execution design, not something lambda syntax decides on its own.

**Case 3 — Define a sort order:** choose `Comparator<T>`; return an integer whose sign expresses the ordering relation. Prefer utilities like `comparing`, `comparingInt`, `thenComparing`, `reversed`, `nullsFirst`, and `nullsLast` when they express the requirement clearly.

**Case 4 — An API requires a different capability:** do not force these three interfaces when the true contract is `Supplier<T>`, `Consumer<T>`, `Function<T,R>`, `Predicate<T>`, `BiFunction<T,U,R>`, and so on. The SAM's parameter count and return type are always the right selection criteria.

When a method accepts `Runnable`, writing `() -> ...` does not turn it into a `Callable`. When a method accepts `Comparator`, you cannot return `boolean` just because "a less than b" looks simpler.

## 13. Common errors and how to fix them

| Error | Cause | Resolution |
| --- | --- | --- |
| Assigning `() -> 42` to `Runnable` | A value-returning literal violates `void run()` | Use `Callable<Integer>` or `Supplier<Integer>` |
| Assigning `() -> { System.out.println("Hi"); }` to `Callable<String>` | Missing `String` result on normal completion path | Add `return "..."` or choose `Runnable` |
| Assigning `(a,b) -> a > b` to `Comparator<Integer>` | `compare` must return `int`, not `boolean` | `(a,b) -> Integer.compare(a,b)` |
| Assigning `() -> ...` to `Comparator` | SAM requires two parameters | Write `(left,right) -> ...` |
| Writing `(a,b) -> a-b` to compare `int` | Can overflow and invert ordering | Use `Integer.compare(a,b)` |
| Thinking `Runnable.run()` starts a thread | Direct invocation runs on the current thread | Pass `Runnable` to an `Executor`/`Thread` when actually needed |
| Thinking `Callable.call()` runs asynchronously | `Callable` only describes a task | Use `ExecutorService.submit` to schedule it |
| Ignoring `Future.get()` when results or errors matter | Completion state is never observed | Retrieve the `Future` and handle the result/exceptions properly |
| Throwing `IOException` directly from `Runnable` | `run()` disallows checked exceptions | Handle inside the body or pick a `Callable` with the right contract |
| Using a comparator that changes over time | Violates ordering consistency | Use stable keys and a comparator with clear rules |
| Using a single-field comparator in `TreeSet` while expecting all `equals`-distinct values to stay | `compare == 0` is treated as duplicate by `TreeSet` | Add an appropriate tie-breaking criterion |
| Reading only the lambda while ignoring the target type | Missing parameter/result information | Read the SAM signature or declare the interface variable explicitly |

## 14. Practice exercises with answers

**Exercise 1 — Predict target types and results.**

~~~java
Runnable r = () -> System.out.println("A");
java.util.concurrent.Callable<String> c = () -> "B";
java.util.Comparator<String> order = (x, y) -> x.compareTo(y);
~~~

This is an illustrative snippet inside a method. Question: how many parameters do the three lambdas take and what do they return? **Answer:** `Runnable`: 0 and `void`; `Callable<String>`: 0 and `String`; `Comparator<String>`: 2 `String` parameters and `int`. Creating these variables does not print `A` or return `B` by itself; the SAM must be called or passed to an appropriate API.

**Exercise 2 — Fix the `Comparator` bug.** Replace `(a,b) -> a-b` with a safe comparison for two `Integer` values. **Answer:** `(a,b) -> Integer.compare(a,b)`. To sort strings by length, use `Comparator.comparingInt(String::length)`, optionally chaining `thenComparing(Comparator.naturalOrder())` to distinguish strings of equal length.

**Exercise 3 — Pick the interface.** A task returns the count of records and may throw `IOException`, then is submitted via `ExecutorService.submit`. Should you use `Runnable` or `Callable<Integer>`? **Answer:** `Callable<Integer>` because a return value and checked-exception contract are needed; `Future<Integer>.get()` receives the value or an `ExecutionException` if the task fails.

**Exercise 4 — Distinguish execution timing.** Given `Runnable r = () -> log();`, which statement starts a new thread: `r.run()`, `new Thread(r).start()`, or just declaring `r`? **Answer:** `new Thread(r).start()` requests creating and starting a new thread; `r.run()` merely invokes the method on the current thread; declaring `r` does not run the body at all. In real applications, an executor with proper resource management is usually preferred over spawning unbounded threads manually.

**Exercise 5 — Check parameter count.** Is `Comparator<String> c = (x) -> x.length();` valid? **Answer:** No, because `compare(String,String)` takes **two** arguments. A single-`String`-parameter lambda returning `int` can fit `ToIntFunction<String>` or `Function<String,Integer>`, but not `Comparator<String>`.

## Key takeaways

- `Runnable` → `() -> ...`, SAM `void run()`: **zero parameters, no return value**.
- `Callable<V>` → `() -> ...`, SAM `V call() throws Exception`: **zero parameters, returns `V`, may throw checked exceptions**.
- `Comparator<T>` → `(left, right) -> ...`, SAM `int compare(T,T)`: **two parameters and an `int` result expressing ordering**.
- Lambdas/method references need a **target type** for type inference and compatibility checking; matching parameter count alone is not enough to treat two interfaces as sharing a contract.
- Calling `run()` or `call()` directly runs on the calling thread. Only a scheduling mechanism such as `ExecutorService` determines how a task is executed.
- A valid `Comparator` must define a consistent ordering rule. Use `Integer.compare` and clear comparator combinators; watch out for the impact of `compare == 0` on tree-based structures.

Whenever you encounter a lambda in real code, start by asking **"Which method of the target interface is being implemented?"**. From there, understanding its parameters, result, exceptions, and usage rests on solid ground.
