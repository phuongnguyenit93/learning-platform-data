# Measuring Results, Enforcing Dependency Rules, and Scaling Refactoring by Delivered Value

## Objectives

After this lesson, learners will be able to:

- Establish a baseline before refactoring and pick metrics that reflect actual goals.
- Measure both architectural quality and software delivery effectiveness.
- Enforce the Dependency Rule in CI to prevent new violations.
- Choose the next slice based on business value, risk, and cost.
- Scale incrementally while preserving current behavior and releasability.

## 1. Measure Before Concluding Refactoring Succeeded

Clean Architecture refactoring does not succeed merely because package counts grow or controllers get shorter. You must measure whether the change makes the system easier to understand, easier to test, and less risky.

Before editing, pick an observable scope, such as an invoice approval flow. Record a baseline:

| Category | Metrics to Measure | Question to Answer |
| --- | --- | --- |
| Dependencies | Dependencies from application to frameworks; number of package cycles | Where is business policy locked in? |
| Changeability | Time from starting work to merge; modules touched per requirement | How broadly does a business change ripple? |
| Testing | Unit test runtime; tests needing a database/framework boot | Can policies be verified quickly and independently? |
| Quality | Regression defects, change failure rate, rollback count | Are changes safer? |
| Operations | Error rate, latency, or incidents tied to that flow | Did refactoring degrade runtime behavior? |

Measure the exact same way before and after under comparable conditions. For example, compare test times on the same CI runner and test suite; compare lead time across changes of similar complexity.

**Do not target a single metric in isolation.** High code coverage does not prove tests have meaningful assertions; having many interfaces does not prove dependency direction is right; fewer lines of code do not prove the system is easier to change.

## 2. Create a Verifiable Baseline

For a slice, document:

1. The scoped packages/use cases being measured.
2. Commands and environment used to run tests.
3. Forbidden dependencies and current violation counts.
4. Several recent changes with their lead times and affected files/modules.
5. Known regressions or incidents in the flow.

The tracking table below only illustrates formatting; real numbers must come from the team's repository and CI:

| Invoice Approval Flow Metric | Baseline | After First Slice |
| --- | ---: | ---: |
| Application imports of Spring/JPA/HTTP | 7 | 0 |
| Package cycles involving application | 2 | 0 |
| Use case unit tests needing Spring context | 4 | 0 |
| Unit test suite runtime | 48 seconds | 9 seconds |
| Modules touched for a small policy change | 5 | 2 |

Do not assume every metric must drop to 0. For instance, adapters still need framework dependencies; what must be controlled is outward dependency direction from the core. Record scope and exceptions so others can reproduce the measurement.

## 3. Measure the Value of a Refactoring Slice

Prioritize areas with frequent change, high risk, or high testing cost. A simple scoring heuristic:

**Priority = (pain-reduction value × confidence) / estimated effort**

Assess deployment risk and rollback capability separately; a high score does not automatically mean doing it immediately if the slice impacts payments or critical data.

| Slice | Expected Value | Effort | Risk | Illustrative Decision |
| --- | --- | --- | --- | --- |
| Extract invoice approval policy from controller | High, shared across adapters | Low | Low | Do early |
| Replace ORM across entire system | Immediate benefit unclear | Very high | High | Defer scaling |
| Extract tax client behind output port | High, frequent provider errors | Medium | Medium | Do after contract tests exist |
| Reorganize all packages by layer | Benefit hard to measure | High | Medium | Wait for concrete evidence |

~~~mermaid
flowchart TD
    A["Gather baseline and pain points"] --> B["Identify business slice"]
    B --> C["Estimate value, effort, risk"]
    C --> D{"Valuable and rollbackable?"}
    D -- "Not yet" --> E["Gather more evidence / defer"]
    D -- "Yes" --> F["Characterization tests"]
    F --> G["Extract ports and adapters step by step"]
    G --> H["Re-measure and run architecture rules"]
    H --> I{"Metrics improved, behavior intact?"}
    I -- "Not yet" --> J["Fix slice or roll back"]
    I -- "Yes" --> K["Record results, pick next slice"]
~~~

## 4. Refactor by Vertical Slices

You do not need to move the entire application into the new structure at once. For the invoice approval flow:

1. **Characterize behavior:** write tests recording existing cases: approved, invalid state, unauthorized, invalid tax.
2. **Create the application contract:** define command, result, and input port for the approve operation.
3. **Move policy into the core:** use case calls repository port and tax-validation port; domain checks state and permissions.
4. **Create adapters:** JPA adapter implements repository port; HTTP adapter implements tax-validation port; inbound adapter maps principal to `ActorContext`.
5. **Wire at the composition root:** register the use case alongside adapters.
6. **Run evidence in parallel:** use case unit tests, adapter integration tests, and architecture tests.
7. **Remove the legacy path:** delete old controller/service code only after callers have migrated and behavior is confirmed.

Each step should produce a small, reviewable, rollback-capable change. Avoid changing database schemas, external APIs, and moving all policies at once unless those changes strictly belong together.

## 5. Enforce the Dependency Rule With Architecture Tests

Once application is independent, turn rules into automated checks. Example ArchUnit rule forbidding the application package from depending on Spring, ORMs, and HTTP frameworks:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme")
class ArchitectureRulesTest {
    @ArchTest
    static final ArchRule applicationMustNotDependOnInfrastructure =
        noClasses()
            .that().resideInAPackage("com.acme..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence..",
                "javax.persistence..",
                "org.springframework.security.."
            );
}
~~~

This rule checks dependencies at the bytecode/package level; adjust package patterns to match your project structure. If application needs a pure Java utility library, evaluate separately whether it is a policy or framework detail before allowing it.

### For Legacy Codebases With Many Existing Violations

You do not have to fix hundreds of violations in a single pull request. Use a ratchet rule:

- Capture a reviewed baseline of violations and store it with the repository.
- CI allows documented legacy violations.
- Any new dependency violation fails the build.
- As each slice is refactored, remove its corresponding violations from the baseline.
- Attach an owner, reason, and expiration date to exceptions; never add package-wide wildcard exemptions.

ArchUnit provides `FreezingArchRule` to freeze the existing violation set and catch new violations. Create the baseline only after the team reviews the list; blindly accepting all initial violations without review can legitimize dangerous dependencies.

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.library.freeze.FreezingArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme")
class LegacyArchitectureRatchetTest {
    @ArchTest
    static final com.tngtech.archunit.lang.ArchRule noNewFrameworkDependency =
        FreezingArchRule.freeze(
            noClasses()
                .that().resideInAPackage("com.acme..application..")
                .should().dependOnClassesThat()
                .resideInAnyPackage(
                    "org.springframework..",
                    "org.hibernate..",
                    "jakarta.persistence.."
                )
        );
}
~~~

Commit the violation store/baseline according to your ArchUnit version's documentation. When upgrading versions or renaming packages, review baseline diffs just like code; never delete the baseline file merely to turn CI green.

## 6. Tests Proving Behavior Remains Preserved

Architecture tests prove dependency direction, not business correctness. A slice needs at least:

| Test | Evidence |
| --- | --- |
| Characterization/regression | Before and after business outcomes match for recorded cases |
| Use-case unit | Policies and side effects via fake output ports |
| Adapter integration | ORM/HTTP/security mappings and transactions |
| Architecture test | Application has no framework dependencies; no cycles introduced |
| Selective end-to-end | Critical flows continue working through real wiring |

Example test verifying the use case outcome stays unchanged after replacing a concrete repository with a port:

~~~java
import example.application.*;
import example.domain.Invoice;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ApprovalRefactorRegressionTest {
    static final class FakeInvoiceRepository implements InvoiceRepository {
        private Invoice stored;

        FakeInvoiceRepository(Invoice initial) {
            this.stored = initial;
        }

        @Override
        public Optional<Invoice> findById(String tenantId, String invoiceId) {
            if (!stored.tenantId().equals(tenantId)
                    || !stored.id().equals(invoiceId)) {
                return Optional.empty();
            }
            return Optional.of(stored);
        }

        @Override
        public void save(Invoice invoice) {
            stored = invoice;
        }

        Invoice savedInvoice() {
            return stored;
        }
    }

@Test
void approvalResultAndPersistenceRemainStableAfterExtraction() {
    var repository = new FakeInvoiceRepository(
        invoicePendingFor("tenant-1", "approver-7")
    );
    TaxValidation tax = (id, amount, currency) -> true;
    ApproveInvoiceInputPort useCase =
        new ApproveInvoiceUseCase(repository, tax);

    var result = useCase.execute(
        new ApproveInvoiceCommand("inv-42"),
        new ActorContext("approver-7", "tenant-1")
    );

    assertEquals(
        new ApproveInvoiceResult.Approved("inv-42"), result
    );
    assertEquals(Invoice.Status.APPROVED,
        repository.savedInvoice().status());
}
~~~

`invoicePendingFor` is a test fixture constructing a valid `PENDING` invoice using the existing domain constructor/factory. Important tests must verify both the return value and persisted state; asserting only that a method was called does not prove the business transition succeeded.

## 7. Interpret Metrics After Each Slice

After merging, re-measure the exact baseline scope and inspect side effects:

- Did framework dependencies in application drop, or were they merely moved to another package still inside the core?
- Are more callers sharing input ports, or are meaningless interfaces proliferating?
- Do unit tests run faster and more reliably?
- Do policy changes touch fewer files/modules?
- Have regressions, review time, and deployment time changed?
- Did new adapters/decorators impact latency, error rates, or runtime resources?

Record results, measurement methods, and data limitations. A change may improve dependency direction before immediately reducing lead time; in that case, record it as an intermediate architectural result and keep observing subsequent changes.

## 8. When Should You Scale?

Scale out when the current slice:

- preserves behavior with protective tests;
- measurably reduces dependencies or change scope;
- has stable adapters and composition root wiring;
- has architecture rules preventing violations from returning;
- has a rollback path and an accountable owner.

Pick the next slice from real change data: high-churn packages, modules causing frequent merge conflicts, use cases needing heavy frameworks to test, or external dependencies frequently causing incidents. Do not refactor every module just to make folders uniform.

## 9. Slice Completion Checklist

- [ ] Pre-change baseline has clear scope and measurement method.
- [ ] Characterization tests protect current behavior.
- [ ] Use cases depend on ports owned by application.
- [ ] Adapters and composition root are wired cleanly.
- [ ] Appropriate unit, integration, and architecture tests all pass.
- [ ] No new dependency violations introduced; exceptions have an owner and rationale.
- [ ] Latency, test time, dependencies, and change scope have been re-measured.
- [ ] Outcomes, remaining risks, and the next slice are documented.

## Takeaways

**Refactoring has value when metrics show changing the system is safer and cheaper—not when package diagrams look prettier.** Measure a baseline, choose a high-value slice, protect behavior with tests, enforce dependencies with architecture rules, and scale once results are verified.

In legacy systems, ratchets stop new violations while the team pays down architectural debt incrementally. Every exception must have an owner; every slice must generate clear evidence to decide the next step.
