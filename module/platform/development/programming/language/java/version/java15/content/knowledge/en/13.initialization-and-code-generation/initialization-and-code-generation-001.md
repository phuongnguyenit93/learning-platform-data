# Lookup.ensureInitialized and On-Demand Class Initialization in Java 15+

## 1. Problem and Objectives

The Java Virtual Machine (JVM) distinguishes **loading**, **linking**, and **class initialization**. Having a `Class<?>` object does not mean that the `static { ... }` block and `static` field initializers of that class have already run.

Since **Java 15**, `java.lang.invoke.MethodHandles.Lookup` provides the method:

```java
Class<?> ensureInitialized(Class<?> targetClass) throws IllegalAccessException
```

This method ensures that the target class is initialized according to the JVM rules if it has not been initialized previously, provided that the class is **accessible** from the `Lookup` object. It is still present in modern JDKs; this is neither a legacy nor a preview API. In newer Javadocs, the signature may be presented with a generic type parameter `<T> Class<T>`, but the semantics and access requirements are the same.

You will learn how to:

- Distinguish loading, linking, initialization, and scenarios that do or do not trigger `<clinit>`.
- Call `lookup.ensureInitialized(type)` in a controlled manner when you **already have a `Class<?>`**.
- Recognize one-time initialization, same-thread reentrant initialization, synchronization across threads, and classes already in an erroneous state.
- Handle `IllegalAccessException`, `IllegalArgumentException`, `ExceptionInInitializerError`, and errors caused by a failed initialization state.
- Combine `Lookup.defineHiddenClass(bytes, false)` with `ensureInitialized(...)` to **defer hidden class initialization** until the right moment.
- Write standalone Java 15 verification programs with deterministic stdout and no external libraries.

Note: `ensureInitialized` causes **initialization to occur**; it is not an API for defining a new class, does not replace dependency injection, and must not be used to bypass access checks.

## 2. How Loading, Linking, and Initialization Differ

According to Java Language Specification §12:

| Phase | What happens | Does `static { ... }` run? |
| --- | --- | --- |
| **Loading** | The JVM locates/receives bytecode and creates the corresponding `Class` object | Not automatically merely due to loading |
| **Linking** | Bytecode verification (*verification*), static field preparation (*preparation*), and optional reference resolution (*resolution*) | Not automatically merely due to linking |
| **Initialization** | Executes static field initializers and static initializer blocks in the specified order | **Yes** |

Example:

```java
public final class ServiceConfig {
    static {
        System.out.println("ServiceConfig initialized");
    }

    static int port = 8080;
}
```

This is **an illustrative class definition**, without a `main` method. Compiling or merely obtaining `ServiceConfig.class` does not require the static block to run. However, using `ServiceConfig.port` (a field that is not a compile-time constant), instantiating an instance if a suitable constructor exists, invoking a static method declared by the class, or explicitly calling `ensureInitialized(ServiceConfig.class)` will require the JVM to initialize the class according to the corresponding rules.

Common point of confusion: **`Class<?>` is metadata/a type representation, not a “guaranteed initialized” state.** The JVM has no simple public API to ask “is it initialized yet?” while still guaranteeing no side effect on state. In practice, we observe static side effects in a test environment, or use `ensureInitialized` when a contract requires the class to be initialized before the next step.

## 3. Syntax and Contract of `Lookup.ensureInitialized`

Suppose you have `Class<?> target` and a `MethodHandles.Lookup` object with sufficient privileges:

```java
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup lookup = MethodHandles.lookup();
Class<?> initializedType = lookup.ensureInitialized(target);
```

The snippet above belongs inside a method that declares or handles `IllegalAccessException` and already has a `target` variable; it is not a standalone Java program.

The method has three points to read carefully:

1. **The target is a `Class` object:** pass an already obtained `Class<?>`; do not pass a string name and do not call `Class.forName(...)` again.
2. **`Lookup` access check:** the target class must be **accessible** to the lookup class and the `Lookup`'s access modes. Otherwise, `IllegalAccessException` is thrown; holding a `Class<?>` reference does not imply permission to initialize arbitrarily.
3. **Ensures initialization per JVMS §5.5:** if not yet initialized, the JVM performs initialization; if already completed, `<clinit>` is not executed again. The return value is **the same target `Class` object**.

Current Javadoc describes an important exception: the method returns when the class is **fully initialized** *or is currently being initialized by the current thread*. The second case is recursive initialization, which the JVM handles according to synchronization rules; therefore, a return in a reentrant situation should not be interpreted as proof that `<clinit>` has finished before the current stack unwinds.

### Invalid Arguments

`ensureInitialized` requires a **proper class/interface**, not a primitive, `void`, or array class:

```java
lookup.ensureInitialized(int.class);     // IllegalArgumentException
lookup.ensureInitialized(void.class);    // IllegalArgumentException
lookup.ensureInitialized(String[].class); // IllegalArgumentException
```

These are **calls intended to throw exceptions** when given a valid `Lookup lookup`. Array types do not have their own class initializer that this API needs to execute. For interfaces, the JVM also follows interface initialization rules and does not assume that all superinterfaces are initialized at the same time.

### Comparing Some Similar Operations

| Operation | Purpose | Actively initializes target? |
| --- | --- | --- |
| `ServiceConfig.class` | Obtains a class literal | Not merely because of this expression |
| `obj.getClass()` | Obtains the `Class` of an existing instance | Instantiation already required the relevant initialization conditions beforehand; `getClass()` is not an initialization API |
| `Class.forName(name, false, loader)` | Looks up a normal class by binary name without requesting initialization | **No** merely because of this call |
| `Class.forName(name)` | Looks up a normal class by name and requests initialization | **Yes**, if needed and the class is found |
| `lookup.accessClass(type)` | Verifies class access permission from `Lookup` | Not intended to ensure initialization |
| `lookup.ensureInitialized(type)` | Initializes a class/interface **for which a `Class` reference is already held** | **Yes**, if not yet initialized |
| `lookup.defineHiddenClass(bytes, false)` | Defines a hidden class, defers initialization | **Does not request immediate initialization** |
| `lookup.defineHiddenClass(bytes, true)` | Defines and initializes a hidden class | **Yes**, at the definition step |

The APIs above solve different goals. **`ensureInitialized` is especially useful when a class already comes from a code-generation/runtime mechanism, or from an API returning `Class<?>`, and the application wants to control when the static initializer runs.**

## 4. When Initialization Occurs: Typical Triggers

According to JLS §12.4.1, initialization occurs immediately before certain **active uses**, typically:

- Creating an instance of the class.
- Invoking a static method declared by that class.
- Assigning a value to a static field of the class.
- Reading a static field that is not a compile-time constant, following the rule of the class that actually declares the field.
- Certain reflection operations and API calls that explicitly trigger initialization.

Conversely, this snippet does not guarantee initialization:

```java
Class<?> type = ServiceConfig.class;
String typeName = type.getName();
```

A particularly easy source of confusion is **compile-time constants**:

```java
public final class Constants {
    public static final int PORT = 8080; // Compile-time constant.
    static {
        System.out.println("Constants initialized");
    }
}
```

If other code only reads `Constants.PORT` and the compiler has inlined the constant, that operation **does not necessarily initialize `Constants`**. However, `lookup.ensureInitialized(Constants.class)` explicitly requests initialization. Remember the difference between a static field initializer with a runtime expression and a `static final` primitive/String assigned a constant expression.

### Ordering and Relationship with Superclasses

When initializing a class, the JVM must handle uninitialized superclasses, and any superinterfaces required to be initialized (for example, interfaces with default methods) according to JVMS/JLS rules. Then the static initializers and field initializers of the class itself are executed in their textual order, within the rules of the language.

Therefore, `ensureInitialized(Child.class)` does not mean “run only the single static block of `Child`”. It may lead to initializing related types according to standard rules. When side effects in static initialization depend on external systems, you should clearly design ordering, failure handling, and avoid dependency cycles.

## 5. Complete Java 15 Program: On-Demand Initialization and Hidden Classes

This example tests **four groups of scenarios**:

1. Obtaining `Normal.class` without initializing it; then calling `ensureInitialized` runs the static block **once**.
2. Passing a primitive or using a lookup without permission: receiving specific exceptions.
3. Defining a **hidden class** with `initialize=false`; calling `ensureInitialized` on the lookup returned from `defineHiddenClass` is what triggers the static initializer.
4. Static initializer failure: the first attempt raises `ExceptionInInitializerError`, and a subsequent attempt on the same erroneous class raises `NoClassDefFoundError`.

Save the complete file as **`EnsureInitializedDemo.java`**:

```java
import java.io.InputStream;
import java.lang.invoke.MethodHandles;

public final class EnsureInitializedDemo {
    private static final class Normal {
        static {
            System.out.println("Normal.<clinit>");
        }

        static final int COMPUTED =
                40 + Integer.getInteger("example.delta", 2);
    }

    public static final class Template {
        static {
            System.out.println("Template.<clinit> (hidden copy)");
        }

        public static String message() {
            return "hello";
        }
    }

    private static final class Restricted {
        static {
            System.out.println("Restricted.<clinit>");
        }
    }

    public static final class Broken {
        static final int VALUE = fail();

        private static int fail() {
            throw new IllegalStateException("boom");
        }
    }

    public static void main(String[] args) throws Exception {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        Class<Normal> normalClass = Normal.class;
        System.out.println("got Normal.class");
        System.out.println("returned same class: "
                + (lookup.ensureInitialized(normalClass) == normalClass));
        System.out.println("normal computed: " + Normal.COMPUTED);
        lookup.ensureInitialized(normalClass);
        System.out.println("normal ensured again");

        try {
            lookup.ensureInitialized(int.class);
        } catch (IllegalArgumentException expected) {
            System.out.println("primitive: IllegalArgumentException");
        }

        try {
            MethodHandles.publicLookup().ensureInitialized(Restricted.class);
        } catch (IllegalAccessException expected) {
            System.out.println("inaccessible: IllegalAccessException");
        }

        byte[] bytes;
        try (InputStream in = EnsureInitializedDemo.class.getResourceAsStream(
                "EnsureInitializedDemo$Template.class")) {
            if (in == null) {
                throw new IllegalStateException("Template.class bytes missing");
            }
            bytes = in.readAllBytes();
        }

        MethodHandles.Lookup hiddenLookup =
                lookup.defineHiddenClass(bytes, false);
        Class<?> hiddenClass = hiddenLookup.lookupClass();

        System.out.println("hidden class defined: " + hiddenClass.isHidden());
        System.out.println("before hidden ensure");
        System.out.println("returned same hidden class: "
                + (hiddenLookup.ensureInitialized(hiddenClass) == hiddenClass));
        System.out.println("after hidden ensure");
        hiddenLookup.ensureInitialized(hiddenClass);
        System.out.println("hidden ensured again");

        try {
            lookup.ensureInitialized(Broken.class);
        } catch (ExceptionInInitializerError expected) {
            System.out.println("first failure: "
                    + expected.getCause().getClass().getSimpleName());
        }

        try {
            lookup.ensureInitialized(Broken.class);
        } catch (NoClassDefFoundError expected) {
            System.out.println("second failure: NoClassDefFoundError");
        }
    }
}
```

Use a JDK supporting the Java 15 target:

```bash
javac --release 15 EnsureInitializedDemo.java
java EnsureInitializedDemo
```

**Exact stdout when the `example.delta` system property is not set:**

```text
got Normal.class
Normal.<clinit>
returned same class: true
normal computed: 42
normal ensured again
primitive: IllegalArgumentException
inaccessible: IllegalAccessException
hidden class defined: true
before hidden ensure
Template.<clinit> (hidden copy)
returned same hidden class: true
after hidden ensure
hidden ensured again
first failure: IllegalStateException
second failure: NoClassDefFoundError
```

The output above has been verified by **compiling with `javac --release 15` and running on a modern JDK**. Neither JUnit nor a database is required. If you run with `-Dexample.delta=5`, the `normal computed` value will be `45` instead of `42`; that is intentional to show that the value is computed at runtime, not as a constant expression.

### 5.1. Why Does `Normal.class` Not Print the Initializer?

The line:

```java
Class<Normal> normalClass = Normal.class;
```

only obtains the `Class` object. The first line in the console is `got Normal.class`. When execution reaches:

```java
lookup.ensureInitialized(normalClass)
```

the JVM runs `Normal.<clinit>`, printing `Normal.<clinit>`. Then the comparison `== normalClass` returns `true`, and reading `Normal.COMPUTED` yields `42` with the default system property.

The subsequent call to `ensureInitialized(normalClass)` **does not run the static block again**, so between `normal computed: 42` and `normal ensured again` there is no further `Normal.<clinit>` line.

### 5.2. Why Can `publicLookup()` Not Initialize `Restricted`?

`Restricted` is a private nested class. `MethodHandles.publicLookup()` lacks the necessary privileges to access this private class, so:

```java
MethodHandles.publicLookup().ensureInitialized(Restricted.class);
```

throws `IllegalAccessException`. You will not see `Restricted.<clinit>` in the output because that request is rejected. Holding a `Class` reference **does not automatically turn a public lookup into a privileged lookup**.

The complete runnable example catches the errors for demonstration. In a real project, you must inspect where the `Lookup` was created, what access modes it carries, whether the target's module/package is accessible, and where that lookup is permitted to be used.

### 5.3. Hidden Class: Define First, Initialize Later

When the program executes:

```java
MethodHandles.Lookup hiddenLookup = lookup.defineHiddenClass(bytes, false);
Class<?> hiddenClass = hiddenLookup.lookupClass();
```

it **defines** the hidden class without requesting the static initializer to run immediately, because `initialize=false`. The lines `hidden class defined: true` and `before hidden ensure` are printed **before** `Template.<clinit> (hidden copy)`.

Only when running:

```java
hiddenLookup.ensureInitialized(hiddenClass);
```

does the JVM run the static initializer of the hidden class. Afterward, calling it again does not repeat the static initializer.

**Notable detail:** The bytecode is read from the compiled `EnsureInitializedDemo$Template.class` file, yet the defined hidden class is **a distinct runtime type**, not the ordinary `EnsureInitializedDemo.Template.class` itself. Reading the classfile resource does not initialize the ordinary class, and the static initializer printed in this example belongs to the **hidden copy**. If you only look at the printed string name, it is easy to confuse the two classes; use `Class.isHidden()` or compare `Class` identity when debugging.

This pattern fits code-generation tools that need to construct bytecode/classes first, then defer initialization until all required data and environment state are ready.

## 6. Access Rights and Exceptions: Understanding Each Case

| Scenario | Exception / behavior | How to handle |
| --- | --- | --- |
| `targetClass` is a primitive, `void`, or array | `IllegalArgumentException` | Check the kind before calling; do not apply this API to those types |
| Target is not accessible from `Lookup` | `IllegalAccessException` | Create/use a `Lookup` with valid origin and privileges; do not bypass modules |
| Static initializer throws a runtime exception (such as `IllegalStateException` in the demo) | On first initialization, it may be wrapped by the JVM in `ExceptionInInitializerError` | Inspect `getCause()` and fix the root cause; do not assume retrying will recover |
| Class is already in an erroneous state after failed initialization | Subsequent requests typically encounter `NoClassDefFoundError` | Do not treat it as a missing class file; fix the cause and manage class loader lifecycle |
| JVM encounters a linkage/verification problem | `LinkageError` and related JVM errors may occur | Check classfile, version, dependencies, class loader, and package |
| Class is already initialized | `<clinit>` does not run again | Do not use `ensureInitialized` as a “reload config” mechanism |
| Class is currently being initialized by the current thread | The JVM permits the recursive case according to initialization rules | Avoid assuming that all static state has finished being set up |

### Distinguishing `ExceptionInInitializerError` from `NoClassDefFoundError`

In the demo:

```java
private static int fail() {
    throw new IllegalStateException("boom");
}
```

The first `lookup.ensureInitialized(Broken.class)` causes the JVM to run static initialization, and `fail()` throws `IllegalStateException`. The JVM wraps this non-`Error` exception inside `ExceptionInInitializerError`. The demo catches the error and prints the **cause type** `IllegalStateException`.

After that failure, `Broken` is marked **erroneous** in the current class loader. The next call on the same `Class<?>` fails with `NoClassDefFoundError` (typically indicating the class could not be initialized), even though the bytecode has not disappeared. **Do not catch this error and retry `ensureInitialized` in a loop**: this is not an operation that can re-run `<clinit>` on an erroneous class at will.

If a static initializer throws an `Error` directly, the JLS specifies different propagation rules than for non-`Error` exceptions. Do not promise that every initialization failure is wrapped in `ExceptionInInitializerError`; observe the specific JVM cause.

### Should You Catch `Throwable` to Recover from Every Error?

Usually **no**. `LinkageError`, `ExceptionInInitializerError`, and `NoClassDefFoundError` reflect serious deployment or initialization failures. Catching them merely to proceed as if nothing happened can leave the system operating on half-initialized state. In the demo, specific error types are caught for illustration; a real application should define how startup fails, roll back related resources, and inspect logs.

## 7. One-Time Initialization, Thread Synchronization, and Recursion

According to **JVMS §5.5** and **JLS §12.4.2**, initialization has per-class/interface synchronization:

1. If uninitialized, an eligible thread performs the initialization procedure.
2. If **another thread** is initializing that class, callers may have to wait until that procedure completes or fails.
3. If **the current thread itself** is initializing that class and recursively requests initialization again, the JVM resolves this under reentrant rules without infinitely re-running the static initializer.
4. If the class is already initialized, subsequent requests do not re-run the static block.
5. If the class has been marked erroneous due to a prior failed initialization, later requests do not revive it automatically.

An important point for the API: current Javadoc states that `ensureInitialized` returns when **fully initialized or currently being initialized by the current thread**. Therefore, if you call it along an execution path originating **directly inside `<clinit>`**, bear in mind that static state may still be in the middle of setup.

Avoid writing static initializers that call back and forth across multiple classes, or holding locks while waiting on operations that can trigger initialization of other classes; you can cause dependency cycles, deadlocks, or observe incomplete state. In multithreaded systems, prefer explicit initialization at a well-defined startup point, keep static initialization small, and avoid unexpected side effects.

**Do not confuse “once” with “once across the entire application”:** the same binary class name can be defined by different class loaders, creating separate `Class` objects and separate initialization states. Hidden classes defined multiple times from the same bytecode are also distinct classes with independent lifecycles. The once-only mechanism is **per runtime class**, not per source name string.

## 8. Comparison with `Class.forName` and Reflection

### 8.1. When You Already Have `Class<?>`, You Do Not Need to Look It Up by Name Again

For an ordinary class, code might use:

```java
Class<?> type = Class.forName(
        "com.example.Plugin", false, loader);
// false: do not request initialization immediately at the Class.forName call.
lookup.ensureInitialized(type);
```

This is an illustrative snippet assuming you already have `ClassLoader loader`, a sufficiently privileged `MethodHandles.Lookup lookup`, and an existing `com.example.Plugin` class. This approach can be useful when separating class **discovery** from **triggering** the initializer.

However, if you **already have** a `Class<?>` returned by a framework, there is no need to convert it to a name and call `Class.forName`. Looking it up again by name can pick the wrong class loader, cause `ClassNotFoundException`, or lose class identity. For hidden classes, looking up by name does not work at all because a hidden class has no discoverable binary name.

### 8.2. Reflection Can Also Trigger Initialization

Certain reflection operations such as creating an instance via a constructor or invoking a static member may require class initialization before execution. Therefore, you should not assume that using Reflection always lets you inspect a class before/during initialization without causing side effects.

If your real goal is to ensure `<clinit>` completes **before** invoking those members, `lookup.ensureInitialized(target)` expresses that intent clearly. Conversely, if you only want to read metadata such as the class name or method list, actively triggering initialization may be unnecessary and cause unwanted side effects.

### 8.3. Difference from `Lookup#defineHiddenClass` on the `initialize` Flag

`defineHiddenClass(bytes, true)` means initializing immediately during the hidden class definition procedure. With `false`, you can do:

```java
MethodHandles.Lookup classLookup =
        trustedLookup.defineHiddenClass(bytes, false);
Class<?> generated = classLookup.lookupClass();

// Continue preparing registry, metadata, and appropriate dependencies.

classLookup.ensureInitialized(generated);
```

This illustrative code is inside a method that already has a sufficiently privileged `Lookup trustedLookup` and a valid `byte[] bytes`; **it is not a standalone Java program**. For deferred initialization to have practical value, avoid triggering the class via another active use before the `ensureInitialized` call.

**Distinguish the concepts:** `defineHiddenClass` creates a new runtime class; `ensureInitialized` only requests initialization of an **already existing** class. Being able to create a hidden class does not mean every other lookup can call `ensureInitialized` on it: `Lookup` access checks still apply.

## 9. When Should You Use It Proactively?

`ensureInitialized` is most useful when you already hold a specific `Class<?>` and need an **intentional initialization point**:

| Scenario | Approach |
| --- | --- |
| A framework received `Class<?> pluginType` via scanning/registry | Call `ensureInitialized` only if the plugin contract truly requires the static initializer before subsequent use |
| A runtime generates a hidden class from bytecode and needs to register configuration before `<clinit>` runs | Create with `defineHiddenClass(bytes, false)`, prepare state, then use a valid lookup to ensure initialization |
| Inspecting a class by name/metadata without wanting side effects yet | Do not call `ensureInitialized` yet; reading metadata does not require active initialization |
| Wanting to reset static state on every request | **Do not use** `ensureInitialized`; this API does not re-run initializers |
| Wanting to open access to a private class or closed module | **Do not use it to bypass checks**; design proper lookup privileges and module access |
| Wanting to create a new class from bytecode | Use the appropriate class-definition API, not `ensureInitialized` |
| Wanting to catch initialization errors early at startup instead of mid-request | You can proactively request initialization during startup and handle startup failure appropriately |

When you need a plugin lifecycle, constructor injection, transactions, or retryable resource initialization, **do not overuse static initializers**. Usually an explicit initialization method at the service layer provides better control. `ensureInitialized` is a tool for executing the JVM's initialization rules, not a framework for orchestrating the entire application lifecycle.

## 10. Common Misconceptions

1. **“Having `Class<?>` means the class has already run its static initializer.”** False: class literals and several ways of obtaining class metadata do not trigger initialization.
2. **“`ensureInitialized` will re-run `static { ... }` on every call.”** False: for a class that has already initialized successfully, there is no re-execution.
3. **“Any `Lookup` can initialize any class.”** False: the target must be accessible from the `Lookup`; `publicLookup` has no access to the private class in the demo.
4. **“You can use it to initialize `int.class` or `String[].class`.”** False: primitives, `void`, and arrays are rejected with `IllegalArgumentException`.
5. **“`ensureInitialized` always returns after every static field is set in all cases.”** Missing a condition: Javadoc allows returning when the current thread is the thread currently initializing the class (reentrant).
6. **“If static initialization fails, calling it again will retry.”** False: the JVM marks the class erroneous; subsequent attempts typically see `NoClassDefFoundError`.
7. **“`NoClassDefFoundError` definitely means a `.class` file is missing.”** False: it can also occur because the class failed initialization previously.
8. **“A hidden class has no `Class` object, so `ensureInitialized` cannot be called on it.”** False: `defineHiddenClass` returns a `Lookup` and `lookupClass()` provides the concrete `Class` object.
9. **“`initialize=false` prevents a hidden class from ever initializing.”** False: it only does not request initialization **at definition time**; `ensureInitialized` or an appropriate active use can still trigger it.
10. **“`Class.forName(hidden.getName())` retrieves the hidden class again.”** False: a hidden class cannot be discovered by binary name like an ordinary class.
11. **“Class initialization is a way to run a repeatable task.”** False: JVM initialization is once per successfully initialized runtime class, not a task scheduler.
12. **“Initialization is the same as loading/linking.”** False: initialization has its own meaning and can happen later after the `Class` object already exists.

## 11. Self-Check Exercises (with Answers)

**Question 1.** After `Class<?> c = SomeType.class;`, can you assert that the static block has already run?

**Answer:** **Not yet**. Merely obtaining a class literal does not force initialization. If the class had an active use earlier, it may already be initialized for another reason; the class literal statement itself is not proof of timing.

**Question 2.** You call `lookup.ensureInitialized(c)` twice on the same class and the class initializes successfully. How many times does the static initializer run?

**Answer:** It runs **at most once for that runtime class**. The second call does not re-initialize it.

**Question 3.** Can you call `lookup.ensureInitialized(String[].class)`?

**Answer:** No, it throws **`IllegalArgumentException`** because an array class is not a valid target for the API.

**Question 4.** Why can `MethodHandles.publicLookup().ensureInitialized(PrivateNested.class)` throw `IllegalAccessException`?

**Answer:** Having a `Class` object does not mean the lookup being used has permission. `publicLookup()` lacks access rights to that private class; the method enforces access checks.

**Question 5.** Does `defineHiddenClass(bytes, false)` make `<clinit>` run immediately? What should you call if you want to initialize it when ready?

**Answer:** It does not request immediate execution. Use an appropriate `Lookup` and the hidden class's `Class<?>`, then call **`lookup.ensureInitialized(hiddenClass)`** to proactively request initialization.

**Question 6.** If a static initializer throws `IllegalStateException`, what errors may be reported on the first initialization attempt and on a subsequent request on the same class?

**Answer:** On the first attempt, **`ExceptionInInitializerError`** wrapping the non-`Error` cause; the class becomes erroneous, and subsequent attempts typically throw **`NoClassDefFoundError`**. Do not retry in an infinite loop.

**Question 7.** What is the benefit of calling `Class.forName(name, false, loader)` and then `ensureInitialized(type)`?

**Answer:** It separates looking up an ordinary class **without requesting initialization** from the point where you proactively trigger initialization later. However, you must have a privileged `Lookup`, and hidden classes cannot be looked up again by name.

**Question 8.** Why can the API return while the target is still being initialized?

**Answer:** Javadoc permits the case where the **current thread** is in the process of initializing that very class; the JVM handles recursion according to initialization rules without re-running `<clinit>`.

**Pass criteria:** you can explain loading/linking/initialization, choose the right time to call `ensureInitialized`, predict the stdout of the demonstration program, distinguish access errors from initialization errors, and intentionally defer hidden class initialization when needed.

## 12. Authoritative Sources Still Applicable to Modern Java

- [Java SE 15 – `MethodHandles.Lookup` Javadoc](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `ensureInitialized` (**Since 15**), `defineHiddenClass`, `accessClass`, and lookup privileges.
- [Java SE 25 – `MethodHandles.Lookup` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): modern contract of `ensureInitialized`, including the current-thread initialization case.
- [JLS §12.4 – Initialization of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.4): operations that cause initialization and synchronization procedures.
- [JVMS §5.5 – Initialization](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html#jvms-5.5): rules for checking initialized/being-initialized/erroneous states.
- [Java SE 25 – `Class.forName` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): overloads that do or do not request initialization.
- [OpenJDK JEP 371 – Hidden Classes](https://openjdk.org/jeps/371): characteristics of hidden classes and the ability to control initialization at definition time.

**Key takeaway:** `MethodHandles.Lookup.ensureInitialized(targetClass)` is an explicit, **access-checked** way to ask the JVM to initialize a class/interface **for which you already have a `Class<?>` object**. For hidden classes, `defineHiddenClass(bytes, false)` creates the class first; `ensureInitialized(hiddenClass)` lets you request initialization later, when the system actually needs it.