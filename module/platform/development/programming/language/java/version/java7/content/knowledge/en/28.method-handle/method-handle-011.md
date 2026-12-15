# Distinguishing Supported API Usage from Internal API Dependencies in MethodHandle

## 1. The Issue to Understand

When working with `MethodHandle`, you may occasionally notice internal JDK class names or execution structures and assume they can be used like ordinary APIs. These represent two distinct kinds of contracts:

- **Supported APIs**: classes, methods, types, and access rules publicly documented by the Java platform for application use. In this topic, the focus is the public API of `java.lang.invoke`, such as `MethodHandle`, `MethodHandles`, `MethodHandles.Lookup`, and `MethodType`.
- **Internal implementation details**: concrete subclasses of a handle, private JDK fields, JVM/JIT support structures, and packages not published as application APIs. These details may vary across JDK builds, releases, or vendors.

This distinction remains essential on **Java 17+**, where the Java Platform Module System (JPMS) enforces strong encapsulation over most JDK internals. The goal is to leverage `MethodHandle`'s typed dynamic invocation capabilities without introducing brittle dependencies on how the JDK implements them.

**Principle:** rely on the documented public contract of `MethodHandle`, not on the concrete class that `handle.getClass()` happens to return.

## 2. How to Determine Whether an API Is Supported

Do not decide based solely on whether a package name starts with `java` or whether the code compiles. Check multiple criteria:

1. **Official documentation:** are the type and member published in the Java SE/JDK API documentation for your target version? For Java 17, inspect `java.lang.invoke` in module `java.base`.
2. **Access under Java and JPMS:** are the class and method genuinely `public`, and is the package `exports`-ed by its module for API consumption?
3. **Documented contract:** what does the documentation allow you to rely on — signatures, return types, exceptions, access checks, and invocation semantics? Do not infer contracts from private source code or runtime class names.
4. **Portability:** a private implementation member or a class in `jdk.internal.*`, even if accessible via JVM flags, does not become a guaranteed Java SE API.
5. **Version status:** a public API may still carry `@Deprecated`, `forRemoval`, or version-specific behavior. Consult the current Javadoc and replacement paths; do not use an API merely because it appeared in an older Java release.

For MethodHandle, the solid entry points are:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
~~~

These are public classes in the Java 17 API; importing them normally requires neither `--add-exports` nor `--add-opens`.

**Note:** "supported" does not mean the JVM must use the same optimization strategy, the same implementation class names, or achieve identical speed on every machine. Java SE specifies API semantics, while the JIT chooses how to execute them.

## 3. Distinction Table in the MethodHandle Ecosystem

| Component or practice | Assessment | Reason |
| --- | --- | --- |
| `java.lang.invoke.MethodHandle`, `MethodType`, `MethodHandles` | **Supported public API** | Documented in Java SE, used directly to represent typed invocations |
| `MethodHandles.lookup()`, `Lookup.findStatic/findVirtual/findConstructor` | **Supported public API** | Checks member, signature, and access privileges at handle creation |
| `handle.invokeExact(...)`, `invoke(...)`, `asType(...)`, `bindTo(...)` | **Supported public API** | Well-defined invocation and adaptation contracts |
| `MethodHandles.filterReturnValue` and public combinators | **Supported public API** | Typed composition of dynamic calls |
| `java.lang.invoke.CallSite`, `ConstantCallSite`, `MutableCallSite`, `VolatileCallSite` | **Supported public API** | Call-site holders and dynamic behavior linkage per documented contracts |
| `java.lang.invoke.VarHandle` | **Supported public API** | Variable access modes, including synchronized/atomic modes where appropriate |
| Using `MethodHandles.privateLookupIn` with valid access to **application-owned** classes | **Conditionally supported API usage** | Must satisfy `Lookup` privileges and `opens`/module rules; does not auto-open JDK internals |
| Branching on `handle.getClass().getName()` to infer invocation behavior | **Implementation dependency** | Concrete handle class is not a stable contract |
| Casting a handle to an internal JDK implementation subclass | **Internal API dependency** | `MethodHandle` does not expose a fixed set of subclasses for applications |
| Accessing `jdk.internal.*` classes or private fields of `java.lang.invoke` | **Not a Java SE application API** | May be encapsulated, refactored, or removed without compatibility guarantees |
| Using `sun.misc.Unsafe` to replace normal method/field access | **Should not be used as an application API** | Encapsulation exceptions do not imply a stable Java SE contract; prefer standard APIs |
| Adding `--add-exports`/`--add-opens` in configuration to call JDK internals | **Temporary compatibility workaround** | Flags only relax access checks, without guaranteeing internal API stability |

Subtle point: `java.lang.invoke` is a **public package**, yet **not every member or non-public class inside that package is an application API**. Even `handle.getClass()` — a valid `Object` method — can return an implementation class name that you **must never build logic on**.

## 4. Using MethodHandle Through Its Public Contract

### 4.1. Looking up behavior with `Lookup`

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle max = lookup.findStatic(
        Math.class, "max",
        MethodType.methodType(int.class, int.class, int.class));

int result = (int) max.invokeExact(3, 7);
System.out.println(result); // 7
~~~

This is a **snippet placed inside a method declaring `throws Throwable`**, not a standalone Java file. What you may rely on:

- `Lookup.findStatic` locates the method by **class, name, `MethodType`**, and lookup privileges.
- `max.type()` returns `(int,int)int`; `invokeExact` demands exact matching of **both argument types and call-site return type**.
- `Math.max(int,int)` executes and returns the larger integer.

What you must **not** infer: that the handle has a specific subclass name, that Java implements it via a particular reflection strategy, or that a single `invokeExact` is always faster than a direct call. That belongs to the JVM.

### 4.2. Separating public signature from internal organization

`MethodType` is the observable contract:

~~~java
System.out.println(max.type()); // (int,int)int
~~~

By contrast, the following is suitable only for temporary diagnostics, **never for business decisions**:

~~~java
// Never build logic around the handle's implementation class name.
String implementationClass = max.getClass().getName();
System.out.println(implementationClass);
~~~

This snippet runs only when `max` already exists; **it has no guaranteed fixed stdout** because Java does not promise concrete implementation class names for method handles. Avoid writing:

~~~java
// Bad design: implementation class names can change across JDKs.
if (max.getClass().getName().contains("SomeInternalHandle")) {
    // Pick an execution path solely from an internal class name.
}
~~~

Instead, determine required behavior and types from `max.type()`, `MethodType`, target contracts, and validated configuration. If you need metadata about the underlying member and hold sufficient access, see `Lookup.revealDirect(handle)`/`MethodHandleInfo` within permitted access and handle kinds; not all transformed handles are direct handles that can be revealed this way.

### 4.3. Transforming handles using public APIs

~~~java
// Original: (int,int)int.
MethodHandle atLeastTen =
        MethodHandles.insertArguments(max, 0, 10);

// New: (int)int.
int value = (int) atLeastTen.invokeExact(4);
System.out.println(value); // 10
~~~

This fragment uses the `max` variable created earlier. `insertArguments` is a public API producing a new handle with one argument pre-bound. There is no need to modify private fields or internal structures of `max` to achieve this.

Other public options:

- `asType`: adapts signatures when conversions in the contract are supported.
- `bindTo`: fixes the first reference parameter (often an instance method's receiver).
- `filterArguments`/`filterReturnValue`: composes typed processing steps.
- `permuteArguments`/`dropArguments`: reorders or skips arguments per documented rules.

Adapters must respect `MethodType`; using public APIs does not automatically make every type conversion valid.

## 5. Legitimate Access Privileges Differ from Accessing JDK Internals

A common misconception: "If I can obtain a handle to a private method, it must be an internal API." In reality, separate **the API used to obtain the handle** from **the target member**.

**Valid case:** an application class uses `MethodHandles.lookup()` to create a handle to a private method of **that same class**, under standard Java access rules. The `Lookup` machinery supports this.

~~~java
public class SelfLookup {
    private static String greet() {
        return "Xin chao";
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle handle = MethodHandles.lookup().findStatic(
                SelfLookup.class, "greet",
                MethodType.methodType(String.class));
        System.out.println((String) handle.invokeExact());
    }
}
~~~

This snippet **illustrates the class structure**, requiring `import java.lang.invoke.*;` when compiled in its own file; it prints `Xin chao`. A class has access to its own private members. This uses a **public API** to invoke an **application's own private member**, which is completely different from forcing access to private fields inside the JDK's implementation.

**Case requiring caution:** code attempting to grab an undisclosed privileged `Lookup`, using reflection to open private fields of `MethodHandles.Lookup`, or looking up `jdk.internal.*` classes to evade access checks. "It runs on one JDK" does not prove a compatible contract.

### Module rules in Java 17+

- `exports` on a module package lets external code access **public types and public members** per export scope and module readability.
- `opens` on a package permits **runtime deep reflection** within the opened scope. It does not turn private members into APIs the module author promises to maintain.
- `MethodHandles.privateLookupIn(Target.class, callerLookup)` is an access-checked public API: the caller lookup must hold appropriate modes, and across modules the calling module must read the target module and the target package must be opened to the calling module.
- `MethodHandles.publicLookup()` has no private privileges; it is meant for looking up public members in publicly exported public classes.

If you **own an application module**, choosing which packages to `exports` or `opens` to a framework is an API and access-control decision. If the module is **JDK-internal**, forcing it open with flags does not turn internal members into supported APIs. A legitimately created handle is also a *capability*: holders can invoke that member, so never pass sensitive handles to untrusted code.

## 6. Java 17+ Program Using Strictly Supported APIs

The example below imports only `java.lang.invoke`, relying on neither implementation subclasses nor reflection over private JDK fields. It demonstrates static, virtual, and constructor lookups, receiver binding, and access differences between `lookup()` and `publicLookup()`.

Create **`SupportedInvokeApiDemo.java`**:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class SupportedInvokeApiDemo {
    public static String decorate(String value) {
        return "[" + value + "]";
    }

    public static final class Greeter {
        private final String prefix;

        public Greeter(String prefix) {
            this.prefix = prefix;
        }

        public String greet(String name) {
            return prefix + ", " + name;
        }
    }

    private static String hidden(String name) {
        return "private: " + name;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        // Public API: static handle of type (String)String.
        MethodHandle decorate = lookup.findStatic(
                SupportedInvokeApiDemo.class, "decorate",
                MethodType.methodType(String.class, String.class));
        System.out.println(
                "static: " + (String) decorate.invokeExact("ok"));

        // Look up constructor with (String)void;
        // resulting handle returns Greeter.
        MethodHandle ctor = lookup.findConstructor(
                Greeter.class,
                MethodType.methodType(void.class, String.class));
        Greeter greeter = (Greeter) ctor.invokeExact("Xin chao");

        // Instance method: Greeter receiver is the first parameter.
        MethodHandle greet = lookup.findVirtual(
                Greeter.class, "greet",
                MethodType.methodType(String.class, String.class));
        System.out.println("virtual type: " + greet.type());
        System.out.println(
                "virtual: " + (String) greet.invokeExact(greeter, "Lan"));

        // Public adapter: bind receiver, leaving (String)String.
        MethodHandle bound = greet.bindTo(greeter);
        System.out.println(
                "bound: " + (String) bound.invokeExact("Minh"));

        // lookup() in the same class has access to its own private methods.
        MethodHandle ownPrivate = lookup.findStatic(
                SupportedInvokeApiDemo.class, "hidden",
                MethodType.methodType(String.class, String.class));
        System.out.println(
                "own private: " + (String) ownPrivate.invokeExact("An"));

        // publicLookup() has minimal privileges and cannot find private methods.
        try {
            MethodHandles.publicLookup().findStatic(
                    SupportedInvokeApiDemo.class, "hidden",
                    MethodType.methodType(String.class, String.class));
            System.out.println("unexpected");
        } catch (IllegalAccessException expected) {
            System.out.println("public lookup private: denied");
        }

        // Public type is supported; do not rely on decorate.getClass().
        System.out.println("API type: " + decorate.type());
    }
}
~~~

Use **JDK 17+** to compile; `--release 17` targets Java 17 source/bytecode and restricts APIs to those published for that release:

~~~bash
javac --release 17 SupportedInvokeApiDemo.java
java SupportedInvokeApiDemo
~~~

`stdout`:

~~~text
static: [ok]
virtual type: (Greeter,String)String
virtual: Xin chao, Lan
bound: Xin chao, Minh
own private: private: An
public lookup private: denied
API type: (String)String
~~~

Why this output is reliable:

1. `findStatic` finds `decorate(String)`, and `invokeExact` accepts and returns `String`.
2. `findConstructor` takes `(String)void` during lookup yet produces a handle returning `Greeter`.
3. `findVirtual` prepends receiver `Greeter` to the signature; `bindTo` fixes the receiver, leaving `(String)String`.
4. `lookup()` is created in `SupportedInvokeApiDemo`, granting access to that class's own private `hidden` method.
5. `publicLookup()` is not allowed to find `hidden`, so the `catch (IllegalAccessException)` branch executes.
6. `decorate.type()` reflects the handle's stable `MethodType`; no inspection of the implementation class is needed.

If you changed the code to depend on `decorate.getClass().getName()`, the program would lose portability even though `invokeExact` remains valid. This example runs directly in Java with no external libraries or opened JDK modules.

## 7. Why Depending on Internal APIs Causes Failures

### 7.1. Implementation classes are not part of `MethodHandle`'s contract

Public Javadoc allows the JVM to generate internal subclasses of `MethodHandle`. They may be observable via `Object.getClass()` in some scenarios, yet **you must never rely on concrete subclass structures**. The JVM can choose a different implementation between two JDK releases or two vendors while preserving API behavior.

Risky example:

~~~java
// Anti-pattern: branching logic on implementation class name.
String name = handle.getClass().getName();
boolean hasPreferredInternalShape = name.contains("Internal");
// Do not use this result for dispatch, caching, or access decisions.
~~~

This is a **counterexample snippet** assuming `handle` in scope, not a standalone program; nothing guarantees the substring `Internal` appears or carries meaning. To inspect a handle's type, use `handle.type()`. To track business semantics, store **application-owned metadata** alongside the handle.

### 7.2. Internal access via reflection is unstable

Calling `setAccessible(true)`, accessing private members inside `java.lang.invoke`, or looking up `jdk.internal.*` classes can hit JPMS boundaries. Since Java 17, most JDK internals are strongly encapsulated under **JEP 403**. Even when JVM flags allow access, the code still depends on details subject to change.

Distinguish the options:

| Option | Actual role | What must not be inferred |
| --- | --- | --- |
| `--add-exports` | Grants access to public types/members in a specific module package | Does not guarantee that package is a stable Java SE API |
| `--add-opens` | Opens a package for runtime reflective/deep access | Does not promise private fields/methods will remain unchanged |
| `--illegal-access` on JDK 17 | Legacy option effectively neutralized | No longer a general switch to enable internal access |

These flags may be needed temporarily to keep an older third-party dependency running during migration. Treat them as **technical debt signals to address**, evaluate their impact, and plan upgrades—never treat them as permanent solutions for new MethodHandle code.

### 7.3. Seeing a name in the JDK does not authorize depending on it

`jdeps` can flag internal JDK usage; an import of `jdk.internal.*` or `sun.*` warrants investigation. Still, supportability must be verified against official documentation and API classification — some JDK APIs sit outside the Java SE API, and some encapsulation exceptions exist purely for compatibility. Being reachable **does not** prove a stable contract.

For instance, `sun.misc.Unsafe` remains present in some JDKs for compatibility, yet is not a recommended substitute for `MethodHandle`, `VarHandle`, or other standard APIs. If the need is atomic variable access, evaluate `VarHandle` with appropriate access modes and memory-ordering semantics; if the need is dynamic method invocation, use `MethodHandles.Lookup` and `MethodHandle`.

## 8. Detecting Internal Dependencies in a Project

You can audit source code, build configuration, and compiled artifacts.

### Step 1: search for indicators in source and build files

In your IDE or code search tool, look for:

~~~text
jdk.internal.
sun.misc.
sun.reflect.
getDeclaredField(
setAccessible(
--add-exports
--add-opens
--illegal-access
getClass().getName()
~~~

This list is a **search heuristic**, not an automatic verdict: a `getDeclaredField` call inspecting an **application-owned** class may be completely legitimate. Verify the actual target and module boundaries. Pay close attention to code reaching into private fields of `java.lang.invoke` or interpreting `MethodHandle` class names.

### Step 2: run `jdeps` on compiled artifacts

For compiled applications, the JDK `jdeps` tool includes an option to analyze internal API dependencies:

~~~bash
jdeps -jdkinternals path/to/app.jar
~~~

You can also inspect a compiled class file:

~~~bash
jdeps -jdkinternals SupportedInvokeApiDemo.class
~~~

When internal dependencies are found, `jdeps` typically reports the offending class and suggests replacements if available. **Do not expect fixed stdout text**, as output varies by artifact and JDK version. For the example above using only public `java.lang.invoke` APIs, no JDK-internal dependency should be reported.

Known limitation: `jdeps` is primarily a **static analyzer**. Class names built in strings and loaded reflectively, dynamically loaded plugins, or dependencies outside the scanned artifact may go undetected. Combine `jdeps` with source audits, dependency-tree inspection, and testing on target JDKs.

### Step 3: re-verify on target JDKs

- Compile with `javac --release 17` when Java 17 is the baseline and newer APIs are unneeded.
- Run functional tests on the target deployment Java runtime. Verify both success paths and contract failures (`IllegalAccessException`, `NoSuchMethodException`, `WrongMethodTypeException`).
- Test across intended JDK distributions/vendors; passing on one JDK build does not prove portability.
- Watch for module-opening flags, encapsulation warnings/exceptions, and internal imports coming from transitive dependencies.

**Do not strip JVM flags blindly before testing**, as a legacy dependency might rely on them. The right order is identifying the dependency source, upgrading or migrating the API, retesting, and only then removing temporary flags.

## 9. Migrating from Internal Dependencies to Supported APIs

| Original need | Common internal dependency | Better supported design |
| --- | --- | --- |
| Dynamic method lookup and invocation | Accessing private classes/fields inside `java.lang.invoke` | `MethodHandles.lookup()/publicLookup()`, `findStatic`, `findVirtual`, and `invokeExact/invoke` |
| Runtime object construction | Calling internal constructors without a contract | `Lookup.findConstructor` with exact `MethodType` |
| Adapting or composing calls | Mutating internal handle fields to bind parameters | `bindTo`, `insertArguments`, `asType`, `filterArguments`, or `filterReturnValue` |
| Variable reads/writes with memory ordering | Reaching into internal JDK memory APIs | Consider `VarHandle` with matching access modes, or `java.util.concurrent.atomic` |
| Tracking metadata for a dynamic behavior | Reading internal class names or private handle fields | Store application-defined metadata alongside and check `MethodType` |
| Framework accessing private members of app models | Calling `setAccessible` on JDK internals or opening everything | Design targeted package/module `opens` and use `privateLookupIn` with valid privileges when genuinely required |
| Dispatching across several fixed calls | Branching on implementation class shapes | Store `MethodHandle`s in an explicit map, e.g., business key → authorized handle |

**Beware automatic replacements:** `VarHandle` is not a method-invocation API, and `MethodHandle` does not automatically provide full `VarHandle` atomic semantics. Match each API to the exact behavior and concurrency guarantees needed.

## 10. Common Misunderstandings

**Scenario A — "I can call `getClass()`, so I can depend on that class name."**

`getClass()` is a public `Object` method, yet inferring handle behavior from its **concrete implementation class** is an implementation dependency. Rely on `handle.type()` and documented invocation/adapter contracts instead.

**Scenario B — "`privateLookupIn` exists, so every private JDK method is accessible."**

False. `privateLookupIn` enforces caller privileges, module readability, and `opens`. Even if a package is opened, JDK private members do not become supported APIs. Use it for models/frameworks with legitimate access and narrow scope.

**Scenario C — "An `IllegalAccessException` can always be fixed by adding a JVM flag."**

Module-opening flags are sometimes a transitional bridge for legacy software, yet you must investigate the cause: unexported class, private member, wrong `Lookup` context, or internal API usage? The long-term fix is usually using a public API or upgrading libraries.

**Scenario D — "If I only use public APIs, every call site will succeed."**

`MethodHandle.invokeExact` requires exact types: `(int,int)int` differs from `(int,int)Object`. A signature mismatch still throws `WrongMethodTypeException` even when the handle was obtained solely via supported APIs.

**Scenario E — "`jdeps` reports nothing, so the project is definitely clean."**

`jdeps -jdkinternals` analyzes bytecode statically and may miss reflective internal access from dynamic strings, runtime-loaded plugins, or unscanned dependencies. Supplement it with code review and integration tests.

## 11. Checklist Before Using MethodHandle in Production Code

1. Use only `java.lang.invoke` classes and methods published in the target Java SE/JDK documentation.
2. Verify `MethodType`, method kind, and access rules before caching or invoking handles.
3. Never branch on `handle.getClass()`, private fields, or JDK implementation subclasses.
4. Ensure `Lookup` has appropriate privileges; never pass sensitive handles/lookups to untrusted code.
5. Separate access to **application-owned** members from access to **JDK implementation** internals.
6. Under JPMS, configure targeted `exports`/`opens` and module relations; avoid opening JDK packages merely to make new code run.
7. Audit `jdk.internal.*`, `sun.*`, and `--add-exports`/`--add-opens` flags via search, `jdeps`, and testing.
8. When internal dependencies are found, identify the real functional requirement and migrate to public APIs before removing compatibility flags.
9. Test on the target deployment JDK/vendor and handle exceptions at proper application boundaries.
10. When runtime dispatch is unnecessary, direct Java calls, lambdas, or method references are usually clearer and easier to maintain.

**Takeaway:** `MethodHandle` is a **public API representing typed references to invocable behavior**. How the JVM stores, names, and optimizes handles is an **implementation detail**. Avoid internal dependencies; build on `Lookup`, `MethodType`, `invokeExact`, and combinators per official documentation.

## Current References

- [Java SE 17 — MethodHandle](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandle.html): typed handle contract, `type()`, `invokeExact`, and non-contractual implementation subclasses.
- [Java SE 17 — MethodHandles](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup()`, `publicLookup()`, `privateLookupIn()`, and combinators.
- [Java SE 17 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): access control, factory methods, and cross-module lookups.
- [OpenJDK — JEP 403: Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403): foundation of strong encapsulation in JDK 17.
- [Oracle JDK 17 — Preparing for Migration](https://docs.oracle.com/en/java/javase/17/migrate/preparing-migration.html): `jdeps -jdkinternals` and alternatives to JDK internals.
- [Dev.java — Strong Encapsulation](https://dev.java/learn/modules/strong-encapsulation/): `exports`/`opens` boundaries and JPMS impact.
