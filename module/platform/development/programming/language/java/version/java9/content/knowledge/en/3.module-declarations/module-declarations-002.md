# Module Naming Rules and Directory Layout in Java (JPMS)

The Java Platform Module System (JPMS) was introduced in Java 9 and remains the standard module mechanism of current JDKs. A named module is declared via a `module-info.java` file; the name in this declaration is the identifier other modules use in `requires` and Java tools use when resolving modules. Therefore, module names and directory structures need to be clear, stable, and consistent.

## 1. Distinguishing modules, packages, and build tool modules

| Concept | Role | Example |
|---|---|---|
| JPMS module | A group of packages with dependency and access boundaries declared in `module-info.java`. | `com.acme.catalog.api` |
| Java package | A namespace containing classes/interfaces; package names map to subdirectories. | `com.acme.catalog.api.Book` |
| Maven/Gradle subproject | A configuration and build unit in a multi-project build. | `catalog-api`, `:catalog-api` |

The three concepts can be related, but they are not identical. A Maven artifact can have `artifactId` `catalog-api`, a project directory named `catalog-api`, while the JPMS module can be named `com.acme.catalog.api`. The JPMS name is declared in `module-info.java`; directory names, project names, and JAR names do not automatically determine it. A subproject only becomes a named module when its output contains a valid module descriptor.

## 2. JPMS module naming rules

### Syntax and choosing a name

A module name is an identifier consisting of one or more components separated by dots. Each component must be a valid Java identifier. For example:

```java
module com.acme.catalog.api {
    exports com.acme.catalog.api;
}
```

The JLS recommends that a module name correspond to the main package name exported by the module. If a module does not have a single primary exported package, start the name with the reverse form of the Internet domain associated with the organization or author. The reverse-DNS convention reduces name collisions between independent libraries:

- `com.acme.catalog.api` — the API of the catalog system belonging to `acme.com`.
- `com.acme.catalog.persistence` — the persistence layer if separated into its own module.
- `org.example.reporting` — a reporting module from an organization using the `example.org` domain.

### Rules to follow

1. **Use lowercase for name components.** Package and module names typically use lowercase; class/interface names use `UpperCamelCase`. For example, `com.acme.orders.api` and `OrderService`.
2. **Choose unique and meaningful names.** Prefer reverse-DNS followed by the product or responsibility name. Avoid overly generic names such as `common`, `utils`, or `core` if they are not sufficiently distinct within the system.
3. **Do not use `java` as the first component.** Package/module names starting with `java` are reserved for the Java SE platform. Application modules should use the organization's namespace, such as `com.acme...` or `org.example...`.
4. **Do not use hyphens, spaces, or path separators.** Dots separate name components; `com.acme.order-service` is not a valid module name. Use `com.acme.order_service` or, better yet, a concise component name without underscores.
5. **Normalize domain-derived components when needed.** If a component contains a hyphen or invalid character, replace it with an underscore; if it collides with a Java keyword, append or add an underscore; if it starts with a digit, prepend an underscore. For example, the domain `my-company.example` can yield the prefix `example.my_company`.
6. **Keep module names stable and do not embed release versions in the name.** Avoid names like `com.acme.catalog.v2` solely to indicate a release. Manage versions in build configuration and artifact versions; the module name should continue describing its API or responsibility.
7. **Name along responsibility boundaries.** Split modules when there are clear API, access, dependency, or release lifecycle boundaries. Do not create many small modules merely to split directories.

A module name is not required to match the directory name containing its source code. Naming the directory after the module is a helpful convention when using `javac --module-source-path`, while build tools can organize source roots using their own structures.

## 3. Package naming rules and directory mapping

Packages should use lowercase and typically start with the same reverse-DNS namespace as the module. Each component after a dot corresponds to a subdirectory. For example:

| Package declaration | Path under source root |
|---|---|
| `com.acme.catalog` | `com/acme/catalog/` |
| `com.acme.catalog.api` | `com/acme/catalog/api/` |
| `com.acme.catalog.internal` | `com/acme/catalog/internal/` |

If a file declares `package com.acme.catalog.api;`, the file `Book.java` should reside at `com/acme/catalog/api/Book.java` under the source root. Directory names must match the package name exactly, including uppercase/lowercase; this is especially important when a project runs on case-sensitive operating systems.

Do not place classes of a named module in the default package. Likewise, do not share the exact same full package across multiple named modules in the same application/module layer; such a layout creates a split package and causes errors or conflicts when JPMS resolves modules.

Subpackages are independent packages. Exporting `com.acme.catalog.api` does not automatically export `com.acme.catalog.api.internal` or other subpackages. Explicitly declare which packages form the public API.

## 4. Source structure for multiple JPMS modules

With `javac`, a straightforward organization is placing each module in a separate directory under a module source root. The directory name typically matches the module name, containing `module-info.java` and the package directory tree:

```text
workspace/
├── src/
│   ├── com.acme.greeting/
│   │   ├── module-info.java
│   │   └── com/acme/greeting/GreetingService.java
│   └── com.acme.app/
│       ├── module-info.java
│       └── com/acme/app/Main.java
└── out/
```

`module-info.java` resides at the module source root, at the same level as the first package directory; do not place it inside `com/acme/...`. This file declares the module name and required packages/dependencies. Placing module directories this way in the example is a convention for the module source hierarchy, not a requirement that every Java project must have directories named identically to the modules.

**Module `com.acme.greeting` — `src/com.acme.greeting/module-info.java`:**

```java
module com.acme.greeting {
    exports com.acme.greeting;
}
```

**Exported package — `src/com.acme.greeting/com/acme/greeting/GreetingService.java`:**

```java
package com.acme.greeting;

public final class GreetingService {
    public String message() {
        return "Hello from JPMS";
    }
}
```

**Application module — `src/com.acme.app/module-info.java`:**

```java
module com.acme.app {
    requires com.acme.greeting;
}
```

**Runnable class — `src/com.acme.app/com/acme/app/Main.java`:**

```java
package com.acme.app;

import com.acme.greeting.GreetingService;

public class Main {
    public static void main(String[] args) {
        System.out.println(new GreetingService().message());
    }
}
```

Run the following commands from the `workspace/` directory using JDK 17 or later:

```shell
javac --module-source-path src -d out -m com.acme.greeting,com.acme.app
java --module-path out -m com.acme.app/com.acme.app.Main
```

Stdout output:

```text
Hello from JPMS
```

`--module-source-path` specifies the location of the modules' source code; `-d out` specifies the output directory; `-m` selects the modules to compile. At runtime, `--module-path out` provides the compiled modules and `-m module/class` specifies the module and main class. The `out/` directory is a build product, not source code.

## 5. Project layout with Maven and Gradle

Maven and Gradle typically place source code in `src/main/java`, resources in `src/main/resources`, and tests in `src/test/java` and `src/test/resources`. For a subproject producing a named module, place `module-info.java` directly in `src/main/java`, with packages underneath:

```text
catalog-platform/
├── pom.xml
├── catalog-api/
│   ├── pom.xml
│   └── src/
│       ├── main/
│       │   ├── java/
│       │   │   ├── module-info.java
│       │   │   └── com/acme/catalog/api/
│       │   └── resources/
│       └── test/
│           ├── java/
│           └── resources/
└── catalog-app/
    ├── pom.xml
    └── src/
        └── main/
            └── java/
                ├── module-info.java
                └── com/acme/catalog/app/
```

In the Maven example, the root `pom.xml` can declare the subprojects; each subproject has its own `pom.xml`. With Gradle, the corresponding root file is typically `settings.gradle.kts`, and each subproject has a `build.gradle.kts`. The source structure of each subproject still follows the `src/main/java` and `src/test/java` conventions.

Do not confuse the subproject name with the JPMS module name: `catalog-api` may be the directory name and `artifactId`, while `module-info.java` declares `com.acme.catalog.api`. If a subproject has no module descriptor, merely being a Maven/Gradle subproject does not make it a named module.

Maven's `target/` directory and Gradle's `build/` directory contain build-tool-generated outputs. Do not manually place source code in these directories and do not commit `.class` files or build outputs into the source tree.

## 6. Organizing packages by API and implementation

Within a module, group packages by responsibility and keep the public API small and stable. For example:

```text
com.acme.catalog.api/          # public data types and services
com.acme.catalog.application/  # use case orchestration
com.acme.catalog.persistence/  # persistence implementation
com.acme.catalog.internal/     # internal details
```

In `module-info.java`, `exports` exposes packages to other modules; only export packages that module consumers actually need. Implementation or `internal` packages are usually not exported. Use `opens` when a library needs deep reflection access to a package at runtime; open only the exact packages and target modules needed. Do not use `open module` for the whole module without a specific requirement.

For example, if the primary API is `com.acme.catalog.api`, the module can declare:

```java
module com.acme.catalog.api {
    exports com.acme.catalog.api;
}
```

`exports` takes a package name; `requires` takes a module name. Mixing up these two kinds of names is a common configuration error. Placing classes in a directory named `internal` does not automatically make the package internal; access boundaries are enforced by the module descriptor.

## 7. Common organizational mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Placing `module-info.java` inside a package directory. | Tools fail to recognize the module source root properly. | Move the file to the root of the source set/module. |
| Package name does not match directory path. | Compiler cannot find or properly classify sources. | Synchronize `package` with each directory from the source root. |
| Using `-` in a module name. | The name is not a valid sequence of Java identifiers. | Use dots between components and valid component identifiers. |
| Placing an application module under the `java.*` namespace. | Violates the namespace reserved for Java SE. | Use the organization's reverse-DNS namespace. |
| Assuming exporting a parent package exports subpackages. | Other modules cannot access subpackages. | Export each package that needs to be public individually. |
| Splitting one package across multiple named modules. | Causes split package errors during module resolution. | Consolidate the entire package into one module or adjust package boundaries. |
| Relying solely on directory name or `artifactId` to determine JPMS name. | `requires` points to the wrong module. | Read the name in `module-info.java` or the artifact's descriptor. |
| Placing classes in the default package inside a named module. | Incompatible with the package structure of a named module. | Declare a named package and create the matching directory tree. |

## 8. Pre-completion checklist

- Module names are dot-separated Java identifiers, written in lowercase, with a sufficiently unique namespace.
- The first component of the name is not `java`; the module name does not contain a release version.
- The module name matches the primary exported package or uses reverse-DNS when there is no primary exported package.
- Every named module has `module-info.java` at the module source root.
- Package directory paths match the `package` declarations in source code exactly.
- `requires` references module names; `exports` and `opens` reference package names.
- The same package is not shared across named modules, and subpackages do not rely on parent package exports.
- Sources, tests, resources, and build outputs reside in the proper build-tool directories.

## References

- [Java Language Specification — Names, Package Names and Module Names (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-6.html)
- [The `javac` Command — Arrangement of Source Code and Module Source Path (JDK 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [Maven — Introduction to the Standard Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout.html)
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html)
