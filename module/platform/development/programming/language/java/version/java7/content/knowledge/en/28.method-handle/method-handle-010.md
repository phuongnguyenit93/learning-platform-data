# MethodHandle in Java: CallSite and the Role of invokedynamic

## 1. Why Does Java Need CallSite and invokedynamic?

In ordinary Java code, the compiler typically knows the kind of method invocation and emits the corresponding bytecode instruction such as `invokevirtual`, `invokestatic`, `invokeinterface`, or `invokespecial`. However, runtimes also need a mechanism to **link a call site's behavior when the program executes**: for example, dynamic-language compilers targeting the JVM, lambda expressions, method references, or optimized string concatenation.

Since **Java 7**, the JVM includes the `invokedynamic` bytecode instruction and the `java.lang.invoke` package, comprising `MethodHandle`, `MethodType`, and `CallSite`. This feature **is still actively used in Java 17+**, not a legacy API. Modern features built on top of it include:
- **Lambda expressions/method references** introduced in Java 8, typically linked via `LambdaMetafactory`.
- **String concatenation `+`** in bytecode emitted by Java 9+ `javac`, typically linked via `StringConcatFactory`.
- Language runtimes and frameworks that use custom bootstrap methods to manage dynamic call sites.

The lesson **"CallSite and the Role of invokedynamic"** belongs to the **"MethodHandle"** topic. Three distinct objects must be separated:

1. **`MethodHandle`** — a typed reference to an invocable behavior; similar to a JVM-managed "function pointer," with Java typing and access checks.
2. **`CallSite`** — a holder for a target `MethodHandle` (*target*) of a dynamic call site. The target may be constant or mutable depending on the subclass.
3. **`invokedynamic`** — a JVM instruction that, upon linking, obtains a `CallSite` from a *bootstrap method* and then executes via that site's target.

**Key takeaway:** `MethodHandle` specifies **what to invoke**, `CallSite` specifies **which handle the call site currently links to**, and `invokedynamic` is the **bytecode instruction using dynamic linkage established by a bootstrap**.

## 2. Building Blocks in `java.lang.invoke`

### 2.1. `MethodType`: exact signature of a call site

A `MethodType` describes a return type and parameter types:

```java
MethodType type =
        MethodType.methodType(String.class, String.class);
```

`type` above is `(String)String`: accepts one `String` and returns one `String`. While Java source uses generic parameters, `MethodType` carries the actual JVM types after erasure, including primitives and reference classes, rather than full generic signatures.

Examples:
- `MethodType.methodType(void.class)` is `()void`.
- `MethodType.methodType(int.class, int.class, int.class)` is `(int,int)int`.
- `MethodType.methodType(String.class, String.class)` is `(String)String`.

### 2.2. `MethodHandles.Lookup`: access control context

`MethodHandles.lookup()` creates a `Lookup` bound to the caller's location, used to find `MethodHandle`s under Java's access-control and module boundaries. For example:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandle target = lookup.findStatic(
        SomeClass.class,
        "work",
        MethodType.methodType(String.class, String.class));
```

This is an **illustrative snippet**; `SomeClass.work(String)` must exist and the caller must have permission to look it up. If the name or signature is wrong, or access is denied, `findStatic` throws `NoSuchMethodException` or `IllegalAccessException`.

**Do not treat `MethodHandle` as a valid way to bypass `private` access or module boundaries automatically.** A bootstrap method also receives an appropriately scoped `Lookup` provided by the JVM.

### 2.3. `MethodHandle`: the invocable object

`MethodHandle.invokeExact(...)` uses the signature **at the Java call site itself**, which must match the handle's type strictly. A Java call site may require a cast on the result so the compiler emits the exact descriptor.

```java
String output = (String) target.invokeExact("Ada");
```

This is a snippet inside a method declaring `throws Throwable` or handling errors. If the expected descriptor at the Java call site is incompatible, `WrongMethodTypeException` occurs. `invoke(...)` offers broader type adaptation than `invokeExact`, yet does not make arbitrary conversions valid.

### 2.4. `CallSite`: holder of the target

`java.lang.invoke.CallSite` is an abstract class. Three standard subclasses in Java 17:
- `ConstantCallSite` — **fixed** target.
- `MutableCallSite` — target mutates like an ordinary field; provides `syncAll(...)` to publish updates.
- `VolatileCallSite` — target mutates with **volatile memory semantics**.

A `CallSite` provides `type()`, `getTarget()`, `setTarget(...)` (depending on subclass), and `dynamicInvoker()`. A call site may be linked to an `invokedynamic` instruction **or exist standalone** as a Java object (*free-floating CallSite*).

## 3. Role Diagram: Bootstrap Method → CallSite → MethodHandle

```text
Java source / other-language compiler
                |
                | compiles
                v
       Class file (bytecode)
                |
                +-- invokedynamic name + descriptor
                |
                +-- BootstrapMethods attribute
                       |
                       | JVM resolves/linkage
                       v
                Bootstrap method
                (Lookup, String, MethodType, ...)
                       |
                       | returns a CallSite
                       v
                    CallSite
                     | type: (String)String
                     | target: MethodHandle
                     v
                   MethodHandle
                       |
                       | invoke with runtime operands
                       v
                   Java behavior
```

Unlike static calls, `invokedynamic` bytecode **does not hard-code a target method like an ordinary `invokestatic` instruction**. At link time, the JVM asks a bootstrap method to produce a `CallSite` matching the signature. Subsequent executions at that call site invoke the target provided by the `CallSite`.

If the `CallSite` is a `ConstantCallSite`, the target is permanent; if it is a `MutableCallSite` or `VolatileCallSite`, runtime code can switch the target, yet **cannot alter the call site's `MethodType`**.

### 3.1. Two distinct phases

**Linkage phase:** The JVM resolves the call site's symbolic reference, prepares bootstrap arguments, and obtains a `CallSite`. The bootstrap does not rerun on every method invocation.

**Invocation phase:** Runtime operands are passed to the target `MethodHandle`. Invocations can execute repeatedly once linkage completes.

**Subtle note:** when multiple threads race to resolve the same symbolic reference, the JVMS allows the bootstrap method to be invoked more than once during contention, while **only one valid resolved `CallSite` is selected to link the call site per JVM rules**. Therefore, never build business logic assuming a bootstrap executes with "strictly one side effect" under concurrent races. In normal operation, repeated invocations at an already-linked call site do not rerun the bootstrap.

### 3.2. Linkage is not reflection on every call

On each invocation, the JVM does not perform a fresh `Class.getMethod()` or full reflection lookup. The bootstrap already resolved a typed target, enabling the JVM to optimize the call chain. Exact JIT/inlining behavior varies by runtime and version; **do not claim every `invokedynamic` is always faster than ordinary calls**.

## 4. Contract of `CallSite`

A `CallSite` holds a target:

```java
CallSite site = new ConstantCallSite(target);
MethodType signature = site.type();
MethodHandle current = site.getTarget();
MethodHandle dynamic = site.dynamicInvoker();
```

This snippet requires `target` to be already created and non-null.

### 4.1. `type()` never changes when relinking

A `CallSite`'s type is fixed at creation time; `setTarget(newTarget)` on a mutable/volatile site requires **`newTarget.type().equals(site.type())`**. Type mismatch throws `WrongMethodTypeException`.

For example, a site of type `(String)String` cannot switch its target to `(int)int` via a simple `setTarget`. If parameter adaptation is intended, supply a **checked adapted `MethodHandle`** (e.g., via `asType` where valid) so the final target still has the exact signature.

### 4.2. `getTarget()` and `dynamicInvoker()` are not the same

- `getTarget()` reads a `MethodHandle` representing the **target at the instant of the read** (with subclass memory semantics).
- `dynamicInvoker()` creates or returns a handle that **forwards invocations to the site's current target**.

For `ConstantCallSite`, because the target never changes, `dynamicInvoker()` can simply return the permanent target. For mutable/volatile sites, the dynamic invoker **tracks the currently linked target**, differing from a handle snapshot captured earlier via `getTarget()`.

### 4.3. Do not confuse CallSite with an arbitrary function variable

A `CallSite` carries a **fixed method signature**, linkage rules, and JVM integration with `invokedynamic`. It is not an `Object` holding arbitrary functions callable with any types. This matters for:
- Bootstrap type checks.
- JVM optimization potential.
- Target replacement rules when changing behavior.
- `WrongMethodTypeException` when signatures mismatch.

## 5. `ConstantCallSite`: Permanent Linkage

`ConstantCallSite` holds a permanent target:

```java
MethodHandle hello = lookup.findStatic(
        Demo.class, "hello",
        MethodType.methodType(String.class, String.class));
ConstantCallSite site = new ConstantCallSite(hello);
String result =
        (String) site.dynamicInvoker().invokeExact("Ada");
```

This is an illustrative snippet; `Demo.hello` and `lookup` must exist. The complete program below uses `CallSiteIndyDemo`.

**Characteristics:**
- `getTarget()` never switches to another handle after construction.
- `setTarget(...)` **always throws `UnsupportedOperationException`**.
- `dynamicInvoker()` returns the constant target (see Javadoc).
- Ideal for bootstraps where a call site links once and keeps its target indefinitely.

Distinguish **an unchanging target reference** from **a target method always returning the same value**. The referenced method can still read parameters, mutable state, or varying data sources. `ConstantCallSite` does not make the target's logic a pure mathematical function.

### 5.1. Why not modify the target?

Because the JVM can exploit the invariant that the linkage is immutable. If runtime target switching is needed, select a relinkable `CallSite` subclass rather than trying to mutate it with reflection or `Unsafe`.

### 5.2. When is it appropriate?

- Lambda factory bootstraps creating fixed `CallSite`s.
- String concatenation factories linking a concatenation expression.
- Method dispatch whose target rule never changes for that call site.
- Custom language runtimes with stable linkages.

Not every lambda in Java generates an inner class under a rigid old scheme; the specification permits multiple strategies for producing function objects. What matters is the `CallSite` *contract* and the bootstrap's function.

## 6. `MutableCallSite`: Changing Targets While Preserving Signature

Initialization:

```java
MutableCallSite site = new MutableCallSite(handleA);
MethodHandle invoker = site.dynamicInvoker();

// Initially: invoker forwards calls to handleA.
site.setTarget(handleB);
MutableCallSite.syncAll(new MutableCallSite[]{site});

// After synchronization: subsequent calls use the new target.
```

This snippet assumes `handleA` and `handleB` share the exact same `MethodType`. `setTarget` is not a signature-changing operation.

### 6.1. Why does saving `dynamicInvoker` differ from saving `getTarget`?

If you save `MethodHandle saved = site.getTarget()` and later relink the site, `saved` **still points to the old handle**. By contrast, the handle from `site.dynamicInvoker()` always dispatches through the target currently managed by the site.

```text
site.target = HELLO
saved  = site.getTarget()      -> HELLO
dynamic = site.dynamicInvoker -> delegates to site.target

site.setTarget(GOODBYE)
MutableCallSite.syncAll(...)

saved.invokeExact(...)          -> HELLO
dynamic.invokeExact(...)        -> GOODBYE
```

This updates the **CallSite's binding**, not the contents of any previously saved `MethodHandle`.

### 6.2. Does `MutableCallSite` have volatile semantics?

**No.** `getTarget()/setTarget()` behave like reads/writes of an ordinary non-volatile field. If thread A calls `setTarget` and thread B invokes the site **without proper synchronization**, thread B may continue observing the stale target indefinitely.

Java SE 17 provides `MutableCallSite.syncAll(MutableCallSite[] sites)` to force readers to discard cached targets per the API contract.

### 6.3. Using `syncAll`

```java
site.setTarget(newTarget);
MutableCallSite.syncAll(new MutableCallSite[]{site});
```

After `syncAll`, future readers observe the updated target per the contract. However:
- In-flight calls already executing the old target **are not rewound**.
- Between `setTarget` and `syncAll`, one thread **may see the new target** while another still sees the old one.
- `syncAll` **does not form an atomic transaction** across multiple CallSites; it forces publication, not simultaneous cutover across all sites.
- Coordinate `setTarget`/`syncAll` with appropriate mutual exclusion to avoid racing writers.
- `syncAll` can be expensive and should be used sparingly; batch multiple updates where possible rather than syncing continuously.

### 6.4. `MutableCallSite(MethodType)` creates a special initial target

```java
MutableCallSite blank = new MutableCallSite(
        MethodType.methodType(String.class, String.class));
```

The type-only constructor does not link a real method yet; the initial target is a handle that **throws `IllegalStateException` when invoked**. Before using the `CallSite` (or returning it from a bootstrap), call `setTarget(...)` with a `MethodHandle` of the exact type. Never assume a site constructed from `MethodType` is already "successfully linked" merely because the constructor returned.

## 7. `VolatileCallSite`: Relinking with Volatile Visibility

`VolatileCallSite` has an API similar to `MutableCallSite`, except reading and writing the target has **`volatile` field memory semantics**:

```java
VolatileCallSite site = new VolatileCallSite(handleA);
MethodHandle invoker = site.dynamicInvoker();
site.setTarget(handleB); // volatile write to target
```

When another thread reads the target or invokes via `dynamicInvoker`, updates are observed under volatile semantics; **`VolatileCallSite.syncAll` is unnecessary**, and the class does not define `syncAll`.

### 7.1. Trade-offs

| Criterion | MutableCallSite | VolatileCallSite |
| --- | --- | --- |
| Target can change | Yes | Yes |
| Memory semantics | Ordinary field | Volatile field |
| Cross-thread publication | Needs explicit sync; `syncAll` when required | Target reads/writes have volatile semantics |
| `syncAll` API | Yes | No |
| Cost/optimization | Can optimize well for rare relinks | May incur volatile access cost |
| When to use | Infrequent updates, controlled batch relinking | Frequent updates requiring prompt cross-thread visibility |

Never guess performance from class names alone. Real benchmarks and workload characteristics decide. `VolatileCallSite` does not make **all mutable data accessed by the target** thread-safe; it only governs target-reference synchronization and its happens-before edges.

### 7.2. Volatile does not swap an in-progress invocation mid-flight

If one thread has already entered the old target, replacing the `CallSite` target in another thread **does not abort or restart** the active call. Subsequent invocations pick up the new target per guaranteed memory semantics; it is not a hot-swap transaction over arbitrary program logic.

## 8. Comparison Table of All Three CallSites

| API / rule | ConstantCallSite | MutableCallSite | VolatileCallSite |
| --- | --- | --- | --- |
| Initial target from MethodHandle | Yes | Yes | Yes |
| Constructor taking MethodType | Protected-special hook | Yes, target throws `IllegalStateException` until set | Yes, target throws `IllegalStateException` until set |
| Fixed `type()` | Yes | Yes | Yes |
| `getTarget()` | Fixed target | Reads like ordinary field | Reads like volatile field |
| `setTarget(newTarget)` | Always `UnsupportedOperationException` | Yes, type must match | Yes, type must match |
| `dynamicInvoker()` | Yes, fixed | Tracks current target | Tracks current target |
| `syncAll` | No | Yes | Not needed / absent |
| Does changing target change MethodType? | No | No | No |
| Best suited for | Fixed linkage | Batch-synchronized relinking | Relinking needing strict cross-thread visibility |
| Do other threads see updates automatically? | No updates | Not guaranteed without synchronization | Yes, per volatile semantics |

**All three belong to `java.lang.invoke`, existed in Java 7, and remain supported in Java 17+.** Do not classify them as deprecated APIs.

## 9. What Does invokedynamic Actually Do When the JVM Links a Call Site?

### 9.1. What is inside the class file?

An `invokedynamic` instruction references a **`CONSTANT_InvokeDynamic_info`** entry in the constant pool. That entry contains:
- `bootstrap_method_attr_index` pointing into the `BootstrapMethods` attribute.
- `name_and_type_index` specifying the **name** and **method descriptor** of the call site.

A bootstrap method can receive:
1. `MethodHandles.Lookup` in the call site's context.
2. `String` symbolic name.
3. `MethodType` describing the call site's signature.
4. Additional **static bootstrap arguments** placed in the constant pool by the compiler if needed by the bootstrap.

The bootstrap returns a **`CallSite`** whose `MethodType` matches the call site. The JVM links the call site to that `CallSite` and executes via its target; the target need not be determined at compile time.

### 9.2. Separating static bootstrap arguments from runtime operands

```text
Static linkage data (class file):
    name, descriptor, bootstrap handle, optional constants
                       |
                       v
                  Bootstrap method
                       |
                       v
                    CallSite

Runtime operands (when invokedynamic executes):
    args for target.invoke(...)
                       |
                       v
             target MethodHandle
```

Do not confuse arguments used to **construct the `CallSite`** with arguments passed to the **target on every invocation**. For instance, lambda capture passes dynamic operands to construct a function object, while static args describe the functional interface and implementation method.

### 9.3. Mismatches and linkage errors

Common issues:
- Bootstrap fails to return a valid `CallSite`.
- `CallSite` target type differs from the descriptor required by `invokedynamic`.
- Bootstrap lacks access to the target method to link.
- Bootstrap throws an exception or fails initialization.
- Target is set to an incompatible `MethodType`.

During JVM linkage, bootstrap failures surface as **`BootstrapMethodError`**. Invocations via `MethodHandle.invokeExact` or `CallSite.setTarget` can also raise `WrongMethodTypeException` on signature mismatches; the exact exception and timing depend on which step failed. Never "fix" type errors with baseless casts.

### 9.4. invokedynamic cannot be written directly in ordinary Java syntax

There is no Java source statement like `invokedynamic x()` to call like an ordinary method. Compilers and JVM bytecode emit this instruction. To **generate custom `invokedynamic` call sites**, you normally use a compiler, class-file generator, or tested bytecode library. Do not add external libraries just to understand the concept; `CallSite.dynamicInvoker()` demonstrates forwarding semantics directly in Java code.

## 10. Custom Bootstrap Methods: Understanding Their Exact Role

A simple bootstrap method may look like:

```java
static CallSite bootstrap(
        MethodHandles.Lookup caller,
        String name,
        MethodType type) throws ReflectiveOperationException {

    if (!"hello".equals(name)) {
        throw new IllegalArgumentException("unknown name");
    }

    MethodHandle target = caller.findStatic(
            Demo.class, "hello",
            MethodType.methodType(String.class, String.class));

    return new ConstantCallSite(target.asType(type));
}
```

This is an **illustrative snippet**; `Demo.hello` must exist and `caller` must have access. `asType(type)` ensures the target matches `type`; invalid adaptations fail with an error.

When the JVM executes an actual `invokedynamic`, it supplies the first three arguments (plus any static bootstrap args at the call site) and uses the returned `CallSite` to link. **Calling `bootstrap(...)` directly from Java only tests the bootstrap logic**; it does not emit a new `invokedynamic` instruction.

### 10.1. Purpose of `Lookup caller`

The bootstrap looks up members using the caller's access privileges. It cannot arbitrarily bypass module encapsulation. Never pass a sensitive `Lookup` to untrusted code without evaluating its privilege scope.

### 10.2. What must be validated before returning?

- `name` and linkage metadata are recognized.
- `type` matches the call-site signature and target signature.
- `MethodHandle` is non-null.
- Access rights are valid.
- Static arguments are validated so handles to unintended behaviors are never created.
- Side effects are minimal, avoiding reliance on bootstrap invocation counts.
- If caching bootstrap results, handle lifecycle and classloader boundaries properly.

### 10.3. When is writing a manual bootstrap unnecessary?

Most Java application code **never needs** to construct `CallSite`s manually. Writing lambdas, method references, string concatenation, or using standard libraries already prompts the compiler and runtime to use the necessary mechanisms. Custom bootstraps are needed mainly for language runtimes, bytecode tooling, or dynamic-dispatch frameworks with explicit requirements.

## 11. Lambda Expressions: A Real Application of invokedynamic

In Java 8+:

```java
Function<String, String> upper =
        text -> text.toUpperCase(Locale.ROOT);

String result = upper.apply("abc"); // ABC
```

This snippet requires importing `java.util.Locale` and `java.util.function.Function`.

Java compilers typically compile lambdas into an **`invokedynamic`** linked by `LambdaMetafactory.metafactory` (or `altMetafactory`). Its goal is to **produce an object implementing the functional interface**, which is distinct from invoking `Function.apply` afterward.

Three key stages:
1. **Linkage:** metafactory prepares a `CallSite` that constructs the function object.
2. **Capture:** executing `invokedynamic` creates/returns the function object, capturing any enclosing variables.
3. **Invocation:** calling the functional interface's abstract method on that object executes the chosen implementation method.

Do not assume every lambda expression generates a static anonymous inner class as in older bytecode. The runtime is free to optimize or reuse function objects per specification; never rely on `==` identity comparison between two lambdas in business logic.

## 12. String Concatenation: A Common Application in Modern Java

Example:

```java
String name = "Mia";
int number = 7;
String text = name + "#" + number; // Mia#7
```

On **JDK 17 with default `javac`**, string concatenation expressions with non-constant operands are compiled using `invokedynamic`, typically referencing the bootstrap `StringConcatFactory.makeConcatWithConstants`.

This lets the runtime choose or tune the concatenation strategy rather than forcing the compiler to emit a rigid `new StringBuilder`/`append` sequence in bytecode.

**Clarifying limits:**
- This is a **`javac`/JDK compilation choice** for eligible code; specifications do not promise every compiler/version emits identical bytecode.
- Purely constant concatenation expressions may be **constant-folded** by the compiler with no `invokedynamic`.
- Using `StringConcatFactory` does not make `+` a security primitive or alter Java source semantics for string concatenation.

Use `javap -c -v` to inspect the **actual compiled class file**.

## 13. Standalone Java 17+ Example: All Three CallSites, Manual Bootstrap, Lambda, and Concat

The program **`CallSiteIndyDemo.java`** requires no external libraries outside the JDK. It demonstrates:

1. `ConstantCallSite` holding `hello`; `setTarget` is rejected.
2. `MutableCallSite` switching target `hello → goodbye`, followed by `syncAll`; `dynamicInvoker` sees the new target while a previously saved `getTarget` still calls the old target.
3. Setting a `(int)int` `MethodHandle` is rejected when the site requires `(String)String`.
4. `MutableCallSite(MethodType)` with no target yet throws `IllegalStateException` when invoked, then succeeds after `setTarget`.
5. `VolatileCallSite` target updated on the main thread and read by a worker via `dynamicInvoker`; test uses `CountDownLatch` for timing coordination.
6. Calling `manualBootstrap` directly to create a `ConstantCallSite` and invoke `dynamicInvoker`. **This is not an `invokedynamic` instruction**.
7. Real Java lambda and string concatenation in source; `javap -c -v` on the class file confirms `invokedynamic` with `LambdaMetafactory` and `StringConcatFactory` bootstraps.

### 13.1. Complete `CallSiteIndyDemo.java` file

```java
import java.lang.invoke.*;
import java.util.Locale;
import java.util.concurrent.*;
import java.util.function.Function;

public final class CallSiteIndyDemo {
    static void check(boolean yes, String message) {
        if (!yes) throw new AssertionError(message);
    }

    public static String hello(String name) {
        return "hello:" + name;
    }

    public static String goodbye(String name) {
        return "goodbye:" + name;
    }

    public static int twice(int n) {
        return n * 2;
    }

    static CallSite manualBootstrap(MethodHandles.Lookup lookup,
                                    String name, MethodType type)
            throws ReflectiveOperationException {
        if (!"hello".equals(name)) {
            throw new IllegalArgumentException("unsupported name");
        }
        MethodHandle target = lookup.findStatic(
                CallSiteIndyDemo.class,
                "hello",
                MethodType.methodType(String.class, String.class));
        return new ConstantCallSite(target.asType(type));
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        MethodType type = MethodType.methodType(String.class, String.class);
        MethodHandle hello = lookup.findStatic(
                CallSiteIndyDemo.class, "hello", type);
        MethodHandle goodbye = lookup.findStatic(
                CallSiteIndyDemo.class, "goodbye", type);
        MethodHandle intTarget = lookup.findStatic(
                CallSiteIndyDemo.class, "twice",
                MethodType.methodType(int.class, int.class));

        ConstantCallSite constant = new ConstantCallSite(hello);
        check(constant.type().equals(type), "constant type");
        String fixed = (String) constant.dynamicInvoker().invokeExact("Ada");
        check("hello:Ada".equals(fixed), "constant invocation");
        System.out.println("constant.value=" + fixed);
        boolean immutable = false;
        try {
            constant.setTarget(goodbye);
        } catch (UnsupportedOperationException expected) {
            immutable = true;
        }
        check(immutable, "constant target can change");
        System.out.println("constant.relinkRejected=" + immutable);

        MutableCallSite mutable = new MutableCallSite(hello);
        MethodHandle dynamic = mutable.dynamicInvoker();
        MethodHandle oldSnapshot = mutable.getTarget();
        String before = (String) dynamic.invokeExact("Ada");
        check("hello:Ada".equals(before), "mutable before");
        mutable.setTarget(goodbye);
        MutableCallSite.syncAll(new MutableCallSite[]{mutable});
        String after = (String) dynamic.invokeExact("Ada");
        String cached = (String) oldSnapshot.invokeExact("Ada");
        check("goodbye:Ada".equals(after), "mutable current target");
        check("hello:Ada".equals(cached), "snapshot handle must remain old");
        System.out.println("mutable.before=" + before);
        System.out.println("mutable.after=" + after);
        System.out.println("mutable.savedOldTarget=" + cached);

        boolean wrongType = false;
        try {
            mutable.setTarget(intTarget);
        } catch (WrongMethodTypeException expected) {
            wrongType = true;
        }
        check(wrongType, "target type changed");
        System.out.println("mutable.wrongTypeRejected=" + wrongType);

        MutableCallSite blank = new MutableCallSite(type);
        boolean blankFails = false;
        try {
            String ignored = (String) blank.dynamicInvoker().invokeExact("Ada");
        } catch (IllegalStateException expected) {
            blankFails = true;
        }
        check(blankFails, "blank call site should throw");
        blank.setTarget(hello);
        String initialized = (String) blank.dynamicInvoker().invokeExact("Ada");
        check("hello:Ada".equals(initialized), "blank init");
        System.out.println("mutable.uninitializedThrows=" + blankFails);
        System.out.println("mutable.initialized=" + initialized);

        VolatileCallSite volatileSite = new VolatileCallSite(hello);
        String volatileBefore = (String) volatileSite.dynamicInvoker()
                .invokeExact("Ada");
        check("hello:Ada".equals(volatileBefore), "volatile initial");
        CountDownLatch go = new CountDownLatch(1);
        ExecutorService executor = Executors.newSingleThreadExecutor();
        String otherThread;
        try {
            Future<String> future = executor.submit(() -> {
                if (!go.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("worker timed out");
                }
                try {
                    return (String) volatileSite.dynamicInvoker()
                            .invokeExact("Ada");
                } catch (Throwable cause) {
                    throw new RuntimeException(cause);
                }
            });
            volatileSite.setTarget(goodbye);
            go.countDown();
            otherThread = future.get(5, TimeUnit.SECONDS);
        } finally {
            go.countDown();
            executor.shutdownNow();
            check(executor.awaitTermination(5, TimeUnit.SECONDS),
                    "worker not terminated");
        }
        check("goodbye:Ada".equals(otherThread), "volatile update");
        System.out.println("volatile.before=" + volatileBefore);
        System.out.println("volatile.otherThreadAfterUpdate=" + otherThread);

        CallSite constructed = manualBootstrap(lookup, "hello", type);
        String direct = (String) constructed.dynamicInvoker().invokeExact("Bao");
        check("hello:Bao".equals(direct), "bootstrap result");
        System.out.println("bootstrap.manualCallSite=" + direct);
        System.out.println("bootstrap.type=" + constructed.type());

        Function<String, String> lambda =
                text -> text.toUpperCase(Locale.ROOT);
        check("ABC".equals(lambda.apply("abc")), "lambda");
        System.out.println("lambda.output=" + lambda.apply("abc"));
        String name = "Mia";
        int number = 7;
        String concat = name + "#" + number;
        check("Mia#7".equals(concat), "concat");
        System.out.println("concat.output=" + concat);
        System.out.println("checks=PASS");
    }
}
```

### 13.2. Compile, run, and inspect bytecode commands

```bash
javac -encoding UTF-8 CallSiteIndyDemo.java
java CallSiteIndyDemo
javap -c -v CallSiteIndyDemo
```

These commands **ran successfully** on JDK 17+. `javap -c -v` prints constant pool entries, bytecode, and `BootstrapMethods`. Full `javap` output is lengthy and varies by compiler; do not hard-code specific constant-pool indices or bytecode offsets.

### 13.3. Verified exact stdout of `java CallSiteIndyDemo`

```text
constant.value=hello:Ada
constant.relinkRejected=true
mutable.before=hello:Ada
mutable.after=goodbye:Ada
mutable.savedOldTarget=hello:Ada
mutable.wrongTypeRejected=true
mutable.uninitializedThrows=true
mutable.initialized=hello:Ada
volatile.before=hello:Ada
volatile.otherThreadAfterUpdate=goodbye:Ada
bootstrap.manualCallSite=hello:Bao
bootstrap.type=(String)String
lambda.output=ABC
concat.output=Mia#7
checks=PASS
```

The program exited with **exit code 0** and printed `checks=PASS`. This is actual test output on the JDK in the lesson environment, not speculative stdout.

### 13.4. Reading `ConstantCallSite` results

`constant.value=hello:Ada` because the initial target points to `hello(String)`. Calling `constant.setTarget(goodbye)` throws `UnsupportedOperationException`, printing `constant.relinkRejected=true`. This demonstrates **permanent linkage at the CallSite level**, without preventing the target method from reading arbitrary arguments.

### 13.5. Reading `MutableCallSite` results

`mutable.before=hello:Ada` and `mutable.after=goodbye:Ada` show **the same dynamic invoker** switching from the old target to the new target. `mutable.savedOldTarget=hello:Ada` illustrates that a `MethodHandle` saved from `getTarget()` **does not automatically update** with the CallSite.

`mutable.wrongTypeRejected=true` comes from attempting to switch to an `(int)int` handle. `mutable.uninitializedThrows=true` proves the `MethodType` constructor creates a throwing initial target until initialized.

### 13.6. Reading `VolatileCallSite` results

The worker thread waits on a latch and calls `volatileSite.dynamicInvoker()` after `main` calls `setTarget(goodbye)`. Output is `volatile.otherThreadAfterUpdate=goodbye:Ada`.

**Do not claim this test in isolation proves volatile memory effects:** the test also uses `CountDownLatch` for ordering and memory visibility. **The volatile guarantee comes from the Javadoc and Java Memory Model**, while the program verifies the API and a valid thread-coordination scenario.

### 13.7. Reading `bootstrap.manualCallSite` results

`manualBootstrap(...)` constructs a `ConstantCallSite`, and Java code calls `constructed.dynamicInvoker()`, returning `hello:Bao`. This line illustrates a bootstrap **returning a CallSite of the right type**. **It is not a hand-written JVM `invokedynamic` instruction**.

### 13.8. Why do `lambda.output` and `concat.output` appear?

Both Java language features are compiled by JDK 17 into dynamic invocation bytecode. Outputs:
- `lambda.output=ABC`.
- `concat.output=Mia#7`.

Do not infer from stdout alone that bytecode uses `invokedynamic`; inspect the class file with **`javap`**. The `javap` check below provides that proof.

## 14. Using `javap -c -v` to Observe Real invokedynamic

After compiling:

```bash
javap -c -v CallSiteIndyDemo
```

Look for:
- Opcode **`invokedynamic`** in the `Code` sections.
- `InvokeDynamic` entries in the constant pool.
- `BootstrapMethods` attribute.
- A bootstrap method handle named **`LambdaMetafactory.metafactory`** for the lambda.
- A bootstrap method handle named **`StringConcatFactory.makeConcatWithConstants`** for string concatenation.

The test environment verified:

```text
javap.invokedynamicPresent=true
javap.lambdaBootstrapPresent=true
javap.stringConcatBootstrapPresent=true
```

These three lines are a **boolean summary from a PowerShell check over `javap` output**, not raw `javap` output or stdout of the Java program. Results reflect the class file compiled in the test environment. Constant-pool indices, synthetic method names, and opcode counts may vary across compilers and JDK versions.

### 14.1. Why inspect bytecode even though the Java demo uses MethodHandle?

Calling:

```java
String x = (String) someHandle.invokeExact("Ada");
```

is not the same as emitting your own `invokedynamic` instruction. `invokeExact` is a special *signature-polymorphic* method with its own call-site semantics; **merely working with `MethodHandle`/`CallSite` objects in Java source does not emit `invokedynamic` opcodes**.

In the demo class, the `invokedynamic` evidence comes from **lambda** and **string concatenation** expressions compiled by `javac`. Keeping this distinction avoids confusing a Java-level runtime-linkage simulation with generating custom `invokedynamic` bytecode.

### 14.2. Why is opcode count not a QA criterion?

Having several `String + ...` expressions inside `System.out.println` statements in Java source can emit additional `invokedynamic` string-concatenation sites. Exact opcode counts or constant-pool indices are not fixed parts of the Java language. QA should assert **the presence of the instruction and expected bootstraps**, rather than hard-coding counts like 38 or specific offsets across JDK releases.

## 15. Common Type and Linkage Errors

### 15.1. `WrongMethodTypeException` on relink

A `MutableCallSite` has a fixed type, e.g., `(String)String`. Switching its target to `(int)int` throws `WrongMethodTypeException`:

```java
try {
    mutable.setTarget(intTarget); // intTarget: (int)int
} catch (WrongMethodTypeException expected) {
    // Target does not share the same MethodType.
}
```

This is a snippet; the variables are created in the main program. Supply a `MethodHandle` with the exact `type()`, or apply a valid adaptation such as `asType` so the new target matches the site's required signature.

### 15.2. `invokeExact` and expected return type

`invokeExact` enforces strict descriptor matching. In Java, the expression:

```java
String result = (String) invoker.invokeExact("Ada");
```

carries expected return `String`. Assigning to `Object` or discarding the return value generates a different descriptor and throws `WrongMethodTypeException`. Never fix this by passing `null` or adding reckless casts.

### 15.3. `NoSuchMethodException` / `IllegalAccessException`

`Lookup.findStatic/findVirtual` requires valid names, types, and access rights. Check:
- Static vs instance method handle type.
- Primitive vs wrapper types.
- `private/protected/package/public` rules.
- Java module `exports`/`opens` and caller lookup privileges.
- Visibility of the declaring class from the module/classloader.

### 15.4. `BootstrapMethodError`

When the JVM fails to link an `invokedynamic` because the bootstrap fails or returns an invalid `CallSite`, the error surfaces as `BootstrapMethodError`. In code generators and bytecode tooling, inspect the `BootstrapMethods` attribute, constant-pool descriptors, static arguments, and bootstrap signature rather than looking only at the target stack trace.

### 15.5. `IllegalStateException` with a blank CallSite

`MutableCallSite(MethodType)` or `VolatileCallSite(MethodType)` initially holds a target throwing `IllegalStateException`. Call `setTarget` with a valid handle **before the call site executes**.

### 15.6. Do not confuse type errors with classloader issues

In plugin systems or dynamic loaders, classes with the same name defined by two different classloaders are **two distinct types**. A `MethodType` holds real `Class<?>` identity, not just class-name strings; lookup and linkage require the matching loader and module context.

## 16. Concurrency: Switching Targets and Cross-Thread Visibility

### 16.1. MutableCallSite does not guarantee visibility without synchronization

Incorrect:

```java
// Thread A:
mutable.setTarget(newTarget);

// Thread B:
while (true) {
    mutable.dynamicInvoker().invokeExact(...);
    // No synchronization; no timely visibility guarantee for new target.
}
```

This is **counterexample pseudocode**, not compilable verbatim Java. Under the Java Memory Model, `MutableCallSite`'s target is an ordinary field; thread B may keep observing a cached target. It might eventually notice the update in practice, yet there is no guarantee usable for building stop/switch protocols.

### 16.2. When publishing updates via MutableCallSite

Use:

```java
mutable.setTarget(newTarget);
MutableCallSite.syncAll(new MutableCallSite[]{mutable});
```

Coordinate writers with shared protocol/mutual exclusion; avoid calling `syncAll` in hot loops on every request without cause. `syncAll` does not abort in-flight old calls and is not an atomic multi-site transaction.

### 16.3. When using VolatileCallSite

`VolatileCallSite.setTarget` performs a volatile write, and `getTarget` performs a volatile read. When target updates occur frequently or readers must see updates promptly, this gives stronger memory semantics. Still, updating the target does not synchronize internal side effects of target methods; other shared state must still obey the JMM.

### 16.4. Multi-CallSite invariants

Suppose a dispatcher has two call sites that must switch together for a two-part business rule. Calling `setTarget` on site A then site B does not guarantee a reader sees "both new A + new B." `MutableCallSite.syncAll` is not a multi-object atomic transaction either. If an invariant requires both to change atomically, use an immutable dispatch table/snapshot swapped via a single atomic reference, or a lock/versioning protocol.

## 17. What CallSite Helps Runtimes Do—and What It Does Not

### 17.1. Worthwhile use cases

- **Dynamic languages on the JVM:** compilers/runtimes select targets by runtime type and optimize dispatch.
- **Lambda expressions / method references:** metafactories link function-object factories.
- **String concatenation in Java 9+:** bootstraps prepare concatenation pipelines matching the call descriptor.
- **Frameworks/code generators needing dynamic linkage:** when compiler/bytecode tooling is already in use and target-switching or performance requirements are clear.

### 17.2. What it does not do automatically

- Does not bypass security or module checks.
- Does not auto-update targets per request unless code explicitly relinks the target.
- Does not turn an incompatible `MethodHandle` signature into a valid one.
- Does not make arbitrary target methods thread-safe.
- Does not provide durability, transactions, or business rollback upon relinking.
- Does not rerun the bootstrap method on every call.
- Does not guarantee faster execution than direct `invokevirtual`/`invokestatic`; JVM optimizations vary by situation.

### 17.3. Alternatives for everyday applications

If you simply need to inject behavior or switch simple logic, **functional interfaces**, strategy objects, ordinary polymorphism, or `Map<Key,Handler>` are usually easier to understand and debug. Do not introduce `CallSite` into every service simply for the sake of being "dynamic."

## 18. Common Misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| "CallSite is a MethodHandle." | `CallSite` **contains** a target `MethodHandle`, with fixed type and linkage lifecycle |
| "invokedynamic calls the bootstrap on every invocation." | Bootstrap runs for linkage; subsequent calls use the linked `CallSite` target |
| "Simply calling `new CallSite` in Java emits an `invokedynamic` opcode." | A free-floating `CallSite` does not emit bytecode instructions |
| "`getTarget` and `dynamicInvoker` are always identical." | A saved `getTarget` retains the old target; `dynamicInvoker` tracks the current target |
| "`ConstantCallSite` target can be changed via reflection." | The API forbids changes; `setTarget` throws `UnsupportedOperationException` |
| "`MutableCallSite.setTarget` makes all threads see it immediately." | No volatile guarantee; use `syncAll` or explicit synchronization |
| "`MutableCallSite.syncAll` aborts all old calls." | In-flight calls already on the old target can still finish |
| "`syncAll` updates multiple sites atomically." | No, it is not a multi-site transaction |
| "`VolatileCallSite` makes the target method thread-safe." | It only synchronizes the target reference with volatile semantics |
| "Relinking can switch to any signature." | Site `type()` is immutable; mismatches throw `WrongMethodTypeException` |
| "A blank `MutableCallSite(MethodType)` starts with a useful method." | Initial target throws `IllegalStateException` |
| "`invokeExact` coerces types automatically." | `invokeExact` demands an exact descriptor match |
| "Lambdas arrived in Java 7." | `invokedynamic`/`CallSite` arrived in Java 7; lambdas arrived in Java 8 |
| "`StringConcatFactory` existed in Java 7." | String concat factory was added later and is used by JDK 17 |
| "Correct stdout proves bytecode uses indy." | Must verify with `javap` / class file inspection |
| "Custom bootstraps always run strictly once under races." | Resolution permits contention races; avoid side effects counting bootstrap calls |
| "Java source has an `invokedynamic` keyword." | It is a JVM bytecode instruction, not a Java statement |
| "`MethodHandles` can bypass module access arbitrarily." | `Lookup` and module access controls still apply |
| "Every JDK compiles concat identically." | Bytecode strategy may vary by compiler and release |

## 19. Testing and QA

### 19.1. Testing the contract of each CallSite

| Test | Expected behavior |
| --- | --- |
| `ConstantCallSite` target `String→String` | `dynamicInvoker.invokeExact` returns the fixed target's result |
| `ConstantCallSite.setTarget` | `UnsupportedOperationException` |
| `MutableCallSite` before relink | Initial target |
| `MutableCallSite` after `setTarget` + `syncAll` | Dynamic invoker calls new target |
| Saved handle from `getTarget` before relink | Still invokes the old method |
| Setting target with different type | `WrongMethodTypeException` |
| `MutableCallSite(MethodType)` before `setTarget` | `IllegalStateException` upon invocation |
| `MutableCallSite` after `setTarget` of matching type | Invokes successfully |
| `VolatileCallSite` `setTarget` | New target read per volatile semantics |
| Manual bootstrap | Returns `CallSite` with matching `MethodType` |
| Java lambda | Function object behaves correctly |
| String concat | Java source semantics are accurate |
| `javap -c -v` | Shows `invokedynamic`, `BootstrapMethods`, `LambdaMetafactory`, and `StringConcatFactory` |
| Bootstrap failure | Linkage error handled per JVM/JDK contract |
| Multi-thread target updates | Uses `syncAll`/volatile or explicit protocol |
| Multi-site rule changes | Does not assume default cross-site atomicity |

### 19.2. Using the right JDK tools for the job

- `javac -encoding UTF-8 ...` checks syntax, class names, and types.
- `java ...` verifies observable runtime behavior of demos.
- `javap -c -v ...` inspects bytecode, constant pool, and bootstrap method references.
- Add `javap -p` if you want to inspect synthetic implementation methods in the class.
- Use `-Xlog` or JVM diagnostic flags only when genuinely needed; do not rely on internal/unstable flags of one runtime as core guidance for Java 17+.

### 19.3. Do not use benchmarks as proof of semantics

JIT compilation, inlining, call-site relinking, and CPU/cache effects can shift performance dramatically across versions. A quick `System.nanoTime` microbenchmark does not prove `ConstantCallSite` is always faster than `VolatileCallSite`. When measurement is needed, use proper benchmarking tools on real workloads rather than turning single-machine numbers into API guarantees.

### 19.4. Concurrency tests should have deadlines

Never write `while(!seenUpdate){}` to test visibility. In the demo, `CountDownLatch` and `Future.get(timeout)` coordinate worker execution and completion; `ExecutorService.shutdownNow` plus `awaitTermination` clean up threads. An unbounded test hangs CI and proves nothing about JMM contracts.

## 20. FAQ

**1. What is a `CallSite`?**  
An object holding the target `MethodHandle` of a dynamic call site, with an immutable `MethodType`.

**2. What is `invokedynamic`?**  
A JVM bytecode instruction that links a call site's behavior through a bootstrap method returning a `CallSite`.

**3. Can you create a `CallSite` without `invokedynamic`?**  
Yes. That is a free-floating `CallSite`, invoked via `dynamicInvoker` from Java.

**4. Does every `invokedynamic` call run the bootstrap?**  
No. The bootstrap performs linkage; subsequent calls use the already-linked site.

**5. Can `ConstantCallSite` change its target?**  
No. `setTarget` always throws `UnsupportedOperationException`.

**6. Can `MutableCallSite` change its target?**  
Yes, if the `MethodType` matches; to publish reliably to other threads, use `syncAll` or proper synchronization.

**7. How does `VolatileCallSite` differ?**  
Its target has volatile memory semantics, suitable when threads must observe updates directly.

**8. Why is `type()` immutable?**  
Because the `invokedynamic`/site signature is fixed at linkage; any target must match that method descriptor.

**9. How does `dynamicInvoker()` differ from `getTarget()`?**  
`dynamicInvoker` delegates to the current target; a `MethodHandle` previously saved from `getTarget()` continues invoking the old target.

**10. Is `MethodHandle` the same as Java reflection?**  
Both can reference methods, yet their APIs, invocation typing, access checks, and optimizations differ; do not treat them as identical.

**11. Can you call `invokeExact` without handling `Throwable`?**  
No, compiled code cannot ignore the checked `Throwable` on `MethodHandle` invocations unless the enclosing method declares or handles it appropriately.

**12. Do lambdas use `invokedynamic`?**  
Modern Java compilers typically use `LambdaMetafactory` and `invokedynamic` for lambdas and method references; verify with `javap`.

**13. Does string concatenation use `invokedynamic`?**  
In JDK 17 `javac`, typically yes, via `StringConcatFactory`; constant-only concatenations may be constant-folded.

**14. Must a bootstrap method take the first three parameters?**  
The common pattern takes `Lookup`, `String`, `MethodType`, plus optional static args per `CallSite`; JVM bootstrap linkage defines signature and adaptation rules.

**15. Why does `BootstrapMethodError` occur?**  
When JVM bootstrap linkage fails its contract, e.g., the bootstrap throws an error or returns an invalid result.

**16. Does `syncAll` update multiple `CallSite`s atomically?**  
No. It publishes target values rather than providing a multi-site transaction.

**17. Should `CallSite` be used in ordinary CRUD applications?**  
Usually no. Use ordinary methods, interfaces, and standard dispatch first; pick dynamic linkage only when there is a clear requirement.

**18. Are these APIs deprecated in Java 17+?**  
No. `java.lang.invoke`, `CallSite`, and `invokedynamic` remain foundational infrastructure of the modern JVM.

## 21. Design and Code Review Checklist

- [ ] Distinguished `MethodHandle`, `MethodType`, `CallSite`, and `invokedynamic`.
- [ ] `CallSite` target matches the site's exact `type()`.
- [ ] `Lookup` is created in the proper context and respects access controls.
- [ ] If target never changes, considered `ConstantCallSite`.
- [ ] If target changes infrequently with synchronized control, considered `MutableCallSite` and `syncAll`.
- [ ] If volatile visibility is required, considered `VolatileCallSite`.
- [ ] Not assuming `MutableCallSite.setTarget` automatically propagates updates to all threads.
- [ ] Not treating `syncAll` as a multi-site atomic transaction.
- [ ] Not assuming in-flight calls abort when switching targets.
- [ ] Not saving `getTarget()` expecting the old handle to track subsequent site updates.
- [ ] When using `invokeExact`, verified Java call-site argument and return types.
- [ ] With `MutableCallSite(MethodType)`, set target before invoking.
- [ ] Validated bootstrap `name`/`type`/static args and checked for `null`.
- [ ] Not relying on bootstrap call counts for external side effects.
- [ ] Never handing an overly broad `Lookup` to untrusted code.
- [ ] Distinguished manual bootstrap calls from JVM dynamic linkage.
- [ ] If claiming Java bytecode contains `invokedynamic`, backed it with `javap -c -v` evidence.
- [ ] Not asserting fixed constant-pool indices or `invokedynamic` counts across compilers.
- [ ] Checked for unrelated dependencies; demo uses pure JDK 17+.
- [ ] Tests have deadlines and avoid unbounded busy-spinning.
- [ ] For performance, measured directly instead of guessing from class names.
- [ ] Used only knowledge and APIs valid for Java 17+.

## 22. Summary and Official Java 17 Documentation

**One-sentence summary:** `invokedynamic` is the instruction enabling the JVM to dynamically link a call site via a **bootstrap method**, producing a **`CallSite` holding a target `MethodHandle`** of fixed signature.

Practical points:
- `ConstantCallSite`: fixed target, cannot be relinked.
- `MutableCallSite`: relinkable target; `syncAll` publishes updates to other readers per contract.
- `VolatileCallSite`: relinkable target with volatile semantics.
- `getTarget` returns a snapshot handle; `dynamicInvoker` delegates to the current target.
- Java 17 `javac` uses `invokedynamic` for lambdas/method references and many string-concatenation expressions.
- Developers can instantiate `CallSite`s manually to explore the API, though **doing so does not emit a custom `invokedynamic` instruction**.
- Type checks, access control, thread visibility, and lifecycle remain critical when building dynamic-dispatch runtimes.

### Official documentation

- [Oracle Java SE 17 — `CallSite`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/CallSite.html): concept, target, dynamic invoker, abstract contract.
- [`ConstantCallSite`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/ConstantCallSite.html): immutable target and `UnsupportedOperationException`.
- [`MutableCallSite`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MutableCallSite.html): relinking, ordinary-field memory semantics, `syncAll`.
- [`VolatileCallSite`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/VolatileCallSite.html): volatile target reads/writes.
- [`MethodHandle`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invoke`/`invokeExact` and signature-polymorphic behavior.
- [`MethodType`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodType.html): method descriptors.
- [`MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): access privileges and handle factories.
- [`LambdaMetafactory`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/LambdaMetafactory.html): bootstrap for lambdas and method references.
- [`StringConcatFactory`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/StringConcatFactory.html): bootstrap for string concatenation.
- [Oracle Java SE 17 — JVM Support for Non-Java Languages](https://docs.oracle.com/en/java/javase/17/vm/support-non-java-languages.html): explanation of `invokedynamic`, bootstrap linking, and `CallSite`.
- [JVMS Java SE 17 §5.4.3.6 — Dynamically-Computed Call Site](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-5.html#jvms-5.4.3.6): resolution and linkage rules.
- [JVMS Java SE 17 §6.5 — invokedynamic](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-6.html#jvms-6.5.invokedynamic): instruction semantics.
