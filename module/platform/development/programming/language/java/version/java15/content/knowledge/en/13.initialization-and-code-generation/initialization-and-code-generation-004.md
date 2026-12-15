# Static Initializers and Circular Initialization Dependencies in Java 15+

## 1. Objectives and Scope

When a Java program loads new classes or **generates class files at runtime**, we must clearly distinguish **defining a class**, **linking**, and **initializing**. A class known to the JVM **has not necessarily executed `static { ... }`**. Accessing static fields or methods can trigger class initialization; if A's initializer uses B and B's initializer uses A, we have a **circular initialization dependency**.

Since Java 15, `MethodHandles.Lookup.defineHiddenClass(byte[], boolean, ClassOption...)` introduces a practical scenario: frameworks can create multiple **hidden classes** from class-file bytes and choose whether to initialize immediately or defer until first use. Accordingly, this lesson combines **current Java Language Specification rules** with the official **hidden class** API of Java 15+.

After this lesson, you will be able to:

1. Distinguish **loading / linking / preparation / initialization** and the execution order of static field initializers and static blocks.
2. Know when `<clinit>` is triggered and when `SomeClass.class` or reading `.class` bytes **does not** run the static initializer.
3. Explain why an A → B → A cycle on the **same thread** can read a **default value** instead of causing infinite recursion.
4. Recognize **deadlock situations across multiple threads** when they initialize mutually dependent classes.
5. Use `defineHiddenClass(bytes, true/false)`, `Lookup.ensureInitialized(Class<?>)`, and `MethodHandle` properly.
6. Handle `ExceptionInInitializerError` / `NoClassDefFoundError` and design code generation to avoid initialization cycles.

This lesson uses only supported Java mechanisms. It does not use `Unsafe.defineAnonymousClass` or internal APIs, requires no preview features, and does not require deploying new applications on an end-of-life Java 15 runtime.

## 2. Four Stages of a Class Lifecycle

### 2.1. Loading — How the JVM Locates or Receives a Class Definition

An ordinary class can be loaded by a class loader from `.class`/JAR files. For hidden classes, `MethodHandles.Lookup.defineHiddenClass` takes a **valid `ClassFile` byte array** and asks the JVM to define a class without a discoverable binary name like a normal class.

**Loading or defining does not mean running code in the static initializer.** Reading a resource via `Class.getResourceAsStream(...)` only reads bytes; the read operation itself **does not** execute `<clinit>` of the class inside the resource.

### 2.2. Linking — Verification, Preparation, and Resolution

Before a class can be used, the JVM must verify and prepare the class's structures:

- **Verification:** verifies the validity of the class file/bytecode per JVM rules.
- **Preparation:** allocates state for static fields and assigns initial **default values**: `0` for `int`, `false` for `boolean`, `null` for reference variables. Constant variables have separate handling rules.
- **Resolution:** resolves symbolic references to other classes/fields/methods; some resolution steps can be performed **lazily** when actually needed.

The most important fact in this lesson: **default values exist before the initializer assigns the values you wrote in source code**. For `static int x = compute();`, `x` initially holds `0` during preparation; the value returned by `compute()` is assigned only when initialization reaches that declaration.

### 2.3. Initialization — Executing `<clinit>`

The Java compiler synthesizes static initialization into work equivalent to a special JVM method named `<clinit>`. It consists of static field initializer expressions and `static { ... }` blocks ordered by their **textual appearance in source**.

```java
class Registry {
    static int first = init("first", 1);
    static {
        System.out.println("block");
    }
    static int second = init("second", first + 1);

    static int init(String label, int value) {
        System.out.println(label + "=" + value);
        return value;
    }
}
```

This is an **illustrative class**, without a `main` method. When a valid operation triggers `Registry` initialization, the print order is:

```text
first=1
block
second=2
```

Do not interpret a class loader reading `Registry.class` as guaranteed to print these lines. There must be an **initialization trigger condition**.

### 2.4. Class Initialization Happens Once per Identity

Under normal conditions, each **class identity in the JVM** is successfully initialized **once**, not once per reference variable or per method call. Class identity depends on how the class/loader is defined; two hidden classes defined **twice from the same bytes** are still **two distinct classes**, each with its own static state and initialization.

When the initializer finishes, other threads can proceed to use the initialized class. If the initializer fails, that class identity transitions to the **erroneous** state and `<clinit>` will not be retried automatically on subsequent accesses.

## 3. When Does Java Actually Run a Static Initializer?

According to JLS `12.4.1`, operations that typically trigger initialization of the relevant class include:

| Operation | Can trigger initialization? | Notes |
| --- | --- | --- |
| `new SomeClass()` | **Yes** | The class must be initialized before creating an instance |
| Calling a `static` method declared in the class | **Yes** | For example `SomeClass.run()` |
| Reading/writing a `static` field that is not a constant variable | **Yes** | For example `SomeClass.counter` |
| Reading a compile-time constant `static final int LIMIT = 10;` | **Normally no** | A **constant variable** value can be inlined, creating no active use initializing the declaring class |
| Evaluating `SomeClass.class` | **Not by itself** | Obtaining a `Class<?>` object is not equivalent to initializing |
| `Class.forName("pkg.SomeClass")` | **Yes**, for a named class and the one-parameter method | This differs from merely reading metadata |
| `Class.forName(name, false, loader)` | **Does not request immediate initialization** | Applies to named classes; `false` is the initialize flag |
| Reading `SomeClass.class` as **resource bytes** | **Not by itself** | `getResourceAsStream` only reads binary data |
| `Lookup.defineHiddenClass(bytes, true)` | **Yes** | The JVM defines and initializes the hidden class before returning |
| `Lookup.defineHiddenClass(bytes, false)` | **Not initialized merely by this call** | The class is defined and linked; a later active use still initializes it |
| `Lookup.ensureInitialized(targetClass)` | **Yes**, if not yet initialized | Java 15+ API; requires the class to be accessible to `Lookup` |
| Invoking a `MethodHandle` targeting a static method of an uninitialized class | **Yes** | Invoking the handle is an active use; merely obtaining the handle does not necessarily initialize |

**Two common exceptions causing confusion:**

- **Compile-time constants**: `static final int X = 7;` usually does not trigger initialization when accessed as a constant variable. However, `static final int X = readConfig();` is **not** a constant variable because its initializer is not a constant expression; reading `X` will trigger initialization.
- **Superclasses and interfaces**: before initializing a class, the JVM must initialize required superclasses and superinterfaces declaring default methods per the specification, if not yet initialized. Do not deduce that merely “mentioning a type” in source makes every related type run its static block.

Do not rely on **side effects in a static block** when you only intend to look up a type, read a resource, or inspect metadata.

## 4. Same-Thread Dependency Cycle A → B → A

Suppose two classes depend on each other while assigning static fields:

```java
class A {
    static int value = B.value + 1;
}

class B {
    static int value = A.value + 1;
}
```

These are two **illustrative classes**; this snippet has no `main` method. If **A** sees active use first, the JVM can perform the following sequence:

1. The JVM **prepares** A; `A.value` receives default value `0`.
2. Initialization of A begins; it reaches the expression `B.value + 1`.
3. Accessing `B.value` starts initializing B. Inside B, it reaches `A.value + 1`.
4. The JVM recognizes that **A is already being initialized by this same thread**. Under JLS `12.4.2`, the repeated initialization request on the same thread completes immediately; it **does not recursively re-run A's entire initializer**.
5. Because `A.value` has not yet been assigned the result of the expression in step 2, B observes `A.value == 0` and computes `B.value = 1`.
6. B finishes; A resumes and computes `A.value = 2`, then finishes.

Result afterward: **`A.value == 2` and `B.value == 1`**. This demonstrates that **circular initialization does not necessarily cause `StackOverflowError`**. However, reading **the default value of an incompletely initialized class** can produce incorrect business results.

If **B is initialized first**, the reverse path can yield **`A.value == 1`, `B.value == 2`**. Therefore, **do not design logic that depends on accidental active-use ordering**.

**Important:** this is the **same-thread** case with fields in different classes; the compile-time **illegal forward reference** restriction for directly referencing a field declared later within the same class still applies. Do not take the fact that this example compiles as proof that every circular reference is safe.

## 5. Two Threads and Deadlock Risk During Cross-Initialization

Java synchronizes initialization **per class identity**. When class C is being initialized by thread T1, a thread T2 needing to initialize C may have to **wait for T1 to finish**.

A dangerous scenario in dynamic runtime code:

| Step | Thread T1 | Thread T2 |
| --- | --- | --- |
| 1 | Begins initializing A | Begins initializing B |
| 2 | `A.<clinit>` needs to use B | `B.<clinit>` needs to use A |
| 3 | Waits for B to finish (B is being initialized by T2) | Waits for A to finish (A is being initialized by T1) |
| 4 | Cannot make progress | Cannot make progress |

This is a **possible deadlock model**, not guaranteed output of any particular run. Thread scheduling might let one thread initialize both A and B first, avoiding deadlock while still exposing **incomplete state** as in Section 4.

**Do not write an example deliberately creating a deadlock to learn by running it inside the main process.** When a thread hangs inside class initialization, timeout handling and diagnosis are harder than in a regular method. For product testing, use fixtures with timeouts in a separate process and collect thread dumps/logs with appropriate JVM tools.

### How to Prevent It by Design

- Keep `static { ... }` **short**, avoiding work that requires I/O, networking, complex locks, or starting a thread and calling `join()`.
- Avoid having A's initializer access `static` members of B if B also depends on A; design an **acyclic dependency graph during the initialization phase**.
- Move object wiring, configuration loading, and generated-class setup to an explicit **bootstrap method**, after class metadata is ready.
- Replace mutually initialized global static fields with **constructor injection** or pass an immutable configuration built in a separate step.
- With generated bytecode, establish an explicit **define → link → initialize → expose** order, preventing static initializers from unexpectedly triggering one another's side effects.

## 6. Java 15 Hidden Classes: `initialize = true` and `false`

Main signature:

```java
MethodHandles.Lookup defined = lookup.defineHiddenClass(
        classFileBytes, false);
Class<?> hidden = defined.lookupClass();
```

This is **an illustrative snippet**, not a standalone program. The lookup must have **full privilege access**, and the bytes must be a valid class file whose internal name is in the **same package** as the lookup class. The hidden class has already been defined and linked by the JVM when the method returns.

### `defineHiddenClass(bytes, true)`

- Defines the class from the new bytes.
- The JVM **initializes the class** immediately during the call.
- If `<clinit>` has side effects or throws an error, they occur **before the method returns**.
- Suitable when the runtime needs to guarantee that all static state of the class is complete before exposing a reference to other components.

### `defineHiddenClass(bytes, false)`

- Defines and links the class, **without requesting initialization yet**.
- If you subsequently obtain a `MethodHandle` to a static method, merely looking up the handle does not mean the method has been called; **invoking** the handle triggers class initialization when needed.
- If the framework needs to proactively initialize once ready, use `defined.ensureInitialized(hidden)` or an appropriate active use.
- **Does not mean “permanently skip the static initializer”**. A static method call, static field access, or other trigger will still run the initializer per JVM rules.

### Using `Lookup.ensureInitialized(Class<?>)`

Since Java 15, `MethodHandles.Lookup.ensureInitialized(targetClass)` allows requesting initialization of a specific class when the `Lookup` has access rights. It returns `Class<?>` after the class is initialized, or per specification can also return when **the class is currently being initialized by the current thread**; therefore, do not treat a recursive call inside the same `<clinit>` as a barrier guaranteeing “all fields are assigned”.

```java
MethodHandles.Lookup hiddenLookup =
        lookup.defineHiddenClass(classFileBytes, false);
Class<?> hidden = hiddenLookup.lookupClass();

// When the framework has finished preparing dependencies:
hiddenLookup.ensureInitialized(hidden);
```

This is an illustrative snippet requiring `lookup` and `classFileBytes` to already exist. Avoid calling `ensureInitialized` inside a chain of mutually dependent static initializers: it only shifts **when** initialization starts, without breaking an A ↔ B cycle by itself.

**Each call to `defineHiddenClass` creates a new class identity**, even with the same `byte[]`. Two hidden classes have separate static state and each runs its own initializer. Do not use `Class.forName` to look up a hidden class again via `Class.getName()`; it has no discoverable binary name like a normal class. Retain the needed `Lookup`, `Class<?>`, or `MethodHandle`.

## 7. Complete Java 15+ Example: Same-Thread Cycle, Eager/Lazy Hidden Classes, Initialization Failure

This example demonstrates three scenarios in **a single Java file**: (1) same-thread A/B dependency cycle; (2) reading a nested class's bytes and defining **two hidden classes** from the same bytes, one lazy and one eager; (3) an initializer throwing an exception so you can observe the class becoming erroneous. No external libraries are needed.

### 7.1. Create `src/demo/InitializationCycleDemo.java`

```java
package demo;

import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class InitializationCycleDemo {
    static class A {
        static int value = B.value + 1;
        static {
            System.out.println("A.<clinit> value=" + value);
        }
    }

    static class B {
        static int value = A.value + 1;
        static {
            System.out.println("B.<clinit> value=" + value);
        }
    }

    static class HiddenTemplate {
        static {
            System.out.println("HiddenTemplate.<clinit>");
        }

        static int answer() {
            return 42;
        }
    }

    static class Broken {
        static final int ANSWER = compute();

        static int compute() {
            throw new IllegalStateException("bad configuration");
        }
    }

    public static void main(String[] args) throws Throwable {
        System.out.println("cycle-start");
        System.out.println("A.value=" + A.value);
        System.out.println("B.value=" + B.value);

        byte[] bytes;
        try (InputStream in = InitializationCycleDemo.class
                .getResourceAsStream(
                        "InitializationCycleDemo$HiddenTemplate.class")) {
            if (in == null) {
                throw new IOException("Missing HiddenTemplate class resource");
            }
            bytes = in.readAllBytes();
        }

        MethodHandles.Lookup lookup = MethodHandles.lookup();

        // Define, link; do not initialize the first hidden class yet.
        MethodHandles.Lookup lazy = lookup.defineHiddenClass(bytes, false);
        System.out.println("after-lazy-define");

        // A SECOND hidden class is defined and initialized immediately.
        MethodHandles.Lookup eager = lookup.defineHiddenClass(bytes, true);
        System.out.println("after-eager-define");
        System.out.println("same-hidden-class="
                + (lazy.lookupClass() == eager.lookupClass()));

        // Looking up the handle is separate from invoking it.
        MethodHandle answer = lazy.findStatic(
                lazy.lookupClass(),
                "answer",
                MethodType.methodType(int.class));

        // Invocation triggers initialization of the lazy hidden class.
        System.out.println("lazy-answer=" + (int) answer.invokeExact());

        try {
            System.out.println(Broken.ANSWER);
        } catch (ExceptionInInitializerError error) {
            System.out.println("first-error="
                    + error.getClass().getSimpleName());
        }
        try {
            System.out.println(Broken.ANSWER);
        } catch (NoClassDefFoundError error) {
            System.out.println("second-error="
                    + error.getClass().getSimpleName());
        }
    }
}
```

### 7.2. Compile and Run

Run from the directory containing `src`. Use a supported modern JDK whose `javac` accepts `--release 15` (such as JDK 21):

```bash
javac --release 15 -encoding UTF-8 -d out src/demo/InitializationCycleDemo.java
java -cp out demo.InitializationCycleDemo
```

`javac` generates the nested class files under `out/demo`, including `InitializationCycleDemo$HiddenTemplate.class`. `getResourceAsStream(...)` locates the resource in package `demo` and reads the class file **in binary form**, without requesting loading/initialization of the template class by name.

**Exact stdout for a normal run without concurrency:**

```text
cycle-start
B.<clinit> value=1
A.<clinit> value=2
A.value=2
B.value=1
after-lazy-define
HiddenTemplate.<clinit>
after-eager-define
same-hidden-class=false
HiddenTemplate.<clinit>
lazy-answer=42
first-error=ExceptionInInitializerError
second-error=NoClassDefFoundError
```

### 7.3. Explaining Each Part of the Output

**A/B part:**

- `main` accesses `A.value` first, triggering A's initialization.
- While A is initializing, it needs `B.value`, so B begins initializing.
- B needs `A.value`, but the same thread is already initializing A: the JVM does not initialize A again, so B reads the default value `0` of `A.value` and assigns `B.value=1`.
- B prints `B.<clinit> value=1` and finishes. A resumes, assigns `A.value=2`, and prints `A.<clinit> value=2`.
- The outer `A.value` and `B.value` lines reflect the state **after** the initialization chain has completed.

**Hidden class part:**

- `lookup.defineHiddenClass(bytes, false)` only defines and links the first hidden class, so it **does not print** `HiddenTemplate.<clinit>` before `after-lazy-define`.
- `lookup.defineHiddenClass(bytes, true)` defines the second class and **runs its initializer** immediately, so `HiddenTemplate.<clinit>` appears before `after-eager-define`.
- The two hidden classes have different identities: `same-hidden-class=false`. Using the same byte array does not make the JVM reuse an already defined class.
- `lazy.findStatic(...)` creates a method handle; when `answer.invokeExact()` is **called**, the first class initializes, thus printing `HiddenTemplate.<clinit>` **a second time**, then the method returns `42` and `main` prints `lazy-answer=42`.
- `MethodType.methodType(int.class)` describes a method taking no arguments and returning `int`. The `(int)` cast at `invokeExact()` is required so the call-site signature matches the method handle exactly.

**Failed initializer part:**

- `Broken.ANSWER` is `static final int` yet **is not a constant variable**, because it is assigned by calling `compute()` rather than a constant expression. Thus the first read forces `Broken` to initialize.
- `compute()` throws `IllegalStateException`. The JVM wraps non-`Error` exceptions in `ExceptionInInitializerError`, marks the class **erroneous**, and the caller prints `first-error=ExceptionInInitializerError`.
- The next access on **the same class identity/loader** does not re-run the initializer; the JVM throws `NoClassDefFoundError`, printing `second-error=NoClassDefFoundError`. Do not conclude the class file disappeared: this is the consequence of the prior failed initialization state.

**Why not print the hidden class name?** A hidden class's `Class.getName()` has a JVM-generated suffix that is not stable. Putting it in expected output would make tests runtime-dependent. The example only compares identity and prints stable results.

## 8. Hard Cases: Generated Dependencies and Uncontrolled Initialization

### 8.1. Generating Multiple Hidden Classes That Cross-Initialize

Suppose a framework defines hidden classes A and B, and A's initializer logic tries to call a static method of B while B's initializer tries to call back into A. The risk is similar to ordinary classes, yet harder because **hidden classes cannot be looked up by an ordinary binary name**. You must retain each class's `Class<?>`, `Lookup`, and `MethodHandle` and supply the references at the right time.

Distinguish two kinds of relationships:

- **Bytecode-level dependency:** the class file contains constant-pool symbolic references to **named classes**. These references are resolved according to JVM, class loader, and module rules.
- **Framework dynamic dependency:** the host passes a method handle, static field, callback, or object reference to a new hidden class to another class. That is a relationship managed by your runtime; the JVM will not automatically locate hidden classes by name.

In the second case, if you trigger initialization before **all required dependencies have been supplied**, the initializer may observe `null`, default values, or throw an exception. Therefore, build the dependency wiring first before letting static operations with side effects run.

### 8.2. Defining Before Initializing Does Not Automatically Solve Every Cycle

```text
Generate bytes A, B
    ↓
defineHiddenClass(bytesA, false)
defineHiddenClass(bytesB, false)
    ↓
Wire required references/callbacks in host
    ↓
Initialize each class in designed order
    ↓
Expose API/MethodHandles to other callers
```

This is a **reference architecture diagram**, not standalone Java code. Merely calling `defineHiddenClass(..., false)` for both does not mean cycles are cured: if initializing A still triggers initializing B and B still needs an unfinished value from A, the problem remains.

A more durable solution is to **break the cycle at the initializer stage** by moving the A↔B wiring into an explicit `bootstrap()` step. For example, a `RuntimeContext` object constructed by the host after defining the classes, passing immutable dependencies/handles into callbacks when the classes actually use them. `static { ... }` should avoid requiring other classes to already be in the initialized state.

### 8.3. Creating a `MethodHandle` Differs from Invoking It

```java
MethodHandles.Lookup h =
        lookup.defineHiddenClass(bytes, false);
MethodHandle mh = h.findStatic(
        h.lookupClass(),
        "run",
        MethodType.methodType(void.class));

// Only upon invoke are the method and its class actually used.
mh.invokeExact();
```

This is an **illustrative snippet** requiring the bytes and `run()` method to actually exist. `findStatic` verifies signatures/access per the API and creates the handle; class initialization is normally triggered **when the handle executes the static method**, not by obtaining `Class<?>` or defining the class. Do not treat `findStatic` as a guarantee that constructors or static data are already ready.

### 8.4. Ordering When Superclasses and Interfaces Are Involved

According to the JLS, when a class is initialized, required superclasses are initialized first; superinterfaces declaring **default methods** are also cases to watch. This ordering can introduce hidden dependencies that someone writing `static { ... }` might overlook when inspecting only the current class.

In particular, a generated class whose supertype belongs to another framework can trigger the supertype's initializer before its own. Inspect the entire **superclass/interface graph** when diagnosing output order and initialization errors.

## 9. Errors, Exceptions, and Diagnostics

| Symptom | Common cause | How to diagnose/handle |
| --- | --- | --- |
| Static value is `0`/`false`/`null` during initialization | Same-thread dependency cycle reading prepared default values | Identify A → B → A; move dependency wiring to post-init bootstrap |
| Program hangs on first use of a class | Possible deadlock between threads cross-initializing | Capture thread dumps/JVM diagnostics; inspect `<clinit>` threads and class-init waits |
| `ExceptionInInitializerError` | Non-`Error` exception thrown while `<clinit>` is running | Inspect `getCause()`, configuration, file/network, or failing dependency |
| `NoClassDefFoundError` after a prior initializer error | Class is already in the **erroneous** state | Find the **first** initialization error in logs; do not treat only the later throw |
| `ClassFormatError` / `VerifyError` | Corrupted class file bytes or invalid bytecode | Inspect binary bytes, verifier, bytecode generator, and version |
| `UnsupportedClassVersionError` | JVM does not support the class file version | Use `javap -verbose`, check runtime, compile with appropriate `--release` |
| `IllegalAccessException` at `defineHiddenClass` | Lookup lacks **full privilege access** | Obtain lookup from a trusted class/module; check lookup modes |
| `IllegalArgumentException` at `defineHiddenClass` | Internal name of bytes is not in the same package as the lookup class, or other input violation | Check package/internal name and class file |
| `NoSuchMethodException` with `findStatic` | Name/method type does not exist | Check signature in the class file |
| `WrongMethodTypeException` with `invokeExact` | Call-site types do not match `MethodHandle` exactly | Declare/cast exact types; understand `invoke` vs. `invokeExact` |
| Runtime relies on GC to unload hidden classes | References or `ClassOption.STRONG` still retain lifecycle | Manage caches, handles, instances; do not assume immediate unloading |
| Initializer runs multiple times despite thinking there is “only one class” | Framework defines **multiple hidden class identities** from the same bytes | Track `Class<?>` identity and `defineHiddenClass` call counts |

### 9.1. Do Not Blindly “Catch and Continue”

After initialization fails, that specific class can be in an erroneous state, so later calls will not re-initialize it like the first attempt. The right fix is to **resolve the root cause** and construct a valid runtime/class identity when truly needed, usually in a fresh startup sequence or through the framework's lifecycle mechanism. Defining a new hidden class creates a **different identity**, which **does not itself fix** the underlying bug and should not be used as a “magic retry”.

Avoid using `catch (Throwable ignored)` to turn every class initialization error into a default value. `Error` and verify/link failures indicate a runtime state unsuitable for continuing data processing as if nothing happened.

### 9.2. Diagnosing Without Depending on Scheduler Timing

- Log **activation order** and class identity, not just simple names; hidden class names carry dynamic suffixes.
- Inspect `static` methods called right at the start of `<clinit>`, static field dependencies, and classes created at bootstrap.
- Check `initialize=true/false` and calls to `Lookup.ensureInitialized` or `MethodHandle.invokeExact`.
- Use `javap -c -p` (or bytecode inspection tools) to examine `<clinit>` and reference ordering when source/bytecode is **auto-generated**.
- For suspected deadlocks, use thread dumps/tracing in an isolated environment to inspect the threads involved; do not create a test that can hang the main application process indefinitely.
- Confirm the class file version matches: `--release 15` produces class files with **major version 59**, verifiable via `javap -verbose`.

## 10. Design Patterns to Avoid Initialization Cycles

### Approach A: Remove Side Effects from Static Initializers

Instead of:

```java
// Illustrates the risk only, not a complete program.
class A {
    static final Service service = B.createService();
}
class B {
    static final Client client = A.createClient();
}
```

create less coupled classes and build the graph during a bootstrap step:

```java
// Illustrates structure; Service, Client, A, B must be defined in the project.
final class RuntimeBootstrap {
    static RuntimeContext start(Config config) {
        A a = new A();
        B b = new B();
        RuntimeContext context = new RuntimeContext(a, b, config);
        context.initialize();
        return context;
    }
}
```

These two snippets illustrate the idea and **are not standalone Java programs** because the example types are undefined. The goal is to move wiring/state-sharing logic into a controlled method and keep `A.<clinit>`/`B.<clinit>` from depending on each other.

### Approach B: Immutable Constants When Truly Constant

For completely independent values, constant expressions can be used:

```java
final class Limits {
    static final int MAX_ITEMS = 100;
    static final String PREFIX = "item-";
}
```

These fields are **constant variables** (if all JLS conditions are met), can be inlined by the compiler at call sites, and do not require running the declaring class's initializer when merely read.

**However:** changing constant values may require **recompiling callers** due to inlining; do not use constant variables as a “runtime configuration reader”. A value computed from the environment or a function is not a constant expression, and accessing it can trigger initialization.

### Approach C: Explicitly Orchestrate Initialization in Code-Generation Runtimes

- Generate/validate class bytes in the same package as the lookup class.
- Define hidden classes with `initialize=false` if runtime wiring must finish before initializers execute.
- Prevent `<clinit>` from triggering initialization of other dynamically generated classes with circular references.
- Once the dependency graph is valid, use `ensureInitialized` or an intentional active use, and only then expose `MethodHandle`s to request-handling threads.
- Define ownership/lifecycle clearly: use `STRONG` only when the class must stay tied to the defining loader; manage caches of `Class<?>` and `MethodHandle`.
- Write repeatable tests on the target JVM, without treating scheduler variations as a cure for cycles.

## 11. Review and Self-Check Checklist

1. Have you distinguished **prepare = default values** from **initialize = running static field initializers and static blocks**?
2. Which class gets **first active use**, and is that access an inlined constant variable?
3. Is there an A → B → A path in static initialization? If so, which default value will a thread observe?
4. Can multiple threads initialize mutually dependent classes concurrently? If so, have you eliminated the risk of **stalled mutual waiting**?
5. For hidden classes, are class bytes valid and in the same package as the lookup class?
6. Does `Lookup` have full privilege access in the proper scope? Was `initialize=true/false` chosen deliberately?
7. Have you separated **creating a method handle** from **invoking the handle**, and called `ensureInitialized` at the right point?
8. When an initializer fails, do you inspect the **first error** instead of looking only at `NoClassDefFoundError` on later calls?
9. When testing multiple hidden classes generated from the same bytes, do you recognize they are **distinct class identities**?
10. Do any static initializers perform I/O, hold locks, start/join threads, or cross-reference unnecessarily?
11. Have you inspected generated code with `javap`, and tested init order and appropriate timeouts for multithreaded cases?
12. Is the operational JDK still vendor-supported and compatible with the class file version?

## 12. Authoritative References Still Applicable

- **Java Language Specification, `12.4.1` and `12.4.2`:** class initialization triggers, synchronization, and same-thread recursion handling: https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.4
- **Java Virtual Machine Specification `5.5 Initialization`:** active uses in bytecode and `MethodHandle`, initialization states: https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html#jvms-5.5
- **Java SE 15 `MethodHandles.Lookup.defineHiddenClass` / `ensureInitialized`:** https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- **Modern Java SE `MethodHandles.Lookup`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- **OpenJDK JEP 371 — Hidden Classes (Java 15):** https://openjdk.org/jeps/371
- **Java SE 15 `ExceptionInInitializerError` and `NoClassDefFoundError`:** https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/ExceptionInInitializerError.html and https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/NoClassDefFoundError.html

These mechanisms are official Java/JVM specifications and **remain applicable in modern Java**. For code-generation systems, correct and stable results depend not only on valid class files, but also on **initialization timing, the dependency graph, and interactions across threads**.