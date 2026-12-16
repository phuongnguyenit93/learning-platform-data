# Summarizing Decisions, Architectural Debt, and Completion Criteria for Clean Architecture Adoption

## Objectives

After this lesson, learners can:

- Document architectural decisions along with context, trade-offs, and review triggers.
- Maintain an architectural debt register with impact, owner, mitigation, and resolution triggers.
- Define the adoption scope of Clean Architecture and verifiable completion criteria.
- Use behavioral tests and architecture tests as evidence during reviews.
- Distinguish "done within scope" from "zero remaining architectural debt."

## 1. Why Summarize Decisions and Architectural Debt?

Clean Architecture adoption usually happens slice by slice. Along the way, the team has to choose how to split modules, place ports, handle transactions, map persistence models, structure authorization, and maintain compatibility with legacy systems. Recording only the final diagram makes it hard for reviewers to understand why the team chose that approach and what exceptions still remain.

An adoption effort should leave behind three types of evidence:

1. **Architectural decisions:** which choice was made, in what context, with what trade-offs, and when to revisit it.
2. **Architectural debt register:** which parts have not yet met the target, current impact, accountable owner, and conditions for resolution.
3. **Completion criteria:** which behaviors and boundaries must be verified before closing the scope of work.

These three artifacts allow future contributors to evolve the system without guessing the previous team's intent.

## 2. Recording Decisions with ADRs

An ADR (Architecture Decision Record) is a brief record of a significant decision. Each ADR should include:

- **Context:** the problem and known constraints.
- **Decision:** the concrete choice, scope of applicability, and effective point.
- **Considered alternatives:** viable options and reasons for not choosing them.
- **Consequences:** benefits, costs, risks, and follow-up actions.
- **Status:** proposed, accepted, superseded, or deprecated.
- **Revisit triggers:** events or metrics that warrant re-evaluating the decision.

### Example ADR: Keeping a Modular Monolith and Separating Application Ports

~~~markdown
# ADR-012: Separate Course Registration Use Case from Persistence Adapter

Status: Accepted

## Context

The confirm-registration use case currently calls a Spring Data repository directly.
Unit tests must boot a Spring context and use a test database.
The registration module needs to be invoked from both an HTTP API and a message consumer.

## Decision

- Keep the application as a modular monolith for the current scope.
- Define EnrollmentRepository in the application layer.
- Move the Spring Data implementation into adapter-persistence.
- Have the use case receive ports solely via constructor.
- Wire the concrete adapter in the composition root.

## Alternatives Considered

- Keep the framework repository inside the use case: fewer immediate edits,
  but continues locking business policies to the persistence framework.
- Extract a microservice now: increases operational and distributed communication overhead,
  with no evidence yet of independent deployment needs.

## Consequences

Positive:
- Use-case unit tests do not require a database.
- HTTP and message adapters share the same input port.

Costs/risks:
- Requires mappers between persistence rows and domain entities.
- Transaction boundaries must be configured explicitly in adapters/wiring.

## Revisit When

There is a need to deploy the registration module independently, or data volume grows
to a point where a modular monolith no longer meets operational requirements.
~~~

An ADR is not a promotional brochure for a choice. Document negative consequences and the conditions under which the team might reverse the decision. When an older decision is replaced, create a new ADR referencing the old one; do not rewrite history in ways that hide why things changed.

## 3. Distinguishing Architectural Decisions from Implementation Details

Not every coding choice needs an ADR. Write an ADR when a choice:

- affects multiple modules or multiple teams;
- establishes dependency boundaries that are costly to reverse;
- impacts data, transactions, security, or deployment;
- has multiple reasonable options with distinct trade-offs;
- must remain consistent across multiple iterations of changes.

For example, "the application layer owns the repository port" is an architectural decision. Variable naming inside a method is usually an implementation detail. Avoid writing ADRs for trivial changes, or the log becomes hard to navigate and loses focus on meaningful decisions.

## 4. Managing Architectural Debt with a Tracking Register

Architectural debt is an intentional or outstanding gap between the current architecture and the agreed target. Debt can be accepted temporarily, provided it is visible and has an accountable owner.

Each debt item should record:

| Field | What to Record |
| --- | --- |
| ID / Scope | Unique identifier and related module/use case |
| Description | Concrete, verifiable violation or omission |
| Impact | Change cost, bug risk, security, or operational risk |
| Severity | Priority level and rationale |
| Owner | Person/team responsible for tracking |
| Temporary mitigation | Measures limiting current risk |
| Resolution condition | Timeline, event, or dependent change |
| Status | Open, planned, in progress, accepted, or resolved |

### Example Debt Register for the Registration Module

| ID | Architectural Debt | Impact | Current Mitigation | Owner / Condition |
| --- | --- | --- | --- | --- |
| AD-07 | A legacy report calls JDBC directly from application | Hard to test independently; query coupled to schema | Allow no new callers; keep tests on existing query | Reporting team; resolve when replacing the report |
| AD-11 | Transaction boundary still resides in legacy Spring service | Use case depends on proxy/framework | Keep transaction integration tests and add no new business logic to the service | Enrollment team; resolve before migrating the next write path |
| AD-14 | A legacy adapter lacks contract tests | Provider changes risk breaking mapping | Monitor errors and keep manual smoke tests | Integrations team; resolve before next provider upgrade |

The IDs and scenarios above are illustrative. In a real project, never write vague notes like "refactor later." Specify the exact file/module or flow, the accepted risk, and the trigger that prioritizes resolving the debt.

### Accepted Debt Differs from Ignored Violations

- **Accepted debt:** the team is explicitly aware, with rationale, owner, and measures limiting impact.
- **Untracked violation:** a misdirected dependency that is unrecorded and unowned.
- **Resolved:** changes have been merged and test evidence has passed; update or close the debt item with a link to the change.

Do not use the "legacy" label to exempt every rule. Exceptions must have a narrow scope, an expiration or review trigger, and must not set a precedent for new code.

## 5. Defining Scope-Based Completion Criteria

Saying "Clean Architecture has been adopted" is too vague unless you specify which modules, use cases, and evidence are in scope. Before starting, define:

- modules/use cases being migrated;
- related inbound and outbound adapters;
- data and transaction boundaries;
- dependencies prohibited in domain/application;
- tests required to pass;
- accepted exceptions and who approved them.

### Verifiable Criteria

| Criterion | Evidence of Completion |
| --- | --- |
| Domain preserves invariants and is framework-independent | Domain unit tests run in plain Java; zero ORM/framework imports |
| Use cases depend on abstractions owned by application | Constructors accept input/output ports; use-case tests use fakes |
| Adapters take responsibility for technology | Integration tests verify SQL/HTTP/message mapping and error handling |
| Dependency Rule is protected | ArchUnit or module build rules pass in CI |
| Composition root wires implementations | Wiring tests or context tests confirm correct beans/adapters |
| External behavior is preserved | Characterization/regression tests and API contract tests pass |
| Architectural debt is transparent | Debt register specifies owner, impact, and resolution conditions |
| Operations remain observable | Essential logs, metrics, traces, and alerts are intact after migration |

Do not require every module to have the exact same number of interfaces or packages. Criteria measure dependency direction, behavior, and testability—not how closely folders "resemble a diagram."

## 6. Automating Dependency Rule Verification

Architecture tests turn boundaries into CI gates. ArchUnit example prohibiting domain/application from depending on adapters and frameworks:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme")
class CleanArchitectureRulesTest {
    @ArchTest
    static final com.tngtech.archunit.lang.ArchRule domainIsIndependent =
        noClasses()
            .that().resideInAPackage("com.acme..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "com.acme..application..",
                "com.acme..adapter..",
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence.."
            );

    @ArchTest
    static final com.tngtech.archunit.lang.ArchRule applicationIsIndependent =
        noClasses()
            .that().resideInAPackage("com.acme..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "com.acme..adapter..",
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence..",
                "java.sql.."
            );
}
~~~

Adjust package patterns to your actual structure. The rules above are examples for that package layout; verify that your rules actually catch violating dependencies using a small fixture or sample violation. If legacy code still has many violations, use a reviewed baseline/ratchet to block new violations, then shrink the baseline slice by slice.

## 7. Behavioral Testing Before Closing Scope

Architecture tests do not prove policies are correct. A use case still needs tests verifying outcomes and side effects. Example:

~~~java
import example.application.ConfirmEnrollmentCommand;
import example.application.ConfirmEnrollmentResult;
import example.application.ConfirmEnrollmentUseCase;
import example.application.EnrollmentRepository;
import example.application.PaymentStatusReader;
import example.domain.Enrollment;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ConfirmEnrollmentReviewTest {
    static final class FakeEnrollmentRepository
            implements EnrollmentRepository {
        private final Enrollment stored;
        private int writes;

        FakeEnrollmentRepository(Enrollment stored) {
            this.stored = stored;
        }

        @Override
        public Optional<Enrollment> findById(String tenant, String id) {
            if (!stored.tenantId().equals(tenant)
                    || !stored.id().equals(id)) {
                return Optional.empty();
            }
            return Optional.of(stored);
        }

        @Override
        public void save(Enrollment enrollment) {
            writes++;
        }

        int saveCalls() { return writes; }
    }

@Test
void rejectsUnpaidEnrollmentWithoutChangingState() {
    var enrollment = new Enrollment(
        "en-1", "tenant-1", "learner-1", "course-1", "pay-1"
    );
    var repository = new FakeEnrollmentRepository(enrollment);
    PaymentStatusReader payment = reference -> false;
    var useCase = new ConfirmEnrollmentUseCase(
        repository, payment, Clock.fixed(Instant.EPOCH, ZoneOffset.UTC)
    );

    var result = useCase.execute(
        new ConfirmEnrollmentCommand("tenant-1", "en-1")
    );

    assertEquals(new ConfirmEnrollmentResult.PaymentPending(), result);
    assertEquals(0, repository.saveCalls());
    assertEquals(Enrollment.Status.PENDING, enrollment.status());
}
~~~

This example uses domain/application types defined in the module; the fake repository inside the test keeps a write counter. Assertions check three things: the business outcome, zero writes, and unchanged entity state. Asserting only the return value is insufficient when a use case can trigger side effects.

### Test Matrix During Review

| Test Type | Review Question |
| --- | --- |
| Domain unit | Are invariants enforced when calling the entity directly? |
| Use-case unit | Do policies run with fake ports without frameworks/databases? |
| Adapter integration | Are mapping, transactions, timeouts, and technology errors handled correctly? |
| Architecture test | Are dependency direction and package/module boundaries preserved? |
| Composition/e2e | Are real implementations wired properly and do critical flows work? |

Each test must have a clear scope. Never use slow end-to-end tests to replace unit tests, nor use unit tests with fakes to claim SQL mappings are correct.

## 8. Review Summary Template When Closing an Adoption Phase

Use this short template in pull requests or review records:

~~~markdown
## Scope
- Modules/use cases:
- Migrated adapters:
- Out of scope:

## Decisions
- Related ADRs:
- Rationale:
- Trade-offs and revisit triggers:

## Evidence
- Domain/use-case tests:
- Adapter integration tests:
- Architecture rules:
- Composition/e2e tests:
- CI/build:

## Remaining Architectural Debt
- ID, impact, owner:
- Mitigation measures:
- Resolution trigger/milestone:

## Conclusion
- Met criteria:
- Unmet criteria and reasons:
- Accepted risks:
- Exception approver:
- Next scope:
~~~

Do not mark work as "done" if mandatory criteria are unmet. If the team accepts an exception, record it explicitly as an intentional decision and update the debt register; never quietly ignore CI results.

## 9. When Can a Scope Be Considered Complete?

A scope can be closed when:

1. Use cases/domain within scope are independent of frameworks and databases per the Dependency Rule.
2. Critical behaviors are protected by domain and use-case tests.
3. Adapters are tested at actual technology boundaries.
4. Architecture rules run in CI with no new violations outside approved exceptions.
5. The composition root wires the right adapters and critical flows have been verified.
6. ADRs and the debt register accurately reflect post-change state.
7. Remaining risks have owners, mitigations, and resolution triggers.

Closing a scope does not mean the entire system is "clean" or will never need further changes. It means the stated scope meets its criteria, exceptions are transparent, and the team can continue expanding using the same process.

## 10. Final Review Checklist

- [ ] Adoption scope is clearly documented by module/use case.
- [ ] Major decisions have ADRs with context, trade-offs, and revisit triggers.
- [ ] Architectural debt entries specify ID, impact, owner, and mitigation.
- [ ] Domain/use cases do not depend on specific frameworks or databases.
- [ ] Domain, use-case, adapter, and architecture tests all have appropriate evidence.
- [ ] The Dependency Rule is automatically enforced in CI.
- [ ] Composition root and integrated flows have been verified.
- [ ] Unmet criteria and risks are disclosed openly, never hidden behind broad exemptions.
- [ ] Accountable owners and the next scope are defined.

## Key Takeaway

**A Clean Architecture adoption effort can only be reviewed effectively when decisions, remaining debt, and completion criteria are all visible.** ADRs explain why a structure was chosen; the debt register shows which exceptions are accepted; tests and measurable criteria prove how far the scope has progressed.

Close work in small slices with evidence and clear ownership. There is no need to claim the entire system is perfect; what matters is proving that migrated slices follow dependency direction, preserve behavior, and have a clear plan for what remains.
