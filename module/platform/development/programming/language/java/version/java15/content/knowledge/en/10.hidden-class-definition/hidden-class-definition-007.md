# The `initialize` Parameter and Initialization Timing of Hidden Classes (Java 15+)

## 1. Core Question: When Is a Hidden Class Initialized?

Since **Java 15**, `MethodHandles.Lookup.defineHiddenClass` allows creating a **hidden class** from `.class` bytecode. This approach suits libraries or runtimes needing to generate helper classes at runtime without requiring other classes to look them up by ordinary binary name.

Core method:

```java
MethodHandles.Lookup hiddenLookup =
        lookup.defineHiddenClass(
                classBytes,
                initialize,
                options
        );
```

Where:

- `classBytes`: a `byte[]` containing a valid class file whose class name is in the **same package** as `lookup`'s class.
- `initialize`: a `boolean` value controlling **whether to initialize the hidden class immediately during this method call**.
- `options`: `MethodHandles.Lookup.ClassOption...` options, such as `NESTMATE` or `STRONG`; they serve different purposes from `initialize`.
- The return value is a **new `MethodHandles.Lookup`**, whose lookup class is the newly created hidden class. Obtain the `Class<?>` object via `hiddenLookup.lookupClass()`.

**Two cases to master:**

- **`initialize=true`:** the JVM links and **initializes the hidden class before `defineHiddenClass` returns normally**. `static` field initializers and `static { ... }` blocks (if any) execute during this phase.
- **`initialize=false`:** the JVM still **defines and links the hidden class**, yet **does not proactively initialize the hidden class merely due to that `defineHiddenClass` call**. Initialization may occur **later**, when an operation actually requires the class to be initialized.

`false` does **not** mean "forbid initialization forever", "load bytecode without checking", or "never run `static`". It only defers the initialization step performed by `defineHiddenClass`.

This API was standardized in **Java 15** and continues to be supported in modern JDKs. Enabling preview mode is not required.

## 2. Distinguishing `define`, `link`, and `initialize`

These are three stages with distinct roles in the JVM:

| Stage | What happens | Does `static { ... }` run? |
| --- | --- | --- |
| **Definition** | The JVM creates a class identity from bytecode structure; for hidden classes, the JVM creates a distinct class identity not lookupable by normal binary name. | Not by itself a reason to run `<clinit>`. |
| **Linking** | The JVM verifies, prepares required structures, and may resolve symbolic references according to JVM rules. | Preparing `static` fields does not mean running `static` initializer expressions. |
| **Initialization** | The JVM executes the class initialization method `<clinit>` compiled from `static` blocks and `static` field initializers. | **Yes**, if the class has code to execute. |

**`defineHiddenClass` performs definition and linking of the hidden class for both values of `initialize`.** This parameter only decides whether to request the **initialization step** right within the call.

Example:

```java
class Demo {
    static int counter = createCounter();

    static {
        System.out.println("static block");
    }

    private static int createCounter() {
        System.out.println("static field initialization");
        return 42;
    }
}
```

The `createCounter()` code and `static block` belong to class initialization. In Java, `static` field initializers and `static` blocks run **in source declaration order** when class initialization happens. **Preparation** may assign default values to `static` fields, but does not mean `createCounter()` has executed.

If a class has no initialization code with observable effects, you might see no console difference between `true` and `false`. Therefore, examples verifying initialization timing should put clear messages inside `<clinit>`.

## 3. Runnable Example: Observing Three Ways of Initializing

The example uses **two Java files in the same directory and same default package**. `InitTarget.java` only supplies template class bytecode; the main program reads `InitTarget.class` via `Files.readAllBytes`, **without proactively instantiating or calling methods on the ordinary `InitTarget` class**.

### File 1: `InitTarget.java`

```java
class InitTarget {
    static int value = compute();

    private static int compute() {
        System.out.println("  <clinit> executes");
        return 42;
    }

    static int value() {
        return value;
    }
}
```

The `compute()` call is placed in a `static` initializer expression. When the JVM initializes **a hidden class instance** from this bytecode, the `<clinit> executes` message appears once if initialization succeeds.

### File 2: `HiddenInitializationDemo.java`

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.nio.file.Files;
import java.nio.file.Path;

public class HiddenInitializationDemo {
    public static void main(String[] args) throws Throwable {
        byte[] classBytes =
                Files.readAllBytes(Path.of("InitTarget.class"));
        MethodHandles.Lookup host = MethodHandles.lookup();

        System.out.println("=== initialize=false ===");
        MethodHandles.Lookup lazy =
                host.defineHiddenClass(classBytes, false);
        Class<?> lazyClass = lazy.lookupClass();
        System.out.println(
                "after define: hidden=" + lazyClass.isHidden()
        );

        MethodHandle getter = lazy.findStatic(
                lazyClass,
                "value",
                MethodType.methodType(int.class)
        );
        System.out.println("after findStatic");
        System.out.println(
                "first invoke=" + (int) getter.invokeExact()
        );
        System.out.println(
                "second invoke=" + (int) getter.invokeExact()
        );

        System.out.println("=== initialize=true ===");
        MethodHandles.Lookup eager =
                host.defineHiddenClass(classBytes, true);
        System.out.println(
                "after define: hidden=" +
                        eager.lookupClass().isHidden()
        );

        System.out.println("=== ensureInitialized ===");
        MethodHandles.Lookup explicit =
                host.defineHiddenClass(classBytes, false);
        System.out.println("after define(false)");

        explicit.ensureInitialized(explicit.lookupClass());
        System.out.println("after ensureInitialized");

        explicit.ensureInitialized(explicit.lookupClass());
        System.out.println("after second ensureInitialized");
    }
}
```

**How to run:** save the two files with exact names as above, open a terminal in the **directory containing the files**, compile and run:

```bash
javac --release 15 -encoding UTF-8 InitTarget.java HiddenInitializationDemo.java
java HiddenInitializationDemo
```

`--release 15` tells the compatible JDK compiler to generate code and check APIs against Java 15. You can use JDK 17+ to do this, or an appropriate JDK 15. Once a target JDK is chosen, ensure the runtime environment supports the generated class files.

**Output verified in practice on JDK 24 after compiling with `--release 15`:**

```text
=== initialize=false ===
after define: hidden=true
after findStatic
  <clinit> executes
first invoke=42
second invoke=42
=== initialize=true ===
  <clinit> executes
after define: hidden=true
=== ensureInitialized ===
after define(false)
  <clinit> executes
after ensureInitialized
after second ensureInitialized
```

This is the output of three **different hidden classes** created from the same bytecode array. Each `defineHiddenClass` call creates a **new hidden class identity**; therefore each hidden class has its own initialization state and can print the `<clinit>` message once.

### 3.1. Case `initialize=false`: Initialization on Use

In the first part:

1. `host.defineHiddenClass(classBytes, false)` defined and linked a hidden class, then returned `Lookup`; **it did not yet run `<clinit>` of that class**.
2. `lazy.lookupClass()` obtains the `Class<?>` representing the hidden class; `isHidden()` only queries class metadata without running class initialization code.
3. `lazy.findStatic(...)` finds and creates a `MethodHandle` pointing to the `static value()` method. **Creating the handle has not invoked the method**, so in this example `<clinit>` still has not run.
4. **The first `getter.invokeExact()` call** executes the `static` method. The JVM must initialize the class before running the method; consequently the console prints `<clinit> executes` **before** `first invoke=42`.
5. **The second `getter.invokeExact()` call** does not run `<clinit>` again, because the class has already initialized successfully.

Do not conclude that **every** reflective API call or every kind of `MethodHandle` skips initialization. Behavior depends on the API and final operation; this example specifically verifies `lookupClass`, `findStatic`, and **invoking** a handle to a `static` method.

### 3.2. Case `initialize=true`: Initialization Before Returning

In the second part:

```java
MethodHandles.Lookup eager =
        host.defineHiddenClass(classBytes, true);
```

The `<clinit> executes` message appears **before** `after define: hidden=true`. Reason: the JVM initialized this hidden class instance inside the `defineHiddenClass` call. By the time the method returns normally, the hidden class is already initialized.

In terms of performance and semantics, `initialize=true` can cause **work in `static` blocks to execute immediately**: loading configuration, building lookup tables, registering callbacks, or running any side effects written in the class initializer. `defineHiddenClass(..., true)` cannot be treated as merely "preparing metadata".

### 3.3. Case `false` + `ensureInitialized`: Proactively Initializing Later

The third case defines with `false` yet **proactively requests** initialization once ready:

```java
MethodHandles.Lookup explicit =
        host.defineHiddenClass(classBytes, false);

Class<?> hiddenType = explicit.lookupClass();

// Execute <clinit> if the class has not been initialized yet.
explicit.ensureInitialized(hiddenType);
```

`Lookup.ensureInitialized(Class<T>)` is a standard API since Java 15. It ensures the class is initialized when the method returns normally, **except for the special case where the current thread is already initializing that class under JVM rules**. It requires the class to be **accessible** from the `Lookup` being used. In the example, `explicit` is the `Lookup` returned for the hidden class itself, so it has appropriate access.

The first `ensureInitialized` executes `<clinit>`; the second does not run initialization again. This approach is useful when a framework wants to **pre-define** a hidden class, configure external data or call paths, and then **control when initialization happens** before putting the class into actual use.

## 4. Which Operations Can Trigger Initialization?

Hidden classes still obey JVM rules for class initialization timing. Operations that commonly require initializing **a specific class** include:

- **Creating an instance** of the class (`new` or invoking a corresponding constructor via a method handle/reflective API).
- **Invoking a `static` method declared by that class**, such as `getter.invokeExact()` in the example.
- **Assigning or reading a non-constant `static` field** declared by that class (depending on the operation and JVM rules).
- **Calling `Lookup.ensureInitialized(hiddenClass)`** from a `Lookup` with appropriate access privileges.
- Certain reflection or JVM operations with their own rules requiring initialization.

Operations that are **insufficient to conclude the class has initialized** include:

- Merely **reading bytecode** from a file with `Files.readAllBytes`.
- `defineHiddenClass(bytes, false)` returning normally.
- Merely holding the `Class<?>` object or calling `Class.isHidden()` to inspect metadata.
- Merely creating a `MethodHandle` via `findStatic` **in the tested example**, without calling `invoke`.

### 4.1. `static final` Compile-Time Constants Are a Notable Exception

Do not use a constant field like the one below as a signal of class initialization:

```java
class ConstantExample {
    static final int LIMIT = 10;

    static {
        System.out.println("class initialized");
    }
}
```

In ordinary Java code, **accessing a compile-time constant** such as `LIMIT` can be compiled inline as a direct value and **does not trigger class initialization**. `static final` does not automatically mean a compile-time constant: a field whose value is computed at runtime, such as `static final int VALUE = calculate()`, has different semantics.

Because hidden classes cannot be referenced by ordinary binary name from other classes, using a `MethodHandle` to a `static` method or `ensureInitialized` is a clearer way to verify initialization timing than inferring from constant field access.

### 4.2. Superclasses and Other Threads Also Affect Ordering

When a class is initialized, the JVM must handle initialization of its **superclass** according to class initialization rules. In practice, therefore, you may observe superclass initialization effects before the hidden class's `<clinit>` runs.

Initialization is also **synchronized per class** by the JVM: if two threads concurrently require initialization of the same hidden class identity, the JVM ensures initialization is coordinated under JVM rules; other threads may have to wait. Do not write custom locks to simulate one-time `static` initialization.

Distinguishing **one identity per class** is critical: calling `defineHiddenClass` three times from the same bytecode creates **three distinct classes**, so the JVM can initialize them independently. One-time successful initialization applies **per class identity**, not once for the entire bytecode array.

## 5. Understanding Hidden Class Fundamentals Before Controlling `initialize`

### 5.1. Why Does `Lookup` Matter?

`MethodHandles.lookup()` creates a `Lookup` bound to its calling class and corresponding access privileges. `defineHiddenClass` requires a `Lookup` with **full privilege access**, and the supplied class file must describe a class in the **same package** as the lookup class.

In the example, both `InitTarget` and `HiddenInitializationDemo` are in the **default package**, so the package requirement is met. In applications organized into packages, place the template class and the class calling `defineHiddenClass` in the same package accordingly.

`defineHiddenClass` returns a **new `Lookup` for the hidden class**. We use `lazy.lookupClass()` to obtain the `Class<?>` object and `lazy.findStatic(...)` to get a method handle with sufficient privileges to access defined members.

`initialize` does not determine `Lookup` access rights, nor does it turn the hidden class into a class searchable by ordinary name.

### 5.2. Hidden Classes Are Not Looked Up by Ordinary Binary Name

A hidden class has its **own identity**, allowing access via `Class<?>`, `Lookup`, method handles, or appropriate reflection. It **cannot be found via `Class.forName(hiddenClass.getName())`** like an ordinary class because the name reported by a hidden class is not a binary name loadable through that mechanism.

You can verify:

```java
System.out.println(
        lazy.lookupClass().isHidden()
); // true
```

**Do not confuse** the original name in `InitTarget`'s bytecode with the identity of the newly defined hidden class. The JVM creates a distinct hidden class identity even when `classBytes` stays the same. A normally class-loader-loaded `InitTarget` and a hidden class created from similar bytecode are **two different classes**.

### 5.3. `NESTMATE` and `STRONG` Do Not Replace the `initialize` Parameter

Two commonly mentioned hidden-class options:

- `MethodHandles.Lookup.ClassOption.NESTMATE`: establishes a **nestmate** relationship with the lookup class's nest per the API, affecting private member access permissions.
- `MethodHandles.Lookup.ClassOption.STRONG`: sets a **strong** retention relationship between the class and class loader, affecting whether the hidden class can be unloaded.

These are decisions about **access relationships and class lifecycle**, not directly about whether `<clinit>` runs immediately or later. You still choose `initialize=true` or `false` independently of them.

Syntax example:

```java
MethodHandles.Lookup hiddenLookup = host.defineHiddenClass(
        classBytes,
        false,
        MethodHandles.Lookup.ClassOption.NESTMATE
);
```

The snippet above is an **API illustration in a context that already has `host` and `classBytes`**, not a standalone program. In this case, `initialize=false` still means not proactively initializing the hidden class at the definition call.

## 6. Choosing `true` or `false` in Real Applications

| Requirement | Appropriate choice | Consequence |
| --- | --- | --- |
| Need the class ready with `static` values initialized as soon as definition returns | `initialize=true` | `<clinit>` runs inside `defineHiddenClass`; initialization errors may surface here. |
| Only need to define/get `Lookup` first, without running `static` code yet | `initialize=false` | `<clinit>` waits until an operation triggers initialization. |
| Want to define upfront, then pick a deliberate moment to initialize | `false`, then `lookup.ensureInitialized(hiddenClass)` | Clearly separates definition time from `<clinit>` execution time. |
| Define and immediately invoke a `static` method | Either can be valid | With `false`, the first invoke initializes; with `true`, the class was already initialized earlier. |
| `static` block has many side effects or expensive operations | Review design, pick appropriate timing | `initialize` only picks **when**, without eliminating those side effects. |

There is no single always-right value for every framework. Base the choice on the **class usage contract**: does the caller need the class ready immediately upon receiving `Lookup`, or does the runtime want control over when initialization code runs?

**Especially:** `initialize=false` does not help "skip" an error in `<clinit>`. It only makes the error likely to surface **later**, when the class is actually initialized. Thus, when using `false` to defer, have a controlled initialization/testing point so errors surface where they are easy to observe.

## 7. What If `<clinit>` Fails?

Class initialization is a JVM-managed process and can fail if `static` code throws an exception or another error occurs. Notable cases:

1. When `initialize=true`, errors from `<clinit>` can surface **immediately inside `defineHiddenClass`**.
2. When `initialize=false`, `defineHiddenClass` can return normally, and the error appears only on the **first `static` invoke** or `ensureInitialized`.
3. A non-`Error` exception thrown during initialization is normally wrapped by the JVM in `ExceptionInInitializerError`. Cases where the JVM throws an existing `Error` may propagate per specification.
4. A class that has entered an **erroneous initialization state** cannot be re-initialized normally just by calling `ensureInitialized` again; subsequent uses may receive `NoClassDefFoundError`.
5. If you create a **new hidden class** from the same byte array, that is a **new class identity** with an independent initialization lifecycle, though redefining should not be treated as a default recovery mechanism for business logic errors.

Distinguish **definition/linking errors** (e.g., invalid bytecode, unsupported class file version, missing full privilege, mismatched package name) from **initialization errors** (`static` code running and failing). `initialize=false` does **not** allow skipping the bytecode verification and linking that `defineHiddenClass` must perform.

If the goal is a safe dynamic code-loading system, do not arbitrarily run `<clinit>` code with uncontrolled effects. Only create hidden classes from trusted bytecode and control permissions, inputs, errors, and invocation timing.

## 8. Testing and Debugging Initialization Timing

To diagnose why a hidden class runs its `static` block earlier or later than expected:

1. **Place logs inside an actual `static` initializer** such as `static int value = compute()`; do not log only in a constructor because constructors belong to **instance** creation, distinct from **class** initialization.
2. **Place logs before and after `defineHiddenClass`.** If `true`, `<clinit>` logs appear before the post-call log. If `false`, the hidden class's log should not yet appear at this point.
3. **Place logs before and after `findStatic`, `invokeExact`, `ensureInitialized`.** Observe where `<clinit>` appears to separate handle creation from handle invocation.
4. **Check how many times the hidden class is created.** Each `defineHiddenClass` call can create a separate class; if initialization logs repeat multiple times, check whether multiple classes are being created from the same bytecode.
5. **Inspect errors and stack traces:** `ExceptionInInitializerError` or `NoClassDefFoundError` may indicate an earlier failure. Do not swallow exceptions and assume the class is ready.
6. **Use the right runtime configuration:** test with the actual JDK used in production and enable appropriate JVM logging/tracing flags when needed. Do not assume the feature is in preview merely because it involves hidden classes; the `defineHiddenClass` API has been standard since Java 15.

### Two Easy Mistakes to Make

**Mistake 1: "`initialize=false` only creates a `Class` object, so bytecode is not linked yet."** Wrong. `defineHiddenClass` defines and links the hidden class in both cases; `false` only refrains from requesting initialization.

**Mistake 2: "Getting a `MethodHandle` runs `static` right away."** Not true for `findStatic` in the example. `findStatic` creates the handle, whereas **invoking** the handle to a `static` method is what requires the JVM to initialize that class if not yet initialized.

## 9. Self-Check

**Question 1.** A hidden class is created with `defineHiddenClass(bytes, false)`. Does merely calling `lookupClass()` and `isHidden()` force `<clinit>` to run?

**Answer:** No. Those are operations retrieving/inspecting class metadata. `false` has not yet requested initialization; an operation that actually requires initialization will trigger it later.

**Question 2.** With the same bytecode, `defineHiddenClass(bytes, true)` is called three times. At most how many times does `<clinit>` run?

**Answer:** If all three classes initialize successfully and have `<clinit>` code, each call creates **a different hidden class**, so `<clinit>` runs **once per class**: three times. There is no "once across the entire byte array" rule.

**Question 3.** `initialize=false` followed by `findStatic(...)` without invoking. Can we conclude `static` has run?

**Answer:** No. Creating a handle is not equivalent to executing the method. In the tested example, `<clinit>` ran only before the first `getter.invokeExact()`.

**Question 4.** To pre-define and proactively initialize later without calling a business method, which standard API is used?

**Answer:** `Lookup.ensureInitialized(hiddenClass)` from a `Lookup` with appropriate privileges.

**Question 5.** If `initialize=false`, does buggy `static` code disappear?

**Answer:** No. The error is **deferred** until the JVM performs initialization. If initialization fails, the class can enter an erroneous state per JVM rules.

## Takeaways

- **`defineHiddenClass(bytes, true)`:** defines, links, **and initializes** the hidden class before returning normally.
- **`defineHiddenClass(bytes, false)`:** defines and links upfront; **does not proactively run `<clinit>` immediately**, letting later operations trigger it.
- **`findStatic` creates a handle; `invokeExact` on a handle to a `static` method triggers initialization** if the class is not yet initialized.
- **`ensureInitialized` enables proactive control of initialization timing** after definition.
- **One successful initialization per class identity**; creating multiple hidden classes from the same bytecode does not share `static` state.
- The `initialize` parameter only controls **initialization timing**; it does not alter `Lookup` privileges, linking mechanics, valid-bytecode conditions, or unloading policies.

### Official References Still Applicable

- [Oracle Java 25 – MethodHandles.Lookup, defineHiddenClass](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#defineHiddenClass(byte%5B%5D,boolean,java.lang.invoke.MethodHandles.Lookup.ClassOption...)): definition, linking, initialize, and hidden class identity.
- [Oracle Java 25 – Lookup.ensureInitialized](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#ensureInitialized(java.lang.Class)): controlled forced initialization.
- [Java Language Specification `12.4 – Initialization](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.4): triggers and procedure for class initialization.
- [Java Virtual Machine Specification `5.5 – Initialization](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html#jvms-5.5): JVM-level initialization rules.
- [OpenJDK JEP 371 – Hidden Classes](https://openjdk.org/jeps/371): purpose and design of hidden classes introduced in Java 15.