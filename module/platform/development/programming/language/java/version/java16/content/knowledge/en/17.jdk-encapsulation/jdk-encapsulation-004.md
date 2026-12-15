# Readability, exports, and opens in the Java Platform Module System

> **Chapter:** JDK Encapsulation  
> **Module:** `JAVA_VERSION_JAVA16` — exploring Java platform changes that remain useful in modern Java. This lesson explains how the Java Platform Module System (JPMS) controls dependency relationships, package access, and reflection through `requires`, `exports`, and `opens`, while applying today's JDK strong encapsulation rules.

## Learning objectives

After this lesson, you will be able to:

- Distinguish module readability from package accessibility.
- Declare `requires`, `requires transitive`, and `requires static` for their intended purposes.
- Use `exports` to expose public APIs to other modules.
- Use qualified exports to restrict which modules may access a package.
- Use `opens` and qualified opens for runtime reflection.
- Distinguish `exports`, `opens`, and `open module`.
- Diagnose `InaccessibleObjectException` errors and resolve them using module descriptors.
- Understand the limited role of `--add-exports` and `--add-opens` during migration.
- Avoid depending on JDK internals and obsolete options.

## 1. Why does JPMS need readability, exports, and opens?

The Java Platform Module System was introduced in Java 9 to organize applications and the JDK into modules with clear boundaries. Each module can declare:

- Which modules it depends on.
- Which packages are exposed to other modules.
- Which packages allow frameworks or libraries deep access via reflection.

Three concepts are often confused:

1. **Readability:** whether the current module can read another module in the dependency graph.
2. **Exports:** whether a package is exposed so modules reading it can use its public types and members.
3. **Opens:** whether a package permits deep reflective access at runtime.

A module may read another module yet still be unable to access an unexported package. Likewise, an exported package does not mean private fields are open for deep reflection.

JPMS separates these permissions so modules can expose necessary APIs, keep implementation internals encapsulated, and open reflection only for packages that genuinely need it.

## 2. Three-layer model: readability, exports, and opens

The access flow between two modules can be visualized as follows:

```mermaid
flowchart TD
    A["Module A wants to use a package in Module B"] --> B{"Can A read B?"}
    B -->|No| C["Declare appropriate requires"]
    C --> B
    B -->|Yes| D{"Is package exported to A?"}
    D -->|No| E["B declares exports or qualified exports"]
    E --> D
    D -->|Yes| F["A can use exposed public types and members"]
    F --> G{"Need reflection into non-public members?"}
    G -->|No| H["Use public API"]
    G -->|Yes| I["B declares opens package to A"]
    I --> J["Deep reflection is allowed at runtime"]
```

These steps answer different questions:

- `requires` establishes the module readability relationship.
- `exports` exposes a package for ordinary Java access.
- `opens` allows frameworks or reflection code deep access into a package at runtime.

You cannot use `requires` to replace `exports`, nor can you use `exports` to replace `opens`.

## 3. Readability: requires declares module dependencies

A named module is declared in `module-info.java`. The `requires` directive indicates that the current module depends on and needs to read another module.

Example:

```java
module com.example.billing {
    requires java.sql;
    requires com.example.customer;
}
```

Module `com.example.billing` reads `java.sql` and `com.example.customer` in the module graph. Therefore, code in billing can reference public types belonging to packages that those modules export to billing.

`java.base` is automatically read by every module; declaring `requires java.base` is unnecessary.

Readability does not automatically open every package of a dependent module. If billing reads customer, yet the package containing an API is not exported, billing code still cannot import and use APIs in that package.

### 3.1. requires transitive

Use `requires transitive` when the public API of the current module exposes types belonging to a dependent module and modules consuming that API also need to read the dependent module.

Example:

```java
module com.example.customer.api {
    requires transitive com.example.shared.types;
    exports com.example.customer.api;
}
```

Suppose the public API of `com.example.customer.api` returns `CustomerId` from module `com.example.shared.types`, and the package containing `CustomerId` is exported by shared types. The application module only needs to declare:

```java
module com.example.application {
    requires com.example.customer.api;
}
```

Because the dependency relationship is declared transitive, the application module also reads `com.example.shared.types`.

Do not use `requires transitive` merely to make dependencies more convenient. Use it only when types from the dependency actually appear in the API that consumers need to access. Otherwise, use regular `requires` to avoid unnecessarily expanding the readability graph.

### 3.2. requires static

`requires static` declares a dependency required at compile time that may be absent at runtime.

A common example is annotations or types used only during compilation:

```java
module com.example.domain {
    requires static com.example.annotations;
    exports com.example.domain.api;
}
```

This directive does not mean the module can freely use the dependency when it is absent. If an actual execution path needs to load or call types from that module, the module must still be provided at runtime.

Use `requires static` for dependencies that are truly compile-time-only or conditional; do not use it to hide a mandatory runtime dependency.

## 4. Exports: exposing packages to other modules

The `exports` directive allows other modules to read and use public types in the exposed package.

Example:

```java
module com.example.customer {
    exports com.example.customer.api;
}
```

In the `com.example.customer.api` package, a public type can be used by consumers:

```java
package com.example.customer.api;

public record CustomerView(
        String id,
        String displayName
) {}
```

A consumer module declares the dependency:

```java
module com.example.report {
    requires com.example.customer;
}
```

Then it can import and use the API:

```java
package com.example.report;

import com.example.customer.api.CustomerView;

public class CustomerReport {

    public String title(CustomerView customer) {
        return customer.displayName();
    }
}
```

`exports` does not make every member in the package public. Ordinary Java access rules still apply: consumers can use types and members allowed by the language, such as public types and public members of those types.

Other packages in the customer module remain encapsulated if not exported. A consumer cannot import an implementation class simply because that class has the `public` modifier while residing in an unexported package.

## 5. Qualified exports: exposing only to selected modules

If an API is intended only for specific modules, use qualified exports:

```java
module com.example.customer {
    exports com.example.customer.api;
    exports com.example.customer.spi to com.example.billing,
            com.example.reporting;
}
```

In this example:

- Any module reading `com.example.customer` can use the `com.example.customer.api` package.
- Only `com.example.billing` and `com.example.reporting` can use the `com.example.customer.spi` package via ordinary Java access.
- Other modules do not gain access to the SPI package simply because they read the customer module.

Qualified exports help keep internal APIs shared among modules within the same application while avoiding accidentally turning supporting packages into public APIs for the entire ecosystem.

If a package needs to become a stable API for many independent consumers, consider unconditional exports and manage API compatibility explicitly.

## 6. Opens: allowing deep reflection at runtime

Some frameworks need access to non-public fields or constructors to perform dependency injection, binding, serialization, or data mapping.

`opens` allows deep reflection into a package at runtime:

```java
module com.example.customer {
    exports com.example.customer.api;
    opens com.example.customer.model;
}
```

The directive above opens the `com.example.customer.model` package for reflection from other modules. It does not expose this package as an ordinary Java API for other modules to import its types during compilation.

Example of an entity with a private field:

```java
package com.example.customer.model;

public class CustomerEntity {

    private String internalCode;

    public CustomerEntity(String internalCode) {
        this.internalCode = internalCode;
    }
}
```

A framework can retrieve the field and request deep access:

```java
import java.lang.reflect.Field;

public class EntityInspector {

    public Object readInternalCode(Object entity)
            throws ReflectiveOperationException {

        Field field = entity.getClass()
                .getDeclaredField("internalCode");

        if (!field.trySetAccessible()) {
            throw new IllegalAccessException(
                    "Package is not open to this module"
            );
        }

        return field.get(entity);
    }
}
```

To open only to a specific framework, use qualified opens instead of opening the package to every module.

## 7. Qualified opens: restricting modules granted reflective access

Example of a domain module opening its model package only to the persistence module:

```java
module com.example.customer {
    exports com.example.customer.api;

    opens com.example.customer.model
            to com.example.persistence;
}
```

Module `com.example.persistence` can perform deep reflection within the model package at runtime. Other modules do not receive this permission.

Qualified opens is usually suitable when:

- Only a single framework or mapper module needs to access private fields.
- Other packages in the module still need to stay encapsulated.
- You want to minimize the scope of reflective access.
- The application has multiple modules and needs to state trust relationships explicitly.

The module name in the `to` clause must match the actual module name of the library or framework. When using third-party libraries, verify the declared module name or automatic module name provided by the library.

## 8. Distinguishing exports and opens

| Characteristic | `exports` | `opens` |
| --- | --- | --- |
| Purpose | Exposes API for ordinary Java access | Permits deep reflection at runtime |
| Timing | Compile-time and runtime | Runtime |
| Importing types from package | Possible, if module reads source module and type is accessible | Does not grant package import permission at compile time |
| Public API access | Yes | Does not replace exports |
| Reflection into private members | Does not automatically grant access | Possible, within the opened package scope |
| Can limit recipient modules | Yes, via qualified exports | Yes, via qualified opens |

These two directives solve two distinct needs. A package can be both exported and opened if the design genuinely needs both public API access and deep reflection. However, do not grant broad permissions just to silence a framework error without understanding which package is needed.

## 9. Open module: opening all packages for reflection

Java supports declaring a module as `open module`:

```java
open module com.example.reflection.integration {
    requires com.example.framework;
    exports com.example.integration.api;
}
```

`open module` opens all packages in the module for deep reflection at runtime. Packages are still not automatically exported for ordinary Java access.

This form can be useful for applications or libraries whose design relies on reflection across nearly every package. However, it widens access scope substantially.

If only a few packages need deep framework access, use qualified `opens` per package. A module declared with `open module` does not declare separate `opens` directives; choose one appropriate package-opening mechanism in the module descriptor.

## 10. Complete module design example

An application has three modules:

- `com.example.customer`: provides the domain API.
- `com.example.persistence`: needs reflection into the model for data mapping.
- `com.example.report`: only uses the public API.

Domain module descriptor structure:

```java
module com.example.customer {
    exports com.example.customer.api;

    opens com.example.customer.model
            to com.example.persistence;
}
```

Persistence module:

```java
module com.example.persistence {
    requires com.example.customer;
}
```

Report module:

```java
module com.example.report {
    requires com.example.customer;
}
```

Result:

- Both persistence and report read the customer module.
- Both can use the exported API package.
- Only persistence is granted deep reflection into the model package.
- Report cannot import types in model if that package is not exported.
- `requires` does not automatically open the model package for reflection.

This organization keeps the public contract small while still allowing the persistence framework to perform its required internal work.

## 11. Reflection and InaccessibleObjectException errors

When a framework calls `setAccessible(true)` on a non-public member of an unopened package, the JVM may throw `InaccessibleObjectException`.

The message typically states that the source module does not open the package to the reflection-calling module.

Example scenario:

```java
Field field = SomeJdkType.class.getDeclaredField("value");
field.setAccessible(true);
```

If the package containing the field is not open to the application's module, the call may fail. This indicates encapsulation is being enforced, not a bug requiring you to disable protection globally.

For application-owned code:

1. Identify the package that truly needs reflection.
2. Identify the module invoking reflection.
3. Add a qualified `opens package to caller.module;` to the descriptor of the module owning the package.
4. Re-run integration tests on the target runtime.

If the package belongs to the JDK, the application cannot edit the JDK's `module-info.java`. Prefer supported public APIs or upgrade libraries that no longer rely on internal implementations.

## 12. MethodHandles.privateLookupIn is also subject to module rules

Reflection is not the only mechanism requiring deep access. `MethodHandles.privateLookupIn` also obeys module boundaries.

Example:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodHandles.Lookup;

Lookup privateLookup = MethodHandles.privateLookupIn(
        targetClass,
        MethodHandles.lookup()
);
```

For this operation to succeed between two different modules:

- The calling module must read the module containing `targetClass`.
- The package containing the target class must be open to the calling module.
- The current lookup must have appropriate privileges under `MethodHandles` rules.

Therefore, when switching from reflection to method handles, do not assume JPMS encapsulation can be bypassed. Both must obey the access permissions granted by the module descriptor.

## 13. Module descriptors and runtime configuration

`exports` and `opens` permissions should be declared directly in the `module-info.java` of the module owning the package.

Example:

```java
module com.example.application {
    requires com.example.customer;
    requires com.example.persistence;
}
```

When running a modular application, the JVM builds a module graph from the module path and directives in the descriptors.

You can use a launcher option to view module resolution:

```bash
java --show-module-resolution \
     --module-path mods \
     --module com.example.application/com.example.Main
```

This output helps verify which modules are found and which dependency relationships are resolved. If a module is not found, check the module path and module name before changing export or open permissions.

Do not use `opens` to fix `ModuleNotFoundException`; that is a module resolution issue, distinct from package access issues.

## 14. --add-exports and --add-opens are limited transitional bridges

In some cases, an application needs to run temporarily with legacy dependencies while awaiting upgrades. The launcher can supplement export or open permissions for a specific package.

Example `--add-exports`:

```bash
java --add-exports java.base/sun.nio.ch=ALL-UNNAMED \
     -jar application.jar
```

This option supplements ordinary Java access to the specified package for the target module. It does not grant deep reflection into private members.

Example `--add-opens`:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED \
     -jar application.jar
```

This option opens the package for deep reflection at runtime. It does not make the package an importable API during compilation.

`ALL-UNNAMED` refers to classpath code belonging to unnamed modules. If the application is a named module, specify the target module name instead of using `ALL-UNNAMED`.

Limitations to remember:

- `--add-exports` can be used at compile time and runtime.
- `--add-opens` is a runtime reflection-opening permission; it does not replace exports at compile time.
- Each option should only be granted for the exact package and exact module needed.
- Do not put broad permissions into production configurations without evaluating encapsulation impact.
- For application-owned modules, prefer editing `module-info.java`.
- For third-party libraries, prefer upgrading or replacing the library.

## 15. Do not rely on --illegal-access in modern Java

`--illegal-access` used to be a transitional option in early Java releases with JPMS to assist with detecting and migrating away from certain internal JDK accesses.

In Java 17 and later, this option is obsolete and no longer expands access permissions as it did during the transition period. Do not use `--illegal-access=permit` or its variants to fix errors on modern JDKs.

Java 16 established stronger default encapsulation for many internal JDK APIs; JEP 403 completed strong encapsulation of internals in Java 17. Applications should use supported Java SE APIs and explicitly address packages that need to be opened for frameworks.

If logs still suggest adding `--illegal-access`, inspect the library emitting the message and upgrade it. Do not treat guidance meant for older runtimes as a solution for current JDKs.

## 16. Strong encapsulation and JDK internals

Internal packages such as certain `sun.*` or `com.sun.*` packages are not stable Java SE APIs. Their class names and behavior can change between JDK versions.

Do not:

- Import JDK internals just because they solve a problem quickly.
- Use reflection to access private JDK fields or methods.
- Maintain a broad `--add-opens` list to mask errors from multiple dependencies.
- Assume an internal package still exists in the next JDK.
- Disable strong encapsulation just to keep a legacy framework running.

Do:

- Find public Java SE replacement APIs.
- Upgrade frameworks and libraries to versions supporting JPMS/current JDKs.
- If necessary, replace legacy dependencies with libraries that maintain public APIs.
- Only add qualified `opens` for application packages when a framework genuinely needs deep reflection.
- Check dependencies using the `jdeps` tool.

## 17. Using jdeps to detect JDK internals dependencies

`jdeps` is a dependency analysis tool included with the JDK. You can use `--jdk-internals` to find references to JDK internal APIs in an artifact:

```bash
jdeps --jdk-internals application.jar
```

The output helps identify which classes or dependencies reference JDK internals. This is a static screening step; it does not replace runtime testing because reflection can introduce dependencies that bytecode analysis does not fully detect.

When finding a dependency that references internals:

1. Identify the direct or transitive dependency creating the reference.
2. Check whether a newer version uses public APIs.
3. Replace or upgrade the dependency.
4. Run tests on the target JDK.
5. Use `--add-exports`/`--add-opens` temporarily only if there is a clear reason and narrow scope.

## 18. Diagnostic workflow for module access errors

When an application reports a module access error, determine the exact error category before changing configuration.

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `package ... is not visible` at compile time | Module does not read dependency or package is not exported | Check `requires` and `exports` |
| `NoClassDefFoundError` or `ClassNotFoundException` | Module or dependency is missing from runtime path | Check module path/classpath and module resolution |
| `IllegalAccessError` | Ordinary Java access blocked by module boundary at runtime | Check readability and package exports |
| `InaccessibleObjectException` | Deep reflection into an unopened package | Add qualified `opens` if package belongs to application; upgrade dependency if it belongs to JDK |
| `trySetAccessible()` returns `false` | Runtime does not allow enabling deep access | Check whether package is open to caller module |
| `IllegalAccessException` during reflection | Caller lacks permission to access member per Java or module rules | Check modifiers, readability, and whether package is open to caller |

Do not use `opens` to fix a missing dependency error. Do not use `requires` to fix a deep reflection error. Pinpointing the exact missing permission layer keeps module descriptors maintaining proper encapsulation boundaries.

## 19. Module design checklist

Before publishing or opening a package, check:

- [ ] Does the module declare the right dependencies with `requires`?
- [ ] Is `requires transitive` needed, or is regular `requires` sufficient?
- [ ] Are public APIs located only in packages intended for export?
- [ ] Do SPI packages need qualified exports?
- [ ] Does the framework genuinely need deep reflection?
- [ ] Can qualified opens be used instead of opening the entire module?
- [ ] Does the opened package belong to an application module or the JDK?
- [ ] Does the dependency have a version supporting the current JDK?
- [ ] Are there JDK internals references that need replacing?
- [ ] Have module access tests been run on the target JDK?

Every `exports` or `opens` is part of the module contract. Grant only the permissions consumers need, rather than opening broadly just to avoid an error message.

## 20. Self-practice exercises

### Exercise 1: Is readability enough?

Module `com.example.report` declares `requires com.example.customer`, yet the compiler reports package `com.example.customer.internal` is not visible. What could be the cause?

**Answer:** `requires` only establishes readability. The `internal` package has not been exported by the customer module to report. If it is an API meant for use, design an appropriate export; if it is an implementation detail, report should not depend on it directly.

### Exercise 2: Choose exports or opens?

A library needs to import public types in an API package. Should you use `exports` or `opens`?

**Answer:** Use `exports`. `opens` only grants deep reflection permission at runtime and does not make a package importable at compile time.

### Exercise 3: Framework needs to read private fields

The persistence module uses reflection to read private fields in the model package of the domain module. What should be declared?

**Reference answer:**

```java
module com.example.domain {
    exports com.example.domain.api;
    opens com.example.domain.model to com.example.persistence;
}
```

The persistence module also needs to declare an appropriate dependency to use the domain module.

### Exercise 4: Is requires transitive necessary?

A public API module returns type `Money` from module `com.example.money`. Consumers need to read both modules to compile. Can the API module declare `requires transitive com.example.money`?

**Answer:** Yes, if type `Money` is part of the public API and consumers need to read the money module. Only use it when the dependency is genuinely exposed through the API.

### Exercise 5: Handling errors on modern JDKs

A legacy library asks to run with `--illegal-access=permit` on JDK 21. What should you do?

**Answer:** Do not rely on that option because it no longer opens access on modern JDKs. Upgrade or replace the library. If an application module package needs to be opened for reflection, declare qualified `opens`; if it depends on JDK internals, find a replacement public API.

## Key takeaways

Readability, exports, and opens are three distinct permission layers in JPMS. `requires` determines whether a module can read a dependency; `exports` exposes a package for ordinary Java access; `opens` allows deep reflection at runtime. Use qualified exports and qualified opens to restrict recipient modules. `open module` opens all packages for reflection and should be weighed carefully. When encountering `InaccessibleObjectException`, identify the calling module and target package before editing descriptors. On modern JDKs, avoid depending on JDK internals and do not use `--illegal-access`; prefer public APIs, upgrade dependencies, and use `--add-exports` or `--add-opens` only as narrowly scoped transitional bridges.

## References

- [Java Language Specification — Java SE 26, Module Declarations](https://docs.oracle.com/javase/specs/jls/se26/html/jls-7.html#jls-7.7).
- [Java Platform Module System — JEP 261](https://openjdk.org/jeps/261).
- [JEP 396 — Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396).
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403).
- [Java API — Module](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html).
- [Java API — AccessibleObject](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html).
- [Java API — MethodHandles.privateLookupIn](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html#privateLookupIn(java.lang.Class,java.lang.invoke.MethodHandles.Lookup)).
- [JDK Tools — jdeps](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html).
