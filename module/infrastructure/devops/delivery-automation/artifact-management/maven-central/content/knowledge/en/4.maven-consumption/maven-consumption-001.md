# Declaring Dependencies by Coordinates in `pom.xml`

When developing a Java application or JVM library with Maven, we often reuse libraries for string handling, logging, JSON, testing, or an internal published library. For Maven to locate the right library and include it in compilation/execution, we **declare the dependency in `pom.xml` using artifact coordinates**. This identifies which library the project uses, which version, and at which stage it is needed.

This lesson belongs to the **Consuming with Maven** section in the workflow of consuming and publishing JVM libraries via Maven Central. Learners will declare GAVs, trace how Maven downloads JARs and POMs, choose scopes, manage versions, and then verify the project's actual dependencies.

After this lesson, you will be able to:

- Write a properly structured `<dependency>` in `pom.xml` using `groupId`, `artifactId`, and `version`.
- Explain the role of Maven Central, the published POM, the main JAR, and transitive dependencies.
- Select an appropriate `scope` and understand how `dependencyManagement` or a BOM manages versions.
- Use Maven commands to inspect dependencies and diagnose resolution errors and version conflicts.

## 1. `pom.xml` and a Library's Coordinates

`pom.xml` is the **Project Object Model (POM)** file at the root of a Maven project. The POM describes the project, plugins, build configuration, metadata, and libraries the project needs. A typical dependency is identified by three **GAV** coordinates:

| XML Field | Example | Meaning |
|---|---|---|
| `groupId` | `org.apache.commons` | Group or namespace of the organization publishing the library. |
| `artifactId` | `commons-lang3` | Name of the artifact within the group. |
| `version` | `3.14.0` | Specific version to use. |

This can be written concisely as `org.apache.commons:commons-lang3:3.14.0`. That is the coordinate of an Apache Commons Lang release on Maven Central.

Distinguish three concepts:

- `groupId` does not necessarily match the library's Java package name, though the naming is often related.
- `artifactId` is the artifact name in the repository, not a Java class name or API method.
- `version` must be a version available in a repository accessible to the project, or already installed in the local Maven repository.

When **consuming** a library available on Maven Central, we use the coordinate published by the publisher. Namespace ownership verification belongs to the artifact **publishing** workflow; dependency users do not need to re-verify ownership of the `groupId`.

## 2. Declaring a Dependency in `pom.xml`

Suppose we create a Java project with coordinate `com.example:sample-app:1.0.0` that needs the Commons Lang library. The following minimal `pom.xml` is configured to compile with JDK 17:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>sample-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Here there are **two groups of coordinates**:

1. `groupId`, `artifactId`, and `version` directly under `<project>` describe **the project being built**, namely `com.example:sample-app:1.0.0`.
2. The fields inside `<dependencies><dependency>` describe **the library the project uses**, namely `org.apache.commons:commons-lang3:3.14.0`.

The `<dependencies>` tag wraps the list of libraries; each `<dependency>` declares one dependency. Writing `<dependency>` directly under `<project>` is structurally invalid. For regular JARs, Maven implicitly assumes `<type>jar</type>` and `<scope>compile</scope>` when omitted, so the example does not need to declare those two fields explicitly.

### Using the Library from Java Source Code

Create `src/main/java/com/example/app/Main.java`:

```java
package com.example.app;

import org.apache.commons.lang3.StringUtils;

public class Main {
    public static void main(String[] args) {
        System.out.println(StringUtils.isBlank("   ")); // true
    }
}
```

Run in the directory containing `pom.xml`:

```sh
mvn clean compile
```

With JDK 17 and normal repository connectivity, Maven will resolve the dependency and compile the source code. Successful compilation proves `StringUtils` was present on the **compile classpath**. Running `mvn clean package` can produce `target/sample-app-1.0.0.jar`, yet a regular JAR **does not itself contain the bytecode of Commons Lang**. To run the application, Commons Lang must still be on the runtime classpath, unless you use a packaging method that bundles dependencies.

## 3. How Does Maven Find Libraries by GAV?

Maven has a dependency resolver (*dependency resolution*). From a GAV, Maven looks up the local repository and remote repositories according to the active configuration. **Maven Central** is normally preconfigured in Maven; there is no need to add a separate `<repository>` if using only artifacts available on Central without special mirror configurations.

```text
pom.xml
   |
   v
org.apache.commons:commons-lang3:3.14.0
   |
   v
Maven Resolver, repositories, and mirrors
   |
   +--> Local repository (.m2/repository): artifact already present?
   |
   +--> Remote repository (e.g., Maven Central): download when needed
   |
   v
Read published POM and resolve transitive dependencies
   |
   v
Place main JAR and required dependencies on classpath
```

On Maven Central, dots in `groupId` become `/` slashes in the path. In this example, the version directory looks like:

```text
org/apache/commons/commons-lang3/3.14.0/
    commons-lang3-3.14.0.pom
    commons-lang3-3.14.0.jar
```

The `.pom` file contains metadata and dependency declarations; the `.jar` file contains compiled classes and library resources. `-sources.jar` and `-javadoc.jar`, if provided by the publisher, help IDEs read source code and API documentation. A default dependency declaration still downloads **the main JAR** for compilation and runtime.

Maven may use a corporate mirror, internal repository, or private repository depending on `settings.xml`/POM configuration. Thus the actual download address is not necessarily Maven Central directly. Only add repositories outside Central when the needed publishing source is identified and trusted.

### Direct Dependencies and Transitive Dependencies

If project A declares B, and B's POM declares C, Maven can download C as a **transitive dependency**:

```text
sample-app (A)
└── library-b (B)      <- declared directly
    └── library-c (C)  <- transitive dependency that may be pulled in
```

The extent of propagation depends on scope, optional, exclusions, and conflict resolution algorithms; not every dependency of B is forwarded to A.

If branches request multiple versions of the same artifact, Maven performs **dependency mediation**. For dependencies not overridden by version management, Maven typically selects the version along the path closest to the project (*nearest definition*); at equal depth, declaration order can decide. Consequently, the version in a child library's POM is not necessarily the final version on the classpath. You can inspect the result with `mvn dependency:tree`.

## 4. `scope` Determines Where a Dependency Is Used

Besides GAV, `<scope>` affects compilation, execution, and testing phases.

| Scope | Main Compile Classpath | Main Runtime Classpath | Test Classpath | Use Case |
|---|---|---|---|---|
| `compile` (default) | Yes | Yes | Yes | Libraries normally called by application code. |
| `provided` | Yes | No | Yes | APIs expected to be provided by the deployment environment. |
| `runtime` | No | Yes | Yes | Components needed at runtime yet not used directly in main compile code. |
| `test` | No | No | Yes | Libraries needed only for test code. |

Example of JUnit Jupiter for testing:

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.10.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The snippet above only illustrates declaring the dependency; discovering and executing JUnit 5 in a real project requires configuring a compatible testing plugin.

`provided` does not guarantee the library is already present at runtime: the deployer must supply it. Putting a library required at runtime into `provided` can allow the build to succeed yet throw `ClassNotFoundException` at runtime. Setting a test library to `compile` can unnecessarily bring testing components onto the application's classpath.

Maven also has `system` and `import`, which serve different purposes. `system` uses a local JAR path, hurts project reproducibility, and should be avoided. `import` is used only inside `<dependencyManagement>` with `<type>pom</type>` to import version management from a BOM.

## 5. Managing Versions with Properties and BOMs

### Using a Property to Name a Version

```xml
<properties>
    <commons-lang3.version>3.14.0</commons-lang3.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>${commons-lang3.version}</version>
    </dependency>
</dependencies>
```

`${commons-lang3.version}` is a Maven expression replaced by the property value when constructing the project model. This does not change the final GAV; it merely centralizes the version value in one place for easier updates.

### `dependencyManagement` Does Not Add Dependencies by Itself

In a parent POM or multi-module project, you can declare shared versions:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This section **only manages versions**; it does not yet put Commons Lang on the classpath. A module needing the library must still declare:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

This declaration without a version is valid if the module's effective POM has a corresponding managed version, such as through a parent POM. Otherwise, Maven may report a missing `'dependencies.dependency.version'` error.

### Importing a BOM to Align a Family of Libraries

A **Bill of Materials (BOM)** is a POM providing a list of managed versions. Example using the JUnit BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>5.10.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The BOM supplies the version for `junit-jupiter`, while the `<dependency>` tag makes the module actually use that library. A BOM does not automatically place every managed artifact onto the classpath.

For reproducible builds, prefer specific release versions or version-pinned BOMs. Maven supports version ranges, yet the selected version can change when repositories change. `-SNAPSHOT` versions are used during development and are normally downloaded from a dedicated snapshot repository rather than the standard Maven Central release repository.

## 6. Other Options on `<dependency>`

| Tag | Default Value | Meaning |
|---|---|---|
| `type` | `jar` | Artifact type; `pom` is used for BOMs and certain special cases. |
| `classifier` | None | Selects variants such as `tests`, `sources`, `javadoc` if provided by the publisher. |
| `optional` | `false` | When publishing a library, `optional=true` prevents this dependency from auto-propagating to consumers as a mandatory dependency. |
| `exclusions` | None | Blocks a transitive dependency along the declared branch. |

The following example illustrates excluding an old dependency from a branch (the `com.example` GAV is illustrative only and must be replaced with real project artifacts):

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-client</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example</groupId>
            <artifactId>old-logging</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

An `exclusion` relies on the `groupId` and `artifactId` of the dependency blocked on one branch and does not automatically add a replacement library. If the API of the excluded artifact is still needed at runtime, the application can break.

For regular Java library dependencies, **do not add `<classifier>sources</classifier>` or `<classifier>javadoc</classifier>` for compilation**. Those two variants serve source code and documentation reading; it is the main JAR that contains the `.class` files the compiler/JVM needs.

## 7. Checking Which Dependencies Maven Selected

Run in the project directory:

```sh
mvn -version
mvn clean compile
mvn dependency:tree
```

`mvn -version` shows the Maven and JDK in use; `mvn clean compile` checks resolution and compilation; `mvn dependency:tree` displays the dependency tree after Maven resolves versions. To view only Commons Lang:

```sh
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
```

To inspect the POM after Maven merges parents, profiles, and dependency management:

```sh
mvn help:effective-pom
```

Both `dependency:tree` and `help:effective-pom` invoke Maven plugins; the first run may need to download the plugins from a repository. When evaluating results, distinguish **directly declared** dependencies from **transitive** dependencies, as well as **requested** versions from **actually selected** versions.

### Common Errors

| Symptom | Possible Cause | How to Check / Fix |
|---|---|---|
`Could not find artifact` | Wrong GAV, unreleased version, or repository lacks artifact | Cross-check coordinate with publishing source and repository config. |
`dependencies.dependency.version is missing` | Missing version and no version in active `dependencyManagement` | Specify version directly or manage via parent/BOM. |
`package ... does not exist` | Missing dependency on compile classpath, wrong scope, or inaccurate Java import | Inspect `scope`, `dependency:tree`, and API package names. |
`ClassNotFoundException` or `NoClassDefFoundError` at runtime | Artifact absent from runtime classpath, excluded, or mis-scoped | Check runtime classpath, scope, and execution/packaging method. |
`Could not transfer artifact` | Network, proxy/mirror, TLS, or repository authentication error | Check connectivity and `settings.xml`, especially for private repos. |
IDE uses a different version than expected | Parent/BOM or dependency mediation picks another version | Check `help:effective-pom` and `dependency:tree`. |

If Maven is running in offline mode (`-o`), it uses only artifacts already in the local repository. `mvn -U clean compile` can force Maven to re-check snapshot/metadata updates and certain cached resolution results, yet **cannot fix wrong coordinates or unpublished artifacts**. Avoid wiping the entire Maven cache before identifying the root cause.

## 8. Workflow for Consuming Libraries from Maven Central

1. **Choose the exact artifact.** Rely on release documentation or the Maven Central page to get the published `groupId`, `artifactId`, `version` and verify JDK compatibility.
2. **Declare the dependency.** Add `<dependency>` under `<dependencies>`; choose scope based on when the library is needed; if the project has a parent/BOM, use the unified version management source.
3. **Compile and test.** Run `mvn clean compile`, then run tests and checks appropriate for the actual change.
4. **Inspect the dependency tree.** Check `mvn dependency:tree` to catch transitive dependencies, version conflicts, and unwanted artifacts.
5. **Verify runtime.** Ensure libraries needed at runtime are on the runtime classpath or inside the application bundle; record versions for build traceability.

This workflow also directly relates to library **publishers** releasing to Maven Central: a published POM containing accurate dependencies helps consumer projects automatically resolve appropriate dependencies. Conversely, writing the wrong coordinate, scope, or version in the POM can cause consumers to fail even when the main JAR has been signed and released.

## 9. Self-Check Exercises

**Exercise 1.** Consider the declaration:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The project wants to call `StringUtils.isBlank(...)` in `src/main/java`. Without a managed version, there are **two errors**: missing `version` and using `test` scope so the class is absent from the main compile classpath. Corrected declaration:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
```

**Exercise 2.** The parent POM has `dependencyManagement` for Commons Lang, yet a module does not declare `<dependency>`. Can the module automatically call `StringUtils`? **No**. `dependencyManagement` manages versions; the module must actually declare the dependency.

**Exercise 3.** Project A declares B, and B depends on C. What is C called relative to A? **Transitive dependency**. Use `mvn dependency:tree` to see whether C is pulled in and which version is selected.

Using Maven Central starts with declaring accurate GAV coordinates in `pom.xml`, then checking **scope, resolved versions, and transitive dependencies**. Once you master these steps, you can explain why a library appears on the classpath, which repository it was fetched from, and at which stage of the build lifecycle it is used.
