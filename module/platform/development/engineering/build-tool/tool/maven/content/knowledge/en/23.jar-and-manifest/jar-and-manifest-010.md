# Verifying an Artifact in an IDE-Independent Environment

A Java application that runs when you click **Run** in IntelliJ IDEA, Eclipse, or VS Code is not guaranteed to work when only the JAR file is copied to another machine. IDEs can automatically add `target/classes`, `target/test-classes`, libraries from the Maven local repository, generated resources, VM options, environment variables, or project paths to the runtime classpath. Upon deployment, those elements may not exist.

Therefore, **verifying an artifact in an IDE-independent environment** means testing **the exact packaged artifact** using the exact execution tool the recipient will use, without invoking an IDE or rebuilding code during the smoke test. For a CLI JAR application, a convincing check copies the JAR file and distributable runtime dependencies to a clean temporary directory, runs `java -jar`, and verifies exit code, stdout, manifest, resources, and the Java runtime. Never rely on the source tree or Maven dependency cache to “fill in” for missing artifact components.

This lesson focuses on **JAR and manifest**, explaining how to verify the main class, runtime classpath, resources, Java version, integrity, distributing thin JARs/fat JARs, and smoke testing in CI. It provides a complete Java 17/Maven project with a **real Commons Lang dependency**, proving that when a JAR is missing from `lib/`, the standalone JVM fails even when Maven unit tests pass.

## 1. Running in an IDE and Running an Artifact Are Two Different Problems

An IDE-managed Java launch might look like:

```text
java -cp <project-output>;<maven-local-dependencies> vn.example.artifact.App
```

This is a **conceptual Windows description**, not a runnable command. On Unix, the classpath separator is normally `:` instead of `;`. IDEs can load classes from `target/classes` or plugin build outputs without requiring a complete JAR.

When shipping an executable JAR, users typically run:

```bash
java -jar artifact-proof-1.0.0.jar
```

`java -jar` relies strictly on the **entry point in the JAR's manifest** and valid classpath/runtime dependencies in the distribution bundle. It does not understand Maven coordinates to download libraries automatically, nor does it know which folders the IDE used during builds.

| Aspect | Running in IDE | Running Packaged Artifact |
| --- | --- | --- |
| Main classes | May come from `target/classes` | Must reside in the JAR/module or runtime package |
| Third-party JARs | IDE/Maven resolver may add them | Must exist in the runtime distribution or managed launcher |
| Resources | May come from project/source output | Must be on JAR classpath or external config files per contract |
| Entrypoint | IDE knows the selected Java main class | `Main-Class` or launcher command must be accurate |
| Working directory | Usually project root | Could be anywhere |
| Java runtime | JDK from IDE settings | Actual host/container Java/JRE |
| VM arguments/env | Run Configuration may inject them | Must be part of the startup contract |
| Evidence | Ran source under a dev setup | Ran distributed binary with delivered dependencies |

**This does not mean IDEs are “wrong”.** IDEs are valuable for development and debugging. The mistake is using an IDE Run result to **replace** an independent artifact verification.

## 2. Defining the Artifact to Verify

With Maven, a project has GAV `groupId:artifactId:version`; `packaging=jar` produces a JAR in the `package` phase under the default lifecycle. Yet the artifact to distribute could be:

- **Library JAR**: consumed by others as a dependency; typically has no `main`.
- **Thin JAR**: holds project classes/resources, with runtime libraries in external files.
- **Executable thin JAR**: adds `Main-Class` and possibly `Class-Path` pointing to external libraries.
- **Uber/fat JAR**: bundles classes and resources together, usually built by Shade/Assembly Plugin.
- **Framework executable JAR**: e.g., Spring Boot has its own layout/loader, distinct from a plain JAR.
- **WAR**: deployed into a servlet container or framework-specific runner; do not assume `java -jar`.

Therefore, identify **the true unit of delivery**: a single JAR file, a folder containing `lib/`, a ZIP/TAR archive, a container image, or a Maven library artifact resolved by consumers.

In our main example, the artifact is **the entire `dist/` directory**:

```text
dist/
├── artifact-proof-1.0.0.jar
└── lib/
    └── commons-lang3-3.14.0.jar
```

Handing only `artifact-proof-1.0.0.jar` to users without `lib` is **insufficient** because the JAR relies on Commons Lang at runtime.

## 3. Manifest Inside a JAR: Main-Class and Class-Path

A JAR is a ZIP-based archive format. Standard metadata normally lives at:

```text
META-INF/MANIFEST.MF
```

An executable thin JAR manifest contains relevant lines such as:

```text
Manifest-Version: 1.0
Main-Class: vn.example.artifact.App
Class-Path: lib/commons-lang3-3.14.0.jar
```

This is an **illustrative excerpt**, not the fixed complete manifest content. Maven Archiver may add more attributes and wrap long lines per the JAR specification.

- `Main-Class` is the **fully qualified class name** containing `public static void main(String[])` used to launch via `java -jar`.
- `Class-Path` contains relative classpath URLs/paths to external JARs/directories, normally space-separated per manifest format.
- `Manifest-Version` indicates the manifest format version.
- `Implementation-Version`, `Build-Jdk-Spec`, or `Created-By` may appear depending on the build/plugin; do not assume they are always present.

**Special note:** `Class-Path: lib/commons-lang3-3.14.0.jar` resolves **relative to the JAR's own location** (subject to JAR spec conditions). It **never automatically points** to `~/.m2/repository` or the project source folder. When copying the JAR to a new directory, keep `lib` alongside it if the manifest requires it.

### 3.1. java -jar Differs from java -cp

With `-jar`:

```bash
java -jar artifact-proof-1.0.0.jar
```

The JVM reads `Main-Class` from the manifest to find the entry point. **User classpath** settings via `-cp` or the `CLASSPATH` variable no longer operate as they do when calling a main class directly; valid `Class-Path` entries in the manifest still extend the search path.

With an explicit classpath:

```bash
# Linux/macOS
java -cp "artifact-proof-1.0.0.jar:lib/*" vn.example.artifact.App
```

```powershell
# Windows PowerShell
java.exe -cp "artifact-proof-1.0.0.jar;lib/*" vn.example.artifact.App
```

In `-cp` mode, Java requires an **explicit main class name**; `Main-Class` is not used to determine the entry point. The `lib/*` wildcard adds JARs directly in that directory, though Java does not guarantee wildcard expansion order. Therefore, do not treat wildcards as a stable solution for duplicate class/version conflicts.

### 3.2. Why Can a JAR Containing App Still Fail to Run?

A file containing `vn/example/artifact/App.class` yet missing `Main-Class` typically fails with:

```text
no main manifest attribute, in artifact-proof-1.0.0.jar
```

When the manifest has `Main-Class` yet lacks a dependent JAR, `NoClassDefFoundError`/`ClassNotFoundException` occurs. These two errors have **different causes**: the first is a missing entry point, the second a missing runtime classpath item. When diagnosing, check both archive contents and the manifest.

## 4. Three-Tier Pre-Smoke-Test Checklist

**Build-time tier:**

1. Run `mvn -B clean verify` from the CLI with a standard Maven/JDK setup.
2. Check exit code, logs, and test counts in `target/surefire-reports`/`target/failsafe-reports` if applicable.
3. Identify the exact produced artifact; do not pick up a stale JAR from a prior build.
4. Cross-check GAV/version/classifier/plugin versions to be released.

**Archive tier:**

1. Use `jar tf` to confirm the JAR has main classes and resources.
2. Read `META-INF/MANIFEST.MF` to confirm `Main-Class`.
3. Verify `Class-Path` matches the exact files in `lib`.
4. Use `javap -verbose` to check the Java class-file major version.
5. Verify the JAR has a reasonable size and is neither empty nor corrupted.

**Runtime tier:** 

1. Copy the exact distribution bundle to a directory free of source code or stray Maven artifacts.
2. Run with the target Java runtime, not via an IDE or Maven Exec Plugin.
3. Verify **exit code and output**.
4. Run a negative test, such as intentionally removing a runtime JAR **on the temporary copy**.
5. Record checksums/digests and preserve the exact smoke-tested binary prior to deployment.

A `mvn verify` step covers only the goals bound in the project. It **does not automatically perform all the steps above** unless dedicated plugins/tests exist.

## 5. Complete Java 17 Example: Executable Thin JAR + lib/

This exercise uses Maven 3.9.x, Java 17+, Maven JAR Plugin 3.4.2, Maven Dependency Plugin 3.11.0, Apache Commons Lang 3.14.0, and JUnit Jupiter 5.11.0. Once built, the smoke environment needs only Java 17+ and the copied `dist` folder—**no Maven, IDE, or network**.

Source tree:

```text
artifact-proof/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/vn/example/artifact/App.java
    │   └── resources/artifact.properties
    └── test/
        └── java/vn/example/artifact/AppTest.java
```

### 5.1. Complete Maven POM

File `artifact-proof/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>artifact-proof</artifactId>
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
            <version>3.14.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>

            <!-- Stage runtime JARs before jar:jar at package phase. -->
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.11.0</version>
                <executions>
                    <execution>
                        <id>stage-runtime-libraries</id>
                        <phase>prepare-package</phase>
                        <goals>
                            <goal>copy-dependencies</goal>
                        </goals>
                        <configuration>
                            <outputDirectory>${project.build.directory}/dist/lib</outputDirectory>
                            <includeScope>runtime</includeScope>
                            <includeTypes>jar</includeTypes>
                            <excludeTransitive>false</excludeTransitive>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <!-- Manifest points to lib/ relative to the main JAR. -->
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <outputDirectory>${project.build.directory}/dist</outputDirectory>
                    <archive>
                        <manifest>
                            <addClasspath>true</addClasspath>
                            <classpathPrefix>lib/</classpathPrefix>
                            <mainClass>vn.example.artifact.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**Analysis:**

- `packaging=jar` binds JAR Plugin to `package` per the standard lifecycle.
- `maven-resources-plugin` places resources from `src/main/resources` into `target/classes` for packaging by the JAR Plugin.
- Compiler Plugin `release=17` targets Java 17 bytecode/APIs.
- Maven Dependency Plugin `copy-dependencies` is bound to `prepare-package`, prior to JAR creation.
- `includeScope=runtime` in the Dependency Plugin means **include compile + runtime dependencies**, so Commons Lang is copied while `test`-scoped JUnit is excluded from `dist`.
- `outputDirectory=target/dist/lib` creates the external library layout; `excludeTransitive=false` copies runtime transitive dependencies present in the dependency graph.
- Maven JAR Plugin writes the main JAR to `target/dist` and sets `Main-Class` + `Class-Path` for `java -jar`.

**This is a thin JAR**, not a fat JAR. The manifest configuration does not embed Commons Lang classes into the main JAR.

### 5.2. Complete Java Main Code

File `src/main/java/vn/example/artifact/App.java`:

```java
package vn.example.artifact;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String message() {
        Properties properties = new Properties();

        try (InputStream in =
                 App.class.getResourceAsStream("/artifact.properties")) {
            if (in == null) {
                throw new IllegalStateException(
                    "Missing artifact.properties in classpath"
                );
            }
            properties.load(
                new InputStreamReader(in, StandardCharsets.UTF_8)
            );
        } catch (IOException e) {
            throw new IllegalStateException(
                "Unable to read artifact.properties", e
            );
        }

        String mode = properties.getProperty("mode");
        if (mode == null || mode.isBlank()) {
            throw new IllegalStateException("Missing mode property");
        }
        return "artifact="
            + StringUtils.capitalize("ready")
            + ";mode="
            + mode;
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

`StringUtils.capitalize` calls an API from `org.apache.commons:commons-lang3`. Inside the IDE and Surefire's test classpath, Commons Lang is already resolved by Maven. When running only the artifact, the JVM needs the runtime library distributed in `dist/lib`.

`getResourceAsStream("/artifact.properties")` reads the **resource from the classpath**, not `src/main/resources/artifact.properties` from the filesystem. Changing the working directory will not break access to the packaged resource.

### 5.3. Complete Resource

File `src/main/resources/artifact.properties`:

```properties
mode=portable
```

After Maven Resources and JAR Plugin run, the archive path is `artifact.properties` at the classpath root, without the `src/main/resources` prefix. This can be verified via `jar tf`.

### 5.4. JUnit Jupiter Unit Test

File `src/test/java/vn/example/artifact/AppTest.java`:

```java
package vn.example.artifact;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void messageIsStable() {
        assertEquals("artifact=Ready;mode=portable", App.message());
    }
}
```

This test verifies code/resources and the build classpath; **it does not replace a JAR execution smoke test**. Surefire receives dependencies from the project dependency graph, so it can pass even if `dist/lib` packaging is broken.

### 5.5. Build and Expected Output

From `artifact-proof`:

```bash
java -version
mvn --version
mvn -B clean verify
```

JDK 17+ is required to build, plus access to download Maven plugins/JUnit/Commons Lang on the first run. The build processes resources, compiles, runs unit tests, stages runtime libs, packages, and verifies.

Key output:

```text
target/dist/
├── artifact-proof-1.0.0.jar
└── lib/
    └── commons-lang3-3.14.0.jar
```

JUnit is `test`-scoped, so it is not a runtime JAR in `lib`. Maven may create other files/folders in `target`; this tree shows only the primary outputs to distribute.

**Do not run `java -jar` until you are certain you are testing the JAR from the fresh build**, avoiding accidentally testing a stale artifact.


## 6. Inspecting JAR Contents and Manifest

### 6.1. Using jar tf to Verify Classes and Resources

From the project root:

```bash
jar tf target/dist/artifact-proof-1.0.0.jar
```

In stdout, find at least:

```text
META-INF/MANIFEST.MF
vn/example/artifact/App.class
artifact.properties
```

These are three representative entries, **not the complete list**. If `App.class` is missing, investigate compile/package errors or build source paths. If `artifact.properties` is missing, inspect `src/main/resources` and the Maven Resources Plugin.

### 6.2. Reading the Manifest Properly

Unix systems with `unzip` can run:

```bash
unzip -p target/dist/artifact-proof-1.0.0.jar META-INF/MANIFEST.MF
```

If `unzip` is unavailable, run `jar xf` inside a separate inspection folder:

```bash
mkdir -p target/inspect-manifest
cd target/inspect-manifest
jar xf ../dist/artifact-proof-1.0.0.jar META-INF/MANIFEST.MF
cat META-INF/MANIFEST.MF
```

After `cd`, return to the project root with `cd ../..`. On Windows, use `New-Item`, `Push-Location`, `jar xf`, `Get-Content`, and `Pop-Location`.

In the manifest, verify these attributes:

```text
Main-Class: vn.example.artifact.App
Class-Path: lib/commons-lang3-3.14.0.jar
```

**Note:** the manifest specification enforces line wrapping/continuation for long lines, so automated checkers must never assume the entire `Class-Path` stays on one line. Use Java's `java.util.jar.Manifest` when writing real validators.

### 6.3. Verifying lib Files Match the Manifest

Linux/macOS:

```bash
ls -l target/dist/lib/
```

Windows:

```powershell
Get-ChildItem "target\dist\lib"
```

You should see `commons-lang3-3.14.0.jar`. **Having a file with the same `artifactId` yet a different version is not enough**—for instance, `commons-lang3-3.12.0.jar` when the manifest points to `3.14.0`.

With multiple dependencies, cross-check manifest `Class-Path`, the `lib` folder, and `mvn dependency:tree`. Never rely on arbitrary JARs sitting in the Maven local cache; a standalone JVM does not resolve GAVs from that cache.

### 6.4. Java 17 Class-File Compatibility

```bash
javap -verbose -classpath target/dist/artifact-proof-1.0.0.jar vn.example.artifact.App
```

In the output, look for:

```text
major version: 61
```

Major version 61 corresponds to Java 17. If the host runtime is only Java 11, the JVM can fail with `UnsupportedClassVersionError`. Note: the main JAR having Java 17 bytecode does not prove every distributed dependency is also compatible with Java 17; inspect distributed libraries when strict runtime requirements apply.

## 7. IDE-Independent Smoke Test on Linux/macOS

Now use **only the distribution bundle**. From the project root after building:

```bash
scratch="$(mktemp -d)"
cp -R target/dist/. "$scratch/"

cd "$scratch"
java -version
java -jar artifact-proof-1.0.0.jar
```

**Exact stdout of `java -jar`** given Java 17+ and complete files:

```text
artifact=Ready;mode=portable
```

`java -version` prints its own stderr/stdout depending on the JVM; the fixed output above **is solely the `App` program's output**.

Value of this test:

- The scratch directory **contains no source code, test classes, POM, or Maven local repository**.
- The Java launcher must find `Main-Class` in the JAR's manifest.
- Manifest `Class-Path` points to `lib/commons-lang3-3.14.0.jar` in scratch.
- `artifact.properties` is read from the JAR, not relying on the project working directory.
- If a runtime library is missing, `StringUtils` cannot be silently added to the classpath by an IDE.
- The JAR is executed directly by `java` as in production, not via `mvn exec:java` or IDE Run.

**Limitation:** the scratch folder still sits on the same OS/JDK as the build machine. To verify another target runtime, copy the exact bundle into a real target container/JRE/VM and run the same smoke command.

### 7.1. CI Script with Exit Code and Stdout Assertion

```bash
#!/usr/bin/env sh
set -eu

mvn -B clean verify

scratch="$(mktemp -d)"
cp -R target/dist/. "$scratch/"

(
    cd "$scratch"
    output="$(java -jar artifact-proof-1.0.0.jar)"
    test "$output" = "artifact=Ready;mode=portable"
    printf '%s\n' "$output"
)
```

The script fails if the Maven build, copy, JVM launch, or output assertion fails under a standard POSIX shell. It does not need to invoke Maven inside scratch. CI can archive scratch as a diagnostic artifact, or clean up **the temporary folder it just created** via controlled trap/cleanup.

If a real app emits unstable logs, replace full-output comparison with a `--version`, `--health`, JSON field, or stable status-endpoint check.

### 7.2. Working Directory Trap

The following code might work in an IDE yet fail in a release:

```java
// INTENTIONALLY WRONG if file is not distributed beside current directory:
Files.readString(Path.of("src/main/resources/artifact.properties"));
```

Once the JAR/`lib` are copied to scratch, `src/main/resources` does not exist. The right approach for resources packaged inside a JAR is:

```java
App.class.getResourceAsStream("/artifact.properties");
```

If a real app **needs an external config file outside the JAR**, that is a valid contract, yet it must specify `--config /path/to/config` or an environment variable and package/place that external file properly; do not depend on a project-root path implicitly set by the IDE.

## 8. Smoke Test on Windows PowerShell

From the project root:

```powershell
mvn.cmd -B clean verify
if ($LASTEXITCODE -ne 0) {
    throw "Maven build failed: $LASTEXITCODE"
}

$root = (Get-Location).Path
$scratch = Join-Path ([System.IO.Path]::GetTempPath()) (
    "artifact-smoke-" + [guid]::NewGuid().ToString("N")
)
New-Item -ItemType Directory -Path $scratch | Out-Null
Copy-Item -Path (Join-Path $root "target\dist\*") -Destination $scratch -Recurse

Push-Location $scratch
try {
    $output = & java.exe -jar "artifact-proof-1.0.0.jar"
    if ($LASTEXITCODE -ne 0) {
        throw "Artifact process failed: $LASTEXITCODE"
    }
    if ($output -ne "artifact=Ready;mode=portable") {
        throw "Unexpected artifact stdout: $output"
    }
    Write-Output $output
}
finally {
    Pop-Location
}
```

When passing, Java stdout:

```text
artifact=Ready;mode=portable
```

PowerShell 5.1 **does not treat every non-zero native process exit code as a terminating error**, so check `$LASTEXITCODE` immediately after `mvn.cmd` and `java.exe`. `Push-Location` and `finally` restore the current directory back to the project even if the smoke test fails.

Only delete scratch when certain it is the path freshly created by the job. Never run wildcard cleanups across `$env:TEMP` or directories containing other data.

## 9. Negative Test: Missing Dependency in a Copy Must Be Caught

A smoke test should not only pass when packaged properly, it should also fail when **a copy** is intentionally broken:

```bash
# Run from project root, Unix/Linux/macOS
broken="$(mktemp -d)"
cp -R target/dist/. "$broken/"

mv "$broken/lib/commons-lang3-3.14.0.jar" \
   "$broken/lib/commons-lang3-3.14.0.jar.disabled"

(
    cd "$broken"
    java -jar artifact-proof-1.0.0.jar
)
```

**Expected result:** the Java process **fails with a non-zero exit code**, typically reporting `NoClassDefFoundError` referencing `org/apache/commons/lang3/StringUtils`, because the main JAR does not contain Commons Lang classes and `lib/commons-lang3-3.14.0.jar` was renamed.

Do not assert verbatim stack traces: class-loading errors can phrase details differently across runtime versions. If the program unexpectedly still passes after removing the dependency, check whether the JAR was shaded, the launcher has a hidden classpath, or the code skipped the API under test.

**Never perform negative tests on the actual distribution bundle slated for deployment.** Mutate only the scratch copy; always rebuild/re-smoke the clean artifact after modifying the POM.

### 9.1. Omitting Main-Class Is a Different Error from Missing a Library

If the JAR lacks `Main-Class`, a common error on `java -jar` is:

```text
no main manifest attribute, in artifact-proof-1.0.0.jar
```

Meanwhile `App.class` may still reside inside the JAR. Fix it in the Maven JAR Plugin `archive/manifest/mainClass` and rebuild; do not open the ZIP to hand-patch the manifest for deployment, as that is irreproducible from source.


## 10. Thin JAR with lib/ vs. Fat JAR with Shade Plugin

The main exercise uses **thin JAR + dist/lib** to make the dependency path explicit. If the product is a CLI app distributed as a single file, you can use the Maven Shade Plugin to build an **uber JAR**.

Example plugin snippet **replacing the distribution strategy** (not required in the exercise POM):

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>3.6.2</version>
    <executions>
        <execution>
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
                        <mainClass>vn.example.artifact.App</mainClass>
                    </transformer>
                </transformers>
            </configuration>
        </execution>
    </executions>
</plugin>
```

When coordinated properly with the JAR Plugin and build lifecycle, Shade Plugin can produce an artifact with classifier `all`, typically named:

```text
artifact-proof-1.0.0-all.jar
```

**Verify the actual output path in logs/target**, since the example POM in Section 5 changed the JAR Plugin's `outputDirectory` from the default. A shaded JAR can require only one file when no external files are needed at runtime, yet still must be smoke-tested with `java -jar` inside a directory **holding only the shaded JAR**, without `lib`.

Points to verify when shading:

- Accurate `Main-Class` and executable JAR creation.
- Dependency classes and resources merged into the artifact.
- `META-INF/services/*`, Spring metadata, or config resources may need dedicated resource transformers so they are not overwritten.
- Avoid duplicate classes, invalid signature files, or dropping license/NOTICE resources.
- For Spring Boot executable JARs, follow Spring Boot Maven Plugin packaging/loader conventions rather than arbitrarily shading and breaking nested JAR layout.
- Library JARs normally **should not** be shaded because Maven/Gradle consumers manage dependencies themselves.

**Never claim fat JARs are inherently safer or better than thin JARs.** Choose according to the delivery contract and verify the exact deployed binary.

## 11. Artifact Smoke Testing in CI/CD

A quality pipeline should separate responsibilities clearly:

```text
BUILD JOB (has Maven/JDK/repository)
   |
   +-- mvn -B clean verify
   +-- packages artifact
   +-- assembles target/dist/
   +-- records checksums, version, build ID
   |
   v
ARTIFACT STORE (immutable bundle)
   |
   v
SMOKE JOB (no IDE/Maven)
   |
   +-- downloads exact binary from artifact store
   +-- copies/unpacks into fresh workspace
   +-- java -version (matches target runtime)
   +-- java -jar artifact-proof-1.0.0.jar
   +-- checks exit code + output/health
   |
   v
DEPLOY JOB (uses only smoke-tested artifact)
```

**Never rebuild the binary in the smoke or deploy job.** If the build job creates artifact A while the deploy job runs `mvn package` to build B, A passing smoke tests does not prove B works. Record artifact digests so all jobs reference identical bytes.

### 11.1. Docker/Containers as Isolated Environments

If the product deploys as a container, build an image holding only the Java runtime and the generated `dist` bundle. **Illustrative** Dockerfile example, assuming `dist` is inside the Docker build context:

```dockerfile
FROM eclipse-temurin:17-jre
WORKDIR /opt/app
COPY dist/ ./
ENTRYPOINT ["java", "-jar", "artifact-proof-1.0.0.jar"]
```

This illustrates **runtime layout**, not an endorsement of an unpinned tag or suitability for every organization. In production, pin base images by audited digest, check platform/architecture, security patches, user permissions, and SBOMs.

A real Docker smoke test runs the final image and asserts exit code/health. If the base image lacks Maven and source code yet the app still works, that strongly validates independence from the IDE and build workspace.

### 11.2. Delivered Shell Scripts Must Also Be Tested

If users launch via `bin/start.sh` or `start.cmd` instead of `java -jar`, **execute the actual launcher script** in an isolated environment. Bugs in quoting, `chmod +x`, Windows `;` vs. Unix `:`, `JAVA_HOME`, and working directory can go undetected if smoke tests invoke Java directly with a different command.

### 11.3. Checking Secrets/Config/Runtime Contracts

IDE Run Configurations often provide details the artifact itself does not carry:

```text
JAVA_HOME=<runtime-java>
APP_CONFIG=/etc/app/config.yml
APP_MODE=dev
VM options=-Dfile.encoding=UTF-8
Working directory=<project-root>
```

These values are **illustrative** and hold no real secrets. When handing off an artifact, document required environment variables, CLI args, config paths, startup directory, ports, TLS certs, log locations, and permissions.

Avoid embedding real credentials in POMs, JARs, or CI logs just to make smoke tests pass. Use a secret store or ephemeral test credentials and isolated staging data.

## 12. Java Version, OS, and Dependency Compatibility

### 12.1. Checking Bytecode Matches the Java Target

Java 17's class-file major version is **61**. Yet an app may rely on OS/CPU-dependent native libraries, a dependency compiled on a newer Java release, or module options absent from the container.

```bash
java -version
javap -verbose -classpath target/dist/artifact-proof-1.0.0.jar vn.example.artifact.App
```

Read `major version: 61` for the main class, then check the actual runtime Java version. Deploying onto Java 11 can trigger `UnsupportedClassVersionError` even if the app runs fine on a developer's JDK 21.

Configuring `--release 17` compiles against Java 17 APIs, yet **does not automatically ensure** all transitive/runtime dependencies support Java 17, native libraries match the target build, or the container has required CA certificates/timezone data.

### 12.2. Resource and Filesystem Case Sensitivity

On Windows, the filesystem is normally case-insensitive unlike Linux. Code loading `/Artifact.properties` might pass by accident on a development filesystem yet fail inside a JAR/classpath when the actual entry is `artifact.properties`. Always verify **exact casing** and package paths.

If code calls `Files.readString(Path.of("config.yml"))`, that reads an external file relative to the working directory; document and supply that file at runtime. For resources packaged inside the JAR, use `Class.getResourceAsStream` or `ClassLoader.getResourceAsStream`.

### 12.3. Seeing a JAR Does Not Guarantee Binary Compatibility

If multiple JARs contain duplicate FQCNs or incompatible method signatures, an app may pass the main smoke path yet fail in another business flow with `NoSuchMethodError`/`LinkageError`. Use `mvn dependency:tree`, runtime classpath inspection, and integration tests covering critical paths.

JAR manifest `Class-Path` **does not perform dependency conflict resolution**, does not pick the “highest version”, and has no Maven GAV awareness at runtime.

## 13. Checksums and Provenance: Smoke Testing the Exact Deployed Binary

For a thin JAR, the product unit is **the whole bundle**. If a single file inside `lib` is swapped, the app can break even though the main JAR is unchanged.

Linux/macOS with `sha256sum`:

```bash
sha256sum target/dist/artifact-proof-1.0.0.jar
sha256sum target/dist/lib/commons-lang3-3.14.0.jar
```

PowerShell:

```powershell
Get-FileHash "target\dist\artifact-proof-1.0.0.jar" -Algorithm SHA256
Get-FileHash "target\dist\lib\commons-lang3-3.14.0.jar" -Algorithm SHA256
```

There is no fixed sample hash because hashes must be computed on **the build's actual bytes**. After uploading/copying, compare the recipient's hash against the published hash and protect the hash publishing channel.

**Checksums alone do not prove legitimate origin** if an attacker can replace both the file and the checksum file. For pipelines needing supply-chain assurance, add signed provenance/artifact signatures, immutable storage, access controls, and release approvals.

An artifact record should capture: Maven/JDK versions, Git commit/build ID, dependency/plugin versions, target JRE, hashes of the main JAR and runtime JARs, smoke test reports, timestamp, and verification environment.

## 14. Common Failures After Leaving the IDE

| Symptom | Typical Cause | How to Check and Fix |
| --- | --- | --- |
| Runs in IDE; `java -jar` reports `no main manifest attribute` | Missing `Main-Class` | Configure JAR Plugin `archive/manifest/mainClass`; rebuild |
| `NoClassDefFoundError: org/apache/commons/lang3/StringUtils` | Missing runtime dependency in `lib/` or wrong `Class-Path` | Copy exact JAR; check manifest and runtime scope |
| `ClassNotFoundException` | Class loader could not find the class | Inspect JAR entries, manifest, `Class-Path`, launcher |
| `Could not find or load main class` | Wrong main class FQCN/`-cp` | Inspect `jar tf` and package/class name |
| Missing resource when changing directories | Code reads `src/main/resources` from project root | Read classpath resources or distribute external config |
| `UnsupportedClassVersionError` | Deployment JVM older than target bytecode | Check Java runtime/JDK and `javap` |
| `java -cp` works yet `java -jar` fails | Wrong manifest entrypoint/`Class-Path` | Inspect `Main-Class`/`Class-Path` |
| Unit tests pass yet distribution fails | Surefire classpath masks missing packaging | Smoke test the `dist` bundle in a clean directory |
| JAR altered after upload | Pipeline deployed a different binary or file corrupted | Verify SHA-256, artifact ID, immutable storage |
| Runs on Windows, fails on Linux | Case/path/permission/native library | Smoke test on target OS/container |
| Shaded JAR throws `ServiceConfigurationError` | Service descriptors not merged properly | Use Shade resource transformer and integration tests |
| `java -jar` still fails when passing `-cp lib/*` | `-jar` ignores user classpath options | Fix manifest `Class-Path` or use `java -cp ... Main` |
| Spring Boot JAR has wrong layout | Used JAR/Shade Plugin instead of Boot repackager | Use Boot plugin and smoke test executable JAR |
| Container starts yet health check fails | Missing config/env/ports/secrets/permissions | Check startup contract and container logs |
| Log shows `BUILD SUCCESS` yet no tests ran | Goals/tests skipped or unbound | Check Surefire/Failsafe reports and test counts |

**Concise troubleshooting flow:** read the first meaningful error → identify entrypoint/class/resource/runtime → inspect archive/manifest/lib → re-run in scratch → fix build configuration/source → rebuild and re-smoke. Never wipe `~/.m2/repository` reflexively when a standalone JVM misses a class; the local Maven cache is not a runtime distribution.

## 15. When Should Smoke Tests Be Bound into mvn verify?

Two valid strategies exist:

**A. CI smoke test after Maven verify:** `mvn clean verify` builds/tests/packages, then a job script or container runs the exact generated bundle. This is the approach used here because it cleanly separates build classpaths from runtime.

**B. Maven Failsafe integration test:** an `*IT` test can copy `target/dist` to scratch and use `ProcessBuilder` to invoke `java -jar`; Failsafe's `integration-test` goal binds to `integration-test`, and `verify` evaluates results. When choosing this approach, verify:

- The test does not accidentally pass Maven's test classpath into the child JVM.
- Timeouts exist and stdout/stderr are drained properly to prevent deadlocks.
- A non-zero process exit code fails the test.
- Resources/fixtures are cleaned up even when tests fail.
- `failsafe:verify` runs to evaluate results after `post-integration-test`.
- Integration tests run **after `package`**, without recursively calling `mvn package` inside the test.

**Sketch** of `ProcessBuilder` (not a standalone Java file):

```java
Process process = new ProcessBuilder(
        "/path/to/java17/bin/java",
        "-jar",
        "artifact-proof-1.0.0.jar")
    .directory(new java.io.File("/path/to/isolated-dist"))
    .redirectErrorStream(true)
    .start();

boolean finished = process.waitFor(
    30, java.util.concurrent.TimeUnit.SECONDS);
if (!finished) {
    process.destroyForcibly();
    throw new AssertionError("Smoke timed out");
}
int exitCode = process.exitValue();
// Read process output properly, then assert exitCode == 0 and stdout.
```

If output can be long, consume the stream while the process runs or redirect to a file to avoid pipe buffer deadlocks. The demo project in Sections 5–9 is the **complete runnable example**; this `ProcessBuilder` snippet merely illustrates deeper integration mechanics.

You do not need to cram every smoke test into the Maven lifecycle; a CI job testing the real binary after the build is a clean pattern when the pipeline governs release promotion.

## 16. Self-Practice Questions and Answers

**Q1.** Why isn't a successful Run in IntelliJ sufficient to prove `artifact-proof-1.0.0.jar` works in production?

**Answer:** The IDE may provide a different classpath, resources, working directory, Java runtime, and VM arguments than the distributed bundle. You must run the exact artifact with its runtime dependencies in an isolated environment.

**Q2.** Manifest has `Main-Class` yet lacks `Class-Path`, while `App` needs Commons Lang. Will `java -jar` necessarily work?

**Answer:** No. Unless the main JAR embeds Commons Lang or another valid runtime launcher/classpath supplies it, the JVM will lack `StringUtils`. Add manifest `Class-Path` and distribute `lib`, or use fat JAR packaging.

**Q3.** Why does `includeScope=runtime` still copy `commons-lang3`, which has no `<scope>` declared in the POM?

**Answer:** A dependency's default scope is `compile`; Maven Dependency Plugin's `runtime` scope threshold includes both `compile` and `runtime` dependencies, while excluding `test`-only ones.

**Q4.** Relative to which directory does `Class-Path: lib/commons-lang3-3.14.0.jar` resolve?

**Answer:** Relative to the location of the JAR containing the manifest, not the Maven local repository or project root. If the JAR is at `/tmp/smoke/app.jar`, the runtime dependency must reside at `/tmp/smoke/lib/...` in a valid layout.

**Q5.** Does running `java -cp "app.jar:lib/*" pkg.Main` use manifest `Main-Class`?

**Answer:** Not to choose the entrypoint; `pkg.Main` is explicitly specified by the caller. Using `java -jar` relies on the manifest to select the main class.

**Q6.** Unit test `AppTest` passes and `mvn verify` is green, yet copying only the JAR to scratch throws `NoClassDefFoundError`. Where could the bug be?

**Answer:** The distribution lacks runtime dependencies or manifest `Class-Path` mismatches the layout. Surefire's test classpath masked the packaging defect.

**Q7.** What error can occur when verifying a Java 17 JAR on a Java 11 container?

**Answer:** `UnsupportedClassVersionError`, because class-file major version 61 is unsupported by Java 11. You need a Java 17+ runtime or to adjust the build target per policy and retest.

**Q8.** Why use a scratch directory instead of wiping the entire Maven local cache to prove IDE independence?

**Answer:** Scratch tests the exact files being delivered without destroying the cache used by other builds. The Java launcher does not resolve Maven GAVs anyway, so deleting the cache is unnecessary.

**Q9.** When releasing a thin JAR + `lib/`, which files need hashes recorded?

**Answer:** At minimum the main JAR and runtime JARs, or a digested archive bundle; smoke testing and deployment must use the exact same binaries/digests.

**Q10.** Must a Maven library JAR without a main class be runnable with `java -jar`?

**Answer:** No. For a library, appropriate verification is resolution from a consumer project, compiling/linking the API, integration tests, and metadata/dependency integrity. The `java -jar` criterion applies to executable application artifacts.

## Official Documentation

- [Apache Maven JAR Plugin — Executable JAR](https://maven.apache.org/plugins/maven-jar-plugin/examples/executable-jar.html)
- [Apache Maven JAR Plugin — jar:jar Goal](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html)
- [Apache Maven Archiver — Set Up The Classpath](https://maven.apache.org/shared/maven-archiver/examples/classpath.html)
- [Apache Maven Dependency Plugin — Copying Project Dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/examples/copying-project-dependencies.html)
- [Apache Maven Dependency Plugin — copy-dependencies Goal](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html)
- [Apache Maven Shade Plugin — Executable JAR](https://maven.apache.org/plugins/maven-shade-plugin/examples/executable-jar.html)
- [Apache Maven — Introduction to Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Oracle Java SE 17 — The java Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
- [Oracle Java SE 17 — ClassLoader API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ClassLoader.html)
- [Oracle — JAR File Specification](https://docs.oracle.com/en/java/javase/17/docs/specs/jar/jar.html)