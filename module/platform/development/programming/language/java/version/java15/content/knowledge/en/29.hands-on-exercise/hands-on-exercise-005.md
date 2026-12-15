# Hands-on: Building a Runtime Adapter with Hidden Classes and MethodHandles in Java

## 1. The Problem to Solve

Suppose an application has several `String`-processing functions, but the rest of the system only wants to work through a single common contract:

```java
interface Adapter {
    String transform(String input);
}
```

At runtime, the program selects a target method—such as uppercase normalization or wrapping in tags—and creates an object implementing `Adapter` to invoke the chosen method. The problem involves **two dynamic layers**:

1. **`MethodHandle`** describes the actual method to invoke, with an explicit parameter signature and return type.
2. **A hidden class** is defined by the JVM from bytecode at runtime, producing an object type implementing `Adapter` without the application needing to publish or look it up by a conventional class name.

This exercise uses `MethodHandles.Lookup.defineHiddenClass`, an official API introduced in **Java 15** via JEP 371 and still supported in modern Java. The sample code compiles and runs on **Java 17+**; in production, select a JDK/runtime still supported by your vendor under project policy. No internal JDK APIs or preview features are required.

**Target outcome:** the same hidden class can accept two different `MethodHandle` instances via its constructor and produce two adapters executing two different strategies. The example uses a **pre-compiled template class** to teach the hidden-class definition process; in projects that need structurally different generated classes, bytecode can be generated dynamically with a trusted library.

## 2. When Are Hidden Classes and MethodHandles Appropriate?

### What Is a Hidden Class?

A hidden class is a class or interface defined via the lookup API rather than defined as a regular application class discoverable by a conventional binary name. Key characteristics:

- It can be instantiated, implement interfaces, and have constructors and methods like any other Java class.
- `Class.isHidden()` returns `true`. You can still inspect it through its `Class<?>` object or an instance implementing an interface; "hidden" does **not** mean unreflectable and is not a security boundary.
- The name returned by `getName()` of a hidden class contains `/` and a JVM-generated suffix, **not a valid binary name** for lookup via `Class.forName(...)`.
- Each successful definition produces **a distinct class identity**, even when the input bytecode is identical.
- By default, a hidden class can be unloaded when no live references keep it reachable, even while its defining class loader remains alive. The `STRONG` option alters that lifecycle relationship with the class loader.

Hidden classes are useful for auxiliary implementation classes generated at runtime, such as specialized adapters, dynamic language runtimes, and runtime code generation. For simple interface adapters, **lambdas, method references, `MethodHandleProxies`, or ordinary classes** may be simpler; use hidden classes only when you genuinely need control over dynamically JVM-defined classes, access privileges, and lifecycle.

### What Is a MethodHandle?

`java.lang.invoke.MethodHandle` is a reference to an invocable operation, such as a static method, instance method, constructor, or field access. Unlike an untyped pointer, each handle carries a `MethodType` explicitly describing its parameter types and return type.

Example:

```java
MethodType targetType =
        MethodType.methodType(String.class, String.class);
MethodHandle target = MethodHandles.lookup().findStatic(
        HiddenAdapterDemo.class, "upper", targetType);
```

This snippet is valid only in a context with access to `HiddenAdapterDemo.upper`, such as inside `HiddenAdapterDemo` itself as shown in the complete program below. The target signature is **`(String)String`**: taking a `String` and returning a `String`.

`invokeExact` requires the call-site types to match the handle's `MethodType` exactly; any mismatch can throw `WrongMethodTypeException`. `asType` creates an adapted handle matching the requested type when a valid conversion exists. Distinguish:

- `MethodHandle`: **the invocation target**.
- Hidden class: **the object type** created at runtime.
- Interface `Adapter`: **the static contract** used by the application.

## 3. Runtime Adapter Creation Flow

```text
                Bytecode "AdapterTemplate.class"
                               |
                 Lookup.defineHiddenClass(...)
                               |
                      hidden Lookup
                               |
                hidden Lookup.findConstructor
                               |
          asType((MethodHandle) -> Adapter)
                               |
      +------------------------+----------------------+
      |                                               |
  target "upper"                                  target "tag"
      |                                               |
  Adapter a                                      Adapter b
      |                                               |
  a.transform(...)                               b.transform(...)
      |                                               |
  MethodHandle.invokeExact                    MethodHandle.invokeExact
```

Practical steps:

1. Compile a **template class** with a constructor accepting a `MethodHandle` and a method implementing the interface. In the exercise, the template is placed in the same Java source file as the public class for readability.
2. At runtime, read the **`AdapterTemplate.class` bytecode** from the classpath as a `byte[]`.
3. Call `MethodHandles.lookup().defineHiddenClass(bytes, true)`. The bytecode must belong to the **same package** as the lookup class, and the lookup must have appropriate privileges.
4. Obtain the returned `Lookup` and look up the constructor of **the hidden class itself**. Do not use `Class.forName` to look up the hidden class.
5. Adapt the factory handle's return type from the specific hidden type to the `Adapter` interface using `asType`.
6. Pass each target `MethodHandle` to the factory, instantiate adapters, and invoke them through the interface.

**Note on example scope:** the template bytecode is a pre-compiled classfile, and that file also exists on the classpath. The hidden copy defined by `defineHiddenClass` **is a separate class** from the named template; the example never needs to load the named template. "Creating an adapter at runtime" here means **defining a hidden class and binding targets at runtime**, not demonstrating a full bytecode generator.

## 4. Complete Java Code

Create **`src/demo/adapter/HiddenAdapterDemo.java`** with the following content. One source file contains **one public class** plus a non-`public` top-level class in the same package: `javac` emits two classfiles. Keep both in the same package so `defineHiddenClass` is permitted to define the template.

```java
package demo.adapter;

import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Locale;

public class HiddenAdapterDemo {
    // The API the rest of the application knows about.
    public interface Adapter {
        String transform(String input);
    }

    // Two distinct targets; both methods are private.
    private static String upper(String input) {
        return input.trim().toUpperCase(Locale.ROOT);
    }

    private static String tag(String input) {
        return "<" + input + ">";
    }

    public static void main(String[] args) throws Throwable {
        // 1. Obtain a lookup from the host class itself.
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        MethodType targetType =
                MethodType.methodType(String.class, String.class);

        // The host's lookup can reference private static methods.
        MethodHandle upper = lookup.findStatic(
                HiddenAdapterDemo.class, "upper", targetType);
        MethodHandle tag = lookup.findStatic(
                HiddenAdapterDemo.class, "tag", targetType);

        // 2. Read the compiled classfile from the classpath.
        byte[] bytes;
        try (InputStream in = HiddenAdapterDemo.class
                .getResourceAsStream("AdapterTemplate.class")) {
            if (in == null) {
                throw new IOException("AdapterTemplate.class not found");
            }
            bytes = in.readAllBytes();
        }

        // 3. Define a hidden class at runtime.
        MethodHandles.Lookup hiddenLookup =
                lookup.defineHiddenClass(bytes, true);
        Class<?> hiddenClass = hiddenLookup.lookupClass();

        // 4. Actual constructor: (MethodHandle) -> hiddenClass.
        MethodHandle constructor = hiddenLookup.findConstructor(
                hiddenClass,
                MethodType.methodType(void.class, MethodHandle.class));

        // 5. Adapt return type to the Adapter interface.
        MethodHandle factory = constructor.asType(
                MethodType.methodType(Adapter.class, MethodHandle.class));

        // 6. Create two adapters, each holding a method handle.
        Adapter a = (Adapter) factory.invokeExact(upper);
        Adapter b = (Adapter) factory.invokeExact(tag);

        System.out.println("upper=" + a.transform("  java 15  "));
        System.out.println("tag=" + b.transform("Java"));
        System.out.println("hidden=" + hiddenClass.isHidden());
        System.out.println("sameClass=" + (a.getClass() == b.getClass()));
        System.out.println(
                "binaryName=" + !hiddenClass.getName().contains("/"));
        System.out.println(
                "canonicalName=" + hiddenClass.getCanonicalName());
    }
}

// Template serves only as bytecode source; instances come from the hidden copy.
final class AdapterTemplate implements HiddenAdapterDemo.Adapter {
    private final MethodHandle target;

    AdapterTemplate(MethodHandle target) {
        MethodType expected =
                MethodType.methodType(String.class, String.class);
        if (!expected.equals(target.type())) {
            throw new IllegalArgumentException(
                    "Expected (String)String, got " + target.type());
        }
        this.target = target;
    }

    @Override
    public String transform(String input) {
        try {
            // Call site takes String and returns String: matches target.type().
            return (String) target.invokeExact(input);
        } catch (RuntimeException | Error ex) {
            throw ex;
        } catch (Throwable ex) {
            // The interface does not declare checked exceptions.
            throw new IllegalStateException("Target failed", ex);
        }
    }
}
```

### Build and Run

Requirements: **JDK 17+** and a classpath containing the classfiles produced by `javac`. In the directory containing `src`, create `out` first, then run:

```bash
mkdir out
javac --release 17 -encoding UTF-8 -d out src/demo/adapter/HiddenAdapterDemo.java
java -cp out demo.adapter.HiddenAdapterDemo
```

The output contains the required classfiles:

```text
out/demo/adapter/HiddenAdapterDemo.class
out/demo/adapter/HiddenAdapterDemo$Adapter.class
out/demo/adapter/AdapterTemplate.class
```

**Exact stdout:**

```text
upper=JAVA 15
tag=<Java>
hidden=true
sameClass=true
binaryName=false
canonicalName=null
```

The sample was verified on **JDK 24** with `javac --release 17`: it compiled cleanly and stdout matched all six lines above.

Output explanation:

- `upper=JAVA 15`: adapter `a` invokes `upper` via `MethodHandle`; `trim()` strips whitespace and `Locale.ROOT` keeps uppercasing locale-independent.
- `tag=<Java>`: the same hidden adapter class with a different target `tag` produces different behavior.
- `hidden=true`: `lookupClass()` indeed returns a hidden class.
- `sameClass=true`: both instances were created from **one defined hidden class**, each holding its own target.
- `binaryName=false`: the hidden class name contains `/`, so it cannot serve as a binary name for `Class.forName`.
- `canonicalName=null`: a hidden class has no normal canonical name.

The classfile `HiddenAdapterDemo$Adapter.class` contains `$` because `Adapter` is nested inside `HiddenAdapterDemo`. That is the actual filename, not a command to type manually. The program uses `getResourceAsStream("AdapterTemplate.class")` so it **does not need an absolute path or hard-coded path outside the classpath**.

## 5. Why Does This Example Actually Need MethodHandle?

### 5.1. Handles Carry Access Rights Checked at Creation Time

Both `upper` and `tag` are **private** methods of `HiddenAdapterDemo`. `MethodHandles.lookup()` is called inside that same class, so it can obtain handles via `findStatic`. Then the hidden template receives the handle as a constructor argument and calls `invokeExact` **without needing to access the private method directly via reflection**.

A `MethodHandle`'s access rights are checked when the handle is created; passing a handle authorized to invoke a private method to other code is passing a **capability**. Therefore, do not hand handles to untrusted code if invoking the target method should not be permitted.

### 5.2. Exact Signatures Are Essential

In the code above, the target type is:

```java
MethodType.methodType(String.class, String.class)
```

Read as `(String)String`. In the template:

```java
return (String) target.invokeExact(input);
```

The static type of `input` is `String`, and the call-site return type is determined by the `(String)` cast. The JVM checks both strictly; if the actual handle were `(int)int` and invoked as `(String)String`, `invokeExact` will not perform implicit conversions and can throw `WrongMethodTypeException`.

The constructor guards against this at adapter creation time:

```java
if (!expected.equals(target.type())) {
    throw new IllegalArgumentException(
            "Expected (String)String, got " + target.type());
}
```

Thus, an adapter with a mismatched signature is rejected **before the first `transform` call**.

### 5.3. Why Must the Factory Call `asType`?

`findConstructor(hiddenClass, methodType(void.class, MethodHandle.class))` returns a handle of type:

```text
(MethodHandle)HiddenClass
```

Here `HiddenClass` denotes the dynamic `Class<?>` created by the JVM; its specific binary type cannot be written directly in source code. If you tried calling:

```java
Adapter a = (Adapter) constructor.invokeExact(upper);
```

the return type inferred at the call site is `Adapter`, whereas the handle actually returns **hiddenClass**: the signature **does not match exactly**. The correct approach in the example:

```java
MethodHandle factory = constructor.asType(
        MethodType.methodType(Adapter.class, MethodHandle.class));
Adapter a = (Adapter) factory.invokeExact(upper);
```

`asType` adapts the return type from the hidden class to the interface that the hidden class **actually implements**. After adaptation, the factory type is `(MethodHandle)Adapter`, matching the `invokeExact` call site.

`asType` does not allow arbitrary casts: only valid conversions work. An adapter version that does not implement `Adapter` could not satisfy this contract through an unsupported cast.

## 6. Distinguishing Hidden Classes from Ordinary Classes

| Criterion | Ordinary Class | Hidden Class |
|---|---|---|
| Typical definition | JVM/class loader loads by binary name; or via `ClassLoader#defineClass` | `Lookup#defineHiddenClass` from `byte[]` |
| Usable with `Class.forName(binaryName)` | Usually yes, if visible to the class loader | Cannot look up the **hidden copy** by name |
| Has a `Class<?>` object | Yes | Yes |
| Can implement interfaces and be instantiated | Yes | Yes |
| `getName()` value | Standard binary name | Name with custom suffix containing `/` |
| `isHidden()` | `false` | `true` |
| Default lifecycle | Strongly tied to the defining class loader | Can be unloaded when no references keep the class alive, even if the loader remains |
| Long-lived public API usage | Usually appropriate | Usually better suited for internal runtime-generated implementation classes |

In the example, `AdapterTemplate.class` **still exists as a normally named classfile on the classpath**. Callers could load the named template by its regular name if accessible. However, the **hidden copy** created by `defineHiddenClass` has its **own class identity**; do not confuse the two entities. The program intentionally interacts only through `hiddenLookup.lookupClass()` and the hidden copy's factory.

A second hidden class defined from the same byte array also has a distinct identity. That is useful for per-batch or per-configuration specialized adapters, but defining excessive hidden classes per request increases definition, verification, linking, and class-metadata memory overhead. Reuse classes/factories as appropriate.

## 7. Lookup Privileges, Packages, Modules, and Nestmates

`defineHiddenClass` is not an API for injecting bytecode into arbitrary packages:

1. **The `Lookup` must have sufficient privilege.** `MethodHandles.lookup()` inside a self-managed class works for the example; `publicLookup()` lacks the required privileges.
2. The bytecode being defined must name a class in the **same package** as the lookup class. Here both `HiddenAdapterDemo` and `AdapterTemplate` reside in `demo.adapter`.
3. Lookup and module/access boundaries still apply. Do not attempt to bypass Java Platform Module System (JPMS) access controls with hidden classes.
4. `defineHiddenClass(bytes, true)` passes `initialize=true`, initializing the defined class before returning. Pass `false` only when you intentionally want lazy JVM initialization under normal rules.

### Is `NESTMATE` Needed in This Example?

No. The template only invokes a `MethodHandle` already legally created in the host; it **does not directly access private fields or methods of the host**. Therefore the sample uses:

```java
lookup.defineHiddenClass(bytes, true);
```

If a hidden class's bytecode design needs to become a **nestmate** of the lookup class to directly access private members within the same nest, the API supports:

```java
lookup.defineHiddenClass(
        bytes,
        true,
        MethodHandles.Lookup.ClassOption.NESTMATE);
```

This is an **illustrative API snippet**, not a required change to the working sample. `NESTMATE` grants private access under nest rules; enable it only when genuinely needed. Do not treat this option as a way to gain access to classes in unrelated modules or packages.

### What Does `STRONG` Affect?

`MethodHandles.Lookup.ClassOption.STRONG` gives the hidden class a strong relationship with its defining class loader, like a normal class. Without `STRONG`, a hidden class can be unloaded once unreferenced even while its loader stays alive.

That does not mean the class vanishes immediately after creation: references to `Class<?>`, instances, the `Lookup`, or related `MethodHandle`s can keep the hidden class alive. For short-lived adapters, the default is usually right; for long-lived caches, design reference retention and eviction deliberately. Do not apply `STRONG` unconditionally.

## 8. Testing Runtime Adapters

Key tests cover **behavior**, **types**, **identity**, **error conditions**, and **lifecycle**.

| Test Case | Setup | Expected Outcome |
|---|---|---|
| Hidden class creation | `defineHiddenClass(bytes, true)` | `lookupClass().isHidden()` is `true` |
| Bind target #1 | Handle `upper(String)` | `"  java 15  "` -> `"JAVA 15"` |
| Bind target #2 | Handle `tag(String)` | `"Java"` -> `"<Java>"` |
| Interface contract | Two instances from factory | Both are `Adapter` and support `transform` |
| Same hidden class | Two instances from same factory | `a.getClass() == b.getClass()` |
| Two definitions | Call `defineHiddenClass` twice on same bytes | The two `Class<?>` values are **not equal** |
| Wrong target signature | Target of type `(int)int` | Constructor rejects with `IllegalArgumentException` |
| Missing resource | Omit `AdapterTemplate.class` from package | Clear resource-missing error (sample throws `IOException`) |
| Underprivileged lookup / wrong package | Mismatched lookup or classfile | Definition fails; surface original error, do not swallow |
| Target throws exception | Target throws `RuntimeException` | Adapter propagates exception; checked `Throwable` wrapped as in sample |
| Hidden class name | `hiddenClass.getName()` | Contains `/`; do not assert a fixed `/0x...` suffix |
| Lifecycle checks | Drop references to class/instances/handles | Do not write tests requiring GC to run immediately |

### Testing a Wrong-Type Target

You can append **the following snippet inside `main`** after creating `factory`:

```java
MethodHandle wrongTarget = lookup.findStatic(
        Math.class, "abs", MethodType.methodType(int.class, int.class));

try {
    Adapter invalid = (Adapter) factory.invokeExact(wrongTarget);
    throw new AssertionError("Expected wrong target type to be rejected");
} catch (IllegalArgumentException expected) {
    System.out.println("wrongTypeRejected=true");
}
```

This snippet is **not in the main program in Section 4**, so adding it produces one extra line on stdout:

```text
wrongTypeRejected=true
```

The mismatch is caught inside the `AdapterTemplate` constructor because `wrongTarget.type()` is `(int)int`, whereas the adapter requires `(String)String`. This is an explicit contract check, distinct from accidentally invoking `invokeExact` with mismatched types and awaiting `WrongMethodTypeException`.

### Notes on Unloading and Performance Tests

Never assert that GC will unload a class within a fixed millisecond window: garbage collection makes no timing guarantees. If you must observe unloading, run observational checks with JDK/JFR tooling across multiple iterations, recording the runtime and GC. Similarly, a single microbenchmark does not prove `MethodHandle` is always faster than reflection or a direct Java call; JIT compilation and call-site structure matter greatly.

## 9. From Example to Production Adapters

### 9.1. When Targets Change Dynamically

In the example, one hidden class serves multiple handles. A factory can cache:

```text
hidden class + constructor handle -> (MethodHandle)Adapter
```

The application layer can then instantiate adapters from configuration. When the target method is an instance method on an object, `Lookup.findVirtual` returns a handle that includes the receiver. Use `bindTo(receiver)` to bind the receiver and narrow the signature to `(String)String`:

```java
// Illustration when Service has String process(String).
MethodHandle method = lookup.findVirtual(
        Service.class,
        "process",
        MethodType.methodType(String.class, String.class));
MethodHandle bound = method.bindTo(service);
```

This is an **illustrative snippet** requiring `Service`, `service`, and a lookup with appropriate access rights. After `bindTo(service)`, the handle no longer has a leading receiver parameter. Pass it to the template only when `bound.type()` is `(String)String`.

When the target has a different signature (e.g., `(CharSequence)String`), decide explicitly whether `asType` conversion is valid or whether explicit adapter logic is needed. Never sacrifice type safety merely to make arbitrary signatures "work".

### 9.2. When Truly New Bytecode Is Needed

Distinguish two implementation variants:

- **Template + hidden definition:** as in Section 4; bytecode structure is prebuilt, targets are chosen at runtime.
- **Generated bytecode + hidden definition:** build `byte[]` for a new class using a reliable classfile/JVM library, then define it via `defineHiddenClass`. This makes sense when adapters need custom methods, fields, or control flow, but you must manage bytecode verification, constant pool, package, Java class-file version, and access rights.

This exercise chooses the first approach to focus on the two core APIs without external bytecode libraries. Do not rely on unsupported internal JDK APIs to emit bytecode when public alternatives exist.

### 9.3. When to Choose a Simpler Alternative

If you only need to adapt a function to a functional interface, lambdas/method references or a plain adapter class are usually easier to write and maintain. Hidden classes add value when you need **runtime-defined auxiliary class types**, flexible identity/lifecycle, or specialized bytecode execution. Never treat hidden classes as a security sandbox: untrusted bytecode still executes within whatever environment and privileges you grant it.

## 10. Common Errors and How to Handle Them

| Symptom | Common Cause | What to Check |
|---|---|---|
| `AdapterTemplate.class not found` | Build packaged only the public class or omitted the resource | Verify `out/demo/adapter/AdapterTemplate.class` and JAR/classpath |
| `IllegalArgumentException` in `defineHiddenClass` | Bytecode package differs from lookup or invalid classfile for API | Check classfile package declaration and lookup class |
| `IllegalAccessException` in `defineHiddenClass` | Lookup lacks required privileges | Obtain lookup in an authorized class; check module/package boundaries |
| `NoSuchMethodException` in `findConstructor` | Constructor does not match `(MethodHandle)void` | Verify exact parameter types and template bytecode |
| `WrongMethodTypeException` | `invokeExact` uses a descriptor different from `MethodHandle.type()` | Align static argument/return types; adapt via `asType` when valid |
| `IllegalArgumentException` from template constructor | Target handle does not have signature `(String)String` | Normalize or reject targets at bind time |
| `ClassCastException` casting to `Adapter` | Hidden class does not actually implement the expected interface | Fix template rather than adding casts |
| `ClassNotFoundException` looking up hidden class by name | Hidden classes cannot be looked up by class-loader name | Retain the `Class<?>` and `Lookup` returned by `defineHiddenClass` |
| Using `publicLookup()` causes access error | Public lookup lacks privileges | Use a lookup with appropriate privileges per API |
| Unbounded number of classes defined | Creating a hidden class per request or leaking references | Cache factories, define lifecycle policy, monitor class metadata |
| Test outputs vary by locale | Normalization depends on default locale | Pass `Locale.ROOT` for locale-neutral logic |

**Never handle class-definition failures by silently retrying with different bytecode or ignoring exceptions.** Log the package, target signature, and appropriate cause; avoid logging sensitive bytecode/handles if doing so could expose internal logic.

## 11. Reinforcement Exercises

**Exercise 1 — Add a new target.** Write `private static String brackets(String input)` returning `"[" + input + "]"`. Look up the handle via `lookup.findStatic` and pass it to `factory`. For `"A"`, the output is `[A]`. No new hidden class definition is needed because the contract stays `(String)String`.

**Exercise 2 — Two calls to `defineHiddenClass`.** Use the same `bytes` to define two hidden classes, retrieve `Class<?>` from both returned lookups, and compare with `==`. Answer: `false` — they have distinct class identities. The Section 4 program defines the class **once**, so both adapters there share the same class identity.

**Exercise 3 — Substitute `Math.abs(int)`.** Use `MethodHandles.lookup().findStatic(Math.class, "abs", MethodType.methodType(int.class, int.class))` and pass it to `factory`. The adapter rejects it with `IllegalArgumentException` because it violates `(String)String`. Do not "fix" this by removing the signature check and hoping `invokeExact` converts types automatically.

**Exercise 4 — Why can the hidden class still implement `Adapter`?** Because the template classfile declares `implements HiddenAdapterDemo.Adapter`, and defining a hidden class preserves the class's execution semantics and type hierarchy. Being "hidden" changes name-based lookup and lifecycle rules, not casting to implemented interfaces.

**Exercise 5 — Is `NESTMATE` required to call private `upper`?** In this sample, **no**. `upper` was validly looked up inside the host and turned into a `MethodHandle`. The hidden template merely invokes that handle. `NESTMATE` is needed only when hidden-class bytecode wants **direct** JVM access to private members of the same nest.

**Exercise 6 — Should a hidden class be created per request?** Usually no. Defining a new class has cost, and retaining many `Class<?>`/`Lookup`/`MethodHandle` objects can grow class-metadata memory. Reuse a cached hidden class/factory when requests share adapter structure; create a new one only when distinct identity or bytecode structure is genuinely required.

## 12. Pre-Production Checklist

1. Confirm the goal **genuinely needs a hidden class** rather than a plain Java adapter or lambda.
2. Define the interface and **`MethodType` contract** before generating bytecode.
3. Use a **valid lookup** in the right package and module; drop options like `NESTMATE` if unused.
4. Use **only trusted class bytes**; hidden classes do not sandbox bytecode.
5. Verify packaged classfile resources; test both directory classpath and real packaged artifacts.
6. Normalize and validate **handle signatures** before the first invocation.
7. Distinguish **hidden class identity** from the normally named template classfile.
8. Establish a caching and lifecycle strategy and monitor class-definition overhead in production.
9. Test adapter creation, target selection, exception handling, and execution on the target JDK.
10. Use a Java version currently supported by your organization and re-test when upgrading runtimes.

## 13. Key Takeaways

A **runtime adapter using a hidden class + MethodHandle** consists of three cooperating pieces: **the interface contract**, **bytecode defined as a hidden class at runtime**, and **a handle pointing to the target method**. `defineHiddenClass` creates the class; `findConstructor` combined with `asType` builds a type-safe factory; `invokeExact` invokes the target with an exact signature.

Hidden classes solve **dynamic definition and lifecycle management of implementation classes**. `MethodHandle` solves **dynamic referencing and invocation of behavior**. Use both when the benefits justify the added complexity, with clear management of lookup privileges and memory.

### Official Further Reading

- [OpenJDK JEP 371 — Hidden Classes (Java 15)](https://openjdk.org/jeps/371)
- [Java SE 25 — MethodHandles.Lookup: defineHiddenClass, findConstructor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [Java SE 25 — MethodHandle: invokeExact, invoke, asType, bindTo](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html)
- [Java SE 25 — MethodHandles.Lookup.ClassOption: NESTMATE, STRONG](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html)
- [Java SE 25 — Class.isHidden](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html)
- [Oracle JDK 15 Release Notes — Hidden Classes](https://www.oracle.com/java/technologies/javase/15-relnote-issues.html)
