# requires, Module Readability, and Core Reflection's Special Assume-Readability Rule

## 1. Context and Objectives

In the Java Platform Module System (JPMS), a module is permitted to use another module's API not solely because a class has the `public` modifier. Access control involves **readability** (does the calling module read the target module?), **exports** (is the package exposed to the calling module?), and **opens** (does the package permit deep reflection?).

A detail that easily causes confusion when studying *reflection access control* is: code does not declare `requires target.module;`, `Module.canRead(target)` returns `false`, yet `Method.invoke` on a `public` method in an `exports`ed package still succeeds. This is not an access-control bug, but a **deliberate special rule of core reflection**: when using reflected objects `Field`, `Method`, and `Constructor`, the access check **assumes the module containing the caller reads the module declaring the member**. This rule continues to exist in the Java SE 25 Javadoc.

This lesson falls within the scope of Java 18 and JPMS contracts that still apply on modern JDKs. It does not use implementation-dependent tricks, `--illegal-access`, breaking encapsulation via internal reflection, or deprecated APIs.

**Expected outcomes:**

- Explain how `requires` affects compilation and the readability graph.
- Distinguish a module **being present in a module layer** from a caller **having a read edge** to that module.
- Show why `Class.forName(Module, String)` obtains `Class<?>` yet does not by itself grant permission to use members.
- Demonstrate that core reflection allows invoking **a public member of a public class in an exported package** even when `canRead` remains `false`.
- Demonstrate that assumed readability **does not bypass encapsulation**: non-exported/unopened packages and private members remain restricted.
- Distinguish `requires`, `exports`, `opens`, `--add-modules`, `--add-reads`, `--add-exports`, and `--add-opens`.
- Run a verification matrix yourself using two named modules on JDK 18 or later.

## 2. Three Distinct Conditions of the Module System

Consider module `sample.consumer` wanting to access a class in `sample.target`.

| Concept | Configuration Source | Meaning | How to Observe |
| --- | --- | --- | --- |
| Module resolution | Root modules, dependencies on the module path | Whether `sample.target` has been brought into the module graph/layer | `ModuleLayer.boot().findModule("sample.target")` |
| Readability | `requires`, `requires transitive`, `--add-reads` | Whether `sample.consumer` has a read edge to `sample.target` | `consumer.canRead(target)` |
| Exports | `exports package;` or `exports ... to ...;` | Permits access to public types/public members under module rules | `target.isExported(packageName, consumer)` |
| Opens | `opens package;` or `opens ... to ...;` | Permits deep reflection into non-public members via `trySetAccessible`/`setAccessible` | `target.isOpen(packageName, consumer)` |

**`requires` is not `opens`.** A module can read another module yet still not be allowed to access private fields, constructors, or methods of the target module. Conversely, core reflection specifically can invoke a public method in an exported package without requiring the caller to hold a runtime read edge.

A module **without `requires`** to the target can still observe the target if the target has already been **resolved** in the same module layer—for instance, the target is an additional root via `--add-modules`. However, the target being resolved **does not automatically make `consumer.canRead(target)` become `true`**.

### 2.1. `requires` Is a Real Read Edge

```java
module sample.consumer {
    requires sample.target;
}
```

When declared like this, `sample.consumer` has a dependency on `sample.target`. The target module is included during resolution, and `sample.consumer.canRead(sample.target)` will be `true` in a normal graph. If the target package is appropriately `exports`ed, Java code can use its public types directly at compile time.

Without declaring `requires`, compiling an `import sample.target.api.ExportedApi;` from named module `sample.consumer` will be rejected (unless compensated by a compile-time configuration like `--add-reads`). However, compiling a class that only uses type names as strings and the reflection API **does not need** to import the target type.

### 2.2. Core Reflection's Assume-Readability Rule

In `java.lang.reflect.AccessibleObject`, the Javadoc specifies that when a reflected `Method`, `Field`, or `Constructor` object is used, access checks **assume the caller's module reads the module containing the member**. Therefore, the following comparison is not contradictory:

```text
consumer.canRead(target) == false

target exports "sample.target.api"
ExportedApi is a public class; greeting() is a public method

Constructor.newInstance() -> can succeed
Method.invoke(...)        -> can succeed

consumer.canRead(target) is still false
```

This is **an assumption during the access check**, not a `consumer.addReads(target)` operation. It does not create a new read edge, does not edit `module-info.class`, does not turn a private package into an exported one, and does not change the ability to compile ordinary Java imports.

Note: the scope of the statement above is **core reflection when using reflected objects**, not every dynamic API call. Do not automatically generalize it to other mechanisms such as `MethodHandles.Lookup`, symbol resolution, or normal bytecode access.

### 2.3. Having `Class<?>` Does Not Mean Having Access Permission

`Class.forName(Module module, String name)` attempts to look up a class in the specified module, **does not check whether that class is accessible to the caller**, does not run class initializers, and returns `null` when not found.

Example:

```java
Module target = ModuleLayer.boot()
        .findModule("sample.target")
        .orElseThrow();

Class<?> type = Class.forName(
        target, "sample.target.internal.InternalApi");
```

`type` can be non-`null` even when package `sample.target.internal` is not exported. Yet obtaining `Class<?>` or calling `getDeclaredMethods()` is only **metadata discovery**. When using `Constructor.newInstance` or `Method.invoke`, actual access checks are enforced.

## 3. Expected Matrix Before Running Code

Module `sample.target` in the example will have three packages:

| Package | Module Descriptor | Status When Called from `sample.consumer` |
| --- | --- | --- |
| `sample.target.api` | `exports sample.target.api;` | Public class/constructor/method can be invoked via reflection, even if caller does not read target |
| `sample.target.internal` | Neither `exports` nor `opens` | Metadata can be retrieved via `Class.forName`, yet public constructor cannot be used from another module; private access cannot be enabled either |
| `sample.target.opened` | `opens sample.target.opened;` | Deep reflection is allowed, including private methods after `trySetAccessible()` |

Note a detail of the `Module` API: **a package that is `opens`ed is considered exported at runtime for the module it is opened to**. Therefore, `target.isExported("sample.target.opened", consumer)` can return `true`, even though the descriptor **has no** `exports` directive for that package. This does not mean `opens` replaces `exports` when checking `import` at compile time. To know whether a package is open for deep reflection, use `isOpen`; to check package exports in the declared sense, inspect `ModuleDescriptor.exports()`.

The most important point is to separate three questions:

1. Has the target module **been resolved**?
2. Does the caller have a **real read edge** via `Module.canRead`?
3. Is the access check evaluating **compile-time direct access**, **public core reflection**, or **deep reflection**?

## 4. Two Named Modules: target and consumer

The directory layout illustrated below is **only an example in the lesson**; the worker does not create these files in the repository. When practicing yourself, place them in a separate lab directory.

```text
reflection-readability-lab/
  src/
    sample.target/
      module-info.java
      sample/target/api/ExportedApi.java
      sample/target/internal/InternalApi.java
      sample/target/opened/DeepApi.java
    sample.consumer/
      module-info.java
      app/ReflectProbe.java
  mods/                     # output after javac
```

### 4.1. Target's Descriptor

File `src/sample.target/module-info.java`:

```java
module sample.target {
    exports sample.target.api;
    opens sample.target.opened;
}
```

- `sample.target.api` is exported so public types/members form the public API.
- `sample.target.internal` has no directives: the package is closed to other modules.
- `sample.target.opened` is opened for deep reflection, yet has no `exports` in the module descriptor.

### 4.2. Three Classes with Observable Behavior

File `src/sample.target/sample/target/api/ExportedApi.java`:

```java
package sample.target.api;

public final class ExportedApi {
    public static final String CATEGORY = "public-api";

    public ExportedApi() {
    }

    public String greet() {
        return "hello-from-exported";
    }

    private String secret() {
        return "not-open";
    }
}
```

File `src/sample.target/sample/target/internal/InternalApi.java`:

```java
package sample.target.internal;

public final class InternalApi {
    public InternalApi() {
    }

    public String greet() {
        return "internal-only";
    }
}
```

File `src/sample.target/sample/target/opened/DeepApi.java`:

```java
package sample.target.opened;

public final class DeepApi {
    public DeepApi() {
    }

    private String secret() {
        return "opened-private";
    }
}
```

All three classes have the `public` modifier, because the lesson's goal is **how JPMS controls packages**, not distinguishing public/private class modifiers. Only `secret()` is private to prove `exports` does not grant deep reflection.

### 4.3. Consumer's Descriptor Without requires target

File `src/sample.consumer/module-info.java`:

```java
module sample.consumer {
    // Not declared: requires sample.target;
}
```

Named module `sample.consumer` still reads `java.base` like any normal named module, yet **does not read `sample.target`**. The consumer code in the next section does not use `import sample.target...` and does not directly reference target types at compile time.

**Point to verify:** when target is loaded into the boot layer via `--add-modules sample.target`, consumer can find `Class<?>` and perform core reflection on the exported API while `consumer.canRead(target)` remains `false`.

## 5. Program Testing Core Reflection

Create `src/sample.consumer/app/ReflectProbe.java`:

```java
package app;

import java.lang.Module;
import java.lang.ModuleLayer;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.InaccessibleObjectException;
import java.lang.reflect.Method;
import java.util.Objects;

public final class ReflectProbe {
    private static void check(boolean value, String message) {
        if (!value) {
            throw new AssertionError(message);
        }
    }

    private static Class<?> load(Module module, String binaryName) {
        Class<?> result = Class.forName(module, binaryName);
        check(result != null, "Could not find " + binaryName);
        check(result.getModule() == module,
                "Class is not in the specified module");
        return result;
    }

    public static void main(String[] args) throws Exception {
        check(args.length <= 1
                && (args.length == 0 || "reads".equals(args[0])),
                "Only accepts no args or arg reads");

        boolean expectReadEdge = args.length == 1;
        Module consumer = ReflectProbe.class.getModule();
        Module target = ModuleLayer.boot()
                .findModule("sample.target")
                .orElseThrow(() -> new AssertionError(
                        "sample.target not resolved: need --add-modules"));

        check("sample.consumer".equals(consumer.getName()),
                "Program must run under named module sample.consumer");
        check(consumer.canRead(target) == expectReadEdge,
                "Readability state does not match running mode");

        // Exported and opened packages have different states.
        check(target.isExported("sample.target.api", consumer),
                "Package api must be exported to consumer");
        check(!target.isOpen("sample.target.api", consumer),
                "Package api must not be opened");
        check(!target.isExported("sample.target.internal", consumer),
                "Package internal must not be exported");
        check(!target.isOpen("sample.target.internal", consumer),
                "Package internal must not be opened");
        check(target.isOpen("sample.target.opened", consumer),
                "Package opened must be open to consumer");
        check(target.isExported("sample.target.opened", consumer),
                "Package opened is considered exported at runtime");
        check(target.getDescriptor().exports().stream()
                .noneMatch(e -> e.source().equals("sample.target.opened")),
                "Descriptor must not have exports for package opened");

        // A. Public core reflection succeeds even without requires.
        Class<?> exported = load(
                target, "sample.target.api.ExportedApi");

        Constructor<?> publicConstructor = exported.getConstructor();
        check(publicConstructor.canAccess(null),
                "Public constructor in exported package must be accessible");
        Object object = publicConstructor.newInstance();

        Method publicMethod = exported.getMethod("greet");
        check(publicMethod.canAccess(object),
                "Public method in exported package must be accessible");
        check(Objects.equals(
                "hello-from-exported", publicMethod.invoke(object)),
                "Method.invoke did not return expected result");

        Field publicField = exported.getField("CATEGORY");
        check(Objects.equals(
                "public-api", publicField.get(null)),
                "Field.get could not read public field");

        // B. Exports does NOT permit opening a private method.
        Method privateMethod = exported.getDeclaredMethod("secret");
        check(!privateMethod.trySetAccessible(),
                "Exports is not equivalent to opens for private access");

        try {
            privateMethod.setAccessible(true);
            throw new AssertionError(
                    "setAccessible must be denied for private member");
        } catch (InaccessibleObjectException expected) {
            // Deep reflection access blocked per contract.
        }

        // C. Obtaining Class metadata does NOT grant permission to instantiate the class.
        Class<?> internal = load(
                target, "sample.target.internal.InternalApi");
        Constructor<?> internalConstructor = internal.getConstructor();
        check(!internalConstructor.canAccess(null),
                "Public constructor in non-exported package is blocked");
        check(!internalConstructor.trySetAccessible(),
                "Non-exported, non-open package cannot override access");

        try {
            internalConstructor.newInstance();
            throw new AssertionError(
                    "Must deny constructor in closed package");
        } catch (IllegalAccessException expected) {
            // Java language access check does not bypass exports.
        }

        // D. Opens supports deep reflection even without declaring requires.
        Class<?> deep = load(
                target, "sample.target.opened.DeepApi");
        Constructor<?> deepConstructor = deep.getDeclaredConstructor();
        check(deepConstructor.trySetAccessible(),
                "Opened package must permit constructor access");
        Object opened = deepConstructor.newInstance();

        Method secret = deep.getDeclaredMethod("secret");
        check(secret.trySetAccessible(),
                "Opened package must permit private method access");
        check(Objects.equals("opened-private", secret.invoke(opened)),
                "Deep reflection via opens returned wrong result");

        // E. Core reflection does not modify the module readability graph.
        check(consumer.canRead(target) == expectReadEdge,
                "Reflection must not add an actual read edge");

        System.out.println("mode=" +
                (expectReadEdge ? "explicit read edge" : "no read edge"));
        System.out.println("consumer.canRead(target)="
                + consumer.canRead(target));
        System.out.println("PASS: public reflection on exported package");
        System.out.println("PASS: exports does not open private members");
        System.out.println("PASS: class discovery is not access permission");
        System.out.println("PASS: private reflection on opened package");
        System.out.println("PASS: reflection did not modify readability");
    }
}
```

The program uses no internal APIs, requires no `--add-opens java.base/...`, and does not rely on `setAccessible` succeeding on packages the target did not open. It illustrates a reproducible workflow: **module resolution → `Class<?>` discovery → public access → deep-access rejection/permission → verifying `canRead` unchanged**.

## 6. Compiling and Running Two Readability States

From the `reflection-readability-lab` directory, compile **both named modules**. Do not move `sample.consumer` onto the classpath, because the unnamed module has different read rules and does not fit the named-module `canRead=false` experiment.

### 6.1. Windows PowerShell

```powershell
New-Item -ItemType Directory -Force -Path mods | Out-Null
javac --release 18 --module-source-path src -d mods src/sample.target/module-info.java src/sample.target/sample/target/api/ExportedApi.java src/sample.target/sample/target/internal/InternalApi.java src/sample.target/sample/target/opened/DeepApi.java src/sample.consumer/module-info.java src/sample.consumer/app/ReflectProbe.java

# A: target resolved, consumer has NO read edge.
java --module-path mods --add-modules sample.target --module sample.consumer/app.ReflectProbe

# B: add runtime read edge without editing source.
java --module-path mods --add-modules sample.target --add-reads sample.consumer=sample.target --module sample.consumer/app.ReflectProbe reads
```

### 6.2. Bash/Linux/macOS

```bash
mkdir -p mods
javac --release 18 --module-source-path src -d mods src/sample.target/module-info.java src/sample.target/sample/target/api/ExportedApi.java src/sample.target/sample/target/internal/InternalApi.java src/sample.target/sample/target/opened/DeepApi.java src/sample.consumer/module-info.java src/sample.consumer/app/ReflectProbe.java

java --module-path mods --add-modules sample.target --module sample.consumer/app.ReflectProbe
java --module-path mods --add-modules sample.target --add-reads sample.consumer=sample.target --module sample.consumer/app.ReflectProbe reads
```

`--add-modules sample.target` tells the launcher to **resolve** target as an additional root. It does not grant `sample.consumer` permission to read target. Only `--add-reads sample.consumer=sample.target` in case B adds a runtime read edge; the program accepts argument `reads` to verify the active mode.

### 6.3. Expected Output

Run A:

```text
mode=no read edge
consumer.canRead(target)=false
PASS: public reflection on exported package
PASS: exports does not open private members
PASS: class discovery is not access permission
PASS: private reflection on opened package
PASS: reflection did not modify readability
```

Run B:

```text
mode=explicit read edge
consumer.canRead(target)=true
PASS: public reflection on exported package
PASS: exports does not open private members
PASS: class discovery is not access permission
PASS: private reflection on opened package
PASS: reflection did not modify readability
```

| Observation | Without Read Edge | With `--add-reads` |
| --- | --- | --- |
| Target present in boot layer | Yes | Yes |
| `consumer.canRead(target)` | `false` | `true` |
| `Constructor.newInstance` on exported public class | Succeeds | Succeeds |
| `Method.invoke` on exported public method | Succeeds | Succeeds |
| `Field.get` on exported public field | Succeeds | Succeeds |
| `trySetAccessible` on private method in exported-only package | `false` | `false` |
| Public constructor in non-exported/non-opened package | `IllegalAccessException` | `IllegalAccessException` |
| Private method in opened package after `trySetAccessible` | Succeeds | Succeeds |

**Conclusion from the experiment:** adding readability does not alter exports/opens. Public core reflection succeeds even when a read edge is absent due to the assume-readability contract; private reflection still depends on opens.

### 6.4. Replacing with requires When Developing a Real Application

If you edit `src/sample.consumer/module-info.java` in the practice directory to:

```java
module sample.consumer {
    requires sample.target;
}
```

After recompiling, you can run:

```bash
java --module-path mods --module sample.consumer/app.ReflectProbe reads
```

Now `sample.target` is resolved via the `requires` dependency and the consumer genuinely has permission to read target. `--add-modules` is unnecessary; public/private reflection still obeys exports/opens permissions.

**`requires` does not turn `sample.target.internal` into a public API**, nor does it permit accessing private members of an exported-only package.

## 7. Why Does Compile-Time Access Differ from Runtime Reflection?

### 7.1. Invalid Import When requires Is Missing

Here is a snippet that **intentionally does not compile** if placed in named module `sample.consumer` without adding `requires sample.target;`:

```java
// Counterexample on the consumer side: module lacks requires sample.target.
import sample.target.api.ExportedApi;

public class DirectUse {
    public static void main(String[] args) {
        System.out.println(new ExportedApi().greet());
    }
}
```

Even when target has `exports sample.target.api;`, `javac` still needs the consumer to **read target** in order to use that type directly. Adding `--add-modules` **only on the run command** does not fix the compile error. For a real dependency in an application, the standard way is declaring `requires sample.target;` and ensuring the target package is exported.

In special tooling or white-box tests, `javac --add-reads sample.consumer=sample.target` can be a configuration option; do not abuse it to hide missing dependencies in the module descriptor.

Conversely, `ReflectProbe.java` only references `Class<?>`, `Method`, `Field`, `Constructor`, and binary names as strings. There are no types from target in compiled Java signatures, so the consumer does not need `requires sample.target;` to compile.

### 7.2. Obtaining Metadata Differs from Invoking Members

`Class.forName(Module, String)` does not check access. Therefore:

```java
Class<?> internal = Class.forName(
        target, "sample.target.internal.InternalApi");

// Name and metadata can be retrieved even though the package is not exported.
System.out.println(internal.getName());
System.out.println(internal.getDeclaredConstructors().length);
```

However, `internal.getConstructor().newInstance()` is still blocked by `IllegalAccessException`. This is the difference between **class discovery** and **permission to use a member**. `Module.canRead()` likewise only reports graph state; it is not a mechanism for accessing a class.

### 7.3. Public Visibility and Deep Reflection Are Two Separate Levels

- `getMethod("greet")` finds a public method; `invoke` executes after access checks.
- `getDeclaredMethod("secret")` can retrieve metadata for a private method, yet does not mean the caller can invoke it.
- `trySetAccessible()` checks whether Java language access checks can be suppressed; returns `false` if the module does not permit it.
- `setAccessible(true)` can throw `InaccessibleObjectException` instead of silently bypassing JPMS.
- `canAccess(receiver)` checks whether the caller can use the reflected object at the time of calling; it is **not** a check of only the read edge.

In this lesson, an exported-only package allows public reflection but does not allow `secret()`. An opened package allows deep reflection, including private members. Do not infer that `public class` implies `private field` will be accessible.

### 7.4. Special Detail: opens Is Considered Exported at Runtime

According to the `Module.isExported(package, other)` Javadoc, **a package open to a module is considered exported to that module at runtime**. Thus:

```text
module-info.java:
    opens sample.target.opened;          # no exports

Runtime:
    target.isOpen("sample.target.opened", consumer)      -> true
    target.isExported("sample.target.opened", consumer)  -> true

Descriptor:
    target.getDescriptor().exports()
        does not list sample.target.opened
```

This explains why a `true` result from `Module.isExported` at runtime should not be used to infer a literal `exports` directive in the descriptor. Compile-time direct references must still satisfy `requires` and `exports` rules, while core reflection relies on runtime checks.

## 8. Module Configuration: What Changes, What Does Not?

| Tool / Directive | Primary Effect | Does Not Automatically Do |
| --- | --- | --- |
| `requires sample.target;` | Adds dependency/read edge between named modules | Does not open private packages |
| `requires transitive sample.target;` | Lets modules reading the declaring module also read target transitively | Does not grant deep reflection without opens |
| `--add-modules sample.target` | Adds target to the runtime root modules set | Does not grant a read edge to consumer |
| `--add-reads sample.consumer=sample.target` | Adds a runtime read edge from consumer to target | Does not export or open packages |
| `exports sample.target.api;` | Permits public APIs in the package for modules reading target at compile time | Does not grant access to private members |
| `exports sample.target.api to sample.consumer;` | Qualified export to the receiving module | Does not open private members |
| `opens sample.target.opened;` | Permits deep reflection from other modules | Does not add `requires` in source |
| `opens sample.target.opened to sample.consumer;` | Permits deep reflection restricted to consumer | Does not grant other modules the same opening right |
| `--add-exports sample.target/sample.target.internal=sample.consumer` | Adds runtime export for a package's public API | Does not open private members |
| `--add-opens sample.target/sample.target.api=sample.consumer` | Opens package for runtime deep reflection | Does not add a compile-time dependency in descriptor |

`--add-exports`, `--add-opens`, and `--add-reads` are useful during diagnostics or white-box tests, yet module contracts should be considered instead of defaulting to putting all permission-opening flags into production.

**Note about the tests:** if you enable extra `--add-exports` or `--add-opens` on the example's three packages themselves, some assertions in `ReflectProbe` will change outcomes because the module state differs from the fixture. That is expected behavior, not Java responding inconsistently. Build a separate test mode if you want to measure the effect of those options.

### 8.1. Core Reflection Does Not Represent All Dynamic Access APIs

`AccessibleObject` defines the assume-readability rule for **reflected objects**. One cannot infer that `MethodHandles.Lookup` or all dynamically linked bytecode will automatically ignore readability. Those mechanisms have their own access contracts, and certain `MethodHandles` operations require the caller to have a real read edge.

When writing framework tooling, do not use a successful `Method.invoke` check to guarantee `MethodHandles.privateLookupIn` will succeed. Evaluate readability, exports, opens, and `Lookup` permissions separately for the actual API used.

## 9. Diagnosing Errors in Real Modular Projects

| Symptom | What to Verify | Resolution |
| --- | --- | --- |
| `ModuleLayer.boot().findModule("sample.target")` is empty | Target is only on the module path but was not resolved | Add valid `requires` or `--add-modules` at launch |
| Java source `import` of public class fails | Consumer lacks readability, or target does not export the package | Fix `module-info.java` per real dependencies |
| `Class.forName(Module, name)` returns `null` | Wrong binary name, class not in specified module, or module does not contain the class | Check module, package, binary name, and compilation output |
| Obtained `Class<?>` yet `newInstance()` throws `IllegalAccessException` | Class/constructor not accessible via package export | Check `Module.isExported`, class modifiers, and constructor modifiers |
| `getDeclaredMethod` finds method yet `trySetAccessible` returns `false` | Package not opened to caller or member cannot be opened per contract | Check `opens`/`--add-opens`, minimize deep reflection |
| `setAccessible(true)` throws `InaccessibleObjectException` | Module does not permit access-check suppression | Use exported public APIs or open intentionally |
| `canRead(target)` returns `false` yet `invoke` succeeds | Follows core reflection's assume-readability rule | Do not add `requires` solely to justify reflection if there is no static dependency |
| `canRead(target)` stays `false` after reflection | Access checks do not mutate the module graph | Use `requires`/`--add-reads` if a read edge is genuinely required |
| Package is `opens`ed yet `isExported` returns `true` | Runtime treats an open package as exported to the opened module | Check `isOpen` or `ModuleDescriptor.exports()` to distinguish |
| Test run on classpath does not reproduce the error | Caller resides in the unnamed module with different readability rules | Run consumer as a **named module** on the module path |

### 9.1. Recommended Investigation Order

When encountering a reflection error, check in order:

1. **Right module graph?** Which module layer is target in? Are `--add-modules` or `requires` present?
2. **Real read edge?** Check `consumer.canRead(target)`, remembering that core reflection only assumes a read edge during access checks.
3. **Right package?** Use `Class.getPackageName()` and `Class.getModule()` to find which module/package the class belongs to.
4. **Package exported or opened?** Check `target.isExported(p, consumer)` and `target.isOpen(p, consumer)`; inspect the descriptor if you need to distinguish compile time from runtime.
5. **Public or private member?** Check modifiers and suppression permissions; use `canAccess`/`trySetAccessible` instead of guessing.
6. **Right API being called?** `Method.invoke` is core reflection; `MethodHandles.Lookup` or a bytecode-generating framework may check permissions differently.

Do not fix every error with `--add-opens java.base/...`. Broadly widening permissions is hard to reproduce and masks broken module configurations; for normal applications, fixing `requires`/`exports`/`opens` on the intended module is clearer and easier to maintain.

### 9.2. Why Should isAccessible() Not Be Used?

`AccessibleObject.isAccessible()` is deprecated because its name is misleading: it only reports the state of the **suppression of access checks** flag, without actually evaluating the caller's access rights. On modern JDKs, use:

- `canAccess(receiver)` to ask whether the current caller has permission to access the reflected object.
- `trySetAccessible()` to attempt enabling suppression when needed, returning a boolean.
- `setAccessible(true)` if you want the operation to fail with an exception when access cannot be opened, and actively handle `InaccessibleObjectException`.

Avoid catching generic `Exception` and proceeding to call `invoke`, as that masks the true root cause: class discovery error, module access error, or an exception thrown by the target method.

## 10. Self-Check Questions

**Question 1.** `sample.consumer` does not declare `requires sample.target;`, yet runtime adds `--add-modules sample.target`. Is `consumer.canRead(target)` necessarily `true`?

No. `--add-modules` ensures target is resolved; it does not automatically grant consumer a read edge.

**Question 2.** Why does `Method.invoke` succeed on `ExportedApi.greet()` even when `canRead(target) == false`?

Because core reflection assumes readability when checking access for `Method`. Both `ExportedApi` and `greet()` are public, and the package is exported, so public access remains valid. The module graph is not modified.

**Question 3.** Can `InternalApi` be called via reflection merely because `Class.forName(target, name)` finds the class?

No. Discovery does not equal access. The `internal` package is neither exported nor opened; `Constructor.newInstance` is denied.

**Question 4.** If the consumer module adds `requires sample.target;`, does private `ExportedApi.secret()` automatically become accessible?

No. `requires` only creates a dependency/readability edge; private access across modules still requires an opened package or eligible permission conditions under Java's contract.

**Question 5.** Why can `Module.isExported(package, consumer)` still return `true` for a package that only has `opens`?

The `Module` Javadoc treats a package opened to a module as exported to that module **at runtime**. That is neither an `exports` directive in source nor does it create a `requires` edge.

**Question 6.** Why can you not infer from `Method.invoke` succeeding that `MethodHandles.privateLookupIn` will succeed?

The two APIs have different access contracts. The assume-readability rule is specified specifically for core reflection; it does not automatically apply to every method-handle `Lookup`.

## 11. Checklist and Extended Exercises

- [ ] Two named modules `sample.target` and `sample.consumer`, without using the unnamed module.
- [ ] Consumer initially does not declare `requires sample.target;`.
- [ ] Target is resolved in the boot layer via `--add-modules sample.target`.
- [ ] `consumer.canRead(target)` is `false` before and after using reflected objects.
- [ ] Public constructor, public method, and public field in the exported package are accessed successfully via core reflection.
- [ ] Private method in the exported-only package cannot enable `trySetAccessible`.
- [ ] `setAccessible(true)` on that private method throws `InaccessibleObjectException`.
- [ ] `Class.forName(Module, name)` retrieves the class in the non-exported package, yet instantiation fails with `IllegalAccessException`.
- [ ] Private method in the opened package can be invoked once `trySetAccessible` succeeds.
- [ ] Understand why `isExported` at runtime can return `true` for an opened-only package.
- [ ] Adding `--add-reads` or `requires` makes `canRead` become `true` without automatically opening private permissions.
- [ ] Can run the same example on JDK 18+ using `javac --release 18` and `java --module-path`.

**Exercise 1 — changing readability:** Run the experiment in both modes: without a read edge and with `--add-reads`. Record `canRead` and each `PASS` line. Explain why core reflection outcomes stay unchanged while the read edge changes.

**Exercise 2 — qualified exports:** Change `exports sample.target.api;` to `exports sample.target.api to sample.consumer;`. Verify consumer can still call public members via reflection, while another named module not in the export recipient list does not have the same right.

**Exercise 3 — qualified opens:** Change `opens sample.target.opened;` to `opens sample.target.opened to sample.consumer;`. Add another caller module in the lab directory to prove deep reflection permission is granted per recipient module.

**Exercise 4 — another boundary API:** Try `MethodHandles.publicLookup()` or `MethodHandles.privateLookupIn(...)` in a separate example, comparing its `requires`/`exports`/`opens` requirements with core reflection. Do not assume both APIs share the same assume-readability rule.

**Completion criteria:** You can accurately explain when `requires` is needed for normal Java code, when core reflection assumes readability, and why that **does not** break the target module's encapsulation boundary.

## References

- [AccessibleObject — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html): assume-readability rule for `Field`, `Method`, and `Constructor`, `canAccess`, `trySetAccessible`, and `setAccessible`.
- [Module — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html): `canRead`, `isExported`, `isOpen`, and runtime read/export/open updates.
- [Class — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): `Class.forName(Module, String)` does not check class accessibility.
- [java.lang.module — Module Resolution](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/package-summary.html): how the readability graph and `requires` dependencies are computed.
- [java launcher — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `--add-modules`, `--add-reads`, `--add-exports`, `--add-opens`.
- [javac — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--module-source-path`, `--release`, and options when compiling modular code.
- [The Java Language Specification, Chapter 7 — Packages and Modules](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html): module declarations, `requires`, `exports`, and `opens`.
