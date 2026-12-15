# Strong module encapsulation and reflective access limits

## 1. Why does Java need module-level encapsulation?

Since the Java Platform Module System (**JPMS**) was introduced in Java 9, declaring a class **public** no longer means every other module can access that class. Java adds **module boundaries** alongside the existing **public**, **protected**, package-private, and **private** access levels.

This solves a common problem in large systems: libraries have classes that are syntactically public so internal components can share them, without wanting every such class to become an API that outsiders can depend on. A module has the right to declare **which packages are API**, which packages are internal-only, and which packages allow a framework to access them via reflection.

In Java 27, **strong encapsulation** is the current model: code in another module **cannot** arbitrarily open private members using **setAccessible(true)**. Bypassing language access checks via reflection is only permitted if module and package conditions are satisfied.

This article focuses on:

- **requires**, **exports**, **opens**, **opens ... to ...**, and **open module**.
- Normal access, reflection on public members, and **deep reflection** on private members.
- The differences among **canAccess**, **trySetAccessible**, and **setAccessible**.
- Errors such as **IllegalAccessException** and **InaccessibleObjectException**.
- **--add-opens**, **--add-exports**, and their limitations.
- How to design clean modules, use reflection within proper scope, and avoid depending on JDK internals.

The mechanisms presented are standard Java 27 APIs and rules; obsolete legacy compatibility options are mentioned only to **avoid using them**, not recommended as new solutions.

## 2. A module is an API boundary

A **named module** typically has a **module-info.java** file declaring the module name and required relationships.

Example of a library:

~~~java
module com.example.catalog {
    exports com.example.catalog.api;
}
~~~

This module may contain multiple packages:

~~~text
com.example.catalog
├── module-info.java
└── com/example/catalog/
    ├── api/
    │   └── CatalogService.java
    ├── internal/
    │   └── CatalogRepository.java
    └── model/
        └── CatalogRow.java
~~~

Here only package **com.example.catalog.api** is publicly exported. The **internal** and **model** packages are not APIs published to other modules.

To use the API in module **com.example.catalog**, a dependent module typically declares:

~~~java
module com.example.app {
    requires com.example.catalog;
}
~~~

Then it can import **public** types exported from **com.example.catalog.api**. However, a **public class CatalogRepository** declaration in the **internal** package still does not automatically become importable from another module.

Access between two named modules depends on multiple factors: the target module must be **read** (*readability*) when resolving names at compile time, the package must be exported to the proper scope, and the member must have an appropriate access level.

~~~mermaid
flowchart LR
    A["com.example.app"] -->|"requires: reads"| B["com.example.catalog"]
    B -->|"exports"| C["catalog.api"]
    B -->|"not exports / opens"| D["catalog.internal"]
    A -->|"Uses public API"| C
    A -.->|"Cannot access automatically"| D
~~~

**Distinction:** **requires** resolves module dependencies; **exports** and **opens** control access permissions into packages of that module. They do not replace one another.

## 3. exports: publishing APIs to external code

Declaring **exports package.name;** lets modules with proper readability access **public types** and language-accessible members in that package.

~~~java
module com.example.catalog {
    exports com.example.catalog.api;
}
~~~

Example:

~~~java
package com.example.catalog.api;

public record Product(String id, String name) {}
~~~

Other modules can import **Product**, create instances, and call the record's public accessors. This is ordinary access, requiring no reflection.

However, **exports does not mean opening all private members**. Example:

~~~java
package com.example.catalog.api;

public final class ProductService {
    private final String internalState = "ready";

    public String status() {
        return "available";
    }
}
~~~

For another module:

- **new ProductService().status()** is valid if the module dependency is declared and the package is exported.
- Reflection can access **public** members under normal rules.
- Merely because the package is **exports** does not mean **setAccessible(true)** will succeed on the **internalState** field from another module.

Good design exports a **small API package** and keeps persistence, caching, and internal implementation structures in unexported packages.

## 4. opens: allowing deep reflection at runtime

Some frameworks need to inspect metadata, invoke non-public constructors, or access private fields/methods to deserialize data or perform dependency injection. That is **deep reflection**.

Declaration:

~~~java
module com.example.catalog {
    exports com.example.catalog.api;
    opens com.example.catalog.internal;
}
~~~

**opens** allows other modules to perform deep reflection on the opened package at **runtime**, if the relevant conditions are met.

Crucial distinction:

- **exports**: allows public API access at **compile time and runtime**, per language access levels.
- **opens**: grants reflective access at **runtime**, including non-public members; **does not** make the package importable normally at compile time.

Therefore, writing only **opens com.example.catalog.internal;** does not allow another module to write:

~~~java
// Invalid with only opens on the target module:
// import com.example.catalog.internal.InventoryRow;
~~~

To import types in that package as an API, the package must be exported with **exports** (with matching language access levels).

**Design safety note:** `opens` is a significant access-widening decision. Only open packages that genuinely require reflection, and only to trusted modules that need that permission.

## 5. Comparison table of requires, exports, and opens

| Declaration | Purpose | Compile time | Runtime / reflection |
|---|---|---|---|
| **requires com.example.catalog;** | Dependent module reads catalog module | Allows referencing the module, though exports are still needed | Establishes module relation; does not open private members |
| **exports p;** | Publishes package `p` as API | Public types of `p` available to reading modules | Public members accessible; does not grant deep reflection |
| **exports p to m;** | Publishes `p`'s API only to module `m` | `m` can import public types | Limited to the designated module |
| **opens p;** | Opens `p` for deep reflection | Does not allow importing public types | Permits deep reflective access from other modules |
| **opens p to m;** | Opens `p` to module `m` | Does not allow imports | Only module `m` is opened for deep reflection |
| **open module x { ... }** | Opens every package of `x` at runtime | Only exported packages can be imported | Deep reflection opened on all packages of the module |

**Reading the compile-time column accurately:** Even if a module has **requires**, the target module still needs **exports** for its packages to be used as public API at compile time. **opens** primarily supports reflection and is not a substitute for requires/exports.

Inside an **open module**, every package is already open for reflection by specification; a separate **opens** declaration inside an **open module** is invalid. This is a broad-scoped option and should not be used merely to solve one case where a framework needs to read a few fields.

## 6. Qualified exports and qualified opens

To follow the principle of least privilege, Java lets you use **to** to restrict which modules receive access:

~~~java
module com.example.catalog {
    exports com.example.catalog.api;

    // Only the mapper module may perform deep reflection on package model.
    opens com.example.catalog.model to com.example.mapper;
}
~~~

Another module such as **com.example.reporting** does not gain deep reflection permission into **model** merely because it has **requires com.example.catalog**.

If an API needs to be exposed to a few specific modules:

~~~java
module com.example.catalog {
    exports com.example.catalog.api;
    exports com.example.catalog.spi to
        com.example.mapper,
        com.example.reporting;

    opens com.example.catalog.model to com.example.mapper;
}
~~~

**Qualified export** and **qualified open** are two distinct mechanisms. A package can both export public APIs and open for reflection if both kinds of access are genuinely needed; do not automatically add both to every package.

The name after **to** is a **module name**, not a class, package, or JAR filename. When using a library, determine the library's **actual module name** at runtime. Do not guess module names from artifact filenames in every case.

## 7. Strong encapsulation is more than just the private keyword

The **private** and package-private access levels still apply in Java. JPMS adds an outermost condition: the **module boundary**.

Example of a public class in an unexported package:

~~~java
package com.example.catalog.internal;

public final class InventoryRow {
    private final String sku;

    public InventoryRow(String sku) {
        this.sku = sku;
    }
}
~~~

Even though the class and constructor are **public**, code in another module cannot import this class merely by knowing its package name. Reflective calls also do not automatically have permission to instantiate it if the package is closed.

Changing **private** to **public** on a field does not solve module package access. Likewise, adding annotations to a field does not open the package.

This is a major difference between **knowing a class/member name** and **being permitted to operate on that class/member**.

## 8. Reflection: member discovery vs. member access

Java provides reflection in **java.lang.reflect**. Common APIs:

| API | Purpose |
|---|---|
| **Class.getFields()** | Retrieves public fields, including eligible inherited fields |
| **Class.getDeclaredFields()** | Retrieves directly declared fields, including private ones |
| **Class.getMethods()** | Retrieves eligible public methods |
| **Class.getDeclaredMethods()** | Retrieves directly declared methods, including private ones |
| **Class.getDeclaredConstructor(...)** | Finds a directly declared constructor matching parameter types |
| **Field.get(...) / set(...)** | Reads/writes a field when access rules permit |
| **Method.invoke(...)** | Invokes a method when access rules permit |
| **Constructor.newInstance(...)** | Creates an instance when access rules permit |

Example:

~~~java
import java.lang.reflect.Field;

record Order(String id, int quantity) {}

for (Field field : Order.class.getDeclaredFields()) {
    System.out.println(field.getName());
}
~~~

Discovering a field name via **getDeclaredFields()** does not guarantee you are allowed to read or modify that field from another module.

**Reflection metadata does not equal permission to intervene**. Access conditions are checked when performing operations, and in some cases when attempting to bypass access checks.

Furthermore, the order of elements returned by **getDeclaredFields()** is not a stable contract for data column ordering. If serialization requires an exact order, define explicit sorting rules or positional metadata.

## 9. canAccess, trySetAccessible, and setAccessible

The **AccessibleObject** class is the common base for **Field**, **Method**, and **Constructor** in the reflection API. Three operations to distinguish:

- **canAccess(target)**: checks whether the member is currently usable by the caller on an appropriate target.
- **trySetAccessible()**: attempts to enable bypassing certain access checks. Returns **true** if successful and **false** if permission cannot be enabled due to module boundaries.
- **setAccessible(true)**: attempts the same, but may throw **InaccessibleObjectException** when module permissions disallow it.

~~~java
import java.lang.reflect.Field;

final class LocalExample {
    private String value = "demo";
}

LocalExample instance = new LocalExample();
Field field = LocalExample.class.getDeclaredField("value");

boolean before = field.canAccess(instance);
boolean enabled = field.trySetAccessible();
boolean after = field.canAccess(instance);

System.out.println("before=" + before);
System.out.println("enabled=" + enabled);
System.out.println("after=" + after);
~~~

Within the same module as in this example, **trySetAccessible** typically enables access to private members. Across a different **named module**, if the target package is not appropriately opened, the result can be **false**.

It is no longer true to say “just call **setAccessible(true)** and you can access any private field”. Under strong encapsulation, enabling access is checked against module boundaries.

**canAccess** does not alter permissions and requires a valid target: pass a compatible instance for instance fields, and **null** for static fields. Do not use **AccessibleObject.isAccessible()** in place of **canAccess**: the legacy method's name is misleading regarding the override flag's meaning.

## 10. InaccessibleObjectException and IllegalAccessException

When reflection cannot access a member, errors can occur at different steps:

~~~java
Field field = targetType.getDeclaredField("value");

// If not opened:
// field.setAccessible(true)
//   -> may throw InaccessibleObjectException.

// If access is not enabled yet still trying to read:
// field.get(target)
//   -> may throw IllegalAccessException.
~~~

| Error / situation | When it typically occurs | Cause |
|---|---|---|
| **InaccessibleObjectException** | **setAccessible(true)** | Module/package does not permit opening corresponding reflective access |
| **trySetAccessible() == false** | Attempting to enable access | Cannot enable access under module rules |
| **IllegalAccessException** | **Field.get**, **Method.invoke**, **Constructor.newInstance** | Effective access permissions forbid the operation |
| **NoSuchFieldException** | **getDeclaredField** | Member does not exist with expected name/signature in the given class |
| **NoSuchMethodException** | Looking up method/constructor | No member with requested signature |
| **InvocationTargetException** | **Method.invoke/Constructor.newInstance** | Invoked code threw an exception and reflection wrapped it |

**Do not fix every reflection error by automatically adding --add-opens.** The issue could be a wrong field name, wrong constructor signature, mismatched object type, incompatible library, or a business error inside the invoked method.

When logging reflective errors, preserve the **cause** when wrapping exceptions, distinguish access failures from errors inside invoked logic, and avoid exposing sensitive internal structures in public responses.

## 11. Complete example: two named modules

This example shows one module publishing an annotation API while allowing only one trusted module to read private fields of an internal type via reflection. All examples use official Java APIs, with no preview features.

Illustrative directory layout:

~~~text
src/
├── com.acme.catalog/
│   ├── module-info.java
│   └── com/acme/catalog/
│       ├── api/Column.java
│       └── internal/InventoryRow.java
└── com.acme.inspector/
    ├── module-info.java
    └── com/acme/inspector/Main.java
~~~

**File src/com.acme.catalog/module-info.java:**

~~~java
module com.acme.catalog {
    exports com.acme.catalog.api;
    opens com.acme.catalog.internal to com.acme.inspector;
}
~~~

**File src/com.acme.catalog/com/acme/catalog/api/Column.java:**

~~~java
package com.acme.catalog.api;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.FIELD)
public @interface Column {
    String value();
}
~~~

**File src/com.acme.catalog/com/acme/catalog/internal/InventoryRow.java:**

~~~java
package com.acme.catalog.internal;

import com.acme.catalog.api.Column;

public final class InventoryRow {
    @Column("sku")
    private final String sku;

    public InventoryRow(String sku) {
        this.sku = sku;
    }
}
~~~

**File src/com.acme.inspector/module-info.java:**

~~~java
module com.acme.inspector {
    requires com.acme.catalog;
}
~~~

**File src/com.acme.inspector/com/acme/inspector/Main.java:**

~~~java
package com.acme.inspector;

import com.acme.catalog.api.Column;
import java.lang.reflect.Field;

public class Main {
    public static void main(String[] args)
            throws ReflectiveOperationException {

        Class<?> type = Class.forName(
            "com.acme.catalog.internal.InventoryRow"
        );

        var constructor = type.getDeclaredConstructor(String.class);
        if (!constructor.trySetAccessible()) {
            throw new IllegalStateException(
                "Catalog did not open its internal package"
            );
        }

        Object row = constructor.newInstance("JAVA-27");

        for (Field field : type.getDeclaredFields()) {
            Column column = field.getAnnotation(Column.class);
            if (column == null) {
                continue;
            }

            if (!field.trySetAccessible()) {
                throw new IllegalStateException(
                    "Cannot access mapped field: " + field.getName()
                );
            }

            System.out.println(
                column.value() + "=" + field.get(row)
            );
        }
    }
}
~~~

**Highlights of this example:**

1. **Column** is in the **exports** package **api**, so the inspector module can import the annotation.
2. **InventoryRow** is in the **internal** package, which is **not exports**, so inspector cannot import it directly.
3. Inspector knows the name InventoryRow only at runtime via **Class.forName**; that **does not automatically grant** member access.
4. **opens ... to com.acme.inspector** lets inspector use reflection on the internal type's constructor and fields.
5. **@Retention(RUNTIME)** keeps the annotation in runtime metadata so **getAnnotation** can see it. This annotation **does not grant** field access; access comes from opening the module package.

In real applications, prefer demo data or non-sensitive metadata. Reflection permission on private fields should be an architectural agreement between the data module and the processing module; do not use it to extract secrets from components that did not agree to open access.

## 12. Compiling and running the two modules

From the directory containing **src**, using JDK 27:

~~~bash
javac --module-source-path src -d mods --module com.acme.catalog,com.acme.inspector
java --module-path mods --module com.acme.inspector/com.acme.inspector.Main
~~~

Expected output:

~~~text
sku=JAVA-27
~~~

The `javac` command compiles the named modules from the **src** tree, and `java` runs the inspector module's main class via the module path. No classpath adjustments or encapsulation disabling needed.

**Experiment to observe the boundary:**

1. Remove the line **opens com.acme.catalog.internal to com.acme.inspector;** in the catalog module.
2. Recompile both modules as above.
3. Run inspector again.

This time **constructor.trySetAccessible()** returns **false** per module access rules, and the example throws **IllegalStateException** with the application's own message.

If you change **trySetAccessible()** to **setAccessible(true)** while the package is closed, the call enabling access will throw **InaccessibleObjectException**.

**Important distinction:** This illustrates **a module mechanism owned by the application itself**, not a guide to tampering with private fields of third-party libraries or the JDK that you do not control.

## 13. Creating public APIs instead of opening private fields

Although packages can be opened for frameworks, normal business code should work through a module's **public API**.

For example, catalog can publish a DTO record:

~~~java
package com.acme.catalog.api;

public record InventoryView(String sku) {}
~~~

A service in the API package can convert from the internal type to the DTO and return it to callers. This approach brings benefits:

- Callers do not depend on private field names or internal layout.
- The module is free to change implementations without breaking outsiders.
- No **opens** is needed for callers that only need to read contract data.
- Public DTOs/records clearly define what data may be exposed.

Reflection is valuable for frameworks, serializers, or metadata analyzers; it is not the default choice for business communication between modules.

## 14. When is combining exports and opens necessary?

A framework might need to read metadata on a public DTO while also invoking non-public constructors or fields. In that case, a package can both export its API and open for reflection.

~~~java
module com.example.orders {
    exports com.example.orders.api;
    opens com.example.orders.api to com.example.mapper;
}
~~~

In this example:

- Modules with appropriate readability can use public types from **orders.api**.
- Module **com.example.mapper** is additionally permitted deep reflection on that package.
- Other modules do not automatically gain deep reflection into private members merely because the package is exported.

Do not apply this pattern to every package. Many frameworks work fine with public constructors or accessors without accessing private fields. Check the actual requirements of your framework version and **open as little as possible**.

## 15. Using MethodHandles properly across module boundaries

Beyond **java.lang.reflect**, Java provides **java.lang.invoke.MethodHandles** for dynamic access checked via a **Lookup**.

An illustrative snippet (assuming **type** is InventoryRow's Class and **row** is an instance, as in the two-module example):

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup lookup = MethodHandles.privateLookupIn(
    type,
    MethodHandles.lookup()
);

MethodHandle getter = lookup.findGetter(
    type,
    "sku",
    String.class
);

String sku = (String) getter.invoke(row);
System.out.println(sku);
~~~

This snippet needs to handle **Throwable** per **MethodHandle.invoke**'s signature. More importantly, **privateLookupIn** is not a backdoor to break encapsulation. When the target is in another module, it requires appropriate module conditions, including **readability** and the target package being **opens** to the caller module.

Use MethodHandles when there is a clear architectural or performance reason. For ordinary APIs, a clear public constructor or public method remains easier to maintain and test.

**Do not try to modify final fields using reflection or MethodHandles.** Being able to see a field does not mean you are permitted to violate language invariants. Java enforces restrictions on final fields, particularly for records and types whose invariants must hold from object creation.

## 16. Querying modules at runtime with the Module API

You can inspect actual module relationships when diagnosing issues:

~~~java
Module catalogModule = type.getModule();
Module inspectorModule = Main.class.getModule();

String packageName = "com.acme.catalog.internal";

System.out.println(catalogModule.getName());
// com.acme.catalog

System.out.println(inspectorModule.getName());
// com.acme.inspector

System.out.println(
    catalogModule.isOpen(packageName, inspectorModule)
); // true if qualified opens is declared as in the example
~~~

Useful methods:

- **Module.getName()**: module name, or null for an unnamed module.
- **Module.isNamed()**: whether the module is named.
- **Module.canRead(other)**: runtime readability relation.
- **Module.isExported(packageName, other)**: whether export is effective for module `other` at runtime.
- **Module.isOpen(packageName, other)**: whether the package is open for reflection to module `other`.

**Note:** Under the Module API, a package that is **opens** to another module is also treated as **exported at runtime** to that module to support runtime access rights. Therefore, do not rely solely on **isExported(packageName, other)** to conclude that a package was published as a compile-time API. To identify APIs designed for source-level use, inspect the module declaration and published documentation.

Distinguish **Module** (runtime object) from **ModuleDescriptor** (module description); runtime queries reflect the effective configuration, which may include command-line option overrides.

## 17. Adding runtime access with --add-opens

In some system migration scenarios, a module's `module-info.java` cannot be edited immediately while an older framework needs reflection into a specific package. The Java launcher supports:

~~~text
--add-opens=<source-module>/<package>=<target-module>
~~~

Example with the lesson's modules:

~~~bash
java --module-path mods --add-opens=com.acme.catalog/com.acme.catalog.internal=com.acme.inspector --module com.acme.inspector/com.acme.inspector.Main
~~~

This is useful if you **removed the opens line** from catalog's module-info yet still want to grant package-open permission to inspector at runtime. The **--add-opens** option does not require making every package of catalog open.

If the caller runs from the classpath and belongs to the unnamed module, the special target syntax is:

~~~text
--add-opens=<source-module>/<package>=ALL-UNNAMED
~~~

**This grants widened access to all unnamed modules**, not just one specific class. Therefore, prefer named modules and qualified opens whenever possible, especially in production deployments.

Command-line flags are intentional configuration or migration tools, **not a default solution to evade API design**. Document which module/package is opened, who needs it, why, and the plan to narrow access later.

## 18. --add-exports is not the same as --add-opens

The Java launcher and compiler support **--add-exports** to expose an additional package to designated modules, useful when code needs public types from an unexported package.

~~~text
--add-exports=<source-module>/<package>=<target-module>
~~~

Differences:

| Flag | What does it allow? | What does it NOT automatically allow? |
|---|---|---|
| **--add-exports** | Access to public types/public members of the package per export rules; usable in appropriate compile/run configurations | Does not automatically grant reflection into private members |
| **--add-opens** | Permits deep reflection into the package at runtime for target modules | Does not automatically let source code import the package at compile time |

For example, a component can import a public type from an additionally exported package, yet calling **setAccessible(true)** on a private field can still be blocked if the package is not appropriately opened.

Do not put **--add-opens** in a `javac` command assuming it replaces compile-time export permissions. When source code temporarily needs to reference public types across module boundaries, use **--add-exports** in the appropriate compile configuration while reviewing runtime implications.

**New designs should publish APIs using exports**; the flags above should only be used when there is a real deployment need and the permission scope is understood.

## 19. Why is --illegal-access no longer a solution?

During the transition after Java 9, some applications relied on relaxed reflective access into JDK internals. However, that policy has changed.

**JEP 403** made strong encapsulation of most JDK internals the default model from Java 17 onward. The **--illegal-access** option used for transitional compatibility became **obsolete and no longer opens access** in Java 17 and later.

Therefore, for Java 27:

- Do not instruct learners to use **--illegal-access=permit** to fix reflection errors.
- Do not treat private fields in **java.base** or JDK implementation classes as stable APIs.
- Prefer public APIs, upgrading framework/library versions, and documented module configurations.
- If a library cannot yet be upgraded, narrowly scoped **--add-opens** can serve as a transitional measure, provided the impact and the goal of removing internal dependencies are understood.

Internal APIs can change without the compatibility guarantees of public APIs. Accessibility in one version is no guarantee it will remain in future versions.

## 20. Classpath, unnamed modules, and automatic modules

Java applications can still use the classpath. Classes on the classpath belong to the **unnamed module** associated with their class loader. Under module system rules, unnamed modules have broader handling for packages they contain themselves, including exporting and opening those packages.

This explains why a legacy library running on the classpath might allow deep reflection on its own classes, yet when converted into a **named module**, the exact same code fails due to unopened packages.

However, **an unnamed module does not have permission to automatically open private members of another named module**. For instance, a library on the classpath cannot by default use **setAccessible(true)** to access a private field of a closed JDK module.

An **automatic module** is a named module created when placing a JAR without a module descriptor onto the module path. It provides transitional rules for compatibility, including broader export/open exposure of its packages than an explicitly declared named module. This is not a reason to deliberately skip designing a proper module descriptor for your own libraries long-term.

When diagnosing failures, determine:

1. Does the code run from the classpath or module path?
2. Are caller and target named, automatic, or unnamed modules?
3. Is the target package exported/opened to the exact target module?
4. Does the JVM configuration add `--add-opens` or `--add-exports`?

The same JAR can behave differently depending on how it is packaged and loaded as a module, so test under the actual deployment model.

## 21. Annotations do not automatically grant reflection permissions

An annotation with runtime retention lets a framework **see metadata**, but **does not grant permission to access private members**.

~~~java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.FIELD)
@interface MappedField {
    String value();
}

final class UserRecord {
    @MappedField("user_id")
    private final String id;

    UserRecord(String id) {
        this.id = id;
    }
}
~~~

A scanner can locate the field marked with **@MappedField**:

~~~java
for (var field : UserRecord.class.getDeclaredFields()) {
    MappedField metadata = field.getAnnotation(MappedField.class);
    if (metadata != null) {
        System.out.println(metadata.value());
    }
}
~~~

Yet to read the value of **id** from code in another module, you must check **trySetAccessible** and whether the package is **opens** to the scanner module.

That is why a framework can report **InaccessibleObjectException** even though the annotation was found: finding the annotation and reading a private field's value are **two operations with different permission rules**.

Compile-time annotation processing is also distinct from runtime reflection. An annotation processor running during compilation does not automatically receive reflective access to all runtime modules.

## 22. Serialization, ORM, and dependency injection frameworks

Frameworks that may use reflection include:

- JSON/XML serializers/deserializers when constructing objects or reading non-public fields.
- ORMs when mapping entity fields or special constructors.
- Dependency injection containers when instantiating components, setting fields, or invoking callbacks.
- Test frameworks, mocking tools, and plugin discovery mechanisms.

However, **not every framework or every class needs opens**. Some libraries use public constructors/getters, annotation processing, generated code, or MethodHandles with appropriate permissions; exact requirements depend on the release version and configuration mode.

Systematic troubleshooting approach:

1. Read the full error message to identify the **source module**, **package**, and **caller module**.
2. Check whether the library/framework supports JPMS and Java 27.
3. Prefer upgrading the library and using public APIs/constructors.
4. If private reflection is genuinely needed, consider **qualified opens** to the framework's exact module.
5. Use **--add-opens** at runtime only with clear justification, narrow scope, and testing.
6. Do not add **open module** to an entire application just because one serializer needs access to a single package.

Remember that a library's module name does not necessarily equal its Maven groupId/artifactId. Verify the actual module name via module tools or library documentation before writing **opens ... to ...**.

## 23. Inspecting dependencies and the module path

Several JDK tools help inspect modules:

~~~bash
java --list-modules
java --describe-module java.base
jdeps --module-path mods --module com.acme.inspector
~~~

Meaningful actions:

- **--list-modules**: lists system modules observed by the runtime.
- **--describe-module**: displays descriptive information of a module.
- **jdeps**: analyzes package/class/module dependencies of artifacts, useful when planning a migration to JPMS.

Static analysis cannot always find every actual reflective access because class/member names can come from configuration or runtime strings. Therefore, run integration tests using the real deployment configuration, including module path, JVM flags, and specific frameworks.

Do not abuse build tools to grant sweeping permissions merely to mask errors. Every override should have a documented rationale and scope in the deployment configuration.

## 24. Module boundaries are not a security sandbox

**Strong encapsulation** protects module contracts and prevents arbitrary dependencies on internal members. However, JPMS is **not a security sandbox** for running untrusted code.

Do not assume that merely omitting `exports`/`opens` prevents a malicious plugin from performing dangerous actions. OS permissions, secrets, network/file access, dependency control, and process isolation are separate security concerns requiring dedicated solutions.

Conversely, **opens** grants significant deep reflection privileges to allowed target modules; treat it as a trust contract, not merely a flag to “silence errors”. In particular, do not open packages containing credentials, secret keys, or sensitive structures to uncontrolled modules.

Keeping module boundaries minimal still has great value even when application code is trusted: it reduces coupling, makes library upgrades easier, and clarifies system architecture.

## 25. Detecting and handling errors in production

When a reflective access error occurs, investigate step by step:

| Symptom | Question to ask | Resolution |
|---|---|---|
| **package is not visible** at compile time | Does the module `requires` and does the package `exports`? | Fix descriptor, use public API |
| **IllegalAccessException** on invoke/get | Is the member public? Is the package exported/opened properly? | Use public accessor or open the right package |
| **InaccessibleObjectException** on setAccessible | Does the target package `opens` to the caller module? | Use qualified opens if permitted |
| **trySetAccessible() == false** | Is the caller granted deep reflection permission? | Do not force it; adjust architecture or descriptor |
| Class found but cannot instantiate | Constructor, package, and reflection permissions? | Use public factory/constructor or intentional open |
| ClassNotFoundException | Is the class on the module path/classpath and resolved? | Check packaging and class loading |
| NoSuchFieldException / NoSuchMethodException | Did name/signature change? | Update reflection metadata; avoid internal dependencies |
| Module error only in production | Different JDK, module path, or JVM options? | Compare exact command lines and dependency versions |
| Framework reads annotation but cannot read private field | Retention does not grant access | Use `opens` for the module that truly needs it, or public APIs |

**Do not catch Exception and ignore it to pretend deserialization succeeded.** If data is not completely mapped, the application can construct an object with invalid invariants and fail far from the root cause.

Wrapping exceptions at boundaries can add context, but preserve the **cause** for diagnostics and do not return internal paths/package names to public API clients.

## 26. Practice exercises

**Exercise 1 — exports and private fields.** Create a named module with a public API package containing a public class with a private field. From another module, invoke a public method successfully; try calling **setAccessible(true)** on the private field and explain why `exports` is not enough.

**Exercise 2 — qualified opens.** Using the two-module example in this lesson, run with and without **opens ... to ...**. Compare **trySetAccessible()**, **setAccessible(true)**, and **canAccess(instance)**.

**Exercise 3 — command-line override.** Remove the `opens` declaration in the catalog module and run the same program with **--add-opens=com.acme.catalog/com.acme.catalog.internal=com.acme.inspector**. Explain why the behavior differs from before adding the flag.

**Exercise 4 — public API instead of reflection.** Create a DTO record in an exported package and a public service returning the DTO. Rewrite the inspector module without using **getDeclaredFields** or **setAccessible**.

**Exercise 5 — annotations and access.** Define an annotation with **RetentionPolicy.RUNTIME**, attach it to a private field, and write a scanner. Verify that seeing the annotation does not imply being able to read the field if the target package is unopened.

**Exercise 6 — classpath vs. module path.** Compare the behavior of a library placed only on the classpath versus a named module with `module-info`. State clearly which module is the target, which is the caller, and the result of **isOpen**.

**Exercise 7 — documenting architectural risk.** Inspect an application configuration containing multiple **--add-opens** flags. Group flags by dependency, target module/package, library version, and alternatives; propose a plan to narrow permissions.

## 27. Java 27 module and reflection design checklist

- [ ] Distinguish **module readability**, **package exports**, **package opens**, and member access levels.
- [ ] Identify which packages are public API; only **exports** those packages.
- [ ] Keep implementation packages unexported unless there is a clear contract.
- [ ] Only **opens** packages that genuinely require deep reflection.
- [ ] Prefer **opens ... to module** instead of opening to all modules.
- [ ] Do not mistake **opens** for compile-time source import permission.
- [ ] Do not mistake **exports** for permission to access all private members.
- [ ] Check **trySetAccessible** and handle `false` instead of assuming enabling access always succeeds.
- [ ] Distinguish **IllegalAccessException**, **InaccessibleObjectException**, member lookup failures, and exceptions thrown by invoked targets.
- [ ] Remember that **@Retention(RUNTIME)** does not grant reflection access.
- [ ] Determine the exact actual module name of frameworks and classpath/module-path placement.
- [ ] Avoid creating an **open module** just to fix an isolated serializer error.
- [ ] Do not use **--illegal-access** as a Java 27 solution.
- [ ] Only use **--add-opens** or **--add-exports** when genuinely necessary, documenting rationale and scope.
- [ ] Prefer public APIs, public factories/constructors, or DTOs over private reflection in business code.
- [ ] Do not rely on private JDK implementation details as an API contract.
- [ ] Run integration tests on JVM, JDK, and module-path configurations matching production.
- [ ] Do not treat JPMS as a security sandbox for untrusted code.
- [ ] Ensure opening access does not inadvertently expose sensitive data.
- [ ] Log every transitional exception with clear causes; never swallow reflective access errors.

**Conclusion:** Strong encapsulation in Java 27 is a practical module-boundary design mechanism. **exports** publishes public APIs; **opens** grants runtime reflection access; **requires** describes module dependency relationships. By understanding the differences among these mechanisms and the limits of **setAccessible**, **trySetAccessible**, and MethodHandles, developers can build maintainable modules, integrate frameworks in a controlled way, and avoid depending on internal JDK details.

## References

- [Java Language Specification 27 — §7.7 Module Declarations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html#jls-7.7): definition of normal/open modules, requires, exports, and opens.
- [Java SE 27 — AccessibleObject](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessibleObject.html): canAccess, trySetAccessible, setAccessible, and cross-module access conditions.
- [Java SE 27 — InaccessibleObjectException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/InaccessibleObjectException.html): exception when reflective access cannot be enabled.
- [Java SE 27 — Module](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html): canRead, isExported, isOpen, and runtime metadata.
- [Java SE 27 — ModuleDescriptor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/ModuleDescriptor.html): descriptor for named, automatic, and open modules.
- [Java SE 27 — MethodHandles](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.html): lookup and privateLookupIn.
- [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): strong encapsulation and --add-opens/--add-exports.
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403): rationale for removing arbitrary access to JDK internals.
