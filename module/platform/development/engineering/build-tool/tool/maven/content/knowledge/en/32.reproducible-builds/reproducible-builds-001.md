# Distinguishing Repeated Successful Builds from Byte-Identical Artifacts in Maven

## 1. Fundamental Question: Does Two `BUILD SUCCESS` Runs Mean Reproducible?

You check out the same Java project and run it twice:

~~~bash
mvn clean verify
mvn clean verify
~~~

Both runs end with:

~~~text
BUILD SUCCESS
~~~

You can conclude that **the Maven goals executed successfully in both invocations**, but **you cannot yet conclude that the two generated JAR files are byte-for-byte identical**.

To see the difference, picture this:

~~~text
Run A:
  Maven status = BUILD SUCCESS
  Artifact     = target/repro-byte-demo-1.0.0.jar
  SHA-256      = H_A

Run B:
  Maven status = BUILD SUCCESS
  Artifact     = target/repro-byte-demo-1.0.0.jar
  SHA-256      = H_B
~~~

If `H_A != H_B`, the two JARs definitely **differ in bytes**, even though both compile cleanly, JUnit tests pass, and the program prints the same result. A single timestamp embedded in a ZIP entry or JAR manifest is enough to cause a mismatch.

Conversely, `H_A = H_B` is strong evidence that **the two measured files** have the same bytes (which can be verified directly with a binary comparator). However, if both builds share the same machine, working directory, JDK, cache, and environment, you **have not proven** that a third party can reproduce the exact same bytes in a different environment.

Therefore, three levels must be distinguished:

1. **Repeated successful builds** (*repeatable success*): Maven invocations run successfully, return exit code `0`, and pass configured checks.
2. **Byte-identical artifacts in a test** (*byte-identical artifacts*): you actually keep both outputs and verify them using SHA-256 or byte comparison.
3. **Independently reproducible build** (*independently reproducible build*): another party using the same source code, build instructions, and defined build environment can produce the same byte-identical artifacts.

The official Apache Maven definition emphasizes reproducing **bit-by-bit identical copies of all specified artifacts** from the same source, environment, and instructions. Stronger evidence than a pair of BUILD SUCCESS logs is required.

### Learning Objectives

After this lesson, you will:

- Distinguish build success, deterministic build, byte identity, and independent reproducibility.
- Understand why JAR/ZIP files can differ in bytes even when source and program output appear unchanged.
- Know how to control timestamps using `project.build.outputTimestamp` and `SOURCE_DATE_EPOCH`.
- Pin Maven plugins/JDK/dependencies to reduce unstable inputs.
- Create a complete, buildable/runnable Maven 3.9.x/Java 17/JUnit 5 project.
- Run two clean builds and inspect the JAR using `sha256sum`, `cmp`, PowerShell `Get-FileHash`, or CMD `fc /b`.
- Know the difference between two runs in the same workspace and two runs on independent checkouts/runners.
- Know how to use Maven Artifact Plugin `artifact:check-buildplan` and `artifact:compare` for diagnostics.
- Design a CI quality gate that fails when Maven does not pass or artifact hashes differ.
- Identify risks from timestamps, manifest, file ordering, resource filtering, generated code, line endings, absolute paths, JDK, and mutable dependencies.

This lesson uses Maven **3.9.x**, JDK **17+**, Maven Compiler Plugin **3.14.1**, Resources Plugin **3.3.1**, Surefire **3.5.4**, JAR Plugin **3.4.2**, Clean Plugin **3.3.2**, and JUnit Jupiter **5.11.4**. These are pinned versions for the example, not a claim that they are the latest releases.

---

## 2. What Does Build Success Verify?

In the Maven default lifecycle, `verify` includes preceding phases such as `compile`, `test`, and `package`:

~~~text
validate
   |
   v
compile
   |
   v
test
   |
   v
package
   |
   v
verify
   |
   v
install
   |
   v
deploy
~~~

With a POM containing compiler, Surefire, and JAR Plugin:

~~~bash
mvn clean verify
~~~

it will typically compile Java sources, execute tests, build the JAR, and run checks bound to `verify`.

However, by default Maven **does not automatically compute and compare the SHA-256 of the JAR across two invocations**. Passing tests also does not inspect time metadata inside the archive.

### 2.1. Success Is a Process Status

From a CI perspective, a Maven command returning code `0` is usually treated as a success. That depends on:

- Which Maven phases/goals were actually invoked.
- Whether tests were skipped via `-DskipTests` or other configurations.
- Whether a plugin ignores failures.
- Whether the reactor uses `-fn`, which can make the status `0` even if a module fails.
- Whether the CI shell preserves the Maven exit code or masks it with `echo`/`tee`.

If you want to prove the following exercise, each run must have **Maven actually succeed** and produce a new JAR from that invocation. If one run fails, do not compare against an old JAR and do not report reproducibility as passing.

### 2.2. Common Misconceptions

| Observation | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Two Maven BUILD SUCCESS runs | Builds passed in both invocations | Artifacts are byte-identical |
| Same JAR filename | Artifacts share the same path name | Contents are identical |
| Same file size | File sizes are equal | Every byte is equal |
| JARs list the same class names | Logical structure is similar | Metadata/manifest/compressed bytes are identical |
| Program prints the same stdout | One observed behavior is the same | JAR files are byte-identical |
| Two identical SHA-256 hashes | The two sampled files have matching hashes; very strong evidence | A third party has independently rebuilt them |
| Two JARs have `cmp` exit 0 | The two samples are byte-for-byte identical | They are secure or functionally correct |

**Conclusion for this section:** Maven status and artifact state are **two different verification axes**.

---

## 3. Deterministic Output and Reproducibility

A **deterministic** build is one where, given the same defined set of inputs, the algorithm produces the same output bytes.

You can picture it as:

~~~text
JAR bytes = F(
    source tree,
    POM + profiles,
    Maven + plugins,
    dependency artifact bytes,
    compiler/JDK,
    environment variables,
    archive metadata,
    OS/filesystem behavior
)
~~~

This is a conceptual formula, not a Maven API. It helps remind us that source code is only **part of the inputs**.

If function `F` reads the current time, a random UUID, or a user home path that you do not record in the input contract, two builds can yield different outputs. Therefore, sources of nondeterminism must be controlled or eliminated.

### 3.1. Reproducibility Requires Defining Scope

A project may publish:

~~~text
main JAR
sources JAR
javadoc JAR
distribution ZIP
POM
detached signature
SBOM
container image
~~~

Do not claim "the entire release is reproducible" if you only compared the **main JAR**. You must define the exact artifacts required to be byte-identical and how each type is measured. A signature file may be generated with a different timestamp or nonce, even if the unsigned JAR is identical.

### 3.2. Independent Rebuild Differs from Cache Equality

If two CI jobs simply download the same JAR from the same registry, hashes will certainly match without **either run compiling from source**. That proves consistent artifact copying, not a reproducible build.

To prove independent reproducibility, you need:

1. A defined source snapshot/commit.
2. Clear enough build instructions and environment.
3. Both builds actually compiling/packaging.
4. One party running in an independent setup sufficient to detect path/user/OS/toolchain leaks.
5. Byte-level comparison of all specified artifacts.
6. Preserved evidence/source identity, not just a green line in the UI.

---

## 4. Why Are JARs a Common Source of Nondeterminism?

A JAR is a ZIP archive. It contains Java class files, resources, and metadata. In the demo:

~~~text
repro-byte-demo-1.0.0.jar
  META-INF/
  META-INF/MANIFEST.MF
  META-INF/maven/vn.example/repro-byte-demo/pom.xml
  META-INF/maven/vn.example/repro-byte-demo/pom.properties
  release.properties
  vn/example/repro/App.class
~~~

This list represents the expected structure of a typical JAR; display order may vary depending on tooling.

Things that can make bytes differ:

- Timestamps of ZIP entries.
- Order in which entries are written to the ZIP central directory.
- Different compression algorithms or parameters.
- Manifest containing `Built-By`, `Build-Time`, or host-specific metadata.
- File permissions/extra fields/platform attributes.
- Generated resources containing the current epoch, hostname, absolute path, or random UUID.
- Annotation processors generating class/method names in an unstable order.
- Different generated POM metadata or source/Javadoc files.
- Line endings/encoding when using resource filtering.
- Different JDK compiler versions producing different class files.

Not every Maven/JAR Plugin version suffers from all these issues. This is a **checklist of causes to investigate** when hashes do not match.

### 4.1. Why Is Inspecting `unzip -l` Not Enough?

~~~bash
unzip -l target/repro-byte-demo-1.0.0.jar
~~~

This command shows entry names, sizes, and timestamps if `unzip` is available, but it does not compare all compressed bytes. Two archives with the same entry list can still differ in manifest content or ZIP extra fields.

### 4.2. Why Is Identical Stdout Not Enough?

A JAR with a different manifest timestamp can still run:

~~~text
Maven BUILD / training
~~~

identically to another JAR. Behavioral equality in a test case is not byte equality.

---

## 5. `project.build.outputTimestamp`

Apache Maven recommends declaring the property in the POM:

~~~xml
<properties>
    <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
~~~

Maven packaging plugins that support it will use this to pick a **stable** timestamp for archive entries instead of the file creation time at runtime.

Common values:

- An ISO 8601 timestamp with a timezone, e.g. `2024-01-01T00:00:00Z`.
- An integer number of Unix epoch seconds, e.g. `1704067200` corresponding to the timestamp above.

### 5.1. Practical Effect

If a plugin packages JAR A at 10:31 and JAR B at 10:38, ZIP entries can have different timestamps without normalization. If the plugin applies the same `project.build.outputTimestamp`, that timestamp metadata remains stable.

### 5.2. Limitations to Remember

This property **does not automatically fix** a code generator like:

~~~java
String buildTime = java.time.Instant.now().toString();
String generatedId = java.util.UUID.randomUUID().toString();
String workstation = System.getProperty("user.name");
~~~

If a plugin writes these values into packaged files, bytes will still differ. The Java lines above are **illustrative snippets only**, not part of this lesson's runnable program.

### 5.3. Each Plugin Must Be Checked Individually

JAR Plugin, Source Plugin, WAR Plugin, Shade, Assembly, Javadoc, and third-party plugins have different histories of reproducible mode support. Do not infer that all plugins automatically use `project.build.outputTimestamp` just because one plugin supports it.

Maven recommends running:

~~~bash
mvn artifact:check-buildplan
~~~

This goal from the Maven Artifact Plugin helps detect certain plugin versions with **known** reproducibility issues. It does not prove that every custom code generator is deterministic or that all artifact bytes match.

### 5.4. Maven 3 vs. Maven 4

This lesson uses Maven 3.9.x, so **declare the property explicitly**. Maven 4 has changes to default reproducible mode in newer versions; you should not rely on those changes when a project runs on Maven 3, and you should not assume custom plugins always have support.

---

## 6. `SOURCE_DATE_EPOCH`: A Timestamp with a Stable Origin

`SOURCE_DATE_EPOCH` is a standard using integer seconds since the Unix epoch to represent a time **tied to the source**, typically taken from a commit or changelog, rather than the actual build time.

In Bash inside a full Git checkout:

~~~bash
export SOURCE_DATE_EPOCH="$(git log -1 --format=%ct)"
printf '%s\n' "$SOURCE_DATE_EPOCH"
~~~

The command prints a number of seconds depending on the commit; there is no fixed stdout for every repository.

A Maven POM can use the environment value:

~~~xml
<properties>
    <project.build.outputTimestamp>${env.SOURCE_DATE_EPOCH}</project.build.outputTimestamp>
</properties>
~~~

However, remember:

1. Both builds must have the exact same `SOURCE_DATE_EPOCH` value, derived from the same source revision.
2. Do not let the second environment miss the variable and fall back to an unintended default.
3. The plugin producing the artifact must understand Unix epoch seconds or have a compatible configuration.
4. With shallow clones, verify that commit timestamps and Git metadata are sufficient for the workflow.
5. Do not use `date +%s` as a per-invocation timestamp if you need to reproduce bytes across different points in time.

The runnable example below uses a fixed ISO timestamp in the POM for simplicity and to avoid requiring Git. For real releases, teams should choose a timestamp determined by the release workflow from the source, rather than hardcoding an unchanging dummy date for every release forever.

### 6.1. `SOURCE_DATE_EPOCH` Does Not Automatically Govern Every Plugin

Some versions of Maven archive tooling have an environment fallback, but not every older plugin reads this variable automatically. With Maven 3.9.x, configure `project.build.outputTimestamp` explicitly and test on the actual plugin versions.

### 6.2. Why Not Choose Epoch 0 in All ZIPs?

Some ZIP tooling has timestamp range/resolution limits under the DOS time format. A valid date like 2024 in the demo avoids clamping issues with overly old archive timestamps. Do not assume Java `jar`, Maven JAR Plugin, and another ZIP tool always create byte-identical archives even with the same timestamp.

---

## 7. Runnable Maven/Java 17 Project

Create exactly four files:

~~~text
repro-byte-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/vn/example/repro/App.java
    │   └── resources/release.properties
    └── test/java/vn/example/repro/AppTest.java
~~~

You need Maven 3.9.x, JDK 17+ with compiler, and the ability to resolve JUnit/plugins on the first run (via network or a valid local Maven repository).

### 7.1. Complete `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>repro-byte-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <dependencies>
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
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.repro.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This is a complete POM, not a snippet. Notes:

- `project.build.outputTimestamp` helps the supporting JAR Plugin fix archive entry timestamps.
- `maven.compiler.release=17` sets the bytecode/API target for Java 17.
- `project.build.sourceEncoding=UTF-8` reduces source encoding discrepancies.
- Key plugins in the default lifecycle all have explicit versions.
- JUnit Jupiter is in `test` scope, so it is not needed when running the main application.
- `Main-Class` in the manifest allows running `java -jar`.
- No plugin generates a random build identifier or embeds a timestamp into resources.
- The example does not generate `sources.jar`/`javadoc.jar`; only the main JAR is compared in subsequent steps.

### 7.2. `src/main/java/vn/example/repro/App.java`

~~~java
package vn.example.repro;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static String greeting() {
        return "Maven BUILD";
    }

    public static String channel() {
        Properties properties = new Properties();
        try (InputStream input =
                     App.class.getResourceAsStream("/release.properties")) {
            if (input == null) {
                throw new IllegalStateException("Missing release.properties");
            }
            properties.load(input);
            return properties.getProperty("channel");
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }

    public static void main(String[] args) {
        System.out.println(greeting() + " / " + channel());
    }
}
~~~

The class uses only the Java standard library. It does not read time or randomness to affect packaged data. `Properties.load(InputStream)` reads Java's properties format; the example uses ASCII keys/values, so no non-ASCII character conversion is needed.

### 7.3. `src/main/resources/release.properties`

~~~properties
channel=training
~~~

The Resources Plugin copies the file to the classpath. Dynamic filtering is not enabled for this file in the example.

### 7.4. `src/test/java/vn/example/repro/AppTest.java`

~~~java
package vn.example.repro;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void greetingIsStable() {
        assertEquals("Maven BUILD", App.greeting());
    }

    @Test
    void channelComesFromPackagedResource() {
        assertEquals("training", App.channel());
    }
}
~~~

There are exactly two `@Test` methods. They verify functionality and resource loading, **not the SHA-256 check**.

### 7.5. Running the Baseline

At the project root:

~~~bash
mvn -version
java -version
mvn -B -ntp clean verify
~~~

When the toolchain and repository are suitable, the expected output includes:

~~~text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

These are expected figures from the example, not logs captured on the reader's machine.

After a successful build:

~~~bash
java -jar target/repro-byte-demo-1.0.0.jar
~~~

The **exact** stdout of the program is:

~~~text
Maven BUILD / training
~~~

Maven `verify` does not print this line automatically; it appears when actually executing the main class with `java -jar`. This is a separate behavioral smoke test and does not replace a byte equality check.

---

## 8. Local Verification: Two Clean Builds and Two JAR Files

From the `repro-byte-demo` root in Bash/Linux:

~~~bash
mkdir -p checks

mvn -B -ntp clean verify
cp target/repro-byte-demo-1.0.0.jar checks/first.jar

mvn -B -ntp clean verify
cp target/repro-byte-demo-1.0.0.jar checks/second.jar
~~~

`checks` is outside `target`, so the second `mvn clean` does not delete the first copy.

### 8.1. Important Prerequisite

Both Maven invocations **must pass**. If the second run fails, `target/...jar` might not exist or might be an old output if the workflow is not clean; do not use it as a "second successful run" artifact.

Use a script with `set -e` or check the status after each Maven command. If a `cp` command fails, do not report byte equality as passing either.

### 8.2. SHA-256 on Linux

~~~bash
sha256sum checks/first.jar checks/second.jar
~~~

The two hash values will be equal if the bytes match. **Do not invent a fixed hash** in the guide, as it must come from actual files in the learner's environment.

On macOS:

~~~bash
shasum -a 256 checks/first.jar checks/second.jar
~~~

### 8.3. Byte-for-Byte Comparison

~~~bash
cmp -s checks/first.jar checks/second.jar
status=$?
printf 'compare_exit=%s\n' "$status"
~~~

`cmp -s` typically returns:

- `0` if the files are byte-identical.
- `1` if the bytes differ.
- `2` if there is a read error, missing file, or other I/O error.

When both builds pass and the files are valid, in a well-controlled POM/source/environment, the **expected** result is:

~~~text
compare_exit=0
~~~

However, this is a predicted outcome that **must be measured in practice**, not an assertion that every Maven/JDK/machine combination is guaranteed to behave identically. If the output differs, move to the troubleshooting section instead of changing hashes or ignoring errors.

### 8.4. Complete Gate Script for Bash

~~~bash
#!/usr/bin/env bash
set -euo pipefail

mkdir -p checks

mvn -B -ntp clean verify
cp target/repro-byte-demo-1.0.0.jar checks/first.jar

mvn -B -ntp clean verify
cp target/repro-byte-demo-1.0.0.jar checks/second.jar

sha256sum checks/first.jar checks/second.jar
cmp checks/first.jar checks/second.jar

printf 'BYTE_IDENTICAL\n'
~~~

If Maven, copy, or `cmp` fails, `set -e` stops the script and does not print `BYTE_IDENTICAL`. If all steps pass and the files are identical, the final stdout line of the script is:

~~~text
BYTE_IDENTICAL
~~~

Maven still prints plenty of logs before that line; only the **final line of the script** has that value—do not treat it as the entire stdout.

**Limitation of Section 8:** two runs in the same workspace and on the same machine constitute a local reproducibility check, **not** an independent rebuild.

---

## 9. Checking with PowerShell and Windows CMD

### 9.1. PowerShell: SHA-256 of Both Files

~~~powershell
New-Item -ItemType Directory -Force checks | Out-Null

mvn -B -ntp clean verify
if ($LASTEXITCODE -ne 0) { throw "First Maven build failed" }
Copy-Item "target/repro-byte-demo-1.0.0.jar" "checks/first.jar"

mvn -B -ntp clean verify
if ($LASTEXITCODE -ne 0) { throw "Second Maven build failed" }
Copy-Item "target/repro-byte-demo-1.0.0.jar" "checks/second.jar"

$first = (Get-FileHash "checks/first.jar" -Algorithm SHA256).Hash
$second = (Get-FileHash "checks/second.jar" -Algorithm SHA256).Hash

Write-Output "first=$first"
Write-Output "second=$second"

if ($first -cne $second) {
    throw "Artifact SHA-256 mismatch"
}
Write-Output "BYTE_IDENTICAL"
~~~

PowerShell `Get-FileHash` computes the SHA-256 of a file; matching hash strings provide strong practical evidence of byte equality. In pipelines requiring an exact binary comparator, supplement with an appropriate byte-comparison tool.

### 9.2. Windows CMD: Hashing and Binary Comparison

~~~bat
certutil -hashfile checks\first.jar SHA256
certutil -hashfile checks\second.jar SHA256
fc /b checks\first.jar checks\second.jar
echo compare_exit=%ERRORLEVEL%
~~~

`fc /b` compares binary files. Ensure you produced `checks/first.jar` and `checks/second.jar` from **two passing Maven invocations**. `certutil`/`fc` output can vary by Windows locale, so no single fixed stdout is shown.

When writing CMD scripts with multiple commands inside parenthesized blocks, `%ERRORLEVEL%` may expand early. Read the code at the right time or use delayed expansion properly so `echo` does not mask the Maven status.

### 9.3. Differences Between Shell Commands

`sha256sum` is usually not available in Windows CMD; `Get-FileHash` is a PowerShell cmdlet; `fc /b` is a Windows tool. A "command not found" error does not prove the JARs differ in bytes—simply use the appropriate OS tool.

---

## 10. Two Clean Source Trees Still on the Same Machine

Suppose the four example files are committed in a Git repository. On Linux/macOS, create two checkouts containing only the committed source at HEAD:

~~~bash
A="$(mktemp -d)"
B="$(mktemp -d)"

git archive --format=tar HEAD | tar -xf - -C "$A"
git archive --format=tar HEAD | tar -xf - -C "$B"

(
  cd "$A"
  mvn -B -ntp clean verify
)

(
  cd "$B"
  mvn -B -ntp clean verify
)

sha256sum \
  "$A/target/repro-byte-demo-1.0.0.jar" \
  "$B/target/repro-byte-demo-1.0.0.jar"

cmp \
  "$A/target/repro-byte-demo-1.0.0.jar" \
  "$B/target/repro-byte-demo-1.0.0.jar"
~~~

This is a **Bash example**, requiring Git, tar, and committed files. `git archive HEAD` does not include uncommitted changes or untracked files. If a Maven command fails, stop before comparing hashes; when turning this into a CI script, use `set -euo pipefail`.

### 10.1. What Does This Improve?

Two different directories can expose generators that accidentally embed `project.basedir` or an absolute path into the artifact. However, both builds still run on the same OS/JDK/Maven and typically share `~/.m2`, so the level of proof is **stronger than two runs in the same directory, but not yet completely independent**.

### 10.2. What Else Does a True Independent Rebuild Need?

One approach:

- Run in two different runners/containers or machines managed by independent parties.
- Pin the same commit/tree, toolchain image digest, and build command.
- Verify both actually rebuild rather than copying an existing artifact from a registry.
- Control the dependency/plugin repository and record checksums.
- Generate hashes for **all artifacts in scope**.
- Save environment evidence for auditability.

If you only verify on Linux with JDK 17, do not claim artifacts are guaranteed byte-identical when built on Windows or JDK 21; that scope is **unmeasured**.

---

## 11. Counterexample: Two `BUILD SUCCESS` Runs with Different Hashes

Using a **copy** of the project, add a manifest entry whose time changes per invocation. Inside `maven-jar-plugin`'s existing `<archive>`, add:

~~~xml
<manifestEntries>
    <Build-Time>${maven.build.timestamp}</Build-Time>
</manifestEntries>
~~~

Maven provides `maven.build.timestamp` as a build-session-related property. When placed into `META-INF/MANIFEST.MF`, its value can differ between two invocations run sufficiently far apart.

**To test properly:**

1. Edit the POM **once**, keeping this POM identical across both runs.
2. Clean build and back up JAR A.
3. Run again after enough time for the timestamp to change; back up JAR B.
4. Compare hashes and run a binary comparison.
5. Open the manifests of A and B; if `Build-Time` differs, you have found the source of nondeterminism.

Do not compare the JAR **before editing the POM** with the JAR **after editing the POM** and say "same source yet non-reproducible": the POM input changed, making that an invalid comparison.

### 11.1. Why Can't `outputTimestamp` Fix This?

`project.build.outputTimestamp` normalizes **archive entry metadata timestamps**. It does not automatically rewrite a custom manifest field `Build-Time` computed from `maven.build.timestamp`. Two JARs can have identical ZIP entry dates while having different manifest content.

The main method of both can still print:

~~~text
Maven BUILD / training
~~~

That means success and functional behavior can be identical while the bytes differ.

### 11.2. Another Source: Code Generators

A generator writing data like:

~~~java
String buildTime = java.time.Instant.now().toString();
String generatedId = java.util.UUID.randomUUID().toString();
~~~

into `target/classes/build-data.properties` before packaging also makes the output differ on every run. This Java snippet is an **illustration of the cause**, not a standalone runnable program; a real project needs to define the path and file-writing mechanism.

Important: calling `Instant.now()` at **application runtime** does not by itself cause the JAR bytes to differ. It only causes this problem when the timestamp is embedded into the **build output**.

---

## 12. Investigating Differences at the JAR Level

If `cmp` reports differences, do not manually overwrite hashes or add `|| true` to make CI green.

Start with:

~~~bash
jar tf checks/first.jar
jar tf checks/second.jar
~~~

If the system has `unzip`:

~~~bash
unzip -l checks/first.jar
unzip -l checks/second.jar

unzip -p checks/first.jar META-INF/MANIFEST.MF
unzip -p checks/second.jar META-INF/MANIFEST.MF
~~~

Inspect:

- ZIP entry names and ordering.
- Archive entry timestamps.
- Manifest entries: `Main-Class`, `Built-By`, `Build-Time`, `Class-Path`, etc.
- Resource bytes and filtered properties.
- Maven `pom.properties`, descriptors, and generated metadata.
- `App.class` binary differences caused by JDK/compiler/generator.

`jar tf` and `unzip -l` do not compare all bytes; they only help narrow down the location.

### 12.1. Using `diffoscope`

If `diffoscope` is installed:

~~~bash
diffoscope checks/first.jar checks/second.jar
~~~

Diffoscope is an **external tool outside Maven/JDK** that can unpack archives to describe differences. If not installed, the lesson can still be practiced using hashes, `cmp`, and `jar`/`unzip`.

### 12.2. What If Class Files Differ?

Read the compiler version/options logs, check the Java compiler JDK, annotation processors, generated sources, source charset, and any ties to absolute paths. If builds run on JDK 17 and JDK 21, even with the same `--release 17`, you must not assume class bytes will match.

### 12.3. What If the Manifest Matches but Hashes Differ?

Examine ZIP metadata, entry order, compression format/parameters, generated resources, and attached artifacts. Do not claim a JAR is "non-reproducible because of timestamps" if timestamps are already stable; investigate the actual evidence.

---

## 13. Maven Artifact Plugin: Checking the Build Plan and Comparing

Apache Maven advises:

~~~bash
mvn artifact:check-buildplan
~~~

This goal inspects the build plan for plugins with **known** reproducibility issues, helping recommend upgrades or configuration reviews. It does not calculate equal hashes between two JARs.

### 13.1. Using a Local Artifact as Reference

Maven's recommended workflow:

~~~bash
mvn clean install
mvn clean verify artifact:compare
~~~

Idea:

- The first invocation builds and installs the artifact into the local Maven repository as a reference.
- The second invocation rebuilds via `verify`, then plugin goal `artifact:compare` compares the output against the reference.
- The plugin may create a comparison report file, depending on version and config.

This is a **local reference** check and still does not rule out username, current directory, and hidden environment leaks. To genuinely claim third-party reproducibility, rebuild in a different setup.

### 13.2. Checking Plugin Goal Versions

`artifact:compare` is a goal of the Maven Artifact Plugin, not a core Maven phase. In production builds, pin a supported plugin version and review `mvn artifact:help`/goal documentation. Some plugin versions have `artifact:buildinfo` and `artifact:describe-build-output`; newer documentation may mark `buildinfo` as deprecated. Do not confuse these goals with `maven-jar-plugin`.

### 13.3. Comparing Against Staging Artifacts

In release candidate verification, a party can rebuild and compare against a reference in a staging repository using `artifact:compare` and an authorized reference URL. This lesson **does not require publishing artifacts to a remote repository**, and requires no secrets to practice.

---

## 14. Dependencies and Plugins Must Be Stable

An identical POM string does not guarantee dependency input bytes remain stable forever.

### 14.1. Dynamic Versions and Version Ranges

The following snippet is an **example that should not be used for releases requiring reproducibility**:

~~~xml
<version>[1.0,2.0)</version>
~~~

A repository gaining a new artifact within the range can cause Maven to resolve a different version on a later build. Source code is unchanged, yet the classpath or fat JAR has changed.

In reproducible releases, prefer pinned versions, controlled `dependencyManagement`/BOMs, and saving the dependency graph/checksums.

### 14.2. Mutable `SNAPSHOT`s

`1.0.0-SNAPSHOT` can be published multiple times with different contents. Two local Maven repositories can store two different SNAPSHOT byte sequences under one logical coordinate. An identical version string **is not enough to prove** identical dependency bytes.

### 14.3. Plugin Version Drift

If a plugin is not pinned, Maven/parent POM/build setup might pick a different version; a newer plugin can also change JAR metadata/compression. Pin Compiler/Resources/JAR/Source/Assembly/Shade as well as any plugins that actually generate outputs.

### 14.4. Offline Does Not Mean Reproducible

~~~bash
mvn -o clean verify
~~~

Offline mode uses the local cache; it does not prove that the cache on machine A and machine B holds identical dependency bytes. If independent comparison is needed, record checksums/provenance or use immutable repository artifacts.

### 14.5. JDK and Compiler

Even with `maven.compiler.release=17`, JDK 17 and JDK 21 can produce different class bytes. The Java release target specifies a compatibility target, **not a contract for binary-identical output across all compiler/JDK majors**.

---

## 15. OS, File Order, Encoding, and Paths

Many issues only surface when comparing Linux with Windows or when changing the checkout directory:

- LF vs. CRLF in resource files.
- Source encoding/default charset.
- Local timezone/locale in resource filtering.
- File order returned by the filesystem.
- File permissions/ZIP extra metadata.
- Generated Java sources containing absolute paths.
- Different compiler flags/annotation processors.
- CPU architecture and native libraries.
- Build caches or stale temp directories.
- Parallel builds without controlled file-generation order.

### 15.1. Defining Inputs and Bounding Test Scope

If you verify reproducibility "across Linux runners running JDK 17", that is a clear statement. Do not broaden it to "all OSes/JDKs" when untested.

### 15.2. Selective Normalization

- Declare UTF-8 for source/resources where needed.
- Use Git attributes for text line endings.
- Set a stable output timestamp.
- Avoid writing current time/random/user/path into build outputs.
- Choose plugins supporting deterministic ordering.
- Document JDK/Maven/plugins and platform.
- Do not apply text normalization to binary files.

### 15.3. `SOURCE_DATE_EPOCH` as a Controlled Input

When deriving from Git:

~~~bash
git log -1 --format=%ct
~~~

Only use that timestamp when the checkout has valid metadata and the entire pipeline passes the same value. If runner A uses a different HEAD than runner B, a hash mismatch does not prove tool nondeterminism because **the source/input actually differed**.

---

## 16. Digital Signatures, Provenance, and Security

Three verification checks:

| Check | What Does It Answer? | What Does It Not Replace? |
| --- | --- | --- |
| Maven tests | Configured tests passed | Byte identity |
| SHA-256/`cmp` | Two measured files have identical bytes | Correctness/security/source identity |
| Independent rebuild | Source + environment + instructions can recreate bytes | Code review/security scan |
| Digital signature | Verification under the signer's trust model | Reproducibility from source |
| SBOM/scanning | Component/risk/policy analysis | Binary comparison |

A signature or attestation may contain a timestamp/nonce; if signatures are also required to be byte-identical, state this explicitly and design for it separately. Do not drop signatures from release scope just to meet criteria when policy requires signing.

A binary can be reproduced perfectly and still contain vulnerabilities or bugs. Reproducibility **increases supply-chain verifiability**, not replace testing/security reviews.

---

## 17. How a Reproducibility-Checking CI Pipeline Can Be Organized

~~~text
Checkout exact commit
       |
       +--> Build A on runner/workspace 1
       |        |
       |        +--> artifacts A + SHA-256
       |
       +--> Build B on runner/workspace 2
                |
                +--> artifacts B + SHA-256
                        |
                        v
              Compare exact artifact set
                        |
          +-------------+-------------+
          |                           |
      MISMATCH                     MATCH
          |                           |
          v                           v
      CI FAIL                  Reproducibility evidence
      Save diff                (still requires test/security)
~~~

A serious quality gate should verify:

1. Both jobs use the exact same commit tree.
2. Same build instructions, selected profiles, and release identity.
3. JDK/Maven/plugin/dependency identities are recorded.
4. Each job actually builds, rather than copying a binary from a repository.
5. Process exits and test reports all pass.
6. Exact artifact filenames/GAV/classifier/extension are compared.
7. Hash or binary mismatch causes CI to exit **nonzero**.
8. After passing, other security, policy, and release checks are still required.

### 17.1. Bash Gate Must Not Swallow Errors

Wrong:

~~~bash
cmp checks/first.jar checks/second.jar || true
echo "PASS"
~~~

`|| true` masks the mismatch. Right:

~~~bash
if cmp -s checks/first.jar checks/second.jar; then
    echo "BYTE_IDENTICAL"
else
    echo "BYTE_MISMATCH"
    exit 1
fi
~~~

In production scripts, you can separate status 1 (different files) and 2 (I/O error), though neither should **pass the gate**.

### 17.2. Do Not Use `-fn` or `skipTests` as a Release Certificate

~~~bash
mvn -fn -DskipTests package
~~~

is an **inappropriate** command for proving all required tests pass. `-fn` can mask project failures in the exit code, while `-DskipTests` skips test execution. If a dedicated reproducibility stage is needed, invoke the proper check scope and keep an independent test gate; do not treat it as overall build quality.

---

## 18. Distinguishing Maven Phases and Byte Comparisons

| Command | Primary Output | Automatically Compares Artifact with Previous Run? |
| --- | --- | --- |
| `mvn clean` | Deletes `target` via Clean Plugin | No |
| `mvn package` | Builds package/JAR | No |
| `mvn verify` | Runs up to `verify` and bound checks | No |
| `mvn install` | Installs into local Maven repo | No |
| `mvn deploy` | Publishes to remote Maven repo | No |
| `mvn clean verify artifact:compare` | Plugin goal compares against configured reference | Yes, compares |
| `sha256sum`/`cmp` | Compares two specific files | Yes |

### 18.1. Why Is `clean` Not Enough?

`mvn clean` typically deletes `target`, but does not delete `~/.m2/repository`, other build caches, or generated files outside `target`. If a custom plugin uses state stored there, a clean build can still depend on cached data. Reproducibility requires knowing and controlling those inputs.

### 18.2. Why Can `install` Affect Testing?

`mvn install` writes the reference artifact into the local repository. If running `artifact:compare`, understand what it is comparing against. If the local repo already holds an old artifact with the same GAV, you might accidentally compare against the wrong reference. Read logs, file timestamps, and actual artifacts instead of looking only at the version name.

### 18.3. Remote `deploy` Does Not Prove Reproducibility

`mvn deploy` uploads the artifact to a remote repo; it does not rebuild in another environment or verify hash equality against a release candidate reference. Repositories also have their own metadata/checksums/signatures; distinguish artifact content from overall repository state.

---

## 19. Troubleshooting by Symptom

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Two `BUILD SUCCESS` runs but different SHA | Nondeterministic metadata or content | SHA/`cmp`, `diffoscope` |
| Different ZIP timestamps | Missing `outputTimestamp`/unsupported plugin | Check JAR Plugin, effective POM |
| Different manifest `Build-Time` | Embedded build-session timestamp | Inspect `META-INF/MANIFEST.MF` |
| Main JAR matches but `sources` JAR differs | Source Plugin or source timestamps | Compare `sources` JAR separately |
| `.class` differs | Compiler JDK or codegen changed | Compare toolchain/bytecode |
| `release.properties` differs | Filtering/env/newline changed | Compare resource bytes and configuration |
| JARs have same name/size but `cmp` differs | Metadata/file bytes differ | Do not use size as proof |
| Hashes match locally but differ in CI | Path/user/OS/locale/toolchain leak | Build in another checkout and runner |
| Different `SNAPSHOT` resolution | Mutable repo metadata/artifact | Pin/check dependency checksums |
| Second build fails | Environment or tests failed | Fix build error, do not use old artifact |
| `artifact:check-buildplan` clean but SHA differs | Custom generator or unknown issue | Inspect ZIP/`diffoscope` |
| Different ZIP entry order | Filesystem ordering/plugin behavior | Check plugin reproducible support |
| Different SHA yet program runs identically | Metadata changed, functional behavior intact | Distinguish behavior/bytes |
| `SOURCE_DATE_EPOCH` missing on runner | Variable not provided | Enforce in CI config and assert value |
| Windows CRLF differs from Linux LF | Checkout/newline normalization | Use appropriate `.gitattributes` |
| JDK 17 and JDK 21 produce different classes | Different compiler versions | Pin compiler JDK for the test |
| CI prints `BYTE_IDENTICAL` despite mismatch | Script `|| true` or lost status | Check actual exit code |
| Equal hashes without rebuilding | Same cached binary used | Verify compile/package logs |
| Reproducible yet has vulnerability | Reproducibility is not a security scan | Add code/dependency review |

### 19.1. Eight-Step Debugging Workflow

1. Compare exact source commit, POM/profile, and artifact identities.
2. Confirm each Maven invocation passed and produced new output.
3. Compute SHA-256; check binary equality.
4. Inspect ZIP entries and manifest.
5. If metadata matches, compare resources/classes.
6. Check plugin versions, compiler JDK, and dependencies.
7. Use `artifact:check-buildplan`/`diffoscope` to locate the source of nondeterminism.
8. Fix at the source and rebuild **both sides** to establish new evidence.

---

## 20. Practice Exercises

### Exercise A — Definition

Two `mvn clean verify` runs both pass, but you did not save the first run's JAR. What do you know, and what evidence is missing to claim byte-identical?

### Exercise B — Running Java 17

Create the four files from Section 7, run the Maven build, then run `java -jar target/repro-byte-demo-1.0.0.jar`. Confirm 2 JUnit tests PASS and exact stdout `Maven BUILD / training`.

### Exercise C — Comparing Two JARs Locally

Run the script from Section 8. Compute `sha256sum`/`cmp`. Why does a test in the same workspace not prove another party can reproduce it?

### Exercise D — PowerShell

Use `Get-FileHash` on `first.jar`/`second.jar`. If the second build fails, may you use the cached JAR to report equal hashes?

### Exercise E — Unstable Manifest

In a copy of the project, add `<Build-Time>${maven.build.timestamp}</Build-Time>` inside `<archive>`. From the same edited POM, run two invocations spaced far enough apart. Inspect the manifest and hashes. Why doesn't `outputTimestamp` fix custom manifest content?

### Exercise F — Two Source Trees

Use `git archive HEAD` into two temp directories. What happens to uncommitted files? Which leaks does this test eliminate, and which leaks remain hidden?

### Exercise G — Plugin Versions

Run `mvn artifact:check-buildplan`. If this goal finds no issues, can you skip byte comparison? Why?

### Exercise H — Reference Compare

Run `mvn clean install`, then `mvn clean verify artifact:compare`. Which artifact does this pair reference? Why is it not enough to prove an independent rebuild?

### Exercise I — `SNAPSHOT` Dependency

The POM still points to `1.0.0-SNAPSHOT`, while the repository republishes the artifact. Why can the JAR byte hash change even when the source version string has not changed?

### Exercise J — JDK Release

With the same project using `--release 17`, build once with JDK 17 and once with JDK 21. Are the classfile bytes guaranteed to match? How should you verify?

### Exercise K — Not Correctness

Two JARs are byte-identical, yet both contain a bug. What has been proven and what has not been proven?

### Exercise L — Attached Artifacts

A release has a main JAR, `sources.jar`, `javadoc.jar`, and `distribution.zip`. If only the main JAR is byte-identical, can the team claim the entire release is reproducible?

### Exercise M — CI Gate

Write a script that returns a nonzero exit code when the Maven build fails or hashes differ, saves logs/commit/JDK, and accurately reports its scope as "two-run local check" or "independent rebuild".

### Exercise N — `SOURCE_DATE_EPOCH`

Use `git log -1 --format=%ct` to produce the same value on two runners. If runner B fails to set the variable or checks out a different HEAD, is that difference tool nondeterminism or an input mismatch?

### Exercise O — Security

Why do reproducible builds and SHA equality not replace code review, signing/provenance, SBOMs, and security scans?

---

## 21. Checklist for a Maven Build Requiring Reproducibility

- [ ] Clearly specified the exact artifact set required to be byte-identical.
- [ ] Source tree/commit is fixed, with no untracked inputs affecting the build.
- [ ] POM/plugins/dependencies have controlled versions.
- [ ] JDK/Maven/toolchain and selected profiles are recorded.
- [ ] `project.build.outputTimestamp` has a stable value, and packaging plugins support it.
- [ ] If using `SOURCE_DATE_EPOCH`, the value is valid and identical across runners.
- [ ] No `now`/random/username/absolute paths are embedded in outputs.
- [ ] Encoding/newline/order/OS assumptions are controlled.
- [ ] Two build runs actually execute from source and both pass.
- [ ] JUnit tests ran and were not masked by `-DskipTests`.
- [ ] Separate copies of JAR A and B are saved before cleaning for the next run.
- [ ] SHA-256/binary comparison is actually checked, and mismatch fails CI.
- [ ] Two different checkouts were tested; when claiming independence, independent runners/setups are used.
- [ ] Classifier-attached artifacts (`sources`/`Javadoc`/ZIP) are checked if in release scope.
- [ ] On mismatch, save `diffoscope`/reports and investigate plugins/generators.
- [ ] Do not confuse reproducibility with the artifact being secure or functionally correct.
- [ ] Save source identity, build environment, and hashes as release evidence.

**Conclusion:** Repeated `BUILD SUCCESS` is proof that Maven completed the configured steps, **not** proof that the JAR files are byte-for-byte identical. To verify byte-identical artifacts, you must save two actual files and compare them using SHA-256/`cmp`. To claim a reproducible build in the independent sense, you must rebuild from the same source/instructions/environment in a different setup and compare **all specified artifacts**. Maven supports normalizing archive timestamps via `project.build.outputTimestamp`, but eliminating nondeterminism and verifying bytes remains the responsibility of the build and CI process.

## 22. Official Documentation and Reference Tools

- [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html): definition, `project.build.outputTimestamp`, `artifact:check-buildplan`, `artifact:compare`, and limits of local testing.
- [Maven JAR Plugin — jar:jar](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html): `outputTimestamp` and JAR configuration.
- [Maven Source Plugin — source:jar](https://maven.apache.org/plugins/maven-source-plugin/jar-mojo.html): `outputTimestamp` for sources JAR.
- [Maven Artifact Plugin — Plugin Goals](https://maven.apache.org/plugins/maven-artifact-plugin/plugin-info.html): checking build plan, comparing, and build output metadata.
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-lifecycle.html): `package`/`verify`/`install`/`deploy`.
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): version resolution.
- [SOURCE_DATE_EPOCH Specification](https://reproducible-builds.org/specs/source-date-epoch/): stable epoch seconds from source.
- [Reproducible Builds — Timestamps](https://reproducible-builds.org/docs/timestamps/): nondeterminism due to timestamps.
- [Reproducible Builds — SOURCE_DATE_EPOCH](https://reproducible-builds.org/docs/source-date-epoch/): providing timestamps to build tools.
- [diffoscope](https://diffoscope.org/): comparing binary archives when hashes differ.
