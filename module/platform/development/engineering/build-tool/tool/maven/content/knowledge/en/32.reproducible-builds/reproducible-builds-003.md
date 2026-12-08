# Risks from SNAPSHOTs, Version Ranges, and Changing Download Sources in Maven

> **Build Tool Maven · Reproducible Builds**  
> Audience: Maven 3.9.x, Java 17 learners and CI/CD operations teams. The goal is to understand why **the same Git commit and same `pom.xml` across two builds can download different dependencies, use different plugins, or produce JARs with different bytes**, and then design workflows to detect, prevent, and verify them. Includes a runnable POM, Java 17, JUnit 5, Maven Enforcer, dependency graph/repository inspection commands, risk scenario simulations, and a release checklist.

## 1. What Does a "Reproducible Build" Require?

According to the Apache Maven guide on *reproducible builds*, two builds with **the same source code, build environment, and build instructions** must produce the specified artifacts **byte-for-byte identical**. A release build must be independently rebuildable by another party under documented conditions.

This is stronger than both runs printing:

```text
BUILD SUCCESS
```

and stronger than both files being named:

```text
repro-risk-demo-1.0.0.jar
```

The artifact name/Maven GAV only describes expected coordinates; `BUILD SUCCESS` only says goals completed under that run's conditions. To compare bytes, you can use **SHA-256** on the final JAR/POM; if bytes differ, the digest will almost certainly differ. Identical digests indicate identical bytes, but **do not automatically prove the build source is trustworthy or the artifact is signed**.

For a build to truly be reproducible, you must simultaneously control:

1. **Source:** Git commit, submodules, generated sources, additionally fetched resources.
2. **Dependencies:** direct, transitive, test dependencies, BOMs, and parent POMs.
3. **Plugins/extensions:** Maven plugin versions, plugin dependencies, build extensions.
4. **Download sources:** repository URLs, mirrors, proxies, credentials, repository managers, and metadata.
5. **Toolchain:** Maven/JDK/OS, locale, timezone, environment variables.
6. **Build instructions:** profiles, `-D` properties, goals, offline/update flags.
7. **Output:** archive timestamps, file order, line endings, random/generated metadata.
8. **Evidence:** resolved dependency graph, hashes, CI run ID, and published artifacts.

This lesson dives into three risks related to **dependency resolution**:

- **`-SNAPSHOT`:** the same declared version can point to a **newly published binary**.
- **Version ranges:** a requirement allowing **multiple versions** can pick a different version after metadata changes.
- **Changing download sources:** Maven can receive different metadata/POMs/JARs from a mirror, repository manager, or cache even when coordinates stay the same.

### 1.1. Cause Diagram

```text
                 Same Git commit X + pom.xml
                               |
                +--------------+--------------+
                |                             |
          Machine A / CI A              Machine B / CI B
                |                             |
        settings/mirror A              settings/mirror B
        metadata cache A               metadata cache B
                |                             |
        SNAPSHOT build #5               SNAPSHOT build #6
        range picks 3.14.0              range picks 3.20.0
                |                             |
        dependency graph A             dependency graph B
                |                             |
              JAR A                         JAR B
                |                             |
           SHA-256 A                      SHA-256 B
```

**Same POM does not mean same resolved dependency graph.** The dependency graph must be resolved and saved as evidence for **that specific build**.

## 2. SNAPSHOT: Unchanged Version Yet Changing Binary

In Maven, a version like:

```xml
<dependency>
    <groupId>org.example.shared</groupId>
    <artifactId>pricing-api</artifactId>
    <version>1.2.0-SNAPSHOT</version>
</dependency>
```

is a **risk example** (not a real dependency to copy and run). The `-SNAPSHOT` suffix denotes an in-development version that can be published multiple times.

### 2.1. Base SNAPSHOT and Timestamped Snapshot

With a remote Maven repository, a SNAPSHOT under the common model can be published as artifacts distinguished by timestamp and build number. Illustrative example:

```text
pricing-api-1.2.0-20261109.083000-5.jar
pricing-api-1.2.0-20261110.090000-6.jar
```

Both correspond to the logical requirement:

```text
org.example.shared:pricing-api:1.2.0-SNAPSHOT
```

Information inside `maven-metadata.xml` tells the Resolver which timestamped snapshot version to use according to current metadata.

**Do not treat timestamped filename conventions as fixed across all repositories.** Local repository layout, caching, snapshot metadata, and server rules can vary.

### 2.2. Two Builds at Different Times

| Point in Time | Source/POM | Remote Metadata | Downloaded Dependency |
| --- | --- | --- | --- |
| Monday morning | Git commit X; `1.2.0-SNAPSHOT` | Points to build #5 | Snapshot JAR #5 |
| Tuesday | Git commit X; same POM | Points to build #6 | Snapshot JAR #6 |
| Later, offline machine | Git commit X; same POM | Remote not accessed | Uses snapshot in local cache (if present) |

Even when application code does not change, compile/test/runtime behavior can change if the snapshot dependency's API or implementation changes.

### 2.3. `updatePolicy` Controls When to Check for Updates, Not Byte Locking

Maven supports repository policies:

```xml
<snapshots>
    <enabled>true</enabled>
    <updatePolicy>daily</updatePolicy>
</snapshots>
```

Values listed in Maven documentation:

| `updatePolicy` | Meaning |
| --- | --- |
| `always` | Attempts to check for updates whenever appropriate |
| `daily` | Once per day; typically the default |
| `interval:X` | Rechecks after X minutes, e.g. `interval:60` |
| `never` | Does not automatically check for updates periodically per policy |

**Do not mistake `never` for a dependency lockfile.** It only reduces update checks, which can leave machine A using an old cache while machine B gets a different snapshot on its initial download. It can also prevent a cached machine from seeing new fixes, creating operational risk.

### 2.4. `-U`, `-o`, and Caching Do Not Solve the Root Problem

The commands:

```bash
mvn -U clean verify
mvn -o clean verify
```

serve different purposes:

- `-U` instructs Maven to recheck SNAPSHOT/metadata updates per the Maven version's semantics, helping fetch newer snapshots or detect updated metadata.
- `-o` enables **offline mode**, making no attempt to download from remote; the build succeeds only if required dependencies/plugins/metadata are already in the cache.

**`-U` does not pin a snapshot**; it can cause results to change. **`-o` does not automatically guarantee reproducibility**; it only relies on whatever the machine happens to hold. Two offline machines with different local caches can still have different inputs.

### 2.5. Why Are Snapshots Useful in Development Yet Dangerous for Releases?

In the development loop, `-SNAPSHOT` is convenient for testing upcoming APIs. In release builds or builds requiring auditability, it creates problems:

- Hard to accurately reproduce an old build from its GAV.
- Same visible version in the POM yet bytes can change.
- CI and developer machines can resolve different snapshot metadata.
- An SBOM or audit record listing only base `1.2.0-SNAPSHOT` may omit the actual snapshot build.
- Rebuilds or rollbacks may download a different artifact than the one tested.

**Practical policy:** snapshots may be permitted on controlled development branches; **ban snapshot dependencies in release pipelines**, or if an organization grants an exception, lock/record the **timestamped artifact + digest and repository origin**, store immutable bytes, and explicitly disclose the risk.

## 3. Version Ranges: Same Requirement, Different Selected Version

Maven allows dependency version requirements. Example:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>[3.10,4.0)</version>
</dependency>
```

This is an **anti-pattern when the goal is a reproducible release**, not the configuration of the runnable POM below.

`[3.10,4.0)` means **at least 3.10 (inclusive), less than 4.0 (exclusive)**. The resolver can pick the highest version satisfying hard constraints and known metadata; newly published versions can change the selection compared to before.

### 3.1. Version Requirement Syntax

| Syntax | Meaning |
| --- | --- |
| `3.14.0` | Soft version requirement, though Maven dependency mediation can still affect a multi-branch graph |
| `[3.14.0]` | Hard constraint allowing only `3.14.0` |
| `[3.10,4.0)` | From 3.10 inclusive up to below 4.0 |
| `(,2.0]` | Versions up to 2.0 inclusive |
| `[1.5,)` | From 1.5 upward, no upper bound |
| `(,1.0],[1.2,)` | Allows up to 1.0 or 1.2 and above; excludes the gap between |

The Apache Maven POM Reference distinguishes **soft requirements** (e.g. `1.0`) and **hard requirements** (e.g. ranges). A set of hard requirements with an empty intersection causes resolution to fail rather than arbitrarily picking a version.

### 3.2. Example Data Illustrating Instability

These are **illustrative assumptions**, not the actual release history of `commons-lang3`:

```text
POM: dependency version = [3.10,4.0)

Repository metadata at T1:
  3.12.0
  3.14.0
=> Maven may select 3.14.0

Repository metadata at T2:
  3.12.0
  3.14.0
  3.20.0
=> Maven may select 3.20.0
```

Same Git commit, same POM, and command:

```bash
mvn clean verify
```

do not guarantee the same dependency graph if range resolution results have changed. An old local cache can hide this shift on a developer's machine.

### 3.3. Important Warning: Range `< 2.0` Does Not Mean Only Stable `1.x` Releases

The Maven POM Reference notes that an expression like:

```text
[1.0,2.0)
```

can include pre-releases like `2.0-rc1`, because `2.0-rc1` compares less than `2.0`. In other words, ranges **do not automatically understand your team's semantic versioning policy**.

When building safe release rules, do not treat an open range as a way to "automatically receive only stable patches". Pin an explicit version after reviewing changelogs, compatibility, and the dependency graph.

### 3.4. `LATEST` and `RELEASE` Are Also Dynamic Versions

Legacy examples:

```xml
<version>LATEST</version>
```

or:

```xml
<version>RELEASE</version>
```

depend on repository metadata and should not be used in reproducible release POMs. These tokens are not a reliable way to "always automatically get the newest safe version". The Enforcer rule `banDynamicVersions` can forbid them alongside SNAPSHOTs and ranges.

### 3.5. Is Pinning an Exact Version Enough?

No. Changing:

```xml
<version>[3.10,4.0)</version>
```

to:

```xml
<version>3.14.0</version>
```

eliminates **one source of dynamic selection**. However, builds can still differ if:

- Transitive dependencies have different policies.
- Parent/BOM/plugin versions are unstable.
- The repository manager permits overwriting bytes of release `3.14.0`.
- Profiles/settings activate different repositories.
- JDK/plugin/toolchain/output timestamps differ.

Therefore, **direct pinning + saving resolved dependency graph + repository control + hash comparison** must work together.

## 4. Changing Download Sources: Same GAV Yet Different Data Received

Maven determines where to fetch artifacts from multiple sources:

- **Repositories** under `<repositories>` in the POM or inherited/related POMs.
- **Plugin repositories** under `<pluginRepositories>`; plugins and plugin dependencies use separate resolution mechanisms from application dependencies.
- **Profiles** in POMs and `settings.xml`, depending on activation conditions.
- **Super POM**, which typically supplies Maven Central.
- **Mirrors** in `settings.xml` that can route repositories to another repository manager.
- **Local repository** (`~/.m2/repository` by default, configurable otherwise).
- **Parent POMs, BOM imports, and plugin/build extensions** can also trigger metadata/artifact downloads.

A POM without explicit repository URLs does not mean Maven skips network downloads: it can use Central from the Super POM, user configuration, or mirrors provided by CI.

### 4.1. Example Repository Policy in a POM

An **illustrative** configuration, not part of the runnable POM:

```xml
<repositories>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.invalid/maven/releases</url>
        <releases>
            <enabled>true</enabled>
            <updatePolicy>daily</updatePolicy>
            <checksumPolicy>fail</checksumPolicy>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
```

`repo.example.invalid` is an **intentionally non-functional URL**, illustrating where to substitute an organization's repository manager. With Maven Central, there is **no need** to add a dummy repository to run the lab.

The configuration above specifies that the declared repository **does not serve SNAPSHOTs**. It **does not automatically forbid snapshots from all other sources** if active profiles or other repositories are still allowed to serve snapshots.

`checksumPolicy=fail` enforces strict reaction when checksums are missing/mismatched during download under Maven's mechanism. It **does not replace signatures/trusted provenance** if an attacker controls both the artifact and its adjacent checksum.

### 4.2. `pluginRepositories` Must Be Examined Separately

A build may pin `commons-lang3:3.14.0`, yet Maven needs to download Compiler/Surefire/JAR/Enforcer plugins. If plugin versions are omitted or plugin repositories/mirrors change:

- The selected plugin may differ.
- The plugin's own dependencies may differ or fail to download.
- Output may differ even if the application dependency graph is unchanged.
- The Maven build may fail before compilation even starts.

Do not inspect only `dependency:tree` and conclude that **all** build inputs are locked. Standard `dependency:tree` describes the **project dependency graph**, not a complete list of every executing plugin binary/extension.

### 4.3. Mirrors in `settings.xml`

Example **for configuration understanding only**; replace the URL with an approved source before use:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <mirrors>
        <mirror>
            <id>company-maven-manager</id>
            <mirrorOf>*</mirrorOf>
            <url>https://repo.example.invalid/maven-group</url>
        </mirror>
    </mirrors>
</settings>
```

`mirrorOf=*` routes matching repositories to the mirror, subject to exceptions/behavior under Maven rules. This is a **routing policy**, not a version lock.

Why can a build differ between two days even if the mirror URL is unchanged? The repository manager may change upstream group configurations, access permissions, artifact caches, retention, rewrite policies, or remote metadata. Keeping the endpoint URL identical **does not guarantee identical bytes**.

### 4.4. What Does a Repository Manager Solve?

A controlled repository manager can:

- Permit only approved upstream repositories.
- Cache metadata/artifacts and enforce access control.
- Block overwriting release versions.
- Restrict SNAPSHOTs to development environments.
- Enforce checksum/signature policies.
- Record audit logs and artifact origins.

**However:** a mirror/cache manager does not by itself replace pinning versions or storing digests. If the manager changes upstreams or clears its cache, a rebuild can still fetch different data. For critical releases, maintain **immutable copies of artifact inputs** or verify digests/attestations.

### 4.5. Repository Ordering and Selection Is Not Simply the First URL

Maven Resolver considers repositories from the effective model/settings, mirror mappings, release/snapshot policies, local cache, and metadata. Do not naively assume the order of `<repository>` lines in a source POM is **sufficient** to determine which file is downloaded.

Verify **effective settings**, **effective POM**, controlled debug logs, and artifact origins/repository manager audits during investigations.

## 5. Local Cache: A Common Source of Noise in Reproducible Build Tests

Default directory on Linux/macOS:

```text
~/.m2/repository/
```

On Windows typically:

```text
%USERPROFILE%\.m2\repository\
```

However, the actual path can differ based on `settings.xml` or `-Dmaven.repo.local=...`.

The cache may contain:

- JAR/POM artifacts from previous downloads.
- `maven-metadata-*.xml` for ranges/snapshots.
- `_remote.repositories` tracking info.
- `.lastUpdated` for failed downloads or metadata update state.
- Plugin versions and transitive dependencies.

**Two different caches represent two potentially different input sets.** Running the same POM offline on two machines is not inherently reproducible.

### 5.1. `mvn -o` Is Not a Lockfile

```bash
mvn -o clean verify
```

may succeed on machine A because its cache is complete, fail on machine B due to a missing plugin, or use an older SNAPSHOT on machine C. Offline means **no network access**, not **all cached bytes validated against a release manifest**.

### 5.2. `mvn -U` Is Not a Way to "Guarantee Latest and Stable"

```bash
mvn -U clean verify
```

can refresh metadata/snapshots, which can also make the build differ from the previous run. If the upstream artifact was modified or metadata is broken, `-U` may expose the problem rather than fix the root cause.

`-U` **does not turn a mutable release artifact into an immutable one**, does not verify cryptographic provenance, and does not lock range selection.

### 5.3. Do Not Delete Everyone Else's Cache to Debug

When comparing two builds, **use a separate local repository per build**, for example:

```bash
mvn -B -Dmaven.repo.local=/tmp/m2-repro-a clean verify
```

In CI, allocate an isolated workspace-local repo and use a policy-enforced repository manager. Do not run `rm -rf ~/.m2/repository` as a default step, as it can disrupt unrelated workflows.

### 5.4. Cache Checksums and Source Verification

If you receive a checksum error, **do not** disable verification with an `ignore` setting just to turn the build green. Check:

1. Which source actually served the artifact.
2. Whether the expected checksum came from a trusted source.
3. Whether the repository manager/mirror served an out-of-sync artifact and checksum.
4. Whether there is a stale cache or partial download.
5. Whether there are signs of upstream artifact overwrite/tampering.

In Maven, depending on version, `-C` enforces strict checksums on download while `-c` allows lax behavior; **do not use lax mode to legitimize artifacts with integrity mismatches**.

## 6. Anti-Patterns vs. Stable Configurations

| Item | Risky Approach | More Stable Approach |
| --- | --- | --- |
| Dependency version | `1.2.0-SNAPSHOT` | Controlled, byte-verified release `1.2.0` |
| Version range | `[3.10,4.0)` | Explicitly choose `3.14.0` |
| Version lookup | `LATEST`, `RELEASE` | Pin exact version |
| Maven plugin version | Omit `<version>` | Pin plugin version |
| Parent POM | `2.0-SNAPSHOT` | Released parent version with immutable coordinates |
| BOM import | Version range | Explicit release BOM version and test consumer |
| Mirror | Different mirror URL per runner | Standardized repository manager configuration |
| Snapshots policy | `always` for releases | Ban/exclude snapshots in releases; development as needed |
| Release artifact overwrite | Allow replacing JAR/POM at same GAV | Immutable release repository |
| Local repository | Unverified personal cache | Isolated CI repo, resolved deps recorded |
| Archive timestamps | Current time per build | `project.build.outputTimestamp` and compatible plugins |
| Source/JDK | Build from arbitrary branch/JDK per machine | Exact Git commit, clear toolchain/policy |
| Evidence | Only record "BUILD SUCCESS" | Tree, toolchain, inputs, digest, and run record |

**No single switch turns every project reproducible.** Multiple layers of control are required.

## 7. Safe Java 17 Demo: Maven POM Pinning Versions and Rejecting Dynamic Deps

The demo uses:

- **Java 17**, Maven **3.9.x**.
- `commons-lang3:3.14.0` in **compile scope**, fixed version.
- JUnit Jupiter `5.11.4` in **test scope**, fixed version.
- Compiler, Surefire, JAR, Resources, and Clean plugins all pinned.
- **Maven Enforcer Plugin 3.6.3** with `banDynamicVersions`, `requireReleaseDeps`, `requireReleaseVersion`.
- `project.build.outputTimestamp` set to a fixed value.
- No extra remote repositories declared, as Maven Central or a valid repository manager is handled by the environment configuration.

### 7.1. File Structure

```text
repro-risk-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/org/example/repro/ReproMain.java
    └── test/
        └── java/org/example/repro/ReproMainTest.java
```

Directories are written in abbreviated path form; when creating them in practice, package `org.example.repro` must match directory `org/example/repro`.

### 7.2. Complete `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>repro-risk-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Repro Risk Demo</name>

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
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.3</version>
                <executions>
                    <execution>
                        <id>no-dynamic-release-inputs</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <banDynamicVersions>
                                    <allowSnapshots>false</allowSnapshots>
                                    <allowRanges>false</allowRanges>
                                    <allowLatest>false</allowLatest>
                                    <allowRelease>false</allowRelease>
                                </banDynamicVersions>
                                <requireReleaseDeps />
                                <requireReleaseVersion />
                                <requireMavenVersion>
                                    <version>[3.9,4.0)</version>
                                </requireMavenVersion>
                                <requireJavaVersion>
                                    <version>[17,)</version>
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

**Exact explanation:**

1. `commons-lang3` uses a **fixed version** and is a compile dependency.
2. `junit-jupiter` serves tests only; the test dependency graph is also an input that needs control.
3. Build plugin versions are pinned; it does not rely on implicit default plugin versions.
4. Enforcer runs the `enforce` goal at **`validate`**, catching policy violations before compile/package.
5. `banDynamicVersions` detects ranges, `LATEST`/`RELEASE`, and `-SNAPSHOT` in dependency inputs per the rule's semantics.
6. `requireReleaseDeps` forbids SNAPSHOT dependencies within the rule's scope; `requireReleaseVersion` forbids the project itself being a SNAPSHOT version. These rules have distinct targets.
7. `requireMavenVersion` and `requireJavaVersion` enforce **thresholds/major compatibility**, **not exact Maven patch/JDK vendor pins**. CI must separately configure a specific toolchain for stricter repeatability.
8. `project.build.outputTimestamp` guides reproducible archive timestamps for supporting plugins; **it does not guarantee dependency inputs stay stable**.
9. Enforcer rules **do not verify cryptographic trust of the repository**, do not guarantee release artifacts at the same GAV are never overwritten, and do not replace comparing resolved digests.

### 7.3. `src/main/java/org/example/repro/ReproMain.java`

```java
package org.example.repro;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class ReproMain {
    private ReproMain() {
    }

    public static String normalize(String value) {
        String cleaned = StringUtils.trimToEmpty(value);
        return StringUtils.upperCase(cleaned, Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println(
                "REPRO DEMO: " + normalize(" stable "));
    }
}
```

The application actually uses **Apache Commons Lang** at runtime. `Locale.ROOT` keeps uppercase behavior independent of the runner's current locale in the example.

### 7.4. `src/test/java/org/example/repro/ReproMainTest.java`

```java
package org.example.repro;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ReproMainTest {
    @Test
    void normalizesWhitespaceAndCase() {
        assertEquals("STABLE", ReproMain.normalize(" stable "));
    }

    @Test
    void normalizesNullToEmpty() {
        assertEquals("", ReproMain.normalize(null));
    }
}
```

Two tests have clear assertions and exercise the actual implementation containing the third-party dependency. Surefire 3.6.1 + JUnit Jupiter 5.11.4 discover the test class via the `*Test` convention.

### 7.5. Building

In the `repro-risk-demo/` directory:

```bash
java -version
mvn -version
mvn -B -ntp clean verify
```

When the repository and plugins resolve successfully, typical output files are:

```text
target/classes/org/example/repro/ReproMain.class
target/test-classes/org/example/repro/ReproMainTest.class
target/surefire-reports/TEST-org.example.repro.ReproMainTest.xml
target/repro-risk-demo-1.0.0.jar
```

**Expected** test result line:

```text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
```

That content is not the entire Maven stdout, which can vary by Maven/OS version.

### 7.6. Running the Application with Exec Maven Plugin

The main JAR is a normal **thin JAR** and the POM has not configured `Main-Class`. It also depends on `commons-lang3` at runtime. Therefore **do not** run `java -jar target/repro-risk-demo-1.0.0.jar` without a classpath and manifest.

A convenient way for the lab is invoking Exec Maven Plugin explicitly with a **pinned version**:

```bash
mvn -B -q org.codehaus.mojo:exec-maven-plugin:3.5.1:java -Dexec.mainClass=org.example.repro.ReproMain
```

Exec Plugin constructs the appropriate project classpath for the `java` goal and calls the main class. The **stdout of Java main itself** is:

```text
REPRO DEMO: STABLE
```

`-q` reduces Maven logging; any plugin/repository warnings on stderr or in CI must still be reviewed separately. Do not call the output "bit-for-bit reproducible" merely because the stdout string is correct.

### 7.7. If Running Manually with `java -cp`

Include both **compiled classes and the `commons-lang3` JAR** on the classpath:

**Linux/macOS with default local repo:**

```bash
java -cp "target/classes:$HOME/.m2/repository/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar" org.example.repro.ReproMain
```

**Windows PowerShell with default local repo:**

```powershell
java -cp "target/classes;$HOME\.m2\repository\org\apache\commons\commons-lang3\3.14.0\commons-lang3-3.14.0.jar" org.example.repro.ReproMain
```

Both apply only when the JAR is already downloaded into the **default local repository**. If using `-Dmaven.repo.local=...`, substitute that path accordingly. The classpath separator is `:` on Unix and `;` on Windows.

## 8. Creating Three Risk Scenarios to Observe

**Do not modify the runnable POM in Section 7 and assume it remains safe.** The snippets below are **intentionally risky illustrative configurations** for learning the mechanism; revert to pinned versions when done.

### 8.1. Scenario A — SNAPSHOT Dependency

Replace the compile dependency version with a hypothetical example:

```xml
<dependency>
    <groupId>org.example.shared</groupId>
    <artifactId>pricing-api</artifactId>
    <version>2.1.0-SNAPSHOT</version>
</dependency>
```

This **is not an artifact claimed to exist** on Maven Central. If your team has a real SNAPSHOT repository, you can try it on a **development branch** and record the resolved snapshot artifact and checksum.

Enforcer rules `banDynamicVersions`/`requireReleaseDeps` in the lab POM will reject SNAPSHOTs per release policy when the configuration is applied. That is the **desired outcome for releases**.

### 8.2. Scenario B — Version Range

Change the version:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>[3.10,4.0)</version>
</dependency>
```

With Enforcer active, the build is designed to **fail at policy enforcement**, rather than silently picking a version and proceeding to release. To observe resolver behavior in a test environment, you can use a separate sandbox project without release policies enabled, run the dependency tree, and record the exact resolved version at different times.

**It is not recommended** to turn off Enforcer on a release pipeline to demonstrate risks; an isolated sandbox separate from production is a better-controlled approach.

### 8.3. Scenario C — Mirror Returning Different Artifacts

Keep exact `commons-lang3:3.14.0` but change `settings.xml` to route through two different mirrors (in two sandbox environments). If one mirror returns different bytes or lacks checksums, the same GAV still does not prove the input was preserved.

The safe way to learn is **comparing digests provided by the environment**, rather than fabricating a fake JAR and uploading it to a shared repository. With the public Central repository, use legitimate sources; if you need to test intentional corruption, do so in an **isolated local repository** or test fixture without touching production repositories.

## 9. Inspecting the Actual Dependency Graph, Not Just Reading the POM

Maven Dependency Plugin provides the goal:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

It reports the **resolved** graph, including transitive dependencies and effective versions. With plugin version 3.7.0 or newer, `tree` can output JSON:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -DoutputType=json -DoutputFile=target/dependency-tree.json
```

**Purpose:** captures a point-in-time snapshot of the graph during the build, assisting diffs between CI runs or reconstructing version mediation decisions. It is **not** a lockfile that Maven automatically reads to force future builds to choose identically.

### 9.1. What `dependency:tree` Tells You vs. What It Does Not

| Useful for Seeing | Cannot Conclude from the Tree Alone |
| --- | --- |
| Resolved GAVs, scopes, and transitive dependencies | SHA-256 of each JAR |
| Final version after mediation | Exact URL/origin that supplied the bytes |
| Conflicts/omissions based on parameters | All plugin dependencies and extension binaries |
| Module/library relationships | Byte-for-byte identical build output |
| Version chosen by a range in the current run | Which version will be chosen in a future run |

For a stronger release input inventory, also store artifact digests, POM digests, repository origins, and plugin versions. That data requires additional CI/tooling steps and does not appear automatically in `dependency:tree`.

### 9.2. `dependency:list-repositories`

Maven Dependency Plugin has a goal listing repositories involved in dependency resolution:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:list-repositories
```

This command helps investigate which repositories project dependencies saw. However, **the repository list does not replace checking mirror mappings/proxies or logs showing where artifacts were actually served from**.

### 9.3. `help:effective-pom` and `help:effective-settings`

To inspect configuration sources:

```bash
mvn -B help:effective-pom -Doutput=effective-pom.xml
mvn -B help:effective-settings -Doutput=effective-settings.xml
```

Both commands reveal the **effective model/configuration** after inheritance/profiles/settings per the resolved plugin version. They do not directly provide hashes of individual binary artifacts.

**Security:** effective settings and debug logs can contain internal configuration, proxy/repository URLs, or sensitive values depending on plugin/log masking. Do not upload full files publicly without review. CI should store redacted versions in protected channels.

### 9.4. Searching for SNAPSHOTs or Ranges Across Source POMs and Graphs

Searching POMs for:

```text
-SNAPSHOT
<version>[ 
<version>(
LATEST
RELEASE
```

is only a **preliminary static check**. `dependencyManagement`, properties, parent POMs, BOM imports, and active profiles can affect the final result. Therefore, combine **POM source**, **effective POM**, and **resolved graph**, together with Enforcer in the lifecycle.

Not marking a project safe simply because the main `pom.xml` lacks the `-SNAPSHOT` string.

## 10. Enforcer to Block Dynamic Versions Before Release

Maven Enforcer Plugin supports **built-in rules**:

| Rule | Purpose |
| --- | --- |
| `banDynamicVersions` | Forbids ranges, `LATEST`, `RELEASE`, SNAPSHOT per policy |
| `requireReleaseDeps` | Forbids SNAPSHOT dependencies |
| `requireReleaseVersion` | Forbids the project artifact itself from being a SNAPSHOT |
| `requirePluginVersions` | Warns/fails if plugins lack versions within the checked scope |
| `dependencyConvergence` | Checks that the graph has no non-convergent versions per rule |
| `requireUpperBoundDeps` | Checks that resolved versions are not lower than requested by any dependency path |

In the lab POM, the first three rules are enabled. If a team wants to enable `requirePluginVersions` or `dependencyConvergence`, it must check default lifecycle bindings/plugins, parent POMs, and the project's transitive graph; do not assume every failure is a Maven bug.

### 10.1. Does `banDynamicVersions` Solve All Nondeterminism?

No. This rule helps **detect dynamic dependency version declarations**. It does not prevent a repository from serving different bytes at the **same release GAV**, does not validate upstream mirrors, and does not freeze the JDK.

Use it as a **one-layer quality gate**, alongside repository immutability, approved mirrors, and digest verification.

### 10.2. Is `requireReleaseDeps` Equivalent to `banDynamicVersions`?

No. `requireReleaseDeps` targets SNAPSHOT dependencies. `banDynamicVersions` has broader scope: ranges, `LATEST`, `RELEASE`, and snapshots. Running both has some overlap, yet makes the policy read clearly: releases use neither snapshots nor other dynamic version schemes.

### 10.3. `requirePluginVersions` and Missing Default Plugin Versions

Even when `<build>` pins compiler/surefire/jar, other lifecycle phases may invoke plugins not explicitly listed (install/deploy/resources/clean depending on config). If enabling `requirePluginVersions`, **pin the corresponding plugins** before setting a fail policy, especially in shared parent POMs.

Do not simply add the rule and assume a build failure means "a dependency version range was found" when the real cause is a missing plugin version.

### 10.4. BOMs and `dependencyManagement` Are Not Lockfiles

A BOM can centralize version definitions:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is an illustrative fragment; the BOM artifact is not claimed to exist. If BOM version `1.0.0` is **immutable** and its contents are protected, it helps multiple modules apply consistent versions.

However:

- A BOM can still contain dynamic dependency versions.
- A repository could allow overwriting at the same GAV.
- Plugin versions are not automatically managed by a BOM.
- There is no BOM locking mechanism that freezes the entire transitive graph/digests.

**A BOM helps manage versions; locking/preserving binary inputs still requires separate processes.**

## 11. Repository and Mirror Policy for Release CI

Release CI should share a common configuration for the repository manager, permissions, and upstreams.

An illustrative `settings.xml` routing all repository lookups through a single manager:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <mirrors>
        <mirror>
            <id>approved-manager</id>
            <mirrorOf>*</mirrorOf>
            <url>https://repo.example.invalid/group</url>
        </mirror>
    </mirrors>
</settings>
```

The `.invalid` URL **cannot actually run**. Its purpose is to show configuration placement; replace it with the organization's trusted mirror and supply credentials via secure CI settings (if needed).

### 11.1. Unified Routing Is Not an Immutability Policy

A proper manager can:

- Enforce an upstream whitelist.
- Avoid caching from arbitrary repositories.
- Block overwriting release coordinates.
- Separate snapshot repositories from release repositories.
- Protect metadata and checksums.
- Record audit logs for tracing download origins.

However, if operators change upstreams/manager settings or the mirror does not lock release artifacts, `mirrorOf=*` alone does not freeze bytes.

### 11.2. Release and Snapshot Policy in POM/Settings

Fragment suitable for a release-only repository:

```xml
<repository>
    <id>approved-releases</id>
    <url>https://repo.example.invalid/releases</url>
    <releases>
        <enabled>true</enabled>
        <updatePolicy>daily</updatePolicy>
        <checksumPolicy>fail</checksumPolicy>
    </releases>
    <snapshots>
        <enabled>false</enabled>
    </snapshots>
</repository>
```

A similar `pluginRepository` may be necessary if the manager enforces separate policies for plugin resolution. Setting `snapshots=false` on **one repository** is not proof that all repositories have snapshots disabled.

**Do not hardcode credentials in the POM.** Server credential repo IDs in `settings.xml` must match actual mirror/repo IDs under Maven's authentication model.

### 11.3. Test Environments Must Use the Same Sources as Release

Typical risk:

```text
Developer: Central directly
Pull request CI: proxy mirror A
Release CI: repository manager B
Production rebuild: local cache C
```

The same POM may download different metadata or artifacts. Organizations should standardize repo manager/snapshot policies, save resolved graphs/hashes, and verify across environments.

If a release must be rebuildable years later, a live mirror dependent on the current Internet may not suffice; adequate artifact retention/archives are needed.

## 12. Properly Comparing Two Independent Builds

Do not run twice sequentially in the same workspace/cache and claim "reproducibility proven"; both may use the same cache and skip remote resolution.

A stricter test:

1. Check out the **exact same commit/tag** into two separate clean workspaces.
2. Use the **same Maven/JDK versions** or document any intentional difference.
3. Apply the **same `settings.xml`/active profiles** and approved mirrors.
4. Provide **two separate local repositories**.
5. Run the same build command without skipping tests/quality gates.
6. Save resolved dependency trees and toolchain metadata.
7. Compute the SHA-256 of the **final artifact** after `package/verify`.
8. Compare JAR byte digests and test results.
9. If hashes differ, inspect archive entries, timestamps, compiler/toolchain/plugins/dependencies.
10. If digests match, clearly state the compared artifact/env scope—do not claim source integrity is proven by hash alone.

### 12.1. Linux/macOS Example

Suppose two independent checkouts are prepared:

```text
workspace/repro-a/
workspace/repro-b/
```

Each workspace can run with its own repo cache:

```bash
cd workspace/repro-a
mvn -B -ntp -Dmaven.repo.local=/tmp/m2-repro-a clean verify
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -DoutputType=json -DoutputFile=target/tree-a.json

cd ../repro-b
mvn -B -ntp -Dmaven.repo.local=/tmp/m2-repro-b clean verify
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -DoutputType=json -DoutputFile=target/tree-b.json
```

**Note:** the `dependency:tree` command also needs the corresponding `-Dmaven.repo.local` if it should read from that isolated cache; the separated commands above demonstrate the graph check, whereas real CI must include that property on the dependency plugin call too. Do not let a diagnostic command silently reuse the standard cache.

Compare output SHA-256 hashes:

```bash
sha256sum workspace/repro-a/target/repro-risk-demo-1.0.0.jar
sha256sum workspace/repro-b/target/repro-risk-demo-1.0.0.jar
```

If currently inside a subdirectory after the `cd` commands, use the **appropriate actual paths**. These commands illustrate running from the **parent directory** containing `workspace/repro-a` and `workspace/repro-b`; do not run them verbatim from `workspace/repro-b` without adjusting paths.

### 12.2. Windows PowerShell Example

When two workspaces `repro-a` and `repro-b` are in the same directory:

```powershell
Get-FileHash -Algorithm SHA256 .\repro-a\target\repro-risk-demo-1.0.0.jar
Get-FileHash -Algorithm SHA256 .\repro-b\target\repro-risk-demo-1.0.0.jar
```

Output may print SHA-256 in uppercase while Bash prints lowercase. Normalize case when comparing hex digests.

### 12.3. Comparing Dependency Graphs

`tree-a.json` and `tree-b.json` show effective/resolved versions. Detailed formatting can vary across Dependency Plugin versions; `3.11.0` was pinned to reduce unexpected changes.

**Note:** matching trees **do not prove that each dependency's bytes match**. If a manager allows overwrites, the same `groupId:artifactId:version` can still return different artifact bytes. For deep audits, store actual checksums for project dependencies and plugin artifacts.

### 12.4. When Artifacts Are Not Reproducible from the Start

Analyze causes layer by layer:

```text
Different source commit?          -> Fix checkout/tag
Different Maven/JDK?              -> Pin toolchain
Different dependency graph?       -> Pin versions/Enforcer/mirror
Same graph yet different bytes?   -> Compare dependency JAR/POM digests
Same inputs yet different JAR?    -> Archive timestamps, file order, compiler,
                                     generated files, locale, OS line endings
```

Do not immediately add `-o` or delete caches to "fix" a hash mismatch; determine the root cause first.

## 13. "Lockfiles" in Maven: What Exists and What Doesn't?

Ecosystems like npm/pnpm/Cargo/Gradle have their own locking/verification mechanisms. In standard Maven 3.x, **`pom.xml` plus `dependencyManagement` does not provide a complete lockfile containing exact transitive versions and SHA-256s of every artifact** in a way that flipping one flag guarantees all download sources.

Options to increase control:

- Pin direct dependency versions and plugin versions.
- Use BOMs/parent POMs published as immutable versions.
- Run Maven Enforcer to forbid dynamic versions.
- Save JSON `dependency:tree` of releases.
- Save checksums of resolved input JAR/POM/plugin artifacts via appropriate CI tooling.
- Use an approved/immutable repository manager and artifact retention.
- Use Maven Wrapper to select a consistent Maven distribution/version (also verify wrapper/distribution provenance).
- Pin the JDK toolchain and build environment image.
- Generate SBOMs/build provenance and sign attestations if required by the organization.

### 13.1. Why Not Just Use `dependency:go-offline`?

Dependency Plugin has a goal that downloads dependencies/plugins to assist offline builds:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:go-offline
```

It helps **prefetch/cache**, yet does not lock versions, does not guarantee all future dynamic plugins are cached, and does not cryptographically authenticate artifact inputs.

An offline build can still fail if it needs an unprefetched plugin/report goal or profile-dependent config. Even if the goal succeeds, snapshots/versions/bytes still need inspection.

### 13.2. Why Is `dependency:tree` Insufficient for Rollbacks?

If `tree.json` records `org.example:api:1.2.0-SNAPSHOT` today and tomorrow the same base SNAPSHOT holds a different binary, the tree text **can look identical**. You need the timestamped snapshot identity/digest and preserved bytes. Release rollbacks must select the **exact previously deployed binary**, not just dependency text.

## 14. Snapshot, Range, and Repository Risks in Critical Builds

### 14.1. Release Artifact Has a SNAPSHOT Project Version

Even if all dependencies are releases, if the project itself has:

```xml
<version>1.0.0-SNAPSHOT</version>
```

it is not a fixed release coordinate. Maven Enforcer `requireReleaseVersion` helps block this project version style in release policies.

### 14.2. Parent POM or BOM Is a SNAPSHOT

A child project may have every direct dependency pinned while using parent:

```xml
<parent>
    <groupId>org.example</groupId>
    <artifactId>build-parent</artifactId>
    <version>4.0.0-SNAPSHOT</version>
</parent>
```

The parent can alter build plugin configs, compiler options, profiles, or properties, changing the artifact without modifying the child POM. This is an illustrative fragment, not a real parent artifact.

**Do not scan only `<dependencies>`.** Check parents, imported BOMs, build plugins, `pluginManagement`, and extensions. Enforcer rules have specific scopes; when policy must cover the entire input graph, check outside Maven as well.

### 14.3. Unpinned Plugin Version

A project leaving:

```xml
<plugin>
    <artifactId>maven-compiler-plugin</artifactId>
</plugin>
```

can pick a version determined by effective parent/`pluginManagement`/default mechanisms, and when the environment upgrades, behavior changes. Pin effective plugin versions and record `mvn -version`; do not confuse plugin dependencies with application dependencies.

### 14.4. Repository Overwriting a Release

A repository misconfiguration might allow uploading a different file under the same GAV `org.example:api:1.2.0`. Both the POM and `dependency:tree` will still show version `1.2.0`.

Verify via **artifact digests** and repository immutability/audit logs. Snapshot `updatePolicy` does nothing to prevent overwriting release bytes.

### 14.5. Proxy/Mirror Serving Stale Metadata

A mirror that has not refreshed `maven-metadata.xml` may choose an old range version or old snapshot. `-U` may not resolve it if the upstream mirror has not synced; investigate cache TTLs, remote sync, and proxy rules.

### 14.6. Repository Removed or Domain Changed

Historical rebuilds can fail because artifacts are no longer downloadable. This also violates reproducibility over time, even if no new binary is produced. Maintain artifact input/repository retention per SLA and test recovery plans.

### 14.7. Same Dependency Version Yet Different Type/Classifier

Maven coordinates also include `type`/`classifier` when applicable. If a build uses the `tests` classifier, a different native artifact, or a platform-specific classifier, **comparing only `groupId`/`artifactId`/`version` is incomplete**. Record exact resolved artifact coordinates and checksums.

### 14.8. Plugin Version Ranges Are Not Dependency Ranges

For plugin declarations, Maven has a separate plugin resolution model and `pluginManagement`; Enforcer `banDynamicVersions` targets dependency versions per rule, **not replacing plugin version auditing**. Use `requirePluginVersions` and control plugin repositories for stricter policy.

### 14.9. Annotation Processors Fetching from Remote

Java annotation processors, code generators, or Maven plugins may download external binaries, call network APIs, or emit timestamps. Keeping direct library versions fixed **is not enough** if generated outputs or plugin inputs are dynamic.

### 14.10. Building Inside Containers Also Carries Risks

A Docker image tag like `latest` can point to a different image at a later time. `JAVA_HOME` and Maven Wrapper can change JDK/plugin versions if the container or distribution changes. When strong reproducibility is required, pin images by digest, JDK versions, and Maven distribution checksums per policy.

## 15. Troubleshooting by Symptom

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Passed yesterday, failed today without code edits | SNAPSHOT/range picked a new version | Compare dependency trees and metadata |
| Machine A passed, Machine B failed | Different cache/mirror/JDK | Record effective settings, toolchain, artifact hashes |
| `mvn -U` changed test results | Snapshot/metadata refresh | Pin release versions; investigate changed artifacts |
| `mvn -o` passed on one machine only | Other machine's cache missing or different | Use prefetch/isolated repository, do not treat offline as a lock |
| Enforcer reported `banDynamicVersions` | SNAPSHOT/range/LATEST/RELEASE | Fix to an explicit dependency version |
| Enforcer reported `requireReleaseVersion` | Project version is SNAPSHOT | Use proper release POM version |
| Dependency tree shows version different from POM | Version mediation/management/profile/range | Inspect effective POM and full tree |
| Same tree yet different JAR hash | Different input bytes/generator/plugin/OS | Compare checksums, buildinfo, and archive entries |
| Plugin behavior changed despite pinned deps | Different plugin/default version or repo | Pin plugins and `pluginRepositories` |
| Mirror returned 404 | Artifact not proxied/retained | Check manager/upstream, do not disable policy |
| `checksumPolicy=fail` reported mismatch | Mirror/cache/corrupt/modified artifact | Investigate checksum source, do not bypass with `ignore` |
| Parent POM failed to resolve | Repo/parent SNAPSHOT/different profile | Pin parent, check `relativePath` and repository |
| Ranges picked unexpected prerelease | Version ordering/qualifiers | Pin version or apply explicit policy |
| BOM bump changed graph | New imported BOM version/content | Pin BOM, save graph/approvals |
| Release repo holds different bytes for same GAV | Overwrite or untrusted source | Halt release, compare digests and audit logs |
| `mvn dependency:tree` plugin error | Plugin not cached or repo blocked | Check plugin repository, mirror, offline flags |
| `go-offline` passed yet offline build failed | Goal did not prefetch profile-specific input/plugin | Record dependency/plugin inventory per actual invocation |
| `project.build.outputTimestamp` set yet JAR differs | Timestamp is only one condition | Compare tools, archive entries, line endings, codegen |
| `target` JAR changed after QA | Rebuilt between jobs | Promote tested file, verify deployed digest |
| 0 tests yet `BUILD SUCCESS` | Test discovery/skip misconfiguration | Fail CI based on expected test count |
| Maven Central direct vs. different mirror group | settings/mirror mapping | Use standard configuration and record origins |

### 15.1. Incident Runbook

When a build yields different results:

1. **Do not deploy** the new artifact if its checksum differs from the approved version.
2. Verify identical Git commit/tag, POM, and active profiles.
3. Record Maven/JDK versions, OS/build image, and `mvn -version`.
4. Compare effective POM/settings; store redacted copies.
5. Compare resolved dependency graphs, plugin versions, and repository origins.
6. For SNAPSHOTs, record the timestamped version, metadata, and artifact hash.
7. For ranges, record the exact version selected on each run.
8. Inspect local repo/mirror caches; do not delete blindly.
9. Compare JAR/POM SHA-256s, then inspect archive entries if needed.
10. Eliminate the source of change via pinning/policy or environment; rerun in a clean workspace.
11. Document root cause and update CI gates to prevent recurrence.

## 16. Checklist Before Marking a Build Reproducible

- [ ] Git commit/tag and source inputs are identified.
- [ ] Maven/JDK versions and build image/toolchain are clearly recorded.
- [ ] Direct dependency versions are pinned.
- [ ] No SNAPSHOTs in the release dependency graph if forbidden by policy.
- [ ] No version ranges/`LATEST`/`RELEASE` in the release POM.
- [ ] Parent POM and imported BOMs have stable versions.
- [ ] Plugin and build extension versions are controlled.
- [ ] Enforcer rules are active in release CI.
- [ ] Effective POM/profiles/settings are recorded and verified.
- [ ] `repositories` and `pluginRepositories` use approved sources.
- [ ] Mirror/repository manager forbids release overwrites.
- [ ] Update policies and snapshot permissions match the environment.
- [ ] Dependency tree is saved for that exact CI run.
- [ ] Input JAR/POM artifact digests and origins are recorded where needed.
- [ ] Local repository for CI tests is properly isolated.
- [ ] Test results report actual test counts, not just `BUILD SUCCESS`.
- [ ] `project.build.outputTimestamp` and plugin reproducible modes are appropriate.
- [ ] No time/run ID/random/personal machine paths are embedded in artifacts.
- [ ] Output SHA-256s are compared across two controlled independent builds.
- [ ] Deployed artifact digest matches tested/approved digest.
- [ ] Logs, configs, and artifacts are retained long enough for investigation.
- [ ] No credentials/tokens are exposed in outputs or logs.

## 17. Self-Check Questions

**1.** Does a SNAPSHOT using the same version guarantee identical JAR bytes?  
**Answer:** No. Snapshot metadata can select a newer timestamped artifact.

**2.** Does `updatePolicy=never` lock a version?  
**Answer:** No; it only affects metadata update checks and can retain a stale cache.

**3.** Does `mvn -U` make a build more reproducible?  
**Answer:** Not by default; it can refresh SNAPSHOTs/metadata and cause inputs to change.

**4.** Is `mvn -o` equivalent to a lockfile?  
**Answer:** No; it uses whatever is currently in the local cache.

**5.** What does `[3.10,4.0)` mean?  
**Answer:** Version at least 3.10 and less than 4.0; it can change when new versions appear in the repository.

**6.** Why can range `[1.0,2.0)` select `2.0-rc1`?  
**Answer:** Because qualifier/pre-release `2.0-rc1` compares less than `2.0` in Maven.

**7.** Should `LATEST`/`RELEASE` be used in a release POM?  
**Answer:** No; they are dynamic requirements dependent on metadata.

**8.** Does pinning direct dependencies automatically pin plugin dependencies?  
**Answer:** No; plugin versions and plugin repositories require separate control.

**9.** Does `dependency:tree` contain the SHA-256 of each JAR?  
**Answer:** Not in its default output; extra inventory/digest tooling is needed.

**10.** Is `dependency:tree` a lockfile that Maven automatically reads to force future builds?  
**Answer:** No.

**11.** Why is a BOM alone insufficient to guarantee a reproducible build?  
**Answer:** A BOM manages dependency versions, not byte locks or plugin inputs.

**12.** Does `mirrorOf=*` automatically guarantee an immutable repository?  
**Answer:** No; it routes requests, while the manager's policies must still be enforced.

**13.** Why can two machines with different caches produce different results?  
**Answer:** They may hold different snapshots/metadata/artifact versions.

**14.** Does `checksumPolicy=fail` automatically prove a release source is trustworthy?  
**Answer:** No; expected checksums/signatures/provenance from a trusted source are needed.

**15.** Does `banDynamicVersions` block version ranges?  
**Answer:** Yes, per rule policy when ranges are disallowed.

**16.** How do `requireReleaseDeps` and `requireReleaseVersion` differ?  
**Answer:** One checks for SNAPSHOT dependencies; the other checks the project artifact's own version.

**17.** Does `project.build.outputTimestamp` pin dependencies?  
**Answer:** No; it helps stabilize archive timestamps, not control the resolver.

**18.** Why can two builds with the same dependency tree still produce different JARs?  
**Answer:** Binary inputs at the same coordinates may differ, or JDK/plugins/OS/codegen/timestamps may differ.

**19.** Why compare both POM and JAR hashes?  
**Answer:** POMs can affect transitive dependencies and the JAR is the consumed binary; both are important artifact inputs/outputs.

**20.** Should you delete `~/.m2` whenever encountering a mismatch?  
**Answer:** Not as a default; use an isolated repo cache and diagnose origins.

**21.** When releasing with `mvn deploy`, should you rebuild the JAR in another job?  
**Answer:** Ideally promote the exact QA-tested file; if rebuilding, verify SHA-256 equality.

**22.** Does `BUILD SUCCESS` prove tests actually ran?  
**Answer:** No; inspect test runner logs and executed test counts.

**23.** What happens when a repository removes historical artifacts?  
**Answer:** Old rebuilds may fail to complete; artifact retention/archives are necessary.

**24.** Why does even a proper repository manager still require hash verification?  
**Answer:** Because the manager/upstream/cache can change; a stable URL does not guarantee bytes.

## 18. Official References

1. [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html) — definition, `outputTimestamp`, plugin support, version ranges.
2. [Apache Maven — POM Reference, Dependency Version Requirements](https://maven.apache.org/pom.html) — soft/hard versions, ranges, prerelease ordering, repositories.
3. [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — mediation, transitive dependencies, `dependencyManagement`.
4. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html) — repositories, release/snapshot policy, `updatePolicy`, `checksumPolicy`, mirrors.
5. [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings) — `mirrorOf` and repository managers.
6. [Apache Maven Enforcer — banDynamicVersions](https://maven.apache.org/enforcer/enforcer-rules/banDynamicVersions.html) — ranges, `LATEST`/`RELEASE`, `SNAPSHOT`.
7. [Apache Maven Enforcer — requireReleaseDeps](https://maven.apache.org/enforcer/enforcer-rules/requireReleaseDeps.html) — banning snapshot dependencies.
8. [Apache Maven Enforcer — Built-in Rules](https://maven.apache.org/enforcer/enforcer-rules/index.html) — `requireReleaseVersion`, `requirePluginVersions`, `dependencyConvergence`.
9. [Maven Dependency Plugin 3.11.0 — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — resolved graph, JSON output.
10. [Maven Dependency Plugin — dependency:go-offline](https://maven.apache.org/plugins/maven-dependency-plugin/go-offline-mojo.html) — prefetching dependencies/plugins.
11. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-lifecycle.html) — `validate`, `verify`, `install`, `deploy`.
12. [Maven Wrapper Plugin / Maven Wrapper](https://maven.apache.org/wrapper/) — Maven distribution/version management.
13. [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html) — managing plugin versions.
14. [Apache Maven — Maven 3.10.0 Release Notes](https://maven.apache.org/docs/3.10.0/release-notes.html) — resolver updates, reproducible defaults; read according to the Maven version in use.

**Conclusion:** **SNAPSHOTs** allow artifacts to change bytes under the same declared version; **version ranges** make resolved versions depend on repository metadata; **changing download sources/mirrors/caches** can supply different POMs/JARs despite identical GAVs. To make builds reproducible, you must **pin versions, control repositories, block dynamic inputs, save resolved graphs/digests, and compare final artifact bytes across independent environments**. `-U`, `-o`, `updatePolicy=never`, or `BUILD SUCCESS` alone do not replace these controls.
