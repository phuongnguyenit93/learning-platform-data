# Packaging a Standalone Runnable Application and Verifying It Outside the IDE with Maven

> **Build Tool Maven · Comprehensive Practice**  
> An end-to-end exercise with **Maven 3.9.x, JDK 17**: design a Java application with a **runtime library** and a **classpath resource**, write JUnit 5 tests, use Maven Shade Plugin 3.6.2 to build an **executable/uber-JAR**, optionally build a **ZIP distribution** with Maven Assembly Plugin 3.8.0, inspect `META-INF/MANIFEST.MF`, verify real entries in the archive, run from **a directory outside the project** on Java 17 **without an IDE or Maven to launch it**, compare SHA-256 checksums, perform smoke tests on the delivered artifact, and troubleshoot failures. Commands, filenames, and stdout in this lesson match the sample project; Maven log output and SHA-256 values depend on the real environment.

## 1. Defining "Running Standalone" Before Starting

Running an application **standalone outside the IDE** within the scope of this lesson means:

- Compiled and packaged into an **executable JAR** (`.jar`).
- The JAR has a valid **entry point** (`Main-Class`).
- Application classes, required runtime libraries, and bundled resources **are present per the packaging contract**.
- Another machine only needs a **compatible Java runtime** and the artifact file, without needing project sources, an IDE, a local Maven repository, or Maven to launch.
- Run documentation specifies the exact command, minimum JDK, input arguments, external configuration if any, and how to recognize success/failure.

**It does NOT mean "Java does not need to be installed."** A self-running JAR is not a native `.exe`; `java -jar` still requires an appropriate Java runtime. To distribute a bundled runtime or create a native installer, explore `jlink`, `jpackage`, or another packaging mechanism; do not assume a shaded JAR bundles a JVM.

### 1.1. Scenario the Learner Needs to Complete

```text
Java source + resource + Maven POM
             |
       mvn clean verify
             |
       JUnit tests PASS
             |
   JAR Plugin -> thin JAR
             |
   Shade Plugin -> executable uber-JAR
             |
       target/standalone-cli-1.0.0.jar
             |
       Archive audit + smoke test
             |
       SHA-256 + CI evidence
             |
             +--> Copy JAR to temp directory -> java -jar -> PASS
             |
             +--> ZIP distribution (dist profile)
                        |
                  Extract in another directory
                        |
                  bin/run.sh or bin/run.cmd -> PASS
```

**Most important completion criterion:** not merely `BUILD SUCCESS`, but **the delivered file itself** running properly without an IDE classpath and independent of the build workspace's `target/classes`.

## 2. Do Not Confuse Four Types of Build Outputs

| Type | Example | Contains | Execution contract |
| --- | --- | --- | --- |
| Classes output | `target/classes/` | `.class` files and copied resources | Temporary output only; not a JAR |
| Thin JAR | `target/standalone-cli-1.0.0.jar` before Shade | App classes, resources, manifest; usually lacks external libs | Needs additional runtime classpath if app uses libs |
| Uber/fat/shaded JAR | `target/standalone-cli-1.0.0.jar` after Shade in this lab | App classes + Commons Lang + resources + executable manifest | `java -jar` suffices if only Java runtime is needed |
| Distribution ZIP | `target/standalone-cli-1.0.0-dist.zip` | Final shaded JAR and OS launcher scripts in folders | Extract and run the launcher for the target OS |

The filename `standalone-cli-1.0.0.jar` **does not prove by itself** that it is shaded; you must know the build goals/profiles and inspect **the actual archive bytes**.

A Spring Boot executable JAR, a WAR running inside a servlet container, or a JPMS modular JAR has different structure/commands. The lab picks a **Java classpath application packaged with Shade** so learners see every step clearly.

## 3. Sufficient Background Knowledge

### 3.1. Maven Lifecycle

Relevant phases:

```text
validate
    |
compile          -> compile main Java sources
    |
test-compile     -> compile test sources
    |
test             -> Surefire runs JUnit
    |
package          -> JAR Plugin builds archive, Shade Plugin processes artifact
    |
verify           -> checks/goals bound at verify; optionally builds ZIP per profile
    |
install          -> writes GAV into local Maven repository
    |
deploy           -> publishes GAV to remote Maven repository
```

`mvn clean verify` runs the **clean lifecycle first**, then the default lifecycle through `verify`. It **does not upload** artifacts to a registry. `mvn install` differs from `deploy`; neither is **required** just to smoke-test the JAR in a temporary directory.

### 3.2. Paths to Distinguish

```text
src/main/java             Production Java sources
src/main/resources        Bundled application resources
src/test/java             Unit tests
src/test/resources        Test-only resources

target/classes            Main classes and main resources
target/test-classes       Test classes and test resources
target/surefire-reports   JUnit XML/text evidence
target/*.jar              Packaged JAR(s)
~/.m2/repository          Maven local dependency/plugin repository cache
```

**`src/test/resources` does not automatically go into the main JAR.** The IDE and JUnit test classpath see test resources, whereas the packaged app does not. This is one of the top reasons behind "tests green, deploy broken."

### 3.3. `java -jar` vs. `java -cp`

```bash
java -jar app.jar
```

reads `Main-Class` from the JAR's manifest and uses the runtime classpath per the JAR/manifest layout. Per the Java launcher specification, **external classpath settings passed via `-cp` are ignored in normal usage when `-jar` is chosen**.

```bash
java -cp "app.jar:lib/*" org.example.standalone.App
```

specifies the **main class on the command line** and supplies runtime libraries from `lib/`; use `;` as the separator on Windows.

A thin JAR with a valid `Main-Class` **can still lack libraries under `java -jar`**. Shade Plugin creates a JAR holding the required runtime classes for single-file deployment.

### 3.4. A JAR Is Not a Place for Secrets

Files in `src/main/resources` are typically copied straight into the archive and easily inspected with `jar tf` or ZIP tools. **Never** bundle passwords, tokens, private keys, or production secrets into a JAR. Secrets belong in protected external configuration or a secret manager.

## 4. Practice Task: A Greeting Application

The application has **three mandatory traits**:

1. A **Java entry point** at `org.example.standalone.App`.
2. A real **runtime dependency**: `org.apache.commons:commons-lang3:3.14.0`, calling `StringUtils.upperCase`.
3. A **resource** packaged onto the classpath: `messages/banner.properties`.

With an argument:

```bash
java -jar standalone-cli-1.0.0.jar Maven
```

**Exact application stdout:**

```text
Standalone Demo | HELLO OUTSIDE IDE | Maven
```

With no arguments:

```bash
java -jar standalone-cli-1.0.0.jar
```

**Exact stdout:**

```text
Standalone Demo | HELLO OUTSIDE IDE | world
```

These outputs are produced by `App.java` and `banner.properties` below, not text guessed from a Maven logger.

### 4.1. Complete Project Layout

```text
standalone-cli/
├── pom.xml
├── audit/
│   └── JarAudit.java
├── scripts/
│   ├── run.sh
│   └── run.cmd
├── src/
│   ├── assembly/
│   │   └── distribution.xml
│   ├── main/
│   │   ├── java/
│   │   │   └── org/example/standalone/App.java
│   │   └── resources/
│   │       └── messages/banner.properties
│   └── test/
│       └── java/org/example/standalone/AppTest.java
└── target/                   (generated by Maven after build)
```

**Do not place `audit/JarAudit.java` inside `src/main/java`.** It is just an audit utility for checking the final JAR, not part of the shipped application.

**Do not place `scripts/run.sh` inside `src/main/resources`.** It belongs to the ZIP distribution, not the Java classpath resources.

## 5. Complete POM: Java 17, JUnit, Shade, and ZIP Profile

The `pom.xml` below can be used verbatim for the project tree above. No private repository, publisher token, or GPG key is needed to build. Network access must allow Maven to resolve dependencies/plugins from Maven Central or an approved mirror.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>standalone-cli</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Standalone CLI</name>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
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
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.5.1</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>org.example.standalone.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.6.2</version>
                <executions>
                    <execution>
                        <id>create-executable-jar</id>
                        <phase>package</phase>
                        <goals>
                            <goal>shade</goal>
                        </goals>
                        <configuration>
                            <createDependencyReducedPom>false</createDependencyReducedPom>
                            <shadedArtifactAttached>false</shadedArtifactAttached>
                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>org.example.standalone.App</mainClass>
                                </transformer>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>dist</id>
            <build>
                <plugins>
                    <plugin>
                        <groupId>org.apache.maven.plugins</groupId>
                        <artifactId>maven-assembly-plugin</artifactId>
                        <version>3.8.0</version>
                        <executions>
                            <execution>
                                <id>zip-final-executable-jar</id>
                                <phase>verify</phase>
                                <goals>
                                    <goal>single</goal>
                                </goals>
                                <configuration>
                                    <descriptors>
                                        <descriptor>src/assembly/distribution.xml</descriptor>
                                    </descriptors>
                                </configuration>
                            </execution>
                        </executions>
                    </plugin>
                </plugins>
            </build>
        </profile>
    </profiles>
</project>
```

### 5.1. Why Pin Versions?

Maven plugins are also build inputs. If every build resolves different plugin versions, reproducibility suffers. The POM pins the versions needed in the lab; in real projects, consult **support matrices and security updates** before picking or upgrading versions.

The Java 17 target is set with:

```xml
<maven.compiler.release>17</maven.compiler.release>
```

This selects the Compiler Plugin's API/classfile target; **it does not install Java 17** on the user's machine. Use `java -version` to confirm the actual runtime.

### 5.2. When Does Shade Run?

`maven-jar-plugin` binds to `package` under `jar` packaging, building the main JAR from `target/classes`. Afterward, `maven-shade-plugin`'s execution at `package` processes the project artifact and resolved runtime dependencies.

In the lab POM:

```xml
<shadedArtifactAttached>false</shadedArtifactAttached>
```

means the shaded JAR **replaces the main artifact**. Therefore the file to run and deliver is:

```text
target/standalone-cli-1.0.0.jar
```

Other projects may set `shadedArtifactAttached=true`, `shadedClassifierName`, `finalName`, or `outputFile` and produce different names. **Do not assume the lab filename applies to every POM.**

### 5.3. `ManifestResourceTransformer` and `ServicesResourceTransformer`

`ManifestResourceTransformer` puts:

```text
Main-Class: org.example.standalone.App
```

into the executable shaded JAR. `ServicesResourceTransformer` merges `META-INF/services` when JARs provide service provider descriptors. Although this lab does not use `ServiceLoader` directly, this configuration demonstrates avoiding a common pitfall when shading multiple libraries.

**Do not assume Shade automatically fixes every framework-specific metadata file** (Spring, Plexus, signed JARs, module descriptors...). Applications with frameworks or heavy reflection require reviewing transformers, minimization, and relocation specifically.

### 5.4. Why `createDependencyReducedPom=false`?

The lab ships **a standalone runnable application**, not a library for Maven consumers. Suppressing the dependency-reduced POM avoids generating an extra file next to sources. However, if a project **publishes a shaded library**, you must design the published POM and transitive dependency semantics carefully; do not copy this setting blindly.

### 5.5. Why Does Assembly Live in Profile `dist` and Phase `verify`?

The basic goal:

```bash
mvn clean verify
```

builds only the executable shaded JAR and runs tests. When a user-facing bundle is desired:

```bash
mvn -Pdist clean verify
```

the `dist` profile activates Assembly Plugin; the execution binds to `verify`, i.e., **after `package` has produced the final JAR**. The descriptor is supplied in `src/assembly/distribution.xml`.

In multi-module Java reactors, ordering and artifact gathering can be more complex. Because this example is **single-module**, output paths and names are explicit and straightforward.

## 6. Resource Bundled into the JAR: `banner.properties`

Create:

`src/main/resources/messages/banner.properties`

```properties
app.name=Standalone Demo
app.greeting=hello outside ide
```

Maven Resources Plugin copies main resources into:

```text
target/classes/messages/banner.properties
```

JAR Plugin then packages from the main output directory, and Shade preserves this resource inside the final JAR at ZIP path:

```text
messages/banner.properties
```

**Do not use** the path `src/main/resources/messages/banner.properties` once the app runs outside the project directory, because the source tree is not distributed. Code must read resources **from the classpath**.

### 6.1. Classpath Paths vs. Filesystem Paths

```java
App.class.getResourceAsStream("/messages/banner.properties");
```

the leading `/` searches from the classpath root.

By contrast:

```java
App.class.getResourceAsStream("messages/banner.properties");
```

searches relative to `App`'s package `org.example.standalone`, yielding a different resource path. Read the API carefully, as a single `/` character explains "the resource is inside the JAR yet the app reports missing."

### 6.2. Do Not Confuse `src/main/resources` and `src/test/resources`

If a file sits in `src/test/resources`, the JUnit test classpath sees it and tests PASS, yet the final production JAR normally **excludes** test resources. In the diagnostic section of this lesson, we will deliberately reproduce and fix this bug.

## 7. `App.java`: Complete Standalone Program

File:

`src/main/java/org/example/standalone/App.java`

```java
package org.example.standalone;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Properties;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    private static Properties loadBanner() {
        Properties properties = new Properties();

        try (InputStream stream = App.class.getResourceAsStream(
                "/messages/banner.properties")) {
            if (stream == null) {
                throw new IllegalStateException(
                        "Missing classpath resource: messages/banner.properties");
            }
            properties.load(new InputStreamReader(
                    stream, StandardCharsets.UTF_8));
        } catch (IOException exception) {
            throw new IllegalStateException(
                    "Cannot read banner resource", exception);
        }

        return properties;
    }

    public static String render(String target) {
        Properties properties = loadBanner();

        String appName = properties.getProperty("app.name");
        String greeting = properties.getProperty("app.greeting");
        if (appName == null || greeting == null) {
            throw new IllegalStateException(
                    "Missing app.name or app.greeting");
        }

        String recipient = target == null || target.isBlank()
                ? "world"
                : target.strip();

        return appName + " | "
                + StringUtils.upperCase(greeting, Locale.ROOT)
                + " | " + recipient;
    }

    public static void main(String[] args) {
        if (args.length > 1) {
            System.err.println(
                    "Usage: java -jar standalone-cli-1.0.0.jar [name]");
            System.exit(2);
            return;
        }

        String recipient = args.length == 0 ? null : args[0];
        System.out.println(render(recipient));
    }
}
```

### 7.1. Intentional Details

- `public static void main(String[] args)` is the standard Java entry point.
- `StringUtils.upperCase(...)` uses **`commons-lang3`** as a real runtime dependency, avoiding a pure-JDK demo that wouldn't prove Shade bundled the library.
- `Locale.ROOT` avoids locale-dependent uppercasing on the user's machine.
- `Properties.load(Reader)` with `InputStreamReader(..., UTF_8)` specifies the resource encoding explicitly.
- `getResourceAsStream` reads directly from the JAR loaded by the classloader, not the project source directory.
- `String.isBlank()` and `String.strip()` target Java 17.
- Missing resources or missing properties **fail explicitly**.
- More than one argument prints usage to **stderr** and exits with code `2`, avoiding fake-success stdout.

### 7.2. Exact Outputs

```bash
java -jar target/standalone-cli-1.0.0.jar Maven
```

Stdout:

```text
Standalone Demo | HELLO OUTSIDE IDE | Maven
```

```bash
java -jar target/standalone-cli-1.0.0.jar
```

Stdout:

```text
Standalone Demo | HELLO OUTSIDE IDE | world
```

If passing an argument containing spaces, quote it:

```bash
java -jar target/standalone-cli-1.0.0.jar "  Maven  "
```

Output remains:

```text
Standalone Demo | HELLO OUTSIDE IDE | Maven
```

Reason: `strip()` removes leading/trailing Unicode whitespace per Java spec, without collapsing/removing internal spaces.

### 7.3. Running with Too Many Arguments

```bash
java -jar target/standalone-cli-1.0.0.jar A B
```

The app prints usage to stderr:

```text
Usage: java -jar standalone-cli-1.0.0.jar [name]
```

and exits with code `2`. How shells/CI display stderr varies, while the Java code itself prints that exact line.

**Do not mislabel every non-zero exit as "Maven build broken."** The error occurred inside the packaged application; check arguments/runtime.

## 8. JUnit 5 Verifying Logic Before Packaging

File:

`src/test/java/org/example/standalone/AppTest.java`

```java
package org.example.standalone;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void rendersDefaultRecipient() {
        assertEquals(
                "Standalone Demo | HELLO OUTSIDE IDE | world",
                App.render(null));
    }

    @Test
    void rendersNamedRecipient() {
        assertEquals(
                "Standalone Demo | HELLO OUTSIDE IDE | Maven",
                App.render(" Maven "));
    }

    @Test
    void treatsBlankRecipientAsDefault() {
        assertEquals(
                "Standalone Demo | HELLO OUTSIDE IDE | world",
                App.render("\t  "));
    }

    @Test
    void readsResourceAndUsesRuntimeLibrary() {
        String actual = App.render("CI");
        assertTrue(actual.startsWith(
                "Standalone Demo | HELLO OUTSIDE IDE"));
        assertEquals(
                "Standalone Demo | HELLO OUTSIDE IDE | CI",
                actual);
    }
}
```

JUnit Jupiter **5.11.4** has `test` scope. Maven Surefire Plugin **3.6.1** discovers test classes matching `*Test`.

### 8.1. Running Tests

```bash
mvn -B -ntp clean test
```

Expected summary line:

```text
Tests run: 4, Failures: 0, Errors: 0, Skipped: 0
```

This is the **expected result** from four test methods, not a log already executed on the machine. To prove it ran, check exit code and:

```text
target/surefire-reports/TEST-org.example.standalone.AppTest.xml
```

### 8.2. Unit Tests Are Not Enough for an Executable JAR

JUnit runs with a classpath supplied by Surefire/Maven, typically containing:

```text
target/classes
target/test-classes
compile/test dependency JARs
```

Meanwhile, `java -jar` executes the **packaged archive** without Maven automatically adding local dependency JARs. Thus unit tests PASSING **does not prove the executable shaded JAR contains enough runtime classes**.

The mandatory next step is **smoke-testing the JAR file itself**.

## 9. Building the Executable JAR

From project root:

```bash
java -version
javac -version
mvn -version
mvn -B -ntp clean verify
```

Requirements: JDK 17+, Maven 3.9.x, approved repositories/mirrors having required plugins/dependencies. `-B` enables batch mode and `-ntp` suppresses transfer progress; neither changes artifact contents.

### 9.1. Expected Outputs

```text
target/
├── classes/
│   ├── org/example/standalone/App.class
│   └── messages/banner.properties
├── test-classes/
│   └── org/example/standalone/AppTest.class
├── surefire-reports/
│   └── TEST-org.example.standalone.AppTest.xml
└── standalone-cli-1.0.0.jar
```

Maven metadata, generated files, and **an original/unshaded backup JAR** may also exist depending on Shade Plugin. Do not claim this is an exhaustive list of every file in `target`.

### 9.2. Checking That the JAR Is Non-Empty

On Linux/macOS:

```bash
test -s target/standalone-cli-1.0.0.jar
```

This checks the file exists and has size > 0. That alone is insufficient; a malformed `.jar` file can still be non-empty.

On PowerShell:

```powershell
$jar = Get-Item -LiteralPath .\target\standalone-cli-1.0.0.jar
if ($jar.Length -le 0) {
    throw "JAR file is empty"
}
```

### 9.3. Checking Valid ZIP Archive Structure

```bash
jar tf target/standalone-cli-1.0.0.jar
```

JARs use ZIP layout; `jar tf` lists entry names. It reports errors if the archive is corrupt/truncated. Still, **listing entries does not prove the app runs properly**.

## 10. Inspecting Manifest, App Class, Resource, and Runtime Library

A valid shaded JAR for this lab must contain at least:

```text
META-INF/MANIFEST.MF
org/example/standalone/App.class
messages/banner.properties
org/apache/commons/lang3/StringUtils.class
```

### 10.1. `jar tf` on Linux/macOS

```bash
jar tf target/standalone-cli-1.0.0.jar \
    | grep -Fx "org/example/standalone/App.class"

jar tf target/standalone-cli-1.0.0.jar \
    | grep -Fx "messages/banner.properties"

jar tf target/standalone-cli-1.0.0.jar \
    | grep -Fx "org/apache/commons/lang3/StringUtils.class"
```

Each command should match exactly one entry path. `grep -Fx` matches full lines, avoiding accidental matches like `StringUtils$...class`.

### 10.2. `Main-Class`

The manifest should contain:

```text
Main-Class: org.example.standalone.App
```

Use `unzip -p` on systems with `unzip`:

```bash
unzip -p target/standalone-cli-1.0.0.jar META-INF/MANIFEST.MF
```

On JDK-only systems, use the **Java `JarFile` audit tool** in Section 11 to read the manifest via standard API instead of relying on `unzip`.

**Do not write:**

```text
Main-Class: org/example/standalone/App.class
```

That is a **ZIP entry path**, not a fully qualified class name.

### 10.3. Having `StringUtils.class` Does Not Guarantee All Dependencies Are Right

The lab only calls `StringUtils.upperCase`, and seeing the Commons Lang class inside the archive proves Shade bundled this runtime dependency. For real frameworks, also check:

- Reflectively loaded classes and service providers.
- `META-INF/services`/framework descriptors.
- Native libraries and OS-specific dependencies.
- Conflicting dependency versions.
- Licenses/NOTICE.
- Vulnerability scanning and artifact provenance.

In other words, entry inspection is **necessary but not sufficient**.

## 11. `audit/JarAudit.java`: Inspecting the Final JAR Independently of Maven

File `audit/JarAudit.java` does not sit on the Java application classpath. It uses Java 17's **single-file source launcher**, needing only the JDK—neither Maven nor Commons Lang—during the audit step.

```java
import java.nio.file.Path;
import java.util.jar.Attributes;
import java.util.jar.JarFile;
import java.util.jar.Manifest;

public final class JarAudit {
    private JarAudit() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java audit/JarAudit.java PATH_TO_JAR");
        }

        Path path = Path.of(args[0]);
        try (JarFile jar = new JarFile(path.toFile())) {
            Manifest manifest = jar.getManifest();

            String mainClass = manifest == null
                    ? "(missing)"
                    : manifest.getMainAttributes().getValue(
                            Attributes.Name.MAIN_CLASS);

            boolean appClass = jar.getJarEntry(
                    "org/example/standalone/App.class") != null;

            boolean resource = jar.getJarEntry(
                    "messages/banner.properties") != null;

            boolean commonsClass = jar.getJarEntry(
                    "org/apache/commons/lang3/StringUtils.class") != null;

            boolean pass = "org.example.standalone.App".equals(
                    mainClass) && appClass && resource && commonsClass;

            System.out.println("main-class=" + mainClass);
            System.out.println("app-class=" + appClass);
            System.out.println("resource=" + resource);
            System.out.println("commons-class=" + commonsClass);
            System.out.println("audit=" + (pass ? "PASS" : "FAIL"));

            if (!pass) {
                System.exit(3);
            }
        }
    }
}
```

### 11.1. Running the Audit

```bash
java audit/JarAudit.java target/standalone-cli-1.0.0.jar
```

**Exact stdout when the file matches the lab POM/profile:**

```text
main-class=org.example.standalone.App
app-class=true
resource=true
commons-class=true
audit=PASS
```

Exit code `0`.

If `Main-Class` is wrong, resource/class is absent, or Shade failed to bundle Commons Lang, the tool prints `audit=FAIL` and exits with code `3`. This creates a **JAR structure gate** in CI.

### 11.2. Limitations of the Utility

`JarAudit`:

- Checks the JAR is valid enough to open with `JarFile`.
- Checks the manifest and **four entry conditions**.
- Does not execute the app.
- Does not verify GPG/JAR signatures.
- Does not evaluate source code for vulnerabilities.
- Does not prove every class needed via reflection is present.
- Does not check external config or OS launcher permissions.
- Does not accept a different `Main-Class` from real projects; adapt the expected contract to use it elsewhere.

Therefore it must be combined with a **real smoke test**.

## 12. `java -jar` Smoke Test Right After Build

```bash
java -jar target/standalone-cli-1.0.0.jar Maven
```

Stdout:

```text
Standalone Demo | HELLO OUTSIDE IDE | Maven
```

When run with no arguments:

```bash
java -jar target/standalone-cli-1.0.0.jar
```

Stdout:

```text
Standalone Demo | HELLO OUTSIDE IDE | world
```

### 12.1. An Automated Bash Verification Script

From project root on Linux/GitHub Ubuntu runners:

```bash
set -euo pipefail

JAR="target/standalone-cli-1.0.0.jar"

test -s "$JAR"
java audit/JarAudit.java "$JAR"

ACTUAL="$(java -jar "$JAR" Maven)"
test "$ACTUAL" = "Standalone Demo | HELLO OUTSIDE IDE | Maven"

echo "executable JAR smoke test: PASS"
```

When all checks pass, the last line printed is:

```text
executable JAR smoke test: PASS
```

Before that line, `JarAudit` also printed five status lines. Do not treat the whole script as producing only a single line of stdout.

`set -e` stops the script if the utility/JAR returns non-zero, while `test` compares strings exactly. If a `java` command fails inside command substitution, check shell behavior carefully; in this script `test` on mismatched output also fails, though production CI should check **exit code** directly or use `if ! ...` to avoid shell quirks.

### 12.2. PowerShell Checking Both Exit Code and Stdout

```powershell
$jar = ".\target\standalone-cli-1.0.0.jar"

if (-not (Test-Path -LiteralPath $jar)) {
    throw "Missing JAR"
}

& java audit/JarAudit.java $jar
if ($LASTEXITCODE -ne 0) {
    throw "Archive audit failed"
}

$output = @(& java -jar $jar Maven)
if ($LASTEXITCODE -ne 0) {
    throw "Executable JAR failed"
}

if ($output.Count -ne 1 -or
    $output[0] -ne "Standalone Demo | HELLO OUTSIDE IDE | Maven") {
    throw "Unexpected stdout"
}

Write-Output "executable JAR smoke test: PASS"
```

This works on **PowerShell 5.1/7** with JDK 17+ in `PATH`. `JarAudit` needs a JDK compiler for Java source-file mode; standalone JAR runtime afterward only needs Java 17+.

## 13. Most Important Test: Running Outside the IDE and Outside the Project

If you only run from the project root, the app might accidentally read source files, configs, relative paths, or local libraries. Therefore create **a temporary directory outside the checkout** and copy **the executable JAR itself** there.

### 13.1. Linux/macOS: Temporary Directory

From project root, using Bash/sh with `mktemp`:

```bash
JAR_SOURCE="$PWD/target/standalone-cli-1.0.0.jar"
OUTSIDE_DIR="$(mktemp -d)"

cp "$JAR_SOURCE" "$OUTSIDE_DIR/"

(
  cd "$OUTSIDE_DIR"
  java -jar standalone-cli-1.0.0.jar Maven
)
```

**Exact stdout** from the app:

```text
Standalone Demo | HELLO OUTSIDE IDE | Maven
```

Neither `pom.xml`, `src/`, `target/classes`, nor `.m2` is copied to the temp directory. `java -jar` **does not invoke Maven**, so the app running here proves the local Maven dependency cache **is unnecessary at runtime for this example**.

### 13.2. Windows PowerShell: Temporary Directory

```powershell
$source = (Resolve-Path -LiteralPath `
    .\target\standalone-cli-1.0.0.jar).Path

$outside = Join-Path $env:TEMP (
    "standalone-smoke-" + [guid]::NewGuid().ToString("N"))

New-Item -ItemType Directory -Path $outside | Out-Null

Copy-Item -LiteralPath $source -Destination (
    Join-Path $outside "standalone-cli-1.0.0.jar")

Push-Location $outside
try {
    & java -jar .\standalone-cli-1.0.0.jar Maven
    if ($LASTEXITCODE -ne 0) {
        throw "java -jar failed"
    }
} finally {
    Pop-Location
}
```

Application stdout matches the Unix example. The commands keep the temp directory so you can inspect the delivered file; when cleaning up, **verify the exact path you created** before deleting so other data isn't affected.

### 13.3. What This Test Proves and Does Not Prove

Under the test conditions, it proves:

- The main class is loaded by the launcher.
- Java 17 runtime can execute the app.
- Dependency class `StringUtils` is supplied by the final JAR.
- Resource `messages/banner.properties` is found on the classpath.
- The app does not require the current working directory to be project source.
- The JAR does not need Maven when starting up.

It **does not** prove it runs on every OS/JDK version/CPU architecture, catch all production runtime bugs, prove container/installer configs are right, or replace security scanning.

Pure Java bytecode is highly portable, yet native JNI, fonts, timezones, locales, filesystem behavior, `ProcessBuilder`, and external services can still introduce differences.

## 14. Optional Practice: Packaging a ZIP Distribution

A single JAR may suffice for CI or machines that already have a Java runtime. When handing off to end users, however, a well-structured ZIP with launcher scripts can be more convenient.

The POM in Section 5 already defines the profile:

```bash
mvn -B -ntp -Pdist clean verify
```

For the profile to build the ZIP properly, add three files:

```text
src/assembly/distribution.xml
scripts/run.sh
scripts/run.cmd
```

### 14.1. Complete Assembly Descriptor

`src/assembly/distribution.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<assembly xmlns="http://maven.apache.org/ASSEMBLY/2.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/ASSEMBLY/2.2.0
                              https://maven.apache.org/xsd/assembly-2.2.0.xsd">
    <id>dist</id>
    <formats>
        <format>zip</format>
    </formats>
    <includeBaseDirectory>false</includeBaseDirectory>

    <fileSets>
        <fileSet>
            <directory>${project.build.directory}</directory>
            <outputDirectory>app</outputDirectory>
            <includes>
                <include>${project.build.finalName}.jar</include>
            </includes>
        </fileSet>
        <fileSet>
            <directory>${project.basedir}/scripts</directory>
            <outputDirectory>bin</outputDirectory>
            <includes>
                <include>run.sh</include>
            </includes>
            <fileMode>0755</fileMode>
        </fileSet>
        <fileSet>
            <directory>${project.basedir}/scripts</directory>
            <outputDirectory>bin</outputDirectory>
            <includes>
                <include>run.cmd</include>
            </includes>
        </fileSet>
    </fileSets>
</assembly>
```

**Explanation:**

- `<id>dist</id>` becomes the assembly ID/classifier; expected output file is `target/standalone-cli-1.0.0-dist.zip`.
- `<formats><format>zip</format></formats>` produces a ZIP.
- `<includeBaseDirectory>false</includeBaseDirectory>` places `app/` and `bin/` at the ZIP root.
- The JAR is pulled from `${project.build.directory}` **after Shade runs in `package`**.
- `<include>${project.build.finalName}.jar</include>` picks the fixed-name main artifact from the current POM, avoiding copying all `*.jar` (and accidentally picking up `original-*`).
- `fileMode 0755` sets Unix executable permission on the shell launcher when extraction tools/platforms preserve modes; `sh run.sh` still works if the execute bit is lost.
- No secrets, `~/.m2/repository`, test classes, or Java sources enter the ZIP.

**Important boundary:** the descriptor is a separate XML file; **do not embed this content inside `<pom.xml>`**.

### 14.2. Linux/macOS Launcher — `scripts/run.sh`

```sh
#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd "$(dirname "$0")" && pwd)

exec java -jar "$SCRIPT_DIR/../app/standalone-cli-1.0.0.jar" "$@"
```

Explanation:

- `SCRIPT_DIR` is computed from the **script's directory**, not the user's current working directory.
- The JAR path is quoted to support directories with spaces.
- `"$@"` preserves shell argument boundaries.
- `exec` replaces the shell with the Java process, properly forwarding exit codes and Unix signals.
- Requires Java 17+ in `PATH`. The script does not install Java.

**Do not** use `java -jar app.jar` relative to `PWD` because users may run the script from an entirely different directory.

### 14.3. Windows Launcher — `scripts/run.cmd`

```bat
@echo off
set "SCRIPT_DIR=%~dp0"
java -jar "%SCRIPT_DIR%..\app\standalone-cli-1.0.0.jar" %*
exit /b %ERRORLEVEL%
```

`%~dp0` is the directory containing the `.cmd` script, locating the JAR accurately even when launched from another working directory. `%*` forwards command-line arguments per `cmd.exe` semantics; for arguments with spaces, users should quote arguments when calling the script.

This is a **Windows CMD script**, not a PowerShell script. It requires `java` in `PATH`; otherwise the OS reports that the Java command cannot be found.

### 14.4. Building the ZIP

```bash
mvn -B -ntp -Pdist clean verify
```

When profile and descriptor are valid, expected outputs:

```text
target/standalone-cli-1.0.0.jar
target/standalone-cli-1.0.0-dist.zip
target/surefire-reports/TEST-org.example.standalone.AppTest.xml
```

With the descriptor above, the ZIP contains entries like:

```text
app/standalone-cli-1.0.0.jar
bin/run.sh
bin/run.cmd
```

The archive may also contain separate `app/` and `bin/` directory entries. Do not treat directory entries as errors.

### 14.5. Why Not Use Assembly `jar-with-dependencies` in This Lab?

Maven Assembly Plugin has a `jar-with-dependencies` descriptor capable of producing a basic uber-JAR. However, this lesson uses **Shade Plugin for the executable JAR** because it provides `ManifestResourceTransformer`, service resource mergers, relocation/filtering controls, and clean replacement of the main shaded artifact.

Assembly Plugin is used **for its proper role** here: building a ZIP distribution from the final binary and launch scripts. You do not want two plugins generating two different uber-JARs and risking deploying the wrong file.

## 15. Running the ZIP Distribution After Extracting in Another Directory

### 15.1. Linux with `unzip`

From project root:

```bash
DIST_ZIP="$PWD/target/standalone-cli-1.0.0-dist.zip"
DIST_DIR="$(mktemp -d)"

unzip -q "$DIST_ZIP" -d "$DIST_DIR"
sh "$DIST_DIR/bin/run.sh" Maven
```

**Stdout from the application**:

```text
Standalone Demo | HELLO OUTSIDE IDE | Maven
```

You can `cd /tmp` or any arbitrary directory and invoke the script by absolute path as above. Because the script resolves paths relative to its own location, it works regardless of project root.

### 15.2. macOS

`unzip` is typically available in many environments; if missing, use another ZIP tool. `mktemp -d` is supported on Unix-like platforms, though syntax/behavior can vary by OS; test on the real host.

If you cannot run `run.sh` directly because the execute bit was stripped, you can still run:

```bash
sh /path/to/extracted/bin/run.sh Maven
```

Replace `/path/to/extracted` with the actual path. Do not modify the project POM just to work around Unix permissions lost by an extraction tool.

### 15.3. Windows PowerShell

```powershell
$zip = (Resolve-Path -LiteralPath `
    .\target\standalone-cli-1.0.0-dist.zip).Path

$outside = Join-Path $env:TEMP (
    "standalone-dist-" + [guid]::NewGuid().ToString("N"))

Expand-Archive -LiteralPath $zip -DestinationPath $outside

Push-Location $env:TEMP
try {
    & (Join-Path $outside "bin\run.cmd") Maven
    if ($LASTEXITCODE -ne 0) {
        throw "Windows distribution launcher failed"
    }
} finally {
    Pop-Location
}
```

Notice `run.cmd` receives `Maven`. The script deliberately switches `PWD` to `%TEMP%` to prove the launcher does not depend on the directory containing the POM or the current location. If a Java runtime is missing from `PATH`, the launcher fails clearly rather than hunting in a Maven cache.

### 15.4. Verifying the JAR Inside the ZIP Matches the QA'd JAR

Do not check only that the script runs. If a pipeline packages the ZIP **after** QA and inserts the wrong JAR, a different binary could be shipped.

After extracting on Linux:

```bash
sha256sum target/standalone-cli-1.0.0.jar
sha256sum "$DIST_DIR/app/standalone-cli-1.0.0.jar"
```

The two lines will show **different paths**; compare the **64-character hex digest**, not the whole text line containing filenames.

In PowerShell:

```powershell
$a = (Get-FileHash -Algorithm SHA256 `
    .\target\standalone-cli-1.0.0.jar).Hash

$b = (Get-FileHash -Algorithm SHA256 (
    Join-Path $outside "app\standalone-cli-1.0.0.jar")).Hash

if ($a -ne $b) {
    throw "ZIP contains a different JAR"
}
```

**Never put a "sample" checksum in documentation and treat it as a real hash.** The hash of final bytes must be computed on the artifact from that specific CI run.

## 16. Checking Maven Dependencies and Packaging Scopes

Maven dependencies have different scopes:

| Scope | Compile classpath | Runtime classpath | Suitable for |
| --- | --- | --- | --- |
| `compile` | Yes | Yes | Commons Lang called directly by the app |
| `runtime` | Not for direct source compile | Yes | Dynamically loaded JDBC drivers |
| `provided` | Yes | Not in standard Maven runtime scope | APIs supplied by container/JDK |
| `test` | Test compile/runtime | Not for main runtime | JUnit Jupiter |
| `system` | Depends on local file path | Not portable | Avoid for CI/deploy |

The sample POM uses:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
```

Because `scope` is omitted, it defaults to `compile` and Shade Plugin treats it as a valid runtime dependency. JUnit has `test` scope; no JUnit engine needs to be copied into the application JAR.

### 16.1. Viewing the Resolved Dependency Tree

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

Confirm Commons Lang 3.14.0 and JUnit test dependencies resolve from approved repositories. The tree shows **Maven model dependencies**; to confirm the final JAR has the actual classes, still run `JarAudit`.

### 16.2. Why Is `mvn install` Unnecessary for This Lab?

`mvn install` puts the artifact into the build machine's **local Maven repository**. Testing outside the IDE only runs:

```bash
java -jar standalone-cli-1.0.0.jar
```

on the copied JAR, so it does not rely on the local repo. If a JAR only runs after you have `mvn install`ed an internal library, investigate why the distribution lacks runtime dependencies or why the classpath depends on the development environment.

### 16.3. `provided` Is a Common Mistake When Packaging Standalone Apps

If you change Commons Lang to:

```xml
<scope>provided</scope>
```

the app still compiles in Maven, yet runtime packaging assumes it will be provided in the standalone context. When running `java -jar`, `StringUtils` will be missing and throw `NoClassDefFoundError`.

**Do not use `provided` for libraries needed immediately when starting a standalone Java JAR**, unless the runtime environment actually supplies the library per contract.

## 17. Distinguishing Three Common Errors When Running Outside the IDE

### 17.1. `no main manifest attribute`

Symptom:

```text
no main manifest attribute, in standalone-cli-1.0.0.jar
```

Likely causes: the JAR lacks `Main-Class`; Maven JAR Plugin / Shade Manifest transformer did not run or you picked the wrong (original) JAR.

Check:

```bash
java audit/JarAudit.java target/standalone-cli-1.0.0.jar
```

If `main-class=null` or `(missing)`, check `maven-shade-plugin` execution in `package`, transformers, and which archive was actually delivered.

In `JarAudit`'s code, if the JAR has a manifest **without `Main-Class`**, Java's `Manifest.getMainAttributes().getValue(...)` returns `null` and the program prints `main-class=null` (Java string concatenation with `null`). If no manifest exists, it prints `(missing)`.

### 17.2. `Could not find or load main class`

`Main-Class` is present, yet the matching class entry is missing from the archive or cannot be loaded from the runtime classpath. Check:

```text
Main-Class: org.example.standalone.App
JAR entry:  org/example/standalone/App.class
```

**Never** write the manifest entry using ZIP path `org/example/standalone/App.class`. Java needs the dot-separated fully qualified class name.

If the class exists in `target/classes` yet is missing from the JAR, check `maven-jar-plugin` includes/excludes, target artifact, and phase. If source is under the wrong root, Compiler Plugin may not generate the class.

### 17.3. `NoClassDefFoundError: StringUtils`

Example:

```text
java.lang.NoClassDefFoundError:
    org/apache/commons/lang3/StringUtils
```

This typically indicates the runtime classpath/packaging lacks Commons Lang. Check for:

```text
org/apache/commons/lang3/StringUtils.class
```

inside the JAR. If absent because you are running a thin JAR, supply the runtime library via `-cp`/manifest `Class-Path` or build a proper shaded executable JAR. If Shade is configured yet still missing it, check artifact selection, exclusions, scope, and plugin execution.

### 17.4. Missing Resource

The app tries to read:

```text
/messages/banner.properties
```

from the classpath, and if absent throws:

```text
java.lang.IllegalStateException:
    Missing classpath resource: messages/banner.properties
```

In a full stack trace, line numbers/frames will differ; the snippet above illustrates only the exception class and message.

Inspect source:

```text
src/main/resources/messages/banner.properties
```

then output:

```text
target/classes/messages/banner.properties
```

and archive:

```text
messages/banner.properties
```

**Do not change code to `new FileInputStream("src/main/resources/...")` as a workaround**, since source files normally do not exist on standalone target machines.

## 18. A Real Failure Experiment: Unit Tests PASS, JAR Resource FAILS

To understand how test and runtime classpaths differ, perform this on a **copy of the lab**:

### 18.1. Move the Resource to the Test Source Root

On Unix:

```bash
mkdir -p src/test/resources/messages

mv src/main/resources/messages/banner.properties \
    src/test/resources/messages/banner.properties

mvn -B -ntp clean verify
```

On Surefire's test classpath, JUnit can find `messages/banner.properties` under `target/test-classes`, so **all four tests still PASS**. However, the executable JAR is built from `target/classes` and runtime dependencies, and does not pick up test resources.

Run:

```bash
java audit/JarAudit.java target/standalone-cli-1.0.0.jar
```

Relevant output:

```text
resource=false
audit=FAIL
```

`JarAudit` exits with code `3`. Running the app reports a missing classpath resource. This demonstrates that **green unit tests do not guarantee a complete archive**.

### 18.2. Restore

```bash
mv src/test/resources/messages/banner.properties \
    src/main/resources/messages/banner.properties

mvn -B -ntp clean verify
java audit/JarAudit.java target/standalone-cli-1.0.0.jar
```

Output returns to `resource=true`, `audit=PASS`.

**Why use `clean`?** Keeping `target/classes/messages/banner.properties` from an earlier build and running only `package` can leave **the old resource behind**, hiding the bug. `clean` builds outputs strictly from current sources, keeping the test trustworthy.

### 18.3. Windows PowerShell Equivalent

```powershell
New-Item -ItemType Directory -Force `
    .\src\test\resources\messages | Out-Null

Move-Item -LiteralPath `
    .\src\main\resources\messages\banner.properties `
    -Destination .\src\test\resources\messages\

mvn -B -ntp clean verify
```

To restore:

```powershell
Move-Item -LiteralPath `
    .\src\test\resources\messages\banner.properties `
    -Destination .\src\main\resources\messages\

mvn -B -ntp clean verify
```

These commands alter the source tree; only run them in a controlled lab/copy, never carelessly on a production repo.

## 19. Another Failure Experiment: Running a Thin JAR Instead of a Shaded JAR

A POM without Shade Plugin produces a thin JAR that still has:

```text
Main-Class: org.example.standalone.App
org/example/standalone/App.class
messages/banner.properties
```

but **lacks**:

```text
org/apache/commons/lang3/StringUtils.class
```

Because the application calls Commons Lang, running `java -jar thin.jar` throws `NoClassDefFoundError`.

**Do not accidentally run the `original-*` backup JAR kept by Shade for debugging.** Backup names vary by Shade config; inspect the main JAR with `JarAudit` instead of picking by wildcard.

### 19.1. How to Properly Distribute a Thin JAR

This is an **alternative approach**, not the Shade lab's run method:

```text
dist/
├── app.jar
└── lib/
    └── commons-lang3-3.14.0.jar
```

Linux/macOS:

```bash
java -cp "dist/app.jar:dist/lib/*" org.example.standalone.App Maven
```

Windows:

```powershell
java -cp "dist\app.jar;dist\lib\*" org.example.standalone.App Maven
```

You can use Maven Dependency Plugin `copy-dependencies` in runtime scope to populate `lib/`; ensure there are no duplicate versions and all transitive dependencies are copied per the real graph.

This is a **multi-file** standalone distribution, rather than a self-contained single executable JAR. If using `java -jar` instead of `java -cp`, configure manifest `Class-Path` with proper relative runtime layout; never embed absolute paths into `~/.m2`.

### 19.2. Why Not Copy All of `.m2`?

`~/.m2/repository` holds plugin JARs, test libraries, multiple versions, metadata, and unrelated artifacts. Copying all of it into a distribution raises dependency conflict risks and leaks private metadata.

**Deliver only approved resolved runtime dependencies**, or build a shaded executable JAR as in this lab.

## 20. Byte-for-Byte Artifact Verification at Handoff

### 20.1. Computing SHA-256 After `package`

On Linux:

```bash
sha256sum target/standalone-cli-1.0.0.jar
```

On macOS:

```bash
shasum -a 256 target/standalone-cli-1.0.0.jar
```

On Windows:

```powershell
Get-FileHash -Algorithm SHA256 `
    .\target\standalone-cli-1.0.0.jar
```

**There is no fixed digest valid across every machine**: JDK, plugin versions, entries, timestamps, metadata, and environment can affect exact bytes.

### 20.2. Generating a Checksum Record Alongside the File

With GNU coreutils in Bash:

```bash
(
  cd target
  sha256sum standalone-cli-1.0.0.jar \
      > standalone-cli-1.0.0.jar.sha256
)
```

To verify after copying both file and checksum to another directory:

```bash
cd /path/to/downloaded/files
sha256sum -c standalone-cli-1.0.0.jar.sha256
```

Typical output:

```text
standalone-cli-1.0.0.jar: OK
```

`sha256sum -c` exits non-zero if bytes mismatch. Ensure the `.sha256` file truly belongs to **the exact QA'd JAR from the same build run**, not a hash from a dev laptop or an older run.

### 20.3. Checksums Do Not Replace Signatures or Provenance

An attacker who can alter both the JAR and `.sha256` can forge a matching pair. For critical releases, obtain the expected digest from trusted CI evidence/signatures/attestations, source commits, approved build environments, and controlled publish permissions.

Signatures for shaded JARs or ZIPs must be generated **after every step that modifies the artifact**; never sign a JAR, repack it afterward, and assume the signature remains valid.

### 20.4. ZIP Has Its Own Distinct Digest

If publishing both:

```text
standalone-cli-1.0.0.jar
standalone-cli-1.0.0-dist.zip
```

**the two files have different SHA-256 digests**. Keep separate digests for the ZIP and JAR. The ZIP hash covers the whole bundle and metadata; the JAR hash covers the application binary inside.

CI consumers must know **which artifact** to verify per contract: the packaged ZIP, the final JAR, or both.

## 21. Recommended CI Workflow: Two Gates Instead of One `mvn verify` Line

At minimum, use two layers:

1. **Build gate:** Maven compilation + JUnit tests + shade/assembly complete.
2. **Package gate:** inspect the **final artifact** post-build, run outside the IDE/project, verify bytes, and only then upload/deliver.

### 21.1. Provider-Agnostic Bash Workflow Logic

```bash
set -euo pipefail

mvn -B -ntp clean verify

JAR="target/standalone-cli-1.0.0.jar"
test -s "$JAR"

java audit/JarAudit.java "$JAR"

APP_OUTPUT="$(java -jar "$JAR" Maven)"
test "$APP_OUTPUT" = "Standalone Demo | HELLO OUTSIDE IDE | Maven"

sha256sum "$JAR"

echo "package gate: PASS"
```

`package gate: PASS` prints only after all checks succeed. Real CI should also capture test reports and the artifact location/ID.

### 21.2. Handoff Between Two CI Jobs

Pattern:

```text
JOB A (trusted build)
  checkout exact commit
  setup JDK 17 + Maven 3.9
  resolve approved dependencies
  mvn clean verify / optional -Pdist
  JUnit tests
  JarAudit + smoke test
  final JAR/ZIP digest + provenance
  upload artifact

JOB B (consumer, separate workspace)
  download artifact from same run A
  compare SHA-256 against trusted expected value
  inspect archive contents if needed
  java -jar JAR or extract ZIP and run launcher
  deploy/promote exact approved bytes
```

**Never** let job B run `mvn package` again to produce a different JAR and claim it deployed the JAR from job A. Promote **the exact QA'd file**, or prove digest equality when a rebuild is mandatory.

### 21.3. Two-Job GitHub Actions Example

An example matching a repository containing all files from this lesson:

`.github/workflows/standalone-java.yml`

```yaml
name: Standalone Java 17 build

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: JDK 17 with Maven dependency cache
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven

      - name: Build, test, and bundle
        run: mvn -B -ntp -Pdist clean verify

      - name: Verify packaged JAR
        run: |
          set -euo pipefail
          java audit/JarAudit.java target/standalone-cli-1.0.0.jar
          ACTUAL="$(java -jar target/standalone-cli-1.0.0.jar Maven)"
          test "$ACTUAL" = "Standalone Demo | HELLO OUTSIDE IDE | Maven"

      - name: Prepare artifact bundle
        run: |
          mkdir -p handoff
          cp target/standalone-cli-1.0.0.jar handoff/
          cp target/standalone-cli-1.0.0-dist.zip handoff/
          cp target/surefire-reports/TEST-org.example.standalone.AppTest.xml handoff/
          (cd handoff && sha256sum standalone-cli-1.0.0.jar > standalone-cli-1.0.0.jar.sha256)

      - name: Upload tested outputs
        uses: actions/upload-artifact@v4
        with:
          name: standalone-java-${{ github.run_id }}
          path: handoff/
          if-no-files-found: error
          retention-days: 14

  inspect:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - name: JDK 17 runtime for inspection
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Download artifact from same run
        uses: actions/download-artifact@v4
        with:
          name: standalone-java-${{ github.run_id }}
          path: handoff/

      - name: Verify handoff and execute
        run: |
          set -euo pipefail
          cd handoff
          sha256sum -c standalone-cli-1.0.0.jar.sha256
          ACTUAL="$(java -jar standalone-cli-1.0.0.jar Maven)"
          test "$ACTUAL" = "Standalone Demo | HELLO OUTSIDE IDE | Maven"
```

Explanation:

- `cache: maven` caches **dependencies/plugins** only, not artifact outputs.
- `upload-artifact` saves the exact JAR, ZIP, and JUnit XML from the current run.
- `download-artifact` retrieves them from the same workflow run by ID.
- `if-no-files-found: error` fails if the upload path is wrong.
- Job `inspect` **does not check out source or run Maven**; it needs only Java 17 to execute the final JAR.
- `retention-days: 14` is an **illustrative** duration subject to repository/org retention limits and is not permanent release storage.
- In production, pin GitHub Actions by verified commit SHA, protect branches/environments, and store trusted digests/provenance separately when tamper resistance is required.

### 21.4. QA Gap to Avoid in the CI Example

The `Prepare artifact bundle` step only creates a checksum for the JAR, **not yet a separate checksum for the ZIP**. If the ZIP is the primary deployed artifact, also compute the ZIP digest and verify the JAR inside the ZIP matches the QA'd binary. A ZIP artifact bundle could hold the wrong JAR if the packaging descriptor is misconfigured.

An improvement:

```bash
(
  cd handoff
  sha256sum standalone-cli-1.0.0-dist.zip \
      > standalone-cli-1.0.0-dist.zip.sha256
)
```

And on the consumer side:

```bash
sha256sum -c standalone-cli-1.0.0-dist.zip.sha256
```

Also extract the ZIP and execute `bin/run.sh`/`run.cmd` outside the checkout as shown in Sections 15.1–15.3.

## 22. Things That Must Never Be Decided "Accidentally" Outside the IDE

### 22.1. Current Working Directory

The lab's proper app reads its resource via the classpath, so it does not depend on `PWD`. Real projects, however, may read:

```java
Path.of("config/app.properties");
```

which is a **filesystem path relative to the working directory**, not a resource inside the JAR. If external config is needed, design a CLI `--config` option or environment variable, define defaults, and validate errors explicitly.

Never silently rely on the IDE's "Working directory = project root."

### 22.2. Runtime Java Version

The project compiles with `release 17`, so target machines need a **Java runtime compatible with Java 17 classfiles**. On Java 11:

```text
UnsupportedClassVersionError
```

can occur. Check:

```bash
java -version
```

and if you need to inspect the classfile:

```bash
javap -verbose -classpath standalone-cli-1.0.0.jar \
    org.example.standalone.App
```

On JDK 17, the classfile major version is **61**. Because the app also includes Commons Lang classes, verify dependency compatibility as well when targeting older JVMs or using specific APIs.

### 22.3. Console Encoding/Locale/Timezone

The lab uses ASCII for output so checking is simple. For Vietnamese text, ensure UTF-8 across sources/resources/terminal, and verify `file.encoding`, logging encoding, locale, and CI shell output. `project.build.sourceEncoding` governs source/resources where plugins support it, **without forcing every terminal to display Unicode correctly**.

### 22.4. `JAVA_HOME` and `PATH`

Maven may run on JDK A inside an IDE while terminal `java` resolves to JDK B. Check:

```bash
mvn -version
java -version
```

If a deployment machine only installs a JRE/runtime image without Maven, `java -jar` still works, whereas `JarAudit.java` (source-file launcher) requires a JDK to compile on the fly. Do not ship the audit tool as a required runtime dependency for end users.

### 22.5. Where Do JVM Flags Go?

Correct:

```bash
java -Xmx256m -jar standalone-cli-1.0.0.jar Maven
```

In `java -jar file.jar args`, tokens **after the JAR filename** are passed into the app's `String[] args`; putting `-Xmx256m` after the filename:

```bash
java -jar standalone-cli-1.0.0.jar -Xmx256m
```

turns it into a **program argument**, no longer a JVM heap flag. For our sample app accepting one optional argument, it prints recipient `-Xmx256m` instead of setting a heap limit. Scripts must therefore place JVM flags before `-jar`.

### 22.6. Paths with Spaces

Scripts use:

```sh
java -jar "$SCRIPT_DIR/../app/standalone-cli-1.0.0.jar" "$@"
```

instead of:

```sh
java -jar $SCRIPT_DIR/../app/standalone-cli-1.0.0.jar $@
```

Unquoted paths are split into multiple arguments by the shell when the ZIP is extracted under a directory containing spaces.

### 22.7. External Services, Filesystem Permissions, and Credentials

An application needing a database, API server, external config, or certificate store does not become **environment-independent** just by being a fat JAR. The lab intentionally omits external services to focus cleanly on packaging, after which learners can extend smoke tests to cover real deployment dependencies.

## 23. Reproducibility, Release, and Security

### 23.1. Pin Dependencies/Plugins and Build Clean

The POM pins Commons Lang, JUnit, Compiler, Shade, Jar, and Assembly versions; build from a reviewed source commit with controlled Maven/JDK versions. `mvn clean verify` prevents carrying over stale `target/classes` or JARs from a prior run.

`project.build.outputTimestamp` helps produce reproducible ZIP/JAR entry timestamps when plugins/archivers respect it; **it is not sufficient to guarantee byte-identical builds** if code generation, input snapshots, OS paths, ZIP ordering, or toolchains differ.

### 23.2. SHA-256 Is an Integrity Check, Not a Malware Scan

SHA-256 verifies bytes against an expected digest. It does not prove the artifact was built from approved source or is vulnerability-free. Combine:

```text
Git source commit
    -> trusted CI run
    -> JUnit and packaged-app smoke tests
    -> final JAR/ZIP SHA-256
    -> optional signature/provenance/SBOM
    -> approved artifact store
```

### 23.3. Dependency and License Scanning

A fat JAR embeds code from third-party dependencies. Before release, comply with licensing, NOTICE/attribution, and vulnerability policies. Shade can merge or alter archive entries; inspect `META-INF/LICENSE`, `NOTICE`, service descriptors, and POM provenance.

### 23.4. Sign After Shading/Assembly

Signing input JARs before shading can leave signature metadata mismatched with final bytes. If your organization signs artifacts, **sign the final artifact** per workflow; store distinct digests/signatures for ZIP and JAR.

### 23.5. Never Bundle Production Credentials into a JAR/ZIP

Never put:

```text
settings.xml containing server tokens
private signing keys
real production .env files
application-prod.properties with passwords
CI secret dumps
```

into resources or ZIP fileSets. Bundle only **public defaults and code**; external secrets are supplied by the deployment platform.

### 23.6. Avoid Overbroad Uploads

A wildcard like:

```text
target/*.jar
```

can pick up original, shaded, and classifier JARs. In the lab, explicitly select:

```text
target/standalone-cli-1.0.0.jar
```

and if using ZIP:

```text
target/standalone-cli-1.0.0-dist.zip
```

Verify file existence, size, entries, and digest. Never unconditionally upload the whole local Maven repository or `target/`.

## 24. Symptom-Based Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Runs in IDE, fails under `java -jar` | IDE classpath includes dependencies, JAR doesn't | Shade/manifest/runtime libs |
| `no main manifest attribute` | Missing `Main-Class` | `ManifestResourceTransformer`/Jar Plugin config |
| `Could not find or load main class` | Wrong FQCN or missing `App.class` | `jar tf`, `JarAudit`, package/source root |
| `NoClassDefFoundError: StringUtils` | Commons Lang absent from runtime JAR/lib | Check Shade execution/scope/artifact selection |
| `ClassNotFoundException` via reflection | Dynamically loaded dependency missing | Runtime graph/classloader/config |
| `NoSuchMethodError` | Runtime version conflict | Compare Maven tree against actual JAR |
| `UnsupportedClassVersionError` | Runtime Java older than classfile | Java 17+ and JDK toolchain |
| Resource not found | Wrong path or source root | `src/main/resources`, `jar tf` |
| JAR has resource yet app cannot find it | Wrong leading `/` or case | Exact `getResourceAsStream` path |
| JAR runs at root, fails in temp dir | Reading relative source/workspace path | Classpath resource or external config contract |
| `java -jar` misreads JVM flag | `-Xmx` placed after filename | Move JVM option before `-jar` |
| ZIP path with spaces fails | Launcher did not quote path | Quote `$SCRIPT_DIR`, `%~dp0` |
| Windows reports `'java' is not recognized` | Java runtime not in `PATH` | Install/configure Java 17+ |
| ZIP missing `bin/run.sh` | Wrong descriptor include paths | Check `src/assembly`, `jar tf` on ZIP |
| ZIP contains thin/original JAR | Assembly ran out of order or glob too broad | Bind `verify` after Shade `package`, pick exact file |
| `sh run.sh` fails file not found | Wrong relative path in script | Anchor to script directory, not `PWD` |
| Cannot run `./run.sh` | Execute bit lost on unzip | `sh run.sh`, permission config |
| Shell script runs yet returns wrong exit code | Did not forward Java exit code | `exec` on Unix, `exit /b %ERRORLEVEL%` on Windows |
| JAR missing framework services | Shade descriptors not merged | `ServicesResourceTransformer` |
| Shaded JAR fails signed entry digest | Input signature metadata invalidated | Review transformers / sign final artifact |
| Shaded artifact differs from library POM GAV | Dependency-reduced POM / classifier semantics | Review publishing contract |
| Very large JAR | Many runtime deps/natives/resources | Audit dependency tree, scopes, duplicates |
| Build creates no JAR | Command stopped at `test`, never `package` | `mvn clean verify` |
| Tests skipped yet XML report exists | Stale workspace or flags | Fresh clean + enforce tests |
| Hash of JAR in ZIP differs from QA'd JAR | Repackaged/rebuilt/wrong file | Stop release, verify exact bytes |
| `-Pdist` cannot find descriptor | `src/assembly/distribution.xml` missing/wrong path | Create exact descriptor, match case |
| Downstream CI job missing artifact | Not uploaded/downloaded from same run | CI artifact handoff, name/run ID |
| Maven cache has Commons Lang yet JAR lacks it | `.m2` is build input, not auto-packaged | Shade / copy runtime libraries |
| Output changes across Maven/JDK | Different build inputs/toolchain | Pin/check versions, inspect archives |
| App needs external API offline | Runtime service dependency unprepared | Network/config mocks or integration env |
| Scan tool reports false PASS | Checked text/output only without running real artifact | Smoke-test exact file and exit status |

### 24.1. 10-Step Runbook

1. **Select the exact artifact** used by deployment and compute its SHA-256.
2. Check Java runtime (`java -version`) and the actual command.
3. Run `jar tf` to confirm the JAR/ZIP is valid.
4. Read `Main-Class` via `JarFile`/manifest tool.
5. Check the app class entry and resource entry.
6. Compare runtime dependency classes with the Maven graph and SHAs.
7. Run `java -jar` from a **directory outside the project**.
8. For ZIPs, extract and run the launcher from another working directory.
9. Compare final SHA-256 and test/CI run evidence.
10. On error, fix the root cause in POM/source/descriptor, run `mvn clean verify`, and QA the new artifact.

Never "fix" by copying all of `~/.m2`, disabling tests, putting passwords into resources, or choosing a JAR by a "sounds-right" filename.

## 25. Practice Checklist

- [ ] JDK 17+ and Maven 3.9.x (or tested compatible environment) ready.
- [ ] Created exact package/path `org.example.standalone.App`.
- [ ] Main class has exact `public static void main(String[] args)`.
- [ ] `banner.properties` resides in `src/main/resources/messages`.
- [ ] Commons Lang is a compile/runtime dependency, not marked `provided`.
- [ ] JUnit Jupiter is in `test` scope with all four test methods.
- [ ] Compiler Plugin uses Java `release=17`.
- [ ] Jar Plugin and Shade Plugin specify `Main-Class` accurately.
- [ ] Shade Plugin runs in `package` and replaces the main artifact with the shaded JAR.
- [ ] `mvn clean verify` PASSES without skipping tests.
- [ ] Surefire report from **the exact build** shows four tests PASSING.
- [ ] `jar tf` finds `App.class`, resource, and `StringUtils.class`.
- [ ] `JarAudit.java` prints `audit=PASS` and exits `0`.
- [ ] `java -jar target/standalone-cli-1.0.0.jar Maven` prints exact stdout.
- [ ] Copied JAR to a temp directory outside the project; runs on Java 17+.
- [ ] No IDE, Maven, or source directory needed during runtime smoke test.
- [ ] If using ZIP, added descriptor and both launchers at exact paths.
- [ ] `mvn -Pdist clean verify` builds final JAR and `*-dist.zip`.
- [ ] ZIP contains `app/standalone-cli-1.0.0.jar`, `bin/run.sh`, `bin/run.cmd`.
- [ ] ZIP extracted outside checkout runs on target OS.
- [ ] Launcher handles paths with spaces and arguments.
- [ ] Hash of JAR in ZIP matches QA'd JAR.
- [ ] SHA-256 record/CI run ID/source commit saved at handoff.
- [ ] Did not upload original JAR, test-only libs, caches, or secrets.
- [ ] CI artifact download permissions and retention defined.
- [ ] Important releases follow SBOM/license/provenance/signature policies.
- [ ] When upgrading Java/plugins/dependencies, re-ran tests and smoke tests.
- [ ] When build FAILS, never deploy an old JAR left in `target`.

## 26. Self-Check Questions

**1.** Why does `mvn test` PASSING not prove an executable JAR runs?  
**Answer:** Test classpath differs from the runtime JAR; `package` may not even have run.

**2.** Does "running standalone" in this lab mean no Java runtime is needed?  
**Answer:** No. Java 17+ is required, while Maven/IDE are not needed to run the packaged JAR.

**3.** Where is the main class?  
**Answer:** `org.example.standalone.App`.

**4.** Where does the resource go?  
**Answer:** `src/main/resources/messages/banner.properties`.

**5.** Why does JUnit still PASS when the resource is misplaced in `src/test/resources`?  
**Answer:** The test classpath includes test resources; the main JAR does not.

**6.** Which runtime dependency proves Shade was used?  
**Answer:** `org.apache.commons:commons-lang3:3.14.0` and class `StringUtils`.

**7.** Why is manifest `Main-Class` important?  
**Answer:** `java -jar` reads the entry point from the manifest.

**8.** Does the manifest use a `.class` suffix on the class name?  
**Answer:** No; use the fully qualified Java class name.

**9.** In which phase does Shade Plugin build the final uber-JAR?  
**Answer:** `package` per the POM execution.

**10.** What does Assembly Plugin do in this lab?  
**Answer:** Builds the ZIP distribution from the shaded JAR + launcher scripts.

**11.** Why does Assembly bind to `verify` inside profile `dist`?  
**Answer:** Runs after Shade in `package`, picking up the final JAR instead of the thin JAR.

**12.** Without `-Pdist`, is a ZIP created?  
**Answer:** No; the profile is not active by default.

**13.** What command runs the JAR outside the IDE?  
**Answer:** `java -jar standalone-cli-1.0.0.jar Maven`.

**14.** What is the app's stdout with `Maven`?  
**Answer:** `Standalone Demo | HELLO OUTSIDE IDE | Maven`.

**15.** What happens with no arguments?  
**Answer:** Prints `Standalone Demo | HELLO OUTSIDE IDE | world`.

**16.** With two arguments, what is the exit code?  
**Answer:** `2`, with `main` printing usage to stderr.

**17.** What is `jar tf` used for?  
**Answer:** Listing entries in the final archive.

**18.** What does `JarAudit` check?  
**Answer:** `Main-Class`, `App.class`, resource, and Commons Lang class.

**19.** Does `JarAudit` prove the code has no vulnerabilities?  
**Answer:** No.

**20.** Why run from a temp directory outside the project?  
**Answer:** Eliminates accidentally reading source files, working directory files, or IDE outputs.

**21.** Need to copy `.m2` to the target machine running the JAR?  
**Answer:** No, for a shaded JAR that already bundles all runtime dependencies.

**22.** Can a thin JAR run standalone as a distribution?  
**Answer:** Yes, if accompanied by runtime libs and a proper launch classpath.

**23.** How does `java -cp` differ from `java -jar`?  
**Answer:** `-cp` takes an explicit classpath and CLI main class name; `-jar` uses the executable manifest.

**24.** Why not sign the JAR before Shading?  
**Answer:** Shade alters bytes and invalidates signature metadata.

**25.** Why does the ZIP's SHA-256 differ from the JAR's?  
**Answer:** The ZIP contains the full bundle and metadata, not just the JAR.

**26.** If the JAR hash inside the ZIP differs from the QA'd JAR hash, what must you do?  
**Answer:** Halt handoff/deployment and find the cause of the mismatch.

**27.** Does `project.build.outputTimestamp` alone make builds strictly reproducible?  
**Answer:** No; dependencies, toolchains, plugins, and archive contents also matter.

**28.** When should you run `java -version` on the deployment machine?  
**Answer:** Whenever verifying the runtime supports Java 17 classfiles.

**29.** If `commons-lang3` is already in the local Maven repository, why can the JAR still lack it?  
**Answer:** The local repo is a build input cache; it does not automatically bundle dependencies into a thin JAR.

**30.** Why is smoke-testing the packaged artifact more important than just checking `BUILD SUCCESS`?  
**Answer:** It tests the exact file in the exact way runtime will execute it outside the IDE.

## 27. Official Reference Documentation

1. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — `test`, `package`, `verify`, `install`, `deploy`.
2. [Apache Maven POM Reference](https://maven.apache.org/pom.html) — dependency scopes, packaging, and build plugins.
3. [Maven Compiler Plugin — Setting the `--release` option](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html) — Java 17 target.
4. [Maven Surefire Plugin — Overview](https://maven.apache.org/surefire/maven-surefire-plugin/) — JUnit tests, XML reports.
5. [Maven Resources Plugin — Resource Directories](https://maven.apache.org/plugins/maven-resources-plugin/examples/resource-directory.html) — main/test resource roots.
6. [Maven JAR Plugin — Executable JAR](https://maven.apache.org/plugins/maven-jar-plugin/examples/executable-jar.html) — `Main-Class` and thin JARs.
7. [Maven Shade Plugin 3.6.2 — Executable JAR](https://maven.apache.org/plugins/maven-shade-plugin/examples/executable-jar.html) — `ManifestResourceTransformer`.
8. [Maven Shade Plugin — Resource Transformers](https://maven.apache.org/plugins/maven-shade-plugin/examples/resource-transformers.html) — service descriptors, metadata merging.
9. [Maven Shade Plugin — shade:shade](https://maven.apache.org/plugins/maven-shade-plugin/shade-mojo.html) — main artifact replacement, classifiers, minimization.
10. [Maven Assembly Plugin — Usage](https://maven.apache.org/plugins/maven-assembly-plugin/usage.html) — custom descriptors, `assembly:single`.
11. [Maven Assembly Plugin — Descriptor Format](https://maven.apache.org/plugins/maven-assembly-plugin/assembly.html) — `fileSets`, ZIP, file modes.
12. [Maven Assembly Plugin — assembly:single](https://maven.apache.org/plugins/maven-assembly-plugin/single-mojo.html) — lifecycle binding and output naming.
13. [Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — inspect resolved graph.
14. [Java SE 17 — The `java` Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html) — `-jar`, `-cp`, source-file mode, JVM args.
15. [Java SE 17 — JAR File Specification](https://docs.oracle.com/en/java/javase/17/docs/specs/jar/jar.html) — `MANIFEST.MF`, classpath, and archive semantics.
16. [Java SE 17 — `JarFile`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/jar/JarFile.html) — manifest/ZIP entry inspection.
17. [Java SE 17 — `Class`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html) — `getResourceAsStream`.
18. [Java SE 17 — `Properties`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Properties.html) — resource decoding.
19. [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html) — timestamps and build inputs.
20. [GitHub Actions — Workflow artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts) — saving and transferring build outputs between jobs.

**Conclusion:** To deliver an application that **truly runs standalone outside the IDE**, do not stop at `mvn package` or `BUILD SUCCESS`. **Build an executable JAR containing the proper app classes, runtime dependencies, and resources; verify manifest/entries; run that file from a directory without sources or Maven; test the ZIP launcher if distributing to users; and record exact SHA-256 checksums, JUnit evidence, and CI runs.** Only bytes that have been tested and approved should advance to deployment.
