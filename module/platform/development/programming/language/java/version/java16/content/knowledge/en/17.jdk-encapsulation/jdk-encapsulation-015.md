# Declaring Qualified exports and opens in an Application's module-info.java

**Module:** JAVA_VERSION_JAVA16  
**Chapter:** JDK Encapsulation  
**Applies to:** Java 16 and later; JPMS `exports` and `opens` directives continue to be the standard mechanism in modern JDKs.

A modular Java application typically has two distinct needs: exposing part of an API for other modules to call directly, and allowing frameworks deep access into models or entities via reflection. You should not open the entire module merely to satisfy both needs.

In `module-info.java`, use **qualified exports** to expose a package to a specific list of modules, and use **qualified opens** to grant a specific list of modules deep reflection at runtime:

- **exports package.name to module.one, module.two;** allows the named modules to use the public API in the package under Java access rules.
- **opens package.name to module.one, module.two;** allows the named modules deep access to non-public members in the package via reflection at runtime.

These two directives restrict permissions by target module. They do not replace each other, do not implicitly create `requires` dependency relationships, and do not open packages to every module.

## 1. Why does an application need qualified declarations?

Suppose a billing application has:

- Package `com.acme.billing.api` containing public types needed by CLI and reporting.
- Package `com.acme.billing.model` containing entities that a JSON framework needs to read/write via reflection.
- Package `com.acme.billing.persistence` containing internal classes that an ORM needs to map.

If unqualified exports or opens are used, every module reading the application module can receive the corresponding permission on the package. That makes the API or reflection scope broader than needed.

Qualified directives allow the application to express a clear contract:

| Package | Permitted Modules | Purpose |
| --- | --- | --- |
| com.acme.billing.api | com.acme.cli, com.acme.reporting | Calling public APIs |
| com.acme.billing.model | com.acme.json | Deep reflection for JSON mapping |
| com.acme.billing.persistence | com.acme.orm | Deep reflection for persistence mapping |

Other packages remain closed. When adding a new framework or consumer, the application must decide which packages genuinely need exposing or opening.

## 2. Declaring qualified exports in module-info.java

The qualified `exports` directive has the syntax:

```java
exports package.name to module.one, module.two;
```

Example:

```java
module com.acme.billing {
    exports com.acme.billing.api
        to com.acme.cli, com.acme.reporting;
}
```

Modules `com.acme.cli` and `com.acme.reporting` can access public types in `com.acme.billing.api`, provided they read module `com.acme.billing` and obey Java access modifiers.

The consumer module declares its dependency:

```java
module com.acme.cli {
    requires com.acme.billing;
}
```

Then the consumer can import the API:

```java
package com.acme.cli;

import com.acme.billing.api.Invoice;

public final class InvoiceCommand {
    public String display(Invoice invoice) {
        return invoice.number();
    }
}
```

Module `com.acme.reporting` also needs `requires com.acme.billing` if its code uses public types in the billing module. The `exports ... to ...` directive on the billing side does not automatically create a module readability edge for consumers.

## 3. Declaring qualified opens for frameworks

The qualified `opens` directive has the syntax:

```java
opens package.name to module.one, module.two;
```

Example:

```java
module com.acme.billing {
    opens com.acme.billing.model to com.acme.json;
    opens com.acme.billing.persistence to com.acme.orm;
}
```

Meaning:

- Module `com.acme.json` can use deep reflection on members in `com.acme.billing.model`.
- Module `com.acme.orm` can use deep reflection on members in `com.acme.billing.persistence`.
- Other modules receive no deep reflection permission through these two directives.

`opens` only grants reflection permission at runtime. It does not allow source code in other modules to directly import types in the package if that package is not exported. If a framework needs both to call the application's public API and access private fields, specify dependencies and required permissions separately for each purpose.

## 4. Combining requires, exports, and opens in an application module

A complete `module-info` might look like this:

```java
module com.acme.billing {
    // The application calls APIs of these frameworks.
    requires com.acme.json;
    requires com.acme.orm;

    // Public API solely for selected consumers.
    exports com.acme.billing.api
        to com.acme.cli, com.acme.reporting;

    // Open only packages needing deep reflection.
    opens com.acme.billing.model to com.acme.json;
    opens com.acme.billing.persistence to com.acme.orm;
}
```

Each directive has a distinct responsibility:

| Directive | Responsibility |
| --- | --- |
| requires com.acme.json | Billing module reads and uses the JSON module's API |
| requires com.acme.orm | Billing module reads and uses the ORM module's API |
| exports ... to ... | Selects which modules can call billing's public API |
| opens ... to ... | Selects which modules can deep-reflect into billing's packages |

Do not add `requires` merely because a module appears after the `to` keyword. For example, billing does not need `requires com.acme.cli` just because it exports an API to CLI. Normal dependency direction flows from the consumer to the API-providing module.

Conversely, if billing code directly calls JSON or ORM APIs, billing needs the corresponding `requires`. If a framework is bootstrapped entirely through another mechanism, declare dependencies matching the actual architecture; `opens` does not automatically add a readability edge.

## 5. Complete example with public API and private model

Module descriptor:

```java
module com.acme.billing {
    requires com.acme.json;

    exports com.acme.billing.api to com.acme.cli;
    opens com.acme.billing.model to com.acme.json;
}
```

Public API:

```java
package com.acme.billing.api;

public record InvoiceView(String number, long totalCents) {}
```

Internal model:

```java
package com.acme.billing.model;

public final class InvoiceEntity {
    private String number;
    private long totalCents;

    public InvoiceEntity() {}

    public String number() {
        return number;
    }
}
```

CLI module:

```java
module com.acme.cli {
    requires com.acme.billing;
}
```

The JSON module can use reflection to map `InvoiceEntity` because the model package is open to that exact framework module. The CLI module can call the `InvoiceView` API, yet cannot freely perform deep reflection into the model package simply because it reads the billing module.

This example illustrates module boundaries; real code needs factories, constructors, or mappers to convert entities into DTOs and vice versa. Do not export the model package just because you want a framework to read private fields.

## 6. Qualified exports are not scoped per class or method

Qualified `exports` applies to the entire package, rather than selecting individual classes or methods. When a package is exported to a target module:

- Public types in the package can be used by the target module according to Java rules.
- Access modifiers of each class/member still apply.
- Private members do not become public.
- Subpackages are not automatically exported alongside a parent package.

For example, `exports com.acme.billing.api to com.acme.cli;` does not export `com.acme.billing.api.internal`. If a consumer needs a subpackage, explicitly decide whether to export it separately or redesign the API so internal packages are not exposed.

There is no wildcard syntax like `exports com.acme.billing.*`. Declare each specific package so API scope can be reviewed.

## 7. Qualified opens also apply at the package level

Qualified `opens` opens the entire specified package to the target module, not solely the specific fields a framework currently uses:

- The framework can deep-reflect into non-public members in that package under reflection rules.
- Other packages are not opened by this directive.
- An opened package is not automatically exported for ordinary Java access.
- Every class in the package should be considered within the trust boundary of the framework module it is opened to.

Therefore, avoid placing credentials, key material, or sensitive classes in the same package as entities just for framework mapping. If a model must be opened to an ORM, separate a clearly bounded persistence/model package and open only what is needed.

## 8. The target module name must be a module name

The part after `to` takes module names, not package names, class names, or Maven/Gradle artifact names.

Example:

```java
exports com.acme.billing.api to com.acme.cli, com.acme.reporting;
opens com.acme.billing.model to com.acme.json;
```

Names like `com.acme.cli`, `com.acme.reporting`, and `com.acme.json` must match the module names recognized by the runtime. Do not infer module names solely from JAR filenames.

You can check a library's module name:

```sh
jar --describe-module --file libs/json-framework.jar
```

If the JAR is an automatic module, the module name may be derived from metadata or the JAR name. For production dependencies, prefer libraries publishing a stable module name via a module descriptor or `Automatic-Module-Name`; avoid relying on filenames that can change across version upgrades.

The compiler may warn when a target module in a qualified directive is not found on the module path at compile time. Verify module names and module path configuration rather than ignoring warnings.

## 9. Modules on the classpath and ALL-UNNAMED

Qualified `exports` and `opens` in `module-info.java` target named modules. Code running on the classpath belongs to an unnamed module and has no individual module name to write after `to`.

`ALL-UNNAMED` is a special target of certain launcher options such as `--add-opens`; it is not a valid module name to substitute inside an `opens ... to ...` directive of `module-info.java`.

If a framework still runs on the classpath and needs deep reflection, a package-scoped runtime option can be used:

```sh
java --add-opens com.acme.billing/com.acme.billing.model=ALL-UNNAMED \
     -m com.acme.application/com.acme.application.Main
```

This is runtime configuration, not a module descriptor declaration. In fully modular systems, prefer moving frameworks to named modules and using qualified `opens` to those exact modules.

## 10. Checking module access in code

The `Module` API lets you check whether a package is exported or open to a target module:

```java
Module source = InvoiceEntity.class.getModule();
Module framework = JsonMapper.class.getModule();

boolean exported = source.isExported(
    "com.acme.billing.model", framework
);
boolean opened = source.isOpen(
    "com.acme.billing.model", framework
);
```

In this example, `opened` is what must be checked if the framework needs deep reflection. `exported` answers the question about ordinary access. The two results can differ and should not be used interchangeably.

You can test reflection directly from code running in the framework module:

```java
Field field = InvoiceEntity.class.getDeclaredField("number");

if (!field.trySetAccessible()) {
    throw new IllegalStateException(
        "com.acme.billing.model is not open to the JSON module"
    );
}
```

Tests must run on the module path with the framework's exact named module. If tests run on the classpath, code belongs to the unnamed module and results do not represent qualified `opens` to a named module.

## 11. Verifying the module descriptor when packaging

After building a modular JAR, use `jar` to inspect the packaged descriptor:

```sh
jar --describe-module --file build/libs/billing.jar
```

You can observe module resolution when running the application:

```sh
java --show-module-resolution \
     -m com.acme.billing/com.acme.billing.Main
```

Useful verification steps:

1. Confirm the JAR actually contains `module-info.class`.
2. Confirm the module name matches the name written after `to`.
3. Run the application on the module path instead of accidentally placing the JAR on the classpath.
4. Verify public API consumers can compile and run.
5. Verify the framework can only deep-reflect into opened packages.
6. Test a module not on the list to confirm packages are not unintentionally opened/exported.

`module-info.java` does not take effect as an active module descriptor if the application is launched in ordinary classpath mode. Verify packaging configuration and the actual launch command.

## 12. Common configuration mistakes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Consumer cannot import public class | Package not exported to consumer or consumer missing `requires` on source module | Check both qualified exports and module readability |
| Framework receives object yet `trySetAccessible()` returns `false` | Package not open to the module actually invoking reflection | Add qualified opens with exact package and module name |
| `InaccessibleObjectException` | Deep reflection blocked by module encapsulation | Check caller module and opens; do not use exports as a substitute |
| Warning that target module is not found | Wrong module name or module absent from module path at compile time | Check descriptor and dependency module path |
| Directive looks right yet tests do not reflect it | Tests run on classpath/unnamed module | Run tests on module path with named test/framework module |
| Opening package to `ALL-UNNAMED` in `module-info` | Confused launcher special target with module name | Use named module in descriptor or separate `--add-opens` when genuinely needed |

Do not add `open module` or open every package just to make an error disappear. Identify the exact caller module and blocked package, then adjust the smallest directive meeting the requirement.

## 13. Design principles for exports and opens

- Export stable API packages; do not export implementation packages if consumers do not need them.
- Use qualified exports when only specific modules are permitted to compile against and call an API.
- Use qualified opens for frameworks that genuinely need deep reflection.
- Separate model/persistence packages from API packages to restrict opened areas.
- Declare `requires` based on dependencies code actually uses; do not confuse it with `exports` or `opens`.
- Use stable module names of dependencies, rather than relying on JAR filenames that can change.
- Do not open packages containing sensitive data to multiple frameworks unnecessarily.
- Verify descriptors and access permissions on the module path of the real runtime environment.

**Key takeaway:** In `module-info.java`, use `exports package to moduleA, moduleB;` to grant ordinary access to public APIs for selected modules; use `opens package to moduleA;` to grant runtime deep reflection to selected frameworks. Consumers still need `requires` to read the API-providing module. Names after `to` are module names; `ALL-UNNAMED` belongs only to certain launcher options and is not used in directives. Keep API packages and internal packages separate to limit the access surface.

## Official documentation

- [JEP 261 — Module System: exports, opens, and qualified directives](https://openjdk.org/jeps/261).
- [Java Language Specification — Module Declarations, Section 7.7](https://docs.oracle.com/javase/specs/jls/se26/html/jls-7.html#jls-7.7).
- [Java SE 26 API — Module.isExported and Module.isOpen](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html).
- [Java SE 26 API — AccessibleObject.trySetAccessible](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html#trySetAccessible()).
- [Java SE 26 jar Tool — --describe-module](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html).
- [Java SE 26 java Launcher — --show-module-resolution and --add-opens](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html).
