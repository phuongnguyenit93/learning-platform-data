# Filtering Violations with detectViolations()

When verifying architecture with Spring Modulith, a team sometimes needs to inspect all violations, classify them, and temporarily accept an exception documented in a migration plan. Calling ApplicationModules.verify() throws an exception immediately when violations are found. If you need to process the results before deciding whether the build should fail, use ApplicationModules.detectViolations().

This method returns a Violations object. You can inspect its messages, filter the violation set with a predicate, and then call throwIfPresent() to throw an exception if unaccepted violations remain. The key point of this exercise is understanding the filter direction: filter() retains violations for which the predicate returns true. Therefore, to exclude an approved exception, the predicate must return false for that exception.

In SPRING_MODULITH_MODULE_MODEL, this lab uses a simulated shop system with order, inventory, and catalog modules. We will intentionally create a dependency on an internal package, inspect the results, exclude exactly one narrowly scoped transitional violation, verify that another violation still fails the test, and remove the exception once migration completes.

## 1. Practice Objectives

After this lab, you will be able to:

- Create ApplicationModules from the application class.
- Use detectViolations() to collect architectural violations without throwing immediately.
- Read messages with getMessages() and check the result set with hasViolations().
- Understand how Violation differs from Violations.
- Use filter(Predicate<Violation>) to retain errors that still need attention.
- Use Violation.hasMessageContaining() to identify a specific exception.
- Call throwIfPresent() to keep the build failing if unapproved violations remain.
- Write tests ensuring a temporary exception does not mask a new error.
- Remove the exception filter after migration finishes.

## 2. Lab Context

The ShopApplication has three application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── inventory
│   ├── InventoryAvailability.java
│   └── internal
│       └── InventoryRepository.java
├── order
│   └── internal
│       └── LegacyStockLookup.java
└── catalog
    ├── ProductCatalog.java
    └── internal
        └── ProductRepository.java
~~~

The inventory module exposes InventoryAvailability in its root package. InventoryRepository resides in the internal package and is not an API other modules are permitted to use.

The catalog module also exposes its ProductCatalog API in its root package; ProductRepository resides in its internal package to serve catalog's implementation.

During legacy system migration, LegacyStockLookup still directly accesses InventoryRepository. The team recorded this as a temporary exception under tracking ticket ARCH-142, scheduled for removal once the legacy caller is migrated.

~~~java
package com.example.shop.inventory;

public interface InventoryAvailability {

    int availableQuantity(String sku);
}
~~~

~~~java
package com.example.shop.inventory.internal;

public interface InventoryRepository {

    int availableQuantity(String sku);
}
~~~

~~~java
package com.example.shop.catalog;

public interface ProductCatalog {

    boolean exists(String productId);
}
~~~

~~~java
package com.example.shop.catalog.internal;

public interface ProductRepository {

    boolean exists(String productId);
}
~~~

~~~java
package com.example.shop.order.internal;

import com.example.shop.inventory.internal.InventoryRepository;
import org.springframework.stereotype.Component;

@Component
class LegacyStockLookup {

    private final InventoryRepository repository;

    LegacyStockLookup(InventoryRepository repository) {
        this.repository = repository;
    }

    int availableQuantity(String sku) {
        return repository.availableQuantity(sku);
    }
}
~~~

Because inventory is a closed module and InventoryRepository belongs to an internal package, that dependency violates encapsulation. This is a genuine violation. Filtering it temporarily in this lab only demonstrates how to manage an approved exception; the ultimate goal remains migrating the caller to InventoryAvailability.

## 3. Preparing the Architecture Test

Create a test in the application's test source set:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Run the test and observe the output. If there is a dependency on an internal package, verify() throws an exception describing the detected violations.

Read the full message. Do not stop after fixing the first class mentioned, because a single verification run can uncover multiple invalid dependencies at once.

## 4. Collecting Violations with detectViolations()

Replace verify() with detectViolations():

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.Violations;

class ModularityTests {

    @Test
    void detectsModuleViolations() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        Violations violations = modules.detectViolations();

        violations.getMessages().forEach(System.out::println);
    }
}
~~~

detectViolations() executes the verifications and returns Violations instead of throwing immediately on failure. We can inspect the results before deciding how to handle them.

Key APIs:

| API | Meaning |
|---|---|
| ApplicationModules.detectViolations() | Runs verification and returns a Violations set |
| ApplicationModules.detectViolations(options) | Runs verification using the supplied VerificationOptions |
| Violations.hasViolations() | Indicates whether any violations remain in the set |
| Violations.getMessages() | Returns the list of violation messages |
| Violations.filter(predicate) | Returns a set containing only violations matching the predicate |
| Violations.throwIfPresent() | Throws the Violations object itself if violations remain |
| Violation.getMessage() | Retrieves the message of a single violation |
| Violation.hasMessageContaining(text) | Checks whether the message contains the given text |

ApplicationModules.detectViolations() always executes verification when called. This differs from verify(), which skips re-running if verification has already run on the same instance. Therefore, if you want to inspect specific results after changing VerificationOptions, call detectViolations(options) with the options you want to test.

## 5. Checking the State of the Violation Set

Not every run produces errors. Use hasViolations() to distinguish the two cases:

~~~java
Violations violations =
        ApplicationModules.of(ShopApplication.class).detectViolations();

if (violations.hasViolations()) {
    System.out.println("Architectural violations detected:");
    violations.getMessages().forEach(System.out::println);
} else {
    System.out.println("No violations detected.");
}
~~~

getMessages() returns a list of messages for logging or test reporting. You can use the message count to assist diagnostics:

~~~java
int messageCount = violations.getMessages().size();
System.out.println("Message count: " + messageCount);
~~~

Do not rely on message count to deduce the exact number of invalid dependencies in all cases. A composite violation may contain multiple details. Read the message contents and source references before classifying.

## 6. Understanding the Direction of filter()

This is the most critical point of the lab.

~~~java
Violations filtered = violations.filter(predicate);
~~~

filter() keeps violations for which the predicate returns true. It does not mean "filter out whatever the predicate matches."

For example, if you want to keep only errors mentioning LegacyStockLookup:

~~~java
Violations onlyLegacy = violations.filter(
        violation -> violation.hasMessageContaining("LegacyStockLookup"));
~~~

The resulting onlyLegacy contains only matching violations. If you call onlyLegacy.throwIfPresent(), those violations will still fail the test.

To skip an approved exception and retain all other errors, negate the predicate:

~~~java
Violations remaining = violations.filter(
        violation -> !isApprovedTemporaryException(violation));
~~~

In this example:

- The predicate returns false for the approved violation, so that violation is excluded from the result.
- The predicate returns true for all other violations, so they are retained.
- throwIfPresent() throws an exception only if remaining still contains errors.

If you forget the negation operator, the filter keeps the very exception meant to be ignored and drops all other errors. That is a dangerous logic bug because the test behaves in the exact opposite way of what the team intended.

## 7. Narrowly Identifying Exceptions with Violation.hasMessageContaining()

In the Spring Modulith API, Violation represents a single architectural violation. You can use hasMessageContaining() to match a specific message fragment.

Define the predicate for the lab's exception:

~~~java
import org.springframework.modulith.core.Violation;

private static boolean isApprovedTemporaryException(Violation violation) {
    return violation.hasMessageContaining("LegacyStockLookup")
            && violation.hasMessageContaining("InventoryRepository");
}
~~~

The predicate requires both the consumer name LegacyStockLookup and the internal type InventoryRepository to appear in the message. This condition is far narrower than ignoring every violation mentioning the order or inventory module.

Verify the substring against actual diagnostic messages produced by the Spring Modulith version your project uses. If the message does not contain simple names as shown, adjust the predicate to a stable substring from the real diagnostic output.

Do not use an overly broad condition such as:

~~~java
private static boolean isApprovedTemporaryException(Violation violation) {
    return violation.hasMessageContaining("order");
}
~~~

Such a condition could accidentally silence many unrelated violations in the order module, including brand-new ones introduced later.

## 8. Combining detectViolations(), filter(), and throwIfPresent()

Here is the core pattern of this exercise:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.Violation;
import org.springframework.modulith.core.Violations;

class ModularityTests {

    @Test
    void ignoresOnlyApprovedLegacyViolation() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        Violations detected = modules.detectViolations();

        detected.getMessages().forEach(System.out::println);

        Violations remaining = detected.filter(
                violation -> !isApprovedTemporaryException(violation));

        remaining.throwIfPresent();
    }

    private static boolean isApprovedTemporaryException(Violation violation) {
        return violation.hasMessageContaining("LegacyStockLookup")
                && violation.hasMessageContaining("InventoryRepository");
    }
}
~~~

Processing flow:

~~~mermaid
flowchart TD
    A["ApplicationModules.detectViolations()"] --> B["Violations"]
    B --> C["Print and inspect getMessages()"]
    C --> D["filter(predicate)"]
    D --> E{"Does violation match approved exception?"}
    E -->|Yes| F["Predicate false: drop from remaining set"]
    E -->|No| G["Predicate true: keep"]
    F --> H["Remaining set"]
    G --> H
    H --> I{"Any violations left?"}
    I -->|No| J["throwIfPresent() finishes normally"]
    I -->|Yes| K["throwIfPresent() throws Violations"]
~~~

This pattern does not fix the invalid dependency. It merely allows the pipeline to pass while the approved exception exists. The team still needs an issue, an owner, and a deadline to eliminate the exception.

## 9. Ensuring the Filter Does Not Mask New Errors

A solid filter must prove two things:

1. The approved exception is removed from the remaining set.
2. Any other violation is retained and causes the test to fail.

To verify the second point, intentionally add another invalid dependency—for instance, a class in order accessing ProductRepository in catalog.internal. Its message will not match both LegacyStockLookup and InventoryRepository simultaneously.

~~~java
package com.example.shop.order.internal;

import com.example.shop.catalog.internal.ProductRepository;
import org.springframework.stereotype.Component;

@Component
class LegacyProductLookup {

    private final ProductRepository repository;

    LegacyProductLookup(ProductRepository repository) {
        this.repository = repository;
    }
}
~~~

Re-run the test:

- The LegacyStockLookup → InventoryRepository violation is dropped from remaining.
- The LegacyProductLookup → ProductRepository violation does not match the exception.
- remaining.hasViolations() returns true.
- remaining.throwIfPresent() throws an exception and the test fails.

This is the expected outcome. The filter permits exactly one exception while keeping the guardrail active for every other error.

## 10. Writing Assertions for Filtered Results

You can write clearer JUnit tests:

The test methods below live in the ModularityTests class in package com.example.shop. Use these imports for all three examples:

~~~java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.Violations;
~~~

~~~java
@Test
void filtersOnlyTheApprovedLegacyDependency() {
    Violations detected =
            ApplicationModules.of(ShopApplication.class).detectViolations();

    assertTrue(detected.hasViolations(),
            "Fixture must contain the known legacy violation");

    Violations remaining = detected.filter(
            violation -> !isApprovedTemporaryException(violation));

    assertTrue(remaining.hasViolations(),
            "Second fixture must prove non-exempt errors remain");

    remaining.getMessages().forEach(System.out::println);
}
~~~

This test assumes the fixture contains both the approved exception and another error. If only the single exception exists, remaining.hasViolations() would be false. Design clear fixtures rather than reusing the same assertion across two different states.

A separate test for the exception-only state:

~~~java
@Test
void leavesNoViolationsWhenOnlyApprovedExceptionExists() {
    Violations detected =
            ApplicationModules.of(ShopApplication.class).detectViolations();

    Violations remaining = detected.filter(
            violation -> !isApprovedTemporaryException(violation));

    assertFalse(remaining.hasViolations());
    remaining.throwIfPresent();
}
~~~

Another test for the case with an unexpected violation:

~~~java
@Test
void stillFailsWhenAnUnexpectedViolationExists() {
    Violations detected =
            ApplicationModules.of(ShopApplication.class).detectViolations();

    Violations remaining = detected.filter(
            violation -> !isApprovedTemporaryException(violation));

    assertTrue(remaining.hasViolations());
    assertThrows(Violations.class, remaining::throwIfPresent);
}
~~~

These two examples represent two distinct fixture states. Do not run both tests against a single source structure that always produces both violations simultaneously.

## 11. What Are the Limitations of Message-Based Filtering?

Violation provides its message and the hasMessageContaining() method, making message filtering a practical way to identify a specific exception. However, messages are diagnostic text and may change when library versions or diagnostic phrasing evolve.

When filtering by message:

- Choose strings specific enough to pinpoint the exact dependency.
- Combine multiple conditions when needed to distinguish consumer and provider.
- Avoid generic terms like order, inventory, internal, or dependency on their own.
- When upgrading Spring Modulith, re-verify messages and filter tests.
- If a message changes, update the predicate only after confirming the violation still represents the same exception.

Do not turn message inspection into a general-purpose parser for all violations. A filter should handle only a known exception, not act as an error-inference engine.

## 12. Do Not Let a Temporary Exception Become Permanent Policy

Introducing a filter into tests means a known violation no longer blocks builds. Therefore, the exception must be tracked like technical debt:

| Field | Example |
|---|---|
| Consumer | LegacyStockLookup |
| Provider | inventory |
| Internal reference | InventoryRepository |
| Reason | Legacy caller not yet migrated to module API |
| Tracking ID | ARCH-142 |
| Owner | Order migration team |
| Target deadline | Release agreed upon in the migration plan |
| Filter removal condition | No remaining references to InventoryRepository |

Once the completion condition is met:

1. Migrate LegacyStockLookup to InventoryAvailability.
2. Remove the import of inventory.internal.InventoryRepository.
3. Delete the isApprovedTemporaryException() predicate.
4. Call ApplicationModules.verify() or detectViolations().throwIfPresent() with no exceptions.
5. Close the migration issue once code and checks are complete.

Do not simply delete the filter and treat the failing test as the end of it. Fix the dependency in source code first so module boundaries are genuinely respected.

## 13. When to Use detectViolations() vs. verify()?

| Need | Suitable API |
|---|---|
| Just need pass/fail across all rules | verify() |
| Need to inspect each violation before deciding | detectViolations() |
| Need to temporarily ignore an approved exception | detectViolations().filter(...).throwIfPresent() |
| Need to display all messages in a report | detectViolations().getMessages() |
| Need to run verification with additional ArchRules | detectViolations(options) |
| Need to assert the filtered set is empty | hasViolations() then throwIfPresent() |

detectViolations() does not replace verify() in every scenario. It gives you control over results before throwing an exception. When there are no exceptions to handle, verify() remains the concise way to enforce module boundaries.

## 14. Checking the Impact of VerificationOptions

By default, verification may include additional rules depending on the classpath, such as jMolecules verifications when that library is present.

If your lab needs custom options, pass them into detectViolations():

~~~java
import org.springframework.modulith.core.VerificationOptions;

VerificationOptions options = VerificationOptions.defaults();

Violations violations =
        ApplicationModules.of(ShopApplication.class)
                .detectViolations(options);
~~~

When adding custom ArchRules, decide clearly whether to retain default additional rules or replace them. andAdditionalVerifications() registers new rules alongside defaults; withAdditionalVerifications() redefines the set of additional verifications. Never tweak options simply to make a violation disappear without identifying its source.

When comparing two runs, record both classpath and options. If the classpath differs, the verification set may differ even when source code has not changed.

## 15. Self-Guided Exercises

### Exercise A — Observe All Violations

1. Create ApplicationModules from ShopApplication.
2. Call detectViolations().
3. Print all messages.
4. Confirm hasViolations() reflects the true state.
5. Record the consumer, provider, and package from each message.

Expected outcome: you can pinpoint exactly which dependency is violating rules without reading an entire stack trace.

### Exercise B — Filter Exactly One Exception

1. Write a predicate matching LegacyStockLookup and InventoryRepository.
2. Call filter() with the negated predicate.
3. Print getMessages() of the remaining set.
4. Call throwIfPresent().

Expected outcome: exception ARCH-142 is gone from remaining; all other violations remain.

### Exercise C — Prove New Errors Are Not Masked

1. Add LegacyProductLookup referencing catalog.internal.ProductRepository.
2. Run detectViolations().
3. Reuse the predicate from Exercise B.
4. Confirm remaining.hasViolations() is true.
5. Confirm throwIfPresent() throws Violations.

Expected outcome: the filter does not drop the new catalog violation.

### Exercise D — Remove the Exception

1. Migrate LegacyStockLookup to InventoryAvailability.
2. Remove the dependency on InventoryRepository.
3. Remove the exception predicate and ARCH-142 reference from the test.
4. Run module verification without any filter.

Expected outcome: the test passes without needing any exception.

## 16. Lab Acceptance Criteria

The lab is complete when:

- [ ] You can construct the module model from ShopApplication.
- [ ] At least one intentional violation has been created.
- [ ] You have printed and read getMessages().
- [ ] You understand hasViolations() and throwIfPresent().
- [ ] You understand that filter() retains elements accepted by the predicate.
- [ ] The exception predicate accurately identifies both consumer and provider.
- [ ] The approved violation is removed from the remaining set.
- [ ] Unrelated violations still cause the test to fail.
- [ ] The exception has a tracking ID, owner, and termination condition.
- [ ] After migration, the filter is removed and verification runs without exceptions.

## 17. Common Mistakes When Filtering Violations

| Mistake | Consequence | Fix |
|---|---|---|
| Using filter(v -> isApproved(v)) then throwIfPresent() | Retains the exact violation meant to be ignored | Negate the predicate to retain remaining errors |
| Filtering by an overly broad module name | Masks new errors inside that module | Combine specific consumer and provider |
| Not reading getMessages() before writing the predicate | Predicate fails to match or over-matches | Print actual diagnostics first |
| Skipping all additional verifications | Loses valuable architectural rules | Filter only the specific violation |
| Not checking hasViolations() after filtering | Unclear whether errors remain or set is empty | Check state before throwIfPresent() |
| Keeping exceptions indefinitely | Invalid dependencies become normalized | Assign owner, issue, and removal condition |
| Only testing that the exception passes | Does not prove other errors are still caught | Add a fixture creating a second violation |
| Filtering messages with brittle substrings | May break after version upgrades | Use distinctive substrings and re-verify on upgrades |

## 18. Conclusion

ApplicationModules.detectViolations() allows you to collect and process architectural violations before deciding to throw an exception. The Violations object exposes getMessages(), hasViolations(), filter(), and throwIfPresent(); each Violation can be inspected via its message or hasMessageContaining().

Remember that filter() keeps elements matching the predicate. To skip an approved exception, the predicate must return false for that exception and true for all remaining violations. Filters must be narrow in scope, have an owner and deadline, and tests must prove other violations still fail. Once migration completes, fix the dependency in source code, delete the filter, and restore full verification. That keeps detectViolations() as a controlled transition tool rather than a mechanism to hide architectural flaws.

## References

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [ApplicationModules API — Spring Modulith 1.4.13](https://docs.spring.io/spring-modulith/docs/1.4.13/api/org/springframework/modulith/core/ApplicationModules.html)
- [Violations API — Spring Modulith 1.4.13](https://docs.spring.io/spring-modulith/docs/1.4.13/api/org/springframework/modulith/core/Violations.html)
- [Violation API — Spring Modulith 1.4.13](https://docs.spring.io/spring-modulith/docs/1.4.13/api/org/springframework/modulith/core/Violation.html)
