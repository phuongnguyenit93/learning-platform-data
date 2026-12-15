# Selectively Opening Packages with `opens ... to`

In the Java Platform Module System (JPMS), a module can keep an implementation package closed to regular Java code while allowing specific modules deep reflective access. The `opens ... to` directive in `module-info.java` grants that permission to a list of target modules.

Selective opening is typically appropriate when a framework or library needs to read/write non-public fields, constructors, or methods in a specific package. The module owning the package retains control over which packages are opened and which modules receive reflection permissions.

## 1. Why Does JPMS Have `opens`?

JPMS controls two different kinds of access:

- **Regular Java code access**: code in another module imports and uses public types and members in an exported package.
- **Deep reflective access**: code uses reflection to access non-public members, such as private fields or private constructors. To bypass standard Java access checks, the object's package must be opened to the module invoking reflection.

Before JPMS, many frameworks relied on reflection to map objects, create proxies, inject dependencies, or read metadata. When running on the module path, a package in a named module is closed by default. Whether a class or field is declared public or private still follows Java access rules; JPMS adds an additional module-level boundary.

The `opens` directive allows the module owner to grant reflective access to a package. It does not export the package for another module's source code to import and use directly.

## 2. Syntax of `opens ... to`

Qualified `opens` syntax:

~~~java
module com.example.model {
    opens com.example.model.internal to com.example.inspector;
}
~~~

Meaning:

- `opens` is the directive opening a package for deep reflective access at runtime.
- `com.example.model.internal` is a package belonging to the declaring module.
- `to` grants permission to one or more target modules.
- `com.example.inspector` is the JPMS module name of the party being granted access.

You can open a package to multiple modules using a comma-separated list:

~~~java
module com.example.model {
    opens com.example.model.internal
        to com.example.inspector, com.example.persistence;
}
~~~

Only modules named in the list receive deep access rights to this package. Names after `to` are JPMS module names, not Maven `artifactId`s, JAR file names, or Gradle project names.

In addition to qualified `opens`, a module descriptor also supports opening a package without restricting target modules:

~~~java
module com.example.model {
    opens com.example.model.internal;
}
~~~

This form allows all other modules deep access to the specified package. Use it only when the package genuinely needs to be opened broadly; if you know which framework or module needs reflection, prefer `opens ... to`.

## 3. Distinguishing `opens` from `exports`

`exports` and `opens` do not replace each other:

| Directive | Regular Java Code Access | Reflection on Non-Public Members | Scope |
|---|---|---|---|
| `exports p;` | Allows other modules reading this module to access public types in the package | Does not automatically grant deep reflection | All modules reading this module |
| `exports p to m;` | Allows module `m` to access public types in the package | Does not automatically grant deep reflection | Only the named module |
| `opens p;` | Does not make the package an importable API | Yes | All modules at runtime |
| `opens p to m;` | Does not make the package an importable API | Yes | Only module `m` at runtime |
| `open module x { ... }` | Does not export packages for regular Java code | Yes | All packages of the module are open for reflection |

A module descriptor can both export an API package and open an internal package to a framework:

~~~java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.inspector;
}
~~~

In this example:

- Clients can import public types in `com.example.model.api`.
- Module `com.example.inspector` can use deep reflection into `com.example.model.internal`.
- Other modules are not granted deep reflection rights to that internal package.

Do not use `exports` just to make `setAccessible(true)` work. If the goal is framework access to private fields or constructors, `opens` is the right directive.

## 4. How Reflection Uses `opens` Permissions

Suppose module A owns a class with a private field in package `com.example.model.internal`. Module B obtains an instance of that class and uses reflection.

When B calls:

~~~java
Field field = object.getClass().getDeclaredField("secret");
boolean accessible = field.trySetAccessible();
~~~

The JVM checks deep access permissions across the module boundary:

- If the package is opened to module B, `trySetAccessible()` can enable access to the private member.
- If the package is not opened to B, `trySetAccessible()` returns `false` when it cannot enable access.
- If `setAccessible(true)` is used when blocked by the module system, the application may receive an `InaccessibleObjectException`.

`trySetAccessible()` has been available since Java 9 and is useful when the application wants to explicitly handle the case where a package is not open. It does not grant permission itself; the decision still rests in the module descriptor or launch configuration.

`opens` permission is checked against the module calling reflection, not the class name or JAR name. Therefore, when configuring a framework, determine the framework's actual JPMS module name.

## 5. Complete Example: Opening an `internal` Package to Only One Module

This example uses two named modules:

- `com.example.model` owns the data and opens its `internal` package only to `com.example.inspector`.
- `com.example.inspector` uses reflection to read a private field of an object returned by a public API.

Source structure:

~~~text
src/
├── com.example.model/
│   ├── module-info.java
│   └── com/example/model/
│       ├── api/
│       │   └── PersonFactory.java
│       └── internal/
│           └── Person.java
└── com.example.inspector/
    ├── module-info.java
    └── com/example/inspector/
        └── Main.java
~~~

**Module descriptor for `model` — `src/com.example.model/module-info.java`:**

~~~java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.inspector;
}
~~~

The module exports only the API package and selectively opens the `internal` package. Module `inspector` is not allowed to directly import the `Person` class from the `internal` package.

**Public API `PersonFactory.java`:**

~~~java
package com.example.model.api;

import com.example.model.internal.Person;

public final class PersonFactory {

    private PersonFactory() {
    }

    public static Object create() {
        return new Person("module-private-data");
    }
}
~~~

The factory returns `Object` so the client does not need to depend on the internal implementation type. In a real API, the return type could be an interface or another public type suited to the design.

**Internal implementation class `Person.java`:**

~~~java
package com.example.model.internal;

public final class Person {

    private final String secret;

    public Person(String secret) {
        this.secret = secret;
    }
}
~~~

The `secret` field is private. Module `inspector` cannot read the field using regular Java access.

**Module descriptor for `inspector` — `src/com.example.inspector/module-info.java`:**

~~~java
module com.example.inspector {
    requires com.example.model;
}
~~~

`inspector` declares `requires` because it uses `model`'s public API. The `opens` directive in `model`'s descriptor does not create this dependency relationship on its own.

**Reflection code `Main.java`:**

~~~java
package com.example.inspector;

import com.example.model.api.PersonFactory;

import java.lang.reflect.Field;

public final class Main {

    private Main() {
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        Object person = PersonFactory.create();

        Field secret = person.getClass().getDeclaredField("secret");

        if (!secret.trySetAccessible()) {
            System.out.println("not-open");
            return;
        }

        System.out.println(secret.get(person));
    }
}
~~~

`getDeclaredField` looks up a field declared directly on the class. `trySetAccessible` asks the JVM to allow deep reflection. Because package `com.example.model.internal` is open to `com.example.inspector`, the program can read the private field's value.

Compile and run with JDK 17 or later from the project root directory:

~~~powershell
javac --module-source-path src -d out -m com.example.model,com.example.inspector
java --module-path out -m com.example.inspector/com.example.inspector.Main
~~~

Stdout output:

~~~text
module-private-data
~~~

You can test the effect of `opens` by removing the line:

~~~java
opens com.example.model.internal to com.example.inspector;
~~~

and keeping the rest of the module descriptor unchanged. When recompiled and run, `trySetAccessible()` cannot enable access and the program prints:

~~~text
not-open
~~~

Comparing the two results shows that `exports com.example.model.api` is still sufficient for the client to use the factory, whereas reading the private field succeeds only when the `internal` package is opened to the exact module invoking reflection.

## 6. When Should You Use Qualified `opens`?

Several scenarios may require opening a package for reflection:

- Object-mapping frameworks needing to read or write private fields.
- Dependency injection frameworks needing to access non-public constructors or members.
- Serialization libraries needing to read an object's internal state.
- Frameworks creating proxies or processing metadata via reflection.
- Testing tools or internal utilities needing access to implementation details within a controlled scope.

Before adding `opens`, identify which package truly needs reflection and which module calls reflection. Open only the package containing the types to be processed. Do not open the entire API package or the whole module if the need is limited to one internal package.

For frameworks running from the classpath, framework code typically belongs to the unnamed module. A module descriptor cannot use the pseudo-name `ALL-UNNAMED` in the `to` list; you can configure opening permission at launch time with the `--add-opens` option if you need to support an application or library whose module descriptor cannot yet be modified.

## 7. How Do `open module` and `opens ... to` Differ?

Java allows declaring:

~~~java
open module com.example.model {
    exports com.example.model.api;
}
~~~

`open module` opens all packages of the module for deep reflection from other modules at runtime. It does not mean all packages are exported for regular Java code to import.

Comparison:

- `opens p to m;` opens only one package to one target module.
- `opens p;` opens one package to all modules.
- `open module m { ... }` opens all packages for reflection.

A module declaration that already has the `open` keyword cannot declare individual `opens` directives inside it. When per-package access control is needed, use a regular module and declare qualified `opens`. This helps the descriptor clearly express the scope of reflection permissions.

## 8. The `--add-opens` Option When Running an Application

If you cannot modify the module descriptor of the library or module owning a package, the Java launcher can add opening permissions at runtime:

~~~powershell
java --add-opens com.example.model/com.example.model.internal=com.example.inspector --module-path out -m com.example.inspector/com.example.inspector.Main
~~~

General syntax:

~~~text
--add-opens source-module/package=target-module
~~~

If the framework resides on the classpath, the target can be `ALL-UNNAMED`:

~~~powershell
java --add-opens com.example.model/com.example.model.internal=ALL-UNNAMED --module-path out -m com.example.inspector/com.example.inspector.Main
~~~

`--add-opens` is a launch-process configuration. It does not modify the module descriptor in the JAR and does not alter built artifacts. Therefore:

- Prefer declaring `opens ... to` in module descriptors controlled by the project.
- Use `--add-opens` when integrating an external component or when you cannot yet modify the module owning the package.
- Clearly document the module/package/target in deployment configuration so it can be audited and removed when no longer needed.
- Do not add broad global opens just to mask an undiagnosed reflection error.

## 9. Checking Open Status at Runtime

The `Module` API provides methods to inspect export/open status:

~~~java
Module modelModule = person.getClass().getModule();
Module inspectorModule = Main.class.getModule();

boolean opened = modelModule.isOpen(
        "com.example.model.internal",
        inspectorModule
);

System.out.println(opened);
~~~

With the qualified `opens` configuration in the example, the output is:

~~~text
true
~~~

`Module.isOpen(packageName, targetModule)` checks whether a package is open to the target module. You can use `Module.isExported(packageName, targetModule)` to check export permission. These two checks answer different questions.

When diagnosing reflection, check the exact module of the target class and the module of the caller. Do not look only at JAR names or package names, as those names do not fully determine JPMS access rights.

## 10. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| `trySetAccessible()` returns `false` | Package is not open to the reflecting module | Add qualified `opens package to target.module;` in the descriptor of the package-owning module |
| `setAccessible(true)` throws `InaccessibleObjectException` | JVM denied deep reflection across the module boundary | Check package and caller module; open the right package to the right target |
| Public class still cannot be imported | Package is not exported with `exports` | Export the API package if regular Java code access is needed |
| `opens` is present, but client fails to compile | `opens` does not grant import/compile-time access | Add `exports` for the needed API; keep `opens` separate for reflection |
| Framework is still blocked | Opened to the wrong target module name or wrong package | Identify the framework's actual module name and the package containing the reflected class |
| Used `artifactId` in `opens ... to` | Confused artifact coordinates with JPMS module names | Use the module name from the descriptor or `jar --describe-module` |
| Opened the entire module to fix one small error | Reflection scope is broader than needed | Use `opens package to target.module;` for the required package |
| Both `open module` and individual `opens` declared | Module descriptor syntax does not allow combining both | Choose either `open module` or a regular module with individual `opens` directives |

## 11. Design Checklist

- Identify the exact package containing the class/field requiring deep reflection.
- Identify the module name of the framework or module invoking reflection.
- Keep API packages used for compile-time access in `exports`.
- Use `opens package to target.module;` for internal packages needing selective reflection.
- Do not confuse module names with `artifactId`, project names, or JAR file names.
- Keep `requires` for module dependencies that source code genuinely needs to read; `opens` does not replace `requires`.
- Use `trySetAccessible()` when you need to handle an unopened case explicitly.
- Test both opened and unopened configurations to confirm reflection permissions behave properly.
- Only use `open module` when all packages truly need to be open for reflection.
- Only use `--add-opens` as an intentional runtime configuration when the descriptor of the package-owning module cannot be modified.

Qualified `opens` is JPMS's way of granting reflection permissions on a least-privilege basis. When a module descriptor exports API packages separately and opens implementation packages only to the frameworks that need them, the module preserves clear boundaries while still supporting reflection-based libraries.
