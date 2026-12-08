# Choosing Coordinates, Package, and Version for a New Maven Project

## 1. Objective: Naming Correctly Before Writing Code

When starting a Maven project, initial names are not merely cosmetic. They determine how Maven identifies the artifact, the packaged filename, where the artifact resides in repositories, and how Java code is organized. Changing a name after a project already has consumers can break imports, dependencies, or release pipelines.

After this lesson, you will be able to:

- Choose **Maven coordinates** consisting of `groupId`, `artifactId`, and `version` for a new project.
- Distinguish a **Java package** (`package vn.acme.training.orders;`) from **Maven packaging** (`<packaging>jar</packaging>`).
- Keep package names, source directories, and Java classes aligned.
- Decide when to use `-SNAPSHOT` and when to create a release version.
- Write a small `pom.xml`, build a JAR with Maven, and verify your naming choices yourself.

Running example: a hypothetical team **Acme** wants to build a console order-management application using Java 17. This is an illustrative name; for a real project, use a namespace authorized by your organization.

## 2. Five Concepts That Are Easy to Confuse

| Element | Project example | Practical meaning |
| --- | --- | --- |
| `groupId` | `vn.acme.training` | Namespace of the group/organization publishing the artifact. |
| `artifactId` | `order-console` | Unique name of the artifact within the group. |
| `version` | `0.1.0-SNAPSHOT` | Version of the artifact being produced or consumed. |
| **Java package** | `vn.acme.training.orders` | Namespace of Java classes; appears in the `package` declaration and source path. |
| **Maven packaging** | `jar` | Artifact type and default lifecycle bindings during packaging. |

The first three values form the **GAV** (*Group, Artifact, Version*):

```text
vn.acme.training:order-console:0.1.0-SNAPSHOT
       groupId       artifactId         version
```

GAV is the shorthand used when identifying a dependency. To distinguish different packaging variants, Maven also uses `type` (usually `jar`) and sometimes `classifier`. Most common library dependencies use `groupId`, `artifactId`, `version`, and the default type `jar`.

Crucially: **`groupId` is not a Java class's `package`**, **`artifactId` is not the `main` class name**, and **the artifact `version` is not the JDK or Maven version**. They can be named consistently for clarity, but they serve different purposes.

## 3. Choosing `groupId`: Who Owns the Namespace?

`groupId` groups artifacts by organization, project, or product. The common convention is to reverse the segments of a domain you control:

```text
Domain managed by organization: training.acme.vn
Suggested namespace:            vn.acme.training
```

Examples of appropriate choices:

- A company owns the `vn.acme` namespace and creates a project for training: `vn.acme.training`.
- A team already shares `com.company.platform`: a new module continues using that namespace if approved by the team.
- A personal project with its own domain: derive a namespace from that domain, or follow the rules of the repository where you intend to publish.

**Note:** `vn.acme.training` is only a hypothetical example. Domain/namespace ownership must reflect reality; arbitrarily putting `org.apache.maven` or `com.google` does not make you the owner of that namespace. Public repositories may require namespace verification before publishing. A POM can use any `groupId` in a local build, but doing so **does not grant public publishing rights** under that `groupId`.

Practical criteria:

1. Use a stable namespace with clear ownership.
2. Be consistent with lowercase letters and dot-separated segments.
3. Do not embed versions, dates, or environment names (`dev`, `prod`) into `groupId` just to distinguish individual builds; those have separate mechanisms.
4. Do not change `groupId` casually once other projects reference the artifact: changing it forces consumers to update dependency coordinates.

`groupId` may share a prefix with the Java package to make source code easy to locate, but **Maven does not require** the two values to be identical. Avoid hyphens in segments that you also plan to reuse as Java package segments, because Java packages do not allow `-`.

## 4. Choosing `artifactId`: What Artifact Does the Project Produce?

`artifactId` is the identifier of the artifact inside `groupId`. It usually reflects the **function** or **role** of the module, rather than the company name.

| Purpose | Suggested `artifactId` | Why |
| --- | --- | --- |
| Console app for handling orders | `order-console` | Short, clearly indicates scope and execution form. |
| Order business rules library | `order-core` | Distinguishes a reusable library from an application. |
| Database connection adapter | `order-persistence` | Describes the module's technical responsibility. |
| Order service API | `order-api` | Clearly identifies contracts/API. |

Good convention for a new project: lowercase, words separated by hyphens, no spaces or special characters, and specific enough to distinguish from sibling modules in the same group. Maven does not enforce a single naming style for every `artifactId`; the goal is consistency and maintainability.

In the example:

```xml
<groupId>vn.acme.training</groupId>
<artifactId>order-console</artifactId>
```

This `artifactId` affects the default JAR filename:

```text
target/order-console-0.1.0-SNAPSHOT.jar
```

The default filename is formed from `artifactId` and `version`. You can customize `<finalName>` inside `<build>`, but **changing the output filename does not change the GAV** Maven uses to identify the artifact.

Further distinctions:

- `<name>Order Console</name>`: a human-readable descriptive name that may contain spaces, used for reports and project sites; it **does not replace** `artifactId`.
- `<description>...`: descriptive prose; does not change coordinates.
- Java class `App` or `OrderApplication`: a Java class name; does not need to match `artifactId`.

## 5. Choosing the Java `package`: Which Namespace Does the Source Code Belong To?

Java's `package` keyword organizes classes and prevents naming conflicts. For this example, choose the base package:

```java
package vn.acme.training.orders;
```

A file with that package should be placed at:

```text
src/main/java/vn/acme/training/orders/App.java
```

Matching the directory path to the package structure helps Maven and IDEs locate source files according to convention. The filename for `public class App` must be `App.java`.

Java package naming rules:

- Use lowercase segments separated by dots: `vn.acme.training.orders`.
- Each segment must be a **valid Java identifier**: no hyphens, spaces, or leading digits. Avoid Java keywords (`class`, `package`, `int`, etc.).
- Prefer names derived from an organization-owned domain/namespace to reduce collisions.
- Name packages by **source responsibility domain**, rather than copying `artifactId` verbatim. `order-console` is a valid Maven `artifactId`, whereas `package vn.acme.training.order-console;` is **invalid** Java syntax.
- When splitting subpackages, you can use `vn.acme.training.orders.service`, `...model`, `...cli` as needed. Very small projects do not need many empty layers upfront.

One project can contain multiple Java packages. Conversely, multiple Maven modules can have related Java packages. Therefore, **one Maven artifact does not equate to exactly one Java package**. Java packages are used in `import` statements, *fully qualified class names*, and Java access control.

For example, two classes with the same simple name in different packages still have distinct identities:

```text
vn.acme.training.orders.App
vn.acme.training.billing.App
```

You change a Java package when source responsibilities shift or when reorganizing an API. For a published library, changing a public package can force consumers to update `import` statements and source code. Changing `groupId`/`artifactId` in the POM alone does not automatically refactor class packages.

## 6. Choosing `packaging`: What Output Type Should Maven Produce?

In a Maven POM, `packaging` answers "what kind of artifact is this project built into?". It is **not** Java's `package` keyword:

| `<packaging>` | Used for | Output / Role |
| --- | --- | --- |
| `jar` | Java libraries, console apps, or a JAR-packaged JVM module | Creates a `.jar` file, using default JAR-related goals. |
| `war` | Traditional WAR-structured web applications | Creates a `.war` file, with WAR-specific bindings. |
| `pom` | Parent POMs, aggregator POMs, BOMs | Primarily holds metadata/configuration; does not build a JAR of Java code by default. |

If `<packaging>` is omitted, Maven defaults to `jar`. For a first console application, declaring `<packaging>jar</packaging>` explicitly makes the choice visible to learners. Additional packaging types may be provided by plugins; do not assume Maven supports arbitrary strings.

**A JAR is not automatically runnable via `java -jar`.** It needs an entry point in the manifest (such as `Main-Class`), and an application with external runtime dependencies also needs an appropriate way to provide the classpath or packaging. In the example below, we configure the Maven JAR Plugin to add `Main-Class`; the application class only uses the JDK, so it can run directly.

## 7. Choosing `version`: Development Build or Release?

`version` identifies a specific version of an artifact: the same `groupId` and `artifactId` with a different `version` are **two distinct coordinates**. Maven does not interpret the application version as a Java compilation setting.

For a new project, a readable convention is `MAJOR.MINOR.PATCH`:

| Example | Meaning under team convention |
| --- | --- |
| `0.1.0-SNAPSHOT` | Initial development build changing frequently. |
| `0.1.0` | Stable `0.1.0` build according to the team's commitment level. |
| `0.1.1` | Compatible bug-fix release per team convention. |
| `0.2.0` | Feature-addition release per team convention. |
| `1.0.0` | Stable API/product milestone decided by the team. |
| `2.0.0` | Typically indicates breaking changes if the team follows Semantic Versioning. |

**This is a versioning policy chosen by the team, not a rule enforced automatically by Maven.** Maven allows many version/qualifier formats and has its own version comparison rules. Do not assume Maven automatically checks whether a change breaks API compatibility.

### How Does a Snapshot Differ from a Release?

`0.1.0-SNAPSHOT` is an in-development version: a snapshot-enabled repository can store successive builds of the same logical version and update metadata to select the appropriate one. In remote repositories, snapshots are often tagged with timestamps/build numbers to manage repeated publications. Consequently, resolving a snapshot can yield different artifacts over time depending on update policies.

`0.1.0` (without `-SNAPSHOT`) is normally treated as a release. Good practice is to **keep releases immutable**: when you need to fix something, increment the version and publish a new artifact.

A simple strategy for your first project:

1. While prototyping and changing code continuously: `0.1.0-SNAPSHOT`.
2. When ready to freeze a milestone for testing or distribution: build, test, and release `0.1.0` (non-snapshot).
3. For subsequent changes: move to `0.1.1-SNAPSHOT` or `0.2.0-SNAPSHOT` per policy; do not repeatedly overwrite an old release.
4. If the module is already a dependency of another team, communicate version changes clearly and agree on compatibility rules.

Do not confuse the artifact `version` with the following three things:

- `mvn -version` shows the **Maven version** and the JDK running Maven.
- `<maven.compiler.release>17</maven.compiler.release>` specifies the **Java API/bytecode level** compiled (requires a compatible JDK).
- `<modelVersion>4.0.0</modelVersion>` is the **POM model version**, not the artifact version.

Avoid dynamic versions such as `LATEST`/`RELEASE` or arbitrary version ranges for builds that must be reproducible; pin critical dependencies and plugins according to project policy.

## 8. Complete Example: Creating a Java 17 Project from the Five Choices

Suppose the project is a simple console app with no external libraries. Decide the naming set first:

```text
groupId     = vn.acme.training
artifactId  = order-console
version     = 0.1.0-SNAPSHOT
package     = vn.acme.training.orders
packaging   = jar
Java target = 17
main class  = vn.acme.training.orders.App
```

Directory layout:

```text
order-console/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── vn/
                └── acme/
                    └── training/
                        └── orders/
                            └── App.java
```

**File `pom.xml`** placed at the root of `order-console/`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.acme.training</groupId>
    <artifactId>order-console</artifactId>
    <version>0.1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <name>Order Console</name>
    <description>Vi du ung dung Maven dau tien</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.acme.training.orders.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

The plugin configuration above pins specific versions and sets `Main-Class` so the JAR can be run with `java -jar`. Because the project uses no external libraries, `<dependencies>` is not needed yet. Maven may still download the build plugins from repositories on the first run.

**File `src/main/java/vn/acme/training/orders/App.java`:**

```java
package vn.acme.training.orders;

public final class App {
    private App() {
        // No instance needed for this console application.
    }

    public static void main(String[] args) {
        System.out.println("Order console ready");
    }
}
```

The `package` line matches the source path. The name `App` matches `App.java` and the end of `<mainClass>` in the POM. You do not need to name the class `OrderConsole` just because `artifactId` is `order-console`.

### Build and Run

Prerequisites: JDK 17+ and a compatible Maven on `PATH`. Verify:

```bash
java -version
mvn -version
```

Inside the `order-console` directory containing `pom.xml`, run:

```bash
mvn clean package
java -jar target/order-console-0.1.0-SNAPSHOT.jar
```

When Maven builds successfully and you run the `java -jar` line, the **program stdout** is:

```text
Order console ready
```

Maven's build logs depend on the environment, Maven/plugins, and cache, so they may vary; do not treat the entire console log as fixed output of `App.main`.

Relationships to recognize:

1. Maven reads `groupId`, `artifactId`, `version`, and `packaging` from the POM.
2. The Compiler Plugin compiles Java classes by package; `.class` files are placed under `target/classes/vn/acme/training/orders/`.
3. The JAR Plugin packages `target/order-console-0.1.0-SNAPSHOT.jar` and writes `Main-Class: vn.acme.training.orders.App` into the manifest.
4. `java -jar` reads the manifest to locate the entry point; the program prints one line.
5. If you run `mvn install`, Maven places the artifact and related metadata into the **local repository**, e.g., `~/.m2/repository/vn/acme/training/order-console/0.1.0-SNAPSHOT/`. The repository path is based on GAV, not on the Java package `...orders`.

### Verifying After Choosing Names

- Open `pom.xml`: do the GAV values match what you intended?
- Open `App.java`: are the package, path, and public class consistent?
- Check the filename in `target/`: was `order-console-0.1.0-SNAPSHOT.jar` created from the current build?
- Run `java -jar`: does the manifest have the right main class and matching output?
- When you need to inspect the merged model from parent/config, use `mvn help:effective-pom`. Even for a standalone new project without a custom parent, Maven still fills in many default values.

## 9. Naming Decisions in Multi-Module Projects

Suppose later the system adds a core library and an API application. You can keep the organization's namespace while using different `artifactId` values:

| Module | `groupId` | `artifactId` | Java base package |
| --- | --- | --- | --- |
| Business logic library | `vn.acme.training` | `order-core` | `vn.acme.training.orders.core` |
| Communication API | `vn.acme.training` | `order-api` | `vn.acme.training.orders.api` |
| Console application | `vn.acme.training` | `order-console` | `vn.acme.training.orders.cli` |

This is a **naming plan** example, not a requirement to split modules in the first exercise. When using a parent/aggregator POM, each module has its own POM; `version` can be inherited from the parent depending on how the project is structured. Each module does not need a different `groupId`, and packages do not need to change solely to mirror JAR filenames.

For a **library** used by others, stable coordinates are crucial: consumers declare dependencies using `groupId/artifactId/version`. For an **internal application**, consistent conventions still make building, locating artifacts, and tracking releases much easier.

## 10. Common Mistakes and How to Fix Them

### Mistake 1: Using `artifactId` Verbatim as the Java Package

Wrong:

```java
package vn.acme.training.order-console;
```

Hyphens (`-`) are invalid in Java identifiers. Choose `package vn.acme.training.orders;` or `...orderconsole;`. You do not need to change `artifactId=order-console` just because the package must be written differently.

### Mistake 2: Using One "version" Value for Everything

`<version>0.1.0-SNAPSHOT</version>` is the **artifact** version; `<maven.compiler.release>17</maven.compiler.release>` is the **Java** level. Changing the app version does not upgrade Java, and raising the Java release does not automatically bump the app version.

### Mistake 3: Confusing Display Name with Coordinates

`<name>Order Console</name>` helps humans read project info, but another project's dependency needs `<artifactId>order-console</artifactId>`. Editing `name` does not change coordinates or the default output filename.

### Mistake 4: Assuming `packaging=jar` Automatically Creates an Executable File

A default JAR can be a **library JAR** without `Main-Class`; in that case `java -jar` can report a missing entry point. The lesson's example includes a manifest entry and has no external runtime dependencies, so it runs directly. Larger applications needing dependencies must design an appropriate classpath or packaging tool.

### Mistake 5: Republishing the Same Release Version

Overwriting `1.0.0` in a remote repository can cause consumers to receive different artifacts under identical coordinates, breaking build reproducibility. Increment the version when releasing changes and keep releases immutable per repository policy.

### Mistake 6: Changing GAV and Expecting Maven to Refactor All Source Code

Changing `groupId`/`artifactId`/`version` in the POM does not automatically update `package`, `import`, or FQCNs in code. Conversely, refactoring a package in an IDE does not automatically change artifact coordinates. Check both when renaming a project.

### Mistake 7: Picking a `groupId` You Do Not Control

Copying a large organization's namespace from a tutorial may work locally, but is inappropriate for real publishing. Use a namespace belonging to your project/organization, or one accepted and verified by the artifact repository.

## 11. Checklist Before Creating a Repository for a New Project

1. **Who owns it?** Choose a stable `groupId` following your organization's namespace.
2. **What does the artifact do?** Choose a specific, searchable `artifactId` distinct from other modules.
3. **Ready to release yet?** Use `0.1.0-SNAPSHOT` during development; drop `-SNAPSHOT` and release a stable version once tested and approved.
4. **Which domain does the Java code belong to?** Pick a valid, consistent base package and place sources under the matching path.
5. **What will it build into?** Choose `jar` for typical console/library projects, `war` for applicable web projects, or `pom` for parent/aggregator/BOM projects.
6. **What Java target?** Declare `maven.compiler.release` matching your runtime baseline and installed JDK; do not confuse it with the artifact version.
7. **Need `java -jar`?** If yes, configure the manifest and handle runtime dependencies appropriately.
8. **Any artifact consumers yet?** If so, weigh the impact of changing GAV or public Java packages, and standardize versioning/releases.

For a first project, **`vn.acme.training:order-console:0.1.0-SNAPSHOT`**, Java package **`vn.acme.training.orders`**, and packaging **`jar`** form a consistent example. Keep in mind that **GAV identifies the artifact in Maven repositories; Java packages identify classes; packaging determines the output type; Java release determines the compilation target**. Each choice serves its own purpose and should be verified independently.

## Official References

- [Apache Maven: POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven: Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven: Maven Coordinates](https://maven.apache.org/guides/mini/guide-naming-conventions.html)
- [Apache Maven: Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Compiler Plugin: Setting the --release of the Java Compiler](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Apache Maven JAR Plugin: Make The Jar Executable](https://maven.apache.org/plugins/maven-jar-plugin/examples/executable-jar.html)
