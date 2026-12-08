# Renaming and Reorganizing Code to Reveal Intent

You are assigned to fix an invoice reminder feature. The current method is only a few lines long, yet its parameters are named `s`, `d`, and `n`; the invoice status is represented by the number `1`; and the due-date condition uses two negated comparisons. The original author understood the snippet, but any maintainer has to read the comments and mentally compute which invoices will receive reminders.

This time the requirement is small: **make the code express its intent clearly while preserving its confirmed behavior**. You will practice reading a contract, recording current behavior, renaming using domain language, replacing magic numbers with named types, extracting rules into a component with clear responsibility, and writing boundary tests.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the attributes that determine whether source code is **reliable, understandable, and changeable**. In the **Practice** chapter, this lesson is a guided exercise in **renaming and reorganizing code to reveal intent**. The focus is helping readers understand purpose directly from names, types, and structure while using tests to catch unintended behavioral changes.

## Practice Objectives

After completing this exercise, you can:

- Read existing code and state its rules in domain language.
- Distinguish **capturing current behavior** from **verifying confirmed required behavior**.
- Rename classes, methods, parameters, and constants to reduce reliance on explanatory comments.
- Replace cryptic status codes with an `enum` and group related data using a `record`.
- Extract a business rule into a component with clear responsibility without introducing pointless abstractions.
- Write JUnit 5 tests covering normal paths, rejection states, boundary values, and invalid inputs.
- Review a diff to verify that refactoring preserves the contract and improves maintainability.

## 1. Context and Exercise Contract

The application sends reminders for invoices that are due soon. The business policy **confirmed for this exercise** is:

1. Only invoices in the **ISSUED** status are eligible for reminders.
2. An invoice is reminded if its due date falls **from today through the next three days**, inclusive of both endpoints.
3. Invoices with a due date before today do not fall under this upcoming-due reminder policy.
4. Invoices in DRAFT, PAID, or CANCELLED status are not reminded.
5. Status and due date are mandatory; if missing, fail immediately at the boundary with `NullPointerException`.
6. The method only **decides whether a reminder should be sent**. It does not send emails, update invoices, or write logs.

The legacy status codes are defined as follows:

| Legacy Code | Meaning |
| ---: | --- |
| 0 | DRAFT — draft invoice |
| 1 | ISSUED — issued invoice |
| 2 | PAID — paid invoice |
| 3 | CANCELLED — cancelled invoice |

The current date is passed into the method instead of reading the system clock directly. That keeps the rule testable with a fixed date and independent of when a machine runs it.

## 2. Initial Code: Works but Hard to Understand

Here is the current version of the feature:

~~~java
import java.time.LocalDate;
import java.util.Objects;

public final class ReminderService {
    public boolean check(int s, LocalDate d, LocalDate n) {
        Objects.requireNonNull(d, "d");
        Objects.requireNonNull(n, "n");

        // 0 = draft, 1 = issued, 2 = paid, 3 = cancelled.
        // Only remind issued invoices due within the next three days.
        if (s != 1) {
            return false;
        }
        return !d.isBefore(n) && !d.isAfter(n.plusDays(3));
    }
}
~~~

This snippet does not necessarily violate the stated contract, but the reader has to keep track of:

- What else `ReminderService` is responsible for besides deciding whether to remind.
- Which condition `check` is testing.
- What status `s` represents and what code `1` means.
- Which date `d` is: issue date, due date, or payment date.
- Whether `n` is today or the next day.
- Why two negated calls, `isBefore` and `isAfter`, are used.
- Whether "three days" includes the third day itself.

The comment is doing part of the work of decoding names and values. Call sites are equally opaque:

~~~java
boolean result = reminderService.check(1, dueDate, today);
~~~

A clearer call should let the reader see immediately that **invoice reminder eligibility is being evaluated**.

## 3. Step 1 — Write Down the Contract Before Touching Code

Before renaming or extracting anything, translate the policy into a decision table. This establishes which behavior must be preserved.

| Status | Due Date | Today's Date | Expected |
| --- | --- | --- | --- |
| ISSUED | 1 day before today | 2026-05-10 | Do not remind |
| ISSUED | Today | 2026-05-10 | Remind |
| ISSUED | Today + 3 days | 2026-05-10 | Remind |
| ISSUED | Today + 4 days | 2026-05-10 | Do not remind |
| DRAFT | Today + 1 day | 2026-05-10 | Do not remind |
| PAID | Today + 1 day | 2026-05-10 | Do not remind |
| CANCELLED | Today + 1 day | 2026-05-10 | Do not remind |

The two key boundaries are **today** and **today plus three days**. Testing only an invoice due in one day would not reveal whether overdue dates are accidentally included or the final day of the reminder window is excluded.

### Distinguishing Two Kinds of Tests

- A **characterization test** records the output produced by the current code for chosen inputs. It detects unintended changes during refactoring.
- An **acceptance test** verifies outputs against the confirmed business policy. If the legacy code has a bug, an acceptance test can deliberately expect a different result.

In this exercise, the decision table above is the business contract. Do not treat the existing expression as the sole source for generating expected values.

## 4. Step 2 — Write Behavior Tests Before Refactoring

Use JUnit 5 to record the cases for the legacy version:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.LocalDate;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class ReminderServiceCharacterizationTest {
    private final ReminderService service = new ReminderService();
    private static final LocalDate TODAY =
        LocalDate.of(2026, 5, 10);

    static Stream<Arguments> existingBehavior() {
        return Stream.of(
            Arguments.of(1, TODAY.minusDays(1), false),
            Arguments.of(1, TODAY, true),
            Arguments.of(1, TODAY.plusDays(3), true),
            Arguments.of(1, TODAY.plusDays(4), false),
            Arguments.of(0, TODAY.plusDays(1), false),
            Arguments.of(2, TODAY.plusDays(1), false),
            Arguments.of(3, TODAY.plusDays(1), false)
        );
    }

    @ParameterizedTest
    @MethodSource("existingBehavior")
    void recordsCurrentResults(
            int statusCode, LocalDate dueDate, boolean expected) {
        assertEquals(expected, service.check(statusCode, dueDate, TODAY));
    }

    @Test
    void rejectsMissingDates() {
        assertThrows(
            NullPointerException.class,
            () -> service.check(1, null, TODAY)
        );
        assertThrows(
            NullPointerException.class,
            () -> service.check(1, TODAY, null)
        );
    }
}
~~~

The tests use a fixed date rather than reading `LocalDate.now()`. That way results never depend on the date CI runs. Expected values come from the policy table.

**Action item:** run the tests on the initial version and confirm they pass. If any test fails, pause refactoring to investigate the discrepancy between the code and the contract. Do not alter expected values to force a pass just because the current implementation behaves differently.

## 5. Step 3 — Rename to State Intent Clearly

Replace names using domain concepts:

| Old Name | Clearer Name | Reason |
| --- | --- | --- |
| `ReminderService` | `InvoiceReminderPolicy` | Component only decides reminder policy |
| `check` | `shouldSendReminder` | States the exact question the method answers |
| `s` | `statusCode` | Indicates this is a status code |
| `d` | `dueDate` | Clarifies which date is represented |
| `n` | `today` | Clarifies the reference date for the window |
| `3` | `REMINDER_WINDOW_DAYS` | Names the three-day limit |

After renaming, an intermediate signature could look like:

~~~java
public boolean shouldSendReminder(
        int statusCode,
        LocalDate dueDate,
        LocalDate today) {
    Objects.requireNonNull(dueDate, "dueDate");
    Objects.requireNonNull(today, "today");

    if (statusCode != 1) {
        return false;
    }

    LocalDate lastReminderDate = today.plusDays(3);
    return !dueDate.isBefore(today)
        && !dueDate.isAfter(lastReminderDate);
}
~~~

Parameter and method names are clearer now, yet two issues remain:

- `statusCode != 1` still forces readers to memorize magic numbers.
- The literal `3` still lacks a stable name and meaning.

Renaming is a helpful improvement, but **not necessarily the final step**.

### When Should the Old API Be Kept?

If `ReminderService.check(...)` is a public API already consumed by other modules, renaming or changing parameter types can break compatibility. In that case:

1. Find all callers and determine usage scope.
2. Introduce the new clearly named API.
3. Migrate callers incrementally.
4. Keep an adapter or deprecated method during the transition if project policy requires it.
5. Delete the old API only after verifying no consumers remain.

Never treat a rename as purely internal if the signature is already a contract with other components.

## 6. Step 4 — Replace Status Codes with an Enum

The numeric code `1` does not convey business meaning. Create a status type:

~~~java
public enum InvoiceStatus {
    DRAFT,
    ISSUED,
    PAID,
    CANCELLED
}
~~~

The condition becomes far clearer:

~~~java
if (status != InvoiceStatus.ISSUED) {
    return false;
}
~~~

If statuses are stored as numbers in the database, convert legacy codes at the **persistence boundary** using an explicit mapper:

~~~java
public final class InvoiceStatusMapper {
    public InvoiceStatus fromLegacyCode(int statusCode) {
        return switch (statusCode) {
            case 0 -> InvoiceStatus.DRAFT;
            case 1 -> InvoiceStatus.ISSUED;
            case 2 -> InvoiceStatus.PAID;
            case 3 -> InvoiceStatus.CANCELLED;
            default -> throw new IllegalArgumentException(
                "Unknown invoice status code: " + statusCode
            );
        };
    }
}
~~~

The mapper makes clear how legacy data enters the domain. If an unexpected code arrives, the system fails loudly instead of silently treating it as non-remindable. Mapping should be tested, especially if historical data may contain other codes or null.

**Never use an enum's `ordinal()` as a persistent storage code.** Enum declaration order can change when new statuses are added. Use a mapper or explicitly defined stable codes.

## 7. Step 5 — Group Related Data

Passing three separate parameters lets callers swap arguments or pass inconsistent data. Status and due date can be grouped into a `record`:

~~~java
import java.time.LocalDate;
import java.util.Objects;

public record Invoice(
    InvoiceStatus status,
    LocalDate dueDate
) {
    public Invoice {
        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(dueDate, "dueDate");
    }
}
~~~

Call sites now express the domain concept directly:

~~~java
Invoice invoice = new Invoice(
    InvoiceStatus.ISSUED,
    LocalDate.of(2026, 5, 13)
);

boolean shouldRemind =
    policy.shouldSendReminder(invoice, LocalDate.of(2026, 5, 10));
~~~

A `record` fits because the example needs a small, shallowly immutable data carrier with clear accessors. If a real invoice has lifecycle behavior and multiple invariants to enforce, use a full domain class rather than stuffing every rule into a record.

## 8. Step 6 — Organize Rules into a Component With Clear Responsibility

Create `InvoiceReminderPolicy` to own the reminder decision rule:

~~~java
import java.time.LocalDate;
import java.util.Objects;

public final class InvoiceReminderPolicy {
    private static final long REMINDER_WINDOW_DAYS = 3;

    public boolean shouldSendReminder(
            Invoice invoice,
            LocalDate today) {
        Objects.requireNonNull(invoice, "invoice");
        Objects.requireNonNull(today, "today");

        if (invoice.status() != InvoiceStatus.ISSUED) {
            return false;
        }

        LocalDate lastReminderDate =
            today.plusDays(REMINDER_WINDOW_DAYS);

        return !invoice.dueDate().isBefore(today)
            && !invoice.dueDate().isAfter(lastReminderDate);
    }
}
~~~

Read the method sequentially:

1. Validate mandatory invoice and current date.
2. Immediately reject statuses other than ISSUED.
3. Calculate the final date of the reminder window.
4. Check whether the due date falls within today through the final date inclusive.

The name `REMINDER_WINDOW_DAYS` clarifies the meaning of the constant. The name `lastReminderDate` signals that the last day is **inclusive**. The guard clause exposes the rejection path before the date check.

### Why Not Extract Every Expression Into a Helper?

There is no need to create methods such as:

~~~java
private static boolean isIssued(Invoice invoice) {
    return invoice.status() == InvoiceStatus.ISSUED;
}

private static boolean isDueDateAfterToday(Invoice invoice, LocalDate today) {
    return !invoice.dueDate().isBefore(today);
}
~~~

Such helpers are only useful when they represent a reused concept or hide genuine complexity. Wrapping every simple comparison forces readers to jump across multiple places just to understand a short rule.

**Extract by meaning and responsibility**, not merely to shrink line counts or proliferate names.

## 9. Step 7 — Test the Refactored Version

Acceptance tests for the new policy:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.LocalDate;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class InvoiceReminderPolicyTest {
    private static final LocalDate TODAY =
        LocalDate.of(2026, 5, 10);

    private final InvoiceReminderPolicy policy =
        new InvoiceReminderPolicy();

    static Stream<Arguments> reminderCases() {
        return Stream.of(
            Arguments.of(
                InvoiceStatus.ISSUED, TODAY.minusDays(1), false
            ),
            Arguments.of(
                InvoiceStatus.ISSUED, TODAY, true
            ),
            Arguments.of(
                InvoiceStatus.ISSUED, TODAY.plusDays(3), true
            ),
            Arguments.of(
                InvoiceStatus.ISSUED, TODAY.plusDays(4), false
            ),
            Arguments.of(
                InvoiceStatus.DRAFT, TODAY.plusDays(1), false
            ),
            Arguments.of(
                InvoiceStatus.PAID, TODAY.plusDays(1), false
            ),
            Arguments.of(
                InvoiceStatus.CANCELLED, TODAY.plusDays(1), false
            )
        );
    }

    @ParameterizedTest
    @MethodSource("reminderCases")
    void appliesConfirmedReminderPolicy(
            InvoiceStatus status,
            LocalDate dueDate,
            boolean expected) {
        Invoice invoice = new Invoice(status, dueDate);

        assertEquals(expected, policy.shouldSendReminder(invoice, TODAY));
    }

    @Test
    void rejectsMissingRequiredValues() {
        assertThrows(
            NullPointerException.class,
            () -> policy.shouldSendReminder(null, TODAY)
        );
        assertThrows(
            NullPointerException.class,
            () -> policy.shouldSendReminder(
                new Invoice(InvoiceStatus.ISSUED, TODAY),
                null
            )
        );
        assertThrows(
            NullPointerException.class,
            () -> new Invoice(null, TODAY)
        );
        assertThrows(
            NullPointerException.class,
            () -> new Invoice(InvoiceStatus.ISSUED, null)
        );
    }
}
~~~

The tests verify:

- Past dates are excluded.
- Today is included.
- The final window day `today + 3` is included.
- `today + 4` is excluded.
- All three non-remindable statuses are excluded.
- Missing required values are rejected.

Testing the mapper:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class InvoiceStatusMapperTest {
    private final InvoiceStatusMapper mapper = new InvoiceStatusMapper();

    @Test
    void mapsKnownLegacyCodes() {
        assertEquals(InvoiceStatus.DRAFT, mapper.fromLegacyCode(0));
        assertEquals(InvoiceStatus.ISSUED, mapper.fromLegacyCode(1));
        assertEquals(InvoiceStatus.PAID, mapper.fromLegacyCode(2));
        assertEquals(InvoiceStatus.CANCELLED, mapper.fromLegacyCode(3));
    }

    @Test
    void rejectsUnknownLegacyCode() {
        assertThrows(
            IllegalArgumentException.class,
            () -> mapper.fromLegacyCode(99)
        );
    }
}
~~~

Expected values in these tests come from the **contract at the top of the lesson**, without calling the production expression itself to calculate answers. That ensures the tests can catch a broken implementation.

## 10. Exercises for You

Perform the refactoring on a separate branch or in your practice workspace:

### Part A — Read and Document

1. Restate the business contract in your own words.
2. Mark names that fail to express meaning: class, method, parameters, constants.
3. Identify comments that merely explain syntax or magic numbers.
4. List boundary cases and rejection statuses.
5. Write characterization tests for the existing code.

### Part B — Refactor

1. Rename `ReminderService` and `check` to meaningful names.
2. Rename parameters using domain language.
3. Replace status codes with `InvoiceStatus`.
4. Move legacy code mapping into a mapper at the persistence boundary.
5. Create `Invoice` to group status and due date.
6. Extract the rule into `InvoiceReminderPolicy`.
7. Name the three-day window and use a guard clause for non-eligible statuses.
8. Remove comments that restate obvious conditions; keep comments explaining "why" if a decision cannot be inferred from code.

### Part C — Verify

1. Run all tests before and after refactoring.
2. Compare results for the exact specified inputs.
3. Check yesterday, today, day 3, and day 4.
4. Check all invoice statuses.
5. Check null and invalid status codes at the right boundaries.
6. Inspect the diff to verify no unintended changes to logic, API, or side effects occurred.
7. Record what was verified and any remaining limitations.

## 11. Reference Solution and How to Review Results

A reasonable refactored result may have this structure:

~~~text
Persistence / API boundary
        |
        v
InvoiceStatusMapper
        |
        v
Invoice(status, dueDate)
        |
        v
InvoiceReminderPolicy
        |
        v
shouldSendReminder(invoice, today)
~~~

### Passing Criteria

| Criterion | Sign of Passing |
| --- | --- |
| **Clear names** | Readers know what the class and method own without decoding comments |
| **Proper data types** | Status uses an enum; due date and today use `LocalDate` |
| **Clear responsibility** | Legacy data mapping is separated from business policy |
| **Input contract** | Mandatory values are validated at appropriate boundaries |
| **Preserved behavior** | Confirmed cases return identical results before and after refactoring |
| **Boundary values** | Today and the last day of the window are tested |
| **No over-abstraction** | Helpers exist only when clarifying concepts or removing meaningful duplication |
| **Compatibility** | Callers and legacy data are migrated cleanly |
| **Quality comments** | Syntax-repeating comments removed; important design rationale kept |

### Unsatisfactory Outcomes

- Only renaming `s` to `status` while leaving magic number `1` scattered around.
- Deleting comments without replacing them with clear names or types.
- Extracting every comparison into a helper, making the main flow hard to trace.
- Changing `isAfter`/`isBefore` without boundary tests.
- Reading `LocalDate.now()` inside the policy, making tests depend on the real clock.
- Using `enum.ordinal()` to persist/read status codes.
- Putting email sending inside `shouldSendReminder`, mixing decisions with side effects.
- Writing tests that only invoke the method without asserting results.

## 12. Extension: What Changes When Business Rules Change?

Suppose the business changes the reminder window from **three days** to **five days**.

With the old design, the maintainer had to hunt down every `3` and check whether comments were still accurate. With the new design, the named constant `REMINDER_WINDOW_DAYS` provides a single, clear point of change.

However, if the reminder window varies by invoice type or customer tier, a global constant will no longer fit. At that point, determine **who owns the policy** and which data drives the window. A `ReminderPolicyConfiguration` or per-invoice-type strategy may be needed. Introduce that abstraction only when the requirement actually arrives—do not build a complex configuration framework upfront for a simple rule.

Example of a purposeful change:

~~~java
public record ReminderWindow(int days) {
    public ReminderWindow {
        if (days < 0) {
            throw new IllegalArgumentException("days must not be negative");
        }
    }
}
~~~

If the window becomes configurable, tests must cover a zero-day window, valid values, and invalid negative values. Legacy behavior should only change once the business owner confirms the new requirement.

## 13. Final Checklist Before Finishing a Refactor

- [ ] I can explain the rule without relying on comments to decode variable names.
- [ ] Class, method, and parameter names reflect domain language.
- [ ] Numeric codes or status strings have been replaced with appropriate named types/constants.
- [ ] Related data is grouped into a meaningful abstraction, not just to shrink parameter lists.
- [ ] Each component has one clear responsibility and side effects are accurately represented.
- [ ] Tests have independent expected values and cover important boundaries.
- [ ] Before-and-after tests show confirmed behavior is preserved.
- [ ] Mapping from legacy data checks for invalid codes.
- [ ] API/callers are migrated cleanly if signatures changed.
- [ ] Syntax-repeating comments are removed; business rationale and non-obvious constraints remain.
- [ ] The diff contains no changes outside the refactoring scope.

## Key Takeaways

**Renaming and reorganizing code to reveal intent** begins with understanding the contract, then encoding meaning into names, data types, and responsibility boundaries. Tests protect confirmed behavior while you reshape how it is expressed.

A good refactor is not judged by fewer lines or more helpers. Judge it by whether readers understand it faster, callers find it harder to misuse, rules have a clearer single owner, and critical behaviors are verified. **Self-explanatory code reduces the need to decode via comments, while tests ensure clarity never comes at the cost of broken behavior.**
