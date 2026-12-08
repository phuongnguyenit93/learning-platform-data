# Distinguishing Build Verification from Test Content Design

## 1. What Does a Maven Quality Gate Check — and What Does It Miss?

A Java project can receive `BUILD SUCCESS` from `mvn verify` while still miscalculating fees, missing edge cases, or corrupting data in production. This paradox arises when we conflate two distinct activities:

- **Build verification (quality gate):** confirms that a **predefined** set of rules executed without violations. Rules might include clean compilation, passing unit/integration tests, zero unintended skipped tests, meeting coverage thresholds, valid JDK settings, dependency policy compliance, or security scans completing.
- **Test content design (test design):** decides **what must be verified**, what the right outcome is, which input data represents requirements, which boundary/error/risk scenarios are mandatory, and what evidence proves the application satisfies its business contract.

**A build gate is the execution engine and rule evaluator; test design is the craft of choosing meaningful criteria and scenarios.** Neither replaces the other.

```text
Business requirements and risks
            |
            v
Design scenarios, test data, expected results
            |
            v
Write test code (JUnit, contract/IT/E2E, ...)
            |
            v
Maven lifecycle + plugins + quality rules
            |
            v
Test / coverage / static analysis / security reports
            |
            v
Quality gate: PASS / FAIL per criteria
            |
            v
Assess residual risk and release decision
```

A system can fall into four states:

| Test Content | Build Gate | Meaning |
| --- | --- | --- |
| Strong, reflects requirements and risks | Properly configured and fully executed | More trustworthy quality evidence; still does not prove zero defects |
| Weak, tests only happy paths | Green | **False green against quality expectations:** plugins worked, yet essential checks are missing |
| Strong | Not run or skipped/ignored | Tests have value, yet **cannot act as a blocking gate** |
| Weak | Overly rigid or flaky | Build stays red constantly without blocking the right risks |

Never write "thoroughly tested" merely because `mvn test` or `mvn verify` exited with `0`. You must know **which tests ran, which requirements they verify, which faulty assumptions they catch, and what gaps remain**.

## 2. Naming Each Type of Evidence Accurately

| Component | Question It Answers Well | Question It Cannot Answer Alone |
| --- | --- | --- |
| Java Compiler Plugin | Does source compile against target/release JDK? | Is the algorithm faithful to requirements? |
| Maven Surefire Plugin | Did unit tests discovered/executed in `test` pass? | Are enough business test cases present? |
| Maven Failsafe Plugin | Did integration tests configured in `integration-test`/`verify` pass? | Are all production/external environments compatible? |
| Maven Enforcer Plugin | Do Maven/JDK/dependency/version constraints satisfy rules? | Is business logic correct? |
| JaCoCo | Which instructions/branches actually ran inside an instrumented JVM? | Are assertions right, oracles independent, and requirements tested? |
| Checkstyle/PMD/SpotBugs | Were configured style/static analysis rules violated? | Is runtime behavior right across all scenarios? |
| Dependency/security scanning | Were known dependency/vulnerability issues flagged? | Are zero-day or business logic flaws absent? |
| JUnit assertions & IT contracts | Does actual output match test-defined expected results? | Were expected results derived accurately from specs? |
| Review / test design | Does the suite trace to risks, requirements, and boundaries? | Does not run or report itself without automation |
| CI pipeline | Did required jobs run on the exact commit/versions and pass? | Cannot ensure unwritten tests will be caught |

**Principle:** separate "the tool ran properly" from "we asked the right questions."

## 3. Maven Lifecycle: `test`, `package`, and `verify` Are Not Identical

For a `packaging=jar` Maven project:

```text
validate
  |
compile               -> compiler:compile
  |
test-compile          -> compiler:testCompile
  |
test                  -> surefire:test
  |
package               -> jar:jar
  |
pre-integration-test
  |
integration-test      -> failsafe:integration-test, if bound
  |
post-integration-test -> cleans test environment, if executions exist
  |
verify                -> failsafe:verify and checks, if bound
```

Key takeaways:

1. `mvn test` executes phases through `test`: compiling main/test sources and running **Surefire unit tests** in standard configurations.
2. `mvn package` passes through `test` before building the JAR: it runs unit tests, **without automatically including full Failsafe verification**.
3. `mvn verify` passes through `package`, then executes integration test phases and properly bound quality checks.
4. Failsafe does not run simply because `*IT.java` exists in `src/test/java`: plugin executions must be declared.
5. Failsafe is designed to report test failures at `verify`, allowing `post-integration-test` cleanup to run after integration tests. **Never treat `mvn integration-test` alone as the final quality gate.**
6. `verify` does not inspect quality beyond configured contents and plugin executions. A project with zero tests or rules can still finish with `BUILD SUCCESS`.

### "Red Maven Build" Does Not Immediately Tell You Where It Broke

- `compile` fails: syntax, type, import, or API-level error.
- `test` fails: Surefire assertion failure, exception, or fork failure.
- `package` fails: JAR/WAR/manifest/shading plugin error.
- `integration-test`/`verify` fails: Failsafe tests, cleanup, or quality checker failed.
- `enforcer:enforce` fails: environment or dependency rule violated.
- `jacoco:check` fails: coverage metric fell below threshold.
- Build infrastructure fails: repo timeout, Docker unavailable, credentials, cache/quota.

All yield nonzero exit codes, yet **each demands a different fix**. Never tweak a test assertion when the real failure is an unreachable Maven repository.

## 4. Test Design Starts from Requirements, Not from Plugins

A sound workflow typically follows:

1. Gather **requirements / acceptance criteria**: what must the application do and what must it reject?
2. Partition **test layers**: unit, integration, API/contract, end-to-end, security/performance as appropriate.
3. Define **test oracles**: what is the true expected value, and which independent spec/rule defines it?
4. Select **risk-based test data**: happy paths, invalid inputs, equivalence classes, boundaries, states, sequences, concurrency, and failure recovery.
5. Write isolated, deterministic tests with exact assertions and clear diagnostics.
6. Integrate tests into the Maven lifecycle via the right plugins/phases so build gates execute them and block regressions.
7. Review reports and coverage/mutation data where helpful, maintaining tests as requirements evolve.

**The oracle is the decisive differentiator:** `assertEquals(actual, actual)` always passes yet proves nothing. A test checking only "non-null" cannot verify a fee calculation or discount rule.

### Example of a Weak Test That Always Stays Green

```java
// Counter-example illustration, NOT a replacement for real tests.
@Test
void canCallMethod() {
    long actual = PriceRule.payableCents(10_000, true);
    assertTrue(actual >= 0);
}
```

If the right rule requires `9_000` while buggy code returns `10_000`, this test **still passes**. Maven Surefire cannot infer an expected value you never specified.

A stronger test:

```java
@Test
void memberGetsTenPercentDiscountAtThreshold() {
    assertEquals(9_000, PriceRule.payableCents(10_000, true));
}
```

Here `9_000` comes directly from **the business requirement**, not copied from the implementation formula.

## 5. Example Problem: Final Price Rule in Cents

Let us design a small requirement to observe the gap between build verification and test design.

**Business contract:**

- `subtotalCents` is a non-negative `long` integer in **cents** (or smallest currency unit).
- If **non-member**: no discount.
- If **member** and `subtotalCents < 10_000`: no discount.
- If **member** and `subtotalCents >= 10_000`: **10% off the pre-discount subtotal**.
- Discount is **rounded down to whole cents**: `discount = subtotalCents / 10` using integer division.
- Final price `payableCents = subtotalCents - discount`.
- Negative input: throw `IllegalArgumentException`, never silently clamp to 0.

**This is a hypothetical rule for teaching**, not representative of real-world taxes or discounts. Real financial systems require explicit rules for rounding, taxes, refunds, currencies, and caps.

### Equivalence Partitioning and Boundary Values

| Scenario | Input `(subtotal, member)` | Expected |
| --- | --- | --- |
| Zero amount | `(0, false)` | `0` |
| One cent below threshold, member | `(9_999, true)` | `9_999` |
| Exact threshold, member | `(10_000, true)` | `9_000` |
| One cent above threshold, member | `(10_001, true)` | `9_001` |
| Non-member at threshold | `(10_000, false)` | `10_000` |
| Member above threshold | `(20_000, true)` | `18_000` |
| Integer division check | `(17_777, true)` | `16_000` |
| Negative input | `(-1, true)` | Throws `IllegalArgumentException` |

**Why `17_777 -> 16_000`?** `17_777 / 10` (integer division) equals `1_777`; `17_777 - 1_777 = 16_000`. Using `double` with different rounding rules could yield another number.

Scenarios are derived from **the contract**, not chosen merely to hit more lines. `9_999`, `10_000`, and `10_001` distinguish `>` bugs from `>=`.

### An Often-Forgotten Requirement

If the requirement states "negative numbers are rejected," `payableCents(-1, true)` must expect an **exception**, not a numeric value. Plugins never know you need an exception test; the test designer must write it.

## 6. Java 17 Project Structure and Complete POM

The example is a single Maven module featuring:

- Unit tests for `PriceRule` run by **Surefire** at `test`.
- Integration-style tests running the **packaged JAR** in a Java subprocess via **Failsafe** after `package`, evaluated at `verify`.
- **Maven Enforcer** checking Maven/JDK build constraints.
- **JaCoCo** generating coverage reports without assuming high coverage implies good assertions.
- `failIfNoTests=true` so CI does not stay green if zero matching tests run.
- **Java 17**, JUnit Jupiter 5.11.4, pinned plugin versions.

### File Structure

```text
quality-gates-demo/
├── pom.xml
└── src/
    ├── main/java/dev/lesson/quality/
    │   ├── PriceRule.java
    │   └── QuoteCli.java
    └── test/java/dev/lesson/quality/
        ├── PriceRuleTest.java
        └── QuoteCliIT.java
```

No internet is needed to **run the application**, though the initial build needs dependencies/plugins in the local cache or an accessible repository.

### Complete `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>quality-gates-demo</artifactId>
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
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.5.0</version>
                <executions>
                    <execution>
                        <id>require-build-environment</id>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.8,4)</version>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>dev.lesson.quality.QuoteCli</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <demo.jar>${project.build.directory}/${project.build.finalName}.jar</demo.jar>
                    </systemPropertyVariables>
                </configuration>
                <executions>
                    <execution>
                        <id>verify-executable-artifact</id>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.jacoco</groupId>
                <artifactId>jacoco-maven-plugin</artifactId>
                <version>0.8.13</version>
                <executions>
                    <execution>
                        <id>prepare-coverage-agent</id>
                        <goals>
                            <goal>prepare-agent</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>generate-coverage-report</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>report</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

**Why does this POM exemplify both activities?**

- `enforcer:enforce` verifies the build environment, **not** discount rules.
- Compiler verifies Java 17 syntax/types, **without** knowing whether `payableCents` returns right answers.
- `surefire:test` executes the tests written for `PriceRule`.
- `failsafe:integration-test` executes `*IT` tests verifying the **actual packaged JAR** runs according to contract.
- `failsafe:verify` evaluates IT results after the `integration-test` phase.
- `failIfNoTests=true` catches missing test suites at each stage. When adding test-free modules to a reactor, tailor the policy rather than copying blindly.
- `jacoco:prepare-agent` injects the Java agent into test JVMs via plugin `argLine` by default; `jacoco:report` emits coverage reports at `verify`.
- The POM does **not yet configure a `jacoco:check` threshold**, because you should observe baseline coverage data/scope before imposing thresholds; a later section shows how to configure that gate.

**Scope limitation:** Maven plugins are pinned for demo compatibility. A given plugin version can behave slightly differently across JDKs, local repositories, and test providers; always verify against actual logs and reports.

## 7. Production Code: `PriceRule.java`

Create `src/main/java/dev/lesson/quality/PriceRule.java`:

```java
package dev.lesson.quality;

public final class PriceRule {

    private PriceRule() {
    }

    public static long payableCents(long subtotalCents, boolean member) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("subtotalCents must be non-negative");
        }

        if (!member || subtotalCents < 10_000) {
            return subtotalCents;
        }

        long discount = subtotalCents / 10;
        return subtotalCents - discount;
    }
}
```

This implementation matches the contract in Section 5:

- No floating-point currency math.
- Members receive 10% off only at `10_000` or higher.
- Discount uses integer division, truncating fractional cents.
- Negative inputs are explicitly rejected.
- **Pure** function: no database, clock, randomness, or network, ideal for unit tests.

### Why `long` Instead of `double`?

Money should be represented in smallest units or a dedicated decimal type; `double` introduces binary floating-point representation errors. In this simple example, `long` cents provide exact expected values and clean boundary testing. Production systems must also account for overflow, currency precision, and tax rules; for unsafe additions/multiplications, consider `Math.addExact`/`Math.multiplyExact` or `BigDecimal`.

## 8. Entry Point to Test JAR Runtime: `QuoteCli.java`

Create `src/main/java/dev/lesson/quality/QuoteCli.java`:

```java
package dev.lesson.quality;

public final class QuoteCli {

    private QuoteCli() {
    }

    public static void main(String[] args) {
        if (args.length != 2
                || (!"true".equals(args[1]) && !"false".equals(args[1]))) {
            System.err.println("Usage: QuoteCli <subtotalCents> <true|false>");
            System.exit(2);
            return;
        }

        long subtotalCents = Long.parseLong(args[0]);
        boolean member = Boolean.parseBoolean(args[1]);

        System.out.println(
                "PAYABLE_CENTS=" + PriceRule.payableCents(subtotalCents, member)
        );
    }
}
```

`QuoteCli` is a **thin CLI wrapper** invoking `PriceRule` and printing the result. `maven-jar-plugin` in the POM sets `Main-Class: dev.lesson.quality.QuoteCli`, so the JAR executes via `java -jar` with no dependencies outside the JDK.

**Declared demo limits:** non-numeric `subtotalCents` throws `NumberFormatException` and negative inputs throw `IllegalArgumentException`; this code illustrates build/test contracts rather than a production CLI with standardized error codes for every case. Production test design should specify expected behavior for malformed numbers, overflow, usage messages, and exit codes.

Running properly:

```bash
java -jar target/quality-gates-demo-1.0.0.jar 10000 true
```

**Exact single stdout line printed on success:**

```text
PAYABLE_CENTS=9000
```

Java `println` appends the platform newline. The line content is exact; extra output or stack traces appear only on runtime errors.

## 9. Unit Tests: Designing Proper Boundaries and Negative Cases

Create `src/test/java/dev/lesson/quality/PriceRuleTest.java`:

```java
package dev.lesson.quality;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class PriceRuleTest {

    @ParameterizedTest
    @CsvSource({
        "0, false, 0",
        "9999, true, 9999",
        "10000, true, 9000",
        "10001, true, 9001",
        "10000, false, 10000",
        "20000, true, 18000",
        "17777, true, 16000"
    })
    void computesFinalAmount(long subtotalCents, boolean member, long expected) {
        assertEquals(expected, PriceRule.payableCents(subtotalCents, member));
    }

    @Test
    void rejectsNegativeSubtotal() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> PriceRule.payableCents(-1, true)
        );
        assertEquals("subtotalCents must be non-negative", error.getMessage());
    }
}
```

JUnit Jupiter `@ParameterizedTest` runs each `@CsvSource` row as an independent invocation. Here there are **7 parameterized invocations and 1 `@Test`**, totaling **8 unit test cases**.

**Why is this better test design than "assert non-null"?**

- Tests exact threshold `10_000` and **both adjacent sides** `9_999`/`10_001`.
- Covers both member and non-member branches.
- Verifies integer division with a value not divisible by 10.
- Verifies negative-input rejection and exception message.
- Expected values come **from the business contract** in Section 5 rather than duplicating production formulas to compute expected results.

A weaker approach:

```java
// Counter-example: expected computed using the implementation formula itself.
long subtotal = 17_777;
long expected = subtotal - subtotal / 10;
assertEquals(expected, PriceRule.payableCents(subtotal, true));
```

Results match, yet oracle independence is poor: if both implementation and test share the same misreading of the spec, both stay wrong while tests pass. Prefer storing **expected values verified by business/BA/QA** or computed from an independent model.

## 10. Integration Test: Verifying the Packaged Artifact After `package`

Unit tests in Section 9 prove `PriceRule` returns right answers in the test JVM. They do not prove the packaged JAR defines `Main-Class`, launches via `java -jar`, and handles CLI arguments properly. That is why we add an integration-style test.

Create `src/test/java/dev/lesson/quality/QuoteCliIT.java`:

```java
package dev.lesson.quality;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class QuoteCliIT {

    private record RunResult(int exitCode, String output) {
    }

    private RunResult executeJar(String... arguments) throws Exception {
        String executable = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("win") ? "java.exe" : "java";
        Path java = Path.of(System.getProperty("java.home"), "bin", executable);

        String jarFile = System.getProperty("demo.jar");
        assertNotNull(jarFile, "Failsafe must provide demo.jar");

        List<String> command = new ArrayList<>(
                List.of(java.toString(), "-jar", jarFile)
        );
        command.addAll(Arrays.asList(arguments));

        Process process = new ProcessBuilder(command)
                .redirectErrorStream(true)
                .start();

        boolean completed = process.waitFor(15, TimeUnit.SECONDS);
        if (!completed) {
            process.destroyForcibly();
        }
        assertTrue(completed, "The CLI process timed out");

        String output = new String(
                process.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8
        ).trim();

        return new RunResult(process.exitValue(), output);
    }

    @Test
    void executableJarUsesTheBusinessRule() throws Exception {
        RunResult result = executeJar("10000", "true");
        assertEquals(0, result.exitCode());
        assertEquals("PAYABLE_CENTS=9000", result.output());
    }

    @Test
    void rejectsAnInvalidMemberFlag() throws Exception {
        RunResult result = executeJar("10000", "maybe");
        assertEquals(2, result.exitCode());
        assertEquals(
                "Usage: QuoteCli <subtotalCents> <true|false>",
                result.output()
        );
    }
}
```

**Conditions and explanations:**

1. `QuoteCliIT` matches Failsafe's default `*IT.java` pattern. `PriceRuleTest` matches Surefire's `*Test.java` pattern. Both suites live under **`src/test/java`**, yet run in different lifecycle phases.
2. Failsafe `<demo.jar>${project.build.directory}/${project.build.finalName}.jar</demo.jar>` passes the post-`package` JAR path to the test JVM.
3. `ProcessBuilder` launches `java` from `java.home/bin` with `-jar`, testing **the actual packaged artifact**.
4. `redirectErrorStream(true)` merges stderr into stdout to simplify asserting the usage message. In production test runners emitting large logs, handle stream draining carefully to avoid deadlocks.
5. `waitFor(15, TimeUnit.SECONDS)` prevents indefinite hangs; tune timeouts per environment. If the process times out, the test fails.
6. The positive test verifies exit code `0` and `PAYABLE_CENTS=9000`.
7. The invalid member flag test verifies exit code `2` and the usage message, exercising an **error contract** unreachable from business unit tests alone.
8. The Java subprocess **does not automatically inherit the test JVM's JaCoCo javaagent**. Lines executed only inside the subprocess may be absent from the default JaCoCo report; that is a measurement boundary, **not evidence that the test failed to run**.

**Unit tests in `PriceRuleTest` verify business logic; `QuoteCliIT` verifies integration across JAR manifest, launcher, CLI argument parsing, exit codes, and output.** That separation is intentional, not merely naming files `Test` and `IT` for appearances.

## 11. Running Phases to Observe Quality Gates in Action

### 11.1. Checking the Toolchain

From `quality-gates-demo/`:

```bash
mvn -version
java -version
```

The POM requires Maven in `[3.8,4)` and Java `[17,)`. If either violates the rule, Enforcer stops the build right at the relevant phase. This is an **environment check**, not business-logic testing.

### 11.2. Running Unit Tests

```bash
mvn -B -ntp clean test
```

When Maven resolves dependencies/plugins cleanly:

- Compiler compiles classes.
- Surefire runs **8 unit test invocations** from `PriceRuleTest`.
- `QuoteCliIT` is not run by Failsafe because execution stops at `test`.
- Build succeeds if all unit tests and build rules pass.

**Summary** (not verbatim Maven console output):

```text
Surefire: PriceRuleTest — 8 tests, 0 failures, 0 errors
Failsafe: not invoked at phase test
```

Surefire XML/text reports are written under:

```text
target/surefire-reports/
```

### 11.3. Running `package`

```bash
mvn -B -ntp clean package
```

`package` runs Surefire like `mvn test`, then Jar Plugin packages:

```text
target/quality-gates-demo-1.0.0.jar
```

Inspect entries:

```bash
jar tf target/quality-gates-demo-1.0.0.jar
```

Look for:

```text
META-INF/MANIFEST.MF
dev/lesson/quality/PriceRule.class
dev/lesson/quality/QuoteCli.class
```

Then run:

```bash
java -jar target/quality-gates-demo-1.0.0.jar 10000 true
```

**Program stdout line:**

```text
PAYABLE_CENTS=9000
```

`mvn package` **does not run `QuoteCliIT`** under this configuration; you must reach `integration-test`/`verify`.

### 11.4. Running Full `verify`

```bash
mvn -B -ntp clean verify
```

On success, logical expectations are:

```text
Enforcer: Maven/JDK requirements passed
Surefire: PriceRuleTest, 8 tests passed
Jar Plugin: quality-gates-demo-1.0.0.jar built
Failsafe integration-test: QuoteCliIT, 2 tests passed
Failsafe verify: integration tests verified
JaCoCo report: coverage files generated
BUILD SUCCESS
```

This is a **summary of expected outcomes**, not verbatim stdout or a guaranteed log order. Execution IDs, provider logs, file paths, and coverage numbers vary by plugin and environment.

Thus the demo executes **10 test invocations total**: 8 unit, 2 integration. Do not confuse 10 passing tests with 10 distinct business requirements: test invocation count does not equal requirement coverage.

Reports to inspect:

```text
target/surefire-reports/
target/failsafe-reports/
target/site/jacoco/index.html
target/site/jacoco/jacoco.xml
target/jacoco.exec
```

JaCoCo may omit XML if report format settings change; these paths reflect common plugin defaults. Because subprocess ITs run without the agent, CLI code coverage may look lower than what ITs actually exercised.

## 12. Injecting an Intentional Bug: Builds Do Not Know Expected Answers

Suppose a developer accidentally edits `PriceRule.java`:

```java
// Buggy line — illustrative only, DO NOT ship.
if (!member || subtotalCents <= 10_000) {
    return subtotalCents;
}
```

Using `<=` instead of `<` causes members **to get no discount at the exact 10,000 threshold**. Given `(10_000, true)`, the method returns `10_000` instead of `9_000`.

**If the test suite contained only the weak `assertTrue(actual >= 0)`**, Maven Surefire would stay green. With the exact assertion on the same buggy code:

```java
assertEquals(9_000, PriceRule.payableCents(10_000, true));
```

the unit test fails. Maven is not "smarter" in the second case; **test design supplied a sharper oracle**.

### Another Bug: Wrong Rounding Rule

If a developer computes:

```java
// Wrong relative to the lesson's integer-division rule:
long discount = Math.round(subtotalCents * 0.10);
```

on input `17_777`, `discount` rounds to `1_778` yielding `15_999`; the test expecting `16_000` catches the discrepancy. This also illustrates why floating-point and rounding rules must be specified explicitly.

**Do not commit buggy variants to Git.** This is a comparison experiment; if testing locally, revert production code after observing the test failure.

## 13. Avoiding "Green Build with Zero Tests"

Surefire has a `failIfNoTests` parameter; per documentation, it defaults to `false`. Thus a project can finish `mvn test` with **0 tests** when class names mismatch, test engine dependencies are missing, or test sources are absent.

In the demo POM, we set:

```xml
<configuration>
    <failIfNoTests>true</failIfNoTests>
</configuration>
```

for both Surefire and Failsafe. If a plugin finds no matching tests in its phase, the build fails instead of silently succeeding.

**Be careful in multi-module builds:** a `packaging=pom` parent may have no tests, a library may have only unit tests, or another module may have no ITs. Never copy `failIfNoTests=true` blindly into every module and treat build errors as business bugs. Scope rules to reactor architecture.

### Test Naming and Plugin Discovery

Typically:

- Surefire: `Test*.java`, `*Test.java`, `*Tests.java`, `*TestCase.java`.
- Failsafe: `IT*.java`, `*IT.java`, `*ITCase.java`.

Filenames do not validate test content. `PriceRuleTest` could hold 0 meaningful assertions and still count as executed tests. `QuoteCliIT` runs under Failsafe only when plugin executions are bound.

### Skip Flags Can Disable Gates

```bash
mvn verify -DskipTests=true -DskipITs=true
mvn verify -Dmaven.test.skip=true
mvn verify -Dmaven.test.failure.ignore=true
```

Never use these flags in mandatory quality gates without explicit policy:

- `skipTests` in Surefire skips running unit tests while still compiling test sources.
- `skipITs` targets Failsafe integration tests.
- `maven.test.skip` skips **test compilation** too via Compiler Plugin.
- `maven.test.failure.ignore` **does not turn failing tests into passes**, yet allows the build to continue despite failures.
- **Note Failsafe versions:** 3.5.x often honored `skipTests` via user property; starting in Failsafe 3.6.0, that binding changed. To explicitly skip ITs, use `skipITs`.

**A pipeline can print `BUILD SUCCESS` simply because everything was skipped.** CI reports must surface executed/skipped test counts and active flags, not just exit codes.

## 14. Coverage: Helpful, Yet Not Equal to Test Quality

JaCoCo tracks counters such as `LINE`, `BRANCH`, `INSTRUCTION`, `METHOD`, `CLASS`, and `COMPLEXITY`. It answers "which code ran inside instrumented JVMs?", not "do assertions catch business bugs?"

For example:

```java
@Test
void callsMethodWithoutCheckingValue() {
    PriceRule.payableCents(10_000, true);
}
```

raises line and branch coverage when executed, yet **verifies zero output**. Completely wrong code could run in full and still pass.

### Why 100% Line Coverage Does Not Prove Zero Bugs

- Does not verify expected values.
- Does not cover all combinations and state sequences.
- Branch coverage differs from line coverage.
- A branch can execute on data too weak to distinguish right from wrong logic.
- Mocks can hide real integration failures.
- Race conditions, timezones, locales, retries, and upstream outages may remain untested.
- A test oracle may mirror an implementation mistake.

**Use coverage as a signal to locate gaps**, never as the sole KPI.

### Enabling a Coverage Gate Intentionally

The demo POM already configures `prepare-agent` and `report`. After inspecting baseline coverage, you can **add another execution** inside `jacoco-maven-plugin`:

```xml
<execution>
    <id>enforce-branch-coverage</id>
    <phase>verify</phase>
    <goals>
        <goal>check</goal>
    </goals>
    <configuration>
        <rules>
            <rule>
                <element>BUNDLE</element>
                <limits>
                    <limit>
                        <counter>BRANCH</counter>
                        <value>COVEREDRATIO</value>
                        <minimum>0.60</minimum>
                    </limit>
                </limits>
            </rule>
        </rules>
    </configuration>
</execution>
```

**This is an illustrative snippet, omitted from the full demo POM.** Threshold `0.60` illustrates syntax only, **not a default quality standard** for projects. If added, `verify` fails when branch coverage in JaCoCo execution data falls below minimum.

Because the integration test in Section 10 runs a Java subprocess **without the JaCoCo agent**, coverage reports will not record branches executed solely in the subprocess. Never blindly raise thresholds and conclude "ITs never ran." To measure cross-process coverage, attach agents and merge `.exec` files explicitly or adopt another instrumentation strategy.

JaCoCo `check` knows only counters and rules; **it cannot detect when a vital requirement is missing from the test plan**. Review coverage alongside traceability.

## 15. Advanced Metric: Mutation Testing

A complementary technique is **mutation testing**: the tool injects small intentional mutations into code (such as swapping `<` to `<=`, flipping arithmetic signs, negating booleans) and re-runs the test suite:

- If tests fail on the mutated code, the mutant is **killed**, signaling test sensitivity.
- If tests still pass, the mutant **survived**, exposing a potential test design gap.
- Some mutants are **equivalent** in behavior or unreachable in valid input domains, so mutation scores are not absolute truth either.
- Mutation testing takes longer to run and does not replace integration, security, or performance testing.

In `PriceRule`, mutating `subtotalCents < 10_000` to `<= 10_000` should be killed by the `10_000` boundary test. Removing the negative-input exception should be killed by `rejectsNegativeSubtotal`.

Tools like PIT provide Maven mutation testing; match plugin versions to your codebase and interpret results thoughtfully rather than enforcing an arbitrary mutation score across every module.

## 16. Risk-Based Test Layering

| Test Layer | Appropriate Scenarios | Speed / Isolation | Common Build Gate |
| --- | --- | --- | --- |
| Unit | Pure rules, boundary inputs, exceptions, transformations | Very fast, few deps | Surefire `test` |
| Component | Controller/service with fakes or in-memory deps | Fast–medium | Surefire or Failsafe per config |
| Integration | DB transactions, filesystem, brokers, packaged artifact | Slower, setup/teardown | Failsafe `integration-test` + `verify` |
| Contract/API | HTTP status/body/schema, consumer compatibility | Medium, host/API needed | Failsafe / contract plugin |
| End-to-end | User journeys spanning multiple services | Slow, higher flakiness risk | Dedicated CI job or Failsafe when fitting |
| Security | AuthN/AuthZ, input validation, dep scanning, secrets | Tool/environment dependent | Security scans + targeted tests |
| Performance | Latency, throughput, memory, load | Resource-heavy, needs baseline | Dedicated pipeline/perf environment |
| Resilience | Retries, timeouts, circuit breakers, failover, partial outages | Complexity-dependent | Targeted IT/chaos tests |

Not every project needs an E2E test for every line of code. Healthy test pyramids combine many fast unit tests, targeted high-value integration tests, and enough E2E tests to protect core journeys.

### What Does Testing at the Right Layer Mean?

To check `PriceRule.payableCents` at `9_999`, a unit test suffices; spinning up Docker and an HTTP server adds waste. To verify JAR manifest, CLI flags, and exit codes, the `QuoteCliIT` subprocess test adds value unreachable by static-method unit tests. To verify database migrations, run against a real test DB or container rather than mocking every query.

**Quality gates pay off only when each test layer checks the right system boundary.**

## 17. Test Case Design: Beyond Data to State and Sequence

Alongside partitioning and boundaries in Section 5, standard techniques include:

### 17.1. Equivalence Partitioning

Partition inputs sharing expected behavior: negative subtotal, non-negative below threshold, at/above threshold, `member=false`. Pick representatives from each partition.

### 17.2. Boundary Value Analysis

Test immediately below, at, and above transition points. For threshold `10_000`, pick `9_999`, `10_000`, and `10_001` to catch `<` vs. `<=` bugs.

### 17.3. Decision Tables

When multiple conditions interact (member, voucher, country, tax mode), tabulate condition combinations and expected actions, clarifying rule precedence. Exhaustive testing is unnecessary when combinations explode; prioritize risk and rule interactions.

### 17.4. State-Transition Testing

For an order lifecycle `CREATED -> PAID -> REFUNDED`, test both legal and illegal transitions. Calling `pay()` in isolation does not prove `refund()` is blocked before payment.

### 17.5. Negative / Error-Path Testing

Test invalid inputs, timeouts, permission denials, duplicate messages, malformed schemas, and partial data. Assert expected error codes/exceptions and post-error data state rather than merely "some exception happened."

### 17.6. Property-Based and Metamorphic Testing

Invariants help when exact outputs vary per input: e.g., `payableCents(x, false) == x` for all `x >= 0`; results are never negative and never exceed `subtotal`; for eligible members, `payable` never increases when applying a discount. Properties must **genuinely match requirements** rather than being too broad or causing false failures.

In the demo, explicit test cases remain essential because `payable <= subtotal` alone cannot catch "no discount applied at the threshold."

## 18. Test Reliability: Flaky Tests and Isolation

A strict quality gate with flaky tests quickly loses credibility. Common causes:

- Relying on wall-clock time (`LocalDateTime.now()`), host timezone, or locale.
- Unseeded randomness, implicit test ordering, or shared mutable state.
- Depending on unstable external networks or public APIs.
- Unreset database or file fixtures across tests.
- Hardcoded port 8080 colliding with another process.
- Assertions running before asynchronous tasks complete.
- Missing resource cleanup, especially when integration tests fail.
- Unpinned container or base image tags.

Mitigations:

- Inject and fix `Clock`/`Random` in unit tests.
- Isolate test data using transactions or clean fixture resets.
- Use JUnit `@TempDir` for filesystem tests.
- Bind dynamic ports instead of hardcoding when starting web servers.
- Use bounded timeouts and condition polling instead of arbitrary sleeps.
- Pin dependency, toolchain, and image versions.
- Separate slow/environment-dependent tests into IT/E2E layers with proper setup/teardown.

**Re-running tests until green does not fix the underlying bug.** Some Surefire/Failsafe versions support rerun options; if enabled, track flake/rerun counts and fix root causes. Never mask failing tests with `maven.test.failure.ignore`.

## 19. Quality Gates in CI: From Rules to Evidence

A sound Java Maven pipeline includes:

```text
Commit / Pull Request
    |
mvn -B -ntp clean verify
    |
    +-- enforce Maven/JDK/dependency policy
    +-- compile main and test sources
    +-- run Surefire unit tests
    +-- package JAR
    +-- run Failsafe integration tests
    +-- run JaCoCo report/check if configured
    |
Collect reports + code review
    |
Security / static analysis / contract tests (if required)
    |
Decision to merge/release based on risk
```

**Inspect reports, not just exit codes:**

- Surefire reports: `target/surefire-reports`.
- Failsafe reports: `target/failsafe-reports`.
- JaCoCo HTML/XML coverage: `target/site/jacoco`.
- Enforcer / static analysis reports per plugin config.
- Pipeline logs: did execution reach `verify`, were skip flags passed, did test filters or profiles turn off tests?
- CI commit SHA, JDK/Maven/toolchain versions, dependency locks/policies, and environment name.

### Statuses Worth Reporting Separately

| Status | Verification Condition | Must Not Infer |
| --- | --- | --- |
| `COMPILED` | Compile goal passes | Business logic is right |
| `UNIT_TESTS_PASS` | Unit suite ran and passed with valid count | IT/contract suites ran |
| `IT_TESTS_PASS` | Failsafe suite ran and `verify` passed | Production integration is flawless |
| `COVERAGE_GATE_PASS` | `jacoco:check` with valid rules passed | Every assertion is high quality |
| `ARTIFACT_BUILT` | JAR/WAR file and metadata valid | Application boots cleanly |
| `ARTIFACT_SMOKE_TESTED` | Packaged process/JAR ran with expected result | Security, performance, edge cases covered |
| `REVIEW_APPROVED` | Reviewer/QA evaluated test plan and gaps | Zero undetected defects exist |

No single `BUILD SUCCESS` flag replaces the entire table.

## 20. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `mvn verify` succeeds yet business rule fails | Missing test oracle or edge cases | Derive scenarios from specs; add boundary/negative tests |
| `mvn test` succeeds with 0 tests | Surefire missed tests, `failIfNoTests=false` | Check reports/discovery; set `failIfNoTests` policy |
| `mvn package` passes, ITs never ran | Stopped before Failsafe phases | Run `mvn verify` and bind both `integration-test` and `verify` |
| `mvn integration-test` finishes, IT failures don't fail build | Failsafe `verify` didn't run | Run `mvn verify` |
| `No tests were executed` | Mismatched test names, missing engine/provider, or filter | Check `*Test`/`*IT`, dependencies, plugin logs |
| Green build due to `-DskipTests` | Test execution skipped | Audit effective flags and CI policy |
| Green build despite failures in report | `maven.test.failure.ignore=true` | Ban `failure-ignore` in required gates |
| JaCoCo reports low coverage despite passing ITs | Subprocess ran without agent, or separate classpath | Distinguish measured JVMs; attach agent separately if needed |
| JaCoCo reports high coverage yet misses boundary bug | Coverage tracks execution only | Add exact expected assertions and mutation testing |
| Enforcer fails on developer laptop | Maven/JDK outside allowed range | Use matching toolchain or intentionally update constraint |
| `QuoteCliIT` fails missing JAR | Skipped `package` or wrong `demo.jar` config | Use `verify`; check JAR Plugin and Failsafe system properties |
| ITs flake when CI runs concurrently | Shared ports, data, files, or processes | Isolate fixtures, use dynamic ports, clean up properly |
| Tests pass locally, fail on CI | Timezone, locale, JDK, network, or dependency drift | Reproduce CI environment, pin versions, log diagnostics |
| Build fails on repository network error | Infrastructure failure | Fix resolution/proxy/mirror rather than editing assertions |
| Unit tests re-implement production formula | Weak non-independent oracle | Source expected values from specs/known cases |
| Coverage targets keep rising while bugs persist | KPI-driven test design | Review assertion strength, mutation scores, risk coverage |

## 21. Self-Check Questions

**Q1.** `mvn clean verify` returns `BUILD SUCCESS`. Does that prove zero business defects remain?  
**A:** No. It only proves configured goals, rules, and tests passed in that environment. Untested scenarios can still be broken.

**Q2.** A test contains only `assertTrue(payable >= 0)` for a 10,000-cent member order. Why is it weak?  
**A:** It does not verify expected `9_000`; an implementation returning `10_000` still passes.

**Q3.** For threshold `10_000`, which three values catch swapping `<` with `<=`?  
**A:** `9_999`, `10_000`, and `10_001`; the exact boundary case catches the comparison bug.

**Q4.** Does `mvn package` run `QuoteCliIT` in the demo POM?  
**A:** No; Failsafe executions run at `integration-test` and `verify`, while `package` stops beforehand.

**Q5.** `PriceRuleTest` has 7 `@CsvSource` rows and one `@Test` method. How many test invocations run?  
**A:** 8, per JUnit Jupiter parameterized test behavior.

**Q6.** Why does `QuoteCliIT` run `java -jar` instead of calling `PriceRule` directly?  
**A:** To verify **the packaged artifact path**, including manifest, launcher, CLI arguments, and exit codes — a boundary pure unit tests cannot cover.

**Q7.** Can 100% line coverage still harbor bugs?  
**A:** Yes; coverage shows code ran, not that expected values or assertions were right.

**Q8.** Is `failIfNoTests=true` suitable for every parent/aggregator module?  
**A:** Not by default; modules without valid tests can fail unnecessarily. Tailor the rule to each module's role.

**Q9.** With Failsafe, why is `verify` needed after `integration-test`?  
**A:** So Failsafe evaluates test outcomes after teardown completes, avoiding skipped cleanup.

**Q10.** A mutation changes `subtotalCents < 10_000` to `<= 10_000`. Which test must catch it?  
**A:** Testing `PriceRule.payableCents(10_000, true) == 9_000`.

**Q11.** An IT runs a Java subprocess and JaCoCo does not record coverage from the subprocess. Can we conclude the IT didn't run?  
**A:** No. The test JVM's JaCoCo agent does not automatically instrument child JVMs; inspect Failsafe results, process output, and separate coverage setup.

**Q12.** Who decides that negative inputs and discount thresholds must be tested?  
**A:** Test designers alongside dev, QA, and product teams based on requirements and risk — Maven Compiler and Surefire never invent those tests for you.

## 22. Checklist for a Meaningful Quality Gate

- [ ] Clear requirements/acceptance criteria and independent test oracles exist.
- [ ] Listed happy-path, edge/boundary, and negative/failure scenarios.
- [ ] Verified critical requirements have corresponding test cases.
- [ ] Tests use exact assertions capable of distinguishing right from wrong implementations.
- [ ] Avoided copying the business algorithm verbatim to compute expected results.
- [ ] Chose appropriate unit/integration/contract/E2E layers by risk.
- [ ] Unit tests run fast, isolated, and deterministically.
- [ ] Test names/discovery patterns match Surefire/Failsafe conventions.
- [ ] Failsafe binds both `integration-test` and `verify` when ITs are required.
- [ ] Never stop at `integration-test` and claim the suite passed.
- [ ] Inspected report counts (failures/errors/skipped), not just `BUILD SUCCESS`.
- [ ] `failIfNoTests` policy fits each module type.
- [ ] CI disallows accidental skip or failure-ignore flags on required gates.
- [ ] Enforcer versions/rules align with supported JDK/Maven/build environments.
- [ ] JaCoCo reports/checks are interpreted accurately across instrumented JVMs.
- [ ] Coverage thresholds reflect baselines and risk rather than vanity numbers.
- [ ] Mutation testing or reviews assess suite sensitivity where needed.
- [ ] Tested the packaged artifact along at least one critical integration/smoke path.
- [ ] External services, data fixtures, and processes/containers have clean setup/teardown.
- [ ] Flaky tests are investigated and fixed rather than masked by endless reruns/ignores.
- [ ] Security, performance, and contract risks are evaluated separately when required.
- [ ] CI logs/reports tie cleanly to exact commit, JDK, Maven, dependencies, and environment.
- [ ] Release decisions review actual test evidence and known risks, not just a single exit code.

**Conclusion:** Build verification in Maven is **the mechanism for executing checks and blocking declared violations**. Test content design is **deciding what correctness means and which scenarios must be proven**. A trustworthy quality gate needs both: (1) test cases with independent expected results covering real boundaries and risks; (2) plugins, lifecycle bindings, and CI enforcing execution, inspecting reports, and blocking unintended skips. `mvn verify` is a powerful tool, yet it never replaces thoughtful test design.

## Official Documentation

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Surefire Plugin — Introduction](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven Surefire Plugin — `surefire:test` Parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Apache Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Apache Maven Failsafe Plugin — `failsafe:verify`](https://maven.apache.org/surefire/maven-failsafe-plugin/verify-mojo.html)
- [Apache Maven Enforcer Plugin — Usage](https://maven.apache.org/enforcer/maven-enforcer-plugin/usage.html)
- [JaCoCo — Maven Plugin](https://www.jacoco.org/jacoco/trunk/doc/maven.html)
- [JaCoCo — `jacoco:check`](https://www.jacoco.org/jacoco/trunk/doc/check-mojo.html)
- [JUnit 5 — User Guide](https://docs.junit.org/5.11.4/user-guide/index.html)

*Examples use Java 17, Maven 3.8–3.x, JUnit Jupiter 5.11.4, Surefire/Failsafe 3.5.2, and JaCoCo 0.8.13. Commands are designed to demonstrate both unit and integration layers; when adapting to real projects, adjust test data, boundaries, and gate rules to actual requirements.*
