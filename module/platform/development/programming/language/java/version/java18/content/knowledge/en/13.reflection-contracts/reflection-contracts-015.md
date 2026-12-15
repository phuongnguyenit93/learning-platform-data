# getDeclaredConstructor() and Constructor.newInstance(): Signatures, Arguments, and Wrapped Exceptions

## 1. Problem and objectives

In the **JAVA_VERSION_JAVA18** module, we verify contracts of Java APIs that remain valid on modern JDKs. Alongside default UTF-8, the simple web server, Javadoc snippets, and name-resolution APIs, the **Reflection Contracts** chapter focuses on finding and invoking Java members via reflection. Two operations to distinguish in this lesson are:

1. `Class.getDeclaredConstructor(Class<?>... parameterTypes)`: **finds a constructor by declared signature** and returns a `Constructor<T>` object.
2. `Constructor<T>.newInstance(Object... initargs)`: **actually instantiates an object** using the located constructor, with argument values at call time.

A reflection snippet can fail because **the exact signature is not found**, **permission to invoke is lacking**, **arguments are invalid**, or **code inside the constructor itself throws an exception**. Those cases produce different exception types; distinguishing them properly aids error diagnosis and makes reflection-using libraries safer.

After this lesson, you will know how to:

- Write a `Class<?>` list matching declared parameter types exactly, including primitives, arrays, and varargs constructors.
- Distinguish signature checking at `getDeclaredConstructor` from argument value conversion at `newInstance`.
- Determine why `NoSuchMethodException`, `IllegalArgumentException`, `IllegalAccessException`, `InvocationTargetException`, and `ExceptionInInitializerError` carry different meanings.
- Extract the **root cause** via `InvocationTargetException.getCause()`, even when the constructor itself throws `IllegalArgumentException`.
- Identify access limits imposed by `private` declarations and the Java module system (JPMS) on modern JDKs.
- Write runnable verification checks on JDK 18 and later using only supported APIs.

## 2. Two-stage model: lookup first, then invoke

```text
Class to instantiate: Report.class
        |
        | getDeclaredConstructor(String.class, int.class)
        v
Constructor<Report>  (represents one exact declaration)
        |
        | newInstance("job-7", 3)
        v
Report instance, or exception from reflection layer / constructor code
```

| Stage | Input | Key rule | Typical error type |
| --- | --- | --- | --- |
| Lookup constructor | `Class<?>` objects representing parameter types | Matches **exact declared signature**, by parameter count and order | `NoSuchMethodException` |
| Check accessibility | Found constructor, caller context | Finding does not mean permission to call; `private` and JPMS still apply | `IllegalAccessException` when invoking |
| Invoke constructor | Runtime `Object...` values | Checks count, types, and allowed conversions; can unbox and widen primitive integers | Direct `IllegalArgumentException` |
| Run constructor body | Valid arguments and permitted access | Exceptions **thrown by constructor body** are reflected via a wrapper exception | `InvocationTargetException` |

**You cannot pass values like `"abc"` or `42` to look up a signature.** `getDeclaredConstructor` accepts parameter types via `String.class`, `int.class`, etc. Conversely, `newInstance` accepts the actual values.

### 2.1. Signature must match exactly

Given class:

```java
public class Ticket {
    public Ticket(String code, int attempts) {}
    public Ticket(String code, Integer attempts, boolean enabled) {}
    private Ticket() {}
}
```

Valid queries:

```java
Constructor<Ticket> a =
        Ticket.class.getDeclaredConstructor(String.class, int.class);
Constructor<Ticket> b =
        Ticket.class.getDeclaredConstructor(
                String.class, Integer.class, boolean.class);
Constructor<Ticket> c =
        Ticket.class.getDeclaredConstructor();
```

The queries below **will not find** a matching constructor:

```java
// Wrong type: Integer.class differs from int.class during lookup.
Ticket.class.getDeclaredConstructor(String.class, Integer.class);

// Wrong order: (int, String) is not (String, int).
Ticket.class.getDeclaredConstructor(int.class, String.class);

// Wrong count: declared has (String, int), not (String).
Ticket.class.getDeclaredConstructor(String.class);
```

Every line in the last block can throw `NoSuchMethodException`. The distinction between `int.class` and `Integer.class` is especially important: **autoboxing is not applied during signature lookup**. Constructor `throws` clauses do not participate in signature matching either.

Zero-argument `getDeclaredConstructor()` looks for a **no-argument** constructor. If a class declares only parameterized constructors, Java does not synthesize an extra default no-arg constructor for reflection to find.

### 2.2. "Declared" does not mean "permitted to invoke"

`getDeclaredConstructor` searches constructors **declared in the target class itself**, including `public`, `protected`, package-private, and `private`. Constructors are not inherited from superclasses.

Being able to **see metadata** and having permission to **execute** are two different things. A `private` constructor can be found yet `newInstance` still throws `IllegalAccessException` if the calling context lacks access permission. This must be verified separately, especially across modules.

When only public constructors are needed, `Class.getConstructor(...)` finds `public` constructors. When metadata of all declared constructors is needed, `getDeclaredConstructors()` returns a list for inspection; do not rely on element order as a sorting contract.

### 2.3. Inspecting actual `Constructor` signature

```java
Constructor<Ticket> constructor =
        Ticket.class.getDeclaredConstructor(String.class, int.class);

System.out.println(constructor.getDeclaringClass());
System.out.println(constructor.getParameterCount());
System.out.println(Arrays.toString(constructor.getParameterTypes()));
System.out.println(Arrays.toString(constructor.getExceptionTypes()));
System.out.println(constructor.isVarArgs());
```

`getParameterTypes()` gives parameter types in JVM representation. `getExceptionTypes()` reports exceptions **declared** in `throws`, which does not mean runtime can throw only those exceptions. When a parameter is generic like `List<String>`, the lookup type is `List.class` due to type erasure; use `getGenericParameterTypes()` when generic metadata needs separate inspection.

## 3. Argument rules when calling `newInstance`

The method's signature is:

```java
public T newInstance(Object... initargs)
        throws InstantiationException,
               IllegalAccessException,
               IllegalArgumentException,
               InvocationTargetException
```

`Object...` is the varargs mechanism **of the reflection method itself**, not evidence that the target constructor accepts an arbitrary number of parameters. Before executing the constructor body, reflection checks the argument list and allowed conversions.

### 3.1. Invocation stage can unbox and widen

Example constructor declared `Ticket(String, int)`:

```java
Constructor<Ticket> ctor =
        Ticket.class.getDeclaredConstructor(String.class, int.class);

// Java boxes literal 3 to Integer when passing through Object...
// Reflection can unbox Integer to int to call Ticket(String, int).
Ticket ok = ctor.newInstance("T-17", 3);

// Wrong: String "3" is not converted to int by reflection.
ctor.newInstance("T-17", "3"); // direct IllegalArgumentException
```

When an argument holds a boxed primitive value, reflection can **unbox** it and apply **widening primitive conversion** if compatible. However, it does not automatically parse numeric strings and does not support arbitrary narrowing conversions. `null` cannot be passed to a primitive parameter like `int`.

Common pitfall: at the lookup step, `getDeclaredConstructor(String.class, Integer.class)` still **does not match** constructor `Ticket(String, int)`, even though at the invocation step an `Integer` object can be passed to the `int` parameter.

### 3.2. Varargs constructors are reflected as array parameters

Given:

```java
public class Labels {
    public Labels(String... values) {}
}
```

The actual constructor signature is **one `String[]` parameter**:

```java
Constructor<Labels> ctor =
        Labels.class.getDeclaredConstructor(String[].class);

// Pass one String[] as one reflection argument:
Labels labels = ctor.newInstance((Object) new String[] {"red", "blue"});

// Do not expect reflection to pack two Strings
// into a String[] to match the constructor:
ctor.newInstance("red", "blue"); // IllegalArgumentException
```

The `(Object)` cast is crucial: it tells Java to pass the entire `String[]` array as **one element** of `Object...`. Without the cast, the compiler can interpret the input array as the varargs array for `Constructor.newInstance` itself, yielding an unexpected reflection argument list.

In reflection, `isVarArgs()` tells whether the constructor was declared varargs; yet you still must explicitly pass an array object matching the `getParameterTypes()` signature.

### 3.3. Non-static member classes have an implicit parameter

A non-`static` inner class carries a link to its outer class instance; its bytecode-level constructor can have an extra parameter for the enclosing instance:

```java
public class Container {
    public class Entry {
        public Entry(String id) {}
    }
}
```

When looking up via reflection:

```java
Constructor<Container.Entry> ctor =
        Container.Entry.class.getDeclaredConstructor(
                Container.class, String.class);

Container.Entry entry = ctor.newInstance(new Container(), "E-1");
```

In this example, passing `"E-1"` alone will be short an argument. To avoid guessing compiler-generated parameters, inspect `getParameterTypes()` and `getParameters()` on the actual running class.

## 4. Exceptions to classify accurately

| Operation | Exception or error | Meaning to record |
| --- | --- | --- |
| `getDeclaredConstructor(...)` | `NoSuchMethodException` | No declared constructor found with the **exact** requested parameter type list |
| `newInstance(...)` | Direct `IllegalArgumentException` | Wrong argument count or types, invalid conversion; instantiating enums via reflection is also rejected |
| `newInstance(...)` | `IllegalAccessException` | No permission to execute the constructor in the calling context |
| `newInstance(...)` | `InstantiationException` | Cannot instantiate because declaring class cannot be instantiated this way, e.g., abstract class |
| `newInstance(...)` | `InvocationTargetException` | **Invoked constructor code** threw a `Throwable`; original exception object is in `getCause()` |
| Class initialization triggered by `newInstance(...)` | `ExceptionInInitializerError` | Static class initialization failed; separate from exceptions intentionally thrown by constructor body |
| Attempting deep access | `InaccessibleObjectException` may occur with `setAccessible(true)` | Module does not permit the requested access-opening operation |

This table lists characteristic branches to handle, not every `RuntimeException` or `Error` that can occur in a Java program.

### 4.1. `InvocationTargetException`: wrapper and root cause

Suppose we have:

```java
public Order(String id) {
    if (id.isBlank()) {
        throw new IllegalArgumentException("id must not be blank");
    }
}
```

If you call `newInstance("")` with the **exact signature**, the `IllegalArgumentException` thrown by the **constructor body** is wrapped inside `InvocationTargetException`. By contrast, calling with the wrong argument count such as `newInstance("A", 2)` throws `IllegalArgumentException` **directly from reflection** before the constructor runs.

Handling:

```java
try {
    constructor.newInstance("");
} catch (InvocationTargetException wrapped) {
    Throwable original = wrapped.getCause();
    // Diagnose by type and message of original.
}
```

`getCause()` gives the cause thrown by the constructor, which can be a checked exception, an unchecked exception, or an `Error`. When designing applications, never swallow the cause or print only `InvocationTargetException`'s own message; preserve cause/stack trace to locate the actual throw site.

### 4.2. Constructor exceptions differ from static class initialization failures

If a first-time call triggers initialization of a class and its static initialization block fails, the JVM can throw `ExceptionInInitializerError` before the constructor body actually runs. Do not misreport this as "constructor received wrong arguments."

Once a class has failed initialization, subsequent uses can also hit `NoClassDefFoundError` related to the erroneous initialization state. Therefore, when analyzing logs, preserve the timestamp and stack trace of the **first error**.

## 5. Complete Java example: verifying both stages

The program below runs on JDK 18 or later. It demonstrates:

- Finding the exact `(String, int)` constructor and instantiating successfully.
- Error **looking up wrong signature** with `Integer.class`.
- Error **calling with wrong-typed value** (string `"three"`) before entering constructor body.
- Constructor throwing checked `IOException` or unchecked `IllegalArgumentException`; **both** are wrapped in `InvocationTargetException` when called via reflection.

Save as `ConstructorContractsDemo.java`:

```java
import java.io.IOException;
import java.lang.reflect.Constructor;
import java.lang.reflect.InvocationTargetException;
import java.util.Arrays;

public class ConstructorContractsDemo {
    public static final class Report {
        private final String id;
        private final int retries;

        public Report(String id, int retries) throws IOException {
            if (id == null || id.isBlank()) {
                throw new IOException("id is required");
            }
            if (retries < 0) {
                throw new IllegalArgumentException("retries must be >= 0");
            }
            this.id = id;
            this.retries = retries;
        }

        @Override
        public String toString() {
            return "Report[id=" + id + ", retries=" + retries + "]";
        }
    }

    private static void expectConstructorFailure(
            Constructor<Report> ctor,
            String id,
            int retries,
            Class<? extends Throwable> causeType)
            throws ReflectiveOperationException {
        try {
            ctor.newInstance(id, retries);
            throw new AssertionError("Expected constructor to throw");
        } catch (InvocationTargetException wrapped) {
            Throwable original = wrapped.getCause();
            if (!causeType.isInstance(original)) {
                throw new AssertionError("Unexpected cause", original);
            }
            System.out.println("Constructor threw: "
                    + original.getClass().getSimpleName()
                    + " - " + original.getMessage());
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        Constructor<Report> ctor =
                Report.class.getDeclaredConstructor(
                        String.class, int.class);

        System.out.println("Parameters: "
                + Arrays.toString(ctor.getParameterTypes()));
        System.out.println("Declared throws: "
                + Arrays.toString(ctor.getExceptionTypes()));

        // int 3 is boxed when passed through Object..., then
        // unboxed by reflection to match int in the constructor.
        Report good = ctor.newInstance("job-7", 3);
        System.out.println("Created: " + good);

        try {
            Report.class.getDeclaredConstructor(
                    String.class, Integer.class);
            throw new AssertionError("Expected NoSuchMethodException");
        } catch (NoSuchMethodException expected) {
            System.out.println("Lookup: NoSuchMethodException");
        }

        try {
            ctor.newInstance("job-7", "three");
            throw new AssertionError("Expected argument mismatch");
        } catch (IllegalArgumentException expected) {
            System.out.println("Call: IllegalArgumentException (direct)");
        }

        // Checked exception thrown by constructor body.
        expectConstructorFailure(ctor, "", 3, IOException.class);

        // Unchecked exception thrown by constructor body.
        // Still wrapped, DIFFERENT from direct IllegalArgumentException above.
        expectConstructorFailure(
                ctor, "job-7", -1, IllegalArgumentException.class);
    }
}
```

Run:

```bash
javac ConstructorContractsDemo.java
java ConstructorContractsDemo
```

Typical output (class names shortened in metadata lines):

```text
Parameters: [class java.lang.String, int]
Declared throws: [class java.io.IOException]
Created: Report[id=job-7, retries=3]
Lookup: NoSuchMethodException
Call: IllegalArgumentException (direct)
Constructor threw: IOException - id is required
Constructor threw: IllegalArgumentException - retries must be >= 0
```

This is the output of the example itself using local classes and a public constructor as written; it does not depend on servers, DNS, or third-party libraries. Changing parameter types or access permissions alters the error types and handling path.

### Breaking down evidence from each test

| Test | Log evidence | Valid conclusion |
| --- | --- | --- |
| `getDeclaredConstructor(String.class, int.class)` | Receives `Constructor<Report>` and prints `[String, int]` | Found the exact declared signature |
| `newInstance("job-7", 3)` | New `Report` created | Argument converted validly; constructor succeeded |
| `getDeclaredConstructor(String.class, Integer.class)` | `NoSuchMethodException` | No constructor with matching declared type pair |
| `newInstance("job-7", "three")` | Direct `IllegalArgumentException` | Argument mismatch at reflection invocation layer |
| `newInstance("", 3)` | `InvocationTargetException` with cause `IOException` | Constructor ran and explicitly threw `IOException` |
| `newInstance("job-7", -1)` | `InvocationTargetException` with cause `IllegalArgumentException` | Constructor's own validation logic threw runtime exception |

**Common mistake:** placing a single `catch (IllegalArgumentException)` and believing it catches every `IllegalArgumentException` that can occur. When the exception is thrown **from inside** the constructor, invoking via reflection requires inspecting `InvocationTargetException.getCause()`.

## 6. Non-public constructors and module boundaries

Example:

```java
public class SecretKeyBox {
    private SecretKeyBox(String key) {
        // Control instantiation inside this class.
    }
}
```

You can retrieve metadata:

```java
Constructor<SecretKeyBox> ctor =
        SecretKeyBox.class.getDeclaredConstructor(String.class);
```

Yet calling:

```java
SecretKeyBox value = ctor.newInstance("demo");
```

succeeds only if the calling context has sufficient access permission. `getDeclaredConstructor` **does not automatically elevate permissions** for the constructor. Within the same nest (e.g., outer class and nested class), private access rules may permit the call; therefore, never assert that encountering `private` always makes `newInstance` throw `IllegalAccessException`.

When deep access is genuinely needed and permitted by the contract/module, check:

```java
Constructor<SecretKeyBox> ctor =
        SecretKeyBox.class.getDeclaredConstructor(String.class);

if (ctor.trySetAccessible()) {
    SecretKeyBox value = ctor.newInstance("demo");
    System.out.println(value);
} else {
    System.out.println("Not permitted to open access");
}
```

`trySetAccessible()` reports whether suppressing normal Java access checks could be enabled. In a JPMS environment, a package in another module may need to be appropriately **opened** to the calling module; `export` alone only grants access to public members and is not equivalent to deep reflection rights on private members. Never assume `trySetAccessible` always returns `true`.

Enabling deep access affects encapsulation and maintainability. If you own the API, a factory or public constructor with a clear contract is usually better for consumers. When you do not own the target class/module, respect module boundaries instead of forcing access with uncontrolled configuration flags.

## 7. Edge cases that still apply on modern JDKs

### 7.1. Enum constructors cannot be invoked this way

The JVM restricts instantiating additional enum constants beyond declared ones. Even though reflection can inspect enum constructor metadata, `Constructor.newInstance` does not permit creating new enum instances and can throw `IllegalArgumentException`. Do not use reflection to construct enum values.

### 7.2. Abstract classes cannot be instantiated

An abstract class can declare a constructor for subclasses to call, and `getDeclaredConstructor` can find it. However, `Constructor.newInstance` cannot directly instantiate an abstract class; `InstantiationException` is the corresponding failure branch.

### 7.3. Records also require exact signatures

Records are a supported Java type. For a record:

```java
record Point(int x, int y) {}

Constructor<Point> ctor =
        Point.class.getDeclaredConstructor(int.class, int.class);
Point point = ctor.newInstance(2, 5);
```

A record's canonical constructor takes the exact types and order of record components. If the constructor or validation checks throw an exception, the `InvocationTargetException` rule still applies when invoked reflectively.

### 7.4. Generic parameters and overloads

Runtime signatures are based on erased types; for example, constructor `Store(List<String>)` is looked up with `List.class`, as there is no `List<String>.class` token. If a class has multiple overloads, identify the exact constructor to invoke before passing data. Do not assume reflection picks the "closest" overload the way the compiler resolves a Java source call.

### 7.5. Reflection has overhead and design implications

Reflection is useful for frameworks, mapping libraries, serializers, or runtime inspection tools, yet it reduces the compiler's ability to verify parameter types ahead of time. For repeated call paths, locate and verify `Constructor<?>` at configuration time and reuse the metadata appropriately, rather than repeatedly scanning names and signatures on every instantiation. Specific performance must be measured on the actual JDK and workload; using reflection alone is not enough to claim a fixed slowdown factor.

When dynamic calls need a stronger type contract, Java also provides the `java.lang.invoke.MethodHandle` API; that is a separate mechanism with different type and exception rules, so do not extrapolate `MethodHandle` behavior to `Constructor.newInstance`.

## 8. Guided verification exercises

**Exercise 1 — Signatures and boxing.** Given constructor `Account(long id, String owner)`. Write the exact lookup statement; predict the difference between:

```java
Account.class.getDeclaredConstructor(long.class, String.class);
Account.class.getDeclaredConstructor(Long.class, String.class);
```

Expectation: the first expression finds the constructor; the second throws `NoSuchMethodException` unless the class has another `(Long, String)` overload. Meanwhile, when invoking the `(long, String)` constructor, a `Long` value can be unboxed appropriately.

**Exercise 2 — Same-named exception at two layers.** Modify `Report` so that when `retries > 10` the constructor throws `IllegalArgumentException("too many retries")`. Test calling `ctor.newInstance("ok", "11")` and `ctor.newInstance("ok", 11)`. Record the two handling paths: the first has an argument type mismatch and throws `IllegalArgumentException` directly; the second enters the constructor body and throws `InvocationTargetException` with cause `IllegalArgumentException`.

**Exercise 3 — Varargs and arrays.** Create a class with constructor `Tags(String... tags)`. Inspect `getParameterCount()`, `getParameterTypes()`, and `isVarArgs()`; compare `newInstance((Object) new String[]{"a", "b"})` with `newInstance("a", "b")`. Explain why Java's `newInstance(Object...)` does not perform varargs packing on behalf of the target constructor.

**Exercise 4 — Access permissions.** Place a class with a private constructor in another module/package, use `getDeclaredConstructor` to fetch metadata, and check invocation along with `trySetAccessible()` in an actual module context. Document whether the package is `opens`-ed; do not assume every JDK grants access merely because metadata was found.

**Exercise 5 — Stack trace analysis.** A system reports `InvocationTargetException` at the framework layer. Identify the cause, underlying `Throwable` type, stack trace, and constructor inputs. If the cause is `IOException` or `IllegalArgumentException`, identify which application logic it belongs to rather than confusing it with lookup error `NoSuchMethodException`.

## 9. API contract takeaways

1. `getDeclaredConstructor(Class<?>...)` **finds the exact declared signature**, including primitive types, parameter order, and count; no boxing applies as during invocation.
2. `Constructor.newInstance(Object...)` **takes argument values**, performs checks and allowed reflection conversions, and then executes the constructor.
3. `NoSuchMethodException` occurs at **lookup**; direct `IllegalArgumentException` usually signals an **argument-passing** issue; `IllegalAccessException` relates to execution permission.
4. Exceptions thrown by the **constructor body** are wrapped in `InvocationTargetException`; use `getCause()` to analyze the root cause, even when it is `IllegalArgumentException`.
5. `getDeclaredConstructor` returns metadata even for private constructors without promising permission to invoke. Java access rules and the module system still enforce access.
6. Varargs constructors appear as array types in reflective signatures; non-static inner classes may have an enclosing instance parameter; records also require exact signatures.
7. Verify behavior on the actual JDK you run, handle exceptions by stage of origin, and preserve causes/stack traces for diagnostics.

These principles continue to apply on modern JDKs and help verify reflection contracts without relying on deprecated APIs or assumptions about internal JVM details.
