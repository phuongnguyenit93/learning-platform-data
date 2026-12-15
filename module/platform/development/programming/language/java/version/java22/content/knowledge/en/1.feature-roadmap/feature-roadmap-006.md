# Scoped Values, Flexible Constructor Bodies, and Compact Source Files: Comparing Against Final Versions from JDK 25

Java 22 introduced numerous improvements across preview rounds. Three branches that noticeably shape how modern Java applications are written are **Scoped Values**, **Flexible Constructor Bodies**, and **Compact Source Files with Instance Main Methods**. They respectively improve context propagation, inheritance initialization, and writing entry points for small programs.

The examples use the finalized API and syntax versions from JDK 25 onward. JDK 22 serves as a historical baseline to explain how they evolved; old preview code is not a template to copy directly into current applications. All three features became final in JDK 25 and remain usable in JDK 26 without enabling preview. One separate note is that `StructuredTaskScope`, the mechanism often paired with Scoped Values to propagate bindings to child tasks, remains a preview API in JDK 26.

## 1. Three Features Solving Three Different Problems

| Feature | Main Problem | Solution |
| --- | --- | --- |
| Scoped Values | Passing context data through many call layers without adding parameters to every method. | Bind a value to an execution scope; methods invoked inside can read the value via a key. |
| Flexible Constructor Bodies | Needing to validate data, compute arguments, or initialize certain fields before calling the superclass constructor. | Allows a subset of statements before `super(...)` or `this(...)`, within the restriction of not accessing the instance being created. |
| Compact Source Files and Instance Main Methods | A small program had to declare a class, `static`, `public`, and a `String[]` parameter even before needing those concepts. | Allows writing members at file level and using a simple `main` method as the entry point. |

These are three independent improvements. Scoped Values belong to the standard library; the other two change Java language syntax and rules. Do not view them as mutually interchangeable mechanisms.

## 2. Journey from JDK 22 Preview to Final Features

The JEPs below help identify documentation accurately by version. The status to use in current application development is the finalized version in JDK 25.

| Feature | JDK 22 | Subsequent Rounds | JDK 25 |
| --- | --- | --- | --- |
| Scoped Values | JEP 464, second preview. | JEP 481 in JDK 23; JEP 487 in JDK 24. | JEP 506, final. |
| Flexible Constructor Bodies | JEP 447, preview under the name *Statements before super(...)*. | JEP 482 in JDK 23 allowed assigning fields of the same class before the constructor call; JEP 492 in JDK 24 was the third preview. | JEP 513, final. |
| Compact Source Files and Instance Main Methods | JEP 463, second preview under the name *Implicitly Declared Classes and Instance Main Methods*; first preview was JEP 445 in JDK 21. | JEP 477 in JDK 23; JEP 495 in JDK 24 under the name *Simple Source Files and Instance Main Methods*. | JEP 512, final under the name *Compact Source Files and Instance Main Methods*. |

Several name changes reflect the refinement of the design. In current documentation, use the names **Scoped Values**, **Flexible Constructor Bodies**, **Compact Source Files**, and **Instance Main Methods**. Names like *Statements before super(...)*, *Implicitly Declared Classes*, or *Simple Source Files* are only useful when reading preview history.

Starting in JDK 25, the three features in this article are no longer preview features. `--enable-preview` is not needed to compile or run code that only uses them. If a program also uses another preview API, such as Structured Concurrency, that API's preview requirement still applies.

## 3. Scoped Values: Passing Context Within a Bounded Scope

### 3.1. When Are Scoped Values Needed?

Method parameters remain the explicit way to pass data and should be preferred when a method truly needs to receive that data. However, a request can traverse many layers of controllers, services, repositories, and callbacks. If only a few methods at the start and end of the call chain need `requestId`, adding parameters to every intermediate method bloats method signatures.

`ThreadLocal` was traditionally used to store per-thread context. That approach ties its lifetime to the thread, and code holding a reference to the variable can mutate its value. When threads are reused, the application must manage clearing the value to avoid leaking context from an earlier task into a later task.

`ScopedValue<T>` provides a key for binding data within an execution scope. The caller establishes the binding before invoking the task; methods called directly or indirectly inside can read the value via that key. When the task finishes normally or throws an exception, the binding is restored to its prior state.

### 3.2. Standard API in JDK 25

`ScopedValue` belongs to the `java.lang` package, so no separate import is needed. Commonly used members:

| API | Meaning |
| --- | --- |
| `ScopedValue.newInstance()` | Creates a new key, initially unbound. |
| `ScopedValue.where(key, value)` | Creates a `ScopedValue.Carrier` holding one binding. |
| `Carrier.where(key, value)` | Returns a new carrier with an added or replaced binding. |
| `Carrier.run(Runnable)` | Runs a task with no return value inside the binding scope. |
| `Carrier.call(ScopedValue.CallableOp)` | Runs a task returning a value inside the binding scope. |
| `ScopedValue.get()` | Reads the value bound in the current thread; throws `NoSuchElementException` if unbound. |
| `ScopedValue.isBound()` and `orElse(value)` | Checks whether bound or reads the value with a fallback default. |

`Carrier` is immutable and thread-safe. Calling `where` on a carrier returns a new carrier without modifying the original one.

### 3.3. Example: Propagating Request Context

```java
public final class RequestContextExample {
    private static final ScopedValue<RequestContext> CURRENT_REQUEST =
            ScopedValue.newInstance();

    record RequestContext(String requestId, String tenantId) {}

    public static void main(String[] args) {
        var context = new RequestContext("req-42", "tenant-a");

        ScopedValue.where(CURRENT_REQUEST, context)
                .run(RequestContextExample::handleRequest);
    }

    private static void handleRequest() {
        loadOrder();
    }

    private static void loadOrder() {
        RequestContext context = CURRENT_REQUEST.get();
        System.out.printf("request=%s, tenant=%s%n",
                context.requestId(), context.tenantId());
    }
}
```

`handleRequest` does not need to accept `RequestContext` as a parameter, yet `loadOrder` still reads the context because it executes within the binding scope. The example uses a `record` to group related fields into an immutable value.

Multiple keys can be bound in the same scope:

```java
public final class MultiContextExample {
    private static final ScopedValue<String> USER_ID = ScopedValue.newInstance();
    private static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(USER_ID, "user-17")
                .where(REQUEST_ID, "req-42")
                .run(MultiContextExample::processRequest);
    }

    private static void processRequest() {
        System.out.printf("user=%s, request=%s%n", USER_ID.get(), REQUEST_ID.get());
    }
}
```

When multiple fields always travel together, it is usually better to bundle them into a `record` and bind a single Scoped Value. The API is designed for use with a relatively small number of keys.

### 3.4. Nested Bindings and Multithreading Boundaries

An inner scope can rebind the same key to a different value. When the inner scope finishes, the outer scope's value is restored:

```java
private static final ScopedValue<String> TENANT = ScopedValue.newInstance();

static void runForTenants() {
    ScopedValue.where(TENANT, "tenant-A").run(() -> {
        printTenant(); // tenant-A

        ScopedValue.where(TENANT, "tenant-B")
                .run(() -> printTenant()); // tenant-B

        printTenant(); // tenant-A is restored
    });
}

private static void printTenant() {
    System.out.println(TENANT.get());
}
```

Bindings are per-thread. Two threads can use the same key while seeing different values. Scoped Values also support inheriting bindings into child threads created via `StructuredTaskScope.fork`; the scope captures bindings when opened. This mechanism applies only to supported task structures and does not mean bindings automatically appear in arbitrary threads or tasks submitted to an executor.

In JDK 26, `StructuredTaskScope` remains a preview API under JEP 525. Consequently, `ScopedValue` can be used on its own as a final API without enabling preview, whereas code using `StructuredTaskScope` must still obey Structured Concurrency's preview requirement. Values shared across threads should be immutable; if a mutable object is used, all accesses must be properly synchronized.

### 3.5. Scoped Values vs. ThreadLocal

| Criterion | `ScopedValue` | `ThreadLocal` |
| --- | --- | --- |
| Lifetime | Bounded by `run` or `call`; automatically restored upon exiting scope. | Tied to the thread; the application must manage lifetime, typically calling `remove()` when a task finishes. |
| Propagation direction | Suited for one-way data flow from caller to callee. | Can be read and mutated by any code holding a reference. |
| Nested bindings | Supports rebinding and restoring the previous value by scope. | Can be changed via `set()`; no equivalent scope-based restoration rule. |
| Inheritance | Supported in bounded concurrency structures such as `StructuredTaskScope`. | Plain `ThreadLocal` does not auto-inherit; `InheritableThreadLocal` has its own mechanism. |
| Best suited for | Request context, tenant, principal, locale, or rarely changing tracing data. | State that truly belongs to a thread and needs to mutate over the thread's lifetime. |

Scoped Values do not replace every use case for `ThreadLocal`. Choose Scoped Values when the goal is one-way context propagation with clear execution boundaries; keep `ThreadLocal` when mutable state genuinely belongs to the thread and its lifetime is properly managed.

## 4. Flexible Constructor Bodies: Preparing Before Calling the Superclass Constructor

### 4.1. The Problem with the Old Rule

Under traditional constructor rules, a `super(...)` or `this(...)` call had to appear first in the constructor body (if no explicit call was written, the compiler inserted an implicit `super()` call). This made it awkward when a subclass needed to validate arguments or prepare data before calling the superclass constructor.

JEP 447 previewed in JDK 22 the ability to place certain statements before `super(...)`. JDK 23 expanded the feature to permit assigning fields of the current class before the constructor call. JDK 24 continued the preview, and JDK 25 finalized the design in JEP 513.

### 4.2. Prologue, Early Construction Context, and Epilogue

Statements before the constructor invocation are called the *prologue*; statements after the invocation are called the *epilogue*. Statements in the prologue and arguments to the constructor invocation belong to the *early construction context*.

Code in the early construction context must not read or use the instance under construction as a value. Specifically, it cannot read instance fields, use `this` to call methods or pass the instance into expressions, or access members of `super`. Direct assignment to fields of the class currently being constructed is permitted. A constructor can:

- Validate parameters and throw exceptions if data is invalid.
- Declare local variables and compute arguments passed to `super(...)` or `this(...)`.
- Assign fields of the class being constructed via assignment statements before calling `super(...)`.

The last item was an expansion introduced in JEP 482 in JDK 23. Even though a field can be assigned before `super(...)`, that field must not be read in the early construction context.

### 4.3. Example: Validating and Normalizing Arguments for a Superclass

```java
class TextBase {
    private final String text;

    TextBase(String text) {
        this.text = text;
    }

    String text() {
        return text;
    }
}

class NormalizedText extends TextBase {
    NormalizedText(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("text must not be blank");
        }

        super(raw.strip());
    }
}
```

The constructor of `NormalizedText` validates and normalizes the input before calling `TextBase`'s constructor. These operations use only the `raw` parameter and do not read the instance being created.

### 4.4. Example: Assigning a Field Before `super(...)`

A practical reason to assign a field early is that a superclass constructor may call a method overridden in the subclass. If the subclass field has not yet been assigned, the overridden method could observe default values such as `0`, `false`, or `null`.

```java
class Base {
    Base() {
        report();
    }

    void report() {
        System.out.println("Base");
    }
}

class Child extends Base {
    private final int id;

    Child(int id) {
        this.id = id;
        super();
    }

    @Override
    void report() {
        System.out.println("Child id=" + id);
    }
}
```

In this example, `id` is assigned before `Base`'s constructor runs. When `Base` invokes `report()`, the overridden version in `Child` reads the assigned value. This example demonstrates the language capability; in real-world design, you should still avoid calling overridable methods from a superclass constructor because the subclass object may not yet be fully initialized.

### 4.5. Delegating Constructors with `this(...)` and Records

Flexible Constructor Bodies are also helpful for delegating constructors. One constructor can parse and validate parameters before invoking another constructor with `this(...)`. For records, a non-canonical constructor must delegate to the canonical constructor:

```java
record Point(int x, int y) {
    Point(String coordinates) {
        String[] parts = coordinates.split(",");
        if (parts.length != 2) {
            throw new IllegalArgumentException("Expected x,y");
        }

        int parsedX = Integer.parseInt(parts[0].trim());
        int parsedY = Integer.parseInt(parts[1].trim());
        this(parsedX, parsedY);
    }
}
```

The prologue processes only input data and local variables. Calling `this(parsedX, parsedY)` hands off initializing the record components to the canonical constructor.

## 5. Compact Source Files and Instance Main Methods: Writing Concise Programs

### 5.1. From Explicit Classes to Implicitly Declared Classes

A traditional Java program typically begins like this:

```java
public class HelloWorld {
    public static void main(String[] args) {
        System.out.println("Hello, World!");
    }
}
```

For very small single-file programs, declaring a class, `public`, `static`, and `String[] args` can force beginners to learn many concepts before writing their first statement. JEP 512 allows writing fields and methods at file level without placing them inside an explicit class. The compiler synthesizes an implicit top-level class containing those members; such a file is called a *compact source file*.

### 5.2. Example Using the Final JDK 25 Syntax

Save the following content in `Hello.java`:

```java
String greeting = "Java 25";

void main() {
    IO.println("Hello, " + greeting);
}
```

Run directly in source-file mode:

```shell
java Hello.java
```

Or compile and run the generated class:

```shell
javac Hello.java
java Hello
```

`greeting` and `main()` are treated as members of the implicitly declared class. Because `main()` is an instance method, the launcher instantiates the class using its default no-argument constructor and invokes that method.

### 5.3. Rules for Implicitly Declared Classes

The implicitly declared class in a compact source file has important characteristics:

- It is a `final` top-level class in the unnamed package, with a name chosen by the host environment.
- It extends `Object` and directly implements no interfaces.
- It has a default no-argument constructor; no explicit constructors may be declared in a compact source file.
- It contains the fields, methods, member classes, and member interfaces declared at file level.
- It must have a launchable `main` method.

This class cannot be referenced by name in source code. Therefore, compact source files suit standalone programs, learning examples, experiments, or single-file utilities; they are not a way to declare a public type for other packages to depend on.

### 5.4. Instance Main Methods and How the Launcher Selects the Entry Point

Starting in JDK 25, a `main` method can be static or an instance method, can accept `String[]` or take no parameters, provided it has a `void` return type and launcher-accessible visibility (`public`, `protected`, or package access). `private` is not a valid access modifier for a candidate main method.

The launcher selects a method in order:

1. If a `main(String[] args)` candidate exists, the launcher selects that method.
2. Otherwise, it selects a no-argument `main()` candidate.
3. If the selected method is `static`, the launcher calls it directly. If it is an instance method, the launcher creates an instance using an accessible no-argument constructor and invokes the method on that instance.

Example of a compact source file accepting command-line arguments without `static`:

```java
void main(String[] args) {
    if (args.length == 0) {
        IO.println("Hello, Java");
    } else {
        IO.println("Hello, " + args[0]);
    }
}
```

### 5.5. Automatic Imports and `java.lang.IO` in JDK 25

A compact source file automatically imports all public top-level classes and interfaces from packages exported by the `java.base` module. As a result, types like `List`, `Map`, and `Stream` can be used without explicit imports inside a compact source file. This rule does not mean every library or every module is imported automatically.

JDK 25 also provides `java.lang.IO` with basic console methods:

| Method | Function |
| --- | --- |
| `IO.print(Object)` | Prints the object's representation without a trailing newline. |
| `IO.println(Object)` | Prints the object's representation followed by a newline. |
| `IO.println()` | Prints a blank line. |
| `IO.readln()` | Reads one line from standard input. |
| `IO.readln(String prompt)` | Prints a prompt and reads one line. |

In the final JDK 25 release, `IO` resides in `java.lang` and the class name must be written when calling its static methods, e.g., `IO.println(...)`. These static methods are not automatically statically imported. This is a detail to watch for when reading JDK 23–24 preview examples: earlier previews used `java.io.IO` and automatic static imports; do not copy prefix-free `println(...)` calls into JDK 25 code.

`java.lang.IO` can also be used in ordinary source files with explicit classes; it is not limited to compact source files. For programs needing complex I/O, advanced formatting, or stream management, APIs such as `System.out`, `System.in`, `Console`, `Scanner`, and other I/O classes still have their own roles.

## 6. Comparing Usage in Modern Applications

| Need | What to Consider | Reason |
| --- | --- | --- |
| Propagate request ID, tenant, or principal across call layers | Scoped Values | Caller binds at task boundary; callees read within that scope without adding intermediate parameters. |
| Validate data or compute arguments before superclass constructor | Flexible Constructor Bodies | The prologue lets you prepare data before `super(...)` or `this(...)` within safe constraints. |
| Assign certain fields before the superclass constructor runs | Flexible Constructor Bodies | Useful when the superclass constructor calls an overridden method that needs assigned fields. |
| Write demos, single-file Java scripts, or introductory exercises | Compact Source Files and Instance Main Methods | You can start with methods and variables, then add an explicit class as the program grows. |
| Build APIs, libraries, or multi-package applications | Explicit classes and packages | Clearly controls type names, accessibility, namespaces, constructors, and module boundaries. |

When upgrading from Java 22 examples, check three things: Scoped Values code uses the finalized `java.lang.ScopedValue` API; constructors perform only operations allowed in the early construction context; compact source files follow JDK 25 rules with `java.lang.IO` and the `IO.` prefix for static calls. No preview flag is needed for these three finalized features.

## 7. References

**Scoped Values**

- [JEP 464 — Scoped Values (Second Preview)](https://openjdk.org/jeps/464)
- [JEP 481 — Scoped Values (Third Preview)](https://openjdk.org/jeps/481)
- [JEP 487 — Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487)
- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506)
- [ScopedValue, Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html)
- [ScopedValue.Carrier, Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html)

**Flexible Constructor Bodies**

- [JEP 447 — Statements before super(...)](https://openjdk.org/jeps/447)
- [JEP 482 — Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482)
- [JEP 492 — Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492)
- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [Flexible Constructor Bodies, Java SE 25 Language Updates](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html)

**Compact Source Files and Instance Main Methods**

- [JEP 445 — Unnamed Classes and Instance Main Methods (Preview)](https://openjdk.org/jeps/445)
- [JEP 463 — Implicitly Declared Classes and Instance Main Methods (Second Preview)](https://openjdk.org/jeps/463)
- [JEP 477 — Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477)
- [JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495)
- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512)
- [Compact Source Files and Instance Main Methods, Java SE 25 Language Updates](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html)
- [java.lang.IO, Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html)
- [Structured Concurrency, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — preview status of the API used to propagate Scoped Values to child tasks.
