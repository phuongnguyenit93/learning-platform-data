# ExceptionInInitializerError and Class State After Failed Initialization

The JVM initializes a class when the program first performs an active operation requiring that class, such as creating an instance, invoking a static method, or accessing a non-compile-time-constant static field. Static initialization code is gathered by the compiler into the special `<clinit>` method. If this code terminates abnormally, the JVM marks that class definition as **erroneous** (failed initialization). The class is not retried for initialization within the same defining class loader.

When an initializer throws a non-`Error` throwable, the JVM typically wraps it in `ExceptionInInitializerError` to report that the first initialization attempt failed. If the initializer throws an `Error`, the JVM propagates that error without extra wrapping. Subsequent active uses of the class typically receive `NoClassDefFoundError` because the class definition is already in the erroneous state. This is a critical rule for distinguishing the original failure from secondary failures as the application continues running.

## 1. When Does the JVM Initialize a Class?

### 1.1 Initialization Does Not Happen Merely Upon Reading a Class File

The JVM distinguishes **loading**, **linking**, and **initialization**. Locating a `.class` file, defining the class, or creating a `Class` object does not necessarily cause static initializers to run. Initialization occurs upon an active operation per JVM rules.

Operations that commonly trigger initialization of a class:

- Creating a new instance using `new`.
- Invoking a static method declared by that class.
- Reading or writing a static field declared by that class, if the field is not a constant variable as defined by Java.
- Certain reflection operations, e.g., `Class.forName(String)` with default `initialize = true` mode.

Operations that do not usually trigger initialization by themselves:

- Calling `ClassLoader.loadClass(name)` to load the class.
- Calling `Class.forName(name, false, loader)` to load the class without initializing it.
- Using a class literal such as `RuntimeSettings.class`.
- Reading a `static final` constant variable of primitive type or `String` initialized with a constant expression. The compiler typically embeds the constant value into the consuming class file.

Example:

```java
Class<?> type = Class.forName(
    "com.acme.RuntimeSettings",
    false,
    Thread.currentThread().getContextClassLoader()
);
// The class is loaded, but static initializers have not been requested to run.
```

If `type.getDeclaredMethods()` is called afterward, that reflection operation by itself does not require running `<clinit>`. Only when invoking a static method or creating an instance of the class does the JVM require initialization per the corresponding rules.

### 1.2 Static Field Initializers and Static Blocks Are Combined Into `<clinit>`

Consider the class:

```java
public class RuntimeSettings {
    static int timeout = readTimeout();

    static {
        validate(timeout);
    }

    private static int readTimeout() {
        return Integer.parseInt(System.getProperty("app.timeout", "30"));
    }

    private static void validate(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("timeout must be positive");
        }
    }
}
```

The compiler generates a class initialization method named `<clinit>`. This method executes static field initializers and static blocks in the order they appear in source code. If `readTimeout()` or `validate()` throws an exception, `<clinit>` terminates abnormally and the JVM applies the rule marking the class state.

You can inspect the bytecode and this method section using:

```bash
javac -g RuntimeSettings.java
javap -c -v -p RuntimeSettings
```

In the output, look for `static {};` or `<clinit>` depending on how `javap` formats it. It shows which calls and assignments execute during initialization.

## 2. Initialization States of a Class

### 2.1 Logical States

For each runtime class definition, the JVM manages initialization progress. The main states can be pictured as follows:

| State | Meaning |
|---|---|
| Uninitialized | The JVM has not started running the initializer for this class definition. |
| Being initialized | A thread is executing the initialization procedure; the JVM records the thread owning this process. |
| Initialized | The initializer completed normally. Subsequent active uses do not re-run `<clinit>`. |
| Erroneous | Initialization terminated abnormally. The JVM does not retry running the initializer of the same class definition. |

This is the state of the **class definition**, not the state of an object instance. A class with many instances still has only one initialization per runtime definition.

### 2.2 State Is Tied to the Defining Class Loader

Runtime class identity depends on the binary name and the defining class loader. Therefore, if two class loaders define two classes with the same name, each definition has its own initialization state.

For example, `com.acme.PluginConfig` defined by loader A and the same name defined by loader B are two distinct runtime types. If initialization of instance A fails, A's erroneous state does not automatically make instance B erroneous.

Conversely, calling `loadClass` multiple times on the same loader typically returns the same already-loaded definition. You cannot instruct the same loader to recreate a fresh definition merely by calling `loadClass` again.

### 2.3 The JVM Synchronizes Initialization Across Threads

Initialization is coordinated via an initialization lock attached to the class. When one thread starts initializing a class, another thread needing to use that class waits until initialization finishes.

- If the initializer completes normally, waiting threads resume and observe the initialized state under the JVM's synchronization guarantees.
- If the initializer fails, the JVM marks the class erroneous and wakes waiting threads. Those threads observe the erroneous state and do not run the initializer again.
- If the very thread currently initializing the class requests initialization of that same class (a recursive call path), the JVM recognizes the thread owning initialization and does not wait on itself. This can cause code inside the initializer to observe default static values or partially assigned state.

Therefore, static initializers should not call across multiple classes in complex cycles if their order depends on each other's static values.

## 3. How Does the JVM Handle Exceptions in `<clinit>`?

### 3.1 Non-`Error` Throwables Are Wrapped in `ExceptionInInitializerError`

Under JVM initialization rules, if initialization code terminates abnormally with throwable `E` and `E` **is not an instance of `Error`**, the JVM creates an `ExceptionInInitializerError` using `E` as its cause. This wrapper error is propagated to the thread that triggered initialization.

Example:

```java
final class BrokenConfig {
    static final int PORT = Integer.parseInt("not-a-port");

    static int port() {
        return PORT;
    }
}
```

`Integer.parseInt` throws `NumberFormatException`, which is a `RuntimeException` and not an `Error`. When the program first calls `BrokenConfig.port()`, the JVM initializes the class, `<clinit>` fails, and the caller receives `ExceptionInInitializerError`. The cause of the error is `NumberFormatException`.

Other throwables can be wrapped similarly if they are not `Error`, such as `NullPointerException`, `IllegalArgumentException`, or exceptions thrown by calls inside static initializers.

### 3.2 If the Initializer Throws an `Error`, the JVM Propagates It

If the throwable causing the failure is already an `Error`, the JVM does not create an additional outer `ExceptionInInitializerError`. Example:

```java
public class BrokenNativeSetup {
    static {
        throw new AssertionError("required invariant is false");
    }
}
```

The first active use of `BrokenNativeSetup` receives `AssertionError`. Other types of `Error`, such as `OutOfMemoryError`, `LinkageError`, or an `ExceptionInInitializerError` already thrown from another initializer, are also propagated according to this rule.

Consequently, not every failed initialization error has `ExceptionInInitializerError` as its outermost type. When analyzing, read the first throwable thrown and the entire cause chain.

### 3.3 The JVM Marks the Class Erroneous Whether Wrapped or Not

After initialization terminates abnormally, the JVM marks the class definition erroneous before reporting the error to the calling thread. Wrapping the throwable in `ExceptionInInitializerError` is only how the first failure is represented; it does not revert the class state back to uninitialized.

```mermaid
flowchart TD
    A[First active use] --> B[JVM runs <clinit>]
    B --> C{Initializer completed?}
    C -- Yes --> D[Mark initialized]
    D --> E[Later active uses use class normally]
    C -- No --> F{Is throwable an Error?}
    F -- No --> G[Wrap in ExceptionInInitializerError]
    F -- Yes --> H[Propagate original Error]
    G --> I[Mark erroneous]
    H --> I
    I --> J[Subsequent active uses]
    J --> K[NoClassDefFoundError]
```

## 4. Why Do Subsequent Uses Throw `NoClassDefFoundError`?

### 4.1 The JVM Does Not Retry Initialization

When a thread requests initialization of a class already in the erroneous state, the JVM throws `NoClassDefFoundError`. The JVM does not re-run `<clinit>`, even if the original cause seemed transient—for instance, system configuration was just fixed or an external service came back online.

As a result, a program can see two different error types:

1. The thread triggering the first attempt receives `ExceptionInInitializerError` (or the original `Error` if the throwable was already an `Error`).
2. Subsequent active uses receive `NoClassDefFoundError`, commonly with a message like `Could not initialize class ...` on HotSpot.

`NoClassDefFoundError` is also used when the JVM cannot find or define a required class. When the message explicitly states `Could not initialize class`, look for an earlier initialization failure rather than only checking the classpath.

### 4.2 Example Observing Two Accesses

```java
final class BrokenConfig {
    static final int PORT = Integer.parseInt(
        System.getProperty("app.port", "invalid")
    );

    static int port() {
        return PORT;
    }
}

public class Main {
    public static void main(String[] args) {
        try {
            System.out.println(BrokenConfig.port());
        } catch (ExceptionInInitializerError e) {
            System.err.println("First failure: " + e);
            System.err.println("Root cause: " + e.getCause());
        }

        try {
            System.out.println(BrokenConfig.port());
        } catch (NoClassDefFoundError e) {
            System.err.println("Later use: " + e);
        }
    }
}
```

With a non-numeric `app.port` property, the first call runs `<clinit>`, hits `NumberFormatException`, and receives `ExceptionInInitializerError`. The second call does not re-run `Integer.parseInt`; the JVM sees `BrokenConfig` is already erroneous and throws `NoClassDefFoundError`.

For compatibility with legacy code, `ExceptionInInitializerError` also provides `getException()`. In modern code, prefer `getCause()` to read the cause via the standard `Throwable` cause mechanism.

### 4.3 Do Not Confuse Later Errors with the Original Cause

A `NoClassDefFoundError` message on a subsequent access typically does not include the full stack trace of the first failure. If logs only capture the second error, the root cause may already have been lost.

When logging at application startup boundaries, save the entire exception and cause chain of the first active use. Avoid logging only `e.getMessage()`, because critical details usually reside in the nested cause and the stack trace of `<clinit>`.

## 5. What Happens to Static Fields and Side Effects When Initialization Fails?

### 5.1 No Automatic Rollback

Before running `<clinit>`, the preparation stage allocated storage for static fields and assigned type-appropriate default values. Then `<clinit>` executes assignments and calls in order.

If the initializer fails partway through, the JVM does not run a rollback transaction to undo side effects that already occurred. Example:

```java
public class StartupRegistry {
    static final List<String> names = new ArrayList<>();

    static {
        names.add("first");
        registerWithExternalSystem();
        names.add("second");
        throw new IllegalStateException("startup failed");
    }
}
```

The call to `registerWithExternalSystem()` may already have sent a request, written a file, or created an external resource before the exception occurred. The JVM marks the class erroneous without automatically reverting effects in external systems.

Do not rely on re-reading partially assigned static fields to keep using the class. Every active use requiring initialization of that class definition will fail due to the erroneous state.

### 5.2 Default Values and Assignment Order

Static fields receive default values during preparation: `0` for numbers, `false` for booleans, `null` for references. Only `<clinit>` executes Java initializers. If a static initializer invokes another method while the class is still being initialized by the same thread, the recursive call may observe default values or partially assigned values.

Example:

```java
class CircularConfig {
    static int first = readSecond();
    static int second = 20;

    static int readSecond() {
        return second;
    }
}
```

In this order, `first` can receive `0`, because `second` has not yet been assigned `20` by its initializer when `readSecond()` runs. This is an initialization-order issue; it does not necessarily cause `ExceptionInInitializerError`, yet illustrates why static initializers should not circularly depend on one another.

## 6. Subclasses and Dependent Classes When an Initializer Fails

### 6.1 Superclasses Are Initialized Before Subclasses

When the JVM initializes a class, it ensures required superclasses are initialized before running the subclass's initializer. Superinterfaces declaring default methods also participate in the sequence per specification rules.

If superclass initialization fails, subclass initialization cannot proceed normally. The first active use of the subclass receives the error propagated from the superclass initialization step; the subclass is also marked erroneous. Subsequent uses of the subclass will encounter `NoClassDefFoundError` due to the state of the subclass definition itself.

### 6.2 One Failed Class Does Not Automatically Make Every Other Class Erroneous

Only class definitions participating in the initialization chain that terminated abnormally are marked erroneous. Another class that merely references the failed class does not automatically become erroneous if its own initializer has not failed.

However, if class `A`'s `<clinit>` actively invokes a static method of class `B` and `B` fails, the error can propagate back out of `A`'s initializer. In that case, both `B` and `A` can be marked erroneous. Read the stack trace to determine which class failed initialization first and which classes suffered cascading effects.

## 7. Multiple Threads Touching a Class Currently Initializing

### 7.1 The First Thread Executes the Initializer

Suppose two threads call `Service.start()` concurrently for the first time. One thread acquires the initialization lock and executes `<clinit>`. The other thread waits for initialization to complete; it does not run a parallel copy of `<clinit>` for the same class definition.

If the initializer completes, both threads can continue using the class. If the initializer fails, the thread executing initialization receives the initial error per wrapping rules; the waiting thread subsequently sees the erroneous state and receives `NoClassDefFoundError`.

### 7.2 Avoid Long-Running Static Initialization or Uncontrolled Resource Waits

Static initializers might perform I/O, call external services, or acquire application locks. Because other threads needing the class must wait, a slow initializer can block many threads simultaneously. If an initializer forms a lock cycle across classes or waits on another thread that needs the class currently initializing, the application can deadlock.

Examples of what to avoid inside `<clinit>`:

- Database connections or HTTP calls without timeouts.
- Waiting on an executor task when that task needs to invoke a static method of the class currently initializing.
- Holding an application lock and invoking another class's initializer with reverse lock ordering.
- Parsing complex configuration and creating many native resources without a clear cleanup procedure.

## 8. Can an Erroneous Class Be Recovered?

### 8.1 State Cannot Be Reset Within the Same Defining Loader

Java provides no public API to transition a class definition from erroneous back to uninitialized. Calling `Class.forName` again, creating another instance, or calling another static method does not make the JVM re-run `<clinit>`.

Fixing system properties, configuration files, or the database after the error also does not change the state of the already-failed class definition. You must fix the root cause and use a new class definition in an appropriate lifecycle.

### 8.2 Practical Recovery Approaches

| Recovery approach | When appropriate | Notes |
|---|---|---|
| Restart the JVM/process | Standard applications or failures in core configuration classes. | The cleanest way to recreate clean runtime state after fixing the root cause. |
| Create a new class loader | Plugin containers or environments supporting reload/isolation. | Classes loaded by the new loader are distinct runtime types; old and new instances cannot be mixed as the same type. |
| Separate initialization into an explicit step | When retry, timeouts, clear configuration error reporting, or resource lifecycle management is needed. | Use a factory/bootstrap method that returns a result or throws controlled exceptions instead of putting all work in a static initializer. |

Do not create new class loaders solely to work around errors without managing the old loader's lifecycle. Threads, caches, static references, context class loaders, or live objects can retain the old loader and increase metadata memory usage.

### 8.3 Designing Safer Initializers

Instead of connecting to an external system directly inside a static initializer:

```java
class DatabaseConfig {
    static final DataSource SOURCE = connectToDatabase();
}
```

an explicit bootstrap step can be used:

```java
final class DatabaseConfig {
    private DatabaseConfig() {}

    static DataSource createDataSource(AppSettings settings) {
        validate(settings);
        return connectToDatabase(settings);
    }
}

public final class Application {
    public static void main(String[] args) {
        AppSettings settings = AppSettings.load();
        DataSource dataSource = DatabaseConfig.createDataSource(settings);
        startServices(dataSource);
    }
}
```

A factory method lets callers catch normal exceptions, apply bounded retries, close partially created resources, and decide whether to continue startup. If caching the result is needed, manage state via an explicit lifecycle component rather than relying on the JVM running `<clinit>` once.

## 9. Diagnosing ExceptionInInitializerError

### 9.1 Reading the First Exception and Cause

When encountering `ExceptionInInitializerError`:

1. Find the class with `<clinit>` in the stack trace.
2. Read `getCause()` to identify the root exception.
3. If `cause` is absent in older runtimes, check `getException()` for historical API compatibility.
4. Locate the corresponding static field initializer line or static block.
5. Inspect configuration, dependencies, resources, or method calls executed in the initializer.

Do not stop at the `ExceptionInInitializerError` line; that is usually just a wrapper. `NumberFormatException`, `NullPointerException`, `IllegalArgumentException`, wrapped `IOException`, or internal configuration errors are the real causes to fix.

### 9.2 Distinguishing the First Failure from Later Failures

| Symptom | Interpretation |
|---|---|
| `ExceptionInInitializerError` with a runtime exception cause | The first initialization failed due to a non-`Error` throwable. |
| `AssertionError`, `OutOfMemoryError`, or `LinkageError` appearing directly in `<clinit>` | The initializer threw an `Error`; the JVM did not wrap it in `ExceptionInInitializerError`. |
| `NoClassDefFoundError: Could not initialize class ...` | The class definition was already marked erroneous by an earlier initialization attempt. Find the logs from the first attempt. |
| `NoClassDefFoundError` mentioning another missing class | May be a missing dependency, even if triggered inside an initializer. Check the cause and specific class name. |

### 9.3 Enabling Class Initialization Logging

On HotSpot in modern JDKs, Unified Logging can help trace class initialization activity:

```bash
java -Xlog:class+init=info -jar app.jar
```

It can be combined with class loading logging:

```bash
java -Xlog:class+load=info,class+init=info -jar app.jar
```

Tags and log levels may differ across versions/distributions; check `java -Xlog:help` on the target runtime. On older JDKs, `-verbose:class` primarily shows class loading and does not fully substitute for initialization logs.

### 9.4 Using javap to Inspect `<clinit>`

```bash
javap -c -v -p com.acme.RuntimeSettings
```

Locate the `<clinit>` section to inspect instruction order, assigned static fields, called methods, and loaded constants. If a stack trace points to a source line, cross-reference with `LineNumberTable` in the class file.

### 9.5 Practical Investigation Workflow

1. Capture the first exception, full stack trace, and cause chain.
2. Identify the class being initialized and the thread triggering active use.
3. Inspect `<clinit>` with `javap -c -v -p` or the exact deployed version's source code.
4. Check static field initializers and static blocks in exact order.
5. Check superclasses/superinterfaces that must initialize first and classes called from the initializer.
6. Review class initialization logs to determine sequencing; if multiple threads are waiting, capture a thread dump.
7. Fix the root cause, launch a clean process or a controlled new class loader, and confirm initialization completes.

## 10. Key Takeaways

- `<clinit>` executes static field initializers and static blocks in source code order.
- The first active use can trigger initialization; loading or a class literal is not synonymous with initialization.
- If an initializer throws a non-`Error` throwable, the JVM wraps it in `ExceptionInInitializerError`. If the throwable is already an `Error`, the JVM propagates that error.
- After initialization fails, the JVM marks the class definition erroneous. This state is tied to the class definition and defining class loader.
- The JVM does not re-run `<clinit>` for an erroneous definition. Subsequent active uses receive `NoClassDefFoundError`, often with the message `Could not initialize class`.
- The first triggering thread may observe the original error or wrapper; waiting threads and later uses observe the erroneous state.
- Static fields and side effects that occurred before the failure are not automatically rolled back.
- A superclass failure can cause subclass initialization to fail in a chain.
- There is no API to reset the erroneous state within the same loader. Recovery typically requires restarting the process or using a properly managed new class loader.
- Use `getCause()`, `<clinit>` stack traces, `-Xlog:class+init=info`, and `javap -c -v -p` to locate the first cause.

When seeing `NoClassDefFoundError: Could not initialize class`, find the first active use of that class. The `ExceptionInInitializerError` or `Error` occurring at the initial time is usually the actual evidence explaining why the class definition transitioned to the erroneous state and cannot be re-initialized within the same JVM namespace.
