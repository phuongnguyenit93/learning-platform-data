# Managing Exceptions and Architectural Debt Without Disabling Entire Rules

In an evolving system, some old architectural violations may exist and take time to resolve. If you turn off a rule so the build keeps passing, new violations will slip in unnoticed. A better way to manage this is to keep the rule active, record a baseline of known violations, and attach each debt item to a scope, an accountable owner, and a resolution deadline.

In Clean Architecture, rules typically protect the Dependency Rule, boundaries between domain and adapters, or independence between modules. Exceptions must be treated as owned debt with a removal plan, not as a permanent part of the architecture.

## 1. Distinguishing Old Violations from New Violations

Suppose an application already has several application classes depending directly on infrastructure. The team wants to prevent new dependencies while gradually fixing the old ones.

ArchUnit provides `FreezingArchRule` to freeze the existing set of violations. Violations already recorded in the baseline are temporarily accepted; new violations fail the test.

```java
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import com.tngtech.archunit.library.freeze.FreezingArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class ArchitectureRulesTest {
    @ArchTest
    static final ArchRule application_must_not_depend_on_adapters =
        FreezingArchRule.freeze(
            noClasses()
                .that().resideInAPackage("..application..")
                .should().dependOnClassesThat()
                .resideInAnyPackage("..adapter..", "..infrastructure..")
        );
}
```

`FreezingArchRule` baselines are stored in ArchUnit's violation store. Configure the store path and baseline creation permissions according to the ArchUnit version in use; treat initial baseline creation as a change to be reviewed and committed alongside the test. CI should only read the committed baseline. Never automatically rewrite the baseline after a test failure, as doing so could accidentally accept new violations.

Split rules along meaningful boundaries, such as per module or per dependency type. An overly broad rule can produce a huge baseline, making ownership hard to assign and debt-reduction progress hard to evaluate.

## 2. Recording Scoped and Time-Bounded Exceptions

A baseline shows which violations exist, but does not explain why they are accepted. Maintain metadata for each exception: tracking ID, specific dependency, rationale, accountable person or team, and expiration date.

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.List;

record ArchitectureDebt(
    String id,
    String dependency,
    String reason,
    String owner,
    LocalDate expiresOn
) {}

class ArchitectureDebtTest {
    private static final List<ArchitectureDebt> KNOWN_DEBT = List.of(
        new ArchitectureDebt(
            "ARCH-142",
            "orders.application.LegacyPayment -> payments.infrastructure.PaymentDao",
            "Legacy payment flow awaiting migration to PaymentPort",
            "team-orders",
            LocalDate.of(2027, 3, 31)
        )
    );

    @org.junit.jupiter.api.Test
    void every_exception_has_an_owner_and_a_valid_expiry() {
        var today = LocalDate.now(Clock.systemUTC());

        for (var debt : KNOWN_DEBT) {
            org.junit.jupiter.api.Assertions.assertFalse(debt.id().isBlank());
            org.junit.jupiter.api.Assertions.assertFalse(debt.dependency().isBlank());
            org.junit.jupiter.api.Assertions.assertFalse(debt.reason().isBlank());
            org.junit.jupiter.api.Assertions.assertFalse(debt.owner().isBlank());
            org.junit.jupiter.api.Assertions.assertFalse(
                debt.expiresOn().isBefore(today), debt.id() + " has expired"
            );
        }
    }
}
```

Each entry in the list must point to an exact violation in the baseline. During review, match the dependency in metadata against the path reported by ArchUnit. Once an item is fixed, remove the corresponding debt entry and update the baseline in an intentional change. An expiration test makes expired exceptions fail CI, forcing the team either to renew with justification or complete the fix.

## 3. Scoping Exceptions to the Smallest Level

When a special dependency must be permitted, identify precisely:

- Which source class and target class form the dependency.
- Why that dependency is temporarily necessary.
- Which module or team owns removing it.
- Under what conditions and by what date the exception must be revisited.

Avoid skipping an entire `..application..` package, the `orders` module, or a feature group because of one legacy class. The larger the skipped scope, the more new changes can slip through. If an exception can be replaced by a stable port, create the port in the policy-owning layer and move the implementation to an adapter; the rule can then stay strict with no exception needed.

For example, `orders.application.LegacyPayment` currently calls `payments.infrastructure.PaymentDao`. The fix is to define `PaymentPort` at the application boundary, have the use case depend on the port, and let the infrastructure adapter implement that port. When the migration is complete, remove entry `ARCH-142` from the debt list and baseline.

## 4. Tracking Debt Reduction Progress

Evaluate architectural debt on every change:

1. Inspect rule reports to distinguish new violations from violations already in the baseline.
2. Reject changes that increase violation counts or widen exception scope without a reviewed decision.
3. Prioritize fixing items that have expired, affect multiple modules, or impede frequent changes.
4. After fixing, remove the exception metadata and update the baseline in the same pull request.
5. Periodically review owners, reasons, and expiration dates of remaining items.

You can track remaining violation counts by module or rule group to observe trends. A shrinking count is a helpful signal, though you must also look at dependency severity and impact per violation; one cross-module cycle may be riskier than several localized violations.

## 5. Checklist for Rules and Exceptions

- Architecture rules still run in CI across all production bytecode in scope.
- Baselines are reviewed and stored in version control; CI never auto-updates baselines.
- Every exception has a specific dependency, reason, owner, and expiration date.
- Tests fail when an exception lacks metadata or has expired.
- Entire packages or modules are never excluded just to hide a single violation.
- Once fixed, the exception and corresponding baseline entry are removed in the same change.

Baselines help teams improve architecture incrementally while still catching regressions. When every exception has a scope, an owner, and a deadline, architectural debt becomes trackable work that shrinks over time instead of an excuse to disable the rules protecting the system.
