# Distinguishing Pre-Existing APIs from Changes Introduced in Java 18, Especially MethodHandle

> **Chapter:** Scope and Foundations  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Goal:** Clearly identify **when** an API was introduced, which behaviors **actually changed starting in Java 18**, and what remains **guaranteed by the API specification** on modern JDKs. The focus is on `MethodHandle`, `MethodHandles.Lookup`, and **core reflection using method handles internally**.

## 1. Why Distinguish API Origin from Change Timing?

When reading Java 18 documentation, the following two statements look similar but describe different things:

- "`MethodHandle` was introduced in Java 18." → **False.** `java.lang.invoke.MethodHandle` has existed since **Java 7**.
- "Java 18 changed how the JDK implements core reflection to use method handles." → **True.** This is **JEP 416**.

The distinction has practical significance. Code using `MethodHandles.lookup().findVirtual(...)` is not proof that an application requires Java 18: that API already existed earlier. Conversely, code using only `java.lang.reflect.Method.invoke(...)` can run through the execution path reimplemented in Java 18 without **changing a single line of source code**.

When analyzing platform changes, separate them into three layers:

1. **Public API:** Class names, methods, signatures, error contracts, access permissions; verifiable via Javadoc and `Since` tags.
2. **New default behavior or capability:** For example, Java 18 standardizes the default charset to UTF-8 (JEP 400) or adds a name-resolution SPI (JEP 418).
3. **How the JDK implements an API:** For example, Java 18 replaces the core of reflection using method handles (JEP 416). This layer can change without programs changing their API usage.

**Rule when upgrading JDKs:** Prioritize specified public contracts and verify on the running JDK version. Do not tie application correctness to internal class names, JIT strategies, or point-in-time benchmark numbers.

## 2. Timeline Map: What Already Existed vs. What Actually Came from Java 18?

| Component | Existed before Java 18? | What did Java 18 change? | Proper understanding on modern JDKs |
|---|---|---|---|
| `java.lang.reflect.Method`, `Field`, `Constructor` | Yes; core reflection appeared in the earliest JDKs, `Method` has `Since: 1.1` | **JEP 416** changed core reflection's execution mechanism | Continue using reflection APIs normally, following the specification |
| `java.lang.invoke.MethodHandle`, `MethodType`, `MethodHandles` | Yes; **Java 7** | Not a new API created by JEP 416 | Used to represent, invoke, and transform dynamically typed operations |
| JVM `invokedynamic` | Yes; **Java 7** | Not re-introduced by Java 18 | JVM dynamic call-site linkage mechanism, related to method handles |
| `VarHandle` | Yes; **Java 9** | Not part of JEP 416 | API for variable access with specific access modes and memory ordering |
| `MethodHandles.privateLookupIn(...)` | Yes; **Java 9** | Not a new API of Java 18 | Still subject to access conditions, especially `opens` in JPMS |
| JPMS (`module-info.java`, `exports`, `opens`) | Yes; **Java 9** | JEP 416 did not remove module constraints | Both reflection and method handles must respect encapsulation |
| UTF-8 default charset | UTF-8 APIs existed before Java 18, but default charset depended on environment | **JEP 400** changed the default value in specified cases | Distinguish the default charset from `StandardCharsets.UTF_8` |
| `jwebserver` / `SimpleFileServer` | Not in the JDK before 18 | **JEP 408** introduced the simple static web server tool and API | Can be used to preview static content during development |
| Javadoc `{@snippet}` | Not in the standard doclet before 18 | **JEP 413** added the snippet tag | Produces clearer documentation examples; still requires separate testing |
| `InetAddressResolverProvider` | Did not exist before 18 | **JEP 418** added the name-resolution SPI to Java SE | Enables installing a custom JVM-wide resolver |

This table uses **representative class/capability milestones** and does not assume every method in a class appeared at the same time. Check `Since` on **each member** when determining a codebase's minimum JDK level.

### Version Milestone View

~~~text
Java 1.1      Java 7                 Java 9                 Java 18                 Java 22+
   |             |                      |                       |                        |
Reflection    MethodHandle,          VarHandle,             JEP 416: core           Removed the
Method        MethodType,            JPMS,                  reflection uses         old JDK core
              MethodHandles,         privateLookupIn        method handles          reflection
              invokedynamic                                 internally              implementation
                                                               |
                                                    JEP 400/408/413/418
                                                    bring other changes
~~~

Starting in **JDK 22**, the old core reflection implementation was removed. The flag `-Djdk.reflect.useDirectMethodHandle=false`, once mentioned during the Java 18 era to revert to the old mechanism, **no longer has any effect as of JDK 22**. Therefore, do not include this flag in configurations or troubleshooting guides for modern JDKs. This is an example of separating **historical options** from **still-supported behavior**.

## 3. What Is a `MethodHandle` Really? (An API Since Java 7)

A `MethodHandle` is an executable reference to an operation: invoking a method, instantiating an object, accessing a field, or an operation transformed from other handles. Every handle has a **`MethodType`** describing its **return type** and **parameter types**, including the receiver parameter for instance methods.

Example method:

~~~java
public String greet(String name) {
    return "Xin chào, " + name;
}
~~~

A handle looked up with `findVirtual` can have the type:

~~~text
(Greeter, String)String
   |        |        |
receiver  param   return type
~~~

While the declared Java method has only one `String` parameter, an instance-method handle includes the receiver as its first parameter.

### 3.1. Three Core Pre-Existing APIs

| API | Responsibility | What to verify |
|---|---|---|
| `MethodHandles.lookup()` | Creates a `Lookup` bound to the caller's access context | Does not mean "permission to see every private member" |
| `Lookup.findStatic`, `findVirtual`, `findConstructor` | Finds a handle to a member with a specific signature | Name, parameter types, return type, and access rights |
| `MethodType.methodType(...)` | Describes a handle's invocation type | Signature must match; primitive `int` differs from `Integer` |
| `MethodHandle.type()` | Reads the `MethodType` of a created handle | Receiver may be the first parameter |
| `invokeExact(...)` | Invokes with an exact matching descriptor | Checks both parameter types **and return type** at the call site |
| `invoke(...)` | Invokes with type conversions permitted by `asType` | Not every conversion is valid |
| `asType(...)`, `bindTo(...)` | Creates a new handle via adaptation or receiver binding | Does not automatically elevate access rights |

`MethodHandle` is an immutable object, but **the method or data it references can mutate state**. Do not infer "immutable handle" means "side-effect-free call."

### 3.2. Runnable Example: Same Method, Three Invocation Paths

Save the following code in `InvocationPaths.java`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Method;

public class InvocationPaths {
    public static class Greeter {
        public String greet(String name) {
            return "Xin chào, " + name;
        }
    }

    public static void main(String[] args) throws Throwable {
        Greeter receiver = new Greeter();

        // Path 1: ordinary Java call.
        String normal = receiver.greet("An");

        // Path 2: reflection API existing prior to Java 18.
        Method reflected = Greeter.class.getMethod("greet", String.class);
        String throughReflection = (String) reflected.invoke(receiver, "An");

        // Path 3: MethodHandle existing since Java 7.
        MethodType declaredType =
                MethodType.methodType(String.class, String.class);
        MethodHandle handle = MethodHandles.lookup().findVirtual(
                Greeter.class, "greet", declaredType);

        System.out.println(handle.type());
        // (Greeter,String)String

        String throughHandle =
                (String) handle.invokeExact(receiver, "An");

        if (!normal.equals(throughReflection)
                || !normal.equals(throughHandle)) {
            throw new AssertionError("Inconsistent results");
        }
        System.out.println(throughHandle);
    }
}
~~~

Compile and run with JDK 18 or later:

~~~shell
javac -encoding UTF-8 InvocationPaths.java
java InvocationPaths
~~~

`handle.type()` shows the runtime signature of the handle. All three paths can produce `Xin chào, An`.

**Key point:** Whether the program runs on Java 17 or a modern JDK, *the syntax* of reflection and method handle calls was not suddenly invented in Java 18. JEP 416 changed the implementation that reflection calls go through **when running on a JDK with that change**.

### 3.3. Converting From Reflection to MethodHandle Using an Existing API

You do not necessarily have to look up a method again by name and `MethodType`. `Lookup.unreflect(Method)` converts a `Method` into a handle when access permissions allow:

~~~java
Method method = Greeter.class.getMethod("greet", String.class);
MethodHandle handle = MethodHandles.lookup().unreflect(method);

// An instance handle's type still includes the receiver:
System.out.println(handle.type()); // (Greeter,String)String

String result = (String) handle.invokeExact(new Greeter(), "Bình");
System.out.println(result); // Xin chào, Bình
~~~

The snippet above can be placed **inside the `main` method of `InvocationPaths`** from the previous example, where `Greeter` is already defined and the required types are imported. `unreflect` is an **older API**, not a name for JEP 416. This API still performs appropriate access checks; it does not automatically open private members of other modules.

## 4. Why Is `invokeExact` Different from `Method.invoke`?

Consider an object providing arithmetic:

~~~java
public static class Calculator {
    public int plus(int a, int b) {
        return a + b;
    }
}
~~~

With `findVirtual(Calculator.class, "plus", MethodType.methodType(int.class, int.class, int.class))`, the handle type is:

~~~text
(Calculator,int,int)int
~~~

It accepts a `Calculator` receiver, two `int`s, and returns an `int`.

### 4.1. The Return Type Is Also Part of the Signature

~~~java
MethodHandle h = MethodHandles.lookup().findVirtual(
        Calculator.class, "plus",
        MethodType.methodType(int.class, int.class, int.class));

Calculator calculator = new Calculator();

// Correct: the call site is (Calculator,int,int)int.
int correct = (int) h.invokeExact(calculator, 2, 3);

// Wrong: the call site requests long instead of int.
try {
    long wrong = (long) h.invokeExact(calculator, 2, 3);
    throw new AssertionError("Should not reach here: " + wrong);
} catch (java.lang.invoke.WrongMethodTypeException expected) {
    System.out.println(expected.getClass().getSimpleName());
}

// Valid: invoke can adapt the int result to long.
long adapted = (long) h.invoke(calculator, 2, 3);
System.out.println(correct + ", " + adapted); // 5, 5
~~~

`invokeExact` checks the descriptor generated by the compiler from the **actual types at the call site**. The `(int)` or `(long)` cast in the call expression determines the return type requested by the call site; therefore it cannot be ignored when diagnosing `WrongMethodTypeException`.

`invoke` is more flexible than `invokeExact` because it can apply valid `asType` conversions (such as widening from `int` to `long` on the return value). It can still throw `WrongMethodTypeException` or `ClassCastException` depending on actual types and values.

### 4.2. Reflection Invokes Dynamically Under a Different Contract

~~~java
Method method = Calculator.class.getMethod(
        "plus", int.class, int.class);

Object value = method.invoke(new Calculator(), 2, 3);
int answer = (Integer) value;
System.out.println(answer); // 5
~~~

`Method.invoke` takes arguments as `Object...` and returns `Object`, so boxing/unboxing commonly occurs with primitives. It allows valid widening conversions on parameters, but does not accept arbitrary type conversions.

| Aspect | `Method.invoke` | `MethodHandle.invokeExact` | `MethodHandle.invoke` |
|---|---|---|---|
| API-level inputs | `Object` receiver and `Object...` arguments | Call site with concrete descriptor | Call site with concrete descriptor, adaptable |
| Return value | `Object` (or `null` for `void` methods) | Exact return type at call site | Can perform valid return-type conversions |
| Access checks | Checks access on invocation, unless allowed to bypass | Checks access when **creating** the handle | Same as `invokeExact` |
| Wrong argument count/types | Usually `IllegalArgumentException` | `WrongMethodTypeException` if descriptor mismatches | May throw `WrongMethodTypeException` or conversion error |
| Exceptions from target method | Wrapped in `InvocationTargetException` | Propagates target exception directly | Propagates target exception directly |

You should not treat "both invoke methods" as a reason to replace `Method.invoke` with `invokeExact` without redesigning type and exception handling.

### 4.3. Target Method Exceptions: An Easy-to-Miss Difference

~~~java
public static class FailingService {
    public void fail() {
        throw new IllegalStateException("Business error");
    }
}
~~~

With reflection:

~~~java
Method m = FailingService.class.getMethod("fail");
try {
    m.invoke(new FailingService());
} catch (java.lang.reflect.InvocationTargetException e) {
    System.out.println(e.getCause().getClass().getSimpleName());
    // IllegalStateException
}
~~~

With method handle:

~~~java
MethodHandle h = MethodHandles.lookup().findVirtual(
        FailingService.class, "fail",
        MethodType.methodType(void.class));

try {
    h.invokeExact(new FailingService()); // Returns void.
} catch (IllegalStateException e) {
    System.out.println(e.getMessage()); // Business error
}
~~~

These snippets assume `java.lang.invoke.*` and `java.lang.reflect.*` are imported as in the earlier example. In real applications, a `MethodHandle` can throw many other exception types and the calling method declares `throws Throwable` or handles them as needed. Do **not** use the same `catch (InvocationTargetException)` logic for both paths.

## 5. What Exactly Did JEP 416 Change?

### 5.1. What Changed in Java 18

Before JEP 416, HotSpot/the JDK had separate core reflection execution mechanisms, including native calls and generated accessor classes for reflective invocation. JEP 416 simplified this by implementing the operations on top of the method handles infrastructure.

~~~text
Java Application
    |
    |  Stable public API
    v
Method.invoke / Constructor.newInstance / Field.get
    |
    |  JEP 416: changed execution mechanism in JDK 18
    v
java.lang.invoke / MethodHandle infrastructure
    |
    v
Operation on target method, constructor, or field
~~~

JEP 416's goal is to reduce the maintenance cost of parallel mechanisms, simplify HotSpot internals, and provide a better foundation for supporting future language changes. This is an **implementation change**, not a promise that every reflective call runs faster or that access restrictions were lifted.

The API classes continue to be used according to `java.lang.reflect`'s contract:

- `Method.invoke(Object, Object...)` still returns `Object` and wraps exceptions thrown by the target in `InvocationTargetException`.
- `Constructor.newInstance(Object...)` still follows the constructor reflection contract.
- `Field.get`/`set` still obey access, type, and immutability rules of the respective field.

To ensure code remains portable long-term, **do not access** internal classes of the reflection executor, do not mutate private fields of `java.lang.reflect`, and do not depend on JDK-generated class names. These are not APIs with compatibility guarantees.

### 5.2. Did Every API Become MethodHandle in Java 18?

**No.** Method handles sit beneath **core reflection** within the scope of JEP 416. Applications still choose their API:

- Use `java.lang.reflect` when listing methods, reading annotations, or invoking members from configuration metadata.
- Use `MethodHandle` when you need operations with explicit `MethodType` and need to adapt or reuse call sites.
- Use direct Java calls when the target member is known at compile time and dynamic invocation is unnecessary.
- Use `VarHandle` if the task involves variable access with memory ordering/atomic operations; **VarHandle is not an alias for MethodHandle**.

Which API to choose should follow program design; JEP 416 does not require applications to rewrite existing reflection call sites.

### 5.3. Do Not Restore the Old Reflection Mechanism on Modern JDKs

Java 18 documentation once mentioned `-Djdk.reflect.useDirectMethodHandle=false` to temporarily fall back to the pre-JEP 416 mechanism. Per official **JDK 22** release notes, the old implementation has been removed and this option is now a `no-op`. Therefore:

- Do not use that flag to "fix" applications running on JDK 22+.
- Do not inspect or patch code based on the presence of pre-Java 18 internal reflection classes.
- When an upgrade error occurs, check the **API contract**, **module access rights**, **dependencies**, and the **current stack trace**, then reproduce with a small test.

What remains applicable long-term is the architecture using method handles inside reflection and the Java SE contract; falling back to the historical implementation is no longer valid.

## 6. Access Rights: JEP 416 Does Not Bypass Java Access Control or JPMS

### 6.1. Two Access-Checking Paths

**Reflection:** `Class.getDeclaredMethod` can return a descriptor for a private method, but that does **not** prove the caller can invoke it. `Method.invoke` checks access; `trySetAccessible()` succeeds only under conditions allowed by the API and modules.

**MethodHandle:** `MethodHandles.Lookup` checks access when obtaining the handle. Once a valid handle is created, it can be passed as an invocation capability elsewhere; each `invokeExact` does not re-run `Lookup`'s check against the new caller's identity. Therefore **do not share handles to sensitive members** with untrusted code.

Example:

~~~java
MethodHandles.Lookup callerLookup = MethodHandles.lookup();

// publicLookup only has corresponding public capabilities.
MethodHandles.Lookup publicLookup = MethodHandles.publicLookup();

// When deep reflection is permitted, a lookup for the target class can be obtained.
// This API appeared in Java 9, not Java 18.
MethodHandles.Lookup targetLookup =
        MethodHandles.privateLookupIn(Target.class, callerLookup);
~~~

`Target` here is an illustrative target class. The last statement can throw `IllegalAccessException` if the caller does not meet the conditions. Do not view it as a way to bypass all module boundaries.

### 6.2. JPMS Example with `exports` and `opens`

Suppose a library module contains package `com.example.library` and a plugin module is `com.example.plugin`.

~~~java
// module-info.java of the library
module com.example.library {
    exports com.example.library;
    // Only add the following line if deep reflection truly needs to be permitted:
    opens com.example.library to com.example.plugin;
}
~~~

In the plugin module:

~~~java
module com.example.plugin {
    requires com.example.library;
}
~~~

`exports` allows access to appropriate public members from modules that read the library. `opens` permits deep reflection within the stated scope (here only to the plugin module). Deep reflection access relates to both `setAccessible` and `privateLookupIn`; JEP 416 **creates no new privileges**.

Use `--add-opens` only as a temporary workaround when dealing with third-party libraries and with clear awareness of the opened permissions. A durable design usually defines a clear public API or declares `opens ... to ...` in a controlled manner.

### 6.3. Error Cases to Categorize

| Symptom | Possible cause | How to verify |
|---|---|---|
| `NoSuchMethodException` on reflection/Lookup | Wrong name or signature; public/inherited vs. declared | Check `getMethod` vs. `getDeclaredMethod`, verify exact parameters |
| `IllegalAccessException` when creating a handle | `Lookup` lacks sufficient access rights | Check caller class, module readability, `exports`/`opens` |
| `InaccessibleObjectException` at `setAccessible(true)` | Not permitted to suppress access checks | Check module configuration of the target class |
| `WrongMethodTypeException` at `invokeExact` | Call-site types do not match handle's `MethodType` | Print `handle.type()`; check receiver, primitives, and return type |
| `InvocationTargetException` at `Method.invoke` | Target method threw an exception | Inspect `getCause()` to find the real business error |
| `ClassCastException` after `invoke`/`Method.invoke` | Incompatible cast or reference conversion | Check runtime type and return contract |

The same access-control error can surface at **different times** depending on the API: a method handle lookup may fail immediately at creation time, whereas reflection often surfaces it at invocation time or when attempting to change the accessibility flag.

## 7. Performance: Something to Measure, Not Conclude From the JEP

"Reimplement core reflection with method handles" is not enough to infer "reflection is always faster since Java 18." JEP 416 analyzes microbenchmark results that vary depending on how `Method`, `Field`, and `Constructor` objects are stored and optimized, especially when reflective objects are held stably in a way the JIT can recognize.

Real-world performance also depends on:

- **Member kind:** method, constructor, field read/write.
- **How handles/members are built and stored:** recreated each time vs. cached; whether the object can be treated as a constant by the JIT.
- **Signatures and conversions:** boxing, varargs, `asType`, `invokeWithArguments`.
- **Actual profile:** I/O, data parsing, or business logic costs may far outweigh reflection overhead.
- **Specific JDK and JVM:** version, optimizer flags, warmup, GC, and workload.

### Technical Decision Example

A DTO mapper reads annotations, then invokes getters across millions of objects. You can:

1. Use reflection once to **discover metadata**.
2. Store `Method` and invoke `Method.invoke`; start with the simple approach with clear tests.
3. If benchmarks confirm a bottleneck, consider creating and caching `MethodHandle` via `Lookup.unreflect`, while verifying types and access rights.
4. Re-measure on the **target JDK**, representative data, and meaningful load.

A created handle is not guaranteed to always be faster than reflection. Nor is there any need to rewrite every reflection library just because JEP 416 landed in the JDK.

If microbenchmarking is needed, use an appropriate benchmarking framework such as JMH, including warmup, iterations, multiple forks where needed, and avoiding measurements eliminated by the JIT. Do not draw conclusions from a single loop using `System.nanoTime()`.

## 8. "Runs on a New JDK" Does Not Mean "API Appeared in That New JDK"

Here is a procedure for accurately identifying API milestones:

1. **Identify the exact class and method.** `MethodHandle` and `MethodHandle.asSpreader` may have different `Since` versions despite being in the same class.
2. **Read the Javadoc of the target JDK version** and check `Since` for the class or member used.
3. **Cross-reference JEPs / release notes** to see whether the JDK changed an API, default behavior, or implementation.
4. **Compile with `--release` when checking source/API compatibility.** For example, `--release 17` checks API references in Java 17; that option **does not change** the reflection engine of the JDK used to run the program.
5. **Run tests on each target JDK** when verifying runtime behavior; compiling alone is insufficient to conclude characteristics like performance or reflection details.

Example:

~~~shell
java -version
javac -version

# Use the current JDK to compile against Java 17-compatible APIs.
javac --release 17 InvocationPaths.java

# Run with the current Java; the runtime determines the implementation.
java InvocationPaths
~~~

Because `MethodHandle` has existed since Java 7, this example needs no new Java 18 API. If you want to verify the reflection implementation, you must observe behavior on an actual JDK rather than inferring it solely from `--release 17`. Do not use internal/removed JDK options as "proof."

### Checklist for Classifying a Technical Claim

| Statement | Classification | Where to verify |
|---|---|---|
| "`MethodHandle` was added in Java 18." | Wrong milestone | `MethodHandle` Javadoc states `Since: 1.7` |
| "`VarHandle` is a new API of Java 18." | Wrong milestone | `VarHandle` Javadoc states `Since: 9` |
| "`Method.invoke` existed before Java 18." | True | `Method` Javadoc states `Since: 1.1` |
| "JEP 416 changed core reflection's mechanism." | True, implementation change | JEP 416 and JDK 18 release notes |
| "Java 18 allows accessing all private members via reflection." | Wrong contract | `AccessibleObject`, `Lookup`, JPMS conditions |
| "JDK 22+ can re-enable old core reflection with JEP 416's flag." | False on modern JDKs | JDK 22 release notes: flag became a `no-op` |
| "One Java 18 benchmark suffices to guarantee MethodHandle is always faster." | Flawed inference | Need benchmarks on the specific JDK and workload |

## 9. Common Thinking Traps When Learning Java 18

### 9.1. "A JEP Mentions an API" ⇒ "The JEP Introduced That API"

False. A JEP can **use** an older mechanism to replace the implementation of another API. JEP 416 mentions `MethodHandle` because the JDK uses it as a foundation; `MethodHandle`'s origin milestone remains Java 7.

### 9.2. "Reflection Uses MethodHandle Internally" ⇒ "Both APIs Have the Same Call Syntax and Exceptions"

False. `Method.invoke` still returns `Object`, supports `Object...`, and wraps target exceptions. `invokeExact` checks the exact descriptor, including return type, and propagates target exceptions directly. This is the **observable contract** of the two APIs, independent of JDK optimization details.

### 9.3. "MethodHandle" ⇒ "Can Bypass Private Access"

False. `Lookup` permissions are checked when creating the handle; `privateLookupIn` is also subject to module constraints. A handle can be a sensitive capability, so passing it to other code must be reviewed.

### 9.4. "Internal Replacement with MethodHandle" ⇒ "Must Migrate All Reflection"

False. There is no requirement to convert `Method.invoke` to `MethodHandle.invokeExact`. Change how calls are built only if design or real measurements show it is needed.

### 9.5. "An Option Worked on an Older Release" ⇒ "Still Worth Using on Current JDKs"

False. A clear example is the flag to re-enable the old core reflection implementation, which ceased to have effect starting in JDK 22. When reading blogs or examples from when Java 18 first shipped, check the release notes of your target JDK.

## 10. Practice Exercises with Verification Criteria

### Exercise 1 — Classify API Milestones

Look up the `Since` version for `Method`, `MethodHandle`, `VarHandle`, and `MethodHandles.privateLookupIn` in modern JDK Javadoc. Locate JEP 416 and explain why it does not prove `MethodHandle` originated in Java 18.

**Pass when:** You distinguish "an API was introduced" from "another API's implementation was changed."

### Exercise 2 — Check Invocation Types

Run `InvocationPaths.java`. Add `Calculator` and create a handle for `plus(int,int)`. Print `handle.type()`, run a correctly typed `invokeExact`, then intentionally change the expected return type to `long`.

**Pass when:** You accurately predict `WrongMethodTypeException` and explain why `invoke` can adapt `int` to `long`.

### Exercise 3 — Compare Exceptions

Create `FailingService.fail()` throwing `IllegalStateException`. Invoke the same method via reflection and via `MethodHandle`.

**Pass when:** You observe `InvocationTargetException.getCause()` in reflection and the direct target error in `MethodHandle`.

### Exercise 4 — Module Boundaries

Create two modules: a library exporting a package and a plugin reading that package. Try `getDeclaredMethod` on a private method, `trySetAccessible()`, and then `privateLookupIn`. Update `module-info.java` to grant `opens` to the plugin in a controlled way.

**Pass when:** You explain the difference between `exports` and `opens`, and point out that JEP 416 does not relax access rights.

### Exercise 5 — Evaluate a Performance Claim

A colleague says: "Now that we upgraded to Java 18, every `Method.invoke` call is definitely faster than in older versions." Provide a verification approach and the variables that must be held constant.

**Pass when:** You do not assert absolute performance; you propose measuring on the target JDK, checking caching/call sites, and using a realistic workload.

## 11. Official Reference Sources

Use documentation matching the JDK version being deployed. The links below prioritize official specifications and release notes, avoiding examples based on internal APIs or obsolete flags:

1. [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): clearly defines the scope of the **implementation change** in Java 18.
2. [Oracle JDK 18 Release Notes — JEP 416](https://www.oracle.com/java/technologies/javase/18-relnote-issues.html): describes the reflection change and internal-mechanism dependencies that may be affected.
3. [Oracle JDK 22 Release Notes — Old Core Reflection Implementation Removed](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html): confirms the old mechanism was removed and the fallback flag became a `no-op`.
4. [`Method` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Method.html): `Since: 1.1`, `invoke` contract and error handling.
5. [`MethodHandle` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandle.html): `Since: 1.7`, `invokeExact`, `invoke`, `MethodType`, and signature checks.
6. [`MethodHandles.Lookup` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): handle creation and access-control rules.
7. [`VarHandle` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html): `Since: 9` and memory ordering.
8. [`AccessibleObject` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessibleObject.html): conditions for `setAccessible` and `trySetAccessible`.

**Key takeaway for the Java 18 module:** What is worth learning long-term is not merely memorizing JEP numbers, but reading the right layer of change: **new API**, **new default behavior**, or **improved internal JDK implementation**. For `MethodHandle` (Java 7 milestone) and core reflection (Java 18 reimplementation milestone), the distinction must be kept clear to write maintainable code on modern JDKs.
