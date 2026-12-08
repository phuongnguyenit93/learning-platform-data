# Preparing Maven Version Rollback Capability Before Wide Upgrade Rollout

## 1. Goal: An Upgrade with a Pre-Tested Escape Hatch, Not Just a Plan on Paper

A development team plans to upgrade the Apache Maven version used across developer laptops, IDEs, CI runners, build containers, and release pipelines. Upgrading can deliver bug fixes, Maven Resolver improvements, security hardening, or new features. However, swapping Maven company-wide and waiting for failures leaves recovery dependent on a few individuals' memory, local cache state, and whether older distributions can still be downloaded.

**Rollback readiness** is the **prepared, rehearsed, and verified** capability to restore build workflows to a **known-good baseline** when a candidate Maven fails criteria, without losing source code, publishing bad artifacts, leaking credentials, or silently skipping tests.

Real rollback requires all of:
- **Restorable previous configuration:** Maven distribution, wrapper files, CI image, plugin versions, settings/extensions, JDK.
- **Retrievable previous artifacts and tools:** approved Maven distribution, verified checksums, dependency mirrors, valid repository credentials.
- **Clear execution steps:** who triggers it, order of layers to revert, checkpoints, and recovery verification criteria.
- **Baseline evidence:** logs, test reports, JAR/POM/metadata, smoke/integration tests, and the commands that produced them.
- **Side-effect boundaries:** never overwrite immutable releases, never roll back a production deployment merely by downgrading Maven, and never rely on a dirty local cache to mask errors.
- **Decision authority:** owner, gates, rollout stop triggers, communication, and responsibility for recovery and re-verification.

For this lab, use **Maven 3.9.16 as baseline** and **Maven 3.10.0 as candidate**. Per Apache Maven history at the time of writing (2026-11-10), both are GA releases. Maven 4.0.0 remains in release candidate; a dedicated section explains why moving to Maven 4 demands a more involved plan.

**Golden rule:** if you have not rehearsed reverting to the previous version in an environment matching production CI, you cannot claim the upgrade is rollback-ready.

## 2. "Maven Rollback" Can Actually Mean Multiple Layers of Rollback

Never lump every change under "upgrade Maven". Record the exact layer to restore:

| Layer | Typical Change | How to Restore |
| --- | --- | --- |
| Maven core/CLI | Maven 3.9.16 → 3.10.0 | Point back to old distribution via Wrapper, CI image, or tool installation |
| Maven Wrapper | `.mvn/wrapper/maven-wrapper.properties`, `mvnw` | Revert all corresponding wrapper config/scripts |
| Build plugins | Compiler, Surefire, JAR, Deploy plugins | Revert POM/`pluginManagement` and executions |
| JDK running Maven | Temurin 17 → 21 or another version | Restore JDK/`JAVA_HOME`/CI setup if needed; verify real baseline |
| Maven settings | `settings.xml`, mirrors, servers, proxies | Restore approved config via secrets/config management |
| Maven extensions | `.mvn/extensions.xml`, `.mvn/maven.config` | Restore version compatible with older Maven |
| CI job/container | Docker image, runner image, `mvn` PATH | Re-pin old digest/image/tool setup and verify runtime |
| Project POM model | Maven 4.1.0 `<subprojects>`, `root` attrs | Revert all Maven 3-incompatible POM changes |
| Artifact publishing | Staging, deploy URL, signing | Halt new releases, inspect remote repository and release policy |
| Running application | Deployed runtime/container/service | Requires a **separate application rollback plan**, not just downgrading Maven |

**Important:** A POM may be reverted while CI still invokes a new `mvn` on PATH. Conversely, Maven Wrapper may be back to 3.9.16 while an upgraded plugin still requires Maven 3.10 or Maven 4. In such cases, "having rolled back the Maven version" has not returned the whole build to a known-good state.

### 2.1. Upgrade vs Rollback vs Roll-Forward

- **Upgrade:** advance to the new candidate as planned.
- **Rollback:** restore a previously verified configuration/execution path.
- **Roll-forward:** ship a new fix on top of the candidate when reverting is unsafe or external state cannot be undone.
- **Application rollback:** redeploy the previous application release; not synonymous with Maven toolchain rollback.

Pick the strategy by risk. If a release applied a backward-incompatible database schema change, rolling back Maven **does not revert the database schema**. If a published artifact GAV is immutable, rollback does not allow overwriting that same GAV with a different JAR.

## 3. Version Milestones, Compatibility, and Example Scope

Per [Apache Maven Releases History](https://maven.apache.org/docs/history), notable versions in this scenario are:

- **Maven 3.9.16:** approved baseline for our hypothetical team.
- **Maven 3.10.0:** GA candidate suitable for illustrating a same-major upgrade.
- **Maven 4.0.0-rc-7:** a release candidate listed in history; **do not treat it as GA** or push straight to production by default.
- **Java 17:** minimum runtime required when testing Maven 4 per migration docs; the lab uses Java 17 for simplicity.

We **do not assert** 3.9.16 is every organization's baseline. Choose your baseline from a healthy version already inventoried/approved in practice. If your system runs Maven 3.10.0, apply the same method with an appropriate baseline.

The sample project config stays on **Maven 3.x** using POM model 4.0.0. Never sneak in Maven 4-only features while the team still requires reverting to Maven 3.

## 4. Before Upgrading: Freeze the Known-Good State

A baseline package should capture:

| Info | Example in Lesson | How to Check |
| --- | --- | --- |
| Source commit | Tagged/approved Git commit | `git rev-parse HEAD` |
| Maven invocation | `./mvnw -B -ntp clean verify` | CI command and log |
| Maven distribution | `3.9.16` | `./mvnw -version` |
| JDK runtime | JDK 17 | `java -version`, Maven `Java version` |
| Maven Wrapper | `mvnw`, `mvnw.cmd`, `.mvn/wrapper/...` | Git diff and checksum |
| Plugin versions | Compiler 3.13.0, Surefire 3.5.2, JAR 3.4.2 | POM/effective POM |
| Dependency graph | Resolved dependency versions | dependency tree/BOM |
| Maven settings | Mirror IDs, server IDs, proxies; **no secrets saved** | Protected config snapshot |
| CI images | Docker digest/runner/tool configuration | CI config version |
| Tests and reports | Unit/IT/contract/packaging/smoke | Surefire/Failsafe reports |
| Artifacts | JAR/POM/checksums/manifest | Build outputs |
| Repo targets | Approved staging/release repositories | Deploy policy, ACL |
| Rollback owner | Build/release engineer and approver | Runbook |

Preserving **evidence** is not copying every secret. Never attach `settings.xml` containing passwords, private keys, environment dumps, or token-bearing logs to public baseline records. Record secret/key identifiers and vault config versions instead.

### 4.1. What to Capture from the Command Line

From the project root:

~~~bash
git status --short
git rev-parse HEAD
java -version
javac -version
mvn -version
~~~

If the repository has Maven Wrapper:

~~~bash
./mvnw -version
./mvnw -B -ntp clean verify
~~~

On Windows:

~~~powershell
.\mvnw.cmd -version
.\mvnw.cmd -B -ntp clean verify
~~~

`mvn -version` is the system Maven resolved from PATH. `./mvnw -version` is the distribution selected by Wrapper. They can differ. **What actually runs in CI defines the verified baseline**, not merely having wrapper files in Git.

### 4.2. Do Not Equate a Git Tag with a Binary Backup

A Git tag snapshots source/configuration. It **does not guarantee** the old Maven binary, Docker image, dependency/plugin artifacts, older JDK, internal mirror, and credentials will still exist months later.

Before rollout:
1. Verify the old approved Maven distribution can be downloaded from a supported repository/mirror.
2. Verify checksums against a trusted source.
3. Ensure old CI images are retained via immutable digests or tool installation versions.
4. Confirm a compatible Java runtime remains available.
5. Keep plugin dependencies required by the baseline resolvable from approved repositories.
6. Set retention rules for baseline artifacts/logs.
7. Test **actually downloading and running the old version on a clean runner**.

## 5. Maven Wrapper: A Strong Anchor for Rollback

Maven Wrapper lets a repository declare its distribution so builds run via `mvnw`/`mvnw.cmd` instead of relying on an arbitrary `mvn` on PATH. Key files:

~~~text
project/
├── mvnw
├── mvnw.cmd
└── .mvn/
    └── wrapper/
        └── maven-wrapper.properties
~~~

The `only-script` type uses shell/PowerShell to download and launch the Maven distribution without committing a Wrapper JAR. Other wrapper types have different file sets; revert **the entire set in use**, not just one arbitrary property.

### 5.1. Example Baseline `distributionUrl`

In `.mvn/wrapper/maven-wrapper.properties`:

~~~properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.16/apache-maven-3.9.16-bin.zip
~~~

This URL uses a specific version matching Maven Central's artifact layout. Enterprises may point to an approved internal mirror. Before relying on any URL in a rollback plan, verify the **artifact exists and check its SHA-256** via a trusted source, since network policies may block public URLs.

### 5.2. Candidate Changes Only the Version in the Same Layer

When trialing candidate 3.10.0:

~~~properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.10.0/apache-maven-3.10.0-bin.zip
~~~

**Commit this change on a dedicated branch/candidate revision.** Never edit files directly across shared workspaces/CI runners and later rely on memory to recall the old version.

If using `distributionSha256Sum`, update it with the real checksum of the corresponding Maven ZIP. **Never reuse 3.9.16's checksum for the 3.10.0 ZIP**, and never fill in a fake checksum just to get the wrapper running.

Maven Wrapper supports `distributionSha256Sum` (and `wrapperSha256Sum` when using a wrapper JAR) to validate downloaded artifacts. This is part of supply-chain safety; rollback must restore both the old checksum and old URL together.

### 5.3. Generating Wrapper per Apache Documentation

For a project lacking Wrapper, from root using an installed Maven:

~~~bash
mvn wrapper:wrapper -Dmaven=3.9.16 -Dtype=only-script
~~~

This is a **one-time project setup** command that creates/updates wrapper scripts/config in the workspace; never run it on someone else's repo without review. Afterward, inspect diffs and commit per workflow:

~~~bash
git diff -- mvnw mvnw.cmd .mvn/wrapper/maven-wrapper.properties
./mvnw -version
~~~

On Windows, use `.\mvnw.cmd -version`. If `mvnw` lacks execute permission on Linux/macOS, grant the proper Git file mode when approving the setup.

**Never generate Wrapper with an unspecified version assuming it auto-guesses the baseline.** Specify the exact version and distro URL.

### 5.4. Never Hardcode Credentials into the Wrapper URL

A URL like `https://user:token@repo...` can leak via commits, logs, or exceptions. If an internal repository requires auth, use Wrapper-supported credential mechanisms and CI secret management per policy—**never embed real tokens in `maven-wrapper.properties`**.

## 6. Three Conditions for Wrapper to Actually Aid Rollback

1. **CI must invoke the Wrapper**, e.g., `./mvnw -B -ntp clean verify`, not accidentally call system `mvn`.
2. **Wrapper artifacts must remain reachable**, even from an isolated runner lacking old Maven caches.
3. **POM/plugins/JDK/settings must remain compatible with the target rollback distribution**.

If a candidate PR changes Maven Wrapper from 3.9.16 to 3.10.0 while CI invokes `mvn`, reverting the URL **does not switch the actual toolchain**. If the CI image dropped JDK 17 or a bumped plugin now requires Maven 4, restoring Wrapper alone **is not enough**.

## 7. Java 17 Lab: Building a Maven-Version-Independent Behavioral Baseline

Use a single-module Maven project with a complete POM, one Java class, and JUnit 5 tests. The goal is not printing the Maven version inside Java output, but having **stable business output, bytecode baseline, and test suite** to compare across two Maven distributions.

### 7.1. Directory Structure

~~~text
maven-rollback-lab/
├── pom.xml
├── mvnw                      (created via Maven Wrapper setup)
├── mvnw.cmd                  (created via Maven Wrapper setup)
├── .mvn/
│   └── wrapper/
│       └── maven-wrapper.properties
└── src/
    ├── main/java/com/example/rollback/ReleaseContract.java
    └── test/java/com/example/rollback/ReleaseContractTest.java
~~~

Before the Wrapper step, **POM + Java sources still build with installed Maven 3.9+**; only `./mvnw` commands require the generated wrapper scripts.

### 7.2. Complete `pom.xml` for Maven 3.x

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.rollback</groupId>
    <artifactId>maven-rollback-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.jupiter.version>5.11.4</junit.jupiter.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.jupiter.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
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
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.5.0</version>
                <executions>
                    <execution>
                        <id>require-approved-build-tool-line</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.9,4.0)</version>
                                </requireMavenVersion>
                                <requireJavaVersion>
                                    <version>[17,)</version>
                                </requireJavaVersion>
                            </rules>
                            <fail>true</fail>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Why does the POM include Enforcer?** Rule `[3.9,4.0)` allows **both Maven 3.9.16 and Maven 3.10.0**, while accidentally running Maven 4 fails cleanly at `validate`. Rule `[17,)` requires the **JVM running Maven** to be Java 17+. It does not modify `JAVA_HOME`, download a JDK, or prove every runtime code path correct.

Plugin versions are pinned rather than relying on hard-to-control POM defaults. JUnit Jupiter (`test` scope) is needed only for test compilation/execution. **No publish/deploy goal exists**, so the lab causes no remote repository side effects.

### 7.3. `ReleaseContract.java`

Create `src/main/java/com/example/rollback/ReleaseContract.java`:

~~~java
package com.example.rollback;

public final class ReleaseContract {

    private ReleaseContract() {
    }

    public record Quote(
            long subtotalCents,
            int taxPercent,
            long totalCents) {
    }

    public static Quote quote(long subtotalCents, int taxPercent) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException(
                    "subtotalCents must be non-negative");
        }

        if (taxPercent < 0 || taxPercent > 100) {
            throw new IllegalArgumentException(
                    "taxPercent must be between 0 and 100");
        }

        long taxCents = Math.multiplyExact(
                subtotalCents, (long) taxPercent) / 100;

        long total = Math.addExact(subtotalCents, taxCents);
        return new Quote(subtotalCents, taxPercent, total);
    }

    public static String report(long subtotalCents, int taxPercent) {
        Quote result = quote(subtotalCents, taxPercent);
        return "release-contract=v1; total-cents="
                + result.totalCents();
    }

    public static void main(String[] args) {
        System.out.println(report(10_000, 10));
    }
}
~~~

This is a **simulated** pricing helper for the lab, not a real tax engine. For values producing fractional cents, integer division truncates; real financial products require an explicit rounding policy.

**Deterministic stdout of `ReleaseContract.main`:**

~~~text
release-contract=v1; total-cents=11000
~~~

Do not print the Maven version in stdout, since Maven is not a runtime dependency of this application. `./mvnw -version` serves as proof of the Maven actually used to compile/package.

### 7.4. `ReleaseContractTest.java`

Create `src/test/java/com/example/rollback/ReleaseContractTest.java`:

~~~java
package com.example.rollback;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ReleaseContractTest {

    @Test
    void computesTheExpectedContract() {
        assertEquals(
                new ReleaseContract.Quote(10_000, 10, 11_000),
                ReleaseContract.quote(10_000, 10));
    }

    @Test
    void supportsZeroTax() {
        assertEquals(10_000,
                ReleaseContract.quote(10_000, 0).totalCents());
    }

    @Test
    void rejectsNegativeSubtotal() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> ReleaseContract.quote(-1, 10));

        assertEquals("subtotalCents must be non-negative",
                error.getMessage());
    }

    @Test
    void rejectsInvalidTaxPercentage() {
        assertThrows(IllegalArgumentException.class,
                () -> ReleaseContract.quote(1000, -1));

        assertThrows(IllegalArgumentException.class,
                () -> ReleaseContract.quote(1000, 101));
    }

    @Test
    void runsOnJava17OrNewer() {
        assertTrue(Runtime.version().feature() >= 17);
    }
}
~~~

There are **5 JUnit 5 test methods**. Expectation on both baseline and candidate: all five tests pass. This is a "golden behavior" engineering fixture, not a performance benchmark or proof that Maven internals are identical.

### 7.5. Build Baseline and Run Program

From `maven-rollback-lab/`, after setting up the baseline wrapper:

~~~bash
./mvnw -version
./mvnw -B -ntp clean verify
java -cp target/classes com.example.rollback.ReleaseContract
~~~

Expectations:
- `./mvnw -version` reports Apache Maven **3.9.16**.
- Enforcer validates Maven within `[3.9,4.0)` and JDK >= 17.
- Compiler produces Java 17 target bytecode.
- Surefire runs **5 JUnit tests**, 0 failures/errors/skips.
- JAR generated at `target/maven-rollback-lab-1.0.0.jar`.
- Java main prints exactly `release-contract=v1; total-cents=11000`.

**Do not run** `java -jar target/maven-rollback-lab-1.0.0.jar` in this example because the POM sets no `Main-Class` in the manifest. `java -cp target/classes ...` is explicit and reliable.

On Windows:

~~~powershell
.\mvnw.cmd -version
.\mvnw.cmd -B -ntp clean verify
java -cp target/classes com.example.rollback.ReleaseContract
~~~

### 7.6. Inspect Bytecode Before/After Upgrade

After building:

~~~bash
javap -verbose target/classes/com/example/rollback/ReleaseContract.class
~~~

Look for:

~~~text
major version: 61
~~~

Major version 61 corresponds to a Java 17 classfile. On both Maven 3.9.16 and 3.10.0, the POM uses `maven.compiler.release=17`, so this expectation does not change.

**However**, classfile major 61 checks only target bytecode; it does not prove all artifact bytes match or that the entire dependency graph is unchanged. Check tests, reports, and checksums where appropriate.

## 8. Establish Git-Level Rollback Before Editing Wrapper

Save a baseline commit/tag following authorized repository procedures. For example, after confirming a clean working tree:

~~~bash
git status --short
git rev-parse HEAD
git tag --list "buildtools-preupgrade-*"
~~~

If no similar tag exists and the team approves:

~~~bash
git tag -a buildtools-preupgrade-v1 -m "Known-good Maven build tooling"
~~~

This is an **example tag naming convention**. Never create duplicate tags, force-move tags, or push tags to remotes without owner approval.

Tags should point to commits where **real CI** passed. If a tag points to a local commit lacking wrapper scripts/plugin pins, it is not a reliable rollback point.

### 8.1. Upgrade Commits Must Be Easy to Revert

A good pull request **separates**:
- Wrapper Maven distribution version/checksum.
- CI image/command updates aligned with the wrapper.
- POM/plugin updates needed for the candidate.
- Maven 4-only changes (if any) into a later step.

Never bundle architectural refactoring, JDK bumps, release repository changes, plugin swaps, and business feature edits into one giant commit. When something breaks, responders cannot tell which changes to revert.

**The shortest rollback path** is a small commit/PR changing only the Maven version plus minimal compatibility fixes. Once the candidate stabilizes, roll out other updates in separate changes.

## 9. Use Two Branches or Two Worktrees to Test Before and After

From a Git repo containing baseline/candidate commits, create two worktrees:

~~~bash
git worktree add --detach ../maven-baseline BASELINE_COMMIT
git worktree add --detach ../maven-candidate CANDIDATE_COMMIT
~~~

`BASELINE_COMMIT` and `CANDIDATE_COMMIT` are **placeholders for real commit hashes** verified by reviewers. These are team sandbox commands, not literal copy-paste values. Worktrees do not automatically pin JDK or settings; ensure both environments share policy and log versions.

In the baseline worktree:

~~~bash
cd ../maven-baseline
./mvnw -version
./mvnw -B -ntp clean verify
~~~

In the candidate worktree (from the proper parent directory):

~~~bash
cd ../maven-candidate
./mvnw -version
./mvnw -B -ntp clean verify
~~~

Once both build, compare JUnit test count, Maven/JDK versions, effective POM, logs, classfile target, JAR contents, and smoke tests.

**Never share `target/` paths across two worktrees**. They may share the Maven local repository if policies permit, though when distinguishing old cached plugins/artifacts, use isolated Maven local repositories.

## 10. Isolated Maven Local Repositories Prevent "Works on My Laptop"

The Maven local repository defaults to `${user.home}/.m2/repository`. It holds downloaded dependencies/plugins and artifacts installed via `mvn install`. If the candidate downloaded a newer plugin or an older build installed internal artifacts, testing rollback against that same cache may not represent a clean runner.

Use a dedicated location for testing:

~~~bash
./mvnw -B -ntp \
  -Dmaven.repo.local="$HOME/.m2/rollback-sandbox" \
  clean verify
~~~

This is a POSIX command when wrapper exists. PowerShell can use:

~~~powershell
.\mvnw.cmd -B -ntp `
  "-Dmaven.repo.local=$HOME\.m2\rollback-sandbox" `
  clean verify
~~~

Use one local repo for baseline and another for candidate when isolating cold resolution; when benchmarking performance, warm dependencies first and maintain a fair comparison.

**Never wipe `~/.m2/repository`** to fix an error. It may hold data for multiple projects and credentials/metadata subject to policy. Never run `rm -rf` on an unverified path. Before removing a sandbox, verify it is genuinely the sandbox directory and unused by other jobs.

### 10.1. Mirrors and Plugin Repositories Must Still Match Real Policy

`-Dmaven.repo.local` changes only the local repository location; it **does not alter** Maven settings, mirrors, active profiles, or access to internal repositories. Testing rollback in an Internet-connected environment while production relies on a private mirror leaves the risk that the old distribution cannot be fetched.

A high-value rollback rehearsal must run on a runner with **CI-equivalent network/ACLs** and approved artifact repositories.

## 11. Cross-Check Effective POM and Dependency Graph

For each candidate version, run:

~~~bash
./mvnw -B -ntp help:effective-pom
./mvnw -B -ntp dependency:tree
~~~

For multi-module projects, use `-pl`/`-am` per the reactor graph to capture exact scope. Record:
- Plugin versions and executions after inheritance.
- Java source/target/release, test plugin, Failsafe config.
- Active profiles and parent/BOM versions.
- Configured repositories/mirrors and where dependencies resolve.
- Whether internal plugins/extensions are compatible with the candidate Maven.
- Annotation processor versions and toolchain JDK requirements.

**Never dump effective settings with credentials onto public issues.** `help:effective-settings` and `mvn -X` can emit sensitive details into logs; redact and restrict access.

### 11.1. Never Upgrade Maven and Plugins Blindly Together

Apache's Maven 4 migration guide advises upgrading plugins to versions still compatible with Maven 3 first, then testing Maven 4, and only then adopting Maven 4-only features. A newer plugin version can **require a newer Maven core**, making core rollback impossible.

When you see:

~~~text
The plugin requires Maven version 4.x
~~~

in a project needing Maven 3 fallback, **do not bypass** by relaxing an Enforcer rule or skipping the goal. Revert to the Maven 3-compatible plugin and split core/plugin upgrades into two gated steps.

## 12. Canary Rollout: Limit Blast Radius

Never roll a candidate out company-wide at once. Phase it:

| Stage | Target | Advancement Criteria |
| --- | --- | --- |
| 0. Baseline | Current CI | Known-good pass, reports archived |
| 1. Sandbox | Lab repo and low-risk projects | Candidate Maven + `clean verify` pass |
| 2. Dual CI | Baseline and candidate in parallel | Tests/artifacts/phases clearly compared |
| 3. Canary | Small subset / one CI runner pool | Zero regressions per gates/observation |
| 4. Broader adoption | More modules/repos | Rollback schedule, owner, metrics ready |
| 5. Default | All supported workflows | Approval, audit, review retention |

**Do not switch every CI job by default merely because the candidate passed one lab project.** The Maven ecosystem spans multi-module Reactors, JUnit/Surefire/Failsafe, compilers, custom plugins, credentials, deploys, codegen, and publishing systems; each category needs testing.

### 12.1. Projects to Select for Canary

- A simple Java JAR.
- A multi-module Reactor with parent/BOM/`pluginManagement`.
- A project with integration tests/Failsafe.
- A project using annotation processors/codegen.
- A project using internal Maven plugins/extensions.
- A project with a Maven Toolchains/JDK matrix.
- A project with signing/release staging policies.
- A project relying on a plugin with historically tight coupling to Maven core.

Representative selection catches regressions early; avoid putting jobs holding production publish permissions in the first wave.

## 13. CI Workflow: Invoke Wrapper and Preserve Recoverability

GitHub Actions example when demo sources live at repository root with Wrapper scripts committed:

~~~yaml
name: Maven upgrade verification

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest

    strategy:
      fail-fast: false
      matrix:
        java: ['17', '21']

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Select test JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: ${{ matrix.java }}
          cache: maven

      - name: Record actual build tooling
        run: |
          java -version
          javac -version
          ./mvnw -version

      - name: Verify Maven build
        run: ./mvnw -B -ntp clean verify
~~~

This workflow uses the Maven distribution from `.mvn/wrapper/maven-wrapper.properties` in the **checked-out commit**. Hence a baseline branch and candidate PR branch can share the same workflow while running different Maven versions.

**Condition for true dual validation:** run baseline and candidate revisions in separate CI jobs/PR checks with matching inputs/test suites; **a job matrix varying only the Java version does not test two Maven versions**.

### 13.1. Pin Tool Images and Actions per Policy

Under strict supply-chain controls, pin GitHub Actions by immutable commit SHA and CI images by approved digests. Tags in examples are for readability; organizational policy may enforce stricter pinning.

If a runner upgrade changes OS or JDK at the same time, attributing failures to Maven becomes difficult. Keep other variables constant during canary, then test OS/JDK matrices separately.

### 13.2. CI Must Never Skip Tests to Make the Candidate Look Green

Unacceptable:

~~~bash
./mvnw -DskipTests -Dmaven.test.skip=true clean package
~~~

as equivalent evidence to a baseline `clean verify` running tests. Skip flags alter the quality standard. Likewise, `-fn` (fail never) hides failures behind a zero exit code.

For release gates, execute all required unit/integration/security checks per policy and archive reports—never read `BUILD SUCCESS` alone.

## 14. Gates for Proceeding, Stopping, or Rolling Back

An upgrade needs pre-defined **rollback triggers** before an incident happens:

| Gate | What Is Measured | Stop / Rollback Trigger |
| --- | --- | --- |
| Tool identity | `./mvnw -version` per revision | Wrong Maven distribution/Wrapper URL/checksum |
| Java baseline | JDK, `maven.compiler.release`, bytecode | Invalid classfile target or JDK requirement |
| Build correctness | `clean verify` exit status | New failure on candidate where baseline passes |
| Tests | Surefire/Failsafe test counts/errors/skips | Tests lost, failed, or skipped outside policy |
| Reactor | Full module build and `-pl -am` | Dependency ordering/resolution regression |
| Plugin compatibility | Compiler, Surefire, shading, codegen, internal plugins | Incompatible goal/metadata/API |
| Artifact integrity | JAR/POM contents, metadata/checksums | Unexpected, unexplained content changes |
| Performance | Wall time, memory, CPU, cache | Regression exceeding organization threshold |
| CI environment | Available runner/JDK/image/tools | Candidate passes only on laptops |
| Staging deploy | Approved test repository, credentials | Wrong upload target or ACL/signing failure |
| Security/compliance | SBOM/signatures/scans | Missing or bypassed verification steps |
| Recoverability | Rehearse reverting and running baseline | Unable to revert and verify in test conditions |

**Never invent arbitrary performance thresholds or SLAs** like "roll back if >5% slower" without baseline measurements, variance data, and business risk context. Owners must set thresholds pre-rollout with supporting metrics.

### 14.1. Classify Failures Before Rolling Back

A job failing due to a Maven Central/Artifactory outage is not necessarily caused by the candidate Maven. However, if the candidate uses a different HTTP transport or resolution semantics, the version may be involved. Compare baseline/candidate logs in the same environment and diagnose the root cause instead of blaming the network automatically.

If artifact reproducibility checksums differ, check compiler/JDK/plugins/timestamps/dependencies. **Different checksums are not always a Maven regression**, yet they are a reason to halt publishing until explained.

## 15. Rehearse Rollback Directly in Sandbox

Perform a rehearsal **before broad rollout**:

**Step A — Create a stable baseline:**

~~~bash
./mvnw -version
./mvnw -B -ntp clean verify
~~~

Save the Maven 3.9.16 report, JDK, JUnit 5 tests, JAR, and `ReleaseContract.main` output.

**Step B — Test candidate on another branch/commit:**

On the candidate revision with wrapper URL 3.10.0:

~~~bash
./mvnw -version
./mvnw -B -ntp clean verify
java -cp target/classes com.example.rollback.ReleaseContract
~~~

Expect CLI 3.10.0 and the app still printing exactly:

~~~text
release-contract=v1; total-cents=11000
~~~

**Step C — Simulate a rollback trigger:** an internal plugin incompatible with the candidate, a test regression, or a failing mandatory gate. In the lab, you do not need to intentionally break code or disable security checks to demonstrate a failure.

**Step D — Restore the baseline revision/configuration** (via branch/worktree or reverting the approved changeset), without altering global Maven installations across developers.

**Step E — Verify on a clean runner/CI-like setup:**

~~~bash
./mvnw -version
./mvnw -B -ntp clean verify
java -cp target/classes com.example.rollback.ReleaseContract
~~~

You must see Maven 3.9.16, 5 passing tests, and business stdout matching the baseline.

**Step F — Confirm zero side effects outside sandbox:** no accidental uploads to production repositories, no altered release tags, no modified global settings/secrets.

If Step E fails because the old Maven distribution disappeared from the approved mirror, the rollback plan **is not ready**, even though `git revert` succeeded.

## 16. Rollback Runbook When Candidate Causes Regression

A concise, actionable incident runbook:

### 16.1. Trigger Conditions

- A P0/P1 gate or release-pipeline failure makes continuing with the candidate unsafe.
- Pre-upgrade baseline still has known-good evidence.
- Designated responder has authority to halt rollout, revert repo/config, and coordinate owners.
- Affected environments and actions already executed (build/test/install/deploy) are identified.

### 16.2. Execution Sequence

1. **Halt further rollout** and pause/suspend jobs holding publish privileges if bad artifacts risk release.
2. **Notify CI/repository owners** of the failure, timestamp, blast radius, and rollback decision.
3. **Preserve candidate commit + logs/evidence** (without secrets) for investigation; do not wipe evidence first.
4. **Restore Wrapper version, checksum, and scripts** to the approved baseline revision.
5. **Restore CI image/JDK/Maven invocation**, ensuring jobs run `./mvnw` rather than system `mvn`.
6. **Restore POM/plugins/extensions/settings config** if upgrade edits are incompatible with the old Maven.
7. **Run a clean verify in an isolated/known-clean environment** with access to baseline dependencies/artifacts.
8. **Verify unit/integration/smoke gates and artifact contents**; confirm JUnit tests actually executed.
9. **Restore CI required checks** to their original approved status/shape; never drop gates to get green faster.
10. **Audit staging/release jobs that already ran**: uploaded artifacts, GAV coordinates, signatures/checksums.
11. **Monitor subsequent builds** to catch plugin cache/runner version drift or lingering regressions.
12. **Close incident and reopen rollout** only when root cause/fix has an owner and a new rollout is approved.

### 16.3. Post-Rollback Verification Commands

On POSIX:

~~~bash
git rev-parse HEAD
git status --short
./mvnw -version
java -version
./mvnw -B -ntp clean verify
java -cp target/classes com.example.rollback.ReleaseContract
~~~

`git status --short` reveals any working-tree edits, though a dirty tree alone does not explain why; never delete untracked files blindly. On clean CI checkouts, expect a clean tree aside from `.gitignore`d build outputs.

### 16.4. Reverting the Upgrade Commit

If the candidate is a dedicated Git commit on a shared branch, authorized engineers can run:

~~~bash
git revert CANDIDATE_COMMIT
~~~

`CANDIDATE_COMMIT` is the real commit hash chosen after reviewing commit dependencies. This creates **an inverse commit**. It does not automatically roll back runner images, machine-wide Maven installations, tokens, or remote artifacts.

**Never use `git reset --hard` or force-push on shared branches as a default rollback step.** They can destroy history or others' work. When a candidate spans multiple commits, review order and open a revert PR with CI checks; never blindly copy a single `git revert` if upgrade changes were mixed with feature code.

If the upgrade lives on an unmerged candidate branch, the simplest option may be **closing the PR and keeping the default branch on baseline**, rather than reverting unapplied changes.

## 17. Rolling Back Container/CI Images Cannot Rely Solely on `mvnw`

Some organizations do not use Maven Wrapper in production CI. Instead they use:

~~~text
CI image: registry.example.invalid/build/maven-java17@sha256:<digest>
Command: mvn clean verify
~~~

In this model, the Maven version lives in the Docker image/tool installation, not a repository wrapper. `<digest>` is a placeholder, **not a usable digest**.

To roll back:
- Record the exact image tag **and immutable digest** (where registry supports it).
- Retain the baseline image under retention policy.
- Update the job template to re-pin the old digest.
- Ensure runners still have permission to pull the image.
- Verify `mvn -version` inside the container itself.
- Do not mix a new JDK into the baseline image when rolling back Maven only.

If the system uses Maven Toolchains Plugin, **Maven may run on JDK 17 while Compiler/Surefire run on JDK 21**. Runbooks must inspect both the Maven launcher and toolchain/test JVMs rather than relying on `java -version` alone.

## 18. Maven 4: Why Rollback Planning Is More Complex

Per the [Maven 4 migration guide](https://maven.apache.org/guides/mini/guide-migration-to-mvn4), the safe path is:

1. **Prepare:** use the latest supported Maven 3.9 and Maven 3-compatible plugin versions.
2. **Test:** trial Maven 4 in parallel, fixing minimal compatibility issues **while keeping the POM buildable on Maven 3**.
3. **Migrate:** only after deciding to retire Maven 3, enable Maven 4-only features.

**Rollback advice:** maintain a **dual-compatibility window** before applying POM 4-only changes. Changing Maven core, `modelVersion` 4.1.0, `<subprojects>`, plugin APIs, and default deploy semantics on day one means rollback is no longer just reverting `distributionUrl`.

### 18.1. Maven 4 Requires JDK 17 to Run Maven

Maven 3.x can run on various JDKs per release constraints; Maven 4 requires Java 17+. Before canarying Maven 4, ensure developer/CI environments have Java 17+.

When rolling back to Maven 3, **do not force a return to Java 8** if the project already relies on Java 17 and upgraded plugins/toolchains. Core/JDK combinations must be checked against a real compatibility matrix, not guessed from version names.

### 18.2. POM Model 4.1.0 Is a Barrier to Maven 3

Maven 4 offers new features requiring `<modelVersion>4.1.0</modelVersion>` or specialized structures. Maven 3 does not understand POM 4-only models with the same semantics. If source uses Maven 4-only constructs, rolling back core to Maven 3 **must accompany reverting the POM** to a 4.0.0-compatible state.

Example model snippet:

~~~xml
<!-- Maven 3 compatible -->
<modelVersion>4.0.0</modelVersion>
<modules>
    <module>api</module>
    <module>app</module>
</modules>
~~~

Maven 4 can use model 4.1.0 and `<subprojects>` instead of `<modules>` in the right context. **Do not mix those fragments into the demo POM** before you are ready to give up the Maven 3 rollback path.

### 18.3. Changed `installAtEnd`/`deployAtEnd` Defaults

Maven 4 changes `installAtEnd` and `deployAtEnd` defaults to `true` in matching plugins per the migration guide. For release pipelines expecting artifacts installed/deployed under the old timing, this shift can affect Reactor lifecycles and consumers.

Before migrating:
- Inspect explicit/inherited plugin configuration.
- Test Reactor `install`/`deploy` in **controlled staging**.
- Never use a production repository to prove rollback.
- Never rely on overwriting already-published immutable GAVs.
- Where needed, set explicit behavior compatible with the tested and reviewed version.
- Never force `installAtEnd` just to match old logs if the project design itself is broken.

### 18.4. `settings-security4.xml` and Plugin APIs

Maven 4 introduces a new secret encryption/configuration mechanism; migrating between Maven 3 `settings-security.xml` and Maven 4 requires its own plan. If rolling back renders credentials unreadable, builds/publishes can fail despite compatible source.

Older internal plugins using legacy Maven APIs may behave differently. Therefore:
- Test internal plugins/extensions before canary.
- Preserve Maven 3-compatible versions for the rollback path.
- Never commit real credentials to Git to bypass config errors.
- Verify settings/mirrors/servers via protected configuration snapshots.

## 19. Things That Cannot Be "Rolled Back" Uncontrolled

### 19.1. Immutable Artifact Repositories

A Maven artifact version such as:

~~~text
com.example:payment-api:1.0.0
~~~

is published with specific bytes. If a candidate build emitted a different JAR, **never overwrite the same version** just to restore old bytes. Releases must respect repository immutability and retention rules.

If a faulty artifact was published:
- Halt the pipeline/consumer promotion.
- Identify exact GAV, checksum, signature, and publish timestamp.
- Follow the repository's quarantine/revoke/deprecation policy.
- If a corrected artifact is needed, release a **new version**.
- Notify consumers that downloaded the affected version.

Rolling back the Maven toolchain affects only **subsequent builds**; it does not retroactively fix already-distributed artifacts.

### 19.2. Database/Application Migrations

If a build tool upgrade coincided with application schema, config, or runtime deployment changes, maintain a separate **application rollback** covering data migration compatibility, backups, and release orchestrators. Maven cannot revert databases or container deployments.

### 19.3. Credentials/Secrets

Never copy `settings.xml` from a developer's laptop into CI as a "credentials rollback". Use a secret store/config management system with approved permissions/versions. During an incident, expired or revoked tokens must be reissued per procedure; reverting a commit will not restore secrets properly.

## 20. "Testing Rollback" Does Not Mean Wiping Shared Caches

After an upgrade, local Maven repositories, Maven Wrapper distributions, and caches may contain:
- Old/new Maven binaries.
- Downloaded plugin versions.
- Different dependency SNAPSHOT metadata.
- Maven extensions and artifact resolution state.
- Build cache outputs keyed by inputs.
- Temporary generated files under `target`.

**Never delete `~/.m2` indiscriminately** or disable security checks to get the baseline passing. Use isolated caches/test worktrees for diagnosis. If you suspect build cache staleness, disable cache reads for validation or use a fresh sandbox, then compare against a clean build.

### 20.1. A Cache Does Not Replace Clean-Runner Verification

A rollback passing thanks to local caches can fail when the team runs on a fresh runner. Before broad rollout, verify:
- Old Maven 3 baseline distribution downloads from the approved mirror.
- Plugins/JUnit/dependencies resolve under settings policy.
- Java 17 toolchain works.
- Clean verify and integration tests run in full.
- Stale cached test reports are not mistaken for current-run results.
- Shared remote caches enforce trust/correctness policies, avoiding cache poisoning from untrusted CI jobs.

## 21. Phased Reversible Upgrade Plan

### 21.1. Phase 0: Inventory

Record: source revision, wrapper URL/version/checksum, Maven/JDK/plugin versions, settings/mirrors, required CI checks, build images, deploy workflows, local/remote caches. Owner reviews and signs off on baseline.

### 21.2. Phase 1: Candidate Branch

Change **one major layer** (in the lab, Wrapper Maven 3.9.16 → 3.10.0). Candidate CI runs the exact same POM/source/test suite. Keep production deploy disabled.

### 21.3. Phase 2: Dual Validation

Baseline and candidate build in parallel on separate revisions/runner pools. Compare outputs, durations, test counts, artifact contents, dependency graphs, plugin logs, JVM versions, and security checks.

### 21.4. Phase 3: Rollback Rehearsal

Proactively execute a full revert to the baseline revision/config without waiting for the candidate to fail. Confirm the old distro still downloads and all 5 lab tests plus representative project tests pass.

### 21.5. Phase 4: Canary

Roll the candidate out to a low-risk subset of jobs/developers. Maintain the revert path via Wrapper/pinned images and keep required checks active. Observe long enough to catch infrequent jobs (weekly/release).

### 21.6. Phase 5: Controlled Rollout

Expand scope in gated waves with assigned owners and stop authority. Never flip the default org-wide image before a rollback runbook exists.

### 21.7. Phase 6: Close the Rollback Window Once Qualified

Once the candidate is approved as the new baseline:
- Update runbooks, retention, and CI templates.
- Retire older Maven versions per retention policy—**never delete immediately while projects still depend on them**.
- For Maven 4 migrations, adopt POM 4-only features only after agreeing to close the Maven 3 compatibility window and establishing a release/roll-forward policy.

## 22. Troubleshooting Failed Rollbacks

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Reverted Wrapper yet CI still runs 3.10.0 | Job runs system `mvn`, not `./mvnw` | Fix CI invocation or image |
| `./mvnw -version` fails to download Maven 3 | Old ZIP missing from mirror, URL blocked | Approved mirror/retention, checksum |
| Wrapper reports checksum mismatch | URL and `distributionSha256Sum` out of sync | Restore trusted version/checksum pair |
| Maven 3 fails reading POM after Maven 4 trial | Model 4.1.0/new features left in Git | Revert POM 4-only edits alongside core |
| Maven 3 says plugin requires Maven 4 | Plugin upgraded and not rolled back | Pin Maven 3-compatible plugin version |
| `mvn verify` fails while Wrapper passes | Toolchain/JDK/Enforcer mismatch | Check `./mvnw -version`, POM, `JAVA_HOME` |
| Unit tests do not run | Skip flags/cache policy/CI config | Require `clean verify` without skips |
| CI passes yet production consumer breaks | Runtime/dependency/packaging path untested | Consumer integration/smoke tests |
| JAR checksum differs from baseline | JDK/plugins/timestamps/deps changed | Diff outputs, reproducible build check |
| `Could not resolve plugin` | Repo mirror/credentials/cache differs | Verify approved repositories and access |
| Staging deploy fails 401/403 | Wrong settings server ID/token scope | Protected settings/auth diagnostics |
| Old/new Maven 4 local repo state skews build | Mixed cache/resolution state | Isolated local repo for verification |
| `git revert` hits conflicts | Candidate commits mixed with feature fixes | Review dependency commits, revert PR |
| Old CI image deleted | Registry retention dropped digest | Rebuild approved baseline image or roll forward |
| Bad release GAV already published | Immutable version cannot be overwritten | Quarantine/notice/new version per policy |
| Tests pass locally, fail on clean runner | Hidden caches or local environment | Reproduce on isolated runner, pin versions |
| `UnsupportedClassVersionError` | Bytecode exceeds Java runtime | Compiler release/JDK matrix |
| Failsafe IT differs from baseline | Profile/phase/CI service difference | Test integration environments and reports |
| Maven 4 root discovery differs from Maven 3 | Changed build root/module semantics | Review subprojects/root paths per version |
| Old 3.9.16 unsupported internally | Internal support window ended | Pick another approved rollback target or roll forward |
| Secrets appear in logs | Debug/CI env leak | Stop logs, revoke/rotate, incident response |

## 23. A Reproducible Way to Verify the Artifact

In the Java 17 lab:

~~~bash
./mvnw -B -ntp clean verify
jar tf target/maven-rollback-lab-1.0.0.jar
java -cp target/classes com.example.rollback.ReleaseContract
~~~

When comparing JARs:
- Record SHA-256 checksums using the right OS tool (`sha256sum` on many POSIX systems or `Get-FileHash` in PowerShell).
- Compare POM, manifest, compiled classes, and generated resources if business contracts require.
- Check `project.build.outputTimestamp` and plugin versions when evaluating reproducible archives.
- Do not assume byte-for-byte equality across differing toolchains/JDK versions.

PowerShell example:

~~~powershell
Get-FileHash -Algorithm SHA256 target/maven-rollback-lab-1.0.0.jar
~~~

On Linux:

~~~bash
sha256sum target/maven-rollback-lab-1.0.0.jar
~~~

**Never enter fabricated checksums into checklists.** Real values must be measured from the build and kept alongside commit/toolchain metadata.

### 23.1. Reproducible Builds vs Functional Equivalence

Two builds can pass the same 5 tests and emit identical stdout while still having differing JAR bytes due to timestamps, plugin behavior, manifest, or generated files. Conversely, identical JAR bytes do not prove integration tests against a real database pass.

Per Apache Maven docs, `project.build.outputTimestamp` and Maven Artifact Plugin `artifact:compare` help evaluate reproducibility in a controlled environment. Do not force identical checksums across two JDKs unless your build contract requires binary reproducibility; apply appropriate functional/security/integrity criteria and explain differences.

## 24. What Does a Complete "Rollback Drill" Report Contain?

Report template for the build team:

~~~text
UPGRADE RUN: MAVEN-2026-EXAMPLE

Baseline:
  Git revision: <known-good commit>
  Maven Wrapper: 3.9.16
  JDK: 17
  POM plugins: pinned/approved
  CI checks: all required green

Candidate:
  Git revision: <upgrade commit>
  Maven Wrapper: 3.10.0
  Scope: sandbox + canary
  CI checks: statuses and links retained

Rollback rehearsal:
  Trigger: simulated build regression
  Action: revert candidate wrapper/config commit
  Restored Maven: 3.9.16 (verified by ./mvnw -version)
  Clean verify: PASS
  JUnit: 5 tests, 0 failures
  Application stdout: release-contract=v1; total-cents=11000
  Remote releases changed: none
  Owner/approver: recorded in internal runbook
~~~

`<known-good commit>` and `<upgrade commit>` are **report field placeholders**, not existing values. When filling in a real report, use verified commit hashes, CI job IDs, log links, and timestamps—never mark "PASS" without running.

### 24.1. Details Required in the Decision Record

- Reason for upgrading Maven and expected risks.
- List of affected repos/modules/runners/deploy paths.
- Baseline and candidate versions, release notes, compatibility.
- Canary scope and owner/approver.
- Artifact immutability/staging policy.
- Objective gate thresholds and observation window.
- Exact rollback action and execution environment.
- Evidence that a rollback rehearsal passed.
- Roll-forward option if rollback is blocked by irreversible schema/toolchain changes.
- Security signoff, incident contacts, and re-evaluation date.

## 25. Self-Check Questions

**Q1.** Does having a baseline `git tag` mean you are rollback-ready?

**A:** No. The Maven binary/Wrapper, JDK, plugins, CI image, settings/repositories, and tests must still be restorable and runnable in a real environment.

**Q2.** Does editing `distributionUrl` restore the Maven version in every CI job?

**A:** No, if CI calls system `mvn` instead of Maven Wrapper, or if a CI image/tool installation overrides it.

**Q3.** Why test downloading the old Maven distribution from an approved mirror?

**A:** Rollback fails if the old version was removed, blocked by network rules, or fails checksum verification.

**Q4.** Are Maven 3.9.16 and 3.10.0 within the same Maven major?

**A:** Yes. Both are Maven 3 releases, suitable for illustrating an upgrade with a less disruptive rollback path than a Maven 4 migration.

**Q5.** Why not upgrade JDK, plugins, POM 4.1.0, and Maven core in one commit?

**A:** It makes diagnosing regressions and reverting individual layers hard; splitting into gated phases is better.

**Q6.** Do `mvn -version` and `./mvnw -version` always match?

**A:** No. System Maven depends on PATH/tool installs; Wrapper selects a distribution from project config.

**Q7.** Can you roll back Maven core while keeping POM model 4.1.0?

**A:** Not to Maven 3 if the POM uses Maven 4-only features. You must revert the POM or maintain a compatible branch.

**Q8.** What minimum Java runtime does Maven 4 require?

**A:** Java 17 per the migration guide at the time of writing.

**Q9.** Does `git revert` undo artifacts already published to a repository?

**A:** No. It reverts changes in Git; remote artifacts require separate repository policy handling.

**Q10.** If a new plugin requires Maven 4, can you simply downgrade Wrapper to Maven 3?

**A:** No. Pin a Maven 3-compatible plugin version and verify the effective POM.

**Q11.** How many JUnit tests should the baseline lab run have?

**A:** Five JUnit 5 test methods, with the defined Java stdout.

**Q12.** Should you wipe `~/.m2/repository` during rollback to start "clean"?

**A:** Never delete indiscriminately. Use an isolated local repository/runner to test cold resolution.

**Q13.** Does `cache: maven` in GitHub Actions prove rollback succeeded?

**A:** No. It mainly caches dependencies; verify Maven version, test execution, and artifacts.

**Q14.** Does "Candidate CI green" mean company-wide rollout is safe?

**A:** Not yet. Canary, dual validation, rollback rehearsal, and representative projects are needed.

**Q15.** Why keep JDK/plugin versions matched to the baseline?

**A:** Those versions affect compatibility and outputs; changing too many variables while testing Maven invalidates the baseline.

**Q16.** Does a differing SHA-256 checksum always prove the candidate is broken?

**A:** Not always. Check timestamps, toolchain, plugins, and artifact contents; however, unexplained differences must block publishing.

**Q17.** Is `-DskipTests` acceptable as recovery proof?

**A:** No, when tests are a required gate. Proof requires executing the full policy suite.

**Q18.** Can you overwrite a released GAV with an old JAR to roll back?

**A:** No, under immutable Maven release workflows. Use quarantine/a new version and notify per policy.

**Q19.** Where should a CI pipeline using a Docker Maven image roll back?

**A:** Revert the image/tool installation to the old digest/version and verify `mvn -version` inside the container, not just Wrapper.

**Q20.** When can you declare "Rollback-ready"?

**A:** When the baseline is defined, binaries/settings/CI access remain functional, a **rollback rehearsal passed in a production-like environment** with all required checks passing, and owner plus runbook are clear.

## 26. Checklist Before Broad Rollout

1. Define reason for upgrading Maven and affected workflows.
2. Record exact baseline and candidate Maven versions.
3. Confirm whether the Maven candidate is GA or a release candidate.
4. Pin approved JDK and verify Maven runtime JDK.
5. Record baseline Git commit/tag from a real CI pass.
6. Confirm clean repository and small, easily revertible changeset.
7. Maintain Maven Wrapper or explicit CI image/toolchain version pins.
8. Verify `distributionUrl` points to the exact Maven ZIP.
9. Verify `distributionSha256Sum` from a trusted source if used.
10. Keep wrapper scripts matching the version/type in use.
11. Prove CI runs `./mvnw` or the exact pinned image.
12. Old Maven distribution remains downloadable on a clean runner.
13. Baseline plugin versions remain Maven-compatible.
14. No Maven 4-only POM features introduced while Maven 3 fallback is needed.
15. Parent/BOM/`pluginManagement` checked via effective POM.
16. Maven/JDK/plugin/extension versions and active profiles recorded.
17. `settings.xml`/mirrors/servers verified via protected configuration.
18. No credentials or private signing keys saved in baseline logs.
19. CI workflow runs full unit/integration tests without skipping.
20. Baseline JAR/POM/checksums and source revision archived.
21. Isolated local repositories used when suspecting cached state.
22. Full Reactor validation in place for multi-module projects.
23. Internal Maven plugins/extensions tested.
24. Toolchains/compiler/test JVMs verified when running multiple JDKs.
25. Secret/repository permissions kept at least privilege.
26. Candidate never published to production during sandbox phase.
27. Separate staging repository available for deploy rehearsals if needed.
28. Representative canary projects and scope defined.
29. Data-backed rollback triggers/thresholds established.
30. Owner/approver and communication channels assigned.
31. Maven core, plugin, JDK, image, and POM migrations separated.
32. One **full revert to baseline** successfully executed.
33. Rollback test uses clean build/isolated environment.
34. Post-rollback `./mvnw -version` matches baseline.
35. Post-rollback test counts/failures match accepted baseline.
36. Post-rollback Java output and critical contracts unchanged.
37. Confirmed published release GAVs were not overwritten.
38. Incident plan ready for faulty already-published artifacts.
39. No destructive force-push or reset on shared branches.
40. Retention active for Maven binaries/CI images and artifact dependencies.
41. Rollback steps cover settings/extensions deployed outside Git.
42. No indiscriminate deletion of global Maven caches or local artifacts.
43. Roll-forward option documented when external changes are irreversible.
44. Evidence report and root-cause review completed after canary.
45. Org-wide default switched only after all gates pass.

## 27. Official References

- [Apache Maven — Releases History](https://maven.apache.org/docs/history)
- [Apache Maven — Starting with Maven 4 (migration guide)](https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html)
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/wrapper/)
- [Apache Maven Wrapper Plugin — Usage](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/usage.html)
- [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html)
- [Apache Maven — Build Lifecycle (package, install, deploy)](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Maven Enforcer Plugin `requireMavenVersion`](https://maven.apache.org/enforcer/enforcer-rules/requireMavenVersion.html)
- [Apache Maven — Maven Enforcer Plugin `requireJavaVersion`](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html)
- [Apache Maven — Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
- [Apache Maven — Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Apache Maven — Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [GitHub — actions/setup-java](https://github.com/actions/setup-java)
- [JUnit 5 — User Guide](https://docs.junit.org/5.11.4/user-guide/)
