# Rule for Capturing Final or Effectively Final Local Variables

In Java, a lambda expression can reference variable names declared **outside the lambda body**. This capability is called **variable capture** and is the basis for creating small functions preconfigured with partial data. However, Java enforces an important rule: **local variables, method parameters, and similar variables from the enclosing scope used by a lambda must be `final` or *effectively final*.**

Example:

```java
import java.util.function.IntUnaryOperator;

class Example {
    static IntUnaryOperator addBase(int base) {
        return number -> number + base;
    }

    public static void main(String[] args) {
        IntUnaryOperator add10 = addBase(10);
        System.out.println(add10.applyAsInt(7)); // 17
    }
}
```

The lambda `number -> number + base` takes `number` as its own parameter while also using `base` from the enclosing method. `base` is a **captured parameter**. Even after `addBase` has finished when `add10` is invoked, the lambda can still use the `base` value from the invocation that created it.

This rule often raises questions for learners: why is `base` valid without the `final` keyword? Why can you mutate properties of a captured object, yet cannot reassign the local variable pointing to that object? And why can a lambda used in a `Stream` still cause side effects?

This lesson in the **Lambdas in Java** chapter explains the exact compiler rules, name scoping, value lifetimes, and the difference between **capturing a local binding** and **mutating an object's state**. Examples use Java 17 or Java syntax available from earlier versions, without external libraries.

## Learning Objectives

After this lesson, you will be able to:

1. Identify variables captured by a lambda and explain the meaning of `final` and *effectively final*.
2. Determine which Java snippets compile and which report errors related to capture or *definite assignment*.
3. Distinguish **reassigning a reference variable** from **mutating the referenced object**; avoid confusing `final` with deep immutability.
4. Explain lexical scope, variable shadowing, and the meaning of `this` in a lambda compared to an anonymous class.
5. Write lambdas correctly inside `for` loops, enhanced `for` loops, Streams, and asynchronous tasks.
6. Avoid using single-element arrays or `AtomicInteger` merely to work around capture rules when a purer solution exists.
7. Analyze the impact of capturing data on object lifetimes, purity, testing, concurrency, and performance.

## 1. Lambdas Can Reference Names from an Enclosing Scope

Java types a lambda using a **target type**, which is a *functional interface*—an interface with a single abstract method under SAM (*single abstract method*) rules. Familiar types include `Function<T,R>`, `Predicate<T>`, `Consumer<T>`, `Supplier<T>`, and `Runnable`.

```java
import java.util.function.Function;

class Greeting {
    static Function<String, String> withPrefix(String prefix) {
        return name -> prefix + name;
    }

    public static void main(String[] args) {
        Function<String, String> hello = withPrefix("Hello, ");
        System.out.println(hello.apply("An")); // Hello, An
    }
}
```

We have two groups of names in this example:

| Name | Where is it declared? | Role |
| --- | --- | --- |
| `name` | Lambda parameter list | Argument supplied when `apply` is called |
| `prefix` | Parameter of `withPrefix` | Value **captured** by the lambda from the enclosing scope |
| `hello` | Local variable in `main` | Stores a reference to the function object; not a variable captured by the lambda above |

Conceptually, a lambda using free names from an enclosing scope forms a **closure**: a function's behavior paired with the values required to execute it. How Java implements lambdas under the hood is a compiler/runtime detail; developers should rely on **language semantics**, rather than assuming a lambda always compiles to an anonymous class or stores values in a specifically named field.

The `final`/*effectively final* rule applies specifically to **local variables and parameters from the enclosing scope referenced by a lambda**. It does not state that all data a lambda uses must be immutable, nor does it forbid a lambda from updating fields of an object.

## 2. How Does `final` Differ from *Effectively Final*?

### 2.1. Explicitly Declared `final` Variables

```java
import java.util.function.IntUnaryOperator;

class FinalCapture {
    static IntUnaryOperator createAdder() {
        final int base = 10;
        return value -> value + base;
    }
}
```

When declared `final int base = 10;`, Java **forbids reassigning** `base` after initialization. A lambda can use it.

### 2.2. *Effectively Final* Variables

```java
import java.util.function.IntUnaryOperator;

class EffectiveFinalCapture {
    static IntUnaryOperator createAdder() {
        int base = 10; // No final keyword written.
        return value -> value + base;
    }
}
```

`base` lacks the `final` keyword, yet is **never reassigned** after receiving its value. Java treats it as *effectively final* (having the effect of `final` for capture rules).

**Practical definition:** a local variable or parameter not declared `final` is considered *effectively final* if, in the cases examined by the compiler, it obeys the condition of never being reassigned in violation of `final` rules. For a local variable uninitialized at its declaration, a valid initializing assignment made while the variable is *definitely unassigned* can still preserve *effectively final* status.

For variables initialized upon declaration, the following table shows common cases:

| Usage | Can be captured? | Why? |
| --- | --- | --- |
| `final int n = 5;` | Yes | Declared `final` |
| `int n = 5;`, never changed afterward | Yes | *Effectively final* |
| `int n = 5; n = 6;` | No | Reassigned |
| `int n = 5; n += 1;` | No | Compound assignment also mutates the variable |
| `int n = 5; n++;` | No | Incrementing is a variable-mutating operation |
| `int n = 5; n = n;` | No | Even though the value is unchanged, there is a reassignment |
| `final List<String> xs = new ArrayList<>(); xs.add("A");` | Yes | The `xs` reference is not reassigned; the object can be mutable |
| Parameter `int offset` never reassigned | Yes | Parameters can also be *effectively final* |

Determining *effectively final* status is a **static compile-time rule**, not a runtime value check. The compiler inspects control-flow syntax and assignments without waiting for program execution to see whether "the actual value changed."

### 2.3. Code That Fails to Compile

```java
import java.util.function.IntSupplier;

class InvalidCapture {
    static IntSupplier example() {
        int counter = 0;
        IntSupplier read = () -> counter; // COMPILE ERROR.
        counter++;
        return read;
    }
}
```

The error typically reads similarly to:

```text
local variables referenced from a lambda expression
must be final or effectively final
```

Notably, **reassigning after the line that creates the lambda still invalidates capture**. Do not assume "at the moment the lambda is created, the variable hasn't changed" is enough: all relevant assignments must be checked under language rules.

Another example:

```java
int base = 10;
base = 10;                          // Reassigns the same value.
IntUnaryOperator f = x -> x + base; // COMPILE ERROR.
```

Reassigning `10` does not keep the variable *effectively final*, because the rule does not check whether the two values happen to be equal.

## 3. Single Initialization and *Definite Assignment*

Not every variable left uninitialized at its declaration is banned from capture. Java distinguishes:

- **Definitely assigned:** the variable is guaranteed to have a value before it is read.
- **Effectively final:** the variable is not reassigned in a way that breaks capture conditions.

Both conditions must hold **at the same time**.

### 3.1. Initializing Across Mutually Exclusive Branches

```java
import java.util.function.IntUnaryOperator;

class BranchCapture {
    static IntUnaryOperator build(boolean vip) {
        int bonus;
        if (vip) {
            bonus = 20;
        } else {
            bonus = 5;
        }

        return points -> points + bonus; // Valid.
    }
}
```

`bonus` is initialized exactly once **on every path** and is guaranteed to hold a value before the lambda. Hence it can be treated as *effectively final*. Conversely, if one branch fails to assign a value, reading `bonus` violates *definite assignment*:

```java
import java.util.function.IntSupplier;

class MissingAssignment {
    static IntSupplier bad(boolean flag) {
        int result;
        if (flag) {
            result = 1;
        }

        return () -> result; // ERROR: result might not have been initialized.
    }
}
```

### 3.2. Using Expressions to Make Intent Clearer

A concise, easy-to-verify style is determining the value via an expression:

```java
int bonus = vip ? 20 : 5;
IntUnaryOperator addBonus = points -> points + bonus;
```

When writing pure functions, this approach often helps readers recognize that `bonus` is configuration data **fixed for the lambda**, rather than a variable accumulating changes across multiple steps.

### 3.3. Method Parameters Are Also Subject to the Rule

```java
import java.util.function.Function;

class ParameterCapture {
    static Function<String, String> append(String suffix) {
        return text -> text + suffix; // suffix is effectively final.
    }
}
```

However:

```java
import java.util.function.Function;

class BadParameterCapture {
    static Function<String, String> append(String suffix) {
        suffix = suffix.trim();
        return text -> text + suffix; // ERROR: suffix is reassigned.
    }
}
```

The fix is to introduce a **new variable**:

```java
import java.util.function.Function;

class NormalizedParameterCapture {
    static Function<String, String> append(String suffix) {
        String normalizedSuffix = suffix.trim();
        return text -> text + normalizedSuffix;
    }
}
```

`normalizedSuffix` is assigned once and captured by the lambda. The `suffix` variable can continue to be used elsewhere if needed, though mutating parameters as temporary storage should be avoided when a meaningful name can be used instead.

## 4. Lambdas Capture the **Value of a Local Variable**, Not a "Reassignable Variable Slot"

Consider:

```java
import java.util.function.IntSupplier;

class CapturedValue {
    static IntSupplier create() {
        int base = 10;
        return () -> base;
    }

    public static void main(String[] args) {
        IntSupplier supplier = create();
        System.out.println(supplier.getAsInt()); // 10
    }
}
```

The `create` method has already returned, yet `supplier` still yields `10`. A helpful mental model is that the lambda carries along the **required value** of `base`. For primitives like `int`, that is the numeric value; for reference types, that is the **reference value pointing to the object**.

Do not imagine a lambda holding a special pointer to a "stack variable slot" allowing code elsewhere to reassign it. Java does not provide that kind of mutable local-variable capture model. That is a practical reason why Java restricts capture to `final`/*effectively final*.

Yet the rule **does not mean** captured objects must be immutable, nor **does it mean** Java deep-copies objects whenever a lambda is created.

## 5. `final` on a Reference Does Not Make the Object Immutable

### 5.1. A Mutable Object Can Still Change

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntSupplier;

class MutableReference {
    static void example() {
        final List<String> names = new ArrayList<>();
        IntSupplier size = () -> names.size();

        System.out.println(size.getAsInt()); // 0
        names.add("An");
        System.out.println(size.getAsInt()); // 1
    }

    public static void main(String[] args) {
        example();
    }
}
```

The code is valid because **the reference variable `names` is not reassigned**. Yet the referenced `ArrayList` object still changes; the lambda reads the **current state of the object** on each invocation.

The `final` keyword is not even required:

```java
List<String> names = new ArrayList<>();
Runnable addName = () -> names.add("Binh"); // Valid capture.
addName.run();
```

`names` remains *effectively final* as long as it is not reassigned to another list. `addName` has a side effect on the list; **being allowed to compile** does not mean **pure** or **thread-safe**.

### 5.2. Reassigning the Reference Is a Different Matter

```java
List<String> names = new ArrayList<>();
Runnable addName = () -> names.add("An"); // COMPILE ERROR.
names = new ArrayList<>();                // Reassigns variable names.
```

The new assignment does not modify the old object; it changes the **binding of the local variable** `names`. Hence the lambda is not allowed to capture that variable.

| Operation | Changes reference variable? | Changes object? | Effect on *effectively final* |
| --- | --- | --- | --- |
| `names.add("A")` | No | Yes | Does not break capture condition |
| `names.clear()` | No | Yes | Does not break capture condition |
| `names = new ArrayList<>()` | Yes | Depends | Breaks capture condition |
| `names = names` | Yes (syntactically an assignment) | No | Breaks capture condition |
| `names.get(0)` | No | No if read-only | Does not break capture condition |

### 5.3. "Snapshots" Must Be Created Intentionally

If you want a lambda to observe **a fixed state**, you must construct snapshot data:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

class SnapshotExample {
    static Supplier<List<String>> snapshotSupplier(List<String> source) {
        List<String> snapshot = List.copyOf(source);
        return () -> snapshot;
    }

    public static void main(String[] args) {
        List<String> names = new ArrayList<>(List.of("An"));
        Supplier<List<String>> supplier = snapshotSupplier(names);

        names.add("Binh");
        System.out.println(supplier.get()); // [An]
    }
}
```

`List.copyOf` creates a list **disallowing modification through its API** and, in this example with immutable `String` elements, the snapshot's data stays stable. This is still a **shallow copy**: if elements are mutable objects, the resulting list can share references to them. `List.copyOf` does not automatically deep-copy every element.

Therefore, distinguish three properties:

1. **Reference variable not reassigned:** `final`/*effectively final*.
2. **Container disallowing modification:** `List.copyOf` or an appropriate immutable collection type.
3. **Deeply immutable data structure:** all elements and nested objects also cannot change or are copied appropriately.

These three are **not equivalent**.

## 6. Local Variables Differ from Instance Fields and Static Fields

The *effectively final* rule above applies to **captured local variables and parameters**, not all fields of an object.

```java
import java.util.function.IntSupplier;

class CounterService {
    private int count = 0;

    IntSupplier reader() {
        return () -> count; // Valid.
    }

    void increment() {
        count++;
    }
}
```

`count` is an **instance field**, not a local variable inside `reader`. Java allows a lambda to read mutable fields, and other methods can mutate that field. This does not violate local-variable capture rules.

Similarly, a `static` field can be read or written by a lambda depending on access permissions and whether the field itself is declared `final`. Example:

```java
class GlobalMetrics {
    static int hits = 0;

    static Runnable recordHit() {
        return () -> hits++; // Syntactically valid; has side effects.
    }
}
```

Do not infer from its validity that incrementing `hits` is safe under concurrency. `hits++` consists of read/compute/write steps and is **not an atomic operation** under thread contention; there are also synchronization and *visibility* requirements under the Java Memory Model.

### Capturing Fields via `this`

```java
import java.util.function.Supplier;

class GreetingService {
    private String prefix = "Hello ";

    Supplier<String> greeting(String name) {
        return () -> this.prefix + name;
    }

    void changePrefix(String newPrefix) {
        this.prefix = newPrefix;
    }
}
```

`name` is a method parameter so it must be *effectively final*; `prefix` is an object field so it can change. The lambda accesses `this.prefix` from the current instance. A call to `greeting("An")` may return different results if `prefix` is changed before subsequent `Supplier.get()` calls.

## 7. Lexical Scope, Shadowing, and `this`

Java lambdas have **lexical scope**: names are resolved according to where they are declared in source code, rather than dynamically searching local variables at a later call site.

### 7.1. You Cannot Redeclare an Enclosing Local Variable Name Inside a Lambda

```java
import java.util.function.IntUnaryOperator;

class Shadowing {
    void example() {
        int offset = 10;

        IntUnaryOperator bad = offset -> offset + 1;
        // COMPILE ERROR: lambda parameter cannot have the same name
        // as the enclosing local variable offset in scope.
    }
}
```

This is a key difference from opening an arbitrary block or an anonymous class. A lambda in Java **does not introduce a new scope level that can freely shadow local variable names** already in the enclosing scope as many expect.

Correct code:

```java
int offset = 10;
IntUnaryOperator addOffset = value -> value + offset;
```

Use variable names that express roles clearly: `offset` is the closure's configuration value, and `value` is the argument supplied when invoking the lambda.

### 7.2. `this` in a Lambda Differs from `this` in an Anonymous Class

```java
class ScopeDemo {
    private final String label = "outer";

    Runnable lambda() {
        return () -> System.out.println(this.label);
        // this is the enclosing ScopeDemo instance.
    }

    Runnable anonymous() {
        return new Runnable() {
            private final String label = "inner";

            @Override
            public void run() {
                System.out.println(this.label);
                // this is the anonymous Runnable instance.
            }
        };
    }
}
```

In a lambda, `this` points to the instance of the enclosing class where the lambda expression appears. In an anonymous class, `this` points to the instance of that anonymous class. This difference affects field access, method calls, synchronization locks, and retained references.

With anonymous classes, referencing **local variables of the enclosing method** also requires `final`/*effectively final*. Do not treat anonymous classes as a workaround for capture rules.

## 8. Capture in Loops: Why Classic `for` and Enhanced `for` Differ

### 8.1. Wrong: Capturing the Counter Variable of a Classic `for` Loop

```java
import java.util.ArrayList;
import java.util.List;

class WrongLoopCapture {
    static List<Runnable> build() {
        List<Runnable> tasks = new ArrayList<>();

        for (int i = 0; i < 3; i++) {
            tasks.add(() -> System.out.println(i));
            // COMPILE ERROR: i is mutated by i++.
        }

        return tasks;
    }
}
```

You cannot capture `i` because `i++` mutates `i` across loop iterations. "Merely printing it" in the lambda body does not make `i` *effectively final*.

### 8.2. Right: Create a New Local Variable per Iteration

```java
import java.util.ArrayList;
import java.util.List;

class FixedLoopCapture {
    static List<Runnable> build() {
        List<Runnable> tasks = new ArrayList<>();

        for (int i = 0; i < 3; i++) {
            final int index = i;
            tasks.add(() -> System.out.println(index));
        }

        return tasks;
    }

    public static void main(String[] args) {
        build().forEach(Runnable::run); // Prints 0, 1, 2.
    }
}
```

Each iteration creates a distinct `index` variable, assigned once and never mutated. Each corresponding lambda retains `0`, `1`, `2` per capture semantics. The `final` keyword can be omitted if `index` remains *effectively final*.

### 8.3. Enhanced `for`: Each Iteration's Loop Variable Can Be Captured

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

class EnhancedForCapture {
    static List<Supplier<String>> build(List<String> names) {
        List<Supplier<String>> tasks = new ArrayList<>();

        for (String name : names) {
            tasks.add(() -> name);
        }

        return tasks;
    }

    public static void main(String[] args) {
        List<Supplier<String>> tasks =
            build(List.of("An", "Binh", "Chi"));

        tasks.forEach(t -> System.out.println(t.get()));
    }
}
```

In an enhanced `for` loop, the iteration variable is treated as a separate variable per iteration under language rules, so capturing `name` in this example is valid **as long as `name` is not reassigned inside the loop body**.

Do not extrapolate from this to assume you can capture any updated variable in any kind of loop. Always examine **where the captured variable is declared and how many times it is assigned**.

## 9. Why Does the Capture Rule Not Automatically Produce a Pure Function?

Compare two lambdas that both compile cleanly:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntUnaryOperator;
import java.util.function.IntSupplier;

class PurityContrast {
    static void example() {
        int base = 10;
        IntUnaryOperator pureAdder = x -> x + base;

        AtomicInteger counter = new AtomicInteger();
        IntSupplier stateful = () -> counter.incrementAndGet();

        System.out.println(pureAdder.applyAsInt(5)); // 15
        System.out.println(pureAdder.applyAsInt(5)); // 15

        System.out.println(stateful.getAsInt()); // 1
        System.out.println(stateful.getAsInt()); // 2
    }
}
```

Both `base` and `counter` are *effectively final* local variables. However:

- `pureAdder` only reads `base` and its argument, returning an arithmetic result. Under suitable arithmetic assumptions, the same input gives the same output with no external effects.
- `stateful` mutates **the referenced `AtomicInteger` object**. Each call can return a different value. It is not pure.

**Purity** is not determined solely by the `final` keyword or lambda syntax. You must examine all dependencies, mutable data, and side effects such as I/O, time, randomness, and state updates.

### 9.1. Refactoring to Make Dependencies Explicit

Instead of letting a lambda read a mutable `settings` object:

```java
class MutableSettings {
    int discountPercent = 10;
}

MutableSettings settings = new MutableSettings();
IntUnaryOperator bad = price -> price * (100 - settings.discountPercent) / 100;
```

You can extract the discount percentage into a **fixed value**:

```java
int discountPercent = settings.discountPercent;

IntUnaryOperator calculateDiscountedPrice =
    price -> price * (100 - discountPercent) / 100;
```

Now the result does not change if `settings` is mutated later. However, this expression is purely **illustrative**: `int` multiplication can overflow, and real monetary calculations should use appropriate currency types and rounding rules. Extracting facts into a local variable does not automatically guarantee numerical correctness.

## 10. Lambdas in Stream: *Effectively Final* and Side Effects Are Two Separate Questions

Java Streams let you express data pipelines using higher-order functions:

```java
import java.util.List;

class StreamExample {
    static List<Integer> aboveThreshold(
        List<Integer> values,
        int threshold
    ) {
        return values.stream()
            .filter(value -> value > threshold)
            .toList();
    }
}
```

`threshold` is an *effectively final* method parameter, so the lambda in `filter` can capture it. The pipeline is easy to reason about because the predicate depends only on `value` and `threshold`.

### 10.1. You Cannot Use a Regular Local Accumulator Variable in a Lambda

```java
int sum = 0;
values.forEach(value -> sum += value); // COMPILE ERROR.
```

`sum += value` tries to reassign `sum` from the enclosing scope, breaking the capture rule. This guides developers toward explicit aggregation operations:

```java
int sum = values.stream()
    .mapToInt(Integer::intValue)
    .sum();
```

No variable outside the lambda needs to be mutated. The Stream execution manages accumulation, while the code clearly expresses **the intent to compute a sum**, rather than hiding a mutable accumulator.

### 10.2. Using a Mutable Box as a Workaround — Valid to Compile, Prone to Risk

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger sum = new AtomicInteger();
values.forEach(value -> sum.addAndGet(value)); // Compiles.
```

`sum` is an *effectively final* reference variable; calls to `addAndGet` mutate **the object's contents**. However, the code:

- Has **side effects** outside the callback.
- When switched to a parallel stream, operating on a single shared state point can create **performance contention**; `AtomicInteger` only guarantees atomicity of its own operations, not that every surrounding workflow becomes atomic.
- Makes it harder to apply Stream-law-based transformations or uphold Stream callback requirements (**non-interfering** and generally **stateless**).

For most ordinary summations, `mapToInt(...).sum()` or a proper `reduce` is clearer. For large sums that might overflow `int`, consider `mapToLong`, larger-precision integer types, or overflow checks fitting your requirements.

### 10.3. Do Not Mutate the Data Source Currently Processed by a Stream

```java
List<String> names = new java.util.ArrayList<>(List.of("An", "Binh"));

// Do not modify names inside the pipeline iterating over names:
// names.stream().forEach(name -> names.add(name.toUpperCase()));
```

The commented lambda would satisfy **capture** rules because the `names` reference is not reassigned, yet mutating **the Stream's source while iterating** can violate traversal contracts, throw errors, or yield unpredictable results. The *effectively final* rule **does not** replace the requirement of avoiding interference with the data source (*non-interference*).

### 10.4. A Stream Is a Potentially Lazy Pipeline

```java
import java.util.List;
import java.util.stream.Stream;

class LazyStream {
    static void example() {
        int multiplier = 3;

        Stream<Integer> pipeline = List.of(1, 2, 3)
            .stream()
            .map(x -> x * multiplier);

        List<Integer> result = pipeline.toList();
        // [3, 6, 9]
    }
}
```

`Stream.map` typically sets up an **intermediate transformation**, whereas a terminal operation like `toList()` triggers evaluation. `multiplier` still must be *effectively final* when referenced in the lambda; laziness does not let you reassign the local variable and expect the lambda to read a "new value" when the terminal operation runs.

Conversely, if the lambda reads a **mutable field or mutable object**, the observed value can depend on when the pipeline actually executes—another reason to favor pure functions when working with Streams.

## 11. Capture in Asynchronous Tasks and Multi-Threaded Environments

A lambda can execute **after** it is created, or on a different thread. This is where distinguishing captured values from mutable state becomes especially important.

```java
import java.util.concurrent.CompletableFuture;

class AsyncCapture {
    static CompletableFuture<String> greeting(String name) {
        String prefix = "Hello ";

        return CompletableFuture.supplyAsync(
            () -> prefix + name
        );
    }
}
```

`name` and `prefix` are valid captured values; the `greeting` method can return before the lambda finishes running. Because they are *effectively final*, a whole class of ambiguities about **reassigning the local variables themselves** is avoided.

However, if capturing a shared mutable object:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

class SharedStateCapture {
    static CompletableFuture<Integer> example() {
        List<String> names = new ArrayList<>();

        CompletableFuture<Integer> size = CompletableFuture.supplyAsync(
            () -> names.size()
        );

        names.add("An"); // The same object may be read/written concurrently.
        return size;
    }
}
```

`names` is still *effectively final*, yet `ArrayList` is not safe for unsynchronized concurrent reads and writes. The result of `size` may depend on scheduling; in data-race scenarios, lacking a *happens-before* relationship even breaks *visibility* assumptions.

### 11.1. A `final` Reference Does Not Replace *Thread Safety*

Three questions to check independently:

1. **Compilation:** are captured local variables `final`/*effectively final*?
2. **Purity:** does the lambda read or mutate mutable state or perform I/O?
3. **Concurrency safety:** if running across multiple threads, do operations on shared data have synchronization/*happens-before* and suitable thread-safety contracts?

A "yes" to (1) **does not imply** "yes" to (2) or (3).

### 11.2. What Does `AtomicInteger` Solve — and What Does It Not Solve?

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger completed = new AtomicInteger();
Runnable markCompleted = () -> completed.incrementAndGet();
```

`incrementAndGet` is an atomic increment of `AtomicInteger` itself per its contract. This is useful when a counter is genuinely shared across threads. However:

- The lambda still has a **side effect**.
- Combining multiple separate read/write operations does not automatically form a transaction.
- Using `AtomicInteger` instead of `reduce` for a pure computation usually makes code harder to follow and increases contention.
- `AtomicInteger` does not make other objects in the system thread-safe.

When a truly shared counter is needed, use appropriate concurrency utilities and clearly establish state ownership. When you only need to aggregate data, prefer value-returning computations instead of updating a global variable or a captured mutable "box."

## 12. Workarounds Worth Thinking Twice About

### 12.1. Single-Element Arrays

```java
int[] counter = {0};
Runnable increase = () -> counter[0]++;

increase.run();
System.out.println(counter[0]); // 1
```

This compiles because `counter` is a **reference variable that is not reassigned**; the array's element is mutated. Yet `counter[0]++` is not inherently safe under thread contention, and it hides a mutable value inside an API that appears to accept only local variables.

This is not a way to capture a mutable local variable. You have merely **changed the model** from a "reassigned integer variable" to an "array object with a mutable element."

### 12.2. Using `AtomicReference` for Everything

```java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<String> message = new AtomicReference<>("start");
Runnable update = () -> message.set("done");
```

Sometimes this is the right tool for shared state. But if all work runs sequentially inside a single method, using `AtomicReference` just to bypass capture limits usually makes code longer without adding domain meaning.

### 12.3. Extracting Computations into Functions with Explicit Parameters

Instead of stuffing data into a mutable box:

```java
int[] total = {0};
prices.forEach(price -> total[0] += price);
```

use a fold or an aggregation function with clear inputs and outputs:

```java
int total = prices.stream()
    .mapToInt(Integer::intValue)
    .sum();
```

To compute a multi-step value, you can use a regular helper:

```java
static int discountedAmount(int price, int discountPercent) {
    return price * (100 - discountPercent) / 100;
}
```

This example only demonstrates **explicit inputs**; when real money is involved, consider overflow, units, and rounding rules. Do not force every small transformation into a capturing lambda when a simple pure method is easier to understand.

## 13. Practical Example: Fixed Configuration in an Order Filter

Suppose a service reads a minimum-quantity configuration and filters eligible orders. You can use a **factory** taking the configuration and returning a `Predicate` that captures that data:

```java
import java.util.List;
import java.util.function.Predicate;

record Order(String id, int itemCount, boolean paid) {}

class OrderFilters {
    static Predicate<Order> eligible(int minItems) {
        if (minItems < 0) {
            throw new IllegalArgumentException("minItems must be >= 0");
        }

        return order ->
            order.paid() && order.itemCount() >= minItems;
    }

    static List<Order> filterEligible(
        List<Order> orders,
        Predicate<Order> rule
    ) {
        return orders.stream().filter(rule).toList();
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("A", 3, true),
            new Order("B", 1, true),
            new Order("C", 5, false)
        );

        Predicate<Order> rule = eligible(2);
        List<Order> selected = filterEligible(orders, rule);
        System.out.println(selected); // Order A only.
    }
}
```

Analysis:

1. `minItems` is a parameter of `eligible` and is never reassigned; it is captured validly.
2. `order` is the parameter of the **lambda itself**, not a captured variable.
3. `Order` is a `record` that is immutable given the primitive/immutable components in this example; the predicate only reads data without mutating orders.
4. `rule` can be reused multiple times with the same threshold, even after `eligible` returns.
5. To use a new threshold, you can create a new `Predicate` via `eligible(4)` instead of mutating a shared mutable field.

This design makes testing straightforward:

```java
Predicate<Order> rule = OrderFilters.eligible(2);

assert rule.test(new Order("X", 2, true));
assert !rule.test(new Order("Y", 1, true));
assert !rule.test(new Order("Z", 4, false));
```

`assert` statements only run when enabled via JVM configuration, such as `-ea`; in real projects, use a test framework whose assertions run under your test contract. The snippet illustrates test cases for a pure predicate.

### What If Configuration Changes Over Time?

Do not expect a `Predicate` created with `eligible(2)` to automatically switch to threshold `4` when a config file changes. It captures the **value passed** at the time the lambda was created.

If the application needs reconfiguration, there are two clear options:

- **Configuration snapshot:** create a new predicate when config changes are detected, then swap the predicate reference at the orchestration boundary with appropriate synchronization.
- **Read configuration on evaluation:** the lambda queries a mutable or thread-safe config source on each execution. This can fit dynamic requirements, but the predicate is no longer a pure function purely over `Order`; consistency and concurrency must be accounted for.

Do not quietly pick the second approach and still reason about the predicate as a pure function with a fixed threshold.

## 14. Separating Perspectives: Capture, Lifetime, and Performance

### 14.1. Capturing Lambdas Can Keep Objects Alive

```java
import java.util.List;
import java.util.function.Supplier;

class RetainedReference {
    static Supplier<Integer> makeReader(List<?> buffer) {
        return () -> buffer.size();
    }
}
```

If the program holds `Supplier` for a long time, it can indirectly retain a **reference to the `buffer` list**, preventing the object from being garbage-collected while still reachable from the closure.

For long-lived callbacks, schedulers, listeners, or caches, this is an issue of **lifetime and reference ownership**. When you only need a small number from an object, consider capturing a computed value instead of the entire object:

```java
int bufferSize = buffer.size();
Supplier<Integer> reader = () -> bufferSize;
```

Only do this if the business logic genuinely wants the **size at callback creation time**. If the current size must stay fresh, a different state-reading model and lifecycle management are required.

### 14.2. `this` Can Also Be Retained

A lambda using `this` or an instance field can hold a link to the enclosing instance. In long-lived listeners, this can unintentionally extend the lifetime of that object and the resources it owns. Consider unregistering listeners and managing lifecycles properly.

### 14.3. Do Not Speculate About Every Implementation Detail

A lambda does not necessarily correspond to a newly allocated anonymous class instance each time. The compiler and JVM may use mechanisms like `invokedynamic` and appropriate optimizations. Avoid relying on:

- How many objects are allocated in specific cases without measuring.
- Reference identity `==` between two lambdas with the same body.
- Assuming a non-capturing lambda must be reused as a singleton in an observable way.
- Any internal field layout of a closure object.

When weighing capture costs, **measure on real workloads**, prioritizing clear data boundaries, concurrency safety, and testability first.

## 15. Common Misconceptions

| Misconception | Accurate fact to remember |
| --- | --- |
| "A variable can only be captured if it has the `final` keyword." | *Effectively final* variables can also be captured. |
| "Only assignments occurring before lambda creation matter." | A relevant reassignment **after** the lambda expression can still prevent the whole snippet from compiling. |
| "Reassigning the same value preserves *effectively final*." | The rule checks the assignment operation itself, not value equality. |
| "`final List` means the List's elements cannot change." | `final` only fixes the reference variable; the object can still be mutable. |
| "Lambdas capture a deep copy of an object." | Lambdas capture the **reference** value, without automatically deep-copying objects. |
| "Having `AtomicInteger` makes a lambda pure." | `incrementAndGet` still mutates shared state. |
| "`AtomicInteger` makes any sequence of operations transactionally safe." | Only operations guaranteed atomic by the API carry that guarantee. |
| "Instance fields must also be *effectively final*." | This is a capture rule for local variables/parameters, and does not apply the same way to instance or static fields. |
| "Lambda parameters can reuse any external variable name." | Java lambdas do not allow redeclaring a local variable name already in the enclosing scope that way. |
| "With `final`, multi-threaded reads/writes are definitely safe." | Valid capture does not provide synchronization or happens-before for mutable objects. |
| "`Stream.map` computes immediately when called." | `Stream.map` is an intermediate operation typically evaluated when a terminal operation demands it. |
| "You need to update a `sum` variable from a lambda to compute a sum." | Using `sum`, `reduce`, or an appropriate collector is usually clearer. |

## 16. Self-Check Exercises

### Exercise 1 — Will It Compile?

```java
int number = 3;
Runnable show = () -> System.out.println(number);
number = 3;
```

**Answer:** No. `number` is reassigned even though the value remains `3`; it is no longer *effectively final*.

### Exercise 2 — Capturing a Variable Not Initialized Immediately?

```java
int offset;
if (vip) offset = 10;
else offset = 0;

IntUnaryOperator f = x -> x + offset;
```

**Answer:** Valid if `vip` is a boolean in scope, names are properly declared, and `offset` is not reassigned elsewhere. Both mutually exclusive branches initialize `offset` before it is read.

### Exercise 3 — `final` Reference and Object Mutation

```java
final List<String> names = new ArrayList<>();
Supplier<Integer> size = () -> names.size();
names.add("An");
```

Question: Is the code valid, and what does `size.get()` return?

**Answer:** Valid with the required imports. `names` is not reassigned; `names.add` mutates the object. `size.get()` returns `1` assuming no other modifications.

### Exercise 4 — Fixing Capture in a `for` Loop

```java
List<Runnable> tasks = new ArrayList<>();
for (int i = 0; i < 3; i++) {
    tasks.add(() -> System.out.println(i));
}
```

**Answer:** Declare `final int index = i;` inside the loop body, then capture `index`. Each lambda holds a distinct value; if run sequentially in insertion order, the output is `0`, `1`, `2`.

### Exercise 5 — Why Is This Not a Pure Function?

```java
AtomicInteger count = new AtomicInteger();
IntSupplier next = () -> count.incrementAndGet();
```

**Answer:** `count` is an *effectively final* reference, yet `next` has a side effect mutating the object and two calls can return different results. Capture validity and purity are independent properties.

### Exercise 6 — Stream and Accumulator

Why does the following fail to compile, and what is a better replacement?

```java
int sum = 0;
values.stream().forEach(v -> sum += v);
```

**Answer:** `sum` is reassigned inside the lambda, so it is not *effectively final*. For a valid list of integers, use `values.stream().mapToInt(Integer::intValue).sum()` or a corresponding `reduce`. Consider overflow if the data domain is unbounded.

### Exercise 7 — Asynchronous Callback

A lambda captures an *effectively final* `ArrayList` and reads `size()` on another thread while the main thread adds elements. Is it guaranteed safe?

**Answer:** No. The reference variable is validly captured, yet `ArrayList` is not inherently safe for concurrent reads and writes; you need immutable snapshot data or an appropriate synchronization/data-structure contract.

### Exercise 8 — Redesigning for Explicit Dependencies

A `Predicate<Order>` reads a mutable configuration field `service.minimumItems`. Propose how to make the threshold stable data and reduce hidden state dependencies.

**Suggested Answer:** Read `int minItems = service.minimumItems;` at the orchestration boundary, then create `Predicate<Order> eligible = order -> order.itemCount() >= minItems;`. When a new configuration is required, intentionally recreate the predicate. If real-time updates are needed, design a properly synchronized state-reading path and accept that the predicate depends on timing.

## 17. Checklist When Writing Capturing Lambdas in Java

When a lambda uses a name outside its own parameter list, check in order:

1. **What is that name?** A local variable, enclosing method parameter, exception parameter, instance field, or static field?
2. **If it is a local variable/parameter, is it `final` or *effectively final*?** Are there any `=`, `+=`, `++`, `--`, or other reassignments?
3. **Is the variable definitely initialized before being read?** Check all conditional branches under *definite assignment* rules.
4. **Does the lambda capture a primitive value or an object reference?** If a reference, can the object change?
5. **Does the lambda use mutable state or I/O?** If so, should pure computation be separated from effects?
6. **When does the lambda run?** Immediately inside the method, when a Stream terminal operation executes, or asynchronously after the method returns?
7. **Is there a risk of sharing objects across threads?** `final`/*effectively final* does not replace synchronization, atomicity, or happens-before.
8. **Is there a loop counter variable?** With classic `for`, create a separate local variable per iteration; with enhanced `for`, avoid reassigning the iteration variable.
9. **Have you chosen a sensible way to aggregate data?** Do not use a one-element array/`AtomicInteger` to disguise an accumulator when `sum`, `reduce`, or a collector fits better.
10. **Does the lambda keep references alive too long?** Watch out for capturing large objects, `this`, listeners, and resources needing release.

**Conclusion:** Java's `final` or *effectively final* rule restricts **reassigning local variables captured by a lambda**, giving closures clear semantics across scope and time boundaries. That rule **does not automatically guarantee deep immutability, purity, or multi-threaded safety**. Good design captures stable facts when appropriate, places side effects where they can be controlled, and uses functions/Stream operations that clearly express transformations instead of bypassing the rules with unnecessary mutable state.
