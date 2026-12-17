# Strong Encapsulation and Internal API Access Errors

Since Java 9, the Java platform has been organized into modules. Each module can specify which packages are exposed to other modules and which packages are strictly for internal use. This mechanism establishes a clear boundary between supported APIs and internal JDK implementation details.

**Strong encapsulation** means the JVM and compiler strictly enforce those boundaries. A class or member may be declared `public` yet remain inaccessible from another module if its containing package is not exported. Likewise, reflection is not permitted by default to open private members of a package belonging to another module.

This often surfaces issues when upgrading the JDK or libraries: legacy code that previously accessed `sun.*`, `com.sun.*`, or used reflection to modify internal fields may begin throwing errors. To diagnose accurately, distinguish among module readability errors, package export errors, deep reflection errors, and cases where an internal API has changed or been removed.

## 1. How Does Module-Level Encapsulation Differ from Java Access Modifiers?

Access modifiers such as `public`, `protected`, package-private, and `private` govern accessibility at the Java language level. JPMS (Java Platform Module System) adds a control layer at the module and package level.

A package can contain a public class and still not be exported by its module. In that case, other modules cannot use that public class merely by importing its fully qualified name.

For example, a module declares:

~~~java
module com.example.library {
    exports com.example.api;
}
~~~

This module publishes only the `com.example.api` package. The `com.example.internal` package remains an internal detail, even if it contains public classes.

The distinctions can be summarized as follows:

| Mechanism | What Does It Control? |
|---|---|
| `public` | Types or members can be accessed under language rules, if module boundaries permit |
| `protected` | Access from the same package or subclasses under Java rules |
| Package-private | Access within the same package |
| `private` | Access within the declaring class and permitted Java contexts |
| `exports` | Publishes public types of a package to other modules |
| `opens` | Permits deep reflection into a package at runtime |
| Strong encapsulation | Enforces module boundaries, including across many previously allowed reflection paths |

An important rule: **`exports` and `opens` do not replace access modifiers**. Exporting a package does not make private members public; opening a package enables deep reflection but does not let regular source code call private methods directly.

## 2. Why Did the JDK Enforce Strong Encapsulation?

Before Java 9, many applications and libraries relied on internal JDK classes. APIs such as `sun.misc.Unsafe`, `sun.reflect.*`, `sun.nio.ch.*`, or classes under `com.sun.*` could be used even though they were not Java SE APIs guaranteed to be stable.

That usage introduced several risks:

- The JDK struggled to evolve implementations because it had to preserve compatibility with external code depending on internals.
- Libraries could access private state of platform classes and violate JDK invariants.
- The same application could run on one JDK release yet fail after upgrading because field names, classes, or implementation details changed.
- Security and module-auditing tools could not reliably establish API boundaries if every package could be deeply accessed.

JPMS introduced module descriptors, the module graph, exports, and opens to separate public APIs from implementation details. Strong encapsulation enables the JDK to evolve without maintaining every internal detail as a public contract.

### 2.1. Milestones Across JDK Versions

| Version | Notable Change |
|---|---|
| Java 8 and earlier | No JPMS; many internal APIs accessible under legacy classpath behavior, with no stability guarantee |
| Java 9 | JPMS introduced; had a relaxed strong encapsulation phase to support migration |
| Java 9–15 | The `--illegal-access` option could control allowance of illegal access to certain legacy JDK packages |
| Java 16 | Strong encapsulation became the default; historical compatibility modes could still be used where supported |
| Java 17 and later | JEP 403 removed the ability to use `--illegal-access` to broadly open legacy JDK packages; specific packages must be opened or exported via targeted options |

Starting from JDK 17, adding `--illegal-access=permit` is no longer a way to restore legacy behavior. The launcher may emit warnings that the option was removed or is no longer effective. Targeted options like `--add-exports` and `--add-opens` can still be used for specific migration cases.

Certain critical internal APIs remain provided in separate modules for compatibility, but that does not turn them into APIs guaranteed to be stable. Check the documentation for your exact JDK and `jdeps` results rather than assuming all internal packages share the same status.

## 3. Reading Module Descriptors: `requires`, `exports`, and `opens`

A module can publish a package via `exports` or allow deep reflection via `opens`.

~~~java
module com.example.domain {
    exports com.example.api;
    exports com.example.spi to com.example.plugin;

    opens com.example.model to com.example.json;
}
~~~

Meaning:

- `exports com.example.api`: modules that read `com.example.domain` can access public types in this package.
- `exports com.example.spi to com.example.plugin`: only module `com.example.plugin` is exported this package.
- `opens com.example.model to com.example.json`: module `com.example.json` can perform deep reflection into the model package, including non-public members, under Java reflection rules.

A module wanting to use another module's API usually declares `requires`:

~~~java
module com.example.application {
    requires com.example.domain;
}
~~~

Whether one module reads another and whether a package is exported are two distinct conditions. A readability relationship can exist while a package remains unexported; in that case, access is still blocked.

### 3.1. `exports` Is Not Equivalent to `opens`

| Question | `exports` | `opens` |
|---|---|---|
| Allows source code to access public types? | Yes, if the module is readable and access modifiers allow | Does not itself grant source-level access |
| Allows reflection to access already-exported public APIs? | Yes, under normal access rules | Yes |
| Allows deep reflection into private fields/methods? | No | Yes |
| Can declare a qualified target? | Yes: `exports p to m;` | Yes: `opens p to m;` |
| Usable in an open module? | Yes | Open modules do not declare additional `opens` directives |

A module declared as `open module com.example.domain { ... }` opens all of its packages for deep reflection at runtime. An open module does not automatically export packages for source code in other modules. If both source APIs and reflection are needed, exports must still be designed separately.

### 3.2. Reflection Access Rules

Suppose a framework wants to read a private field in the model package:

~~~java
Field field = Model.class.getDeclaredField("id");
field.setAccessible(true);
Object value = field.get(model);
~~~

If the `com.example.model` package belongs to a named module and is not open to the framework's module, `setAccessible(true)` can throw `InaccessibleObjectException`. Merely having a private field or a public class is not enough to cross the module boundary.

Once the module opens the appropriate package, reflection still enforces remaining language and runtime rules. Opening a package does not make every operation valid: final fields, reflection limits, and JDK-specific restrictions still apply.

## 4. Identifying Common Access Errors

Error messages usually indicate which control layer is denying access. Reading the exact error type helps select the right fix.

| Error or Message | Typically Means | Where to Check |
|---|---|---|
| Compiler reports package not visible or module does not export package | The compiling module is not permitted to access the package | Check `requires`, `exports`, module path, and `--add-exports` |
| `IllegalAccessError` | Bytecode accesses a type or member disallowed at runtime | Compare compile-time and runtime module descriptors; check exports |
| `InaccessibleObjectException` | Reflection tries to enable deep access, but the package is not opened | Check `opens` or `--add-opens` |
| `IllegalAccessException` | Reflection fails access checks when invoking or reading/writing a member | Check modifiers, module, and configured access permissions |
| `trySetAccessible()` returns `false` | Deep access cannot be enabled in the current context | Check whether the package is open to the calling module |
| `NoSuchFieldException` or `NoSuchMethodException` | The searched member does not exist with the requested name/signature | Check implementation changes, JDK version, and reflection code |
| `ClassNotFoundException` or `NoClassDefFoundError` | Class cannot be found or cannot be loaded/linked | Check module resolution, classpath/module path, and dependencies before blaming encapsulation |

Not every error when using internal classes is a strong encapsulation error. If a field has been renamed or deleted, adding `--add-opens` cannot recreate that field. If a module is not resolved or a dependency is missing from the runtime image, fix the module path or dependency configuration.

### 4.1. Example of `InaccessibleObjectException`

A legacy library might attempt to access a private field in `java.lang.ClassLoader` or `java.lang.String`:

~~~java
Field value = String.class.getDeclaredField("value");
value.setAccessible(true);
~~~

On a JDK with strong encapsulation, the code may receive an error like:

~~~text
java.lang.reflect.InaccessibleObjectException:
Unable to make field private final byte[] java.lang.String.value accessible:
module java.base does not "opens java.lang" to unnamed module
~~~

This message indicates:

- The module containing the class is `java.base`.
- The package needing to be opened is `java.lang`.
- The calling code resides in the unnamed module (typically an application running on the classpath).
- The package is not open to the calling module.

This is a deep reflection error. `--add-exports` does not resolve this kind of access; look for an alternative API or a narrowly scoped `--add-opens` while maintaining the legacy library.

## 5. Using `--add-exports` When Accessing Public APIs in Unexported Packages

`--add-exports` adds a runtime export for a specific package from a source module to a target module. It is appropriate when code needs to reference **public types or public members** in a package that the source module does not export.

For example, a legacy application references a class in the internal `sun.nio.ch` package of `java.base`. For an application running on the classpath (unnamed module), you can try:

~~~shell
javac --add-exports java.base/sun.nio.ch=ALL-UNNAMED -d out src/com/example/Main.java

java --add-exports java.base/sun.nio.ch=ALL-UNNAMED -cp out com.example.Main
~~~

Syntax:

~~~text
--add-exports <module>/<package>=<target-module>
~~~

- `java.base`: the module owning the package.
- `sun.nio.ch`: the package to export.
- `ALL-UNNAMED`: all unnamed modules, typically covering code running from the classpath.

If the application is a named module, specify the target module name instead of opening to all unnamed modules:

~~~shell
java --add-exports java.base/sun.nio.ch=com.example.application -m com.example.application/com.example.Main
~~~

When compiling source code that directly references an unexported package, pass `--add-exports` to `javac` as well. When running, configure the corresponding export for the JVM too. Adding the flag at only one stage can let compilation succeed while runtime still throws `IllegalAccessError`.

`--add-exports` does not allow accessing private members via reflection. Nor does it convert an internal API into a stably supported API.

## 6. Using `--add-opens` for Deep Reflection

`--add-opens` opens a package at runtime for deep reflection. It fits frameworks or legacy libraries that use `setAccessible(true)`, `trySetAccessible()`, or certain `MethodHandles` operations requiring private access.

Example opening `java.lang` in `java.base` for an application on the classpath:

~~~shell
java --add-opens java.base/java.lang=ALL-UNNAMED -jar legacy-service.jar
~~~

For a modular application:

~~~shell
java --add-opens java.base/java.lang=com.example.framework -m com.example.application/com.example.Main
~~~

Syntax:

~~~text
--add-opens <module>/<package>=<target-module>
~~~

Unlike `--add-exports`, `--add-opens` is a runtime option permitting deep reflection; it does not allow source code to import and directly call private or package-private members.

Open permissions can be declared in the module descriptor of modules controlled by the application itself:

~~~java
module com.example.application {
    requires com.example.framework;

    opens com.example.model to com.example.framework;
}
~~~

This expresses intent at the module level. For JDK packages like `java.lang`, the application cannot modify `java.base`'s module descriptor; use targeted launcher options if genuinely necessary.

### 6.1. Choosing the Right Flag

| Goal | Appropriate Approach |
|---|---|
| Use public types in an unexported package | `--add-exports` |
| Framework needs to read private fields via reflection | `--add-opens` |
| Module needs to read another module | Check `requires` or `--add-reads` |
| Module is not resolved | Check `--module-path`, `--add-modules`, and runtime image configuration |
| Member was removed/renamed | Upgrade or replace the library; export/open flags do not restore members |

Do not blindly add both flags at once. First determine whether the blocked operation is public API access, deep reflection, readability, or module resolution.

## 7. Other Related Module Options

Beyond the two common flags, the Java launcher offers options to diagnose or adjust the module graph:

| Option | Purpose |
|---|---|
| `--add-reads A=B` | Adds a readability edge so module A reads module B |
| `--add-modules` | Requests resolving additional modules during startup |
| `--limit-modules` | Limits the set of observable modules |
| `--module-path` | Specifies where to locate named modules |
| `--patch-module` | Augments or replaces contents of a module in special cases |
| `--show-module-resolution` | Prints module resolution process details |

These flags are not interchangeable. For example, `--add-reads` only adds readability; it does not export packages. `--add-modules` brings a module into resolution without opening private packages. `--patch-module` is a special mechanism for testing or controlled compatibility, not a routine way to fix internal API access errors.

When combining multiple flags, place them before `-jar`, the main class name, or the module entry point so the Java launcher treats them as startup options.

## 8. Reflection and MethodHandles Still Obey Module Boundaries

Reflection and `MethodHandles` are official Java APIs, not mechanisms to bypass strong encapsulation.

Example:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandles.Lookup privateLookup =
    MethodHandles.privateLookupIn(Target.class, lookup);
~~~

`privateLookupIn` can produce a lookup with deeper access if module readability and package openness conditions are satisfied. If the package is not open to the calling module, the operation may fail with `IllegalAccessException`.

Similarly:

~~~java
if (field.trySetAccessible()) {
    Object value = field.get(target);
} else {
    // Handle the case where deep reflection is not permitted.
}
~~~

`trySetAccessible()` allows code to handle unopened cases without relying on exceptions for normal control flow. When using `setAccessible(true)`, inability to grant access can throw `InaccessibleObjectException`.

These APIs must still respect:

- Java modifiers and access rules.
- Readability between modules.
- Package exports or opens.
- Specific restrictions on certain platform members or classes.

If a library needs access to private members of another module, the module owning the package must explicitly open that package, or the application must grant targeted open permission at runtime. No standard reflection API automatically bypasses every boundary.

## 9. Finding Internal APIs with `jdeps`

Before upgrading the JDK or migrating an application from classpath to modules, check whether dependencies reference internal APIs.

For a JAR:

~~~shell
jdeps --jdk-internals --recursive service.jar
~~~

If analyzing against a target JDK release:

~~~shell
jdeps --multi-release 17 --jdk-internals --recursive service.jar
~~~

`jdeps --jdk-internals` detects static references it recognizes to JDK internal APIs. Its output can pinpoint which classes use internal packages and suggest replacement APIs.

Illustrative output example:

~~~text
service.jar -> java.base
   com.example.BufferHelper -> sun.nio.ch.DirectBuffer
      JDK internal API (java.base)
~~~

This is an illustrative output format; exact details depend on the artifact and JDK. If the tool suggests a replacement API, verify functionality, performance, and semantics of the new API before switching.

### 9.1. Limitations of `jdeps`

`jdeps` analyzes static dependencies in bytecode and module descriptors. It may not fully detect:

- Class or field names constructed from runtime strings.
- Reflection calling `Class.forName` with dynamically concatenated names.
- Bytecode generated by agents or proxies at runtime.
- Plugins loaded from locations known only at runtime.
- Native code calling back into the JVM or accessing OS libraries.

Therefore, reporting zero internal APIs does not guarantee that an application uses no internal reflection. Combine source search, test-run error logs, dependency checks, and testing on the target JDK.

## 10. Replacing Internal APIs with Supported APIs

The long-term solution is eliminating reliance on implementation details. Depending on the goal, Java SE APIs or public framework APIs can be used.

| Legacy Need | Common Replacement Direction |
|---|---|
| Base64 via internal classes | `java.util.Base64` |
| Reading class/method metadata | Official Reflection API or `Class`, `Method`, `RecordComponent` |
| Accessing variables and fields with memory semantics | `VarHandle` or `MethodHandles` depending on the use case |
| Instantiating objects via constructor | Constructors, factory methods, or dependency injection |
| Accessing direct byte buffers | `ByteBuffer` and supported buffer APIs |
| Logging via internal implementations | `System.Logger`, logging facades, or framework APIs |
| Dynamic class loading | Supported class loader APIs or `MethodHandles.Lookup#defineClass` within appropriate scope |

This table provides direction, not a one-to-one mapping. For instance, `VarHandle` does not replace every behavior of `Unsafe`; identify the exact atomic operation, memory ordering, layout, or allocation legacy code requires.

If a library depends on internal APIs, upgrade to a version supporting the target JDK. If no compatible version exists, consider replacing the library or isolating compatibility code in a small, tested adapter slated for removal.

## 11. Diagnostic Workflow When Upgrading the JDK

When an application or framework starts failing after switching JDKs, follow this sequence:

1. **Identify the actual JDK:** record the version, vendor, launch command, and runtime image.
2. **Read the full exception:** determine whether the error occurred during compilation, module resolution, linkage, or reflection.
3. **Identify module and package:** extract the source module name, blocked package, and calling module from the error message.
4. **Confirm the operation:** is code importing a public type, invoking bytecode, using deep reflection, or using `MethodHandles`?
5. **Inspect module descriptors:** examine `requires`, `exports`, `opens`, and application/framework module names.
6. **Scan dependencies:** run `jdeps --jdk-internals` and check relevant libraries.
7. **Pick the right remediation:** fix module descriptors, add narrow exports/opens during migration, or replace internal APIs.
8. **Retest on the target JDK:** run both compilation and runtime; verify no linkage or reflection errors remain.
9. **Remove compatibility flags:** once libraries are upgraded, remove `--add-exports` or `--add-opens` flags that are no longer needed.

A runtime error can surface late even when compilation succeeds. For example, the build pipeline may include `--add-exports` while the production container lacks the matching flag. Therefore, verify both `javac` and `java` commands in deployment environments.

## 12. Example: Analyzing and Fixing a Deep Reflection Error

Suppose a legacy framework attempts to read a private field in `java.lang`. On a newer JDK, the log reports:

~~~text
InaccessibleObjectException:
module java.base does not "opens java.lang" to unnamed module
~~~

Workflow:

**Step 1 — Identify the exact access type.** This is deep reflection, not an error importing a public type. Thus, `--add-exports` is not the right flag.

**Step 2 — Locate the library performing the access.** Inspect the stack trace to identify the framework, serializer, or ORM calling `setAccessible`.

**Step 3 — Prefer upgrading the library.** A newer release may already use supported APIs or avoid accessing internal fields.

**Step 4 — If migration time is needed, open the specific package to the specific module.** For example, a classpath application can temporarily use:

~~~shell
java --add-opens java.base/java.lang=ALL-UNNAMED -jar legacy-service.jar
~~~

If the framework is a named module, replace `ALL-UNNAMED` with the framework's module name:

~~~shell
java --add-opens java.base/java.lang=com.example.serializer -m com.example.application/com.example.Main
~~~

**Step 5 — Test and monitor.** Confirm the error disappears, serialization features work, and the flag applies only to the process that needs it.

**Step 6 — Remove the flag after migration.** Package-opening flags weaken encapsulation of platform modules. Keeping them long-term can mask libraries that still depend on implementation details.

If the next error is `NoSuchFieldException`, it indicates the expected field has changed or no longer exists. Opening the package cannot resolve structural changes; the implementation must be updated.

## 13. Key Takeaways

- Strong encapsulation enforces module and package boundaries; `public` does not automatically mean accessible to every module.
- `exports` permits other modules to use a package's public API; `opens` permits deep reflection at runtime.
- On JDK 17 and later, `--illegal-access` cannot be used to broadly open internal packages as in older migration phases.
- `IllegalAccessError` typically relates to bytecode access to unexported types/members; `InaccessibleObjectException` typically relates to deep reflection on unopened packages.
- `--add-exports` targets public types/members; `--add-opens` targets deep reflection. Place flags at the appropriate compile or runtime stage.
- `--add-reads` adds readability; it does not export or open packages.
- Reflection and `MethodHandles` still obey module boundaries.
- Use `jdeps --jdk-internals` to find static references to internal APIs; combine with source and runtime checks because dynamic reflection may go undetected.
- Prefer Java SE APIs, upgrade libraries, and remove compatibility flags after migration.

When encountering internal API access errors, read the module name, package, and exception type before adding JVM flags. Clearly identifying whether code needs public access, deep reflection, or readability leads to the right fix and preserves necessary module boundaries.
