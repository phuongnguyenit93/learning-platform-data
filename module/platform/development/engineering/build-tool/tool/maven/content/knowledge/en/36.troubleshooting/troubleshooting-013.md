# Reproducing Errors with a Minimal POM and Preserving Evidence Before Fixing in Maven

## 1. Why Reproduce Before Fixing?

A Java project fails when running `mvn clean verify` on CI. A developer immediately wipes `~/.m2/repository`, upgrades multiple plugins and dependencies, switches the JDK, reruns, and sees `BUILD SUCCESS`. The result looks fine, yet three questions remain: **what was the original bug, which change actually fixed it, and can anyone else verify that conclusion?**

A sound diagnostic workflow does not start with shotgun edits. It starts by preserving the failing state, recording the **failure signature**, and then constructing a **minimal reproducible example (MRE)**: the smallest combination of POM, source, tests, data, and environment conditions that still produces **the exact original failure**. Only once you have a stable MRE does fixing one variable and running a controlled check provide strong evidence that the fix works.

This Knowledge article belongs to **Troubleshooting** on **Reproducing errors with a minimal POM and preserving evidence before fixing**. Topics covered include:

1. Capturing the Maven command, commit SHA, working-tree state, JDK/Maven versions, plugin goal, and reports before editing anything.
2. Distinguishing symptom, root bug, failure signature, hypothesis, and evidence-backed conclusion.
3. Minimizing a multi-module/parent/profile Maven project down to a minimal POM **while preserving the failing behavior**.
4. Protecting `target/surefire-reports`, `target/failsafe-reports`, and logs before `clean` wipes them.
5. Using Maven `-e`, `-X`, Help Plugin, Dependency Plugin, and an isolated local repository when needed.
6. Practicing on Java 17 + JUnit 5 with an intentional bug: test expects 4 while code returns 3.
7. Preserving before/after evidence, fixing a single line, and proving the transition from `BUILD FAILURE` to `BUILD SUCCESS`.
8. Understanding specifics of network errors, dependency conflicts, parent/BOMs, Windows/CI, SNAPSHOTs, and flaky/parallel tests.
9. Designing CI to upload reports on build failure without masking Maven's exit status.
10. Sharing a reproducible bug report without exposing passwords, tokens, or internal source code.

**Example environment:** Maven 3.8+, JDK 17+, Maven Compiler Plugin 3.13.0, Surefire Plugin 3.5.4, Maven JAR Plugin 3.4.2, JUnit Jupiter 5.11.4. These versions are pinned for the exercise; no claim is made that they are always the latest.

## 2. Symptom vs. Root Cause

### Symptom

A build can print:

~~~text
[ERROR] Failed to execute goal ...
[INFO] BUILD FAILURE
~~~

That is only **Maven's summary that execution did not finish**. It does not reveal whether the cause is source code, Maven settings, compiler, tests, or a remote repository.

A more specific case:

~~~text
Test: demo.repro.AdderTest.addsTwoNumbers
expected: <4> but was: <3>
Tests run: 1, Failures: 1, Errors: 0, Skipped: 0
BUILD FAILURE
~~~

These lines are an **excerpt of expected output** for the hands-on exercise below, not a log captured from a specific machine.

### Failure signature

To confirm two builds hit **the exact same failure**, record:

~~~text
Maven phase/goal: test / maven-surefire-plugin:test
Module: demo.repro:adder-repro
Exception type: org.opentest4j.AssertionFailedError
Test: demo.repro.AdderTest.addsTwoNumbers
Expected/actual: 4 / 3
Maven exit status: nonzero
Reports: Surefire XML has 1 failure
~~~

Timestamps, durations, stack frame ordering, and version numbers in logs may vary without changing the failure's nature. However, **one build failing to resolve JUnit** and **one build failing assertion 4/3** must never be called the same failure simply because both print `BUILD FAILURE`.

### Hypothesis and root cause

If the code has:

~~~java
return left + right - 1;
~~~

inside the addition method, a reasonable hypothesis is that `- 1` causes the mismatch. Only after changing it to `left + right`, running **the exact same test, command, and equivalent conditions**, and checking outcome and test count do you hold strong evidence that it was the cause in the demo.

Do not conclude a root cause from a single error line: a `ClassNotFoundException` can stem from a missing dependency, scope, classloader, or test runtime; a 401 can stem from several credential configs.

## 3. Correct Sequence of Steps

~~~text
Failure occurs
   │
   ▼
Record source/commit + environment + command + exit code
   │
   ▼
Save logs and reports BEFORE deleting target or rerunning
   │
   ▼
Identify failing module, goal, phase, and signature
   │
   ▼
Create an isolated reproduction without mutating the original
   │
   ▼
Reduce POM/source/test/fixtures incrementally
   │
   ▼
MRE still fails with the EXACT SAME signature
   │
   ▼
Fix a single cause and rerun
   │
   ├── Still fails / different error → continue investigating
   │
   └── PASSES with same test count → run control check
                      │
                      ▼
             Full project/CI regression
                      │
                      ▼
           Report with before/after evidence
~~~

**Crucial rule:** `mvn clean verify` wipes `target` before running subsequent phases. Therefore, existing report files in `target` must be copied to an independent directory **before** adding `clean`, editing code, or rerunning.

Never treat a single green run as absolute proof for flaky bugs; record trial counts and failure frequencies.

## 4. Initial Evidence Snapshot

Minimum information set:

| Component | Why save it |
| --- | --- |
| Commit SHA and Git status | Pinpoints exact failing tree, including uncommitted changes. |
| OS/architecture/shell | Distinguishes Windows/Linux, paths, and native tools. |
| `java -version` | Running JDK version/vendor. |
| `mvn --version` | Maven version and Java runtime Maven actually uses. |
| Verbatim Maven command | `-P`, `-D`, `-pl`, `-am`, `-T` change behavior. |
| Maven log/exit code | Shows failing goal and confirms status. |
| Surefire/Failsafe XML | Counts of tests/failures/errors/skipped and stack traces. |
| Effective POM/profiles (when needed) | Clarifies inherited plugin config and profiles. |
| Dependency tree (when needed) | Clarifies resolved versions/scopes/exclusions. |
| Cache/repository state (when relevant) | Separates SNAPSHOTs/stale caches/mirrors. |
| Timestamp and run ID | Network/service-dependent failures can shift over time. |

Commands **strictly for identifying the environment** once the repository has been reviewed and approved to run:

~~~bash
git rev-parse HEAD
git status --short
java -version
mvn --version
~~~

`git rev-parse HEAD` reflects only the commit; uncommitted changes must be recorded separately. On CI PRs, also note whether the checkout is PR head or merge ref. Never paste full diffs containing internal source onto public issues just to provide “complete evidence”.

### Safety warning

Maven plugins, core extensions in `.mvn/extensions.xml`, Maven Wrapper, and tests can execute code. For unfamiliar repositories or untrusted PRs, **static-review before executing**, then run in an isolated runner without publishing/cloud/signing secrets. Even `mvn help:effective-pom` launches Maven/Help Plugin and can load extensions. Troubleshooting is never a reason to run untrusted code with high privileges.

## 5. Classify the Failure to Pick the Right POM Reduction Strategy

| Category | Common symptoms | What to keep in the MRE |
| --- | --- | --- |
| Model/XML | `Non-parseable POM`, malformed plugin. | Relevant POM bytes/config. |
| Parent/BOM | `Non-resolvable parent POM`, broken imported BOM. | Parent coordinates, relativePath, repository. |
| Dependency resolution | `Could not resolve dependencies`. | GAV, versions, sanitized repo/mirror/settings. |
| Plugin resolution | `No plugin found`, unresolved goal prefix. | Plugin GAV, `pluginRepositories`, metadata. |
| Compiler | `release version not supported`, compilation error. | JDK/compiler plugin/source/target. |
| Annotation processing | Generated symbols missing. | Processor plugin/dependency/version. |
| Unit test | Assertion or test exception. | Test source, fixture, Surefire/JUnit. |
| Integration test | Service timeout/DB error. | Failsafe, service/port/schema/fixture. |
| Packaging | Missing classes/resources, wrong manifest. | Packaging plugins and paths. |
| Multi-module | Consuming stale module artifact. | Parent/modules and dependency edges. |
| CI-only | Local PASS, CI FAIL. | Runner/JDK/Maven/profiles/cache/OS. |
| Parallel/flaky | Timing-dependent failure. | `-T`, forks, ports, test data/shared state. |
| Network/auth | HTTP 401/403/404/429, timeout. | Endpoint/policy, proxy, auth mapping. |

An MRE **does not have to consist of a single `pom.xml`**. If the bug arises from parent inheritance, repository tokens, TLS truststores, databases, or the wrapper, stripping that condition out altogether eliminates the failure you want to reproduce.

### Minimal, complete, reproducible

A strong reproduction is simultaneously:

- **Minimal:** strips away irrelevant parts.
- **Complete:** provides all POM/source/data/instructions needed to run.
- **Reproducible:** others observe the same failure signature under the documented conditions.
- **Faithful:** does not turn a test failure into a missing-dependency error.
- **Safe:** omits credentials, private keys, PII, or restricted internal data.

## 6. How to Reduce a Large Project into an MRE

### Preserve the initial failing case

In organizations, best practice is creating a controlled checkout copy, branch, worktree, or separate directory snapshot. Never run `git reset --hard`, delete sources, or wipe target evidence on the working tree under investigation. If uncommitted changes exist, save them via an approved mechanism before shrinking.

### Reduce incrementally

1. Run the original command and record its signature.
2. Remove one **unused** dependency; rerun.
3. If the signature stays identical, keep the reduction. If the failure disappears, revert.
4. Continue with unrelated plugin configurations, profiles, sources, and test fixtures.
5. Remove the parent POM only if you reproduce relevant effective settings/configs in the standalone copy.
6. For multi-module builds, retain the minimal modules + needed upstreams.
7. If the failure mutates into “cannot resolve parent/dependency”, do not call that success; restore what was removed.
8. Once nothing further can be stripped without losing the identical error, freeze the MRE and document instructions.

A **PASSING stripped-down copy** usually proves only that you **deleted the failing factor**, not that you built a successful MRE. An MRE for a bug must **FAIL deterministically** before fixing.

### Change one variable at a time

For example, if you change Compiler Plugin, JDK, Surefire, parent POM, and dependency versions simultaneously and the build PASSES, you lose attribution. Use **delta debugging**: change one variable/small group per trial, recording the diff and outcome.

### When multiple modules must stay

Suppose:

~~~text
root/
├── pom.xml                # aggregator, parent
├── api/pom.xml
├── core/pom.xml           # depends on api
├── service/pom.xml        # depends on core
└── integration/pom.xml    # system-wide tests
~~~

For a compile/test failure inside `service`, you can try:

~~~bash
mvn -B -ntp -pl :service -am clean verify
~~~

`-pl` selects the module; `-am` includes upstream dependencies in the Reactor. However, this command **does not verify other modules** and will not reproduce failures belonging to the integration module or aggregator if unselected.

## 7. Runnable MRE: Java 17, Deterministic Reproducible JUnit Failure

Create a small project **with no database, network services, or Docker dependencies**:

~~~text
maven-minimal-repro/
├── pom.xml
├── src/
│   ├── main/java/demo/repro/Adder.java
│   └── test/java/demo/repro/AdderTest.java
└── evidence/                  # Directory you create later, outside target
~~~

Source contains an intentional bug: computing `left + right - 1` instead of `left + right`. The test expects 4 for inputs 2,2. This lets you compare **failure → fix → pass** cleanly without complex machinery.

### 7.1. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo.repro</groupId>
    <artifactId>adder-repro</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
                <version>3.4.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <rerunFailingTestsCount>0</rerunFailingTestsCount>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Explanation:**

- `groupId/artifactId/version` identify an isolated MRE, pointing to no production library.
- `packaging=jar` provides default Java lifecycle bindings.
- `maven.compiler.release=17` sets the bytecode/API target; it does not choose the JVM running Maven.
- JUnit Jupiter is used only in `test` scope.
- Surefire 3.5.4 supports JUnit 5 and writes XML reports.
- `failIfNoTests=true` guards against a “green” build caused by zero test discovery.
- `rerunFailingTestsCount=0` prevents a test that FAILS and then PASSES on rerun from muddying conclusions.
- Pinning plugin versions makes reproduction more consistent across machines.

This is a complete POM. For real Maven bugs, aim to retain the **fewest plugins needed to trigger the symptom**, rather than forcing every project to copy this exact plugin list.

### 7.2. `src/main/java/demo/repro/Adder.java` — intentionally buggy code

~~~java
package demo.repro;

public final class Adder {
    private Adder() {
    }

    public static int add(int left, int right) {
        return left + right - 1;
    }

    public static void main(String[] args) {
        System.out.println(add(2, 2));
    }
}
~~~

Current logic returns `3` for `2`, `2`. This is a simulated business-logic bug, not a Maven bug itself; Maven/Surefire help **reproduce and capture evidence**.

### 7.3. `src/test/java/demo/repro/AdderTest.java`

~~~java
package demo.repro;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AdderTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(4, Adder.add(2, 2));
    }
}
~~~

`AdderTest` matches Surefire's naming pattern. The test expects `4` while the implementation returns `3`, so it FAILS deterministically once Java/Maven/JUnit are properly configured.

### 7.4. Run the initial failing build

From `maven-minimal-repro`:

~~~bash
java -version
mvn --version
mvn -B -ntp clean verify
~~~

Maven passes through compile/test-compile and Surefire runs `AdderTest.addsTwoNumbers` in the `test` phase. Because the assertion FAILS, `verify` does not finish and Maven never reaches a successful `package`.

**Expected log excerpt (not verbatim full terminal output):**

~~~text
org.opentest4j.AssertionFailedError:
expected: <4> but was: <3>
Tests run: 1, Failures: 1, Errors: 0, Skipped: 0
BUILD FAILURE
~~~

Check: **1 test actually executed; 1 failure; nonzero Maven exit code**. If the build fails instead unable to download JUnit, that is a **dependency resolution error**, not a successful reproduction of this exercise.

### 7.5. Run Java directly to observe actual value

Once compilation succeeds:

~~~bash
java -cp target/classes demo.repro.Adder
~~~

**Exact stdout of the broken version:**

~~~text
3
~~~

Note: `target/classes` exists only after compilation completes. If Maven fails while reading the POM or resolving dependencies before compiler runs, the Java command cannot run; that is a separate experimental state.

## 8. Preserve Evidence **Before** Changing One Line

Place `evidence/` at the project root **outside `target/`**. The next `clean` run wipes old `target/surefire-reports`.

### 8.1. Bash on Linux/macOS

In an interactive terminal at the MRE root:

~~~bash
mkdir -p evidence
java -version > evidence/java-version.before.txt 2>&1
mvn --version > evidence/maven-version.before.txt 2>&1
mvn -B -ntp clean verify > evidence/verify-before.log 2>&1
printf '%s\n' "$?" > evidence/verify-before-exit.txt
~~~

**Important:** `printf` must run **immediately after Maven**, because `$?` holds the exit status of the most recent command. In scripts with `set -e`, a failing Maven command aborts the shell before saving exit status; explicitly use `if ...; then ...; else ...; fi` or manage `errexit` to capture complete evidence.

After Maven has run Surefire, copy the reports:

~~~bash
cp target/surefire-reports/TEST-demo.repro.AdderTest.xml evidence/TEST-demo.repro.AdderTest.before.xml
cp target/surefire-reports/demo.repro.AdderTest.txt evidence/AdderTest.before.txt
~~~

Copy only if the files actually exist; never fabricate dummy XML if no report was generated. Plugin configs can alter `reportsDirectory` or suffixes.

### 8.2. Windows PowerShell 5.1/7

~~~powershell
New-Item -ItemType Directory -Force evidence | Out-Null
java -version *> evidence\java-version.before.txt
mvn --version *> evidence\maven-version.before.txt
mvn -B -ntp clean verify *> evidence\verify-before.log
$verifyExit = $LASTEXITCODE
Set-Content evidence\verify-before-exit.txt $verifyExit
Copy-Item target\surefire-reports\TEST-demo.repro.AdderTest.xml evidence\TEST-demo.repro.AdderTest.before.xml
~~~

PowerShell's `*>` redirection writes multiple streams to a file, with encoding/format depending on PowerShell version; inspect log files when feeding them to parsers. `$LASTEXITCODE` must be captured immediately after the native `mvn` command. In CI, jobs must return Maven's actual status; never save logs and default to success.

### 8.3. Trace record to preserve

A case record should look like:

~~~text
case: adder-repro
source: demo project Adder.java before fix
command: mvn -B -ntp clean verify
jdk: see java-version.before.txt
maven: see maven-version.before.txt
test: demo.repro.AdderTest.addsTwoNumbers
failure: expected 4, actual 3
test count: 1
maven exit: nonzero, see verify-before-exit.txt
logs: verify-before.log
reports: TEST-demo.repro.AdderTest.before.xml
status: reproduced before fix, not yet repaired
~~~

This is an expected-result record template, not a log executed in the reader's environment. If the project comes from Git, add the commit SHA and uncommitted diffs — sensitive data must be checked before sharing.

### 8.4. Record evidence hashes when needed

On Linux/macOS:

~~~bash
sha256sum evidence/verify-before.log
sha256sum evidence/TEST-demo.repro.AdderTest.before.xml
~~~

Windows PowerShell uses `Get-FileHash`. Digest values depend on actual bytes; there is no fixed hash to copy from docs. Hashing detects post-save modification of evidence files; if an attacker controls both the file and the hash source, a checksum **does not authenticate authorship by itself**.

## 9. Read XML: Look Beyond “BUILD FAILURE”

Surefire writes test results by default under:

~~~text
target/surefire-reports/
    TEST-demo.repro.AdderTest.xml
    demo.repro.AdderTest.txt
~~~

XML records `tests`, `failures`, `errors`, `skipped`, and `<testcase>` details. **Illustrative fragment**:

~~~xml
<testsuite
    name="demo.repro.AdderTest"
    tests="1"
    failures="1"
    errors="0"
    skipped="0">
    <testcase
        classname="demo.repro.AdderTest"
        name="addsTwoNumbers">
        <failure message="expected: &lt;4&gt; but was: &lt;3&gt;"/>
    </testcase>
</testsuite>
~~~

This **is not a complete Surefire XML file**; real files include duration, properties, provider metadata, and full stack traces.

Distinguish:

- **Failure:** unmet assertion (as in our demo).
- **Error:** unexpected exception during test/setup/teardown.
- **Skipped:** test skipped, not counted as PASS.
- **No reports:** build failed before `test`, or `reportsDirectory` was overridden.
- **Zero tests:** no tests discovered; invalid for an MRE requiring a test.
- **One matching failure:** intended test failed with data ready for before/after comparison.

**Identical test count and test identifier** are critical. A “fix” that drops test count from 1 to 0 can turn a build falsely green if the plugin does not enforce no-tests checks.

## 10. Fix One Variable and Rerun

With evidence snapshotted, now edit `src/main/java/demo/repro/Adder.java`.

**Before:**

~~~java
return left + right - 1;
~~~

**After:**

~~~java
return left + right;
~~~

Do not change test assertions, plugin versions, POM, JDK, or the command at the same time. Doing so destroys attribution between before and after.

Run:

~~~bash
mvn -B -ntp clean verify
~~~

**Expected log summary:**

~~~text
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

Once the build PASSES, run:

~~~bash
java -cp target/classes demo.repro.Adder
~~~

**Exact stdout after fix:**

~~~text
4
~~~

Two independent pieces of evidence: Surefire passes the same assertion, and the program prints the expected output.

### Save post-fix reports

Linux/macOS:

~~~bash
mvn -B -ntp clean verify > evidence/verify-after.log 2>&1
printf '%s\n' "$?" > evidence/verify-after-exit.txt
cp target/surefire-reports/TEST-demo.repro.AdderTest.xml evidence/TEST-demo.repro.AdderTest.after.xml
~~~

Windows:

~~~powershell
mvn -B -ntp clean verify *> evidence\verify-after.log
$verifyExit = $LASTEXITCODE
Set-Content evidence\verify-after-exit.txt $verifyExit
Copy-Item target\surefire-reports\TEST-demo.repro.AdderTest.xml evidence\TEST-demo.repro.AdderTest.after.xml
~~~

Do not overwrite `*.before.*` when rerunning. To prove causality even more strongly in a **clean copy**, revert only that single broken line, confirm the test FAILS again, then reapply the fix and confirm PASS. Never perform reversal experiments on an active release branch.

### Control comparison table

| Criterion | Before fix | After fix |
| --- | --- | --- |
| JDK/Maven/POM | Unchanged | Unchanged |
| Source expression | `left + right - 1` | `left + right` |
| Command | `mvn -B -ntp clean verify` | Same command |
| Unit tests | 1 run / 1 failed | 1 run / 0 failed |
| Expected/actual | 4 / 3 | 4 / 4 |
| Java stdout | `3` | `4` |
| Maven | `BUILD FAILURE` | `BUILD SUCCESS` |
| Evidence | `verify-before.log`, XML before | `verify-after.log`, XML after |

**A passing MRE does not prove the production codebase passes.** Once the root cause is clear, apply the fix to the real project and run the full Maven Reactor, active CI profiles, integration tests, and quality gates.

## 11. When to Add Maven `-e` and `-X`?

Maven offers two diagnostic verbosity levels:

~~~bash
mvn -B -ntp -e clean verify
mvn -B -ntp -X clean verify
~~~

- `-e`/`--errors` adds stack traces to expose exception chains.
- `-X`/`--debug` turns on verbose debug logs useful for plugin resolution, parameters, classpath, repositories, and Maven internals.

**Recommended order:**

1. Original command and exit code.
2. First failing module/goal and test XMLs.
3. If full stack traces are needed, `-e`.
4. If still insufficient, `-X` in an isolated environment.
5. Review/redact logs before sharing externally.

Never upload raw `-X` logs blindly: they can reveal internal repository URLs, system properties, usernames, paths, plugin parameters, and even secret data printed by scripts/plugins. Maven masks certain fields, yet cannot guarantee every plugin logs safely.

**When the error is already clear (`expected 4, actual 3`), `-X` is unnecessary.** Longer logs do not clarify the root cause in this demo.

## 12. Maven Help Plugin: Inspecting Effective Applied Config

Large projects inherit plugin executions/versions from parents or active profiles. Once code/project are trusted enough to invoke Maven, use a pinned Help Plugin version:

~~~bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose -Doutput=evidence/effective-pom.xml
~~~

`-Dverbose` adds XML comments noting configuration provenance, helping trace whether a plugin version came from parent/super POM or current project config.

Inspect active profiles:

~~~bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
~~~

**Limitations:**

- Effective POM reflects active profiles and properties of the current invocation.
- If the bug appears only under `-Pci` or a specific property, keep them when running diagnostics.
- Output may expose private/internal URLs or properties; inspect before sharing.
- Help Plugin is itself an executable Maven goal, not a purely safe static parser for unreviewed POMs.
- Effective POM does not replace source POMs and does not expose the history of a plugin binary.

### Why does snapshotting effective POM help?

When someone says “the child POM doesn't even declare plugin X,” plugin X might be inherited from the parent's `build/plugins`. In the MRE, copy that plugin's effective config or retain the parent; dropping the parent can make the bug vanish simply because the plugin stops running.

## 13. Maven Dependency Plugin: When Errors Involve GAVs/Scopes

For `NoSuchMethodError`, `ClassNotFoundException`, or wrong SLF4J/Guava/JUnit providers, a resolved dependency tree provides vital evidence:

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -DoutputType=text -DoutputFile=evidence/dependency-tree.txt
~~~

Maven Dependency Plugin's `tree` goal prints the scoped/versioned dependency graph. It is not a full build-plan BOM and **does not necessarily list plugin runtime dependencies or core extensions**.

If Maven cannot resolve parent/dependencies initially, `dependency:tree` also fails. Preserve resolver logs, POM/GAVs, and sanitized repository settings—**never invent an imaginary dependency tree**.

### Version snapshots and dependency mediation

A library pulled in under multiple versions is resolved by Maven dependency mediation using nearest-definition/management rules. An MRE keeping only a direct dependency can drop the conflict. Retain the **transitive path leading to the selected version** and inspect the resolved tree.

### Repository/settings

When an internal dependency resolves only via a corporate mirror or private server, a public MRE cannot point to internal URLs with real tokens. You can set up a synthetic fixture repository, summarize repository policy, and supply sanitized logs. If impossible to reproduce outside a private environment, state that limitation candidly.

## 14. Cache, Offline, Updates, and Impact on Reproduction

### Never wipe the local Maven cache blindly

`~/.m2/repository` holds dependencies, plugin artifacts, and metadata. It can be involved in stale SNAPSHOT/corrupt artifact issues, yet also holds evidence of which binaries were used.

Test an isolated cache:

~~~bash
mvn -B -ntp -Dmaven.repo.local=./.repro-m2 clean verify
~~~

This is an **intentional experiment**: Maven may re-download artifacts into `.repro-m2`, causing outcomes to differ because cache/repository state changed. Document the setup and do not treat it as identical to the original run.

### `-o` and `-U`

~~~bash
mvn -o clean verify
mvn -U clean verify
~~~

- `-o` forces Maven's resolver offline; if cache lacks an artifact/plugin, it FAILS with a new error. It is not a sandbox blocking plugins/scripts already cached from running.
- `-U` forces update checks per Maven snapshot/update behavior; it does not fix wrong GAVs or repo permissions.

If a flag yields a different outcome, treat it as **a new clue to investigate**. Never silently add flags and claim the original error was reproduced.

### Maven Wrapper

Projects using Maven Wrapper `./mvnw` may run a different Maven version than system `mvn`. If the failure occurs only via Wrapper, retain wrapper scripts/properties/URL/digest in the MRE. Wrapper is also an executable input; static-review before running unfamiliar repos.

## 15. Failure Categories That Cannot Be Faithfully Reproduced by POM Alone

### JDK/toolchain errors

If a POM demands Java release 21 while the runner runs JDK 17, the compiler error may be `release version 21 not supported`. Do not immediately downgrade `maven.compiler.release` to 17 without checking the project's true Java requirement and target toolchain. The MRE must document **Maven's runtime JDK**, compiler plugin, and release target.

### Network/permission errors

HTTP 401/403/404/429 or TLS timeouts depend on remote servers, corporate proxies, certificate truststores, and token scopes. A POM passing on another network does not prove a fix.

- 401: authentication/credentials or server policy issue.
- 403: access denied by permissions/policy.
- 404: artifact/endpoint missing, sometimes masked by policy.
- 429: rate limit.
- Timeout/5xx: network/server or infrastructure issues.

Never share credentials or hit production endpoints just to make a public MRE. If a service exists only on an intranet, document the conditions or supply a lawful stub.

### Failsafe/database/container errors

Integration tests may rely on DB schemas, fixed ports, Docker/Testcontainers, files, or service lifecycles. A faithful MRE may need a test container or small fixture **with clean provenance/licensing and synthetic data**. Never copy production DB snapshots containing sensitive data.

### Windows/Linux errors

File paths, case sensitivity, separators, locales/line endings, and native executables alter behavior. When a bug appears only on Windows, the MRE must run on the matching Windows shell/toolchain; never declare “cannot reproduce” simply because Linux stays green.

## 16. Flaky Errors: Preserve Frequency, Not Just One Snapshot

An intermittent failure may stem from timing, `-T`, Surefire forks, test order, ports, DB schemas, or network load.

For **reviewed projects whose tests have no unintended side effects**, a Bash loop:

~~~bash
for i in 1 2 3 4 5; do
  echo "Trial $i"
  mvn -B -ntp clean verify || {
    echo "Failure in trial $i"
    break
  }
done
~~~

PowerShell:

~~~powershell
1..5 | ForEach-Object {
    Write-Host "Trial $_"
    mvn -B -ntp clean verify
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Failure in trial $_"
        break
    }
}
~~~

Passing 5/5 still does not prove a race condition is gone; measure failure frequency and compare serial vs. parallel runs under matching conditions. Increase trial counts proportional to cost and severity, avoiding loops on `deploy` or production-mutating tasks.

Specifically:

- `-T 1` vs. `-T 2`/`-T 4` tests reactor concurrency.
- `forkCount` tests JVM forks.
- JUnit parallel execution tests test method/class concurrency.
- `rerunFailingTestsCount` helps spot flaky tests, yet **can mask final outcomes** if you inspect only build status.
- Passing on a rerun never proves the root cause was fixed.

Report frequencies such as “3/20 runs threw BindException under -T 2; 0/20 under -T 1” rather than “fails sometimes”. Also inspect hidden shared resources and preserve XML/logs from every failing trial.

## 17. CI Preserving Results When `verify` FAILS

In GitHub Actions, if a test assertion fails in `test`, Surefire has already generated XML even though Maven never reaches `verify`. Adding an upload step with `always()` preserves run evidence for developers to download.

Example demo workflow:

~~~yaml
name: Maven Minimal Repro

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  reproduce:
    runs-on: ubuntu-latest
    timeout-minutes: 15

    steps:
      - name: Checkout source
        uses: actions/checkout@v7
        with:
          persist-credentials: false

      - name: Set up Java 17
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
          cache-read-only: ${{ github.event_name == 'pull_request' }}

      - name: Record environment
        run: |
          java -version
          mvn --version
          git rev-parse HEAD

      - name: Reproduce Maven failure
        run: mvn -B -ntp clean verify

      - name: Upload available reports
        if: ${{ always() }}
        uses: actions/upload-artifact@v7
        with:
          name: maven-repro-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            **/target/surefire-reports/**
            **/target/failsafe-reports/**
            evidence/**
          if-no-files-found: warn
          retention-days: 7
~~~

Explanation:

- Check out the event's ref/SHA; understanding whether you test PR head or merge ref requires knowing GitHub Actions event semantics.
- `permissions: contents: read` restricts token scope in the verify job; never grant release secrets to PRs.
- `setup-java` installs Temurin Java 17; log exact patch/runtime versions.
- Caching speeds up dependency resolution, **not guaranteeing artifact trust**.
- The Maven step keeps its real exit status; never add `continue-on-error: true` or `|| true`.
- `always()` attempts upload even after failure; if the build fails before generating reports, `if-no-files-found: warn` flags missing files.
- Action major versions reflect authoring time; verify runner/runtime support on self-hosted/GitHub Enterprise, and pin immutable action SHAs if security policy requires.
- `upload-artifact` archives files only; it does not parse Surefire XML into GitHub test annotations automatically.

### Saving Maven's exact exit code as an evidence file

Replace the build step with a shell block (Bash on GitHub-hosted Ubuntu):

~~~bash
mkdir -p evidence
set +e
mvn -B -ntp clean verify > evidence/verify-before.log 2>&1
build_exit=$?
printf '%s\n' "$build_exit" > evidence/verify-before-exit.txt
exit "$build_exit"
~~~

The `exit "$build_exit"` line is critical, because writing the exit code to a file without exiting non-zero turns the job “falsely green”. This block **replaces the build step**, rather than running after a step that already failed.

## 18. Evidence Package and Bug Report Template

Reasonable directory bundle:

~~~text
case/
├── reproducer/
│   ├── pom.xml
│   ├── src/main/java/demo/repro/Adder.java
│   └── src/test/java/demo/repro/AdderTest.java
├── evidence/
│   ├── java-version.before.txt
│   ├── maven-version.before.txt
│   ├── verify-before.log
│   ├── verify-before-exit.txt
│   ├── TEST-demo.repro.AdderTest.before.xml
│   ├── verify-after.log
│   ├── verify-after-exit.txt
│   └── TEST-demo.repro.AdderTest.after.xml
└── README.md
~~~

The case `README` should include:

- **Title:** specific failure, not just “Maven broken”.
- **Environment:** OS/JDK/Maven/plugin versions.
- **Revision:** commit SHA and working-tree differences if any.
- **Reproduction command:** exact working directory, flags, profiles.
- **Expected/observed:** values and failure signature.
- **Minimality:** what was removed and why the failure persists.
- **Artifacts:** paths to reports/logs/exit statuses.
- **Hypothesis/root cause:** verifiable mechanism.
- **Fix:** minimal diff; before/after outcomes.
- **Security:** confirmation evidence was reviewed before sharing.
- **Limitations:** CI/service conditions that cannot be reproduced standalone.

Example case summary:

~~~text
Title: Adder.add(2,2) yields 3; expected 4
Maven project: demo.repro:adder-repro:1.0.0-SNAPSHOT
Java: 17
Maven command: mvn -B -ntp clean verify
Failing goal: maven-surefire-plugin:3.5.4:test
Test: demo.repro.AdderTest.addsTwoNumbers
Observed: expected <4> but was <3>
Before: 1 test; 1 failure; nonzero Maven exit
Fix: remove "- 1" from Adder.add
After: same test PASS; Maven exit 0; Java stdout 4
Evidence: verify-before/after.log, Surefire XML, versions
Scope: minimal Maven/Java exercise, no external services
~~~

This is a **sample record after running the demo properly**, never a substitute for real logs and results.

### Hashing evidence

If you need to verify evidence files weren't altered during internal sharing, record SHA-256 digests. However, when publicizing sources or logs with sensitive contents, never “just hash and upload raw files” without redacting first.

## 19. Security: Do Not Turn Debug Logs into a New Incident

Potential sources of sensitive data:

- `settings.xml`, effective settings, server tokens.
- Maven `-X` logs and plugin parameter logs.
- Private repository/proxy URLs.
- Environment variables and CI secret injections.
- Test stdout/stderr and exception messages.
- Credentials embedded in URLs or command lines.
- Source paths exposing usernames/project/customer IDs.
- Database fixtures containing real data.

Sharing workflow:

1. Keep the **original copy** under appropriate access controls and retention.
2. Produce a **redacted copy** for sharing.
3. Strip/tokenize passwords, private URLs, and PII without fabricating stack traces.
4. Use synthetic test fixtures whenever possible.
5. If redaction removes the diagnostic signal, move to an authorized secure channel instead of a public issue.
6. If token exposure is suspected, follow incident/rotation policy immediately.

Never hand over your entire `~/.m2/repository` or `~/.m2/settings.xml` to maintainers. They contain unrelated items, internal artifacts/caches/metadata, and secrets.

## 20. Common Pitfalls During Reproduction

| Symptom | Why | Fix |
| --- | --- | --- |
| MRE stops failing. | Removed parent/profile/fixture causing the bug. | Restore what was dropped. |
| Fails missing JUnit instead of assertion. | MRE failed to resolve test dependency. | Fix repo/dependency first, then reproduce 4/3. |
| Old report lost. | `clean` wiped `target`. | Copy into `evidence/` before rerunning. |
| Missing Surefire XML. | Failed before test or custom `reportsDirectory`. | Check phase/goal and report config. |
| Build PASSES yet 0 tests. | Tests skipped/wrong naming. | `failIfNoTests`, compare XML counts. |
| Post-“fix” run has fewer tests. | Deleted/disabled test. | Restore and retest. |
| Both runs print `BUILD FAILURE`. | Two distinct failures. | Compare failure signatures. |
| `-X` log exposes tokens. | Unreviewed/unredacted. | Keep original internal, share only sanitized copy. |
| Local PASS, CI FAIL. | Different JVM/Maven/profiles/OS/caches. | Compare exact toolchain and CI SHA. |
| Wrong plugin version. | Unpinned or different parent. | Inspect effective POM/actual log. |
| `dependency:tree` won't run. | Resolution fails early. | Preserve resolution logs. |
| Fresh cache makes bug disappear. | Stale/corrupt artifact in old cache. | Record as env variable; do not wipe blindly. |
| `mvn -o` creates a new error. | Cache lacks artifact/plugin. | Do not confuse offline failure with original bug. |
| `-U` changes SNAPSHOT. | Update policy/repository state. | Record resolved build timestamp/version. |
| MRE behaves differently on Windows. | Path/casing/encoding/native tool. | Document and test on the right OS. |
| Only parallel builds fail. | Race in tests/plugins/ports/schema. | Controlled serial/parallel comparison. |
| Rerun PASSES yet bug returns. | Unfixed flaky bug. | Measure failure rate across multiple trials. |
| Changed multiple dependencies at once. | Lost cause attribution. | Fix one variable; return to baseline. |
| Fails on wrapper, passes on system Maven. | Different distribution/launcher. | Keep wrapper config in MRE. |
| Public bug report lacks inputs. | Screenshot only. | Supply sanitized POM/source/test/log. |
| MRE PASSES after fix yet full project FAILS. | Second bug or simplified-away interaction. | Run full Reactor/CI regression. |

## 21. Practice Exercises

### Exercise A — Is this the exact same failure?

Run 1:

~~~text
AdderTest.addsTwoNumbers
expected: <4> but was: <3>
BUILD FAILURE
~~~

Run 2:

~~~text
Could not resolve org.junit.jupiter:junit-jupiter
BUILD FAILURE
~~~

**Answer:** No. Run 2 never reached the assertion; it is a resolution failure. Restore dependency/build environment and recheck the exact failure signature.

### Exercise B — Complete the full hands-on exercise

1. Create `pom.xml`, `Adder.java`, and `AdderTest.java` from section 7.
2. Run `mvn --version`/`java -version`.
3. Run `mvn -B -ntp clean verify` and confirm 1 test FAILS.
4. Capture exit code, Maven log, and Surefire XML into `evidence/`.
5. Run `java -cp target/classes demo.repro.Adder` and verify stdout `3`.
6. Change only the single line `return left + right - 1;` to `return left + right;`.
7. Rerun the exact same Maven command.
8. Verify 1 test PASSES, Maven succeeds, and Java stdout is `4`.
9. Save before/after evidence and compare test counts.
10. Write a bug report summarizing root cause and diff.

### Exercise C — Parent POM and profiles

A service fails only when `-Pci` from the parent POM is active. Copying the module into an empty standalone POM makes the build PASS.

**Guiding answer:** that is not an MRE of the bug; retain the parent/profile triggering the error or copy the exact effective configuration into the standalone POM and verify the same failure. Run `help:effective-pom` only after static review in an authorized environment.

### Exercise D — Avoid “false green fixes”

Someone proposes:

- Delete `AdderTest`.
- Pass `-DskipTests`.
- Change the test assertion from expected 4 to 3.
- Run `mvn -fn verify`.
- Fix the implementation with `return left + right;`.

**Answer:** only the last proposal fixes the demo's actual requirement while keeping the test. The earlier proposals hide/destroy evidence or falsify expectations.

### Exercise E — Intermittent CI failure

CI Maven `-T 2` fails 3/20 times; `-T 1` fails 0/20.

Identify the failing test/goal/module, Surefire forks, database/port/shared filesystem contention, log each failure, and report the failure rate. Never claim a Maven scheduler bug before isolating the race source. After fixing, run trials under matching conditions and compare frequencies.

### Exercise F — Reporting an upstream bug

Prepare a safe case: Maven/JDK/OS, plugin GAV, failure signature, small POM/test, reproduction command, XML report, sanitized logs, and steps already attempted. If private repositories cannot be exposed, document the limitation and use an appropriate private channel—**never attach tokens**.

## 22. Checklist Before Concluding an Investigation

**Before fixing:**

- [ ] Recorded source SHA/working tree and toolchain.
- [ ] Preserved verbatim command with profiles/properties.
- [ ] Snapshotted original logs, exit code, and test reports **before clean**.
- [ ] Identified failing phase/goal/module/test.
- [ ] Reviewed for sensitive data before sharing.

**MRE:**

- [ ] Valid POM with explicit plugin/dependency versions.
- [ ] Preserved parent/BOM/profile/fixture if involved in the failure.
- [ ] Source/test names and packages match paths.
- [ ] Others can follow clear reproduction steps.
- [ ] MRE fails with the **same signature**.
- [ ] Avoids requiring secrets/production services unless unavoidable.
- [ ] Did not mistake a “different error” for a reproduction.

**Fix:**

- [ ] Have a testable root-cause hypothesis.
- [ ] Minimal diff; did not alter multiple variables simultaneously.
- [ ] Reran with identical Maven command/toolchain.
- [ ] Test count did not drop or become skipped.
- [ ] Saved post-fix logs/XML/exit code.
- [ ] Added a regression test to prevent recurrence.
- [ ] Full project/CI checks outside MRE also pass, or unchecked scopes are explicitly noted.

**Handover:**

- [ ] README states expected/actual, environment, and reproduction steps.
- [ ] Evidence paths exist with appropriate retention.
- [ ] No public raw settings/debug logs containing secrets.
- [ ] Conclusion separates reproduction, fix, and regression.
- [ ] Uncertainties/flaky conditions remain explicitly documented.

## 23. Conclusion

**A minimal POM is a tool to strip away confounding variables and prove why a build failed, not a trick to turn a build green at any cost.** A good MRE is small enough for others to grasp, complete enough to run, and faithful enough to reproduce **the exact same failure signature**.

~~~text
Original failing build
     │
     ▼
Preserve evidence before editing
     │
     ▼
Reduce POM/code/fixtures incrementally
     │
     ▼
Reproduce the same failure in MRE
     │
     ▼
Fix exactly one root cause
     │
     ▼
Compare XML + exit + stdout before/after
     │
     ▼
Rerun full project and CI
     │
     ▼
Report root cause, fix, and limitations
~~~

Remember: `BUILD FAILURE` is **not** a failure signature; `BUILD SUCCESS` is **not** proof that sufficient tests ran. Save source, command, toolchain, exit status, and reports before rerunning `clean`. Only fix once the bug is reproducible with a control check. For environment/CI/flaky errors, state uncontrolled conditions candidly rather than claiming a complete cure.

## Official Documentation

- Apache Maven — Frequently Asked Technical Questions (`-e`/`-X`): https://maven.apache.org/general
- Apache Maven — Introduction to the Build Lifecycle: https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html
- Apache Maven — POM Reference: https://maven.apache.org/pom.html
- Apache Maven — Build Profiles: https://maven.apache.org/guides/introduction/introduction-to-profiles.html
- Maven Help Plugin — `effective-pom`, `-Dverbose`: https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html
- Maven Help Plugin — active profiles: https://maven.apache.org/plugins/maven-help-plugin/plugin-info.html
- Maven Dependency Plugin — `dependency:tree`: https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html
- Maven Surefire Plugin 3.5.4 — `surefire:test` and `reportsDirectory`: https://maven.apache.org/surefire-archives/surefire-3.5.4/maven-surefire-plugin/test-mojo.html
- Maven Surefire Plugin — overview and reports: https://maven.apache.org/surefire/maven-surefire-plugin/
- Maven — Multiple Modules: https://maven.apache.org/guides/mini/guide-multiple-modules.html
- Maven — Repositories and Offline Mode: https://maven.apache.org/guides/introduction/introduction-to-repositories.html
- Apache Maven Wrapper: https://maven.apache.org/tools/wrapper/
- JUnit — User Guide: https://docs.junit.org/current/user-guide/
