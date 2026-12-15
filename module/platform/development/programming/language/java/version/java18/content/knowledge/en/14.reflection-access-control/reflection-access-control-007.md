# exports and opens: Distinguishing Public API Access from Reflection on Non-Public Members

## 1. Objective and Context

In the Java Platform Module System (JPMS), a class declared `public` **does not mean** every other module can use that class. Similarly, Reflection finding a `private field` **does not mean** it can read that field. Since Java introduced named modules, access depends simultaneously on class/member modifiers, relationships between modules, and `exports`/`opens` directives.

This lesson belongs to the **Reflection Access Control** chapter in module `JAVA_VERSION_JAVA18`. The goal is to grasp the Java 18 contracts that still apply on modern JDKs: calling public APIs, controlling access with Reflection, handling diagnostics, and verifying permissions on the running JDK itself. The JPMS and strong encapsulation rules below remain foundational in Java today.

After this lesson, you will be able to:

- Explain how `requires`, `exports`, and `opens` address three different requirements.
- Distinguish **public API access** from **deep reflection** on `private`, package-private, and `protected` members.
- Predict the behavior of `getDeclaredField()`, `canAccess()`, `trySetAccessible()`, and `setAccessible(true)`.
- Design modules with qualified `exports ... to ...` and `opens ... to ...` under the principle of least privilege.
- Use `Module.isExported(...)` and `Module.isOpen(...)` to verify runtime configuration.
- Distinguish the effects of `--add-exports` and `--add-opens`, without arbitrarily treating flags as long-term solutions.
- Recognize the corresponding conditions when using `MethodHandles.privateLookupIn`.

## 2. Three Questions Before Accessing a Class

Do not mix up the following questions:

1. **Does the caller's module read the module containing the API?** Read relationships are normally declared with `requires` in `module-info.java`.
2. **Does the package expose a public API to the caller?** `exports` allows code in other modules to reference public types of the package in Java source and call public members under Java language access rules.
3. **Is the package opened for deep reflection?** `opens` allows authorized modules to use Reflection to request suppression of Java access checks for non-public members.

Concise syntax:

~~~java
module org.example.library {
    exports org.example.api;
    opens org.example.internal to org.example.inspector;
}

module org.example.inspector {
    requires org.example.library;
}
~~~

Here:

- `org.example.inspector` reads `org.example.library` via `requires`.
- `org.example.api` is **exported**: consumers can import public types and use the public API.
- `org.example.internal` is **opened** specifically to `org.example.inspector`: the inspector can use deep reflection, yet cannot automatically import internal types in source.
- Other modules are not granted deep reflection access to `org.example.internal` merely by knowing class names.

Summary: **`requires` is a read relationship; `exports` is the public programming interface; `opens` is runtime deep reflection permission.**

## 3. Comparison Table of exports and opens

Consider a **caller belonging to another named module** that already reads the API-providing module and has no extra privileges:

| Package Declaration in Providing Module | Import Public Type in Caller Source | Call Public API per Java Language Access | Deep Reflection into Private Field/Method |
| --- | --- | --- | --- |
| Only `exports p;` | Yes | Yes | No |
| Only `opens p;` | No | No source-level permission; public types can be accessed at runtime under package-opening rules | Yes |
| `exports p;` and `opens p;` | Yes | Yes | Yes |
| Neither `exports` nor `opens` | No | No | No |
| `exports p to m;` | Only module `m` | Only module `m` per export rules | No |
| `opens p to m;` | No | No import permission from `opens` | Only module `m` |

This table describes permissions granted at the module level. It **does not bypass** Java-level modifiers: for example, a `public` member does not make a package-private class public, and `protected` still has its own access conditions.

A package can be both `exports`ed and `opens`ed, or use only one directive. The two directives are not equivalent and cannot substitute for each other when an application has clear security requirements.

### What Does exports Grant?

~~~java
module org.example.library {
    exports org.example.api;
}
~~~

Another module with `requires org.example.library;` can:

- Import `org.example.api.PublicService` if the class is `public`.
- Invoke public constructors and public methods if Java access rules are satisfied.
- Use Reflection on public members of public types in the exported package.
- **Not automatically** use `setAccessible(true)` to read private fields from another module.

### What Does opens Grant?

~~~java
module org.example.library {
    opens org.example.internal to org.example.inspector;
}
~~~

Inside module `org.example.inspector`, Reflection can suppress Java access checks for members in package `org.example.internal`. This permission covers reading private fields or invoking private methods under the corresponding Reflection rules. `opens` **does not** allow source code to import types from an unexported package.

This is broader and stronger permission than merely publishing a public API. When deep reflection is unnecessary, do not open a package unconditionally.

## 4. Complete Example: One Providing Module, One Inspecting Module

The example uses two named modules and a simple source layout:

~~~text
project/
└── src/
    ├── org.example.library/
    │   ├── module-info.java
    │   └── org/example/
    │       ├── api/
    │       │   └── Greeting.java
    │       └── internal/
    │           └── Settings.java
    └── org.example.inspector/
        ├── module-info.java
        └── org/example/inspector/
            └── Main.java
~~~

### 4.1. Library's module-info

File `src/org.example.library/module-info.java`:

~~~java
module org.example.library {
    exports org.example.api;
    opens org.example.internal to org.example.inspector;
}
~~~

Package `api` is exported to all modules; package `internal` is not exported, yet is conditionally opened to the inspector.

### 4.2. Public API with a Private Field

File `src/org.example.library/org/example/api/Greeting.java`:

~~~java
package org.example.api;

public final class Greeting {
    private final String internalCode = "G-001";

    public String hello() {
        return "Xin chào";
    }
}
~~~

Class `Greeting` is public in an exported package. Callers in other modules have permission to use `hello()`, yet cannot read `internalCode` via deep reflection with `exports` alone.

### 4.3. Class in an opens-Only Package

File `src/org.example.library/org/example/internal/Settings.java`:

~~~java
package org.example.internal;

public final class Settings {
    private final String exampleValue = "demo-only";

    public Settings() {
    }
}
~~~

`Settings` is declared public for easy observation, yet package `org.example.internal` is **not exported**. Therefore, the inspector cannot write `import org.example.internal.Settings` in source, even though the package is opened for Reflection.

Use only `demo-only` data for illustration. Never print real tokens, passwords, or sensitive data when verifying deep reflection.

### 4.4. Inspector's module-info

File `src/org.example.inspector/module-info.java`:

~~~java
module org.example.inspector {
    requires org.example.library;
}
~~~

`requires` lets the inspector read the library module. It does not automatically grant permission to open all packages of the library.

### 4.5. Program Using Both Public and Private Reflection

File `src/org.example.inspector/org/example/inspector/Main.java`:

~~~java
package org.example.inspector;

import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import org.example.api.Greeting;

public final class Main {
    public static void main(String[] args) throws Exception {
        Greeting greeting = new Greeting();

        // 1. Public API in exported package: works normally.
        System.out.println(greeting.hello());

        Method publicMethod = Greeting.class.getMethod("hello");
        System.out.println(publicMethod.invoke(greeting));

        // 2. Finding a private field does not mean permission to read it.
        Field internalCode =
                Greeting.class.getDeclaredField("internalCode");
        System.out.println(
                "exported-only private accessible? "
                        + internalCode.trySetAccessible());
        System.out.println(
                "canAccess? " + internalCode.canAccess(greeting));

        // 3. Class resides in an opened, non-exported package.
        Class<?> settingsClass =
                Class.forName("org.example.internal.Settings");

        Constructor<?> constructor =
                settingsClass.getDeclaredConstructor();
        boolean constructorAllowed = constructor.trySetAccessible();
        System.out.println("opened constructor? " + constructorAllowed);

        if (!constructorAllowed) {
            throw new IllegalStateException(
                    "org.example.internal is not open to inspector");
        }

        Object settings = constructor.newInstance();
        Field exampleValue =
                settingsClass.getDeclaredField("exampleValue");

        if (!exampleValue.trySetAccessible()) {
            throw new IllegalStateException(
                    "Cannot access exampleValue reflectively");
        }

        System.out.println(exampleValue.get(settings));
    }
}
~~~

The program does not import `Settings`. Instead, `Class.forName(...)` retrieves `Class<?>` by name, and Reflection then accesses the constructor/field when `opens` permits it.

Note that `Class.forName(...)` or `getDeclaredField(...)` can locate Reflection objects yet **does not by itself prove permission to invoke/get**. These are two separate steps: *discovering a member* and *having permission to use the member*.

## 5. Compiling and Running the Example

From the `project` directory:

~~~sh
javac -d mods --module-source-path src \
    -m org.example.library,org.example.inspector

java --module-path mods \
    -m org.example.inspector/org.example.inspector.Main
~~~

The commands above illustrate a Linux/macOS terminal. For PowerShell or CMD, put the command on one line or use the shell's line-continuation character.

Typical output:

~~~text
Xin chào
Xin chào
exported-only private accessible? false
canAccess? false
opened constructor? true
demo-only
~~~

Explanation:

- `Greeting.hello()` works because the public class lies in an exported package.
- `Greeting.internalCode` is private and package `org.example.api` is **not yet opened** to the inspector: `trySetAccessible()` returns `false`.
- `Settings` lies in package `org.example.internal` which has `opens ... to org.example.inspector`: Reflection can suppress access checks to instantiate it and read the private field.
- Reading the private field in the example is solely to prove the contract; deep reflection should not be used as a shortcut for poorly designed APIs.

### Changing the Configuration and Predicting Results

Try changing the library to:

~~~java
module org.example.library {
    exports org.example.api;
    // Removed opens org.example.internal to org.example.inspector;
}
~~~

Re-run after compiling. `Greeting` still works, but `Settings`'s `constructor.trySetAccessible()` returns `false`. If `setAccessible(true)` is called instead of `trySetAccessible()`, the call can throw `InaccessibleObjectException` because the module does not open the package to the caller.

Change back to:

~~~java
module org.example.library {
    exports org.example.api;
    opens org.example.api to org.example.inspector;
    opens org.example.internal to org.example.inspector;
}
~~~

Now the inspector can suppress access checks on the private field `Greeting.internalCode` as well. This illustrates a package that is both **exported** for API consumers and **conditionally opened** to a trusted framework or tool.

## 6. Discovering a Member Differs from Accessing a Member

Several Reflection APIs are easily misunderstood:

| API | Purpose | What Must Not Be Inferred |
| --- | --- | --- |
| `Class.getMethod(...)` | Finds a public method per Reflection rules. | Does not prove the caller can invoke it in every module configuration. |
| `Class.getDeclaredMethod(...)` | Finds a directly declared method, including nonpublic ones. | Does not automatically grant permission to invoke a private method. |
| `Class.getDeclaredField(...)` | Finds a directly declared field, including private ones. | Does not automatically grant `Field.get`/`set` permission. |
| `Field.canAccess(instance)` | Checks whether the current caller can use the reflected field with this instance. | Does not alter permissions. |
| `Field.trySetAccessible()` | Attempts to enable access-check suppression. | Does not guarantee success; returns `false` if blocked by module. |
| `Field.setAccessible(true)` | Requests access-check suppression. | Can throw `InaccessibleObjectException` when unpermitted. |

`canAccess` requires an appropriate argument:

- For instance fields/methods: pass an instance of the declaring class or a compatible subtype.
- For static fields/methods and constructors: pass `null`.
- An argument of the wrong kind can cause `canAccess` to throw `IllegalArgumentException`, rather than simply returning `false`.

Safe diagnostic example:

~~~java
Field field = Greeting.class.getDeclaredField("internalCode");

boolean before = field.canAccess(new Greeting()); // false
boolean enabled = field.trySetAccessible();        // false: exports only

System.out.printf("before=%s, enabled=%s%n", before, enabled);
~~~

For a public method in an exported package, a caller with access can invoke it directly or via `Method.invoke`; enabling access suppression is unnecessary. `setAccessible(true)` is not a mandatory step for all Reflection.

### Conditions Under Which setAccessible Can Succeed

According to the `AccessibleObject` contract, across two different named modules, enabling access suppression is allowed in cases such as:

- A public member of a public class in a package exported to the caller.
- A `protected static` case on a public class in an exported package where the caller is a compatible subclass.
- The declaring class lies in a package opened to the caller module: non-public members can be deep-reflected.

If the caller and declaring class belong to **the same module**, suppression can be enabled without needing cross-module exports/opens. This is a major difference between a library reflecting its own classes and an external framework reflecting into a library.

The `exports`/`opens` policy does not replace all `public`, `protected`, package-private, and `private` rules in Java source.

## 7. Qualified exports and Qualified opens

Both directives support the `to` form to specify a list of named modules granted permission.

Example:

~~~java
module org.example.library {
    exports org.example.api;
    exports org.example.spi to org.example.plugin;

    opens org.example.model to org.example.json;
    opens org.example.internal to org.example.inspector;
}
~~~

Meaning:

- `org.example.api` is exported to all modules that read the library.
- `org.example.spi` is exported only to `org.example.plugin`.
- `org.example.model` is opened only to `org.example.json`, for example a serialization library needing to read/write fields.
- `org.example.internal` is opened only to `org.example.inspector`, not to other modules.

Qualified `opens` is usually preferable to `opens package;` when only one specific framework needs access to private members. If a framework needs multiple packages, consider opening each package individually rather than automatically switching to `open module`.

### opens Is Not exports

The following import is **invalid** in the inspector if the package is only opened and not exported:

~~~java
// Intentionally invalid example in module org.example.inspector:
import org.example.internal.Settings;
~~~

The compiler does not grant import permission from `opens`. The fact that the earlier example program succeeded using `Class.forName` and Reflection is the result of **runtime deep reflection**, not an indication that the package has become a source-level API.

Conversely, `exports org.example.api;` alone does not let the inspector call `setAccessible(true)` on every private field of the API class.

## 8. Verifying Modules with the Module API

Besides observing exceptions, an application can inspect module permissions at runtime:

~~~java
Module library = Greeting.class.getModule();
Module inspector = Main.class.getModule();

System.out.println(library.getName()); // org.example.library

System.out.println(
        library.isExported("org.example.api", inspector)); // true

System.out.println(
        library.isOpen("org.example.api", inspector)); // false if exports only

System.out.println(
        library.isOpen("org.example.internal", inspector)); // true

System.out.println(
        inspector.canRead(library)); // true via requires
~~~

Use the `isExported(packageName, otherModule)` and `isOpen(packageName, otherModule)` forms when checking qualified directives. The forms without `otherModule` ask whether permission is granted **unconditionally** to all modules, and cannot replace checking permissions dedicated to the inspector.

The returned values describe the module configuration **at runtime**; launcher flags or valid module updates can make results differ from the original `module-info.java` configuration.

Do not use `isExported(...)` to conclude a private field is readable. You must check `isOpen(...)` for the right package, combined with caller rules and the member's access state.

## 9. How Does --add-exports Differ from --add-opens?

During diagnostics or tool integration when `module-info.java` cannot yet be edited, the launcher can extend module permissions using flags.

| Option | Primary Effect | Does Not Substitute For |
| --- | --- | --- |
| `--add-exports module/package=target` | Grants additional permission to use the package's public API to the target module. | Deep reflection permission on private members. |
| `--add-opens module/package=target` | Opens the package to the target module so Reflection can suppress access checks. | Compile-time permission to import public APIs. |
| `--add-reads source=target` | Adds a module read edge. | Does not export or open packages by itself. |

Example: adding private reflection access into `org.example.api` only for the inspector at runtime:

~~~sh
java --module-path mods   --add-opens org.example.library/org.example.api=org.example.inspector   -m org.example.inspector/org.example.inspector.Main
~~~

With that flag, calling `trySetAccessible()` on `Greeting.internalCode` can return `true`, even though the library's `module-info.java` has not declared `opens org.example.api`. Note that the example's main output can change depending on runtime flags.

Granting permission to an application running on the classpath (unnamed modules) uses the `ALL-UNNAMED` target syntax:

~~~sh
java --add-opens org.example.library/org.example.internal=ALL-UNNAMED ...
~~~

This is an access-widening configuration, **not** something to apply by default to every package. In modular applications where you control the module descriptor, prefer `opens ... to ...` with the exact target named module.

### Why Not Use add-exports to Open a Private Field?

Suppose the `opens org.example.internal to org.example.inspector;` directive was **removed** from the library module and recompiled. Then, if you run only with the following flag:

~~~sh
java --module-path mods   --add-exports org.example.library/org.example.internal=org.example.inspector   -m org.example.inspector/org.example.inspector.Main
~~~

The inspector receives additional permission to use the **public** API of package `internal` under runtime rules. However, in a configuration **without `opens`**, `--add-exports` **does not** make private fields accessible via `setAccessible(true)`. To perform deep reflection across module boundaries, a specifically targeted opened package is required.

Do not use launcher flags to bypass every library boundary without design and security justification. If the public API suffices, the right solution is usually to call that API.

## 10. MethodHandles.privateLookupIn Also Needs opens

Besides Core Reflection (`Field`/`Method`/`Constructor`), `MethodHandles.Lookup` also obeys module permissions.

Example obtaining a lookup able to access private members of `Settings`:

~~~java
import java.lang.invoke.MethodHandles;

Class<?> settingsClass =
        Class.forName("org.example.internal.Settings");

MethodHandles.Lookup lookup =
        MethodHandles.privateLookupIn(
                settingsClass,
                MethodHandles.lookup());
~~~

For `privateLookupIn` to work **across two different modules**:

1. The caller lookup needs sufficient `PRIVATE` and `MODULE` access modes.
2. The caller module must **read** the target's module.
3. The target module must **open** the target's package to the caller module.

Thus, `exports` of a public API is **insufficient** to create a cross-module private lookup. In our example configuration, `org.example.internal` is opened to the inspector, so the deep lookup request can succeed.

Do not confuse `MethodHandles.lookup()` with `publicLookup()`. `publicLookup()` only has very limited access to public types/public members in unconditionally exported packages and cannot elevate itself into a private lookup for another module.

Warning: a deep lookup can grant broad access capabilities beyond reading a field; only grant `opens` to modules that are truly trusted and necessary.

## 11. opens Does Not Mean Permission to Modify Every final Field

One case where unwarranted extrapolation must be avoided is `final` fields. Opening a package and enabling the accessible flag does not mean any `final` field can be validly overwritten.

Modern rules strongly restrict mutating `final`, especially for:

- `static final` fields.
- `final` fields in records.
- `final` fields in hidden classes.
- Other cases governed by modern JDK final-field mutation policies.

A framework can legally read a private field after `opens`, yet `Field.set(...)` on a `final` field can still be denied or separately restricted. **Use constructors, public APIs, factories, or suitable data designs instead of relying on modifying `final` fields via Reflection.**

This point is critical for serialization, dependency injection, and object-mapping libraries: *opening a package for Reflection* is not a contract permitting every immutability invariant of an object to be broken.

## 12. open module and unnamed module: Special Contexts

Besides `opens p;` in a normal named module, Java also has:

~~~java
open module org.example.legacyintegration {
    requires org.example.library;
}
~~~

`open module` opens every package of that module for deep reflection. However, it **does not automatically export all packages as APIs importable from source**. To expose a public API for other modules to use in source, appropriate `exports` directives are still needed. An `open module` cannot declare separate `opens` directives.

An **unnamed module** (typically code on the classpath) has different open/export rules than a named module. Therefore, a Reflection example that works when both classes are on the classpath may fail when separated into named modules with `module-info.java`. Verify against an actual module configuration when analyzing issues.

Do not choose `open module` merely because a framework needs access to one package. Prefer conditionally opening only the packages truly needed.

## 13. Diagnosing Reflection Access Errors

When access fails, distinguish three stages:

| Stage | Symptom | Resolution |
| --- | --- | --- |
| **Compile** | `package ... is not visible`, import fails | Check `requires`, `exports`, and module source/module path. `opens` does not grant import rights. |
| **Discovery** | `ClassNotFoundException`, `NoSuchFieldException`, `NoSuchMethodException` | Check binary class name, member name, module resolution, and exact signature. |
| **Access** | `trySetAccessible() == false`, `InaccessibleObjectException`, or `IllegalAccessException` | Check declaring module/package, caller module, exports/opens, and member modifiers. |

Two common cases:

### Case A: Public API Works, Private Field Is Blocked

~~~java
Method publicMethod = Greeting.class.getMethod("hello");
System.out.println(publicMethod.invoke(new Greeting())); // OK

Field hidden = Greeting.class.getDeclaredField("internalCode");
System.out.println(hidden.trySetAccessible()); // false: api not opened
~~~

This is correct behavior when the package is only `exports`ed. Do not treat this as a Reflection bug or try to fix it with `--add-exports`.

### Case B: Package Is Opened, Yet Code Cannot Import the Class

~~~java
// Does not compile from module inspector if only opens internal is present:
import org.example.internal.Settings;
~~~

This is also correct behavior. The package is opened for Reflection, not published as a public source API. If importing is genuinely needed, the library must decide whether to `exports` an appropriate API.

### Diagnostic Checklist

1. Read `Class.getModule()` of the target class and caller.
2. Identify the declaring class's package, without confusing it with the receiver's package or a subclass's package.
3. Check whether the caller has a read edge to the target module.
4. Check `isExported(package, callerModule)` for public API access.
5. Check `isOpen(package, callerModule)` for deep reflection.
6. Identify whether the member is `public`/`protected`/package-private/`private`.
7. Use `canAccess(...)` or `trySetAccessible()` instead of assuming success.
8. If `setAccessible(true)` must be used, handle `InaccessibleObjectException` and clearly report the required permission.
9. Cross-check launcher flags and `module-info.java` against CI/production environments.
10. Prefer updating the API/module descriptor or framework configuration in the least-privileged way.

## 14. Library and Framework Design Principles

When designing modular APIs:

- **Export stable API packages** for direct use by other applications.
- **Keep implementation packages unexported** if they are not part of the user contract.
- **Open only packages requiring reflection** to specific frameworks via `opens ... to ...`.
- **Avoid making implementations public merely so a framework can instantiate objects**; consider factories, service providers, or framework configuration.
- **Do not habitually use `open module` or `--add-opens ...=ALL-UNNAMED`** when narrower permissions are possible.
- **Do not treat `setAccessible(true)` as an ability to bypass module limits**: JPMS enforces access boundaries that cannot be arbitrarily overridden.
- **Keep tests running in named-module mode** if production runs in named-module mode; do not test solely on the classpath.
- **Do not let error messages or educational examples print real sensitive data** when demonstrating Reflection reading private fields.

## 15. Practice Exercises

### Exercise 1: Fill in the Permission Table

Suppose module `com.acme.app` reads `com.acme.lib`. For each configuration below, predict three outcomes: importing a public type, Reflection calling a public method, and `trySetAccessible` on a private field.

1. Only `exports com.acme.api;`.
2. Only `opens com.acme.api to com.acme.app;`.
3. Both `exports` and `opens`.
4. No directive for the package.

**Self-check:** `exports` alone does not grant access to private members; `opens` alone does not grant permission to import types in source.

### Exercise 2: Run the Two-Module Example

Create the structure in Section 4, compile, and run. Record the `trySetAccessible` results on the private fields in `api` and `internal`. Remove the `opens` directive for internal, recompile, and compare.

### Exercise 3: Verify Using the Module API

Add logging:

~~~java
Module target = Greeting.class.getModule();
Module caller = Main.class.getModule();

System.out.println(
        target.isExported("org.example.api", caller));
System.out.println(
        target.isOpen("org.example.internal", caller));
~~~

Explain why you must use the overload taking `caller` when the module descriptor has qualified `opens`.

### Exercise 4: Compare trySetAccessible and setAccessible

For private field `Greeting.internalCode` when the package is only exported:

- Call `trySetAccessible()` and record the result.
- Call `setAccessible(true)` inside a separate `try/catch`.
- Identify the difference between the `false` value and `InaccessibleObjectException`.

Then add `opens org.example.api to org.example.inspector;` and retry.

### Exercise 5: Try --add-opens

Keep the original module descriptor, and run with:

~~~sh
java --module-path mods --add-opens org.example.library/org.example.api=org.example.inspector -m org.example.inspector/org.example.inspector.Main
~~~

Compare the private reflection result before/after the flag. Explain why launcher configuration can alter runtime permissions yet does not mean `org.example.api` gained a new public API.

### Exercise 6: privateLookupIn

Use `Class.forName("org.example.internal.Settings")` to obtain `Class<?>` without importing the unexported package, then call `MethodHandles.privateLookupIn(settingsClass, MethodHandles.lookup())` in the module granted opened permission. Repeat after removing `opens`. Predict why `IllegalAccessException` appears even though the caller has `requires` and the target class is public.

### Exercise 7: Module Design Decision

A serialization framework needs to read private fields of `com.acme.model`, while the application needs to import APIs from `com.acme.api`. Propose a `module-info.java` following the principle of least privilege. Explain why you should not open the entire module if the framework only needs one package.

## 16. Remember

- **`requires` declares that a module reads another module; `exports` publishes public APIs; `opens` permits deep reflection at runtime.**
- **A public class in an unexported package does not automatically become a public API for other modules.**
- **`exports` allows public API access but does not allow Reflection to read private fields across modules via `setAccessible(true)` alone.**
- **`opens` allows specified callers to suppress access checks on nonpublic members, yet does not allow importing unexported packages in source.**
- **`getDeclaredField()`/`getDeclaredMethod()` searches for a member, not grants permission to read, invoke, or write the member.**
- **`trySetAccessible()` returns `false` if it cannot be enabled; `setAccessible(true)` can throw `InaccessibleObjectException`.**
- **Qualified `opens ... to module` is generally safer than opening a package to every module.**
- **`--add-opens` is not equivalent to `--add-exports`.** Use launcher flags intentionally, preferring clear module contracts.
- **`MethodHandles.privateLookupIn` also requires an opened package and appropriate lookup/readability conditions.**
- **Opening a package does not remove all other restrictions**, such as rules for `final` fields; maintain immutability boundaries and least privilege.

## Official Documentation

- [JLS JDK 26 — Section 7.7.2 Exported and Opened Packages](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html#jls-7.7.2).
- [Java SE 26 — AccessibleObject: setAccessible, trySetAccessible, canAccess](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html).
- [Java SE 26 — Module: isExported, isOpen, canRead](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html).
- [Java SE 26 — MethodHandles.privateLookupIn](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html#privateLookupIn(java.lang.Class,java.lang.invoke.MethodHandles.Lookup)).
- [Java SE 26 — Field and final field access restrictions](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Field.html).
- [Oracle JDK 26 Migration Guide — --add-opens](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html).
