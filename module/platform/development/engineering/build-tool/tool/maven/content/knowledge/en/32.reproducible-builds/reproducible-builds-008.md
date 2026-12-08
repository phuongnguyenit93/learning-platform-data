# Rebuilding from a Clean Checkout and Independent Environment with Maven

## 1. Goal: Rebuildable Without Relying on the "Author's Machine"

When a Java project runs `mvn clean verify` successfully on a developer's machine, we have only proven that the **current working tree, toolchain, cache, Maven settings, and local conditions** allow the build. A more trustworthy build must be able to start from a **locked Git commit** and a fresh environment, then produce an artifact meeting the same quality criteria. For strict **reproducible build** requirements, the artifact must also be **byte-for-byte identical** when inputs and conditions are identically controlled.

This lesson focuses on two related yet distinct actions:

1. **Clean checkout:** pulling source fresh from a Git commit, borrowing no uncommitted files, `target` directories, build outputs, or ad-hoc workstation configs.
2. **Independent environment:** avoiding reliance on a coincidental pre-existing Maven cache, user settings, plugin version, JDK, or local resource. Using Maven Wrapper, policy-compliant JDK, isolated repository/cache, and identical build instructions.

Practical outcome: a runnable Maven Java 17 project, three JUnit 5 unit tests, a plain output JAR, two builds from **two different Git clones**, two local repositories, and the same Maven Wrapper version; finally comparing SHA-256 hashes and JAR bytes. A CI extension using two separate containers/VMs is explained to avoid mistaking "two folders on one machine" for complete independent verification.

**Principle:** `BUILD SUCCESS` is necessary, **not** sufficient proof that an artifact can be rebuilt from a clean checkout, and even less a guarantee of byte-for-byte reproducibility.

## 2. Distinguishing Levels of "Reproducibility"

| Level | What Is Held Identical? | Evidence |
| --- | --- | --- |
| **Buildable** | Current source can build | Maven success exit code |
| **Clean-checkout buildable** | A Git commit, using no uncommitted files | Build from fresh checkout and verify tests/artifacts |
| **Environment-independent** | Published build conditions recreated in a fresh environment | Run on another machine/container/VM with controlled toolchain |
| **Functionally equivalent** | Same API/behavior under selected tests | Unit/integration/consumer tests, smoke tests |
| **Byte-for-byte reproducible** | Same source, build instructions, and controlled inputs | Matching artifact bytes/SHA-256 |
| **Verifiable published artifact** | Published binary matches rebuilt binary | Hash comparison against artifact fetched from release repository |

For example, two JARs that run identically yet differ in ZIP entry timestamps can pass unit tests while **having different hashes**. Conversely, two byte-identical JARs do not prove business logic is right if the test suite misses critical behavior.

Reproducibility requires specifying **the exact artifact being compared**. Comparing `target/rebuild-check-1.0.0.jar` against the same GAV on a second rebuild makes sense; comparing a plain JAR against a shaded JAR or a `sources` JAR with a different classifier does not.

## 3. Why `mvn clean` Does Not Mean "Clean"

The `clean` phase deletes outputs per Maven Clean Plugin, typically `target/`, yet **does not** automatically wipe other influencing sources:

- Modified uncommitted source files; `git status` is dirty.
- Untracked files silently read by scripts from the workspace.
- `~/.m2/repository` containing stale SNAPSHOT dependencies, plugins, or artifacts.
- `~/.m2/settings.xml`, global Maven settings, or differing corporate mirrors.
- `.mvn/maven.config`, `.mvn/jvm.config`, `.mvn/extensions.xml` containing unreviewed configs.
- Environment variables `JAVA_HOME`, `MAVEN_OPTS`, `JAVA_TOOL_OPTIONS`, `TZ`, `LANG`, `LC_ALL`.
- Maven invoked from a `PATH` installation differing from CI.
- Different JDK major/patch/vendor, different OS, different line endings.
- Current timestamp, timezone, file order, random seeds, hostname, username, absolute paths.
- Online repository serving changed bytes under the same SNAPSHOT coordinates.
- Scripts using network, filesystem, databases, Git metadata, or unrecorded secrets.

Therefore, **clean checkout** means pulling fresh source from a Git commit; **clean Maven cache** means a fresh local repository; and **independent environment** includes the toolchain and external factors as well. These are three distinct meanings of "clean".

### 3.1. Checking Git State Before Freezing Inputs

In the source repository:

```bash
git rev-parse HEAD
git status --porcelain
git ls-files
```

`git rev-parse HEAD` returns the commit ID; `git status --porcelain` **prints nothing when the working tree is clean** (provided there are no tracked/visible untracked changes). `git ls-files` shows the files managed by Git.

If only `pom.xml` is in Git while `src/main/resources`, `.mvn/wrapper`, or scripts are missing, a clean checkout will not build like the author's machine. Commit all files constituting real inputs; do not commit `target/` or the Maven cache.

**Note:** `.gitignore` can hide files untracked by Git. An ignored file still read by the build remains a hidden dependency. Audit packaging, resources, and scripts to ensure all required inputs are tracked or explicitly supplied.

## 4. Controlling Build Inputs by Layer

| Layer | What to Pin/Record | Example |
| --- | --- | --- |
| Source | Commit SHA, submodules, Git LFS | `git rev-parse HEAD` |
| Maven runtime | Maven Wrapper distribution | `.mvn/wrapper/maven-wrapper.properties` |
| JDK | Major/version/vendor/toolchain | `java -version`, `JAVA_HOME` |
| POM build | Compiler/Surefire/JAR/Resources versions | `pom.xml` |
| Dependencies | Fixed versions, trusted repositories | JUnit 5.10.2, BOM version |
| Plugins | Fixed versions and plugin dependencies | Compiler 3.13.0, JAR 3.4.2 |
| Build environment | OS/locale/timezone/env vars | Container image digest or build record |
| Output metadata | Stable timestamps/order/encoding | `project.build.outputTimestamp` |
| Repository state | Local cache path, settings, mirrors | `-Dmaven.repo.local=...`, `-s ...` |
| Tests | Test discovery, runtime/test data | Surefire XML and exit code |
| Published artifact | Binary bytes/checksum/provenance | SHA-256 of published JAR |

**Do not hardcode credentials in POM/README.** When access to a private repository is needed, supply sensitive info via CI secret management; record **repository IDs/policies** without leaking tokens.

## 5. Maven Wrapper to Lock the Maven Version

Maven Wrapper supplies `mvnw`, `mvnw.cmd`, and `.mvn/wrapper/maven-wrapper.properties` so the project calls the exact Maven distribution instead of an arbitrary `mvn` on `PATH`.

Example after creating the POM:

```bash
mvn -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper \
    -Dmaven=3.9.9 -Dtype=only-script
```

This command is a **bootstrap step by the repository creator**. It requires an existing Maven to run the Wrapper Plugin the first time; once the scripts and properties are generated and committed, others can run:

```bash
./mvnw -version
./mvnw -B clean verify
```

On Windows PowerShell:

```powershell
.\mvnw.cmd -version
.\mvnw.cmd -B clean verify
```

Wrapper type `only-script` downloads/starts the configured Maven distribution and **does not require committing `maven-wrapper.jar`**. Run `git add mvnw mvnw.cmd .mvn/wrapper/maven-wrapper.properties` and commit. On Unix, ensure `mvnw` has the executable bit in Git or invoke `sh ./mvnw` as appropriate.

In `.mvn/wrapper/maven-wrapper.properties`, `distributionUrl` points to the chosen Maven release. You can add `distributionSha256Sum` **with a real hash verified from a trusted source** to verify the downloaded Maven binary. Never fill in a guessed hash.

**The Wrapper pins Maven, not the JDK.** You must still configure JDK 17 in CI/container/SDK tooling and verify `java -version`. If Wrapper download fails due to proxy/offline issues, that is a bootstrap/dependency availability error, not proof of bad source code.

## 6. Java 17 Maven Project Used in This Lesson

Single-module project with no database, network runtime, or external production libraries. JUnit is in `test` scope only. This keeps the artifact small and reduces variables to investigate when comparing JAR bytes.

```text
rebuild-check/
├── pom.xml
├── .gitattributes
├── .gitignore
├── mvnw
├── mvnw.cmd
├── .mvn/
│   └── wrapper/maven-wrapper.properties
└── src/
    ├── main/
    │   ├── java/demo/rebuild/
    │   │   ├── BuildMessage.java
    │   │   └── Main.java
    │   └── resources/demo/rebuild/banner.txt
    └── test/java/demo/rebuild/BuildMessageTest.java
```

**Do not hand-write Maven Wrapper scripts from this example.** Generate them using the Wrapper Plugin command in Section 5 and commit the actual output.

Example `.gitignore`:

```gitignore
target/
.qa-m2-local/
```

Do not add `src/`, `mvnw`, or `.mvn/` to `.gitignore`. If a repo already has ignore rules, run `git check-ignore` whenever suspecting missing inputs.

## 7. Complete POM with Fixed Plugin Versions, JDK, and Timestamp

File `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo.rebuild</groupId>
    <artifactId>rebuild-check</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Rebuild Check</name>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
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
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.5.0</version>
                <executions>
                    <execution>
                        <id>enforce-build-runtime</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.9.9]</version>
                                </requireMavenVersion>
                                <requireJavaVersion>
                                    <version>[17,18)</version>
                                </requireJavaVersion>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

**Rationale behind these decisions:**

1. `packaging=jar` outputs the main JAR `target/rebuild-check-1.0.0.jar`.
2. `maven.compiler.release=17` makes the compiler target Java 17 API/bytecode. It does not install the JDK.
3. Enforcer requires **exact Maven 3.9.9 and JDK major 17** for the demo's build runtime. This is an intentionally strict policy to make two environments match more closely; JDK patch/vendor must still be recorded when high byte identity is required.
4. `maven-site`, shading, codegen, and resource filtering are disabled because they add unnecessary variables to the demo.
5. Clean, Resources, Compiler, Surefire, and JAR plugin versions are pinned, avoiding implicit upgrades in the effective build.
6. JUnit Jupiter 5.10.2 is in `test` scope and is not packaged into the main JAR.
7. `failIfNoTests=true` blocks a build from passing if no tests are discovered in this small project.
8. `project.build.outputTimestamp` is fixed to a **valid UTC timestamp**, keeping supporting reproducible archive plugins from inserting the current build time into ZIP entries.

**Do not use `2024-01-01T00:00:00Z` as a real release date.** It is a fixed placeholder for the demo. In a release pipeline, projects can set the timestamp from a Git commit or release metadata using a deterministic rule, then commit/lock that value.

### 7.1. Why Is `outputTimestamp` Needed?

ZIP/JAR files store timestamp metadata on every entry. Even when `.class` files match, two packaging runs using the current wall clock can produce JARs differing in bytes. Maven JAR Plugin 3.4.2 supports `project.build.outputTimestamp` to control archive entry timestamps.

However, this property **does not magically fix every output**. If a plugin generates JSON containing a username, hostname, absolute path, dynamic timestamp, or unstable ordering, the JAR will still differ. Locate the plugin/file causing the difference and fix it at the source.

Per current Maven documentation, Maven **3.10.0 onward** and certain Maven 4 milestones support Reproducible Builds mode by default in core/super POM. This lesson intentionally pins **Maven 3.9.9** and declares the property explicitly rather than relying on default behavior of other Maven lines.

## 8. Java Source: Deterministic Computation and Resource

File `src/main/java/demo/rebuild/BuildMessage.java`:

```java
package demo.rebuild;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class BuildMessage {
    private BuildMessage() {
    }

    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }

    public static String banner() {
        try (InputStream stream = BuildMessage.class
                .getResourceAsStream("/demo/rebuild/banner.txt")) {
            if (stream == null) {
                throw new IllegalStateException("Missing banner resource");
            }
            return new String(stream.readAllBytes(),
                    StandardCharsets.UTF_8).strip();
        } catch (IOException ex) {
            throw new IllegalStateException("Cannot read banner", ex);
        }
    }

    public static String message() {
        return banner() + ": 2 + 3 = " + add(2, 3);
    }
}
```

Points related to reproducible builds:

- Code does not read `Instant.now()`, random numbers, hostname, or environment variables to produce build outputs.
- `Math.addExact` handles integer overflow consistently under Java semantics.
- `InputStream.readAllBytes()` and `String.strip()` are available in Java 17.
- The resource is read via the **classpath**, so it resides inside the JAR with no dependency on the source directory after packaging.
- UTF-8 is explicitly chosen to avoid differences due to default charsets.

File `src/main/java/demo/rebuild/Main.java`:

```java
package demo.rebuild;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(BuildMessage.message());
    }
}
```

File `src/main/resources/demo/rebuild/banner.txt` contains exactly one line (LF ending):

```text
BUILD_READY
```

With this code and resource, the stdout of `Main` alone is:

```text
BUILD_READY: 2 + 3 = 5
```

When comparing JAR bytes, Maven Resources Plugin copies the resource into the artifact. Keep resource line endings stable, because switching CRLF/LF changes JAR bytes even when `banner().strip()` returns the same string.

## 9. JUnit 5 Tests: Three Independent Checks

File `src/test/java/demo/rebuild/BuildMessageTest.java`:

```java
package demo.rebuild;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class BuildMessageTest {

    @Test
    void readsClasspathResource() {
        assertEquals("BUILD_READY", BuildMessage.banner());
    }

    @Test
    void calculatesDeterministicValue() {
        assertEquals(5, BuildMessage.add(2, 3));
    }

    @Test
    void refusesIntegerOverflow() {
        assertThrows(ArithmeticException.class,
                () -> BuildMessage.add(Integer.MAX_VALUE, 1));
    }
}
```

Surefire is expected to pick up **3 test methods** and report:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
```

This is an **expectation from the sample code**, not a log from a Maven build run inside this article. Because a plain JAR does not bundle JUnit, the runtime program does not need test libraries loaded.

Verify `target/surefire-reports/TEST-demo.rebuild.BuildMessageTest.xml` generated in the **new build**; do not treat an XML file from a prior checkout as proof current tests ran.

## 10. Normalizing Line Endings and File Tracking

Suggested `.gitattributes`:

```gitattributes
*.java text eol=lf
*.xml text eol=lf
*.txt text eol=lf
*.properties text eol=lf
mvnw text eol=lf
mvnw.cmd text eol=crlf
```

Git applies EOL rules when checking out tracked files, reducing Windows/Linux discrepancies. When changing `.gitattributes` in a repo that already has files, review how Git renormalizes file contents; do not create a commit modifying thousands of unrelated files.

**Note:** `.gitattributes` does not fix files generated by plugins at build time, nor does it control locale/timezone. It only governs source paths matched by its rules. `*.xml` here applies to `pom.xml`, not forcing JUnit-generated report XMLs to be byte-identical.

File `.gitignore`:

```gitignore
target/
.qa-m2-local/
```

Keep Maven Wrapper scripts/properties, POM, Java sources, and resources in Git. Never rely on a file excluded by `.gitignore` that scripts still read as an input.

## 11. Initial Reference Build

From the project directory after creating the POM, sources, and Maven Wrapper:

Linux/macOS:

```bash
./mvnw -version
java -version
./mvnw -B clean verify
```

Windows PowerShell:

```powershell
.\mvnw.cmd -version
java -version
.\mvnw.cmd -B clean verify
```

After a successful build, expect:

```text
target/classes/demo/rebuild/BuildMessage.class
target/classes/demo/rebuild/Main.class
target/classes/demo/rebuild/banner.txt
target/rebuild-check-1.0.0.jar
target/surefire-reports/TEST-demo.rebuild.BuildMessageTest.xml
```

Both Java commands below work once `target` is built:

```bash
java -cp target/classes demo.rebuild.Main
java -cp target/rebuild-check-1.0.0.jar demo.rebuild.Main
```

**Stdout of each Java command:**

```text
BUILD_READY: 2 + 3 = 5
```

The second command runs **classes and resources inside the packaged JAR** rather than `target/classes`. Do not use `java -jar` since the manifest does not declare `Main-Class` in this example. A library JAR can be executed with `java -cp ... FullClassName` without being an executable JAR.

Inspect archive entries:

```bash
jar tf target/rebuild-check-1.0.0.jar
```

Look for both classes and `demo/rebuild/banner.txt`, alongside normal Maven metadata/manifest. **Do not require `jar tf` output to contain only three lines** since the archive may contain `META-INF` and other metadata files.

## 12. Locking a Git Commit as the Single Source

After creating the Maven Wrapper and files from Sections 6–10, commit this state as the **input**:

```bash
git status --porcelain
git add pom.xml src .gitattributes .gitignore \
    mvnw mvnw.cmd .mvn/wrapper/maven-wrapper.properties
git commit -m "Add reproducible Maven build example"
git status --porcelain
git rev-parse HEAD
```

`git commit` requires an initialized repository and configured Git identity. If the project already resides in an existing Git repo, do not rerun `git init`. **Do not force a commit** while unrelated changes exist or when the project requires review/approval; this is a practice step executed by the reader.

After committing, `git status --porcelain` is expected to print nothing if no visible untracked changes remain. Build output `target/` is ignored so it is excluded from the commit.

**Rule:** editing sources after a commit while still citing the old commit SHA makes an invalid measurement. Both checkouts must use the **exact same commit**, with external inputs locked separately.

### 12.1. If Using Git Submodules or LFS

Real projects may include dependencies brought in via Git submodules/LFS. On a clean checkout:

- Submodule commit pointers must be pinned and checked out accurately.
- LFS objects must be fetched at the right version; pointer files do not replace required binaries.
- Builds must not require secrets/config files unsupplied by CI.
- Generated code or binaries from another repository need verified versions/hashes.

The sample Java project **has no** submodules/LFS. These requirements extend the pattern to real-world projects.

## 13. Practicing Two Checkouts and Two Maven Caches on Linux/macOS

This scenario runs from the **Git repository root of `rebuild-check`** after committing. It creates two clones in a temporary directory, each using a separate local Maven repository and wrapper home.

```bash
SOURCE="$(pwd -P)"
COMMIT="$(git rev-parse HEAD)"
BASE="$(mktemp -d)"

git clone --no-local "$SOURCE" "$BASE/checkout-a"
git clone --no-local "$SOURCE" "$BASE/checkout-b"

git -C "$BASE/checkout-a" checkout --detach "$COMMIT"
git -C "$BASE/checkout-b" checkout --detach "$COMMIT"

mkdir -p "$BASE/home-a" "$BASE/home-b"

cat > "$BASE/settings.xml" <<'XML'
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
</settings>
XML

(
    cd "$BASE/checkout-a"
    HOME="$BASE/home-a" MAVEN_USER_HOME="$BASE/home-a/.m2" \
    ./mvnw -B -s "$BASE/settings.xml" \
        "-Dmaven.repo.local=$BASE/cache-a" clean verify
)

(
    cd "$BASE/checkout-b"
    HOME="$BASE/home-b" MAVEN_USER_HOME="$BASE/home-b/.m2" \
    ./mvnw -B -s "$BASE/settings.xml" \
        "-Dmaven.repo.local=$BASE/cache-b" clean verify
)

A="$BASE/checkout-a/target/rebuild-check-1.0.0.jar"
B="$BASE/checkout-b/target/rebuild-check-1.0.0.jar"

if cmp -s "$A" "$B"; then
    printf 'BITWISE_MATCH\n'
else
    printf 'BITWISE_MISMATCH\n'
    exit 1
fi
```

**Before running on a real machine**, ensure Maven Wrapper has Unix execute permissions, the Git source contains the commit, artifact/plugin repositories are reachable, and JDK 17 satisfies Enforcer. The script uses `git clone --no-local` to avoid local hardlink/object optimizations, though it still runs on **the same host**.

The two clones have separate paths:

- `checkout-a` and `checkout-b`.
- Wrapper bases `home-a/.m2` and `home-b/.m2`.
- Local Maven artifact caches `cache-a` and `cache-b`.
- The same minimal settings file containing no custom mirrors/profiles.
- The same commit SHA, Maven 3.9.9 via Wrapper, and host JDK 17.

A separate `settings.xml` isolates **user Maven settings** when passed via `-s`. It does not strip all environment variables, JVM extensions, or corporate network policies; see Section 16.

### 13.1. Expected Output and Limitations

When dependencies/plugins download, tests pass, and JARs build deterministically, the final expected line is:

```text
BITWISE_MATCH
```

On mismatch, the script prints `BITWISE_MISMATCH` and exits with code 1. **Never edit/disable hash comparison to report a pass.**

Even if the two JARs match byte-for-byte, this scenario only proves reproducibility across **two clones/caches on the same host and JDK**. To claim third-party independent buildability, also test different OS/user/JDK/containers as described in Section 18.

### 13.2. SHA-256 Hashes

On Linux:

```bash
sha256sum "$A" "$B"
```

On macOS typically:

```bash
shasum -a 256 "$A" "$B"
```

The two paths differ, yet SHA-256 hashes must match if JAR bytes match. `cmp -s` returns exit code 0 when bytes are equal; thus **direct byte comparison** plus hashes supports auditing.

Do not compare file size alone: two JARs with the same byte count can still differ in metadata/contents.

### 13.3. Blocking False Passes When Clone/Build Fails

The shell script above illustrates steps clearly, whereas real CI should enable fail-fast so Git/Maven errors are not masked by later steps. In Bash, add at the top of a real CI script:

```bash
set -euo pipefail
```

With `set -e`, nonzero exits from `git clone`, `checkout`, or `mvn verify` stop the pipeline. For temporary directories created, never run `rm -rf` on an unverified path variable. Rely on CI workspace cleanup or verify paths fall strictly under the scoped temp folder.

## 14. Equivalent Practice on Windows PowerShell

The following steps use Windows PowerShell with a fresh GUID-based directory to avoid colliding with prior caches. Run from the `rebuild-check` Git repository root:

```powershell
$source = (Get-Location).Path
$commit = (git rev-parse HEAD).Trim()
$base = Join-Path $env:TEMP ('mvn-rebuild-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $base | Out-Null

$a = Join-Path $base 'checkout-a'
$b = Join-Path $base 'checkout-b'
$settings = Join-Path $base 'settings.xml'

git clone --no-local "$source" "$a"
if ($LASTEXITCODE -ne 0) { throw 'Git clone A failed' }
git clone --no-local "$source" "$b"
if ($LASTEXITCODE -ne 0) { throw 'Git clone B failed' }

git -C "$a" checkout --detach "$commit"
if ($LASTEXITCODE -ne 0) { throw 'Checkout A failed' }
git -C "$b" checkout --detach "$commit"
if ($LASTEXITCODE -ne 0) { throw 'Checkout B failed' }

@'
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
</settings>
'@ | Set-Content -LiteralPath $settings -Encoding UTF8

$oldWrapperHome = $env:MAVEN_USER_HOME

try {
    $env:MAVEN_USER_HOME = Join-Path $base 'home-a'
    Push-Location $a
    try {
        .\mvnw.cmd -B -s "$settings" `
            "-Dmaven.repo.local=$base\cache-a" clean verify
        if ($LASTEXITCODE -ne 0) { throw 'Build A failed' }
    } finally { Pop-Location }

    $env:MAVEN_USER_HOME = Join-Path $base 'home-b'
    Push-Location $b
    try {
        .\mvnw.cmd -B -s "$settings" `
            "-Dmaven.repo.local=$base\cache-b" clean verify
        if ($LASTEXITCODE -ne 0) { throw 'Build B failed' }
    } finally { Pop-Location }
}
finally {
    $env:MAVEN_USER_HOME = $oldWrapperHome
}

$jarA = Join-Path $a 'target\rebuild-check-1.0.0.jar'
$jarB = Join-Path $b 'target\rebuild-check-1.0.0.jar'

$hashA = (Get-FileHash -LiteralPath $jarA -Algorithm SHA256).Hash
$hashB = (Get-FileHash -LiteralPath $jarB -Algorithm SHA256).Hash

if ($hashA -eq $hashB) {
    Write-Output 'BITWISE_MATCH'
} else {
    throw 'BITWISE_MISMATCH'
}
```

`Get-FileHash -Algorithm SHA256` computes the file hash. When matching, the comparison branch alone outputs `BITWISE_MATCH`. Maven/Git still emit their own logs; do not treat them as stdout from the hash check alone.

In PowerShell, line-continuation backticks must sit at the very end of the line with **no trailing whitespace**. `Push-Location`/`Pop-Location` ensures Maven Wrapper locates the project in the corresponding checkout. `MAVEN_USER_HOME` mainly controls the Wrapper distribution location; `-s` and `-Dmaven.repo.local` are still needed to isolate Maven settings/caches.

**Never blindly run recursive deletes on `$base`.** Only clean directories actually created by the script and verified under a valid temp location.

## 15. What to Compare and How to Read Results

The example project builds the main JAR:

```text
target/rebuild-check-1.0.0.jar
```

What can be compared:

1. **Byte identity of the main JAR:** `cmp -s`, `sha256sum`, or `Get-FileHash`.
2. **Archive entries:** `jar tf` or ZIP tools to inspect classes/resources/manifest.
3. **Java behavior:** run `java -cp <jar> demo.rebuild.Main` in both environments and compare stdout.
4. **Tests:** read Surefire XML from the exact run; all three tests must pass.
5. **Metadata:** Maven POM version, plugin versions, and effective dependency tree.
6. **Published artifact:** when testing a release, compare the rebuilt JAR against the JAR downloaded from staging/release repository.

With identical source, toolchain, and pinned output timestamp, **JAR bytes are expected to match**. This expectation must be **measured**, not inferred from POM config alone.

### 15.1. JAR Hashes Differ While the Application Runs Identically

Possible causes:

- Different ZIP entry timestamps.
- Manifest containing build date, username, or absolute directory.
- Filtered resource containing time/host/IP variables.
- Non-deterministic file ordering inside the archive.
- Different Git EOLs causing `.txt`/scripts/resources to differ in bytes.
- Annotation processor/code generator producing outputs with random UUIDs/clocks.
- A plugin generating metadata from `git describe`, dirty status, or wall clock.
- Changed JDK vendor/patch or compiler options.
- Non-reproducible documentation/source JAR/javadoc/generation plugins.

Resolve by finding **the first differing entry**, not manually overriding expected hashes.

### 15.2. Artifact Hashes Match Yet Tests Fail

The main JAR might build identically while CI tests rely on changing external data, different timezones, or flaky tests. **Hash equality does not replace quality gates.**

Conversely, passing tests do not prove byte equality. Record **two separate results**: `TEST_QA` and `ARTIFACT_REPRODUCIBILITY`.

## 16. Hard-to-Control Environment Inputs

### 16.1. JDK and Maven Versions

Maven Wrapper pins Maven 3.9.9, and POM Enforcer requires Maven 3.9.9 and Java 17. However, two JDK 17 builds from different vendors/patches can still emit different outputs with certain tools. For strict requirements, use:

- A container image **pinned by digest** (not just tag `latest`).
- Documented JDK distribution/version.
- CI job logs of `java -version` and `./mvnw -version`.
- Pinned compiler flags and annotation processors.
- Identical OS/architecture, or cross-OS matrix verification per policy.

Maven Toolchains Plugin can select a JDK matching toolchain requirements, yet cannot download arbitrary JDKs automatically; `toolchains.xml` must be provided by CI. Enforcer only **validates conditions** rather than switching the Java runtime.

### 16.2. Maven Settings, Mirrors, and Profiles

`-s <settings.xml>` supplies reviewable user settings. `-Dmaven.repo.local=<path>` isolates the local artifact cache. However, also consider:

- Global Maven settings from the distribution.
- `.mvn/maven.config`, `.mvn/jvm.config`, and project extensions.
- Corporate mirrors/repositories/proxies.
- Active profiles and Java/OS/file activation triggers.
- Maven repository credentials and secret injection.
- User JVM flags via `MAVEN_OPTS`/`JAVA_TOOL_OPTIONS`.
- Maven extensions loaded from the environment outside the repository.

If two machines share a POM yet a profile auto-activates by OS/Java version, they can build **two different products** unnoticed. Record effective POM, Maven/JDK versions, and profiles per audit requirements.

### 16.3. Non-Immutable Dependencies and Plugins

Avoid:

- Unmanaged or unlocked dependency version ranges.
- Legacy `LATEST`/`RELEASE` tokens.
- SNAPSHOT dependencies changing content over time.
- Unpinned plugin versions and differing plugin prefix resolution.
- Repositories permitting release artifact overwrites.
- Dynamic code generation fetched over the network without pinned sources/versions.

Even with a fresh cache, Maven can only reproduce if repositories serve **identical bytes** for each dependency/plugin or checksums are verified. Version pinning helps yet is insufficient if a repository permits mutable artifacts.

### 16.4. Offline Mode Pitfall

The command:

```bash
./mvnw -o clean verify
```

works only when **every** needed artifact/plugin is already in the local repository. With a completely empty cache, offline mode normally fails. That is a **dependency availability** error, not proof that the build is irreproducible.

You can pre-populate a cache using Maven Dependency Plugin `go-offline` for network-restricted environments, though this goal does not guarantee every artifact needed by dynamic plugin executions is cached. Test **the project's actual lifecycle** in an offline job before claiming offline support.

## 17. Maven Artifact Plugin: Automated Reproducible Build Checks

Apache Maven provides **Maven Artifact Plugin** to check plugins involved in reproducibility and compare build outputs against a reference artifact:

```bash
./mvnw -B \
    org.apache.maven.plugins:maven-artifact-plugin:3.7.0:check-buildplan
```

Goal `check-buildplan` warns about plugin versions with known reproducible build issues. It **does not** prove every dynamic resource/template or external input is stable.

A quick test in the **same checkout and local repository**:

```bash
./mvnw -B clean install
./mvnw -B clean verify \
    org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
```

Per the Maven reproducible builds guide, `compare` compares current outputs against an installed/downloaded reference artifact. Results/diagnostics can be written to `.buildcompare` per plugin config.

**Important:** this is a **local smoke test of reproducibility**, not proof of an independent environment because the second run shares OS, username, JDK, repository/cache, and filesystem location. Use it to catch timestamps/dynamic data early, then still run **two clean checkouts and isolated environments**.

When checking an already-published artifact, see `reference.repo` in Maven Artifact Plugin documentation. Do not `install` or `deploy` over a production release artifact just to create a reference.

## 18. From Two Checkouts on One Host to a Truly Independent Environment

Two clones and separate caches catch hidden dependencies on `target`, local artifacts, untracked sources, and certain cache contaminations. However, they still **share**:

- Kernel/OS, CPU architecture, default locale/timezone.
- Java binary/JDK installation.
- Network, DNS, corporate proxy/mirror.
- Certain environment variables and global Maven settings.
- Filesystem permissions and workspace mounts.

To raise assurance, run two build jobs on **two independent containers/VMs/runners** sharing no Maven local caches, pin container images, and enforce identical commit SHAs.

A CI model:

```text
                  Fixed Git commit SHA
                           |
             +-------------+-------------+
             |                           |
             v                           v
       Runner A                     Runner B
  clean checkout, cache A      clean checkout, cache B
  Maven Wrapper/JDK17          Maven Wrapper/JDK17
  clean verify                 clean verify
             |                           |
             v                           v
      rebuild-check.jar           rebuild-check.jar
             |                           |
             +------------+--------------+
                          |
                          v
                 compare SHA-256 / bytes
                          |
                          v
               Tests PASS + Hash MATCH?
                          |
                +---------+--------+
                |                  |
               YES                 NO
                |                  |
                v                  v
          Accept QA          Block release, diff
```

Distinguish **reproducible across two controlled environments** from **reproducible across all OSes/JDKs**. A project may commit to reproducibility on the same container digest and JDK distribution without committing to bitwise equality across Windows/Linux. Match the test matrix to the release contract.

## 19. Using `diffoscope` When Checksums Differ

If JARs differ, the next step is identifying **which file/entry/byte differs**. Use a ZIP archive comparison tool or `diffoscope` (if preinstalled in CI). Do not guess fixes blindly.

Workflow:

1. Save both artifacts so subsequent builds do not overwrite them.
2. Record SHA-256, file sizes, and Git commit SHA.
3. List contents using `jar tf`.
4. Inspect manifest, `.class`, Maven metadata, and resources entry by entry.
5. Compare timestamps/entry order, resource line endings, and generated files.
6. If `.class` differs, check JDK/compiler versions and bytecode generation.
7. If resources differ, check EOL, locale, filtering, and environment variables.
8. If only archive metadata differs, check `project.build.outputTimestamp` and JAR/archiver plugin versions.
9. Fix **the exact source of nondeterminism**, then retest using a clean checkout and fresh cache.
10. Save diagnosis and new hash results in CI.

Merely rewriting file timestamps **after the build** with a ZIP-patching script is not a good fix if the source plugin still emits non-deterministic data; fixing the build mechanism where artifacts are produced is better.

## 20. Minimal CI Pipeline and Acceptance Criteria

A pipeline needs two independent gate groups:

| Gate | Evidence Data | Sample Project Criterion |
| --- | --- | --- |
| Git source | Commit SHA and checkout status | Same SHA across both jobs |
| Maven version | `./mvnw -version` | Maven 3.9.9 |
| Java | `java -version`, Enforcer | Java 17 |
| Build | Exit code of `clean verify` | Both jobs PASS |
| Test discovery | Surefire XML | Each job exactly 3 tests |
| Test quality | failures/errors/skipped | All equal 0 |
| Artifact path | Main JAR file | `rebuild-check-1.0.0.jar` |
| Artifact bytes | SHA-256/`cmp` | Equal hashes/bytes |
| Runtime smoke | `java -cp <jar> demo.rebuild.Main` | `BUILD_READY: 2 + 3 = 5` |
| Cache isolation | Maven local repository paths | Two caches unshared |
| Environment | JDK/container/settings/profiles | Reproducible and recorded |
| Provenance | Commit + hash + toolchain | Matches release candidate |

**Expected outcomes from sample code** are not logs executed in this environment. In real CI, if one build fails, never fake a hash PASS using an old workspace artifact. Also preserve existing evidence; archive logs/test XMLs with proper permissions.

### 20.1. Published Build vs. Rebuild

There are two comparison modes:

- **Two independent rebuilds of the same commit:** verifies whether the build is deterministic in controlled environments.
- **Rebuild vs. published artifact:** verifies the release matches the declared source/recipe.

The second mode requires fetching the **actual published artifact** from staging/repository, verifying signatures/checksums/provenance, and comparing against the rebuilt JAR. Do not compare only two `target/` outputs in the same workspace.

A good release pipeline promotes **the exact QA-tested candidate artifact**, avoiding rebuilding and silently publishing a byte-different JAR.

## 21. Changes That Break Reproducibility

### 21.1. Adding a Runtime Timestamp to a Filtered Resource

Using Maven resource filtering to inject a wall-clock `build.time` into a file makes the JAR change every hour. Logic unit tests may still pass, while SHA-256 differs.

Fix: if time metadata is needed, choose a **fixed timestamp per release/commit policy**, or place dynamic build environment info in a manifest outside the defined reproducible artifact.

### 21.2. Using SNAPSHOT Libraries for Plugins/Codegen

A SNAPSHOT at the same coordinates can return new bytes later. Even with unchanged Git sources, a new machine downloads a different artifact and produces different outputs. Pin immutable releases, check checksums, and control repositories.

### 21.3. Building from a Dirty Working Tree

With uncommitted source edits, build A uses those edits while Git clone B does not. That is not a Maven bug; it is **two different source inputs**. `git status --porcelain` and commit pinning prevent this.

### 21.4. Unnoticed Java Version Drift

`maven.compiler.release=17` constrains API/bytecode targets, yet does not force compiler implementations from two different JDK vendors/patches to emit identical bytes everywhere. Pin toolchains and inspect actual compiler/runtime versions. A Java 17 app can run on newer Java, yet that does not guarantee bitwise-identical rebuilt artifacts.

### 21.5. Different Compile/Test Plugins

Changing Maven Compiler/Surefire/JAR plugins can alter generated metadata, test execution, or archive ordering. Build reproducibility requires pinning **plugin versions as well**, not just dependencies.

### 21.6. Offline Environment

A fresh checkout without cached Maven distribution/dependencies will not build with `-o`. To test offline, **prepare a verified cache** and run offline in an independent environment; do not call that "fresh network resolution".

### 21.7. Generated Code Fetched from External APIs

If a build downloads OpenAPI schemas, Protobuf definitions, or data from a server without version/hash pins, the source commit cannot uniquely determine output. Vendor/pin schemas and generator versions, or record checksums of external inputs.

### 21.8. Line Ending Changes on Checkout

Git/OS can produce CRLF resources on Windows and LF on Linux. `.gitattributes` with `eol=lf` reduces input differences; verify resource data packaged from the exact checkout.

## 22. Troubleshooting by Symptom

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Clean clone lacks `mvnw` | Wrapper scripts uncommitted | Commit `.mvn/wrapper`, `mvnw`, `mvnw.cmd` |
| `Permission denied: ./mvnw` | Missing Unix executable bit | Fix file mode/commit or invoke appropriate shell |
| Wrapper fails to download Maven | Proxy/network/certificate/URL/checksum | Check wrapper properties and trusted mirror |
| Wrong Maven version during build | Global `mvn` used instead of Wrapper | Call `./mvnw`, check `-version` |
| Enforcer fails Java version | Wrong `JAVA_HOME`/JDK major selected | Select policy-compliant JDK 17 |
| `Non-resolvable parent POM` | Parent unpublished/outside checkout | Pin parent GAV/repository, build proper reactor |
| Dependency not found in clean cache | Library/plugin missing from allowed repos | Check settings/mirror/GAV; do not hack local cache |
| Local build passes yet clean clone fails | Missing untracked/ignored file or local artifact | Inspect Git-tracked inputs and source repository |
| Test count is 0 | Wrong test naming/provider/skip flags | Check Surefire config, `failIfNoTests`, read XML |
| Maven `-o` fails with empty cache | Dependencies/plugins not yet downloaded | Pre-populate cache; test online cleanly first |
| Hash differs despite passing tests | ZIP timestamps/generated metadata/EOL | `outputTimestamp`, archive diff, plugin versions |
| Hash matches yet tests fail | Tests use external/time-dependent data | Separate quality gate and reproducibility gate |
| Windows/Linux artifacts differ | EOL/locale/JDK/plugin/OS differences | `.gitattributes`, env matrix, diff entries |
| `.class` bytes differ | Compiler patch/vendor/options/codegen differ | Pin JDK image/compiler/toolchains |
| Manifest differs | Plugin adds build time/user/git dirty flag | Fix plugin configuration and inputs |
| Resource inside JAR differs | Filtering/line ending/encoding | Pin UTF-8, remove dynamic values |
| Run A passes, Run B fetches different artifact | SNAPSHOT or mutable remote repo | Pin releases/immutable sources and checksums |
| `cmp` not installed on Windows | Using POSIX command in PowerShell | Use `Get-FileHash -Algorithm SHA256` |
| `java -jar` reports missing `Main-Class` | Sample JAR is not an executable JAR | Run `java -cp <jar> demo.rebuild.Main` |
| Maven Wrapper shares cache | `MAVEN_USER_HOME` not separated | Set distinct wrapper home per run |
| Maven Resolver shares cache | `maven.repo.local` not passed | Specify separate repo path and verify logs |
| User Maven settings alter output | Profiles/mirrors/credentials outside Git | Pass separate `-s`, document effective settings policy |
| CI artifact hash differs from staging | Pipeline rebuilt/transformed after QA | Promote verified candidate or compare binaries |
| A module is skipped | Upstream failure/selection | Never treat `SKIPPED` as `PASS` |
| Hashing attempted before build finishes | Stale/missing file in workspace | Fail fast, verify exit code/artifact existence |

## 23. Self-Check Questions

**1. Is `mvn clean verify` on an old working tree equivalent to a clean checkout?**

No. `clean` removes build outputs; it does not revert uncommitted source changes, the local Maven repository, or the environment.

**2. Can Maven Wrapper pin the JDK?**

No. The Wrapper primarily pins the Maven distribution; the JDK is selected via CI/container/toolchains/`JAVA_HOME` and can be enforced with Enforcer.

**3. Must two JARs printing identical output have identical SHA-256s?**

No. Archive timestamps, manifest, resource bytes, or file order can differ while behavior stays identical.

**4. Why use two Maven local caches?**

To reduce the chance a build silently succeeds thanks to artifacts/plugins already installed or cached on the author's machine, and to test dependency resolution in a cleaner environment.

**5. Why use `project.build.outputTimestamp`?**

So supporting archive plugins can emit stable ZIP/JAR time metadata instead of using current build times.

**6. Are two clones on the same host enough to claim independent-party reproducibility?**

No. They still share JDK/OS/network and many environment variables. Testing in truly independent environments/runners and comparing against the published artifact are needed when that claim is required.

**7. Should a SNAPSHOT dependency be used in a reproducible release?**

Avoid unless mechanisms pin exact bytes/provenance; SNAPSHOTs can change even when POM/source stay unchanged.

**8. Why inspect Surefire XML?**

To confirm tests were actually discovered and executed; `BUILD SUCCESS` with `0 failures` yet `0 tests` is untrustworthy.

**9. What command runs `target/rebuild-check-1.0.0.jar`?**

`java -cp target/rebuild-check-1.0.0.jar demo.rebuild.Main`, since there is no `Main-Class` in the manifest.

**10. If a two-run hash differs, what is the next step?**

Save both JARs, compare archive entries/manifest/resources/bytecode, locate differing timestamps, EOLs, plugins/JDK/env, fix the exact input, and retest from a clean checkout.

## 24. Handover Checklist

- [ ] Source commit SHA accurately recorded, with no dirty/untracked files as inputs?
- [ ] Maven Wrapper scripts/properties committed and Maven version pinned?
- [ ] JDK vendor/version/major and Compiler release have a clear policy?
- [ ] Critical Maven plugins and dependency versions pinned?
- [ ] `project.build.outputTimestamp`/reproducible archive mode valid?
- [ ] Source encoding/line endings and resource inputs controllable?
- [ ] Git submodules/LFS/codegen/external inputs pinned if present?
- [ ] At least one clean checkout builds successfully without relying on IDE state?
- [ ] Two checkouts or two independent CI runners with isolated local Maven caches?
- [ ] User settings, global settings, active profiles, and env vars controlled or documented?
- [ ] Each `clean verify` job has a successful exit code and fresh Surefire XML?
- [ ] No `FAIL`/`ERROR`/`SKIPPED` miscounted as `PASS`?
- [ ] Main JAR has exact GAV/version and contains expected classes/resources?
- [ ] Runtime smoke test prints exact stdout using the packaged JAR?
- [ ] Bytes or SHA-256 of corresponding JARs compared?
- [ ] On hash mismatch, archive diff and root cause identified rather than overwriting expected hash?
- [ ] Where release verification is required, compared against the actual published/staged binary?
- [ ] Build provenance recorded: commit, Maven/JDK, POM/plugins, checksums, and environment?
- [ ] No secrets, repository credentials, or sensitive info exposed in logs/artifacts?
- [ ] Rollback/cache cleanup policy in place and only QA-passed artifacts promoted?

**Conclusion:** For a Maven build to be trustworthy, you need a **clean source checkout at a fixed commit** and a **reproducible environment**: Wrapper, JDK, plugin/dependency versions, repositories/settings, resource encodings, and output timestamps. Rebuilding in two isolated checkouts/caches exposes many hidden dependencies; comparing JAR bytes/SHA-256 catches nondeterminism that unit tests miss. For strict reproducibility claims, add checks in truly independent environments and compare against the published artifact rather than relying on `mvn clean` on the author's machine.

### Official References

- [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html)
- [Apache Maven Wrapper — Usage](https://maven.apache.org/tools/wrapper/)
- [Apache Maven Wrapper Plugin — wrapper:wrapper](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/wrapper-mojo.html)
- [Apache Maven Artifact Plugin — Plugin Info](https://maven.apache.org/plugins/maven-artifact-plugin/plugin-info.html)
- [Apache Maven Artifact Plugin — artifact:compare](https://maven.apache.org/plugins/maven-artifact-plugin/compare-mojo.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven JAR Plugin — Usage](https://maven.apache.org/plugins/maven-jar-plugin/usage.html)
- [Apache Maven Enforcer — requireMavenVersion](https://maven.apache.org/enforcer/enforcer-rules/requireMavenVersion.html)
- [Apache Maven Enforcer — requireJavaVersion](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html)
- [Apache Maven Dependency Plugin — go-offline](https://maven.apache.org/plugins/maven-dependency-plugin/go-offline-mojo.html)
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
