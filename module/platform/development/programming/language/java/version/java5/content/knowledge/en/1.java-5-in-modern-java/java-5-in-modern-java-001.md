# Role of Java 5 in the Java Language and Standard Library

> **Scope:** Java 5 (J2SE 5.0) laid the foundation for writing Java with clear data types, easier maintainability, and greater safety in concurrent programming. This lesson focuses on **mechanisms that remain practical in modern Java**: generics, enums, annotations, the for-each loop, boxing/unboxing, varargs, the Collections Framework, Executor/Future, locks, atomics, and the Java Memory Model (JMM). Examples use modern Java syntax when appropriate; parts introduced after Java 5 will be explicitly pointed out.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why Java 5 is a turning point in the type system, library APIs, and concurrent programming.
2. Use generics, wildcards, enums, annotations, for-each, boxing, and varargs in the right context.
3. Choose data structures and utilities from the Java library that suit practical needs.
4. Organize concurrent work using `ExecutorService`, `Callable`, `Future` and understand their limitations.
5. Distinguish `synchronized`, `Lock`, atomic types, and *happens-before* relationships in the Java Memory Model.
6. Recognize the boundary between **foundations that appeared in Java 5** and **usage that was improved in later versions**.

## 2. What Did Java 5 Change?

Java 5 was released in 2004 under the name J2SE 5.0. Before and after this milestone, Java still had classes, interfaces, polymorphism, exceptions, and collections. The big difference is that Java 5 added several tools that help the compiler catch errors earlier, make APIs express intent more clearly, and standardize managing multiple threads.

| Foundation | Introduced or significantly changed since Java 5 | Why still needed in modern Java |
|---|---|---|
| **Generics** | Parameterized types, generic methods, wildcards | Compile-time type checking; the basis of collections and countless APIs |
| **Enhanced for** | Syntax `for (T x : source)`, `Iterable` interface | Traversing arrays and collections with readability and fewer index errors |
| **Enum** | Enumerated types with semantics and behavior | Representing a finite set of values more safely than loose strings/constants |
| **Annotation** | Metadata attached to source code, annotation declaration and processing | Supporting the compiler, testing, libraries/frameworks, and build/runtime processing |
| **Autoboxing / unboxing** | Automatic conversion between primitives and wrappers | Enabling numeric/boolean values in generics, though `null` and cost must be understood |
| **Varargs** | Variable-length parameter `T...` | Designing concise APIs for a varying number of arguments |
| **Collections Framework** | Added generics, `Queue`, `PriorityQueue`, `EnumSet`, `EnumMap` | Using data structures with clear types and the right purpose |
| **`java.util.concurrent`** | Executor, Future, concurrent collections, locks, atomics, high-level synchronization | Foundation of task execution, data sharing, and thread coordination |
| **Java Memory Model** | Updated memory rules per JSR 133 | Explaining *visibility*, *ordering*, *synchronization*, and correctness under concurrency |
| **Utility APIs** | `StringBuilder`, `Formatter`, `String.format`, `Scanner` | Still useful when building strings, formatting, or reading input data |

**Distinguishing history from current usage:** the diamond syntax `new ArrayList<>()` comes from Java 7; lambdas, Streams, `CompletableFuture`, and `removeIf` come from Java 8; `List.of` comes from Java 9; `var` for local variables comes from Java 10; virtual threads were standardized in Java 21. They can be combined with Java 5 foundations, but are not features introduced by Java 5.

## 3. Generics: Making Data Types Part of the API Contract

### 3.1. Parameterized Types and Compile-Time Checking

Generics allow expressing "a list containing `String`", "a map from code to quantity", or "a task returning `Integer`" directly in the type signature:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.HashMap;

List<String> emails = new ArrayList<>();
emails.add("dev@example.com");
// emails.add(123); // Lỗi biên dịch: phần tử phải là String

Map<String, Integer> inventory = new HashMap<>();
inventory.put("book", 12);
Integer quantity = inventory.get("book");
~~~

The main benefits are **detecting type errors early**, self-documenting the data contract in the API, and reducing manual casting. `List<String>` does not mean the JVM creates a separate class for string lists.

### 3.2. Type Erasure and Things to Remember

Java implements generics primarily via *type erasure*: type information is checked at compile time, while many type parameters are erased/converted to their corresponding bound type in the executable code. Therefore:

- You cannot write `new T()` based solely on the type parameter `T`; pass an object factory or `Supplier<T>` when needed.
- You cannot write `new List<String>[10]` because arrays and generics have different type rules; typically use `List<List<String>>`.
- You cannot check `value instanceof List<String>`; you can check `value instanceof List<?>` and then inspect elements if needed.
- Avoid using a **raw type** like `List` without type parameters in new code: it bypasses part of type checking and can lead to `ClassCastException`.
- Generics do not accept primitives as type arguments: use `List<Integer>`, not `List<int>`.

*Type erasure* does not mean all generic information disappears from every kind of metadata: some generic signatures can still be read via reflection. What does not exist is the JVM distinguishing `List<String>` and `List<Integer>` as two separate runtime classes.

### 3.3. Wildcards, Type Invariance, and the PECS Principle

`List<Integer>` **is not** a subtype of `List<Number>`. If that were allowed, code could add a `Double` to a list that only accepts `Integer`.

Two common wildcards:

| Type | What can be done safely? | Purpose |
|---|---|---|
| `List<? extends Number>` | Read elements as `Number`; cannot add new `Integer`/`Double` | **Producer**: data source providing values |
| `List<? super Integer>` | Add `Integer`; read out as `Object` if exact type is unknown | **Consumer**: destination receiving values |

That is the **PECS — Producer Extends, Consumer Super** principle. Example of a method that copies by *appending* to a destination list:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class GenericCopyExample {
    static <T> void appendAll(
            List<? super T> destination,
            Iterable<? extends T> source) {
        for (T item : source) {
            destination.add(item);
        }
    }

    public static void main(String[] args) {
        List<Integer> inputs = Arrays.asList(1, 2, 3);
        List<Number> numbers = new ArrayList<>();
        appendAll(numbers, inputs);
        System.out.println(numbers); // [1, 2, 3]
    }
}
~~~

**When to use?** Use `T` when you need to relate data types among parameters, inputs, and results. Use `? extends T` for an API-level read-only source; `? super T` for a destination receiving values. Avoid adding wildcards to every signature if they do not help express the contract.

## 4. Enhanced for and `Iterable`: Traversing Data by Meaning

The for-each loop works with **arrays** and objects implementing `Iterable`. It expresses "process each element" without forcing the reader to focus on indices:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Map;

List<String> names = Arrays.asList("An", "Bình", "Chi");
for (String name : names) {
    System.out.println(name);
}

int[] scores = {8, 9, 10};
for (int score : scores) {
    System.out.println(score);
}

// Duyệt map qua tập các entry:
for (Map.Entry<String, Integer> entry : Map.of("a", 1, "b", 2).entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
~~~

`Map.of` in the example is a Java 9 API; the `for-each` construct and `Map.Entry` are used independently of the map creation API.

**Limitations to remember:** for-each does not directly provide the index. Avoid modifying the structure of a collection (such as removing elements from an `ArrayList`) with `list.remove(...)` while inside a for-each loop because it typically causes `ConcurrentModificationException`. If the goal is filtering, `list.removeIf(predicate)` (Java 8+) is usually clearer; if step-by-step control is needed, use `Iterator` and `Iterator.remove()`. For-each does not automatically make operations on a collection thread-safe.

## 5. Enum: Modeling a Finite Set of States

`enum` is a type with predefined constants. Unlike character strings used as status codes, the compiler knows which values are valid; an enum can also have fields, constructors, methods, and can implement interfaces.

~~~java
public enum OrderStatus {
    NEW("Mới tạo"),
    PAID("Đã thanh toán"),
    SHIPPED("Đã giao vận");

    private final String displayName;

    OrderStatus(String displayName) {
        this.displayName = displayName;
    }

    public String displayName() {
        return displayName;
    }
}

// Dùng:
OrderStatus status = OrderStatus.PAID;
System.out.println(status.displayName());
~~~

When storing sets of enums, two specialized structures remain very useful:

~~~java
import java.util.EnumMap;
import java.util.EnumSet;

enum Permission { READ, WRITE, DELETE }

EnumSet<Permission> allowed = EnumSet.of(Permission.READ, Permission.WRITE);
boolean canWrite = allowed.contains(Permission.WRITE);

EnumMap<Permission, String> descriptions = new EnumMap<>(Permission.class);
descriptions.put(Permission.READ, "Được xem");
descriptions.put(Permission.WRITE, "Được sửa");
~~~

`EnumSet` represents a set of enum values, and `EnumMap` maps from enum keys to values. They provide a clear type contract and are usually more efficient than using general-purpose structures with enum keys.

**Applications:** business states, permissions, event types, priority levels, or closed sets of choices. Do not use enums for catalogs that change continuously according to data in a database or configuration.

## 6. Annotation: Structured Metadata

Annotations describe additional information attached to classes, methods, fields, parameters, etc. Common annotations such as `@Override`, `@Deprecated`, and `@SuppressWarnings` serve different purposes:

- `@Override` asks the compiler to check that a method actually overrides/implements according to the current language rules.
- `@Deprecated` marks an API as no longer recommended for new code; documentation should be checked to choose a replacement API.
- `@SuppressWarnings` disables a specific warning in a small scope with a reason; it should not be used to hide type errors.

You can declare a custom annotation with `@interface`, control where it can be attached with `@Target`, and control its retention with `@Retention`:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Audited {
    String action();
}

final class PaymentService {
    @Audited(action = "complete-payment")
    void complete() {
        // Thực thi nghiệp vụ.
    }
}
~~~

**Key point:** attaching `@Audited` **does not automatically write an audit log**. A component is needed to read the annotation (for example via reflection, an annotation processor, or a framework mechanism) and then execute the corresponding behavior. `RetentionPolicy.SOURCE` exists only in source code; `CLASS` is present in the class file but not available to runtime reflection by default; `RUNTIME` allows reading via reflection. Choose the processing time that matches the annotation's goal.

## 7. Autoboxing, Unboxing, and Varargs: Concise Syntax with a Cost

### 7.1. Primitives and Wrappers

Java 5 allows automatic conversion between primitive types and their corresponding wrapper classes, such as `int` ↔ `Integer`, `long` ↔ `Long`, `boolean` ↔ `Boolean`:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> scores = new ArrayList<>();
scores.add(10);              // Boxing: int -> Integer
int first = scores.get(0);   // Unboxing: Integer -> int

Integer optionalCount = null;
// int count = optionalCount; // Ném NullPointerException khi unboxing.
~~~

Practical rules:

1. **Primitives** are suitable for data that always has a value and frequent arithmetic computations. **Wrappers** are used when an API requires objects, generics, or needs to represent an absent value with `null`.
2. Compare wrapper values using `equals` (after handling `null` appropriately); avoid using `==` to infer whether two numeric values are equal because `==` on two objects checks reference identity.
3. In large loops, boxing/unboxing can create objects, increase allocations, or affect performance; choose types based on data characteristics and measure when needed.
4. Unboxing a `null` wrapper throws `NullPointerException` even though the syntax shows no method call.

### 7.2. Varargs: Variable-Length Parameters

Varargs allows declaring a method that accepts a varying number of arguments. The varargs parameter must be **at the end of the parameter list**, and inside the method it is an array:

~~~java
public class TotalExample {
    static long total(int... amounts) {
        long sum = 0;
        for (int amount : amounts) {
            sum += amount;
        }
        return sum;
    }

    public static void main(String[] args) {
        System.out.println(total());          // 0
        System.out.println(total(10, 20, 30)); // 60
        int[] batch = {7, 8};
        System.out.println(total(batch));      // 15
    }
}
~~~

Varargs is useful for utility APIs, formatting, logging, and operations with a small/varying number of arguments. Avoid overusing it if the quantity and data structure is already clearly a `Collection`. In particular, varargs with generic types can create *heap pollution* risks; unsafe operations with parameterized varargs arrays should be avoided.

### 7.3. Static Import

`import static` also appeared in Java 5. It allows calling frequently used static constants or methods without repeating the class name, for example `import static java.lang.Math.max;` and then calling `max(a, b)`. Only use it when the name's origin remains clear; importing too many static names can make code harder to read.

## 8. Collections Framework: A Consistent Type Contract

Java 5 **added generics to existing collection APIs** and introduced several additional structures. It is important to understand choosing structures by semantics, not just by habit:

| Need | Suitable API | Notes |
|---|---|---|
| Ordered list, accessed by index | `List<E>`, typically `ArrayList<E>` | Preserves order, allows duplicate elements |
| Set of unique values | `Set<E>`, typically `HashSet<E>` | Do not rely on `HashSet` iteration order |
| Key-based lookup | `Map<K,V>`, typically `HashMap<K,V>` | `Map` does not extend `Collection` |
| Queue processed by priority | `Queue<E>`, `PriorityQueue<E>` | `PriorityQueue` is priority-based, does not guarantee standard FIFO order |
| Set of enum elements | `EnumSet<E>` | Optimized for an enum value domain |
| Lookup table with enum keys | `EnumMap<K,V>` | Keys must belong to the same enum type |
| Workflow needing waiting/coordination | `BlockingQueue<E>` | Belongs to `java.util.concurrent`; supports blocking operations or capacity bounds |
| Map accessed by multiple threads | `ConcurrentHashMap<K,V>` | Supports concurrent operations; does not accept `null` keys/values |

Interfaces like `List`, `Set`, and `Map` remain the foundation of API design. When declaring variables, parameters, or return types, prefer the **appropriate interface** if implementation specifics are not needed:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> tasks = new ArrayList<>();
tasks.add("review");
tasks.add("build");
~~~

Data immutability is a separate decision: declaring a `final` variable does not make the `List` object immutable. APIs like `List.of` (Java 9+) create collections that do not allow modification; `Collections.unmodifiableList` provides a **view that disallows modification through the view**, but the underlying data can still change if another party holds a reference to the original collection.

Besides collections, `StringBuilder` remains the basic choice when concatenating many strings on a single thread; `String.format`/`Formatter` are useful for formatting; `Scanner` suits simple token-based input. Choose them according to current needs—there is no need to learn obsolete programming patterns just because they existed around the time of Java 5.

## 9. `ExecutorService`, `Callable`, `Future`: Organizing Concurrent Work

### 9.1. Separating "Task" from "Execution Thread"

`Executor` expresses a destination that receives work; `ExecutorService` adds lifecycle management, task submission, and result retrieval:

- `Runnable` represents a task that does not return a value.
- `Callable<V>` represents a task that returns `V` and may throw exceptions.
- `submit` submits a task and typically returns a `Future<V>`.
- `Future.get()` waits for the result; the timeout overload limits the waiting time.
- `cancel(true)` requests cancellation and allows interrupting the executing thread if appropriate; **it does not guarantee** the task will stop immediately.
- `shutdown()` stops accepting new work and allows already-accepted work to continue; **it does not automatically wait** for all tasks to finish.

~~~java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class FutureExample {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        Future<Integer> result = pool.submit(() -> 21 * 2);
        // Lambda ở trên có từ Java 8; ExecutorService/Future có từ Java 5.

        try {
            int answer = result.get(2, TimeUnit.SECONDS);
            System.out.println(answer); // 42
        } catch (TimeoutException e) {
            result.cancel(true);
            System.err.println("Tác vụ vượt thời gian chờ");
        } catch (InterruptedException e) {
            result.cancel(true);
            Thread.currentThread().interrupt(); // Khôi phục cờ interrupt.
        } catch (ExecutionException e) {
            throw new IllegalStateException("Tác vụ thất bại", e.getCause());
        } finally {
            pool.shutdown();
        }
    }
}
~~~

In real code, you must choose appropriate policies for awaiting termination, stopping tasks, and recording errors. `Future.get` is a blocking call; you should not wait indefinitely for a task that might hang. `Executors.newFixedThreadPool` is convenient for illustration but uses an unbounded task queue by default; systems receiving uncontrolled load should consider `ThreadPoolExecutor` with a bounded queue and an appropriate rejection policy.

### 9.2. From Java 5 to Modern Concurrency Models

Java 5 provides the **foundational contract** for tasks, results, cancellation, and lifecycle management. Later versions introduced other ways of organizing work:

| Situation | Tool you can choose today | Connection to Java 5 |
|---|---|---|
| A few background tasks, blocking results needed | `ExecutorService` + `Future` | Basic model from Java 5 |
| Need to chain asynchronous results | `CompletableFuture` (Java 8+) | Extends the idea of receiving results from tasks |
| Many independent blocking I/O tasks | Virtual threads (Java 21+) when appropriate | Still builds on Java's task and synchronization foundation |
| Need to protect shared data | `synchronized`, `Lock`, atomics, concurrent collections | JMM and the concurrency library still determine correctness |

There is no single optimal API for every case. Choose based on blocking characteristics, resource limits, cancellation mechanisms, result coordination needs, and operability.

## 10. Concurrency Tools That Still Matter

### 10.1. `ReentrantLock`: Explicit Locking

`ReentrantLock` provides capabilities such as `tryLock`, timed locking, or interruptible lock waiting. When using `lock()`, always release in `finally`:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class Balance {
    private final Lock lock = new ReentrantLock();
    private long amount;

    void deposit(long value) {
        if (value < 0) {
            throw new IllegalArgumentException("value phải không âm");
        }
        lock.lock();
        try {
            amount += value;
        } finally {
            lock.unlock();
        }
    }

    long current() {
        lock.lock();
        try {
            return amount;
        } finally {
            lock.unlock();
        }
    }
}
~~~

`synchronized` remains a good choice when protecting a short, simple section of code; `Lock` fits when extra control is needed. Both only work if **every access path to the shared state** follows the same synchronization convention.

### 10.2. Atomics: Updating a Single Variable Without Explicit Locks

Types in `java.util.concurrent.atomic` (such as `AtomicInteger`, `AtomicLong`, `AtomicReference`) provide atomic operations and methods like `compareAndSet`:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

final class Counter {
    private final AtomicInteger completed = new AtomicInteger();

    void markCompleted() {
        completed.incrementAndGet();
    }

    int completedCount() {
        return completed.get();
    }
}
~~~

`AtomicInteger.incrementAndGet()` is an atomic update operation, unlike `count++` on a `volatile` variable. However, **multiple individual atomic operations do not automatically form an atomic transaction**. If an invariant across multiple fields must be preserved, design appropriate locking, immutable objects, or synchronization mechanisms.

### 10.3. Concurrent Collections and Coordination Utilities

- `ConcurrentHashMap` suits multiple threads updating/reading a map; compound methods like `compute` or `computeIfAbsent` (APIs added later) support per-key operations. Do not assume a separate `containsKey` followed by `put` sequence is an atomic operation.
- `BlockingQueue` supports producer–consumer queues. Bounded-capacity implementations like `ArrayBlockingQueue` help express *backpressure*: producers may have to wait when the queue is full.
- `CountDownLatch` lets one or more threads wait for a set of events to complete; the latch is single-use.
- `Semaphore` limits the number of concurrent accesses to a resource.
- `CyclicBarrier` coordinates a group of threads meeting at a barrier point; use it only when the problem truly needs round-based synchronization.
- `CopyOnWriteArrayList` suits datasets with few writes and many reads; each write incurs the cost of copying the underlying structure.

Do not use a concurrent collection as a replacement for an entire concurrency design: the safety of **a single call** does not automatically guarantee the atomicity of **an entire business workflow**.

## 11. Java Memory Model (JMM): Why Concurrent Operations Succeed or Fail

The JMM defines how threads observe reads/writes to shared data, including **visibility**, **ordering**, and guarantees under synchronization. The revision from Java 5 (JSR 133) is the foundation for understanding modern Java concurrency behavior.

### 11.1. What Is *Happens-Before*?

When an action A *happens-before* B, the memory effects of A are guaranteed to be visible to B according to JMM rules. This is a **guarantee of ordering and visibility**, not merely an observation that "A appeared to run before B in wall-clock time".

Key relationships:

| Mechanism | Guarantee to remember |
|---|---|
| Program order within the same thread | Actions in program order create happens-before relationships |
| `synchronized` | Unlocking a monitor happens-before a subsequent lock on the same monitor |
| `Lock` | Lock/unlock mechanisms have memory effects equivalent to locking rules |
| `volatile` | A volatile write happens-before a subsequent volatile read of the same variable in synchronization order |
| `Thread.start()` | Actions before start are visible per the started thread's guarantee |
| Successful `Thread.join()` | Actions in the terminated thread happen-before continuation after join |
| `ExecutorService` and `Future` | Actions before task submission happen-before the task; actions in the task happen-before processing after receiving the result via `Future.get()` |
| `final` fields | Have special initialization/visibility rules when an object is properly constructed, without letting `this` escape in the constructor |

The *happens-before* relationship is transitive: if A happens-before B and B happens-before C, then A happens-before C.

### 11.2. `volatile` Solves Visibility, Not Every Form of Atomicity

~~~java
final class WorkerFlag {
    private volatile boolean running = true;

    void stop() {
        running = false;
    }

    void doWork() {
        while (running) {
            performOneUnit();
        }
    }

    private void performOneUnit() {
        // Một đơn vị công việc không chặn vô hạn.
    }
}
~~~

In this example, `volatile` lets the thread running `doWork()` see changes to the `running` flag. If the work can block for a long time, an appropriate interrupt/cancellation mechanism must also be added; checking a flag does not automatically wake up a call waiting on I/O or a lock.

Compare:

~~~java
private volatile int count;

void increment() {
    count++; // KHÔNG atomic: gồm đọc, cộng và ghi.
}
~~~

To let multiple threads safely increment a counter, use `AtomicInteger.incrementAndGet()` or protect the entire operation with `synchronized`/`Lock`. Using `volatile` on a reference also does **not** automatically make all mutable fields inside the referenced object thread-safe.

### 11.3. Why Are Race Conditions Dangerous?

Two threads modifying an unprotected variable at the same time can overwrite each other's updates or observe an inconsistent state. A program that works in low-concurrency tests can still fail in production because execution order and optimizations can differ.

To handle shared data, choose a clear strategy:

1. **Do not share mutable state** if unnecessary: pass immutable data or results via calls/tasks.
2. **One independent variable:** consider an atomic type.
3. **Multiple fields sharing an invariant:** use the same lock or a data structure with appropriate operations.
4. **Exchanging between producer/consumer:** use `BlockingQueue` or a synchronized exchange mechanism.
5. **Result of a task:** use `Future.get` and handle timeouts, cancellation, exceptions, and interruption.

## 12. Comprehensive Example: Task Statistics Using Java 5 Foundations

The following example combines a **generic collection**, **enum**, **for-each**, **`EnumMap`**, **`ExecutorService`**, **`Future`**, and **`AtomicInteger`**. It uses lambdas and diamond syntax for concise syntax on modern Java (lambdas belong to Java 8; diamond belongs to Java 7).

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public class Java5FoundationsDemo {
    enum Priority { NORMAL, HIGH }

    static final class Job {
        final String id;
        final Priority priority;

        Job(String id, Priority priority) {
            this.id = id;
            this.priority = priority;
        }
    }

    public static void main(String[] args) {
        List<Job> jobs = Arrays.asList(
                new Job("J01", Priority.NORMAL),
                new Job("J02", Priority.HIGH),
                new Job("J03", Priority.HIGH)
        );

        Map<Priority, Integer> byPriority = new EnumMap<>(Priority.class);
        for (Job job : jobs) {
            Integer previous = byPriority.get(job.priority);
            byPriority.put(job.priority, previous == null ? 1 : previous + 1);
        }

        AtomicInteger completed = new AtomicInteger();
        ExecutorService pool = Executors.newFixedThreadPool(2);
        List<Future<String>> outcomes = new ArrayList<>();

        try {
            for (Job job : jobs) {
                outcomes.add(pool.submit(() -> {
                    // Trong thực tế: thực hiện công việc của job.
                    completed.incrementAndGet();
                    return job.id + " (" + job.priority + ")";
                }));
            }

            for (Future<String> outcome : outcomes) {
                System.out.println("Done: " + outcome.get());
            }
            System.out.println("Counts: " + byPriority);
            System.out.println("Completed: " + completed.get());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            for (Future<String> outcome : outcomes) {
                outcome.cancel(true);
            }
        } catch (ExecutionException e) {
            for (Future<String> outcome : outcomes) {
                outcome.cancel(true);
            }
            throw new IllegalStateException("Job failed", e.getCause());
        } finally {
            pool.shutdown();
        }
    }
}
~~~

Reading the example layer by layer:

- `List<Job>` lets the compiler check the task type; no casting is needed during traversal.
- `Priority` ensures only defined priority levels exist; `EnumMap` clearly expresses the key type.
- `for-each` applies to the input list and the `Future` list.
- `ExecutorService` accepts the work; `Future<String>` describes a typed result.
- `AtomicInteger` ensures counter increments from different threads do not lose updates.
- `Future.get()` waits until each corresponding task finishes; the output printing order follows the `Future` list, not necessarily the actual completion order of the tasks.

Here, `byPriority` is built on a **single thread** before submitting work, so no separate synchronization mechanism is needed. If multiple threads update the map concurrently, you must redesign data ownership or choose an appropriate concurrent structure and operation. The example has a finite set of tasks; for a system serving continuous requests, you must add load limits, timeout handling, monitoring, and resource-closing policies.

## 13. What to Choose in Modern Java?

| When you need | Usually sensible choice | Mistake to avoid |
|---|---|---|
| API taking/returning typed collections | Generics with `List<T>`, `Map<K,V>`, wildcards when needed | Raw types, unchecked casts |
| Closed set of states | `enum`, `EnumSet`, `EnumMap` | Arbitrary strings as states everywhere |
| Metadata for tools/frameworks | Annotations with the right retention/target | Thinking attaching an annotation automatically generates behavior |
| Iterating element by element | For-each | Modifying list structure directly while iterating |
| Numeric data in generic collections | Wrappers with explicit `null` handling | Unboxing `null` or comparing objects with `==` |
| API with flexible argument count | Varargs in appropriate positions | Overusing unsafe generic varargs |
| Running finite tasks, needing results | `ExecutorService` + `Callable`/`Future` | Unbounded queues, not handling cancellation/interruption |
| Sharing a counter | `AtomicInteger`/`AtomicLong` | Using `volatile count++` |
| Preserving multiple related operations | `synchronized` or `Lock` | Assuming individual atomic operations form a transaction |
| Exchanging work across threads | `BlockingQueue` or higher-level abstractions | Building your own queue with unsynchronized reads/writes |
| Needing to verify data is safely published | Reasoning via JMM and *happens-before* | Relying on "tested it and it looked right" |

Do not confuse "old feature" with "no longer relevant knowledge". Generics, enums, annotations, and the JMM are still part of the Java language and library foundation currently in use. Newer APIs often **build on top of** these contracts or help express the same ideas at a higher level of abstraction.

## 14. Practice Exercises

**Exercise 1 — Typed Data Design.** Create an enum `TicketStatus` containing `OPEN`, `IN_PROGRESS`, `DONE`. Use `List<Ticket>` to store requests, `EnumMap<TicketStatus, Integer>` to count by status, and for-each to iterate. Explain why `Map<String, Object>` reduces the compiler's type-checking ability.

**Exercise 2 — PECS.** Write a generic method that appends values from a `List<Integer>` into a `List<Number>` without raw casting. Explain to yourself the roles of `? extends` and `? super` in the method signature.

**Exercise 3 — Running Concurrent Tasks.** Submit three `Callable<Integer>` tasks to an `ExecutorService`, read results via `Future<Integer>` with a timeout, and always call `shutdown()`. Handle `InterruptedException` by restoring the interrupt flag; handle `ExecutionException` by its root cause.

**Exercise 4 — Analyzing a Multithreaded Bug.** A class has `volatile int value` and a method `value++` called concurrently by multiple threads. Explain why the result may miss increments; fix it using `AtomicInteger` or a lock and reason using the JMM.

### Self-Check Questions

1. Why cannot `List<Integer>` be directly assigned to a `List<Number>` variable?
2. When should you choose an enum instead of a string?
3. Does an annotation execute logic by itself? What component is needed to process it?
4. In what situations can `Future.get()` block a thread? What happens if the task throws an exception?
5. Why does `volatile` not make `count++` atomic?
6. Which actions establish a happens-before relationship between a task submitted to an executor and the thread reading the result?

## 15. Key Takeaways

**Java 5 created a lasting foundation for modern Java across three layers:**

1. **Language and data types:** generics, enums, annotations, for-each, boxing, and varargs help express program contracts more clearly.
2. **Library and tasks:** typed collections, queues, `ExecutorService`/`Future`, locks, and atomics provide reusable building blocks.
3. **Correctness under concurrency:** the Java Memory Model and *happens-before* relationships explain when data can be safely observed across threads.

Mastering these mechanisms helps you read and understand both legacy Java code and modern Java code. Study the type contract, safety, and usage scope of each mechanism deeply, then use newer syntax and APIs when they solve the problem better.
