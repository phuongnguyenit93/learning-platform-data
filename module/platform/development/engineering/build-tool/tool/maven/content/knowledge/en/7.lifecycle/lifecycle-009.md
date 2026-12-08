# Maven `verify` and Verification Steps Before Publishing

## 1. Role of `verify` in Maven

Maven has three default lifecycles: `clean`, `default`, and `site`. In the **default lifecycle**, the main phases follow this order:

~~~text
validate → compile → test → package
                            ↓
                    pre-integration-test
                            ↓
                     integration-test
                            ↓
                    post-integration-test
                            ↓
                          verify
                            ↓
                          install
                            ↓
                          deploy
~~~

The diagram omits some intermediate phases such as `process-resources`, `test-compile`, and `prepare-package`. Key meanings:

- **`package`** packages the artifact (typically JAR/WAR) after the compilation and testing steps bound beforehand.
- **`verify`** is the phase for checking the artifact and quality criteria, capable of evaluating integration test results and configured rules.
- **`install`** installs the artifact and POM into the Maven local repository, usually `~/.m2/repository`.
- **`deploy`** transfers the artifact/POM to a configured remote **artifact repository**; that is not starting the application on a production server.

When running `mvn verify`, Maven automatically runs the phases of the default lifecycle sequentially **from the beginning through `verify`**, including `package`, if required by the corresponding config and plugins. There is no need to type `mvn compile test package verify`. When running `mvn clean verify`, Maven runs the `clean` phase of its separate lifecycle first and then runs the default lifecycle up to `verify`; this reduces the risk of mistakenly using stale build outputs in `target/`.

**Important:** the `verify` phase does not automatically generate integration tests, code coverage gates, or vulnerability scanners. Maven only executes goals actually bound to phases. `BUILD SUCCESS` indicates that tasks **configured and executed** finished, not that every quality criterion on earth was checked.

## 2. Comparing `test`, `package`, `verify`, `install`, `deploy`

| Command | Stopping Point | Main Result | Cannot Yet Conclude |
| --- | --- | --- | --- |
| `mvn test` | `test` | Executes goals up to test phase, usually including Surefire unit tests | Does not guarantee a fresh JAR was packaged |
| `mvn package` | `package` | Creates artifact if packaging goal succeeds | Has not run goals bound only at integration-test/verify |
| `mvn verify` | `verify` | Verifies per configured goals, after package and integration-test | Does not guarantee tests/integration/scans exist if unconfigured |
| `mvn install` | `install` | Passes prior steps then installs artifact into local repository | Not yet shared to a remote repository |
| `mvn deploy` | `deploy` | Passes prior phases then pushes artifact to remote repository | Does not mean the application was deployed or started |

In a default JAR project, `surefire:test` is usually bound to the `test` phase and `jar:jar` to `package`, while `verify` **does not inherently carry a generic packaging/testing goal**. Consequently, without extra verification plugins, `mvn package` and `mvn verify` sometimes yield nearly identical outputs. The difference becomes clear when binding integration tests, code-quality checks, or custom goals to phases after `package`.

An artifact can already appear in `target/` before `verify` fails. **The existence of a file is not sufficient proof to publish**. Release conditions must rest on gate status and the exact artifact from an accepted build.

## 3. Why Not Just Invoke `integration-test`?

Maven supports the sequence:

~~~text
pre-integration-test  →  integration-test  →  post-integration-test  →  verify
prepare environment      run tests             clean up environment     evaluate results
~~~

Example of a service with database integration tests:

1. Project tooling starts a database/container at `pre-integration-test`.
2. Tests interact with the database at `integration-test`.
3. Tooling cleans up data/container at `post-integration-test`.
4. Plugin checks test results at `verify`.

**Maven does not start or stop databases by itself**: each step needs configured plugins/scripts/executions. The significance of the phase order is providing slots for that workflow.

Two common plugins:

- **Maven Surefire Plugin**: normally runs unit tests at `test`.
- **Maven Failsafe Plugin**: dedicated to integration tests, with goals `failsafe:integration-test` and `failsafe:verify`.

Failsafe records integration test failures during `integration-test` and evaluates build failure at `verify`, allowing `post-integration-test` to run before Maven grades the final result. Hence Maven documentation recommends invoking **`mvn verify`** rather than stopping directly at **`mvn integration-test`**, especially when test resources need cleanup.

`mvn verify` cannot guarantee all cleanup runs if a CI machine dies, the process is killed, or a hard timeout hits. For real infrastructure, pipeline-level resource release mechanisms outside Maven phases are needed.

## 4. A Java 17 Project to Compare `package` and `verify`

Let's create a Maven project named `verify-lab` with unit tests and a post-packaging JAR check. This check is an **artifact smoke test** run via Failsafe to clarify the lifecycle. It is not an example of integration testing against an external database/API; in real systems, integration tests should cover real interactions.

Structure:

~~~text
verify-lab/
├── pom.xml
└── src/
    ├── main/java/example/Calculator.java
    └── test/java/example/
        ├── CalculatorTest.java
        └── ArtifactIT.java
~~~

Complete `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>example</groupId>
    <artifactId>verify-lab</artifactId>
    <version>1.0-SNAPSHOT</version>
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
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.2.5</version>
                <executions>
                    <execution>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The versions above are **explicitly chosen example versions**, not claiming to be the latest. `maven.compiler.release=17` tells the compiler to emit code for Java 17; a suitable JDK must be installed. Failsafe's two goals have default phases `integration-test` and `verify` respectively; declaring an execution as above binds them to the lifecycle.

`src/main/java/example/Calculator.java`:

~~~java
package example;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int left, int right) {
        return left + right;
    }

    public static void main(String[] args) {
        System.out.println(add(2, 3));
    }
}
~~~

`src/test/java/example/CalculatorTest.java`:

~~~java
package example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(5, Calculator.add(2, 3));
    }
}
~~~

`src/test/java/example/ArtifactIT.java`:

~~~java
package example;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.jar.JarFile;

import org.junit.jupiter.api.Test;

class ArtifactIT {
    @Test
    void packagedJarContainsCalculatorClass() throws Exception {
        Path artifact = Path.of("target", "verify-lab-1.0-SNAPSHOT.jar");
        assertTrue(Files.isRegularFile(artifact), "Missing packaged JAR");

        try (JarFile jar = new JarFile(artifact.toFile())) {
            assertNotNull(jar.getJarEntry("example/Calculator.class"));
        }
    }
}
~~~

`CalculatorTest` matches Surefire's unit test pattern (name ending with `Test`). `ArtifactIT` matches Failsafe's integration test pattern (name ending with `IT`). The JAR path in the example matches `artifactId`, `version`, and default packaging config; if changing `finalName` or project name, update the path in the smoke test accordingly.

## 5. Run `package`, Then `verify`

From the `verify-lab` root directory, run:

~~~bash
mvn -B -ntp clean package
~~~

With the project above:

1. Maven compiles `Calculator.java` and test code.
2. Surefire runs `CalculatorTest` at the `test` phase.
3. Maven packages the JAR at `target/verify-lab-1.0-SNAPSHOT.jar`.
4. The command **stops after `package`**, so Failsafe has not run `ArtifactIT`.

Continue:

~~~bash
mvn -B -ntp clean verify
~~~

This time Maven passes through `package` to `integration-test` and `verify`. Typical log milestones (illustrative excerpts, may vary across environments):

~~~text
[INFO] --- surefire:3.2.5:test (default-test) @ verify-lab ---
[INFO] Running example.CalculatorTest
[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
[INFO] --- jar:...:jar (default-jar) @ verify-lab ---
[INFO] --- failsafe:3.2.5:integration-test (default) @ verify-lab ---
[INFO] Running example.ArtifactIT
[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
[INFO] --- failsafe:3.2.5:verify (default) @ verify-lab ---
[INFO] BUILD SUCCESS
~~~

Maven JAR Plugin's version is not locked in the POM, so the `jar:...:jar` line intentionally omits the version. This is not verbatim full stdout.

To run the sample application standalone after building:

~~~bash
java -cp target/classes example.Calculator
~~~

**Exact stdout from Java:**

~~~text
5
~~~

Maven `verify` **does not automatically run `main`** of `Calculator`. To see whether the JAR contains the class, use the JDK's `jar tf target/verify-lab-1.0-SNAPSHOT.jar`; the list includes the `example/Calculator.class` entry.

## 6. When `package` SUCCEEDS Yet `verify` FAILS

Keeping source code and POM unchanged, replace exactly **one line in `ArtifactIT.java`**:

~~~java
assertNotNull(jar.getJarEntry("example/Calculator.class"));
~~~

with:

~~~java
assertNotNull(jar.getJarEntry("example/Missing.class"));
~~~

This is a replacement line **inside the test method**, not a standalone Java file. The example JAR does not contain `example/Missing.class`, so the assertion fails.

Re-run sequentially:

~~~bash
mvn -B -ntp clean package
mvn -B -ntp clean verify
~~~

Expectedly, `package` still succeeds: unit tests and JAR creation are fine. However, `verify` runs `ArtifactIT` via Failsafe, detects the failing test, and returns `BUILD FAILURE` at the `failsafe:verify` step. A typical log excerpt looks like:

~~~text
[INFO] --- failsafe:3.2.5:integration-test (...) @ verify-lab ---
[ERROR] Tests run: 1, Failures: 1, Errors: 0, Skipped: 0
[INFO] --- failsafe:3.2.5:verify (...) @ verify-lab ---
[INFO] BUILD FAILURE
[ERROR] There are test failures.
~~~

Do not treat the `[ERROR]` markers or summary text above as fixed stdout across all versions. Read test failure details in `target/failsafe-reports/`. For unit tests run via Surefire, reports are normally in `target/surefire-reports/`.

**Core learning point:** the JAR file may already have been created by Maven before a quality check catches a flaw. When `verify` fails, the release pipeline must block uploading the artifact until the cause is resolved. Change the entry name back to `example/Calculator.class` and run `clean verify` to confirm PASS.

## 7. Verification Categories Before Publishing

Each category below must be explicitly configured. `verify` merely provides a point in the lifecycle for the build system to integrate checks.

| Category | Question to Answer | Typical Check |
| --- | --- | --- |
| Configuration validity | Are POM, coordinates, version, parent, plugins valid? | POM validation, Enforcer, effective POM |
| Java/toolchain | Are the right JDK, compiler release, and Maven used? | `mvn -version`, compiler, Enforcer rules |
| Compilation | Do main/test sources compile? | Maven Compiler Plugin |
| Unit tests | Do business rules and edge cases pass? | Surefire at `test` |
| Packaging | Does the JAR/WAR have the right name, classes, resources, and manifest? | Packaging plugins and artifact smoke tests |
| Integration tests | Do components integrate across DB/API/network? | Failsafe and configured test environment |
| Code quality | Do style, static analysis, and coverage thresholds pass? | Checkstyle, SpotBugs, JaCoCo with specific rules |
| Dependencies | Do dependencies resolve cleanly, and do versions/licenses/vulnerabilities meet policy? | Dependency tooling, license/security scanners |
| Release readiness | Are artifact identity, checksums/provenance, and distribution channel right? | CI artifact checks, signing/staging if required by project |

Do not report “security scan passed” solely because `mvn verify` SUCCEEDED if the pipeline configures no scanner. Likewise, `BUILD SUCCESS` can still occur when a project has zero tests or skip flags.

For integration tests requiring infrastructure (DB/containers), do not overlook cleanup costs, CI accounts, startup wait times, and separating test environments from real data. Never use production accounts for integration tests unless there is an explicitly designed and approved procedure.

## 8. Placing Verification Rules in an Explicit Phase

Maven does not force every check to bind specifically to the phase named `verify`. For example, **Enforcer Plugin** has the `enforcer:enforce` goal usually bound to `validate`, to fail early if the JDK is unsuitable. The snippet below **is inserted into `<build><plugins>`** of the POM, not standalone XML:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.7.0</version>
    <executions>
        <execution>
            <id>require-jdk</id>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <requireJavaVersion>
                        <version>[17,)</version>
                    </requireJavaVersion>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

The rule `[17,)` requires Java 17 or higher. `enforcer:enforce` binds to the `validate` phase as its default phase, so commands reaching `verify` also run this rule **before compiling**. This is much more helpful than waiting until the end to discover the wrong JDK.

To add a coverage gate, you can configure `jacoco:check` with specific thresholds; to check style, configure the appropriate plugin and bind its goal to the lifecycle. Simply putting a plugin version in `<pluginManagement>` may not make the goal run by itself; appropriate executions/bindings are needed. Always verify the goal executes in logs and inspect actual reports before treating a check as enforced.

## 9. Pipeline Design: Verify First, Publish After

A minimal CI step can run:

~~~bash
mvn -B -ntp clean verify
~~~

In CI, the condition to advance to the next step should be **the process's successful exit code**, not grepping a `BUILD SUCCESS` line from an old log file. When the verify step fails, the pipeline stops before publish/upload. If the project has multiple modules, inspect the **Reactor Summary** to verify which modules actually ran; `mvn -N verify` only processes the root project without recursing into child modules.

Once gates pass, `mvn deploy` is one Maven way to push artifacts to a **remote Maven repository** provided `distributionManagement`, credentials, and permissions are properly set. However:

- `deploy` is a phase after `verify` in the same default lifecycle, so when running `mvn deploy`, Maven also re-runs the phases preceding it. If a `verify` job already ran earlier, tests may run **a second time**.
- CI should ensure the uploaded artifact comes from the exact same source revision/configuration as the artifact that passed verification. Immutable artifacts, hashes/checksums, provenance, or staging provided by CI/repository systems can be used.
- Never put passwords or tokens directly into `pom.xml`, Git commit history, or public logs. Use CI secret storage and scoped Maven settings/credentials.
- Maven `deploy` publishes artifacts; it **does not** automatically deploy applications to Tomcat, Kubernetes, or production. Runtime deployment steps are a separate workflow.
- `mvn verify` does not automatically generate Git tags, release notes, digital signatures, or SBOMs; if required, configure corresponding tools.

Example of organizing gates in CI: (1) check out source revision; (2) set up JDK/Maven; (3) run `clean verify`; (4) evaluate unit/integration/security reports; (5) check artifact checksum and version; (6) allow upload to shared repository if all mandatory gates PASS. Avoid modifying code or switching profiles between verification and publishing steps.

## 10. Cases Where `verify` SUCCEEDS Yet Verification Is Insufficient

| Situation | Reason | How to Confirm |
| --- | --- | --- |
| No integration tests | Failsafe not declared or no tests match pattern | Look for `failsafe:integration-test` line, test count, and reports |
| Tests were skipped | `-DskipTests`, `-Dmaven.test.skip=true`, profile, or plugin config | Read full command, effective POM, and test reports |
| Tests not discovered | Surefire usually looks for `Test*`, `*Test`, `*Tests`, `*TestCase`; Failsafe looks for `IT*`, `*IT`, `*ITCase` | Rename tests or configure includes/excludes |
| No coverage threshold | No `check` goal with threshold bound | Check coverage plugin logs/reports |
| No security/license scan | Maven core does not run scanners automatically | Check jobs/plugins and policy reports |
| Only built partially | `-N`, `-pl`, profiles, or module selection present | Check Reactor Summary and module list |
| Published wrong stale JAR | File outside `target` or from another build run was uploaded | Compare commit, version, timestamp, checksum |
| Integration tests mock all external dependencies | Tests do not verify real interactions | Add contract or system-level integration tests |
| Changed settings/profiles between build and publish | Output depends on environment | Record config and lock release conditions |

`-DskipTests` usually skips the test **execution** step of common plugins, whereas `-Dmaven.test.skip=true` can skip test **compilation** as well. Details depend on plugins/config, so do not rely solely on flag names; verify logs and test counts. In release pipelines, skip flags should only be permitted under defined policy.

## 11. Reading Errors in the verify Phase and Test Reports

In logs, read in order: which project/module failed → which goal reported an error → the first concrete message → the corresponding report/plugin.

- **Compiler:** `cannot find symbol`, `release version 17 not supported`; check Java file, line/column, JDK, and `maven.compiler.release`.
- **Surefire:** `Tests run`, `Failures`, `Errors`; inspect `target/surefire-reports/`, failing tests, and assertions/stack traces.
- **Failsafe:** `failsafe:verify` reports `There are test failures`; inspect `target/failsafe-reports/`, `*IT` names, and environment issues.
- **Quality rule:** plugin reports unmet coverage/style/rule metrics; locate the rule, threshold, and associated report.
- **Dependency resolution:** artifact, repository, HTTP status, mirror, proxy; distinguish wrong coordinates from missing permissions/connectivity.

Use `mvn -e verify` to view stack traces when Maven/plugin error messages are unclear; use `mvn -X verify` when needing deeper analysis of classpaths, dependency resolution, or config. Debug logs can expose paths, internal repositories, or sensitive parameters; review and redact details before sharing.

A failing test must not be fixed by disabling the test to turn `verify` green if it is a mandatory gate. Fix the root cause, re-run under the same conditions, and confirm fresh reports rather than reusing stale artifacts or logs.

## 12. Self-Check Exercises

1. **`mvn package` creates a JAR, yet `mvn verify` fails. Should that JAR be published?** No; a post-packaging gate failed.
2. **Does `verify` automatically generate integration tests from application code?** No; appropriate tests and plugins/executions are needed.
3. **Why invoke `mvn verify` instead of `mvn integration-test` directly?** So `post-integration-test` gets a chance to run and `verify` can check results.
4. **Has `mvn verify` installed the artifact into the local Maven repository yet?** Not by default; that belongs to the `install` phase.
5. **Does `mvn deploy` start the production app?** No; Maven deploy uploads artifacts to a remote repository.
6. **Unit tests PASS, ArtifactIT FAILS. With the example POM, which command is normally blocked?** `verify`, because Failsafe checks the failure.
7. **`verify` SUCCEEDS yet all tests were skipped. Does it meet the sufficient-testing criterion?** No; evaluate actual executed test counts and policy.
8. **Does `mvn -N verify` at an aggregator root build all modules?** No, because `-N` disables recursion.
9. **Does `verify` automatically check CVEs/licenses?** Not unless tools are configured.
10. **After a successful build, what should be cross-checked before publishing?** Commit/source revision, profile/JDK, test reports, artifact version, contents, and checksums per policy.

## 13. Pre-Release Verification Checklist

- [ ] Confirm commit/tag, Maven/JDK, and profile intended for release.
- [ ] Run `mvn -B -ntp clean verify` successfully on the exact module set.
- [ ] Verify Surefire/Failsafe ran the expected tests and counts; no unintended skips.
- [ ] Verify coverage, style, license, and security gates configured in the workflow.
- [ ] Verify the artifact is genuinely fresh: GAV/version, JAR/WAR, resources, and manifest.
- [ ] Tie the artifact to the verified source/build via identifier or checksum.
- [ ] Protect credentials and do not expose logs containing secrets publicly.
- [ ] Only permit `install`/`deploy` or separate upload after all mandatory gates pass.
- [ ] Confirm the published artifact has exact coordinates/contents in the target repository.

## Official References

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phase order and meanings of `verify`, `install`, `deploy`.
- [Apache Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/): the two goals `integration-test`, `verify`, and test handling mechanics.
- [Maven Surefire Plugin — Test Inclusion/Exclusion](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html): how Surefire discovers unit tests.
- [Maven Failsafe Plugin — Test Inclusion/Exclusion](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html): integration test naming rules.
- [Maven Enforcer Plugin — Usage](https://maven.apache.org/components/enforcer/maven-enforcer-plugin/usage.html): declaring conditions and the `enforcer:enforce` goal.

When preparing a release, remember to distinguish: **`package` creates the artifact; `verify` checks it against configured gates; `install` places it into the local repository; `deploy` pushes it to a remote Maven repository**. A reliable pipeline must guarantee that the exact artifact being published is the one that passed mandatory verification checks.
