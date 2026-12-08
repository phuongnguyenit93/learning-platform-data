# Balancing General Conventions with Problem-Domain Characteristics

## 1. Lesson Objectives

In the **Readability** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore how to combine general coding conventions with the language and specific rules of a problem domain. The module's goal is to **understand the properties that determine whether source code is reliable, easy to understand, and easy to change**. Readable code needs to be consistent with the rest of the project while accurately reflecting what the system is solving.

After this lesson, you can:

- Explain the roles of general conventions and domain language in code readability.
- Recognize when to follow default conventions and when to highlight problem-specific characteristics in naming or structure.
- Analyze a Java court-booking example to see the difference between a syntactically valid technical check and a clearly expressed business rule.
- Make controlled exceptions to conventions and explain them in code review.
- Verify business rule correctness with examples and boundary cases, alongside checking code formatting.

## 2. Two Sources of Information That Help Readers Understand Code

### General Conventions Create Familiarity

**Coding conventions** are shared practices for formatting, naming, and organizing code agreed upon by a team. In Java projects, for instance, classes use `PascalCase`, methods and variables use `camelCase`, `static final` constants use `UPPER_SNAKE_CASE`, indentation is consistent, and exceptions follow clear contracts. Some conventions come from the language and ecosystem; others are set by the team or formatting tools.

When readers encounter familiar patterns, they spend less effort on form and can focus on behavior. Conventions also cut repetitive debates in code review: once a team agrees on formatting, automated tools can enforce it instead of people.

However, **uniformly formatted code does not guarantee clear or uniform intent**. Names like `data`, `item`, `process`, and `check` all obey `camelCase` yet still reveal nothing about what the code handles.

### Problem Characteristics Determine Meaning

**Domain semantics** cover the concepts, rules, boundaries, and terminology that business stakeholders genuinely care about. In a court-booking system, concepts like *court*, *booking window*, *schedule conflict*, *start time*, and *end time* carry specific meanings. Two windows touching at an endpoint may be considered **non-conflicting** if the product defines intervals as `[start, end)`.

Readable code should surface those characteristics where they matter. When names and structure match how the business team describes rules, developers, testers, and analysts communicate with far less ambiguity.

| Aspect | General conventions answer | Domain semantics answer |
| --- | --- | --- |
| Naming | How are class, variable, and method names formatted? | Which concept and behavior does the name represent? |
| Structure | How are methods, classes, and packages organized? | Which responsibilities belong to the same business rule? |
| Data validation | How are checks and error messages structured consistently? | What data counts as valid? |
| Testing | Are test names, layout, and tools consistent? | Which scenarios determine right vs. wrong behavior? |
| System integration | How are DTO styles or mapping rules applied? | What meaning and partner contract does each field carry? |

**Balance** does not mean giving each side fifty percent. Use general conventions as the **default**, then pick names and design boundaries that accurately reflect the domain. Whenever the two conflict, clarify real constraints before deciding.

## 3. Why Mechanical Adherence to Either Side Hurts Readability

There are two symmetrical failure modes:

1. **Too generic:** every class is named `Manager`, every action is `process` or `handle`, and statuses are encoded as `flag`, `type`, and `value`. Structure may look uniform, yet readers cannot see the business domain.
2. **Too idiosyncratic:** each sub-team invents its own naming, formatting, or notation; one file uses `getStartTime`, another `fromTs`, another `t0` for the same concept without reason. Readers waste time relearning conventions everywhere.

For example, all three signatures below are valid Java syntax yet carry very different amounts of information:

```java
boolean check(String a, String b);             // Checking what?
boolean isValid(String a, String b);           // Valid by which rule?
boolean canCancelBooking(Booking booking);     // Business decision is explicit.
```

The third name does not guarantee the implementation is right, yet tells readers which requirement to cross-check and test. Conversely, a method named `canCancelBooking` that quietly sends email or alters booking state creates a surprise: **clear names must match the promised behavior**.

## 4. Java Example: Court-Booking Schedule Conflicts

Suppose an application accepts bookings across multiple courts. The product team confirms two rules:

- Two bookings conflict only if they are for the **same court** and their time windows overlap.
- Booking windows are **inclusive of start time, exclusive of end time**: `[startsAt, endsAtExclusive)`. Hence, a 09:00–10:00 booking and a 10:00–11:00 booking on the same court can sit back-to-back.

This example uses **Java 17**; all timestamps here are assumed to follow the local time of a **single booking facility**. If the application spans multiple time zones or daylight-saving transitions, design timestamp and time-zone storage accordingly—such as storing `Instant` for absolute instants alongside the facility's `ZoneId`.

### 4.1. Short Formula That Hides the Rules

```java
static boolean check(String a, String b,
                     LocalDateTime x, LocalDateTime y,
                     LocalDateTime z, LocalDateTime t) {
    return a.equals(b) && x.isBefore(t) && z.isBefore(y);
}
```

`a` and `b` are court IDs, `x` and `y` are the first booking's start/end times, and `z` and `t` are the second's. Given valid inputs, the formula captures half-open interval overlap.

Yet readers have to piece together the six parameters themselves. The method also fails to enforce `startsAt < endsAt`. If callers pass an invalid interval, the formula can yield nonsense. And the name `check` hides the business question being answered.

### 4.2. Keep Java Conventions, Put Domain Meaning into Names and Structure

```java
import java.time.LocalDateTime;
import java.util.Objects;

public record CourtBooking(
        String courtId,
        LocalDateTime startsAt,
        LocalDateTime endsAtExclusive) {

    public CourtBooking {
        Objects.requireNonNull(courtId, "courtId");
        Objects.requireNonNull(startsAt, "startsAt");
        Objects.requireNonNull(endsAtExclusive, "endsAtExclusive");

        if (courtId.isBlank()) {
            throw new IllegalArgumentException("courtId must not be blank");
        }
        if (!startsAt.isBefore(endsAtExclusive)) {
            throw new IllegalArgumentException(
                    "startsAt must be before endsAtExclusive");
        }
    }

    public boolean conflictsWith(CourtBooking other) {
        Objects.requireNonNull(other, "other");

        return courtId.equals(other.courtId())
                && startsAt.isBefore(other.endsAtExclusive())
                && other.startsAt().isBefore(endsAtExclusive);
    }
}
```

This implementation still obeys familiar conventions: `CourtBooking` is a Java type name, `courtId`, `startsAt`, and `conflictsWith` use `camelCase`, names describe entities and actions, and there are no cryptic symbols. The difference lies in **the domain meaning built into the model**:

- `CourtBooking` groups the three attributes belonging to one booking.
- `courtId` keeps the *same court* check distinct from time-overlap logic.
- `endsAtExclusive` expresses the end-exclusion policy instead of an ambiguous `end`.
- `conflictsWith` directly answers the domain question: do two bookings conflict?
- The constructor enforces the invariant `startsAt < endsAtExclusive`, preventing invalid intervals.

Because Java `record` generates accessors matching component names, `other.endsAtExclusive()` follows standard `record` convention; do not add `getEndsAtExclusive()` just to mimic JavaBeans. If a framework requires a specific accessor convention, adapt at the integration boundary rather than inventing redundant naming variants.

Do not interpret this example as requiring every time span to be modeled as `CourtBooking`. If another feature purely compares two time intervals, a well-contracted `TimeInterval` type may fit better. Names and structure should reflect **actual responsibilities**, not force domain jargon onto unrelated classes.

### 4.3. Test Boundary Conditions, Not Just Formatting

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.LocalDateTime;
import org.junit.jupiter.api.Test;

class CourtBookingTest {
    private static LocalDateTime at(int hour, int minute) {
        return LocalDateTime.of(2026, 11, 16, hour, minute);
    }

    @Test
    void adjacentBookingsOnSameCourtDoNotConflict() {
        var first = new CourtBooking("COURT-A", at(9, 0), at(10, 0));
        var next = new CourtBooking("COURT-A", at(10, 0), at(11, 0));

        assertFalse(first.conflictsWith(next));
        assertFalse(next.conflictsWith(first));
    }

    @Test
    void overlappingBookingsOnlyConflictOnSameCourt() {
        var first = new CourtBooking("COURT-A", at(9, 0), at(10, 0));
        var sameCourt = new CourtBooking("COURT-A", at(9, 30), at(10, 30));
        var otherCourt = new CourtBooking("COURT-B", at(9, 30), at(10, 30));

        assertTrue(first.conflictsWith(sameCourt));
        assertFalse(first.conflictsWith(otherCourt));
    }

    @Test
    void invalidTimeWindowIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> new CourtBooking("COURT-A", at(10, 0), at(10, 0)));
    }
}
```

These cases verify key semantics: **touching boundaries do not conflict**, **time overlap only conflicts on the same court**, and **empty intervals are rejected**. They protect `conflictsWith` against regressions. These are still illustrative tests, not covering full booking features such as cancellations, maintenance windows, past bookings, or concurrent transactions.

Notably, a code formatter can make both versions look neat, yet **cannot deduce conflict rules from `check(a, b, x, y, z, t)`**. Readability has a semantic dimension that formatting cannot replace.

## 5. Choosing Names According to Domain Specificity

Developers constantly balance **generic, reusable** names against **specific, intent-revealing** names. Use this guide to decide:

| Need | Overly generic or misleading name | Clearer name or structure | Reason |
| --- | --- | --- | --- |
| Check booking conflict | `check`, `validate` | `conflictsWith` | States the question being answered. |
| Interval with excluded end | `end`, `to` | `endsAtExclusive` | Prevents boundary off-by-one bugs. |
| Whether booking can be cancelled | `active`, `statusFlag` | `canCancel` or `cancellationEligibility` per contract | Does not conflate “active” with “cancellable”. |
| Subtotal for threshold rules | `amount`, `value` | `subtotalVnd` if merchandise subtotal in VND | Clarifies money type and unit. |
| Court identifier | `id`, `key` in multi-entity API | `courtId` | Distinguishes court from booking ID or user ID. |
| General time-range comparison | `CourtBookingHelper` | `TimeInterval` if truly independent of court booking | Keeps domain rules out of generic utilities. |

A slightly longer name is often well worth it when it carries a **non-obvious constraint**, such as `endsAtExclusive` or `subtotalVnd`. Yet adding more words is not always better. Turning a name into `theCurrentCourtBookingEndingDateTimeForBusinessValidation` forces readers to wade through noise. Choose **just enough specificity** so readers spot everything affecting the outcome.

### Terminology Must Stay Consistent Across Stakeholders

If the business team uses **booking** and **slot** for two distinct concepts, code should distinguish them too. Do not rotate `reservation`, `booking`, `schedule`, and `slot` interchangeably just to avoid repeating words. Keeping one term with one meaning across docs, APIs, and code cuts confusion; conversely, where meanings differ, show the distinction through names or contracts.

If a domain term has a widely used abbreviation in the team, standardize one form—such as `sku` for stock-keeping unit when that is standard domain jargon. Abbreviations understood by only a few people, like `bkSt` or `rtFlg`, hurt readability for newcomers. Any abbreviation convention needs a clear scope and rationale.

## 6. Maintain Consistency Across Layers While Respecting External Contracts

Systems span layers with different conventions. For example, databases use `snake_case`, Java uses `camelCase`, and an external API may use pre-published field names:

| Layer / contract | Example | How to balance |
| --- | --- | --- |
| Database | `court_id`, `starts_at` | Follow schema naming standards; map cleanly to internal types. |
| Java | `courtId`, `startsAt` | Use Java conventions and agreed domain terms. |
| Partner API JSON | `court_id`, `start_time` | Honor the agreed contract; map at the API boundary. |
| User-facing message | “This slot is already booked” | Use user-friendly language; never leak class/exception names. |

Do not rename a partner's API field to `courtId` just to match Java variables if doing so breaks compatibility. Nor should you bring `snake_case` into all Java code just because the database uses it. A small, clearly named mapping layer lets each side follow its own conventions without leaking infrastructure details into business logic.

Likewise, when a framework imposes specific conventions (such as method names or DTO structures), **isolate that requirement in the integration layer**. Keep core business rules in the clearest expression for maintainers.

## 7. When Are Exceptions to Conventions Justified?

General conventions reduce noise, yet are not immutable laws. A justified exception needs a verifiable reason. For example:

- **Contract compatibility:** published API or schema field names cannot change arbitrarily; keep them at the boundary and map internally.
- **Established domain acronyms:** terms like `IBAN`, `SKU`, or `VAT` may follow team and tooling casing conventions; use them consistently within related scope.
- **Short, standard math formulas:** inside a very narrow scope, `x`, `y`, or `i` can be clearer than long names once roles are defined; this never excuses vague names in public APIs.
- **Evidence-backed technical constraints:** a performance-critical path might require an unusual layout, provided the reason is documented and backed by benchmarks or tests. Avoid sacrificing readability for unmeasured micro-optimizations.

Before accepting an exception, answer three questions: **which convention is being broken, what is the concrete benefit, and how will future readers recognize why?** Without convincing answers, sticking to agreed conventions is usually easier to maintain.

A helpful comment explains **why**, rather than repeating **what the code does**:

```java
// Booking windows use [start, end); adjacent bookings sharing a boundary
// may run back-to-back per facility policy.
return firstStart.isBefore(secondEnd)
        && secondStart.isBefore(firstEnd);
```

This comment adds value by preserving the boundary business decision. If the contract lives in formal docs, link to that rule where appropriate; avoid duplicating long descriptions across many files since they drift out of sync when policies change.

## 8. Use Tools and Code Reviews for Their Right Purpose

Some readability issues can be checked automatically; others require human understanding of context:

| Verification method | Good at confirming | Cannot determine on its own |
| --- | --- | --- |
| Formatter, linter, Checkstyle | Indentation, naming casing, line length, project rules | Does `conflictsWith` match the real overlap definition? |
| Static analysis | Bug patterns, tangled branches, abnormal complexity | Which term aligns with customer vocabulary? |
| Unit & boundary tests | Behavior on selected scenarios | Did the team understand the business requirement right from the start? |
| Context-aware code review | Naming, responsibility boundaries, fit with surrounding code | Guaranteeing all bugs are caught or zero risk remains. |
| Requirements & domain examples | Meaning of terms and boundary rules | Whether code runs accurately under all operational conditions. |

During review, check in order:

1. **Do readers understand the rule?** Can the condition in code be stated as a business sentence? Do names match that sentence?
2. **Is the code consistent with the project?** Are similar names and structures used consistently for similar responsibilities?
3. **Are any major assumptions hidden?** Are time zones, monetary units, permissions, inclusive/exclusive bounds, and valid states explicit?
4. **Is complexity placed in the wrong spot?** Are domain rules trapped in generic utilities, controllers, or mappers just out of habit?
5. **Can behavior be verified?** Do tests cover cases that distinguish exact rules, rather than only the happy path?

An effective review offers concrete suggestions like “`endsAtExclusive` would clarify the half-open interval rule” rather than vague remarks like “pick better names”. For purely formatting debates, a shared formatter configuration saves time.

## 9. Common Misconceptions

**“Following conventions makes code readable.”** Formatting and naming conventions only provide visual consistency. Readers still need to understand data models, business conditions, and edge cases.

**“The more technical or domain-jargon a name is, the better.”** Jargon helps only when the team shares a stable definition. Obscure abbreviations or domain labels that misstate actual responsibility still confuse readers.

**“Every single name must become a domain term.”** Classes handling connections, encoding, or general sorting should still use appropriate technical names. Do not force “court booking” onto a pure utility function unrelated to the domain.

**“Every special case deserves a coding-style exception.”** Many small unexplained deviations create an informal dialect hard to learn. Deviate only when justified, explainable, and tightly scoped.

**“Adding comments fixes confusing names.”** Comments should capture assumptions or rationales not obvious from code. When a vague name can be renamed directly, renaming beats forcing readers to cross-reference comments.

**“Good naming guarantees correct logic.”** `conflictsWith` sounds crystal clear yet can still be implemented with the wrong endpoint check or forget the same-court condition. Testing and spec verification remain essential.

## 10. Practice Exercise

Examine this Java snippet from a booking-cancellation feature:

```java
boolean process(Booking b, LocalDateTime t) {
    return b.getStatus() == Status.CONFIRMED
            && t.isBefore(b.getStartTime().minusHours(2));
}
```

Suppose the business rule states: **only confirmed bookings can be cancelled, and cancellation requests must arrive at least 2 hours before start time**, where *exactly 2 hours before* is also accepted.

Answer the following:

1. Which names are hard to understand despite following Java syntax rules?
2. Which condition disagrees with “at least 2 hours before”?
3. How would you name the method and parameters to express the business decision clearly?
4. Which boundary test cases should be added to protect the rule?

**Hint:** `process` says nothing, and `b` and `t` hide roles; consider `canCancel`, `booking`, and `requestedAt`. `isBefore` excludes the exact 2-hour mark, so if policy allows the boundary, use `!requestedAt.isAfter(booking.getStartTime().minusHours(2))` or a tested equivalent. Test at least three timestamps: before threshold, exact threshold, and past threshold; plus a non-`CONFIRMED` status. Keep local time vs. absolute instant aligned with the application's time contract.

## 11. Key Takeaways

**General conventions make code familiar; domain characteristics make code meaningful.** Strong readability emerges when both reinforce each other: consistent naming and formatting, stable terminology, explicit modeling of key rules, and tests guarding error-prone boundaries. When exceptions to conventions are needed, keep their scope small and document the rationale. Quality code is code the next developer can **understand accurately, verify reliably, and modify safely**.
