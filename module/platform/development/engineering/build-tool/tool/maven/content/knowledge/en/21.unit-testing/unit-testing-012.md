# Check the Surefire/Failsafe Version Before Relying on Skip Options

## 1. Why check versions before typing `-DskipTests`?

In Maven, a familiar command like:

```bash
mvn clean verify -DskipTests=true
```

does not have an immutable meaning across **all versions of Maven Surefire and Maven Failsafe Plugin**. On certain older Failsafe versions, it could skip both unit tests and integration tests. Yet **starting in Failsafe 3.6.0**, `-DskipTests` by default **no longer skips Failsafe integration tests**; it still skips unit tests run by Surefire.

This difference matters enormously if CI previously used `-DskipTests` for a "fast package without running tests" and later upgraded plugins without auditing scripts. After upgrading, integration tests may suddenly execute, touch databases or external services, or fail jobs unexpectedly.

**Key rules to remember:**

- `-DskipTests=true`: skips **running Surefire unit tests**; on Failsafe **3.6.0+** it **does not automatically skip integration tests** via default user-property binding.
- `-DskipITs=true`: tells **Failsafe to skip integration tests**.
- `-DskipTests=true -DskipITs=true`: explicitly skips **running both test types**, while **test sources still compile** by default.
- `-Dmaven.test.skip=true`: tells **Compiler Plugin, Surefire, and Failsafe** to skip both **test compilation** and **test execution**.
- **POM/parent/profile configuration can change effective behavior**: if Failsafe declares `<skipITs>${skipTests}</skipITs>`, passing `skipTests` on the CLI can still affect Failsafe even though the default 3.6.x binding changed.

This lesson uses **Surefire 3.6.1 and Failsafe 3.6.1** as primary examples while contrasting Failsafe 3.5.x behavior. The goal is not memorizing every variant, but knowing how to **verify versions, user properties, the effective POM, and test reports** before drawing conclusions.

## 2. Distinguishing the two plugins and their positions in the Maven lifecycle

Maven Surefire Plugin and Maven Failsafe Plugin belong to the same ecosystem yet serve different testing stages:

| Characteristic | Surefire | Failsafe |
| --- | --- | --- |
| Typical purpose | Unit tests | Integration tests |
| Execution goal | `surefire:test` | `failsafe:integration-test` |
| Final verification goal | Results normally fail directly in `test` | `failsafe:verify` evaluates IT results |
| Phase | `test` | `integration-test` and `verify` |
| Default class name patterns | `*Test.java`, `Test*.java`, `*Tests.java`, `*TestCase.java` | `*IT.java`, `IT*.java`, `*ITCase.java` |
| Report directory | `target/surefire-reports` | `target/failsafe-reports` |
| Skip execution individually | `-DskipTests=true` | `-DskipITs=true` |
| Skip test compilation broadly | `-Dmaven.test.skip=true` | `-Dmaven.test.skip=true` |

Default patterns can be overridden via `includes/excludes`, providers, or test discovery settings; a class name alone does not prove a test executed.

### Which Maven lifecycle phases are involved?

```text
validate
  |
compile
  |
test-compile
  |
test                   -> surefire:test
  |
package
  |
pre-integration-test
  |
integration-test       -> failsafe:integration-test (if configured)
  |
post-integration-test
  |
verify                 -> failsafe:verify (if configured)
```

For `jar` packaging projects, Surefire is normally bound by the lifecycle to the `test` phase. Failsafe **does not automatically run ITs merely because JUnit dependencies or `*IT.java` files exist**: you must configure the plugin and appropriate executions.

### Why does Failsafe separate `integration-test` and `verify`?

Failsafe does not halt the build immediately in `integration-test` when an IT fails, giving environment cleanup steps in `post-integration-test` a chance to run. Afterward, `failsafe:verify` reads the results and fails the build when appropriate.

Therefore, to verify **integration tests completely**, run:

```bash
mvn clean verify
```

Do not treat `mvn integration-test` alone as proof that all tests were verified: the `verify` phase has not run yet. Similarly, `mvn test` stops before Failsafe's typical phases.

## 3. Flag behavior table for Failsafe 3.6.1

The table below applies when the POM **does not explicitly map other properties** onto plugin parameters, and Failsafe `integration-test` and `verify` are properly bound:

| Command | Surefire unit tests | Failsafe integration tests | Compiles `src/test/java` |
| --- | --- | --- | --- |
| `mvn clean verify` | Runs | Runs | Yes |
| `mvn clean verify -DskipTests=true` | Execution skipped | **Still runs** | Yes |
| `mvn clean verify -DskipITs=true` | **Still runs** | Execution skipped | Yes |
| `mvn clean verify -DskipTests=true -DskipITs=true` | Execution skipped | Execution skipped | Yes |
| `mvn clean verify -Dmaven.test.skip=true` | Execution skipped | Execution skipped | **Skipped** |
| `mvn clean verify -DskipTests=false -DskipITs=false` | Runs | Runs | Yes |

**Do not apply this table verbatim to Failsafe 3.5.x.** In older versions where Failsafe's `skipTests` parameter bound to the `skipTests` property, `-DskipTests` could skip both plugins. From Failsafe 3.6.0 onward, that user-property binding was removed: use `skipITs` to skip ITs.

### `skipTests` and `maven.test.skip` are not equivalent

When you run:

```bash
mvn clean verify -DskipTests=true -DskipITs=true
```

Maven still executes `test-compile` under normal configuration. Consequently, Java syntax errors or missing dependencies in `src/test/java` **can still fail the build**, even though zero test methods run.

Yet with:

```bash
mvn clean verify -Dmaven.test.skip=true
```

Maven Compiler Plugin skips `testCompile`, and Surefire/Failsafe skip test execution. This flag is far broader: the build can succeed even when test sources do not compile.

**Note:** `maven.test.skip` affects **test compilation**, not `src/main/java` compilation. Projects with custom plugins depending on test outputs may still fail differently when test compilation is skipped.

### Writing flags in the shell

```bash
mvn verify -DskipTests
mvn verify -DskipTests=true
```

For this boolean property, both forms are usually treated as `true`. To keep scripts and CI logs clear, prefer writing `=true` or `=false` explicitly.

## 4. Major change between Failsafe 3.5.x and 3.6.x

### Before 3.6.0

Archived Failsafe 3.5.6 documentation notes that:

```bash
mvn install -DskipTests
```

could skip tests in both Surefire and Failsafe. `skipTests` was a user property accepted by that Failsafe version. When skipping only integration tests was desired, `-DskipITs` was used.

### From 3.6.0 onward

Failsafe marks the `skipTests` parameter **deprecated**, and it **no longer binds to the `skipTests` user property**. 3.6.x documentation draws a clear line:

```bash
# Skip Surefire unit tests; Failsafe ITs still run:
mvn clean verify -DskipTests=true

# Skip Failsafe integration tests; unit tests still run:
mvn clean verify -DskipITs=true

# Skip execution of both test types:
mvn clean verify -DskipTests=true -DskipITs=true

# Skip test compilation as well:
mvn clean verify -Dmaven.test.skip=true
```

This is the **default** behavior without custom POM overrides. When upgrading from an older build, do not simply bump the POM version while keeping old assumptions about skip flags.

### `<skipTests>` in Failsafe XML configuration can still work

Starting in 3.6.x, what was removed is **automatically binding the `skipTests` user property to Failsafe's parameter**, not immediately rejecting XML elements named `<skipTests>`.

The snippet below is a **plugin fragment**, not a standalone POM:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.6.1</version>
    <configuration>
        <skipTests>true</skipTests>
    </configuration>
</plugin>
```

Failsafe 3.6.x may still honor this parameter per documentation, even though it is deprecated. A **clearer expression of intent** is:

```xml
<configuration>
    <skipITs>true</skipITs>
</configuration>
```

Yet **never commit permanent `skip=true`** when CI is supposed to run ITs: integration tests can silently stay disabled without anyone noticing.

## 5. Finding the actual Surefire/Failsafe version in a project

### 5.1. `mvn -version` does not report Surefire/Failsafe versions

```bash
mvn -version
```

This prints the Maven distribution version and the Java runtime executing Maven. Even on Maven 3.9.x, Surefire could be 2.22.2, 3.2.5, 3.5.6, or 3.6.1 depending on the POM and inherited configuration.

Do not assume "Surefire 3.6.1" merely because you are running a recent Maven binary.

### 5.2. Checking inside the POM

Plugin versions may be declared directly:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.6.1</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>3.6.1</version>
        </plugin>
    </plugins>
</build>
```

Or managed in a parent's `build/pluginManagement`. If a plugin version is managed there yet the plugin is not activated, it may **never execute**. Specifically, Surefire usually has a default lifecycle binding for `jar`, whereas Failsafe typically requires explicit executions depending on the project.

**Do not confuse the JUnit dependency version with the Surefire Plugin version.** `org.junit.jupiter:junit-jupiter:5.11.4` is the test library, not the Maven test runner version.

### 5.3. Checking the effective POM and active profiles

```bash
mvn help:effective-pom
mvn help:effective-pom -Dverbose
mvn help:active-profiles
```

In multi-module builds, target the right POM:

```bash
mvn -f modules/customer-service/pom.xml help:effective-pom
```

The module path is illustrative. Inside the effective POM, look for:

```text
maven-surefire-plugin
maven-failsafe-plugin
<version>...</version>
<skipTests>...</skipTests>
<skipITs>...</skipITs>
<executions>...</executions>
```

Effective settings can come from parents, profiles, `pluginManagement`, or child overrides. **An entry inside `pluginManagement` does not prove the plugin ran.** Also inspect `build/plugins`, lifecycle bindings, and logs.

### 5.4. Checking actual plugin versions in build logs

```bash
mvn -B -ntp clean verify
```

Look for plugin headers such as:

```text
--- surefire:3.6.1:test (...) @ skip-demo ---
--- failsafe:3.6.1:integration-test (...) @ skip-demo ---
--- failsafe:3.6.1:verify (...) @ skip-demo ---
```

This is an **illustrative log format**, not verbatim stdout: execution IDs, prefixes, and formatting may differ. Verify the exact **plugin name, version, goal, and module**.

If Failsafe is absent, `failsafe:integration-test`/`failsafe:verify` may not be bound or Maven may not have reached those phases. Do not automatically conclude a skip flag took effect.

### 5.5. Checking parameters and User Properties for the exact version

```bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-surefire-plugin -Dgoal=test -Ddetail
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-failsafe-plugin -Dgoal=integration-test -Ddetail
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-failsafe-plugin -Dgoal=verify -Ddetail
```

Or invoke the help goal with full coordinates and pinned version:

```bash
mvn org.apache.maven.plugins:maven-surefire-plugin:3.6.1:help -Ddetail=true -Dgoal=test
mvn org.apache.maven.plugins:maven-failsafe-plugin:3.6.1:help -Ddetail=true -Dgoal=integration-test
mvn org.apache.maven.plugins:maven-failsafe-plugin:3.6.1:help -Ddetail=true -Dgoal=verify
```

`help` goals require Maven to resolve the plugin from the repository if not already cached. In the description output, check `skipTests`, `skipITs`, `skip`, `skipExec`, and **User Property** to see which CLI flags actually map to each parameter.

## 6. Complete Java 17 example: observing unit tests and integration-style tests

This example uses **one Java 17 module**. Both test classes are simple and require no database; the `IT` suffix solely illustrates how Failsafe detects integration-test classes. Requires Maven 3.6.3+ compatible with the pinned plugin versions, JDK 17+, and internet or a Maven repository mirror supplying JUnit/plugins.

### 6.1. Directory structure

```text
skip-demo/
├── pom.xml
└── src/
    ├── main/java/dev/lesson/Sum.java
    └── test/java/dev/lesson/
        ├── SumTest.java
        └── SumIT.java
```

### 6.2. `skip-demo/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>skip-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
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
                <version>3.6.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.6.1</version>
                <executions>
                    <execution>
                        <id>run-integration-tests</id>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

**Explanation of each section:**

- `maven.compiler.release=17` tells the Compiler Plugin to emit Java 17 bytecode using Java 17 platform APIs.
- `junit-jupiter` with `scope=test` provides JUnit Jupiter API and engine for tests.
- Surefire version **3.6.1** runs `*Test.java` tests in the default lifecycle.
- Failsafe version **3.6.1** defines an execution with `integration-test` and `verify`, bound to matching default phases.
- The POM **defines no static `skipTests` or `skipITs`** so custom mappings do not mask experimental results.
- No database or server plugins are needed; this is a minimal test-lifecycle example.

### 6.3. Main source `src/main/java/dev/lesson/Sum.java`

```java
package dev.lesson;

public final class Sum {
    private Sum() {
    }

    public static int add(int left, int right) {
        return left + right;
    }

    public static void main(String[] args) {
        System.out.println("SUM=" + add(2, 3));
    }
}
```

### 6.4. Unit test `src/test/java/dev/lesson/SumTest.java`

```java
package dev.lesson;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class SumTest {
    @Test
    void addsNumbers() {
        assertEquals(5, Sum.add(2, 3));
    }
}
```

`SumTest` matches Surefire's pattern; the test performs one assertion without printing arbitrary stdout.

### 6.5. Integration-style test `src/test/java/dev/lesson/SumIT.java`

```java
package dev.lesson;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class SumIT {
    @Test
    void handlesNegativeResult() {
        assertEquals(-1, Sum.add(2, -3));
    }
}
```

`SumIT` matches Failsafe's pattern. Even though this is a simple assertion rather than an external-system integration test, it cleanly distinguishes **which plugin actually executes the class**.

### 6.6. Baseline run with no skips

From `skip-demo/`:

```bash
mvn -version
mvn -B -ntp clean verify
```

Once dependencies resolve and tests pass, expected **content-level outcome**:

```text
Surefire: runs dev.lesson.SumTest, 1 test passed
Failsafe: runs dev.lesson.SumIT, 1 test passed
Build: SUCCESS
```

This is an **expected outcome summary**, not verbatim Maven stdout. Actual logs include headers, plugin names, execution IDs, and Runs/Failures/Errors/Skipped columns.

Because `clean` runs before `verify`, fresh report files appear:

```text
target/surefire-reports/TEST-dev.lesson.SumTest.xml
target/failsafe-reports/TEST-dev.lesson.SumIT.xml
target/failsafe-reports/failsafe-summary.xml
target/test-classes/dev/lesson/SumTest.class
target/test-classes/dev/lesson/SumIT.class
```

Exact reports depend on version/provider/config. Always inspect **`Tests run`** in XML/text reports and test class names, rather than only `BUILD SUCCESS`.

### 6.7. Experiment A — skip Surefire only

```bash
mvn -B -ntp clean verify -DskipTests=true
```

With the sample POM, expectations:

- `SumTest` is not executed by Surefire.
- `SumIT` **still executes** via Failsafe 3.6.1.
- Test sources still compile, producing `target/test-classes`.
- Build passes if ITs pass.

This is where archived Failsafe 3.5.6 documentation would behave differently. Always verify versions before using skip flags.

### 6.8. Experiment B — skip Failsafe only

```bash
mvn -B -ntp clean verify -DskipITs=true
```

With the sample POM:

- `SumTest` runs via Surefire.
- Failsafe skips `SumIT` and corresponding IT verification.
- Test sources still compile.

### 6.9. Experiment C — skip executing both while still compiling test sources

```bash
mvn -B -ntp clean verify -DskipTests=true -DskipITs=true
```

With the sample POM:

- Both Surefire and Failsafe skip **test execution**.
- `SumTest.class` and `SumIT.class` are still generated by the Compiler Plugin inside `target/test-classes`.
- Main classes/JAR still build normally.

This is the preferred option when you want to save test execution time **while still catching compilation errors in test sources**.

### 6.10. Experiment D — skip test compilation too

```bash
mvn -B -ntp clean verify -Dmaven.test.skip=true
```

Expectations:

- Compiler Plugin skips test compilation.
- Surefire/Failsafe skip test execution.
- Main sources still compile; JAR can still be packaged.
- After `clean`, no new test class files appear in `target/test-classes`.

**Warning:** this is not a way to "skip unit tests only"; it drops an entire compilation safety check.

### 6.11. Running Java main and distinguishing it from test results

After a successful build:

```bash
java -cp target/classes dev.lesson.Sum
```

**Exact stdout of the Java main program:**

```text
SUM=5
```

The `SUM=5` output only proves the main class ran. It **does not** prove Surefire or Failsafe executed tests. Confirm actual test runs via logs and reports.

## 7. If test source has a compile error, how does each flag behave?

Suppose `SumTest.java` temporarily contains an intentionally broken line:

```java
// Error illustration snippet; DO NOT replace valid test source with this:
int value = "not an integer";
```

This is an **intentionally uncompilable Java line** to observe the mechanism.

With:

```bash
mvn clean verify -DskipTests=true -DskipITs=true
```

Compiler Plugin still compiles `src/test/java` and fails during `test-compile`, **before Surefire/Failsafe ever reach skipping execution**.

With:

```bash
mvn clean verify -Dmaven.test.skip=true
```

test compilation is skipped and that error goes undetected in that invocation.

After the experiment, revert the source and run full tests. Never let `maven.test.skip` turn CI green while test sources are broken.

## 8. When the POM maps flags itself, behavior can change

### 8.1. Mapping a custom property to both plugins

In a parent POM, you might find:

```xml
<properties>
    <skipAllTests>false</skipAllTests>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.6.1</version>
            <configuration>
                <skipTests>${skipAllTests}</skipTests>
            </configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>3.6.1</version>
            <configuration>
                <skipITs>${skipAllTests}</skipITs>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is only a **configuration snippet**; Failsafe executions are still needed to bind ITs. In this setup:

```bash
mvn clean verify -DskipAllTests=true
```

skips both suites via **explicit POM property mapping**, not because the plugins natively recognize `skipAllTests`.

### 8.2. Failsafe 3.6.x can still be affected by `skipTests` via custom POMs

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.6.1</version>
    <configuration>
        <skipITs>${skipTests}</skipITs>
    </configuration>
</plugin>
```

With such a POM, `-DskipTests=true` skips Failsafe ITs **through the configuration expression**. That does not contradict Failsafe 3.6.x docs: the plugin simply **no longer binds** `skipTests` to the `skipTests` user property automatically by default.

So whenever you see "already on Failsafe 3.6.1 yet behavior differs from the table," check the **effective POM** and active profiles first.

### 8.3. Does `pluginManagement` run Failsafe automatically?

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

No. That section only **manages plugin version/defaults** when the plugin is used. Without active executions for Failsafe, `mvn verify` may run zero ITs. Do not confuse "ITs did not run because Failsafe **is unbound**" with "ITs did not run because of `skipITs`."

## 9. Flags commonly mistaken for skips

| Parameter / property | What it actually does | Why it does not replace skip flags |
| --- | --- | --- |
| `maven.test.failure.ignore=true` | Lets the build continue despite test failures per plugin behavior | **Tests still run**, yet failures can be ignored |
| `test=SumTest` | Filters unit test classes run by Surefire | Does not disable all tests |
| `it.test=SumIT` | Filters integration test classes run by Failsafe | Does not disable all ITs |
| `failIfNoTests=false` | Controls handling when no tests are discovered | Does not turn failing tests into passing ones |
| `maven.test.skip.exec=true` | Legacy property for `skipExec` | **Deprecated**; not recommended |
| `skipAfterFailureCount` | Stops after N test failures where supported | Not a full test skip; Surefire/Failsafe have separate properties |
| `maven.test.skip=true` | Skips test compilation and execution | Stronger than runtime skip; avoid if you still want test compile |

Whenever adopting a new parameter name, check the **goal parameter documentation for that exact version**. A plugin may define an XML parameter without a matching user property, or change bindings between versions.

## 10. Risks in CI and during plugin upgrades

### 10.1. An old CI command changes meaning after an upgrade

Suppose a job runs:

```bash
mvn -B -ntp clean deploy -DskipTests
```

When a team upgrades Failsafe from 3.5.x to 3.6.x, integration tests may start running inside the deploy job. If those tests launch containers, connect to DBs, or need secrets, builds can slow down, fail on environment mismatches, or cause unintended side effects.

Separate the jobs cleanly:

- **Unit test job:** `mvn clean test`.
- **Full verification job:** `mvn clean verify`; inspect both Surefire and Failsafe report counts.
- **Deliberately test-free packaging build:** `mvn clean package -DskipTests=true -DskipITs=true` when justified (noting `package` already precedes normal Failsafe phases).
- **Skip test compilation too:** `mvn clean package -Dmaven.test.skip=true` only with a strong valid justification.

If a project defines custom executions before `package` or uses other plugins, inspect the effective lifecycle for every command.

### 10.2. Which tests prove a migration is safe?

After upgrading plugins:

1. Run `mvn clean verify` **with no skip flags**.
2. Confirm specific test classes from both suites ran and PASSED.
3. Run `mvn clean verify -DskipTests=true` and confirm Surefire skipped while Failsafe ran.
4. Run `mvn clean verify -DskipITs=true` and confirm Surefire ran while Failsafe skipped.
5. If needed, run both flags together and verify test compilation still runs.
6. Update CI scripts, team docs, build matrices, and release checklists.

Never swap plugin versions and trust `BUILD SUCCESS` alone, because builds can succeed when **0 tests ran**.

### 10.3. Differences across multi-module builds

A reactor may contain:

- Module A with unit tests only.
- Module B with integration tests and Failsafe bound.
- Module C as a `pom` parent/aggregator.
- Module D with a custom test profile.

The same root command can behave differently per module. Logs and reports should record **module name + plugin version + test count**, never lumping everything into a single "Surefire ran" assumption.

## 11. Reading Surefire and Failsafe reports properly

After `mvn clean verify`, report files typically look like:

```text
target/surefire-reports/
    TEST-dev.lesson.SumTest.xml
    dev.lesson.SumTest.txt

target/failsafe-reports/
    TEST-dev.lesson.SumIT.xml
    dev.lesson.SumIT.txt
    failsafe-summary.xml
```

A report file may be absent when its test runner was skipped. Different plugin versions and providers may vary output details, while these directory names remain standard convention.

To verify whether a build ran tests:

- Check `Tests run` for Surefire and Failsafe separately.
- Check `Failures`, `Errors`, and `Skipped`.
- Read test class names to confirm the right suite ran.
- Run `clean` to avoid mistaking stale reports for new evidence.
- If reports are missing, trace why the plugin did not run: unbound execution, phase not reached, skip flag, or discovery pattern mismatch.
- On IT failures, confirm `failsafe:verify` executed and reported status properly.

**BUILD SUCCESS does not equal TESTS PASS.** A build with zero tests can still succeed. Quality reports must state **actual executed test counts**.

## 12. Diagnostic workflow when skip flags do not behave as expected

### Step 1: retrieve actual POM and plugin versions

```bash
mvn -version
mvn help:active-profiles
mvn help:effective-pom
```

Identify exact Surefire/Failsafe versions, bindings, and skip configurations; never infer them from Maven's version.

### Step 2: run an unskipped baseline

```bash
mvn -B -ntp clean verify
```

Confirm both `surefire:test` and `failsafe:integration-test`/`failsafe:verify` appear in logs if the project requires both suites.

### Step 3: verify skipping each plugin individually

```bash
mvn -B -ntp clean verify -DskipTests=true
mvn -B -ntp clean verify -DskipITs=true
mvn -B -ntp clean verify -DskipTests=true -DskipITs=true
mvn -B -ntp clean verify -Dmaven.test.skip=true
```

Every invocation includes `clean` so prior reports are never misread. Only run all of these in an environment safe for real integration tests that may touch resources and services.

### Step 4: compare with goal docs for the exact version

```bash
mvn org.apache.maven.plugins:maven-failsafe-plugin:3.6.1:help -Ddetail=true -Dgoal=integration-test
mvn org.apache.maven.plugins:maven-failsafe-plugin:3.6.1:help -Ddetail=true -Dgoal=verify
```

Look up `skipTests`, `skipITs`, and user properties. For another Failsafe version, substitute that version number in the command.

### Step 5: inspect detailed logs if needed

```bash
mvn -B -ntp -e clean verify
mvn -B -ntp -X clean verify
```

`-e` shows stack traces; `-X` exposes rich resolver/goal/parameter details yet can reveal paths, internal URLs, environment settings, or secrets. Use `-X` only when needed, and **never publish unredacted debug logs**.

## 13. Common errors and resolutions

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `-DskipTests` does not skip integration tests | Failsafe 3.6.x changed property binding | Use `-DskipITs=true` or intentional custom config |
| Same flag behaves differently in old vs. new CI | Different Surefire/Failsafe versions or parent/profile configs | Compare effective POMs and version-specific goal docs |
| `-DskipTests` still hits test compile errors | Test compilation is not skipped | Fix test source or understand `maven.test.skip` |
| `-DskipITs` seems to do nothing | Failsafe unbound or Maven stopped before IT phases | Inspect lifecycle goals; run `verify` |
| `BUILD SUCCESS` despite failing ITs | Ran only `integration-test` without `failsafe:verify`, or failure-ignore | Bind both goals and run `verify` |
| Missing Surefire test reports | Name pattern mismatch, plugin skipped, wrong provider, or no tests | Inspect patterns, effective config, discovery logs |
| Stale reports appear while skipping | Did not `clean` `target` before running | Use `mvn clean ...` and check timestamps |
| Failing tests ignored while logs still show failures | `maven.test.failure.ignore` | Never use it to bypass quality issues |
| Maven cannot find plugin | Repo/mirror/plugin-repository issue | Fix plugin resolution before testing flags |
| JUnit tests not discovered | Mismatched JUnit engine/provider/version or naming | Check JUnit dependency, Surefire provider, and patterns |
| Fast build profile still skips after removing CLI flag | Skip property active in parent/profile | Inspect active profiles/effective POM and default settings |
| Failsafe 3.6.x still skips on `skipTests` | POM maps `skipTests` to `skipITs` or sets `<skipTests>` directly | Locate custom config inside effective POM |

## 14. Self-check questions

**Question 1:** Failsafe 3.6.1, Surefire 3.6.1, no custom mapping. Does `mvn clean verify -DskipTests=true` skip integration tests?

**Answer:** Not under default bindings. Surefire skips unit tests, while Failsafe still runs integration tests when bound.

**Question 2:** You want to run unit tests while skipping integration tests. Which flag fits?

**Answer:** `-DskipITs=true`. Unit tests must still be discoverable by Surefire and Failsafe must be bound for the comparison to be meaningful.

**Question 3:** With `-DskipTests=true -DskipITs=true`, do test Java sources still compile?

**Answer:** Normally yes. Both flags skip test execution without skipping test compilation.

**Question 4:** With `-Dmaven.test.skip=true`, are you still guaranteed to catch Java syntax errors in tests?

**Answer:** No. The Compiler Plugin can skip test compilation so broken test sources go undetected in that build.

**Question 5:** Does `mvn -version` tell you whether Failsafe is 3.5.6 or 3.6.1?

**Answer:** No. Inspect the effective POM, build log, or goal description.

**Question 6:** Running `mvn integration-test` without failure — is that enough to prove ITs passed?

**Answer:** No. Failsafe evaluates final results in `verify` after teardown. Run `mvn verify`.

**Question 7:** You are on Failsafe 3.6.1 yet `-DskipTests=true` still skips ITs. What could cause this?

**Answer:** A parent, profile, or child POM explicitly sets `<skipITs>${skipTests}</skipITs>` or `<skipTests>`, letting the user property take effect through an expression.

**Question 8:** Should you use `maven.test.failure.ignore=true` to shorten builds?

**Answer:** No. It does not skip test execution; it alters failure handling and risks false green builds.

## 15. Pre-skip CI checklist

- [ ] Verified the Surefire version **actually executing**.
- [ ] Verified the Failsafe version **independently** of Surefire.
- [ ] Inspected effective POM, `pluginManagement`, executions, and active profiles.
- [ ] Confirmed whether the project uses Failsafe 3.5.x or 3.6.x; never copied instructions for the wrong version.
- [ ] Understood Surefire's `-DskipTests` and that Failsafe 3.6.0+ does not honor it automatically.
- [ ] Understood `-DskipITs` skips integration tests.
- [ ] Understood `-Dmaven.test.skip` also skips test compilation.
- [ ] Avoided deprecated `skipExec` or `maven.test.skip.exec` in new configurations.
- [ ] Confirmed Failsafe binds both `integration-test` and `verify` when an IT quality gate is needed.
- [ ] Executed an unskipped `mvn clean verify` baseline and confirmed tests actually ran.
- [ ] Inspected fresh Surefire/Failsafe reports, counts, failures, and skips.
- [ ] Never used `BUILD SUCCESS` alone as sufficient testing proof.
- [ ] Never masked errors with `maven.test.failure.ignore`.
- [ ] Documented why any CI job uses skip flags and ensured an alternate full-verification path exists.
- [ ] Re-ran the flag verification matrix after plugin upgrades before releasing.

**Summary:** There is no "one skip flag for all versions of Maven test plugins." The crucial change is that **Failsafe 3.6.0+ no longer binds the `skipTests` user property automatically**, even though Surefire still honors it. To skip ITs use `-DskipITs=true`; to skip both unit and IT execution use **both flags**; and consider `-Dmaven.test.skip=true` only when skipping test compilation too is acceptable. Always confirm **version + effective POM + execution logs + report counts** before locking in build behavior.

## Official reference documentation

- [Apache Maven Surefire Plugin — Skipping Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/skipping-tests.html)
- [Apache Maven Failsafe Plugin — Skipping Tests](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/skipping-tests.html)
- [Surefire — surefire:test Parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Failsafe — failsafe:integration-test Parameters](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html)
- [Failsafe — failsafe:verify Parameters](https://maven.apache.org/surefire/maven-failsafe-plugin/verify-mojo.html)
- [Surefire/Failsafe — What's New in 3.6.x](https://maven.apache.org/surefire/maven-surefire-plugin/whats-new-3-6-x.html)
- [Archived Failsafe 3.5.6 — Skipping Tests](https://maven.apache.org/surefire-archives/surefire-3.5.6/maven-failsafe-plugin/examples/skipping-tests.html)
- [Surefire — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)

*Examples pin Surefire/Failsafe 3.6.1 to highlight changes since 3.6.0. If your build uses other versions, check the exact goal documentation and test on your effective POM before relying on flags.*
