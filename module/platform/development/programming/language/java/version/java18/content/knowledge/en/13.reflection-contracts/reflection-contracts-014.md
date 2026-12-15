# Null Receiver, Access Errors, and Class Initialization Errors: Identifying the Exact Failure Stage

> **Scope:** **Reflection Contracts** chapter in the `JAVA_VERSION_JAVA18` module. Java 18 and modern JDKs continue to follow the public contracts of `java.lang.reflect.Method`, `Field`, `Constructor`, `AccessibleObject`, and JVM class initialization rules. This lesson explains how to determine **at which stage an error occurs**: passing a `null` receiver, checking access permissions, class initialization (`<clinit>`), or executing the method/constructor. It uses no internal APIs or obsolete encapsulation-relaxation workarounds.

**Java 18 connection:** JEP 416 reimplemented core reflection on top of Method Handles; this is an implementation change, not a reason for applications to alter how they catch `NullPointerException`, `IllegalAccessException`, `InvocationTargetException`, or `ExceptionInInitializerError` under the API contract. On modern JDKs, rely on official Javadoc instead of assuming details of internal classes implementing reflection.

## 1. Problem: a single reflection call has multiple failure points

In ordinary Java code, the compiler typically checks types and accessibility before running. With reflection, a program can retrieve a `Method` or `Field` at runtime and perform an operation:

~~~java
Method method = targetClass.getDeclaredMethod("process");
Object result = method.invoke(receiver);
~~~

These two lines are **not at the same stage**:

1. `getDeclaredMethod` retrieves method metadata; it does not run the method.
2. `invoke` checks receiver, argument types, and accessibility; for `static` methods, it may trigger class initialization; only then does it run the method body.
3. If the method body throws an error, reflection wraps that throwable in `InvocationTargetException`.

A failed call can stem from input data (`null` receiver), access permission, class initialization state, or an exception from the invoked code itself. Catching generic `Exception` and logging "reflection failed" leaves you unable to know what to fix.

~~~text
Locate class and member
  │   Class.forName / getDeclaredMethod / getDeclaredField
  │
  ├── Metadata does not exist: ClassNotFoundException / NoSuchMethodException / ...
  ▼
Prepare invocation or read/write
  │
  ├── Null receiver for instance member: NullPointerException
  ├── Wrong receiver/argument type: IllegalArgumentException
  └── Insufficient permission: IllegalAccessException
  │
  ▼
Trigger class initialization (when operation requires it)
  │
  └── Static initialization fails: ExceptionInInitializerError
  │
  ▼
Execute method / constructor
  │
  └── Invoked code throws throwable: InvocationTargetException (cause)
~~~

This diagram helps **classify error sources**; it does not promise every JVM checks multiple simultaneous error conditions in this exact order. When testing each contract, keep other conditions valid so the observed failure is unambiguous.

## 2. Null receiver: instance vs. static

Signature of `Method.invoke`:

~~~java
Object invoke(Object obj, Object... args)
        throws IllegalAccessException, InvocationTargetException;
~~~

`obj` is the **receiver**:

- For an **instance method**, `obj` must be an object compatible with the declaring class. If `obj == null`, `Method.invoke` throws `NullPointerException` directly.
- For a **static method**, the receiver **is ignored**; passing `null` is valid and usually the clearest expression.
- If the receiver is non-null yet of the wrong type, `Method.invoke` throws `IllegalArgumentException`.

~~~java
Method instance = Greeter.class.getMethod("greet");
instance.invoke(null);           // NullPointerException
instance.invoke(new Greeter());  // Valid

Method staticMethod = Greeter.class.getMethod("version");
staticMethod.invoke(null);       // Valid for static method
~~~

Similarly for `Field.get(Object)` and `Field.set(Object, Object)`:

| Member | Null receiver | Reason |
|---|---|---|
| Instance `Method.invoke(null)` | `NullPointerException` | Missing object to invoke method on. |
| Static `Method.invoke(null)` | Valid | Receiver is unused. |
| Instance `Field.get(null)` | `NullPointerException` | Missing object holding the field. |
| Instance `Field.set(null, value)` | `NullPointerException` | Missing object whose field is being modified. |
| Static `Field.get(null)` | Valid | Accesses class-level field. |
| Static `Field.set(null, value)` | Valid if field is writable | Receiver unused, though access/`final` may still forbid writing. |

Do not confuse a `null` receiver with **an argument passed to the method**. For example, an instance method taking one `String` parameter can be called with `invoke(receiver, (Object) null)`; here the receiver is still `receiver`, while the passed parameter has value `null`.

### Why does a receiver NPE differ from an NPE inside the method?

Suppose the invoked method contains:

~~~java
public void crash() {
    String input = null;
    System.out.println(input.length());
}
~~~

- `method.invoke(null)` on an instance method: fails **before running the method body**, direct `NullPointerException`.
- `method.invoke(validReceiver)`: method starts running, then `input.length()` causes `NullPointerException`. Reflection **wraps** the throwable in `InvocationTargetException`; `getCause()` is `NullPointerException`.

This is a crucial signal when analyzing logs: the outermost exception class name tells whether the failure occurred before or inside the target call.

## 3. Access: finding a method does not mean you can invoke it

`Class.getDeclaredMethod("secret")` can retrieve metadata for a private method even if the caller lacks permission to invoke it. Likewise, `getDeclaredField` can describe a private field.

~~~java
Method hidden = Vault.class.getDeclaredMethod("secret");

// Obtaining Method does not mean permission to invoke.
hidden.invoke(vault); // Can throw IllegalAccessException.
~~~

For operations such as `Method.invoke`, `Field.get`, `Field.set`, and `Constructor.newInstance`, if Java access checks still apply and the member is inaccessible to the caller, the API throws **`IllegalAccessException`** (a checked exception).

`getDeclaredMethod` differs from `getMethod`:

| Metadata lookup | Returned object | Access check when invoking |
|---|---|---|
| `getMethod(...)` | Public method (including inherited when applicable). | Class/member must still be accessible to caller. |
| `getDeclaredMethod(...)` | Directly declared method, possibly private. | Obtaining metadata does not bypass access checks. |
| `getDeclaredField(...)` | Directly declared field, possibly private. | `Field.get/set` still enforces access checks. |
| `getDeclaredConstructor(...)` | Declared constructor, possibly non-public. | `newInstance` still enforces access checks. |

A `NoSuchMethodException` at the metadata lookup step means **no method matched the name and parameter types**, not `IllegalAccessException`. Do not tweak access permissions when the program is actually looking up the wrong method signature.

### Using `trySetAccessible()` and module boundaries

When there is a legitimate reason to read a non-public member, modern APIs provide:

~~~java
Method hidden = Vault.class.getDeclaredMethod("secret");

if (hidden.trySetAccessible()) {
    // Can attempt invoke after suppressing access checks.
    Object value = hidden.invoke(vault);
} else {
    // Must use public API or appropriate opens configuration.
}
~~~

`trySetAccessible()` returns `false` if suppressing access checks cannot be enabled. `setAccessible(true)`, when it cannot be enabled, throws **`InaccessibleObjectException`** (unchecked).

Key distinctions:

- `IllegalAccessException`: error when **performing** a reflective operation (invoke/get/set/newInstance) without sufficient permission.
- `InaccessibleObjectException`: error when **attempting to enable** `setAccessible(true)` while access restrictions — typically module boundaries — disallow it.
- `trySetAccessible() == false`: checking/attempting to enable access failed, yet **does not** throw `InaccessibleObjectException` for that case.

Do not call `setAccessible(true)` and assume it always works on modern JDKs. JPMS protects private members of packages in named modules that are **not opened** to the calling module.

With two named modules, for example:

~~~java
// module-info.java of module containing model:
module example.model {
    exports example.model.api;
}
~~~

`exports` allows outsiders to use public APIs, and **does not** mean every private method/field can be opened via reflection. If deep reflection is genuinely required for a specific module:

~~~java
module example.model {
    exports example.model.api;
    opens example.model.api to example.consumer;
}
~~~

Open only the necessary package to the identified consumer. Do not use legacy runtime flags to disable encapsulation wholesale, and do not attempt to modify private JDK members when a suitable public API exists.

## 4. Class initialization: distinct from class loading and reading metadata

A class may already be loaded and have a `Class<?>` object yet **not be initialized yet**. Class initialization includes executing static field initializers and static initializers (`<clinit>`).

These two calls have different meanings:

~~~java
// Load only, do not request running static initializers:
Class<?> type = Class.forName(
        "example.BrokenService",
        false,
        Thread.currentThread().getContextClassLoader());

// Single-argument form requests class initialization:
Class<?> initialized = Class.forName("example.BrokenService");
~~~

In practice, prefer passing an explicit class loader of the program rather than assuming the thread context class loader is always right.

Metadata-reading operations such as `Class.getDeclaredMethod` or `getDeclaredField` **do not execute** methods themselves and do not require class initialization merely to inspect information. However, the following operations can trigger initialization if the class is not yet initialized:

- `Method.invoke(null, ...)` on a **static method**.
- `Field.get(null)` or `Field.set(null, value)` on a **static field**.
- `Constructor.newInstance(...)` when actually instantiating.
- `Class.forName(String)` overload requesting initialization.

With an already-constructed instance object, the declaring class has typically already been initialized earlier; do not use an instance method as the primary example to demonstrate first-time class initialization.

### When a static initializer throws an error

~~~java
class BrokenService {
    static final int CONFIG = loadConfig();

    private static int loadConfig() {
        throw new IllegalStateException("CONFIG_INIT_FAILED");
    }

    public static int readConfig() {
        return CONFIG;
    }
}
~~~

If reflection triggers initialization of `BrokenService`:

1. `loadConfig()` throws a runtime exception.
2. The failed initialization attempt is reported via **`ExceptionInInitializerError`** (an `Error`, not a normal `Exception`).
3. The class is marked **erroneous** in that class loader. Subsequent attempts to use the failed-to-initialize class typically lead to **`NoClassDefFoundError`** indicating the class could not be initialized.

**Do not retry indefinitely on the same `Class<?>`** after class initialization has failed. Fix the configuration/dependency and launch a fresh JVM in testing to verify clean initialization. Nor should you catch generic `Exception` and assume it covers `ExceptionInInitializerError`, since it is an `Error`.

### Distinguishing `ExceptionInInitializerError` and `InvocationTargetException`

The two errors indicate two different stages:

| Exception | Typically occurs when | Investigation hint |
|---|---|---|
| `ExceptionInInitializerError` | JVM is initializing the declaring class; static initialization fails. | Inspect static fields, static blocks, and `getCause()`. |
| `InvocationTargetException` | Method/constructor **was invoked**, target code threw a throwable. | Inspect `getCause()` or `getTargetException()`. |
| `NoClassDefFoundError` after failed initialization | JVM attempts to reuse a class in erroneous state. | Trace back to the first `<clinit>` failure in logs; do not assume missing JAR if cause is init failure. |

`NoClassDefFoundError` can also stem from linking/classpath issues, so examine the message and cause chain before concluding. Do not infer every `NoClassDefFoundError` comes from static initialization.

## 5. Java 18+ example: verifying each stage separately

The example below keeps all classes in **one source file** so it runs on JDK 18+ without Gradle, external libraries, module descriptors, or altered JVM flags. Error cases are intentionally independent of environment:

- Public instance method/field + null receiver → direct `NullPointerException`.
- Public static method/field + null receiver → valid.
- Private method in a top-level class **in a different nest** → `IllegalAccessException`.
- Method body throws NPE → `InvocationTargetException` with cause NPE.
- `Class.forName(..., false, ...)` and `getDeclaredMethod` → only fetches class/metadata.
- Invoking static method of a class with broken static initializer → `ExceptionInInitializerError`; next attempt → `NoClassDefFoundError`.

Save as `ReflectionFailureStages.java`:

~~~java
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

public final class ReflectionFailureStages {
    public static final class PublicTarget {
        public int score = 41;
        public static int total = 7;

        public String greet() {
            return "hello";
        }

        public static String version() {
            return "v1";
        }

        public void throwInside() {
            String value = null;
            System.out.println(value.length());
        }
    }

    @FunctionalInterface
    interface Operation {
        void run() throws Throwable;
    }

    // Use catch(Throwable) only in test harness to catch Errors too.
    private static void expect(
            String label,
            Class<? extends Throwable> expected,
            Operation operation) {
        try {
            operation.run();
            throw new AssertionError("Expected " + expected.getName());
        } catch (Throwable failure) {
            if (!expected.isInstance(failure)) {
                throw new AssertionError(
                        label + " got unexpected failure", failure);
            }
            System.out.println(label + ": "
                    + failure.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) throws Exception {
        Method greet = PublicTarget.class.getMethod("greet");
        Field score = PublicTarget.class.getField("score");

        expect("INSTANCE_METHOD_NULL", NullPointerException.class,
                () -> greet.invoke(null));

        expect("INSTANCE_FIELD_NULL", NullPointerException.class,
                () -> score.get(null));

        Method version = PublicTarget.class.getMethod("version");
        Field total = PublicTarget.class.getField("total");

        System.out.println("STATIC_METHOD_NULL: "
                + version.invoke(null));
        System.out.println("STATIC_FIELD_NULL: " + total.get(null));

        Method throwInside = PublicTarget.class.getMethod("throwInside");
        try {
            throwInside.invoke(new PublicTarget());
            throw new AssertionError("Expected target failure");
        } catch (InvocationTargetException wrapper) {
            if (!(wrapper.getCause() instanceof NullPointerException)) {
                throw new AssertionError("Wrong target exception", wrapper);
            }
            System.out.println("TARGET_BODY: InvocationTargetException"
                    + " -> NullPointerException");
        }

        Method secret = PrivateVault.class.getDeclaredMethod("secret");
        expect("ACCESS_CHECK", IllegalAccessException.class,
                () -> secret.invoke(new PrivateVault()));

        // Within the same unnamed module, access check can be suppressed.
        if (!secret.trySetAccessible()) {
            throw new AssertionError("Unexpected access restriction");
        }
        System.out.println("ACCESS_ENABLED: "
                + secret.invoke(new PrivateVault()));

        // false: load class only, do not run <clinit>.
        Class<?> broken = Class.forName(
                "BrokenInitialization",
                false,
                ReflectionFailureStages.class.getClassLoader());

        Method read = broken.getDeclaredMethod("read");
        System.out.println("METADATA_READY: " + read.getName());

        expect("FIRST_STATIC_INVOKE",
                ExceptionInInitializerError.class,
                () -> read.invoke(null));

        expect("SECOND_STATIC_INVOKE",
                NoClassDefFoundError.class,
                () -> read.invoke(null));
    }
}

// Separate top-level class: not a nestmate of ReflectionFailureStages.
class PrivateVault {
    private String secret() {
        return "classified";
    }
}

// Not initialized until a static method is actually invoked.
class BrokenInitialization {
    private static int value = initialize();

    private static int initialize() {
        throw new IllegalStateException("BROKEN_CLINIT");
    }

    public static int read() {
        return value;
    }
}
~~~

Compile and run (fresh JVM):

~~~shell
javac ReflectionFailureStages.java
java ReflectionFailureStages
~~~

Expected output:

~~~text
INSTANCE_METHOD_NULL: NullPointerException
INSTANCE_FIELD_NULL: NullPointerException
STATIC_METHOD_NULL: v1
STATIC_FIELD_NULL: 7
TARGET_BODY: InvocationTargetException -> NullPointerException
ACCESS_CHECK: IllegalAccessException
ACCESS_ENABLED: classified
METADATA_READY: read
FIRST_STATIC_INVOKE: ExceptionInInitializerError
SECOND_STATIC_INVOKE: NoClassDefFoundError
~~~

**Verification point:** `PrivateVault` is a separate top-level class, not a nested class of `ReflectionFailureStages`. If `PrivateVault` were placed as a nested class in the same nest, modern Java nestmate private access rules would keep the `IllegalAccessException` case from firing. The example intentionally separates nests to make the access-check test deterministic.

Also note `trySetAccessible()` succeeds here because the example runs in the same unnamed module. When moving to two named modules where the package is not `opens`-ed, it can return `false`; that should be tested separately in an actual module environment.

## 6. `Constructor.newInstance`: errors in `<clinit>` vs. errors in constructor body

`Constructor<T>.newInstance(Object... initargs)` has no receiver because it **creates a new instance**. Nevertheless, it is still subject to access checks, parameter checks, and initialization.

~~~java
Constructor<Widget> ctor = Widget.class.getDeclaredConstructor();
Widget widget = ctor.newInstance();
~~~

Distinguish:

| Stage | Example | Error to identify |
|---|---|---|
| Lookup constructor | `getDeclaredConstructor(int.class)` when no such signature exists. | `NoSuchMethodException` |
| Access check | Private constructor not permitted to be used. | `IllegalAccessException` |
| Argument check | Wrong argument count or types. | `IllegalArgumentException` |
| Initialize declaring class | `Widget` static initializer fails. | `ExceptionInInitializerError` |
| Execute constructor body | Constructor runs and throws exception. | `InvocationTargetException`, cause is throwable from body. |

Illustrative pattern separating constructor body from initialization:

~~~java
class ConstructorThrows {
    ConstructorThrows() {
        throw new IllegalStateException("CTOR_BODY_FAILED");
    }
}

// If this code is in the same package and has access:
var ctor = ConstructorThrows.class.getDeclaredConstructor();

try {
    ctor.newInstance();
} catch (InvocationTargetException ex) {
    System.out.println(ex.getCause().getMessage());
    // CTOR_BODY_FAILED
}
~~~

In the example above, the constructor code **did begin executing**; that is not `<clinit>` failing. To test a class initialization error, use another class whose static initializer throws and run in a fresh JVM.

Avoid `Class.newInstance()` as it is **deprecated** and has a different exception contract; today use `getDeclaredConstructor().newInstance()`.

## 7. Analyzing logs by "failure stage"

When receiving a runtime error from reflection, trace these questions in order:

| Question | Evidence to check | Appropriate action |
|---|---|---|
| Was the right class/member found? | `ClassNotFoundException`, `NoSuchMethodException`, `NoSuchFieldException`. | Check full name, parameter type signature, class loader. |
| Was the receiver appropriate? | Direct `NullPointerException` at `invoke/get/set`; `IllegalArgumentException` if wrong type. | Create right class instance, pass proper receiver and args. |
| Did caller have permission? | `IllegalAccessException` at invoke/get/set/newInstance. | Use public API or grant access per module policy. |
| Did it try to bypass encapsulation? | `InaccessibleObjectException` at `setAccessible(true)` or `trySetAccessible() == false`. | Consider scoped `opens`; avoid relying on private APIs. |
| Was the class initializing? | `ExceptionInInitializerError`, possibly followed by `NoClassDefFoundError`. | Inspect first root cause in static initializer, fix config/dependencies, and run fresh. |
| Had the method/constructor started running? | `InvocationTargetException.getCause()`. | Investigate logic inside target code. |

Do not catch every `Throwable` in production and return `null` or a default value. An `Error` from class initialization usually indicates a state that cannot proceed normally in the current class loader. In test code, catching `Throwable` intentionally for observation is fine, provided scope is bounded and reported accurately.

### Common confusion: same name `NullPointerException`

The example above has two NPEs:

- `INSTANCE_METHOD_NULL: NullPointerException` — **null receiver**, no method body ran.
- `TARGET_BODY: InvocationTargetException -> NullPointerException` — **valid receiver**, NPE came from the method body.

If you log only `getCause()` without logging the wrapper and invocation stage, the two cases can be confused. Conversely, logging only the outer `InvocationTargetException` without inspecting the cause is not enough to diagnose business-logic errors.

### Common confusion: `IllegalAccessException` vs. `InaccessibleObjectException`

- `IllegalAccessException` comes from an execution call that fails access checks.
- `InaccessibleObjectException` comes from a request to enable `setAccessible(true)` rejected by JPMS.
- `trySetAccessible()` can return `false` to let the application take an alternate path.

Not every private member is denied: permission depends on module, package, nestmate, caller, and how the member is declared.

## 8. Practical verification: test case matrix

| Case | Isolated condition | Expected result |
|---|---|---|
| Instance method, null receiver | Public method, right argument count. | Direct `NullPointerException`. |
| Static method, null receiver | Public static method, class init succeeds. | Succeeds. |
| Instance field, null receiver | Public field, right field type. | Direct `NullPointerException`. |
| Static field, null receiver | Public static field, class init succeeds. | Succeeds. |
| Wrong receiver type | Instance method of class A, passing instance of B. | `IllegalArgumentException`. |
| Private method outside nest | Without calling `trySetAccessible` before invoke. | `IllegalAccessException`. |
| Private method in unnamed module | Enable `trySetAccessible` if policy permits. | Can succeed; demo illustration. |
| Private member of unopened named module | Caller belongs to a different module. | `trySetAccessible` false or `setAccessible(true)` throws `InaccessibleObjectException`. |
| Target method throws NPE | Valid receiver, method body causes NPE. | `InvocationTargetException`, cause NPE. |
| Fetch only metadata of broken class | `Class.forName(..., false, loader)` + `getDeclaredMethod`. | Does not trigger static initialization. |
| First invoke of static method on broken class | Static initializer throws unchecked exception. | `ExceptionInInitializerError`. |
| Subsequent reuse of broken class | Same ClassLoader/JVM. | `NoClassDefFoundError`. |
| Constructor body throws exception | Class init normal. | `InvocationTargetException`, cause from constructor. |

Prefer **one error condition per case**. Do not combine a null receiver, private method, wrong arguments, and broken static initializer and try to infer which exception the JVM must pick first. A good test validates its own input assumptions clearly.

For static initialization errors, run in a fresh JVM to reproduce the **first-time** case. Within the same class loader, a class that failed initialization cannot be treated as "never ran `<clinit>`."

## 9. Practice fixing errors by category

### Receiver errors

- Check `Modifier.isStatic(method.getModifiers())` or `Modifier.isStatic(field.getModifiers())`.
- For instance members, pass a valid non-null object.
- For static members, pass `null` to show no receiver is needed.
- Check argument types/arity separately from receiver checks.

~~~java
boolean isStatic = java.lang.reflect.Modifier.isStatic(
        method.getModifiers());
Object receiver = isStatic ? null : targetInstance;
Object result = method.invoke(receiver, arguments);
~~~

If `targetInstance` may be null for an instance method, check early to produce a clearer error message.

### Access errors

- Prefer public APIs and declare types/methods/fields with appropriate visibility.
- When reflection into another named module's package is needed, consider intentionally adding `opens package.name to consumer.module`.
- Use `trySetAccessible()` to check, without relying on `setAccessible(true)` as a guarantee.
- Do not access private internal JDK APIs for functionality that already has a public API.

### Class initialization errors

- Inspect `ExceptionInInitializerError.getCause()` for errors from `<clinit>`.
- Find static field initializers, static blocks, and dependencies they call.
- Distinguish initial class initialization failures from `NoClassDefFoundError` on subsequent attempts.
- Fix configuration or the underlying error and restart with a fresh JVM; do not merely retry the reflection call in an already-erroneous class loader.

### Errors inside target code

- Catch `InvocationTargetException` at the reflection boundary.
- Inspect `getCause()`; it may be a checked exception, runtime exception, or error thrown by target code.
- Decide handling policy per the application contract; do not turn every cause into a reflection `IllegalAccessException` or `NullPointerException`.

## 10. Self-check questions

1. Why does `Method.invoke(null)` on an instance method throw NPE, whereas on a static method it can succeed?
2. What does `Field.get(null)` mean for a static field?
3. Does succeeding with `getDeclaredMethod("secret")` imply permission to call the private method?
4. At which stage do `IllegalAccessException` and `InaccessibleObjectException` differ?
5. Why is `exports` in JPMS not equivalent to `opens` for deep reflection?
6. How does `Class.forName("Broken", false, loader)` differ from `Class.forName("Broken")`?
7. Why can the first class initialization throw `ExceptionInInitializerError`, while the next attempt throws `NoClassDefFoundError`?
8. Why is an NPE from a method body wrapped in `InvocationTargetException`, whereas an NPE from a null receiver is not wrapped?
9. What error does `Constructor.newInstance` throw when the constructor body throws an exception? What when static initialization fails?
10. Why can placing a private test class as a nested class in the same nest break an `IllegalAccessException` test on modern JDKs?

**Remember:** Analyze reflection by **stage** rather than looking only at exception names: **null receiver** on an instance member → direct `NullPointerException`; **insufficient permission to execute** → `IllegalAccessException`; **unable to enable deep reflection** → `InaccessibleObjectException` or `trySetAccessible() == false`; **static initialization failure** → `ExceptionInInitializerError`, followed potentially by `NoClassDefFoundError`; **invoked code throws** → `InvocationTargetException` with original cause. These contracts are longstanding in Java and remain in force on modern JDKs.

## Official references

- [OpenJDK JEP 416 – Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).
- [Java SE 26: `java.lang.reflect.Method` – `invoke`, receiver, and initialization errors](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Method.html).
- [Java SE 26: `java.lang.reflect.Field` – `get/set`, access permissions, and class initialization](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Field.html).
- [Java SE 26: `java.lang.reflect.Constructor` – `newInstance`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Constructor.html).
- [Java SE 26: `java.lang.reflect.AccessibleObject` – `trySetAccessible` and JPMS](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html).
- [Java SE 26: `java.lang.Class` – `forName` and metadata lookup](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html).
- [Java SE 26: `ExceptionInInitializerError` – static initialization errors](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ExceptionInInitializerError.html).
- [Java Language Specification, Chapter 12 – Execution: Initialization of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se26/html/jls-12.html).
