# Packaged Application Missing Classes, Missing Resources, or Wrong Manifest in Maven

> **Build Tool Maven · Troubleshooting**  
> Hands-on with **Maven 3.9.x, Java 17**, Maven Compiler Plugin 3.14.1, Resources Plugin 3.3.1, Surefire Plugin 3.6.1, JAR Plugin 3.5.1, Dependency Plugin 3.11.0, and Shade Plugin 3.6.2. The goal is to diagnose the **exact failing layer** when an application runs in the IDE/`mvn test` yet the delivered JAR fails to run: **missing project classes**, **missing library classes**, **missing classpath resources**, or a **manifest not pointing to the right entry point/classpath**.

## 1. Symptom: `BUILD SUCCESS` Yet the JAR Does Not Run

A Maven project can run:

```bash
mvn -B clean verify
```

and report:

```text
BUILD SUCCESS
```

Yet running:

```bash
java -jar target/my-app-1.0.0.jar
```

hits errors such as:

```text
no main manifest attribute, in target/my-app-1.0.0.jar
```

or:

```text
Error: Could not find or load main class org.example.App
```

or:

```text
Exception in thread "main" java.lang.NoClassDefFoundError:
  org/apache/commons/lang3/StringUtils
```

The application may even start yet fail to find `config.properties`, `messages/app.properties`, templates, XML files, or `META-INF/services/...`.

**Do not try to fix every error by adding random dependencies or copying all of `~/.m2/repository` into the deployment folder.** First answer:

1. **Which file are you running?** Main JAR, thin JAR, shaded JAR, WAR, or an old JAR?
2. **Is the entry point right?** Does manifest `Main-Class` exist and point to a class with `public static void main(String[] args)`?
3. **Are the application's own classes inside the JAR?** Do entry paths match packages?
4. **Where are dependency classes?** Inside an uber-JAR, in `lib/`, or provided by a container?
5. **Are resources at the right classpath path?** Located in `src/main/resources` and copied into the archive?
6. **Is the actual runtime using the right Java/classpath/module-path?**
7. **Are these the exact artifact bytes just built/QA'd?**

These questions pinpoint the cause faster than endlessly repeating `mvn clean install`.

### 1.1. Quick error classification

| Message/symptom | Primary suspect area | First check |
| --- | --- | --- |
| `no main manifest attribute` | Manifest lacks `Main-Class` | Read JAR's `META-INF/MANIFEST.MF` |
| `Could not find or load main class` with `java -jar` | Wrong `Main-Class` or class missing from JAR | Compare `Main-Class` against `jar tf` |
| `NoClassDefFoundError` for external library | Thin JAR lacks runtime dependencies/classpath | `dependency:tree`, `jar tf`, `-cp` |
| `ClassNotFoundException` from reflection or `Class.forName` | Class/module/classloader cannot locate it | Inspect full exception and `ClassLoader` |
| `NoSuchMethodError` / `AbstractMethodError` | Runtime version conflict/binary incompatibility | Print dependency versions and class load origin |
| `getResourceAsStream(...) == null` | Wrong path/case or unpackaged resource | `jar tf` to look for resource entry |
| Properties/template works in tests, fails in JAR | Resource sits in test classpath or filesystem | Compare `target/classes` vs. `target/test-classes` |
| `Invalid or corrupt jarfile` | Wrong/corrupt/truncated file/not a valid JAR | `jar tf`, checksum, re-fetch from source |
| JAR runs yet reflects old code/config | Picking old output, old resource, unclean build | `mvn clean verify`, compare hashes/entries |
| `UnsupportedClassVersionError` | Runtime JDK older than classfile version | `java -version`, `javap -verbose` |

This table is a **diagnostic starting point**, not an absolute conclusion. Inspect the **full stack trace and the exact delivered file** before editing the POM.

## 2. Distinguishing Maven Output, Classpath, and JAR

A project using:

```xml
<packaging>jar</packaging>
```

typically passes through these stages:

```text
src/main/java  --Compiler Plugin--> target/classes/*.class
src/main/resources --Resources Plugin--> target/classes/resources
src/test/java  --> target/test-classes/*.class
src/test/resources --> target/test-classes/resources
                         |
               Maven JAR Plugin
                         |
             target/my-app-1.0.0.jar
```

The default **main JAR** packages `target/classes` plus metadata; it **does not automatically stuff every dependency JAR** into the output file.

### 2.1. Three different deployment forms

| Form | Inside main file | Typical launch method |
| --- | --- | --- |
| Thin JAR | Main classes/resources, manifest | `java -cp "app.jar:lib/*" package.Main` or `java -jar` if manifest `Class-Path` points to valid `lib/` |
| Uber/fat/shaded JAR | Main classes/resources plus bundled dependency classes | `java -jar app.jar` with valid `Main-Class` |
| Container/runtime-managed | Classes/resources; some dependencies supplied by container/module path | Command specified by framework/app server/module runtime |

**A JAR with `Main-Class` is not necessarily a fat JAR.** It may be a valid thin JAR, yet `java -jar` only works if the runtime classpath supplies all libraries.

### 2.2. Why do IDE or JUnit run fine while the JAR fails?

IDEs and Surefire usually build the **project runtime/test classpath** from Maven-resolved dependencies. When launched from an IDE, dependency JARs are added automatically by the IDE. With `java -jar`, the Java launcher primarily reads the **entry point from the manifest**, and resolves dependencies from inside the JAR or valid manifest `Class-Path` entries.

Thus, for the exact same `App.class`:

```text
IDE run: app class + commons-lang3 from local Maven repo  -> PASS
JUnit test: test classpath includes commons-lang3        -> PASS
java -jar thin.jar: only main JAR, no dependencies       -> FAIL
```

This is not a contradiction in Maven. **The two commands construct two different runtime classpaths.**

## 3. Ordered Investigation: File → Manifest → Entry → Dependencies → Resources

Effective diagnostic sequence:

```text
Select the exact final JAR
          |
jar tf: is the archive valid?
          |
Does META-INF/MANIFEST.MF have Main-Class?
          |
Does Main-Class have a .class entry?
          |
Are runtime dependencies sufficient?
          |
Are classpath resources at the right paths?
          |
Rerun using the actual deployment command
          |
Verify stdout, exit code, checksum, and test evidence
```

Do not jump straight to `mvn dependency:tree` when the actual error is a manifest missing `Main-Class`. Nor edit the manifest when an external library class is absent from the runtime classpath.

### 3.1. Identify the real JAR

From the project root:

```bash
mvn -B clean verify
jar tf target/my-app-1.0.0.jar
```

Replace `my-app-1.0.0.jar` with the **exact filename** from logs/POM. If the project uses Maven Shade/Assembly/Spring Boot repackage, multiple JARs may exist:

```text
target/original-my-app-1.0.0.jar
target/my-app-1.0.0.jar
target/my-app-1.0.0-exec.jar
```

These names are illustrative only; do not assume every plugin uses identical naming. **An intermediate JAR must not be picked as the release artifact just because it ends in `.jar`.**

### 3.2. Inspect the JAR with JDK tools

```bash
jar tf target/my-app-1.0.0.jar
```

`jar tf` lists entries in the archive. Check for:

```text
META-INF/MANIFEST.MF
org/example/App.class
messages/app.properties
```

A missing expected entry is a direct signal of **incomplete packaging**. Having the entry does not yet prove the program runs properly; check contents, versions, ClassLoader, and runtime.

## 4. Manifest: `Main-Class` and `Class-Path` Are Two Distinct Attributes

Per the Java JAR File Specification, the manifest file is:

```text
META-INF/MANIFEST.MF
```

and may contain:

```text
Manifest-Version: 1.0
Main-Class: org.example.packdiag.App
```

- **`Main-Class`** identifies the entry point class as a **fully qualified Java class name**; no `.class` suffix, no ZIP-style slashes.
- **`Class-Path`** can list relative URLs of dependent JARs/directories, resolved relative to the manifest-containing JAR per Java specification rules.
- **`Implementation-Version`** is version metadata if configured; it does not replace `Main-Class`.
- **`Automatic-Module-Name`** names a module when using the module path; it does not set an executable entry point instead of `Main-Class`.

### 4.1. Wrong and right examples

Wrong:

```text
Main-Class: org/example/packdiag/App.class
```

Right:

```text
Main-Class: org.example.packdiag.App
```

Wrong:

```text
Main-Class: App
```

when the actual class belongs to package `org.example.packdiag`.

Wrong:

```text
Main-Class: org.example.packdiag.DoesNotExist
```

if that class does not exist in the JAR or runtime classpath.

**Note:** a correct `Main-Class` alone still will not fix missing libraries or missing resources.

### 4.2. Manifest lines can wrap physically

Java manifests allow long lines to wrap onto continuation lines. Do not parse `MANIFEST.MF` assuming “one text line always contains the entire attribute value” when values are long.

To read more robustly, use:

```java
try (java.util.jar.JarFile jar = new java.util.jar.JarFile("app.jar")) {
    java.util.jar.Manifest mf = jar.getManifest();
    String mainClass = mf == null ? null
            : mf.getMainAttributes().getValue("Main-Class");
}
```

This snippet is an **illustrative fragment**; a complete runnable utility is provided in section 8.

### 4.3. `java -jar` vs. `java -cp`

```bash
java -jar app.jar
```

uses manifest `Main-Class`. When using `-jar`, the application `-cp`/`CLASSPATH` option is not used to supply arbitrary dependency classpaths the way it is when invoking a main class directly.

To explicitly supply libraries:

```bash
java -cp "app.jar:lib/*" org.example.packdiag.App
```

on Linux/macOS, or:

```powershell
java -cp "app.jar;lib/*" org.example.packdiag.App
```

on Windows. With `-cp`, you **specify the main class on the command line**; Java does not look at the JAR's `Main-Class` to find the entry point.

`lib/*` in a Java classpath is expanded by the JVM launcher to `.jar`/`.JAR` files inside that directory; this wildcard **does not recurse arbitrarily** and JAR ordering is unspecified. Avoid keeping two versions of the same library in `lib/`.

## 5. Complete Lab: Java 17, Resource, and a Compile Dependency

This lab reproduces **all three failure classes**:

1. Thin JAR with a right `Main-Class` yet **missing the runtime dependency inside the JAR**.
2. Resource misplaced into `src/test/resources` so **tests PASS while the deployed JAR lacks the file**.
3. Missing/wrong manifest `Main-Class` making **`java -jar` fail**, even though `App.class` exists.

Afterward, use Maven Shade Plugin to build an executable uber-JAR when a single self-contained file is genuinely desired.

### 5.1. Source layout

```text
packaging-diagnostics-lab/
├── pom.xml
├── audit/
│   └── ArchiveAudit.java
└── src/
    ├── main/
    │   ├── java/org/example/packdiag/App.java
    │   └── resources/messages/app.properties
    └── test/
        └── java/org/example/packdiag/AppTest.java
```

`audit/ArchiveAudit.java` is a **standalone verification tool**, run with the Java 17 source-file launcher. It is **not packaged inside the application JAR**.

### 5.2. Complete `pom.xml` with optional uber-JAR profile

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>packaging-diagnostics-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Packaging Diagnostics Lab</name>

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
                            <mainClass>org.example.packdiag.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>uber</id>
            <build>
                <plugins>
                    <plugin>
                        <groupId>org.apache.maven.plugins</groupId>
                        <artifactId>maven-shade-plugin</artifactId>
                        <version>3.6.2</version>
                        <executions>
                            <execution>
                                <id>make-executable-uber-jar</id>
                                <phase>package</phase>
                                <goals>
                                    <goal>shade</goal>
                                </goals>
                                <configuration>
                                    <createDependencyReducedPom>false</createDependencyReducedPom>
                                    <transformers>
                                        <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                            <mainClass>org.example.packdiag.App</mainClass>
                                        </transformer>
                                    </transformers>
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

**Role of each piece:**

- Compiler Plugin compiles Java 17 to `target/classes`.
- Resources Plugin copies `src/main/resources/messages/app.properties` to `target/classes/messages/app.properties`.
- Commons Lang 3.14.0 is a **compile/runtime dependency**: the app calls `StringUtils.upperCase`.
- JUnit Jupiter has **test scope** only, used by Surefire on the test classpath; not needed at application runtime.
- JAR Plugin creates a **thin JAR**, having `Main-Class` yet **not bundling Commons Lang**.
- Profile `uber` runs only with `-Puber`; Shade Plugin 3.6.2 bundles runtime dependency classes and the transformer writes `Main-Class` into the final shaded archive.
- `createDependencyReducedPom=false` keeps the lab from generating a dependency-reduced POM beside source; this is an **illustrative choice**. When publishing a shaded library, evaluate dependency-reduced POM/consumer semantics to avoid transitive dependency conflicts.
- `project.build.outputTimestamp` supports reproducible archive timestamps with compatible plugins; it does not fix runtime classpaths or missing resources.

### 5.3. `src/main/resources/messages/app.properties`

```properties
app.name=Package Diagnostics
app.greeting=hello from resource
```

This is a **main resource**, preserved with its **exact relative path** under classpath root:

```text
messages/app.properties
```

Do not place the file at:

```text
src/main/java/messages/app.properties
```

and do not expect the app to read from an absolute filesystem path. Under default config, the right spot is `src/main/resources`.

### 5.4. `src/main/java/org/example/packdiag/App.java`

```java
package org.example.packdiag;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Objects;
import java.util.Properties;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String message() {
        Properties props = new Properties();

        try (InputStream input = App.class.getResourceAsStream(
                "/messages/app.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Missing classpath resource: messages/app.properties");
            }
            props.load(new InputStreamReader(
                    input, StandardCharsets.UTF_8));
        } catch (IOException exception) {
            throw new IllegalStateException(
                    "Cannot read classpath resource", exception);
        }

        String name = Objects.requireNonNull(
                props.getProperty("app.name"), "Missing app.name");
        String greeting = Objects.requireNonNull(
                props.getProperty("app.greeting"), "Missing app.greeting");

        return name + " | "
                + StringUtils.upperCase(greeting, Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

**Why is it written this way?**

1. `App.class.getResourceAsStream("/messages/app.properties")` uses an **absolute resource name from classpath root** due to the leading `/`.
2. Uses `InputStreamReader(..., UTF_8)` to read UTF-8; raw `Properties.load(InputStream)` has a different encoding convention. The demo values are ASCII, yet this reader pattern handles Vietnamese text cleanly in real apps.
3. If the resource file is missing, `getResourceAsStream` returns `null`, and the app throws a **meaningful error** instead of an ambiguous NPE.
4. `StringUtils.upperCase(greeting, Locale.ROOT)` creates an intentional runtime dependency to practice **missing library class** failures.
5. `main` has the exact signature required by the Java launcher.

### 5.5. `src/test/java/org/example/packdiag/AppTest.java`

```java
package org.example.packdiag;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void readsResourceAndDependency() {
        assertEquals("Package Diagnostics | HELLO FROM RESOURCE",
                App.message());
    }

    @Test
    void messageMentionsApplication() {
        assertTrue(App.message().startsWith("Package Diagnostics"));
    }
}
```

The JUnit tests invoke `App.message()` and require **both Commons Lang and the resource**; on the test classpath Maven has resolved compile dependencies and main resources.

### 5.6. Baseline build

At the project root:

```bash
java -version
javac -version
mvn -version
mvn -B clean verify
```

Expected files once the environment resolves dependencies:

```text
target/classes/org/example/packdiag/App.class
target/classes/messages/app.properties
target/test-classes/org/example/packdiag/AppTest.class
target/surefire-reports/TEST-org.example.packdiag.AppTest.xml
target/packaging-diagnostics-lab-1.0.0.jar
```

**Expected** test summary snippet:

```text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
```

This is the outcome from the code example **when executed successfully**, not a verbatim full Maven log.

## 6. Experiment A — Thin JAR with Valid Manifest Yet Missing Commons Lang

**Without** enabling the `uber` profile:

```bash
mvn -B clean verify
java -jar target/packaging-diagnostics-lab-1.0.0.jar
```

Maven build and unit tests are expected to PASS, yet `java -jar` **lacks Commons Lang on the runtime classpath**. The expected error looks like:

```text
Exception in thread "main" java.lang.NoClassDefFoundError:
  org/apache/commons/lang3/StringUtils
```

The first exception line and stack-trace frames depend on the JVM, so this is **not a byte-for-byte guarantee of stderr**.

### 6.1. Why is `Main-Class` not the cause?

The manifest has:

```text
Main-Class: org.example.packdiag.App
```

and the main class has entry:

```text
org/example/packdiag/App.class
```

Java located the entry point. The error occurred **when App invoked a class from an external library**.

**Verification note:** if you accidentally run an older shaded JAR or a runtime using a custom manifest `Class-Path`, results will differ. Always run `mvn clean verify` on the exact POM/profile described.

### 6.2. Inspect entries in the thin JAR

```bash
jar tf target/packaging-diagnostics-lab-1.0.0.jar
```

Look for:

```text
org/example/packdiag/App.class
messages/app.properties
```

And confirm the **absence** of:

```text
org/apache/commons/lang3/StringUtils.class
```

This is **expected** for a thin JAR. Maven JAR Plugin's job is not to unpack every transitive dependency class into the main archive.

### 6.3. Fix using external runtime classpath (no fat JAR needed)

Copy dependencies needed at runtime into a separate directory:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/dependency
```

Per Maven Dependency Plugin, `includeScope=runtime` includes **compile and runtime** dependencies without copying test-scope JUnit into the runtime distribution.

Run the packaged JAR with an explicit classpath on Linux/macOS:

```bash
java -cp "target/packaging-diagnostics-lab-1.0.0.jar:target/dependency/*" org.example.packdiag.App
```

On Windows PowerShell:

```powershell
java -cp "target\packaging-diagnostics-lab-1.0.0.jar;target\dependency\*" org.example.packdiag.App
```

**Exact stdout from the main program:**

```text
Package Diagnostics | HELLO FROM RESOURCE
```

`java -cp` specifies the main class explicitly; it **does not** consult `Main-Class` to choose main. This is a valid distribution model: **thin app JAR + complete `lib/` + launch script**.

### 6.4. Running only from `target/classes`

Before packaging, you can also run:

```bash
java -cp "target/classes:target/dependency/*" org.example.packdiag.App
```

On Windows, change the separator to `;`. This is a **debug classpath** over build outputs, **not proof that the packaged JAR contains every file**. During release verification, test **the exact final JAR** as in section 6.3.

### 6.5. Why not include JUnit in the JAR?

JUnit Jupiter has `test` scope and is not an application runtime dependency. Copying everything from `.m2` bloats the distribution, introduces unrelated versions onto the classpath, and raises version-conflict risks.

What matters is the **resolved runtime dependency set**, not the entire Maven local repository.

## 7. Experiment B — Shade Plugin Builds an Executable Uber-JAR

When the deployment target is a **single directly runnable JAR**:

```bash
mvn -B -Puber clean verify
java -jar target/packaging-diagnostics-lab-1.0.0.jar
```

In the lab POM, Shade Plugin 3.6.2 runs `shade` in the `package` phase. By default it replaces the main project artifact with the shaded result (no attach classifier configured). Hence the main file under this profile contains runtime classes from Commons Lang and the manifest transformer sets `Main-Class` to `App`.

**Exact stdout:**

```text
Package Diagnostics | HELLO FROM RESOURCE
```

### 7.1. Verify Shade actually ran

```bash
jar tf target/packaging-diagnostics-lab-1.0.0.jar
```

Entries worth checking:

```text
org/example/packdiag/App.class
org/apache/commons/lang3/StringUtils.class
messages/app.properties
META-INF/MANIFEST.MF
```

If relocation or excludes are enabled in a real project, class paths may differ; **check the exact Shade configuration of that project**.

### 7.2. Plugin ordering and final artifact

During `package`, JAR Plugin builds the main JAR and then Shade Plugin processes it to produce the shaded artifact. Output filenames can differ if `shadedArtifactAttached`, `shadedClassifierName`, `finalName`, or custom executions are configured.

After shading, an original/unshaded file may remain for debugging. **Do not upload the wrong original JAR just because its name looks similar.**

### 7.3. Shade does not handle everything automatically

Maven Shade Plugin provides transformers such as:

- `ManifestResourceTransformer`: creates/updates manifest entries.
- `ServicesResourceTransformer`: merges `META-INF/services` descriptors when multiple dependencies provide the same service interface.
- `AppendingTransformer`: concatenates text resources requiring content merging.
- Other transformers for specific XML/metadata formats.

If shading multiple libraries that each contain `META-INF/services/foo.Bar`, naive copying can overwrite descriptors and drop provider registrations. **Use `ServicesResourceTransformer` when an app uses ServiceLoader and needs service descriptors merged**.

### 7.4. Fragment example adding a service merger

Inside Shade Plugin's `<configuration>`, for example:

```xml
<transformers>
    <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
        <mainClass>org.example.packdiag.App</mainClass>
    </transformer>
    <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer" />
</transformers>
```

This is a **replacement fragment for the transformers block**, not a full POM to paste redundantly on top. In our lab, Commons Lang does not require ServiceLoader, so it is optional.

### 7.5. Be careful with signed dependency JARs

Shading/transforming alters archive contents. Signature metadata inside dependency JARs (`META-INF/*.SF`, `.RSA`, `.DSA`) can become invalid once entries change. Real projects with signing requirements must follow Shade/signing policies, strip or regenerate invalidated signature metadata **per approved process**, and sign the **final artifact** when needed.

Never treat an uber-JAR as “verified signed” simply because it contains leftover signature files from pre-shade dependencies.

## 8. Java 17 Utility Reading the JAR to Distinguish the First Four Failures

File `audit/ArchiveAudit.java` uses `JarFile` and `Manifest`, runs no application code, and needs no third-party libraries. It inspects the **exact packaged JAR** specified.

```java
import java.nio.file.Path;
import java.util.jar.Attributes;
import java.util.jar.JarFile;
import java.util.jar.Manifest;

public final class ArchiveAudit {
    private ArchiveAudit() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java audit/ArchiveAudit.java PATH_TO_JAR");
        }

        Path jarPath = Path.of(args[0]);

        try (JarFile jar = new JarFile(jarPath.toFile())) {
            Manifest manifest = jar.getManifest();
            String mainClass = manifest == null ? "(missing)"
                    : manifest.getMainAttributes()
                              .getValue(Attributes.Name.MAIN_CLASS);

            boolean appClass = jar.getJarEntry(
                    "org/example/packdiag/App.class") != null;
            boolean resource = jar.getJarEntry(
                    "messages/app.properties") != null;
            boolean commonsClass = jar.getJarEntry(
                    "org/apache/commons/lang3/StringUtils.class") != null;

            System.out.println("main-class=" + mainClass);
            System.out.println("app-class=" + appClass);
            System.out.println("resource=" + resource);
            System.out.println("commons-class=" + commonsClass);
        }
    }
}
```

With **JDK 17**, you can run the single-file source directly:

```bash
java audit/ArchiveAudit.java target/packaging-diagnostics-lab-1.0.0.jar
```

### 8.1. Expected output for the thin JAR

After:

```bash
mvn -B clean verify
java audit/ArchiveAudit.java target/packaging-diagnostics-lab-1.0.0.jar
```

**Exact stdout of the utility:**

```text
main-class=org.example.packdiag.App
app-class=true
resource=true
commons-class=false
```

`commons-class=false` is **not a build error** for a thin JAR. It explains why `lib/` or an uber-JAR is needed at runtime.

### 8.2. Expected output for the shaded JAR

After:

```bash
mvn -B -Puber clean verify
java audit/ArchiveAudit.java target/packaging-diagnostics-lab-1.0.0.jar
```

**Exact stdout of the utility in the lab, once Shade completes:**

```text
main-class=org.example.packdiag.App
app-class=true
resource=true
commons-class=true
```

Because Commons Lang classes were bundled into the archive. If filters/relocation/`minimizeJar` are enabled in another project, adjust expectations and inspect the exact final packaging.

### 8.3. Why is the utility better than guessing from filenames?

A file named `app-all.jar` might still miss dependencies; a file named `app.jar` is not guaranteed to be thin. `JarFile` checks **actual entries**. When a class is missing, you immediately know to inspect compiler/JAR filters, runtime dependencies, or which output file was picked.

It does not verify signatures, checksum integrity, transitive dependency logic, or execute the app; those are separate QA steps.

## 9. Experiment C — Resource Misplaced on the Test Classpath

This is a very common pitfall because **unit tests still PASS** while the released JAR lacks config.

### 9.1. Right and wrong locations

Right for main runtime:

```text
src/main/resources/messages/app.properties
```

Wrong if production app needs it yet it sits at:

```text
src/test/resources/messages/app.properties
```

Maven copies test resources to:

```text
target/test-classes/messages/app.properties
```

and main resources to:

```text
target/classes/messages/app.properties
```

The main JAR by default packages **main output**, not all of `target/test-classes`.

### 9.2. Trigger the error in the lab (Unix)

**Execute only in a copy of the lab project**, after the baseline build:

```bash
mkdir -p src/test/resources/messages
mv src/main/resources/messages/app.properties src/test/resources/messages/app.properties
mvn -B clean verify
```

Both JUnit tests still PASS because Surefire's test classpath includes test resources. Yet the final JAR **does not contain**:

```text
messages/app.properties
```

Verify:

```bash
java audit/ArchiveAudit.java target/packaging-diagnostics-lab-1.0.0.jar
```

The key line will be:

```text
resource=false
```

To observe the runtime resource error clearly, supply Commons Lang externally:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:copy-dependencies -DincludeScope=runtime -DoutputDirectory=target/dependency
java -cp "target/packaging-diagnostics-lab-1.0.0.jar:target/dependency/*" org.example.packdiag.App
```

At runtime the missing resource makes `App.message()` throw:

```text
java.lang.IllegalStateException:
  Missing classpath resource: messages/app.properties
```

Actual stack traces vary in line numbers/frames. This failure occurs **not because Commons Lang is absent**, but because the resource exists only on the test classpath.

### 9.3. Restore and verify

On Unix:

```bash
mv src/test/resources/messages/app.properties src/main/resources/messages/app.properties
mvn -B clean verify
java audit/ArchiveAudit.java target/packaging-diagnostics-lab-1.0.0.jar
```

Expect `resource=true`.

On Windows PowerShell, equivalent steps:

```powershell
New-Item -ItemType Directory -Force -Path .\src\test\resources\messages | Out-Null
Move-Item -LiteralPath .\src\main\resources\messages\app.properties -Destination .\src\test\resources\messages\
mvn -B clean verify
```

Restore:

```powershell
Move-Item -LiteralPath .\src\test\resources\messages\app.properties -Destination .\src\main\resources\messages\
mvn -B clean verify
```

**Do not copy all of `src/test/resources` into the runtime JAR** as a blanket “fix”; tests may contain fixtures, mock secrets, and data that must never ship to production. Move only the **main resource** into `src/main/resources`.

### 9.4. Why always run `clean` in this experiment?

If the resource previously resided in `target/classes` and you move the source to `src/test/resources` without `clean`, the stale copy in `target/classes` **can persist** and slip into the JAR, hiding the bug.

`mvn clean verify` clears stale outputs and rebuilds cleanly, ensuring verification reflects the actual source layout. That is also why **release CI must guard against stale output contamination**.

## 10. Experiment D — Wrong Manifest or Missing Entry Point

### 10.1. Missing `Main-Class`

If `<mainClass>` is omitted from the JAR Plugin or transformer, the main JAR builds yet fails under:

```bash
java -jar target/packaging-diagnostics-lab-1.0.0.jar
```

Typical symptom:

```text
no main manifest attribute, in target/packaging-diagnostics-lab-1.0.0.jar
```

This **does not** prove `App.class` is missing. You can still run that class via:

```bash
java -cp "target/packaging-diagnostics-lab-1.0.0.jar:target/dependency/*" org.example.packdiag.App
```

provided classes, dependencies, and resources are present.

### 10.2. `Main-Class` has the wrong package/class name

Illustrative wrong config:

```xml
<manifest>
    <mainClass>org.example.packdiag.DoesNotExist</mainClass>
</manifest>
```

Maven JAR Plugin accepts that string in the manifest **without verifying the class actually exists**. Unit tests still PASS if they invoke `App` directly.

Inspect:

```bash
java audit/ArchiveAudit.java target/packaging-diagnostics-lab-1.0.0.jar
```

It prints:

```text
main-class=org.example.packdiag.DoesNotExist
```

while `app-class=true`. On `java -jar`, the launcher cannot find the specified main class.

Fix:

```xml
<manifest>
    <mainClass>org.example.packdiag.App</mainClass>
</manifest>
```

then run `mvn clean verify` and re-inspect manifest/JAR.

### 10.3. Package name vs. folder path

When Java source declares:

```java
package org.example.packdiag;
```

the class entry path is:

```text
org/example/packdiag/App.class
```

Never use filesystem `/` notation in `Main-Class`. Source folder locations can vary under custom source roots, yet the **bytecode package name** is what the launcher requires.

### 10.4. `public static void main(String[] args)`

If `Main-Class` points to a class whose `main` method is invalid—e.g. private, non-static, or wrong signature—the launcher still fails to find a valid main method. A correct manifest **does not replace** a valid Java entry point signature.

Standard form:

```java
public static void main(String[] args) {
    System.out.println("ready");
}
```

This is an **illustrative fragment** without package/class wrappers; the complete main is in `App.java` in section 5.4.

### 10.5. When `java -cp` PASSES while `java -jar` FAILS

Remember:

```text
java -cp ... org.example.packdiag.App
```

**bypasses the manifest entry point requirement**, because the main class is passed on the CLI.

```text
java -jar app.jar
```

**requires manifest `Main-Class`** and compatible runtime dependency resolution. Comparing the two commands separates **entry point problems** from **bytecode/dependency problems**.

## 11. Another Error: Project's Own Class Is Missing from the JAR

Suppose the class exists at:

```text
target/classes/org/example/packdiag/App.class
```

yet is **absent** from:

```text
target/packaging-diagnostics-lab-1.0.0.jar
```

Inspect the **`package` phase and JAR Plugin includes/excludes**, not just the Compiler Plugin.

### 11.1. Case where JAR Plugin excludes filter out `App.class`

An intentionally broken fragment:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.5.1</version>
    <configuration>
        <excludes>
            <exclude>org/example/packdiag/App.class</exclude>
        </excludes>
    </configuration>
</plugin>
```

This is an **illustrative broken config**, not a drop-in replacement for the lab POM, because replacing the entire plugin block would also drop `Main-Class`. To reproduce the exact case where **manifest names App yet the archive filters out App**, add `<excludes>` inside the existing `<configuration>`.

When the main class is excluded from the JAR:

- Compile/test can still pass.
- `target/classes/.../App.class` exists.
- `jar tf target/...jar` **lacks** `App.class`.
- `java -jar` fails with `Could not find or load main class`.

Fix includes/excludes, then clean/package and re-inspect the file.

### 11.2. Wrong source root

If Java sources actually live in:

```text
src/custom/java/
```

instead of default:

```text
src/main/java/
```

Compiler Plugin will not recognize it as a source root merely because `.java` files exist there. Follow the standard layout or configure Build Helper Maven Plugin `add-source` in the right phase, along with source encoding and compiler release.

Symptoms:

- No `.class` files in `target/classes`.
- Maven log reports `No sources to compile`.
- JAR lacks classes.

**Do not edit the manifest before verifying classes actually compiled.**

### 11.3. `target/classes` has the class yet the JAR is stale

If you run only:

```bash
mvn -B compile
```

and then open a JAR from an earlier `package` run, `target/classes` has the new class while **the archive remains old**. Run the lifecycle through `package`/`verify` and verify JAR timestamp/digest/entries.

In CI, prefer a clean workspace and `mvn clean verify` before publishing. Never upload `target/*.jar` merely because a matching filename exists.

## 12. Resources: Path, Casing, Filters, and Encoding

Resources Plugin normally copies:

```text
src/main/resources/messages/app.properties
          |
          v
target/classes/messages/app.properties
          |
          v
JAR entry messages/app.properties
```

### 12.1. `Class.getResourceAsStream` vs. `ClassLoader.getResourceAsStream`

With `App` in package `org.example.packdiag`:

```java
App.class.getResourceAsStream("/messages/app.properties");
```

searches from **classpath root**.

```java
App.class.getResourceAsStream("messages/app.properties");
```

searches relative to `App`'s package, i.e., logical path:

```text
org/example/packdiag/messages/app.properties
```

And:

```java
App.class.getClassLoader()
        .getResourceAsStream("messages/app.properties");
```

searches from classpath root **without a leading `/`**.

Thus, the **leading `/` in resource names matters** functionally, not just stylistically.

### 12.2. Case sensitivity

A JAR is a ZIP containing entry names. If the archive has:

```text
Messages/App.properties
```

yet code reads:

```text
messages/app.properties
```

resolution fails. Match exact casing and `/` path separators inside the archive.

Do not assume “works on Windows” guarantees classpath resource casing will work inside a Linux container.

### 12.3. `src/main/resources` vs. `src/test/resources`

- Main resources go to `target/classes`, and then into the main JAR unless excluded.
- Test resources go to `target/test-classes`, used during tests without entering the main JAR.
- Projects with custom resource directories must declare `<build><resources>`.

This explains **JUnit PASS, JAR fails** in section 9.

### 12.4. Includes/excludes can filter out `.properties`

Illustrative fragment:

```xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <includes>
                <include>app.xml</include>
            </includes>
        </resource>
    </resources>
</build>
```

If only root `app.xml` is included, `messages/app.properties` will **not be copied**. To include non-standard resources, configure paths/includes accurately. Note: defining `<resources>` **replaces the main resource roots**, rather than simply “adding extra files”.

Before editing, run:

```bash
mvn -B clean resources:resources
```

Note that prefix `resources:resources` resolves plugin version per config; for deterministic diagnostics, invoke the explicit version:

```bash
mvn -B org.apache.maven.plugins:maven-resources-plugin:3.3.1:resources
```

Then verify:

```text
target/classes/messages/app.properties
```

**Do not treat `resources:resources` as building a JAR**: it only executes the goal copying main resources per plugin configuration.

### 12.5. Resource filtering alters contents

A resource may contain placeholders:

```properties
app.name=${project.name}
```

If Maven Resources Plugin has `<filtering>true</filtering>` for that resource set, placeholders are interpolated with Maven properties.

If filtering is off, the application reads the literal string `${project.name}`. Undefined properties also affect interpolation output. **Do not assume every `${...}` is automatically replaced** when building a JAR.

**Never enable filtering blindly on binary files** like PNG, JPG, certificates, keystores, fonts, or archives. Filtering can corrupt binary bytes unless non-filtered extensions are configured or filtered text resources are separated.

### 12.6. Encoding and `Properties`

`Properties.load(InputStream)` uses the encoding convention defined by the Java Properties API; for UTF-8 sources (especially Vietnamese), the explicit pattern is:

```java
try (InputStream input =
        App.class.getResourceAsStream("/messages/app.properties")) {
    if (input == null) {
        throw new IllegalStateException("Missing config");
    }
    Properties p = new Properties();
    p.load(new InputStreamReader(
            input, java.nio.charset.StandardCharsets.UTF_8));
}
```

This is a **fragment**, not a full method; `App.java` in section 5.4 uses this reader and error handling. Do not guess at encoding fixes when the real error is the resource being absent from the JAR.

### 12.7. Filesystem path is not a classpath path

Common wrong pattern:

```java
new java.io.FileInputStream(
        "src/main/resources/messages/app.properties");
```

This may work from the project root during development, yet after copying the JAR to another machine, the source folder **does not exist**.

Right approach for bundled resources:

```java
App.class.getResourceAsStream("/messages/app.properties");
```

If a file must be editable outside the deployment artifact, design an explicit **external config path** (`-Dconfig.file=...`, env/config map); do not mix bundled resources with external configs. With Spring Boot, follow its documented config locations and profiles.

## 13. Runtime Dependencies: Scope, Mediation, and Classloaders

### 13.1. Maven dependency scopes affect packaging/running

| Scope | On compile classpath? | On runtime classpath? | Key point |
| --- | --- | --- | --- |
| `compile` | Yes | Yes | Required at runtime if app actually invokes it |
| `runtime` | Not needed for main compilation, depending on usage | Yes | E.g., JDBC driver loaded via reflection |
| `provided` | Yes | **No** on standard Maven runtime classpath | Container/JDK must supply |
| `test` | Test compile/test runtime | Not in main runtime | E.g., JUnit |
| `system` | Local file path, non-portable | Avoid | Breaks easily on delivery |

Maven `dependency:copy-dependencies -DincludeScope=runtime` collects runtime + compile dependencies per plugin semantics. Know which deployment artifacts use `provided`, because a standalone JAR **has no container supplying libraries**.

### 13.2. `NoClassDefFoundError` vs. `ClassNotFoundException`

- `ClassNotFoundException` is a checked exception thrown when code looks up a class by name, e.g. `Class.forName("...")`, and the ClassLoader cannot find it.
- `NoClassDefFoundError` is a linkage error when the JVM tries to define a class that was referenced/compiled earlier yet cannot load/define it at runtime; it can also follow a static initialization failure.
- Both can stem from missing dependencies, wrong classpath, version conflict/classloaders, or initialization failures, and **cannot be cured with a single generic action**.

If a stack trace shows:

```text
Caused by: java.lang.ClassNotFoundException: org.example.Driver
```

read the full `Caused by` chain: is the missing class an app class, transitive dependency, JDBC driver, or plugin/container class?

### 13.3. `NoSuchMethodError` is usually a version conflict

Suppose code compiles against `api:2.0` having `newMethod()`, yet runtime loads `api:1.0`. The class exists, yet the method signature mismatches, causing `NoSuchMethodError`.

Diagnose:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

and inspect the actual runtime `lib/`, not just the POM. `dependency:tree` describes Maven's **resolved project graph**, whereas actual JARs on a deployment classpath may have been manually altered by operators.

`javap` inspects class signatures inside a JAR, e.g.:

```bash
javap -classpath target/packaging-diagnostics-lab-1.0.0.jar org.example.packdiag.App
```

This does not alter Maven resolution; it shows which `.class` entries and signatures exist inside the archive.

### 13.4. Classpath wildcards can load duplicate versions

If `lib/` contains:

```text
commons-lang3-3.12.0.jar
commons-lang3-3.14.0.jar
```

`lib/*` provides no guaranteed ordering. You may load an unintended version.

Never keep both “just to be safe”. Keep **one approved resolved runtime version**, copied from the exact build, and verify the distribution.

### 13.5. Verify which JAR loaded a class

When investigating which JAR supplies a class on Java 17:

```bash
java -Xlog:class+load=info -cp "target/packaging-diagnostics-lab-1.0.0.jar:target/dependency/*" org.example.packdiag.App
```

The log is verbose; search for `org.apache.commons.lang3.StringUtils` and its source location. Run in an appropriate environment, **never sharing logs publicly if they expose private paths, repository URLs, or internal details**.

This is an advanced diagnostic, unnecessary for routine projects.

## 14. Manifest `Class-Path`: Running a Thin JAR via `java -jar`

An alternative to explicit `-cp` is letting the manifest list relative dependency JARs.

JAR Plugin fragment:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.5.1</version>
    <configuration>
        <archive>
            <manifest>
                <mainClass>org.example.packdiag.App</mainClass>
                <addClasspath>true</addClasspath>
                <classpathPrefix>lib/</classpathPrefix>
            </manifest>
        </archive>
    </configuration>
</plugin>
```

When Maven Archiver has runtime dependency metadata, the manifest can contain:

```text
Main-Class: org.example.packdiag.App
Class-Path: lib/commons-lang3-3.14.0.jar
```

**Note:** this is a **replacement configuration fragment for the JAR Plugin in the POM**, not an extra duplicate plugin block. The Java JAR Specification defines `Class-Path` entries as relative URLs from the JAR's location; not Maven GAVs.

### 14.1. Layout must stay consistent

If building distribution:

```text
dist/
├── app.jar
└── lib/
    └── commons-lang3-3.14.0.jar
```

then `java -jar dist/app.jar` resolves `lib/commons-lang3-3.14.0.jar` via the manifest as long as names and paths match.

Do not set manifest `lib/` while copying dependencies into `target/dependency` or reorganizing the ZIP distribution without preserving the relative layout.

### 14.2. Never hardcode absolute local Maven repository paths in the manifest

Broken manifest example for delivery:

```text
Class-Path: C:\Users\developer\.m2\repository\...
```

It depends on one developer's machine, is non-portable, and violates the relative JAR `Class-Path` model expected/constrained by the Java specification.

**Never treat `~/.m2` cache paths as a runtime distribution contract.**

### 14.3. Manifest `Class-Path` vs. JVM `-cp`

- Manifest `Class-Path`: declares dependencies relative to the context JAR, consulted when the Java launcher/JAR classpath resolution reads the manifest.
- JVM `-cp`: explicitly passed by the launch script on the command line when invoking a main class directly.
- With `java -jar`, do not expect `-cp` in the same invocation to append classpaths like direct class execution does.
- When using the Java module path (`--module-path`), apply module resolution rules separately rather than mixing `-cp` and `--module-path` blindly.

## 15. WAR/Container Applications and `provided` Dependencies

Not every Java project ships as an executable JAR. With:

```xml
<packaging>war</packaging>
```

Maven WAR Plugin packages web applications in a layout like:

```text
WEB-INF/classes/
WEB-INF/lib/
WEB-INF/web.xml (when required by app/version)
```

`src/main/resources` typically enters `WEB-INF/classes` via compiled outputs, while runtime dependencies are packaged into `WEB-INF/lib` per WAR plugin scope rules.

Declaring a dependency:

```xml
<scope>provided</scope>
```

allows compilation while **excluding it from standard packaged runtime dependencies**. This fits when a real application server/container supplies that API/library.

**Mistake:** marking Commons Lang `provided` when deploying under a standalone Java launcher with no container, and wondering why `NoClassDefFoundError` occurs.

### 15.1. Spring Boot executable archives are a special case

Spring Boot Maven Plugin's `repackage` goal creates executable JARs/WARs with framework-specific layouts/lifecycles (e.g., `BOOT-INF/classes`, `BOOT-INF/lib` in Boot JARs). The manifest sets a Boot launcher as `Main-Class` and the app entry point as `Start-Class` depending on Boot version.

**Do not override a Boot JAR's `Main-Class` to your app class without understanding Boot's launcher/layout.** Consult official Spring Boot Maven Plugin docs for your version, actual `jar tf` output, and plugin executions.

### 15.2. Multi-module Maven

A parent reactor:

```text
parent (packaging=pom)
├── core (jar)
└── application (jar, depends on core)
```

compiles `application` smoothly via the reactor classpath. Yet copying only the `application` thin JAR to another machine will not bundle `core.jar`. Distribute all required runtime modules, or configure shade/assembly/boot packaging properly.

`mvn -pl :application -am verify` builds the upstream `core` module, yet **does not** embed core classes into the application JAR.

## 16. Diagnosing Duplicate Resources, Service Descriptors, and Transitive Libs

A fat JAR can merge many dependency JARs containing:

```text
META-INF/services/javax...
META-INF/services/com.example.Service
META-INF/spring.handlers
META-INF/spring.schemas
META-INF/LICENSE
```

Unpacking everything into one JAR without proper merge rules can lose providers, metadata, or license notices.

An app calling `ServiceLoader.load(MyService.class)` may:

- work in the IDE because each dependency JAR preserves its own descriptor;
- fail after shading if descriptors are overwritten or dropped;
- throw `ServiceConfigurationError` or fail to find implementations.

### 16.1. How to diagnose

1. Inspect the exact final fat JAR via `jar tf`.
2. Verify `META-INF/services/...` entries remain intact.
3. Verify the implementation class is in the archive.
4. Check `ServicesResourceTransformer` or framework-specific transformers.
5. If relocating packages, ensure descriptor filenames/contents are transformed accordingly.
6. Merge license/notice files per policy rather than deleting all of `META-INF`.

### 16.2. Dependency minimization can strip reflection-loaded classes

Shade Plugin supports `minimizeJar` and include/exclude filters. Classes referenced only via reflection (`Class.forName`) or service providers may lack static references and be stripped by minimization.

If the app breaks only after enabling `minimizeJar`, test disabling minimization in a sandbox, check which classes actually load, and configure includes/entry points per docs. **Never use minimization as a “fix” for an archive already missing dependencies.**

### 16.3. Conflicting transitive dependencies

Maven dependency mediation selects one version in the graph; a fat JAR can also suffer duplicate class definitions when merging inputs. Run:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

and inspect the runtime archive. Do not resolve `NoSuchMethodError` by randomly trying versions until the app starts; understand **API binary compatibility** and pick a tested version.

## 17. `clean` Helps Diagnose, Yet Does Not Replace Verification

When deleting Java sources or resources, compiled/copied outputs from earlier runs can linger in `target/classes`. A non-clean `mvn package` can repackage stale files, hiding the missing source.

In lab runs requiring deterministic reproduction:

```bash
mvn -B clean verify
```

clears prior build outputs before compile/resources/package. **Not** because Maven's incremental build is always wrong; this isolates state during diagnosis.

### 17.1. Investigating stale outputs

```text
Does source currently exist?
  |
Does target/classes contain the class/resource?
  |
Does target/JAR contain the class/resource?
  |
Does the CI-uploaded file match the new JAR's digest?
```

Possible states:

| Source | `target/classes` | JAR | Observation |
| --- | --- | --- | --- |
| Yes | Yes | Yes | Check runtime dependencies/manifest next |
| Yes | No | No | Compile/resources/source root issue |
| Yes | Yes | No | JAR Plugin/excludes/wrong artifact |
| No | Yes | Yes | Likely stale output from prior build |
| Yes | Yes | Yes, but old version | Likely deployed artifact from another run |

Do not edit code solely because `target/classes` has the class; compare the exact artifact the job actually runs.

### 17.2. `jar tf` does not prove a JAR has enough dependencies

For a thin JAR, lacking `org/apache/commons/lang3/StringUtils.class` is **by design**, as long as the runtime classpath supplies Commons Lang at the right version. For an uber-JAR, lacking a required class usually points to filters/dependencies/scopes/shade config.

Thus conclusions always depend on the **packaging contract**.

## 18. CI Quality Gate: Test the Exact Artifact Delivered

Sound release CI does not merely run unit tests against `target/classes`; it tests **the exact binary artifact to be deployed**.

### 18.1. Workflow for thin JAR + libs

```text
Checkout exact Git commit
       |
mvn clean verify (JUnit tests)
       |
mvn dependency:copy-dependencies (runtime scope)
       |
Assemble dist/app.jar + dist/lib/*
       |
Verify manifest, class/resource entries
       |
Run app from dist/app.jar + dist/lib/*
       |
Compute SHA-256, save test and build evidence
       |
Upload the exact verified distribution
       |
Downstream job downloads + verifies digest + smoke tests
```

Note: because our baseline lab omits manifest `Class-Path`, use launch script `java -cp ... org.example.packdiag.App`; if switching to `java -jar dist/app.jar`, configure `addClasspath/classpathPrefix` and maintain the layout from section 14.

### 18.2. Workflow for shaded JAR

```text
mvn -B -Puber clean verify
       |
ArchiveAudit verifies App.class/resource/StringUtils.class
       |
java -jar target/packaging-diagnostics-lab-1.0.0.jar
       |
SHA-256 and archive CI test evidence
       |
Upload exact QA'd JAR
       |
Deploy by approved digest
```

**Do not rebuild a fresh JAR in the deploy job assuming it has identical bytes to the QA'd JAR**. If rebuilding is unavoidable, compare digests and verify identical inputs/toolchain.

### 18.3. Checking `jar tf` in CI

Using the lab's Java 17 utility:

```bash
java audit/ArchiveAudit.java target/packaging-diagnostics-lab-1.0.0.jar
```

The tool prints boolean/manifest values yet **does not exit nonzero** when resources are missing. In production CI, add assertions or a shell script checking failure conditions. Never run an informational print command and call it a quality gate.

An even stronger check is **smoke-testing the packaged archive itself**:

```bash
java -jar target/packaging-diagnostics-lab-1.0.0.jar
```

with the `uber` profile, verifying exact stdout and exit code. If a resource, dependency, or manifest entry is missing, the smoke test fails by design.

### 18.4. Bash script asserting entries for a shaded artifact

After `mvn -Puber clean verify`:

```bash
set -euo pipefail
JAR="target/packaging-diagnostics-lab-1.0.0.jar"

jar tf "$JAR" | grep -Fxq "org/example/packdiag/App.class"
jar tf "$JAR" | grep -Fxq "messages/app.properties"
jar tf "$JAR" | grep -Fxq "org/apache/commons/lang3/StringUtils.class"

ACTUAL="$(java -jar "$JAR")"
test "$ACTUAL" = "Package Diagnostics | HELLO FROM RESOURCE"

echo "packaged artifact smoke test: PASS"
```

**Sole stdout from the script if no errors occur and earlier commands only print inside substitutions:**

```text
packaged artifact smoke test: PASS
```

`grep -Fxq` and `test` return nonzero exit codes when entries are missing or stdout mismatches; with `set -e`, the script aborts. This script uses Bash + `grep`; on Windows use the equivalent PowerShell/JDK check.

### 18.5. PowerShell smoke test

```powershell
$jar = ".\target\packaging-diagnostics-lab-1.0.0.jar"
$items = @(jar tf $jar)

if ($LASTEXITCODE -ne 0) {
    throw "Cannot read JAR"
}
foreach ($required in @(
    "org/example/packdiag/App.class",
    "messages/app.properties",
    "org/apache/commons/lang3/StringUtils.class"
)) {
    if ($items -notcontains $required) {
        throw "Missing JAR entry: $required"
    }
}

$output = @(java -jar $jar)
if ($LASTEXITCODE -ne 0) {
    throw "Executable JAR failed"
}
if ($output.Count -ne 1 -or
    $output[0] -ne "Package Diagnostics | HELLO FROM RESOURCE") {
    throw "Unexpected stdout"
}

Write-Output "packaged artifact smoke test: PASS"
```

Applies **only to the shaded profile** in the lab, because the baseline thin JAR intentionally omits Commons Lang. This illustrates the difference between “matching the packaging contract” and “demanding every JAR bundle all libraries”.

### 18.6. Do not forget the main JAR and published POM

When publishing a Maven library, consumers rely on the published POM to resolve dependencies. For a thin library JAR, omitting dependency classes internally is normal; the published POM/GAV must still declare required dependencies. For a shaded library, design POM/classifier/reduced-dependency semantics deliberately.

Do not equate an **executable application distribution** with a **library dependency artifact**.

## 19. Troubleshooting by Symptom

| Symptom | High likelihood | How to check and fix |
| --- | --- | --- |
| `no main manifest attribute` | `Main-Class` not configured | JAR Plugin `<archive><manifest><mainClass>` or framework launcher |
| `Could not find or load main class` | Wrong `Main-Class` or class excluded | `ArchiveAudit`, `jar tf`, and FQCN |
| Class in `target/classes`, missing in JAR | Packaging exclude/wrong archive | JAR Plugin `<includes>/<excludes>`, final file |
| `No sources to compile` | Java in wrong source root | `src/main/java` or proper `add-source` |
| Thin JAR missing `StringUtils` | Runtime classpath lacks Commons Lang | `copy-dependencies` + `-cp`, or Shade |
| `NoClassDefFoundError` only in production | Missing runtime libs/version mismatch | Compare `lib/`, class load origins, and digests |
| `ClassNotFoundException` in reflection | Missing plugin/driver/provider class | Check driver dependency/scope/classloader |
| `NoSuchMethodError` | Runtime version mismatch | Compare Maven tree vs. effective runtime classpath |
| Resource `getResourceAsStream` returns null | Wrong resource path or not copied | `jar tf`, `src/main/resources`, casing |
| Test PASSES yet resource missing in JAR | File sits in `src/test/resources` | Move to main resources, `clean verify` |
| Resource works on filesystem, JAR fails | Used `FileInputStream("src/...")` | Bundled resource API or explicit external config |
| Properties still contain `${project...}` | Filtering off/wrong property | Check resource filtering and actual contents |
| Binary resource corrupted after build | Filtering applied to binary | Separate filtered text from binaries |
| `java -cp` PASSES, `java -jar` FAILS | Different manifest or classpath | Compare entry point and dependencies |
| `Class-Path` manifest points to `lib/`, JAR not found | Filesystem layout mismatch | Copy libs to matching relative path |
| `jar tf` unreadable | Corrupt/wrong format/incomplete download | Check hash, re-fetch artifact from valid source |
| Fat JAR runs yet ServiceLoader fails | Service descriptors lost during shade | `ServicesResourceTransformer` |
| Shade minimization drops class | Reflection/dynamic loading | Check minimize filters/entry points |
| `Invalid signature file digest` after shade | Input JAR signature metadata invalid | Handle signing/transforms and sign final archive |
| `UnsupportedClassVersionError` | Java runtime older than compiler release | `java -version`, `maven.compiler.release` |
| Java 17 source built on Java 8 | CI/toolchain mismatch | Check Maven `java -version`, toolchains |
| Maven `package` PASSES yet app JAR is old | Running wrong artifact or stale target | Clean verify, compare SHA/entries |
| CI deploys original JAR instead of shaded JAR | Wrong file selection/glob | Upload only exact final file after smoke test |
| WAR missing classes under WEB-INF | Wrong WAR packaging/includes/scope | Inspect WAR/plugin/container |
| Spring Boot JAR has `Start-Class` yet won't run | Wrong plugin/repackage/launcher | Check Boot version and actual manifest |
| Module path error in JPMS app | Module descriptor/readability vs. classpath | `--module-path`, `module-info`, `jdeps` |
| Multi-module app missing core | Core is runtime dependency yet undistributed | Deliver all libs or shade |
| CI tests green yet `java -jar` fails | Tests use different classpath than JAR | Smoke-test packaged artifact |
| App reads file by relative OS path | Working directory changes on deploy | Bundled classpath resource or explicit config |
| Two JARs with same GAV differ | Rebuild/artifact overwrite/stale output | Compare digests, release provenance |

### 19.1. 10-step runbook

1. **Halt deploy** if the binary fails or has the wrong digest.
2. Select the exact final artifact from CI/repository; record absolute path and SHA-256.
3. Run `jar tf` to confirm valid archive and entry list.
4. Read manifest `Main-Class` and `Class-Path` via `JarFile`/tool.
5. Match entry-point FQCN against `.class` path in the ZIP.
6. Compare `src/main/resources`, `target/classes`, and packaged resources.
7. Compare Maven dependency graph against runtime `lib/`/fat-JAR classes.
8. Execute the exact deployment launch command in the matching directory/runtime.
9. If artifacts are stale or ambiguous, rebuild from a clean checkout and re-QA.
10. Document the root cause and add binary smoke-tests/assertions to CI.

If steps 3–7 fail, never “fix” it by skipping tests, copying all of `.m2`, tweaking scopes randomly, or embedding absolute paths in the manifest.

## 20. Security Pitfalls Easily Misunderstood

### 20.1. Presence of a class does not mean the class is safe

If the wrong dependency version was selected, a class may exist yet have different behavior or vulnerabilities. Do not just check:

```text
commons-class=true
```

and assume the dependency is trustworthy. Enforce approved repositories, exact versions/digests, vulnerability policies, and runtime QA.

### 20.2. Embedded resources can expose secrets

If `src/main/resources/config.properties` contains real passwords/tokens, packaging embeds them for anyone inspecting the JAR to read. **Never package production secrets into JARs**. Use a secret manager, environment configuration, or protected filesystem mounts; Java classpath resources should hold defaults/public metadata, not passwords.

### 20.3. Signed JARs and Shade

If a JAR is signed via `jarsigner`, altering the archive afterward invalidates the signature. Shading/relocation/repackaging must complete **before signing the final artifact** per policy. Maven GPG `.asc` detached signatures, Java JAR signing, and provenance attestations are distinct mechanisms.

### 20.4. Same-channel checksums do not prove provenance

A `.sha256` file sitting next to a JAR detects byte mismatches against an expected digest; however, if an attacker can replace **both the JAR and the checksum**, both can remain self-consistent. For critical releases, obtain expected digests from trusted CI records/signatures/attestations.

## 21. Self-Check Questions

**1.** Is `Main-Class` a ZIP path or a Java class name?  
**Answer:** A fully qualified class name, e.g. `org.example.packdiag.App`, without `.class`.

**2.** Does `java -jar` automatically add all Maven dependencies to the classpath?  
**Answer:** No; it relies on packaging/runtime layout and appropriate manifest entries.

**3.** A JAR has `Main-Class` yet lacks Commons Lang—what error category is this?  
**Answer:** Missing runtime dependency, not necessarily a broken manifest.

**4.** Why do JUnit tests PASS while `java -jar` on the thin JAR fails?  
**Answer:** The test classpath includes compile/test dependencies; the thin JAR's runtime classpath may not.

**5.** When `java -cp ... App` runs yet `java -jar app.jar` fails, what should you inspect?  
**Answer:** Manifest `Main-Class` and how runtime dependencies are supplied.

**6.** What is `jar tf` used for?  
**Answer:** Listing entries in a packaged JAR.

**7.** Does `target/classes` containing `App.class` prove the JAR contains `App.class`?  
**Answer:** Not yet. Inspect the archive after the `package` phase.

**8.** Where do main resources go by default?  
**Answer:** `src/main/resources`.

**9.** Where do test resources go by default?  
**Answer:** `src/test/resources`; they do not enter the main JAR automatically.

**10.** Why can a test-scope resource mask a JAR packaging bug?  
**Answer:** The test classpath sees it, while the packaged main JAR lacks it.

**11.** Where does `App.class.getResourceAsStream("/messages/app.properties")` search from?  
**Answer:** Classpath root.

**12.** What happens if you drop the leading `/` in `Class.getResourceAsStream`?  
**Answer:** It searches relative to `App`'s package.

**13.** Does `ClassLoader.getResourceAsStream` take a resource name starting with `/`?  
**Answer:** Normally it takes a path from classpath root without a leading slash.

**14.** Is `StringUtils.class` inside the example's default thin JAR?  
**Answer:** No; it lives in a separate compile-dependency JAR.

**15.** Is `StringUtils.class` inside the shaded JAR after `-Puber`?  
**Answer:** Yes in the example once Shade completes without filters/relocation stripping it.

**16.** Which command copies runtime dependencies into `target/dependency`?  
**Answer:** Dependency Plugin `copy-dependencies` with `includeScope=runtime`.

**17.** Should `includeScope=runtime` copy JUnit test dependencies?  
**Answer:** No, per the plugin's scope filter semantics.

**18.** Where does a manifest `Class-Path: lib/foo.jar` look for the file?  
**Answer:** Relative to the containing JAR per the Java specification.

**19.** Does `lib/*` in a JVM classpath search all subfolders recursively?  
**Answer:** No; it expands only JAR files directly inside that directory.

**20.** Are `NoClassDefFoundError` and `ClassNotFoundException` identical?  
**Answer:** No; one is a linkage error, the other is a checked exception from explicit class lookup.

**21.** What does `NoSuchMethodError` usually suggest?  
**Answer:** Runtime binary incompatibility/version mismatch.

**22.** How do `Properties.load(InputStream)` and `load(Reader)` differ on encoding?  
**Answer:** `load(Reader)` uses the Reader's charset; the `InputStream` overload assumes ISO-8859-1.

**23.** Does Shade Plugin automatically fix every ServiceLoader resource?  
**Answer:** No; `ServicesResourceTransformer` is generally required to merge service descriptors.

**24.** Why inspect the final JAR after Shade?  
**Answer:** Original/attached JARs, output names, and filters can differ.

**25.** What does `UnsupportedClassVersionError` usually relate to?  
**Answer:** Classfile version higher than the Java runtime supports.

**26.** Does `java -cp` use manifest `Main-Class` to choose the entry point?  
**Answer:** No when you pass the FQCN directly.

**27.** Does `jar tf` PASSING prove the app runs properly?  
**Answer:** Not yet; dependencies, resources, manifest semantics, and runtime behavior still matter.

**28.** Can a fat JAR break service descriptors?  
**Answer:** Yes, if overlapping providers/descriptors are not merged cleanly.

**29.** Can a Spring Boot executable JAR manifest differ from vanilla JAR Plugin?  
**Answer:** Yes; the Boot launcher and `Start-Class` depend on the Boot plugin/version.

**30.** What is the most important smoke test for an executable JAR?  
**Answer:** Running **the exact packaged final JAR** in a production-like runtime and checking exit code/stdout/evidence.

**31.** Why shouldn't you copy all of `.m2` into `lib/`?  
**Answer:** Because it contains unrelated versions/plugins/tests that can cause classpath conflicts.

**32.** Should real passwords be placed in `src/main/resources`?  
**Answer:** No; resources are packaged and readable from the JAR.

## 22. Checklist Before Delivering a Java Artifact

- [ ] Identified the exact main/thin/shaded/WAR/boot JAR deployment needs.
- [ ] Built from the right checkout using `mvn clean verify` for release QA.
- [ ] Unit tests actually executed; checked Surefire XML and test counts.
- [ ] Main class exists in `target/classes` and then in the final JAR.
- [ ] Manifest has the right FQCN `Main-Class` if using `java -jar`.
- [ ] If using manifest `Class-Path`, all relative libs/paths exist.
- [ ] Runtime dependencies have proper scopes/versions; no test libraries accidentally bundled.
- [ ] Distinguished `provided` dependencies from container-supplied runtime libs.
- [ ] `src/main/resources` contains all required production resources.
- [ ] Resource paths/casing and `ClassLoader` APIs match.
- [ ] All required bundled config files appear in packaged output.
- [ ] No production resource left exclusively in `src/test/resources`.
- [ ] Filtering/encoding did not corrupt properties or binary assets.
- [ ] When shading, runtime classes and service descriptors are properly merged.
- [ ] Did not mistake original JAR for final shaded artifact.
- [ ] Did not enable minimization without verifying reflection/service providers.
- [ ] No stale `.class`/resources lingering from prior builds in `target`.
- [ ] `java -jar` or actual launch script smoke-tested on the final file.
- [ ] CI verifies exit code, stdout, or health endpoint per policy.
- [ ] Computed SHA-256 of the final file and verified after upload/download.
- [ ] If signing the artifact, signed **after** all repackaging/shading steps.
- [ ] No secrets/private keys packaged into resources.
- [ ] Recorded Git SHA, Maven GAV, JDK/toolchain, and artifact digest.
- [ ] Any error requiring deployment halt fails CI instead of only logging a warning.
- [ ] Multi-module delivery includes all required runtime dependencies/sibling modules.
- [ ] Added a regression test for any missing-file packaging root cause encountered.

## 23. Official Documentation

1. [Apache Maven JAR Plugin — Manifest Customization](https://maven.apache.org/plugins/maven-jar-plugin/examples/manifest-customization.html) — `Main-Class`, `Class-Path`, Maven Archiver.
2. [Apache Maven JAR Plugin — Executable JAR](https://maven.apache.org/plugins/maven-jar-plugin/examples/executable-jar.html) — entry point and runtime dependencies.
3. [Apache Maven JAR Plugin — jar:jar](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html) — archive includes/excludes, classes output.
4. [Apache Maven Resources Plugin — Resource Directories](https://maven.apache.org/plugins/maven-resources-plugin/examples/resource-directory.html) — default `src/main/resources`, custom resource roots.
5. [Apache Maven Resources Plugin — Includes and Excludes](https://maven.apache.org/plugins/maven-resources-plugin/examples/include-exclude.html) — path filters.
6. [Apache Maven Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html) — property interpolation.
7. [Apache Maven Dependency Plugin — copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html) — `includeScope=runtime` and outputDirectory.
8. [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — inspect resolved dependency graph.
9. [Apache Maven Shade Plugin 3.6.2 — Executable JAR](https://maven.apache.org/plugins/maven-shade-plugin/examples/executable-jar.html) — ManifestResourceTransformer.
10. [Apache Maven Shade Plugin — Resource Transformers](https://maven.apache.org/plugins/maven-shade-plugin/examples/resource-transformers.html) — ServicesResourceTransformer and metadata.
11. [Apache Maven Shade Plugin — shade:shade](https://maven.apache.org/plugins/maven-shade-plugin/shade-mojo.html) — attached artifact, minimization, filters.
12. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — compile/resources/test/package/verify.
13. [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — transitive dependencies/scopes/mediation.
14. [Java SE 17 — The java Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html) — `-jar`, `-cp`, classpath wildcards.
15. [Java SE 17 — JAR File Specification](https://docs.oracle.com/en/java/javase/17/docs/specs/jar/jar.html) — manifest, main class, `Class-Path`.
16. [Java SE 17 — JarFile](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/jar/JarFile.html) — inspect JAR entries/manifest.
17. [Java SE 17 — Class](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html) — `getResourceAsStream`.
18. [Java SE 17 — ClassLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassLoader.html) — resource lookup and class loading.
19. [Java SE 17 — Properties](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Properties.html) — load with InputStream/Reader.
20. [Apache Maven WAR Plugin — Overview](https://maven.apache.org/plugins/maven-war-plugin/) — WAR packaging for web applications.

**Conclusion:** Do not treat `BUILD SUCCESS` as proof that an application JAR is runnable. **Inspect the actual archive**: is `Main-Class` right, are the app's own classes inside the JAR, do resource paths match, and are dependencies on the classpath or inside the uber-JAR? **A thin JAR omitting libraries is normal when distributing `lib/` properly**; **a shaded JAR must bundle the right runtime classes/resources**. Unit tests and IDEs construct different classpaths from deployment, so releases always require **smoke-testing the final artifact, verifying exact bytes, and blocking deployment on failure**.
