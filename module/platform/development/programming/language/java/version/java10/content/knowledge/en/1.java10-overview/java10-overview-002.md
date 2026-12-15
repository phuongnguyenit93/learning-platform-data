# Foundational Knowledge of Static Typing, Generics, Streams, and the JVM

*Context: Java 10 orientation. This content focuses on principles and APIs still used in modern Java; all complete programs below run on JDK 17 or later.*

## 1. The Big Picture

A Java program passes through interconnected conceptual layers:

1. **Static type system (static typing)**: the compiler knows and verifies the types of expressions, variables, parameters, and return values before the program runs.
2. **Generics**: supply type information to classes, interfaces, and methods, making operations on collections of data safer at compile time.
3. **Stream API**: describes a sequence of data-processing operations, usually from a collection, through filtering, transforming, and aggregating steps.
4. **JVM (Java Virtual Machine)**: loads and executes bytecode, manages memory, optimizes code at runtime, and performs garbage collection.

Java 10 added **local variable type inference with `var`**. The key foundational insight here is: type inference does not turn Java into a dynamically typed language; generics continue to be checked at compile time; Streams still operate on resolved types; and the JVM is where bytecode is executed.

## 2. Static Typing and Local Type Inference (`var`)

### 2.1. What Does “Static Typing” Mean?

The type of a variable or expression is determined at compile time, even when you do not write the type name explicitly. The compiler prevents incompatible assignments or method calls:

```java
int quantity = 5;
quantity = 7;             // Valid
// quantity = "seven";    // Compile error: String cannot be assigned to int

String title = "Java";
// title.toUpperCase() returns String
String upper = title.toUpperCase();
```

**Compile-time reference type** and **actual runtime class of the object** can differ due to polymorphism:

```java
Number number = Integer.valueOf(42); // Variable type is Number; object is Integer
System.out.println(number.intValue()); // 42
```

Calls are checked against the `Number` type; overridden methods can be dynamically dispatched based on the actual object. Invalid casts can throw `ClassCastException` at runtime: static typing reduces errors, though it does not eliminate all runtime errors.

### 2.2. Java 10's `var` Infers a Fixed Type

`var` is used in **local variable declarations with an initializer**, including variables in `for` loops and `for-each` loop variables. The compiler infers the type from the initialization expression, then checks that variable just like an explicit type declaration.

```java
// StaticTypingDemo.java
import java.util.List;

public class StaticTypingDemo {
    public static void main(String[] args) {
        var count = 3;                // int
        var message = "java";         // String
        List<String> topics = List.of("types", "generics", "streams");

        count += 2;
        System.out.println(count);
        System.out.println(message.toUpperCase());
        System.out.println(topics.get(1));
    }
}
```

Run:

```bash
javac StaticTypingDemo.java
java StaticTypingDemo
```

Output:

```text
5
JAVA
generics
```

Key takeaways:

- `var count = 3;` determines `count` as `int`. Assigning `count = "3";` is still a compile error.
- `var` is not a new data type, does not carry a “dynamic” type, and does not automatically change type at runtime.
- `var` cannot be used to declare fields, method return types, or regular method parameters.
- A type cannot be inferred from `var value = null;` or an uninitialized declaration `var value;` because there is no inferable type.
- `final var name = "Java";` is a local variable that cannot be reassigned; `final` does not implicitly make the referenced object immutable.

**Should you choose `var` or an explicit type?** Use `var` when the type is obvious, such as `var names = new ArrayList<String>();`. Write `List<String> names = ...` when an interface type is a contract you want to emphasize or when a long initialization expression makes it hard for readers to tell the type. Avoid ambiguous inference such as `var list = new ArrayList<>();`: without a type context for the diamond operator, that list can be inferred as `ArrayList<Object>` instead of the element type you intended.

### 2.3. Primitives, References, and `null`

Java distinguishes primitives (`boolean`, `byte`, `short`, `char`, `int`, `long`, `float`, `double`) from reference types (such as `String`, `List<String>`, and user-defined classes). Primitives store values directly according to their type semantics; reference variables can point to an object or hold `null`. With `null`, invoking a method through the reference causes `NullPointerException`.

Wrappers such as `Integer` and `Double` allow numeric values to be represented as objects; **autoboxing/unboxing** conveniently converts between primitives and wrappers in many situations. However, unboxing an `Integer` whose value is `null` throws `NullPointerException`. When writing code and reading errors, distinguish compile-time types, actual values, and the possibility of `null`.

## 3. Generics: Type Contracts When Working with Data

### 3.1. Why Are Generics Needed?

`List<String>` represents a list of elements of type `String`. The compiler can catch type-mismatched operations before running and lets you retrieve elements without manual casting.

```java
List<String> names = new ArrayList<>();
names.add("An");
String first = names.get(0);
// names.add(123); // Compile error: cannot add Integer to List<String>
```

`T`, `E`, `K`, and `V` are commonly used type parameter names, for example `class Box<T>` or `Map<K, V>`. They stand for the type to be passed in when using a class or method; they are not a special type that accepts arbitrary values indiscriminately.

```java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}

// Usage inside a method:
Box<String> box = new Box<>("Java");
String name = box.get(); // No cast needed
```

The `Box` snippet demonstrates how to define a generic class; the usage part is a snippet placed inside a method, not a standalone runnable program.

### 3.2. Generics Are Invariant

`Integer` extends `Number`, yet `List<Integer>` is **not** a subtype of `List<Number>`. If direct substitution were allowed, code accepting `List<Number>` would be permitted to add a `Double` into a list that only holds `Integer` values.

```java
List<Integer> integers = List.of(1, 2, 3);
// List<Number> numbers = integers; // Compile error
```

To make APIs flexible while remaining safe, Java uses wildcards:

- `List<? extends Number>`: read elements as `Number`; suitable when a source **produces** values. You cannot arbitrarily add an `Integer`/`Double` because the exact subtype is unknown.
- `List<? super Integer>`: `Integer` values can be added; suitable when a destination **consumes** values. When reading, you cannot assume elements have a narrower type than `Object`.
- `List<?>`: a list of elements of an unknown type; elements can still be read as `Object`.

The mnemonic rule is **PECS — Producer Extends, Consumer Super**. This is a guideline for choosing API parameter types based on data flow direction, not advice to use wildcards everywhere.

### 3.3. Runnable PECS Example

```java
// GenericsDemo.java
import java.util.ArrayList;
import java.util.List;

public class GenericsDemo {
    static double sum(List<? extends Number> source) {
        double total = 0;
        for (Number value : source) {
            total += value.doubleValue();
        }
        return total;
    }

    static void appendDefaults(List<? super Integer> target) {
        target.add(10);
        target.add(20);
    }

    public static void main(String[] args) {
        List<Integer> values = List.of(1, 2, 3);
        System.out.println(sum(values));

        List<Number> destination = new ArrayList<>();
        appendDefaults(destination);
        System.out.println(destination);
    }
}
```

Run:

```bash
javac GenericsDemo.java
java GenericsDemo
```

Output:

```text
6.0
[10, 20]
```

`sum` only reads numeric values, so it accepts `? extends Number`; `appendDefaults` only writes `Integer` values, so it accepts `? super Integer`. Arguments of `List<Integer>` and `List<Number>` fit their respective roles.

### 3.4. Type Erasure and Limitations of Generics

Java implements most generics via **type erasure**: generic types are checked at compile time, and then the runtime bytecode does not carry a separate runtime class like `List<String>` distinct from `List<Integer>`. Type information in declarations may still be retained in metadata for reflection, but **a regular `ArrayList` object does not know at runtime whether it holds `String` or `Integer` via its generic parameter**.

Important consequences:

- `new ArrayList<String>()` and `new ArrayList<Integer>()` have the same runtime class `ArrayList`.
- You cannot check `value instanceof List<String>`; you can check `value instanceof List<?>`.
- Primitives cannot be used as type arguments: write `List<Integer>`, not `List<int>`.
- Avoid raw types such as `List list`, as they bypass part of type checking and can lead to runtime cast errors.
- Generic methods can declare their own type parameters: `static <T> T first(List<T> values)`; method type arguments are inferred from the call site.
- Type bounds such as `<T extends Number>` allow calling `Number` operations within the bounded scope.

**Generics increase type safety in Java code; they do not automatically validate external data.** JSON payloads, API responses, or user input still require proper parsing, validation, and error handling.

## 4. Stream API: Processing Collections as Pipelines

### 4.1. How Do Collections and Streams Differ?

A **Collection** such as `List` holds elements and provides add, remove, and access operations. A **Stream** represents a processing pipeline over elements from a source. A pipeline can have three groups of components:

```text
Data source
    -> intermediate operations (filter/map/distinct/sorted/flatMap...)
    -> terminal operation (toList/count/findFirst/reduce/sum...)
    -> result or side effect
```

Most intermediate operations are **lazy**: they describe work without iterating over elements immediately. Only the terminal operation triggers pipeline evaluation. A Stream object that has already executed a terminal operation cannot be reused; to run another pipeline, create a new Stream from the source.

`map` transforms each element via a one-to-one mapping; `filter` keeps elements matching a condition; `distinct` removes duplicate elements according to `equals`; `sorted` sorts according to an appropriate order; `flatMap` turns each element into a stream and flattens them into a single stream of elements.

### 4.2. Runnable Pipeline Example

```java
// StreamDemo.java
import java.util.List;

public class StreamDemo {
    public static void main(String[] args) {
        List<String> names = List.of(" An ", "Bình", "Chi", "Anh", "An");

        var selected = names.stream()
                .map(String::trim)
                .filter(name -> name.startsWith("An"))
                .distinct()
                .sorted()
                .toList();

        System.out.println(selected);
        System.out.println(names.size());

        long count = names.stream()
                .map(String::trim)
                .filter(name -> name.length() >= 3)
                .count();
        System.out.println(count);

        List<List<Integer>> groups = List.of(List.of(1, 2), List.of(3));
        System.out.println(groups.stream().flatMap(List::stream).toList());

        String firstC = names.stream()
                .map(String::trim)
                .filter(name -> name.startsWith("C"))
                .findFirst()
                .orElse("None");
        System.out.println(firstC);
    }
}
```

Run:

```bash
javac StreamDemo.java
java StreamDemo
```

Output:

```text
[An, Anh]
5
3
[1, 2, 3]
Chi
```

Explanation:

1. `map(String::trim)` removes leading and trailing whitespace from each name.
2. `filter` selects names starting with `An`, `distinct` drops the duplicate `An`, and `sorted` orders them before `toList` creates the result.
3. The original list still has 5 elements; pipelines do not mutate the source by default.
4. `count` counts 3 names with length at least 3 after trimming: `Bình`, `Chi`, and `Anh`.
5. `flatMap` turns `List<List<Integer>>` into a flat stream of `Integer` elements.
6. `findFirst` returns `Optional<String>`; `orElse` provides a fallback value if none is found.

`Stream.toList()` was introduced in Java 16 and returns a list that **cannot be modified with add/remove/set**. If you genuinely need a mutable list, use `collect(Collectors.toCollection(ArrayList::new))`; do not assume `Collectors.toList()` guarantees mutability by API contract.

### 4.3. Operation Categories to Distinguish

| Purpose | Common tools | Notes |
| --- | --- | --- |
| Selecting elements | `filter(predicate)` | Predicate returns `boolean` |
| Transforming | `map(function)`, `mapToInt` | `mapToInt` produces `IntStream`, supporting `sum`, `average` |
| Flattening | `flatMap(function)` | Useful for nested lists |
| Checking conditions | `anyMatch`, `allMatch`, `noneMatch` | Can short-circuit early |
| Searching | `findFirst`, `findAny` | Returns `Optional`, avoid assuming an element always exists |
| Aggregating | `count`, `sum`, `reduce`, `collect` | Choose aggregation based on result type |
| Converting to a list | `toList`, `collect(...)` | Understand requirements regarding mutability |

**Example aggregating numbers without extra boxing:**

```java
int total = List.of(2, 3, 4).stream()
        .mapToInt(Integer::intValue)
        .sum(); // 9
```

`reduce` fits when combining elements with an operation having suitable algebraic properties; `collect` fits when accumulating results into an aggregate container. For parallel pipelines, combination operations must be designed properly so results do not depend on thread scheduling.

### 4.4. Laziness, Side Effects, and Parallel Streams

- **Do not rely on side effects inside `map`/`filter`/`peek`.** Pipelines should favor pure transformations and results from terminal operations; the JVM/Stream implementation may optimize execution so that side effects in intermediate operations are not observed as expected.
- **Do not reuse a Stream:** `var s = names.stream(); s.count(); s.findFirst();` violates the contract because the Stream has already been consumed.
- **Order matters:** for sources with an encounter order, `forEach` on a parallel stream does not guarantee execution in order; `forEachOrdered` is for cases where encounter order must be preserved.
- **`parallel()` does not automatically mean faster:** parallel execution adds overhead for splitting work, coordinating threads, and combining results; operations with shared mutable state can cause race conditions. Only consider it when the workload is large enough, the operations are suitable, and performance is measured.
- **Close resource-backed streams:** Streams from `Files.lines(...)` should be used inside try-with-resources to close the file; Streams from `List.stream()` have no external I/O resource that needs closing in that way.

Streams are a data-processing model; a sequential `stream()` pipeline does not run asynchronously on its own. Distinguish them from `CompletableFuture` or concurrency utilities when designing applications.

## 5. JVM: From Source Code to Running Program

### 5.1. Compilation and Execution

```text
.java file
    -- javac -->
.class bytecode
    -- JVM loads class, verifies bytecode, and executes -->
Program output
    (interpreter and/or JIT optimizes hot paths as appropriate)
```

- **JDK** provides development tools such as `javac`, `java`, and `javap` along with components needed to develop and run Java.
- **Bytecode** is an intermediate format defined by the JVM specification; the same bytecode file can run on JVMs compatible with the class version and the program's dependencies.
- **Class loading** loads class definitions on demand; **bytecode verification** checks safety constraints of the code before execution.
- **JIT (Just-In-Time compilation)** can compile frequently executed bytecode segments into machine code to optimize performance. Do not assume every method gets JIT-compiled, or assume a fixed "hotness" threshold across all JVMs.
- `javap -c StaticTypingDemo` lets you inspect the bytecode instructions of a compiled class. Detailed output can vary by compiler version, so use it for analysis rather than memorization.

Type inference with `var` happens **at compile time**. There is no “`var` object” in the JVM; compiled expressions and operations follow the concrete types inferred by the compiler.

### 5.2. Memory: Heap, Stack, and Class Metadata

| Component | Role to understand | Example |
| --- | --- | --- |
| Heap | Memory area managed by the JVM for objects/arrays in the program model | `new ArrayList<>()` creates an object; layout details may be optimized by the JVM |
| Per-thread stack | Method call frames, local values, and execution state | Nested calls, local variables |
| Class metadata / Metaspace (on modern HotSpot) | Class and method structure metadata for runtime use | Classes loaded, linked, and used |

This table is a **conceptual model**, not a guarantee that every variable always resides at a stack address or that every allocation physically exists on the heap. The JVM can optimize storage and eliminate intermediate allocations as long as observable behavior is preserved.

Distinguish two error cases:

- `StackOverflowError` is typically related to overly deep recursive calls or exceeding a thread's stack capacity.
- `OutOfMemoryError` occurs when the JVM cannot satisfy a memory/allocation request; read the actual message to identify the affected area and cause.

### 5.3. Garbage Collection Does Not Replace Resource Management

**GC (garbage collection)** reclaims memory for objects that are no longer reachable from the reference roots considered by the JVM. It does not mean every object "no longer needed according to the programmer's intent" disappears automatically: a collection or cache still holding references can keep data alive and occupying memory.

GC also does not replace closing files, sockets, connections, or resources with explicit lifecycles. Use try-with-resources for types implementing `AutoCloseable`:

```java
// Illustrative snippet inside a method that may throw IOException:
try (var reader = java.nio.file.Files.newBufferedReader(path)) {
    String firstLine = reader.readLine();
    // Process firstLine (may be null if the file is empty)
}
```

Here `path` is a previously created `java.nio.file.Path` object; this is an **illustrative snippet**, not a standalone program. The reader is closed upon exiting the try block, even if an exception occurs.

Do not rely on when GC runs or use `System.gc()` as a mandatory resource-release mechanism.

### 5.4. JVM, Threads, and Data Safety

Each thread has its own execution flow and stack, yet multiple threads can access the same object. **Automatic GC does not make operations on shared data thread-safe.**

- `synchronized` provides mutual exclusion and visibility guarantees when threads properly coordinate on the same lock.
- `volatile` provides visibility and memory ordering guarantees for single-variable access, yet `counter++` remains a read–compute–write sequence, **not an atomic increment**.
- `AtomicInteger.incrementAndGet()` or proper synchronization increments a shared counter safely.

This is the foundation for understanding race conditions, while avoiding the misconception that calling `parallelStream()` is automatically thread-safe or faster.

## 6. Connecting All Four Concepts Through One Example

In the following program:

- `var` infers `List<Integer>` (specifically `ArrayList<Integer>` for `scores` and `List<Integer>` for `selected`) from the initializers.
- Generics enforce `Integer` elements in the compile-time API.
- Stream filters, deduplicates, and sorts the numbers.
- The JVM executes the compiled bytecode of the program.

```java
// KnowledgeDemo.java
import java.util.ArrayList;
import java.util.List;

public class KnowledgeDemo {
    public static void main(String[] args) {
        var scores = new ArrayList<Integer>(List.of(8, 6, 9, 8));

        var selected = scores.stream()
                .filter(score -> score >= 8)
                .distinct()
                .sorted()
                .toList();

        int total = selected.stream()
                .mapToInt(Integer::intValue)
                .sum();

        System.out.println(selected);
        System.out.println(total);
        System.out.println(scores.size());
    }
}
```

Run:

```bash
javac KnowledgeDemo.java
java KnowledgeDemo
```

Output:

```text
[8, 9]
17
4
```

`selected` is a result list that does not allow modification via `add`; `scores` is a mutable `ArrayList<Integer>`. Because the pipeline does not modify `scores`, the source list still contains four elements. No dynamic type conversion takes place merely because `var` was used.

## 7. Common Misconceptions and How to Avoid Them

1. **“`var` is `Object` or `dynamic`.”** False: `var` requires the compiler to infer a static type from the initializer; assignments and method calls are still checked against that type.
2. **“`List<Integer>` can be passed anywhere `List<Number>` is expected.”** False: generics are invariant; use wildcards intentionally when an API needs to read/write across a type family.
3. **“Generic types remain intact on each object at runtime.”** False for generics implemented via type erasure; do not write `instanceof List<String>`.
4. **“Streams create a new list immediately when `filter` is called.”** False: intermediate operations are generally lazy; only a terminal operation evaluates the pipeline.
5. **“`toList()` returns a mutable list.”** False for `Stream.toList()`; choose a collector with an explicit guarantee if mutability is needed.
6. **“Streams are always faster than loops, and `parallel()` is always faster than `stream()`.”** False: choose based on clarity, overhead, and actual measurements.
7. **“With GC, there is no need to close resources.”** False: close resources via lifecycle-managed APIs such as try-with-resources.
8. **“`volatile` makes all operations on a variable atomic.”** False: incrementing like `counter++` requires proper synchronization or atomic classes when updated by multiple threads.

## 8. Post-Lesson Self-Check

- When encountering `var data = List.of("A", "B");`, what is the compile-time type of `data`? **`List<String>`**, not “dynamic”.
- Why cannot `List<Integer>` be passed directly as `List<Number>`? **To prevent adding a `Number` element that is not an `Integer` into the original collection.**
- Should an API that only iterates over a list of numbers accept `List<? extends Number>` or `List<? super Number>`? **`? extends Number`** when the parameter acts as a read source.
- Are two pipelines calling `source.stream()` separately independent? **Yes**; they create two new Streams from the same source. A consumed Stream cannot be reused.
- What is the result of `List.of(1, 2, 3).stream().filter(n -> n > 1).mapToInt(n -> n).sum()`? **5**.
- Is an object with no remaining local variables pointing to it guaranteed to be garbage-collected immediately? **No**; other reachable references may remain, and GC timing is never guaranteed.
- How do `javac` and `java` differ? **`javac` compiles source code into bytecode; `java` launches the runtime to execute the compiled program.**

**Suggested practice:** run the three programs `StaticTypingDemo`, `GenericsDemo`, and `StreamDemo` with JDK 17+; then intentionally introduce a type-mismatched assignment to observe the compile error, change `? extends` to `? super` to see read/write permissions, and add/remove a terminal operation to observe Stream laziness. These experiments directly connect compile-time type checking with runtime JVM behavior.