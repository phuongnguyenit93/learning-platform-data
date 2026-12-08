# Verifying Artifacts from a Clean Environment Before Deployment with Gradle CI/CD

## 1. Why Is "It Built on My Machine" Not Enough to Deploy?

A Java application can run cleanly on a developer's machine yet fail after deployment because that machine accidentally had:

- Class files or generated resources left over from an earlier build.
- Dependency JARs in cache that do not match approved versions.
- Environment variables, private repositories, or credentials unavailable in CI/production.
- A different Gradle daemon, JDK, or plugin version than the release environment.
- Uncommitted files in the working tree used during compilation.
- A task cache hit yielding bad outputs due to missing input tracking.
- An artifact rebuilt a **second time** inside the deployment job in a different environment.
- A JAR with the right name yet missing an entrypoint, service provider, resource, or runtime dependency.
- A `Test` task skipped, reporting `NO-SOURCE`, or configured with `ignoreFailures`.
- A Gradle build script change altering outputs while the quality gate checked only the exit code.

**Verifying an artifact from a clean environment** is the process of building and testing an artifact in a reproducible environment, from an **identified source revision**, without relying on outputs lingering in a developer's workspace; and then ensuring **the exact bytes verified** are the bytes promoted to deployment.

In CI/CD, the right question is not merely:

> "Did `./gradlew build` exit with code 0?"

Instead, it must be:

> "From the exact commit and controlled tools and dependencies, can we produce the complete artifact, pass the right tests/quality gates, smoke-test it in the right environment, and confirm the promoted artifact is the exact same object we verified?"

### 1.1. Two Core Principles

1. **Build once, verify, promote:** build the artifact once in a trusted verification job, run tests and checks on that exact artifact, store it in an immutable artifact store, and **promote the exact same digest**. Never rebuild inside the deploy job.
2. **Clean, controlled, traceable:** fresh or intentionally cleaned build environments; locked commit SHA, Gradle Wrapper/JDK, dependency versions, flags/cache modes, and retained evidence explaining the result.

Speed matters, yet correctness and supply-chain integrity must never be traded away just to turn CI green faster.

## 2. Where Verification Fits in the CI/CD Pipeline

A standard pipeline can be structured as:

```text
Git commit / signed release tag
           |
           v
Checkout specific revision in clean runner/workspace
           |
           v
Verify Gradle Wrapper + toolchain + dependency policy
           |
           v
Build from clean source: compile + test + verify + package
           |
           v
Inspect artifact content, entrypoint, dependencies
           |
           v
Execute packaged artifact in smoke-test environment
           |
           v
Calculate SHA-256 + record build provenance
           |
           v
Upload immutable VERIFIED artifact to artifact store
           |
           v
Policy / approval / security checks
           |
           v
Download the SAME artifact in deployment job
           |
           v
Check expected SHA-256 / provenance / signature
           |
           v
Deploy the verified bytes (do not rebuild)
           |
           v
Runtime health / smoke tests + rollback strategy
```

If any quality gate or artifact validation fails, halt the pipeline **before** any production side effect occurs.

### 2.1. Who Is Responsible at Each Stage?

| Stage | Responsibility | Evidence |
| --- | --- | --- |
| Source checkout | CI / VCS | Commit SHA, clean tree, protected branch/tag |
| Toolchain | Gradle Wrapper / Java setup | Gradle/JDK versions, Wrapper validation |
| Dependency resolution | Gradle + repository policy | Lockfiles, verification metadata, audits |
| Compile/test | Gradle tasks | Exit codes, JUnit XML, task graph, quality reports |
| Package | Gradle `jar`/`assemble`/`distZip` | Artifact name, entries, manifest, dependencies |
| Smoke test | Java/runtime environment | Real launch result, stdout/health response |
| Integrity | Hash/signature/provenance tooling | SHA-256, artifact ID, builder identity |
| Store/promote | CI/artifact repository | Immutable artifact reference/digest |
| Deploy | Release/deployment tooling | Digest equality, environment approval, deploy record |
| Postdeploy | Runtime checks | Readiness, behavior, rollback signals |

Do not assign Gradle a responsibility it does not provide out of the box. For example, Gradle can build JARs and verify external dependencies; **Gradle does not automatically attest the provenance of every uploaded artifact** unless you add appropriate signing/attestation/pipeline policies.

## 3. "Clean Environment" Has Multiple Levels

The word **clean** does not have one single meaning. Define the cleanliness level of your test.

| Level | What It Does | What It Does Not Guarantee |
| --- | --- | --- |
| Workspace clean | `./gradlew clean` deletes outputs managed by the `clean` task | Dependency/Build Cache, daemon, and other untracked files still remain |
| Cache-disabled task build | `--no-build-cache` | Dependency cache, transforms, or toolchains can still be reused |
| Rerun task actions | `--rerun-tasks` | Does not guarantee dependency bytes came from a trusted source |
| Fresh source checkout | Checks out commit into a new directory | Gradle User Home/OS/runner may still hold state |
| Isolated Gradle User Home | Uses a separate `GRADLE_USER_HOME` directory | Does not change OS/JDK/network or attestations |
| Ephemeral CI runner | Newly provisioned machine/container | Base image, action versions, network/repositories remain inputs |
| Reproducible build | Same controlled inputs produce identical artifact bytes | Does not verify source/dependencies are safe by itself |

**Recommendation for releases:** use a fresh checkout at the exact commit + trusted runner + validated Gradle Wrapper + deterministic JDK/toolchain + policy/verification on dependencies + no reliance on stale task outputs. For sensitive audits, isolate Gradle User Home and disable Build Cache to reduce reliance on cached task outputs.

### 3.1. `clean` Does Not Automatically Clear All Caches

```bash
./gradlew clean check
```

can still reuse an existing Gradle Daemon, downloaded dependencies, user config files, Build Cache, and configuration state. `clean` is a build task, not a full machine reset.

### 3.2. `--no-build-cache` Differs from `--refresh-dependencies`

- `--no-build-cache`: disables reusing task outputs from the Gradle Build Cache for that invocation.
- `--refresh-dependencies`: revalidates dependency metadata/artifacts per Gradle's mechanism; **does not prove they are safe**.
- `--rerun-tasks`: forces task actions to re-execute instead of relying on up-to-date checks.
- `--no-configuration-cache`: does not reuse configuration state.
- `--offline`: skips repository access; with a brand-new Gradle User Home, dependency resolution may fail.

Do not pile every flag onto every pipeline just to feel "clean"; explain the threat model and cost. For CI releases, you must at minimum prove no **stale workspace outputs** were used, while dependency trust is handled through lockfiles and verification policies.

### 3.3. Fresh Clone Differs from `git clean`

`git clean -fdx` aggressively deletes untracked files and can easily cause data loss on a developer machine. **It is not recommended on an active development working tree** just to create a release artifact.

Instead, CI should check out into a fresh workspace or create a disposable clone/worktree. Cloning a specific commit also ensures new local-only, uncommitted files **never enter** the release.

## 4. What Conditions Make a Well-Verified Artifact?

Contracts differ by project, yet a Java application usually needs:

1. **Source revision:** the exact selected commit.
2. **Toolchain:** compatible/locked Gradle Wrapper and JDK.
3. **Dependencies:** controlled versions/metadata, never accidentally pulling a different artifact.
4. **Compilation:** both main and test sources compile cleanly.
5. **Tests:** unit, integration/contract, and required quality tasks run and pass.
6. **Artifact structure:** main class, manifest, classes/resources/libs are accurate.
7. **Runtime smoke test:** the artifact actually starts in the target runtime.
8. **Artifact integrity:** SHA-256 and artifact references are preserved across jobs/environments.
9. **Provenance:** who built it, from which commit, which workflow/run ID, and which toolchain.
10. **Promotion gate:** release/deploy uses only the verified artifact without rebuilding.
11. **No secrets in artifact:** never bundles credentials or private environment files.
12. **Rollback:** ability to redeploy a previously known-good versioned artifact.

### 4.1. What Does "Same Artifact" Mean?

There are several verification levels:

- **Byte-identical:** entire files share the exact same SHA-256.
- **Content/entry-equivalent:** same required classes/resources, though timestamps/metadata may differ.
- **ABI-equivalent:** same public API/bytecode contract.
- **Behavior-equivalent:** tests/smoke checks produce expected results, even if bytes differ.
- **Deployment identity:** exact artifact ID/digest authorized by the verification job.

When **promoting an artifact between two jobs**, require **byte-identical**. If the deploy job downloads a file with a different SHA-256, halt immediately.

In **independent rebuilds from the same source**, matching checksums are a strong reproducibility signal, yet hashes can differ due to timestamps, toolchains, signature timestamps, or generated metadata. In that case investigate reproducibility and contracts; never jump to "every different checksum is malware", yet never ignore a checksum mismatch during artifact promotion.

## 5. Java 17 Hands-On Lab with Gradle Kotlin DSL

The lab builds a small Java application needing no third-party runtime dependencies so `java -jar` runs directly. JUnit 5 is used only in tests, highlighting the separation of main runtime and test classpaths.

Goals:

- Build from a clean workspace.
- Run real tests.
- Produce a JAR with an entrypoint.
- Launch **that exact JAR file** with the Java runtime.
- Inspect key entries.
- Compute and verify SHA-256 at different stages.
- Apply the "build once, deploy the same bytes" rule.

### 5.1. Directory Tree

```text
clean-artifact-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
├── src/
│   ├── main/java/demo/
│   │   ├── Calculator.java
│   │   └── Main.java
│   └── test/java/demo/
│       └── CalculatorTest.java
├── tools/
│   └── VerifyJar.java
└── .github/
    └── workflows/
        └── verify-artifact.yml
```

Wrapper files exist only once generated/installed by Gradle—never craft a fake Wrapper JAR manually. Directories `build/`, `verified/`, `.gradle/`, and temporary caches appear only during execution and should not be committed.

**Requirements:** JDK 17+, a JDK 17-compatible Gradle; use the repository's Wrapper so every build invokes the same Gradle distribution. JUnit dependencies on Maven Central may require initial network access.

### 5.2. `settings.gradle.kts`

```kotlin
rootProject.name = "clean-artifact-lab"
```

Keeping the project name fixed makes the expected JAR filename clear.

### 5.3. `build.gradle.kts`

```kotlin
import org.gradle.jvm.tasks.Jar

plugins {
    application
}

group = "dev.learning"
version = "1.0.0"

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.10.2")
}

application {
    mainClass.set("demo.Main")
}

tasks.test {
    useJUnitPlatform()
}

tasks.named<Jar>("jar") {
    manifest {
        attributes["Main-Class"] = "demo.Main"
    }

    // Explicitly declared even on Gradle 9+, which already defaults to reproducible.
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
```

Explanation:

- `application` sets up the Java application model, providing `run` and distribution tasks.
- `java.toolchain` requires a Java 17 compiler. The environment must have the toolchain installed or a valid resolver configured.
- `testImplementation` and `testRuntimeOnly` serve JUnit tests and **are not bundled into the application's runtime JAR**.
- `mainClass` is used by the Application plugin. We also set `Main-Class` in the manifest because `java -jar` reads the entrypoint from the JAR manifest.
- `isPreserveFileTimestamps=false` strips input file timestamps when building archives.
- `isReproducibleFileOrder=true` enforces deterministic entry ordering when scanning directories.

**Version note:** Gradle 9.0+ sets reproducible archive defaults automatically, yet explicit settings make the lesson's contract clear and help on older Gradle versions. Other factors (JDK, generated files, archive customizations, real-time signing) can still prevent builds from being byte-identical.

### 5.4. Java Source `Calculator.java`

**File `src/main/java/demo/Calculator.java`:**

```java
package demo;

public final class Calculator {
    private Calculator() {
    }

    public static int sumTo(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be non-negative");
        }

        int result = 0;
        for (int value = 1; value <= n; value++) {
            result += value;
        }
        return result;
    }
}
```

With `n=10`, the result is 55. This small example lets us verify behavior after packaging.

**API limitation:** `int` can overflow for overly large `n`; the lab uses only small inputs. Production APIs must enforce an appropriate overflow contract/check.

### 5.5. Java Entrypoint `Main.java`

**File `src/main/java/demo/Main.java`:**

```java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        int result = Calculator.sumTo(10);

        System.out.println(
                "artifact-verified=true; checksum=" + result
        );
    }
}
```

**Exact stdout** when compiled cleanly:

```text
artifact-verified=true; checksum=55
```

This line is application output, not SHA-256. The word "checksum" in the source is merely a label for the calculated check value; **never confuse it with the JAR's cryptographic digest**.

### 5.6. JUnit 5 Tests `CalculatorTest.java`

**File `src/test/java/demo/CalculatorTest.java`:**

```java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

final class CalculatorTest {
    @Test
    void returnsZeroForEmptyRange() {
        assertEquals(0, Calculator.sumTo(0));
    }

    @Test
    void sumsTenNumbers() {
        assertEquals(55, Calculator.sumTo(10));
    }

    @Test
    void rejectsNegativeInput() {
        assertThrows(
                IllegalArgumentException.class,
                () -> Calculator.sumTo(-1)
        );
    }
}
```

There are **three real tests**. CI must confirm the `test` task ran/discovered tests and exited successfully; if `test` reports `NO-SOURCE` or an empty report, that is not a valid quality gate.

### 5.7. Initializing the Wrapper If Missing

Use a preinstalled compatible Gradle **once** when creating the repository:

```bash
gradle wrapper
```

Then commit `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, and `gradle-wrapper.properties`. CI uses this exact Wrapper.

**Never** download a random wrapper JAR from an untrusted source. Use checksum validation/Gradle's official mechanisms in CI; the Gradle Wrapper JAR itself is code executed before the build.

### 5.8. Building and Verifying from a Clean Workspace

At the project root:

```bash
./gradlew --no-build-cache --no-configuration-cache clean check jar --console=plain
java -jar build/libs/clean-artifact-lab-1.0.0.jar
```

Windows PowerShell:

```powershell
.\gradlew.bat --no-build-cache --no-configuration-cache clean check jar --console=plain
java -jar build\libs\clean-artifact-lab-1.0.0.jar
```

**Stdout of `java -jar`:**

```text
artifact-verified=true; checksum=55
```

Conditions to confirm:

- Gradle exit code 0.
- `test` task executed three JUnit tests or reflected valid caching/up-to-date state per scenario.
- Neither `-x test` nor `ignoreFailures=true` was used.
- JAR was generated at the expected path, not copied from another machine.
- `java -jar` ran cleanly on the target Java runtime.

**Why use `check`?** With the Java plugin, `check` is the lifecycle verification task depending on `test`. Real projects may attach integration tests, Checkstyle, SpotBugs, or other quality tasks depending on plugins/config. Never assume root `check` automatically runs all integration tests in every repository.

### 5.9. Inspecting Archive Entries

```bash
jar tf build/libs/clean-artifact-lab-1.0.0.jar
```

The listing must include:

```text
META-INF/MANIFEST.MF
demo/Calculator.class
demo/Main.class
```

Entry order can vary; the three lines need not appear adjacent. `jar tf` proves the files sit inside the JAR, not that the bytecode runs validly at runtime; hence `java -jar` is also required.

### 5.10. Checking Test Reports

After `check`:

```text
build/test-results/test/
build/reports/tests/test/
```

JUnit XML lets CI verify test counts, failures, and skipped tests. In real projects, treat "0 tests" as a failure when a test suite is mandatory.

**Distinction:** `BUILD SUCCESSFUL` can happen with zero tests if source paths are wrong; checking for `NO-SOURCE` should be a dedicated quality gate.

## 6. Java 17 Tool to Verify JAR Structure in CI

Beyond `jar tf`, you can write a small verifier checking manifest and class entries with the Java standard library.

**File `tools/VerifyJar.java`:**

```java
import java.nio.file.Path;
import java.util.jar.Attributes;
import java.util.jar.JarFile;
import java.util.jar.Manifest;

public final class VerifyJar {
    private VerifyJar() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: VerifyJar <path-to-jar>"
            );
        }

        Path path = Path.of(args[0]);

        try (JarFile jar = new JarFile(path.toFile(), true)) {
            Manifest manifest = jar.getManifest();
            if (manifest == null) {
                throw new IllegalStateException("JAR manifest is missing");
            }

            String mainClass = manifest.getMainAttributes()
                    .getValue(Attributes.Name.MAIN_CLASS);

            if (!"demo.Main".equals(mainClass)) {
                throw new IllegalStateException(
                        "Unexpected Main-Class: " + mainClass
                );
            }

            requireEntry(jar, "demo/Main.class");
            requireEntry(jar, "demo/Calculator.class");
        }

        System.out.println(
                "jar-structure=PASS; main=demo.Main; classes=2"
        );
    }

    private static void requireEntry(JarFile jar, String name) {
        if (jar.getJarEntry(name) == null) {
            throw new IllegalStateException("Missing JAR entry: " + name);
        }
    }
}
```

Run from the project root after building the JAR:

Linux/macOS:

```bash
mkdir -p build/verify-tools
javac -d build/verify-tools tools/VerifyJar.java
java -cp build/verify-tools VerifyJar build/libs/clean-artifact-lab-1.0.0.jar
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force build\verify-tools | Out-Null
javac -d build\verify-tools tools\VerifyJar.java
java -cp build\verify-tools VerifyJar build\libs\clean-artifact-lab-1.0.0.jar
```

**Exact stdout:**

```text
jar-structure=PASS; main=demo.Main; classes=2
```

The verifier only checks **required structure**; it does not read all bytecode or validate cryptographic JAR signatures. Passing `true` to `JarFile` enables signature verification for entries read appropriately, yet this code only inspects entry metadata and **must not be used as a full digital signature validator**. To verify signatures, provenance, and trust chains, use dedicated tools and policies.

**Do not replace `java -jar` with this tool**: a JAR with the right `Main-Class` and classes can still fail at startup due to dependency/runtime mismatches.

## 7. Verifying SHA-256 of the Exact File About to Be Deployed

An artifact verified in job A needs a content-digest identifier. SHA-256 is a common choice.

### 7.1. Linux/macOS with Built-in Tools

Linux has `sha256sum`; macOS typically ships `shasum -a 256` (the tools are not completely identical). In the Linux CI example:

```bash
mkdir -p verified
cp build/libs/clean-artifact-lab-1.0.0.jar verified/app.jar

(
  cd verified
  sha256sum app.jar > SHA256SUMS
  sha256sum -c SHA256SUMS
)
```

`verified/app.jar` is the **exact copy of the verified artifact**, while `SHA256SUMS` holds the digest and filename. Never write a fake 64-character hash in documentation because the real hash depends on the build's bytes.

When `sha256sum -c SHA256SUMS` succeeds inside the right directory, typical output is:

```text
app.jar: OK
```

On checksum mismatch, the command returns a non-zero exit code; the pipeline must halt.

### 7.2. Windows PowerShell

```powershell
$jar = "build\libs\clean-artifact-lab-1.0.0.jar"
Get-FileHash -Path $jar -Algorithm SHA256
```

PowerShell prints the live digest at runtime. To check after transferring files, store the digest as a **protected expected value** in a manifest/artifact repository, then compare the downloaded file's hash against the expected value.

Example within a PowerShell session using a verified digest:

```powershell
$originalHash = (Get-FileHash -Path "build\libs\clean-artifact-lab-1.0.0.jar" -Algorithm SHA256).Hash
New-Item -ItemType Directory -Force "verified" | Out-Null
Copy-Item -LiteralPath "build\libs\clean-artifact-lab-1.0.0.jar" -Destination "verified\app.jar"
$copiedHash = (Get-FileHash -Path "verified\app.jar" -Algorithm SHA256).Hash

if ($originalHash -ne $copiedHash) {
    throw "Artifact digest mismatch"
}
Write-Output "SHA256 copy verification: PASS"
```

**Stdout when both copies match:**

```text
SHA256 copy verification: PASS
```

This checks only a copy **within the same environment**. To authenticate an artifact moving across CI jobs, the expected digest must travel over a trusted channel or come from a signed attestation/immutable artifact record—never from an attacker-controlled location.

### 7.3. What SHA-256 Proves and What It Does Not Prove

SHA-256 tells you whether **two byte streams are identical** when compared against a trusted expected digest. It does not by itself prove:

- Source code was reviewed.
- The build runner/CI workflow was uncompromised.
- Dependencies or the Gradle Wrapper were authentic.
- The artifact has no security vulnerabilities.
- The artifact creator had release authorization.

If an attacker alters both the JAR and `SHA256SUMS` in the same unprotected location, the check can still print `OK`. Therefore digests must be bound to **trusted producer identities, protected CI runs, or signed provenance**, and artifact storage requires ACLs/immutability.

## 8. Build Once, Promote Across Environments

A CI/CD anti-pattern:

```text
CI:         ./gradlew clean check     → PASS
Staging:    ./gradlew build           → creates JAR A
Production: ./gradlew build           → creates JAR B
```

JARs A and B can differ due to timestamps, dependencies, toolchains, source revision, configuration, or caches. The bytes tested in CI are not guaranteed to be the bytes production runs.

**Right model:**

```text
Protected verification job:
    commit abc... → build + test + artifact checks
                 → app.jar, digest H
                 → upload immutable artifact H

Staging:
    download artifact H
    verify H
    deploy H
    smoke tests pass

Production after approval:
    download same artifact H
    verify H + provenance
    deploy H
    health checks + monitor
```

In real pipelines, deployments may use JARs, ZIP distributions, Docker images, or Kubernetes container images. For containers, promote the tested **image digest** (`sha256:...`), not merely the mutable `latest` tag.

### 8.1. Why Should Deploy Jobs Not Rebuild?

If a deploy job re-runs `./gradlew assemble`, that build can:

- Pull newer dependencies if versions are dynamic.
- Run with a different JDK patch version or plugin.
- Run with different repository credentials/config.
- Embed different manifest/build timestamps.
- Include uncommitted source files in outputs.
- Skip tests that ran in the verification job.
- Package different classes/resources.
- Accidentally bake secrets from the deployment environment into the artifact.

Therefore, deploy jobs should only **verify and deploy the already-verified artifact**, never recompiling unless a pipeline has an explicit justification and a full new independent verification cycle.

### 8.2. Manifest, Metadata, and Provenance

A useful release record should include:

| Field | Example Source |
| --- | --- |
| Source commit SHA | `git rev-parse HEAD` |
| Source ref/tag | CI event metadata |
| Gradle Wrapper version | `./gradlew --version` |
| Gradle JVM/JDK | Setup Java logs, `java -version` |
| Build job identity | CI run ID, protected branch/tag |
| Artifact filename/size | Repository metadata, file info |
| Artifact SHA-256 | `sha256sum` or digest API |
| Tests | JUnit XML/test reports |
| Security checks | Dependency verification, vulnerability scans, policy reports |
| Runtime smoke result | `java -jar` stdout/exit code |
| Signature/attestation | Sigstore/SLSA or organization tooling if used |
| Deployment target | Environment approval and release record |

This is a **record of evidence**, not a single metadata file automatically generated by Gradle with every field populated.

## 9. Sample GitHub Actions Workflow: Build/Verify Then Download Exact Artifact in Predeploy

This is an **illustrative workflow applicable to the lab project once the Gradle Wrapper is committed**, running on a GitHub-hosted Ubuntu runner. It contains no production credentials and **does not deploy to production**; the `predeploy` step serves as a gate proving the downstream job receives the exact tested JAR.

**File `.github/workflows/verify-artifact.yml`:**

```yaml
name: Verify packaged Java artifact

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify-artifact:
    runs-on: ubuntu-24.04
    steps:
      - name: Checkout repository
        uses: actions/checkout@v6
        with:
          persist-credentials: false

      - name: Configure Java 17
        uses: actions/setup-java@v5
        with:
          distribution: temurin
          java-version: "17"

      - name: Isolate Gradle User Home
        run: echo "GRADLE_USER_HOME=$RUNNER_TEMP/gradle-home-verify" >> "$GITHUB_ENV"

      - name: Setup Gradle and validate Wrapper
        uses: gradle/actions/setup-gradle@v6
        with:
          cache-disabled: true

      - name: Run complete verification from clean checkout
        run: ./gradlew --no-build-cache --no-configuration-cache clean check jar --console=plain

      - name: Smoke test packaged JAR
        shell: bash
        run: |
          java -jar build/libs/clean-artifact-lab-1.0.0.jar | tee smoke.txt
          grep -Fx 'artifact-verified=true; checksum=55' smoke.txt
          jar tf build/libs/clean-artifact-lab-1.0.0.jar | grep -Fx 'demo/Main.class'
          jar tf build/libs/clean-artifact-lab-1.0.0.jar | grep -Fx 'demo/Calculator.class'

      - name: Stage verified bytes and digest
        shell: bash
        run: |
          mkdir -p verified
          cp build/libs/clean-artifact-lab-1.0.0.jar verified/app.jar
          (cd verified && sha256sum app.jar > SHA256SUMS)
          (cd verified && sha256sum -c SHA256SUMS)

      - name: Upload tested JAR with digest
        uses: actions/upload-artifact@v6
        with:
          name: verified-release
          path: verified/
          if-no-files-found: error
          retention-days: 7

  predeploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: verify-artifact
    runs-on: ubuntu-24.04
    environment: staging
    steps:
      - name: Download exact artifact from verification job
        uses: actions/download-artifact@v6
        with:
          name: verified-release
          path: verified/

      - name: Configure Java 17
        uses: actions/setup-java@v5
        with:
          distribution: temurin
          java-version: "17"

      - name: Verify digest before any deployment
        shell: bash
        run: |
          cd verified
          sha256sum -c SHA256SUMS
          java -jar app.jar | grep -Fx 'artifact-verified=true; checksum=55'

      # Production deployment is deliberately not included.
      # Only a separately approved release job should deploy verified/app.jar.
```

**Points to note:**

- `actions/checkout@v6`, `setup-java@v5`, `gradle/actions/setup-gradle@v6`, and artifact actions `@v6` are illustrative major tags; **production supply-chain policy should pin reviewed full commit SHAs**, and check runner support/action update policies.
- `setup-gradle@v6` includes Gradle Wrapper validation, yet does not replace reviewing the Gradle distribution source/checksum/URL.
- `cache-disabled: true` disables `setup-gradle` action caching; `--no-build-cache`/`--no-configuration-cache` disable the two Gradle cache modes for that invocation.
- Placing `GRADLE_USER_HOME` under `RUNNER_TEMP` separates Gradle user state from the checkout and keeps secrets out of the repository.
- `verify-artifact` runs on both PRs and `main`. Never grant production deploy credentials to PRs.
- `predeploy` runs only after a push to `main` and requires `verify-artifact` to succeed.
- `environment: staging` can enforce repository approval/protection rules, yet **real rules must be configured** for an approval gate to exist.
- `predeploy` does not check out source and does not run Gradle, guaranteeing it **cannot rebuild**.
- `SHA256SUMS` is generated after the smoke test from the exact built JAR. It confirms the downloaded bytes match, yet defending against an attacker altering both artifact and hash requires artifact identity/provenance, token permissions, and attestations.
- The workflow uses Linux utilities `sha256sum`, `grep`, `jar`; on Windows runners, use the corresponding commands.

**Do not treat this workflow as a complete production pipeline:** real applications require integration tests, quality/security gates, vulnerability scans, repo-specific configurations, secret policies, and proper deploy approvals. `predeploy` intentionally omits an actual deploy step to avoid unintended release side effects.

## 10. Building from a Git Revision with an Isolated Gradle User Home

In a real Git project, an additional check can use a disposable clone. This is an **independent experiment** from GitHub Actions in section 9, for anyone wanting to verify independence from uncommitted local files.

### 10.1. Linux/macOS

Run from the root of a Git repository containing a valid commit:

```bash
set -eu

SOURCE_COMMIT="$(git rev-parse HEAD)"
TEMP_ROOT="$(mktemp -d)"

git clone --no-local . "$TEMP_ROOT/source"
cd "$TEMP_ROOT/source"
git checkout --detach "$SOURCE_COMMIT"

export GRADLE_USER_HOME="$TEMP_ROOT/gradle-home"

./gradlew --version
./gradlew --no-build-cache --no-configuration-cache clean check jar --console=plain
java -jar build/libs/clean-artifact-lab-1.0.0.jar
```

`java -jar` output matches the fixture:

```text
artifact-verified=true; checksum=55
```

The command may use network access to download the Wrapper distribution/JUnit due to the fresh Gradle User Home. That is **dependency acquisition**, not proof that dependencies are safe. To clean up, delete `TEMP_ROOT` only after confirming the path lies inside the temporary directory you created and you no longer need reports.

**Never run unchecked recursive delete commands in a real working directory.**

### 10.2. Windows PowerShell

Run from the Git repository root:

```powershell
$source = (Get-Location).Path
$commit = (git rev-parse HEAD).Trim()
$tempRoot = Join-Path $env:TEMP ("verify-" + [guid]::NewGuid().ToString("N"))
$clone = Join-Path $tempRoot "source"

git clone --no-local $source $clone
if ($LASTEXITCODE -ne 0) { throw "Git clone failed" }

Push-Location $clone
try {
    git checkout --detach $commit
    if ($LASTEXITCODE -ne 0) { throw "Git checkout failed" }

    $env:GRADLE_USER_HOME = Join-Path $tempRoot "gradle-home"
    .\gradlew.bat --no-build-cache --no-configuration-cache clean check jar --console=plain
    if ($LASTEXITCODE -ne 0) { throw "Gradle verification failed" }

    java -jar build\libs\clean-artifact-lab-1.0.0.jar
    if ($LASTEXITCODE -ne 0) { throw "Artifact smoke test failed" }
}
finally {
    Pop-Location
}
```

PowerShell does not treat every non-zero native command exit as an exception automatically; this snippet explicitly checks `$LASTEXITCODE`. For real repositories, credentials may be needed to clone/fetch submodules without printing secrets.

### 10.3. Why Does a Clone Still Need to Pin the Revision?

A fresh clone could pick up a different `HEAD` if the branch moves during preparation. Capturing `git rev-parse HEAD` and running `checkout --detach` on that commit separates the *source object* from a mutable branch name.

Production CI typically builds the pipeline event's commit SHA, not a fresh `git pull` at deploy time.

### 10.4. Submodules and Generated Sources

If the project uses Git submodules or Git LFS, check out the exact commit/submodule revisions and verify all LFS objects are present. A fresh checkout missing submodules or LFS files does not represent valid source; never patch around it by copying files manually from a developer's machine in a way that breaks reproducibility.

Generated sources should have explicit tasks/contracts. If a build relies on uncommitted generated files without a task to regenerate them, a clean build will fail—**a design flaw worth catching before deployment**.

## 11. Dependency Locking and Verification: "Fresh" Does Not Equal "Trusted"

An isolated Gradle User Home ensures dependencies come from repositories rather than a developer's local cache. Yet that alone does not guarantee downloaded artifacts are authentic and safe.

### 11.1. Locking Versions

Gradle Dependency Locking pins **versions of resolved dependencies**, including transitive modules, for enabled configurations.

In the project's `build.gradle.kts` (**optional addition**):

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

After the organization selects and reviews dependency versions, developers generate lock state:

```bash
./gradlew dependencies --write-locks
./gradlew check --write-locks
```

Then review and commit `gradle.lockfile` with the source. In CI/releases, **never** run `--write-locks` to auto-update the dependency graph; CI must consume reviewed lockfiles. Locking is per project/configuration, so multi-project builds must ensure critical configurations are resolved and locked across the right scope.

**Lockfiles do not verify byte integrity**: a module with the same version can still be replaced on a repository without verification. Locking is also unsuitable for mutable dependencies like `SNAPSHOT` when reproducible releases are desired.

### 11.2. Verifying Downloaded Artifacts

Gradle Dependency Verification uses metadata:

```text
gradle/verification-metadata.xml
```

to verify checksums/signatures of resolved dependencies/plugins.

Bootstrap step in a **trusted source environment**:

```bash
./gradlew --write-verification-metadata sha256
```

or record both SHA-256 and PGP signatures where applicable:

```bash
./gradlew --write-verification-metadata sha256,pgp
```

**Never run bootstrap inside a release job and auto-accept all new entries.** The command writes metadata from whatever artifacts are currently downloaded, so if a repository is compromised it would record the malicious artifact's checksum. Review all changes and cross-check against independent trusted sources.

Once `verification-metadata.xml` is committed, CI should enforce strict mode:

```bash
./gradlew --dependency-verification strict check
```

If verification metadata lacks a new artifact, Gradle fails resolution; that is a signal to review/update metadata via policy, never a reason to pass `--dependency-verification off` for a release.

### 11.3. Dependency Verification Does Not Verify Locally Built JARs

Gradle dependency verification protects **artifacts fetched via dependency management**, not the output JAR the `jar` task just built from local source.

Therefore a pipeline needs two separate layers:

1. Dependency integrity: verification metadata, locks, repository/owner policies.
2. Release artifact integrity: checksum/signature/attestation of **the JAR built by CI**, verified prior to deploy.

Never say "we have `verification-metadata.xml`, so every release JAR is signed and verified".

### 11.4. Plugins and Wrapper Are Also Supply-Chain Components

A build can be affected by Gradle plugins, init scripts, the Wrapper distribution, and CI actions before any application source compiles. Therefore:

- Pin the Gradle Wrapper version/distribution URL.
- Verify the Wrapper JAR against official checksums.
- Configure the distribution checksum when policy requires.
- Pin plugin IDs/versions and plugin repositories.
- Control init scripts/`GRADLE_USER_HOME`.
- Use trusted CI actions/images and review permissions.
- Restrict environment secrets from untrusted PRs.
- Never run untrusted build scripts with production credentials.

## 12. Reproducible JARs and Why Two Clean Builds Sometimes Differ in SHA

Gradle 9.0+ sets archive defaults to reduce nondeterminism from timestamps and file entry ordering. In the lab, we declare them explicitly:

```kotlin
tasks.named<Jar>("jar") {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
```

Still, a JAR's bytes can differ between two machines due to:

- Different JDK vendor/patch version or compiler flags.
- Generated sources/resources embedding current timestamps, random UUIDs, or hostnames.
- Different bytecode enhancement/compiler plugins.
- Absolute file paths embedded into classes/resources.
- Git commit metadata processed differently.
- Custom ZIP/JAR tasks ignoring reproducible archive settings.
- Signatures or package metadata containing signing timestamps.
- Changed dependency/version resolution.
- Locale/timezone/line endings affecting generators.

### 12.1. Testing Rebuilds in Two Environments

A practical reproducibility test:

1. Pin a commit along with versions/verification metadata.
2. Build the JAR on clean runner A and record digest A.
3. Rebuild on clean runner B with the same controlled toolchain/inputs and record digest B.
4. Compare A/B: if identical, you have evidence of byte-for-byte reproducibility across those two runs.
5. If different, inspect archive entries/timestamps, binary diffs, and environments before concluding.
6. Even when SHAs match, still run correctness/security gates because reproducibility ≠ correctness.

### 12.2. Byte-Identical vs Semantic Equivalence

Sometimes a JAR is not byte-identical due to valid metadata while public APIs and runtime behavior stay identical. Know whether your organization requires **reproducible bytes** or **functional equivalence**.

During **promotion** of a single release, never lower the bar: deployment must use **the exact bytes tested**. Only in **independent rebuilds** should you investigate why checksums differ under a defined policy.

### 12.3. Inspecting Archive Contents

Command:

```bash
jar tf build/libs/clean-artifact-lab-1.0.0.jar
```

must list all critical entries. For services with resources, check:

- `META-INF/services` for `ServiceLoader`.
- `application.yml` or intended runtime configs.
- Native libraries/OS-specific files if any.
- JARs inside `distZip`/`installDist` or container images.
- `Main-Class` / launcher scripts.
- Java class file version compatible with the target runtime.

Never assume seeing a JAR file exist is sufficient.

## 13. Plain JAR Differs from "Fat JAR" or Distribution

The lab has no external runtime dependencies, so `java -jar` works. Yet when a project uses Commons Lang, Jackson, Guava, or Spring:

- Gradle's default `jar` usually **does not** bundle external dependencies inside the JAR.
- `application` builds a distribution with launch scripts and runtime libs via `installDist`/`distZip`.
- Plugins like Shadow can create a fat/uber JAR when configured.
- Spring Boot defines its own task/packaging model.
- Docker images can bundle the runtime JRE, libs, launcher, and OS packages.

Thus a real project must verify **the exact artifact that will be deployed**.

| Product Type | Artifact to Verify |
| --- | --- |
| Plain library | API/resources JAR + POM/GMM + consumer integration test |
| Simple CLI app | Runnable JAR/launcher with `Main-Class` |
| Application distribution | ZIP/TAR/installed directory, scripts + libs |
| Spring Boot app | Boot JAR or image, embedded dependencies |
| Dockerized service | Image digest, `ENTRYPOINT`, health endpoint |
| Android | APK/AAB signatures, variants, instrumentation tests |
| Native binary | ELF/PE/Mach-O or installer package, target OS/arch |

**Never smoke-test a plain `jar` and then deploy an untested `bootJar` or Docker image**. If the pipeline releases an image, promotion must reference the image digest scanned/tested in the actual container runtime.

## 14. Equivalent Groovy DSL for the Lab

With Groovy `build.gradle` instead of Kotlin DSL:

```groovy
plugins {
    id 'application'
}

group = 'dev.learning'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.10.2'
}

application {
    mainClass = 'demo.Main'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

tasks.named('jar', Jar) {
    manifest {
        attributes 'Main-Class': 'demo.Main'
    }
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

**File `settings.gradle`:**

```groovy
rootProject.name = 'clean-artifact-lab'
```

Java sources/tests/verifier stay identical. Choose **one DSL** per file/project; never leave both `build.gradle` and `build.gradle.kts` with conflicting configs expecting Gradle to merge them.

## 15. Clean Environments Still Require Protecting Build Caches

### 15.1. Build Cache

Remote Build Cache lets Gradle reuse task outputs, saving CI time. Yet release verification can choose to disable Build Cache or read only from a trusted cache per policy.

- `--no-build-cache` ensures task outputs are not restored from Build Cache during that invocation.
- `--rerun-tasks` forces task actions to re-execute when auditing.
- Remote write permissions must be enforced server-side to prevent cache poisoning.
- Tasks with secret-bearing outputs must never be cached.
- Build Cache and dependency cache are separate; never use `--no-build-cache` as proof that dependency bytes were verified.

### 15.2. Configuration Cache

Configuration Cache reuses configuration state. With compatible plugins/build logic, it can accelerate CI, yet strict artifact verification may pass `--no-configuration-cache` to avoid depending on prior state.

Do not assume Configuration Cache is inherently wrong or unsafe; the point is **classifying trust/reproducibility and knowing what you are testing**. If enabled in production CI, verify compatibility and invalidation correctness.

### 15.3. Dependency Cache

Using a fresh `GRADLE_USER_HOME` is a simple way to avoid accidentally borrowing dependencies from a developer machine. However, re-downloading all dependencies every time slows CI and creates network reliance; mature setups can use a **trusted read-only dependency cache** while still enforcing checksums/locks and running a periodic clean-room path.

A high-quality pipeline does not need to re-download the Internet for every release; it needs policies proving dependencies are verified and inputs are controlled.

## 16. CI Must Not Replace "Verification" with "Skipping Work"

Anti-patterns:

### 16.1. Skipping Tests

```bash
./gradlew assemble -x test
```

The command can build a JAR without validating tests. If release policy requires `check`, this is not an equivalent substitute.

### 16.2. Masking Test Failures

```kotlin
tasks.test {
    ignoreFailures = true
}
```

Test failures can fail to break the build as the gate requires. For releases, pass only when the required test suite truly succeeds.

### 16.3. Passing with Zero Tests

If Gradle reports:

```text
> Task :test NO-SOURCE
```

on a project required to have tests, treat this as an incident to investigate. Source sets may be misconfigured or the test engine missing. Build success does not mean test coverage passed.

### 16.4. "Artifact Exists" as the Sole Check

```bash
test -f build/libs/clean-artifact-lab-1.0.0.jar
```

only proves a file path exists. A JAR can still lack `Main-Class`, class files, or dependencies. Add structure/manifest/execution tests.

### 16.5. Deploying from a Directory Re-Checking Out Source

If a deployment job runs `git checkout main` and `./gradlew jar`, it can grab a different commit from the verification job even though the task name matches. Deploy must download **the verified artifact from an approved job/run**, then verify its digest.

### 16.6. Generating a Digest After the Artifact Could Have Changed

If a deploy job receives a JAR from an untrusted source, computes SHA-256 itself, and calls that hash "valid", the check proves no provenance. You need an **expected digest bound to a trusted verification job or signed attestation** beforehand.

### 16.7. Auto-Generating Lockfiles/Verification Metadata During Release

```bash
./gradlew --write-locks --write-verification-metadata sha256 check
```

This **creates/updates trust state** rather than validating a release against reviewed locks/metadata. Generate and review in the development workflow, commit the state, and have CI consume it.

## 17. Security and Supply-Chain Checks Before Promotion

Beyond Java unit tests, real projects may require:

- Dependency vulnerability scanning (SCA).
- License policy checks.
- SBOM in SPDX/CycloneDX format.
- Static analysis or secret scanning.
- Artifact signing via keys or keyless workflows.
- Provenance/attestation per SLSA policy.
- Container image scanning if shipping containers.
- Attestation of toolchain/build runner identity.
- Release tag/signature checks and permission chain verification.
- Integration tests in a production-like staging environment.
- Approvals/quorum for sensitive changes.

These tools **do not appear automatically just by applying the Gradle Java plugin**. Dedicated plugins/tooling/CI policies, credentials, and securely managed reports are required.

### 17.1. How Do Artifact SHA-256 and Signatures Differ?

SHA-256 confirms content **when the expected value is trusted**. A digital signature lets you verify that a keyholder signed the artifact or manifest. Attestations/provenance add builder identity, source revision, and build invocation details.

None replaces the others entirely:

- Checksums detect byte tampering.
- Signatures/attestations authenticate origin per trust policy.
- Tests detect behavioral bugs.
- Dependency verification protects downloaded inputs.
- Approvals control who authorizes promoting a build to production.

### 17.2. Never Embed Production Secrets in Artifacts

If an app needs connection strings/tokens, supply them via runtime secret management in the deployment environment. Never generate `application.properties` containing production passwords in the verification job and package it into the JAR.

Beyond exposing secrets, embedding environment-specific configs destroys **build once, deploy many**: the same artifact cannot be promoted across staging/prod with separate runtime secrets. Keep binaries immutable and inject environment configs securely at runtime.

### 17.3. CI Build Logic and Credentials Must Also Be Trusted

Gradle build scripts/plugins are executable code in CI. PRs from untrusted sources can edit build logic. Never grant publish/deploy secrets to PR test jobs; use protected environments and server-side ACLs.

**Building an artifact on a runner holding production secrets before reviewing the source** already creates risk before the deploy step even starts.

## 18. Multi-Project Gradle Integration

A root Gradle build may contain `:api`, `:domain`, `:service`, and `:cli`. Never assume:

```bash
./gradlew :service:jar
```

is equivalent to:

```bash
./gradlew clean check
```

The first may package only one subproject, while the second checks multiple modules per lifecycle/plugin configuration.

### 18.1. Gate Model for Multi-Project Builds

Example pipeline:

```text
:api:check
:domain:check
:service:check
:cli:check
           |
           v
:service:distZip or :service:bootJar
           |
           v
Extract/start exact distribution
           |
           v
Integration/API contract checks
           |
           v
Digest + upload verified distribution
```

Invoke task targets that actually exist in the build. If a project applies only `java-library` without `application`, it does not automatically have a `run` task.

### 18.2. Picking the Right Artifact Instead of Scanning All of `build/libs`

There may be:

- Main JAR.
- Sources JAR.
- Javadoc JAR.
- Test fixtures JAR.
- Shadow JAR.
- Boot JAR.
- Custom classifier artifacts.

Never use `build/libs/*.jar` and grab the first file as the production artifact. When multiple JARs exist, CI should reference **an explicit task output path** or plugin publication/distribution artifacts, and verify the exact file.

### 18.3. Checking Transitive Runtime Dependencies

For Java libraries/applications depending on external modules:

```bash
./gradlew :service:dependencies --configuration runtimeClasspath
./gradlew :service:dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

This illustrates a **multi-project build containing subproject `:service`**, not a runnable command in the single-project lab. These reports help inspect dependency versions and the runtime graph.

Yet reading `runtimeClasspath` alone does not prove the distribution actually includes all JARs. Inspect `distZip` or startup scripts/runtime containers.

## 19. Verifying a Release Candidate Before Production Deployment

An enterprise workflow can follow three stages:

### 19.1. Candidate Build

- Build from a protected source revision.
- Verify all required tests/static/security checks.
- Generate an immutable artifact, digest, and provenance.
- Publish to a staging artifact repository (separate from production releases), tagged with run ID.
- Prevent developers from arbitrarily overwriting canonical candidates.

### 19.2. Staging Deployment

- Download the candidate by immutable digest/ID.
- Verify checksum/signature.
- Deploy those exact bytes to staging.
- Run integration, smoke, readiness, and security assertions.
- Record deployment evidence without mutating the artifact.

### 19.3. Production Promotion

- Only after approvals/quality gates/staging pass.
- Use the **exact same digest**, never rebuilding.
- Check image/JAR provenance, secret policy, and configuration.
- Deploy via canary/blue-green/rolling strategy.
- Monitor SLOs/health and keep a rollback path to the prior digest.

Release promotion must not rely on "latest successful artifact" without locking the run/source commit. Use immutable references to prevent races across multiple builds on the same branch.

## 20. Reducing CI Time Without Losing Clean Verification

Clean-environment verification is usually slower than a developer's incremental build. Legitimate optimizations:

1. Separate fast PR checks from full release verification, keeping the release gate complete.
2. Pre-bake JDK/Gradle Wrapper into trusted runner images to trim setup time.
3. Use a verified artifact repository proxy/mirror.
4. Cache downloaded dependencies per policy while keeping verification enabled.
5. Optimize task inputs/outputs so tasks remain properly incremental.
6. Use parallel test execution within resource limits while avoiding flaky tests.
7. Split test suites cleanly and run integration tests by pipeline phase.
8. Use a trusted Build Cache for authorized jobs while running clean-room verification periodically or before major releases.
9. Avoid rebuilding from source in deploy jobs: use the already-tested artifact.
10. Track median/p95 build times and weigh trade-offs against supply-chain integrity.

**Never** optimize release CI by dropping required tests, disabling dependency verification, or letting every PR push to a shared remote cache.

## 21. Troubleshooting: Why Do Clean Environments Catch Bugs?

| Symptom | Common Cause | How to Investigate |
| --- | --- | --- |
| Local build passes, fresh CI fails `file not found` | Uncommitted file/generated source | Inspect checkout and task generation |
| `gradlew: Permission denied` on Linux | Wrapper script not executable | Commit proper executable mode in Git |
| Invalid Wrapper JAR | Wrapper file modified or untrusted source | Validate Wrapper JAR before Gradle invocation |
| Gradle cannot find Java 17 toolchain | Runner lacks JDK/no resolver configured | Set up JDK 17 and inspect `javaToolchains` |
| JUnit dependencies fail to download | Wrong repository/network/auth | Check `repositories` and Gradle User Home |
| `Dependency verification failed` | Artifact checksum/signature mismatch or missing metadata | Review artifact source and `verification-metadata.xml` |
| `Locked version mismatch` | Lockfile differs from resolved graph | Review versions, update lockfile under control |
| CI runs only `jar`, skips `test` | Task target too narrow | Add `check`/proper quality gates |
| `test NO-SOURCE` | Wrong source layout or test engine | Check `src/test` and reports |
| `BUILD SUCCESSFUL` yet `java -jar` fails | Manifest missing `Main-Class` or runtime libs | Check JAR manifest/distribution |
| `NoClassDefFoundError` after deploy | JAR lacks runtime dependencies | Use proper `distZip`/fat jar/image |
| JAR missing resources | Wrong resource source set/`Copy` task | Inspect `jar tf` and build process |
| Wrong artifact filename | Version, `archiveBaseName`, or task output changed | Avoid vague hard-coded wildcards |
| SHA-256 differs after upload/download | Artifact bytes altered/corrupted/mismatched | Halt promotion, inspect artifact store |
| Two clean builds yield different checksums | Timestamps, file order, compiler, generated metadata | Standardize reproducible inputs and diff |
| Deploy job produces a new JAR | Workflow re-ran Gradle | Switch to downloading verified artifact |
| Security scan fails yet pipeline stays green | Job failure not propagated | Fix required status checks |
| Fork PR receives deploy token | Broken CI secret/permission model | Revoke/rotate, enforce protected environments |
| Artifact registry serves wrong version | Mutable tag/filename or wrong URL | Pin immutable digest/version |
| CI unusually slow on clean builds | Download/daemon/JIT/setup overhead | Separate setup vs Gradle execution metrics |
| Build Cache hits yet artifact is wrong | Custom task missing inputs or poisoned | Disable cache, rebuild cleanly, investigate |
| App runs on CI Java 17 yet prod fails | Runtime JDK/OS mismatch | Test target deployment runtime |
| Artifact right yet runtime config wrong | Secrets/env/certs in staging/prod | Keep binary, debug runtime config separately |
| Missing Git LFS/submodules | Incomplete checkout | Fetch exact revision/submodules/LFS objects |
| CI builds unexpected commit | Branch updated between jobs | Pin commit SHA and artifact run ID |
| Release blocked despite artifact present | Digest/approval/signature policy failed | Respect gate, investigate instead of bypassing |

### 21.1. Debugging in Order

1. Identify the source commit and CI run.
2. Check Wrapper/JDK/plugin versions.
3. Confirm checkout fetched all tracked sources/submodules.
4. Inspect task graph, tests, and reports.
5. Inspect dependency locking/verification failures.
6. Inspect JAR/distribution contents and manifest.
7. Run a smoke test on the **packaged artifact**, not just `gradle run`.
8. Compare SHA-256 between verified artifact and downloaded artifact.
9. Verify signing/attestation/provenance if required by policy.
10. Permit deployment only after all checks pass.

Never fix a failure by copying `build/libs` from a developer machine or disabling quality gates.

## 22. Design Questions Before Taking a Pipeline to Production

1. Is the source revision selected by commit SHA or a mutable branch name?
2. Can runner images/JDKs/Wrappers be verified?
3. Does the repository require any generated/untracked files?
4. Are Gradle build scripts/plugins reviewed and version-pinned?
5. Are dependency versions and hashes managed?
6. Under what policy are Build Cache/Configuration Cache used?
7. Do required unit/integration tests actually execute?
8. Do quality/security scans fail the pipeline on violations?
9. Is the deployed artifact a JAR, distribution, or container image?
10. Does the pipeline smoke-test **that exact artifact**?
11. Are `Main-Class`/launchers, resources, and runtime dependencies complete?
12. Are artifact size/digest/manifest verified?
13. Is the artifact uploaded to a store with an immutable ID?
14. Can the release job download the exact artifact by CI run/digest?
15. Is the digest bound to a trusted producer/provenance?
16. Does the deploy job accidentally rebuild?
17. Does production have a compatible JDK/OS and isolated secrets?
18. Could CI secrets reach an untrusted PR?
19. Do deployments enforce approvals/audit logs per policy?
20. Is it clear which digest to roll back to in an incident?

## 23. Hands-On Exercises

**Exercise A — Create the lab project.** Create the Kotlin DSL and Java 17 files from section 5, run `clean check jar`, confirm three JUnit tests ran, and confirm stdout `artifact-verified=true; checksum=55`.

**Exercise B — Inspect JAR structure.** Run `jar tf` and `VerifyJar`, locating `Main-Class` and both class entries. Why does valid structure still not prove runtime startup?

**Exercise C — Missing `Main-Class`.** In a copy of the build script, remove the manifest `Main-Class`. What error does `java -jar` report? Restore before continuing.

**Exercise D — Failing test.** Modify `Calculator.sumTo` to return a wrong value for `n=10`. Why must `check` and JUnit block artifact release?

**Exercise E — Clean vs stale.** Create an untracked output file, then test from a fresh checkout. Why does a clean runner catch hidden dependencies on uncommitted files?

**Exercise F — Lockfile.** Enable dependency locking in a copy, generate a reviewed lock state, then run a build without `--write-locks`. Explain when a lock mismatch fails the build.

**Exercise G — Dependency verification.** Generate verification metadata in a trusted environment, review hashes, and test building in strict mode. Why never bootstrap checksums inside a release job?

**Exercise H — Digest.** Stage the JAR to `verified/app.jar`, generate `SHA256SUMS`, and verify. Flip one byte in the copy and retry verification; describe the failure signal.

**Exercise I — Source SHA.** Create a disposable clone at a commit SHA. Compare with a build from a working tree holding uncommitted files and explain the difference.

**Exercise J — Reproducibility.** Build the same source in two clean environments, compare SHA-256s, and inspect timestamps/toolchains if they differ. Distinguish reproducibility from behavioral correctness.

**Exercise K — Artifact naming.** Add a `sourcesJar`; why is `build/libs/*.jar` insufficient for selecting a production artifact?

**Exercise L — Promote without rebuilding.** Split CI verification and deployment so deploy only downloads the artifact. Explain why `git checkout && ./gradlew jar` in deploy is an anti-pattern.

**Exercise M — CI YAML.** Add workflow `verify-artifact.yml` to a test repo with a Wrapper; identify the roles of `verify-artifact` and `predeploy`, and explain why the PR job lacks deploy secrets.

**Exercise N — JDK mismatch.** Compile with Java 17 toolchain yet run `java -jar` on Java 11. Predict the bytecode compatibility failure and how to verify the target runtime.

**Exercise O — Runtime dependency.** Add Commons Lang to the app's `implementation`. Why can a plain JAR fail `java -jar` without switching to a distribution/uber JAR?

**Exercise P — Signing.** Explain what different guarantees SHA-256 and digital signatures/attestations provide.

**Exercise Q — Containers.** Package the app into a container image: how do you test/promote the exact **image digest** rather than just the `latest` tag?

**Exercise R — Incident response.** Post-deployment, you discover the prod digest differs from the verified digest; outline containment, log inspection, rollback, and policy fixes.

**Exercise S — Zero-test quality gate.** Temporarily move the test source to a wrong directory. Why is `test NO-SOURCE` unacceptable for this release?

**Exercise T — CI security.** Suppose an unreviewed pull request modifies `build.gradle.kts`. Why must deploy credentials never be injected into the job running that PR?

### Self-Check Questions

1. How does building from a clean environment differ from `./gradlew clean` on a developer machine?
2. Does `--no-build-cache` delete the dependency cache?
3. What does `--rerun-tasks` help verify?
4. Why should a fresh checkout pin the commit SHA?
5. At which point in the pipeline should the Gradle Wrapper be verified?
6. How does a Java 17 toolchain differ from the JVM running Gradle?
7. Why can `test NO-SOURCE` be a release gate failure?
8. Does `check` automatically run every integration test in every project?
9. Why is `jar tf` insufficient to prove an application runs?
10. Why should `java -jar` run against the exact JAR being deployed?
11. Which metadata file holds `Main-Class`?
12. Does a plain JAR automatically bundle all external dependencies?
13. How does an `application` distribution differ from a plain JAR?
14. What does SHA-256 verify when the expected digest is trusted?
15. Can you trust a JAR matching a hash file created by an attacker?
16. Why should deploy jobs not rebuild the same source?
17. How does artifact identity differ from a mutable filename?
18. Does dependency locking pin versions or byte integrity?
19. Which artifacts does `verification-metadata.xml` cover?
20. Why not run `--write-verification-metadata` in release CI?
21. How do reproducible archive settings control timestamps and ordering?
22. For what reasons can two clean builds produce different bytes?
23. How does byte-identical differ from behavior-equivalent?
24. When promoting an artifact, is a different checksum acceptable?
25. Should CI build artifacts undergo security scanning/approval?
26. Why should secrets never be embedded inside a JAR?
27. When using container images, should promotion use tags or digests?
28. Why must clean CI on fork PRs never receive deploy secrets?
29. How do Build Scans/Gradle caches affect cleanliness?
30. When artifact verification fails, what is the proper action before deployment?

## 24. Official Documentation

- [Gradle — Testing Java Applications](https://docs.gradle.org/current/userguide/java_testing.html)
- [Gradle — Building Java Applications](https://docs.gradle.org/current/userguide/building_java_projects.html)
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html)
- [Gradle — Best Practices for Security and Reproducible Archives](https://docs.gradle.org/current/userguide/best_practices_security.html)
- [Gradle — Securing Dependencies / Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html)
- [Gradle — Locking Dependency Versions](https://docs.gradle.org/current/userguide/dependency_locking.html)
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html)
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html)
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Gradle — Build Environments](https://docs.gradle.org/current/userguide/build_environment.html)
- [Gradle Actions — Setup Gradle](https://github.com/gradle/actions)
- [GitHub Actions — Upload Artifact](https://github.com/actions/upload-artifact)

**Takeaway:** **Verifying an artifact from a clean environment before deployment** means checking out the exact source commit in a controlled environment, running compilation/tests/quality gates, verifying the exact JAR/distribution/image to be deployed, recording its content digest and provenance, and **promoting that exact verified artifact** through staging/production. `clean` and `--no-build-cache` reduce the risk of stale outputs, yet do not by themselves prove dependencies or artifacts are safe; combine them with dependency locking/verification, smoke tests, hash/signature policies, and approvals. Until you can prove "the deployed artifact is the exact artifact that was verified", you are not ready to release.