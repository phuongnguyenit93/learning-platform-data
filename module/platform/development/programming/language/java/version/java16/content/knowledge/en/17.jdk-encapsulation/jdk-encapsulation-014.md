# Distinguishing Compile-Time vs Runtime Effects of Access Options

> **Chapter:** JDK Encapsulation  
> **Module:** `JAVA_VERSION_JAVA16` — exploring JDK encapsulation mechanisms that still apply in modern Java. This lesson distinguishes access permissions checked at compile time from access permissions enforced at runtime, focusing on `--add-exports`, `--add-opens`, and module descriptors.

## Learning objectives

After this lesson, you will be able to:

- Distinguish module access errors at compile time and runtime.
- Explain the effect of `requires`, `exports`, and `opens` in `module-info.java`.
- Use `--add-exports` at the compile step and run step.
- Understand why `--add-opens` only has effect at runtime.
- Distinguish `--add-exports`, `--add-opens`, and `--add-reads`.
- Understand the difference between named modules and unnamed modules.
- Diagnose cases where compilation succeeds yet runtime still throws access errors.
- Handle legacy dependencies without relying on the obsolete `--illegal-access`.

## 1. Compile-time and runtime check two different points

In modular applications, access permissions are verified across multiple stages.

**Compile-time** is the stage where the compiler checks source code. The compiler needs to know whether the current module can read a dependency, whether the package is exported, and whether accessed types/members are valid under Java rules.

**Runtime** is the stage where the JVM loads modules and executes the application. The JVM continues enforcing the module graph, package access permissions, and reflection rules. A program that compiles cleanly can still fail at runtime if the runtime module configuration does not match or code performs deep reflection into an unopened package.

For example, an application can be compiled with supplemental export permission to use an internal JDK package. If matching permission is missing at runtime, the JVM can block access and throw `IllegalAccessError`.

Conversely, reflection into private fields normally does not require the compiler to see those fields. Deep access permissions are checked only when reflection code executes; if the package is not open, the operation may fail with `InaccessibleObjectException` or fail to enable deep access.

| Stage | Primary Question | Common Relevant Configuration |
| --- | --- | --- |
| Compile-time | Can the compiler read the module and access this package/type? | `requires`, `exports`, `--add-reads`, `--add-exports` |
| Runtime, ordinary Java access | Does the JVM allow compiled bytecode to access this package/type? | Module graph, `exports`, `--add-reads`, `--add-exports` |
| Runtime, deep reflection | Is reflection code allowed deep access into the package? | `opens`, `--add-opens` |

## 2. Module descriptors take effect across the module lifecycle

Directives in `module-info.java` are declarations of module structure. The compiler uses them to check source code; the JVM uses the compiled descriptor when resolving and executing modules.

Example:

```java
module com.example.application {
    requires com.example.customer.api;
    exports com.example.application.api;
    opens com.example.application.model
            to com.example.persistence;
}
```

Meaning:

- `requires` declares dependency and readability.
- `exports` exposes packages so reading modules can use public APIs.
- `opens` allows deep reflection into packages at runtime.
- Qualified `opens` opens a package only to the specified module.

If a package belongs to a module you own, declaring it accurately in the descriptor is usually the long-term solution. Command-line flags are better suited to situations needing support for legacy dependencies or testing migration.

## 3. --add-exports takes effect at compile-time and runtime

`--add-exports` supplements permission to export a package from a source module to a target module. It enables ordinary Java access to types and members accessible under language rules in that package.

General syntax:

```text
--add-exports <module>/<package>=<target-module>
```

Multiple target modules can be specified, separated by commas. This flag can be used for both `javac` and the `java` launcher.

Hypothetical example of a named application module temporarily referencing package `sun.nio.ch` in `java.base`. This is a JDK internal API, used solely to illustrate migration mechanics; do not build production APIs depending on this package.

### 3.1. Granting permission at compile time

```bash
javac --module-path mods --add-exports java.base/sun.nio.ch=com.example.application -d mods/com.example.application src/com.example.application/module-info.java src/com.example.application/com/example/application/Main.java
```

The flag above tells the compiler that module `com.example.application` is allowed to access the specified package during this compilation.

Without compile-time permission, the compiler may report the package is not exported or not visible. This flag does not edit the module descriptor on disk and does not automatically persist permissions for subsequent compilations.

### 3.2. Granting matching permission at runtime

```bash
java --module-path mods --add-exports java.base/sun.nio.ch=com.example.application --module com.example.application/com.example.application.Main
```

If `--add-exports` was used at compile time yet forgotten at runtime, the program can compile cleanly and then fail when executing the code path accessing that package.

Manage flags across both build configuration and launcher/service configuration. Adding a flag only in an IDE does not guarantee the production environment receives the same permission.

## 4. --add-exports does not open private members for reflection

`--add-exports` permits ordinary Java access to the exported package. It is not equivalent to opening a package for deep reflection.

For instance, exporting a package does not automatically grant frameworks permission to do this on private fields:

```java
Field field = target.getClass().getDeclaredField("internalState");
field.setAccessible(true);
```

If the package is not open to the calling module, the deep reflection operation can still be denied.

To handle reflection, `opens` in the module descriptor or `--add-opens` at runtime is needed, depending on whether the module is within the application's control to edit.

## 5. --add-opens takes effect only at runtime

`--add-opens` opens a package of a source module to a target module for deep reflection. It is not an option for the compiler to allow importing an unexported package.

Syntax:

```text
--add-opens <module>/<package>=<target-module>
```

For example, a legacy library inside an application module needing deep reflection into package `java.lang`:

```bash
java --add-opens java.base/java.lang=com.example.application --module-path mods --module com.example.application/com.example.application.Main
```

This flag grants module `com.example.application` deep reflection permission into the `java.lang` package of `java.base` for that run.

`javac` does not use `--add-opens` to compile source code. Deep reflection is a runtime operation; the compiler does not need permission to access private members in order to compile reflection calls through public APIs like `Class` and `Field`.

If an application needs to open a package it owns, prefer declaring:

```java
module com.example.domain {
    opens com.example.domain.model to com.example.persistence;
}
```

This declaration ships with the module artifact and avoids repeating launcher flags across every runtime environment.

## 6. Comparing --add-exports and --add-opens

| Criterion | `--add-exports` | `--add-opens` |
| --- | --- | --- |
| Purpose | Permits ordinary Java access to a package | Permits deep reflection into a package |
| Compile-time | Can be used with `javac` | No; meaningful only at runtime |
| Runtime | Yes; matching permission must be granted when running | Yes; this is when the flag takes effect |
| Importing public types in package | Possible, if module reads source module | Grants no import permission at compile time |
| Reflection into private members | Does not automatically grant permission | Can permit |
| Scope | One specified package and target module | One specified package and target module |

Do not pick a flag solely based on an error name. Determine whether code needs to access public APIs or is performing deep reflection.

## 7. --add-reads only supplements readability

`--add-reads` adds a readability relationship between a source module and a target module:

```text
--add-reads <module>=<target-module>
```

This flag neither exports packages nor opens packages for reflection.

Example:

```bash
java --add-reads com.example.application=com.example.optional --module-path mods --module com.example.application/com.example.application.Main
```

When a long-term dependency relationship is needed, declare `requires` in the module descriptor. `--add-reads` fits transitional configurations, testing, or cases requiring readability supplemented at the launcher.

If a module reads another module yet the package is not exported, exports still need handling. If a package is exported yet deep reflection is blocked, opens still need handling. The three permissions do not replace each other.

## 8. Named modules and ALL-UNNAMED

Target modules in access flags must correctly identify the kind of code needing permission.

- **Named module:** a module with a name, typically determined from `module-info.class` or the artifact's module name.
- **Unnamed module:** code running on the classpath and not belonging to a named module.

For classpath programs, the launcher can use `ALL-UNNAMED` to grant permission to unnamed modules:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED -cp "app.jar;lib/*" com.example.Main
```

The example uses a semicolon for the classpath on Windows. On POSIX systems, the classpath separator is typically a colon.

`ALL-UNNAMED` applies to all unnamed modules in the runtime scope, so it can be broader than a specific target module. If the application uses named modules, prefer specifying the exact module name rather than granting permission to all classpath code.

## 9. Module descriptor configuration or command-line flags?

Choose based on ownership and usage goal:

| Scenario | Preferred Approach |
| --- | --- |
| Application module needs to expose public APIs | `exports` in `module-info.java` |
| Application module needs framework reflection into a package | Qualified `opens` in `module-info.java` |
| Module needs to read a dependency long-term | `requires` or `requires transitive` |
| Temporarily accessing a JDK internal package during migration | `--add-exports` at compile-time and runtime if ordinary Java access is needed |
| Legacy library needs deep reflection into a JDK package | `--add-opens` at runtime as a temporary measure |
| Missing readability due to transitional module configuration | `--add-reads` at compile-time/runtime per the tool used |
| Dependency no longer supports the current JDK | Upgrade or replace the dependency |

The module descriptor is the contract traveling with the module. Launcher flags are external configuration that can drift across dev, test, and production environments. If access permission is required for the application to run reliably, bring the solution into the proper module descriptor or replace the dependency causing internal access.

## 10. Why can compilation succeed yet runtime fail?

Suppose an application module is compiled with:

```bash
javac --module-path mods --add-exports java.base/sun.nio.ch=com.example.application -d mods/com.example.application src/com.example.application/module-info.java src/com.example.application/com/example/application/Main.java
```

Yet the launcher runs without the flag:

```bash
java --module-path mods --module com.example.application/com.example.application.Main
```

The compiler permitted the code to reference the package, but the runtime module graph lacks the supplemental export. When the accessing code path executes, the JVM can throw `IllegalAccessError`.

Therefore, every supplemental flag used for compilation must be re-evaluated at runtime. Do not rely solely on compilation results to conclude an application is compatible with strong encapsulation.

One way to reduce drift is keeping transitional flags in managed build and launcher configurations while adding integration tests that run with the exact production launch command.

## 11. Why does --add-opens not fix compile-time errors?

Suppose source code needs to import a public class in an unexported package. Adding `--add-opens` to the run command does not help the compiler see that package.

The package must be exported to the consumer module, either via the module descriptor or via `--add-exports` at the appropriate compile and runtime steps.

Conversely, if code only uses reflection through public APIs, the compiler can compile without knowing what private fields the target class has. Only when reflection executes does the JVM check whether the package is open to the caller.

| Symptom | Permission to Evaluate |
| --- | --- |
| Compiler cannot see dependency module | `requires` or `--add-reads` |
| Compiler cannot access package | `exports` or `--add-exports` |
| Runtime blocks ordinary Java access | Matching runtime readability/export |
| Reflection cannot access private member | `opens` or `--add-opens` |
| Module or class cannot be found | Module path/classpath and resolution config; not an opens error |

## 12. Strong encapsulation on modern JDKs

JDK 16 made strong encapsulation the default for most JDK internals per JEP 396. JEP 403 completed strong encapsulation of internals in Java 17.

From Java 17 onward, `--illegal-access` is obsolete and no longer restores the broad access mechanism of earlier transitional Java releases. Do not use `--illegal-access=permit` to fix errors on modern JDKs.

The `--add-exports` and `--add-opens` flags still have specific roles, yet they grant permission only to the specified package/module. They are not switches to turn off strong encapsulation globally.

For legacy dependencies:

1. Identify the exact package and module causing the error.
2. Check whether a newer library version supports the current JDK.
3. Look for public Java SE APIs to replace JDK internals.
4. If forced to bridge temporarily, grant minimal permission to the exact module and package.
5. Document the reason, environment, and flag removal plan.
6. Run integration tests with the exact production JDK and launcher command.

## 13. Reflection examples: application module and JDK module

### 13.1. Package belonging to an application module

Suppose the domain module has a model package needing deep access by the persistence framework.

Declaration in domain:

```java
module com.example.domain {
    exports com.example.domain.api;
    opens com.example.domain.model
            to com.example.persistence;
}
```

The persistence module needs to read domain:

```java
module com.example.persistence {
    requires com.example.domain;
}
```

This is declarative configuration. When modules are properly packaged on the module path, the JVM gets the opens information from the descriptor and no `--add-opens` is needed for this package.

### 13.2. Package belonging to a JDK module

The application cannot edit the descriptor of `java.base`. If a legacy dependency needs deep reflection into package `java.lang`, a narrow runtime flag can be used during transition:

```bash
java --add-opens java.base/java.lang=com.example.legacy.framework --module-path mods --module com.example.application/com.example.application.Main
```

If the framework runs in an unnamed module on the classpath, the target can be `ALL-UNNAMED`. Use the framework's exact module name whenever possible to avoid granting broad access.

This is only a temporary compatibility measure. If a framework requires deep access into JDK internals, verify JDK support and upgrade/replace the framework.

## 14. Managing flags across build, test, and production

A common source of environment bugs is configuring flags in only one place.

| Environment | What to Synchronize |
| --- | --- |
| IDE | Compiler arguments and VM options |
| Build compile | `javac` flags such as `--add-exports` if genuinely needed |
| Unit/integration tests | Forked test JVM needs matching runtime flags |
| Local run | Launcher arguments matching module configuration |
| CI | Same JDK and flags as build/release pipeline |
| Production | Service launcher/container command must carry required runtime flags |

Do not manually duplicate flags across many places if the build tool can manage a shared configuration. However, remember compiler options and JVM options are two separate groups: compile-time flags do not automatically become JVM options, and runtime flags do not help the compiler compile source code.

When a flag is no longer needed after upgrading dependencies, remove it from every configuration: build, IDE, tests, launch scripts, service managers, and container images.

## 15. Using jdeps and logs to find root causes

`jdeps` can help detect references to JDK internals:

```bash
jdeps --jdk-internals application.jar
```

Results serve as input to identify dependencies needing upgrades. Bytecode analysis tools do not fully detect dynamically constructed reflection paths, so inspect runtime stack traces and framework logs.

When encountering an error:

- Record the full exception and module/package named in the message.
- Determine whether the error occurs at compile time, at startup, or when a reflection branch executes.
- Identify the calling module and the module owning the package.
- Check descriptors and flags at the right stage.
- Create a reproducing test on the exact target JDK.
- Remove experimental flags once the dependency or descriptor has been fixed.

Do not resolve every module error by adding a broad list of `--add-opens`. Doing so defeats module boundaries and makes configuration hard to maintain.

## 16. Compile-time and runtime diagnostic table

| Symptom | Stage | Common Cause | Resolution |
| --- | --- | --- | --- |
| `module not found` | Compile or runtime resolution | Missing artifact on module path or wrong module name | Check module path and module name |
| `package ... is not visible` | Compile-time | Missing readability or unexported package | Check `requires`, `exports`, `--add-reads`, `--add-exports` |
| Compiler reports JDK internal package not exported | Compile-time | JDK package not exported to application module | Prefer public API; if transitional, evaluate `javac --add-exports` |
| `IllegalAccessError` | Runtime | Runtime lacks export/readability permission matching compile time | Synchronize module descriptors or runtime flags |
| `InaccessibleObjectException` | Runtime | Deep reflection into unopened package | `opens` or `--add-opens` to exact caller module |
| `trySetAccessible()` returns `false` | Runtime | Caller lacks package open or reflection permission is restricted | Check qualified opens and calling module |
| `ClassNotFoundException` | Runtime | Class/dependency missing from classpath/module path | Fix packaging and module resolution |
| `--illegal-access` changes nothing | Runtime JDK 17+ | Option is obsolete and no longer expands access | Upgrade dependency; use specific module solution if needed |

## 17. Workflow for selecting access options

When encountering an error, proceed in order:

1. Determine whether the error occurs at compile time or runtime.
2. Determine whether readability, public API access, or deep reflection is needed.
3. If it is an application module, prefer `requires`, `exports`, or `opens` in the descriptor.
4. If a legacy dependency needs JDK internal access, pick the right flag: `--add-exports` for ordinary Java access; `--add-opens` for deep reflection.
5. Place flags at the right stage: `javac` and `java` for `--add-exports`; runtime `java` only for `--add-opens`.
6. Use a specific target module; use `ALL-UNNAMED` only when permission for classpath code is truly needed.
7. Test using the exact JDK, build, and launcher of the deployment environment.
8. Create a task to remove flags after dependencies are upgraded.

## 18. Self-practice exercises

### Exercise 1: Which flag takes effect at both stages?

A module needs to access public types in an unexported JDK package. Which flag can be used at compile time and at runtime?

**Answer:** `--add-exports`. Permission must be granted on both the `javac` command and the `java` command if code is to compile and run with that permission. Prefer a replacement public API if available.

### Exercise 2: Which flag is strictly for runtime?

A framework uses reflection to read a private field in an unopened package. The compiler reports no errors, yet runtime throws `InaccessibleObjectException`. Which flag can assist transitionally?

**Answer:** `--add-opens` at runtime, with the exact source module/package and calling module. If the package belongs to an application module, prefer qualified `opens` in the descriptor.

### Exercise 3: Why doesn't --add-opens fix import errors?

The compiler reports a package is not visible, so the development team adds `--add-opens` to the run command, yet the compile error persists. Why?

**Answer:** `--add-opens` only opens a package for deep reflection at runtime. It does not export the package for ordinary Java access and does not grant import permission during compilation. `exports` or `--add-exports`, along with proper readability, is needed.

### Exercise 4: Compilation succeeds yet runtime throws IllegalAccessError

An application is compiled with `javac --add-exports ...` yet the launcher lacks the matching flag. What can happen?

**Answer:** The compiler allowed access, yet runtime lacks the supplemental export. When the package-accessing code path executes, the JVM may throw `IllegalAccessError`. Synchronize runtime permissions or move to an appropriate API/module descriptor.

### Exercise 5: Should ALL-UNNAMED be used?

A named-module framework needs reflection into a JDK package. Should `ALL-UNNAMED` be used?

**Answer:** No need if the framework module name is already known. Use the exact module name to limit permission. `ALL-UNNAMED` is meant for code on the classpath and has a broader scope.

## Key takeaways

Compile-time and runtime are two distinct verification stages. `--add-exports` can be used on both `javac` and `java`; if access is needed in both stages, both must be configured. `--add-opens` takes effect only at runtime to allow deep reflection, and does not help the compiler import packages. `requires`, `exports`, and `opens` in the module descriptor are declarative configurations shipped with the module; command-line flags are narrowly scoped bridges. On JDK 17 and later, do not rely on `--illegal-access`. Identify the right permission type, the right target module, and the right stage before changing configuration.

## References

- [Java Platform Module System — JEP 261](https://openjdk.org/jeps/261).
- [JEP 396 — Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396).
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403).
- [Java Compiler — javac options](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html).
- [Java Launcher — java options](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html).
- [Java API — Module](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html).
- [Java API — AccessibleObject](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html).
- [JDK Tools — jdeps](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html).
