# Running verify Once and Skipping It in CI

A development team has just split a Spring Boot application into application modules using Spring Modulith. On the day the refactor is completed, the whole team runs `ApplicationModules.of(ShopApplication.class).verify()` on their local machines and gets a green result. Two weeks later, a pull request adds an import from `orders` to `payments.internal` as a “quick fix” for a business bug. Because **there is no longer a verify step in CI**, the code is merged, the module boundary is broken, and subsequent changes begin creating circular dependencies.

The mistake to avoid is **treating a single passing verify run as a permanently valid architectural certificate**. `verify()` only checks **the state of the code at the time of that run**. Any subsequent commit, dependency, package move, or module configuration change can alter the result. For architectural rules to take effect, verification must become a **repeatable quality gate that cannot be accidentally skipped and provides evidence that the test is actually executed by CI**.

This lesson is in the **Common Mistakes** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module aims to verify application boundaries using `ApplicationModules` and dependency rules, practice `@ApplicationModuleTest`, test events/databases/integrations, and use CI to prevent invalid dependencies and regressions. This lesson focuses **exclusively** on the mistake of *running verify once and skipping it in CI*: symptoms, configuration, tests proving the gate works, and an operational checklist, without repeating the Spring Modulith introduction.

## 1. Why One Green Verify Run Is Not Enough

`ApplicationModules.verify()` operates on the module structure and dependencies **at run time**. It does not “lock” the repository or automatically enforce a policy on the main branch.

| Milestone | Activity | Result without a CI gate |
| --- | --- | --- |
| Day 1 | Refactor into `orders`, `payments`, `inventory`; run `verify()` | Architecture at commit A is valid |
| Day 5 | Add an interface to `payments.internal`; `orders` imports it | Commit B may violate encapsulation |
| Day 10 | Add a callback so `payments` calls `orders` | A cycle may arise |
| Day 12 | PR runs only business unit tests, skipping architecture tests | PR stays green if other tests see no error |
| Day 15 | Main branch contains invalid dependencies | Subsequent refactoring is harder; changes ripple across modules |

```mermaid
flowchart LR
    A["Commit A<br/>verify PASS"] --> B["Commit B<br/>add invalid import"]
    B --> C["PR pipeline<br/>skips verify"]
    C --> D["Merge"]
    D --> E["Module boundary broken"]
    B -.-> G["CI runs ModularityTests"]
    G --> F["verify FAIL<br/>blocks merge"]
```

**The problem is not that `verify()` is insufficiently powerful**, but that the organization **does not enforce it at the change-control point**. Developers running it manually when they remember is useful for early feedback, but it does not replace a mandatory quality gate on pull requests and protected branches.

A good workflow has two layers: **local tests** for fast detection while writing code, and a **CI required check** to ensure every change passes the same rules before merging.

## 2. Understanding Exactly What `verify()` Checks and Does Not Check

In a properly recognized Spring Modulith module structure, `ApplicationModules.verify()` checks the architectural rules supported by the framework, specifically:

1. **No dependency cycles** between application modules.
2. **No access to another module's implementation packages** violating its published API/named interfaces.
3. **Compliance with `allowedDependencies`** if a module declares dependency restrictions.

A typical scenario:

```text
com.example.shop
  ShopApplication
  orders
    OrderApi.java
    internal/OrderService.java
  payments
    PaymentApi.java
    internal/PaymentLedger.java
  inventory
    StockFacade.java
    internal/StockRepository.java
```

By default, packages at the module root level are typically the API, while subpackages such as `payments.internal` are implementation details that should not be imported by other modules. If you want to expose a specific package, intentionally design a named interface instead of opening up all internals.

### Limitations to State Clearly to Avoid Misplaced Expectations

| What `verify()` helps detect | What requires dedicated tests/mechanisms |
| --- | --- |
| Java dependencies causing a cycle in the module graph | Bean wiring/runtime startup failures |
| Invalid references into another module's internal API | Whether events are processed by consumers |
| Violations of declared `allowedDependencies` | Whether transactions commit/rollback properly |
| Module exposure violations under the applied model | Whether Kafka/AMQP brokers receive messages |
| Certain static dependencies via bytecode/type references | Dynamic coupling via bean names, reflection/configuration hard to see via static analysis |

When an application uses reflection, bean-name/string-based lookup, resources, or a service locator, consider adding corresponding reviews and tests; **do not claim that `verify()` detects every runtime dependency**.

In this module, `@ApplicationModuleTest`, event/database/broker integration tests, and architecture tests **complement one another**. The mistake of “verifying only once” is not cured by lumping everything into a heavy `@SpringBootTest`; on the contrary, keep **a fast, targeted architecture test** and run it consistently.

## 3. Packaging `verify()` as a Repeatable JUnit Test

A manual call in `main()` or a script not invoked by CI is easily forgotten. A more reliable approach is placing the assertion in a **JUnit Jupiter test** within the application's test source set:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesArchitecturalBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

**Why does this pattern matter?**

- `ShopApplication.class` is the root class of the modular monolith application being checked. It is not an arbitrary class tucked inside a submodule.
- `ModularityTests` lives under `src/test/java` and uses JUnit Jupiter's `@Test`; the test engine can discover it when properly configured.
- Any violation detected by `verify()` causes the test method to **throw an exception/assertion failure**, turning the build red.
- `@SpringBootTest` is not required just to run `ApplicationModules.of(...).verify()`. This check relies on the model/module discovery and does not require creating the full Spring application context.
- Do not “fix” errors with `try { verify(); } catch (Exception e) { log.warn(...); }` and still let it PASS.

A dangerous anti-pattern:

```java
@Test
void appearsToVerifyButSilentlyIgnoresFailures() {
    try {
        ApplicationModules.of(ShopApplication.class).verify();
    } catch (RuntimeException ex) {
        System.out.println("Module verification failed: " + ex);
        // WRONG: does not fail the test; CI can still pass.
    }
}
```

**Architecture tests must fail when violations are detected.** If a rule is intentionally relaxed, update the design/module declaration properly and perform code review; do not swallow errors or disable the test to clear the path for merging.

### Checking Scan Scope

Ensure `ShopApplication` is the true root and that the packages to be checked fall within Spring Modulith's discovery scope. If the wrong root class is chosen or modules sit outside the recognized area, the test may PASS while **not scanning the modules it is assumed to check**.

A concrete review action: when adding a new module, confirm it is discovered in the module model and run a **negative probe** (Section 8) once to verify that an invalid dependency to that module is caught. Do not infer from file names or the fact that Java code compiles that the module model covers the entire repository.

## 4. Illustrating a Regression That CI Must Catch

Suppose `orders` is allowed to call the public API of `payments`, but must not touch the internal logic of `payments`:

```java
// payments/PaymentApi.java
package com.example.shop.payments;

public interface PaymentApi {
    boolean isPaid(java.util.UUID orderId);
}
```

An invalid change:

```java
// orders/internal/OrderService.java
package com.example.shop.orders.internal;

// ANTI-PATTERN: depends on another module's implementation package.
import com.example.shop.payments.internal.PaymentLedger;

class OrderService {
    private final PaymentLedger ledger;

    OrderService(PaymentLedger ledger) {
        this.ledger = ledger;
    }
}
```

So that a compilation error does not mask the architectural goal, suppose `PaymentLedger` is declared `public` in the `payments.internal` package. The Java compiler **may allow the import**, yet this is still a reference violating the designed module boundary. `ApplicationModules.verify()` must be allowed to check and fail the test if `payments.internal` is not a published API.

Fixing according to the design:

```java
// orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.payments.PaymentApi;

class OrderService {
    private final PaymentApi payments;

    OrderService(PaymentApi payments) {
        this.payments = payments;
    }
}
```

Another kind of mistake is a **dependency cycle**:

```text
orders  --uses payments.PaymentApi--> payments
payments --uses orders.OrderApi----> orders

Cycle: orders -> payments -> orders
```

Even when both `PaymentApi` and `OrderApi` are in public packages, a dependency cycle remains a problem to check. Do not think that declaring bidirectional `allowedDependencies` will automatically legitimize a cycle; you must change the design or split contracts/modules along a proper dependency direction.

### `allowedDependencies` Is Only a Policy, Not a Loophole

If the `orders` module is only allowed to depend on `payments` and `inventory`:

```java
// orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {"payments", "inventory"}
)
package com.example.shop.orders;
```

Such a declaration **restricts which modules `orders` may use**; it does not create dependencies on its own, does not eliminate dependency cycles, and does not permit importing `payments.internal` if the internal package has not been validly exposed.

If someone tries to fix a broken build by substituting an overly broad wildcard/configuration or removing `allowedDependencies` without review, CI may turn green, but **the architecture's rules have been loosened**. Every change to a module declaration should be treated as an architecture policy change.

## 5. Ensuring the Test Is Actually Discovered by the Build Tool

A JUnit file existing in the repository does not mean it **has run in CI**. This mistake occurs frequently when teams use filters, separate source sets, or class names that do not match discovery patterns.

### Maven: Surefire and Failsafe Have Different Scopes

With Maven, a test named `ModularityTests` located in `src/test/java` using JUnit Jupiter is suitable for execution via **Surefire** in the `test` phase, provided plugins/dependencies are configured compatibly.

```bash
# Run all tests in the test phase:
./mvnw -B -ntp test

# Or a fuller lifecycle (when the project configures appropriate plugins):
./mvnw -B -ntp verify

# Run only the verification test when reproducing quickly on the owning module:
./mvnw -B -ntp -Dtest=ModularityTests test
```

**These commands are reference documentation for developers, not commands executed while authoring this lesson.**

If you name the test `ModularityIT` and only run `mvn test`, that class may belong to the **Failsafe integration tests** suite and will not be executed if the plugin is not configured. You cannot infer “CI runs Maven” to mean “CI runs every test.”

Notes:

- Check the JUnit Jupiter engine, Surefire version, and appropriate Spring Modulith dependencies.
- Check `-DskipTests`, `-Dmaven.test.skip=true`, or `<skip>` configurations in plugins.
- Check `<excludes>`/`<includes>` and active profiles.
- In a **multi-module Maven build**, the test must reside in the module containing the source set to scan; running the command in the wrong module may fail to check the proper application root.
- Inspect the test report, not just the “BUILD SUCCESS” log.

In a typical Surefire configuration, JUnit XML reports are written under `target/surefire-reports`. Confirm that `ModularityTests` was executed with a **non-zero test count**; do not just check an old XML file left over from a previous build.

### Gradle: JUnit Platform and Executed Tasks

With Gradle/Kotlin DSL:

```kotlin
// build.gradle.kts
tasks.test {
    useJUnitPlatform()
}
```

Example commands:

```bash
# Run JUnit tests in the main test task:
./gradlew test --no-daemon

# Run ModularityTests specifically when investigating:
./gradlew test --tests "*ModularityTests" --no-daemon
```

Do not run `./gradlew build -x test` and then mark the architecture gate as complete. Similarly, if using separate source sets or test suites, verify whether `test` includes `ModularityTests`; if not, CI must invoke **the right task** matching the actual configuration.

**Verification checkpoint:** run logs and JUnit reports must show that `verifiesArchitecturalBoundaries` ran. A build command returning exit code 0 is insufficient if the test was skipped, undiscovered, or excluded.

## 6. Turning JUnit Verification into a Mandatory CI Job

Example with **GitHub Actions** for a Maven project using JDK 21:

```yaml
# .github/workflows/module-architecture.yml
name: module-architecture

on:
  pull_request:
  push:
    branches:
      - main
  # Only needed when the repository uses GitHub merge queue.
  merge_group:

permissions:
  contents: read

jobs:
  modulith-verification:
    name: Verify module boundaries
    runs-on: ubuntu-latest
    timeout-minutes: 15

    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Run unit and module architecture tests
        run: ./mvnw -B -ntp test

      - name: Upload Surefire reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: surefire-reports
          path: "**/target/surefire-reports/*"
          if-no-files-found: warn
```

**This is a sample workflow**; adjust JDK, Maven wrapper, repository layout, caching, and action versions according to project policy. If the repository uses Gradle, replace the test step with `./gradlew test --no-daemon` and configure caching/reports accordingly. You do not need to install Kafka just to run a standalone `ApplicationModules.verify()` test.

### Why Use Both `pull_request` and `push`?

- **`pull_request`:** detects violations **before merging**, where change control is most effective.
- **`push` to `main`:** re-checks the state of the main branch and catches cases where code is updated via another path under granted permissions.
- **`merge_group`:** if using **merge queue**, required checks must be able to run on merge group events, rather than running only on the PR branch and ignoring queue results.

Do not add overly narrow `paths` filters just to “save CI minutes” without proving they cover **every dependency-changing path**, including source code, `package-info.java`, dependency/build configuration, and generated code. A source change that fails to trigger the job means the gate is no longer trustworthy.

### Use the Real Exit Code of the Test

CI must behave as follows:

```text
ModularityTests passes
    -> Maven test exit code 0
    -> CI job PASS

ModularityTests fails
    -> Maven test exit code non-zero
    -> CI job FAIL
    -> required check blocks merge
```

Do not write:

```bash
# ANTI-PATTERN: masks the exit code, turning failure into green.
./mvnw -B -ntp test || true
```

Similarly, do not put `continue-on-error: true` on the **mandatory architecture check step**, or merely emit a log warning instead of letting the test throw an error. Artifact upload can use `if: always()` to preserve diagnostics, but a successful upload **must not alter the failed status of the test step**.

### Do Not Couple Verification to Running the Full Application

`ApplicationModules.of(ShopApplication.class).verify()` is static architecture verification and does not need broker/database test infrastructure. Separating this job from heavy integration tests can provide fast feedback; however, ensure the quality gate still runs all necessary tests per the overall CI strategy. In the pipeline above, `mvn test` still runs other Surefire tests; if you want a separate architecture job, configure filtering in a **verifiable** way within the specific Maven reactor.

## 7. Green CI Is Still Not Enough If Merging Is Not Blocked

A CI job may run correctly yet **remain purely advisory**: the PR displays an error while someone with permissions merges directly anyway, or branch protection does not require that job's status.

To turn verify into a **control gate**, configure your repository hosting platform:

1. **Branch protection/ruleset** for target branches such as `main`.
2. Enable **require status checks before merging** with the exact check/job `Verify module boundaries` (matching the actual display name).
3. Configure merges to be allowed only when the check succeeds and the branch is up to date per policy.
4. Restrict admin bypass/direct merges if policy mandates required checks.
5. If using **merge queue**, ensure the workflow handles `merge_group` and queue results are properly enforced.
6. Verify effectiveness with an intentionally failing test PR.

**Having `pull_request` in YAML does not automatically block merges.** The trigger only determines when the job runs; whether the outcome is **mandatory** is governed by rulesets/branch protection and platform enforcement permissions.

### Subtle Bypass Paths That Are Easy to Miss

| Situation | Risk | Mitigation |
| --- | --- | --- |
| Reviewer merges manually when check is red | Broken architecture enters main branch | Required check and restricted bypass |
| PR changes base branch to an unprotected branch | Gate can be sidestepped | Rulesets covering release branches |
| CI workflow is disabled or deleted | Architecture checks cease | Workflow protection permissions and CI change reviews |
| Check is skipped by path filter | Results do not reflect changes | Avoid overly narrow filters; inspect skipped/pending states |
| Check is only an annotation/warning | PR is still treated as PASS | Test failure must fail the job |
| Merge queue does not run the same workflow | Merge relies on stale results | Enable appropriate events and required checks |
| Local bypass differs from CI | Developers follow inconsistent standards | Pin build and JDK in CI |

When using GitLab CI, Azure Pipelines, Jenkins, or other systems, the equivalent principle applies: **the architecture test pipeline must be triggered on changes, and a failure status must block merge/release**. Configuration screen names may differ; confirm the repository's actual policy.

### Do Not Equate “Required” with “Ran on the Code Being Merged”

A stale required check, one that ran on a different commit, or one that ignores the merge queue can create a false sense of security. Review the “up to date branch” policy, merge commit/merge group handling, and how CI receives the checked SHA. If the business wants assurance that code on the main branch always stays valid, also inspect the post-merge pipeline and have an immediate remediation process when it fails.

## 8. Verifying the Quality Gate with an Intentional Violation

A gate should not be trusted merely because it is green today. A stronger verification is **trying to make it turn red** on a separate test branch, then reverting the change.

### Negative Probe Procedure

1. Create a **test branch** from a clean commit. Do not test directly on release branches.
2. Confirm `ModularityTests` is currently PASSing and appears in the test report.
3. Add a Java reference that **compiles yet violates module rules** (for example, `orders` importing an unexposed `public` class in `payments.internal`).
4. Run the architecture test locally on a dev machine and push a test PR.
5. Expect **JUnit FAIL → CI job FAIL → PR cannot be merged** via the required check.
6. Remove the intentional violation, re-run the tests, and confirm CI PASSes.
7. Save the probe's evidence/test report per internal review procedures.

```mermaid
flowchart LR
    A["Baseline PASS"] --> B["Temporary invalid import"]
    B --> C["JUnit architecture test"]
    C -->|"Detect violation"| D["CI FAIL"]
    D --> E["Branch protection blocks merge"]
    E --> F["Revert probe"]
    F --> G["CI PASS"]
```

**This is a verification procedure for developers to perform on a test branch**, not an instruction to alter other lessons or break real architecture. Do not try to push an error “just to test CI” into a production branch.

### If the Probe Still Passes, Investigate in Order

| Symptom | Likely cause |
| --- | --- |
| Test does not appear in report | JUnit is not discovered, filtered/excluded, or the task is not running |
| Test runs but misses the invalid import | `ApplicationModules.of(...)` scope does not cover the module, or the package is unintentionally exposed |
| Method throws an error but CI PASSes | Shell/CI step swallows exit code, `continue-on-error` |
| CI FAILs but PR can still merge | Check is not required by branch protection/ruleset |
| Job is skipped when module packages change | Missing path/branch filter or workflow trigger |
| Local FAIL, CI PASS | Different JDK/dependency/classpath, test source set, or profile/build task |

Important point: **the negative probe must use a violation that the architecture genuinely forbids**, not a valid call between two public APIs. If the test does not fail, first confirm whether the violation sample falls under the rule's scope before concluding that CI is misconfigured.

### Warning About “Fixes” That Weaken the Gate

If a violation occurs, avoid approaches such as:

```text
@Disabled("architecture tests are noisy")
return;                        // instead of verify()
try { verify(); } catch (...)  // swallow error
-DskipTests                    // skip all tests
continue-on-error: true
remove allowedDependencies     // relax policy without review
expose internal package        // just to silence the warning
```

These workarounds may turn CI green again, **but they do not fix the wrong dependency**. The right workflow is to examine the violation, evaluate ownership/rationale, and change the code/module design or approve an intentional policy update.

## 9. Diagnosing a Verify Failure: Fix the Architecture Instead of Disabling the Check

An `ApplicationModules.verify()` failure typically points to the offending package/class/module chain. When one occurs, handle it in order:

1. **Reproduce the error** using the same source/JDK/dependency classpath as CI.
2. **Identify the source module, target module, and dependency kind**: type import, constructor parameter, return type, inheritance, annotation, or other access detected by the tool.
3. **Check published APIs**: does the target module offer an API package/named interface for that need?
4. **Inspect dependency cycles**: does the new edge create a direct cycle or one spanning multiple modules?
5. **Evaluate where the interface/contract belongs**: which module owns the facade/API? Can the dependency direction be inverted with a domain event or a clearly owned interface?
6. **Fix the design in code**, rather than promoting every internal package to public.
7. **Rerun the architecture test**, then run `@ApplicationModuleTest` and integration tests affected by the refactor.
8. **Review the diff of `package-info.java`**, because changing named interfaces or `allowedDependencies` is also an architectural change.

### A Concrete Debugging Story

A PR adds:

```java
// orders/internal/OrderService.java
import com.example.shop.payments.internal.PaymentLedger;
```

A failure appears in `ModularityTests` because `orders` references an implementation package of `payments`. Options:

- If business logic simply needs to know whether payment completed, use a **public API** of `payments` (if appropriate for the dependency direction).
- If this is a notification of a fact that already occurred and the modules do not need synchronous calls, consider a **domain event** to decouple in a valid direction.
- If both `orders` and `payments` must share a dedicated contract, revisit module ownership/named interfaces while avoiding moving the interface somewhere that creates a dependency cycle.

Do not “quick-fix” by allowing `orders` to import all of `payments.internal`. That might make verify PASS by loosening policy, while leaving the door open for unintended dependencies.

### Distinguishing Architectural Failures from Environmental Failures

| Failure type | How to handle |
| --- | --- |
| Module cycle | Analyze dependency edges and refactor |
| API encapsulation violation | Use a valid API/named interface or event |
| `allowedDependencies` violation | Check ownership rules, fix the reference |
| Missing test dependency/JUnit engine | Fix the build so the test runs; do not skip the test |
| Build uses wrong root/application class | Fix the verification scope |
| CI lacks permission to download artifacts/dependencies | Fix the CI environment, keeping the failure visible |

A red build due to network/dependency issues does not necessarily mean **broken architecture**, but it **must not be treated as a passing architecture test either**. Distinguish the cause when reporting and restore the gate promptly.

## 10. Process Completion Checklist: From Test File to Repository Policy

To decide whether the “verify once and skip” mistake has been resolved, you need evidence at **three layers**: JUnit runs, CI runs, and the CI result blocks merging.

| Verification | How to prove | Passes when |
| --- | --- | --- |
| `ModularityTests` exists | Code review in `src/test/java` | There is a `@Test` calling `ApplicationModules.of(root).verify()` |
| Root has correct scope | Review root package/module discovery | Key modules are included in the checked model |
| Test discovery works | JUnit/Surefire/Gradle report | Test has an actual execution count and is not skipped |
| Exceptions are not swallowed | Review test method | Violations fail the method |
| CI runs on PRs | Push a test PR | Job triggers on code changes |
| CI runs on main branch | Inspect workflow triggers and executions | Appropriate `push`/pipeline runs exist |
| Not skipped by bad filters | Review paths/tasks/profiles | Dependency/module changes always trigger the gate |
| Failure turns job red | Negative probe | Exit code/test failure is preserved |
| Failure blocks merge | Required check/ruleset | Violating PR cannot merge under normal permissions |
| Merge queue compatible | Test queue if used | Check runs properly on merge group events |
| Policy changes reviewed | Inspect `package-info.java` and CI YAML diffs | Rules are not loosened just to turn green |
| Multi-layer regression coverage | CI runs dedicated tests | Runtime/event/DB/broker checks are not misassigned to `verify()` |
| Post-merge evidence | Pipeline on `main`/release | Architecture remains verified after changes |

### Sample Definition of Done for a Pull Request

```text
[ ] Architecture JUnit test discovered and executed
[ ] ApplicationModules.verify() PASS for the checked commit
[ ] No unreviewed @ApplicationModule / @NamedInterface policy relaxation
[ ] Required CI check PASS
[ ] Affected @ApplicationModuleTest / integration tests PASS where applicable
[ ] No skip flag or workflow bypass applied
```

This checklist must live in **actual review workflows and branch protection**, not merely in a comment inside a test class. Teammates remembering to run verify manually is still worth encouraging, **but it is not substitute evidence for CI**.

### Gate Maintenance Rules

- When upgrading **Spring Modulith**, JUnit, Surefire/Gradle, or the Java version, re-run the negative probe to confirm detection still works.
- When **adding/moving an application module**, confirm it lies within the scan scope and obeys dependency rules.
- When renaming a **workflow name/job name**, verify that required checks still point to the active check; avoid requiring an obsolete check that no longer emits or accidentally dropping enforcement of the new check.
- When optimizing CI to save time, measure **architecture test execution time** before deciding to skip; `verify()` is usually far cheaper than the damage of merging bad dependencies.

## 11. Scenario Exercises and Answers

### Scenario 1 — Local PASS, PR Does Not Run

The team ran `ModularityTests` once on a developer machine. Afterward, the CI workflow only ran `./mvnw package -DskipTests`.

**Question:** Does the architectural quality gate exist in CI yet?

**Answer:** **No.** You must invoke a lifecycle/task that actually executes tests, remove skip flags, inspect test reports, and configure a required check on PRs.

### Scenario 2 — Test Exists but Is Not Discovered

The file is named `ArchitectureIT.java`, Maven Surefire runs the `test` phase, and Failsafe is unconfigured. The build PASSes.

**Question:** Can we conclude the architecture is valid?

**Answer:** **No.** There is no evidence the test ran. Rename it to match the appropriate Surefire pattern or configure/run Failsafe; confirm the test report lists the exact class/method and run count.

### Scenario 3 — Cycle Violation After Refactoring

`orders` uses `payments.PaymentApi`; `payments` adds a reference to `orders.OrderApi`, leading to a dependency cycle.

**Question:** Will adding bidirectional `allowedDependencies` fix this?

**Answer:** **No.** The cycle rule must still be satisfied. Revisit contract ownership, dependency direction, or an appropriate event mechanism; run `verify()` before merging.

### Scenario 4 — CI Is Red Yet Merge Still Succeeds

A PR has the `Verify module boundaries` job showing red, yet a maintainer can still merge because the check is not listed under Required status checks.

**Question:** Where is the gap?

**Answer:** **In the merge policy**, not in the Java test. Enable branch protection/ruleset requiring the check, restrict bypasses, and re-test with a negative probe PR.

### Scenario 5 — False Green Maven CI

CI runs `./mvnw -B -ntp verify`, the final log prints `BUILD SUCCESS`, yet the report does not contain `ModularityTests`.

**Question:** What is the first investigation step?

**Answer:** Check **test discovery/skip/plugin/profile/source set**: is the test class in the module being executed, is the JUnit engine active, does Surefire have exclude patterns, or are Maven flags skipping tests? Do not take the `verify` phase name as proof that the architecture test ran.

### Scenario 6 — New Module Added Outside Scan Scope

The team adds `com.example.billing` outside the `com.example.shop` root, yet `ApplicationModules.of(ShopApplication.class).verify()` still PASSes.

**Question:** Has the new module been checked?

**Answer:** **There is no evidence of it.** You must determine whether that module belongs to the same application/modularity model or is a separate application. If it belongs to the same application, adjust the package/scope/model and test discovery accordingly; do not assume it is scanned simply because it lives in the same repository.

### Scenario 7 — Intentionally Breaking Architecture to Test the Gate

A test branch adds an import to a public class in `payments.internal` violating boundaries. CI `ModularityTests` reports FAIL and the PR is blocked from merging; deleting the import makes it PASS.

**Question:** What does this experiment prove?

**Answer:** The test is discovered, capable of catching **the violation being tested**, the failure propagates to CI, and branch protection blocks the merge. This is **strong evidence of the gate's effectiveness**, though it does not prove every kind of dynamic coupling or runtime error is caught by `verify()`.

### Summary

**A single green `ApplicationModules.verify()` run only proves the architecture at that moment**; it does not protect subsequent commits. The fix for “running verify once and skipping it in CI” is placing it in a **repeatable JUnit test**, ensuring **Surefire/Gradle actually executes it**, adding it to **PR/main-branch workflows**, attaching a **required status check**, and **testing an intentional dependency violation** to verify that PRs are blocked.

In `SPRING_MODULITH_VERIFICATION_TESTING`, treat `verify()` as **an architectural quality gate** alongside `@ApplicationModuleTest` and event/database/broker integration tests. Do not assign runtime delivery responsibility to the architecture check, yet never let a merge break module boundaries simply because the test was not invoked.

## References

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [JUnit 5 — User Guide](https://docs.junit.org/current/user-guide/)
- [Maven Surefire — Running a Single Test](https://maven.apache.org/surefire/maven-surefire-plugin/examples/single-test.html)
- [Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html)
- [GitHub Actions — Workflow Syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [GitHub — Protected Branches and Required Status Checks](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)
