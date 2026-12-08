# `src/main/java` and Main Source Package Organization in a Maven Project

## 1. What is `src/main/java` and why does Maven need this structure?

In a Java project using Apache Maven, `src/main/java` is the **root directory of Java source code belonging to the main product** (main source root). The classes and interfaces here are compiled to produce the application or library that the project delivers.

Maven follows the **convention over configuration** principle: if the project follows the standard layout, there is no need to manually declare where to find Java sources in `pom.xml`. Maven resolves relative paths from **the directory containing the `pom.xml` of the current module**:

- `src/main/java`: main Java source code, e.g., `App.java`, `OrderService.java`.
- `src/main/resources`: main resources, e.g., configuration files and data that need to be on the classpath.
- `src/test/java`: test source code, separated from production source code.
- `src/test/resources`: resources used for testing.
- `target/classes`: compiled `.class` files from main Java code and copied main resources.
- `target/test-classes`: test `.class` files and test resources (after the corresponding build phases).
- `target/*.jar` or corresponding artifact: the output of the packaging step, depending on `packaging`.

`src/main/java` is a **relative path within the project tree**, not a Java package name. `src`, `main`, and `java` are merely part of the Maven directory convention; the actual package begins **underneath** `src/main/java`.

Example directory tree:

```text
catalog-demo/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── com/
│   │   │       └── example/
│   │   │           └── catalog/
│   │   │               ├── App.java
│   │   │               └── service/
│   │   │                   └── GreetingService.java
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
└── target/                     # Created by Maven after building
```

In this example, `App.java` has the package `com.example.catalog`, while `GreetingService.java` has the package `com.example.catalog.service`. The two packages are **two distinct namespaces**, even though one name is a prefix of the other.

## 2. How Does Maven Find Java Code and Produce Output?

For a project with `jar` packaging (or defaulting to `jar`), Maven binds plugin goals to the build lifecycle:

1. In the `process-resources` phase, Maven processes/copies resources from `src/main/resources` to `target/classes`.
2. In the `compile` phase, `maven-compiler-plugin` invokes the Java compiler to compile sources under `src/main/java` and generate `.class` files under `target/classes`.
3. In subsequent phases, Maven can compile tests under `src/test/java`, run tests, and package the deliverable.

For example, `src/main/java/com/example/catalog/App.java` contains the class `com.example.catalog.App`. The typical compiled file is:

```text
target/classes/com/example/catalog/App.class
```

When creating a standard JAR, the class entry path inside the JAR preserves the corresponding structure:

```text
com/example/catalog/App.class
```

Do not confuse source code with output: **edit code in `src/main/java`**, never edit `.class` files in `target/classes`; the `target` directory is regenerated and is typically ignored in Git.

Default source and output paths can be configured via `pom.xml`/plugins, but should only be changed when there is an actual requirement. Using the default layout helps tools, IDEs, and team members understand the same structure.

## 3. Rules for Mapping Java Packages to Directory Trees

The `package` declaration at the top of a file defines the namespace of a Java type:

```java
package com.example.catalog;
```

By standard convention, dots `.` in the package name map to directory levels starting from the **source root**:

| Declaration in source | File path from project root |
| --- | --- |
| `package com.example.catalog;` | `src/main/java/com/example/catalog/App.java` |
| `package com.example.catalog.service;` | `src/main/java/com/example/catalog/service/GreetingService.java` |
| `package com.example.catalog.model;` | `src/main/java/com/example/catalog/model/Item.java` |
| `package org.acme.billing.api;` | `src/main/java/org/acme/billing/api/BillingApi.java` |

The final filename must also obey Java rules: if a file declares a top-level `public class App`, the filename must be `App.java`, matching exact uppercase/lowercase. On case-sensitive filesystems, `app.java` and `App.java` are two different names.

**Valid project organization example:**

```text
src/main/java/com/example/catalog/service/GreetingService.java
```

```java
package com.example.catalog.service;

public class GreetingService {
}
```

**Incorrect project organization example (even though some manual compilation commands might accept a different location):**

```text
src/main/java/com/example/catalog/GreetingService.java
```

```java
package com.example.catalog.service;
```

A Java package is determined by the `package` statement, not inferred strictly from the file location as an absolute language rule. However, for Maven, IDEs, and source-lookup tools to behave consistently, **match the directory path to the package structure**. Do not declare every folder as a separate source root.

Also, avoid omitting the `package` statement: the class would belong to the **unnamed/default package**, which is hard to organize, hard to import from classes in named packages, and unsuitable for larger Java projects.

## 4. Choosing Package Names: Concise, Valid, and Maintainable

Java convention typically uses **reverse domain names** to reduce naming collisions:

- An organization owning `example.com` → illustrative prefix `com.example`.
- Catalog application → `com.example.catalog`.
- Business logic code → `com.example.catalog.service`.
- Data models → `com.example.catalog.model`.
- Public API → `com.example.catalog.api`.

Key conventions:

- Use lowercase for package segments, e.g., `com.example.order`; avoid `com.Example.Order`.
- Each segment must be a valid Java identifier; avoid hyphens (`order-service`), spaces, starting with digits, and Java keywords.
- Package names should reflect **ownership and business scope**, and do not need to include the names of every tool used.
- You can organize by feature (`catalog`, `customer`, `billing`) or by role (`service`, `repository`, `api`) depending on scale and architecture; keep the scheme consistent.
- Avoid dumping all classes into `com.example.util` or creating too many layers before clear boundaries exist.
- Avoid using reserved platform prefixes such as `java.*` for application code.

Do not confuse package names with Maven coordinates. `groupId`, `artifactId`, and `version` identify a **Maven artifact**, whereas the `package` statement defines a **Java namespace**. For instance, the artifact `com.example:catalog-demo:1.0.0` can contain the class `com.example.catalog.App`; `artifactId` does not have to match part of the package name.

## 5. Complete Java 17 Example: Two Packages in One Maven Module

Create a `catalog-demo` directory and save the **exact three files** below. The example requires no external libraries; it requires JDK 17+ and a compatible Apache Maven installation.

### 5.1. `pom.xml` at the Root Directory

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>catalog-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

`maven.compiler.release=17` instructs the compiler to emit bytecode and target APIs for Java 17; the Maven command itself must still run on a JDK that meets this requirement. The plugin version `3.14.1` is pinned here so the example is reproducible; it does not mean every project must always use that exact version. The `project.build.sourceEncoding` property sets the source encoding (UTF-8 in this example).

### 5.2. `src/main/java/com/example/catalog/service/GreetingService.java`

```java
package com.example.catalog.service;

public class GreetingService {
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

The class resides in package `com.example.catalog.service` and has a `public` method so code from another package can call it. This is a proper Java class that Maven will compile.

### 5.3. `src/main/java/com/example/catalog/App.java`

```java
package com.example.catalog;

import com.example.catalog.service.GreetingService;

public class App {
    public static void main(String[] args) {
        GreetingService service = new GreetingService();
        System.out.println(service.greet("Maven"));
    }
}
```

`App` is in a different package from `GreetingService`, so it uses `import` with the fully qualified name to reference the class. Java also allows writing `new com.example.catalog.service.GreetingService()` directly, but `import` keeps the code readable.

### 5.4. Compiling and Running

In a terminal inside the directory containing `pom.xml`:

```bash
mvn -B -ntp clean package
java -cp target/classes com.example.catalog.App
```

**Stdout of the second `java` command alone:**

```text
Hello, Maven!
```

The first `mvn` command also prints Maven logs; do not confuse those logs with the program's stdout. After compilation, you should see:

```text
target/classes/com/example/catalog/App.class
target/classes/com/example/catalog/service/GreetingService.class
```

An equivalent way to run after the `package` phase:

```bash
java -cp target/catalog-demo-1.0.0.jar com.example.catalog.App
```

Because the sample POM **does not declare `Main-Class` in the manifest**, `java -jar target/catalog-demo-1.0.0.jar` is not an appropriate run command for this example. Use `-cp` and the fully qualified class name as shown above.

If the project provides a Maven Wrapper, you can replace `mvn` with `./mvnw` (Linux/macOS) or `.\mvnw.cmd` (Windows), though not every Maven project includes a Wrapper.

## 6. Understanding `import`, Access Scope, and Subpackages

Classes in the **same package** can reference one another by their short names without an `import`. Classes in different packages normally require an `import` or the fully qualified class name.

Common misconception: `com.example.catalog` and `com.example.catalog.service` are **two independent packages**. The fact that the second package name begins with the first **does not mean** they share package-private access.

Example:

```java
package com.example.catalog.service;

class InternalFormatter {
    String normalize(String value) {
        return value.trim();
    }
}
```

`InternalFormatter` has no `public` modifier, and the `normalize` method is also package-private. A class in `com.example.catalog` cannot use them directly, even though both live under the `com/example/catalog` directory tree. This is a Java language rule, not a Maven-specific limitation.

Conversely, making every class `public` just for convenience can expose an unnecessarily wide API. When designing packages, decide which classes genuinely need to be public and which are implementation details internal to their package.

## 7. Distinguishing Main Code, Resources, and Test Code

`src/main/java` is solely for **main Java code**. Related content lives in other areas:

| Directory | Typical contents | Build role |
| --- | --- | --- |
| `src/main/java` | Application/library `.java` files | Compiled to `target/classes`, packaged according to artifact type |
| `src/main/resources` | `.properties`, `.xml`, text resources, templates | Copied/placed onto the main classpath, usually bundled in the JAR |
| `src/test/java` | Unit tests, integration-oriented test code depending on plugins | Compiled separately into `target/test-classes` |
| `src/test/resources` | Test data and test configuration | Placed onto the test classpath, normally excluded from the production JAR |
| `target/` | Compiled classes, reports, JARs, and intermediate files | Auto-generated output; not an editing source |

For example, `src/main/resources/com/example/catalog/messages.properties` is copied to `target/classes/com/example/catalog/messages.properties`. Code can load resources from the classpath rather than relying on absolute developer machine paths.

Tests for `GreetingService` usually reside at:

```text
src/test/java/com/example/catalog/service/GreetingServiceTest.java
```

It can declare the same package `com.example.catalog.service` for easy correspondence, while still remaining in the **test source root**; sharing a package name does not automatically make test code part of production code. Test frameworks like JUnit require appropriate test dependencies and plugins; the example above does not claim to include a complete test suite.

## 8. Organizing Multiple Packages as a Project Grows

Not every project is forced into a single fixed layout. For example, within a catalog application scope:

```text
src/main/java/com/example/catalog/
├── api/
│   └── CatalogApi.java
├── model/
│   └── Item.java
├── service/
│   └── CatalogService.java
└── persistence/
    └── ItemRepository.java
```

Splitting by role helps quickly locate APIs, models, business logic, and persistence. For an application with many independent features, you can also split by feature:

```text
src/main/java/com/example/shop/
├── catalog/
│   ├── CatalogService.java
│   └── Item.java
├── ordering/
│   ├── OrderService.java
│   └── Order.java
└── customer/
    └── CustomerService.java
```

The class names above **are solely organizational illustrations**, not an independently compilable program. Do not confuse a neat directory structure with module boundaries or dependency enforcement: Java packages are namespaces/access boundaries; **Maven modules** are defined by `pom.xml` and module/dependency relationships. Dependency design still has to be managed through code, APIs, and Maven dependencies.

In a **multi-module Maven project**, each standard Java module has its own `pom.xml` and **its own `src/main/java`**:

```text
shop-parent/
├── pom.xml                       # aggregator POM, typically packaging=pom
├── catalog-service/
│   ├── pom.xml
│   └── src/main/java/...
└── ordering-service/
    ├── pom.xml
    └── src/main/java/...
```

Placing code under `shop-parent/src/main/java` does not automatically make it belong to both child modules. Similarly, two different modules having packages with the same name does not cause Maven to create a dependency between them.

## 9. Safely Renaming Packages and Moving Sources

When changing `com.example.catalog.service` to `com.example.catalog.application`, you must update **both the source path and the `package` declaration**, then fix all corresponding `import` statements and references. If using an IDE, prefer **Refactor > Move/Rename** operations that update references automatically.

A sensible maintenance workflow:

1. Identify the current package and all references to the class, including tests.
2. Move the `.java` file to the directory corresponding to the new package.
3. Update `package`, `import`, and any fully qualified class name strings used in configuration or reflection if present.
4. Check related classpath resources and tests in `src/test/java`.
5. Run `mvn clean verify` (or the corresponding Wrapper); review compiler/test errors before committing.

Do not move source code into `target` to fix path errors; Maven can delete `target` during `clean`. Never edit `.class` files after building.

## 10. Common Errors and How to Diagnose Them

| Symptom | What to check | How to fix |
| --- | --- | --- |
| `No sources to compile` | Files are outside `src/main/java`, Maven is running against a different POM/module, or the source root is misconfigured. | Place sources in the module's proper root and run `mvn compile` from the right POM. |
| `package ... does not exist` | Misspelled import, file is in another package, missing dependency, or source is in an undeclared module. | Match `package`/`import`, check Maven dependencies and source paths. |
| `cannot find symbol` | Wrong class/method name, missing import, class not compiled yet, or missing dependency. | Read the specific error, check exact casing and `public` visibility. |
| `class App is public, should be declared in a file named App.java` | Filename and top-level public class name do not match. | Rename the file to `App.java`. |
| `Could not find or load main class` | Class name is missing the package or classpath is wrong. | Run `java -cp target/classes com.example.catalog.App` after `mvn compile`. |
| `java -jar ...` reports no main manifest attribute | The JAR has no `Main-Class` configured. | For this example, use `java -cp ... com.example.catalog.App`; configure the manifest when an executable JAR is needed. |
| Tests cannot find main code | Test/production sources placed in wrong roots; build/IDE out of sync. | Verify `src/test/java`, `src/main/java`, and re-run the appropriate lifecycle. |
| Code lost after `mvn clean` | Accidentally placed or edited code inside `target`. | Move canonical sources into `src/main/java` and track them with Git. |
| Subpackage cannot access package-private members | Treating a subpackage as the same package as its parent package. | Expose the required `public` API or intentionally reorganize the code. |

If a build fails, read **the first relevant Maven/Java error** and the reported file path. Clearing caches or making sweeping POM changes usually does not fix package or source root errors.

## 11. Self-Check Checklist

After creating or modifying a Maven module, verify:

- `pom.xml` is at the root of the module being built; Maven is being run from the right directory.
- Main Java code is under `src/main/java`, resources under `src/main/resources`, tests under `src/test/java`.
- Every Java file has a `package` matching its directory structure and a filename matching its top-level public class.
- When referencing classes from another package, `import` statements are accurate and access modifiers permit access.
- Package names are lowercase and reflect useful boundaries; not confused with `groupId`/`artifactId`.
- `mvn clean compile` or `mvn clean verify` runs with the proper JDK; `target/classes` is generated and not manually edited.
- In a multi-module project, each source belongs to the correct module and inter-module dependencies are explicitly declared.

**Key takeaway:** `src/main/java` tells Maven **which sources belong to the main application/library**; the `package` statement tells Java **which namespace a class belongs to**. Combining both conventions yields a project that is easy to compile, import, test, package, and maintain.

## Official References

- [Apache Maven — Introduction to the Standard Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout)
- [Apache Maven — Getting Started Guide](https://maven.apache.org/guides/getting-started/)
- [Apache Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Oracle — Naming a Package](https://docs.oracle.com/javase/tutorial/java/package/namingpkgs.html)
