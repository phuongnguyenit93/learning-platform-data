# Selectively Exporting Packages with `exports ... to`

## 1. Role of Qualified Exports in JPMS

The Java Platform Module System (JPMS), introduced in Java 9, allows a module to publish the packages that form its API. Only packages declared as exported can be used by other modules through standard access mechanisms.

The directive **exports package to moduleA, moduleB** is called a *qualified export*. It exposes a package to a specified list of modules. This is a way to design access boundaries when a library wants to share an API only with a specific set of collaborating modules while keeping internal packages out of reach.

Example:

~~~java
module com.acme.catalog {
    exports com.acme.catalog.api to com.acme.report;
}
~~~

In this example, the package **com.acme.catalog.api** is exported to the module **com.acme.report**. Other modules, even if they can read **com.acme.catalog**, are not permitted to access this package through Java access rules unless they are included in the export list.

Qualified exports remain a standard JPMS feature in modern Java versions. They are well suited when modules within the same application need to share an API with clearly defined boundaries.

## 2. Syntax and Semantics

Syntax in **module-info.java**:

~~~java
module module.name {
    exports package.name to target.module.one, target.module.two;
}
~~~

Components:

- **package.name** is a package belonging to the module declaring the directive.
- **target.module.one**, **target.module.two** are the names of modules receiving access. These names must match the module names declared in the recipients' module descriptors.
- One or more target modules can be listed, separated by commas.
- A semicolon terminates the directive.

Example of exporting to multiple modules:

~~~java
module com.acme.catalog {
    exports com.acme.catalog.api
        to com.acme.report, com.acme.admin;
}
~~~

The API package in this example can be used by both **com.acme.report** and **com.acme.admin**. Other modules do not gain access to that package merely by declaring a dependency on **com.acme.catalog**.

Key rules to remember:

1. The directive must reside in the **module-info.java** of the module that owns the package.
2. The package name must match the package in source code, and that package must belong to the declaring module.
3. Target module names are JPMS module names, not package names, class names, or JAR file names.
4. The export applies to the entire named package. It does not automatically apply to subpackages.
5. A qualified export exposes public types in the package. Java's `public`, `protected`, package-private, and `private` access rules still apply as usual.
6. You cannot use an `exports` directive to select only an individual class within a package. If you need to expose a small set of classes, design the API as a separate package or use a public facade.

For example, the following declaration exports only the package **com.acme.catalog.api**:

~~~java
module com.acme.catalog {
    exports com.acme.catalog.api to com.acme.report;
}
~~~

The package **com.acme.catalog.api.internal** is not exported by the declaration above. A subpackage is an independent package in Java.

## 3. `exports` and `requires` Solve Two Different Problems

For a client module to use a package that has been qualified-exported, two conditions must hold simultaneously:

- The client module must read the API-providing module. Typically, the client declares **requires** for the provider module.
- The provider module must export that package specifically to the client module.

Example:

~~~java
module com.acme.report {
    requires com.acme.catalog;
}
~~~

The **requires** declaration creates a readability relationship: module `report` can read module `catalog`. It does not automatically grant access to all packages of `catalog`.

Conversely, declaring **exports ... to com.acme.report** allows `report` to access the exported package, but it does not automatically create a readability relationship. Without **requires**, module `report` still cannot use module `catalog` in the standard way.

These directives can be distinguished as follows:

| Directive | Responsibility |
|---|---|
| **requires M** | Declares that the current module depends on and can read module M. |
| **exports p** | Exports package p to every module that reads the current module. |
| **exports p to M** | Exports package p only to the listed target modules that read the current module. |
| **opens p to M** | Grants module M deep reflective access to package p at runtime. |

**exports** serves standard API access in Java code. It does not allow frameworks to use reflection to arbitrarily access private members in a package. When a framework genuinely needs deep reflection, the module must consider an appropriate **opens** directive.

## 4. Complete Example with Two Modules

Let us create a library module `catalog` and an application module `report`. The library exposes its API package only to `report`.

Directory structure:

~~~text
project/
├── src/
│   ├── com.acme.catalog/
│   │   ├── module-info.java
│   │   └── com/acme/catalog/api/Catalog.java
│   └── com.acme.report/
│       ├── module-info.java
│       └── com/acme/report/Main.java
~~~

### 4.1. API Provider Module

File **src/com.acme.catalog/module-info.java**:

~~~java
module com.acme.catalog {
    exports com.acme.catalog.api to com.acme.report;
}
~~~

File **src/com.acme.catalog/com/acme/catalog/api/Catalog.java**:

~~~java
package com.acme.catalog.api;

public final class Catalog {
    public String name() {
        return "Java modules";
    }
}
~~~

The `Catalog` class is the public API that module `catalog` wants to provide to `report`.

### 4.2. API Consumer Module

File **src/com.acme.report/module-info.java**:

~~~java
module com.acme.report {
    requires com.acme.catalog;
}
~~~

File **src/com.acme.report/com/acme/report/Main.java**:

~~~java
package com.acme.report;

import com.acme.catalog.api.Catalog;

public class Main {
    public static void main(String[] args) {
        Catalog catalog = new Catalog();
        System.out.println(catalog.name());
    }
}
~~~

`report` declares `requires` to read `catalog`. The package **com.acme.catalog.api** is exported by `catalog` specifically to `report`, so importing and using the `Catalog` class is valid.

### 4.3. Compiling and Running

Run the following commands from the **project** directory using JDK 17 or later:

~~~bash
javac --module-source-path src -d out -m com.acme.catalog,com.acme.report
java --module-path out -m com.acme.report/com.acme.report.Main
~~~

The first command compiles both modules from the module source path and places the output into the **out** directory. The second command runs the `Main` class in module `report`, using **out** as the module path.

Output:

~~~text
Java modules
~~~

This example demonstrates both sides of the access boundary: `catalog` exposes its API package to `report` using qualified exports, while `report` declares `requires` to read `catalog`.

## 5. What Happens to a Module Not in the List?

Suppose there is another module **com.acme.analytics**:

~~~java
module com.acme.analytics {
    requires com.acme.catalog;
}
~~~

Module `analytics` reads `catalog`, but `catalog` exports **com.acme.catalog.api** only to **com.acme.report**. If `analytics` imports **com.acme.catalog.api.Catalog**, the compiler will reject it because the package is not exported to `analytics`.

To allow `analytics` to use that API, this module must be added to the target list:

~~~java
module com.acme.catalog {
    exports com.acme.catalog.api
        to com.acme.report, com.acme.analytics;
}
~~~

Adding it must be an intentional API design decision: whether `analytics` should truly be allowed to depend on this package.

## 6. Distinguishing Qualified Exports from `opens`

The two directives have different purposes:

- **exports p to M** allows module M to access public types in package p according to standard Java rules. It serves API usage between modules.
- **opens p to M** allows module M deep reflective access to package p at runtime, including non-public members when reflective access conditions are met.
- **opens** does not make a package an API that can be directly imported in a client module's source code.
- **exports** also does not mean the package is opened for deep reflection.

For example, a library can export its API package to an application module while opening its model package only to a framework module that requires reflection:

~~~java
module com.acme.catalog {
    exports com.acme.catalog.api to com.acme.report;
    opens com.acme.catalog.model to com.acme.serializer;
}
~~~

Only use **opens** when there is an actual need for reflection. Do not open packages unnecessarily, as doing so weakens module encapsulation.

## 7. Designing Package Boundaries

Qualified exports are most useful when packages are organized along clear API boundaries.

- Keep stable APIs in packages such as **com.acme.catalog.api**.
- Place implementations and internal details in separate packages, such as **com.acme.catalog.internal**.
- Only add a module to the target list when that module genuinely needs to depend on the API.
- If multiple modules need the same API, list those modules explicitly in the directive.
- When you need to limit the set of visible classes, split classes into packages by responsibility rather than exporting a package that mixes API and implementation.
- Keep module names consistent across the module descriptor, build configuration, and module path.

Qualified exports are a module-level encapsulation and access control mechanism. They help the compiler and runtime enforce JPMS API boundaries, but they are not a security sandbox to isolate malicious code or replace OS-level protections.

## 8. Common Errors and How to Handle Them

| Symptom | Cause to Check |
|---|---|
| Package is not visible | The package is not exported to the calling module, or the client module has not declared `requires`. |
| Client module cannot import a public class | Check the package name, target module name, and qualified exports declaration. |
| A subpackage is still inaccessible | `exports` does not apply automatically to subpackages. Declare a separate export if it is an API that must be exposed. |
| Another module has `requires` but still cannot access the package | Readability and `exports` are two independent conditions. `requires` does not open all packages. |
| Reflection encounters an access error | Check the deep reflection requirement and declare `opens` on the right package for the framework module. |
| Module is missing from the target list | Add that module only if the design permits it to use the API. |

When encountering an access error, check in this order: module name, `requires` relationship, package name, qualified exports list, and finally reflection requirements. This checklist helps pinpoint the exact missing edge in the module graph.

## 9. When Should You Use `exports ... to`?

Use qualified exports when a package is an intentionally shared API among specific modules, for example:

- A core module providing an API to a designated adapter module.
- An internal library sharing a contract package with specific modules in the same application.
- A platform module allowing a group of integration modules to use an API without exposing that package to the entire module graph.

If a package is genuinely a public API for every module that reads the current module, using **exports package** without a target list is more appropriate. If it only needs to be shared with a specific group of modules, **exports package to ...** expresses that intent accurately.

The core principle is separating readability, exporting, and reflection: **requires** enables reading a module, **exports ... to** restricts which modules may use a package's public API, and **opens ... to** serves deep reflection at runtime. These are three distinct tools for building clear access boundaries in modern JPMS.
