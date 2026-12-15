# Comparing Java 16 Rules with Strong Encapsulation on Modern JDKs

> **Chapter:** JDK Encapsulation  
> **Scope:** Understand the tightening of access to JDK internal components starting in Java 16, the decisive change in Java 17, and how to handle them on modern JDKs. The lesson focuses on module boundaries, differences between exports and opens, the two options --add-exports/--add-opens, tools for finding internal dependencies, and a safe migration path.

## Learning objectives

After this lesson, you will be able to:

1. Compare internal access rules of JDK 9–15, JDK 16, and JDK 17 and later.
2. Explain the roles of JEP 396 and JEP 403.
3. Distinguish public API access, internal access, and deep reflection.
4. Choose correctly between exports, opens, --add-exports, and --add-opens.
5. Recognize InaccessibleObjectException and IllegalAccessError errors.
6. Use jdeps --jdk-internals to detect static dependencies on internal APIs.
7. Plan the removal of compatibility flags and libraries that depend on JDK internals.

## 1. What problem does strong encapsulation solve?

The JDK has public APIs described in the Java SE API Specification and classes, methods, and fields that exist solely for internal JDK implementation. Internal components can change or be removed when the JDK is upgraded.

In older Java releases, some applications and libraries still accessed internal components via direct imports or reflection. This approach created several issues:

- Applications depended on implementation details with no compatibility guarantee.
- The JDK struggled to modify internal structures without breaking external libraries.
- Deep reflection could bypass module encapsulation boundaries.
- Libraries could work on one JDK release yet fail upon upgrade.
- Internal components were not designed as stable APIs for applications.

Strong encapsulation restricts access to a module's packages. Applications can only access APIs that a module exposes or opens according to module rules.

The goal is to keep a clear boundary between supported APIs and implementation details. This is a core part of the module system introduced in Java 9.

## 2. Evolution from JDK 9 to modern JDKs

The rules changed across several releases. When upgrading applications, clearly distinguish the Java 16 and Java 17 milestones.

| Version | Core Rule | Migration Implication |
| --- | --- | --- |
| JDK 9–15 | Strong encapsulation was relaxed by default for certain packages existing since JDK 8; illegal reflective access warnings were emitted | Legacy applications could still run, but warnings needed to be addressed |
| JDK 16 | JEP 396 made strong encapsulation the default; --illegal-access defaulted to deny | Could temporarily use --illegal-access=permit to support some legacy applications during transition |
| JDK 17 and later | JEP 403 enforced strong encapsulation strictly; --illegal-access no longer controls relaxation | The permit/warn/debug/deny flags are ignored with a warning; libraries must be fixed or specific packages opened deliberately |

### JDK 16: JEP 396

JEP 396 (Strongly Encapsulate JDK Internals by Default) changed the default value of the --illegal-access option from permit to deny.

On JDK 16, the option:

```bash
java --illegal-access=permit -jar legacy-app.jar
```

could temporarily restore relaxed access for code in unnamed modules to JDK packages that already existed in JDK 8. This mechanism allowed both compiled static access and deep reflection into opened packages. It was a compatibility bridge, not a long-term contract.

The --illegal-access option was deprecated in JDK 16, and JDK 16 documentation stated that it would be removed in a future release.

### JDK 17 and later: JEP 403

JEP 403 (Strongly Encapsulate JDK Internals) completed the transition. JDK internal components are strongly encapsulated; exceptions for certain critical internal APIs such as sun.misc.Unsafe do not turn them into stable Java SE APIs.

On JDK 17 and later, the following example does not reopen access:

```bash
java --illegal-access=permit -jar legacy-app.jar
```

The launcher emits a warning that the option is obsolete and has no effect. Do not use this flag as a fix on modern JDKs.

### Upgrade decision table

| Scenario | Recommended Action |
| --- | --- |
| Legacy application running on JDK 16 needing transition time | May evaluate --illegal-access=permit as a time-boxed temporary measure |
| Application running on JDK 17+ | Do not rely on --illegal-access; update libraries or grant specific permissions if truly necessary |
| Code directly accessing public types in an internal package | Evaluate --add-exports as a transitional solution |
| Framework needing reflection into non-public members of a JDK package | Evaluate --add-opens at minimal package scope |
| New application | Use only supported public APIs; avoid depending on internal packages |

## 3. Understanding module boundaries: exports and opens

In the module system, packages belong to a module. A module can expose a package to other modules using exports or permit deep reflection using opens.

The two directives serve different purposes:

| Directive in module-info.java | Effect |
| --- | --- |
| exports p; | Allows other modules to access exposed public types and members in package p, given proper readability |
| exports p to m; | Exposes package p only to module m |
| opens p; | Allows deep reflection into types/members in package p at runtime |
| opens p to m; | Opens package p for reflection only to module m |
| open module m { ... } | Opens all packages of the module for deep reflection; broad scope requiring careful consideration |

### exports does not equal opens

An exported package allows code in another module to use that package's public API according to Java access rules. It does not automatically allow frameworks to use reflection to access private fields or non-public constructors.

An opened package allows deep reflection at runtime. It does not make types in the package a public API for other code to import and call directly at compile time.

### Application module example

Suppose an application module named com.example.model:

```java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.dto to framework.module;
}
```

- Other modules can call public types in com.example.model.api.
- The framework named framework.module can use deep reflection in com.example.model.dto.
- Other packages remain encapsulated by default.

This is how you open only the necessary parts of a module owned by the application. Directives in the application's module-info cannot directly alter the descriptor of a JDK module like java.base.

## 4. Distinguishing --add-exports and --add-opens

These two command-line options allow adjusting access permissions when compatibility is needed. They have similar syntax but solve different scenarios.

| Option | Purpose | Used at compile time? | Used at runtime? |
| --- | --- | --- | --- |
| --add-exports | Exposes public types/members of a package to target modules | Yes | Yes |
| --add-opens | Opens a package for deep reflection into non-public members | No | Yes |

### --add-exports

Syntax:

```text
--add-exports source.module/package=target.module
```

Multiple target modules can be comma-separated. Use ALL-UNNAMED to refer to all unnamed modules, typically code on the classpath.

Example granting access to public types in an internal package:

```bash
javac --add-exports java.base/sun.nio.ch=ALL-UNNAMED -cp "lib/*" App.java
java --add-exports java.base/sun.nio.ch=ALL-UNNAMED -cp ".;lib/*" App
```

This example only illustrates syntax for a migration period. The sun.nio.ch package is an internal JDK implementation detail; exporting it does not turn it into an API guaranteed stable by Java SE.

If the application is a named module, replace ALL-UNNAMED with the target module name, such as com.example.app. The option must be applied at the compile and runtime steps accordingly whenever both steps require access.

### --add-opens

Syntax:

```text
--add-opens source.module/package=target.module
```

Example for an application running on the classpath that needs a framework to reflect into the java.lang package:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar legacy-app.jar
```

For applications structured as named modules, specify the exact target module instead of ALL-UNNAMED:

```bash
java --add-opens java.base/java.lang=com.example.app -m com.example.app/com.example.Main
```

--add-opens is a runtime option. It does not allow javac to compile code that directly calls an internal type.

### Quick way to remember

- Need code to call public types in an unexported package? Consider --add-exports.
- Need reflection into private/protected/package-private members of an unopened package? Consider --add-opens.
- Need both direct access and deep reflection? Evaluate each permission separately; one flag does not replace the other.

## 5. Recognizing errors when strong encapsulation blocks access

Errors vary depending on how the application accesses a package.

| Access Method | Common Symptom | Meaning |
| --- | --- | --- |
| Code directly calls internal type whose package is not exported | Compile error or IllegalAccessError at runtime | Module does not expose the package to the calling module |
| Deep reflection into private member of an unopened package | InaccessibleObjectException or trySetAccessible() returns false | Module does not open the package to the calling module |
| Using reflection when member does not exist | NoSuchFieldException or NoSuchMethodException | Implementation detail changed or member name is wrong |
| Accessing package/type absent in the running JDK | ClassNotFoundException or NoClassDefFoundError | Internal dependency does not exist on the current runtime |

### Deep reflection example

The following example is only for illustrating access boundaries. String's value field is an implementation detail, not an API applications should depend on:

```java
import java.lang.reflect.Field;

public class ReflectionCheck {
    public static void main(String[] args) throws Exception {
        Field value = String.class.getDeclaredField("value");

        boolean opened = value.trySetAccessible();
        System.out.println("Deep reflection allowed: " + opened);
    }
}
```

On modern JDKs, when running on the classpath without permission to open java.lang, trySetAccessible() typically returns false. If setAccessible(true) is used instead, the operation may throw InaccessibleObjectException.

Running with permission to open the package:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED ReflectionCheck
```

In that case, deep reflection can be permitted for unnamed modules. Do not turn this example into a technique for reading or modifying String's internal contents in applications.

### MethodHandles.privateLookupIn

Some frameworks use MethodHandles instead of traditional reflection. This mechanism also respects module boundaries. privateLookupIn requires the caller to have appropriate privileges and the target package to be open to the calling module; it is not a backdoor to bypass strong encapsulation.

## 6. Do not confuse JDK internals with public APIs

Not every class inside the java.base module is an internal API. The java.base module contains most of Java's core APIs, including both public APIs like java.lang.String and internal implementation details.

Similarly, you cannot identify a stable API merely from a package prefix like sun or com.sun. You must check Java SE API documentation and module descriptors.

Some principles:

- Prefer types supported by official Java SE documentation.
- Do not treat internal packages as compatibility contracts across JDKs.
- --add-exports only grants access; it creates no API guarantees.
- --add-opens only allows deep reflection; it does not turn private members into supported APIs.
- Historical exceptions like sun.misc.Unsafe are not recommendations to start depending on those APIs.

If a library needs low-level memory manipulation or data access, evaluate standard APIs suited to the target JDK version, such as ByteBuffer, VarHandle, or the Foreign Function & Memory API finalized in modern JDKs.

## 7. Using jdeps to find static dependencies on JDK internals

The JDK provides the jdeps tool to analyze dependencies between classes, packages, and modules. The --jdk-internals option helps find static references to internal JDK APIs and offers replacement suggestions when available.

Example:

```bash
jdeps --jdk-internals app.jar
```

If the application has dependencies on the classpath, supply the classpath for the tool to analyze as well:

```bash
jdeps --jdk-internals --recursive --class-path "lib/*" app.jar
```

For multi-release JARs, you can specify the bytecode version to analyze:

```bash
jdeps --multi-release 17 --jdk-internals --recursive app.jar
```

Choose the version matching the runtime where the product is deployed. jdeps is a static analysis tool; results must be reviewed alongside the dependency graph and how the application actually runs.

### What can and cannot jdeps detect?

| Case | Detection Capability |
| --- | --- |
| Bytecode with direct references to internal types | Can detect |
| References inside dependency JARs included in analysis | Can detect if the dependency is provided to jdeps |
| Internal class names appearing only in reflection strings | Not guaranteed to detect |
| Classes loaded dynamically using names from configuration | Not guaranteed to detect |
| Bytecode generated at runtime | Cannot rely on static jdeps for full coverage |
| Native code calling into the JVM or accessing internal structures | Requires separate tools and tests to evaluate |

Therefore, jdeps is a useful screening step rather than proof that an application has no internal accesses left.

### Checking transitive dependencies too

Do not scan only application source code. Frameworks, ORMs, serialization libraries, mocking tools, bytecode instrumentation, and agents can perform internal accesses on behalf of the application.

The workflow should:

1. Scan the main artifact.
2. Scan runtime dependency JARs.
3. Review the report to identify libraries and versions creating references.
4. Check library release notes to find versions that eliminated internal access.
5. Run integration tests on the target JDK to detect dynamic reflection paths.

## 8. Migration roadmap from JDK 16 to JDK 17+

When upgrading an application from Java 16 to modern JDKs, treat strong encapsulation as a compatibility change that must be addressed at both the application and dependency levels.

### Step 1: Identify the actual runtime

Record the JDK version, vendor, launch method, module path/classpath, and all JVM flags. Check configurations in scripts, containers, service managers, and deployment environments as well.

Find and remove these flags:

```text
--illegal-access=permit
--illegal-access=warn
--illegal-access=debug
--illegal-access=deny
```

On JDK 17+, these flags are no longer access-fixing mechanisms. If they still appear, update the configuration rather than letting warnings be ignored.

### Step 2: Scan for internal APIs

Run jdeps --jdk-internals on the artifact and dependencies. Save the report as a baseline for migration.

For reflection, look for usages of:

- getDeclaredField(), getDeclaredMethod(), getDeclaredConstructor().
- setAccessible(true) or trySetAccessible().
- Class.forName() with internal class names.
- MethodHandles.privateLookupIn().
- Frameworks that automatically scan or serialize private fields.

Not every reflection call is wrong. The problem is accessing a package/module where the application lacks permission under module rules.

### Step 3: Update libraries first

If a framework or dependency has released a version compatible with the new JDK, upgrade the library before adding opening flags. Modern libraries have usually already replaced internal accesses with standard APIs or appropriate module mechanisms.

If a dependency is not yet compatible:

- Identify the exact source module and blocked package.
- Identify the target module needing permission.
- Determine whether it is direct access or deep reflection.
- Contact the maintainer or replace the dependency if no fix exists.
- Use narrow opening flags only as a time-boxed bridge if there is a clear operational reason.

### Step 4: Replace internal APIs with standard APIs

Prefer Java SE APIs with public contracts. For example:

| Legacy Need | Replacement Direction to Evaluate |
| --- | --- |
| Base64 encoding with internal class | java.util.Base64 |
| Bit/atomic operations on fields | java.lang.invoke.VarHandle or appropriate Atomic* APIs |
| Reading/writing binary data | ByteBuffer and standard I/O APIs |
| Native memory access | Foreign Function & Memory API in modern JDKs, per platform requirements |
| Reflection into private JDK fields | Public APIs, extension points, or library-supported SPIs |

Do not replace one internal API with another internal API just because the new one happens to still exist in a particular JDK release.

### Step 5: Open specific packages only when immediate removal is impossible

If a legacy dependency truly needs deep reflection and cannot be updated immediately, use --add-opens for the exact package and target module. Document:

- Which dependency needs the permission.
- Which package is opened.
- Why the library cannot be updated yet.
- Who is responsible for upgrading.
- Conditions and deadline for removing the flag.

Do not use ALL-UNNAMED if the application can specify a concrete target module. Do not open the entire java.base module.

### Step 6: Test without opening flags

Run unit tests, integration tests, serialization/ORM tests, startup tests, and packaging tests on the target JDK after removing transitional flags. If the application can only run when broad packages are opened, migration is not complete.

## 9. Opening application module packages to frameworks

Strong encapsulation does not apply only to JDK modules. Modular applications may also need to allow frameworks to access DTOs or entities via reflection.

Suppose an application module:

```java
module com.example.orders {
    exports com.example.orders.api;
    opens com.example.orders.model to framework.module;
}
```

The API package is exported for other code to call public members. The model package is selectively opened for the framework to perform deep reflection when needed.

If the framework runs on the classpath and belongs to the unnamed module, an appropriate runtime opening mechanism may be needed. However, check the framework documentation first: many frameworks support the module path with specific module names.

### Avoid unnecessary open modules

Declaring:

```java
open module com.example.orders {
    // All packages are opened for deep reflection.
}
```

has a broader scope than a named-package opens directive. It opens packages for deep reflection without automatically exporting them for other modules to call public APIs directly. Use it only when the entire module truly needs deep reflection capabilities and that scope has been evaluated. For ordinary applications, opening the exact package and exact target module is easier to control.

## 10. Scope and risks of opening flags

The --add-exports and --add-opens flags are compatibility tools, not long-term module design patterns.

| Configuration | Scope | Risk |
| --- | --- | --- |
| --add-opens java.base/java.lang=ALL-UNNAMED | All code in unnamed modules can deep-reflect package java.lang | Very broad, affects the entire classpath |
| --add-opens java.base/java.lang=com.example.app | Only module com.example.app is granted access to the package | Narrower, but still depends on internal details |
| opens com.example.model to framework.module | Opens an application package to one framework module | Controlled if the package contains only data needing reflection |
| open module com.example.app | Opens every package of the application module | Broad scope, weakens encapsulation |

A flag opening a JDK package does not guarantee the application will remain compatible in the next JDK. Internal field names, methods, or structures can still change.

### Principles for managing transitional flags

- Only add a flag after reproducing an error and identifying the exact package.
- Use a specific target module whenever possible.
- Place flags in the launch configuration of the application needing permission, avoiding machine-wide configuration.
- Document the reason, dependency, and responsible owner.
- Have tests proving the application still runs after removing the flag.
- Delete the flag as soon as the dependency is updated.

## 11. Testing and observability in CI

A migration pipeline should verify both static access and runtime behavior:

```mermaid
flowchart TD
    A["Build artifact and dependency graph"] --> B["Run jdeps --jdk-internals"]
    B --> C["Review internal references"]
    C --> D["Upgrade or replace dependencies"]
    D --> E["Run on JDK 17+ without --illegal-access"]
    E --> F{"Any module access errors?"}
    F -->|Yes| G["Classify direct access vs deep reflection"]
    G --> H["Fix code/dependencies; open narrow package only if temporarily needed"]
    H --> E
    F -->|No| I["Run integration and packaging tests"]
    I --> J["Verify all transitional flags can be removed"]
    J --> K["Add to supported JDK matrix"]
```

### Tests to include

- Application starts up without requiring --illegal-access.
- Reflection-based frameworks work on the target module path/classpath.
- Serialization/deserialization, ORM, dependency injection, and proxies work properly.
- No unexpected InaccessibleObjectException or IllegalAccessError occurs.
- Artifacts run in a production-like packaged environment.
- No redundant --add-opens/--add-exports flags remain.

Keep JVM warning logs in CI. Do not filter out module access warnings because they often indicate un-updated dependencies.

## 12. Common migration errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| --illegal-access=permit does not fix error on JDK 17+ | Option is obsolete and ignored | Remove flag; update dependency or grant temporary specific permission |
| InaccessibleObjectException | Deep reflection into package not open to caller module | Use public API, update framework, or open exact package |
| trySetAccessible() returns false | Module does not allow deep reflection | Check source/target module and opens |
| IllegalAccessError | Code directly uses type in non-exported package | Remove internal dependency or evaluate --add-exports |
| javac cannot access internal type | Package not exported to compiling module | If replacement is not yet possible, supply --add-exports at compile and runtime |
| Framework works on classpath but fails on module path | Target module or opens not configured | Identify module name and open required package |
| Opened java.base yet still fails on another package | Only one specific package was opened | Identify exact module/package in error message |
| Adding ALL-UNNAMED still fails for named module app | Target module is not the unnamed module | Use the actual module name |
| App runs on current JDK but breaks after upgrade | Depended on internal member name/type that changed | Replace internal API with standard API and test target JDK |

## 13. Pre-release checklist

| Item | Verification Question |
| --- | --- |
| JDK baseline | Have production JDK and target JDK been identified? |
| JEP 396/403 | Are differences between JDK 16 and JDK 17+ understood? |
| Legacy flag | Has --illegal-access been removed from modern JDK configs? |
| Static scan | Has jdeps --jdk-internals been run for app and dependencies? |
| Reflection | Have dynamic reflection paths and frameworks been audited? |
| Dependency | Have libraries with compatible fixes been updated? |
| Exports | Is public API access distinguished from deep reflection? |
| Opens | Are exact packages opened to exact target modules? |
| Classpath | Is ALL-UNNAMED avoided when a specific target module can be used? |
| Module descriptor | Are only genuinely needed application packages exported/opened? |
| Runtime test | Have integration tests run on JDK 17+ without --illegal-access? |
| Cleanup | Do all transitional flags have an owner and removal deadline? |

## 14. Practice exercises

### Exercise 1 — Compare JDK 16 and JDK 17

Run a reflection program attempting to access a private member of a class in java.base. Observe JDK 16 with no flags, JDK 16 with --illegal-access=permit, and JDK 17+ with the same flag. Note the differences.

### Exercise 2 — Distinguish exports and opens

Create two small modules. Export a package with a public class and try calling it from the other module. Then add a private field and try deep reflection. Replace exports with opens and explain the compile/runtime results.

### Exercise 3 — Test --add-exports

Use an internal type strictly in a test environment. Try compiling and running without the flag, then add --add-exports. Explain why the program still depends on an unguaranteed API.

### Exercise 4 — Test --add-opens

Write a program using trySetAccessible() on a private member of a JDK class. Run without flags and with --add-opens for the exact package. Explain the difference between reflection and direct access.

### Exercise 5 — Audit dependencies

Run jdeps --jdk-internals on an application JAR and its dependencies. Categorize results by library, identify upgradable versions, and propose replacement APIs.

### Exercise 6 — Migration plan

Create a checklist to migrate an application from JDK 16 to a modern JDK. Record current transitional flags, modules/packages needing opening, tests to run, and conditions for removing each flag.

## Official documentation

- [JEP 396 — Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396) — default change in JDK 16 and the --illegal-access transitional mechanism.
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403) — strong encapsulation from JDK 17 and removal of relaxation via --illegal-access.
- [Oracle JDK 16 Release Notes](https://www.oracle.com/java/technologies/javase/16all-relnotes.html) — description of JEP 396 and JDK 16's deny default.
- [Oracle JDK 17 Release Notes](https://www.oracle.com/java/technologies/javase/17-relnote-issues.html) — --illegal-access becoming obsolete with no effect.
- [Oracle Migration Guide — Strong Encapsulation in the JDK](https://docs.oracle.com/en/java/javase/26/migrate/migrating-from-jdk-8-later-jdk-releases.html) — InaccessibleObjectException, --add-exports, and --add-opens.
- [Java SE 25 — Module System](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html) — exports, opens, and runtime module state.
- [Java SE 25 — jdeps](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html) — dependency analysis and the --jdk-internals option.

**Guiding principle:** From JDK 17 onward, treat strong encapsulation as the default boundary. Remove --illegal-access, update dependencies, replace internal APIs with standard APIs, and use --add-exports or --add-opens for specific packages only as a controlled transitional measure.
