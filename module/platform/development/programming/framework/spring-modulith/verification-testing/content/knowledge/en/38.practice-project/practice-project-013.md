# Writing a Report and Diagnosing a Failing Test

This is a **practice project** in `SPRING_MODULITH_VERIFICATION_TESTING`: practicing how to read a failing JUnit result, trace back from an assertion to the interaction flow across Spring Modulith modules, and write a reproducible report. The exercise tracks **one specific bug**: the `inventory` module receives an order-placed event yet saves the wrong reservation quantity. The exercise uses `@ApplicationModuleTest`, `Scenario`, JPA, and Surefire reports; `ApplicationModules.verify()` serves as a complementary boundary check when confirming the fix.

The application classes below are **sample code for the practice project**, not built-in Spring Modulith APIs. The log excerpts are **expected output when the bug is intentionally planted**, not logs executed within this document. You need a Spring Boot 3.x application with Java 17+, Spring Data JPA, H2 (test runtime), Spring Modulith Test, JUnit 5, and AssertJ; manage dependency versions via a compatible Spring Boot/Spring Modulith BOM. Place the application class `ShopApplication` in package `com.example.shop`, with two direct modules beneath the root package: `ordering` and `inventory`.

## 1. Defining Requirements, Target Red Test, and Evidence to Deliver

**Business requirement:** when `ordering` emits `OrderPlaced(orderId, quantity=3)` inside a **committed** transaction, the listener in `inventory` must create one `Reservation` with the same `orderId` and `quantity=3`. Each `orderId` in the exercise may create only one record.

| Item | Practice Exercise Convention |
| --- | --- |
| Input | Event `OrderPlaced(UUID orderId, int quantity)` with `quantity=3` |
| Expected result | `Reservation.orderId` matches and `Reservation.quantity == 3` |
| Target test | `ReservationOnOrderPlacedTest.savesExactQuantity` |
| Planted bug | Listener saves `event.quantity() - 1`, so the result is `2` |
| Deliverable report | Repro command, environment/commit, failure excerpt, root cause, fix diff, re-run result |

Keep the input and oracle (`expected=3`) fixed throughout diagnosis. Never edit the assertion to `isEqualTo(2)` just to turn the test green. The exercise passes when you distinguish the **symptom** (expected 3, actual 2) from the **root cause** (the subtraction inside the listener), while recording post-fix evidence.

## 2. Preparing Two Modules and the Event Contract

Minimal package structure:

```text
com.example.shop
├── ShopApplication.java
├── ordering
│   └── OrderPlaced.java            # Public API of the ordering module
└── inventory
    ├── Reservation.java
    ├── ReservationRepository.java
    ├── ReserveOnOrderPlaced.java
    └── ReservationOnOrderPlacedTest.java  # In src/test/java
```

Place the public event in the **root package of the `ordering` module** so `inventory` does not need to import from an internal package:

```java
// com/example/shop/ordering/OrderPlaced.java
package com.example.shop.ordering;

import java.util.UUID;

public record OrderPlaced(UUID orderId, int quantity) {}
```

Use a JPA entity so tests can query real persisted state:

```java
// com/example/shop/inventory/Reservation.java
package com.example.shop.inventory;

import jakarta.persistence.*;
import java.util.UUID;

@Entity
@Table(name = "reservations", uniqueConstraints =
        @UniqueConstraint(name = "uk_reservation_order", columnNames = "order_id"))
public class Reservation {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "order_id", nullable = false)
    private UUID orderId;

    @Column(nullable = false)
    private int quantity;

    protected Reservation() {}

    public Reservation(UUID orderId, int quantity) {
        this.orderId = orderId;
        this.quantity = quantity;
    }

    public UUID getOrderId() { return orderId; }
    public int getQuantity() { return quantity; }
}
```

```java
// com/example/shop/inventory/ReservationRepository.java
package com.example.shop.inventory;

import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ReservationRepository extends JpaRepository<Reservation, UUID> {
    Optional<Reservation> findByOrderId(UUID orderId);
}
```

For the lab, configure an isolated H2 database for tests and generate the schema from entities (e.g., `spring.jpa.hibernate.ddl-auto=create-drop` in the test profile). Never use a production database to plant bugs. The unique constraint on `order_id` prevents test queries from being confused by duplicate records.

## 3. Planting Exactly One Bug in the Listener Under Diagnosis

The `inventory` module listener uses `@ApplicationModuleListener`, operating as a transactional event listener and asynchronous by default. `save` still executes, making this a **business logic bug** rather than a compilation or context-startup failure:

```java
// com/example/shop/inventory/ReserveOnOrderPlaced.java
package com.example.shop.inventory;

import com.example.shop.ordering.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ReserveOnOrderPlaced {

    private final ReservationRepository reservations;

    ReserveOnOrderPlaced(ReservationRepository reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        // INTENTIONAL BUG: off by 1 from the quantity received from the ordering module.
        reservations.save(new Reservation(event.orderId(), event.quantity() - 1));
    }
}
```

Do not simultaneously introduce missing annotations, wrong packages, or deleted repositories in the same run; keeping a single faulty variable lets the report isolate the root cause cleanly. Keep `OrderPlaced` in the public API: the bug to find is a data transformation error, not a module dependency violation.

## 4. Writing an Integration Test with Assertions and a Real Transaction Commit

Place the test class in `com.example.shop.inventory` so `@ApplicationModuleTest` boots the module containing the listener. Use `TransactionTemplate` so the event is published inside a transaction and **commits** before `Scenario` waits for listener side effects. Never annotate the test method with `@Transactional`, because default rollback can stop `AFTER_COMMIT` listeners from running.

```java
// src/test/java/com/example/shop/inventory/ReservationOnOrderPlacedTest.java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.ordering.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
class ReservationOnOrderPlacedTest {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired PlatformTransactionManager transactionManager;
    @Autowired ReservationRepository reservations;

    @Test
    void savesExactQuantity(Scenario scenario) {
        UUID orderId = UUID.randomUUID();
        OrderPlaced event = new OrderPlaced(orderId, 3);

        scenario.stimulate(() -> new TransactionTemplate(transactionManager)
                    .executeWithoutResult(tx -> publisher.publishEvent(event)))
                .andWaitForStateChange(() -> reservations.findByOrderId(orderId))
                .andVerify(found -> {
                    Reservation saved = found.orElseThrow();
                    assertThat(saved.getOrderId()).isEqualTo(orderId);
                    assertThat(saved.getQuantity())
                            .as("Reserved quantity must equal the quantity of OrderPlaced")
                            .isEqualTo(event.quantity());
                });
    }
}
```

`Scenario.andWaitForStateChange(...)` waits for `Optional<Reservation>` to transition from empty to present; `andVerify(...)` is where **contents** are checked. When the listener saves quantity `2`, the test fails at the assertion. If the listener never runs, the test fails due to timeout; that is a **different failure mode** and must be distinguished in the report. `PublishedEvents` proves only the event-publishing side, never replacing assertions on listener database writes.

## 5. Reproducing a Failing Test and Preserving Evidence Intact

Assume the project uses Maven Wrapper and Surefire to run JUnit 5. In the project root directory, run only the target test:

```powershell
# Windows PowerShell
.\mvnw.cmd "-Dtest=ReservationOnOrderPlacedTest" test
```

```bash
# Linux/macOS
./mvnw -Dtest=ReservationOnOrderPlacedTest test
```

Record the command, module path, current commit hash, Java/Maven/Spring versions, and execution timestamp. Once the test finishes, extract from the Surefire report (typically under `target/surefire-reports/`) the test name, total tests run, failure message, and stack trace. Never edit raw logs before capturing the relevant excerpt in the report.

Example **expected log** when the bug in section 3 is active (exact phrasing and report filename vary by version):

```text
ReservationOnOrderPlacedTest.savesExactQuantity  FAILED
Reserved quantity must equal the quantity of OrderPlaced
expected: 3
 but was: 2
Tests run: 1, Failures: 1, Errors: 0, Skipped: 0
```

If your machine produces `Errors: 1` because the context or database failed to boot, you **cannot** yet conclude the off-by-one quantity bug; fix that environment issue first and re-reproduce the exact case. Never claim successful execution based solely on illustrative output.

## 6. Reading the Failure Report in Order So You Never Fix the Wrong Thing

In `target/surefire-reports`, the file `TEST-com.example.shop.inventory.ReservationOnOrderPlacedTest.xml` (filename may vary by configuration) typically contains the testcase, failure type, message, and stack trace. Read both console output and the XML report; cross-check `tests`, `failures`, `errors`, and `skipped` to verify **the target test actually ran**.

| Clue in Results | Next Investigation Step |
| --- | --- |
| `expected: 3, actual: 2` after entity found | Oracle ran; trace data inside listener or `quantity` transformation |
| `Scenario` timeout | Check listener bean, `AFTER_COMMIT` phase, transaction, and repository before inspecting payload |
| `Failed to load ApplicationContext` | Check dependencies, component scan, datasource, and module config; not an assertion failure |
| `Tests run: 0` or test `skipped` | Check JUnit/Surefire discovery, annotations, and run flags; never log as green |

For this case, focus on the failure line in `savesExactQuantity` and the `saved.getQuantity() == event.quantity()` assertion. Most framework stack trace frames can be trimmed in the summary, while keeping a path to the full log so others can inspect deeper.

## 7. Tracing Back from Input to Database State

Work backward from the **wrong value** rather than guessing from the test name. Build an observation table across checkpoints for the same `orderId`:

| Observation Point | Expected Value | Value in Buggy Code | Meaning |
| --- | --- | --- | --- |
| Test creates `new OrderPlaced(id, 3)` | `3` | `3` | Fixture is accurate |
| `publishEvent(event)` inside committed tx | Event carries `3` | Event carries `3` | Input stimulus is accurate |
| Listener `on(OrderPlaced)` | Passes `3` to repository | Computes `3 - 1` | Exact site of wrong transformation |
| `Reservation` read from database | `quantity=3` | `quantity=2` | Assertion catches discrepancy |

Practical check sequence: confirm the entity's `orderId` matches the test's ID; if a record exists, inspect `getQuantity()`; then check the `new Reservation(...)` line in the listener. You can set a breakpoint inside `on(...)` or enable SQL logging in test configuration to confirm the query. SQL logs are supporting evidence, **never a substitute** for assertions comparing business values.

**Diagnostic conclusion of the exercise:** `@ApplicationModuleListener` created the record for the right order, yet `event.quantity() - 1` broke the contract of preserving quantity verbatim. The bug lies in the mapping logic of the `inventory` listener; there is no evidence blaming `ApplicationModules.verify()` or coverage counters. Never tweak transaction configuration or raise timeouts when the test already observed the record with the wrong value.

## 8. Writing a Short, Verifiable, and Reproducible Report

A solid report answers four questions completely: **what failed, where the evidence is, why it failed, and how the fix was verified**. The template below contains illustrative case details; fill in actual versions/commits/paths after running:

```markdown
# Test Failure Report — ReservationOnOrderPlacedTest.savesExactQuantity

- Status: FAIL before fix; PASS after fix (mark PASS only after re-running).
- Environment: Java <version>; Spring Boot <version>; Spring Modulith <version>.
- Revision: <git-commit>; run timestamp: <timestamp>; OS: <os>.
- Repro command: ./mvnw -Dtest=ReservationOnOrderPlacedTest test
- Artifact: target/surefire-reports/TEST-...ReservationOnOrderPlacedTest.xml

## Requirement and Symptom
OrderPlaced(orderId=<uuid>, quantity=3) must create Reservation.quantity=3.
Example planted bug: assertion expected=3, actual=2; 1 failed test.

## Evidence and Root Cause
- Fixture published event quantity=3 inside a committed transaction.
- Scenario found the Reservation for the same orderId.
- Listener created Reservation(event.orderId(), event.quantity() - 1).
- Root cause: quantity mapping subtracted 1 before persisting.

## Fix and Verification
- Fix: pass event.quantity() unmodified when constructing Reservation.
- Targeted test: <command, actual tests/failures/errors/skipped>.
- Full suite/architecture gate: <command, actual outcome>.
- Unverified scope: <if any, state explicitly>.
```

The `<...>` placeholders must be filled with directly observed data, never extrapolated. Attach a concise stack trace under evidence and keep the full report in CI artifacts; never paste sensitive database data or tokens into reports.

## 9. Applying the Minimal Fix and Running Verification

Change only **one expression** in `ReserveOnOrderPlaced`:

```diff
 @ApplicationModuleListener
 public void on(OrderPlaced event) {
-    reservations.save(new Reservation(event.orderId(), event.quantity() - 1));
+    reservations.save(new Reservation(event.orderId(), event.quantity()));
 }
```

Re-run the command from section 5 on the fixed code and read Surefire's actual counts. In this lab, the required outcome is `savesExactQuantity` **PASSing**, one record with matching `orderId` and `quantity=3`, and zero failures/errors; never accept "PASS" if the test was not discovered. Then run the full JUnit suite per project configuration, e.g. `./mvnw -B verify`, and ensure the architecture gate also runs:

```java
@Test
void moduleBoundariesRemainValid() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

The architecture test snippet above must live inside a JUnit class discovered by Surefire/Failsafe with imports for `ApplicationModules` and `ShopApplication`. `verify()` checks cross-module dependencies; it does not replace assertions on `Reservation` data. When wiring into CI, archive test reports as artifacts and fail the build on any red test; for integration tests named `*IT`, ensure Failsafe or an equivalent runner is configured.

## 10. Acceptance Checklist and Controlled Extension Exercises

Conclude the practice project only after verifying:

- [ ] `savesExactQuantity` actually ran under the test runner; recorded test/failure/error/skipped counts.
- [ ] Saved command, environment, revision, timestamp, and XML/console report path.
- [ ] Distinguished the `expected 3/actual 2` assertion failure from timeouts, context-load failures, or skipped tests.
- [ ] Pinpointed the exact single line of source producing the wrong value; traced evidence from event to entity.
- [ ] Report states requirement, reproduction steps, symptom, root cause, minimal change, and **actually executed** post-fix results.
- [ ] Test reads from the real repository and asserts both `orderId` and `quantity`.
- [ ] Re-ran the targeted test and full suite/quality gate, or explicitly documented any unrun scope and why.
- [ ] Reverted all other intentional faults; no debug configs or test data left in shared environments.

**Follow-up exercise (using the same test):** temporarily remove `@ApplicationModuleListener`, re-run, and compare the *timeout* report against the *assertion mismatch* report. Restore the annotation, then temporarily have the publisher emit the event inside a rolled-back transaction; explain why the `AFTER_COMMIT` listener creates no reservation. Finally, restore transaction commit and the right fix, and re-run to confirm PASS. Change only one factor per run; the report must cite distinct evidence for each new failure mode rather than reusing "wrong mapping" when symptoms no longer match.

**Final deliverable:** a report grounded in real logs, pinpointing the root cause of **one** JUnit failure and a minimal fix turning the red test green upon re-run. That is the regression-tracing workflow applicable across Spring Modulith event, database, and module-boundary tests.
