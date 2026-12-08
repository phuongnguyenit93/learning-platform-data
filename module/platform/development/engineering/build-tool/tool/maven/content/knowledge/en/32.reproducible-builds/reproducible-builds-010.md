# Limitations of Comparing Only Two Builds on the Same Machine

## 1. What Does an Identical SHA-256 Result Prove?

Suppose you run `mvn clean package` twice in the same directory on your laptop, copy each JAR to a different name, compare SHA-256 hashes, and get the exact same digest. That is a **good** signal: those two specific builds produced identical bytes. However, the accurate conclusion is only **local repeatability PASS** (repeatable under current conditions), **not** a claim that someone else can independently reproduce the artifact from source.

According to official Apache Maven guidance, a reproducible build means that given **the same source, build environment, and build instructions**, an independent party can produce a **bit-for-bit identical** binary. Maven documentation warns that testing `mvn clean install` followed by `mvn clean verify artifact:compare` on the same machine **does not prove** third-party reproducibility: username, working directory, and environment leaks can still be embedded into the binary undetected across both builds.

### What Must Be Distinguished

~~~text
Run 1: /home/dev/project, user dev, Maven cache A -> app.jar A
Run 2: /home/dev/project, user dev, Maven cache A -> app.jar B
SHA256(A) == SHA256(B)
              |
              v
LOCAL REPEATABILITY: PASS
INDEPENDENT REPRODUCIBILITY: UNCHECKED

Run 3: /work/clean/project, user ci, Maven cache B -> app.jar C
SHA256(C) ? SHA256(published artifact)
              |
              v
Stronger evidence of independent reproducibility
~~~

Two local builds can catch timestamps changing from one run to the next, random identifiers, or unstable output ordering. They **cannot** catch factors held constant across both runs: absolute checkout path, home directory, username, Maven settings, local cache, compiler version, installed fonts, OS locale, or a compromised toolchain.

### Lesson Objectives

1. Distinguish repeatable, deterministic, reproducible, hermetic, verifiable, and secure builds.
2. Recognize which results are real evidence and which are merely local smoke tests.
3. Understand how build environment, paths, username, timezone, locale, cache, JDK, Maven plugins, and metadata affect JARs.
4. Use `project.build.outputTimestamp` within its true scope without treating it as the entire solution.
5. Run a complete Java 17 + Maven project that intentionally embeds `project.basedir` into a resource.
6. Observe same-directory PASS, different-directory FAIL, and then fix the root cause.
7. Use a Java 17 SHA-256 comparator with clear exit codes.
8. Apply `artifact:check-buildplan`, `artifact:compare`, `jar tf`, `diffoscope`, and independent builds.
9. Design a CI matrix, cache isolation, artifact-reference comparison, and release evidence.
10. Avoid confusing artifact reproducibility with software provenance or security.

## 2. Terminology: Why "Identical" Has Multiple Levels

### 2.1. Repeatability

The same operator executes the same recipe in a nearly unchanged environment, and results can be byte-identical. Two local runs in the same directory typically test this level. This level is useful, easy to run, and should be the first step.

### 2.2. Determinism

If all meaningful inputs are held identical, the algorithm/build steps produce identical output. A build can be deterministic **on one machine** while still embedding an absolute path; because the path is a hidden input, building from another directory yields different output. Do not equate determinism under a narrow input set with an outsider's ability to rebuild the artifact.

### 2.3. Reproducibility

An independent party can use the source, build instructions, and **defined** environment to recreate identical artifact bytes. The degree of independence matters: different checkout, different user, separate local Maven cache, independent runner/host, potentially a different verifying organization.

Not every arbitrary JDK/OS must produce identical bytes. If the contract requires JDK 17 on Linux and a separate native classifier for Windows, comparison follows the target output. However, environmental factors **not specified as required inputs**—such as username or checkout directory—should be eliminated or transparently documented.

### 2.4. Hermeticity

The build restricts access to undeclared inputs: no reading secrets from `user.home`, no fetching arbitrary mutable dependencies, and no reliance on undefined environments. Hermetic builds aid reproducibility, though they do not automatically fix unstable timestamps/races/ordering.

### 2.5. Verifiable Release

Another party takes the **actual published binary** along with source and build recipe, rebuilds, and verifies exact file matches. This is a stronger goal than running two builds before upload. If a staging JAR passed QA yet the release repository holds a different JAR, local-to-local comparison misses it.

### 2.6. Secure/Authentic Release

Identical SHA-256s do not prove the signer is the legitimate owner, the toolchain is uncompromised, the code is vulnerability-free, or dependencies contain no malware. A compromised compiler can emit the exact same malicious output on both runs on a single host. Reproducibility is only **one component** of supply-chain assurance, not a replacement for signatures, SBOMs, trusted provenance, and security reviews.

## 3. Why Can Two Same-Machine Runs Create False Confidence?

| Input or Condition | Path into Artifact | Same Machine, Same Directory | Stronger Check |
| --- | --- | --- | --- |
| `project.basedir` | Filtered resource, manifest, source generator | Path unchanged, hash may match | Check out in directory B |
| `user.name`, `user.home` | Generated metadata/config, debug symbols | User/home unchanged | Build as another OS user |
| Maven local repo `~/.m2` | Cached dependencies, plugins, metadata | Identical binary files | Fresh cache, verified downloads |
| JDK vendor/build | `javac` bytecode/Javadoc/tooling | Same compiler | Pin recipe and test vendor/patch per contract |
| Maven version | Plugin resolution/defaults, lifecycle | Same distribution | Pin Wrapper and verify version |
| Timezone | Generated time strings, formatted dates | Same `TZ` | Compare UTC and non-UTC cleanly |
| Locale / encoding | Sorting, character bytes, generated docs | Same settings | Vary locale; pin UTF-8 |
| OS/filesystem | CRLF vs. LF, path separators, permissions | Same host | Clean clone on Windows/Linux if supported |
| File iteration order | ZIP order, generated indices | Order may appear stable | Clean checkout and different filesystem |
| Current clock | ZIP entries, build timestamps | May be pinned by plugin | Check timestamp/resolution |
| Environment variables | `BUILD_NUMBER`, branch, hostname | Unchanged across runs | Intentionally inject differing values |
| SNAPSHOT/version range | Dynamic artifacts | Cache hides changes | Clean repository, pin versions |
| Dirty workspace | `target` files, untracked generated content | Both share similar state | Fresh Git clone, `git status` |
| Parallelism/races | Non-deterministic file ordering | May not vary across two runs | Multiple clean runners |
| Compromised toolchain | Modified compiler/plugin | Both use compromised tool | Trusted independent builder |

These are **conditional risk sources**, meaning not every Java project automatically suffers from all of them. For instance, Java classes normally do not embed absolute paths from `javac` alone, whereas a custom annotation processor, JAR manifest generator, or Maven resource filtering can insert paths into byte output.

### 3.1. Two Same-Machine Runs Do Not Vary Hidden Inputs

If a generator embeds `C:\Users\dev\repo` into a resource, two builds in that directory produce the same string. When the repository is cloned to `D:\agents\run42\repo`, the string changes. Two equal local hashes are completely consistent with **a build that is not yet portable/reproducible**.

### 3.2. `mvn clean` Does Not Reset the Environment

`clean` typically deletes `target` and files configured in Maven Clean Plugin; it does **not** clear the local Maven repo, user settings, env vars, system clock, compiler installation, tool caches outside `target`, or files written outside the build directory by custom plugins. Two `clean package` runs are not two independent machines.

### 3.3. Identical Output Does Not Mean Identical Source Provenance

If both runs rely on the same modified local checkout or an overwritten local plugin, they can still match. Release verification requires a specific source commit/tag, dependency/plugin binary integrity, trusted repositories, and comparing bytes of the **published artifact**.

## 4. Whole-JAR Hashing and How to Interpret Results

A JAR is a ZIP-based archive. SHA-256 checksums the **entire byte stream**, including entries, entry timestamps, headers, central directory, manifest, resources, compiled classes, and metadata.

Compute on Linux:

~~~bash
sha256sum target/my-lib-1.0.0.jar
~~~

On PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 target/my-lib-1.0.0.jar
~~~

If SHA-256s match, assuming a secure hash algorithm, the two files are with very high probability byte-identical. This does **not** guarantee:

- The published POM also matches.
- The main JAR you just compared is the file the publisher uploaded.
- Source/Javadoc/classifier artifacts match.
- GPG/PGP signatures and trust chains are valid.
- Sources/inputs match what was declared.
- The codebase is bug-free or vulnerability-free.
- An independent party can recreate the file.

Conversely, a differing SHA-256 might stem **solely from a ZIP entry timestamp**, yet that is still a **bit-for-bit mismatch**. You can check semantic equivalence separately, but never relax a byte-reproducible criterion to "still runs fine" and call it PASS.

### 4.1. Common Places Inside a JAR Where Differences Arise

- `META-INF/MANIFEST.MF` with Build-Jdk, custom build time, or implementation version.
- `META-INF/maven/.../pom.properties` and `pom.xml`.
- `git.properties`, `build-info.properties`, or filtered templates.
- Java classes generated by annotation processors.
- Resources from `src/main/resources` / source generators.
- ZIP entry timestamps, order, permissions, compression settings.
- Shaded/uber JARs or Spring Boot repackaged archives.

`jar tf file.jar` only lists paths; on mismatch, extract/compare content bytes and archive metadata to find the real cause.

## 5. How Does Maven Support Reproducible Builds?

### 5.1. `project.build.outputTimestamp`

In the POM:

~~~xml
<properties>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
~~~

Modern Maven archiving plugins such as Maven JAR Plugin use this property to fix timestamps on ZIP entries. The property accepts ISO 8601 timestamps or epoch seconds per goal/plugin. This is an important step so a JAR does not differ merely by running a minute later.

Current Maven docs note that in Maven 3.10+ and Maven 4, reproducible mode is supported/defaulted under recent changes; **regardless of version, still inspect actual plugins and outputs** rather than assuming Maven automatically fixes every generator.

Fixing ZIP timestamps does **not** automatically:
- strip `project.basedir` from a filtered resource;
- replace `System.currentTimeMillis()` or `Instant.now()` in code generators;
- pin SNAPSHOT dependencies/version ranges;
- control random UUIDs;
- stabilize file ordering from custom plugins;
- guarantee Java 17 and Java 21 compilers emit identical bytecode;
- verify that the published artifact matches the local one.

### 5.2. `SOURCE_DATE_EPOCH` Helps Yet Is No Silver Bullet

`SOURCE_DATE_EPOCH` is a reproducible-builds ecosystem convention defining a timestamp from source/release rather than wall clock. In Maven, check the documentation of **the plugin you use** to see whether it reads via `project.build.outputTimestamp` or another property. Do not assume core Maven or every Maven plugin automatically reads and normalizes all timestamps/resource contents from the env var.

### 5.3. Maven Artifact Plugin: Checking the Build Plan

Command recommended by Maven docs:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-artifact-plugin:3.7.0:check-buildplan
~~~

Goal `artifact:check-buildplan` checks plugins in the execution plan for **known reproducibility issues** using a database/plugin rules. It can warn about an unsuitable plugin version. However, it **does not know** whether your resource template intentionally embeds an absolute path. Never report reproducibility PASS just because `check-buildplan` passed.

### 5.4. Maven Artifact Plugin: `compare`

Local workflow from Maven docs:

~~~bash
mvn -B -ntp clean install
mvn -B -ntp clean verify org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
~~~

`artifact:compare` compares current build outputs against an `install`ed or remote-repository reference, reporting diffs and generating `.buildcompare`. This is a good local baseline test, yet Apache Maven explicitly warns: identical username/current directory can still mask environment leaks.

Depending on use case, the goal offers `-Dreference.repo=...` with repo ID/URL/`id::url` to reference a staging/remote repository. When checking remote, ensure the reference file is the actual **release candidate/published artifact** rather than an overwritten local copy.

### 5.5. `buildinfo`, `describe-build-output`, and `diffoscope`

`maven-artifact-plugin` provides `artifact:describe-build-output` and `artifact:buildinfo`; the current plugin site marks `buildinfo` deprecated/internal format, preferring `describe-build-output` or `compare` as needed. On mismatch, use `diffoscope` (a separate tool not bundled with JDK/Maven) to analyze ZIP, manifests, class bytes, and resource differences.

~~~bash
diffoscope --html difference-report.html jar-a.jar jar-b.jar
~~~

The tool does not replace understanding **which input** caused the divergence and fixing it in the plugin/source producing the output.

## 6. Runnable Java 17 Lab: Same Path PASS, Different Path FAIL

This experiment **intentionally** injects the absolute checkout path into a text resource via Maven Resources Plugin `filtering=true`. Two runs in the same path can produce identical JARs; cloning the project to another path inserts a different string, even though Java code and `outputTimestamp` are unchanged.

### 6.1. Structure

~~~text
repro-local/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/dev/repro/ReproApp.java
│   │   └── resources-filtered/build-origin.txt
│   └── test/
│       └── java/dev/repro/ReproAppTest.java
└── tools/
    └── CompareArchives.java
~~~

Requires JDK 17+, Maven 3.9.x, and Maven Central or a mirror able to download plugins and JUnit. No repository manager, database, Docker, or publishing account needed. Documented outputs are **expectations when running the lab cleanly**, not claims of execution on the reader's machine.

### 6.2. Complete POM

Create `repro-local/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>repro-local</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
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
        <resources>
            <resource>
                <directory>src/main/resources-filtered</directory>
                <filtering>true</filtering>
                <includes>
                    <include>build-origin.txt</include>
                </includes>
            </resource>
        </resources>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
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
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Versions are pinned to reduce toolchain variance. `project.build.outputTimestamp` is fixed. `resources` filters only a **text file**; never filter binaries/JARs/PNGs, as filtering can corrupt bytes. **The cause of non-reproducibility is intentionally placed in `build-origin.txt`**, not in the Java code.

### 6.3. Java Application

Create `src/main/java/dev/repro/ReproApp.java`:

~~~java
package dev.repro;

public final class ReproApp {
    private ReproApp() {
    }

    public static String message() {
        return "REPRO LAB OK";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

### 6.4. JUnit 5 Tests

Create `src/test/java/dev/repro/ReproAppTest.java`:

~~~java
package dev.repro;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class ReproAppTest {

    @Test
    void messageIsStable() {
        assertEquals("REPRO LAB OK", ReproApp.message());
    }

    @Test
    void resourceIsPackaged() throws IOException {
        try (InputStream in = ReproApp.class
                .getResourceAsStream("/build-origin.txt")) {
            assertNotNull(in);
            String content = new String(in.readAllBytes(),
                    StandardCharsets.UTF_8);
            assertTrue(content.startsWith("checkout="));
        }
    }
}
~~~

The tests only prove code and resource exist. They do not compare **byte contents of two JARs from different checkouts**. Hence JUnit can PASS even when the build is not reproducible.

### 6.5. Resource with a Hidden Input

Create `src/main/resources-filtered/build-origin.txt`:

~~~properties
checkout=${project.basedir}
~~~

Maven Resources Plugin replaces the `${project.basedir}` placeholder with the absolute basedir during filtering. For instance, if source sits at `/home/alice/projects/repro-local`, inside the JAR it holds:

~~~text
checkout=/home/alice/projects/repro-local
~~~

If copied to `/workspace/ci/repro-local-alt`:

~~~text
checkout=/workspace/ci/repro-local-alt
~~~

**These are illustrative paths**; real output uses the runner's environment path. On Windows it might look like `C:\Users\alice\project`. The two JARs differ because of the text resource, **even though classes, POM, and ZIP timestamps are fixed**.

### 6.6. Building the App and Inspecting the JAR

From `repro-local`:

~~~bash
java -version
mvn -version
mvn -B -ntp clean package
java -cp target/classes dev.repro.ReproApp
jar tf target/repro-local-1.0.0.jar
~~~

Expected Maven test log:

~~~text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

Sole stdout from `ReproApp`:

~~~text
REPRO LAB OK
~~~

Entries to find in the JAR:

~~~text
dev/repro/ReproApp.class
build-origin.txt
META-INF/MANIFEST.MF
META-INF/maven/dev.example/repro-local/pom.xml
~~~

This list is not necessarily the entire archive; plugins may add directory entries and Maven metadata.

## 7. Java 17 Tool: Whole-File SHA-256 Reporting Exact Results

Create `tools/CompareArchives.java`:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;

public final class CompareArchives {
    private CompareArchives() {
    }

    private static byte[] hash(Path path) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream in = Files.newInputStream(path)) {
            byte[] buf = new byte[8192];
            int read;
            while ((read = in.read(buf)) != -1) {
                md.update(buf, 0, read);
            }
        }
        return md.digest();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println(
                    "Usage: CompareArchives <jar-a> <jar-b>");
            System.exit(2);
        }

        byte[] a = hash(Path.of(args[0]));
        byte[] b = hash(Path.of(args[1]));
        boolean same = Arrays.equals(a, b);

        System.out.println("A_SHA256="
                + HexFormat.of().formatHex(a));
        System.out.println("B_SHA256="
                + HexFormat.of().formatHex(b));
        System.out.println("IDENTICAL=" + same);

        if (!same) {
            System.exit(3);
        }
    }
}
~~~

The tool uses only JDK 17. It uses streaming hashing rather than loading the entire JAR into RAM. The two 64-hex-character SHA-256 lines vary with **actual bytes**; never fabricate literal digests. The final line is always `IDENTICAL=true` or `IDENTICAL=false`; exit code `3` on mismatch lets CI detect intentional failure.

### 7.1. Testing Twice in the Same Directory

Inside `repro-local` on Linux/macOS:

~~~bash
mvn -B -ntp clean package
cp target/repro-local-1.0.0.jar ../run-a.jar

mvn -B -ntp clean package
cp target/repro-local-1.0.0.jar ../run-b.jar

javac -d tools/classes tools/CompareArchives.java
java -cp tools/classes CompareArchives ../run-a.jar ../run-b.jar
~~~

When toolchain/plugins produce stable output, the **expected** final line is:

~~~text
IDENTICAL=true
~~~

The `checkout=...` value in JAR A and B **matches** because you did not change directories. This is **false confidence if concluding third-party reproducibility**; an absolute path leak still exists.

Windows PowerShell can use `Copy-Item` instead of `cp`; run the tool with `java -cp "tools\classes" CompareArchives "..\run-a.jar" "..\run-b.jar"`. Do not store the two snapshots inside `target` because the next `mvn clean` will delete them.

### 7.2. Testing a Different Directory with Identical Source

From the **parent directory** containing `repro-local`, create `repro-local-alt`:

~~~bash
cp -R repro-local repro-local-alt
(cd repro-local-alt && mvn -B -ntp clean package)

java -cp repro-local/tools/classes CompareArchives \
  repro-local/target/repro-local-1.0.0.jar \
  repro-local-alt/target/repro-local-1.0.0.jar
~~~

Note that `repro-local-alt` must be a **non-existent** directory to avoid nested copying or overwriting an existing project. `clean` in the copy wipes old build outputs. If the project is in Git, using **two clean clones of the same commit** at two paths is better.

**Expected** final line:

~~~text
IDENTICAL=false
~~~

The Java comparator exits `3`. This is a failure by design: Maven resource filtering embedded two different absolute paths.

Windows PowerShell, from the parent directory:

~~~powershell
Copy-Item -LiteralPath repro-local -Destination repro-local-alt -Recurse
Push-Location repro-local-alt
mvn -B -ntp clean package
Pop-Location
java -cp "repro-local\tools\classes" CompareArchives "repro-local\target\repro-local-1.0.0.jar" "repro-local-alt\target\repro-local-1.0.0.jar"
~~~

Do not delete active work data just to run an experiment; use a dedicated project copy or clean checkout.

### 7.3. Checking Root Cause Rather Than Guessing

On POSIX, from the parent directory:

~~~bash
mkdir -p inspect-a inspect-b
(cd inspect-a && jar xf ../repro-local/target/repro-local-1.0.0.jar build-origin.txt)
(cd inspect-b && jar xf ../repro-local-alt/target/repro-local-1.0.0.jar build-origin.txt)
diff -u inspect-a/build-origin.txt inspect-b/build-origin.txt
~~~

You will see `checkout=/.../repro-local` differs from `checkout=/.../repro-local-alt`. Meanwhile `ReproApp.class` normally matches. No Java logic changes are needed; resource filtering must be fixed.

### 7.4. Fixing So No Absolute Path Is Embedded

In **both** checkouts, replace `build-origin.txt` contents with the **same** stable text:

~~~properties
checkout=normalized
~~~

Then run `mvn -B -ntp clean package` in both directories and run the comparator. When other inputs stay fixed (same JDK/Maven/plugins/OS and source), the **expected** final line is:

~~~text
IDENTICAL=true
~~~

This shows you removed one hidden input and tested **path independence**. Still, do not elevate the conclusion to "reproducible everywhere": user, cache, host, and published binary checks are still needed.

### 7.5. When an Application Needs Real Paths

Instead of embedding absolute build paths into release JARs, usually:
- Read runtime paths from environment/config at runtime.
- Use relative paths or logical resource names.
- If debug symbols/code generators mandate paths, use **that specific tool's** options to normalize or document canonical paths in the build contract.
- Record build provenance in a separate attestation rather than the runtime binary.
- Careful: C/C++ compiler flags like `-fdebug-prefix-map` are not valid flags for `javac`.

## 8. Why Are Independent Caches and Defined Environments Needed?

### 8.1. Maven Local Repository Can Hide Mutable Data

The same `~/.m2/repository` can hold a SNAPSHOT version or an artifact downloaded in the past. Two runs use the same cached bytes and therefore match. Another runner might resolve a newer snapshot, a new dependency range, or different repository metadata.

Test a clean cache on an independent checkout:

~~~bash
mvn -B -ntp -Dmaven.repo.local=./.m2-isolated clean verify
~~~

This Maven repo lives inside the workspace and initially needs permission to download dependencies/plugins. However, a clean repo **does not prevent** dependency version drift if the POM uses SNAPSHOTs/version ranges. You still need to manage artifact versions and hashes, parent/BOM, `settings.xml`/mirrors, and plugin resolution.

### 8.2. Inputs to Lock or Record

A good release rebuild recipe documents:

| Info | What to Record |
| --- | --- |
| Source | Commit SHA/tag and dirty/clean state |
| Maven | Maven Wrapper/distribution version |
| Java | JDK distribution, version, `java -version` |
| Plugins | Effective plugin versions, lifecycle goals |
| Dependencies | Resolved coordinates, repositories, integrity |
| Build command | Profiles, properties, flags, test configuration |
| Platform | OS, architecture if artifact depends on them |
| Locale/TZ | `LANG`, timezone, or explicitly defined values |
| Workspace | Checkout path variation tests and path sanitization |
| Maven cache | Reused/isolated cache, downloaded artifacts |
| Artifact | GAV, JAR/POM/source/Javadoc hashes |
| Provenance | Build job, builder identity, environment document |

**Do not publish passwords/tokens/private keys** in public documentation. If metadata includes usernames/checkout paths, redact before posting public issues while keeping internal evidence under access control.

### 8.3. Is a Digest-Pinned Docker Image Enough?

Containers help by defining base image, JDK, Maven, and packages. Yet two runs sharing **the same image, shared cache/volume mount, or checkout path** can still miss hidden inputs. An image pinned by digest is better than tag `latest`, yet still requires verifying registry integrity, dependency sources, and an independent runner. If the shared image is compromised, both outputs can be compromised alike.

### 8.4. OS/JDK Differences: Expectations Must Match Contract

Maven docs note Windows and Unix can produce different newlines, and major JDK versions can affect bytecode. A Java-only library may target cross-OS byte equality; an artifact with native files needs separate classifiers. State clearly exactly what must match (main JAR, POM, ZIP metadata, native classifiers) and which environments are in scope.

Do not treat an intentional mismatch between native Linux and Windows classifiers as an unexplained failure; conversely, do not drop all cross-OS testing when advertising portability.

## 9. Multi-Layer Verification Matrix

| Run | Source | Directory | User/Host | Local Maven Repo | Toolchain | Goal |
| --- | --- | --- | --- | --- | --- | --- |
| A | Commit X | `/work/a` | Host A, user A | cache A | JDK/Maven baseline | Reference |
| B | Commit X | `/work/a` | Host A, user A | cache A | Same as A | Local repeatability |
| C | Commit X | `/tmp/checkout-b` | Host A, user A | cache A | Same as A | Build path leak |
| D | Commit X | `/opt/ci/c` | Host B, user B | isolated cache | Pinned per recipe | Independent rebuild |
| E | Commit X | `/workspace/d` | Host C/runner C | clean cache | Pinned per recipe | Independent infrastructure |
| F | Commit X | Different | Host D | isolated cache | OS/JDK variant if contract requires | Portability |
| G | Commit X | Different | Independent verifier | verified fetched deps | Published recipe | Compare against real release artifact |

A/B is only a first pass. C catches lab path leaks. D/E gives stronger evidence. F expands variability boundaries where appropriate. G is the level required to claim "outsiders can rebuild the published binary".

### 9.1. Vary One Factor at a Time When Diagnosing

If you simultaneously change JDK 17 -> 21, Linux -> Windows, locale, timezone, and checkout path, mismatches are very hard to attribute. Establish a baseline, vary one factor at a time, and run the full matrix once constraints are understood.

### 9.2. Do Not Equate CI Runners with Independence

Two differently named jobs sharing the same host, shared `~/.m2`, same workspace mount, and same container image are not necessarily two independent environments. Ensure path, user/cache/host match the test objective rather than just renaming job labels.

### 9.3. Balancing Cost

Not every PR needs to run on ten OSes. In practice:
- PR: local repeatability and `check-buildplan`.
- Merge: clean path/cached dependency checks.
- Release candidate: independent host/user/cache rebuild and comparison against candidate.
- Public release: consumer-side/download verification, independent reproducibility report.

## 10. Debugging When Two JARs Differ in Bytes

An ordered workflow prevents wrong fixes:

1. Confirm both builds use the **exact same source commit** with no dirty/untracked inputs.
2. Print toolchain versions (`mvn -version` and `java -version`) and compare profiles.
3. Compare GAVs and effective dependency/plugin versions.
4. Check `project.build.outputTimestamp` and plugin packaging behaviors.
5. Compare whole-JAR SHA-256s, sizes, and ZIP entry lists.
6. Extract into **two separate inspection directories** and compare file by file.
7. When `.class` differs, inspect `javap -v` and compiler/annotation processors.
8. When text resources differ, inspect filtering, encoding, line endings, `project.basedir`, user/home, and generated times.
9. When ZIP contents match yet hashes differ, inspect entry timestamps, ordering, permissions, and compression.
10. Run `diffoscope` if needed; locate the exact plugin/generator causing mismatch.
11. Fix the divergence source, clean rebuild, and test independent path/user/host/cache.
12. Verify binaries/POMs/attachments from the **release repository**, not only local outputs.

### 10.1. Useful Commands

~~~bash
jar tf jar-a.jar
jar tf jar-b.jar
javap -v -classpath jar-a.jar dev.repro.ReproApp
javap -v -classpath jar-b.jar dev.repro.ReproApp
~~~

`jar tf` lists paths without printing full ZIP metadata; use appropriate tools to inspect entry timestamps/permissions. `javap -v` inspects classfile attributes/bytecode, not the whole JAR. `diffoscope` supports deeper analysis yet is not bundled with JDK/Maven.

### 10.2. Common Fallacies

**"Two SHA-256s match, so the source is signed."** False: digests differ from digital signatures. Verify keys/signatures and trust separately.

**"Ran `mvn clean`, so inputs are clean."** False: local repo, environment, and custom external outputs remain.

**"`outputTimestamp` is enough for all binaries to be reproducible."** False: it covers one set of timestamps without removing hidden inputs.

**"Maven `artifact:compare` PASS means third parties can rebuild it too."** False: official docs warn local tests can miss username/path leaks.

**"Tests green on two checkouts mean the JARs match."** False: tests only verify tested logic, not byte comparison.

**"Java main prints the same output, so JARs are bit-for-bit identical."** False: resources/manifest/ZIP metadata can differ.

**"Two Docker jobs are independent."** Not necessarily if sharing caches, mounts, and compromised toolchains.

**"JAR files with matching names and GAVs have matching bytes."** False: checksums of published files and release repository policies are required.

**"Compiled Java 17 target guarantees different JDK vendors emit identical bytecode."** False: `--release 17` does not pin the compiler implementation.

**"Pinning a SNAPSHOT version name pins bytes."** False: SNAPSHOTs can change; resolve timestamped artifacts/digests per policy.

**"Using `compare.ignore` on differing files solves non-reproducibility."** False if those files remain part of the release. Only ignore per documented contract, and never claim full-artifact byte equality.

**"Reproducible = secure."** False: vulnerabilities/supply-chain trust must be verified separately.

### 10.3. Reproducible Central and Published Artifacts

Maven's Reproducible Central initiative develops independent rebuilding of artifacts from Maven Central. Verifying the **released artifact** and build recipe gives stronger evidence than local-to-local checks, catching cases where the publisher uploaded a binary differing from what developers tested.

When comparing against a remote reference with `maven-artifact-plugin`, `compare` supports `-Dreference.repo=URL`; the target must be a real authorized repository, and never embed credentials in URLs or logs.

## 11. Timestamps, Source Archives, and Metadata

### 11.1. Build Date vs. Source Date

A file generated with `Instant.now()` or containing runtime `BUILD_TIMESTAMP` causes outputs to vary across runs. If a timestamp from the source revision must be recorded, pick a fixed timestamp from the commit/release recipe; if provenance needs real execution time, split it into a signed attestation rather than forcing runtime JARs to hold build wall-clock times.

### 11.2. Privacy-Sensitive Metadata

Absolute paths like `/home/alice/secret-project`, Windows usernames, or CI mount paths leaking into JARs can expose build machine layout. Local repeatability PASS misses this because the strings remain identical. Before public release, inspect binaries/resources and strip internal secrets/paths per policy.

### 11.3. Sources, Javadoc, POM, and Classifiers

Even when the main JAR is reproducible, `-sources.jar` may contain generated files with timestamps; `-javadoc.jar` may depend on JDK/Javadoc version/locale; POMs may have unresolved CI-friendly placeholders; and native classifiers differ by target. Scope reproducibility to the **set of artifacts consumers actually receive**, not just the easiest file.

### 11.4. Multi-Module Reactors

If modules `api` and `impl` build in the same reactor, `impl` may resolve `api` from the reactor rather than the published artifact. Test consumers outside the reactor with an isolated repository to validate POMs/GAVs properly. When checking a full release, inspect all child modules and internal transitive dependency versions.

## 12. Pre-Publication Verification Checklist

- [ ] Exact source commit/tag, clean tree, and documented build command present.
- [ ] Maven distribution/Wrapper, JDK distribution, and plugin versions pinned.
- [ ] Parent/BOM/dependency coordinates and repository identities recorded.
- [ ] `project.build.outputTimestamp` configured or plugin reproducible mode confirmed.
- [ ] Local repeatability test built clean twice and compared whole JAR bytes.
- [ ] Checkout in a different path built and compared bytes.
- [ ] User/home/hostname/path-specific contents audited.
- [ ] Isolated Maven repo/cache test executed.
- [ ] Independent host/runner used without shared workspace.
- [ ] OS/JDK/locale/timezone variations evaluated per support contract.
- [ ] No uncontrolled generated current-time/random output present.
- [ ] JAR ZIP entries, manifest, resources, source archives, and POMs inspected.
- [ ] `check-buildplan` used as a warning signal, not complete proof.
- [ ] `artifact:compare` or equivalent ran against the exact reference.
- [ ] Published/release artifact re-downloaded and compared against an independent rebuild.
- [ ] Hashes, signatures, provenance, and security gates handled separately.
- [ ] Report states PASS/FAIL/NOT_RUN per gate without overclaiming beyond evidence.

## 13. Exercises and Answers

**1.** Two `mvn clean package` runs in one directory yield identical SHA-256s. Is third-party reproducibility achieved?

**Answer:** No. Only local repeatability is shown; external/independent rebuilds and published binary comparisons are needed.

**2.** Why does resource `checkout=${project.basedir}` make same-directory PASS while different-path FAILs?

**Answer:** The same directory substitutes the same string; a different directory embeds a different absolute path into the JAR.

**3.** Does `outputTimestamp` fix `project.basedir` inside a filtered resource?

**Answer:** No; archive entry timestamps do not govern resource text.

**4.** Do the lab's JUnit tests passing in two directories prove the JARs are byte-equal?

**Answer:** No. The tests only verify the message and resource existence.

**5.** Does `mvn clean` clear `~/.m2/repository`?

**Answer:** No; the Maven local repository/cache is preserved unless you specify a separate repo or act otherwise.

**6.** What is the limitation of a local Maven `artifact:compare` PASS?

**Answer:** Username/current path/cache may remain unchanged; Apache Maven states you must rebuild in another environment for stronger proof.

**7.** Should you vary JDK, OS, timezone, and path simultaneously when debugging?

**Answer:** No. Vary one factor at a time to isolate causes, then run the full matrix.

**8.** If the published JAR differs from the candidate, do two passing local builds rescue the release conclusion?

**Answer:** No. You must compare the exact file users download, checking publisher/staging and provenance.

**9.** Do equal SHA-256s of two files prove the code contains no malware?

**Answer:** No. A digest is byte evidence, not a security guarantee.

**10.** Does `-Dmaven.compiler.release=17` guarantee JDK 21 and JDK 17 emit identical bytes?

**Answer:** No; `--release` constrains API/classfile targets rather than pinning `javac` implementation.

**11.** Why can comparing only the main JAR miss consumer failures?

**Answer:** POM/parent/BOM, sources/Javadoc, and classifiers can differ or be invalid.

**12.** After changing to `checkout=normalized` in both directories, the lab produces matching hashes. Have all OSes/JDKs been proven?

**Answer:** Not yet; only path independence on the active toolchain has been tested.

**13.** Is a digest-pinned Docker image independent enough?

**Answer:** Not if sharing caches, volumes, paths, or compromised supply chains; verify the environment and published reference.

**14.** When no independent verifier exists, what is the accurate report?

**Answer:** List local PASS, checkout variation PASS/FAIL, and remote comparison NOT_RUN; do not claim independent reproducibility.

**15.** If a mismatch comes only from ZIP timestamps, can it be called bitwise reproducible?

**Answer:** No; whole archive bytes differ. Fix the timestamp or define a different criterion and label results accurately.

## 14. Official References

1. [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html): definition and limits of local comparison; `outputTimestamp`.
2. [Apache Maven Artifact Plugin — check-buildplan](https://maven.apache.org/plugins/maven-artifact-plugin/check-buildplan-mojo.html): checking plugins for known issues.
3. [Apache Maven Artifact Plugin — compare](https://maven.apache.org/plugins/maven-artifact-plugin/compare-mojo.html): comparing current outputs against local/remote references.
4. [Apache Maven Artifact Plugin — Plugin Details](https://maven.apache.org/plugins/maven-artifact-plugin/plugin-info.html): `describe-build-output` and `buildinfo`.
5. [Apache Maven Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html): `${...}` placeholder interpolation.
6. [Apache Maven JAR Plugin — jar:jar](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html): archive timestamps.
7. [Reproducible Builds — Build Path](https://reproducible-builds.org/docs/build-path/): absolute paths inside artifacts.
8. [Reproducible Builds — Environment Variations](https://reproducible-builds.org/docs/env-variations/): timezone, locale, OS, timestamps.
9. [Reproducible Builds — Troubleshooting](https://reproducible-builds.org/docs/reproducibility-troubleshooting/): `diffoscope` and variance diagnosis.
10. [Reproducible Builds — Documentation](https://reproducible-builds.org/docs/): `source-date-epoch`, reproducible build processes, verification.
11. [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `clean`, `package`, `verify`, `install`, and `deploy`.
