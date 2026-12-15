# Supplier and On-Demand Value Provision in Java

## Learning objectives

In Java, there are times when we already know **how to create a value**, yet are unsure **when that value will actually be needed**. For example: computing an expensive fallback value, generating a new code on demand, building an error message only when an error occurs, or generating elements one by one for a data stream.

**Supplier<T>** in the **java.util.function** package is a functional interface for this scenario: it represents **a value provider that accepts no arguments**. Instead of passing an eagerly computed value right away, we can pass the recipe for creating it and let the receiver decide when to invoke it.

After this lesson, you will understand the signature and how to write a Supplier, distinguish **lazy evaluation** from **memoization**, use Supplier with Optional, Stream, and error-reporting APIs, and recognize limitations regarding exceptions, mutable data, and thread safety. These concepts still apply on modern JDKs; complete examples use syntax and APIs from Java 8 and run on JDK 8 or later.

## 1. What is Supplier?

The standard interface is conceptually declared as follows:

~~~java
@FunctionalInterface
public interface Supplier<T> {
    T get();
}
~~~

This is a **signature description** of the standard interface, not a file to create yourself in an application. When writing programs, import **java.util.function.Supplier**.

There are three core characteristics:

1. **Takes no arguments:** its functional method is **get()**, so lambdas have the form **() -> ...**.
2. **Returns T:** T is the type of value returned by calling get(), such as **Supplier<String>**, **Supplier<Integer>**, or **Supplier<List<String>>**.
3. **No caching guarantee:** each call to get() may create a new value, return the same value, read current state, or cause side effects. The Supplier contract does not dictate that on its own.

Examples:

~~~java
Supplier<String> greeting = () -> "Xin chào";
Supplier<Integer> answer = () -> 42;
Supplier<StringBuilder> freshBuilder = () -> new StringBuilder();
~~~

These are **illustrative snippets** requiring Supplier to be imported and placed inside an appropriate method or class. The first Supplier always returns a string with the same content; the second returns 42 (boxed to Integer); the last creates a new StringBuilder object on every call.

**Creating the lambda does not invoke its body.** Only when executing **greeting.get()**, **answer.get()**, **freshBuilder.get()**, or when an API accepting a Supplier actively calls get(), does the work happen.

### Timeline model

~~~text
Create Supplier       Pass Supplier to consumer       Consumer calls get()
      |                          |                             |
      v                          v                             v
() -> createValue   hold recipe, value not needed yet   execute createValue()
                                                               |
                                                               v
                                                        receive result T
~~~

This timeline explains the **capability for deferral**, without promising that Java will automatically optimize invocation timing. The authority to decide whether to call, and how many times to call, belongs to the **consuming code**.

## 2. Difference between passing a value and passing how to create a value

Consider two method call styles:

~~~java
String direct = buildDefault();
String lazy = useDefaultIfNeeded(input, () -> buildDefault());
~~~

This is a usage sketch: **buildDefault()** and **useDefaultIfNeeded(...)** must be defined in a full context. On the first line, buildDefault() runs immediately to initialize the variable direct. On the second line, **() -> buildDefault()** describes how to produce the value; buildDefault() will run if and only if **useDefaultIfNeeded** calls get() on the passed Supplier.

Example implementation of a small API:

~~~java
static String useDefaultIfNeeded(
        String input,
        java.util.function.Supplier<String> fallback) {
    return input != null ? input : fallback.get();
}
~~~

This snippet is only an **illustrative method** to be placed inside a class. If input is non-null, the branch containing fallback.get() does not execute, thus avoiding computing the fallback value. If input is null, the method asks the Supplier to provide a string.

**Distinguish two concepts:**

- **Lazy evaluation:** deferring execution of a computation until it is needed.
- **Memoization (caching):** after executing once, storing the result so subsequent requests reuse it.

A Supplier can be lazy yet **not** memoized: every get() recomputes. If you want it to compute at most once, you must add a caching mechanism or use an API with an explicit memoization contract. Do not infer that "Supplier = initialize once".

## 3. Complete example: a Supplier runs when called and can run multiple times

Create the file **SupplierBasicsDemo.java**:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class SupplierBasicsDemo {
    public static void main(String[] args) {
        AtomicInteger calls = new AtomicInteger(0);

        Supplier<String> codeGenerator = () -> {
            int sequence = calls.incrementAndGet();
            System.out.println("Tạo lần " + sequence);
            return "Mã-" + sequence;
        };

        System.out.println("Chưa gọi: " + calls.get());
        System.out.println("Lần 1: " + codeGenerator.get());
        System.out.println("Lần 2: " + codeGenerator.get());
        System.out.println("Đã gọi: " + calls.get());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 SupplierBasicsDemo.java
java SupplierBasicsDemo
~~~

Exact output:

~~~text
Chưa gọi: 0
Tạo lần 1
Lần 1: Mã-1
Tạo lần 2
Lần 2: Mã-2
Đã gọi: 2
~~~

**What to observe:** the line declaring codeGenerator **prints nothing and does not increment calls**. The first get() generates code 1, and the second generates code 2. A Supplier can hold state via an object captured by the lambda; here AtomicInteger is used so incrementing the counter is atomic if multiple threads are added later, though the current example calls it sequentially.

Not every Supplier produces different results. For example **() -> "OK"** typically returns the same string content on each call; **() -> new Object()** creates a new object; **() -> System.currentTimeMillis()** reads the time at invocation. Look at the **lambda body** and the API contract rather than guessing from the Supplier name.

## 4. How do Supplier, Runnable, Callable, and Function differ?

These functional interfaces all describe behavior, yet their purposes and signatures differ:

| Interface | Functional method | Parameters | Result | Typical usage |
| --- | --- | --- | --- | --- |
| **Supplier<T>** | T get() | 0 | T | Supply a value when needed |
| **Runnable** | void run() | 0 | No value | Perform an action |
| **Callable<V>** | V call() throws Exception | 0 | V | Task with a result and a checked exception contract |
| **Function<T,R>** | R apply(T input) | 1 | R | Transform input into output |

**Supplier<T> is not Runnable:** a lambda **() -> 42** fits Supplier<Integer>, but does not fit Runnable because literal 42 does not form a valid void body.

**Supplier<T> is not Function<T,R>:** Function needs one argument; Supplier needs none. If input must be passed to produce a result, Function usually expresses the contract better. For instance **name -> "Xin chào " + name** is a Function<String,String>, not a Supplier<String>.

**Supplier<T> is not Callable<V>:** both can return a value with zero arguments, yet **Callable.call()** declares **throws Exception**, whereas **Supplier.get()** does not declare checked exceptions. Callable commonly appears in task APIs like ExecutorService.submit(Callable), whereas Supplier appears when an API wants to defer obtaining a value.

**Supplier does not create threads or run asynchronously on its own.** Calling **get()** executes directly on the calling thread, just like a normal method. If execution on an executor is required, an explicit scheduling API is needed—for instance CompletableFuture.supplyAsync(Supplier) uses Supplier as the value source while relying on that API's asynchronous execution mechanism.

## 5. Optional.orElse and Optional.orElseGet: classic on-demand provision

**Optional<T>** represents the possibility of having or lacking a value. Two methods are very easy to confuse:

- **orElse(T other):** takes an already computed value of type T. The argument expression is evaluated before orElse is called.
- **orElseGet(Supplier<? extends T> supplier):** takes a recipe for creating the fallback value and **only calls supplier.get() when the Optional is empty**.

When the fallback value is costly, has side effects, or is only valid when truly needed, orElseGet is usually more appropriate.

Create the file **OptionalFallbackDemo.java**:

~~~java
import java.util.Optional;

public class OptionalFallbackDemo {
    private static String createFallback() {
        System.out.println("Đã tạo giá trị dự phòng");
        return "Khách";
    }

    public static void main(String[] args) {
        Optional<String> present = Optional.of("An");

        System.out.println(
            "orElse có giá trị: " + present.orElse(createFallback()));

        System.out.println(
            "orElseGet có giá trị: " +
            present.orElseGet(OptionalFallbackDemo::createFallback));

        Optional<String> empty = Optional.empty();

        System.out.println(
            "orElseGet rỗng: " +
            empty.orElseGet(OptionalFallbackDemo::createFallback));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 OptionalFallbackDemo.java
java OptionalFallbackDemo
~~~

Exact output:

~~~text
Đã tạo giá trị dự phòng
orElse có giá trị: An
orElseGet có giá trị: An
Đã tạo giá trị dự phòng
orElseGet rỗng: Khách
~~~

Explanation:

1. Even though present holds "An", the expression **createFallback()** inside **orElse(createFallback())** still executes first, so the fallback creation message appears.
2. With **orElseGet(OptionalFallbackDemo::createFallback)**, since the Optional already has a value, the Supplier is not called.
3. With Optional.empty(), **orElseGet** calls the Supplier once to obtain "Khách".
4. **OptionalFallbackDemo::createFallback** is a **method reference** compatible with Supplier<String>: the method takes no arguments and returns String.

**Do not conclude orElse is always wrong:** if the fallback value is a literal or already available, like **optional.orElse("Chưa có")**, that style is very clear and incurs no significant cost. Base the choice on how the value is produced, not just the method name.

If **orElseGet** is called on an empty Optional and the Supplier returns null, the result of orElseGet can be null; Supplier's signature itself does not forbid null. This differs from some other APIs whose contracts reject null.

### Optional.orElseThrow with an exception-creating Supplier

Since Java 8, Optional also has the overload **orElseThrow(Supplier<? extends X> exceptionSupplier)**, creating the exception only when the Optional is empty. Illustrative example:

~~~java
String user = optionalUser.orElseThrow(
    () -> new IllegalStateException("Không tìm thấy người dùng"));
~~~

This is an **illustrative snippet**, assuming optionalUser is a previously declared Optional<String>. If the value exists, the lambda is not called. If empty, the Supplier creates the exception object for the method to throw. Distinguish between a Supplier returning a **Throwable object** in this API context versus **Supplier.get() itself throwing a checked exception**, which is not allowed by the normal Supplier signature.

## 6. Stream.generate: producing elements as the stream needs them

**Stream.generate(Supplier<T>)** uses a Supplier to generate elements for a sequential, unordered Stream with potentially infinite elements. Creating the Stream does not necessarily generate elements yet: intermediate operations on a Stream are lazy, and work typically occurs when a terminal operation runs.

Complete example **StreamSupplierDemo.java**:

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StreamSupplierDemo {
    public static void main(String[] args) {
        AtomicInteger sequence = new AtomicInteger(0);

        Supplier<String> nextItem =
            () -> "item-" + sequence.incrementAndGet();

        Stream<String> stream = Stream.generate(nextItem);
        System.out.println("Trước thao tác cuối: " + sequence.get());

        List<String> items = stream
            .limit(3)
            .collect(Collectors.toList());

        System.out.println("Danh sách: " + items);
        System.out.println("Số lần tạo: " + sequence.get());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 StreamSupplierDemo.java
java StreamSupplierDemo
~~~

Output:

~~~text
Trước thao tác cuối: 0
Danh sách: [item-1, item-2, item-3]
Số lần tạo: 3
~~~

Here **Stream.generate(nextItem)** has not called the Supplier yet; then the sequential pipeline **limit(3).collect(...)** requests exactly three elements, so the Supplier runs three times. Remember that Stream.generate can produce an **unbounded** source; using a terminal operation that consumes everything without a stopping condition can prevent the program from terminating.

In parallel stream processing, the order and invocation count of the source function can be affected by execution scheduling; never rely on side effects or numbering order to reason about the correctness of a parallel pipeline. In the example above, the pipeline is kept sequential so the demonstrated output is deterministic.

**Stream.generate vs. Stream.iterate:** generate obtains each element from a parameterless Supplier; iterate builds an element based on the previous element. When elements are independent or need to be produced on demand, generate can fit better; when there is a progression rule from the previous element, iterate expresses the relationship clearly.

## 7. Supplier helps construct error messages on demand

Real-world applications often need error messages whose contents are costly to concatenate or compute. **Objects.requireNonNull(T obj, Supplier<String> messageSupplier)** has existed since Java 8 and only needs the message if obj is null.

Create the file **LazyErrorMessageDemo.java**:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

public class LazyErrorMessageDemo {
    public static void main(String[] args) {
        Supplier<String> errorMessage = () -> {
            System.out.println("Đang tạo thông báo lỗi");
            return "Tên không được null";
        };

        String name = Objects.requireNonNull("Lan", errorMessage);
        System.out.println("Tên hợp lệ: " + name);

        try {
            Objects.requireNonNull(null, errorMessage);
        } catch (NullPointerException ex) {
            System.out.println("Lỗi: " + ex.getMessage());
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 LazyErrorMessageDemo.java
java LazyErrorMessageDemo
~~~

Exact output:

~~~text
Tên hợp lệ: Lan
Đang tạo thông báo lỗi
Lỗi: Tên không được null
~~~

The Supplier does not run on the `"Lan"` check because the object is valid. When checking null, requireNonNull calls get() to fetch the message, then throws NullPointerException with the supplied message. In application code, error messages should be clear and should not introduce unwanted side effects, since the root exception must remain the priority when debugging.

Some JDK logging APIs also accept Supplier<String> to defer message construction; check the specific API documentation because not every logging overload defers content. For example, a string expression evaluated before calling the logger will not become lazy just because it is then passed into a method.

## 8. On-demand provision does not mean memoization

Distinguish three policies:

| Policy | Computation time | When called multiple times |
| --- | --- | --- |
| Eagerly computed value | Before passing | Reuses existing result |
| Regular Supplier | When consumer calls get() | May recompute on **every call** |
| Memoized Supplier | First time value is needed | Typically returns cached result after the first time |

For instance **Supplier<String> generator = () -> expensiveCall();** does not guarantee expensiveCall() runs only once. If caching is needed, the API or developer must clearly define the cache policy, handling of null values, exceptions, and concurrent access.

### Complete example: a Supplier that initializes only once

Create the file **MemoizedSupplierDemo.java**:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class MemoizedSupplierDemo {
    private static <T> Supplier<T> memoize(Supplier<T> original) {
        return new Supplier<T>() {
            private boolean initialized;
            private T cached;

            @Override
            public synchronized T get() {
                if (!initialized) {
                    cached = original.get();
                    initialized = true;
                }
                return cached;
            }
        };
    }

    public static void main(String[] args) {
        AtomicInteger creations = new AtomicInteger();

        Supplier<String> value = memoize(() -> {
            creations.incrementAndGet();
            System.out.println("Tạo giá trị");
            return "Sẵn sàng";
        });

        System.out.println("Chưa dùng: " + creations.get());
        System.out.println("Lần 1: " + value.get());
        System.out.println("Lần 2: " + value.get());
        System.out.println("Đã tạo: " + creations.get());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 MemoizedSupplierDemo.java
java MemoizedSupplierDemo
~~~

Output:

~~~text
Chưa dùng: 0
Tạo giá trị
Lần 1: Sẵn sàng
Lần 2: Sẵn sàng
Đã tạo: 1
~~~

In this example, the memoization mechanism resides in the **anonymous class** returned from the memoize method, not in the Supplier interface itself. The get() method uses **synchronized** so two threads cannot initialize concurrently and to ensure visibility of cached after initialization. The initialized flag separates "already computed" from the cached value, so a null result can still be distinguished from the uninitialized state.

If **original.get() throws an error** before assigning initialized = true, the next call will retry. That is a **specific policy** of this example, not a universal contract for all caches. In real systems, you also need to consider cache lifecycle, refresh timing, errors, recursion during initialization, and resource retention.

The example uses an anonymous class to illustrate that Supplier is just a **contract type**; the implementation can be a lambda, method reference, or a class. Not every Supplier has to be written as a lambda.

## 9. Things to watch out for when designing Suppliers

### 9.1. No guarantee of purity or absence of side effects

Supplier takes no parameters yet can still read the clock, object state, environment, make network calls, generate random numbers, or write logs. Having no input parameters does not mean "always returns the same value".

Distinguish between **a Supplier describing value-creation behavior** and **the supplied value**. A Supplier reading the current time can return different results across two calls; a Supplier capturing an effectively final local variable can still read the mutable object that the variable points to.

### 9.2. No automatic thread safety

A Supplier may be called by multiple threads, yet the Supplier interface **is not automatically synchronized**. If the body uses shared mutable data, protect it properly. For example **AtomicInteger.incrementAndGet()** is atomic; incrementing a shared int variable with **counter++** does not become safe just by being placed inside a lambda.

Developers must also check whether the object returned by a Supplier is shared. **() -> new ArrayList<>()** creates a new list on each call; **() -> sharedList** returns the same sharedList reference; the two choices differ in ownership and mutation safety.

### 9.3. Takes no arguments and has no checked exceptions in its signature

Supplier.get() does not declare **throws IOException** or other checked exceptions. If the inside needs to call an API throwing a checked exception, handle it inside the lambda, or define another functional interface with a suitable exception contract. Do not wrap every error in RuntimeException indiscriminately, losing information or making error handling hard to control.

If producing the value **needs a parameter** from the caller, consider **Function<T,R>**; if a result with a checked exception contract is needed, consider **Callable<V>**. Choosing the right interface makes the code communicate intent clearly.

### 9.4. Controlling null values

Supplier<T> can return null. However, each API using a Supplier may have its own rules about null. For example Optional.of(...) does not accept null, whereas Optional.orElseGet(...) can return null if the Supplier returns null. Do not deduce from type T that the value is never null.

### 9.5. Do not use Supplier for every computation

If a value is already available or very simple to compute, passing it directly is usually easier to understand. Supplier only provides benefits when **deferring execution**, avoiding unnecessary computation, or describing how data is supplied as part of an API contract.

If deferred too long, data may no longer be the same as when the Supplier was created. Explicitly decide whether you want the **value at request time** or a **snapshot at configuration time**.

### 9.6. Do not assume get() is called only once

An API accepting a Supplier may call get() **0, 1, or many times** depending on that API's contract. Optional.orElseGet calls it when a value is missing; Stream.generate can call it many times; an API you write might call it twice. If logic depends on invocation count or side-effect order, read the specific execution contract.

For Suppliers creating lifecycle-managed resources such as connections, I/O streams, or file handles, merely supplying the resource is not enough. You must clearly define who owns it, who closes it, and when it closes. Do not turn Supplier into a resource-lifecycle manager without a clear contract.

## 10. Related modern Java APIs

Supplier principles are not obsolete on newer JDKs. Notable APIs to know:

- **Optional.orElseGet(Supplier<? extends T>)**: Java 8; creates fallback only when value is absent.
- **Optional.orElseThrow(Supplier<? extends X>)**: Java 8; creates exception only when Optional is empty.
- **Stream.generate(Supplier<T>)**: Java 8; generates values for a stream as the pipeline requests them.
- **Objects.requireNonNull(T, Supplier<String>)**: Java 8; builds the error message only on null.
- **CompletableFuture.supplyAsync(Supplier<U>)**: Java 8; schedules value-producing work asynchronously using an appropriate executor; asynchronous execution comes from **supplyAsync**, not from Supplier.
- **Objects.requireNonNullElseGet(T, Supplier<? extends T>)**: available since Java 9; provides a fallback value when the input object is null, and by API contract the fallback result must not be null. Do not use this method if the project must compile on JDK 8.

The goal of this lesson is to understand Supplier as a general mechanism, so when using modern APIs check precisely **when the API calls get()**, **whether it accepts null**, **whether it uses an executor**, and **whether it caches the result**. A common interface does not impose the same policy on every API.

## 11. Common mistakes and fixes

| Statement or code | Issue | How to fix |
| --- | --- | --- |
| **Supplier<String> s = "A";** | "A" is a String value, not a Supplier behavior | **Supplier<String> s = () -> "A";** |
| **Supplier<Integer> s = x -> x + 1;** | Supplier.get() takes no arguments | Use **Function<Integer,Integer>** |
| **Supplier<String> s = () -> { System.out.println("A"); };** | Missing String return on normal completion path | Add **return "A";** or use Runnable |
| Assuming creating a Supplier already runs the computation | Lambda only describes the behavior | Call get() or pass to an API that calls it |
| Assuming get() returns a cached result | Supplier has no memoization contract | Implement explicit memoization if needed |
| Using **orElse(expensive())** when fallback is only wanted if empty | The argument expensive() is evaluated eagerly | Use **orElseGet(() -> expensive())** |
| Using Stream.generate without a limit and collecting all elements | Source can generate infinite elements | Limit or add a clear termination condition |
| Throwing an unhandled IOException directly from Supplier | get() does not declare checked exceptions | Handle locally or choose a suitable interface |
| Assuming Supplier runs on a worker thread by default | get() runs directly on the calling thread | Async only happens when an API explicitly schedules it |
| Supplier uses shared data without synchronization | Risk of race condition under concurrent calls | Reduce shared state or use proper synchronization |
| Using Supplier to create connections and forgetting to close them | Unclear resource lifecycle | Define closing responsibility and error handling |
| Using Supplier to hide time-dependent calculations | Results can differ across invocations | Clarify requirement: fresh value or captured/cached value |

## 12. Practice exercises

**Exercise 1.** Write a Supplier<String> returning "Java" and explain why it must be written **() -> "Java"** rather than **x -> "Java"**. Hint: get() has 0 parameters.

**Exercise 2.** Given Optional.of("A") and an expensive() method that logs a message, predict the log count when running **orElse(expensive())** and **orElseGet(() -> expensive())**. Answer: the first line still calls expensive() once before passing to orElse; the second line does not call the Supplier because the Optional already has a value.

**Exercise 3.** Write a Supplier<Integer> using AtomicInteger to return 1, then 2, then 3 across three calls to get(). Explain why the variation lies in the lambda body rather than being defined by the Supplier interface.

**Exercise 4.** Given **Stream.generate(() -> "x").limit(4).collect(Collectors.toList())**, predict the list when run sequentially. Answer: **[x, x, x, x]**. Explain why declaring the Stream alone has not created the list yet.

**Exercise 5.** To compute a configuration the first time, reuse the old result afterward, and allow multiple threads to request concurrently, is writing just **Supplier<Config> config = () -> loadConfig();** enough? Answer: **no**; a properly protected initialization/memoization mechanism is needed, along with defined error handling, refresh, and lifecycle policies.

**Exercise 6.** If an API accepts **Supplier<String> fallback**, what guarantees the fallback is not called when the primary data is already present? Answer: **the logic and contract of the API receiving the Supplier**. Supplier itself does not decide when it is invoked.

## Key takeaways

**Supplier<T> is a functional interface with a parameterless method T get().** It represents **how to supply a value on demand**, allowing the consumer to defer value creation until needed. Calling regular get() does not imply single execution, automatic memoization, asynchronous execution, or automatic thread safety.

When reading an API that accepts a Supplier, ask: **who calls get(), when is it called, how many times is it called, can it return null or throw errors, and is the result cached?** These questions help you choose rightly between passing a value directly, an on-demand Supplier, and a memoized Supplier.
