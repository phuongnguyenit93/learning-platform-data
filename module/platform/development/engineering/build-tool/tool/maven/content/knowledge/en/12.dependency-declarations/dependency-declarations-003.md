# Reading a Library's POM to Understand Its Accompanying Dependencies

## 1. Why Does Adding One Library Pull In Multiple JARs?

Suppose your project declares only one dependency:

```xml
<dependency>
    <groupId>dev.learning</groupId>
    <artifactId>greeter-lib</artifactId>
    <version>1.0.0</version>
</dependency>
```

However, `greeter-lib` also uses another library, `shared-model`. When Maven resolves a dependency, it does not only download the `greeter-lib` JAR; Maven also reads the **POM describing the `greeter-lib` artifact** to find the dependencies that library declares. Eligible dependencies can enter the application's classpath as **transitive dependencies**.

```text
consumer-app (your application)
    |
    +-- greeter-lib:1.0.0          ← direct dependency
            |
            +-- shared-model:1.0.0 ← transitive dependency
```

It is `greeter-lib`'s POM—not Maven scanning bytecode inside the JAR for `import` statements—that provides the declaration enabling Maven to follow through to `shared-model`.

Lesson objectives:

1. Know how to locate and read the exact `.pom` file of an artifact matching the resolved version.
2. Distinguish information **declared in the library's POM** from dependencies **actually present in the application's tree**.
3. Understand the impact of `scope`, `optional`, `exclusions`, `dependencyManagement`, BOMs, parent POMs, and version selection mechanisms.
4. Use `mvn dependency:tree` to cross-check and investigate paths leading to unexpected dependencies.
5. Practice with a three-module Java 17 project demonstrating how a single dependency can bring along a second dependency.

## 2. What Metadata Does Maven Rely On?

Artifact coordinates are usually represented by **groupId:artifactId:version**, accompanied by `type`/`classifier` when needed. When you declare a dependency on `dev.learning:greeter-lib:1.0.0`, Maven may download two separate file types from the repository:

```text
greeter-lib-1.0.0.jar   ← classes/resources of the library
greeter-lib-1.0.0.pom   ← metadata declaring the project and its dependencies
```

A `.pom` file is fundamentally XML following the Maven Project Object Model. Its file extension in a Maven repository is normally `.pom`, whereas during development in a source repository it is normally named `pom.xml`.

Part of a POM may look like this:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.learning</groupId>
    <artifactId>greeter-lib</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>dev.learning</groupId>
            <artifactId>shared-model</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

This is an example of a **condensed POM**, not proof that a real public artifact exists. In real projects, a POM may contain `<parent>`, `<properties>`, `<dependencyManagement>`, `<profiles>`, `<repositories>`, `<build>`, license metadata, etc. To deduce the exact dependency versions that will be used, you sometimes also need to read the parent POM, BOMs, and the application's own POM.

Most importantly: **the library's POM states which dependencies the library proposes or declares; the application's resolved dependency tree states which artifacts Maven ultimately selected.** These two lists do not necessarily match.

## 3. Where to Find the Right Library POM?

### 3.1. In the Maven Local Repository

By default, Maven stores downloaded or installed artifacts in the local repository inside the user's `~/.m2/repository` directory (which can be changed via settings or Maven parameters).

Rule for turning GAV into a path:

```text
groupId         dev.learning       → dev/learning/
artifactId      greeter-lib        → greeter-lib/
version         1.0.0              → 1.0.0/
POM file                            greeter-lib-1.0.0.pom
```

Typical location on Linux/macOS:

```text
~/.m2/repository/dev/learning/greeter-lib/1.0.0/greeter-lib-1.0.0.pom
```

On Windows:

```text
%USERPROFILE%\.m2\repository\dev\learning\greeter-lib\1.0.0\greeter-lib-1.0.0.pom
```

The Windows path above assumes the local repository uses the default location. If your organization configures a different repository location, check `settings.xml`, environment variables, or appropriate CLI parameters instead of trying to read a nonexistent file.

**Note:** do not edit `.pom` files directly in the local repository to "fix a dependency"; such edits are not reproducible on other machines and can be overwritten when the artifact is re-downloaded. Edit the POM of the project you manage or use deliberate dependency management/exclusion mechanisms.

### 3.2. On a Remote Maven Repository

If an artifact is published to Maven Central or an internal repository, the POM metadata normally resides at a path like:

```text
https://repo.example.invalid/repository/maven-public/
    dev/learning/greeter-lib/1.0.0/greeter-lib-1.0.0.pom
```

The URL above is only illustrative; `example.invalid` is not a downloadable endpoint. For public artifacts, you can use the repository UI or the POM URL from the official repository. For private repositories, Maven may require credentials in `settings.xml`.

You can also ask the Maven Dependency Plugin to resolve a specific POM, if that artifact exists in a configured repository:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:get \
  -Dartifact=dev.learning:greeter-lib:1.0.0:pom \
  -Dtransitive=false
```

The command line above is for **Bash** with the `\` line-continuation character; in PowerShell, type it on one line or use PowerShell's line-continuation syntax:

```powershell
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:get -Dartifact=dev.learning:greeter-lib:1.0.0:pom -Dtransitive=false
```

The artifact syntax is `groupId:artifactId:version[:packaging[:classifier]]`. `pom` selects the POM-type artifact; `-Dtransitive=false` tells it **not** to resolve the entire dependency tree while fetching the artifact. The `dev.learning` example can only be executed after you publish or `mvn install` the sample modules in the hands-on section.

### 3.3. Reading the Exact **Version**

If the application resolves `greeter-lib:1.0.0` while you open the POM of `greeter-lib:1.1.0`, the dependency list may have changed. Similarly, the same `artifactId` with a different `groupId` can be an entirely different library. When looking things up, always record **groupId, artifactId, version, type, classifier, and the repository in use** if there are differences.

## 4. In What Order Should You Read a POM to Understand Dependencies?

When opening a library's POM file, read in these steps:

1. **Identify project coordinates:** `<groupId>`, `<artifactId>`, `<version>`, `<packaging>`. If `groupId` or `version` is missing at the project level, check `<parent>`.
2. **Locate `<dependencies>`:** these are the dependencies directly declared by the project. Note coordinates, `scope`, `optional`, `type`, `classifier`, and `exclusions` if present.
3. **Locate `<dependencyManagement>`:** entries here can provide/coordinate versions and scopes when a dependency is actually used; **they do not automatically add every listed artifact to the classpath**.
4. **Check `<parent>` and `<properties>`:** versions may be `${some.version}`, or dependencies may be inherited from the parent. Reading XML expressions without resolving properties can lead you to the wrong version conclusion.
5. **Check BOM imports:** another POM with `type=pom` and `scope=import` in `dependencyManagement` can manage versions for an entire group of libraries.
6. **Cross-check with the application:** run `dependency:tree` on the application POM because the consumer's scope, exclusions, dependency management, and version conflicts determine the final tree.

### Distinguishing `dependencies` and `dependencyManagement`

Suppose a POM has:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>transport-api</artifactId>
            <version>4.2.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

That **does not mean** `transport-api:4.2.0` automatically appears on the runtime classpath. When `transport-api` is used via a dependency declaration or appears transitively, dependency management can affect the selected version. The consumer's own `dependencyManagement` configuration can override version selection for transitive dependencies. This mechanism differs from declaring a direct dependency.

The `dependencyManagement` section **does not control transitives of Maven plugins** in `<build><plugins>`. Dependencies used to run compiler/test plugins belong to a separate system from project dependencies; do not assume adding application `dependencyManagement` will definitely fix a plugin's dependency.

## 5. Why Might a Dependency in a POM Not Follow Along to the Consumer?

Maven does not place every declaration inside a library's POM onto the application's classpath in the same way. Several fields must be read carefully:

| Field in `<dependency>` | Meaning | Common Impact on Consumer |
| --- | --- | --- |
| `<scope>compile</scope>` | Needed for compiling and running; the default scope if unspecified | Likely to appear transitively on matching classpaths |
| `<scope>runtime</scope>` | Not needed to compile the library's main code, but needed at runtime | Can appear on the consumer's runtime/test classpath |
| `<scope>provided</scope>` | Library expects the environment to provide the dependency | Normally not propagated as a transitive dependency to the consumer |
| `<scope>test</scope>` | Meant for compiling/running the library's tests | Does not propagate down to the consumer in normal library usage |
| `<optional>true</optional>` | Optional dependency of the library | Not pulled automatically through the dependency on that library |
| `<exclusions>` | Excludes a transitive dependency on the specified branch | One path to the artifact is blocked; the artifact can still enter from another branch |
| `<type>`, `<classifier>` | Selects an artifact form other than the default JAR if needed | Affects which artifact is resolved; do not guess from `artifactId` |
| `<version>` | Version declared by the library author | Can be changed by mediation or the consumer's `dependencyManagement` |

Suppose a library declares:

```xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>core-api</artifactId>
        <version>2.0.0</version>
    </dependency>

    <dependency>
        <groupId>org.example</groupId>
        <artifactId>jdbc-adapter</artifactId>
        <version>2.0.0</version>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.example</groupId>
        <artifactId>optional-metrics</artifactId>
        <version>1.0.0</version>
        <optional>true</optional>
    </dependency>

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This is only an **illustrative POM snippet** with hypothetical `org.example` coordinates, not a standalone runnable project.

When a consumer declares a dependency on that library, normally:

- `core-api` may be pulled in for compile/run.
- `jdbc-adapter` may be pulled in along the runtime branch.
- `optional-metrics` does not propagate automatically to the consumer solely from depending on the library above; a consumer wanting that feature must declare the appropriate dependency itself.
- `junit-jupiter` is for testing the library, and does not automatically become a test dependency of the consumer just because the consumer uses the library.

**The final outcome still depends on graph branches, scope applied across the dependency chain, exclusions, and consumer version management.** Do not look at a single `scope` line and claim every module will have the artifact on all classpaths.

### Reading `optional=true` Correctly

`optional=true` does not mean the library does not use the dependency. It means **downstream consumers do not automatically inherit that dependency** via this branch. If a consumer needs the optional functionality, declare the dependency explicitly with the appropriate version and scope.

### Reading `exclusions` Correctly

For example, a consumer does not want to receive `legacy-logger` from `greeter-lib`:

```xml
<dependency>
    <groupId>dev.learning</groupId>
    <artifactId>greeter-lib</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>org.example</groupId>
            <artifactId>legacy-logger</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

`exclusions` is declared **on a single dependency edge**, not as a system-wide ban on an artifact. If another branch also brings in `legacy-logger`, it can still appear. Moreover, excluding a dependency actually needed for real functionality can cause `ClassNotFoundException`/`NoClassDefFoundError` at runtime; understand its effect before excluding.

## 6. Actual Version: The Library's POM Does Not Have the Final Say

Suppose:

```text
consumer-app
├── greeter-lib:1.0.0
│   └── json-api:2.0.0
└── report-lib:1.0.0
    └── json-api:3.0.0
```

The same `groupId:artifactId` arrives at two versions. Maven applies dependency mediation and dependency management rules; it **does not automatically pick the latest release** in every case.

Basic rules:

- **Nearest definition:** Maven usually selects the definition closer to the consumer in the dependency tree.
- **Equal depth:** in a distance tie, the declaration encountered first in dependency traversal order may be chosen.
- **Direct declaration:** the consumer can declare the desired version directly; this is a definition at the nearest depth.
- **Dependency management:** the consumer can control versions of managed dependencies (including applicable transitives); dependency management can take precedence over the nearest rule during resolution.

For example, if the consumer directly declares:

```xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>json-api</artifactId>
    <version>3.0.0</version>
</dependency>
```

then the consumer has explicitly stated the version needed for its dependency, rather than relying solely on what intermediate libraries pull in. This is an illustrative XML example, not referencing a real library.

To manage the version without automatically adding the dependency to the project:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>json-api</artifactId>
            <version>3.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Then **use `mvn dependency:tree` to verify** the selected version and which branch leads to it. Do not assume compatibility is safe simply because a version was forced: if API/ABI differ, the program can still encounter runtime errors.

### A BOM Does Not Bundle Every Dependency into the Application

A common Maven 3-style BOM is a POM containing `<dependencyManagement>` for a group of versions. A consumer imports it with:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>example-bom</artifactId>
            <version>5.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

The BOM above is a hypothetical example. Importing manages the corresponding metadata/versions; **it does not mean all artifacts listed in the BOM are automatically on the classpath**.

## 7. A Library's POM May Require Its Parent and Properties to Be Fully Understood

Many libraries do not hardcode every version inside their own POM file. For example:

```xml
<parent>
    <groupId>dev.learning</groupId>
    <artifactId>library-parent</artifactId>
    <version>1.0.0</version>
</parent>

<artifactId>greeter-lib</artifactId>

<dependencies>
    <dependency>
        <groupId>dev.learning</groupId>
        <artifactId>shared-model</artifactId>
        <version>${project.version}</version>
    </dependency>
</dependencies>
```

This is a child POM excerpt, not a complete project XML. It illustrates:

- `groupId` and `version` of a project can be inherited from the parent.
- `${project.version}` is a Maven expression evaluated in the project context; do not read it as a literal artifact version.
- The parent POM can contain inherited `<dependencyManagement>`, `<properties>`, or `<dependencies>`.
- Both child and parent POMs must be resolvable for Maven to build the artifact's effective model.

**Important:** running `mvn help:effective-pom` from the **consumer application** shows the application's effective POM, and does not automatically substitute for reading each library's full POM. If you need to understand why a library declares a specific version, read the library's POM and related parent/BOMs; then inspect **`dependency:tree` of the consumer** to see the final version selected in the graph.

In POMs with `<profiles>`, conditional dependencies/profiles are not always active. Profile state and property value sources can affect the effective model; do not draw conclusions about the final classpath from a single XML fragment alone.

## 8. Java 17 Practice: Create Three Modules and Read a Library's POM

To avoid depending on an external library that may change, we create a **small local library**, install it into the Maven local repository, and observe the consumer receiving a transitive dependency.

### 8.1. Structure

```text
dependency-lab/
├── pom.xml
├── shared-model/
│   ├── pom.xml
│   └── src/main/java/dev/learning/model/Greeting.java
├── greeter-lib/
│   ├── pom.xml
│   └── src/main/java/dev/learning/greeter/Greeter.java
└── consumer-app/
    ├── pom.xml
    └── src/main/java/dev/learning/app/Main.java
```

Dependency flow:

```text
consumer-app:1.0.0
    └── greeter-lib:1.0.0
            └── shared-model:1.0.0
```

`consumer-app` does not directly declare `shared-model`; this dependency only follows through `greeter-lib`'s POM. The example uses the default `compile` scope for ease of observation.

### 8.2. Root POM — `dependency-lab/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning</groupId>
    <artifactId>dependency-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>shared-model</module>
        <module>greeter-lib</module>
        <module>consumer-app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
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

The root POM has `pom` packaging and holds the parent and module information. Compiler Plugin version `3.13.0` is declared at the root so child modules inherit the configuration; the `maven.compiler.release` property targets Java 17.

### 8.3. Data Module — `shared-model/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.learning</groupId>
        <artifactId>dependency-lab</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>shared-model</artifactId>
    <packaging>jar</packaging>
</project>
```

`groupId` and `version` are inherited from the parent. If Maven cannot find the parent via `../pom.xml` or the local repository, building the module model will fail.

File `shared-model/src/main/java/dev/learning/model/Greeting.java`:

```java
package dev.learning.model;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "Xin chao tu thu vien!";
    }
}
```

### 8.4. Library Module — `greeter-lib/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.learning</groupId>
        <artifactId>dependency-lab</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>greeter-lib</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>dev.learning</groupId>
            <artifactId>shared-model</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

This is **the most important POM in the lesson**: `greeter-lib` directly declares `shared-model` inside `<dependencies>`, without setting `optional=true` and without specifying another scope. The default scope is `compile`, so this dependency is eligible to propagate to the consumer.

File `greeter-lib/src/main/java/dev/learning/greeter/Greeter.java`:

```java
package dev.learning.greeter;

import dev.learning.model.Greeting;

public final class Greeter {
    private Greeter() {
    }

    public static String greet() {
        return Greeting.message();
    }
}
```

### 8.5. Application Module — `consumer-app/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.learning</groupId>
        <artifactId>dependency-lab</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>consumer-app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>dev.learning</groupId>
            <artifactId>greeter-lib</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

Notice that `consumer-app/pom.xml` **only has the `greeter-lib` dependency**; there is no `shared-model` dependency.

File `consumer-app/src/main/java/dev/learning/app/Main.java`:

```java
package dev.learning.app;

import dev.learning.greeter.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.greet());
    }
}
```

`Main` only imports the public API of `greeter-lib`. It does not directly import `Greeting`; this is an appropriate design if the application only uses the intermediate library's API.

### 8.6. Building and Installing the Three Modules into the Local Repository

Requirements: JDK 17+, compatible Maven 3.x, ability to download Maven plugins on the first build.

From the `dependency-lab/` directory containing the root `pom.xml`:

```bash
mvn -version
mvn clean install
```

Because the root POM declares the modules, the Maven reactor builds the parent and modules in dependency order: `shared-model` before `greeter-lib`, then `consumer-app`. The `install` phase installs the artifacts (and corresponding POMs) into the local repository so other Maven invocations can resolve them.

After success, you can inspect the installed files:

```text
~/.m2/repository/dev/learning/
├── dependency-lab/1.0.0/dependency-lab-1.0.0.pom
├── shared-model/1.0.0/shared-model-1.0.0.pom
├── greeter-lib/1.0.0/greeter-lib-1.0.0.pom
└── consumer-app/1.0.0/consumer-app-1.0.0.pom
```

Open the newly installed `greeter-lib-1.0.0.pom`. You will see the project info and the `shared-model` dependency, exactly as declared in `greeter-lib/pom.xml`. With different Maven/consumer-POM versions, parts of the XML may be generated/formatted upon publishing, so rely on the actual contents of the artifact in use.

### 8.7. Viewing the Application's Actual Dependency Tree

From the `dependency-lab/` root, after the install step, run:

```bash
mvn -f consumer-app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
```

The **expected** dependency tree portion is:

```text
dev.learning:consumer-app:jar:1.0.0
\ - dev.learning:greeter-lib:jar:1.0.0:compile
    \ - dev.learning:shared-model:jar:1.0.0:compile
```

In real logs, the plugin normally draws branches using `+-`, `\-`, spaces, and `[INFO]` prefixes. The lines above illustrate the **relational content**, without claiming identical log characters across versions and environments.

Reading the tree from top to bottom: `consumer-app` directly depends on `greeter-lib`; `greeter-lib` depends on `shared-model`; Maven brings `shared-model` into the final result even though the application POM does not declare it.

If using the plugin prefix in a project that already has a suitable plugin version:

```bash
mvn -f consumer-app/pom.xml dependency:tree
```

That is the short form for the same purpose. The full plugin coordinate form above pins version `3.8.1` for the lab.

### 8.8. Running Java to Verify the JARs on the Classpath

In this project, the application's classes live in **three separate JARs**. The `consumer-app` JAR is not a *fat JAR* and does not bundle `greeter-lib`/`shared-model`, so running it directly with `java` requires supplying all three JARs.

**Bash on Linux/macOS** (from the `dependency-lab/` root):

```bash
java -cp "consumer-app/target/consumer-app-1.0.0.jar:greeter-lib/target/greeter-lib-1.0.0.jar:shared-model/target/shared-model-1.0.0.jar" dev.learning.app.Main
```

**Windows PowerShell** (using `;` as the classpath separator):

```powershell
java -cp "consumer-app\target\consumer-app-1.0.0.jar;greeter-lib\target\greeter-lib-1.0.0.jar;shared-model\target\shared-model-1.0.0.jar" dev.learning.app.Main
```

The **exact stdout line of the program**:

```text
Xin chao tu thu vien!
```

This Java command is a runtime verification; Maven resolves dependencies at build time, whereas when running manually with `java -cp`, you must supply the complete classpath yourself. In real applications, you can use a launch plugin, container, Spring Boot packaging, or an appropriate assembly/shade mechanism instead of concatenating JAR paths manually.

### 8.9. Experiment on Direct vs. Indirect Dependencies

If you edit `Main.java` to **directly import `dev.learning.model.Greeting`**, it may still compile because `shared-model` is present on the compile classpath transitively. However, this couples your code to a library that the application's POM does not directly declare; if `greeter-lib` changes or drops the `shared-model` dependency, the application's build can suddenly fail.

**Good maintenance rule:** if your source **directly uses an artifact's API**, consider declaring that artifact **directly** in `consumer-app/pom.xml`. Transitive dependencies are useful, but should not replace declarations for dependencies your code genuinely uses.

## 9. Investigating Unexpected Dependencies in Real Projects

Recommended workflow:

**Step 1 — identify the appearing artifact:** read the full GAV, type, classifier, and scope from `dependency:tree`. If Maven chose a different version than expected, record that actual version for investigation.

**Step 2 — find the path from the application:** see which branch brings that artifact in; there may be multiple paths, and Maven only displays the nodes selected by the resolution algorithm.

**Step 3 — open the POM of the intermediate direct dependency:** look at `<dependencies>`, `scope`, `optional`, `exclusions`, and parent/BOM POM sources if needed. This answers: "Which library declared it, and how?"

**Step 4 — inspect the consumer POM:** read dependency management, BOMs, exclusions, direct declarations, and profiles. This answers: "Did the consumer alter the result?"

**Step 5 — re-run `dependency:tree` after changes:** verify the graph changed as intended; run compile/test/integration tests to detect API incompatibility.

Some practical commands:

```bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.example:json-api
mvn dependency:tree -Dscope=runtime
mvn dependency:analyze
mvn help:effective-pom
```

- `-Dincludes` can filter by coordinates to locate relevant artifacts/branches; full filter syntax is in the Maven Dependency Plugin documentation.
- `-Dscope=runtime` filters the tree for runtime purposes; it does not edit dependencies.
- `dependency:analyze` helps detect some dependencies that are used yet only transitively declared, or declared yet unused according to bytecode analysis; this is a **supporting signal**, not absolute proof (e.g., reflection and dynamic loading can be hard to detect).
- `help:effective-pom` shows the effective POM of the **project running Maven**.

**Do not change versions or exclusions based solely on the tree without tests.** Removing a library that looks "redundant" can break other features at runtime, especially in applications using reflection, service loaders, or SPI.

## 10. Special Pitfalls When Reading POMs

### 10.1. Library Has a POM Entry, but the Dependency Is Not Downloaded

Seeing a dependency in `<dependencies>` that is absent from the consumer's `dependency:tree` can be caused by `scope=test/provided`, `optional=true`, `exclusions`, inactive profiles, or mediation dropping a version. Before concluding the plugin is broken, check each of those factors.

### 10.2. Tree Shows a Dependency, but the Open POM File Does Not

The dependency may come from **another branch**, from a parent, or from a further transitive dependency. You might also have opened the POM of a **different version** from the resolved one. Read the GAV and branch path in the tree and trace back through each POM.

### 10.3. Multiple Paths Lead to the Same Artifact

Maven mediates version conflicts according to the stated rules and configuration. Do not conclude "two paths means Maven puts two JAR versions on the classpath." The final tree normally has one selected version for matching artifact coordinates; tools/versions may offer modes to display omitted nodes when debugging.

### 10.4. Parent/BOM Makes the Version Look "Missing"

If a `<dependency>` lacks `<version>`, the version may be provided by `dependencyManagement` from the current POM, parent, or BOM. If a property holds `${lib.version}`, you must find the real value's source. Do not replace every missing version with a guessed one before understanding how the project manages dependencies.

### 10.5. Plugin Dependencies Are Not Project Dependencies

A POM's `<build><plugins>` contains Maven Compiler Plugin, Surefire, or Shade Plugin. Plugins have their own dependencies for **running the plugin**, which do not automatically become compile/runtime dependencies of the application. Inspect the right graph: project dependencies and plugin dependencies are two separate scopes.

### 10.6. POM Metadata Differs from the JAR File

A POM does not describe every class or guarantee that a JAR contains all classes you expect. Conversely, a JAR may carry shaded/relocated code. If the issue is `ClassNotFoundException`, combine inspecting the dependency graph, JAR contents, actual classpath, and the publisher's guide.

## 11. Checklist Before Concluding "What Does This Library Bring Along?"

- [ ] Identified the exact **GAV/type/classifier/version** of the library resolved by the application.
- [ ] Located the exact `.pom` file in the local/remote repository, not just read a README page.
- [ ] Read `<dependencies>` and distinguished direct from transitive.
- [ ] Checked `scope`, `optional`, and `exclusions` for each notable dependency.
- [ ] Distinguished `dependencyManagement` and BOMs from dependencies actually added to the graph.
- [ ] Traced parent POM/properties if version or `groupId` is inherited.
- [ ] Checked `mvn dependency:tree` of the **consumer**, not just the library's own tree.
- [ ] Checked version conflicts and the application's version management policies.
- [ ] If source code uses APIs of a transitive artifact, evaluated declaring it as a direct dependency.
- [ ] When changing a version or exclusion, ran build/tests and verified runtime.
- [ ] Did not edit POMs inside `~/.m2/repository` to "patch" dependencies locally on a personal machine.

**Remember:** a library's POM is an **input declaration of dependencies**; Maven Resolver combines POMs across the graph with the **consumer's** scope, `optional`, exclusions, parent/BOM, and dependency management to determine the **final classpath**. To know "what this library can pull in," read its POM; to know "what the application is actually using," run `dependency:tree`.

## Official References

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Introduction to Optional and Excludes Dependencies](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven Dependency Plugin — dependency:get](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
