# ExceptionInInitializerError and Its Impact on Subsequent Uses (Java 15+)

## 1. Class Initialization Errors Differ from Loading and Linking Errors

A Java class can be **loaded** and **linked** successfully yet fail during **initialization** while executing `static` field initializers or `static { ... }` blocks. The JVM compiles those initialization tasks into class initialization logic, commonly called **`<clinit>`**.

According to Java Language Specification (JLS) `12.4.2`, when class initialization fails due to an exception **that is not an `Error`**, the JVM wraps the cause in **`ExceptionInInitializerError`** and marks the corresponding `Class` as **erroneous**. When code attempts to use **that same class** again in a way requiring initialization, the JVM **does not retry the initializer**, and instead throws **`NoClassDefFoundError`**.

This remains the rule in modern Java. The topic sits in the context of **Initialization and Code Generation** because since **Java 15**, `MethodHandles.Lookup.defineHiddenClass(...)` is the official API for creating *hidden classes* from bytecode. The API's `initialize` parameter determines **initialization timing**, and therefore determines whether the error surfaces immediately at class definition or is deferred until first use.

**Three issues must be distinguished:**

1. **Malformed class file or invalid access:** can report `ClassFormatError`, `VerifyError`, `IllegalAccessException`, or corresponding errors right at the definition/linking stage. This is not necessarily a `<clinit>` error.
2. **First initialization fails:** typically produces `ExceptionInInitializerError` when the initializer throws a `RuntimeException`; `getCause()` holds the actual cause.
3. **Reusing the same class after failed initialization:** typically produces `NoClassDefFoundError` because the class is already in the erroneous state.

No preview APIs, `sun.misc.Unsafe`, or any outdated internal APIs are needed to demonstrate this mechanism.

## 2. When Does the JVM Perform Class Initialization?

The phases serve different purposes:

| Phase | What happens? | Must `static { ... }` run? |
| --- | --- | --- |
| **Loading** | The JVM creates a class representation from class bytes, or from bytes provided to `Lookup.defineHiddenClass`. | No |
| **Linking** | Verifies/prepares the class and resolves references as needed. | No |
| **Initialization** | Executes `static` field initializers and `static` blocks per language rules. | Yes |

Operations that can trigger an initialization request include: creating an instance with `new`, calling a `static` method, reading/writing a `static` field subject to initialization rules, appropriate reflection operations, calling `Lookup.ensureInitialized(...)`, or the first execution of a static `MethodHandle` whose class is not yet initialized.

**Not every mention of a class name initializes it.** For instance, the class literal `MyClass.class` does not run the initializer by itself. Reading a `static final` *compile-time constant* via compiled code may also not trigger initialization of the class declaring the constant. Similarly, **creating a handle with `findStatic` does not necessarily run `<clinit>`**; invoking the handle can be the actual initialization point. The runnable program in Section 6 specifically verifies this case.

## 3. Lifecycle of the First Failure and Subsequent Uses

Consider a `static` block calling a method that always throws an error:

~~~java
static {
    fail();
}

private static void fail() {
    throw new IllegalStateException("broken-init");
}
~~~

This is an **illustrative snippet inside a class**, not a standalone file. When the JVM initializes it:

1. `fail()` throws `IllegalStateException`.
2. `IllegalStateException` is not a subtype of `Error`, so the JVM constructs `ExceptionInInitializerError` wrapping the root error; `error.getCause()` returns the cause.
3. The JVM marks the initializing class as **erroneous** and completes the initialization step abruptly with the error.
4. Subsequent uses of **the same `Class`** that require initialization throw **`NoClassDefFoundError`**, instead of executing `fail()` again.

| Scenario | Result | Class state |
| --- | --- | --- |
| First attempt, initializer throws `IllegalStateException` | `ExceptionInInitializerError` with cause `IllegalStateException` | Erroneous |
| Subsequent use of that same class | `NoClassDefFoundError` | Still erroneous |
| First attempt, initializer throws `AssertionError` directly | `AssertionError` unwrapped | Erroneous |
| Subsequent use after `AssertionError` | `NoClassDefFoundError` | Still erroneous |
| Initializer completes normally | No error | Initialized; will not run again |

**Not every error in an initializer is wrapped in `ExceptionInInitializerError`.** Java propagates an `Error` thrown directly as-is. Furthermore, both `ExceptionInInitializerError` and `NoClassDefFoundError` are subtypes of `LinkageError` (which extends `Error`), so `catch (Exception ex)` **does not** catch them.

If an initializer fails because of the initializer of an involved superclass or superinterface, error propagation follows additional rules in JLS `12.4.2`. Do not assume the root error always sits directly inside the `static` block of the called class; inspect the stack trace and initial cause.

## 4. Defining Hidden Classes: `initialize=false` and `initialize=true`

Since Java 15, `MethodHandles.Lookup.defineHiddenClass(...)` defines a hidden class from a valid class file:

~~~java
MethodHandles.Lookup owner = MethodHandles.lookup();
MethodHandles.Lookup hidden = owner.defineHiddenClass(classBytes, false);
Class<?> hiddenType = hidden.lookupClass();
~~~

`classBytes` must contain a valid class file **in the same package as the lookup class**. `owner` needs appropriate access, specifically `full privilege access`. Access/package conditions are checked **separately** from the initialization process.

### 4.1. `initialize=false`: Define Now, Initialize Later

~~~java
MethodHandles.Lookup hidden = owner.defineHiddenClass(classBytes, false);
MethodHandle run = hidden.findStatic(
        hidden.lookupClass(), "value", MethodType.methodType(String.class));
~~~

Here the JVM can create the hidden class and static `MethodHandle` **without executing the initializer yet**. When running:

~~~java
String value = (String) run.invokeExact();
~~~

this execution requires initializing the hidden class. If `<clinit>` throws `IllegalStateException`, the first `invokeExact` receives `ExceptionInInitializerError`. Afterward, calling the same handle again typically receives `NoClassDefFoundError` because **that hidden class is already erroneous**.

The official API `Lookup.ensureInitialized(Class<?>)` (available since Java 15) lets you request initialization of a class explicitly:

~~~java
hidden.ensureInitialized(hidden.lookupClass());
~~~

If this is the first initialization of the broken class, the initial error surfaces at `ensureInitialized`. If the class already failed on a previous call, `ensureInitialized` encounters `NoClassDefFoundError`.

### 4.2. `initialize=true`: Fail Immediately Upon Definition

~~~java
MethodHandles.Lookup eager = owner.defineHiddenClass(classBytes, true);
~~~

`initialize=true` makes the JVM **initialize the hidden class inside the `defineHiddenClass` call itself**. When the initializer fails, the API throws the error **before returning a `Lookup`**. With an `IllegalStateException` in the initializer, the first error is still `ExceptionInInitializerError`; only **when it appears** differs from the `false` case.

`initialize=false` does not mean “will never initialize”, much less act as a sandbox measure. It only **defers side effects** until code triggers initialization.

### 4.3. Two Hidden Classes from the Same Bytes Are Still Two Separate Classes

Each call to `owner.defineHiddenClass(sameBytes, false)` creates **a new hidden class with a distinct class identity**. The first class becoming erroneous **does not** automatically make the second class erroneous. If the same bytes contain a broken initializer, the second class undergoes **its own first initialization** and fails as well.

That is **neither recovery nor re-initialization of the old class**. The erroneous state is attached to each individual class defined by the JVM, not to a source filename or a `byte[]` array in the application.

## 5. Experiment Design: Three Template Classes and Counters

The program below contains three nested template classes:

- **`FailingTemplate`:** during initialization, calls a method on the host class to increment `failedRuns` and then throws `IllegalStateException`. Using the counter, we verify `<clinit>` runs only once **per class definition**.
- **`HealthyTemplate`:** increments `healthyRuns`, then returns `"READY"`; even when its static method is called twice, the initializer runs only once.
- **`ErrorTemplate`:** increments `directErrorRuns` and throws `AssertionError` directly; tests the unwrapped `Error` path.

Class file data comes from `javac`, read via `getResourceAsStream(...)`. The host class's counter-increment methods are declared `public static` so hidden classes **do not need `NESTMATE`** to call them. We test hidden class definition separately from initialization failure logic, avoiding unrelated private-access conflicts.

When testing hidden classes, the program uses **the counter delta** relative to before each definition, avoiding confusion between an already failed named class and hidden class copies defined from the same bytes.

## 6. Complete Java 17+ Program

Save all the following code to **`HiddenInitConsequences.java`** (UTF-8):

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Objects;

public class HiddenInitConsequences {
    private static int failedRuns;
    private static int healthyRuns;
    private static int directErrorRuns;

    public static void countFailed() { failedRuns++; }
    public static void countHealthy() { healthyRuns++; }
    public static void countDirectError() { directErrorRuns++; }

    public static class FailingTemplate {
        static {
            HiddenInitConsequences.countFailed();
            throwFailure();
        }
        private static void throwFailure() {
            throw new IllegalStateException("broken-init");
        }
        public static String value() { return "UNREACHABLE"; }
    }

    public static class HealthyTemplate {
        static { HiddenInitConsequences.countHealthy(); }
        public static String value() { return "READY"; }
    }

    public static class ErrorTemplate {
        static {
            HiddenInitConsequences.countDirectError();
            throwAnError();
        }
        private static void throwAnError() {
            throw new AssertionError("direct-error");
        }
        public static String value() { return "UNREACHABLE"; }
    }

    private static byte[] resource(String file) throws Exception {
        try (InputStream in = Objects.requireNonNull(
                HiddenInitConsequences.class.getResourceAsStream(file))) {
            return in.readAllBytes();
        }
    }

    private static String kind(Throwable failure) {
        return failure.getClass().getSimpleName();
    }

    public static void main(String[] args) throws Throwable {
        try {
            FailingTemplate.value();
        } catch (ExceptionInInitializerError error) {
            System.out.println("namedFirst=" + kind(error));
            System.out.println("namedCause=" + kind(error.getCause()));
        }
        try {
            FailingTemplate.value();
        } catch (NoClassDefFoundError error) {
            System.out.println("namedLater=" + kind(error));
        }
        System.out.println("namedInitRuns=" + failedRuns);

        MethodHandles.Lookup owner = MethodHandles.lookup();
        byte[] brokenBytes = resource("HiddenInitConsequences$FailingTemplate.class");
        int before = failedRuns;
        MethodHandles.Lookup deferred = owner.defineHiddenClass(brokenBytes, false);
        System.out.println("deferredNoInit=" + (failedRuns == before));
        MethodHandle call = deferred.findStatic(
                deferred.lookupClass(), "value", MethodType.methodType(String.class));
        System.out.println("handleNoInit=" + (failedRuns == before));
        try {
            String unused = (String) call.invokeExact();
        } catch (ExceptionInInitializerError error) {
            System.out.println("hiddenFirst=" + kind(error));
            System.out.println("hiddenCause=" + kind(error.getCause()));
        }
        try {
            String unused = (String) call.invokeExact();
        } catch (NoClassDefFoundError error) {
            System.out.println("hiddenLater=" + kind(error));
        }
        System.out.println("hiddenInitRuns=" + (failedRuns - before));
        try {
            deferred.ensureInitialized(deferred.lookupClass());
        } catch (NoClassDefFoundError error) {
            System.out.println("ensureLater=" + kind(error));
        }

        before = failedRuns;
        try {
            owner.defineHiddenClass(brokenBytes, true);
        } catch (ExceptionInInitializerError error) {
            System.out.println("eagerFirst=" + kind(error));
        }
        System.out.println("eagerInitRuns=" + (failedRuns - before));

        before = failedRuns;
        MethodHandles.Lookup distinct = owner.defineHiddenClass(brokenBytes, false);
        try {
            distinct.ensureInitialized(distinct.lookupClass());
        } catch (ExceptionInInitializerError error) {
            System.out.println("distinctFirst=" + kind(error));
        }
        System.out.println("distinctInitRuns=" + (failedRuns - before));

        byte[] healthyBytes = resource("HiddenInitConsequences$HealthyTemplate.class");
        before = healthyRuns;
        MethodHandles.Lookup healthy = owner.defineHiddenClass(healthyBytes, false);
        MethodHandle ok = healthy.findStatic(
                healthy.lookupClass(), "value", MethodType.methodType(String.class));
        System.out.println("healthyBefore=" + (healthyRuns == before));
        System.out.println("healthyFirst=" + (String) ok.invokeExact());
        System.out.println("healthyAgain=" + (String) ok.invokeExact());
        System.out.println("healthyInitRuns=" + (healthyRuns - before));

        byte[] errorBytes = resource("HiddenInitConsequences$ErrorTemplate.class");
        before = directErrorRuns;
        MethodHandles.Lookup directly = owner.defineHiddenClass(errorBytes, false);
        try {
            directly.ensureInitialized(directly.lookupClass());
        } catch (AssertionError error) {
            System.out.println("errorFirst=" + kind(error));
        }
        try {
            directly.ensureInitialized(directly.lookupClass());
        } catch (NoClassDefFoundError error) {
            System.out.println("errorLater=" + kind(error));
        }
        System.out.println("errorInitRuns=" + (directErrorRuns - before));
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac --release 17 -encoding UTF-8 HiddenInitConsequences.java
java HiddenInitConsequences
~~~

`javac` creates `HiddenInitConsequences.class` and three files `HiddenInitConsequences$FailingTemplate.class`, `HiddenInitConsequences$HealthyTemplate.class`, and `HiddenInitConsequences$ErrorTemplate.class` in the same directory. For `resource(...)` to work, those class files must remain on the classpath when running.

**Exact stdout output** (compiled at Java 17 level and run on a modern JDK):

~~~text
namedFirst=ExceptionInInitializerError
namedCause=IllegalStateException
namedLater=NoClassDefFoundError
namedInitRuns=1
deferredNoInit=true
handleNoInit=true
hiddenFirst=ExceptionInInitializerError
hiddenCause=IllegalStateException
hiddenLater=NoClassDefFoundError
hiddenInitRuns=1
ensureLater=NoClassDefFoundError
eagerFirst=ExceptionInInitializerError
eagerInitRuns=1
distinctFirst=ExceptionInInitializerError
distinctInitRuns=1
healthyBefore=true
healthyFirst=READY
healthyAgain=READY
healthyInitRuns=1
errorFirst=AssertionError
errorLater=NoClassDefFoundError
errorInitRuns=1
~~~

Reading the output in order:

- **`namedFirst` / `namedLater`:** the named class fails initialization first, then becomes erroneous; `namedInitRuns=1` confirms no retry occurs.
- **`deferredNoInit=true` / `handleNoInit=true`:** defining the hidden class with `false` and creating a static `MethodHandle` did not trigger the initializer in this program.
- **`hiddenFirst` / `hiddenLater` / `ensureLater`:** the first `invoke` throws `ExceptionInInitializerError` with cause `IllegalStateException`; the subsequent `invoke` and `ensureInitialized` on the same class throw `NoClassDefFoundError`.
- **`eagerFirst`:** with `true`, the error occurs directly inside `defineHiddenClass`, before returning a lookup.
- **`distinctFirst`:** a new hidden class from the same bytes has its own independent first initialization; `distinctInitRuns=1` does not mean the old broken hidden class was reused.
- **`healthyFirst` / `healthyAgain`:** both return `READY`, yet `healthyInitRuns=1`.
- **`errorFirst=AssertionError`:** the original `Error` propagates directly, and `errorLater=NoClassDefFoundError` follows on the next attempt; `errorInitRuns=1`.

The program prints **the exception class simple name** via `getClass().getSimpleName()` instead of comparing full `getMessage()` strings or stack traces. Hidden class names include a JVM-generated suffix; `NoClassDefFoundError` messages and some identifying details of hidden classes **are not stable for strict test assertions**.

## 7. Consequences for Class Reuse and Multithreading

### Cannot Re-Run the Initializer of an Erroneous `Class`

After `<clinit>` fails, further uses of **that same class** cannot revert the class to uninitialized. Operations such as calling a static method again, re-invoking a handle, or calling `ensureInitialized` will fail per JVM rules.

**Do not write a loop** catching `ExceptionInInitializerError` and calling the broken class again expecting `<clinit>` to make another attempt. You must fix the **root cause**, such as invalid configuration, a missing configuration file, bad initialization data, or a failed dependency. Then, if the architecture allows, you can create a **new class definition** (another hidden class or another class loader), though that is a **new class with a new identity**, not a recovery of the failed `Class` object.

### Initialization Synchronization Across Threads

The JVM synchronizes class initialization according to JLS `12.4.2`. When multiple threads simultaneously request initialization of a `Class`, they do not freely run `<clinit>` multiple times in parallel. One thread performs initialization while the others wait per the rules. If initialization fails, the class becomes erroneous.

In multithreaded tests, **do not assume a particular thread will always be the one observing the first initialization error**, since scheduling can vary. Instead, verify the actual number of initializer runs, appropriate exception types, and state consistency after all threads complete.

### `NoClassDefFoundError` Does Not Always Mean a Missing Class File

`NoClassDefFoundError` can report a missing required definition **or** a class in the erroneous state after a failed initialization. When debugging, always read the **first error** and `ExceptionInInitializerError.getCause()`; looking only at `NoClassDefFoundError` from later uses often leads to misdiagnosing a missing JAR or classpath issue.

`ClassNotFoundException` when attempting to load a class by name is a different situation. Nor can hidden classes be looked up by ordinary binary name through `Class.forName(String)`; a framework must retain the `Class<?>`, `Lookup`, or `MethodHandle`s it received.

## 8. Notes for Code-Generation Systems

| Decision | Current recommendation |
| --- | --- |
| Choosing `initialize=false` vs. `true` | `false` defers initialization until needed; `true` checks/initializes early at the `defineHiddenClass` boundary. Choose based on when you want failures and side effects to appear. |
| Distinguishing class-file errors from initializer errors | `ClassFormatError`, `VerifyError`, and access/package errors during definition are distinct from `ExceptionInInitializerError` caused by `<clinit>`. |
| Diagnostic logging | Log the **first error** and cause; do not save only the subsequent `NoClassDefFoundError`. |
| Untrusted bytecode | Hidden classes are **not a sandbox**. Do not define/initialize untrusted bytecode using a privileged `Lookup`. |
| Recovery | Fix the cause and create a new class when truly appropriate; do not retry `<clinit>` on the same `Class`. |
| Testing | Test both **first and subsequent uses**, direct `Error` failure paths, single-run success, and creating a new hidden class. |
| Retaining references to hidden classes | Use the obtained `Lookup.lookupClass()` or `MethodHandle`; do not depend on JVM-generated suffixed names. |

**Caution:** `ClassOption.NESTMATE` governs nest relationships and private access; `ClassOption.STRONG` affects hidden-class lifetime. **Neither option repairs broken `<clinit>` logic.** Nor should application logic abuse `catch (Throwable)` to silently ignore initialization failures; the study program uses specific `catch` branches solely to demonstrate behavior.

## 9. Common Misconceptions

| Misconception | Fact |
| --- | --- |
| An `ExceptionInInitializerError` means the class file is corrupted | The class file can be valid; the failure occurred during **initialization**, not necessarily linking. |
| Subsequent uses will rethrow the original `IllegalStateException` | The same erroneous class will report `NoClassDefFoundError` when initialization is needed. |
| Catching the error and calling again makes the `static` initializer re-run | The JVM does not re-initialize **the same broken class**. |
| Every initialization error is wrapped | If the cause is already an `Error`, it can propagate directly. |
| `defineHiddenClass(bytes, false)` never initializes | It only defers; `MethodHandle` invocation or `ensureInitialized` can still trigger it. |
| Two hidden classes generated from the same `byte[]` share error state | Each hidden class definition has its own identity and initialization state. |
| `NoClassDefFoundError` only happens when a `.class` file is missing | It is also the standard error when a class is already in the erroneous state. |
| Asserting exact `getMessage()` of a hidden class is stable across all JDKs | Name suffixes and messages can vary; checking exception types, causes, and counters is more reliable. |

## 10. Checklist and References

Before deploying or testing a hidden class with an initializer, determine **where errors will surface** (during `defineHiddenClass(true)`, during `ensureInitialized`, or at first invocation); inspect the cause of `ExceptionInInitializerError`, verify `NoClassDefFoundError` on subsequent uses, track `<clinit>` execution counts, and avoid confusing **same bytes** with **same class**.

Authoritative references still in force:

- [Java Language Specification SE 26 — `12.4.1` When Initialization Occurs](https://docs.oracle.com/javase/specs/jls/se26/html/jls-12.html#jls-12.4.1).
- [Java Language Specification SE 26 — `12.4.2` Detailed Initialization Procedure](https://docs.oracle.com/javase/specs/jls/se26/html/jls-12.html#jls-12.4.2): first error, erroneous state, `NoClassDefFoundError`, and initialization synchronization.
- [Java SE 26 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineHiddenClass` and `ensureInitialized`.
- [Java SE 26 — ExceptionInInitializerError](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ExceptionInInitializerError.html): `getCause()` and cause-wrapping mechanism.
- [JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): official hidden classes feature since Java 15.

**Conclusion:** `ExceptionInInitializerError` typically indicates that **the first initialization attempt failed**; `NoClassDefFoundError` on subsequent uses indicates that **the same class cannot be initialized again**. In Java 15+ hidden-class generation, `initialize` only changes **when initialization occurs**, not the JVM's error-state rules.