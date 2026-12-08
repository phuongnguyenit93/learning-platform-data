# Uber JAR and When to Bundle Dependencies into One Artifact in Maven

## 1. What Problem Does an Uber JAR Solve?

When a Java application uses external libraries, Maven normally produces the **project's main JAR** without embedding all dependency JARs inside it. If you copy only `target/app-1.0.0.jar` to another machine and run it, the application may fail to find library classes and throw `NoClassDefFoundError` or `ClassNotFoundException`.

An **Uber JAR** (often called a **fat JAR**) is a distribution JAR containing **the application's classes/resources and the classes/resources of selected dependencies**, so users do not have to place each library manually on the runtime classpath. When the archive also has `Main-Class` in its manifest, you can run:

~~~bash
java -jar target/uber-demo-1.0.0.jar
~~~

In this lesson, "one artifact" means one **JAR distribution package**, not one Java process or JDK. The target machine must still have a compatible Java runtime; native libraries, external data, configuration, certificates, and network services **do not disappear automatically**.

**Key point:** "packaging into a single JAR file" and "runnable with `java -jar`" are **two different properties**. Merging dependencies solves the classpath; a valid manifest `Main-Class` helps the Java launcher locate the entry point. You can have an Uber JAR that is not directly executable, and a thin JAR that has `Main-Class` yet still misses dependencies at runtime.

## 2. Thin JAR, Uber JAR, Shaded JAR, and Distribution ZIP

| Form | Contents | Typical Run/Distribution Method |
| --- | --- | --- |
| **Thin JAR** | Current module's classes/resources | `java -cp 'app.jar:lib/*' com.example.Main` on POSIX; requires external JARs |
| **Uber/Fat JAR** | Module + dependency classes/resources unpacked/merged | `java -jar app-all.jar` if manifest is properly configured |
| **Shaded JAR** | Uber JAR created by Shade Plugin, can **relocate** package names | Executable distribution or secondary artifact; requires compatibility testing |
| **Assembly JAR** | JAR merged by Assembly Plugin, e.g. `jar-with-dependencies` | Basic solution when complex resource transformations are unnecessary |
| **Distribution ZIP/TAR** | Main JAR + `lib/` directory, scripts, configs, license docs | Useful when you want to separate/swap individual dependencies |
| **Spring Boot executable JAR** | Typically contains nested dependencies under `BOOT-INF/lib` and a custom launcher | Not identical to a flat/unpacked Shade JAR |
| **Container image** | Can contain JAR, JRE, entrypoint config, OS layers | Convenient for servers/CI, though not required to be an Uber JAR |

**Thin JARs** and **Uber JARs** are both ordinary JAR ZIP archives; the difference lies in **what entries actually live inside** and how the runtime loads classes.

Thin JAR example:

~~~text
app-1.0.0.jar
  META-INF/MANIFEST.MF
  com/example/app/Main.class
  config/app.properties
~~~

Uber JAR example:

~~~text
app-1.0.0.jar
  META-INF/MANIFEST.MF
  com/example/app/Main.class
  config/app.properties
  org/apache/commons/lang3/StringUtils.class
  org/apache/commons/lang3/... (many other classes)
  META-INF/services/... (if present and merged properly)
~~~

A **JAR containing other JARs as `lib/foo.jar` files** does not automatically make the standard Java classloader find classes inside nested JARs. Some frameworks use custom launchers to handle nested archives. Shade and Assembly `jar-with-dependencies` normally **unpack the contents of dependency JARs** into a flat JAR, rather than simply copying whole JARs into an internal `lib` folder.

## 3. When Do You Actually Need an Uber JAR?

### 3.1. Suitable Cases

1. **Java CLI tools** where you want to send users a single easy-to-download and run file.
2. **Batch jobs** or scheduled tasks running on a server with a JDK/JRE where you do not want to ship an entire `lib/` folder.
3. **Internal tools** running in CI runners where an artifact is stored in a registry and downloaded to a workspace.
4. **Small applications** aiming to eliminate "forgot to copy dependencies" errors on handoff.
5. **Systems needing a standalone executable at the Java classpath level**, while the environment manages the Java runtime and external services separately.
6. **Plugins or tools running inside a host JVM with a complex classpath**, when relocation is needed to avoid dependency version collisions; this case requires great care at API boundaries.

Main benefit: simplified **distribution and startup**. A single file can be uploaded to an artifact repository, checksummed, and reused in CI/CD. No manual `-cp` updates as the number of dependencies grows.

### 3.2. Cases Where It Should Generally Not Be the Default

- **Java libraries used as a Maven dependency by other projects**: normally publish a thin JAR + POM dependency metadata; bundling all libraries can bloat and pollute the consumer's classpath.
- **Applications running under an application server or servlet container**: typically use WAR/runtime-specific packaging rather than Uber JAR by default.
- **Projects strictly using the Java Platform Module System (JPMS)**: merging modules can break module descriptors/identities.
- **OSGi, Java agents, JNI/native libraries, signed JARs**: require understanding specific loading rules and metadata; one flat JAR does not solve everything.
- **Large applications with many independently changing dependencies**: a distribution with `lib/` or container layers can optimize caching/updates better.
- **Frameworks with their own executable packaging** (e.g., Spring Boot repackage): do not unnecessarily run Shade on top of that output.
- **Maven plugins running inside Maven's host**: bundling all dependencies can break component discovery; only shade parts needed to avoid conflicts per plugin guidelines.

**An Uber JAR is a deployment architecture choice, not a mandatory Maven standard.**

## 4. From Dependency Graph to Uber JAR Contents

Maven resolves dependencies by GAV, type/classifier, scope, exclusions, and dependency management. Example:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
</dependency>
~~~

With `jar` packaging, the default `package` phase uses `maven-jar-plugin:jar` to package **the module's own** classes/resources. A standard JAR **does not automatically embed** `commons-lang3`.

With the Maven Shade Plugin:

~~~text
src/main/java + src/main/resources
            |
            v
compiler:compile + resources:resources
            |
            v
jar:jar -> application thin JAR
            |
            v
shade:shade -> select runtime dependencies
            |       |
            |       +-- unpack contents of selected JARs
            |       +-- resolve duplicate resource paths
            |       +-- optionally relocate class packages
            |       +-- optionally filter or minimize
            |       +-- create/adjust manifest
            v
final Uber JAR -> java -jar
~~~

The `shade` goal is typically bound to the `package` phase in the POM. For a `jar` project, Maven executes the default goal creating the JAR before the additional `shade` goal in that phase. **Do not add another `jar:jar` execution** just to feed Shade, as that can cause two main artifact invocations.

### Dependency Scopes and Contents

Normally, Shade resolves dependencies using the runtime dependency graph: `compile` and `runtime` libraries can be included. `test` dependencies are only for testing and are not put into the default runtime output; `provided` dependencies are typically supplied by the runtime/container and are not embedded by default.

However, which classes/files end up in the final JAR also depends on **Shade `artifactSet`, `filters`, exclusions, optional dependencies, relocations, and minimization**. Do not rely solely on scope or `mvn dependency:tree`; inspect the **actual JAR file**.

Some dependencies are **POM-only/BOM** and have no binary JAR to unpack. Annotation processors and Maven plugin dependencies are also not automatically application runtime dependencies.

## 5. Two Main Plugins: Maven Shade and Maven Assembly

| Criterion | **Maven Shade Plugin** | **Maven Assembly Plugin** |
| --- | --- | --- |
| Typical goal | `shade:shade` | `assembly:single` |
| Bundle dependency JARs | Yes | Yes, with `jar-with-dependencies` |
| Relocate package/class names | Yes | Not a primary feature of the `jar-with-dependencies` descriptor |
| Deliberately merge `META-INF/services` | `ServicesResourceTransformer` | Basic descriptor lacks an equivalent transformer mechanism |
| Merge manifest/NOTICE/resources | Resource transformers | Has its own assembly/archiver mechanism; not equivalent to all transformers |
| Minimize classes | `minimizeJar` (requires thorough testing) | Not a primary feature of `jar-with-dependencies` |
| Publication output | Can replace main artifact or attach classifier | Usually produces a `jar-with-dependencies` classifier |
| ZIP/TAR distribution with scripts | Not its primary goal | Very well suited via assembly descriptors |
| Complexity | Rich configuration for complex Uber JARs | Easy for basic bundles, ZIP/TAR distributions |

According to official documentation, **Assembly `jar-with-dependencies` only provides basic Uber JAR support**. If you need duplicate resource handling, service provider metadata merging, or relocation, **Shade Plugin** is typically used. If you need a full distribution with `bin/`, `lib/`, README, and configs, **Assembly descriptors** are usually a better fit than a single Uber JAR.

Do not enable both Shade and Assembly to produce a "main" artifact in the `package` phase without a clear design: it easily leads to two similar outputs, duplicate classes, or attachment issues.

## 6. Maven Shade Plugin: Minimal Runnable Configuration

Under `<build><plugins>`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>3.6.2</version>
    <executions>
        <execution>
            <id>make-executable-jar</id>
            <phase>package</phase>
            <goals>
                <goal>shade</goal>
            </goals>
            <configuration>
                <transformers>
                    <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                        <mainClass>com.example.uber.Main</mainClass>
                    </transformer>
                </transformers>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is a **plugin fragment**, not a standalone POM. Specify the exact `groupId`, `artifactId`, `version`, and ensure `com.example.uber.Main` actually has:

~~~java
public static void main(String[] args)
~~~

`ManifestResourceTransformer` sets the `Main-Class` entry in `META-INF/MANIFEST.MF`; `java -jar` uses that entry to find the entry point.

This configuration **does not automatically create a native `.exe`** and does not bundle a JDK. The output is still a JAR, launched with `java -jar`.

Shade **3.6.2** is the Apache Maven documented version referenced for this example; if your organization pins a different version, check compatibility and parameter changes before upgrading.

## 7. Complete Java 17 Project: Building and Running an Uber JAR

This lab chooses **Commons Lang 3.17.0** as a runtime library. It is a specific version for a stable example, not a claim that it is the latest release at all times. We use `StringUtils` to prove the final JAR actually contains classes from the dependency.

Requirements: **JDK 17+**, Maven **3.9+**, a repository from which plugins and dependencies can be downloaded. The example makes no network calls at runtime.

### 7.1. Directory Structure

~~~text
uber-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/com/example/uber/Main.java
    │   └── resources/demo/banner.txt
    └── test/
        └── java/com/example/uber/MainTest.java
~~~

Objectives:

- Compile `Main.java` using a class from Commons Lang.
- Bundle the `demo/banner.txt` resource.
- Run JUnit tests in the `test` phase.
- Shade in the `package` phase to put the runtime dependency into the final JAR.
- Set `Main-Class`.
- Run the executable with a **single `java -jar` command**.

### 7.2. Complete pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>uber-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>

        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.6.2</version>

                <executions>
                    <execution>
                        <id>make-uber-jar</id>
                        <phase>package</phase>
                        <goals>
                            <goal>shade</goal>
                        </goals>

                        <configuration>
                            <shadedArtifactAttached>false</shadedArtifactAttached>
                            <createDependencyReducedPom>true</createDependencyReducedPom>
                            <minimizeJar>false</minimizeJar>

                            <filters>
                                <filter>
                                    <artifact>*:*</artifact>
                                    <excludes>
                                        <exclude>META-INF/*.SF</exclude>
                                        <exclude>META-INF/*.DSA</exclude>
                                        <exclude>META-INF/*.RSA</exclude>
                                    </excludes>
                                </filter>
                            </filters>

                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>com.example.uber.Main</mainClass>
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
~~~

This is a **complete POM**. Notable lines:

1. `packaging=jar` activates the default lifecycle binding that builds the module's JAR before Shade.
2. `commons-lang3` has no explicit scope, defaulting to `compile`; it is present on the runtime graph.
3. `junit-jupiter` is a test dependency used by Surefire, **not a library to ship with the executable runtime**.
4. `maven-shade-plugin` binds goal `shade` to `package`.
5. `shadedArtifactAttached=false` makes the shaded JAR the project's **main artifact**. This is also the default, written explicitly for clarity while learning.
6. `createDependencyReducedPom=true` retains the behavior of generating a reduced POM when bundling dependencies; see details in the publication section.
7. `minimizeJar=false` preserves selected dependency classes; the example avoids minimization to prevent misleading assumptions when reflection is used at runtime.
8. `ManifestResourceTransformer` creates `Main-Class`.
9. `ServicesResourceTransformer` merges `META-INF/services` if dependencies contain service provider metadata.
10. `filters` strip `.SF`, `.DSA`, `.RSA` signature sidecar entries **inside signed JARs** so invalidated signature metadata does not remain after merging; this is **not re-signing** the final JAR.
11. No extra execution of `jar:jar`: Maven already provides one invocation via `jar` packaging.
12. Plugin versions are pinned to reduce unintended changes.

**Note on signatures:** the example removes original signature metadata because the final JAR bytes changed; this does not mean the artifact becomes trusted automatically. If an organization requires signed releases, the final JAR must be signed/released through a trusted process while preserving proper license/`NOTICE` obligations.

### 7.3. Main.java

Create `src/main/java/com/example/uber/Main.java`:

~~~java
package com.example.uber;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;

import org.apache.commons.lang3.StringUtils;

public final class Main {

    private Main() {
    }

    private static String banner() {
        try (InputStream input =
                Main.class.getResourceAsStream("/demo/banner.txt")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Missing resource /demo/banner.txt");
            }
            return new String(input.readAllBytes(),
                    StandardCharsets.UTF_8).strip();
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }

    public static String message() {
        return "Uber JAR: " + StringUtils.upperCase("maven")
                + " / " + banner();
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

In this class:

- `StringUtils.upperCase("maven")` is a real call to the Commons Lang dependency.
- `getResourceAsStream("/demo/banner.txt")` loads the resource from the **JAR classpath**, independent of the source tree after deployment.
- `readAllBytes()` and `StandardCharsets.UTF_8` are available in Java 17.
- `strip()` trims trailing newline/whitespace from the resource.
- `message()` produces a deterministic string for the JUnit test to assert.
- The main class has the fully qualified name `com.example.uber.Main`, matching `ManifestResourceTransformer`.

### 7.4. banner.txt

Create the UTF-8 file `src/main/resources/demo/banner.txt` with contents:

~~~text
BUNDLED RESOURCE
~~~

Do not use an absolute path from the developer machine; the Resources Plugin places this resource into `target/classes/demo/banner.txt`, then the JAR Plugin packages it and Shade retains it.

### 7.5. Unit Test MainTest.java

Create `src/test/java/com/example/uber/MainTest.java`:

~~~java
package com.example.uber;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MainTest {

    @Test
    void usesDependencyAndResource() {
        assertEquals(
                "Uber JAR: MAVEN / BUNDLED RESOURCE",
                Main.message());
    }
}
~~~

This test runs via Surefire in the `test` phase and verifies the dependency API and resource on the **test classpath**. It **does not yet prove the post-shade Uber JAR runs on its own**; the `java -jar` step below is a crucial separate distribution smoke test.

### 7.6. Running the Build

In the `uber-demo` directory containing `pom.xml`:

~~~bash
mvn -version
java -version
mvn -B clean verify
~~~

Expected result:

- Compiler compiles Java sources.
- Resources Plugin copies `demo/banner.txt`.
- Surefire runs **1 JUnit test** and passes.
- JAR Plugin creates the standard JAR artifact in `package`.
- Shade Plugin merges the Commons Lang runtime dependency into the final JAR, sets the manifest, and processes services if needed.
- `verify` completes phases up to `verify`, ending with `BUILD SUCCESS` if there are no errors.
- The main project file, per the example configuration, is `target/uber-demo-1.0.0.jar`.

Run:

~~~bash
java -jar target/uber-demo-1.0.0.jar
~~~

**Exact stdout of the demo program on a successful build:**

~~~text
Uber JAR: MAVEN / BUNDLED RESOURCE
~~~

No separate `commons-lang3` JAR file needs to sit next to it to run the example. That is practical proof that the dependency class was packaged inside the artifact.

### 7.7. Inspecting JAR Contents

Run:

~~~bash
jar tf target/uber-demo-1.0.0.jar
~~~

These entries must be present:

~~~text
META-INF/MANIFEST.MF
com/example/uber/Main.class
demo/banner.txt
org/apache/commons/lang3/StringUtils.class
~~~

The list above shows **entries that must be present**, not the entire output. An Uber JAR may contain hundreds or thousands of other classes.

To verify the main class through the Java launcher, `java -jar` is the practical test. You can inspect the manifest using an archive viewer or appropriate ZIP/JAR tool and verify:

~~~text
Main-Class: com.example.uber.Main
~~~

**Two conditions to verify:** valid `Main-Class` **and** `StringUtils.class` present in the final artifact. If only the manifest exists without dependency classes, `java -jar` can still fail at runtime.

### 7.8. Why Might the Build Generate dependency-reduced-pom.xml?

Because the example POM sets `createDependencyReducedPom=true`, Shade can generate:

~~~text
uber-demo/
├── pom.xml
├── dependency-reduced-pom.xml
└── target/...
~~~

Shade uses the reduced POM where appropriate to describe the artifact with bundled dependencies. This auxiliary file **is not a hand-written source POM**, and usually should not be committed to Git unless the team defines a workflow for it. You can add it to `.gitignore` or manage it by convention.

When running `mvn clean`, **Maven Clean by default clears build outputs like `target/`**, and does not always delete `dependency-reduced-pom.xml` in `basedir`. Therefore, establish a clear cleanup/ignore policy instead of assuming every file generated by Shade is deleted by `clean`.

Do not hand-edit `dependency-reduced-pom.xml` and treat it as the project's original POM. For publication, examine the actual artifact POM that gets `install`ed/`deploy`ed and the rules of Shade/other release plugins.

## 8. Why Doesn't `java -jar` Automatically Download Dependencies from Maven?

The command:

~~~bash
java -jar target/uber-demo-1.0.0.jar
~~~

is a Java launcher command. It **does not ask Maven** how to resolve GAV coordinates, does not read the POM to download dependencies, and does not automatically fetch JARs from `~/.m2/repository`.

A thin JAR can work if external libraries are placed on the classpath:

~~~text
dist/
├── app.jar
└── lib/
    └── commons-lang3-3.17.0.jar
~~~

Classpath example on Linux/macOS:

~~~bash
java -cp "app.jar:lib/*" com.example.uber.Main
~~~

On Windows, the classpath separator is typically `;`, for example:

~~~powershell
java -cp "app.jar;lib/*" com.example.uber.Main
~~~

These examples assume you are standing in `dist/` and `app.jar` contains the application classes; runtime libraries are placed correctly inside `lib/`.

**`java -jar` and `java -cp` are not completely equivalent:** when using `-jar`, the Java launcher uses the manifest entry point and classpath according to `-jar` semantics; passing an arbitrary `-cp` in the same command does not rescue a JAR missing dependencies the way learners often expect.

### Common Errors with Thin JARs

If the main manifest is configured but dependencies are missing at runtime, you may see:

~~~text
java.lang.NoClassDefFoundError: org/apache/commons/lang3/StringUtils
~~~

This is an **illustrative error pattern**; the exact JVM stack trace and root cause depend on code, launcher, and environment. If a thin JAR also **lacks `Main-Class`**, `java -jar` may report **no main manifest attribute** before reaching application code. These two errors have different causes.

## 9. Should Shade Replace the Main Artifact or Attach a Classifier?

Shade Plugin offers two primary publication styles:

### 9.1. Replace the Main Artifact

~~~xml
<shadedArtifactAttached>false</shadedArtifactAttached>
~~~

With the demo POM, the shaded JAR is chosen as the **main artifact**. `mvn install`/`mvn deploy` can publish this JAR as the main artifact at coordinates `com.example:uber-demo:1.0.0`. The consuming POM should accurately reflect which dependencies were bundled or still need to be fetched.

**Advantage:** users simply pull the GAV and immediately get the Uber JAR; suitable for executable apps. **Risk:** a downstream library consumer might unexpectedly receive a fat artifact.

### 9.2. Attach a Separate Shaded Artifact

If you want to keep the thin main JAR and add an `all`/`shaded` classifier:

~~~xml
<shadedArtifactAttached>true</shadedArtifactAttached>
<shadedClassifierName>all</shadedClassifierName>
~~~

Under the same GAV, the secondary artifact typically has a filename like:

~~~text
uber-demo-1.0.0.jar
uber-demo-1.0.0-all.jar
~~~

Where `all` is a **user-chosen classifier**, not a required keyword. When a consumer wants the secondary artifact, they must declare the appropriate classifier/type; a standard GAV dependency does not automatically pick the `all` variant.

**Which should you choose?**

- For a deployed CLI/application where you want "the main artifact is executable" → letting Shade replace the main artifact can work.
- For a library/API module needing a normal thin JAR published plus a separate executable utility → consider attaching a classifier; review the publication POM.
- For multi-module builds sharing libraries, think carefully before publishing a fat JAR as a dependency for other modules.

When switching from `shadedArtifactAttached=false` to `true`, **do not keep running `java -jar target/uber-demo-1.0.0.jar` assuming it is still the shaded JAR**. Run the exact configured classifier filename.

## 10. Dependency-Reduced POM: Reducing Transitive Duplication on Publish

Normal Maven consumers read the **POM** to discover transitive dependencies. However, when an Uber JAR **already embeds** a dependency, continuing to declare it as an external transitive dependency can cause the library to be downloaded/added twice or conflict with another version.

Shade has the parameter:

~~~xml
<createDependencyReducedPom>true</createDependencyReducedPom>
~~~

The default in Shade Plugin 3.6.2 is **true**. The reduced POM can remove already-bundled dependencies from the dependencies consumers need to download separately, depending on scope/configuration. Do not describe it as "deleting all dependencies" or "deleting the original POM".

If configured as:

~~~xml
<createDependencyReducedPom>false</createDependencyReducedPom>
~~~

Shade does not generate a reduced POM. For an **executable-only app not used as a library**, this is sometimes chosen to avoid generating an extra file, though it must be reviewed carefully if the artifact is installed/deployed and used as a dependency by another module.

Points to check:

1. Which dependencies are actually bundled into the shaded JAR's bytecode/resources?
2. Which dependencies must remain external to the archive at runtime?
3. Are there `provided`, `runtime`, `optional`, classifier, or special exclusions?
4. Is the downstream dependency graph accurate after publishing?
5. Do any public APIs expose classes from relocated libraries?
6. Does the reduced POM unintentionally affect parent/BOM/`dependencyManagement` or the release pipeline?
7. Is the `all` artifact attached via classifier or replacing the main artifact?

For a JAR packaged to run standalone, you still must maintain an **SBOM and information about internal dependencies**, even if the reduced POM stops Maven consumers from downloading them as transitive dependencies.

## 11. Resource Collisions: One Path Appearing in Multiple JARs

When unpacking multiple JARs into a single file namespace, **entry path collisions** can occur:

~~~text
dependency-a.jar: META-INF/services/com.example.spi.Codec
dependency-b.jar: META-INF/services/com.example.spi.Codec

dependency-a.jar: META-INF/spring.handlers
dependency-b.jar: META-INF/spring.handlers

dependency-a.jar: META-INF/LICENSE
dependency-b.jar: META-INF/LICENSE
~~~

If entries are simply copied by path name, the merged output can **lose one side's data** or pick an unintended entry. Do not assume `jar-with-dependencies` or an unconfigured Shade run automatically understands the semantics of every colliding filename.

**This is why resource transformers exist:** the plugin needs to know which paths to merge, append, prioritize, or regenerate.

### Common Colliding File Types

| File/Resource | Meaning | Risk if Merged Improperly |
| --- | --- | --- |
| `META-INF/services/<interface>` | List of `ServiceLoader` implementations | A provider disappears; `ServiceLoader` fails to find it |
| `META-INF/spring.handlers` / `spring.schemas` | Legacy Spring framework metadata | Spring loader loses mappings |
| Log framework plugin cache / plugin descriptors | List of plugins/extensions | Runtime misses extensions/serializers |
| `META-INF/NOTICE`, `LICENSE` | Copyright/attribution notices | Legal obligation violation or lost attribution |
| `reference.conf`, `.properties` configs | Framework defaults | One config overwrites another |
| Native-image metadata | Hints/resource configs | Native runtime/build may fail |
| `META-INF/MANIFEST.MF` | Main class, archive metadata | Wrong `Main-Class` or stale signed metadata |
| `META-INF/versions/...` | Multi-release JAR entries | Runtime on newer JDKs may differ or break |
| `module-info.class` | JPMS module descriptor | Merging multiple modules breaks the module model |

**No single transformer is right for every file.** Read the documentation of your libraries/frameworks and test the actual output.

## 12. `ServicesResourceTransformer`: ServiceLoader Requiring Multiple Providers

Java provides the API:

~~~java
java.util.ServiceLoader.load(com.example.spi.Codec.class);
~~~

To discover implementations, `ServiceLoader` reads a file named:

~~~text
META-INF/services/com.example.spi.Codec
~~~

Suppose:

~~~text
provider-a.jar:
  META-INF/services/com.example.spi.Codec
  content: com.example.codec.JsonCodec

provider-b.jar:
  META-INF/services/com.example.spi.Codec
  content: com.example.codec.XmlCodec
~~~

If JAR merging keeps only one side's service file, runtime sees only one provider. **This illustration is not a standalone runnable demo** because the corresponding interface and provider classes are omitted; it illustrates the service metadata mechanism.

Shade provides:

~~~xml
<transformers>
    <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
</transformers>
~~~

This transformer **merges service files sharing the same path**, and also updates service class names when classes are relocated. In the demo project in section 7, this transformer is already configured; if Commons Lang has no relevant service entries, it does not alter `Main`'s behavior.

**A real test must call `ServiceLoader.load(...)` inside the final executable JAR** and check all expected providers. Just running `jar tf` and seeing a `META-INF/services/...` file does not prove its contents merged properly.

If a library uses a resource registry other than `ServiceLoader`, you need the corresponding transformer/framework plugin; do not add `ServicesResourceTransformer` and assume every kind of metadata is merged.

## 13. ManifestResourceTransformer: Main-Class and Manifest Entries

To be executable, the JAR needs:

~~~text
META-INF/MANIFEST.MF
Main-Class: com.example.uber.Main
~~~

Configuration in Shade:

~~~xml
<transformers>
    <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
        <mainClass>com.example.uber.Main</mainClass>
    </transformer>
</transformers>
~~~

This differs from `<archive><manifest><mainClass>...</mainClass></manifest></archive>` supported by **Maven JAR Plugin / Maven Assembly Plugin** via archiver configuration. **Do not copy manifest syntax between Shade and Assembly** without checking plugin documentation.

Some applications need extra manifest entries such as `Implementation-Version`, `Automatic-Module-Name`, or build information. Consider reproducibility and JPMS semantics. If `Main-Class` has the wrong package/class, `java -jar` fails even when all dependencies are present.

**Warning:** `Main-Class` is not a Maven `groupId` or `artifactId`. It is the fully qualified class name containing `public static void main(String[] args)`.

## 14. Relocation: Renaming a Dependency's Package to Avoid Conflicts

An advanced goal of Shade is to **relocate** bytecode package names of a library going into the final JAR. Scenario:

~~~text
host application: uses org.example.util version A
your plugin:      uses org.example.util version B
~~~

If both versions are on the same classpath, Java class loading may load the wrong class and cause `NoSuchMethodError`, `LinkageError`, or incompatible behavior. Relocation can create a private copy:

~~~text
org.example.util
    ->
com.example.uber.internal.org.example.util
~~~

Illustrative Shade configuration snippet (not in the demo POM, and no real dependency has this name):

~~~xml
<relocations>
    <relocation>
        <pattern>org.example.util</pattern>
        <shadedPattern>com.example.uber.internal.org.example.util</shadedPattern>
    </relocation>
</relocations>
~~~

Shade moves class entries and rewrites supported bytecode references. With the real dependency Commons Lang, if you want to test relocation you could pick `org.apache.commons.lang3` → `com.example.uber.internal.commonslang3`, but **only do so if there is a real reason** and add regression tests.

**Do not indiscriminately relocate all of `org.apache` or `com.fasterxml`** because doing so can alter public APIs, reflection names, and library resource conventions.

### Cases Relocation Cannot Automatically Fix Completely

- Class names read from configuration strings or passed to `Class.forName("...")`.
- JNI/native libraries relying on compiled class/method names.
- Serialization/deserialization or message protocols carrying fixed type names.
- Framework scanning based on hardcoded package names.
- Resource files containing class names not updated by a transformer.
- `META-INF/services` without `ServicesResourceTransformer`.
- Reflection or bytecode generation using class names at runtime.
- Public library APIs referenced by external consumers.

**Relocation is a bounded tool for handling classpath conflicts**, not a guarantee that all runtime references will remain compatible. Test `java -jar` and real `ServiceLoader`/reflection features.

## 15. Minimization: `minimizeJar` Is Not a Risk-Free Optimization

Shade can set:

~~~xml
<minimizeJar>true</minimizeJar>
~~~

According to official documentation, this feature uses class-level dependency reachability analysis (based on **jdependency**) to drop classes deemed unnecessary. It can shrink the JAR, yet **cannot see every dynamic dependency**.

Example:

~~~java
Class<?> loaded = Class.forName("com.example.plugins.DynamicPlugin");
~~~

If a class is only referenced by string or external configuration, static analysis may fail to realize it must be kept. Techniques prone to risk:

- Reflection and dependency injection.
- `ServiceLoader`/SPI providers.
- Jackson serializers or annotation-driven discovery.
- Hibernate/JPA entity scanning.
- JNI/native entry points.
- Log4j/SLF4J providers, runtime plugin registries.
- Bytecode generation and scripting engines.
- Classes invoked only from config files or network conventions.

Therefore, **default to `minimizeJar=false`** for executable apps until comprehensive tests exist. Only enable it after comparing sizes, configuring `entryPoints` when appropriate, and testing all required runtime paths.

A larger Uber JAR that works properly is usually better than a smaller JAR that fails with missing classes after deployment.

## 16. Selecting Dependencies and Excluding Entries in the Right Place

Shade supports `artifactSet` to specify which artifacts are bundled or excluded from the JAR:

~~~xml
<artifactSet>
    <excludes>
        <exclude>com.example:optional-tool</exclude>
    </excludes>
</artifactSet>
~~~

This is an illustrative snippet; only exclude if the application truly does not need that artifact's classes/resources at runtime.

`filters` allow selecting entries **inside** bundled artifacts:

~~~xml
<filters>
    <filter>
        <artifact>*:*</artifact>
        <excludes>
            <exclude>META-INF/*.SF</exclude>
            <exclude>META-INF/*.DSA</exclude>
            <exclude>META-INF/*.RSA</exclude>
        </excludes>
    </filter>
</filters>
~~~

The reason for excluding signature metadata entries is that when unpacking/changing bytes of a signed JAR, the original JAR's signature is no longer valid for the new archive content. However:

- **Do not treat stripping signatures as a verification measure**.
- Preserve licenses and `NOTICE` per each dependency's obligations.
- Do not exclude `.class` files or resources just to save space without knowing the impact.
- If a dependency has `META-INF/services` or special metadata, merge them intentionally.
- Other signature formats/specific metadata may exist; follow source and release pipeline policies.
- If the final artifact must be signed, re-sign the **final distribution artifact** through the release process.

**It is best to keep artifact filters as narrow as sufficient**, never deleting all of `META-INF` since many frameworks rely on metadata inside it.

## 17. Replacing Shade with Assembly `jar-with-dependencies` for Simple Needs

If you do not need complex relocation or service merging, you can use the **Maven Assembly Plugin**. For a fair comparison with the same Java code from section 7, **make a copy of the project and remove the Shade configuration** before using Assembly so two plugins do not both produce fat outputs.

Replacement plugin snippet:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-assembly-plugin</artifactId>
    <version>3.8.0</version>
    <configuration>
        <descriptorRefs>
            <descriptorRef>jar-with-dependencies</descriptorRef>
        </descriptorRefs>
        <archive>
            <manifest>
                <mainClass>com.example.uber.Main</mainClass>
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
~~~

The snippet above is a **plugin fragment** replacing the Shade Plugin in the demo POM's `<build><plugins>`. Dependencies, `Main` code, and resources remain unchanged.

Run:

~~~bash
mvn -B clean package
java -jar target/uber-demo-1.0.0-jar-with-dependencies.jar
~~~

With plugin 3.8.0, standard descriptor, and the manifest configured above, the **exact expected stdout** is:

~~~text
Uber JAR: MAVEN / BUNDLED RESOURCE
~~~

The output filename has classifier `jar-with-dependencies` from the predefined assembly descriptor. The thin main JAR usually still exists at `target/uber-demo-1.0.0.jar`.

**Limitations to remember:** `jar-with-dependencies` is a basic package. Do not claim it handles service provider collisions, signatures, or config registries like `ServicesResourceTransformer`. For applications with multiple SPI-based frameworks, inspect the JAR contents carefully and consider Shade.

### When Assembly Fits Better Than an Uber JAR

Assembly also supports `bin`/custom descriptors to create:

~~~text
distribution.zip
  bin/start.sh
  bin/start.cmd
  lib/app.jar
  lib/dependency-a.jar
  lib/dependency-b.jar
  config/application.properties
  README.md
  LICENSE/NOTICE
~~~

This is a **diagram of a custom-descriptor distribution**, not the automatic output of `jar-with-dependencies`. It can be better when operators need to change configs or manage individual JARs instead of having one monolithic fat archive.

## 18. Maven package/install/deploy Does Not Mean "Running the Application"

| Command | Result | What It Does Not Do Automatically |
| --- | --- | --- |
| `mvn package` | Builds JAR/uber JAR in `target` | Does not upload artifacts to a remote repository |
| `mvn install` | Stores artifact/POM in local Maven repository | Does not deploy a running application |
| `mvn deploy` | Publishes artifact to Maven remote repository | Does not start a service in production |
| `java -jar ...` | Launches a Java program | Does not download missing Maven dependencies |
| Docker/container deployment | Builds/runs container with its own runtime and config | Not generated automatically by Shade Plugin |

With `shadedArtifactAttached=false`, Shade replaces the main Maven artifact with the Uber JAR before `install`/`deploy`. With classifier `all`, Maven can install/deploy both the main thin artifact and the secondary artifact.

What to review in the release pipeline: **which artifact is published under the main GAV, which is a classifier, and which one consumers pull**. Do not let a CI job run `java -jar target/*jar` with an unselective wildcard, as it may pick the thin JAR or another JAR.

## 19. Reproducible Builds and Supply-Chain Integrity

"A single JAR" does not automatically mean a **byte-for-byte repeatable** artifact. Output can vary due to:

- Java compiler/JDK version.
- Maven plugins/shade/assembly versions.
- Dependency resolution and snapshot versions.
- ZIP timestamps/ordering, manifest entries, and generated build metadata.
- Environment-dependent resource filtering.
- File encoding/locale.
- Non-deterministic external generators.

To stabilize:

1. Pin Maven/JDK/plugins/dependencies in the release pipeline.
2. Restrict `SNAPSHOT`s and dynamic version ranges for releases.
3. Use `project.build.outputTimestamp` if your plugins/build stack support reproducible archives.
4. Avoid embedding build timestamps/hostnames/unnecessary tokens.
5. Record artifact checksums, Maven coordinates, commit, and build environment.
6. Verify published POM/metadata and actual JAR bytes.
7. Maintain an SBOM or dependency inventory of bundled components.
8. Preserve `LICENSE`/`NOTICE` per legal obligations.
9. Run vulnerability/license scans on **embedded dependencies**, not only on the external Maven runtime classpath.
10. Sign or verify the final release artifact per policy.

Linux example:

~~~bash
sha256sum target/uber-demo-1.0.0.jar
~~~

PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -Path "target/uber-demo-1.0.0.jar"
~~~

The SHA-256 value must be computed from actual bytes; **you cannot hardcode one fixed digest across all machines and builds**. Checksums help compare contents but do not by themselves prove who released the JAR; a trust chain/signature/provenance is needed where required.

### Security Updates Do Not Disappear When a Dependency Is Embedded

A library with a CVE bundled inside an Uber JAR still needs updating. Because library code is **part of the artifact**, updating a dependency typically requires **rebuilding and releasing a new Uber JAR**. You cannot simply swap `lib/foo.jar` as in a separated-library distribution.

This is a key operational cost of choosing a monolithic artifact.

## 20. Advanced Cases Requiring Custom Design

### 20.1. Spring Boot Executable JAR

The Spring Boot Maven Plugin normally builds JARs with nested libraries and Spring Boot's launcher. This is **not the same** as Shade flattening classes into the archive root.

If an application already uses Spring Boot repackage, do not add Shade to the same artifact without reading integration documentation and testing runtime behavior. Choose one primary packaging mechanism rather than combining them arbitrarily.

### 20.2. Java Platform Module System (JPMS)

Some JARs contain `module-info.class`. Merging multiple modules into one flat JAR can invalidate module metadata or service declarations. You need to test running on the module path, service binding, automatic modules, and what Shade actually alters.

A flat Uber JAR is typically suited for **classpath** execution, not as a modular runtime image. To bundle JDK+modules, investigate `jlink`/`jpackage` and their constraints.

### 20.3. Native Libraries and Platform-Specific Classifiers

A dependency may use `.dll`, `.so`, `.dylib`, or select classifiers by OS/architecture. When bundling, ensure the appropriate binary is included, the loader knows how to extract/load it, and every target runtime platform is tested.

An Uber JAR containing a **Linux native library** will not automatically run on Windows just because the extension is `.jar`.

### 20.4. Signed JARs and Framework Metadata

When removing original signature metadata, understand the difference between **avoiding verification failures on an altered archive** and **authenticating the final product**. For frameworks requiring signing or plugin caches, specialized tooling may be needed, or avoid shading those dependencies.

### 20.5. Logging Frameworks and Provider Discovery

A JAR containing `slf4j-api` without a compatible provider/implementation, or with multiple incompatible providers, may warn or log incorrectly. Shade only merges classes/resources; it does not choose compatible dependency versions for you. Inspect runtime logs and enforce a single designed logging implementation.

### 20.6. Reflection and Generated Proxies

If using Hibernate, Jackson, CDI, Micronaut, dependency injection, or scripting, do not turn on `minimizeJar` before running integration tests. If relocating, additionally check metadata/resource mappings and classes referenced indirectly by string names.

## 21. QA Strategy for Uber JARs

Seeing `mvn package` print `BUILD SUCCESS` **is not enough** to prove the distribution artifact works. A practical QA process:

### 21.1. Inspect Build Inputs

~~~bash
mvn -version
mvn help:effective-pom
mvn dependency:tree
~~~

Check Maven/JDK versions, dependencies, Shade/Assembly executions, and active profiles. `dependency:tree` shows the **Maven graph**, not the final class list inside the shaded archive.

### 21.2. Clean Build

~~~bash
mvn -B clean verify
~~~

`clean` prevents stale outputs, while `verify` runs unit tests and checks configured up to the `verify` phase. If the project has integration tests using Failsafe, confirm the goals are bound properly; do not assume `verify` runs an unconfigured suite.

### 21.3. Inspect Manifest and Dependency Classes

~~~bash
jar tf target/uber-demo-1.0.0.jar
~~~

For the demo, `Main.class`, `StringUtils.class`, and the banner resource must be present. If relocations are enabled, **dependency class paths** inside the JAR change to the relocated package, so check the new paths.

### 21.4. Real Smoke Test via the Java Launcher

~~~bash
java -jar target/uber-demo-1.0.0.jar
~~~

If the program works on a developer laptop due to an implicit different classpath, test in a directory or CI image with no Maven repo and no arbitrary external classpath. **`java -jar` from a single path** is the test closest to the single-file distribution goal.

### 21.5. Verify Plugins and Resource Metadata

If the application uses `ServiceLoader`, run a test that actually invokes `ServiceLoader`. If Spring handlers or config registries are needed, verify the corresponding files after transformation. If native code is present, test on the target OS/architecture.

### 21.6. Verify Publication

If releasing with `mvn install` or `deploy`, inspect the reduced POM, main artifact/classifier, and dependency behavior in a test consumer. Do not just look at files in `target/` and assume the repository published properly.

### 21.7. Security/Legal Checks

Use dependency vulnerability scanning, license inventory, SBOM, artifact signing, and appropriate provenance. Do not delete `LICENSE`/`NOTICE` just to shrink size.

## 22. Troubleshooting: Symptoms, Causes, and Solutions

| Symptom | Common Cause | How to Check/Fix |
| --- | --- | --- |
| `no main manifest attribute` | Missing or wrong `ManifestResourceTransformer` | Inspect `META-INF/MANIFEST.MF`, configure `Main-Class` |
| `NoClassDefFoundError` with `java -jar` | Thin JAR, dependency excluded/minimized, wrong scope | `jar tf`, dependency tree, Shade filters |
| Build passes but `java -jar` fails | Only unit tested with full Maven test classpath, no output smoke test | Run the actual executable artifact |
| `Invalid signature file digest` | Original `META-INF` signature metadata invalid after merge | Check `.SF/.DSA/.RSA` filters and signing policy |
| `ServiceLoader` finds only one provider | Colliding `META-INF/services` file overwritten | Use `ServicesResourceTransformer` and test providers |
| App misses config resource | Duplicate path or filtered resource | Inspect JAR entries, transformers, input resource roots |
| `ClassNotFoundException` only during reflection | `minimizeJar` removed dynamically loaded class | Turn off minimization or configure `entryPoints` and test |
| `NoSuchMethodError` when embedded in host | Class version conflict on classpath | Review dependency mediation and relocation |
| Maven warns about overlapping classes | Multiple dependencies have the same FQCN | Identify source, selectively exclude duplicate dependency |
| Runtime behavior changes after relocation | Class name strings, `ServiceLoader`, or reflection not updated | Audit metadata, run integration tests |
| JAR contains inner JAR files yet classes are missing | Standard Java classloader does not handle nested JARs | Flatten or use an appropriate framework launcher |
| `java -jar target/*.jar` runs wrong file | Both thin and shaded/assembly outputs exist | Specify explicit filename/classifier |
| CI lacks classifier `all` artifact | `shadedArtifactAttached` false or wrong deploy scope | Check `shadedArtifactAttached`, classifier, install/deploy |
| Consumers re-download embedded libs | Published POM does not reflect shaded contents | Review dependency-reduced POM, consumer graph |
| License `NOTICE` lost | Reckless resource merging | Use transformers/policy and check legal artifacts |
| Executable too large | Unnecessary runtime dependencies bundled | Review scopes, `artifactSet`, and dependency graph |
| Small JAR fails in production | `minimizeJar` dropped reflection/service classes | Turn off minimize, add tests |
| Java 17 class fails on Java 11 | Incompatible bytecode/JDK target | Check `maven.compiler.release`, runtime Java version |
| Works only on Linux, fails on Windows | Native binary/platform-specific dependency | Build/test OS-appropriate artifacts |
| Spring Boot JAR fails after Shade | Two packaging mechanisms conflict | Use one framework-supported packaging pipeline |
| Project depending on shaded library has API errors | Relocation exposed/broke public types | Design a separate library artifact |
| `mvn clean` does not delete reduced POM | `dependency-reduced-pom` is in `basedir` | Manage `.gitignore`/cleanup properly |
| Scanners miss embedded CVEs | Dependency metadata reduced or scanner only reads POM | Scan shaded contents, maintain SBOM |

**Do not fix a `NoClassDefFoundError` by randomly copying every JAR into the archive.** Determine exactly which dependency owns the class, its scope, exclusions, version, and whether the class was minimized/relocated or if runtime genuinely needs an external JAR.

## 23. Working with Real JARs: Step-by-Step Checklist

1. Define the distribution goal: **one executable JAR**, a library, or a ZIP/TAR with a `lib/` directory?
2. Check target Java runtime and whether native assets are required.
3. Choose **Shade** for Uber JARs needing resource merging/relocation; **Assembly** for basic bundles or distribution archives.
4. Pin plugin versions and dependencies.
5. Declare `Main-Class` if running with `java -jar`.
6. Identify dependencies to embed; review `compile`/`runtime`/`test`/`provided` scopes.
7. Do not add a duplicate `jar:jar` execution alongside default packaging binding.
8. If using `META-INF/services`, add `ServicesResourceTransformer` and test real discovery.
9. If resources share names, choose transformers matching each file's semantics.
10. Relocate only when solving a conflict; test reflection/API boundaries.
11. Keep `minimizeJar=false` until regression coverage is sufficient.
12. Handle signed JAR metadata intentionally; do not treat signature removal as proof of security.
13. Preserve `LICENSE`/`NOTICE` and dependency inventory/SBOM.
14. Decide between replacing the main artifact or attaching classifier `all`.
15. Review the dependency-reduced POM when publishing the artifact.
16. Use `mvn clean verify` for a clean build.
17. Use `jar tf` to verify actual entries.
18. Run `java -jar` on the final artifact in a production-like environment.
19. Include smoke/integration tests for `ServiceLoader`, config resources, native code, and reflection.
20. Verify the final checksum/provenance and exact deployed artifact.
21. Do not mix Maven Shade with Spring Boot repackage or other framework packaging without verification.
22. Keep runtime secrets and environment config outside the JAR whenever possible.
23. Verify rollback and rebuild capability when a dependency has a vulnerability.
24. For library artifacts, consider keeping a standard thin JAR instead of forcing every consumer to take an Uber JAR.

## 24. Self-Check Questions

**Q1.** Why can `mvn package` succeed in creating a JAR while `java -jar` still fails with class not found?

**A:** The default JAR usually contains only the project's classes/resources. Runtime dependencies live in separate JARs, so the launcher cannot find them unless merged or configured on the classpath.

**Q2.** Does adding `Main-Class` to the manifest automatically bundle dependencies?

**A:** No. `Main-Class` only specifies the entry point; you still need a packaging or classpath strategy.

**Q3.** Does `java -jar` ask Maven to download dependencies listed in the POM?

**A:** No. The Java launcher does not perform Maven dependency resolution.

**Q4.** Does a JAR containing `lib/library.jar` inside it automatically load classes from that library?

**A:** Not with the standard Java classloader, unless a specialized loader/framework handles nested JARs.

**Q5.** How does Shade differ from Assembly `jar-with-dependencies`?

**A:** Shade offers relocation, resource transformers, and minimization/reduced POM; the Assembly descriptor is a basic merge mechanism also suited for other distributions.

**Q6.** When two dependencies both contain `META-INF/services/com.example.spi.Codec`, is copying one file enough?

**A:** No if both providers are needed. Service metadata must be merged properly, such as with `ServicesResourceTransformer`.

**Q7.** Should `minimizeJar` be enabled right away when a project uses reflection and SPI?

**A:** No unless tests cover all dynamically loaded classes. Static analysis may fail to retain enough classes.

**Q8.** How does `shadedArtifactAttached=false` differ from `true`?

**A:** `false` makes the shaded artifact the project's main artifact; `true` attaches a secondary artifact with a classifier while keeping the main artifact separate.

**Q9.** Why does Shade have a dependency-reduced POM?

**A:** So publication metadata does not keep instructing consumers to download dependencies already embedded and unneeded externally. It does not replace inventorying embedded components.

**Q10.** Does deleting `.SF/.RSA/.DSA` mean the new JAR is signed and trusted?

**A:** No. It strips original signature metadata that no longer applies; the final artifact must be signed/verified separately if policy requires.

**Q11.** Is `MainTest` passing enough proof that `java -jar` will work on another machine?

**A:** No. Unit tests use the Maven test classpath. You must run the final artifact itself with the Java launcher and test runtime paths.

**Q12.** Can an Uber JAR contain the JDK, database, and secret manager?

**A:** Not by default. It only packages selected classes/resources; the runtime JDK, external services, and configs still need separate provisioning.

**Q13.** When should you choose a distribution ZIP with `lib/` instead of an Uber JAR?

**A:** When you need to manage individual dependencies separately, include native files, shell scripts, external configs, legal docs, or leverage better layer/cache behavior.

**Q14.** If a dependency gets a CVE after being shaded, do you need to rebuild?

**A:** Usually yes: the embedded library is part of the Uber JAR bytes and must be updated via a newly released artifact.

**Q15.** With a Spring Boot executable JAR containing nested dependencies, should you run Shade on the output just to make a "fatter JAR"?

**A:** Not by default. Spring Boot has its own launcher and packaging; mixing two mechanisms can break the JAR.

## 25. Official References

- [Apache Maven Shade Plugin — Introduction](https://maven.apache.org/plugins/maven-shade-plugin/)
- [Apache Maven Shade Plugin — Executable JAR](https://maven.apache.org/plugins/maven-shade-plugin/examples/executable-jar.html)
- [Apache Maven Shade Plugin — Resource Transformers](https://maven.apache.org/plugins/maven-shade-plugin/examples/resource-transformers.html)
- [Apache Maven Shade Plugin — Class Relocation](https://maven.apache.org/plugins/maven-shade-plugin/examples/class-relocation.html)
- [Apache Maven Shade Plugin — Attaching the Shaded Artifact](https://maven.apache.org/plugins/maven-shade-plugin/examples/attached-artifact.html)
- [Apache Maven Shade Plugin — Selecting Contents](https://maven.apache.org/plugins/maven-shade-plugin/examples/includes-excludes.html)
- [Apache Maven Shade Plugin — shade:shade Parameters](https://maven.apache.org/plugins/maven-shade-plugin/shade-mojo.html)
- [Apache Maven Assembly Plugin — Usage](https://maven.apache.org/plugins/maven-assembly-plugin/usage.html)
- [Apache Maven Assembly Plugin — Predefined Descriptors](https://maven.apache.org/plugins/maven-assembly-plugin/descriptor-refs.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Commons Lang — Release Notes](https://commons.apache.org/proper/commons-lang/changes.html)
