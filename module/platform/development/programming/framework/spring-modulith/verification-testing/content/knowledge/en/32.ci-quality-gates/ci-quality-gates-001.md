# Running ApplicationModules.verify on Every Pull Request

**A pull request can only be merged when the entire application module graph remains valid.** That is the contract of the architecture quality gate: every PR update must run `ApplicationModules.verify()` against the compiled code of the commit under test, return a **non-zero exit code** if violations exist, and attach the result to a **required status check** that the target branch cannot bypass.

Within the scope of `SPRING_MODULITH_VERIFICATION_TESTING`, this gate protects structural boundaries before running `@ApplicationModuleTest`, event, database, and integration tests, which are typically more resource-intensive. This lesson focuses on how to **turn the verify command into a mandatory merge condition**, including JUnit, Maven/Gradle, GitHub Actions, required check configuration, and testing by intentionally introducing violations. This is not an introductory guide to Spring Modulith.

## 1. Defining a Trustworthy Gate

An `ApplicationModules.verify()` that runs on a laptop is only a **necessary condition**. To become a quality gate for every PR, four conditions must be met:

1. **Right target:** Spring Modulith discovers all modules that need protection, not just an accidentally leftover package.
2. **Actually executed:** The JUnit test containing `verify()` is discovered and executed by the test runner; it is not excluded by `@Disabled`, filters, profiles, or skip flags.
3. **Fail closed:** The exception from `verify()` propagates through JUnit → Maven Surefire/Gradle `Test` → process exit code → CI job; it is not swallowed by `try/catch` or `|| true` in the shell.
4. **Enforced at merge:** The job has a stable check name, triggers on **every PR**, and is configured as **required** in branch protection/rulesets.

```mermaid
flowchart LR
    PR["PR update"] --> TRIG["CI trigger"]
    TRIG --> JUNIT["ArchitectureVerificationTest"]
    JUNIT --> MOD["ApplicationModules.of(...).verify()"]
    MOD -->|"Valid"| OK["JUnit pass; exit 0"]
    MOD -->|"Violation"| FAIL["JUnit fail; exit != 0"]
    OK --> CHECK["Required check: architecture-verify"]
    FAIL --> CHECK
    CHECK --> DECISION{"Allow merge?"}
```

**Verified rules:** no **module dependency cycles**, no access to **internal APIs** of other modules in the closed module model, and compliance with `@ApplicationModule(allowedDependencies = ...)` when declared. Types allowed for access in **open application modules** are an intentional exception; additionally, certain jMolecules rules may be applied when the corresponding dependencies are present on the classpath.

**What this gate does not do:** start the Spring `ApplicationContext`, verify dependency injection, validate database transactions/SQL, ensure listeners handle events, or test Kafka/HTTP. Those runtime obligations require separate tests. `verify()` operates on the Java package/type dependency model; you should not assume it detects every link using reflection, string-based messaging, or HTTP requests.

### Observable PASS and FAIL Evidence

| Result | What CI Must Observe | Insufficient to Conclude |
| --- | --- | --- |
| PASS | JUnit verifier **ran** and passed; the check on the latest commit succeeded | Seeing a green job with zero tests executed |
| FAIL | JUnit shows exception/violation; non-zero test process; red check | Only logging a warning and returning exit 0 |
| MISSING | Test not found, no report, or no required check | Treating as PASS by default |
| SKIPPED | Test/job skipped via filter or condition | Treating architecture as verified |

Therefore, good design **does not only ask "is CI green?"** but also asks **"did CI run the right verifier on the right application graph?"**.

## 2. A JUnit Verifier Independent of Spring Context and Infrastructure

Given the example application:

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── orders/
│   ├── package-info.java
│   ├── OrderOperations.java
│   └── events/
│       ├── OrderPlaced.java
│       └── package-info.java
├── inventory/
│   ├── StockAvailability.java
│   └── internal/DatabaseStockAvailability.java
├── payments/
│   ├── PaymentGateway.java
│   └── internal/HttpPaymentGateway.java
└── notifications/
    ├── package-info.java
    └── internal/OrderPlacedListener.java

src/test/java/com/acme/shop/
└── ArchitectureVerificationTest.java
```

`ShopApplication` defines the root package:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Dependency rules can be declared in production code:

```java
// src/main/java/com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"inventory", "payments"}
)
package com.acme.shop.orders;
```

```java
// src/main/java/com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

```java
// src/main/java/com/acme/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.acme.shop.notifications;
```

Meaning: `orders` only references its allowed modules; `notifications` only references the `events` API group of `orders`. This is an example of a valid module graph that every PR must protect.

### Required Test

```java
// src/test/java/com/acme/shop/ArchitectureVerificationTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ArchitectureVerificationTest {

    @Test
    void allExpectedModulesAreDiscovered() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertAll(
            () -> assertTrue(
                modules.getModuleByName("orders").isPresent(),
                "orders module not found"),
            () -> assertTrue(
                modules.getModuleByName("inventory").isPresent(),
                "inventory module not found"),
            () -> assertTrue(
                modules.getModuleByName("payments").isPresent(),
                "payments module not found"),
            () -> assertTrue(
                modules.getModuleByName("notifications").isPresent(),
                "notifications module not found")
        );
    }

    @Test
    void moduleBoundariesMustRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

**Why use two checks?**

- `verify()` throws an exception when architectural violations are detected in the inferred application modules.
- `allExpectedModulesAreDiscovered()` prevents a form of **false green**: someone moves a package, deletes discovery configuration, or accidentally drops a module from the classpath, causing rules to stop running on the code meant to be protected.
- The test uses `org.junit.jupiter.api.Test`, and the class is named `*Test` so Maven Surefire picks it up under default configuration.
- Do not use `@SpringBootTest` or `@ApplicationModuleTest` on this class: **no context bootstrap, DataSource, broker, or HTTP client is needed** to analyze module structure.

The expected module list should be maintained whenever the team **intentionally adds/removes/renames modules**. You should not hard-code a count that accidentally blocks adding a valid module; however, you also should not merely assert `modules.stream().count() > 0`, as that check is too weak.

### Why Is Placing "Test Code in the Root Package" Useful?

The verifier is placed in the application's root package, not inside `orders`. `ApplicationModules.of(ShopApplication.class)` anchors the root package from which the module model is inferred, rather than relying on the test package. If a project has multiple Spring Boot apps or different multi-module layouts, **each application root needs an explicit verifier**; do not assume a single class automatically scans the entire monorepo.

## 3. Proving the Gate Actually Blocks Regressions: Intentional Red–Green

Do not roll out CI and only run an already-green commit. **Intentionally introduce an architectural violation in a test branch**, verify the verifier turns red, then revert it and verify it turns green.

### Case A: Importing an Internal Implementation

For example, `orders.internal.DefaultOrderOperations` originally only depends on the API:

```java
import com.acme.shop.inventory.StockAvailability;
```

Temporarily replace it with a **compilable** reference to a type located in:

```java
// VIOLATION ILLUSTRATION - do not commit.
import com.acme.shop.inventory.internal.DatabaseStockAvailability;
```

Assume that internal class is declared `public` so the Java compiler allows the import. In a closed application module, the type still belongs to an **internal package**; `verify()` must report improper API access.

**If the compiler already rejects the import because the class is package-private**, the test gate is still protected by the compile step, but that example **does not yet prove** whether the verifier catches a Java-legal module violation. To test the rule properly, you need a case that compiles and causes `verify()` to fail.

### Case B: Creating a Cycle Between Modules

Original graph:

```text
orders -> inventory
orders -> payments
notifications -> orders :: events
```

If production code in `inventory` references back to `orders.OrderOperations`, we get `orders → inventory → orders`. Even though both APIs are public, a cycle in the application module graph is an error that `verify()` must detect.

### Case C: Exceeding allowedDependencies

`orders` declared that it may only depend on `inventory` and `payments`. If a developer adds an import from `orders` to the API of `notifications`, that violates the allowlist even if the Java compiler accepts it.

| Temporary Violation | Expected Compile | Expected JUnit Verify | CI Check |
| --- | --- | --- | --- |
| Import public class in `inventory.internal` | PASS | **FAIL** – internal API access | Red |
| Create `orders ↔ inventory` cycle using public API | PASS | **FAIL** – cycle | Red |
| `orders` calls `notifications` API outside allowlist | PASS | **FAIL** – allowed dependency | Red |
| Revert violation, keep valid graph | PASS | PASS | Green |

### Red–Green Verification Procedure

1. Run the JUnit verifier on valid code and record the PASS result as a baseline.
2. Introduce a violation **in a test branch or temporary change**, without pushing to main.
3. Run the **exact CI command** (Maven or Gradle) and confirm a non-zero process exit code.
4. Check the logs to ensure they show details of the violated package/dependency edge, rather than a missing-JDK environment error.
5. Revert the change, re-run the same command, and confirm green.
6. Open a test PR or observe the required check on a real PR to confirm **branch protection prevents merging when the job is red**.

**Do not use `@Disabled`, `assumeTrue(false)`, `try/catch` that swallows exceptions, or log exceptions and ignore them.** All of these turn a broken architecture into a non-failing test.

## 4. Ensuring Maven and Gradle Actually Run ArchitectureVerificationTest

CI can only block errors if the test runner **discovers** `ArchitectureVerificationTest`. This is where many projects fail silently: the class is in the wrong source set, uses the wrong JUnit engine, gets filtered out, or only runs in a different integration task.

### 4.1. Maven: Test-Scope Dependencies and Surefire

A condensed Maven configuration, assuming the project manages versions via the Spring Boot/Spring Modulith BOM:

```xml
<!-- pom.xml, relevant dependencies snippet only -->
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

`spring-modulith-starter-test` provides the necessary test/verification APIs in standard Spring Modulith setups. Versions must be compatible with Spring Boot and JUnit in the project; do not attach arbitrary versions to the snippet above if the BOM is responsible for dependency management.

Verification commands in the **Maven module containing `ArchitectureVerificationTest`**:

```bash
# Run only the architecture test during development:
./mvnw -B -ntp -Dtest=ArchitectureVerificationTest test

# Verify the test runner does not silently skip the specified test:
./mvnw -B -ntp \
  -Dtest=ArchitectureVerificationTest \
  -Dsurefire.failIfNoSpecifiedTests=true \
  test

# Run the regular test suite (including the verifier if discovered):
./mvnw -B -ntp test
```

**Important note:** Maven Surefire discovers `Test*.java`, `*Test.java`, `*Tests.java`, and `*TestCase.java` by default. `ArchitectureVerificationTest` matches `*Test.java`. If renamed to `ArchitectureVerificationSpec` without configuring includes, the test may not run.

`-Dsurefire.failIfNoSpecifiedTests=true` causes a **targeted test** command to fail if no tests match. When running the **entire test suite**, do not assume Surefire fails when there are no tests at all: `failIfNoTests` typically defaults to `false`. You can enable `failIfNoTests=true` **in a module required to have tests**, but should not blindly apply it across a multi-module reactor where many modules legitimately contain no tests.

**Multi-module Maven:** running `-Dtest=ArchitectureVerificationTest` from the reactor root with `-am` can cause dependent modules without a test of that name to fail, even when the application module containing the test is valid. Do not fix this by setting `surefire.failIfNoSpecifiedTests=false` across all modules without separately checking the module that owns the verifier. Options include:

- Run the specified test from the module that contains it, after internal dependencies have been built/resolved.
- Or run `mvn test` in the reactor and verify the report of the **application module** shows the verifier test actually executed.
- Or define a dedicated build profile/job for architecture tests, with fail-on-missing enabled on the module owning the test.

### 4.2. Gradle: JUnit Platform and Test Task

Kotlin DSL example for a project with Java/Spring Boot plugins and appropriate dependency management:

```kotlin
// build.gradle.kts, relevant parts only.
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
}

tasks.test {
    useJUnitPlatform()
}
```

Verification commands:

```bash
# Run only the JUnit verifier (single Gradle project):
./gradlew test --tests '*ArchitectureVerificationTest'

# Run all tests discovered by the test task:
./gradlew test

# Standard Java plugin build gate if check depends on test:
./gradlew check
```

Gradle `--tests` can filter by fully-qualified class name; when a filter is set with no matching tests, standard test filtering reports an error. Even so, a `test` task not properly configured for JUnit Platform or lacking test sources **can be skipped**. Therefore, do not rely solely on the exit code; inspect the **JUnit XML/HTML report** to verify `ArchitectureVerificationTest` ran.

### 4.3. Rely on Reports, Not Just Terminal Logs

| Build Tool | Typical Report Location | Signal to Verify |
| --- | --- | --- |
| Maven Surefire | `target/surefire-reports/TEST-*.xml` | Contains `ArchitectureVerificationTest` testcases, zero failures/errors |
| Gradle `test` | `build/test-results/test/TEST-*.xml` | Contains exact testcases, task was not SKIPPED |
| JUnit test invocation | CI process result | Exit code 0 when valid, nonzero on violation |

Report paths change when using multi-module setups or custom test tasks. Archiving reports and confirming test existence catches a gate that **"succeeds because it ran nothing"**.

## 5. GitHub Actions: Architecture as a Check Running on Every PR

The following example is for a **single-application Maven repository**. In multi-module repositories, adjust the `run` command and report path to point to the module owning `ArchitectureVerificationTest` (section 7).

```yaml
# .github/workflows/modulith-architecture.yml
name: modulith-architecture

on:
  pull_request:
  merge_group:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  architecture-verify:
    name: architecture-verify
    runs-on: ubuntu-latest
    timeout-minutes: 10

    steps:
      - name: Checkout pull request
        uses: actions/checkout@v7

      - name: Install Java
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '21'
          cache: maven

      - name: Verify application module boundaries
        run: >-
          ./mvnw -B -ntp
          -Dtest=ArchitectureVerificationTest
          -Dsurefire.failIfNoSpecifiedTests=true
          test

      - name: Keep JUnit evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: architecture-junit
          path: target/surefire-reports/TEST-*.xml
          if-no-files-found: error
```

What the workflow **intentionally does**:

1. `pull_request` has no `paths` filter: PRs that only modify docs, migrations, build configuration, or code all trigger the gate.
2. `merge_group` supports the check when the repository uses GitHub **merge queue**; this is a **different** event from `pull_request`.
3. `push` to `main` serves as a **post-merge** verification layer, not a substitute for the PR check requirement.
4. `permissions: contents: read` is sufficient for checkout/testing on normal PRs, without needing write tokens or production secrets.
5. A stable job name **`architecture-verify`** so required status checks can be configured by exact name.
6. The command runs **the exact JUnit verifier** and requires failure if the test is not found.
7. `if: always()` ensures reports are uploaded even when the check fails; `if-no-files-found: error` prevents reports from silently vanishing. When the build fails before running tests, missing reports are also reflected as a failed job state.

**Security practice:** the example uses GitHub Actions major version tags supported by documentation. In environments with strict supply-chain policies, pin actions by **approved full commit SHA** instead of major tags and update SHAs through a controlled process. Never run untrusted PR code with `pull_request_target` combined with a write-privileged token.

### Variant for Gradle Projects

Keep the triggers, `permissions`, job name, and branch protection from the Maven workflow, but replace the tool/test steps with:

```yaml
# Replace Maven setup with these steps in the equivalent job.
- name: Install Java
  uses: actions/setup-java@v6
  with:
    distribution: temurin
    java-version: '21'

- name: Configure Gradle
  uses: gradle/actions/setup-gradle@v6

- name: Verify application module boundaries
  run: ./gradlew test --tests '*ArchitectureVerificationTest' --no-daemon

- name: Keep JUnit evidence
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: architecture-junit
    path: build/test-results/test/TEST-*.xml
    if-no-files-found: error
```

This is a **steps snippet**, not a standalone workflow. In multi-project Gradle builds, you may need `:app:test` or the corresponding task; a wildcard test filter applied across all `test` tasks of multiple subprojects can cause subprojects **not containing that test** to fail. Select **the exact task owning the verifier**, then inspect that task's report.

## 6. Required Status Check: Running CI Is Not Enough to Block Merge

**Important:** adding a workflow file only causes the check to be created; it **does not automatically become a merge requirement**. A repository administrator must configure branch protection or a ruleset for every protected target branch.

Procedure on GitHub:

1. Go to repository **Settings → Rules → Rulesets** (or **Branches → Branch protection rules** depending on UI/permissions).
2. Select the protected branches (e.g., `main`, `release/*`).
3. Enable **Require status checks to pass before merging**.
4. Select the **`architecture-verify`** check from a workflow that has previously run and save the configuration.
5. Do not allow arbitrary bypasses; review roles/bots permitted to bypass rules per organizational policy.
6. If using a merge queue, require the check on **merge group** and keep the `merge_group` trigger in the workflow.
7. Push a PR with an intentional architectural violation to confirm the red check **actually blocks merging**.

### Three Pitfalls of Required Checks

| Situation | Possible Behavior | How to Guard |
| --- | --- | --- |
| Workflow skipped due to `paths`/branch filter | Required check may stay **Pending**, leaving the PR unmergeable | Do not path-filter mandatory verifiers |
| **Job** skipped by `if: ...` | GitHub may report the job check as **Success/Skipped**, still satisfying the required check | Do not put conditional skips on the `architecture-verify` job |
| Job only runs via `workflow_dispatch` | Check may not satisfy PR required status conditions | Use appropriate `pull_request` trigger |
| Check only ran on an old commit | PR has new commits; old result no longer represents new code | Require the check to be valid on the appropriate head/merge commit |
| Same check name from two workflows | Source check unclear; required status may become ambiguous | Use a **unique and stable** job/check name |
| Merge queue does not emit `merge_group` | Required check never appears on the merge group | Add the `merge_group` trigger |

Additionally, if a required job depends on `needs: [other-job]` and the upstream job fails, the required job may be **skipped**; do not let a "skipped" status accidentally satisfy the merge condition. In this example, the verifier is an **independent job**, with no dependency on Docker, databases, or other integration jobs.

### Proving the Required Check Flow

```text
PR #42, commit A
  architecture-verify  PASS    → Mergeable if other checks pass

PR #42, commit B (adds inventory.internal import)
  architecture-verify  FAIL    → Cannot merge

PR #42, commit C (fixes import)
  architecture-verify  PASS    → Gate reopens per ruleset
```

It does not count as "running on every pull request" if CI only runs when `src/main/java/**` changes. Edits to `pom.xml`, `build.gradle.kts`, source sets, or test filtering can also drop the verifier from the build, so those very changes need the gate even more.

## 7. Multi-Module Repositories: Don't Verify an Incomplete Graph

In repositories with multiple Maven/Gradle modules, two concepts must be distinguished:

- **Build module:** a Maven/Gradle project producing a separate artifact, such as `:shop-app`, `:inventory-lib`.
- **Spring Modulith application module:** a business package area inferred by `ApplicationModules`, such as `com.acme.shop.orders` or `com.acme.shop.inventory`.

A Maven module does not automatically equal an application module, and vice versa. One application can deploy multiple application modules within **a single build artifact**, or pull code from multiple build modules onto the application classpath.

### Multi-Gradle Subproject Example

```text
shop-repository/
├── settings.gradle.kts
├── shop-app/
│   └── src/
│       ├── main/java/com/acme/shop/ShopApplication.java
│       └── test/java/com/acme/shop/ArchitectureVerificationTest.java
├── inventory-lib/
│   └── src/main/java/com/acme/shop/inventory/...
└── payments-lib/
    └── src/main/java/com/acme/shop/payments/...
```

If `shop-app` declares runtime/test dependencies on `inventory-lib` and `payments-lib`, those types can reside on the test runtime classpath for `ApplicationModules.of(ShopApplication.class)` to analyze. If a dependency is missing or a package lies outside the scanned root, a group of modules may **not appear** in the model.

**Therefore, the `expectedModulesAreDiscovered` test is not decorative.** It blocks the following failure mode:

```text
PR changes dependencies:
  shop-app no longer sees inventory-lib

Verifier only sees:
  orders + payments + notifications

verify() may PASS on the remaining graph
but expectedModulesAreDiscovered() FAILS because inventory is missing.
```

Gradle command targeting the task in the project owning the verifier:

```bash
./gradlew :shop-app:test \
  --tests 'com.acme.shop.ArchitectureVerificationTest'
```

The `:shop-app:test` path is **illustrative** and must be replaced with the actual subproject name. With multi-module Maven, target the right module with `-pl`, ensure reactor dependencies are built/resolved, and verify the report in `shop-app/target/surefire-reports`. Do not apply `-Dtest=ArchitectureVerificationTest` across all reactor modules and disable `no specified tests` globally to mask the error; that is precisely how a gate turns falsely green.

### Multiple Application Roots

If a repository contains:

```text
com.acme.shop.ShopApplication
com.acme.billing.BillingApplication
```

then `ApplicationModules.of(ShopApplication.class)` does not automatically verify all of `BillingApplication`. **Two verifiers** or a test explicitly calling `verify()` for each root is required:

```java
@Test
void allBusinessApplicationsStayModular() {
    ApplicationModules.of(ShopApplication.class).verify();
    ApplicationModules.of(BillingApplication.class).verify();
}
```

This is a **test snippet**, assuming both application classes exist and the test class sees both on its classpath. If an application is split across multiple build modules or uses special root/discovery configuration (`ApplicationModuleSource`, shared modules, named interfaces), the test must use the **project's official discovery configuration**, rather than inferring the entire graph from directory names.

### Don't Make the Check Unnecessarily Heavy

An architecture verifier only needs **compiled classes and verification dependencies**; it does not need to boot a Spring `ApplicationContext`, run Flyway, Testcontainers, or `@ApplicationModuleTest`. For large CI setups:

1. Place the verifier in its own lightweight source set/test task.
2. Allow required build dependencies to be compiled/cached.
3. Run the architecture job in parallel with runtime integration jobs.
4. Keep expected-module assertions tight enough for critical application roots.

Spring Modulith also offers **change-aware test execution** for certain module tests when using optional extensions. That is a separate optimization from the requirement to **verify the entire architecture on every PR**. Do not put the architecture quality gate behind an "unchanged module so skip" condition unless you have independent evidence and checks guaranteeing the verifier always runs.

## 8. Reading Verify Errors and Fixing Root Causes Instead of Bypassing the Gate

When `verify()` reports an error, the first question to ask is **which dependency edge in production code caused the violation?** Do not start by changing GitHub Actions or adding mocks to `@ApplicationModuleTest`.

### Diagnosis Patterns by Violation Type

| Signal from Verifier | Where to Investigate | Valid Fix Direction |
| --- | --- | --- |
| Cycle `orders → inventory → orders` | Constructors, method parameters, static references, event types | Invert dependency direction, introduce a public port, or use events to decouple |
| Import `inventory.internal.*` | `inventory` module's boundary is being breached | Replace with public API in base package or exposed named interface |
| `allowedDependencies` rejects `notifications` | `orders/package-info.java` and newly added imports | Remove unwanted dependency; expand allowlist only with an architectural decision |
| Expected module vanished | Root scan, package move, Maven/Gradle runtime classpath | Restore discovery/dependency or update the model in a controlled way |
| New jMolecules rule appears after upgrade | Classpath, dependency versions, and optional rule DSL | Understand the new rule, update domain design or approved configuration |

### Distinguishing Violations from Infrastructure Errors

| CI Output | Classification |
| --- | --- |
| Test failed because `ApplicationModules.verify()` threw a violation | **Architectural violation** requiring code/rule fix |
| `NoClassDefFoundError` when constructing `ApplicationModules` | Dependency/classpath/build error, **not yet an architectural conclusion** |
| Maven/Gradle reports no tests found | Misconfigured gate, **verification did not run** |
| CI runner fails to download dependencies | Infrastructure failure; PR must still be blocked until a rerun passes |
| Test skipped due to JUnit filter | Misconfigured gate, not a PASS |

Some Spring Modulith versions support analyzing violations without throwing immediately via `detectViolations()`:

```java
// API snippet for versions providing detectViolations().
ApplicationModules.of(ShopApplication.class)
        .detectViolations()
        .throwIfPresent();
```

For CI, this call **must still throw when violations exist**. `verify()` is a more concise API for a mandatory gate. `detectViolations()` is useful when you need to process or format detailed diagnostics, but if violations are filtered out, there must be a clearly reviewed exception policy—never a `true`/broad ignore filter that turns all errors into PASS.

### Why "Just Edit the Allowlist" Is Usually the Wrong Reaction

Suppose `orders` imports `notifications.internal.EmailRepository`. A wrong workaround is editing:

```java
// NOT RECOMMENDED just to make the test green.
@ApplicationModule(allowedDependencies = {"inventory", "payments", "notifications"})
```

Adding `notifications` to `allowedDependencies` **does not make an internal package public API** in a closed module model. Nor does it resolve a cycle if `notifications` already depends on `orders`. You need to revisit the **dependency direction design**, public API, or event mechanisms, rather than treating allowlist expansion as an "automatic fix".

### When Is an Architectural Exception Acceptable?

If migrating a legacy monolith with temporary relationships that cannot be fixed immediately:

1. Document the specific edge/violation, reason, and owner.
2. Attach an issue/deadline for resolution; do not open a wildcard for an entire module.
3. Scope the exception strictly to what is needed if the API/version supports it.
4. Keep `verify()` or `throwIfPresent()` enforced for **all other violations**.
5. Remove the exception once refactoring completes; verify the gate still turns red on other violations.

Never choose `try { verify(); } catch (Exception ignored) {}`: that is no longer an architecture gate.

## 9. Separating the Architecture Gate from Runtime Gates for Fast, Reliable CI

**Running `ApplicationModules.verify()` on every PR does not mean using it to replace every other type of test.** The scope of `SPRING_MODULITH_VERIFICATION_TESTING` needs two parallel tracks: structural and runtime.

```mermaid
flowchart TB
    PR["Every pull request"] --> ARCH["Required: architecture-verify<br/>ApplicationModules.verify()"]
    PR --> MODULE["Module tests<br/>@ApplicationModuleTest"]
    PR --> INTEGRATION["DB, event, HTTP, broker integration"]
    ARCH --> POLICY["Merge policy / required checks"]
    MODULE --> POLICY
    INTEGRATION --> POLICY
    POLICY --> RESULT{"Required checks valid?"}
    RESULT -->|"No"| BLOCK["Block merge"]
    RESULT -->|"Yes"| MERGE["Allow merge per policy"]
```

| Gate | What It Proves | Required Infrastructure | PR Nature |
| --- | --- | --- | --- |
| **Architecture** | Cycles, internal APIs, allowed dependencies, module discovery | Compile + JUnit; **no Docker needed** | **Every PR, required** |
| `@ApplicationModuleTest` | Bean wiring/logic within module scope, event producer `PublishedEvents` | Spring TestContext, possibly fakes/mocks | Required per coverage strategy |
| Database/transaction | Mappings, constraints, SQL, commit/rollback | Test DB/Testcontainers | Required for critical persistence changes |
| Event consumer | Listeners and side effects, post-commit/retry handling | Transaction/event infrastructure | Required for critical event flows |
| HTTP/broker integration | Serialization, endpoints, delivery, contracts | Mock server or test broker | Required per risk policy |

### Why Must the Architecture Job Be Independent?

If the architecture verifier is placed behind a failing Docker integration job, the architecture may **never be checked**. Separating them helps:

- Get fast architectural feedback without noise from database/network tests.
- Run even when the Docker daemon or broker is unavailable.
- Clearly see whether a PR is blocked due to a **module violation** or **runtime infrastructure**.
- Allow teams to expand integration tests without slowing down architectural feedback.

### Should the Architecture Verifier Run Twice?

A project may run the verifier inside full `mvn test` and in a separate job. Re-running it usually costs very little compared to starting a database, though it is not strictly necessary if **an independent check already runs the full verifier, produces a report, and is required**. What matters is that **no merge path bypasses verification**, rather than counting how many times `verify()` is invoked.

### A Fast Gate That Isn't Too "Clever"

Do not optimize it to "only run when `package-info.java` changes". A change in **any Java class** can introduce a new import, cycle, or disallowed dependency. Even changes to Gradle/Maven dependencies, module source sets, or plugins can alter which modules are recognized.

Given the low cost of architecture verification, **running the full graph on every PR** is the easiest approach to audit with the fewest edge cases. CI dependency/artifact caching speeds it up without narrowing the scope of the check.

## 10. Hands-on Exercise: Build the Gate, Turn It Red, and Verify Merge Is Blocked

### Practice Task

With the `ShopApplication` app containing `orders`, `inventory`, `payments`, and `notifications`:

1. Create the JUnit `ArchitectureVerificationTest` as in section 2, with **two `@Test` methods**: expected modules and `verify()`.
2. Choose Maven Surefire or Gradle JUnit Platform and ensure the test is properly discovered.
3. Create a GitHub Actions job named **`architecture-verify`**, triggered on `pull_request` without path filtering; add `merge_group` if using a merge queue.
4. Enable the required status check on `main` and any protected release branches.
5. Run a baseline on a violation-free PR; verify both tests appear in the JUnit XML.
6. Introduce a compilable `inventory.internal` reference into `orders` in a test PR; verify the verifier fails and GitHub blocks merging.
7. Revert the violation; verify the PR transitions from red to green on the **new commit**.
8. Perform a negative test for the missing-test path: temporarily rename the test or misconfigure the filter, and confirm the CI command reports **no tests/reports found** rather than a false success.

### Self-Check Questions

| Question | Expected Answer |
| --- | --- |
| Why not rely only on `@ApplicationModuleTest`? | Runtime module tests do not replace `verify()` across the full dependency graph |
| Why must the expected module list be asserted? | Prevents `verify()` from running on an incomplete graph and still PASSING |
| Is a green job with no JUnit XML trustworthy? | Not yet; you must verify the test actually executed |
| Why might a class named `ArchitectureVerificationSpec` be ignored by Maven? | Does not match default Surefire patterns unless includes are configured |
| Why not use a `src/main/java/**` path filter for a required gate? | Build/test/discovery changes also matter, and the check might never appear |
| Can a job with `if: false` reporting skipped/success open the merge path? | Yes; never use conditional skips on required jobs |
| What additional event does a merge queue need? | `merge_group`, separate from `pull_request` |
| Are Kafka/PostgreSQL needed to run `verify()`? | No, it is static module verification on compiled classes |
| Does simply adding `notifications` to `allowedDependencies` legitimize `notifications.internal`? | No; internal access and cycles are independent rules |
| Why can running from a monorepo root yield incomplete results? | The test classpath/application root might not include every module needing verification |
| Which CI chain must turn red on a violation? | JUnit verifier → nonzero build runner → `architecture-verify` job fails |
| After reverting, can the check from the old commit be used? | No; the required check must be valid on the revision/merge commit being evaluated |

### Quality Gate Acceptance Checklist

- [ ] `ArchitectureVerificationTest` class resides in the test source set of the right application.
- [ ] The test uses `ApplicationModules.of(ShopApplication.class).verify()`, without swallowing exceptions.
- [ ] Assertions exist for the application modules that must be discovered.
- [ ] Spring Modulith/JUnit/ArchUnit dependencies are compatible; test runner executes JUnit Jupiter.
- [ ] Maven/Gradle filters and tasks cannot silently skip the verifier.
- [ ] JUnit XML/reports prove the verifier ran on the commit under test.
- [ ] CI runs on **every `pull_request`**, with no path filters or `if` conditions skipping the job.
- [ ] `merge_group` trigger is present if the repository uses GitHub merge queue.
- [ ] The `architecture-verify` check is **required** in the corresponding ruleset/branch protection.
- [ ] The architecture job does not depend on Docker, databases, brokers, or runtime integration jobs.
- [ ] At least **one compilable violation** has been tested, observing job failure + blocked merge.
- [ ] The test has been re-run and passed after fixing the violation on a new commit.
- [ ] Multi-module repositories verify the proper application roots and runtime classpath.
- [ ] Other runtime gates continue to protect `@ApplicationModuleTest`, database, events, and integrations.

**Conclusion:** "Running `ApplicationModules.verify()` on every pull request" is not just dropping a Java command into CI. The gate must **see all modules, actually run JUnit, fail when architecture breaks, produce verifiable reports, and act as a required check on protected branches**. An intentional violation must turn the PR red and block merging; only after fixing it may the new commit turn green. That is how architectural rules become a continuously enforced engineering contract.

### References

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Application Module Fundamentals and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Apache Maven Surefire — Inclusions and Exclusions of Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html)
- [Apache Maven Surefire — Test goal parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Gradle — Testing in Java and JVM projects](https://docs.gradle.org/current/userguide/java_testing.html)
- [Gradle — GitHub Actions integration](https://docs.gradle.org/current/userguide/github-actions.html)
- [GitHub — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [GitHub — Required status checks and troubleshooting](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)
- [GitHub — About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)
