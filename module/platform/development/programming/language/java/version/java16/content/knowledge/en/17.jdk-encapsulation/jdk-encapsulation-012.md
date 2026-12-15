# Configuring Narrowly Scoped --add-exports When Access to Encapsulated APIs Is Needed

> **Chapter:** JDK Encapsulation  
> **Scope:** Understand when `--add-exports` is needed, how to identify the source module, package, and target module, how to configure it at compile time and runtime, and the limits of export permissions. This is a narrowly scoped compatibility measure when a dependency cannot be eliminated immediately; internal APIs still do not become stable Java contracts.

## Learning objectives

After this lesson, you will be able to:

1. Explain which access permissions `--add-exports` changes in the module system.
2. Write the syntax `source.module/package=target.module` accurately.
3. Specify a concrete target module instead of opening to all unnamed modules whenever possible.
4. Configure export permissions at both compile time and runtime when needed.
5. Distinguish `--add-exports`, `--add-opens`, `exports`, and `opens`.
6. Recognize cases requiring `--add-reads` or other permissions.
7. Assess risk and set a deadline to remove the flag after upgrading dependencies.

## 1. Why are packages encapsulated?

Since Java 9, the JDK has been organized into modules. A module only exposes packages that it exports. Unexported packages cannot be used by other modules as direct APIs, even if classes inside carry the `public` modifier.

For example, a class may be declared public yet reside in a package not exported by its containing module. A class's `public` modifier does not automatically cross module boundaries.

Java 16 made strong encapsulation the default per JEP 396. Java 17 tightened this further per JEP 403; the `--illegal-access` option is no longer a way to reopen access on JDK 17 and later.

In some transitional scenarios, a legacy dependency may need to call public types in a package that a JDK module does not export. `--add-exports` allows adding a specifically targeted export at runtime or compile time.

This is a technical access permission. It does not turn an internal package into a Java SE API guaranteed compatible across JDK releases.

## 2. What permission does --add-exports grant?

General syntax:

```text
--add-exports source.module/package=target.module
```

Where:

- source.module: the module owning the package to export.
- package: full package name, dot-separated and without a leading `/`.
- target.module: the module permitted to access that package.
- ALL-UNNAMED: represents all unnamed modules, typically libraries and applications running on the classpath.

Example configuration for a library on the classpath needing access to package `sun.nio.ch` in `java.base`:

```bash
java --add-exports=java.base/sun.nio.ch=ALL-UNNAMED -jar app.jar
```

This is a syntax example for a compatibility scenario. `sun.nio.ch` is an internal implementation package; exporting it makes no commitment that classes or behaviors inside will remain unchanged in future JDKs.

### Granted permissions are limited

`--add-exports` allows the target module to access public types and members in the specified package according to Java access rules. It does not:

- Export all packages in the source module.
- Grant access to other packages.
- Make non-public classes or members public.
- Allow deep reflection into private fields or private methods.
- Turn an internal API into a stable Java SE API.
- Automatically replace readability requirements between modules.

Specifying an exact package and an exact target module is an essential part of narrowly scoped configuration.

## 3. Identifying the right source module and package

Do not guess the module solely from a class name. First identify the package and the module owning it.

You can use:

- Compile or runtime error messages to obtain module/package names.
- API documentation and module descriptors of the target JDK.
- `jdeps` to analyze static references in bytecode.
- `jar --describe-module` to view a JAR's module descriptor.
- Dependency documentation to see which package it needs to access.

For example, an error may state that package `sun.nio.ch` belongs to module `java.base` yet is not exported to the calling module. From there, determine the configuration form to evaluate:

```text
--add-exports java.base/sun.nio.ch=target.module
```

Do not open all of `java.base` just because one package is blocked. The `java.base` module contains many different APIs and packages; exporting one specific package restricts scope much better.

### Checking a JAR's module

For a JAR with a module descriptor:

```bash
jar --describe-module --file library.jar
```

If a JAR lacks an explicit module descriptor, it may be treated as an automatic module on the module path or an unnamed module on the classpath, depending on how the application is launched.

Do not confuse Maven/Gradle artifact names with Java module names. A module name can differ from the artifact name.

## 4. Choosing a specific target module

### Named module

If the application runs on the module path and the target module is named `com.example.app`, you can configure:

```bash
java --add-exports=java.base/sun.nio.ch=com.example.app -m com.example.app/com.example.Main
```

Permission is granted only to module `com.example.app`. Other modules in the process do not automatically receive that permission.

If the target module has a different name from the package or JAR filename, use the exact module name recognized by the runtime.

### Unnamed module

If the application or dependency runs on the classpath, the target module is an unnamed module. In that case use:

```bash
java --add-exports=java.base/sun.nio.ch=ALL-UNNAMED -cp "app.jar:lib/*" com.example.Main
```

`ALL-UNNAMED` applies to all unnamed modules in the process, not just one JAR. If the dependency can be moved to a named module and a concrete target module specified, scope becomes much easier to control.

### Do not use ALL-UNNAMED out of habit

Use `ALL-UNNAMED` only when the dependency actually runs in an unnamed module and there is no narrower target module to specify. This flag opens permission to all code on the classpath in the process, including unrelated libraries.

## 5. Configuring at the compile step

If source code directly references public types in an unexported package, the compiler also needs to know about the export permission.

Illustrative example:

```bash
javac --add-exports=java.base/sun.nio.ch=ALL-UNNAMED -d out src/com/example/Main.java
```

When compiling with a named module, replace `ALL-UNNAMED` with the appropriate target module name:

```bash
javac --add-exports=java.base/sun.nio.ch=com.example.app --module-path mods -d out src/module-info.java src/com/example/Main.java
```

Actual syntax and source sets depend on project structure. If the compiler reports that the target module does not read the source module, check readability relationships and declare `requires` appropriately; `--add-exports` only resolves package export permission and should not be treated as a replacement for the entire module graph.

### Runtime must also have permission

Configuration at compile time does not automatically guarantee the runtime has the same permission. If bytecode still accesses that package while running, pass the corresponding option to the `java` command:

```bash
java --add-exports=java.base/sun.nio.ch=ALL-UNNAMED -cp "out:lib/*" com.example.Main
```

In CI, configure both the compile job and the test/runtime job. If configured only for the compiler, the program may compile cleanly yet fail when executed.

## 6. Distinguishing exports from opens

Two mechanisms address two distinct types of access.

| Mechanism | Purpose | When to Use |
| --- | --- | --- |
| exports in module-info.java | Expose package for other modules to call public APIs | Module owned by the application |
| --add-exports | Supplement access to public types/members of a package for a target module | Compatibility needed with an unexported package |
| opens in module-info.java | Allow deep reflection into an application module package | Framework needs reflection into application DTOs/entities |
| --add-opens | Open a package at runtime for deep reflection | Framework needs access to non-public members |

For example: code directly calling a public class in an unexported package is a case to evaluate `--add-exports`. A framework using reflection to call `setAccessible` on private fields is a case to evaluate `--add-opens`.

`--add-exports` is not a fix for `InaccessibleObjectException` when the cause is deep reflection. Conversely, `--add-opens` does not allow source code to directly import and call a public type in an unexported package at compile time.

## 7. Do not confuse export permission with readability

In the module system, there are two separate questions:

1. Does the target module read the source module?
2. Does the source module export the package to the target module?

`--add-exports` solves the second question. For named modules, readability relationships are normally declared via `requires` in `module-info.java`.

Example:

```java
module com.example.app {
    requires java.sql;
}
```

If temporary readability must be supplemented for a specific module during migration, the `--add-reads` option exists. Use it only when error messages and the module graph prove that is the issue; do not add this flag mechanically alongside `--add-exports`.

Before configuring, classify the error accurately: unexported package, unreadable module, or deep reflection required. Each cause has its own resolution mechanism.

## 8. Configuring in scripts and deployment environments

Place flags where the application is launched so they can be reviewed alongside deployment configuration.

Linux script example:

```bash
#!/usr/bin/env bash
exec java --add-exports=java.base/sun.nio.ch=com.example.app -m com.example.app/com.example.Main
```

With containers or service managers, place flags in the command/entrypoint configuration of the exact service. Avoid setting global flags for every Java process on the machine because other applications do not necessarily need that permission.

Do not rely on `JAVA_TOOL_OPTIONS` to grant broad permissions to all processes when only one application needs them. That environment variable can affect build tools, agents, or other Java processes in the same environment.

## 9. Verifying configuration takes effect with the right scope

After adding the flag, test three scenarios:

1. The dependency or module needing access works properly.
2. Unspecified modules do not gain unintended extra permissions.
3. The application still works when the flag is removed after upgrading the dependency or changing code.

Keep full logs of the launch command. For named modules, verify the actual target module name. For the classpath, remember that `ALL-UNNAMED` is broader than a single library.

Do not merely check that the error vanished. Confirm permission was granted to the right package and the right target module.

## 10. Risks of using internal APIs

`--add-exports` changes access permissions, not the API's compatibility commitments.

An internal package may:

- Rename classes or methods.
- Change signatures and data types.
- Change semantics or invariants.
- Move to a different package.
- Be removed or no longer provided in newer runtimes.

Therefore, an export flag should be tracked as technical debt. Each flag needs an owning dependency, reason, responsible owner, expected replacement version, and review/removal deadline.

If a new application needs a similar capability, look for a Java SE API or vendor-supported published API before choosing an internal package.

## 11. Controlled handling workflow

1. **Reproduce the error:** preserve the stack trace and actual launch command.
2. **Identify the package:** extract source module and package names from the error or bytecode analysis.
3. **Identify the caller:** locate the target module and dependency owning the call.
4. **Classify permission:** direct access to public types, deep reflection, or readability.
5. **Prioritize fixing the dependency:** check for a version supporting the target JDK.
6. **If a bridge is needed:** add one `--add-exports` for the exact package and target module.
7. **Configure both compile/runtime:** when code directly references that package.
8. **Test:** run tests on the exact JDK/vendor and production packaging style.
9. **Plan removal:** upgrade or replace the dependency, remove the flag, and re-run tests.
10. **Maintain control in CI:** audit JVM flags and internal references after every JDK upgrade.

### Decision flowchart

```mermaid
flowchart TD
    A["Encountered package access error"] --> B{"Need to call public type directly?"}
    B -->|Yes| C{"Is package already exported?"}
    C -->|Yes| D["Check module readability"]
    C -->|No| E["Prioritize upgrading/replacing dependency"]
    E --> F{"Cannot remove immediately?"}
    F -->|Yes| G["Configure narrow --add-exports"]
    F -->|No| H["Use public API"]
    B -->|No| I{"Need deep reflection?"}
    I -->|Yes| J["Evaluate --add-opens or opens"]
    I -->|No| K["Check other causes"]
    G --> L["Test compile and runtime"]
    D --> L
    H --> L
    J --> L
    K --> L
    L --> M["Record owner and temporary permission deadline"]
```

## 12. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Compiler still reports package not exported | Flag added only at runtime | Add permission at the javac step if source directly needs it |
| Compilation succeeds yet runtime fails | Runtime did not receive matching flag | Add flag to launch command of the exact service |
| `--add-exports` does not fix `InaccessibleObjectException` | Framework needs deep reflection | Consider updating framework or opening appropriate package with `--add-opens` |
| `IllegalAccessError` still occurs | Exported wrong source module, package, or target | Read error message and verify module graph |
| Used `ALL-UNNAMED` yet code runs on module path | Target module is a named module | Use exact target module name |
| Used JAR name as target module | Artifact name differs from module name | Check module name with `jar --describe-module` |
| Flag works on this JDK yet fails after upgrade | Internal API changed or removed | Replace dependency/API; do not increase opened packages |
| Added `--add-exports` yet reflection still fails | Export does not grant deep reflection | Distinguish public access and reflective access |

## 13. Pre-release checklist

| Item | Verification Question |
| --- | --- |
| Source | Have exact source module and package been identified? |
| Target | Has a concrete target module name been used whenever possible? |
| Classpath | If using `ALL-UNNAMED`, is applying to all unnamed modules truly required? |
| Permission type | Have public access, deep reflection, and readability been distinguished? |
| Compile | Does the compiler need to receive `--add-exports`? |
| Runtime | Does the production launch command carry the matching flag when needed? |
| Dependency | Has a library version compatible with the target JDK been checked? |
| API | Have replacement public APIs been evaluated? |
| Scope | Was only the needed package exported rather than opening the whole module? |
| Tracking | Are owner, reason, and flag removal deadline recorded? |
| Testing | Have tests run on the exact JDK/vendor and packaging style? |
| Cleanup | Is there a plan proving the app runs after removing the flag? |

## 14. Practice exercises

### Exercise 1 — Reading syntax

For `--add-exports=java.base/sun.nio.ch=com.example.app`, identify the source module, package, and target module. Explain why the name `sun.nio.ch` does not prove it is a Java SE API.

### Exercise 2 — Named module and unnamed module

Write two launch commands: an application on the module path with target `com.example.app`, and an application on the classpath using `ALL-UNNAMED`. Compare the scope of permissions granted.

### Exercise 3 — Compile and runtime

Create a small test referencing a public type in an unexported package. Grant permission at compile time, then run without the runtime flag and with the runtime flag. Record the difference.

### Exercise 4 — Distinguishing exports and opens

Create a scenario where code calls a public member and a scenario where a framework accesses a private field. Choose `--add-exports` or `--add-opens`, explaining why the two permissions do not replace each other.

### Exercise 5 — Finding the target module

Use `jar --describe-module` to determine a library's module name. Compare the module name with the artifact name and configure the right target.

### Exercise 6 — Removing the flag

Pick a dependency currently needing `--add-exports`. Find an upgrade or replacement API, run tests with the flag removed, and record evidence that the configuration can be eliminated.

## Official documentation

- [JEP 396 — Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396) — default strong encapsulation in Java 16.
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403) — encapsulation rules in Java 17 and later.
- [Java SE 25 — java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — `--add-exports`, `--add-opens`, and module options syntax.
- [Java SE 25 — javac](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — options for exporting packages at compile time.
- [Java SE 25 — Module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html) — exports, opens, and module state.
- [Java SE 25 — jdeps](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html) — dependency analysis and JDK internals references.

**Guiding principle:** Only use `--add-exports` when the exact package and target module are identified, public type access in an unexported package is needed, and the dependency cannot be removed immediately. Grant narrow permission at the right compile/runtime stages, record a removal deadline, and replace internal APIs with supported public APIs as soon as possible.
