# Public Members in a Public Class and the Role of Exported Packages

## 1. Objective: public Is Not Enough If the Package Is Not Exported

In the **JAVA_VERSION_JAVA18** module, the **Reflection Access Control** chapter verifies Java access contracts that remain applicable on modern JDKs. A common misconception is assuming that merely declaring a `public` class and a `public` method allows reflection from any module to invoke that method.

Since the introduction of the Java Platform Module System (JPMS), **both normal Java access rules and module boundaries** must be considered. For a caller in a *different named module*, a normal public call requires:

1. The method is `public` (or has access appropriate to the caller).
2. The class declaring the method is publicly accessible, such as a top-level `public class`.
3. **The package containing the declaring class is exported by its owning module to the caller module**: `exports p;` or `exports p to caller.module;`.

These three conditions do not mean `private` members can be accessed. Conversely, a `public class` located in a non-exported package **does not automatically create a public API across module boundaries**.

This lesson focuses on modern, supported APIs: `Class.getMethod`, `Class.getDeclaredMethod`, `Method.invoke`, `AccessibleObject.canAccess` / `trySetAccessible`, along with `Module.isExported` and `Module.isOpen`. It does not use deprecated mechanisms for relaxing encapsulation to work around module configuration.

After this lesson, you will be able to distinguish: **method discovery** (metadata lookup), **permission to invoke a method** (access check), **exporting a package** (public API for other modules), and **opening a package** (allowing deep reflection when needed).

## 2. Four Layers of the Access Contract

### 2.1. Class Accessibility

`public class Service` is a public class at the Java declaration level. However, when it belongs to named module `demo.library`, `Service`'s package must still be appropriately exported so other modules can access it through normal public access mechanisms.

Do not conflate two questions:

- `Modifier.isPublic(Service.class.getModifiers())` answers whether the class is declared `public`.
- `Service.class.getModule().isExported("demo.api", callerModule)` answers whether the owning module exports the package to the caller.

A class can be `public` for the first question while its package is not exported for the second.

### 2.2. Member Accessibility

`getMethod("ping", String.class)` searches for a `public` method by name and declared parameter types, including inherited public methods per the API contract. `getDeclaredMethod` searches for a method declared directly on the class, including private ones, without automatically granting permission to call it.

For an instance method, the caller must also provide a receiver of a compatible type; for a static method, the receiver passed to `Method.invoke` can be `null`. This lesson uses static methods to measure **module permissions** alone without introducing noise from object instantiation.

### 2.3. Module Readability and Package Exports

JPMS distinguishes:

- `requires demo.library;`: the consuming module declares **readability** to use another API at compile time.
- `exports demo.api;`: the library module exposes an unqualified exported package to other modules that can read that module.
- `exports demo.api to demo.consumer;`: exports the package only to the stated target module.
- Without `exports demo.internal;`: the internal package is **not part of the exported API**, even if the classes inside it are `public`.

**Important technical note:** *core reflection* access checks have a difference from compile-time Java language checks: for reflected objects, access checks are performed as if the module containing the caller reads the module declaring the member. Therefore, `Module.canRead(...)` is useful architectural information, yet one should not mechanically conclude that `Method.invoke` is guaranteed to fail solely because no direct readability edge was declared. Exports and the remaining access conditions must still be evaluated. For Java source code using APIs directly, configure `requires` appropriately.

### 2.4. Opening a Package for Deep Reflection

`opens demo.internal to demo.consumer;` is **different** from `exports demo.internal to demo.consumer;`:

- `exports` permits access to eligible `public` types/members under the module contract.
- `opens` lets an eligible caller *request access-check suppression* via `trySetAccessible()`/`setAccessible(true)` for reflection; it **does not** automatically turn the package into an exported API for source code import/compilation.
- `opens` does not automatically cause `Method.invoke` to skip access checks before suppression is requested; code still needs `trySetAccessible()` if the package is only opened and not exported.
- Exporting a package **does not** automatically permit calling private fields/methods from another module.

In new API designs, prefer exporting only the public APIs genuinely needed; open packages narrowly for frameworks that use deep reflection. Avoid opening an entire module just for a test case.

## 3. Decision Diagram for Reflection Across Module Boundaries

```text
Class<?> is loaded, Method has been obtained
                    |
                    v
         Does caller want to call a public member?
                    |
                    v
  Is declaring class public / member public?
         |                               |
        No                              Yes
         |                               |
         v                               v
  Needs separate access         Is declaring class's package
  or redesign                   exported to caller?
                                         |      |
                                        No     Yes
                                         |      |
                                         v      v
                              Normal invoke    invoke can proceed
                              is denied        (still checks
                                         |     receiver/arguments)
                                         v
                              Is there an appropriate opens?
                                     |     |
                                    No    Yes
                                     |     |
                                     v     v
                                 Cannot   try trySetAccessible()
                                 bypass   before invoking
```

In the diagram, `declaring class` is the result of `method.getDeclaringClass()`. When a method is inherited or compiler-generated as a bridge method, **do not infer access solely from the class name used to call `getMethod`**: you need to know which class declares the method and which module owns it.

A method can still fail at invocation time due to a wrong receiver, wrong argument count/types, or because the target method throws an exception. Those are **different** issues from exports.

## 4. Comparing Module Configurations

Suppose code in `demo.consumer` wants to reflect a method in `demo.library`.

| Library: class / method | Package in `module-info.java` | Lookup with `getMethod` | `invoke` without suppression | `trySetAccessible` from another module |
| --- | --- | --- | --- | --- |
| `public class` + `public static ping` | `exports demo.api;` | Found | Permitted if other call conditions hold | May succeed, though unnecessary |
| `public class` + `public static ping` | Neither exported nor opened `demo.internal` | Can obtain metadata | Blocked by module access | `false` (absent other access exceptions) |
| `public class` + `public static ping` | `opens demo.internal to demo.consumer;`, not exported | Can obtain metadata | Still blocked prior to suppression | `true` for eligible caller; can invoke afterward |
| `public class` + `public static ping` | `exports demo.internal to demo.consumer;` | Found | Permitted from `demo.consumer` | Can succeed for that public method |
| `public class` + `private static secret` | Only `exports demo.api;` | `getMethod` does not find private; `getDeclaredMethod` finds it | Not permitted | Does not succeed because private and package not opened |
| Package-private class with `public` member | `exports demo.api;` | Can obtain metadata | Insufficient because declaring class is not public | Needs valid access or opened package |

**Key takeaway:** obtaining a method's metadata is not proof of permission to call the method. An `opens` package is not equivalent to `exports`; and a member's `public` modifier does not substitute for the declaring class's modifier or the module's export policy.

## 5. Hands-On Lab with Two Real Named Modules

To see the exact role of `exports`, this example uses two separate modules rather than placing all classes on the classpath. One module publishes an API, and the other is the caller running reflection.

### 5.1. Source Structure

```text
jpms-reflection-lab/
└── src/
    ├── demo.library/
    │   ├── module-info.java
    │   └── demo/
    │       ├── api/
    │       │   └── PublishedService.java
    │       └── internal/
    │           └── InternalService.java
    └── demo.consumer/
        ├── module-info.java
        └── demo/
            └── consumer/
                └── Main.java
```

`demo.library` has two packages. Only `demo.api` is exported, while `demo.internal` is neither exported nor opened. Both classes are intentionally declared `public` and both `ping` methods are `public static`: the differing outcomes stem from **module policy**, not method modifiers.

### 5.2. Library Module: Exporting Only the API

File `src/demo.library/module-info.java`:

```java
module demo.library {
    exports demo.api;
}
```

File `src/demo.library/demo/api/PublishedService.java`:

```java
package demo.api;

public final class PublishedService {
    private PublishedService() { }

    public static String ping(String input) {
        return "PUBLIC:" + input;
    }

    private static String secret() {
        return "PRIVATE";
    }
}
```

File `src/demo.library/demo/internal/InternalService.java`:

```java
package demo.internal;

public final class InternalService {
    private InternalService() { }

    public static String ping(String input) {
        return "INTERNAL:" + input;
    }
}
```

`PublishedService` has a `public` method in an exported package. `InternalService` is also `public` and its `ping` method is also `public`, yet package `demo.internal` is internal. The `secret()` method illustrates the case of an **exported package** with a **private member**.

### 5.3. Consumer Module: Requiring the Library

File `src/demo.consumer/module-info.java`:

```java
module demo.consumer {
    requires demo.library;
}
```

The `requires` directive makes `demo.library` readable at the source/module-graph level; the consumer can import `demo.api.PublishedService` because that package is exported. The consumer cannot import `demo.internal.InternalService` via normal Java language APIs because the library does not export `demo.internal`.

### 5.4. Main: Observing Lookup and Access Independently

File `src/demo.consumer/demo/consumer/Main.java`:

```java
package demo.consumer;

import demo.api.PublishedService;

import java.lang.reflect.Method;

public final class Main {
    public static void main(String[] args) throws Exception {
        Module callerModule = Main.class.getModule();

        // Case A: public member + public class + exported package.
        Method published = PublishedService.class.getMethod(
                "ping", String.class);
        Module libraryModule = published.getDeclaringClass().getModule();
        String publishedPackage =
                published.getDeclaringClass().getPackageName();

        System.out.println("API_EXPORTED_TO_CALLER="
                + libraryModule.isExported(publishedPackage, callerModule));
        System.out.println("API_CAN_ACCESS=" + published.canAccess(null));

        if (!published.canAccess(null)) {
            throw new AssertionError("Public exported API must be accessible");
        }

        Object publishedResult = published.invoke(null, "hello");
        if (!"PUBLIC:hello".equals(publishedResult)) {
            throw new AssertionError("Incorrect public API result");
        }
        System.out.println("API_INVOKE=PASS");

        // Case B: public member + public class + NON-exported package.
        // Class.forName can load the class; metadata lookup can succeed.
        Class<?> internalType = Class.forName(
                "demo.internal.InternalService");
        Method internal = internalType.getMethod("ping", String.class);
        Module internalModule = internal.getDeclaringClass().getModule();
        String internalPackage =
                internal.getDeclaringClass().getPackageName();

        System.out.println("INTERNAL_EXPORTED_TO_CALLER="
                + internalModule.isExported(internalPackage, callerModule));
        System.out.println("INTERNAL_OPEN_TO_CALLER="
                + internalModule.isOpen(internalPackage, callerModule));
        System.out.println("INTERNAL_CAN_ACCESS=" + internal.canAccess(null));

        if (internal.canAccess(null)) {
            throw new AssertionError("Internal method leaked access");
        }

        try {
            internal.invoke(null, "hello");
            throw new AssertionError("Unpermitted invoke succeeded");
        } catch (IllegalAccessException expected) {
            System.out.println("INTERNAL_INVOKE=DENIED");
        }

        boolean internalSuppression = internal.trySetAccessible();
        if (internalSuppression) {
            throw new AssertionError("Internal package is not open");
        }
        System.out.println("INTERNAL_TRY_SET_ACCESSIBLE=false");

        // Case C: package is exported but private method remains private.
        Method privateMethod = PublishedService.class
                .getDeclaredMethod("secret");
        boolean privateSuppression = privateMethod.trySetAccessible();
        if (privateSuppression) {
            throw new AssertionError("Exports do not open private reflection");
        }
        System.out.println("PRIVATE_TRY_SET_ACCESSIBLE=false");

        System.out.println("MODULE_ACCESS_CONTRACT=PASS");
    }
}
```

Note the uses of `canAccess(null)`: both `ping` and `secret` are **static methods**, so the receiver for the access check is `null`. For instance methods, `canAccess` requires a non-null receiver of the appropriate declaring type; do not pass `null` for instance methods.

In this code, `getMethod` resolves the name and `String.class` parameter type. It does not itself check whether `demo.internal` is exported nor open the package; accessibility is measured by `canAccess` and checked for real upon `invoke`.

### 5.5. Compiling and Running in Proper Module Mode

From the `jpms-reflection-lab` directory on JDK 18 or later:

```bash
javac -encoding UTF-8 --module-source-path src -d mods \
    -m demo.library,demo.consumer

java --module-path mods \
    -m demo.consumer/demo.consumer.Main
```

The trailing `\` is Bash line-continuation syntax; if using Windows PowerShell or Command Prompt, put each command on a single line:

```powershell
javac -encoding UTF-8 --module-source-path src -d mods -m demo.library,demo.consumer
java --module-path mods -m demo.consumer/demo.consumer.Main
```

**Do not move both modules onto the classpath to test the export contract.** Classes in the unnamed module or on the classpath follow different module rules than named modules. If you run `java -cp ...` without setting up the module graph as above, you are no longer measuring the same JPMS scenario.

### 5.6. Observed Output

```text
API_EXPORTED_TO_CALLER=true
API_CAN_ACCESS=true
API_INVOKE=PASS
INTERNAL_EXPORTED_TO_CALLER=false
INTERNAL_OPEN_TO_CALLER=false
INTERNAL_CAN_ACCESS=false
INTERNAL_INVOKE=DENIED
INTERNAL_TRY_SET_ACCESSIBLE=false
PRIVATE_TRY_SET_ACCESSIBLE=false
MODULE_ACCESS_CONTRACT=PASS
```

Most important lines:

- `API_CAN_ACCESS=true`: a public method in a public class inside a package exported to the caller can be invoked without breaking encapsulation.
- `INTERNAL_CAN_ACCESS=false` and `INTERNAL_INVOKE=DENIED`: merely declaring `public` does not turn an internal class into a cross-module API.
- `INTERNAL_TRY_SET_ACCESSIBLE=false`: when a package is not exported/opened under eligible conditions, suppression is not permitted either.
- `PRIVATE_TRY_SET_ACCESSIBLE=false`: exporting enables public API usage, not arbitrary deep reflection into private methods.

The example intentionally calls `trySetAccessible()` only on denied methods to illustrate the access policy; `setAccessible(true)` is unnecessary when calling a public exported API.

## 6. Changing Only the Export Policy to See the Difference

### 6.1. Unqualified Export: Publishing to Every Eligible Module

In `demo.library/module-info.java`:

```java
module demo.library {
    exports demo.api;
    exports demo.internal;
}
```

`demo.internal` now becomes an exported package. From `demo.consumer`, `InternalService.ping` meets public-access conditions, so `internal.canAccess(null)` becomes `true` and `internal.invoke(null, "hello")` succeeds.

Of course, the `Main` test in Section 5 currently **expects failure** for the internal API, so update the assertion or run a separate test when trying this configuration. Do not keep the `DENIED` expectation and conclude the module policy is broken.

Publishing an entire internal package just to make a test pass is rarely a good architectural choice. First examine which public API a method actually belongs to.

### 6.2. Qualified Export: Publishing to a Specific Module

If only `demo.consumer` is allowed to use public APIs in `demo.internal`:

```java
module demo.library {
    exports demo.api;
    exports demo.internal to demo.consumer;
}
```

Then:

- `libraryModule.isExported("demo.internal")` can be `false` because it is not unconditionally exported.
- `libraryModule.isExported("demo.internal", callerModule)` is `true` for `demo.consumer`.
- For another module not listed in the `to` clause, `isExported(package, otherModule)` remains `false`.

**Do not use the `isExported(String)` overload to conclude a qualified export does not exist.** When checking permissions for a specific consumer, pass the caller `Module` to `isExported(String, Module)`.

### 6.3. Opening a Package Is Not Exporting a Package

Instead of exporting `demo.internal`, try:

```java
module demo.library {
    exports demo.api;
    opens demo.internal to demo.consumer;
}
```

In this case, `demo.internal` is **not** an exported package for source-level public access. However, `internal.trySetAccessible()` can return `true` for module `demo.consumer`, and `internal.invoke(null, "hello")` can succeed **after** suppression is enabled on that `Method`.

Note in the Section 5 program: `internal.canAccess(null)` before `trySetAccessible` still reflects the initial access check. After enabling suppression successfully, check `internal.canAccess(null)` again and try `invoke` to observe the difference. Since the old assertion intentionally required `trySetAccessible=false`, update the expectation when practicing the `opens` case.

`opens` is the mechanism for controlled deep reflection scenarios such as serializers or mapping frameworks. Do not replace `exports` with `opens` if your goal is to provide a Java library with a stable public API for other modules.

### 6.4. Exporting Does Not Open Private Methods

Even when `demo.api` is `exports`ed, `PublishedService.secret()` remains private. `getDeclaredMethod("secret")` can return metadata, but a caller in another module cannot invoke a private method solely via export.

If deep reflection is intentionally needed for a trusted framework, you can add:

```java
opens demo.api to demo.consumer;
```

Then `trySetAccessible` on the private method can succeed for an eligible caller. Weigh this carefully because opening a package for deep reflection creates a wider access surface than exporting. It is usually better to expose a formal public accessor/API rather than opening private implementation solely for tests.

## 7. Command-Line Options Used for Diagnostics

When inspecting an already built modular application whose `module-info.java` cannot be edited immediately, the JVM also supports scoped startup flags:

```bash
java --module-path mods \
    --add-exports demo.library/demo.internal=demo.consumer \
    -m demo.consumer/demo.consumer.Main
```

The `--add-exports` option grants additional package export permission to the target module; for public access, the effect closely matches a qualified export in the descriptor. The initial test must be adjusted because `internal.invoke` can now succeed.

To test controlled deep reflection:

```bash
java --module-path mods \
    --add-opens demo.library/demo.internal=demo.consumer \
    -m demo.consumer/demo.consumer.Main
```

`--add-opens` makes the package open to the appropriate caller so `trySetAccessible` can succeed; it **does not substitute for** `--add-exports` when compiling/importing public APIs.

Both options remain modern JDK mechanisms, yet should be used as scoped diagnostic/migration tools. Do not treat them as the default approach for one cross-module library to reach into another library's internals. If distributing a stable API, configure `exports`/`opens` in the module descriptor and document the contract clearly.

Do not follow guides relying on `--illegal-access=permit` or default deep access to internal JDK packages: that is an obsolete approach incompatible with strong encapsulation on modern JDKs.

## 8. Important Distinctions When Diagnosing Reflection

### 8.1. Metadata Lookup Does Not Equal Invocation Permission

```java
Class<?> type = Class.forName("demo.internal.InternalService");
Method m = type.getMethod("ping", String.class);

// Both initial calls can succeed even if the module does not export the package.
System.out.println(m.getDeclaringClass().getName());
System.out.println(m.getParameterTypes().length);

// Invocation access check is separate.
System.out.println(m.canAccess(null));
m.invoke(null, "hello"); // may throw IllegalAccessException
```

`getMethod` returns metadata for public members without granting permission across modules. Conversely, `getDeclaredMethod` can let you find a private method without permission to call it.

In plugin systems, also note that `Class.forName(String)` defaults to initializing the class, which can trigger static initializers. When only metadata is needed, consider `Class.forName(name, false, loader)` with an appropriate class loader to avoid premature initialization; that still **does not** grant additional module access.

### 8.2. Declaring Class Access Must Also Be Checked

A `public` method in a non-public class does not become a public API for callers in another package.

Additional example (not in the two-module program in Section 5):

```java
package demo.api;

// Package-private class even though package demo.api is exported.
final class PackagePrivateService {
    public static String ping() {
        return "not a public class";
    }
}
```

Callers in another package can retrieve the method's metadata via reflection, yet cannot invoke that method through normal public Java access merely because the method's modifier is `public`. Always check the declaring class as well:

```java
boolean publicClass = java.lang.reflect.Modifier.isPublic(
        method.getDeclaringClass().getModifiers());
boolean publicMethod = java.lang.reflect.Modifier.isPublic(
        method.getModifiers());
```

If the declaring class is an inner/nested type, the enclosing type and declaring context access also apply. Never turn the method modifier check alone into the decision to permit invocation.

### 8.3. Export of the Module Owning the Method, Not the Caller

Once you have a `Method`, check the module via the **declaring class**:

```java
Class<?> owner = method.getDeclaringClass();
Module ownerModule = owner.getModule();
Module callerModule = Main.class.getModule();
String packageName = owner.getPackageName();

boolean exported = ownerModule.isExported(packageName, callerModule);
boolean opened = ownerModule.isOpen(packageName, callerModule);
```

`callerModule` must be the module of **the code performing the access** in the given context, not necessarily the module containing the target receiver object or an input interface's module.

In multi-module frameworks, the code calling `method.invoke(...)` may live inside the framework's module. When a library needs deep reflection, the question "who is the package opened to?" must be answered for the **framework module** performing `trySetAccessible`, rather than simply the application module using the framework. That is why `opens package to framework.module;` is generally more accurate than opening to an application module that does not directly perform reflection.

### 8.4. Reflection and MethodHandle Do Not Share the Same Checking API

`Method.invoke` and `MethodHandles.Lookup` are both constrained by access control, yet MethodHandle lookup APIs and lookup class/access mode concepts have their own rules. Specifically, you cannot obtain a `Method` via `getMethod` and assume `MethodHandles.publicLookup()` will obtain a handle the same way in all situations, especially with qualified exports.

When using MethodHandles, check the dedicated contracts of `MethodHandles.lookup()`, `publicLookup()`, `privateLookupIn(...)`, and module requirements. Do not infer that calling `setAccessible` or `trySetAccessible` on a `Method` creates universal access for every other Lookup.

### 8.5. Distinguishing Exception Types

| Step | Exception / Result | Meaning |
| --- | --- | --- |
| `Class.forName` | `ClassNotFoundException` | Class was not found via the resolution method used |
| `getMethod` / `getDeclaredMethod` | `NoSuchMethodException` | Declared name or parameter types are wrong |
| `canAccess` | `false` | Current access check denies it; does not grant access |
| `trySetAccessible` | `false` | Cannot enable suppression under current permissions |
| `setAccessible(true)` | `InaccessibleObjectException` | Not permitted to bypass module encapsulation as requested |
| `Method.invoke` | `IllegalAccessException` | Method exists, but invocation access was denied |
| `Method.invoke` | `IllegalArgumentException` | Wrong receiver/arguments or invalid argument conversion |
| `Method.invoke` | `InvocationTargetException` | Code inside the method was invoked and threw an exception |

`NoSuchMethodException` does not prove a package is blocked; it is usually a *lookup* error. `IllegalAccessException` on a found method indicates an *invocation permission* error. If `InvocationTargetException` appears, invocation crossed the access boundary; inspect `getCause()` to determine the business logic error inside the method.

Note that `trySetAccessible` is only a suppression request; do not use a `true` result to infer that all receivers or arguments are valid. Access checking is one part of a call, not the entire correctness of the call.

## 9. Designing a Module Contract Test Suite

A test suite should include both **expected-allowed** and **expected-denied** expectations, rather than merely printing console output and judging visually.

| Test | Initial Condition | Core Assertion |
| --- | --- | --- |
| T1 — public exported | `demo.api` is `exports`ed; class and method are public | `canAccess(null) == true`; `invoke` succeeds |
| T2 — public unexported | `demo.internal` neither exported nor opened | `getMethod` finds it; `canAccess(null) == false`; `invoke` throws `IllegalAccessException` |
| T3 — no deep access | `demo.internal` not opened | `trySetAccessible() == false` |
| T4 — export != opens | `demo.api` exported but not opened; `secret` method private | `getDeclaredMethod` finds it; `trySetAccessible() == false` |
| T5 — qualified export | `exports demo.internal to demo.consumer;` | `isExported(pkg, consumerModule) == true` and public invocation is permitted |
| T6 — qualified opens | `opens demo.internal to demo.consumer;`, not exported | `trySetAccessible() == true`; invocable after suppression |
| T7 — negative caller | A module not in the `to` list | Does not inherit export/open permissions granted to another consumer |

Tests T1–T4 run under the Section 5 configuration. T5–T7 require separate descriptors or module fixtures because the policy itself changes; you cannot expect both `INTERNAL_INVOKE=DENIED` and `INTERNAL_INVOKE=PASS` in the same configuration without changing the conditions.

### 9.1. Ensuring Execution on the Module Path

A test may unexpectedly "PASS" if classes accidentally run on the classpath without creating named modules as intended. Before asserting access, you can check:

```java
Module consumer = Main.class.getModule();
if (!consumer.isNamed()) {
    throw new AssertionError("Test must run in a named module");
}

Module library = PublishedService.class.getModule();
if (!"demo.library".equals(library.getName())) {
    throw new AssertionError("Wrong library module");
}
```

If either the consumer or library module is unnamed, fix the test runner/module path configuration before drawing conclusions about JPMS.

### 9.2. Do Not Equate Read Edges and Export Edges

In compile-time code, `requires` defines module readability and `exports` defines the target module's public API surface. In core reflection, readability checks are assumed favorably for the reflective caller per specification, so do not try to turn `Module.canRead` into an assertion equivalent to `canAccess`.

A helpful test prints `getModule().getName()`, `isExported(pkg, caller)`, and `canAccess(receiver)` during diagnostics. The actual call (`invoke`) remains the final proof of invocation access in that configuration.

### 9.3. Avoid Turning Tests into Production Permission Changes

A test that needs to read an application's private state should likely use a public API, factory, or test adapter instead of adding `open module` to the production descriptor. If a package truly must be opened for a framework, use qualified `opens` to the framework module when possible, accompanied by a test proving an unlisted module still has no deep access.

Do not change class modifiers from package-private to public or export an entire internal package just to make reflection "work"; that change widens the public API surface and can become a compatibility commitment the library must maintain.

## 10. Diagnostic Checklist When a Public Method Is Still Denied

1. **Verify signature:** are the name + `Class<?>[]` parameter types exact? If not, fix lookup first.
2. **Verify declaring class:** is `method.getDeclaringClass()` public? Could it be a superclass/internal implementation?
3. **Verify member:** is `Modifier.isPublic(method.getModifiers())` true?
4. **Verify actual modules:** are `method.getDeclaringClass().getModule()` and the caller's module as expected?
5. **Verify export:** `ownerModule.isExported(packageName, callerModule)`; do not call only the overload without a caller parameter when the package has a qualified export.
6. **Verify opens if deep reflection is needed:** `ownerModule.isOpen(packageName, callerModule)`; only request `trySetAccessible` when genuinely necessary.
7. **Separate access from arguments:** a method with public access can still fail on an incompatible receiver, wrong argument count/types, or exceptions thrown inside the method.
8. **Verify launch mode:** run on the module path with named modules, not mixed with classpath.
9. **Prefer fixing the module contract:** export public APIs, and open only the exact packages requiring deep reflection.
10. **Re-run both allowed and denied tests:** new permissions open for the intended caller without accidentally exposing internal APIs to every module.

## 11. Exercises and Completion Criteria

**Exercise A — exported API:** run the Section 5 lab and explain why `PublishedService.ping` can be invoked even though the caller is in another module. Record `getDeclaringClass`, `isExported`, and `canAccess`.

**Exercise B — public yet internal:** keep class and method `InternalService.ping` both public without exporting/opening the package. Confirm that `Method` is retrieved, yet `invoke` fails with `IllegalAccessException`.

**Exercise C — qualified export:** add `exports demo.internal to demo.consumer;`. Adjust the test so the public method is invoked. Use the `isExported(String, Module)` overload rather than relying on `isExported(String)`.

**Exercise D — qualified opens:** replace the qualified export with `opens demo.internal to demo.consumer;`. Confirm `trySetAccessible` is a required step prior to invoking; do not confuse the result with source-level importing.

**Exercise E — public class with private member:** keep `demo.api` exported and look up `secret()` using `getDeclaredMethod`. Confirm that exporting alone does not allow deep reflection into private methods.

**Exercise F — named module vs. classpath:** run the same code via module path and try a classpath configuration in a separate practice directory. Compare the outcomes and state clearly why only the named-module test verifies JPMS `exports` contracts.

**Completion criteria:** you can explain and test why a "`public method` in a `public class`" can still be denied across modules; accurately identify the declaring class's module and package; distinguish `exports` from `opens` and discovery from invocation; and fix `module-info.java` or test configurations properly without arbitrarily expanding production permissions.

### References

- [Java SE Class — getMethod / getDeclaredMethod](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): scope of searching for public/declared methods.
- [Java SE AccessibleObject](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html): `trySetAccessible`, `canAccess`, cross-module limits.
- [Java SE Method](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `invoke` and exceptions.
- [Java SE Module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html): `isExported`, `isOpen`, `canRead`.
- [Java Language Specification — Modules and Access Control](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7): module declarations, `requires`, `exports`, `opens`.
- [Java Platform Module System — javac/java tooling](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `--module-path`, `--add-exports`, `--add-opens`.
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403): strong encapsulation context still applicable on modern JDKs.
