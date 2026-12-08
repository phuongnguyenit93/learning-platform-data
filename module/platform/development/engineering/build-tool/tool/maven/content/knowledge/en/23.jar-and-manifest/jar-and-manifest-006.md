# Packaging a Library vs. Packaging a Standalone Application with Maven JAR and Manifest

## 1. Same JAR File Format, Different Purposes

Maven normally produces a `.jar` file for a project with `<packaging>jar</packaging>` during the `package` phase. However, a **library JAR** and a **standalone executable application JAR** have different usage contracts:

- **Library JAR:** contains APIs, classes, and resources for another project to declare as a Maven dependency. Typically does not need `public static void main(String[] args)` and does not need `Main-Class`.
- **Executable JAR:** contains an entry point with `main`, with `Main-Class` in `META-INF/MANIFEST.MF` so `java -jar` knows where to start.
- **Thin executable JAR:** a regular application JAR that keeps dependency JARs external (e.g., a `lib/` directory) and supplies an appropriate runtime path.
- **Fat/uber JAR:** merges the application's classes/resources and selected Java dependencies into a single archive, able to run independently of external dependency JARs when packaged completely.

**Key warning:** Having `Main-Class` does not mean Java dependencies are packaged inside the JAR. A valid manifest without a proper classpath can still fail with `NoClassDefFoundError`.

The goal of this lesson is to distinguish library design from application design, understand the Maven JAR Plugin, Maven Archiver, Maven Shade Plugin, and Maven Dependency Plugin, and build two Java 17 modules: a library and an application with both thin and uber-JAR variants.

## 2. Comparing Distribution Formats

| Criterion | Library JAR | Thin Executable JAR + lib | Fat/Uber Executable JAR |
| --- | --- | --- | --- |
| Primary user | Another Maven project | Application runner | Application runner |
| Needs `main()` | No | Yes | Yes |
| Needs `Main-Class` for `java -jar` | No | Yes | Yes |
| Contains dependency classes | Usually no | No, separate JARs in `lib/` | Usually yes |
| Dependency management | POM, transitive dependency resolution | Runtime `Class-Path`, launcher | Merged Java classes/resources |
| Distribution | JAR + POM in repository | JAR + `lib/` directory | Single JAR plus external data if needed |
| Ease of updating single dependency | Managed by Maven consumer | Can swap compatible JAR in `lib/` | Typically requires rebuild |
| Main risks | Wrong POM/transitive metadata | Missing `lib/`, wrong name/path | Duplicate resources, `ServiceLoader`, signatures |

**All three remain ZIP-based JARs**; they differ in purpose, internal content, and execution model. A library might include a demo entry point yet still be a library; an application might expose a public API. When designing a release, you must decide **who the consumers are and which files they need**.

## 3. What Do JAR, POM, and Manifest Do?

A plain library JAR might contain:

```text
greeter-lib-1.0.0.jar
├── META-INF/
│   └── MANIFEST.MF
└── com/example/library/Greeter.class
```

A plain application JAR:

```text
runner-app-1.0.0.jar
├── META-INF/
│   └── MANIFEST.MF
└── com/example/app/Main.class
```

These are **minimal diagrams**, not the full file list Maven generates. Real archives may include POM metadata, licenses, and other resources.

### 3.1. POM Determines the Artifact and Dependency Graph

`pom.xml` declares `groupId:artifactId:version`, packaging, dependencies, scopes, and build plugins. When a consumer declares `greeter-lib` as a dependency, Maven reads the library's POM to see how it also depends on `commons-lang3`.

**A JAR file does not fully replace a POM.** A plain library JAR may omit bytecode of transitive dependencies because the Maven consumer is responsible for resolving them via the POM and repositories.

### 3.2. Manifest Determines the Entry Point and Runtime References

A `META-INF/MANIFEST.MF` might contain:

```text
Manifest-Version: 1.0
Main-Class: com.example.app.Main
Class-Path: lib/greeter-lib-1.0.0.jar lib/commons-lang3-3.14.0.jar
```

- `Main-Class`: fully qualified package/class name, **without** `.java` or `.class` extensions.
- `Class-Path`: references to other JARs/resources; **does not embed them into this JAR**.
- Relative locations in manifest `Class-Path` are resolved by the Java launcher **relative to the JAR containing the manifest**.
- Real manifests may have extra fields and line wrapping, especially when `Class-Path` is long.

To list entries in an archive:

```bash
jar tf target/example.jar
```

`jar tf` lists filenames without printing manifest contents. On systems with `unzip`, view metadata using:

```bash
unzip -p target/example.jar META-INF/MANIFEST.MF
```

**Do not mistake:** declaring a Maven dependency in a POM **does not make the Maven JAR Plugin embed dependency classes** into a plain JAR. Creating a fat JAR requires an additional plugin/mechanism.

## 4. Responsibilities of a Library JAR

Java libraries typically need:
1. A meaningful, testable public API;
2. Required companion resources for the library;
3. A POM publishing accurate dependencies, versions, and scopes;
4. Binary/API compatibility per a versioning policy;
5. Not bundling third-party libraries redundantly without clear justification.

For example, `greeter-lib` uses `org.apache.commons:commons-lang3:3.14.0`. The plain library JAR normally contains `Greeter.class` yet **does not contain `StringUtils.class`** from Commons Lang. The consumer project needs Commons Lang on its compile/runtime classpath; Maven resolves it when dependencies are published properly.

A Maven consumer declares:

```xml
<dependency>
    <groupId>com.example.training</groupId>
    <artifactId>greeter-lib</artifactId>
    <version>1.0.0</version>
</dependency>
```

Once the artifact and its POM reside in a local/remote repository, Maven brings `commons-lang3` into the dependency graph according to scope.

**Lacking `Main-Class` is not a library bug.** If you try `java -jar greeter-lib.jar`, Java normally reports no main manifest attribute. That is not a Maven packaging bug; the JAR simply was not designed as an executable application.

## 5. Responsibilities of an Executable JAR

An application having a class:

```java
package com.example.app;

public final class DemoMain {
    private DemoMain() {
    }

    public static void main(String[] args) {
        System.out.println("Ready");
    }
}
```

can be launched with `java -jar` when the manifest specifies:

```text
Main-Class: com.example.app.DemoMain
```

This is a **standalone entry point example**, not the `Main.java` file in the multi-module demo later.

The Maven JAR Plugin uses Maven Archiver to write the manifest:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <configuration>
        <archive>
            <manifest>
                <mainClass>com.example.app.DemoMain</mainClass>
            </manifest>
        </archive>
    </configuration>
</plugin>
```

This is a **`<plugin>` snippet**, not a complete POM. If the app has no external dependencies, `Main-Class` and its classes may suffice. If the app calls other libraries, you must supply a runtime classpath or bundle dependencies.

## 6. Thin Executable JAR + lib

A distribution can have the layout:

```text
distribution/
├── runner-app-1.0.0.jar
└── lib/
    ├── greeter-lib-1.0.0.jar
    └── commons-lang3-3.14.0.jar
```

In the Maven JAR Plugin:

```xml
<archive>
    <manifest>
        <mainClass>com.example.app.Main</mainClass>
        <addClasspath>true</addClasspath>
        <classpathPrefix>lib/</classpathPrefix>
    </manifest>
</archive>
```

`addClasspath=true` adds the dependency list to manifest `Class-Path`. `classpathPrefix=lib/` indicates those files live in a `lib` folder **relative to the application JAR**. This is **not** a command that copies dependencies.

To populate the `lib` directory, use the Maven Dependency Plugin:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-dependency-plugin</artifactId>
    <version>3.11.0</version>
    <executions>
        <execution>
            <id>copy-runtime-dependencies</id>
            <phase>package</phase>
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
```

`includeScope=runtime` selects runtime and compile dependencies per Dependency Plugin rules; `copy-dependencies` can copy **transitive dependencies**. When classifiers or colliding JAR filenames exist, adjust layout/metadata to avoid overwriting files.

**Pros:** easy to inventory or swap individual compatible dependencies; suits ZIP/TAR distributions and apps with launcher scripts.

**Cons:** shipping only the thin JAR without `lib/` will not run. The manifest may reference valid filenames that simply do not exist at those paths.

## 7. Fat/Uber JAR via the Maven Shade Plugin

The Maven Shade Plugin provides the `shade` goal, usually bound to the `package` phase, to merge application and dependency classes/resources into one JAR.

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>3.6.2</version>
    <executions>
        <execution>
            <id>build-uber-jar</id>
            <phase>package</phase>
            <goals>
                <goal>shade</goal>
            </goals>
            <configuration>
                <shadedArtifactAttached>true</shadedArtifactAttached>
                <shadedClassifierName>all</shadedClassifierName>
                <createDependencyReducedPom>false</createDependencyReducedPom>
                <transformers>
                    <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                        <mainClass>com.example.app.Main</mainClass>
                    </transformer>
                </transformers>
            </configuration>
        </execution>
    </executions>
</plugin>
```

Meaning:
- `ManifestResourceTransformer` sets `Main-Class` on the shaded artifact;
- `shadedArtifactAttached=true` preserves the regular main artifact and **attaches a second artifact** with a classifier;
- `shadedClassifierName=all` uses classifier `all`, typically named `runner-app-1.0.0-all.jar`;
- `createDependencyReducedPom=false` avoids replacing the POM with a dependency-reduced POM in this hands-on example.

Per Shade Plugin documentation, if `shadedArtifactAttached` is **not** enabled, the shaded JAR can **replace the project's main artifact**. That suits certain applications, yet requires careful thought if the project is a **library**, since consumers might hit duplicate classes/resources and dependency metadata that no longer reflects the desired structure.

**Standalone** here means only that the Java app does not need external dependency JARs that Shade already bundled. It **does not** mean the JAR bundles the Java runtime, OS, database, native libraries, secrets, or network.

## 8. Java 17 Hands-On Lab: Maven Reactor with Library and App

We create two modules inside a root Maven reactor:

```text
jar-modes-demo/
├── pom.xml
├── greeter-lib/
│   ├── pom.xml
│   └── src/main/java/com/example/library/Greeter.java
└── runner-app/
    ├── pom.xml
    └── src/main/java/com/example/app/Main.java
```

`greeter-lib` exposes a public API and uses Commons Lang 3. `runner-app` consumes the library and produces both a **thin application JAR + lib** and an **uber-JAR** for comparison.

### 8.1. Root pom.xml: Aggregator and Parent

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.training</groupId>
    <artifactId>jar-modes-demo</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>greeter-lib</module>
        <module>runner-app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.14.1</version>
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

Root has `packaging=pom`, so it **does not produce a root executable JAR**. `modules` declares the reactor. The parent manages the Java release and build plugin versions. Maven uses the dependency relationship to build the library before the app.

`pluginManagement` manages configuration/versions when a plugin is used; it does not automatically create a main method or custom application artifact.

### 8.2. greeter-lib/pom.xml

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.training</groupId>
        <artifactId>jar-modes-demo</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>greeter-lib</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</project>
```

This is a **complete library POM**. The library has no `maven-shade-plugin`, no `Main-Class`, and depends on Commons Lang with default `compile` scope. Consumers will resolve Commons Lang via the POM.

### 8.3. greeter-lib/src/main/java/com/example/library/Greeter.java

```java
package com.example.library;

import org.apache.commons.lang3.StringUtils;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        String normalized = StringUtils.defaultIfBlank(name, "friend").trim();
        return "Hello, " + StringUtils.capitalize(normalized) + "!";
    }
}
```

This is compilable Java 17. Given `"maven"`, `StringUtils.capitalize` returns `"Maven"` and `greet` returns **`Hello, Maven!`**. Library classes do not need a `main` method.

### 8.4. runner-app/pom.xml

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.training</groupId>
        <artifactId>jar-modes-demo</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>runner-app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example.training</groupId>
            <artifactId>greeter-lib</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>com.example.app.Main</mainClass>
                            <addClasspath>true</addClasspath>
                            <classpathPrefix>lib/</classpathPrefix>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.11.0</version>
                <executions>
                    <execution>
                        <id>copy-runtime-dependencies</id>
                        <phase>package</phase>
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

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.6.2</version>
                <executions>
                    <execution>
                        <id>build-uber-jar</id>
                        <phase>package</phase>
                        <goals>
                            <goal>shade</goal>
                        </goals>
                        <configuration>
                            <shadedArtifactAttached>true</shadedArtifactAttached>
                            <shadedClassifierName>all</shadedClassifierName>
                            <createDependencyReducedPom>false</createDependencyReducedPom>
                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>com.example.app.Main</mainClass>
                                </transformer>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

This is the **complete app POM**. Three plugins perform three tasks:
1. **JAR Plugin:** creates plain `runner-app-1.0.0.jar`, writes `Main-Class` and `Class-Path: lib/...` dependency references.
2. **Dependency Plugin:** copies transitive runtime JARs into `runner-app/target/lib/`.
3. **Shade Plugin:** attaches `runner-app-1.0.0-all.jar`, combining app/library/third-party classes into a single file.

`ServicesResourceTransformer` merges `META-INF/services` metadata when dependencies use Java `ServiceLoader`; the demo has no custom service providers yet illustrates safe configuration for SPI-based apps.

The lab **intentionally produces both thin and fat artifacts for comparison**. Production apps usually choose one primary distribution format rather than maintaining both.

### 8.5. runner-app/src/main/java/com/example/app/Main.java

```java
package com.example.app;

import com.example.library.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeter.greet("maven"));
        System.out.println("Packaging: application");
    }
}
```

Actual dependency chain:

```text
runner-app/Main
    |
    v
greeter-lib/Greeter
    |
    v
org.apache.commons.lang3.StringUtils
```

**Program stdout when the classpath is complete:**

```text
Hello, Maven!
Packaging: application
```

## 9. Building the Full Reactor and Inspecting Output

From the `jar-modes-demo` directory containing the root POM:

```bash
mvn -version
mvn -B -ntp clean package
```

Requirements: JDK 17+ and a Maven version supporting the selected plugins (e.g., Maven 3.9.x), plus network/repository access if plugins/dependencies are not yet cached. Maven understands the relationship between the two modules, so there is no need to run `mvn install` on the library separately before building the app in the **same reactor**.

Primary outputs per the example POMs:

```text
greeter-lib/target/
    greeter-lib-1.0.0.jar

runner-app/target/
    runner-app-1.0.0.jar
    runner-app-1.0.0-all.jar
    lib/
        greeter-lib-1.0.0.jar
        commons-lang3-3.14.0.jar
```

These are **the key files**, not the complete contents of `target/`. Maven also creates `classes`, metadata, and auxiliary directories.

### 9.1. Inspecting the Library JAR

```bash
jar tf greeter-lib/target/greeter-lib-1.0.0.jar
```

Find `com/example/library/Greeter.class`. Do not look for `StringUtils.class` in the library JAR, because Commons Lang remains a Maven dependency published in the library's POM.

### 9.2. Inspecting the Thin Application JAR

```bash
jar tf runner-app/target/runner-app-1.0.0.jar
```

Find `com/example/app/Main.class` and `META-INF/MANIFEST.MF`. This plain JAR normally contains neither `Greeter.class` nor `StringUtils.class`.

The configured manifest may contain lines like:

```text
Manifest-Version: 1.0
Main-Class: com.example.app.Main
Class-Path: lib/greeter-lib-1.0.0.jar lib/commons-lang3-3.14.0.jar
```

`Class-Path` entry order and extra metadata fields may vary; inspect the actual file's manifest. The dependency references must match the actual JARs in `runner-app/target/lib/`.

### 9.3. Inspecting the Uber-JAR

```bash
jar tf runner-app/target/runner-app-1.0.0-all.jar
```

Find:
- `com/example/app/Main.class`;
- `com/example/library/Greeter.class`;
- `org/apache/commons/lang3/StringUtils.class`;
- `META-INF/MANIFEST.MF`.

An uber-JAR is usually larger than a plain JAR, yet **file size does not prove it holds all required dependencies**; inspect its entries and run it.

## 10. Running the Thin App with lib/

From the root directory:

```bash
java -jar runner-app/target/runner-app-1.0.0.jar
```

If `target/lib` was copied completely and the manifest is right, **exact stdout**:

```text
Hello, Maven!
Packaging: application
```

Because the Java launcher reads manifest `Class-Path`, the command does not need to specify `commons-lang3` via `-cp`.

If you copy only `runner-app-1.0.0.jar` to another folder while forgetting `lib/`, runtime may hit:
- `NoClassDefFoundError: com/example/library/Greeter`, or;
- `NoClassDefFoundError: org/apache/commons/lang3/StringUtils` if the library is present yet its dependency is missing.

These are **typical symptom patterns**, not a promise of verbatim stack traces.

### Incorrect Layout Invalidates Class-Path

For example:

```text
deploy/
├── bin/runner-app-1.0.0.jar
└── lib/greeter-lib-1.0.0.jar
```

Manifest `Class-Path: lib/greeter-lib-1.0.0.jar` resolves relative to `deploy/bin`, so it looks for `deploy/bin/lib` rather than automatically finding `deploy/lib`. Change the layout so `lib/` sits beside the JAR, adjust the prefix, or use a launcher script that normalizes paths.

**Manifest `Class-Path` does not call Maven or the Internet at runtime.** It only references files the JVM can open.

## 11. Running the Uber-JAR and Proving Independence from lib/

From the root:

```bash
java -jar runner-app/target/runner-app-1.0.0-all.jar
```

**Exact stdout:**

```text
Hello, Maven!
Packaging: application
```

To prove the artifact genuinely carries enough Java dependency classes, copy **only the single `all.jar` file** to a directory containing no `lib/`.

Linux/macOS:

```bash
mkdir -p /tmp/standalone-jar-check
cp runner-app/target/runner-app-1.0.0-all.jar /tmp/standalone-jar-check/
java -jar /tmp/standalone-jar-check/runner-app-1.0.0-all.jar
```

Windows PowerShell:

```powershell
$dest = Join-Path $HOME "standalone-jar-check"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item "runner-app/target/runner-app-1.0.0-all.jar" $dest
java -jar (Join-Path $dest "runner-app-1.0.0-all.jar")
```

If running a single JAR in the new folder succeeds, the demo proves the Shade build does not depend on an external `lib` folder. This **does not prove a real-world app is independent of native libraries, databases, config, secret managers, or the network**.

### java -cp Differs from java -jar

To run a class with `main` without using the manifest, supply the classpath directly:

```bash
java -cp "runner-app/target/classes:greeter-lib/target/classes:$HOME/.m2/repository/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar" com.example.app.Main
```

This is a **Linux/macOS** command assuming the default Maven local repository. On Windows, classpaths normally use `;` instead of `:`. If Maven uses `-Dmaven.repo.local` or another repository, adjust the path.

Distinguish:
- `java -cp ... com.example.app.Main`: specifies classpath and main class on the CLI.
- `java -jar runner-app.jar`: reads `Main-Class` and the JAR's manifest classpath.
- Do not rely on `-cp` placed next to `-jar` to add dependencies while the Java launcher is in `-jar` mode.

## 12. Shade Is More Than Zipping Multiple JARs

Unpacking multiple dependency JARs into one archive can introduce conflicts.

### 12.1. Resource Name Collisions

Two dependencies might both contain `META-INF/services/com.example.Service`, `META-INF/spring/...`, or `config.properties`. A fat JAR does not automatically preserve the classloader semantics of separate JARs.

Shade offers **resource transformers**, such as `ServicesResourceTransformer` which merges service provider lists and handles relocation when appropriate. The demo POM declared:

```xml
<transformers>
    <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
        <mainClass>com.example.app.Main</mainClass>
    </transformer>
    <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
</transformers>
```

**Not every resource merges automatically.** With other frameworks/DI/logging libraries, check documentation and test explicitly.

### 12.2. JAR Signatures

Some dependency JARs carry signature metadata like `META-INF/*.SF`, `*.RSA`, `*.DSA`. When Shade modifies the archive, old signatures become invalid. Where appropriate, Shade filters can exclude old signature metadata:

```xml
<filters>
    <filter>
        <artifact>*:*</artifact>
        <excludes>
            <exclude>META-INF/*.SF</exclude>
            <exclude>META-INF/*.RSA</exclude>
            <exclude>META-INF/*.DSA</exclude>
        </excludes>
    </filter>
</filters>
```

This is an **advanced configuration snippet**; do not add it reflexively to every POM. Stripping old signature metadata **does not replace** verifying dependency origins, artifact signing policies, or supply-chain verification.

### 12.3. Relocation

Shade can rename dependency package namespaces via `relocations`, useful for avoiding conflicts yet prone to affecting:
- Reflection and class names stored as strings;
- `ServiceLoader` and provider-named resources;
- Serialization, DI, config;
- Native bindings;
- `module-info.class` and the Java module system.

This demo app **does not need relocation**. Use it only for a specific reason, with tests proving compatibility.

### 12.4. minimizeJar

`minimizeJar` shrinks the uber-JAR by dropping classes deemed unused. Yet classes loaded only via reflection/DI/SPI may be invisible to static analysis. Enabling minimize without integration tests can cause runtime failures despite a passing build.

The demo keeps the default, without minimizing.

## 13. Maven Assembly Plugin and Alternatives

The Maven Assembly Plugin provides the `jar-with-dependencies` descriptor, creating a JAR containing project classes and unpacked dependencies. Per Apache Maven documentation, this provides **basic uber-JAR support**; when resource merging or controlled relocation is needed, Shade Plugin is usually the better choice.

**Alternative** configuration—do not add alongside Shade in the demo unless intentionally building another variant:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-assembly-plugin</artifactId>
    <version>3.7.1</version>
    <configuration>
        <descriptorRefs>
            <descriptorRef>jar-with-dependencies</descriptorRef>
        </descriptorRefs>
        <archive>
            <manifest>
                <mainClass>com.example.app.Main</mainClass>
            </manifest>
        </archive>
    </configuration>
    <executions>
        <execution>
            <id>make-assembly</id>
            <phase>package</phase>
            <goals>
                <goal>single</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Ecosystems offer dedicated choices:
- **Spring Boot Maven Plugin `repackage`:** builds an executable JAR with Spring Boot's layout/launcher (usually `BOOT-INF/lib`), unlike Shade unpacking classes; follow framework plugin docs.
- **Maven JLink Plugin:** supports Java runtime images for modular applications, distinct from merging JARs.
- **Container images:** can package the JRE, JAR, config, and suitable runtime services; a distribution layer above Maven JARs.
- **ZIP/TAR distributions:** contain thin JAR, `lib/`, launcher, and external config; often easier to manage when multiple files are required.

Pick the option suited to consumers and deployment, rather than choosing just for the “fat jar” label.

## 14. Dependency Scopes Affect Distribution

Common Maven scopes:
- `compile`: default, required at compile time and runtime.
- `runtime`: needed at runtime, not strictly needed to compile directly.
- `provided`: needed at compile time, expected to be supplied by the runtime/container.
- `test`: needed only for testing, not part of normal runtime distributions.
- `optional`: affects whether the dependency propagates transitively to Maven consumers.

In the demo, `greeter-lib` depends on `commons-lang3` (`compile`); `runner-app` depends on `greeter-lib` (`compile`); `copy-dependencies` with `includeScope=runtime` picks up both.

**Do not change Commons Lang to `provided` just to shrink the JAR if the runtime does not supply it.** The build may compile yet the app will lack `StringUtils` at runtime.

Likewise, avoid bundling JUnit/test dependencies into an application uber-JAR by default when the product does not use them at runtime. If a library exposes types from another dependency in its public API, review scope/`optional` carefully so consumers can still compile.

## 15. Releasing a Library and Releasing an Application Are Different Workflows

### Library

Typical workflow:
1. Run tests and `mvn package`.
2. Use `mvn install` to place the JAR/POM into the local repository when testing from another local project.
3. Use `mvn deploy` with `distributionManagement` and valid credentials to publish remotely.
4. Consumers declare the Maven dependency and resolve the transitive graph.
5. When required, also publish a source JAR, Javadoc JAR, and metadata/signatures per policy.

**Sending only a plain JAR without its POM** leaves consumers unaware of required dependencies.

### Application

Operators typically need **a runnable bundle**:
- Thin JAR + `lib/` directory;
- Uber-JAR;
- ZIP/TAR;
- Container image.

In the demo POM, `shadedArtifactAttached=true` keeps the **main artifact** as the thin JAR and adds `classifier=all` for the executable uber-JAR. Running `mvn install` installs both the main artifact and the attached classifier artifact locally alongside the POM; it does not deploy them.

**Do not use an application uber-JAR as a library dependency across projects** without strong technical justification, as third-party classes/resources can overwrite or conflict.

### Dependency-Reduced POM

The Shade Plugin has `createDependencyReducedPom`. When a shaded JAR replaces the main artifact, pruning published dependencies in the POM can be helpful, though it also affects consumers. The demo sets `false` and attaches a separate classifier to avoid altering Maven metadata outside the lesson's scope. Never apply a single setting blindly across all releases.

## 16. Packaging Lifecycle and Goal Order

For `jar` packaging, key milestones:

```text
process-resources -> resources:resources
compile           -> compiler:compile
test-compile      -> compiler:testCompile
test              -> surefire:test
package           -> jar:jar (default binding)
                  -> dependency:copy-dependencies (runner-app)
                  -> shade:shade (runner-app)
verify            -> other verify goals if configured
install           -> installs artifacts into local repository
deploy            -> publishes remotely when configured
```

This is **the demo's model**, not an exhaustive table for all projects. Root has `packaging=pom` and produces no JAR; the library uses plain `jar:jar`; the app builds a plain JAR plus two additional plugin executions in the `package` phase.

**Do not bind a second `jar:jar` execution just to customize the manifest.** With `jar` packaging, the goal is already invoked by the lifecycle. Normally you simply configure `maven-jar-plugin` for the existing binding.

The Maven reactor uses module/dependency relationships to build `greeter-lib` before `runner-app`, so a single `mvn clean package` from root suffices for the demo without installing first.

## 17. Cross-Checking Manifest, Dependency Tree, and Actual Files

Execute:

```bash
mvn -B -ntp clean package
jar tf greeter-lib/target/greeter-lib-1.0.0.jar
jar tf runner-app/target/runner-app-1.0.0.jar
jar tf runner-app/target/runner-app-1.0.0-all.jar
java -jar runner-app/target/runner-app-1.0.0.jar
java -jar runner-app/target/runner-app-1.0.0-all.jar
```

Verify:
1. Plain library JAR contains `Greeter.class` and no Commons Lang classes.
2. Thin app JAR contains `Main.class` and matching `Main-Class`/`Class-Path`, and `lib` exists.
3. Uber-JAR contains `Main.class`, `Greeter.class`, and `StringUtils.class`.
4. Both executions print the exact same two lines described earlier.
5. Uber-JAR runs when moved **by itself** to a folder with no `lib`.

To view the dependency tree:

```bash
mvn -B -ntp -pl runner-app -am org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

Essential graph structure to see:

```text
runner-app:jar:1.0.0
\- greeter-lib:jar:1.0.0:compile
   \- commons-lang3:jar:3.14.0:compile
```

This is an **abbreviated diagram**, not raw log output with full groupIds and parent details. **The dependency tree shows what Maven resolves, not which files Shade/Archiver actually packaged.** Packaging conclusions must rely on `jar tf`/manifest inspection and runtime tests.

## 18. Release Risks and Reproducibility

- **Pin plugin versions** in the POM/parent so CI and developer machines do not accidentally pick differing build behavior.
- **Java release target:** e.g., `maven.compiler.release=17` requires a runtime supporting Java 17 classfiles (major version 61). Maven running on another JDK does not fix the runtime target automatically.
- **Reproducible archives:** use `project.build.outputTimestamp` with compatible plugin versions; avoid resources containing uncontrolled timestamps or machine paths.
- **Licenses/NOTICE:** when bundling third-party JARs via Shade, comply with license/NOTICE terms instead of stripping legally significant metadata by default.
- **Supply chain:** verify dependency origins, checksums/signatures, and vulnerabilities per policy; Shade does not make dependencies safer.
- **ServiceLoader/DI:** test code paths using reflection or dynamic providers on the final uber-JAR, not only unit tests on the Maven classpath.
- **Native libraries:** a JAR containing all Java classes may still depend on OS-specific native binaries that Shade does not handle automatically.
- **Version metadata:** releasing different contents under the same coordinates breaks reproducibility; manage release versions and artifact retention cleanly.

An illustrative property for reproducible archives in supporting Maven plugins:

```xml
<properties>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

This is an **optional configuration snippet**, not a standalone POM. In practice, derive a stable value from release/CI policy rather than hardcoding an old timestamp without reason.

## 19. Common Errors and Fixes

| Symptom | Causes to Check | Fix |
| --- | --- | --- |
| Library JAR fails with `java -jar` | No `Main-Class`, no `main` | Normal; it is a library |
| `no main manifest attribute` on app JAR | Missing `Main-Class` | Configure Jar Plugin or Shade transformer |
| App has `Main.class` yet reports wrong main class | Wrong FQCN in manifest | Check package and `jar tf` |
| `NoClassDefFoundError: Greeter` | Thin app missing `greeter-lib` JAR | Copy full `lib`, fix `Class-Path` |
| `NoClassDefFoundError: StringUtils` | Missing transitive Commons Lang JAR | Copy runtime dependencies or Shade |
| `Class-Path` exists yet class still missing | Wrong filename, relative path, or distribution layout | Place `lib` in right spot, check manifest |
| App runs in IDE yet fails on release | IDE supplies classpath, distribution lacks JARs | Test actual artifact with `java -jar` |
| `target/lib` empty | `copy-dependencies` did not run, wrong scope/filter | Check `package` execution and dependency tree |
| No `-all.jar` | Shade not bound, wrong classifier config | Check build log, effective POM |
| `all.jar` still missing classes | Excludes/filters, scope, or unresolved dependency | Use `jar tf`, dependency tree |
| Service provider vanished | `META-INF/services` not merged properly | Check `ServicesResourceTransformer` |
| JAR signature error when shading | Old signature metadata invalid | Check filters, signing policy |
| Reflection fails after shading | Relocation/minimize renamed or dropped dynamic classes | Run integration tests, relax filters |
| App module fails to build alone | Library not installed in repository outside reactor | Build root reactor or install library |
| `invalid target release: 17` | Compiler uses a JDK that is too old | Check Maven JVM/toolchain/release |
| Shaded Spring Boot app fails to start | Spring Boot uses a specialized layout/launcher | Use Spring Boot Maven Plugin `repackage` |
| JAR has classes yet native library missing | Shade does not bundle OS native dependencies | Distribute native artifacts separately |
| App and library package duplicate classes | Consuming uber-JAR as a library | Use main library JAR/POM instead of classifier `all` |
| Two builds of same version differ in bytes | Timestamps/encoding/plugins/resources differ | Pin versions and reproducible settings |

### Ordered Investigation Workflow

1. Identify whether the target artifact is a library, thin executable, or uber executable.
2. Verify `mvn -version`, JDK, and build from the proper root reactor.
3. Run `mvn clean package` and check Maven's exit code.
4. List the JARs in each module's `target`.
5. Use `jar tf` to inspect actual classes and resources.
6. Read the manifest of the exact JAR: `Main-Class`, `Class-Path`.
7. For a thin app, match every manifest entry against files in `lib/`.
8. For an uber app, verify dependency classes reside inside the JAR itself.
9. Execute both variants and compare stdout.
10. Copy the uber-JAR to a folder without `lib` to verify standalone execution.
11. On errors, inspect dependency tree, scopes, Shade filters/transformers, and runtime stack traces.
12. Before publishing, review licenses, signature metadata, vulnerabilities, and reproducibility.

## 20. Self-Check Exercises

1. Why doesn't a Java library necessarily need `Main-Class`?
2. In the example, does `greeter-lib`'s plain JAR contain `StringUtils.class`? Why can a Maven consumer still use it?
3. How do `Main-Class` and `Class-Path` in a manifest differ?
4. Why can copying only the thin app JAR without `lib/` cause failures?
5. How does `copy-dependencies` differ in effect from `addClasspath=true`?
6. What artifact does `shadedArtifactAttached=true` and `shadedClassifierName=all` produce?
7. Why test running the uber-JAR after moving it to a folder without `lib`?
8. Why does the Shade Plugin have `ServicesResourceTransformer`?
9. When can relocation or `minimizeJar` cause an application to fail?
10. If a consumer needs the `Greeter` API, should it depend on `greeter-lib` or `runner-app-all`?
11. How does `mvn install` differ from `mvn deploy`?
12. Why isn't a Spring Boot executable JAR equivalent by default to a Shade uber-JAR?
13. If a JAR is compiled targeting Java 17, can a Java 11 runtime execute it?
14. What evidence is required before calling an artifact “standalone”?

## 21. Release Checklist

- [ ] Clearly identified whether the artifact is a library or an application.
- [ ] For libraries, POM publishes proper dependencies/scopes; JAR contains required APIs/resources.
- [ ] For executables, `Main-Class` matches a fully qualified name with a valid `main`.
- [ ] For thin apps, `Class-Path` and `lib` directory paths align.
- [ ] Copied all required transitive runtime dependencies.
- [ ] With Shade, distinguished the main artifact from the attached `all` classifier.
- [ ] Uber-JAR runs when copied alone to a folder without `lib`.
- [ ] Verified `ServiceLoader`/overlapping resources if applicable.
- [ ] Did not enable relocation/`minimizeJar` without justification.
- [ ] Did not bundle `test` dependencies or drop required runtime dependencies via scope.
- [ ] Runtime JDK satisfies `maven.compiler.release`.
- [ ] Plugin versions are pinned and build reproducibility is addressed.
- [ ] Inspected manifest, `jar tf`, dependency tree, and ran the actual artifact.
- [ ] Delivered the right file set to users: JAR+POM, thin JAR+lib, uber-JAR, or container.

**Conclusion:** A library JAR serves **Maven consumers and the dependency graph**; an executable JAR serves **application operators**. `Main-Class` is the starting point, **not a mechanism for carrying dependencies**. Maven JAR Plugin/Maven Archiver writes the manifest, Maven Dependency Plugin builds `lib/` for a thin app, and Maven Shade Plugin can build an uber-JAR containing Java dependency classes. To be sure packaging is right, inspect the real archive and run the app in an environment free from accidental IDE or cache reliance.

## Official Apache Maven Documentation

- [Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven — POM Reference](https://maven.apache.org/pom.html)
- [Maven JAR Plugin](https://maven.apache.org/plugins/maven-jar-plugin/)
- [Maven Archiver — Classpath and Main-Class](https://maven.apache.org/shared/maven-archiver/examples/classpath.html)
- [Maven Dependency Plugin — Copying Project Dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/examples/copying-project-dependencies.html)
- [Maven Dependency Plugin — copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html)
- [Maven Shade Plugin — Executable JAR](https://maven.apache.org/plugins/maven-shade-plugin/examples/executable-jar.html)
- [Maven Shade Plugin — Attached Shaded Artifact](https://maven.apache.org/plugins/maven-shade-plugin/examples/attached-artifact.html)
- [Maven Shade Plugin — Resource Transformers](https://maven.apache.org/plugins/maven-shade-plugin/examples/resource-transformers.html)
- [Maven Shade Plugin — shade:shade](https://maven.apache.org/plugins/maven-shade-plugin/shade-mojo.html)
- [Maven Assembly Plugin — Predefined Descriptors](https://maven.apache.org/plugins/maven-assembly-plugin/descriptor-refs.html)