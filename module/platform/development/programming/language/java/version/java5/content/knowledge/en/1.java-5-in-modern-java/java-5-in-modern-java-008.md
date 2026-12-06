# Compiling and Practicing Java 5 Features on Supported JDKs

> **Chapter:** Java 5 in Modern Java  
> **Scope:** Practice lesson for features introduced in Java 5 that remain useful in modern Java development: generics, enums, annotations, for-each, autoboxing/unboxing, varargs, Collections, Executor/Future, locks, atomics, and the Java Memory Model.  
> **Principle:** Use a maintained JDK; learn only syntax, APIs, and practices that remain relevant. There is no need to install or run JDK 5.

## 1. Objectives and Environment

After this lesson, you can:

1. Check which JDK version is actually used for compiling and running.
2. Distinguish **the running JDK version**, **compilation compatibility level**, and **when a feature was introduced**.
3. Compile and run two complete programs using foundational features from Java 5.
4. Read compiler warnings and avoid common mistakes with generics, boxing, varargs, and multithreaded programming.
5. Understand why `volatile`, `AtomicInteger`, `ReentrantLock`, and `Future.get()` serve different synchronization needs.

### Choosing a JDK

At the time of writing (December 2026), **JDK 21 LTS** or **JDK 25 LTS** are suitable choices for practicing, provided you use a distribution still receiving security patches from its vendor. The examples below use standard APIs present in both versions. Support cycles, distribution terms, and update lifespans can vary by vendor; verify before deploying to production.

Open Terminal, PowerShell, or Command Prompt:

```text
java -version
javac -version
```

Both must execute and should point to **the same intended JDK**. If multiple Java versions are installed, check `JAVA_HOME` and `PATH`; on Windows you can use `where java` and `where javac`, while on macOS/Linux use `which java` and `which javac`.

**Important distinction:**

| Concept | Meaning in this lesson |
| --- | --- |
| Java 5 | Historical milestone of the features/APIs being studied; not a JDK you need to install. |
| JDK 21/25 | Modern toolchain used for `javac` and `java` execution. |
| `--release 8` | Instructs the compiler to use syntax, standard APIs, and class format compatible with Java 8; the exercises intentionally use only features available since Java 5. |
| `--release 5` | Not a valid target on the chosen modern JDKs; do not use it to try learning Java 5. |

`javac --release` supports a limited set of older releases, advertised by `javac --help` of the installed JDK. On JDK 21/25, `--release 8` is a practical baseline for exercises because Java 8 still includes Java 5 features. **Compiling with `--release 8` does not mean it has been tested on a Java 8 JVM**, and even less does it mean the program can run on a Java 5 JVM.

## 2. Lab A: Java 5 Syntax Still Used Daily

Create the file **`Java5Essentials.java`** (UTF-8) with the following complete content:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.ArrayList;
import java.util.List;

public class Java5Essentials {

    enum Level {
        BASIC, ADVANCED
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface ExerciseNote {
        String value();
    }

    static final class Box<T> {
        private final T value;

        Box(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }

        @Override
        public String toString() {
            return "Box[" + value + "]";
        }
    }

    @ExerciseNote("Tong cac so")
    static int sum(int... numbers) {
        int total = 0;
        for (int number : numbers) {
            total += number;
        }
        return total;
    }

    public static void main(String[] args) throws NoSuchMethodException {
        List<Integer> scores = new ArrayList<Integer>();
        scores.add(10);                 // int -> Integer: autoboxing
        scores.add(20);
        Integer boxed = 30;             // autoboxing
        scores.add(boxed);

        int total = 0;
        for (Integer score : scores) {  // for-each trên collection
            total += score;             // Integer -> int: unboxing
        }

        Box<Level> selection = new Box<Level>(Level.ADVANCED);
        int unboxed = boxed;            // unboxing

        ExerciseNote note = Java5Essentials.class
                .getDeclaredMethod("sum", int[].class)
                .getAnnotation(ExerciseNote.class);

        System.out.println("Tong (for-each) = " + total);
        System.out.println("Tong (varargs) = " + sum(10, 20, 30));
        System.out.println("Gia tri Box<Level> = " + selection);
        System.out.println("Unboxing = " + unboxed);
        System.out.println("Annotation = " + note.value());
    }
}
```

### Feature-by-Feature Breakdown

| Feature from Java 5 | Where it appears in the lab | Current benefits and rules |
| --- | --- | --- |
| **Generics** | `Box<T>`, `Box<Level>`, `List<Integer>` | Compiler checks types, reducing casts when retrieving data. Avoid *raw types* like `List` without type parameters. |
| **Enum** | `Level.BASIC`, `Level.ADVANCED` | Represents a fixed set of values in a type-safe manner. Do not use `ordinal()` as a long-term persisted code because declaration order can change. |
| **Annotation** | `@Override`, `@ExerciseNote` | Attaches information for the compiler, tools, or runtime. Only annotations with `@Retention(RUNTIME)` can be queried via reflection at runtime. |
| **Enhanced for** | `for (Integer score : scores)` | Iterates elements of an array or `Iterable` concisely; do not arbitrarily modify the structure of an `ArrayList` while iterating. |
| **Autoboxing/unboxing** | `scores.add(10)`, `int unboxed = boxed` | Automatically converts `int` and `Integer` when needed; can still throw `NullPointerException` when unboxing a `null` `Integer`. |
| **Varargs** | `sum(int... numbers)` | Calls `sum(10, 20, 30)`; inside the method body, `numbers` is an `int[]` array. |

In the example, `Box<T>` is a *user-defined* generic type in the exercise. Java generics use **type erasure**: `Box<String>` and `Box<Integer>` do not become two separate runtime classes; therefore you cannot check `instanceof List<String>`. To write methods accepting multiple types, use type parameters or appropriately bounded wildcards instead of unchecked casts.

`Integer` can be `null`, whereas `int` cannot. When comparing the **values** of two `Integer` objects, use `equals()` or unbox after checking `null`; do not rely on `==` between wrappers. With varargs containing generic types, watch out for *heap pollution* warnings; the exercise uses `int...` to avoid creating that case.

## 3. Lab B: Executor, Future, Locks, and Atomics

Java 5 provides many `java.util.concurrent` APIs still used in modern software. The following exercise submits squaring tasks to a thread pool while counting completed tasks using two independent mechanisms: `AtomicInteger` and `ReentrantLock`.

Create the file **`Java5ConcurrencyLab.java`** in the same directory:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.locks.ReentrantLock;

public class Java5ConcurrencyLab {

    static final class LockedCounter {
        private final ReentrantLock lock = new ReentrantLock();
        private int value;

        void increment() {
            lock.lock();
            try {
                value++;
            } finally {
                lock.unlock();
            }
        }

        int get() {
            lock.lock();
            try {
                return value;
            } finally {
                lock.unlock();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        final AtomicInteger atomicCount = new AtomicInteger();
        final LockedCounter lockedCount = new LockedCounter();

        ExecutorService pool = Executors.newFixedThreadPool(3);
        List<Future<Integer>> results = new ArrayList<Future<Integer>>();

        try {
            for (int i = 1; i <= 6; i++) {
                final int number = i;

                Future<Integer> result = pool.submit(new Callable<Integer>() {
                    @Override
                    public Integer call() {
                        atomicCount.incrementAndGet();
                        lockedCount.increment();
                        return number * number;
                    }
                });

                results.add(result);
            }

            int sumOfSquares = 0;
            for (Future<Integer> result : results) {
                sumOfSquares += result.get();
            }

            System.out.println("Tong binh phuong = " + sumOfSquares);
            System.out.println("Atomic counter = " + atomicCount.get());
            System.out.println("Locked counter = " + lockedCount.get());
        } finally {
            pool.shutdown();
        }
    }
}
```

**Why does the result not depend on thread execution order?** Each task squares a fixed number; the summing loop aggregates results in the order of the `Future` list, regardless of which task completes first. Both counters use proper synchronization so both increment exactly six times. `Future.get()` waits for a task to finish and transfers the return value or error to the calling thread.

`ExecutorService` manages tasks and thread lifecycles. `submit(Callable<T>)` returns `Future<T>`; `get()` may block, throw `ExecutionException` when the task fails, or throw `InterruptedException` when the waiting thread is interrupted. For production systems, consider `get(timeout, unit)`, task cancellation handling, preserving the interrupt flag when catching `InterruptedException`, and shutting down the executor in every branch. Here `finally` always calls `shutdown()`; this stops accepting new tasks, **without waiting** for running tasks to finish. The exercise already calls `get()` on every task before printing the results.

When handling heavy load, thread pools and queues need bounds, rejection policies, and appropriate resource monitoring. `Executors.newFixedThreadPool(...)` is convenient for learning, but uses an unbounded queue size; this configuration should not be used by default for all production systems.

### Distinguishing Synchronization Mechanisms

| Tool | Primary guarantee | Use when |
| --- | --- | --- |
| `volatile` | Visibility of values across threads and establishes *happens-before* relationships per Java Memory Model rules. | Simple status flags read/written independently. |
| `AtomicInteger` | Operations like `incrementAndGet()` update atomically without losing increments due to contention. | Counters or simple state supported by atomic operations. |
| `ReentrantLock` | Mutual exclusion for a **block of operations**, plus memory visibility guarantees on lock/unlock. | Must protect multiple steps and shared invariants. Always release in `finally`. |
| `Future<T>` | Represents a task result, supporting waiting, status checking, and cancellation. | Retrieving results or errors of asynchronous tasks. |
| `ConcurrentHashMap` / `BlockingQueue` | Specialized concurrent data structures. | Sharing data or passing work across threads instead of arbitrarily locking `HashMap`/`ArrayList`. |

Example of a stop flag observable across threads:

```java
final class StopSignal {
    private volatile boolean stopRequested;

    void requestStop() {
        stopRequested = true;
    }

    boolean isStopRequested() {
        return stopRequested;
    }
}
```

This is a **signal flag**, not a counter. `volatile int count` with `count++` is still unsafe: incrementing involves reading, computing, and writing, so two threads can overwrite each other's results. Use `AtomicInteger.incrementAndGet()` or an appropriate lock. For a thread actually waiting on work, mechanisms like interruption, `Future.cancel(true)`, or synchronization primitives are usually better than continuously polling a flag in a loop.

### Why Does the Java Memory Model Still Matter?

The rules strengthened in Java 5 (JSR 133) continue to determine when one thread sees another thread's changes. The **happens-before** relationship expresses guaranteed ordering and observability, not that all tasks run on a fixed schedule:

- Writing to a `volatile` field occurs *happens-before* a subsequent read of that same field under memory model rules.
- Releasing a lock (`unlock`) occurs *happens-before* a subsequent successful acquisition of the same lock.
- Actions before submitting a task to `ExecutorService` are visible to that task per the API guarantee; actions inside the task occur *happens-before* actions after a successful `Future.get()` in the receiving thread.

Therefore, there is no need to add `volatile` to the two counters in the lab: `AtomicInteger` and `ReentrantLock` already provide appropriate synchronization.

## 4. Compiling and Running on Modern JDKs

Place **both `.java` files** in the same directory and run the commands from that directory. The commands below work in PowerShell, Command Prompt, and macOS/Linux shells.

```shell
mkdir out
javac -encoding UTF-8 --release 8 -Xlint:all -d out Java5Essentials.java Java5ConcurrencyLab.java
java -cp out Java5Essentials
java -cp out Java5ConcurrencyLab
```

If the `out` directory already exists, skip the `mkdir out` command. Depending on terminal configuration, displaying accented Vietnamese characters may require setting UTF-8 encoding for the console; the printed strings in both examples use ASCII only for easy comparison.

**Expected output of Lab A:**

```text
Tong (for-each) = 60
Tong (varargs) = 60
Gia tri Box<Level> = Box[ADVANCED]
Unboxing = 30
Annotation = Tong cac so
```

**Expected output of Lab B:**

```text
Tong binh phuong = 91
Atomic counter = 6
Locked counter = 6
```

Execution order *inside* the thread pool may vary, yet the lines and values above remain fixed because of how the program aggregates results.

### Reading Compiler Output

- `-encoding UTF-8`: reads source in UTF-8 encoding to avoid character issues on machines with different locales.
- `--release 8`: compiles against Java 8 APIs/syntax and emits matching class files, even though `javac` runs on JDK 21/25. Because the programs only use syntax and core APIs from Java 5, this is a practical check on maintained JDKs.
- `-Xlint:all`: displays helpful warnings such as raw generics, unchecked casts, deprecated APIs, or varargs issues. Do not suppress warnings wholesale just to get a "clean" build.
- `-d out`: places `.class` files into the `out` directory.
- `-cp out`: lets the JVM find compiled classes when running.

You can inspect the program's bytecode level:

```shell
javap -verbose -classpath out Java5Essentials
```

In the output look for `major version: 52`, corresponding to a **Java 8 class file**. Features like `enum`, generics, or annotations originating in Java 5 still work in newer class file formats. If an application only runs on the current JDK, you can omit `--release 8` to compile at that JDK's default level; if a specific runtime must be supported, select the matching `--release` and test directly on that runtime.

### Common Errors and How to Handle Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `javac` not found | Only a runtime is installed, or `PATH` does not point to the right JDK. | Install a maintained JDK; fix `JAVA_HOME`/`PATH`, then re-check the version. |
| `error: release version 5 not supported` | The current JDK no longer compiles targeting Java 5. | Use `--release 8` for exercises or a supported target matching the production runtime; do not fall back to JDK 5. |
| `UnsupportedClassVersionError` | The runtime executing is older than the generated class file format. | Check `java -version` and `--release` settings; use a compatible runtime. |
| `unchecked` or `rawtypes` | Raw generics, casts lacking type guarantees. | Declare full type parameters; review APIs and data sources before considering narrow `@SuppressWarnings`. |
| `NullPointerException` where `Integer` is used | Automatically unboxing a `null` value to `int`. | Check `null` or design data types with clear valid values. |
| Program does not exit after using a thread pool | Forgot to manage `ExecutorService` lifecycle. | Call `shutdown()`/`awaitTermination(...)`, handle timeouts, interruption, and cancellation as required. |
| Wrong total count under multithreading | Using `count++` on an unsynchronized shared variable. | Use `AtomicInteger`, locks, or an appropriate concurrent structure. |

## 5. Self-Practice Exercises and Verification Criteria

1. Add `Level.INTERMEDIATE` and create a new `Box<Level>`. Verify that `Box<Level>` cannot be assigned to a `Box<String>` variable.
2. Write an `average(int... values)` method that explicitly handles an empty array; test with 0, 1, and multiple arguments.
3. Modify Lab B to compute the **sum of cubes from 1 to 6**; keep both counters at 6. The expected total is **441**.
4. Add `get(5, TimeUnit.SECONDS)` to `Future` and identify which exceptions must be handled on timeout, task failure, or thread interruption.
5. Intentionally create an example `Integer nullable = null; int value = nullable;` to observe the unboxing error, then fix it by checking the value or avoiding a `null` wrapper state.

You have completed the lesson when: both classes compile with JDK 21/25 using `--release 8`; outputs match section 4; you can explain why `--release 8` differs from "using JDK 8"; you distinguish `volatile` from atomic updates; and you understand why `ExecutorService` must be closed even after tasks have been submitted.

## 6. Applying Java 5 Knowledge in Projects Today

**Keep** generics, enums, annotations, for-each, controlled boxing, type-safe varargs, along with `java.util.concurrent` and the Java Memory Model as foundational knowledge. In modern code, conveniences introduced after Java 5 such as the diamond operator, lambdas, streams, records, virtual threads, or try-with-resources can make code shorter and better suited when the project allows; this lesson specifically uses APIs/syntax originating in Java 5 to show that the foundation remains valuable.

Do not pick JDK 5, unmaintained legacy APIs, or obsolete implementation mechanisms just to recreate a past environment. When evaluating an API for a real project, always check documentation for **the JDK version in use**, deprecation status, and current recommendations.

### Official Documentation for Lookup

- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — verify JDK lines and support lifespans under Oracle policy; do not extrapolate this policy to every vendor.
- [`javac` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release`, `-Xlint`, `-d`, and compilation target limits.
- [`java.util.concurrent` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html) — *happens-before* guarantees and concurrency utilities.
- [`ExecutorService` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html) — `submit`, `Future`, `shutdown`, `awaitTermination`, and executor lifecycle.
- [Java Language Specification, Chapter 17](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html) — threads, synchronization, and the Java Memory Model.
