# Testing Hypotheses Before Deleting Caches or Skipping Failing Steps in Maven

## 1. A Red Maven Build Does Not Automatically Prove “Corrupt Cache”

Upon seeing `BUILD FAILURE`, developers commonly reach for three reflexes: run `mvn -U`, delete `~/.m2/repository`, or pass `-DskipTests` to get a JAR. Those actions alter build conditions, yet **do not prove the root cause was identified or fixed**.

Maven has many layers that can fail independently: POM syntax, effective model, parent/BOM, dependency or plugin resolution, credentials/mirrors, JDK/toolchains, resource filtering, code generation, Java compiler, Surefire tests, Failsafe integration tests, JAR packaging, or CI runtime. Only a subset involve caching.

Three examples:
- `Tests run: 3, Failures: 1` with `expected 135 but was 136` reflects incorrect **behavior or assertion**. Deleting cache does not change arithmetic.
- `Could not find artifact x:y:1.0.0 in company-mirror` can stem from an unpublished artifact, wrong GAV/mirror, access permissions, or a cached prior 404.
- `invalid target release: 21` points to **JDK/compiler configuration**, not `target/` or `~/.m2`.

**Goal:** learn to formulate **falsifiable hypotheses**, state predictions, test a single variable in an authorized environment, evaluate outcomes, and only then decide whether cache needs refreshing.

This article belongs to **Troubleshooting** in Build Tool Maven. Rather than encouraging skipping tests or wiping caches, it aims for reproducible conclusions suitable for CI and release reviews.

## 2. Investigative Mindset: Observe → Hypothesize → Predict → Experiment

~~~text
Observe failure and preserve evidence
                 |
                 v
Identify which Maven layer failed
                 |
                 v
State a falsifiable hypothesis H
                 |
                 v
Predict: If H is true, what will test T yield?
                 |
                 v
Run T in a sandbox, changing only one factor
                 |
          +------+------+
          |             |
  Prediction matches   Prediction fails
          |             |
          v             v
  Increases confidence  Refute/refine H
          |             |
          +------+------+
                 |
                 v
Fix root cause, run full required Maven verification
~~~

An overly vague hypothesis: “Maven failed because of cache.” It says nothing about what to measure or compare against.

A **testable hypothesis**: “Artifact `vn.example:lib-api:1.2.0` was published to the right mirror, yet the local Maven repository cached an earlier 404. Keeping Git SHA, POM, JDK, goals, and settings unchanged, a build using a fresh local repository will resolve it, while the old repository continues reporting cached missing artifact.”

If the fresh repository **also** returns 404, the stale-cache hypothesis weakens; inspect GAV, mirror, and remote contents. If the fresh repository PASSES, still check timestamps and artifact versions, since remote might have changed right during the test.

## 3. A Good Bug Report Starts with Data, Not Deletion

Before running extra experiments, capture:

~~~bash
git rev-parse --verify HEAD
git status --porcelain=v1 --untracked-files=all
mvn --version
java -version
javac -version
~~~

Meaning:
- `git rev-parse` gives the HEAD SHA, **excluding** uncommitted changes.
- `git status` shows tracked/untracked edits, though ignored outputs like `target/` may remain.
- `mvn --version` identifies Maven and the Java JVM running Maven.
- `java -version`/`javac -version` on PATH may differ from runtime/compiler due to toolchains or `JAVA_HOME`.

Record next: **exact Maven command**, working directory, module/POM path, `-P`/`-D` flags, `-pl`/`-am`, `-s` settings, repository/mirror, Git commit, local vs. CI, and the first error line with `Caused by`.

Note that some Maven plugin goals have side effects even at `validate`/`verify`: run only on trusted projects in authorized workspaces, and never expose release credentials to untrusted PRs.

### Useful logging

~~~bash
mvn -B -ntp -e verify
~~~

`-B`: batch, `-ntp`: suppress transfer progress, `-e`: show stack traces. `-X` adds debug output yet can expose URLs, paths, settings/credentials, and internal info. **Never post raw `mvn -X` logs publicly**.

The final `BUILD FAILURE` line is insufficient; capture the exact Maven goal, error line, and `Caused by` chain.

## 4. Classify the Failure Before Forming a Hypothesis

| First error/symptom | Likely category | Evidence to read first |
| --- | --- | --- |
| `Non-parseable POM`, XML parser error | XML syntax/model | POM path, line/column, closing tags, `&amp;` |
| `Malformed POM`, `Unrecognised tag` | Maven model | Placement of `<dependency>`, `<plugin>`, `modelVersion` |
| `Non-resolvable parent POM` | Parent/model resolution | Parent GAV/`relativePath`, repository |
| `Could not resolve dependencies` | GAV, repo, mirror, cache | Artifact coordinates, HTTP status/URL/id |
| Plugin prefix/goal resolution failure | Plugin resolution | Fully-qualified plugin goal, `pluginRepositories` |
| `invalid target release` | JDK/Compiler Plugin | `mvn --version`, target `release`, toolchains |
| `cannot find symbol` | Java/compile classpath | Compiler log, dependency tree, generated sources |
| `There are test failures` | Unit test/Surefire | Test report, expected/actual, environment |
| Failsafe `verify` failure | Integration test/runtime | Failsafe reports, services, resources |
| `no main manifest attribute` | JAR packaging | JAR Plugin config, `META-INF/MANIFEST.MF` |
| CI-only failure | Source/environment divergence | SHA, profiles, JDK/OS, settings, cache policy |

An error in `compiler:compile` may be a missing POM dependency **yet not malformed XML**. A test failure may be a real regression or bad fixture. Stop labeling every `[ERROR]` line as “cache”.

## 5. Distinguish Four Different Cache Layers

| Layer | Purpose | Appropriate check |
| --- | --- | --- |
| **Maven local repository** (typically `~/.m2/repository`) | Downloaded artifacts, metadata, `install`ed artifacts | Isolated local repo, resolver logs, GAV |
| **Build outputs** (`target/`) | `.class`, generated sources, resources, JARs, reports | Clean build in safe workspace |
| **IDE incremental cache** | Compiler/project model/indexing/classpath | Reload Maven Project, compare with CLI |
| **CI/repository-manager cache** | Artifacts across jobs or upstream proxy | CI cache key, mirror/backend logs, controlled bypass |

**`mvn clean` does not delete the Maven local repository** by default; it removes build outputs, usually under `target`. Conversely, wiping `~/.m2/repository` does not fix stale `target/classes`.

Importantly, `.m2` is not merely a “re-downloadable” cache folder: the local repository also stores artifacts installed via `mvn install` that may **exist in no remote repository**. `.m2` also commonly holds `settings.xml`/`toolchains.xml`; wiping all of `.m2` destroys configuration as well.

## 6. Why Recklessly Deleting the Local Repository Is Risky

- Destroys internal artifacts installed only locally.
- Triggers massive plugin/dependency downloads, slowing builds and straining the repository manager.
- SNAPSHOTs can pull newer bytes, altering build inputs from the failing run.
- Other Maven processes may be sharing the same cache.
- Destroys evidence needed to compare old/new artifacts, metadata, and prior errors.
- Breaks offline builds if network drops.
- “Rerunning succeeded” becomes a weak conclusion because both inputs and cache changed simultaneously.

Apache Maven Resolver maintains metadata and multi-process locking; the local repository **must not be manipulated directly via file operations as a stable API**. To refresh a dependency, inspect GAVs first and use scoped tooling or an isolated repository.

**Never run `Remove-Item -Recurse`, `rm -rf`, `git clean -fdx`, or `git reset --hard` on a shared workspace** “just to see”. Those commands destroy uncommitted work or artifacts others depend on.

## 7. `.lastUpdated` and Negative Cache: Understand the Mechanics

When Maven Resolver fails to resolve an artifact/metadata, policy can record metadata with suffix **`.lastUpdated`**, especially for **not-found**. Maven Resolver distinguishes:
1. **Not found** — artifact/metadata is absent on the queried repository.
2. **Other resolution errors** — authentication, timeout, transport, TLS, etc.

In Maven 3, not-found is normally cached by default; other error types follow different policies. Maven 4 adds options around negative caching. **Do not assume every `.lastUpdated` file proves corruption**.

Illustrative timeline:

~~~text
09:00 repo returns 404 for x:y:1.0.0
09:02 local repository records cached miss
09:10 publisher uploads x:y:1.0.0 to the right repo
09:12 Maven may still use cached not-found per policy
09:15 test controlled refresh or fresh local repo
~~~

Timestamps are illustrative only. Before touching cache, verify **whether `x:y:1.0.0` actually exists on the mirror Maven queries**, whether read permissions exist, and which remote policy applies.

**Do not mass-delete `*.lastUpdated` files** to “fix every 404”. That neither publishes missing artifacts nor fixes typos in GAVs or HTTP 403.

## 8. `-U` Is Not a “Reset Maven” Button

Maven CLI defines `-U`/`--update-snapshots` as **forcing remote checks for missing releases and updated snapshots**. Additional options vary across Maven/Resolver versions; consult the docs for your running version.

Example:

~~~bash
mvn -B -ntp verify
mvn -B -ntp -U verify
~~~

If the initial failure was a **cached missing artifact** and `-U` resolves it, the update-policy/negative-cache hypothesis is supported. However:
- It does not mean older cached JARs were corrupt.
- It does not fix malformed POM XML.
- It does not fix Java compiler errors or JUnit assertions.
- It does not grant permissions for HTTP 401/403.
- It does not bring an offline repository server online.
- It can pull newer SNAPSHOTs, changing build inputs.

Therefore **capture logs/versions before passing `-U`**, and do not hardcode `-U` onto every build “just for peace of mind”.

## 9. `-o` Means Offline, Not a Test Proving Repository Health

Command:

~~~bash
mvn -B -ntp -o verify
~~~

forces Maven to operate offline. Outcomes:
- **Offline PASS:** required artifacts resolved from local data for that invocation; does not prove the remote repository still exists or hasn't changed.
- **Offline FAIL on missing artifact:** may simply mean the dependency/plugin isn't cached locally, not cache corruption.
- **Offline test FAIL:** still indicates test logic/env as when online; offline does not turn logic errors into resolution errors.

**Do not compare online vs. offline runs while ignoring other changed inputs.** For real investigation, record the exact missing GAV and error category.

## 10. Fresh Local Repo Experiment: Leave the Current Repo Intact

When suspecting data/metadata inside the current local repo, test a **fresh local repository** in an **isolated sandbox**.

Linux/macOS, from the sandbox project folder:

~~~bash
mvn -B -ntp verify
mvn -B -ntp -Dmaven.repo.local=../m2-diagnostic-fresh verify
~~~

Windows PowerShell:

~~~powershell
mvn -B -ntp verify
mvn -B -ntp "-Dmaven.repo.local=..\m2-diagnostic-fresh" verify
~~~

**Preconditions:** `../m2-diagnostic-fresh` is unused by others, sits in authorized test space, and has permitted repo connectivity. A fresh repo will download all needed dependencies/plugins.

**Hold other variables constant**: Git SHA, POM, Maven/JDK, settings, goals, profiles, network/mirror. If the two runs are far apart in time, remote state might have shifted; record timestamps too.

| Old repo | New repo | Inference |
| --- | --- | --- |
| Resolve FAILS with cached 404 | PASSES | Suspect stale negative cache or different local data; compare GAV, remote, timestamps |
| Resolve FAILS | FAILS with same GAV/URL | Suspect unpublished artifact, wrong mirror/auth, not just cache |
| PASSES | FAILS | New repo lacks artifacts, network/proxy, or offline policy |
| JUnit assertion FAILS | Same assertion FAILS | Logic/test env much more likely than dependency cache |
| PASSES | PASSES | Failure did not reproduce currently; reconstruct initial conditions |

**A passing fresh repo does not automatically mean wiping the old repo is right.** Inspect downloaded versions/digests, locally installed artifacts, and repository statuses before concluding.

## 11. `clean` vs. Fresh Repo: Two Tests for Two Different Hypotheses

**Stale build output** hypothesis:
- A class changed yet the IDE or incremental build used an old `.class`.
- Generated sources or filtered resources lingered from a prior run.
- Test in a safe workspace: `mvn clean verify`.
- If `clean` resolves it, investigate incremental codegen/resource logic.

**Wrong dependency cache** hypothesis:
- Maven picked wrong artifact bytes or stale negative-cache metadata.
- Keep goals/source/JDK identical and **change only the local repo path**.
- If the error occurs only on the old repo, compare artifact versions, origins, and logs.

**Failing test logic** hypothesis:
- Expected/actual mismatch on identical code.
- Both `clean` and fresh repo still fail; fix logic or test contract.

**Clean Plugin can be configured with custom filesets**, so `mvn clean` is not automatically harmless on unfamiliar projects. Use an isolated checkout/runner and preserve test evidence before cleaning.

## 12. `-DskipTests` Alters the Verification Gate, Not the Bug

Per Maven Surefire/Failsafe docs:

| Option | Typical effect | Interpretation |
| --- | --- | --- |
| `-DskipTests` | Surefire skips running unit tests; test sources still compile per plugin support | No proof unit tests PASS |
| `-Dmaven.test.skip=true` | Skips **both test compilation and execution** in Compiler/Surefire/Failsafe where supported | Even narrower verification scope |
| `-DskipITs` | Failsafe skips integration tests | Integration contract unverified |
| `-Dtest=MyTest` | Runs selected test class/method via Surefire | Useful for isolation, not full suite |
| `-Dit.test=MyIT` | Filters Failsafe tests | Single diagnostic branch |
| `-Dmaven.test.failure.ignore=true` | Continues build despite test failures | Failures still exist; never report tests PASS |

Example:

~~~bash
mvn -B -ntp clean verify
mvn -B -ntp -DskipTests package
mvn -B -ntp -Dmaven.test.skip=true package
~~~

These three commands **do not enforce the same success criteria**, so the second printing `BUILD SUCCESS` does not refute the test failure in the first.

If you must bypass a check temporarily to investigate compile/packaging, mark status as **`PARTIAL / TESTS SKIPPED`**, record why, and rerun all required goals before merge/release.

## 13. Distinguish Maven Test Failures from Maven Compilation Failures

A failure in `maven-compiler-plugin:compile` means tests **have not run yet**. Causes include:
- Java syntax/type errors.
- Wrong JDK `release`/toolchain.
- Missing compile dependency in POM.
- Un-generated sources.
- Broken annotation processor.

A failure in `maven-surefire-plugin:test` means execution reached the test phase; inspect:
- Which test method failed?
- What are expected/actual and the stack trace?
- Is the exception an assertion, timeout, missing resource, database error, or test discovery?
- Do `target/surefire-reports/*.xml`/`.txt` exist from the **current run**?

A failure in Failsafe `integration-test`/`verify` involves integration tests and its own reports.

**Never treat a compiler error by adding skip flags, and never wipe cache when a test assertion is deterministic.**

## 14. Test Fails First Time Then Passes on Rerun: Flaky Hypothesis

Flaky tests often depend on:
- Wall clock, time zone, or locale.
- Unfixed random seeds.
- Parallelism/thread scheduling.
- Uncleaned shared static state or DB fixtures.
- Test execution order.
- External service/network latency.
- CI CPU/memory pressure.

Investigation steps:
1. Record test name, exception, input seed, JDK, and environment.
2. Rerun the **exact class** with identical flags without wiping cache in between.
3. Compare serial vs. parallel if the POM enables parallel tests.
4. Check fixture isolation, clock injection, and cleanup.
5. Read Surefire reports to distinguish first-run FAIL vs. rerun PASS.
6. Fix the root cause and run full suite/CI.

Maven Surefire supports `rerunFailingTestsCount` and reports flakiness. **Do not raise retry counts just to hide failures**; passing on attempt three proves neither environment stability nor bug removal.

## 15. What to Check Before Modifying Mirrors/Repositories

When Maven reports HTTP 401/403, SSL/TLS, timeout, or `Could not transfer artifact`:

- Is the artifact GAV exact?
- Which repository `id` and URL does Maven use?
- Does `settings.xml` define a mirror with `<mirrorOf>*</mirrorOf>`?
- Are credentials/token scopes granted for that repository?
- Do proxy/VPN/DNS/certificates match the environment?
- Does `pluginRepositories` differ from dependency repositories?
- Has the newly published artifact been proxied/synced by the internal repository manager yet?
- Are `-o`, `updatePolicy`, or SNAPSHOT metadata involved?

A **hypothetical fragment**:

~~~xml
<mirrors>
    <mirror>
        <id>internal-mirror</id>
        <url>https://repository.example.invalid/maven/</url>
        <mirrorOf>*</mirrorOf>
    </mirror>
</mirrors>
~~~

The `.invalid` domain **is not a real live address**. If your organization mandates a mirror, never bypass it by editing the POM to hit public Maven Central directly against policy. Contact repository admins with redacted logs and actual server responses.

`-U` neither supplies tokens, fixes URLs, nor resolves server outages. Never put tokens into POMs or share full `settings.xml`.

## 16. Effective POM and Dependency Graph Refute Guesswork

Once Maven resolves parent/model:

~~~bash
mvn -B -ntp help:effective-pom -Doutput=target/effective-pom.xml
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

The second command invokes **`dependency:tree`** via its fully-qualified plugin/goal name. It displays actually resolved dependencies; `dependencyManagement` manages metadata/versions only and **does not add dependencies by itself**.

Effective POM reveals how parent inheritance, imported BOMs, profile activations, `pluginManagement`, and defaults combine. Never `grep` a `<version>` in a source POM and assume Maven used that exact version.

**If the parent POM fails to resolve**, `help:effective-pom` also fails: inspect `<parent>` GAV, `relativePath`, and repositories first. If compilation fails due to missing APIs, inspect the resolved dependency tree and `maven.compiler.release` rather than blindly bumping plugin versions.

## 17. Maven Wrapper/JDK/Profiles Are Non-Negotiable Variables

A local PASS – CI FAIL report must compare:
1. Git commit SHA and dirty/untracked state.
2. Maven version or Maven Wrapper distribution.
3. JDK version/vendor running the **Maven process**.
4. `maven.compiler.release` and Maven Toolchains.
5. Active profiles, `-D` flags, settings/mirrors.
6. OS/timezone/locale if tests depend on them.
7. Reactor module selection, `-pl/-am/-rf`.
8. Local cache origin, CI cache key, network policy.

For example, IDE Project SDK is JDK 21 while Maven Runner uses JDK 17. A project requiring `release=21` compiles inside the IDE, yet Maven Compiler Plugin on JDK 17 fails. **Swapping cache cannot add Java 21 APIs to `javac` 17**.

Maven Wrapper selects the Maven distribution; it **does not install a JDK or lock transitive dependencies**. Only after comparing JDK and POM should you decide whether to fix the runner/toolchain or source.

## 18. `target/` and IDE Caches Can Mask Source Generation Failures

An IDE can retain:
- Generated Java sources from an earlier build.
- Stale compiled `.class` files.
- Resources filtered during a prior Maven run.
- IDE-only library classpaths.
- Annotation processing outputs from a different IDE plugin version.

When `mvn clean verify` fails on a clean checkout yet the IDE build PASSES, check:
- `generate-sources` plugin executions/inputs.
- `process-resources` and filtered output in `target/classes`.
- Compiler Plugin/source root config.
- IDE import / Sync Maven Project.
- Local repo artifact versions if resolution differences are evidenced.

If source has `app.version=@project.version@` yet runtime reads literal `@project.version@`, resource filtering **probably never ran**, rather than Maven local repository corruption.

**Never hand-copy generated files into `src/main/java` to mask a broken Maven build**. Fix codegen goals, schema inputs, plugin versions, or IDE source roots deliberately.

## 19. Multi-module Reactor: A `SKIPPED` Module Is Not Necessarily Broken

Example:

~~~text
platform/
├── pom.xml           aggregator
├── core/pom.xml      library
├── api/pom.xml       depends on core
└── service/pom.xml   depends on api
~~~

When `core` fails, the Maven reactor marks subsequent modules `SKIPPED`. They are **unverified**, not proven to have their own failures.

Narrow-scope check:

~~~bash
mvn -B -ntp -pl :api -am verify
mvn -B -ntp -pl :service -am verify
~~~

`-pl` selects the module, `-am` builds required reactor dependencies; they do not replace full root verification after fixing.

`-rf` resumes the reactor from a selected module, yet **can rely on stale artifacts from preceding modules**. A passing `-rf` does not prove the whole reactor built cleanly; run root `clean verify` when that is the required gate.

## 20. Artifact Quality: Having a JAR Does Not Mean Tests Passed

Abbreviated Maven lifecycle:

~~~text
validate -> compile -> test -> package
                            |
                            v
                  integration-test -> verify
                                      |
                                      v
                              install -> deploy
~~~

`mvn package` can create a JAR while later gates run after `package`; `verify` runs Failsafe/quality plugins **if properly bound**. `install` writes to the local repository; `deploy` writes to a remote repository and is not a safe cache test.

To inspect packaging:

~~~bash
jar tf target/your-app.jar
~~~

This command is **illustrative**; substitute the actual artifact path. Verify manifest, resources, and runtime deps match the JAR contract. For executable JARs, smoke-test `java -jar`; for libraries, run consumer/API tests.

Before releasing, compute checksums of the **final artifact** after all plugins have finished modifying bytes. On Linux CI:

~~~bash
sha256sum target/shipping-quote-lab-1.0.0.jar
~~~

The digest comes from the actual file; there is no fixed SHA-256 to copy from docs. **Checksums verify byte equality against a reference**, yet do not prove source commit/provenance without trusted build records.

## 21. Java 17 Demo: Introducing a Predictable Failure

Project `vn.example.diagnosis:shipping-quote-lab:1.0.0` contains a simple summation program, three JUnit Jupiter tests, Maven Compiler/Surefire/JAR plugins, and Enforcer at `validate`.

Layout:

~~~text
shipping-quote-lab/
├── pom.xml
└── src/
    ├── main/java/vn/example/diagnosis/ShippingQuote.java
    └── test/java/vn/example/diagnosis/ShippingQuoteTest.java
~~~

Requirements: **Maven 3.9+**, **JDK 17+**, an authorized Maven repository serving the specified dependency/plugin versions. No Docker, database, or remote deploy needed. Only break POM/source inside an **isolated sandbox copy**.

### 21.1. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.diagnosis</groupId>
    <artifactId>shipping-quote-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.5.0</version>
                <executions>
                    <execution>
                        <id>require-tools</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.9,)</version>
                                </requireMavenVersion>
                                <requireJavaVersion>
                                    <version>[17,)</version>
                                </requireJavaVersion>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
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
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.diagnosis.ShippingQuote</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The POM uses `modelVersion=4.0.0` compatible with Maven 3. Enforcer verifies baseline Maven/JDK; Compiler Plugin targets Java 17; Surefire runs test-scope JUnit 5; JAR Plugin builds an executable JAR. **No `<distributionManagement>`** is included since no deploy is performed.

Pinned version numbers are an experimental baseline, not a claim those plugins are the latest. In real projects, check plugin/JDK requirements and policies before upgrading.

### 21.2. `src/main/java/vn/example/diagnosis/ShippingQuote.java`

~~~java
package vn.example.diagnosis;

public final class ShippingQuote {
    private ShippingQuote() {
    }

    public static int total(int subtotal, int shipping) {
        if (subtotal < 0 || shipping < 0) {
            throw new IllegalArgumentException(
                    "Amounts must be non-negative");
        }
        return Math.addExact(subtotal, shipping);
    }

    public static void main(String[] args) {
        System.out.println("TOTAL: " + total(120, 15) + " VND");
    }
}
~~~

`Math.addExact` throws `ArithmeticException` on int addition overflow rather than silently wrapping. Negative arguments are rejected upfront, keeping unit tests clear.

### 21.3. `src/test/java/vn/example/diagnosis/ShippingQuoteTest.java`

~~~java
package vn.example.diagnosis;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ShippingQuoteTest {
    @Test
    void totalIncludesShipping() {
        assertEquals(135, ShippingQuote.total(120, 15));
    }

    @Test
    void rejectsNegativeAmount() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingQuote.total(-1, 15));
    }

    @Test
    void rejectsOverflow() {
        assertThrows(ArithmeticException.class,
                () -> ShippingQuote.total(Integer.MAX_VALUE, 1));
    }
}
~~~

These are **3 deterministic unit tests**, independent of network, clock, randomness, or database. Ideal for separating logic bugs from artifact caches.

## 22. Complete Baseline and Exact Stdout

From the demo directory:

~~~bash
mvn --version
mvn -B -ntp clean verify
java -jar target/shipping-quote-lab-1.0.0.jar
~~~

When files and dependencies are right:
- Enforcer PASSES in `validate`.
- Compiler Plugin compiles Java 17.
- Surefire executes **3 unit test methods**.
- JAR Plugin packages `shipping-quote-lab-1.0.0.jar`.
- Maven stops at `verify`, **no `install`/`deploy`**.

**Exact stdout of the final `java -jar` alone**:

~~~text
TOTAL: 135 VND
~~~

Maven console output varies by environment/version. When diagnosing, read actual reports in `target/surefire-reports/` instead of fabricated log transcripts.

## 23. Experiment 1 — Break Behavior Without Breaking Compilation

In a **copy** of the demo, change one single line:

~~~java
return Math.addExact(subtotal, shipping + 1);
~~~

This is **intentionally broken** code.

Predictions:
1. Java code remains valid, so compilation still PASSES.
2. `total(120,15)` now returns **136**, not 135.
3. Surefire test `totalIncludesShipping` FAILS.
4. Tests for negative amounts and overflow still PASS; this shows why you must read **test counts/expected/actual**, not just `BUILD FAILURE`.
5. `-U`, `clean`, or a fresh repository **will not fix** the wrong addition formula.

Run:

~~~bash
mvn -B -ntp clean verify
~~~

Maven reports a test failure. The assertion message looks like:

~~~text
expected: <135> but was: <136>
~~~

This illustrates JUnit's assertion message, not a guaranteed verbatim format across all Maven/Surefire versions. What matters is **expected/actual assertion data**.

To isolate the test without skipping it:

~~~bash
mvn -B -ntp -Dtest=ShippingQuoteTest test
~~~

This tests only one test class; after fixing, always run the full required `clean verify`.

## 24. Experiment 2 — Skipping Tests Lets `package` PASS While Leaving the Bug Intact

Keeping a **broken copy** from section 23, run:

~~~bash
mvn -B -ntp -DskipTests package
java -jar target/shipping-quote-lab-1.0.0.jar
~~~

Provided dependencies/plugins resolve normally, `package` succeeds because assertions never ran. **Exact stdout of the buggy JAR**:

~~~text
TOTAL: 136 VND
~~~

Compared to baseline `TOTAL: 135 VND`, you now have proof that **`-DskipTests` disabled the error check without fixing the calculation**. Your report must state `TESTS SKIPPED`, never “3/3 tests PASS”.

In the sandbox, you can compare:

~~~bash
mvn -B -ntp -Dmaven.test.skip=true package
~~~

This option also skips test compilation per Maven Compiler/Surefire behavior, making it even worse as a release gate.

After the lab, **restore** `return Math.addExact(subtotal, shipping);` and run `mvn clean verify`. Never use `git reset --hard` to restore in a shared workspace.

## 25. Experiment 3 — Non-Existent Artifact: Do Not Wipe the Local Repository

In a **sandbox POM copy**, add a synthetic dependency under `<dependencies>`:

~~~xml
<dependency>
    <groupId>vn.invalid.example</groupId>
    <artifactId>artifact-never-published</artifactId>
    <version>99.0.0</version>
</dependency>
~~~

This is **fault injection**, not a dependency to keep. Against ordinary repositories, this artifact will not exist. Verify actual URLs/servers instead of assuming no private repo could ever contain a given GAV.

Predictions:
- Maven parses the POM cleanly yet fails during dependency resolution.
- `-DskipTests` cannot conjure up a missing artifact.
- `-U` cannot download something never published.
- A fresh local repo still fails if remote genuinely returns 404.
- Only fixing the GAV or properly publishing the artifact removes the error.

After the experiment, delete **only the synthetic fragment just added**, rather than wiping all of `.m2` and claiming it fixed.

## 26. Experiment 4 — Cached Miss Must Have Evidence That Remote Exists

Suppose an artifact was published yet Maven keeps reporting missing due to update policy/negative cache. Before testing, confirm:
- Exact artifact GAV/type/classifier.
- Right remote repository/mirror per settings.
- Read permissions; server serves the artifact rather than 401/403.
- Same POM, Maven/JDK, Git SHA, and profiles.
- No SNAPSHOT bytes changed between runs.

Test `-U` or a fresh local repo in a sandbox. If the exact same remote still returns 404, check with the publisher/repository manager instead of endlessly deleting cache files.

**If two runs happen far apart in time**, remote state may have been published meanwhile; record timestamps and resolved versions to avoid overconfident conclusions.

## 27. `dependency:purge-local-repository` Is a Bounded Deletion Tool, Not a Default Diagnostic

Maven Dependency Plugin includes **`dependency:purge-local-repository`**. Official docs note it deletes dependencies from the local repository and optionally re-resolves them; by default it can touch transitive dependencies.

**Never run this goal unconditionally on a shared `.m2`.** When evidence shows a specific artifact needs refreshing:
1. Test a fresh local repo in a sandbox first.
2. Identify the exact GAV to refresh and its publish source.
3. Read parameters carefully: `manualInclude`, `includes`, `resolutionFuzziness`, `reResolve`.
4. Touch only artifacts within authorized scope.
5. Record resolved artifact versions/digests before and after.

Example parameter names to read in the docs:

~~~text
-DmanualInclude=vn.example.library:pricing-api
-DreResolve=false
~~~

These are **illustrative parameters**, not a command you must execute. When the local repository holds locally installed unpublished artifacts or serves shared Maven jobs, data-loss risks are real.

## 28. Experiment Matrix to Avoid Changing Too Many Variables at Once

| Variable | Baseline | Testing `-U` | Testing fresh repo |
| --- | --- | --- | --- |
| Git source SHA | Keep | Keep | Keep |
| Maven/JDK | Keep | Keep | Keep |
| POM/settings/profiles | Keep | Keep | Keep |
| Maven goals | `verify` | `verify` | `verify` |
| Update policy flag | None | **With `-U`** | None |
| Local repo path | Current | Current | **Fresh, sandbox** |
| Remote mirror | Keep | Keep | Keep |
| Outcome | Record error | Record error | Record error |

Changing one factor per test lets you test predictions cleanly. Changing Maven version, JDK, POM, mirror, code, local repo, and test flags all at once makes attribution impossible.

**An “inconclusive” result is also valid** if logs are incomplete or servers changed mid-test. Never force a neat conclusion when data does not support one.

## 29. Interpreting CI Caches vs. Maven Local Caches

In CI, builds typically start from a clean checkout yet restore a **dependency cache**. If the cache key depends only on branch and omits toolchain/settings, the restored cache can contain artifacts from mismatched environments.

When suspecting CI cache corruption:
- Lock down Git SHA and Maven/JDK/env first.
- Compare builds with and without cache restore **on an authorized sandbox job**.
- Do not edit POMs or skip checks during the comparison.
- Inspect dependency resolution logs and resolved artifact versions.
- If only the cache-backed run fails, investigate cache keys, corruption, concurrency, and repository managers.
- Fix cache policy, then run the full gate.

**Never flush a shared repository manager cache** without authorization and evidence of upstream issues; that impacts many projects, unlike testing an isolated local repo.

## 30. A More Realistic Case: Flaky Test Unrelated to Cache

Suppose a test computes a deadline using `LocalDateTime.now()`, while CI runs in a different timezone. The test FAILS depending on time/region, then PASSES on rerun. If you wipe cache between those runs, you may **falsely credit cache** when only time changed.

A proper hypothesis predicts:
- With a fixed clock/timezone, the test is deterministic.
- Across differing timezones, a specific assertion flips.
- With identical JDK/deps/cache across time retries, failure rate fluctuates.

Fix by **injecting `Clock`**, pinning timezone, or fixing the test contract—not deleting `.m2`. For parallel tests, check shared state, ordering, and resource contention. If Surefire logs Flakes, treat them as debt to resolve.

## 31. When Is “BUILD SUCCESS” Sufficient Evidence?

Only when you know **exactly which goals, profiles, and test gates ran**.

A solid summary:

~~~text
Git SHA: [actual SHA]
Maven/JDK: [actual mvn --version]
Command: mvn -B -ntp clean verify
Test suites: [names + executed test counts]
Skipped tests: 0 (if confirmed by reports)
Artifacts: [actual GAV and paths]
Checksum: [SHA-256 digest computed from file]
Result: PASS (after actual run)
~~~

Bracketed items are **evidence placeholders**, not results executed inside this guide. Never fabricate versions, Git SHAs, artifact hashes, or test counts for an unexecuted repository.

Conversely, when using:
- `mvn -DskipTests package`: report **`PACKAGE/COMPILE DIAGNOSTIC PASS; TESTS NOT RUN`**.
- `mvn -o verify`: report offline scope and local artifacts only.
- `mvn -pl :service verify`: report selected reactor scope only.
- Surefire rerun PASS after failure: report flaky/retries, never deterministic clean pass.

## 32. Decision Flow When a Failure Cannot Be Solved Immediately

~~~text
1. XML/POM model error?
   -> Read line/column and fix structure first.
2. Parent/BOM/dependency/plugin resolution failure?
   -> GAV + mirror/credentials/HTTP status.
   -> Only if remote exists and negative cache suspected: try -U/fresh repo.
3. Enforcer/Compiler failure?
   -> JDK/toolchains/source/classpath; do not skip tests.
4. Surefire/Failsafe failure?
   -> Reports, expected/actual, fixtures, flaky/env.
   -> Rerun selective test to isolate, then full suite.
5. Packaging/runtime failure?
   -> Manifest, JAR/Assembly/Shade, and actual artifact.
6. CI-only failure?
   -> Compare SHA/JDK/settings/profile/OS/cache key.
7. Root cause fixed?
   -> Run full clean verify on an authorized runner.
   -> Record logs, test counts, artifact checksum, and decision.
~~~

This diagram shows **priority order**, not an automated script running `clean`/`deploy`. Apply per actual failure type. There is no reliable “one command fixes everything”.

## 33. Hypothesis-Driven Bug Report Template

~~~text
Incident: ShippingQuote unit test fails after one-line change
Repository / Git SHA: [fill actual]
Working tree: [describe actual]
Command: mvn -B -ntp clean verify
Maven/JDK: [actual mvn --version]
First failed goal: maven-surefire-plugin:test
Test: ShippingQuoteTest.totalIncludesShipping
Expected/actual: 135 / 136
Hypothesis: source adds 1 to shipping
Prediction: restore Math.addExact(subtotal,shipping) -> PASS
Test plan: fix one line in sandbox, rerun verify
Observed result: [record after running]
Verification: [full suite/test counts/artifact digest]
Status: [FIXED / NOT FIXED / INCONCLUSIVE]
~~~

This is a **data-entry template**, not a claim of running Maven against a real repository. Never paste secrets, full settings files, or credential-bearing raw debug logs into public issues.

Even a “hypothesis refuted” report is valuable: “fresh repo also received 403 from corporate mirror; cached-miss hypothesis does not explain the error, need to inspect token scope.” Separate **observed facts** from **interpretation**.

## 34. Anti-Patterns to Eliminate from Your Workflow

1. **Wiping all of `~/.m2` over a test failure.** Test assertions rarely stem from dependency cache.
2. **Adding `-U` to every command.** Pulls newer SNAPSHOTs and alters build inputs.
3. **Changing Maven, JDK, POM, mirror, and test flags at once.** Destroys controlled experimentation.
4. **Running `-DskipTests` and claiming tests passed.** Only skips checks.
5. **Using `-Dmaven.test.skip=true` as a “fast test”.** Can skip test compilation too.
6. **Calling `-o` failure cache corruption.** Often simply missing local dependencies.
7. **Bulk-deleting `.lastUpdated` files.** Fixes neither GAVs, remote 404s, nor auth.
8. **Bypassing corporate mirrors to avoid 403.** May violate security policy.
9. **Running `mvn deploy` as a test.** Deploy mutates remote repositories.
10. **Deleting `target/`/shared workspaces without checking Clean Plugin.** Risks data/artifact loss.
11. **Raising `rerunFailingTestsCount` to mask flaky bugs.** Flakes remain.
12. **Running one isolated test and claiming full reactor PASS.** Must run required official gates.
13. **Judging solely from the console tail.** Inspect goal, error, and root-cause trace.
14. **Inventing a hypothesis after seeing results** without stating predictions first. Prone to confirmation bias.

## 35. Self-Check Exercises

**Exercise 1:** A test returns 136 instead of 135. Write two hypotheses and one test refuting the corrupt-cache hypothesis.

**Exercise 2:** Create the Java/JUnit project from section 21, run `mvn clean verify`, verify 3 unit tests, and confirm the JAR prints `TOTAL: 135 VND`.

**Exercise 3:** Introduce the intentional bug from section 23 and run tests; compare `mvn verify` with `mvn -DskipTests package`. When is “full verification PASS” valid?

**Exercise 4:** Distinguish local `.m2/repository`, `target/`, IDE cache, and CI cache. Give one failure signal and one appropriate test for each.

**Exercise 5:** An artifact was just published yet Maven reports cached 404. Write H0/H1 and predict what `-U` and a fresh repo will yield.

**Exercise 6:** CI gets 403 from the company mirror. Why won't `-U`/fresh `.m2` grant permissions? Which fields should you send to the repository admin?

**Exercise 7:** A project uses Java 21 APIs while Maven runs on JDK 17. Which command provides evidence? Should you fix JDK/toolchain or delete dependencies?

**Exercise 8:** A test flakes 1/10 runs. Design controlled experiments varying clock, seed, execution order, and parallelism.

**Exercise 9:** Reactor `api` fails, leaving `service` `SKIPPED`. When is `-pl :api -am verify` appropriate, and when is root `clean verify` still required?

**Exercise 10:** Write a bug report covering environment, evidence, hypothesis, prediction, experiment, result, limitations, and full verification status.

## 36. Checklist for Closing a Maven Troubleshooting Session

1. Recorded exact source SHA and working tree state.
2. Recorded exact Maven goals, JDK/Maven versions, and module.
3. Identified the first failing phase/goal.
4. Read actual exception/HTTP status/expected-actual values.
5. Classified model, resolution, compile, test, or packaging.
6. Formulated at least one falsifiable hypothesis.
7. Predicted the outcome before testing.
8. Changed a single variable inside a sandbox.
9. Did not wipe caches or data you do not own.
10. If suspecting cached 404, checked remote GAV/repository first.
11. If using `-U`, recorded resolution/snapshot differences.
12. If testing a fresh repo, held JDK/POM/profiles constant.
13. If using a skip flag, marked **partial diagnostic**, never “tests PASS”.
14. For flaky tests, recorded rerun counts and conditions.
15. For CI-only failures, compared source/JDK/settings/cache policies.
16. After fixing, ran required `mvn clean verify` with approved flags.
17. Verified executed and skipped test counts.
18. Verified final artifact when required by the project.
19. Archived checksums/evidence if part of a release workflow.
20. Explained root cause, verification method, and conclusion limits.

### Summary

**Never assume cache is the default culprit just because Maven turned red.** Maven local repository, `target`, IDE caches, and CI repository-manager caches are distinct layers. `-U` has a specific refresh scope; `-o` only runs offline; `-DskipTests` and `-Dmaven.test.skip=true` omit checks without fixing code.

Sound troubleshooting follows **preserve evidence → hypothesize → predict → test one variable → fix root cause → run full verification**. When cache is genuinely suspect, test a fresh local repo in a sandbox or perform a controlled refresh after verifying remote artifacts—never wipe shared data en masse. When tests fail, read Surefire/Failsafe reports and fix behavior/fixtures/environment instead of disguising failures behind skipped-test builds.

**The valuable end result is an evidence-backed root cause and passing re-runs of required CI/Maven gates**, not merely seeing `BUILD SUCCESS` after changing too many things at once.

### Official Documentation

- [Apache Maven — CLI Options Reference](https://maven.apache.org/ref/3-LATEST/maven-embedder/cli.html)
- [Apache Maven — Local Repositories](https://maven.apache.org/repositories/local.html)
- [Apache Maven Resolver — Error Handling and Caching](https://maven.apache.org/resolver/local-repository.html)
- [Apache Maven — Mirrors](https://maven.apache.org/guides/mini/guide-mirror-settings.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven Surefire Plugin — Skipping Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/skipping-tests.html)
- [Maven Surefire Plugin — Rerun Failing Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/rerun-failing-tests.html)
- [Maven Failsafe Plugin — Skipping Tests](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/skipping-tests.html)
- [Maven Dependency Plugin — Dependency Tree](https://maven.apache.org/plugins/maven-dependency-plugin/examples/tree-mojo.html)
- [Maven Dependency Plugin — Purging Local Repository](https://maven.apache.org/plugins/maven-dependency-plugin/examples/purging-local-repository.html)
- [Maven Enforcer Plugin — Introduction](https://maven.apache.org/enforcer/maven-enforcer-plugin/)
