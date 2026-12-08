# groupId, artifactId, version, and Full Artifact Identification in Maven

## 1. Goal: Understanding Which Project or Library Maven Refers To

In a Java project using Maven, when writing `pom.xml`, you will encounter three fields that appear very frequently:

```xml
<groupId>com.example.training</groupId>
<artifactId>coordinates-demo</artifactId>
<version>1.0.0</version>
```

These three values tell Maven **which group's artifact, which name, and which version** are being referenced. They are often written as a short string called **GAV (Group, Artifact, Version)**:

```text
com.example.training:coordinates-demo:1.0.0
```

After finishing this lesson, you should be able to explain each field, read a dependency's GAV, predict JAR names/storage paths, distinguish basic GAV from extended identifiers, and adjust coordinates in the right places when creating a project.

In Maven, an **artifact** is an output that can be identified and retrieved from a repository, typically a JAR or POM; it can also be a WAR, ZIP, or other file. `pom.xml` describes the project and is published as a POM artifact when installing/deploying the project. For a Java library, Maven can handle both `.jar` and `.pom` files for the same project version.

Do not equate an **artifact** with a **project directory**, **Java package**, **class name**, or **just the JAR file alone**. GAV provides the coordinates to locate/identify a project or published component; Maven uses additional information such as extension and classifier when needing to pinpoint the exact file.

## 2. The Three Components of GAV

### 2.1. `groupId`: Which Group Does the Component Belong To?

`groupId` identifies the **project group or organization** publishing the artifact. The Maven-recommended naming convention is to start with a domain name you control, written in **reverse order** similar to Java package naming rules:

- `org.apache.commons`: the Apache Commons group;
- `org.junit.jupiter`: the group of JUnit Jupiter artifacts;
- `com.example.training`: an illustrative group for practice lessons;
- `vn.example.platform.shared`: an example of a hierarchical group for shared modules.

If an organization creates multiple libraries, using the same `groupId` or corresponding subgroups helps distinguish the publisher and manage artifacts cleanly. Two different products can share the same `groupId`, but should have different `artifactId` values.

**Not a Java package:** `groupId=com.example.training` does not require Java source files to have `package com.example.training;`, even though matching or sensible naming often aids management. Maven does not automatically rewrite every `package` in source code just because you change `groupId` in the POM.

**Do not use** `com.example` for real published products if you do not have an appropriate namespace; it is an illustrative group. In an organization, follow managed domain/namespace conventions.

### 2.2. `artifactId`: What Is the Specific Component Named?

`artifactId` names **an artifact or a module** within a group. For example, inside `com.example.training` there could be:

```text
com.example.training:core-utils:1.0.0
com.example.training:http-client:1.0.0
com.example.training:coordinates-demo:1.0.0
```

Maven recommends lowercase letters, digits, and hyphens, such as `order-api`, `order-service`, `shared-model`. Choose meaningful and sufficiently stable names because other projects will declare them as dependencies.

For normal JAR packaging, the default build filename has the form `artifactId-version.jar`, such as `coordinates-demo-1.0.0.jar`. This is **default naming behavior** that can be changed if `finalName`/plugins are configured; the artifact published to a repository is still managed by its coordinates and how the publishing plugin works.

**Not a Java class:** `artifactId=coordinates-demo` does not require having a `CoordinatesDemo` class. In the example below, we create the class `com.example.training.Main` and still publish an artifact named `coordinates-demo`.

### 2.3. `version`: Which Release Are We Talking About?

`version` distinguishes versions of the **same groupId + artifactId**. For example:

```text
com.example.training:core-utils:1.0.0
com.example.training:core-utils:1.1.0
com.example.training:core-utils:2.0.0
```

Maven does not enforce a strict Semantic Versioning rule on every version string. However, versioning as `major.minor.patch` is an intuitive convention: major breaking-risk changes usually increment major; compatible additions usually increment minor; compatible bug fixes usually increment patch. This is a **convention operated by the project team**, not something Maven infers from code.

Two common version forms:

| Example | Meaning |
| --- | --- |
| `1.0.0`, `1.2.3` | Typically used for fixed release builds |
| `1.1.0-SNAPSHOT` | Development build; contents can be updated between builds/publications |

**Do not treat SNAPSHOT as immutable data.** Remote repositories can store multiple snapshot builds by timestamp/build number, all accessed via the base version such as `1.1.0-SNAPSHOT`. Conversely, when wanting reproducible builds, prefer depending on releases with fixed versions and controlling repositories/plugins/JDK.

Version can also be inherited from a parent POM, expressed via a property, or governed by dependency management rules. What matters is finding the **effective value**, not just reading an isolated XML snippet.

## 3. What Does Full Identification Mean?

### 3.1. GAV Is the Common Shorthand

For a typical Maven project, the concise notation is:

```text
<groupId>:<artifactId>:<version>
```

Examples:

```text
org.apache.commons:commons-lang3:3.17.0
org.junit.jupiter:junit-jupiter:5.11.4
com.example.training:coordinates-demo:1.0.0
```

GAV helps identify an artifact lineage by namespace/name/version inside a repository. **Uniqueness must be understood within repository scope**: two different repositories can still contain different files under the same coordinates; that is a consistency and supply-chain risk. Maven also needs **repository/mirror configuration** to know where to fetch artifacts; GAV itself does not contain a download source URL.

### 3.2. When GAV Alone Is Not Enough: extension and classifier

The same project and same version can produce multiple physical artifacts:

```text
coordinates-demo-1.0.0.pom
coordinates-demo-1.0.0.jar
coordinates-demo-1.0.0-sources.jar
coordinates-demo-1.0.0-javadoc.jar
```

These example files share the same GAV, but do not share the same **extension** and/or **classifier**. The `sources` and `javadoc` files only appear when the build/publish process has configured generating and attaching them; Maven does not automatically produce all four files for every project.

Key details to know:

- **extension**: the format extension of the artifact, usually `jar` or `pom`, and can also be `war`, `zip`, etc.
- **classifier** (optional): a label distinguishing supplementary artifacts with the same GAV/extension, such as `sources`, `javadoc`, or a platform-specific variant.
- **baseVersion**: the base version, particularly useful with SNAPSHOTs because remotely deployed builds may carry a timestamp in their filenames.

Some Maven tools accept extended string forms such as:

```text
groupId:artifactId:extension:version
groupId:artifactId:extension:classifier:version
```

For example, `com.example.training:coordinates-demo:jar:sources:1.0.0` describes the sources JAR (if that artifact has been published). Exact string syntax can vary by plugin/tool; when declaring dependencies in a POM, use XML tags like `<type>` and `<classifier>` rather than guessing component order from another command.

**Grasping the essence:** GAV is the core triplet, sufficient for many common Maven operations; to pinpoint **a specific artifact file**, you may also have to consider extension and classifier. `scope` is not a file-identifying property: it describes how **the current project uses the dependency**.

## 4. A Complete POM Example: Creating an Artifact with Clear GAV

Suppose we build a simple Java 17 console application. Create the directory:

```text
coordinates-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── training/
                        └── Main.java
```

### 4.1. Complete `pom.xml` File

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.training</groupId>
    <artifactId>coordinates-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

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
        </plugins>
    </build>
</project>
```

This is a valid POM for a single-module Maven project. Plugins and dependencies require network access or a local copy on initial download. The Compiler Plugin version is explicitly pinned to avoid relying on plugin defaults that may vary across environments.

**Three places not to confuse:**

1. `project/groupId`, `project/artifactId`, `project/version` identify **the project being built**: `com.example.training:coordinates-demo:1.0.0`.
2. `build/plugins/plugin` in the example has its own GAV for the **Maven Compiler Plugin**: `org.apache.maven.plugins:maven-compiler-plugin:3.13.0`.
3. If `dependencies/dependency` entries are added later, each library has **its own** GAV; it does not alter the project's GAV.

`modelVersion=4.0.0` is the **POM model** version, definitely not the project version. `packaging=jar` determines how the project is packaged; the default packaging is usually `jar` for a typical Java project.

### 4.2. Java File `src/main/java/com/example/training/Main.java`

```java
package com.example.training;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Coordinates demo is running.");
    }
}
```

The code simply prints a string. It **does not query the POM's GAV at runtime**: coordinates in the POM are build metadata and do not automatically become Java variables or messages in `main()`. If you want to embed the version into the application, you must configure a mechanism to put metadata into resources/manifest during the build.

### 4.3. Build, Run, and Verification Commands

Requires JDK 17+ and a compatible Maven version. Open a terminal in the directory containing `pom.xml`:

```bash
mvn -version
mvn clean package
java -cp target/coordinates-demo-1.0.0.jar com.example.training.Main
```

**Exact** output of the `java -cp` command:

```text
Coordinates demo is running.
```

`mvn clean package` runs the build lifecycle through the `package` phase. Maven compiles `Main.java` to `target/classes/com/example/training/Main.class` and produces `target/coordinates-demo-1.0.0.jar` per standard JAR configuration. Maven logs can vary across machines; do not copy a `BUILD SUCCESS` snippet as the "fixed stdout" of the entire process.

We use `java -cp ... com.example.training.Main` because the example does not create a manifest with `Main-Class` for `java -jar`. If there were additional runtime dependencies, adding only the application JAR to the classpath would not necessarily suffice.

**Observing the relationship between coordinates and JAR name:** replacing `<artifactId>coordinates-demo</artifactId>` with `new-name` changes the default output name to `new-name-1.0.0.jar`; changing version to `1.0.1` changes the default JAR to `coordinates-demo-1.0.1.jar` (if keeping the old artifactId). Do not treat the filename as the sole source of identity, because `finalName` and plugins can customize the build output name.

### 4.4. Installing the Artifact into the Local Maven Repository

Run:

```bash
mvn install
```

The `install` command executes the necessary phases up to `install` and places the artifact into the **local Maven repository**. By default, the location on Linux/macOS is `~/.m2/repository`, and on Windows is `%USERPROFILE%\.m2\repository`, unless the user has changed the local repository configuration.

With the example's GAV, you will see the path by convention:

```text
~/.m2/repository/
└── com/
    └── example/
        └── training/
            └── coordinates-demo/
                └── 1.0.0/
                    ├── coordinates-demo-1.0.0.jar
                    └── coordinates-demo-1.0.0.pom
```

Besides the two main files, the directory may contain metadata/tracking files created by Maven. `mvn install` only makes the artifact available to Maven projects **on that machine/local repository**, and does not publish to Maven Central. `mvn deploy` is what involves publishing to a configured **remote repository** and requires appropriate permissions.

## 5. How Does GAV Appear When Declaring a Dependency?

A Maven project uses another library via `<dependencies>` in the POM. The following **excerpt** (not a complete POM) declares the Apache Commons Lang library:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.17.0</version>
    </dependency>
</dependencies>
```

The coordinates of the **dependency** are:

```text
org.apache.commons:commons-lang3:3.17.0
```

Maven resolves this artifact through configured repositories (and the local cache). It may also pull in **transitive dependencies** declared by the library itself. Your project does not become `org.apache.commons:commons-lang3:3.17.0`; the project GAV in `<project>` and a dependency GAV in `<dependency>` serve different purposes.

### 5.1. `scope` Is Not Part of GAV

Suppose you only need JUnit Jupiter for tests:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
```

`scope=test` states that this project uses the artifact on the test classpath, **without changing JUnit's coordinates**. The same JUnit GAV can be declared with a different scope by other projects. The default scope when omitted is usually `compile`; other familiar scopes include `runtime` and `provided`.

| Component | Identifies Artifact? | Role |
| --- | --- | --- |
| `groupId` | Yes | Group/namespace |
| `artifactId` | Yes | Component name |
| `version` | Yes | Version |
| `type` in dependency | Related to the selected extension/classifier | Selects the artifact type used by the project; defaults to `jar` |
| `classifier` in dependency | Yes, when distinguishing variants | E.g., `sources`, `javadoc`, or OS/CPU variants |
| `scope` | No | Determines where the dependency appears on the classpath/during the build |
| `optional` | No | Affects how the dependency is propagated to dependent projects |

### 5.2. How Do `packaging`, `type`, and `classifier` Differ?

- `<packaging>jar</packaging>` at the **project level** tells Maven how to build the project/artifact type through the lifecycle (e.g., `jar`, `war`, `pom`).
- `<type>jar</type>` at the **dependency level** indicates the type of artifact being referenced. Maven uses an "artifact handler" to map type to extension and sometimes classifier; type is not always literally the file extension.
- `<classifier>sources</classifier>` distinguishes an additional artifact of the same GAV and type/extension; for example, separately packaged source code. A sources JAR sample only resolves if the repository actually holds that artifact.

Example illustrating requesting a **sources JAR** (assuming the library has published this variant):

```xml
<dependency>
    <groupId>com.example.training</groupId>
    <artifactId>coordinates-demo</artifactId>
    <version>1.0.0</version>
    <type>jar</type>
    <classifier>sources</classifier>
</dependency>
```

This snippet illustrates **how to specify the file**, not a recommendation to put sources JARs onto the runtime classpath: sources are generally for IDEs/reading code and do not contain executable bytecode. The POM in section 4 does not automatically generate a sources JAR; an appropriate plugin is needed to attach/publish it.

**POM artifact case:** a parent POM or Bill of Materials (BOM) may use `<type>pom</type>`. When importing a BOM, `<scope>import</scope>` is only valid inside `dependencyManagement` with `type=pom`; the purpose is to import a version management list, not to turn the BOM into a runnable JAR.

## 6. How Does Maven Locate Artifacts by Coordinates?

In the common Maven repository layout, coordinates are mapped to a path. For a release JAR without a classifier:

```text
<groupId with . replaced by />/<artifactId>/<version>/<artifactId>-<version>.jar
```

For `com.example.training:coordinates-demo:1.0.0`:

```text
com/example/training/coordinates-demo/1.0.0/coordinates-demo-1.0.0.jar
```

The corresponding POM file:

```text
com/example/training/coordinates-demo/1.0.0/coordinates-demo-1.0.0.pom
```

If there is classifier `sources` and extension `jar`:

```text
com/example/training/coordinates-demo/1.0.0/coordinates-demo-1.0.0-sources.jar
```

**The rule is not an absolute URL**: Maven may look up this path in the local repository, mirrors, internal repositories, or remote repositories, depending on `settings.xml`, the POM, and repository policies. For remotely deployed SNAPSHOTs, Maven metadata can point to files carrying a timestamp/build number, so one cannot always assemble a simple release filename and conclude whether a snapshot file exists.

GAV also does not guarantee that only one matching binary exists globally. If two repositories serve different files for the same coordinates, builds risk inconsistency. Therefore, managing artifact sources and checksums/signatures is part of dependency governance.

## 7. Inheriting Coordinates from a Parent POM and Version Management

In a multi-module Maven project, a child POM can inherit `groupId` and `version` from a parent. Example of a child POM:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.platform</groupId>
        <artifactId>platform-parent</artifactId>
        <version>2.3.0</version>
    </parent>

    <artifactId>platform-core</artifactId>
</project>
```

This is a **structural example** assuming the parent `com.example.platform:platform-parent:2.3.0` already exists or can be found via relative path/repository; it is not a standalone buildable project from a single file. Unless overridden, the effective GAV of the child module is:

```text
com.example.platform:platform-core:2.3.0
```

Do not conclude `groupId` and `version` are "missing" simply because they do not appear at the top level of the child POM. Maven can inherit them from the parent. The command:

```bash
mvn help:effective-pom
```

helps inspect the effective POM configuration after inheritance and certain defaults/profiles. If describing a multi-module project, `<modules>` in the parent/aggregator specifies the modules participating in the reactor build; it does not replace each module's own GAV.

Similarly, a dependency may **omit `<version>` directly** if that version is appropriately managed in `dependencyManagement` or a BOM. Hence, to find the version actually used, combine the dependency declaration, version management, and the effective POM.

**Distinguish properly:**
- **Parent POM**: supports inheritance of configuration/metadata, usually has `packaging=pom`.
- **Aggregator POM**: has `modules` to group modules in a reactor build; a POM can be both parent and aggregator simultaneously.
- **BOM**: usually a POM centralizing `dependencyManagement` to manage library versions.
- All three remain projects/artifacts with **their own GAV**, not concepts replacing `groupId`, `artifactId`, `version`.

## 8. Common Mistakes When Setting or Reading Coordinates

| Misconception / Error | Correct Understanding and Handling |
| --- | --- |
| "`groupId` is literally the Java package" | It is the Maven namespace; Java packages live in source code and may differ |
| "`artifactId` is literally the `main` class name" | It is the artifact/module name; the main class is just a program entrypoint |
| "`version` must strictly follow Semantic Versioning" | Maven accepts many string forms; SemVer is a recommended convention |
| "`1.0-SNAPSHOT` equals a fixed release build" | Snapshots can change/generate timestamped builds and need management for reproducible builds |
| "GAV tells you which URL downloads the artifact" | GAV identifies; repositories and mirrors decide the download source |
| "One GAV can only have a single file" | There can be POM, JAR, sources, javadoc, and classifier/extension variants |
| "`scope=test` is part of the artifact name" | Scope describes how the dependency is used, not its coordinates |
| "Changing `artifactId` in the POM renames packages of all Java files" | No; you must adjust code/packages/imports if the goal truly requires it |
| "`mvn package` publishes the library for other projects" | Package creates output in `target`; `install` goes to local repo, `deploy` goes to remote repo |
| "Missing version in a child POM means the POM is wrong" | It can be inherited from parent or managed dependency; check effective POM |
| "JAR name is always strictly `artifactId-version.jar`" | That is the typical default output convention, changeable via build/plugin config |

Another practical mistake is copying the wrong `groupId` or `artifactId` from a tutorial without checking whether the **artifact version actually exists in the repository**. A single wrong character can make Maven report `Could not find artifact`. Use verified coordinates, check the repository and published versions, rather than guessing that a given version must exist.

## 9. Practice Checking Coordinates with Maven

Use the `coordinates-demo` project from section 4.

**Step 1: Observe the project's GAV.** Open `pom.xml` and confirm:

```text
groupId    = com.example.training
artifactId = coordinates-demo
version    = 1.0.0
GAV        = com.example.training:coordinates-demo:1.0.0
```

**Step 2: Read packaging output.** Run:

```bash
mvn clean package
```

Locate `target/coordinates-demo-1.0.0.jar`. Read the POM to distinguish the input `pom.xml` file from the output JAR. Maven does not alter Java packages based on GAV.

**Step 3: Observe the local repository.** Run:

```bash
mvn install
```

Locate the corresponding directory under `com/example/training/coordinates-demo/1.0.0/` in the local repository. Compare the JAR/POM filenames with the three GAV fields.

**Step 4: View effective configuration.** Run:

```bash
mvn help:effective-pom
```

Find the `groupId`, `artifactId`, `version`, compiler, and plugin configurations. If you are in a project with a parent/BOM, observe how Maven inherits/manages values.

**Step 5: Make controlled edits.** Change the project version to `1.0.1`, rebuild, and compare the new JAR name. Do not change the Compiler Plugin `version`, as that is the **build plugin** coordinate, not the project version. If another module depends on `1.0.0`, changing the project version does not automatically update every consumer's POM.

### Self-Check Questions

1. How do `groupId`, `artifactId`, and `version` differ in function?
2. How does the GAV of `org.junit.jupiter:junit-jupiter:5.11.4` relate to `scope=test`?
3. Why can a project publish both `.jar` and `.pom` with the same GAV?
4. What coordinates are used to find a `sources` JAR if it exists?
5. What is the difference between `mvn package`, `mvn install`, and `mvn deploy`?
6. Why can two repositories pose a risk if they return different contents for the same GAV?
7. When a child POM does not contain `groupId` and `version` at the top level, where do you check?

Understanding Maven coordinates properly enables you to **read POMs, select dependencies, distinguish modules, inspect repositories, and troubleshoot artifact resolution errors**. The most important rule is to start from the GAV of the target object, then ask **which artifact (extension/classifier), where it is used (scope), and which repository it comes from**.

### Official Apache Maven Documentation

- [Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Naming conventions for groupId, artifactId and version](https://maven.apache.org/guides/mini/guide-naming-conventions.html)
- [Maven Artifacts — coordinates, classifier, extension, baseVersion](https://maven.apache.org/repositories/artifacts.html)
- [Maven Dependencies — coordinates and scopes](https://maven.apache.org/repositories/dependencies.html)
- [Maven Repository Layout](https://maven.apache.org/repositories/layout.html)
- [Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
