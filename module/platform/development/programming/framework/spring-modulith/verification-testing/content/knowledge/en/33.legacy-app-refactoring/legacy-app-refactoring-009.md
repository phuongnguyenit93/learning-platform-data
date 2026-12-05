# Setting Up a Baseline and Resolving Violations Incrementally

> **Context:** A Spring Boot application that has evolved for years has intertwined business packages, dependency cycles, and direct calls into internal classes. The team wants to adopt Spring Modulith, yet cannot fix the entire architecture in one pull request. This lesson's goal is establishing a **controlled architectural debt baseline**, making CI reject any new violations, and then shrinking the baseline until strict verification can run.

## 1. Define scope and success criteria

Spring Modulith builds a module model from package structure and enforces architectural rules: no dependency cycles between application modules, other modules go only through published APIs, and declared allowed dependencies are respected. For legacy apps, running strict verification immediately often produces too many errors to tackle at once. A baseline acts as a **temporary, approved list of exceptions**—never an endorsement that the old design is right.

A sound rollout process must satisfy five criteria simultaneously:

1. Identical analysis scope on developer machines and CI.
2. Baseline artifacts stored in Git, with assigned owners and review dates.
3. Changes merge only when **no new violations are introduced and existing violations do not grow**.
4. Whenever a violation is fixed, the baseline shrinks accordingly; never leave obsolete exceptions behind.
5. Before/after evidence appears in pull requests, along with a clear milestone to switch to strict verification.

Distinguish three signals: **current violation count**, **new violations vs. baseline**, and **resolved violations**. Tracking only total count can miss a swap where one old error disappears while a new error enters.

## 2. Lock the module model before measuring the baseline

Suppose the system has this Java layout:

~~~text
src/main/java/com/acme/shop/
  ShopApplication.java
  order/
    OrderManagement.java
    internal/OrderRepositoryAdapter.java
  inventory/
    InventoryManagement.java
    internal/StockEntity.java
  billing/
    BillingManagement.java
    internal/InvoiceJpaRepository.java
~~~

Packages directly under the application root (`order`, `inventory`, `billing`) are detected as application modules by default. The root application class's package matters greatly: placing the verification class inside a business sub-package or pointing to the wrong application class can drop modules from the model and yield misleading results.

Add a structure-discovery test (JUnit Jupiter) before enabling a quality gate:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureDiscoveryTest {

    @Test
    void inspectExistingModules() {
        var modules = ApplicationModules.of(ShopApplication.class);
        modules.forEach(System.out::println);
        modules.detectViolations().getMessages().forEach(System.out::println);
    }
}
~~~

This test **merely observes**; it does not assert architectural validity. The team inspects the output to lock boundaries, confirm module names, and inventory initial errors. Do not alter module detection or exclude packages just to make numbers look prettier. If generated or framework code outside business scope genuinely needs exclusion, document the reason and apply it consistently across runs.

For Gradle projects, test dependencies typically require at least JUnit Jupiter and Spring Modulith core on the test classpath; you can use the test starter if the project already manages Modulith versions:

~~~kotlin
dependencies {
    testImplementation("org.springframework.modulith:spring-modulith-starter-test")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Versions should be managed consistently via the project's Spring Modulith BOM or dependency-management plugin rather than pasting an arbitrary version into examples. Structural verification via `ApplicationModules` does not require booting the full `ApplicationContext`, a database, or Docker.

## 3. Classify violations by dependency path

Do not begin with wholesale visibility changes. First inspect **source module → target type → forbidden reason** to find the right boundary to fix:

| Category | Example in the system | Preferred fix | Post-fix evidence |
|---|---|---|---|
| Internal module access | `order` uses `inventory.internal.StockEntity` | Use `inventory`'s API, passing DTOs/IDs instead of entities | Internal access error gone |
| Dependency cycle | `order → billing → inventory → order` | Invert direction via port, split contracts, or use a suitable domain event | Graph has no cycles |
| Dependency outside allowlist | `billing` calls `order` API while `allowedDependencies` permits only `inventory` | Review business need, fix call direction, or intentionally declare permitted dependency | `allowedDependencies` violation gone |
| Additional DDD rules | jMolecules rule flags cross-layer dependency | Distinguish supplemental rules from core rules | Logs clearly show rule set and classpath config |

**Concrete example:** `OrderService` directly injects `StockRepositoryAdapter` from `inventory.internal`. Switch it to `InventoryManagement` (the `inventory` module's root API), exposing `reserve(productId, quantity)`. `OrderService` sees only the business contract, not the JPA adapter. If two modules need a shared data shape, prefer a compact boundary contract; moving `StockEntity` into a shared package usually just conceals coupling to persistence details.

Classification also yields small work units: one dependency group, one owner, one pull request—avoid mixing event, database, build, and framework upgrades together unnecessarily.

## 4. Choose a reviewable way to freeze the baseline

There are two enforcement levels:

- **Strict gate:** Call `ApplicationModules.of(ShopApplication.class).verify()`, passing only with zero violations.
- **Legacy gate:** Collect `detectViolations()`, compare against an approved baseline, permit **strictly the pre-existing exceptions**, and block any unapproved ones.

Never filter with overly broad conditions like `message.contains("inventory")` or ignore the entire `order` module: any new `inventory`-related mistake would be hidden. Temporary exceptions must be uniquely identified and carry removal schedules.

A practical baseline can consist of:

~~~text
src/test/resources/architecture/modulith-known-violations.sha256
docs/architecture-debt.md  (example debt register; optional)
~~~

The SHA-256 file stores **one fingerprint per line of the exact raw violation message**, supporting multi-line messages without inventing custom escaping formats. Each fingerprint corresponds to a violation string from `getMessages()`. The debt log (or issue tracker) maps fingerprints to source/target modules, assignees, issues, and target fix dates.

Intentional limitation: message hashes can change when upgrading Spring Modulith/ArchUnit or when class names/lines inside messages change. When that happens, CI triggers a baseline review—an intentional change-control checkpoint rather than a semantically stable ID. If the library emits two **byte-for-byte identical** messages, a set-based baseline will not distinguish multiplicity; projects requiring exact duplicate counts should track counts per hash.

## 5. Implement a JUnit gate blocking new violations

The template below targets Java 17+, JUnit Jupiter, and a Spring Modulith version providing `detectViolations()`. Assume `ShopApplication` is the `@SpringBootApplication` class in `com.acme.shop`, and the baseline file already exists under `src/test/resources/architecture/` (initially empty if needed). The test **must not auto-update the baseline**, because CI must never approve architectural debt on a reviewer's behalf.

~~~java
package com.acme.shop;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureBaselineTest {

    private static final String BASELINE =
            "/architecture/modulith-known-violations.sha256";

    private Map<String, String> actualViolations() {
        return ApplicationModules.of(ShopApplication.class)
                .detectViolations()
                .getMessages()
                .stream()
                .collect(Collectors.toMap(
                        ArchitectureBaselineTest::fingerprint,
                        Function.identity(),
                        (first, ignoredDuplicate) -> first,
                        TreeMap::new));
    }

    private Set<String> approvedFingerprints() throws IOException {
        var resource = getClass().getResourceAsStream(BASELINE);
        if (resource == null) {
            throw new IllegalStateException("Missing baseline resource: " + BASELINE);
        }

        try (var reader = new BufferedReader(
                new InputStreamReader(resource, StandardCharsets.UTF_8))) {
            return reader.lines()
                    .map(String::trim)
                    .filter(line -> !line.isEmpty() && !line.startsWith("#"))
                    .collect(Collectors.toCollection(TreeSet::new));
        }
    }

    @Test
    void mustNotIntroduceOrHideArchitecturalDebt() throws IOException {
        var actual = actualViolations();
        var approved = approvedFingerprints();

        var introduced = new TreeSet<>(actual.keySet());
        introduced.removeAll(approved);
        assertTrue(introduced.isEmpty(), () ->
                "New Modulith violations:\n" + introduced.stream()
                        .map(hash -> hash + "\n" + actual.get(hash))
                        .collect(Collectors.joining("\n\n")));

        var removed = new TreeSet<>(approved);
        removed.removeAll(actual.keySet());
        assertTrue(removed.isEmpty(), () ->
                "Remove resolved/obsolete fingerprints from baseline: " + removed);
    }

    @Test
    @Disabled("Enable manually only for initial baseline capture; do not run in CI")
    void printCandidateBaselineForReview() {
        actualViolations().forEach((hash, message) ->
                System.out.println(hash + "\n" + message + "\n"));
    }

    private static String fingerprint(String message) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(message.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 unavailable", exception);
        }
    }
}
~~~

**Initial capture procedure:** Temporarily enable `printCandidateBaselineForReview()` locally, run just that test, review every raw violation along with its hash, and copy **only approved hashes** into the baseline file, one hash per line. Then restore `@Disabled` and run `mustNotIntroduceOrHideArchitecturalDebt()`. Capture the snapshot from the agreed mainline branch, not from unreviewed feature-branch output.

Two separate assertions apply: a newly appearing hash fails the build; a vanished hash still listed in the baseline also fails, forcing removal of stale exceptions. Once the baseline reaches zero entries, no new errors are permitted at all. At that point, replace this gate with strict `verify()`. Reading via classpath resources avoids working-directory differences between Gradle and Maven runners.

## 6. Fix violations group by group and shrink the baseline per pull request

Suppose the initial approved debt contains three items:

~~~text
DEBT-101: order -> inventory.internal.StockEntity
DEBT-102: inventory -> billing -> order -> inventory (cycle)
DEBT-103: billing -> order (outside allowedDependencies)
~~~

An ordered roadmap:

1. **PR A:** Replace `StockEntity` in `order` with `InventoryManagement.reserve(...)`. Run `order` unit/integration tests and the baseline gate; since `DEBT-101`'s hash vanished, remove it from the baseline file in the same PR.
2. **PR B:** Invert the cycle-causing call via an interface/port on the consumer's side. Re-check the graph and related business tests, removing `DEBT-102` once the violation clears.
3. **PR C:** Evaluate the `billing ↔ order` relationship. If approved, declare the matching `allowedDependencies`; otherwise route calls through the rightful owner's API. Delete `DEBT-103` only after verifying zero errors remain.

Error counts may temporarily fluctuate on a **working branch** mid-refactoring. The final pull request must still pass the gate; avoid merging steps that inflate the baseline on a promise to clean up later. If operational constraints force a split rollout, add temporary exceptions only through explicit review with a deadline—never auto-rewrite the baseline from CI output.

Expected post-refactoring graph:

~~~mermaid
flowchart LR
    Order["order (consumer)"] --> InventoryAPI["inventory: InventoryManagement"]
    Billing["billing (consumer)"] --> OrderAPI["order: OrderManagement"]
    InventoryAPI --> InventoryInternal["inventory.internal"]
    OrderAPI --> OrderInternal["order.internal"]
~~~

Edges entering `internal` packages must originate solely from their owning module; this diagram illustrates boundary layering and never substitutes for `detectViolations()` evidence.

## 7. Pick real fixes for each violation class—avoid fake fixes

When `billing` legitimately needs `order` functionality, expose an API in `order`'s root package and tighten rules via `package-info.java`:

~~~java
// src/main/java/com/acme/shop/billing/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {"order"}
)
package com.acme.shop.billing;
~~~

This declaration is valid only when `billing → order` is **architecturally approved**; it still forbids `billing` from touching `order.internal`. If a contract belongs in a sub-package of `order`, mark that sub-package's `package-info.java` with `@NamedInterface` and reference it as `order::interface-name` rather than opening internal packages.

| Fix | When to choose | What to verify |
|---|---|---|
| Move dependency to root module API | Caller only needs business behavior | Zero internal imports remain; behavior unchanged |
| Narrow named interface | Sub-package hosts an intentional SPI/contract | Only intended APIs are accessible |
| Port/interface inversion | Cycle caused by infrastructure adapter calling back into domain | Module graph becomes a DAG; valid call direction |
| Domain event | Process tolerates loose coupling and async/transactional handling | Event, idempotency, transaction, and eventual consistency tests |
| Adjust `allowedDependencies` | Direct relationship is genuinely valid | List reflects deliberate design, not a blanket allow-all |

**Insufficient "fixes":** moving `internal` classes into the root package without designing an API; marking entire modules `open` indefinitely; listing every module in `allowedDependencies`; or excluding business packages from `ApplicationModules`. Those actions turn tests green without improving real boundaries.

## 8. Guard the process in CI and track progress

Once the local gate runs cleanly, enforce the exact same test in CI before merge. Example with Gradle (adjust test name to your project):

~~~bash
./gradlew test --tests 'com.acme.shop.ArchitectureBaselineTest'
~~~

On Windows pipelines, use `gradlew.bat` instead of `./gradlew`. This command applies inside your **application repository**, not the curriculum folder. With Maven/JUnit, configure Surefire to run the corresponding test, while continuing to execute the full suite on main pipelines.

A boundary-fixing pull request should include:

- **Before:** violation message, source/target modules, corresponding baseline hash, issue link.
- **Change:** API code owner and new dependency relationships; transaction/event impacts if any.
- **After:** gate output, removed hash, and outputs of relevant business and integration tests.
- **Review:** confirmation that no wildcards were added to exceptions, no modules vanished due to scan-scope edits, and no business logic was dumped into shared modules carelessly.

Track progress via **remaining baseline hashes over time**, **oldest exception age**, **number of clean modules**, **remaining cycles**, and **PRs blocked for introducing new violations**. Decreasing counts are encouraging, yet reviewers must still read diffs to ensure a change did not merely alter message formatting without fixing the underlying violation.

## 9. Verify across multiple layers after paying down each debt item

Architecture tests do not prove transactions, data, or integrations work properly. When replacing internal repository calls with a public façade, verify across three distinct layers:

| Layer | Tool | What it catches | What it does NOT prove |
|---|---|---|---|
| Structure | `ApplicationModules.detectViolations()`, then `verify()` | Modeled cycles and boundary violations | Runtime API behavior |
| Business | JUnit/Mockito on façade/port behavior | Return values, edge errors, DTO mapping | Real DB transactions |
| Module integration | `@ApplicationModuleTest`, DB or event tests as needed | Bean wiring, transactions, events, repositories | Full end-to-end flows |

A practical follow-up after fixing `DEBT-101`: place an integration test in `com.acme.shop.order` using `@ApplicationModuleTest` with the appropriate bootstrap mode; seed data or deliberately stub external module dependencies; invoke `OrderManagement`, and assert both reservation outcomes and published events. Keep behavioral verification separate from the baseline test so failures pinpoint exact causes. If an adapter hits a database, test against a suitable test database to catch transaction bugs invisible in the architecture graph.

Upgrading Spring Modulith/ArchUnit or enabling jMolecules rule sets can alter detected violations **due to rule-engine changes** rather than feature PRs. Pin versions during a refactoring wave; when upgrading, review the full output to separate real violations from formatting changes before adjusting the baseline.

## 10. Practice exercise and exit criteria for the transition phase

**Scenario:** A monolith has three modules: `order`, `inventory`, and `billing`. `ApplicationModules` currently reports 12 violations: 7 internal accesses, 3 allowlist violations, and 2 cycles. The team can fix only 2–3 violations per sprint. Design the first pull request so regression protection is never lost.

**Execution steps:**

1. Confirm `ShopApplication` sits in the root package; print detected modules to uncover any unrecognized modules.
2. Run `detectViolations()` to capture raw messages, classify all 12 errors, and assign owners/issues.
3. Capture the 12 approved fingerprints in the baseline file; run the gate and expect **PASS** on the current state.
4. Intentionally add an import from `billing` to `inventory.internal` and re-run; expect **FAIL** reporting the new violation.
5. Revert the test import; fix one internal access using a public API; run the gate and expect **FAIL because the baseline hash is now obsolete**.
6. Remove the resolved fingerprint, then re-run both the gate and behavioral tests; expect **PASS**, leaving 11 hashes if each message is distinct.
7. Review the diff to confirm no business package was excluded from scanning.

**Passing criteria:** You have a reproducible JUnit test, a committed and tracked baseline, a canary proving new violations get blocked, one real violation fixed with its hash removed. If a newly introduced canary import still passes, inspect module detection scope and fingerprint construction before merging.

Once the baseline reaches 0 and module boundaries stabilize, switch to the strict gate:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class StrictArchitectureTest {

    @Test
    void everyApplicationModuleRespectsItsBoundary() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

**References:** [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html), [Fundamentals – ApplicationModules and package discovery](https://docs.spring.io/spring-modulith/reference/fundamentals.html), [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html), [Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html).
