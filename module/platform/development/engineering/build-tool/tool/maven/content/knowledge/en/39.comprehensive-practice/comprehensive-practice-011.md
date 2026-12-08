# Comprehensive Practice: Upgrading Maven or a Plugin and Verifying Compatibility

## 1. Real-World Problem and Required Deliverables

A Java project runs stably on Maven 3.9.x and Maven Surefire/Failsafe 3.5.4. The team wants to upgrade Maven or a plugin, yet must **prove it does not alter product behavior, drop any tests, or break CI builds**.

Simply changing `<version>` and seeing `BUILD SUCCESS` is insufficient: unit tests might be skipped, integration tests might not run, the new plugin version might not actually be used by Maven, CI might run a different Maven version, or the JAR might fail after packaging. A quality upgrade needs a **pre-change baseline**, a **single controlled variable**, **test evidence**, a **before/after comparison**, and a **rollback plan**.

In this lab, you execute two **independent** scenarios:

- **Scenario A (primary exercise):** upgrade **the Surefire and Failsafe test-plugin pair 3.5.4 → 3.5.5** via a shared Maven property. This is a single consistent change within one test-runner family; do not simultaneously upgrade JUnit, Java, or Maven core. 3.5.5 is a real release requiring Maven ≥3.6.3 and Java ≥8 per Apache Maven Surefire Plugin.
- **Scenario B (extension):** upgrade **Maven Wrapper 3.9.12 → 3.9.16**, keeping project/plugin versions unchanged, and compare again. These are two released Maven 3.9 versions; neither is claimed to be "the latest at all times."

A separate **sandbox-only** option is trying Maven 4.0.0-rc-7 per the official migration guide. At the reference time of November 2026, Maven 4 remains in release candidate status and requires JDK 17 to run; do not make this experiment part of the main release step without approval.

### Learning Outcomes

Upon completing this lesson, you can:

1. Distinguish compatibility across **Maven core ↔ plugin**, **Maven JVM/JDK ↔ plugin**, **project bytecode ↔ runtime**, and **plugin dependencies ↔ application dependencies**.
2. Capture a baseline with `mvn -version`/`./mvnw -version`, `help:effective-pom`, active profiles, plugin execution logs, and test reports.
3. Pin Maven Wrapper, plugins, and Java release target so builds reproduce identically across developer laptops and CI.
4. Build a Java 17 project with **unit tests, an integration test, and an executable JAR**.
5. Run `clean verify` and verify Surefire runs unit tests and Failsafe runs integration tests in their proper phases.
6. Test a new plugin version via user property without editing the POM yet, proving the effective/executed version matches expectations.
7. Change one property in the POM after the trial passes, inspect `git diff`, and re-run the entire quality gate.
8. Build a compatibility matrix across JDK 17/21 and test-runner versions, without confusing "matrix pass" with "production approved."
9. Diagnose `UnsupportedClassVersionError`, `NoSuchMethodError`, JUnit provider mismatches, forked JVM failures, test discovery, and plugin resolution issues.
10. Audit Maven core/build extensions and custom plugins before trying Maven 4.
11. Write a before–after report containing real test counts, fixed stdout, dependencies, hash/artifact metadata, and CI job links.
12. Roll back cleanly via Git/Wrapper within scope, never deleting caches or disabling tests just to "get green."

### Passing Criteria for the Practice Exercise

An upgrade is accepted when **under identical source code and comparable environments**:

- Maven output confirms the target version was genuinely used.
- `mvn clean verify` exits **0** **without** `-DskipTests` or `-Dmaven.test.skip=true`.
- Exactly **7 unit tests** and **1 integration test** are discovered and executed, with failures = 0, errors = 0, skipped = 0.
- The executable JAR runs with exact stdout: `TOTAL=33.75`.
- Surefire/Failsafe reports exist and are inspected rather than relying solely on `BUILD SUCCESS`.
- `pom.xml` contains only the approved edit; effective POM and CLI logs confirm target plugin versions.
- CI runs all required jobs with no unexplained regression warnings or unexpected release artifact anomalies.
- A rollback path and **GO / NO-GO** decision are documented.

**Important:** results written in this guide are **expectations from the sample code**, not a claim that the author ran `mvn` on your machine. Create and run the project to collect actual evidence.

---

## 2. Four Compatibility Layers That Must Be Distinguished

~~~text
CLI / Wrapper
      |
      v
Maven core 3.9.x (JVM running Maven)
      |
      +--> Maven plugins / build extensions / core extensions
      |       |
      |       +--> Compiler Plugin (compiles bytecode)
      |       +--> Surefire Plugin (unit tests)
      |       +--> Failsafe Plugin (integration tests)
      |       +--> Jar Plugin (packages application)
      |
      +--> Project compile/test/runtime classpaths
                 |
                 +--> JUnit Jupiter 5.11.4 (test scope)
                 +--> Java 17 application classes
                 +--> Runtime artifact
~~~

### 2.1. Maven Core ↔ Maven Plugin

Maven plugins are software with their own versions and minimum Maven requirements. A newer Compiler or Surefire Plugin may not run on an older Maven; plugins can depend on Maven APIs missing from older cores. Check **Plugin Details / System Requirements** for the **exact version being upgraded to**.

For Scenario A:

- Surefire Plugin 3.5.4 and 3.5.5 both belong to the 3.5.x plugin line.
- Surefire 3.5.5's Plugin Details page lists minimum Maven **3.6.3** and JDK **8**. Thus Maven 3.9.x/JDK 17 satisfies those minimums; that **does not** guarantee your entire custom configuration is compatible.
- Failsafe shares the test-execution plugin family; when using a shared property, verify both version and goal logs **separately** for Failsafe.

### 2.2. JVM Running Maven ↔ Plugin Bytecode

`mvn -version` shows the actual Java runtime Maven uses. If a plugin was compiled for a Java version higher than that JVM, you can hit `UnsupportedClassVersionError` even though the project sets `maven.compiler.release=17`.

Maven 4.0.x requires **JDK 17+** to run, yet projects can still target older Java versions if plugins/toolchains support them. Maven's runtime JDK and `--release` are not the same variable.

### 2.3. Compiler Target ↔ Application Runtime

`maven.compiler.release=17` instructs Compiler Plugin to use `--release 17` (on JDK ≥17) to constrain API/bytecode. When deploying on Java 17, ensure classfile major versions and all runtime dependencies support Java 17.

To inspect class-file version:

~~~bash
javap -verbose -classpath target/classes vn.example.upgrade.App
~~~

Look for `major version: 61` for a Java 17 class. This is a **bytecode** check, not proof that JUnit tests ran.

### 2.4. Plugin Dependencies ↔ Application Dependencies

Plugins have isolated class realms with their own plugin dependencies. `mvn dependency:tree` shows the project dependency graph, not every JAR inside a plugin's realm.

Upgrading Surefire can change test provider, forking, or classloader behavior **without** changing the JUnit Jupiter version in `<dependencies>`. Conversely, upgrading JUnit can affect tests while Surefire stays fixed. Hence this lab pins JUnit constant when comparing 3.5.4 → 3.5.5.

---

## 3. Six-Gate Safety Process

| Gate | Action | Evidence to retain | Proceed when |
| --- | --- | --- | --- |
| G0 — Scope | Pick one upgrade axis, list risks | Ticket/PR, current/target versions | Clear goal, clear rollback |
| G1 — Baseline | Clean build on old version | Maven/JDK, plugin versions, XML reports, JAR stdout | Baseline PASSES |
| G2 — Candidate | Test new version via CLI or branch | Effective POM, plugin execution log | Exact target artifact active |
| G3 — Verification | Run full `clean verify` + JAR smoke test | Unit/IT counts, exit codes, artifacts | Zero regressions |
| G4 — Matrix | Test supported JDKs/OSes/profiles/modules | CI run IDs and any failure logs | Required jobs PASS |
| G5 — Promote | Pin version in source, review, merge | Git diff, review, rollback tag/commit | GO approved |

If G1 already fails, upgrading a plugin can **mask** or **alter** the pre-existing failure; never mark a candidate PASS without a comparable baseline.

### 3.1. Change One Thing at a Time

Do not combine Maven core 3.9.12→3.9.16, Surefire 3.5.4→3.5.5, JUnit 5→6, and JDK 17→21 in one PR when the goal is evaluating compatibility of an upgrade step.

Upgrading Surefire and Failsafe together via **the same version property** counts as **one test-runner family change** in this lesson. If your app only uses Surefire, test upgrading Surefire alone; if it uses Failsafe and shared providers/plugins, keeping them on the same release line simplifies comparison without skipping verification.

---

## 4. Environment and Project Structure

Requirements: Apache Maven **3.9.x**, JDK **17+**, access to a trusted Maven artifact repository, Git (if using version control). Java sources need no external application dependencies beyond test-only JUnit.

Create project:

~~~text
maven-upgrade-lab/
├── pom.xml
└── src/
    ├── main/java/vn/example/upgrade/
    │   ├── Checkout.java
    │   └── App.java
    └── test/java/vn/example/upgrade/
        ├── CheckoutTest.java
        └── AppIT.java
~~~

**Five mandatory files**: one POM, two main classes, one unit-test class, and one integration-test class.

Wrapper files, CI workflow, and reports are added **only in later steps**. You do not need Maven Wrapper pre-installed to build these five files.

---

## 5. Complete Baseline `pom.xml`

File `maven-upgrade-lab/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>maven-upgrade-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.jupiter.version>5.11.4</junit.jupiter.version>
        <surefire.version>3.5.4</surefire.version>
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
                <version>${surefire.version}</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>${surefire.version}</version>
                <executions>
                    <execution>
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
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.upgrade.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.3</version>
                <executions>
                    <execution>
                        <id>check-maven-and-java</id>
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
                        </configuration>
                    </execution>
                </executions>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-help-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

### 5.1. Why Use a Property for Both Test Plugins?

Both Surefire and Failsafe read `${surefire.version}` (once saved in the POM, the real content uses Maven property dollar syntax). This enables testing:

~~~bash
mvn "-Dsurefire.version=3.5.5" clean verify
~~~

When the CLI user property overrides model interpolation in the Maven invocation, the effective POM picks up 3.5.5 for both test plugins. **Always confirm via effective POM and logs**, rather than blindly trusting a typed `-D` flag.

### 5.2. Why Pin the Remaining Plugins?

Clean, Resources, Compiler, Jar, and Enforcer are pinned so changing the test plugin does not simultaneously swap out other build tools. Plugins have independent release cycles, so versions in the POM act as a **fixture** rather than guaranteeing they are the latest.

### 5.3. Why Include Maven/Java Enforcer?

`requireMavenVersion=[3.9,4.0)` keeps primary testing on Maven 3.9.x; `requireJavaVersion=[17,)` requires a Java 17+ Maven JVM. When testing Maven 4, the rule intentionally fails: adjust compatibility policy on a **dedicated approved branch**, rather than skipping Enforcer on release CI to bypass the gate.

### 5.4. Why Include Failsafe?

Surefire discovers `*Test.java` unit tests by default. Failsafe discovers `*IT.java` integration tests by default and provides two vital goals: `failsafe:integration-test` to run them and `failsafe:verify` to report the final status. The Maven `verify` lifecycle includes them when bound.

**Never run only `mvn integration-test` and declare success**: with Failsafe, the `verify` goal completes result evaluation and fails the build appropriately.

---

## 6. `Checkout.java`: Independent, Testable Business Logic

File `src/main/java/vn/example/upgrade/Checkout.java`:

~~~java
package vn.example.upgrade;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class Checkout {
    private Checkout() {
    }

    public static BigDecimal total(
            BigDecimal unitPrice,
            int quantity,
            BigDecimal discountRate) {

        Objects.requireNonNull(unitPrice, "unitPrice");
        Objects.requireNonNull(discountRate, "discountRate");

        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must be nonnegative");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must be nonnegative");
        }
        if (discountRate.compareTo(BigDecimal.ZERO) < 0
                || discountRate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException(
                    "discountRate must be between 0 and 1");
        }

        BigDecimal gross =
                unitPrice.multiply(BigDecimal.valueOf(quantity));
        BigDecimal payable = gross.multiply(
                BigDecimal.ONE.subtract(discountRate));
        return payable.setScale(2, RoundingMode.HALF_UP);
    }
}
~~~

**Demo rules:**

- Rejects negative price or quantity.
- Discount is a ratio from 0 to 1, inclusive.
- Calculates with `BigDecimal`, never `double` for money.
- Rounds **once at the end** using `HALF_UP` to two decimal places.
- `total(12.50, 3, 0.10) = 33.75`.
- `total(1.005, 1, 0) = 1.01`.
- `total(4.99, 0, 0) = 0.00`.

This lesson does not handle taxes, multiple currencies, or real banking rounding rules; it is a deterministic test fixture to **measure compatibility**.

---

## 7. `App.java`: JAR Output Smoke Test

File `src/main/java/vn/example/upgrade/App.java`:

~~~java
package vn.example.upgrade;

import java.math.BigDecimal;

public final class App {
    private App() {
    }

    public static String message() {
        BigDecimal total = Checkout.total(
                new BigDecimal("12.50"),
                3,
                new BigDecimal("0.10"));
        return "TOTAL=" + total.toPlainString();
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

Once compiled and packaged, run the JAR:

~~~bash
java -jar target/maven-upgrade-lab-1.0.0.jar
~~~

**Exact stdout from `App.main`**, single line:

~~~text
TOTAL=33.75
~~~

A trailing newline comes from `println`. The POM uses Maven JAR Plugin to set `Main-Class: vn.example.upgrade.App`. The app uses only the Java standard library; no extra runtime JARs are needed.

This is a signal independent of the test provider: if unit tests pass yet `java -jar` fails, the build upgrade is incomplete.

---

## 8. `CheckoutTest.java`: Seven Unit Tests Discovered by Surefire

File `src/test/java/vn/example/upgrade/CheckoutTest.java`:

~~~java
package vn.example.upgrade;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

class CheckoutTest {
    private static BigDecimal money(String value) {
        return new BigDecimal(value);
    }

    @Test
    void appliesTenPercentDiscount() {
        assertEquals(money("33.75"), Checkout.total(
                money("12.50"), 3, money("0.10")));
    }

    @Test
    void roundsHalfUpAtTwoDecimals() {
        assertEquals(money("1.01"), Checkout.total(
                money("1.005"), 1, money("0")));
    }

    @Test
    void zeroQuantityReturnsZeroWithTwoDecimals() {
        assertEquals(money("0.00"), Checkout.total(
                money("4.99"), 0, money("0")));
    }

    @Test
    void rejectsNegativePrice() {
        assertThrows(IllegalArgumentException.class,
                () -> Checkout.total(
                        money("-0.01"), 1, money("0")));
    }

    @Test
    void rejectsNegativeQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> Checkout.total(
                        money("5.00"), -1, money("0")));
    }

    @Test
    void rejectsOutOfRangeDiscount() {
        assertThrows(IllegalArgumentException.class,
                () -> Checkout.total(
                        money("5.00"), 1, money("1.01")));
    }

    @Test
    void rejectsNullPrice() {
        assertThrows(NullPointerException.class,
                () -> Checkout.total(null, 1, money("0")));
    }
}
~~~

There are **exactly seven `@Test` methods**. The `CheckoutTest` name matches Surefire's default include pattern. They use no clock, network, or global state, making them ideal for comparing two test-plugin versions.

**Note:** `BigDecimal.equals` compares scale too; assertions expect scale 2 from `setScale(2, HALF_UP)`. Switching the logic to `stripTrailingZeros` might preserve numerical value yet break tests. That is a meaningful regression under this demo's contract.

---

## 9. `AppIT.java`: Integration Test Proving the Packaged JAR Actually Runs

File `src/test/java/vn/example/upgrade/AppIT.java`:

~~~java
package vn.example.upgrade;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class AppIT {
    @Test
    void packagedJarLaunchesAndPrintsExpectedResult() throws Exception {
        Path jar = Path.of(
                "target", "maven-upgrade-lab-1.0.0.jar")
                .toAbsolutePath().normalize();

        assertTrue(Files.isRegularFile(jar),
                "JAR must exist after package phase");

        boolean windows = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("win");
        String binary = windows ? "java.exe" : "java";
        Path executable = Path.of(
                System.getProperty("java.home"), "bin", binary);

        Process child = new ProcessBuilder(
                executable.toString(),
                "-jar",
                jar.toString())
                .redirectErrorStream(true)
                .start();

        boolean finished = child.waitFor(15, TimeUnit.SECONDS);
        if (!finished) {
            child.destroyForcibly();
            fail("Java process did not finish within 15 seconds");
        }

        String output = new String(
                child.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8).strip();

        assertEquals(0, child.exitValue(), output);
        assertEquals("TOTAL=33.75", output);
    }
}
~~~

**Why is this an integration test rather than a unit test?**

Instead of just calling `App.message()` in the same JVM, this test:

1. Verifies the JAR exists after `package`.
2. Uses the current test JVM's Java binary to spawn a **child process**.
3. Runs `java -jar` for real.
4. Verifies exit code 0 and full stdout (after `strip()`).
5. Fails if the process hangs past 15 seconds.

`AppIT` matches default Failsafe include patterns and **does not** match Surefire's `*Test` pattern. Under `mvn clean verify`, Maven JAR Plugin packages in `package` before Failsafe's `integration-test` goal executes.

If a CI environment forbids spawning subprocesses, never skip the test and claim compatibility: document the restriction, adjust runner/policy, or design a compatible IT that still validates packaging.

**Do not run `mvn test` to verify `AppIT`:** `test` stops before Failsafe `integration-test`; `verify` is required to cover everything.

---

## 10. Running the Baseline Before Upgrading

From the root directory containing the POM, run:

~~~bash
mvn -version
java -version
javac -version
mvn -B -ntp clean verify
~~~

With Maven 3.9.x, JDK 17+, working repositories, and an environment permitting `ProcessBuilder`, expect:

~~~text
Tests run: 7, Failures: 0, Errors: 0, Skipped: 0
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

These lines are **sample output from the two test plugins**, not a verbatim full build log. They appear alongside many other log lines; check test class names and reports to confirm **7 unit + 1 integration**.

Continue:

~~~bash
java -jar target/maven-upgrade-lab-1.0.0.jar
~~~

Expected stdout:

~~~text
TOTAL=33.75
~~~

### 10.1. Inspecting Reports Instead of Looking Only at the Console

Surefire:

~~~text
target/surefire-reports/
    TEST-vn.example.upgrade.CheckoutTest.xml
    vn.example.upgrade.CheckoutTest.txt
~~~

Failsafe:

~~~text
target/failsafe-reports/
    TEST-vn.example.upgrade.AppIT.xml
    vn.example.upgrade.AppIT.txt
    failsafe-summary.xml
~~~

Artifact names depend on plugin/report config, though these paths are the **expected default patterns** when reports are written. Inspect XML attributes `tests`, `errors`, `failures`, and `skipped`, not just the `success` line.

### 10.2. Recording the Baseline in a Table

| Field | Baseline expected | Evidence |
| --- | --- | --- |
| Maven runtime | Actual 3.9.x | `mvn -version` |
| Maven JVM | Actual JDK 17+ | Maven version output |
| Surefire | 3.5.4 | POM property, execution log |
| Failsafe | 3.5.4 | POM property, execution log |
| JUnit Jupiter | 5.11.4 | POM/effective test dependencies |
| Compiler | 3.14.1 | POM, log |
| Java target | 17 | `release`, `javap` |
| Unit tests | 7 / 0 fail | Surefire XML |
| Integration tests | 1 / 0 fail | Failsafe XML |
| App stdout | `TOTAL=33.75` | `java -jar` |
| CI JDK/OS | Actually measured | CI job |

Plugin versions come from the **fixture POM**, not environment measurements. When submitting, fill in "actual" fields with outputs from your terminal/CI.

### 10.3. Git Baseline

If this is a Git repository:

~~~bash
git status --short
git switch -c lab/maven-upgrade
git add pom.xml src
git commit -m "Add reproducible Maven upgrade baseline"
~~~

If the folder has not run `git init`, Git commands will fail; initialize Git and configure identity per your team's workflow. Do not auto-`git push` or commit credentials.

---

## 11. Installing and Pinning Maven Wrapper (Optional, Recommended for Teams)

Use the working Maven CLI **once** to add the Wrapper:

~~~bash
mvn -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper \
  "-Dmaven=3.9.12" \
  "-Dtype=only-script"
~~~

Maven Wrapper Plugin 3.3.4 provides `wrapper:wrapper`; `-Dmaven` selects the Maven version and `-Dtype=only-script` generates wrapper scripts needing no `maven-wrapper.jar`. This command **modifies the project by generating/updating Wrapper files**; run it only in an authorized repo/sandbox branch.

Next:

~~~bash
./mvnw -version
./mvnw -B -ntp clean verify
~~~

On Windows:

~~~powershell
mvn.cmd -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper "-Dmaven=3.9.12" "-Dtype=only-script"
.\mvnw.cmd -version
.\mvnw.cmd -B -ntp clean verify
~~~

**Verify `./mvnw -version` actually prints 3.9.12.** Read `.mvn/wrapper/maven-wrapper.properties` and confirm `distributionUrl` uses a trusted origin. Add the official publisher's SHA-256 checksum if required; never fabricate `distributionSha256Sum`.

### 11.1. Why Use the Same Launcher?

If baseline ran `mvn` while candidate ran `./mvnw`, you inadvertently changed both the Maven distribution and the plugin version. When testing plugin A, **use the same launcher** before and after. When testing Maven core B, **keep plugin versions unchanged**.

### 11.2. Wrapper Does Not Pin the JDK

The Wrapper manages the Maven distribution, while the JDK running Maven still comes from the launcher/`JAVA_HOME`/CI setup. Always record both Maven and Java runtimes from Wrapper output.

---

## 12. Scenario A: Testing Plugin 3.5.5 Without Editing the POM Yet

Keep Maven core, JDK, and source constant. Use the exact same launcher. If you did not install the Wrapper, replace `./mvnw` with `mvn` **in every command**.

Re-run baseline through the Wrapper:

~~~bash
./mvnw -B -ntp clean verify
~~~

Then run the candidate using a Maven user property:

~~~bash
./mvnw -B -ntp "-Dsurefire.version=3.5.5" clean verify
~~~

In the POM, both Surefire and Failsafe reference `${surefire.version}`. CLI user properties take effect during model interpolation; **still verify** the plugin versions inside the effective POM and actual build logs. If your real POM hardcodes literal versions or overrides them in a parent/child, this flag may not swap the right plugin.

### 12.1. Checking Effective Versions

~~~bash
./mvnw "-Dsurefire.version=3.5.5" \
  org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom \
  -Doutput=target/effective-pom-candidate.xml
~~~

Open the file and verify:

~~~xml
<artifactId>maven-surefire-plugin</artifactId>
<version>3.5.5</version>
~~~

and:

~~~xml
<artifactId>maven-failsafe-plugin</artifactId>
<version>3.5.5</version>
~~~

These are **expected excerpts** in the effective POM, possibly alongside whitespace or other XML elements. Verify both, not merely Compiler/JUnit or the raw `pom.xml`.

### 12.2. Checking Actual Execution

In the candidate build log, look for:

~~~text
--- surefire:3.5.5:test (...) @ maven-upgrade-lab ---
--- failsafe:3.5.5:integration-test (...) @ maven-upgrade-lab ---
--- failsafe:3.5.5:verify (...) @ maven-upgrade-lab ---
~~~

This is an **illustrative log pattern**, not literal verbatim output. Having the version on the CLI is not enough if execution logs still show the old version.

### 12.3. Comparing Test Results

The candidate passes only when:

- **7** unit tests and **1** integration test run.
- Zero skipped tests.
- Zero test failures/errors.
- JAR smoke test prints `TOTAL=33.75`.
- Both plugin versions are genuinely 3.5.5.
- No unexplained new warnings or behavioral changes appear.

### 12.4. Why Pick 3.5.5 Instead of "Always Upgrading to the Latest"?

This is a **controlled** upgrade exercise from 3.5.4 → 3.5.5 to compare within one plugin family with easy rollback. Newer releases may exist by the time you do this lab. In real projects, pick **a target satisfying security/compatibility policies**, read release notes, and re-run all gates; do not assume 3.5.5 is the newest.

---

## 13. Finalizing the Plugin Upgrade in Source

Once the candidate passes and is reviewed, change **one line** in the POM:

~~~diff
-        <surefire.version>3.5.4</surefire.version>
+        <surefire.version>3.5.5</surefire.version>
~~~

Do not change `junit.jupiter.version`, Compiler/Jar, Maven core, or application code in this PR.

Inspect the diff:

~~~bash
git diff --check
git diff -- pom.xml
~~~

Run **without any CLI override** to prove the updated source POM carries the version itself:

~~~bash
./mvnw -B -ntp clean verify
java -jar target/maven-upgrade-lab-1.0.0.jar
~~~

Check unit/IT/XML/effective POM outputs as before. If using Maven Wrapper and Git, stage/commit only the reviewed files; never commit `target` or local repositories/caches.

### 13.1. Sample Baseline/Candidate Report

| Criterion | Before | After | Verdict |
| --- | --- | --- | --- |
| Maven core | 3.9.12 | 3.9.12 | Unchanged |
| Maven JVM JDK | 17, same vendor | 17, same vendor | Unchanged |
| Compiler Plugin | 3.14.1 | 3.14.1 | Unchanged |
| Surefire Plugin | 3.5.4 | 3.5.5 | Intentionally changed |
| Failsafe Plugin | 3.5.4 | 3.5.5 | Changed in same family |
| JUnit Jupiter | 5.11.4 | 5.11.4 | Unchanged |
| Unit tests | 7/0 fail | 7/0 fail | PASS if measured |
| Integration tests | 1/0 fail | 1/0 fail | PASS if measured |
| App stdout | `TOTAL=33.75` | `TOTAL=33.75` | PASS if measured |

**This is the fixture's expected table, not measured CI results.** When actual data differs, record actual numbers and flag failures/warnings accordingly.

---

## 14. Scenario B: Upgrading Maven Wrapper 3.9.12 → 3.9.16

**Start from a separate baseline or branch**, keeping Surefire/Failsafe versions constant. If you already completed A, you can use approved baseline A and **change only** Maven core; state the scope difference clearly instead of mixing both changes and calling it a single-variable test.

Maven 3.9.16 is an official release in the 3.9.x line. Maven Wrapper Plugin updates scripts/properties to that Maven version:

~~~bash
mvn -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper \
  "-Dmaven=3.9.16" \
  "-Dtype=only-script"
~~~

If your system has specific requirements for checksums or Wrapper type, follow that policy. Never overwrite a production repo's Wrapper before approval.

Next:

~~~bash
./mvnw -version
./mvnw -B -ntp clean verify
java -jar target/maven-upgrade-lab-1.0.0.jar
~~~

`./mvnw -version` must print Maven **3.9.16**. Otherwise roll back and debug the launcher instead of reporting "Maven core upgraded."

### 14.1. What Must Not Change Simultaneously

- JDK major/vendor.
- Test plugin versions.
- Parent POM and dependencies.
- Build extensions / core extensions.
- Java source or Surefire test includes.
- Enforcer policy.

If compatibility requires changing another component, split it into a **second change with its own rationale**, document the dependency/risk, and establish a fresh baseline.

### 14.2. Startup Time and Memory Usage Can Shift

A Maven core release can change Resolver, classloading, or plugin validation behavior. Faster/slower build times or download changes are not automatically functional regressions; measure warm-cache vs. cold-cache in controlled environments. Never compare an empty-repo run against a warm-cache run and declare the new version faster or slower.

### 14.3. Comparing Output JAR Hashes Carefully

Two JARs can differ byte-for-byte due to timestamps/metadata even when class behavior is identical. Check:

~~~bash
jar tf target/maven-upgrade-lab-1.0.0.jar
java -jar target/maven-upgrade-lab-1.0.0.jar
~~~

If **byte-identical/reproducible builds** are required, pin timestamps and plugin packaging inputs, then check hashes with `sha256sum` or an equivalent tool. The baseline lab requires **behavior + tests + manifest/classfile**; matching full JAR hashes are not required unless reproducibility is configured.

---

## 15. Extension: Trying Maven 4 Release Candidate on a Separate Branch

Apache Maven guides migrations in phases:

1. **Prepare:** keep the build green on current Maven 3 and upgrade plugins to Maven 3–compatible releases.
2. **Test:** test Maven 4 on JDK 17+ alongside, fixing minimal compatibility issues.
3. **Migrate:** only afterward consider Maven 4–specific features like POM model 4.1.0.

At the reference date of November 2026, Maven 4.0.0-rc-7 has been released, **not yet GA**; Maven 3.9.16 remains the stable baseline example in this lab. Always check the Apache Maven Releases page if working on a later date.

### 15.1. Why Does the Sample POM Fail on Maven 4?

The POM intentionally specifies:

~~~xml
<requireMavenVersion>
    <version>[3.9,4.0)</version>
</requireMavenVersion>
~~~

This range blocks Maven 4. To evaluate the RC, create an **experimental branch** and update the rule intentionally; never pass `-Denforcer.skip=true` and claim production compatibility.

### 15.2. What to Check Before Maven 4

- Maven 4 running on Java 17+.
- Maven 4 core/repository/plugin API compatibility.
- Compiler, Surefire/Failsafe, Jar, Resources, Clean, and Enforcer requirements.
- Core extensions in `.mvn/extensions.xml` and extensions injected from Maven home.
- Build extensions in POM or plugins with `<extensions>true</extensions>`.
- Parent/child POM inheritance, profiles, and dependency management.
- Plugin misconfigurations: duplicate plugin declarations, removed properties, or legacy lifecycle phase bindings.
- Changed install/deploy defaults, especially `installAtEnd`/`deployAtEnd` per the migration guide.
- POM `modelVersion 4.1.0` is not required right away to test Maven 4 on a 4.0.0 project model; adopt it only when Maven 4–specific features are needed.
- Full reactor, site/reporting, custom plugin goals, and staging deploy rather than just `mvn test`.

**Never put an RC directly on release CI** without team approval; use a separate sandbox/matrix. Maven 4 may require newer plugin versions when 3.x plugins are incompatible; address each plugin via its release notes.

---

## 16. Automation: Reading XML Test Reports to Verify Exact Counts

With Maven Surefire/Failsafe, default outputs are written to:

~~~text
target/surefire-reports/TEST-*.xml
target/failsafe-reports/TEST-*.xml
~~~

When you have multiple test classes or modules, do not just grep a single line. Python 3's standard library can aggregate tests/failures/errors/skipped.

Optional extra file `tools/verify_reports.py`:

~~~python
#!/usr/bin/env python3
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


def count_reports(folder):
    paths = sorted(Path(folder).glob("TEST-*.xml"))
    summary = {
        "suites": 0,
        "tests": 0,
        "failures": 0,
        "errors": 0,
        "skipped": 0,
    }

    for path in paths:
        root = ET.parse(path).getroot()
        suites = [root] if root.tag == "testsuite" else list(
            root.findall("testsuite")
        )
        for suite in suites:
            summary["suites"] += 1
            for key in ("tests", "failures", "errors", "skipped"):
                summary[key] += int(suite.get(key, "0"))

    return summary


def main():
    unit = count_reports("target/surefire-reports")
    integration = count_reports("target/failsafe-reports")

    print(
        "UNIT tests={tests} failures={failures} "
        "errors={errors} skipped={skipped}".format(**unit)
    )
    print(
        "IT tests={tests} failures={failures} "
        "errors={errors} skipped={skipped}".format(**integration)
    )

    ok = (
        unit["tests"] == 7
        and integration["tests"] == 1
        and unit["suites"] >= 1
        and integration["suites"] >= 1
        and all(
            values[k] == 0
            for values in (unit, integration)
            for k in ("failures", "errors", "skipped")
        )
    )

    print("REPORT_GATE=" + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
~~~

### 16.1. Running the Python Report Gate

First run `clean verify`. Then:

~~~bash
python3 tools/verify_reports.py
~~~

When the fixture runs cleanly, **exact stdout of the script** (from the seven unit tests and one IT reports):

~~~text
UNIT tests=7 failures=0 errors=0 skipped=0
IT tests=1 failures=0 errors=0 skipped=0
REPORT_GATE=PASS
~~~

This is a **conditional expectation**, valid only when XML reports correspond to the sample code. If reports are missing or fail, the script exits with code 1.

### 16.2. Script Limitations

- Runs from the **project root** containing `target`, handling **one module only**.
- Does not distinguish retries/flaky tests in certain Surefire report formats; check provider/report metadata when tracking retry history.
- Does not prove by itself which plugin version ran; read build logs and effective POM.
- If fork/test report schemas are customized, XML root/attributes can differ; adjust the parser.
- Does not invoke Maven; run it **after** a passing `clean verify` or after a failure to gather evidence.
- Does not check dependency/advisory metadata or artifact hashes.

A CI quality gate should combine **Maven exit code + report gate + smoke test + version evidence**, rather than relying on one metric alone.

---

## 17. GitHub Actions Compatibility Matrix

This is an **optional** workflow requiring Maven Wrapper already generated and committed in the repository. It tests JDK 17 and JDK 21 against both baseline and target plugin versions while keeping the Maven Wrapper distribution identical across the matrix.

File `.github/workflows/maven-upgrade-compatibility.yml`:

~~~yaml
name: Maven upgrade compatibility

on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  compatibility:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        java: ['17', '21']
        test-plugin: ['3.5.4', '3.5.5']

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: ${{ matrix.java }}
          cache: maven

      - name: Maven and Java runtime
        run: |
          chmod +x mvnw
          ./mvnw -version
          java -version

      - name: Build and test
        run: >
          ./mvnw -B -ntp
          "-Dsurefire.version=${{ matrix.test-plugin }}"
          clean verify

      - name: Verify packaged JAR
        run: |
          java -jar target/maven-upgrade-lab-1.0.0.jar
          jar tf target/maven-upgrade-lab-1.0.0.jar

      - name: Verify test report counts
        run: |
          python3 tools/verify_reports.py

      - name: Upload test evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: reports-jdk${{ matrix.java }}-plugin-${{ matrix.test-plugin }}
          path: |
            target/surefire-reports/
            target/failsafe-reports/
          if-no-files-found: warn
~~~

### 17.1. Requirements for the Workflow to Actually Run

- Commit `tools/verify_reports.py` (Section 16) and the Maven Wrapper scripts to Git **first**.
- `mvnw` must be executable on Linux, or `chmod +x` as shown in the workflow.
- Action versions in the YAML are **major-pinned examples**; verify against your org's security/update policy and pin commit SHAs if required.
- GitHub runners need Python 3 (GitHub-hosted Ubuntu includes it); custom runners must have it installed/checked.
- The matrix spawns **4 jobs**. Do not infer every OS is compatible since the sample runs only on Ubuntu. Add Windows/macOS runners if those OSes are supported targets.
- `java-version` installs the JDK for the job; Maven Wrapper must still be checked via `./mvnw -version`.
- `test-plugin` matrix variable sets the test-runner family version, not JUnit Jupiter's version.
- If a candidate fails only on JDK 21, save logs and class-origin/JDK details to isolate plugin vs. JDK regressions.
- Never auto-merge a PR solely because the matrix is green; verify requirements and reviewer approval.

### 17.2. Checking Exact JAR Stdout in CI

The sample workflow calls `java -jar` yet **does not assert stdout directly**. For a hard gate, add a Python 3 step:

~~~yaml
- name: Assert application stdout
  run: |
    python3 -c "import subprocess; p=subprocess.run(['java','-jar','target/maven-upgrade-lab-1.0.0.jar'],capture_output=True,text=True,check=True); assert p.stdout=='TOTAL=33.75\n', repr(p.stdout)"
~~~

The Python one-liner checks the literal newline escape in the string; on GitHub Ubuntu, shell quoting preserves it. On Windows CI, adjust for shell quoting and CRLF line endings. Our `AppIT` test already checks stdout and exit code, yet checking outside Maven catches extra packaging/launcher issues.

### 17.3. Never Compare Two CI Jobs Whose Variables Differ

When the matrix tests JDK 17 and JDK 21, never compare durations/timestamps and blame the plugin version. Compare **identical Java version, identical OS, identical Maven Wrapper, and identical source** between baseline 3.5.4 and target 3.5.5.

---

## 18. Risk Register and Compatibility Matrix Deliverable

The table below is a **planning template**, not results from executed tests.

| Component | Current | Target | Risk | Required tests |
| --- | --- | --- | --- | --- |
| Maven core | 3.9.12 | 3.9.16 (B) | Resolver/classloading/plugin validation | Full verify, plugin goals |
| Surefire | 3.5.4 | 3.5.5 (A) | JUnit provider, forked JVM, test discovery | 7 unit tests |
| Failsafe | 3.5.4 | 3.5.5 (A) | Integration-test/verify phases | 1 packaged-JAR IT |
| Compiler | 3.14.1 | unchanged | JDK release, annotation processors | Compile, `javap` major 61 |
| JAR | 3.4.2 | unchanged | Manifest/executable layout | `java -jar` |
| JUnit Jupiter | 5.11.4 | unchanged | Engine compatibility with provider | Test reports |
| Enforcer | 3.6.3 | unchanged | Maven/JDK version policy | Version gate |
| Core extensions | none in demo | unchanged | Bootstrap/API compatibility | Inspect config/startup |
| JDK Maven | 17+ measured | unchanged | Binary/plugin minimum JDK | `mvn -version` |
| Maven 4 RC | not in main lab | sandbox only | Compatibility, POM model, lifecycle | Dedicated matrix |

### 18.1. Adding Real Measurement Data

In enterprise projects, record:

~~~text
repo:
source commit:
module:
baseline job URL:
candidate job URL:
profiles/CI environment:
Maven launcher + version:
Maven JVM JDK vendor/major/patch:
target bytecode release:
plugin coordinates before/after:
resolved plugin artifact:
unit tests count/failures:
integration tests count/failures:
application stdout:
artifact name/size/hash:
exception/warnings:
approval decision:
rollback commit/tag:
~~~

Never leave these placeholders in a final report: replace them with measured values or explicitly mark `unverified`.

### 18.2. Missing Evidence Pitfalls

If a Maven build failed before Surefire ran, leftover test-count reports from an earlier build in `target` are **invalid**. Run `clean verify` before every comparison, or isolate output directories, and verify report timestamps/CI artifacts match the run.

If tests show `Skipped: 7`, some setups may still emit `BUILD SUCCESS`. The gate requires skipped = 0 to prove the full suite ran, unless product policy maintains an approved exclusion list.

---

## 19. Common Errors After an Upgrade

### 19.1. Plugin Incompatible with Maven Core

Symptoms:

~~~text
PluginContainerException
NoSuchMethodError: org.apache.maven....
A required class was missing while executing ...
~~~

Check plugin GAV/version, Maven core version, JVM version, `mvn -e -X` plugin realm, and minimum requirements. If an older plugin uses Maven 2 APIs or Maven internals, upgrading core may require upgrading the plugin. **Never** fix this by dumping random Maven core JARs into project dependencies.

### 19.2. Maven Plugin Requires a Newer JDK

~~~text
UnsupportedClassVersionError
~~~

This occurs when the Maven JVM runs JDK 17 while a plugin was compiled targeting JDK 21; setting `maven.compiler.release=17` **does not** help the JVM loading the plugin. Update Maven's JVM or pick a compatible plugin version per policy.

### 19.3. Unit Tests "Disappear"

A plugin version/provider/config change can affect test discovery:

- Test class does not match default patterns.
- Jupiter engine missing from test dependencies.
- `-DskipTests`/`-Dmaven.test.skip=true` passed by CI.
- `-Dtest`/`-Dit.test` restricts test selection.
- Changed test include/exclude patterns.
- Provider selected JUnit 4/Vintage/TestNG unexpectedly.
- Forking or module path causes test classloading issues.

Never treat `BUILD SUCCESS` as proof all tests ran. Check XML reports and exact test counts.

### 19.4. Failsafe `integration-test` Passes Yet `verify` Fails

Failsafe intentionally separates `integration-test` and `verify`. When an IT fails, it defers final failure status until `verify`. Always run `mvn verify` to obtain the true result instead of stopping at `integration-test`.

### 19.5. JUnit Provider Fails to Load

Example:

~~~text
TestEngine with ID 'junit-jupiter' failed to discover tests
java.lang.NoClassDefFoundError: ...
~~~

Check the JUnit Jupiter engine/test graph, Surefire provider version, Java module path/forking flags, and plugin realm. `mvn dependency:tree` helps with test dependencies; `mvn -X` and plugin docs help with provider/plugin realms.

### 19.6. New Artifact Missing `Main-Class`

~~~text
no main manifest attribute, in ...jar
~~~

Check JAR Plugin configuration and the real manifest:

~~~bash
jar xf target/maven-upgrade-lab-1.0.0.jar META-INF/MANIFEST.MF
~~~

Inspect `META-INF/MANIFEST.MF`; note this extracts the file into your working directory, so run it in a scratch folder to keep Git clean. Alternatively use `unzip -p` if available. The `AppIT` test catches unlaunchable JARs.

### 19.7. Changed API Behavior or Classfile Version

If program stdout changes without tests catching it, add regression tests for the contract. If bytecode major > 61, the target release may have changed; check Compiler Plugin's effective configuration and JDK toolchain.

### 19.8. Network/Repository/SSL

~~~text
PluginResolutionException
Could not transfer artifact ...
PKIX path building failed
429 Too Many Requests
~~~

These are resolver/mirror/network/credential failures, **not** plugin code incompatibilities. Never wipe all of `~/.m2/repository` or bounce plugin versions repeatedly when the cause is rate limiting or networking. Log the exact error and use trusted repository mirrors/credentials per policy.

### 19.9. Windows vs. Unix

- Unix Wrapper uses `./mvnw`; Windows uses `mvnw.cmd`.
- Shell quoting for `-Dsurefire.version=...` differs, so examples quote the entire `-D` argument.
- `java.exe` path is selected dynamically in `AppIT`.
- Local Maven repository paths differ; never hardcode `~/.m2` in Java code.
- Stdout newlines are OS-dependent; `AppIT` uses `strip()` to check logical content.

### 19.10. Flaky/Timeout Tests After Upgrading a Plugin

Never treat a pass after retrying as proof of no regression. Re-run enough times to isolate flakiness; save run IDs, fork settings, thread counts, resource limits, and stack traces. In CI containers, CPU/RAM constraints can cause test timeouts rather than version incompatibility.

---

## 20. Rollback: Accurate and Fast

### 20.1. If Only Tested via CLI Override

No source changed. Drop `-Dsurefire.version=3.5.5` and re-run the baseline:

~~~bash
./mvnw -B -ntp clean verify
~~~

With a clean Git branch, verify:

~~~bash
git status --short
~~~

### 20.2. If POM Was Edited Locally Before Merging

Inspect `git diff -- pom.xml`, then revert the property back to 3.5.4 **or** revert the upgrade commit. In team repositories, use `git revert <commit>` once merged instead of resetting or force-pushing shared history.

Never run `git reset --hard` on a workspace with unsaved work. Protect uncommitted changes per team guidelines.

### 20.3. If the Wrapper Was Updated

Revert the commit touching only wrapper scripts/properties, verify `./mvnw -version` returns to 3.9.12, and run a full verify. Do not edit text in properties alone and assume the cached distribution matches; launcher output is the final proof.

### 20.4. Never "Roll Back" by Skipping Tests

These commands are **not real rollbacks**:

~~~bash
mvn -DskipTests package
mvn -Dmaven.test.skip=true package
mvn -Denforcer.skip=true verify
~~~

They weaken quality gates and hide regressions. If an incident demands an operational mitigation, document scope and approval explicitly; never claim build compatibility was verified.

---

## 21. Comparing Both Scenarios Without Mixing Causes

| Exercise | Maven core | Surefire/Failsafe | Java/JUnit | Verification focus |
| --- | --- | --- | --- | --- |
| Baseline | 3.9.12 | 3.5.4 | JDK 17+, JUnit 5.11.4 | Reference behavior |
| Candidate A | 3.9.12 | 3.5.5 | Unchanged | Test-runner compatibility |
| Candidate B | 3.9.16 | 3.5.4 | Unchanged | Maven core compatibility |
| A+B after approval | 3.9.16 | 3.5.5 | Unchanged | Final integrated regression |
| Maven 4 RC sandbox | 4.0.0-rc-7 | Compatibility-dependent | JDK 17+ | Major migration exploration |

Do not alter the Enforcer range during A/B: both remain on Maven 3.9.x. In the Maven 4 RC sandbox, the Enforcer rule must be adjusted on that branch. Never take a passing A+B run as proof that A **alone** or B **alone** had zero impact; single-variable comparisons require distinct baselines.

---

## 22. Graded Practice Exercises

### Exercise 1 — Building the Baseline

Create the exact five files in Sections 4–9. Run `mvn clean verify` and `java -jar`. Submit console Maven/JDK versions, XML reports, and JAR stdout. **Pass when 7 unit + 1 IT PASS and stdout is `TOTAL=33.75`.**

### Exercise 2 — Auditable Results

Create the pre-upgrade table: Maven version, Java vendor/version, plugin GAV/versions, JUnit, test counts, and JAR artifact. Mark anything unmeasured as `unverified`.

### Exercise 3 — Maven Wrapper

Install Wrapper 3.3.4 with `-Dmaven=3.9.12`, check `./mvnw -version`, and compare with `mvn -version`. Why must both plugin test runs use the same launcher?

### Exercise 4 — Plugin Override

Run `"-Dsurefire.version=3.5.5" clean verify` without editing the POM. From effective POM and execution logs, confirm both Surefire and Failsafe ran the new version.

### Exercise 5 — Test Count

Create `tools/verify_reports.py` and run it after the candidate build. Why does the script fail when Surefire tests are skipped even if Maven exits 0 under some configs?

### Exercise 6 — JAR Smoke Test

Run `java -jar`. Verify exit code 0 and exact stdout. Why is a green `mvn test` insufficient to prove packaged output runs?

### Exercise 7 — Minimal PR

Change only `surefire.version` from 3.5.4 to 3.5.5. Run `git diff --check`, verify JUnit/JDK weren't changed, and build without CLI overrides.

### Exercise 8 — Maven Core Upgrade

On a separate branch, upgrade Maven Wrapper 3.9.12→3.9.16 while keeping Surefire/Failsafe at 3.5.4. List the before–after evidence to compare.

### Exercise 9 — Bytecode

Use `javap -verbose` to locate classfile major 61. Why can Compiler `release=17` and Maven JVM JDK version differ?

### Exercise 10 — Test Discovery

Rename `CheckoutTest` to a class not matching Surefire's default includes (on a sandbox branch). How can a build silently drop tests? Which quality gate catches this?

### Exercise 11 — Integration-Test Phase

Run `mvn test` and then `mvn verify` separately. Which phase must run `AppIT`? Why does Failsafe need `verify`?

### Exercise 12 — Plugin/JDK Mismatch

Suppose a new plugin requires JDK 21 while Maven's JVM runs JDK 17. What can happen? Why isn't changing `maven.compiler.release` enough?

### Exercise 13 — Network Failure

A candidate run fails with `Could not transfer artifact` or HTTP 429. Should you conclude "plugin incompatible" from this error? What evidence should you record?

### Exercise 14 — CI Matrix

Create a matrix of JDK 17/21 × Surefire 3.5.4/3.5.5. How many jobs run, and why is comparing within the same JDK/OS needed to isolate plugin effects?

### Exercise 15 — Failure Injection

In a test sandbox, temporarily change the expected discount 33.75 to 33.74, run `verify`, and confirm the gate fails. Revert the test and re-run. Never merge failure-inducing changes.

### Exercise 16 — Extension Inventory

Audit `.mvn/extensions.xml`, `build/extensions`, and plugins with `extensions=true` in a real project. Why can a core extension fail right before Surefire during a major Maven upgrade?

### Exercise 17 — Maven 4 RC

Read the migration guide and list JDK 17 prerequisites, plugin compatibility, Enforcer range, and model/lifecycle changes. Why should RC experiments stay on a separate branch/matrix?

### Exercise 18 — Artifact Comparison

Compare JAR entries, manifest, classfile versions, and stdout. Why does a differing SHA-256 between two JARs not prove a behavioral regression when builds are not configured for reproducibility?

### Exercise 19 — Rollback

Describe how to roll back a CLI override, a POM property edit, and a Wrapper commit. Why is `-DskipTests` not a rollback?

### Exercise 20 — GO / NO-GO

Write a report with before/after Maven, JDK, Surefire/Failsafe, test counts, stdout, CI matrix, open risks, approvers, and rollback commit. Never mark PASS for unexecuted jobs.

---

## 23. Final Checklist Before Approving an Upgrade

- [ ] Current and target versions, release notes, and minimum Maven/JDK requirements identified.
- [ ] Scope locked to one change or one consistent plugin family.
- [ ] Baseline saved with commit, Maven/JDK, profiles, modules, and CI config.
- [ ] Maven Wrapper/CLI runs the exact version recorded in the report.
- [ ] Parent/`pluginManagement`/profiles do not unexpectedly override versions.
- [ ] Effective POM and execution logs confirm target Surefire/Failsafe versions.
- [ ] `clean verify` runs without skipping tests and exits 0.
- [ ] Real Surefire XML shows 7 unit tests, 0 fail/error/skipped.
- [ ] Real Failsafe XML shows 1 integration test, 0 fail/error/skipped.
- [ ] `AppIT` actually launches the packaged JAR rather than mocking `main`.
- [ ] `java -jar` stdout is `TOTAL=33.75`.
- [ ] `javap` confirms the expected target classfile (Java 17 if contracted).
- [ ] Compiler, Jar, JUnit, and runtime inputs stay constant when testing A.
- [ ] Test plugin versions stay constant when testing Maven core B.
- [ ] Required CI jobs pass; flaky tests/timeouts investigated.
- [ ] Build/core extensions and custom plugins audited for compatibility.
- [ ] Did not push a Maven 4 preview onto production builds.
- [ ] Never used `skipTests`, `maven.test.skip`, or Enforcer skip to hide errors.
- [ ] Never treated network/HTTP 429 failures as proof of incompatibility.
- [ ] Kept credentials/private settings out of public artifacts.
- [ ] Git diff matches scope; commit/PR reviewed with a rollback plan.
- [ ] GO / NO-GO decision based on **actual evidence**, never illustrative examples.

**Conclusion:** Upgrading Maven or a plugin changes the **build tooling**, yet quality is judged by **actual product outputs and behavior**. The safe process is *baseline → pick one variable → test candidate → confirm real versions → run unit/IT/package/smoke tests → CI compatibility matrix → review/rollback*. This lab lets you prove the Surefire/Failsafe 3.5.4→3.5.5 and Maven Wrapper 3.9.12→3.9.16 upgrades **independently**, before attempting any larger migration.

## 24. Official Reference Documentation

- [Apache Maven — Starting with Maven 4](https://maven.apache.org/guides/mini/guide-migration-to-mvn4): prepare/test/migrate, JDK 17, plugin versions, lifecycle differences, and optional model 4.1.0.
- [Apache Maven — Maven Release History](https://maven.apache.org/docs/history): Maven 3.9.12, 3.9.16, Maven 4 RC releases.
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/wrapper/): Maven Wrapper distributions, scripts, and `./mvnw` usage.
- [Apache Maven Wrapper Plugin — wrapper:wrapper](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/wrapper-mojo.html): `-Dmaven`, `-Dtype=only-script`, distribution checksum properties.
- [Apache Maven Surefire Plugin 3.5.5 — Plugin Details](https://maven.apache.org/surefire-archives/surefire-3.5.5/maven-surefire-plugin/plugin-info.html): minimum Maven/JDK, plugin goals.
- [Apache Maven Surefire Plugin — Introduction](https://maven.apache.org/surefire/maven-surefire-plugin/): JUnit unit tests and report locations.
- [Apache Maven Surefire — Using JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html): provider/engine requirements.
- [Apache Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/): `integration-test`/`verify` goals and reports.
- [Apache Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/): release target/toolchains.
- [Apache Maven JAR Plugin](https://maven.apache.org/plugins/maven-jar-plugin/): manifest/executable JAR.
- [Apache Maven Enforcer — requireMavenVersion](https://maven.apache.org/enforcer/enforcer-rules/requireMavenVersion.html): Maven range checks.
- [Apache Maven Enforcer — requireJavaVersion](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html): JDK requirement rule.
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): effective plugin versions and inheritance.
- [MojoHaus Versions Maven Plugin — display-plugin-updates](https://www.mojohaus.org/versions/versions-maven-plugin/display-plugin-updates-mojo.html): discovering candidate plugin versions without auto-upgrading.
- [Apache Maven — Guide to Maven Classloading](https://maven.apache.org/guides/mini/guide-maven-classloading.html): plugin realms/project classpath/extension impacts.
