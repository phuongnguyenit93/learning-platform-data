# Designing a Continuous Inspection Loop for a Small Java Project

This hands-on exercise walks through building a code quality inspection loop from commit to pull request (PR) and CI for a small Java project. You will create a discount calculation module, write unit tests, generate a coverage report, run static analysis, configure a Quality Profile and Quality Gate, and then integrate these steps into a pipeline. The goal is for every change to be checked against the same rule set, for results to be tied to the exact commit, and for a PR to be merged only once required conditions are complete.

This is the comprehensive practice for the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module. The concepts are brought into a concrete workflow: rules and profiles define what to inspect; coverage, duplication, and complexity provide quantitative evidence; findings are triaged and addressed; the Quality Gate makes the decision; CI publishes results to the PR; and analysis history helps the team explain changes over time.

## 1. Learning Outcomes

After completing this exercise, you will be able to:

- Organize a small Java project using the Maven Wrapper and an explicit JDK configuration.
- Write unit tests for important logic branches and generate a JaCoCo XML report.
- Run static analysis on the commit's exact source, bytecode, and reports.
- Distinguish between a bug, vulnerability, security hotspot, code smell, and metric issue.
- Select an appropriate Quality Profile, enable necessary rules, and manage rule changes in a controlled manner.
- Set a Quality Gate for new code based on coverage, duplication, and findings.
- Integrate build, test, scanner, and Quality Gate into CI.
- Display results on PRs and block merging when required checks fail or lack data.
- Track legacy/new findings, handle justified exceptions, and preserve evidence.
- Diagnose scenarios such as a scanner not running, missing reports, a pending gate, or stale results.

## 2. Problem Context

A team is developing an ordering service in Java. The first module calculates the post-discount price based on membership status, product quantity, and order value. The team wants to prevent logic bugs when adding promotional conditions while keeping the code readable and maintainable.

The team currently faces the following issues:

- Developers run tests manually, but several conditional branches remain untested.
- PRs can be merged even without a coverage report.
- Code reviews struggle to spot duplication and functions with high branching.
- Developer machines and CI may use different JDKs or rule sets.
- The dashboard lists findings, but there are no rules for triage or owners for resolution.
- Legacy code has some warnings; if a gate is enabled for the entire repository immediately, small PRs could be blocked by prior technical debt.

Target design:

```mermaid
flowchart TD
    A[Developer modifies code] --> B[Commit and run local checks]
    B --> C[Push / open Pull Request]
    C --> D[CI build and unit tests]
    D --> E[Coverage report]
    D --> F[Static analysis]
    E --> G[Analysis on the exact commit]
    F --> G
    G --> H[Quality Gate]
    H --> I[Required check on PR]
    I --> J{All conditions pass?}
    J -->|Yes| K[Review and merge]
    J -->|No| L[Triage finding and fix]
    L --> B
    K --> M[Track main branch quality]
```

A Quality Gate is one part of the inspection loop. Human review, appropriate tests, and a finding handling process remain necessary.

## 3. Preparing the Environment and Repository Structure

The example uses Java 17, Maven Wrapper, JUnit 5, JaCoCo, and an analysis platform such as SonarQube or SonarQube Cloud. Equivalent tools can be substituted, provided the core principles are maintained: versions are managed, reports use the proper format, and results are tied to the commit.

Before starting, prepare:

- JDK 17 installed and explicitly selected.
- Git.
- Maven Wrapper inside the repository; do not rely on a globally installed Maven.
- A quality server or analysis project already created.
- Appropriate access permissions to submit analyses; do not store tokens in source.
- A CI runner capable of running builds/tests and downloading dependencies.

Verify JDK:

```bash
java -version
javac -version
```

Initialize a Maven project or create files following this structure:

```text
continuous-inspection-demo/
├── .github/
│   └── workflows/
│       └── quality.yml
├── src/
│   ├── main/java/com/example/pricing/
│   │   └── DiscountCalculator.java
│   └── test/java/com/example/pricing/
│       └── DiscountCalculatorTest.java
├── .gitignore
├── pom.xml
└── mvnw
```

Commit the Maven Wrapper scripts and `maven-wrapper.properties` with the repository. Do not commit `target/`, tokens, `.env` files, or reports containing sensitive information.

## 4. Creating Source Code with Sufficient Logic to Inspect

Create `DiscountCalculator.java`:

```java
package com.example.pricing;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class DiscountCalculator {
    private static final BigDecimal MEMBER_DISCOUNT = new BigDecimal("0.05");
    private static final BigDecimal BULK_DISCOUNT = new BigDecimal("0.03");
    private static final BigDecimal ORDER_DISCOUNT = new BigDecimal("0.02");
    private static final BigDecimal MAX_DISCOUNT = new BigDecimal("0.08");
    private static final BigDecimal ORDER_THRESHOLD = new BigDecimal("100.00");
    private static final int BULK_QUANTITY = 10;

    public BigDecimal calculate(
            BigDecimal subtotal,
            boolean member,
            int quantity) {
        Objects.requireNonNull(subtotal, "subtotal must not be null");

        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        if (quantity < 1) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        BigDecimal discount = BigDecimal.ZERO;
        if (member) {
            discount = discount.add(MEMBER_DISCOUNT);
        }
        if (quantity >= BULK_QUANTITY) {
            discount = discount.add(BULK_DISCOUNT);
        }
        if (subtotal.compareTo(ORDER_THRESHOLD) >= 0) {
            discount = discount.add(ORDER_DISCOUNT);
        }
        if (discount.compareTo(MAX_DISCOUNT) > 0) {
            discount = MAX_DISCOUNT;
        }

        return subtotal
                .multiply(BigDecimal.ONE.subtract(discount))
                .setScale(2, RoundingMode.HALF_UP);
    }
}
```

This class has conditional branches that can be tested independently: membership, bulk quantity, order value meeting the threshold, and maximum discount cap. `BigDecimal` is used to avoid binary floating-point rounding errors common when calculating money with `double`.

Several design decisions should be reviewed:

- Constants represent promotional policies instead of scattering magic numbers directly inside the method body.
- Invalid inputs are rejected early.
- The method performs a single responsibility: calculating the total after discount.
- Thresholds and discount rates have clear names so reviewers understand the rules.

This is illustrative logic for the practice exercise, not a real-world pricing policy. In an actual application, currency rules, taxes, rounding, and promotion application order must be confirmed by a product owner.

## 5. Writing Unit Tests for Branches and Edge Cases

Create `DiscountCalculatorTest.java`:

```java
package com.example.pricing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @Test
    void regularOrderHasNoDiscount() {
        assertEquals(
                new BigDecimal("50.00"),
                calculator.calculate(new BigDecimal("50.00"), false, 1));
    }

    @Test
    void memberReceivesMemberAndOrderDiscount() {
        assertEquals(
                new BigDecimal("93.00"),
                calculator.calculate(new BigDecimal("100.00"), true, 1));
    }

    @Test
    void bulkOrderReceivesBulkAndOrderDiscount() {
        assertEquals(
                new BigDecimal("95.00"),
                calculator.calculate(new BigDecimal("100.00"), false, 10));
    }

    @Test
    void discountIsCappedAtMaximum() {
        assertEquals(
                new BigDecimal("92.00"),
                calculator.calculate(new BigDecimal("100.00"), true, 10));
    }

    @Test
    void zeroSubtotalRemainsZero() {
        assertEquals(
                new BigDecimal("0.00"),
                calculator.calculate(BigDecimal.ZERO, false, 1));
    }

    @Test
    void negativeSubtotalIsRejected() {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.calculate(new BigDecimal("-1.00"), false, 1));
    }

    @Test
    void nonPositiveQuantityIsRejected() {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.calculate(new BigDecimal("10.00"), false, 0));
    }

    @Test
    void nullSubtotalIsRejected() {
        assertThrows(
                NullPointerException.class,
                () -> calculator.calculate(null, false, 1));
    }
}
```

The tests cover both true and false branches of the conditions. Double-check the math: a member order of 100.00 gets 5% + 2% = 7% off, while a member bulk order meeting the threshold totals 10% off but is capped at 8%.

Coverage does not replace test quality. A test can execute lines without checking meaningful outcomes. Prioritize assertions that reflect requirements, test thresholds just below/above boundaries, and verify invalid input errors.

## 6. Configuring Maven, JUnit, and JaCoCo

Create `pom.xml` with explicitly declared versions. The versions in this example are an illustrative set; before applying them to a real project, confirm compatibility with the JDK, Maven, plugins, and your organization's update policy.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>continuous-inspection-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.0</junit.version>
        <maven.compiler.plugin.version>3.13.0</maven.compiler.plugin.version>
        <maven.surefire.plugin.version>3.5.2</maven.surefire.plugin.version>
        <jacoco.version>0.8.12</jacoco.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>${maven.compiler.plugin.version}</version>
                <configuration>
                    <release>${maven.compiler.release}</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>${maven.surefire.plugin.version}</version>
                <configuration>
                    <useModulePath>false</useModulePath>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.jacoco</groupId>
                <artifactId>jacoco-maven-plugin</artifactId>
                <version>${jacoco.version}</version>
                <executions>
                    <execution>
                        <goals>
                            <goal>prepare-agent</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>report</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>report</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>check</id>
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
                                            <counter>LINE</counter>
                                            <value>COVEREDRATIO</value>
                                            <minimum>0.70</minimum>
                                        </limit>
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
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

JaCoCo is configured to attach the agent during test execution, generate XML/HTML reports in the `verify` phase, and check coverage thresholds at the bundle level. The 70% line and 60% branch thresholds are illustrative targets for this exercise, not universal standards. Teams must select thresholds suited to their project's risk and capacity.

Run on the developer machine:

```bash
./mvnw -B clean verify
```

After a successful run, verify:

```text
target/surefire-reports/
target/site/jacoco/jacoco.xml
target/site/jacoco/index.html
```

If `jacoco.xml` does not exist, do not proceed to configure the scanner as if coverage were ready. Verify whether tests ran, whether the JaCoCo agent was attached, and whether the `report` goal executed during the `verify` phase.

### Reading Coverage Metrics

- **Line coverage:** proportion of executable lines executed by tests.
- **Branch coverage:** proportion of conditional branches traversed by tests.
- **Instruction coverage:** proportion of bytecode instructions executed.
- **Complexity coverage:** proportion of complexity covered as reported by JaCoCo.

Coverage is evidence of which code was executed, not proof that all outcomes were properly verified. High coverage can be achieved with weak tests; therefore, read the tests and assertions alongside the metrics.

## 7. Running Static Analysis

Static analysis inspects source or bytecode without executing the application as a real usage flow. Depending on the analyzer, it can detect potential bugs, code smells, vulnerabilities, hotspots, duplication, or maintainability issues.

For the example using SonarScanner for Maven, configure the project key and server URL per environment. Do not commit tokens. Tokens must be supplied via a secret store or protected environment variables.

Example command to run after build/test:

```bash
./mvnw -B clean verify \
  org.sonarsource.scanner.maven:sonar-maven-plugin:<approved-version>:sonar \
  -Dsonar.projectKey=pricing-service \
  -Dsonar.host.url="$SONAR_HOST_URL" \
  -Dsonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml \
  -Dsonar.qualitygate.wait=true
```

`<approved-version>` is a placeholder: replace it with a scanner version that has been verified and pinned in the project or managed via plugin configuration. How `sonar.host.url`, project key, token, and gate waiting mode are declared can vary by product/version. `SONAR_TOKEN` should be provided via the CI secret mechanism; do not place token values on the command line or in committed files. With the Maven Scanner, you can configure the plugin in the POM and use the corresponding properties according to the documentation for the version in use.

With some versions of SonarScanner, `sonar.qualitygate.wait=true` instructs the scanner to wait for the Quality Gate result and return the corresponding exit status. Verify support and timeout behavior for your specific version. If the platform processes asynchronously, the pipeline must wait for the analysis task and gate result through a supported integration mechanism.

### Checking Analysis Inputs

Before trusting results, confirm:

- The scanner analyzed the exact repository and commit SHA.
- The source scope includes `src/main/java`.
- The test scope includes `src/test/java`.
- Java bytecode and classpath are available if needed by the analyzer.
- The JaCoCo XML report exists and is read from the correct path.
- Project key, branch/PR metadata, and server URL are correct.
- Exclusions do not unintentionally omit code that requires inspection.
- A new analysis task was created and processed successfully.

A single log line saying "analysis started" is not enough. You need evidence of the upload, analysis/task ID, processing status, and Quality Gate result tied to the current commit.

## 8. Designing a Quality Profile

A Quality Profile aggregates the rules applied to a language or project. The profile determines what kinds of issues are detected and how they are classified. In this exercise, create or select a Java profile for the pricing module.

### Rule Groups to Enable

| Group | Purpose | Example Checks |
|---|---|---|
| Correctness/Bug | Detect incorrect behavior or potential defects. | Null handling, erroneous conditions, unclosed resources. |
| Security | Detect code patterns that can lead to vulnerabilities. | Injection, unsafe input handling, hard-coded credentials. |
| Maintainability | Keep code easy to understand and modify. | Overly long functions, high complexity, hard-to-read nested branches. |
| Duplication | Reduce hard-to-maintain repeated code. | Similar logic blocks across classes or methods. |
| Reliability | Reduce defects that could impact runtime behavior. | Ignored exceptions, faulty comparisons, missing null checks. |

Do not enable every rule simply because the tool provides it. Select rules suited to the language, framework, and risks. For each critical rule, define:

- Trigger conditions and violation examples.
- Severity or priority.
- Applicable scope and valid exclusions.
- Triage owner.
- Action when a finding appears.
- Conditions for accepting a false positive or exception.

### Profile Change Process

1. Create a profile from an organization-approved standard profile.
2. Enable required rule groups and configure parameters.
3. Run against a sample repository with representative code.
4. Sample findings and inspect for false positives.
5. Adjust rules/parameters with documented rationale.
6. Save a snapshot/export or audit record of the profile.
7. Assign the profile to the project and confirm the server has applied it.
8. Notify developers and sync IDE configurations if supported by the tool.

Do not modify a profile directly while a PR is under evaluation without recording the version and timestamp. If rules change, findings from analyses before and after may no longer be directly comparable.

## 9. Designing a Quality Gate for New Code

A Quality Gate is the set of conditions that determine the outcome of an analysis. For a greenfield project, the gate can apply to the entire codebase. For a project with existing legacy code, it is usually best to start with a new-code policy to prevent technical debt from growing.

Example gate for this exercise:

| Condition | Illustrative Threshold | Purpose |
|---|---:|---|
| New-code line coverage | At least 80% | Ensure new changes have adequate tests. |
| New-code duplication | No more than 3% | Limit code repetition in changed code. |
| New blocker/critical bug | 0 | Do not introduce new severe bugs into the main branch. |
| New critical vulnerability | 0 | Do not accept new critical vulnerabilities. |
| New-code maintainability rating | Meets agreed rating | Control maintainability quality of new code. |
| Analysis/report status | Complete, valid data | Do not let the gate pass when evidence is missing. |

These thresholds are examples only. They must be tuned to tool capabilities, risk level, application type, and metric definitions. Some platforms use ratings rather than issue counts; ensure you understand the exact conditions supported.

### New Code vs. Overall Code

- **Overall code:** the entire scope of code being analyzed, including legacy code.
- **New code:** the portion of code identified as new according to a configured baseline, time period, or reference.

If the gate applies to new code, the team must agree on the baseline. For example, it can be code added since a given date, since the previous release version, or relative to the target branch/merge base depending on platform capabilities. For PRs, verify that the server receives the correct base SHA and head SHA.

Do not change the baseline just to make the gate turn green. Changes to the new-code definition must have an owner, rationale, effective date, and history. When the baseline changes, record it to explain metric trends.

### Do Not Treat Missing Data as Passing

If the coverage report is not generated or the scanner fails to analyze a module, the system has no basis to conclude that the coverage condition passed. Distinguish:

- `PASS`: analyzed and condition met.
- `FAIL`: analyzed and condition not met.
- `ERROR`: scanner or server did not complete.
- `MISSING`: required report/metric is absent.
- `SKIPPED/NOT APPLICABLE`: valid only when policy permits and rationale is provided.

`ERROR` or `MISSING` must not be converted into `PASS` merely to let the pipeline proceed. Required checks should wait or fail according to policy.

## 10. Integrating the Inspection Loop into CI

A minimal pipeline for a PR needs to:

1. Check out the exact commit.
2. Set up the pinned JDK.
3. Restore the dependency cache safely.
4. Run the Maven build and unit tests.
5. Generate the JaCoCo XML report.
6. Run the scanner with accurate project/PR metadata.
7. Wait for the server to process the analysis and Quality Gate if supported by the integration.
8. Publish the status check for the exact commit.

GitHub Actions example for the main branch and same-repository PRs:

```yaml
name: Java continuous inspection

on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  quality:
    # This example only runs the token-authenticated scanner for same-repo PRs and pushes to main.
    # PRs from forks need a separate secure analysis flow or supported SCM integration.
    if: >-
      github.event_name == 'push' ||
      github.event.pull_request.head.repo.full_name == github.repository
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Set up JDK 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven

      - name: Build and test with coverage
        run: ./mvnw -B clean verify

      - name: Analyze and wait for Quality Gate
        env:
          SONAR_TOKEN: ${{ secrets.SONAR_TOKEN }}
          SONAR_HOST_URL: ${{ vars.SONAR_HOST_URL }}
        run: >-
          ./mvnw -B
          org.sonarsource.scanner.maven:sonar-maven-plugin:<approved-version>:sonar
          -Dsonar.projectKey=pricing-service
          -Dsonar.host.url="$SONAR_HOST_URL"
          -Dsonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
          -Dsonar.qualitygate.wait=true
```

This is a structural template that must be completed for an actual repository:

- Replace `<approved-version>` with the verified and pinned scanner version.
- Replace the project key and host URL per environment.
- Configure the token according to the scanner documentation; some integrations read `SONAR_TOKEN` directly, while others require passing a property in a supported way.
- Pin actions by full commit SHA if policy requires immutability; `@v4` tags are shown in the example for readability.
- Ensure `fetch-depth: 0` or equivalent SCM configuration if the analyzer requires Git history to determine blame/new code.
- PRs from forks typically do not receive repository secrets. Do not use `pull_request_target` to check out and execute fork code inside a job that holds secrets. Use your platform's secure PR integration, run validation without secrets, and maintain a clear policy for restricted checks.
- Because the scanner job is skipped for fork PRs in this example, do not treat that skip as a Quality Gate pass. Branch protection should require an aggregate check with explicit rules for fork PRs, or the organization should use a platform-supported mechanism for analyzing fork PRs.
- Do not expose tokens in logs, artifacts, caches, or command lines.

### Why Must the Exact SHA Be Used?

A PR can receive new commits while an older CI run is still executing. If the report from the old run is attached to the new head, reviewers may see a gate pass that does not belong to the code they are inspecting. Record the source SHA, base SHA, run ID, and analysis ID. When the head changes, the old run must be marked stale/superseded; required checks must reflect only the results of the current head.

## 11. Bringing Inspection Closer to the Developer

CI is where mandatory policies are enforced, but developers need early feedback in their IDE or before pushing.

Setup:

- Shared formatter/lint config in the repository.
- Same JDK and Maven Wrapper as CI.
- IDE plugin/connected mode if the platform supports profile synchronization.
- Standard local commands to run tests and analysis.
- Pre-commit hooks for fast checks, without replacing CI.

Basic local verification command:

```bash
./mvnw -B clean verify
```

Local analysis commands depend on the scanner and access permissions. Not every Quality Gate or PR decoration can be reproduced fully in an IDE. Clearly document which checks exist only on the server/CI.

## 12. Triaging and Handling Findings

When the scanner returns findings, do not fix all of them the same way. First determine the type, severity, exploitability, impact scope, and evidence.

| Finding Type | Meaning | Initial Action |
|---|---|---|
| Bug | Code pattern likely to cause incorrect behavior. | Verify execution path, reproduction conditions, and impact. |
| Vulnerability | Code pattern that could introduce a security flaw. | Prioritize by severity, exploitability, exposure, and affected data. |
| Security hotspot | Code area requiring contextual review by someone with domain expertise. | Review usage, trust boundaries, and protective controls. |
| Code smell | Maintainability or design issue. | Assess fix cost, complexity, and change risk. |
| Duplication | Repeated code blocks that may increase modification cost. | Consider extracting an abstraction when logic is genuinely identical. |
| Complexity | Function/module with many branches or hard-to-follow control flow. | Split by responsibility, reduce branching, and add tests. |

Tool-assigned severity is only an initial signal. The team must examine product context, call paths, input data, and exposure. Do not downgrade severity merely to make the gate pass.

### Triage Workflow

1. Confirm the finding belongs to the exact commit and file.
2. Read the rule description and reported location.
3. Reproduce or inspect the execution path.
4. Classify as bug/vulnerability/hotspot/smell/metric.
5. Assign an owner and priority.
6. Choose a resolution: fix, refactor, time-bound accepted risk, or evidenced false positive.
7. Create a fix PR with regression tests.
8. Re-run analysis to verify the finding is closed or its status updated appropriately.

### Triage Example

Suppose the analyzer reports high complexity in `DiscountCalculator.calculate`. The team examines:

- How many independent conditions does the function have?
- Can input validation and discount calculation be separated without making the logic harder to follow?
- Are thresholds clearly named and tested individually?
- Does refactoring preserve exact results on edge cases?

If a finding is a security hotspot, do not automatically mark it as a false positive simply because no obvious vulnerability is visible. Document how data enters, how it is used, and the rationale verifying safety.

## 13. Tracking New Code vs. Legacy Code

A small, newly created repository can apply the gate to all code. As a module matures, there will be both legacy and new findings. To avoid blocking every PR with a legacy backlog, use a baseline and a gate on new code.

Example policy:

- Do not introduce new blocking-level bugs or vulnerabilities.
- New-code coverage meets the team's agreed threshold.
- New-code duplication stays within limits.
- New complexity must be reviewed if it exceeds the threshold.
- Legacy findings are managed in a separate backlog with owners and priorities.

Do not use a baseline to mask new findings. When an existing block of legacy code is modified, the changed portion may fall into the new-code scope depending on the platform's definition. Verify precisely how the tool computes new code and how PR diffs are submitted.

### Building a Legacy Backlog

Each legacy finding should record:

- Rule/finding key and current location.
- Severity/priority and impact.
- Module/owner.
- Status and reason not yet fixed.
- Remediation plan or trigger condition.
- Link to ticket/PR if available.

It is unnecessary to fix all legacy issues at once. Prioritize critical vulnerabilities, bugs likely to affect users, and code smells on frequently modified paths. Track trends to ensure the backlog does not grow faster than remediation capacity.

## 14. Duplication and Complexity in Practice

### Duplication

Duplication can appear when multiple modules copy the same discount calculation, validation, or rounding logic. Before refactoring, determine:

- Do the code blocks share the same business meaning, or are they merely syntactically similar?
- Do they change together?
- Will a shared abstraction introduce unnecessary coupling?
- Are there tests proving equivalent behavior before and after?

Do not extract a shared helper solely to reduce a metric if two code blocks serve different meanings or evolve under separate rules. Metrics are signals for review, not standalone optimization targets.

### Complexity

Complexity increases when functions contain many conditionals, loops, nested branches, or distinct execution paths. How to address it:

1. Identify business branches and boundary conditions.
2. Give complex conditions descriptive names.
3. Extract validation or business decisions into smaller functions when doing so clarifies responsibilities.
4. Use guard clauses when they reduce nesting while keeping readability.
5. Write before/after tests for all important branches.
6. Re-run the analyzer and compare metrics on the exact commit.

Do not optimize complexity by scattering logic into hard-to-follow tiny functions or cramming many conditions into long boolean expressions. The goal is to make control flow easy to read and test.

## 15. Handling Exceptions and False Positives

There are cases where a finding does not apply or a rule misidentifies code due to missing context. Exceptions require evidence and a narrow scope.

An exception record should state:

- Specific finding/rule.
- File/module and affected scope.
- Technical rationale.
- Review or test evidence.
- Approver and owner.
- Creation date, expiration date, or review trigger.
- Ticket/PR link.

Do not disable a rule project-wide just to silence a single finding. Do not mark an accepted risk indefinitely if the risk may change. When code changes substantially, re-evaluate the exception.

## 16. Diagnosing When the Pipeline Does Not Produce Expected Results

| Symptom | First Check | Resolution |
|---|---|---|
| Build passes but no new analysis appears | Workflow graph, scanner task/command, and upload logs. | Invoke the scanner task properly; do not assume the build runs analysis automatically. |
| Coverage is 0 or report is missing | Test execution, JaCoCo agent, report path, and source mapping. | Generate the XML report before the scanner and verify the file exists. |
| Scanner runs but server has no snapshot | Project key, URL, token, upload response, and analysis task ID. | Fix connection/permission config and re-run on the same SHA. |
| Gate remains pending | Server-side processing and wait/callback mechanism. | Wait for the analysis task to finish or configure appropriate gate integration. |
| IDE and CI report different findings | Plugin version, profile, JDK, scope, and caches. | Sync the canonical source and compare effective configurations. |
| New PR uses old gate result | Head SHA, run ID, and analysis ID. | Mark old runs stale; use only results matching the current head. |
| Gate fails due to legacy code | New-code definition and baseline. | Establish a new-code policy with history and ownership. |
| Gate passes despite scanner error | `continue-on-error`, `|| true`, skipped jobs, and aggregate checks. | Propagate mandatory failures to the required status check. |

Do not draw conclusions from a single green icon in CI. Inspect every link in the chain: trigger, job, scanner, report, upload, server task, Quality Gate, and status check.

## 17. Stage-by-Stage Practice Scenario

Execute sequentially and preserve evidence for each stage.

### Stage A — Local Build and Test

1. Create the repository with the outlined structure.
2. Add `DiscountCalculator` and unit tests.
3. Configure Maven Compiler, Surefire, and JaCoCo.
4. Run `./mvnw -B clean verify`.
5. Confirm that test reports and JaCoCo XML and HTML reports exist.
6. If the JaCoCo check fails, inspect the report to identify untested branches rather than immediately lowering thresholds.

**Evidence to save:** JDK/Maven version, build log, test count, JaCoCo XML, and coverage check result.

### Stage B — Setting Up Analyzer and Profile

1. Create an analysis project for the repository.
2. Select or create a Java Quality Profile.
3. Enable required correctness, security, and maintainability rule groups.
4. Verify rule parameters and severities.
5. Configure the scanner project key, server URL, and coverage report path.
6. Supply the token via a secret store.
7. Run the scanner on the same commit just tested.
8. Record the analysis ID and confirm the server completed processing.

**Evidence to save:** scanner version, profile identity, source SHA, command (with secrets redacted), upload response, and analysis task status.

### Stage C — Creating the Quality Gate

1. Create a gate using the exercise's illustrative thresholds.
2. Set a clear new-code scope.
3. Ensure the coverage report is imported before evaluation.
4. Verify the gate passes in the current state.
5. Create a change lacking tests to exercise a failing coverage scenario.
6. Test a blocking finding in the practice environment.
7. Confirm the gate fails and the PR status check receives the accurate result.

**Evidence to save:** gate conditions, metric values, pass/fail result, and analysis ID.

### Stage D — PR/CI Integration

1. Add the CI workflow with the pinned JDK.
2. Run build/test/coverage.
3. Run the scanner and wait for the gate according to integration capabilities.
4. Attach the check to the PR/head SHA.
5. Configure branch protection/rulesets requiring the aggregate check.
6. Test a PR modifying source, a documentation-only PR, and a PR with a finding.
7. Test a scanner error or missing report to verify the pipeline does not falsely pass.
8. Verify fork PR behavior under the security policy.

**Evidence to save:** workflow run ID, job status, source SHA, analysis ID, Quality Gate result, and PR check context.

### Stage E — Triage and Improvement

1. Collect at least three findings across different categories.
2. Classify them into bug, security hotspot/vulnerability, and maintainability/complexity.
3. Assign owners and priorities.
4. Fix at least one finding and add a regression test.
5. Re-run analysis on the new commit.
6. Confirm the finding is closed or its status updated properly.
7. Record an exception if a finding genuinely does not apply, along with rationale and expiration.

**Evidence to save:** finding key, before/after status, fix PR, test, and verifier.

## 18. Scenario-Based Self-Check

Use the following scenarios to self-test your design.

| Scenario | Expected Outcome |
|---|---|
| Developer commits code but forgets tests | Hooks or CI provide feedback; CI remains the mandatory control. |
| Build passes but scanner task is not invoked | Required check cannot pass; pipeline reports missing analysis. |
| JaCoCo XML does not exist | Gate must not treat coverage as passing; job reports missing report. |
| Coverage drops from adding untested new branches | New-code gate fails or warns per policy. |
| Scanner upload succeeds while server is still pending | Check continues waiting or fails on timeout; does not pass prematurely. |
| PR head changes while an old run is executing | Old run is stale/superseded; new result attaches to the new head SHA. |
| Finding is a security hotspot | Routed to an expert reviewer; not auto-closed as a false positive. |
| Legacy finding outside new-code scope | Recorded in backlog with owner; does not distort the new PR gate. |
| Rule profile is modified | Audit/version recorded and impact assessed before rollout. |
| PR from a fork without secrets | Uses a secure analysis flow; does not grant secrets via privileged triggers to execute fork code. |

## 19. Practice Acceptance Criteria

The practice exercise is considered complete when you can demonstrate all of the following:

- [ ] Repository has a clear structure and the Maven Wrapper is committed.
- [ ] JDK/compiler version is declared and verified in CI.
- [ ] `DiscountCalculator` contains sufficient logic to test branches.
- [ ] Unit tests check outcomes, boundary cases, and invalid inputs.
- [ ] `./mvnw clean verify` runs successfully in a clean environment.
- [ ] JaCoCo XML/HTML reports are generated and readable.
- [ ] Static analyzer runs on the exact source/bytecode and commit SHA.
- [ ] Quality Profile has reviewed rules and parameters.
- [ ] Quality Gate enforces coverage, duplication, and findings conditions on new code.
- [ ] CI waits for analysis/gate results or polls server status via a supported mechanism.
- [ ] PR displays the required status check tied to the exact head SHA.
- [ ] Skipped, errored, or missing-report analyses cannot produce a false pass.
- [ ] Findings are classified, assigned owners, and resolved with evidence.
- [ ] Legacy findings have a dedicated baseline/backlog if needed by the project.
- [ ] Tool/profile/gate versions and change history are traceable.
- [ ] No tokens or secrets exist in source, logs, artifacts, or caches.

## 20. Evidence Package to Hand Over

So others can review and reproduce your work, save a minimal evidence package:

| Evidence | Contents |
|---|---|
| Repository commit | Internal repository URL, commit SHA, and branch. |
| Toolchain | JDK, Maven Wrapper, plugin, and scanner versions. |
| Build/test | Logs or CI run ID, test summary, and verify outcome. |
| Coverage | JaCoCo XML/HTML reports and line/branch metrics. |
| Analysis | Analysis ID, source scope, scanner status, and findings. |
| Profile | Quality Profile, key rule IDs/parameters, and version/snapshot. |
| Gate | Conditions, thresholds, metric values, and pass/fail result. |
| PR | PR ID, head/base SHA, and required check context. |
| Triage | Finding key, classification, owner, status, and fix PR. |
| Exception | Rationale, evidence, approver, and review date. |

Do not include secrets in the evidence package. If reports contain source snippets or security details, store them in a system with appropriate access controls and retention.

## 21. Extending After the Exercise

Once the inspection loop operates reliably on a small project, you can expand by:

- Adding modules and inspecting the dependency graph.
- Incorporating SAST, dependency scanning, and secret scanning.
- Creating language-specific profiles while maintaining a shared policy.
- Running tests per module or sharding if pipeline duration grows.
- Using dependency caching with appropriate keys; do not cache stale reports or gate states.
- Tracking trends in coverage, duplication, complexity, and remediation time.
- Setting retention policies for analysis history, CI logs, and release evidence.
- Checking for drift between IDE, CI, and the server.
- Separating PR validation from high-privilege publish/deploy workflows.
- Periodically reviewing rules/profiles/gates to reduce false positives and avoid stale policies.

Do not enable every feature at once. Choose changes based on operational data: pipeline duration, common finding types, missing report rates, false positive levels, and team remediation capacity.

## Conclusion

A continuous inspection loop for a small Java project must connect source code, tests, coverage, static analysis, Quality Profiles, Quality Gates, and CI into a traceable workflow. Developers receive early feedback at commit time; PRs receive results on the exact head SHA; CI blocks passage when analysis is skipped or reports are missing; and the team triages findings and improves new code based on evidence. When rules, metrics, gates, and history are clearly managed, code quality becomes part of daily development rather than an isolated check before release.
