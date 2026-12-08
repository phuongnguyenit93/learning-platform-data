# External Library Dependencies and Inter-Module Dependencies in Maven

## 1. The Practical Problem: Two Kinds of Dependencies, One Resolution Mechanism

In a Java application, source code usually needs two groups of libraries:

1. **External dependencies:** artifacts published by Apache, the community, vendors, or other organizations—for example `org.apache.commons:commons-lang3`, JUnit, Jackson, or a JDBC driver. Maven fetches the artifact and its POM information from local/remote repositories according to configuration.
2. **Internal inter-module dependencies:** one module in your own system provides classes or APIs to another module. For instance, module `app` uses the `Greeter` class provided by module `core`.

In Maven, both are declared in **`<dependencies>` of the consuming module**. Maven does not use a special tag exclusively for "libraries in the same repository." The actual relationship is determined by **artifact coordinates**; the Reactor builds related modules together in one run, but **does not automatically replace dependency declarations**.

```text
                           Maven repositories
                                  │
                                  │ external dependency
                                  ▼
                          commons-lang3.jar
                                  ▲
                                  │ compile dependency
                                  │
        Maven Reactor            core
       ┌────────────┐      ┌───────────────┐
       │  root POM  │      │  core/pom.xml │
       │ modules:   │─────▶│  Greeter.java │
       │  - core    │      └───────────────┘
       │  - app     │                 ▲
       └────────────┘                 │ internal dependency
                                      │
                            ┌──────────────────┐
                            │ app/pom.xml      │
                            │ Main.java, tests │
                            └──────────────────┘
```

What to understand and verify in practice:

- `core` **directly declares** Commons Lang because `core`'s code calls that library's API.
- `app` **directly declares** a dependency on the `core` artifact because `app`'s code calls `Greeter`.
- Commons Lang can enter **`app`'s dependency graph transitively** via `core`, subject to scope and resolution rules.
- Root `<modules>` only tells Maven which projects are built in the same Reactor run; that declaration does not automatically put the `Greeter` class on `app`'s classpath.

A clear POM must express relationships in the right place so the build succeeds on a fresh machine rather than working only because the IDE attached libraries automatically.

## 2. Artifact Coordinates and How Maven Locates Libraries

A dependency normally looks like:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
```

This is an **XML snippet placed inside `<dependencies>`**, not a complete `pom.xml`. Key components:

| Element | Meaning | In the Example |
| --- | --- | --- |
| `groupId` | Publishing group or organization | `org.apache.commons` |
| `artifactId` | Artifact name within the group | `commons-lang3` |
| `version` | Requested version | `3.14.0` |
| `type` | Artifact type, defaulting to `jar` for regular dependencies | No need to declare |
| `classifier` | Variant of the same artifact if present, such as `tests` or `sources` | Not used |
| `scope` | Classpaths and dependency propagation range | Default `compile` |
| `optional` | Limits dependency propagation to projects consuming this library | Default not optional |
| `exclusions` | Excludes a transitive dependency across a specific edge | Not used |

When Maven needs a dependency, it checks the local repository first and uses remote repositories/mirrors per policy to download the artifact and its corresponding POM. **Adding a dependency to a POM does not mean that JAR is embedded into the output JAR.** With standard `jar` packaging, Maven compiles application classes and builds the module's JAR; dependent libraries remain separate artifacts unless an appropriate packaging mechanism is used.

### 2.1. External Libraries Do Not Belong in Source Control

With Maven, the right approach is to declare Commons Lang by coordinates, pin the version, and let the tool resolve it. There is no need to copy `commons-lang3.jar` manually into `src/main/java` or a `lib` folder and add the classpath only in the IDE.

This declaration approach ensures:

- Anyone cloning the repository and any CI agent know which artifacts are needed.
- Maven can analyze direct and transitive dependencies.
- Versions can be managed centrally in a parent POM or BOM.
- License, vulnerability, and dependency-graph inspection tools have structured data.

However, successful resolution also depends on allowed repositories, network, credentials, local cache, metadata, and organizational artifact policies. Maven **does not guarantee** that arbitrary coordinates exist.

### 2.2. Module Dependencies Are Also Artifact Dependencies

Suppose `core/pom.xml` has:

```xml
<groupId>edu.demo</groupId>
<artifactId>core</artifactId>
<version>1.0.0</version>
```

When `app` needs classes from `core`, `app/pom.xml` has the dependency:

```xml
<dependency>
    <groupId>edu.demo</groupId>
    <artifactId>core</artifactId>
    <version>1.0.0</version>
</dependency>
```

Here `edu.demo:core:1.0.0` has the same meaning as any other Maven artifact. Maven can find the matching build in the running Reactor or in a repository that already holds the artifact, depending on the command and context. A directory path like `../core` is **not** part of a dependency declaration.

If two modules live in the same repository but `app` does not declare `core` as a dependency, having the root list both in `<modules>` is not enough for `app` to compile `import edu.demo.core.Greeter;`.

## 3. Three Relationships Frequently Confused in Multi-Module Projects

| Relationship | Declaration | Function |
| --- | --- | --- |
| POM inheritance | `<parent>` in child POM | Receives configuration, properties, and dependency/plugin management per Maven rules |
| Module aggregation | `<modules><module>...` in root POM | Collects projects for a single Maven Reactor build |
| Artifact dependency | `<dependencies><dependency>...` in consuming module | Tells module code which libraries are needed for compile/runtime/test |

All three can be used in one project, but **they do not substitute for one another**. For example, module `app` inheriting the same parent POM as `core` does not allow `app` to automatically import classes from `core`. Having the parent manage `core`'s version in `dependencyManagement` also **does not** put `core` onto every child module's classpath automatically.

The Maven Reactor orders projects based on declared relationships, among which **actual project-to-project dependencies** are a primary basis. Module name ordering in `<modules>` is not an instruction forcing `app` to build before `core` when `app` depends on `core`. An entry in `dependencyManagement` **does not create a dependency edge** for the Reactor to order by.

## 4. Complete Example: `core` Uses Commons Lang, `app` Uses `core`

The example below is a multi-module Java 17 project with JUnit Jupiter tests. It illustrates **external library dependencies**, **internal module dependencies**, **transitive dependencies**, how the Maven Reactor builds, and how to assemble a **runtime classpath** to run from the terminal.

The versions below are specific choices so the example can be verified, **not claims of the latest versions**. JDK 17 or newer, a compatible Maven 3, and permission to download dependencies/plugins from allowed repositories are required.

### 4.1. File Structure

```text
dependency-demo/
├── pom.xml
├── core/
│   ├── pom.xml
│   └── src/main/java/edu/demo/core/Greeter.java
└── app/
    ├── pom.xml
    ├── src/main/java/edu/demo/app/Main.java
    └── src/test/java/edu/demo/app/GreeterTest.java
```

The root holds shared configuration and lists the two modules. `core` is a library. `app` contains the main program and a unit test.

### 4.2. Root `pom.xml`: Parent + Aggregator

File `dependency-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>edu.demo</groupId>
    <artifactId>dependency-demo</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>core</module>
        <module>app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <commons-lang3.version>3.14.0</commons-lang3.version>
        <junit.version>5.10.2</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>${commons-lang3.version}</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.2.5</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

Explanation:

- `packaging=pom` and `<modules>` make the root act as an **aggregator**. The root does not produce an application JAR itself.
- The child POMs below declare `<parent>` to inherit `groupId`/`version` and Java 17 properties.
- `dependencyManagement` **manages versions** of Commons Lang and JUnit; it does not place the two libraries into every module yet.
- `pluginManagement` manages Compiler/Surefire/JAR Plugin versions; standard bindings of `jar`-packaged modules apply the corresponding goals during the build.
- Configuration uses `maven.compiler.release=17`, yet Maven still must run on a JDK supporting Java 17. It does not download a JDK automatically.

### 4.3. `core/pom.xml`: Declaring an External Library

File `dependency-demo/core/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>edu.demo</groupId>
        <artifactId>dependency-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>core</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
    </dependencies>
</project>
```

Module `core` **actually uses Commons Lang** because it has a dependency inside `<dependencies>`. The version is omitted in the child POM because the parent already manages it. `scope` is also omitted, corresponding to **`compile`** by default.

File `dependency-demo/core/src/main/java/edu/demo/core/Greeter.java`:

```java
package edu.demo.core;

import org.apache.commons.lang3.StringUtils;

public final class Greeter {
    private Greeter() {
    }

    public static String greeting(String name) {
        if (StringUtils.isBlank(name)) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Hello, " + StringUtils.capitalize(name.trim()) + "!";
    }
}
```

This class directly calls `StringUtils.isBlank()` and `StringUtils.capitalize()` from the external library. Therefore `core` needs Commons Lang on its **compile classpath** and on the **runtime classpath** of any program using `Greeter`.

### 4.4. `app/pom.xml`: Declaring Inter-Module and Test Dependencies

File `dependency-demo/app/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>edu.demo</groupId>
        <artifactId>dependency-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>app</artifactId>

    <dependencies>
        <dependency>
            <groupId>edu.demo</groupId>
            <artifactId>core</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.6.1</version>
                <executions>
                    <execution>
                        <id>copy-runtime-libraries</id>
                        <phase>prepare-package</phase>
                        <goals>
                            <goal>copy-dependencies</goal>
                        </goals>
                        <configuration>
                            <includeScope>runtime</includeScope>
                            <outputDirectory>${project.build.directory}/lib</outputDirectory>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

Explanation of relationships:

- `app` inherits from the parent, yet **the dependency on `core` must be declared explicitly**. This module's `${project.version}` is `1.0.0`; that pattern fits examples where modules release at the same version. If modules use separate versions, the exact version of `core` must be declared.
- `junit-jupiter` is only a **test** dependency of `app`; its version is managed in the parent. It does not propagate into product runtime.
- The `maven-dependency-plugin:copy-dependencies` goal is bound to `prepare-package` to populate `app/target/lib` with the dependencies needed when running. `includeScope=runtime` in this goal includes `runtime`- and `compile`-scoped dependencies, **excluding dependencies used only for `test`**.
- This is a choice **solely for running the demo with `java -cp`**. Copying JARs into `target/lib` does not turn `app-1.0.0.jar` into a "fat JAR." In real projects, you may use a distribution, Maven Shade Plugin, launcher, or container image depending on deployment strategy.

File `dependency-demo/app/src/main/java/edu/demo/app/Main.java`:

```java
package edu.demo.app;

import edu.demo.core.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.greeting("maven"));
    }
}
```

File `dependency-demo/app/src/test/java/edu/demo/app/GreeterTest.java`:

```java
package edu.demo.app;

import edu.demo.core.Greeter;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreeterTest {
    @Test
    void formatsValidName() {
        assertEquals("Hello, Maven!", Greeter.greeting("maven"));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
                     () -> Greeter.greeting("   "));
    }
}
```

The two tests call module `core`'s public API via the `app → core` dependency. They indirectly use Commons Lang because `Greeter.greeting` uses it at runtime. `app` **does not need to declare Commons Lang directly** in the example because `app`'s source code does not import Commons Lang APIs.

### 4.5. Running the Build and Program

From the `dependency-demo/` directory:

```bash
mvn -B clean verify
```

Maven Reactor collects the root, `core`, and `app`, building them in dependency order. Typically `core` is packaged before `app` needs that artifact. With a valid example and a proper Maven/JDK/repository environment:

- Module `core` compiles `Greeter.java` and produces `core/target/core-1.0.0.jar`.
- Module `app` compiles `Main.java`, compiles `GreeterTest.java`, and Surefire executes **2 passing tests**.
- During `app`'s `prepare-package` phase, Dependency Plugin copies runtime libraries into `app/target/lib`.
- Module `app` creates the JAR `app/target/app-1.0.0.jar`.

Important files after the build:

```text
core/target/core-1.0.0.jar
app/target/app-1.0.0.jar
app/target/classes/edu/demo/app/Main.class
app/target/test-classes/edu/demo/app/GreeterTest.class
app/target/lib/core-1.0.0.jar
app/target/lib/commons-lang3-3.14.0.jar
app/target/surefire-reports/...
```

The diagram lists only the outputs to inspect; plugins may create additional files/directories. To verify runtime libraries were copied properly, check the files in `app/target/lib`; if absent, check the logs of the `copy-dependencies` goal and scope configuration.

**Linux/macOS**, at the root directory:

```bash
java -cp "app/target/classes:app/target/lib/*" edu.demo.app.Main
```

**Windows PowerShell**, at the root directory:

```powershell
java -cp "app\target\classes;app\target\lib\*" edu.demo.app.Main
```

The stdout **of this standalone Java command** is:

```text
Hello, Maven!
```

`:` separates classpath entries on Unix; Windows uses `;`. The `lib/*` pattern is Java classpath wildcard syntax to include all JARs directly in that directory on the classpath; the shell does not need to expand the wildcard itself. `app/target/classes` holds `Main`, while `app/target/lib` holds `core` and the required external library.

Do not use `java -jar app/target/app-1.0.0.jar` for this example: no `Main-Class` is declared in the manifest and the regular JAR does not contain dependencies. Creating an executable JAR or fat JAR requires a dedicated packaging mechanism and verifying the actual runtime classpath.

### 4.6. Proving Transitivity with the Dependency Graph

From the root, run:

```bash
mvn -pl :app -am org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

`-pl :app` selects the project whose `artifactId` is `app`; `-am` includes the projects needed within the Reactor for the run. The `tree` goal may print dependency trees for multiple selected projects, depending on the Reactor; look for the section corresponding to `app`.

The **conceptual** relationship path to observe:

```text
edu.demo:app:jar:1.0.0
+- edu.demo:core:jar:1.0.0:compile
|  \- org.apache.commons:commons-lang3:jar:3.14.0:compile
\- org.junit.jupiter:junit-jupiter:jar:5.10.2:test
   \- ... required JUnit components ...
```

This is a **simplified diagram, not verbatim Maven output**; the real tree includes JUnit's transitive dependencies, branches, and Maven Dependency Plugin formatting. What to recognize is `app → core → commons-lang3`, with JUnit on the `test` branch.

You can filter to check Commons Lang:

```bash
mvn -pl :app -am org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree -Dincludes=org.apache.commons:commons-lang3
```

When filtering, intermediate lines along the dependency path may still appear to show the parent of the matching artifact. The `-am` scope does not permanently install artifacts into the local repository; it uses modules present in the current Reactor.

## 5. Direct Dependencies, Transitive Dependencies, and Declaring in the Right Place

### 5.1. Direct and Transitive

In the example:

- For `core`, Commons Lang is a **direct dependency**: it appears directly in `core/pom.xml`.
- For `app`, `core` is a **direct dependency**.
- For `app`, Commons Lang is a **transitive dependency** along the edge `app → core → commons-lang3`.

Maven reads dependency POMs to build the **dependency graph**. Maven can collect multiple transitive levels, then apply scope, `optional`, exclusions, dependency management, and conflict mediation to compute the final classpath.

**Practical rule:** whichever module directly `import`s and calls a library's API should declare a direct dependency on that library. Do not intentionally use an external library merely because it happens to arrive via another dependency. If tomorrow `core` stops using Commons Lang, the transitive dependency in `app` may disappear; at that point `app` code directly importing `StringUtils` can suddenly fail to compile.

### 5.2. Why Can the Same JAR Appear Along Multiple Paths?

Imagine:

```text
app
├── lib-a:1.0 ──> common-util:1.2
└── lib-b:2.0 ──> common-util:2.0
```

In Maven 3, the common mediation rule is **nearest definition**: the version closer to the consuming module in the tree takes priority; at equal depth, declaration order may decide. **This is not an algorithm that always selects the latest version.**

To avoid depending on accidental tree positions, deliberately manage/declare versions in the POM or `dependencyManagement`. After every change, inspect `dependency:tree` and run tests, because a version chosen by resolution is not guaranteed to be API/binary compatible.

### 5.3. Dependency Graph Structure Is Not Runtime Packaging

`dependency:tree` answers "which artifacts did Maven resolve in the graph with which scopes?" It does not prove that the final JAR file contains all classes and runtime dependencies.

There can be:

- **Regular JAR:** contains the module's own classes/resources; dependencies must be provided via a separate classpath.
- **WAR:** separates libraries according to webapp packaging rules and `provided`.
- **Executable/fat JAR:** packaged by a plugin or framework embedding libraries via its own mechanism.
- **Container image:** copies artifacts and dependencies into an image per Dockerfile/build pipeline.

Before deploying, verify your project's actual packaging method rather than inferring it from `mvn package` returning `BUILD SUCCESS`.

## 6. Dependency Scope: Which Classpath Does a Library Appear On?

Scope governs where Maven uses a dependency across **compile**, **runtime**, and **test**, and how it propagates. In a standard Java POM:

| Scope | Where Used? | Example | Notes When Applying |
| --- | --- | --- | --- |
| `compile` (default) | Compile, runtime, and test classpaths | Commons Lang imported by `core` | Can propagate to consuming modules |
| `provided` | Compile and test, not on normal runtime classpath | Servlet API supplied by container | Should not be packaged redundantly with container |
| `runtime` | Runtime and test, not on normal compile classpath | JDBC driver when code compiles against `java.sql` | Unsuitable if main code directly imports classes from that library |
| `test` | Compiling and running tests of the current module | JUnit, Mockito | Does not propagate as a test dependency of consuming applications |
| `system` | Uses a manually specified local file | Legacy unpublished JAR | Should be avoided because it is hard to reproduce and Maven does not fetch it from repositories |
| `import` | Used only with `type=pom` inside `dependencyManagement` | BOM | Not a classpath scope for regular Java dependencies |

**A specific scope can transform along a transitive path**; not every dependency carrying `compile` in a child project necessarily keeps the same scope when reaching distant projects. For example, if `app` declares `core` as a `test` dependency, `core`'s Commons Lang does not become a `compile` dependency for the `app` application.

Try a wrong scenario:

```xml
<dependency>
    <groupId>edu.demo</groupId>
    <artifactId>core</artifactId>
    <version>1.0.0</version>
    <scope>test</scope>
</dependency>
```

If you put this snippet into `app/pom.xml` of the example, `Main.java`, which imports `Greeter`, will no longer have that dependency on the production compile classpath and **may fail in the `compile` phase**. `test` scope is only valid when `core` is genuinely used in `app`'s tests, not in production code.

Conversely, keeping `junit-jupiter` at `scope=test` is right because `GreeterTest.java` uses it, while `Main.java` does not need JUnit when running.

## 7. Version Management: `dependencies` vs. `dependencyManagement`

### 7.1. One Place Specifies Versions, Each Module Picks the Libraries It Needs

In the example root:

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

This is a **POM snippet** meaning "if modules inherit the corresponding dependency declaration without picking their own version, use the managed version." It **does not** automatically add Commons Lang to every module.

Because `core` uses `StringUtils`, it declares:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
```

`app` does not import Commons Lang, so it does not need a direct declaration for Commons Lang. If `app` later begins importing `StringUtils`, add a direct dependency in `app` rather than relying on the accidental existence of the transitive edge.

### 7.2. Managing Versions Across Modules

When modules release at the same version, `app`'s dependency on `core` can use `${project.version}` as in the example. This is a repository design convention, **not a mandatory Maven requirement**.

If `core` is at version `2.4.0` while `app` is at version `1.7.0`, using `${project.version}` in the `core` dependency can pick **the wrong coordinates**. When modules have independent version lifecycles, `core`'s dependency version must be managed explicitly (e.g., via a property or controlled `dependencyManagement`). Do not use directory paths to replace versions.

### 7.3. A BOM Resolves a Set of Versions, Without Adding Libraries Automatically

A BOM is a POM carrying a dependency management list. A module/parent can import a BOM in `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

The coordinates `com.example.platform:platform-bom:1.0.0` are a **hypothetical example**, not an artifact to download to run the demo in Section 4. A BOM is helpful for managing many mutually compatible libraries, yet **neither creates a runtime dependency** nor forces every module to use all libraries in the BOM.

### 7.4. Plugin Dependencies Are Not Application Dependencies

Project `<dependencies>` govern the application/test classpath. `<build><plugins>` and `<plugin><dependencies>` have a different role: configuring build execution tools and libraries serving the plugin itself. Do not add Commons Lang to the Compiler Plugin's dependencies expecting `Main.java` to see it, nor use project `<dependencies>` to "install additional Maven plugins."

## 8. Reactor: When Are Internal Dependencies Resolved from Source, and When Are Artifacts Needed?

### 8.1. Building the Whole Reactor

From the root with `<modules>`:

```bash
mvn -B clean verify
```

Maven collects all modules, builds the inter-project dependency graph, and builds in an order that satisfies requirements. In the example, `core` is built before `app` because `app` depends on `core`. Module `app` can consume `core`'s artifact within the **same Maven session** without the user having to run `mvn install` beforehand.

This differs from opening a terminal separately inside the `app` module without supplying the `core` module to the Reactor: in that case, Maven may have to look for the `edu.demo:core:1.0.0` artifact in local/remote repositories.

### 8.2. Building Only `app` and the Modules `app` Needs

From the root:

```bash
mvn -B -pl :app -am clean verify
```

- `-pl :app` selects the project with `artifactId` `app`.
- `-am` instructs Maven to also build the Reactor projects `app` needs, e.g., `core` (and related projects per Reactor rules).
- `clean verify` runs lifecycle phases on the selected set of projects.

Do not confuse with:

```bash
mvn -B -pl :app verify
```

The command without `-am` **does not automatically include `core`**. On a machine that already has a matching `core` artifact in the cache, it may still work, while on a clean agent it can fail with an inability to resolve `edu.demo:core:1.0.0`.

### 8.3. Building Individual Modules and the `install` Command

You can use:

```bash
mvn -B -pl :core -am install
```

When successful, the `core` artifact is installed into the local repository of **the environment running the command**. Afterward, provided the parent POM and required dependencies are also resolvable, a separate `app` build can find `core` via the local repository.

However, `mvn install` **does not publish artifacts to a remote repository** for all other machines to access. When CI runs on a fresh agent, an artifact existing only in an older agent's local repository will not help CI resolve it. To share released artifacts across independent builds, an organization must use controlled repository/artifact publication.

### 8.4. Circular Dependencies Between Modules

If `core` declares a dependency on `app` and `app` declares a dependency on `core`, the Maven Reactor cannot order them because of a **circular dependency**. The solution is to fix the API/module design: extract shared interfaces or code into a lower-level module, or reverse the dependency direction. Reordering `<module>` elements in the root does not cure a true dependency cycle.

## 9. `optional` and `exclusions`: Controlling Transitive Dependencies

### 9.1. Optional Dependencies

A library may declare a dependency to support an optional feature:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>optional-adapter</artifactId>
    <version>1.0.0</version>
    <optional>true</optional>
</dependency>
```

This is **illustrative**, not a runnable artifact in the demo. For the project declaring this dependency, the library can still be used in that project's code. However, when another project depends on that project, the optional dependency **does not automatically propagate** to the consuming project.

If an application genuinely needs the optional adapter, it should declare the dependency directly in its own POM. Do not mark `optional=true` merely to hide download errors; that can cause `ClassNotFoundException` at runtime when the consumer invokes the feature needing the adapter.

### 9.2. Exclusions

Suppose a third-party library pulls in an old artifact that the project does not want to use. You can exclude it **on the dependency edge pulling that artifact in**:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-sdk</artifactId>
    <version>2.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example</groupId>
            <artifactId>unneeded-codec</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

The `com.example` coordinates in this snippet are **illustrative placeholders**, not part of the runnable project. An exclusion is not a mechanism to strip an artifact from **every** dependency path across the entire graph: if another path also pulls in that artifact, it can still appear.

Only use exclusions after inspecting the reason and `dependency:tree` output, then running integration tests. Excluding a library actually used by code at runtime can let the build compile cleanly yet fail the application with `NoClassDefFoundError`.

### 9.3. Controlling Version Conflicts Systematically

If two libraries require different versions of the same artifact, Maven picks according to dependency mediation rules. Adding `<dependencyManagement>` can help pin the version, yet compatibility must be verified. A newer library release does not guarantee old APIs remain or bytecode matches the running JDK.

Prefer approved specific versions and verifiable dependency graphs; limit version ranges, uncontrolled snapshots, and classpath hacks that differ between IDE and CI.

## 10. Evidence-Based Verification of the Classpath and Dependency Graph

### 10.1. Reading the Dependency Tree

In a multi-module project, use an explicit version of the Maven Dependency Plugin:

```bash
mvn -pl :app -am org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

The command can print trees for modules built in the same session; locate the `app` section. If you need output for only a single module after `core` has already been resolved/installed, you can target that module's POM directly. Do not treat `-pl` selecting a module as proof that other internal artifacts automatically exist in the local repository.

### 10.2. Comparing Effective POM and Declared Dependencies

```bash
mvn -pl :app help:effective-pom
```

The effective POM helps check whether the parent has brought `dependencyManagement` and plugin versions down to the module. Remember, however: `dependencyManagement` and `dependencies` are two different sections. An artifact appearing only in version management is not guaranteed to appear in the dependency graph or classpath.

### 10.3. Checking Runtime Classpath and Artifacts

In the example:

```bash
mvn -B clean verify
jar tf app/target/app-1.0.0.jar
```

The regular `app` JAR is expected to contain `edu/demo/app/Main.class`; by itself it does not bundle `edu/demo/core/Greeter.class` or Commons Lang. Those JARs are placed separately in `app/target/lib` by the Dependency Plugin.

An easier check to understand than reading logs alone is running `java -cp` as in Section 4.5. If Commons Lang is missing from the runtime classpath, `Greeter` can throw an error when trying to load/call `StringUtils`; thus both tests and runtime execution commands have value and do not replace each other.

### 10.4. Comparing the Dependency Graph Against Build Reports

When results differ across machines, cross-check:

- Exact dependency coordinates (`groupId`, `artifactId`, `version`, `type`, `classifier`).
- Scope, `optional`, exclusions, and `dependencyManagement` from the effective POM.
- Maven/JDK/plugin versions and repositories/mirrors.
- Which modules are present in the Reactor and which are fetched solely from local/remote repositories.
- How many tests actually ran in Surefire reports, rather than only looking at `BUILD SUCCESS`.
- Artifact contents and runtime classpath after packaging.

In particular, `dependency:tree` does not necessarily reveal classpath conflicts in every launcher outside Maven (IDE, deploy scripts, Java application servers). You must check **how the application is actually launched**.

## 11. Common Mistakes When Using External Libraries and Internal Modules

| Symptom | Source of Error to Check | How to Check and Fix |
| --- | --- | --- |
| `package org.apache.commons.lang3 does not exist` | Missing direct dependency in the module using `StringUtils`, wrong scope, or failed resolution | Inspect `core/pom.xml`, `dependency:tree`, and compile classpath |
| `package edu.demo.core does not exist` in `app` | `app` does not declare dependency on `core` or wrong version | Declare dependency on `edu.demo:core:...`, use Reactor with `-am` |
| `Could not find artifact edu.demo:core:jar:1.0.0` | Building `app` alone without `core` in Reactor/cache/repository | Run from root with `-pl :app -am` or publish/install `core` properly |
| `Could not find artifact commons-lang3` | Wrong GAV, repository/mirror/credential/network | Check coordinates, `settings.xml`, local repo, and underlying error in logs |
| `NoClassDefFoundError: ...StringUtils` at runtime | Commons Lang missing from runtime classpath despite compile succeeding | Check scope, `target/lib`, Java command, and artifact packaging |
| `NoSuchMethodError` after upgrading a library | Version conflict or runtime using API of a different version | Check dependency mediation, graph, and final classpath |
| Only one module runs tests while the other does not | Module selection and Surefire/test discovery differences | Check `Reactor Build Order`, `-pl`, `-am`, and per-module Surefire reports |
| Dependency exists in parent yet module cannot see it | Declared in `dependencyManagement`, not in `dependencies` | The consuming module must declare the actual dependency |
| Test library appears in runtime JAR | Wrong scope declared or packaging plugin configured too broadly | Set `scope=test`, check copy/package configuration |
| `app` builds in IDE but CI compile fails | IDE auto-added module/library while Maven graph lacks dependency | Fix the POM, not just IDE classpath settings |
| Reactor reports cyclic references | Two or more modules depend on each other in a cycle | Fix module architecture and dependency direction, not `<modules>` order |
| Transitive dependency disappears after an update | Library publisher changed POM, scope, `optional`, or exclusions | Whichever module uses the API directly should declare a direct dependency |
| `dependency:copy-dependencies` creates an unexpected directory | Wrong output directory/scope/plugin execution or goal did not run | Inspect `app/pom.xml`, `prepare-package` phase, `includeScope`, and logs |

An important warning: if you see a "missing JAR" error and manually copy a file into the project, you can mask version/scope issues. The build then depends on machine state and becomes hard to reproduce on CI.

## 12. Completion Checklist When Integrating Dependencies

1. **Which module uses which API?** Each module that directly imports a library needs the corresponding direct dependency.
2. **Are coordinates right?** Verify `groupId`, `artifactId`, `version`/`type`/`classifier` as needed, and artifact source.
3. **Who manages the version?** Does the parent/BOM manage it; did a module accidentally specify a different version?
4. **Is the scope right?** `compile` for compile/runtime libraries; `test` for JUnit; `provided`/`runtime` only when justified.
5. **Are internal dependencies actually declared?** Not substituted by `<modules>` or `<parent>`.
6. **Does the Reactor include required modules?** For builds selecting only `app`, use `-pl` and `-am` appropriately.
7. **Are you relying on a transitive dependency for direct API imports?** If so, declare a direct dependency for a robust design.
8. **Are there `exclusions`/`optional`?** Check impact on runtime and optional features.
9. **How are runtime artifacts executed?** Distinguish regular JAR, libraries in `lib`, fat JAR, WAR, and image.
10. **Tested in a clean environment?** Run `mvn -B clean verify`, inspect `dependency:tree`, test reports, and run the app with the real classpath.

**Remember:** Maven treats external libraries and internal modules through **the same artifact dependency mechanism**. The parent shares configuration, the aggregator collects modules for Reactor builds, and dependency declarations specify which module uses which library. Scope and the dependency graph determine the classpath; packaging determines which JARs actually accompany the application at runtime.

### Official References

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Maven Dependency Plugin 3.6.1 — dependency:tree](https://maven.apache.org/plugins-archives/maven-dependency-plugin-3.6.1/tree-mojo.html)
- [Maven Dependency Plugin 3.6.1 — dependency:copy-dependencies](https://maven.apache.org/plugins-archives/maven-dependency-plugin-3.6.1/copy-dependencies-mojo.html)
- [Maven Surefire Plugin — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
