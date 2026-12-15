# Testing Equal Values, Comparator Null Handling, and Domain Rules

When sorting data by time and identifiers, a `Comparator` must express business ordering clearly: which point in time comes first, where missing timestamps go, which key distinguishes two events with the same timestamp, and whether two values considered equivalent in ordering actually represent the same entity. These rules must be tested directly; merely verifying that `list.sort(...)` does not throw an exception is insufficient.

In Java, `compare(a, b) == 0` means two values are equivalent under the ordering defined by the comparator. It does not automatically mean `a.equals(b)` is `true`. This distinction affects `TreeSet`, `TreeMap`, duplicate-record removal, and how tie-breakers are chosen. `Comparator.nullsFirst`/`nullsLast` governs where `null` sits; a comparator for a null key and a comparator for a null object itself are two separate layers of handling.

The APIs used in this lesson (`Comparator`, `Comparable`, `Instant`, `UUID`, `BigDecimal`, `TreeSet`, JUnit Jupiter) are all established stable APIs. There are no dedicated preview or incubator features for these tests in Java 26. The focus is testing contracts and domain rules rather than mislabeling long-standing APIs as new Java 26 features. [Java 26 `Comparator`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html) · [Java 26 `Instant`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html) · [Java 26 `UUID`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/UUID.html).

## 1. What Does `compare(a, b) == 0` Really Mean?

`Comparator<T>` provides an ordering between two values via `compare(T a, T b)`. The result is negative, zero, or positive:

- Negative: `a` comes before `b`.
- Zero: `a` and `b` are equivalent under the comparator's ordering.
- Positive: `a` comes after `b`.

The result is not required to be strictly `-1`, `0`, or `1`. Check the sign using `Integer.signum(result)` or `< 0`, `== 0`, `> 0` comparisons.

```java
Comparator<String> byLength = Comparator.comparingInt(String::length);

int result = byLength.compare("cat", "dog");
// result == 0 because both strings have equal length.
// "cat".equals("dog") is still false.
```

The comparator above sorts only by length. Two different strings with the same length form an equivalence class in this ordering. This is valid behavior when grouping by length; it may be unsuitable if the comparator is used as a unique key in a `TreeSet`.

### Distinguishing Three Concepts

| Expression | Question Answered |
|---|---|
| `a.equals(b)` | Are the two objects equal according to the class's equality definition? |
| `comparator.compare(a, b) == 0` | Do the two objects occupy the same equivalent position under the ordering in question? |
| `comparator.equals(otherComparator)` | Do two comparator objects define themselves as applying the same ordering? |

Do not use `comparator.equals(otherComparator)` to compare two data values. Most comparators created via lambdas or factories do not provide business-meaningful comparator-object equality.

## 2. The Contract a Comparator Must Obey

A valid comparator must maintain the following consistency rules:

1. **Sign symmetry:** if `compare(a, b)` is positive then `compare(b, a)` must be negative, and vice versa. If one side is 0, the other must also be 0.
2. **Transitivity:** if `a` precedes `b` and `b` precedes `c`, then `a` must precede `c`.
3. **Consistency with equivalent elements:** if `compare(a, b) == 0`, then `a` and `b` must have the same comparison relationship with every `c`.
4. **Determinism:** given the same input state, the comparator must return consistent relationships. Do not depend on current time, call counts, randomness, or mutable state changing during a sort.

A comparator is not required to be consistent with `equals`, though the Javadoc recommends it when suited to the data model. If inconsistent, you must understand the impact when used in sorted collections.

### Avoid Subtraction to Compare Numbers

Do not write:

```java
Comparator<Integer> unsafe = (a, b) -> a - b;
```

Subtraction can overflow, such as when comparing a very large positive integer with a negative integer. Use factories or `compare` methods:

```java
Comparator<Integer> safe = Integer::compare;
Comparator<Long> byLong = Long::compare;
record Sequenced(long sequence) {}
Comparator<Sequenced> bySequence = Comparator.comparingLong(Sequenced::sequence);
```

`Integer.compare`, `Long.compare`, and the `comparingInt`/`comparingLong` factories express the exact order without relying on subtraction that can overflow.

## 3. Object Null and Key Null Are Two Different Cases

`Comparator.nullsFirst(c)` and `Comparator.nullsLast(c)` create comparators that handle when the **compared object itself** is `null`:

```java
Comparator<String> FIRST = Comparator.nullsFirst(Comparator.naturalOrder());
Comparator<String> LAST  = Comparator.nullsLast(Comparator.naturalOrder());
```

- With `FIRST`, `null` precedes every non-null string.
- With `LAST`, `null` follows every non-null string.
- Two `null` values compared against each other yield 0.
- When both values are non-null, the passed-in comparator determines the order.

Example:

```java
List<String> names = new ArrayList<>(Arrays.asList("Linh", null, "An"));
names.sort(Comparator.nullsLast(Comparator.naturalOrder()));
// [An, Linh, null]
```

### Timestamp Field Nulls

Suppose an event always exists, but `occurredAt` can be `null` because time data has not yet been synchronized. In that case, the comparator must handle a null key:

```java
Comparator<Instant> INSTANT_NULLS_LAST =
        Comparator.nullsLast(Comparator.naturalOrder());

Comparator<Event> BY_TIME =
        Comparator.comparing(Event::occurredAt, INSTANT_NULLS_LAST);
```

This comparator handles `occurredAt == null`, yet does **not** handle `event == null`. If the event element itself can be `null`, wrap the outer comparator:

```java
Comparator<Event> NULL_EVENT_FIRST =
        Comparator.nullsFirst(BY_TIME);
```

These are two separate layers:

| Input | Comparator Needed |
|---|---|
| `event == null` | Outer comparator `Comparator.nullsFirst(...)` or `nullsLast(...)`. |
| `event != null` but `event.occurredAt() == null` | Time-key comparator inside `Comparator.comparing(...)`. |
| Both event and timestamp non-null | Key type's comparator, such as `Comparator.naturalOrder()`. |

If the domain does not permit null events, reject `null` at the data ingestion boundary rather than silently sorting it to the start or end. Null policy should stem from data semantics, not merely from avoiding exceptions in a comparator.

### Avoid Using `nullsFirst(null)` Unintentionally

The Javadoc notes a special case: if the passed-in comparator is `null`, the comparator returned by `nullsFirst(null)` or `nullsLast(null)` treats **all non-null values as equivalent to each other**. It only distinguishes `null` from non-null:

```java
Comparator<String> nullOnly = Comparator.nullsFirst(null);

nullOnly.compare(null, "A");   // negative number
nullOnly.compare("A", null);   // positive number
nullOnly.compare("A", "Z");   // 0: all non-nulls are considered equal
```

This is rarely the desired order for names or identifiers. If you want to sort non-nulls by natural order, always pass `Comparator.naturalOrder()` or an explicit business comparator.

## 4. Null Order When Reversing a Comparator

`reversed()` reverses the entire order, including the position of `null`. Therefore, the two expressions below are not equivalent:

```java
Comparator<Instant> ascendingNullLast =
        Comparator.nullsLast(Comparator.naturalOrder());

Comparator<Instant> descendingNullFirst = ascendingNullLast.reversed();

Comparator<Instant> descendingNullLast =
        Comparator.nullsLast(Comparator.reverseOrder());
```

| Comparator | Non-null Times | Null Timestamp |
|---|---|---|
| `nullsLast(naturalOrder())` | Ascending | End of list |
| `nullsLast(naturalOrder()).reversed()` | Descending | Start of list |
| `nullsLast(reverseOrder())` | Descending | End of list |

If the business requirement is "newest first, unknown times still at the end," use `nullsLast(reverseOrder())`. Do not reverse a comparator that already has a null policy and assume `null` remains at the end.

## 5. Time Ordering: Using the Right Type for the Right Rule

Time has multiple representations with different semantics:

| Type | Meaning | When to Use |
|---|---|---|
| `Instant` | A point on the UTC timeline. | Comparing actual occurrence order across systems/time zones. |
| `OffsetDateTime` | Date-time with a UTC offset. | Need to keep the received offset while normalizing to `Instant` for instant comparison. |
| `ZonedDateTime` | Date-time under a region and time-zone rules. | Need to preserve a zone such as `Europe/Paris` or `Asia/Ho_Chi_Minh`. |
| `LocalDateTime` | Date-time on a local clock, with no offset/zone. | Appointments or business hours where the zone is determined by another context. |
| `LocalDate` | Calendar date, without time or zone. | Birthdates, effective dates, accounting dates. |

When sorting events that actually occurred on the same timeline, prefer `Instant` or normalize `OffsetDateTime`/`ZonedDateTime` to `Instant`. Two identical `LocalDateTime` values in two different regions do not necessarily represent the same point in time. Do not silently attach the machine's default time zone to turn a local date-time into an instant if the domain has not specified a zone.

### Testing Two Offsets Representing the Same Instant

```java
Instant utc = Instant.parse("2026-11-27T10:00:00Z");
OffsetDateTime hcm = OffsetDateTime.parse("2026-11-27T17:00:00+07:00");

assertEquals(utc, hcm.toInstant());
assertEquals(0, Comparator.comparing(OffsetDateTime::toInstant)
        .compare(OffsetDateTime.ofInstant(utc, ZoneOffset.UTC), hcm));
```

When the domain compares actual points in time, do not compare display strings or zoneless local date-times. When the domain compares opening hours like "09:00 at the branch," `LocalTime` or `LocalDateTime` may be more appropriate; use the branch's zone when converting to the timeline.

### Time Precision and Data Sources

`Instant` has nanosecond resolution, but databases, message brokers, or source systems might only store microseconds or milliseconds. If the domain treats two timestamps rounded to the same precision as the same point in time, normalize at the data boundary before comparing. Do not silently truncate inside the comparator while other places still use full timestamps; otherwise equality, ordering, and database queries can become inconsistent.

## 6. Identifiers Are Tie-Breakers, Not Automatically Time

When multiple events share the same timestamp, adding a stable identifier as a tie-breaker makes sort results deterministic:

```java
Comparator<Event> BY_TIME_THEN_ID =
        Comparator.comparing(Event::occurredAt,
                Comparator.nullsLast(Comparator.naturalOrder()))
                  .thenComparing(Event::id);
```

`UUID` can serve as a tie-breaker key when the domain needs deterministic ordering. However, `UUID`'s natural order compares UUID values, not a guarantee of creation time. If business rules require creation order, use an explicitly defined sequence/time field rather than inferring chronology from a UUID.

String identifiers also require explicit rules:

- If IDs are case-sensitive, use case-sensitive ordering and test that `ABC` differs from `abc`.
- If IDs are case-insensitive per the domain, use a comparator/canonicalization matching that rule; do not call `toLowerCase()` using the machine's default locale.
- If the database uses a specific collation, verify whether Java ordering needs to match the database collation. Java order and SQL order can differ.

### Domain Event Example

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

record Event(UUID id, Instant occurredAt, String description) {
    Event {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(description, "description");
        // occurredAt may be null: domain defines this as unknown time.
    }
}
```

Rules for this example:

1. Events with known times precede events with unknown times.
2. Time is ascending.
3. If times are equal, `UUID` determines a stable order.
4. `id` is required non-null; `description` does not participate in ordering.

```java
static final Comparator<Instant> TIME_NULLS_LAST =
        Comparator.nullsLast(Comparator.naturalOrder());

static final Comparator<Event> EVENT_ORDER =
        Comparator.comparing(Event::occurredAt, TIME_NULLS_LAST)
                  .thenComparing(Event::id);
```

If two events share the same timestamp and ID yet differ in `description`, `EVENT_ORDER.compare(a, b)` returns 0 while record `equals` returns `false`. This is an intentional choice when ID represents business identity and `description` is merely a non-ordering attribute. If both records must be preserved separately in a `TreeSet`, extend the comparator with another tie-breaker or use a collection matching the desired equality.

## 7. Testing Equal Values and Consistency with equals

Two types of comparator tests are typically needed:

- **Ordering rule tests:** verify which value comes before/after, where `null` goes, and that tie-breakers work.
- **Consistency-with-equals tests:** verify whether `compare(a, b) == 0` corresponds to `a.equals(b)`, if the domain/collection requires it.

JUnit Jupiter example:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.Comparator;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class EventOrderTest {
    private static final Comparator<Instant> TIME_NULLS_LAST =
            Comparator.nullsLast(Comparator.naturalOrder());

    private static final Comparator<Event> ORDER =
            Comparator.comparing(Event::occurredAt, TIME_NULLS_LAST)
                      .thenComparing(Event::id);

    @Test
    void sameTimestampUsesIdAsTieBreaker() {
        Instant time = Instant.parse("2026-11-27T10:00:00Z");
        Event first = new Event(id(1), time, "first");
        Event second = new Event(id(2), time, "second");

        assertTrue(ORDER.compare(first, second) < 0);
        assertTrue(ORDER.compare(second, first) > 0);
    }

    @Test
    void unknownTimestampIsAfterKnownTimestamp() {
        Event known = new Event(id(1), Instant.parse("2026-11-27T10:00:00Z"), "known");
        Event unknown = new Event(id(2), null, "unknown");

        assertTrue(ORDER.compare(known, unknown) < 0);
        assertTrue(ORDER.compare(unknown, known) > 0);
    }

    @Test
    void sameTimeAndIdAreEquivalentInOrdering() {
        Instant time = Instant.parse("2026-11-27T10:00:00Z");
        Event a = new Event(id(1), time, "old description");
        Event b = new Event(id(1), time, "new description");

        assertEquals(0, ORDER.compare(a, b));
        assertNotEquals(a, b); // Record equality also checks description.
    }

    @Test
    void naturalOrderRejectsNullButNullsLastAcceptsIt() {
        Comparator<Instant> natural = Comparator.naturalOrder();
        assertThrows(NullPointerException.class, () -> natural.compare(null, null));

        Comparator<Instant> nullable = Comparator.nullsLast(natural);
        assertEquals(0, nullable.compare(null, null));
        assertTrue(nullable.compare(Instant.EPOCH, null) < 0);
    }

    private static UUID id(long lowBits) {
        return new UUID(0L, lowBits);
    }
}
```

The `sameTimeAndIdAreEquivalentInOrdering` test is not a bug if the domain defines `id` as identity and `description` as non-ordering. However, if a collection is meant to store every version of `description`, the current comparator could drop elements in a `TreeSet`. What needs testing is that the business decision is expressed accurately, not forcing every comparator to be consistent with record equality.

## 8. Testing the Comparator Contract Using Pairs and Triples

A handful of sample inputs is not enough to catch comparators violating transitivity or consistency. For a finite test dataset, you can iterate over all pairs and triples to verify the contract:

```java
static <T> void assertComparatorContract(
        Comparator<? super T> comparator,
        List<T> values) {

    for (T a : values) {
        assertEquals(0, Integer.signum(comparator.compare(a, a)),
                "compare(x, x) must equal 0");

        for (T b : values) {
            int ab = Integer.signum(comparator.compare(a, b));
            int ba = Integer.signum(comparator.compare(b, a));

            assertEquals(-ab, ba, "Sign symmetry violated");

            for (T c : values) {
                int bc = Integer.signum(comparator.compare(b, c));
                int ac = Integer.signum(comparator.compare(a, c));

                if (ab > 0 && bc > 0) {
                    assertTrue(ac > 0, "Transitivity violated");
                }

                if (ab == 0) {
                    assertEquals(bc, ac,
                            "Equivalent values must compare identically to a third element");
                }
            }
        }
    }
}
```

This verification helper has `O(n^3)` complexity, suitable for small test datasets and not for production use. You can build a dataset containing ascending/descending timestamps, duplicate timestamps, `null`, start/end IDs, and boundary values. If the comparator relies on mutable state or environment settings, pin those factors in the test for repeatability.

### Essential Dataset Cases

- Two completely identical elements.
- Two elements with the same sort key but differing in non-comparator attributes.
- Two elements with the same timestamp but different IDs.
- Null timestamp and non-null timestamp.
- Two timestamps representing the same instant via different offsets.
- Time values at both ends of the application's range.
- Null ID if permitted by the domain; otherwise, test that the constructor rejects `null`.
- Large/small numeric values to catch comparators using overflowing subtraction.

Do not test only ascending order. Test `reversed()` or descending comparators separately if the application actually provides that behavior, especially when `null` must remain at the start or end under a fixed policy.

## 9. Impact of compare Returning 0 in TreeSet and TreeMap

Sorted collections use the comparator to decide whether two keys occupy the same position in the order. If `compare(a, b) == 0`, `TreeSet` considers the new element already present in the set; `TreeMap` treats the new key as equivalent to the existing key and updates that key's mapping. The `TreeSet` and `TreeMap` Javadocs recommend that ordering be consistent with `equals` if these collections are to obey the full `Set`/`Map` contract; when a comparator is inconsistent with `equals`, ordering behavior remains well-defined yet may differ from the expectations of code relying on the general collection contract.

```java
Comparator<String> byLength = Comparator.comparingInt(String::length);

Set<String> values = new TreeSet<>(byLength);
values.add("cat");
boolean added = values.add("dog");

// added == false: same length so the comparator returns 0.
// TreeSet retains only one element from this equivalence class.
```

If the goal is to keep every distinct string, use a `HashSet` based on `equals` or a comparator with an added tie-breaker:

```java
Comparator<String> byLengthThenText =
        Comparator.comparingInt(String::length)
                  .thenComparing(Comparator.naturalOrder());
```

For `Event`, if a `TreeSet` must keep two events sharing the same timestamp and ID but differing in `description`, add `description` to the comparator or redefine identity. If `id` is the unique key and two events with the same ID must be considered the same entity, having `TreeSet` retain only one element may be right; test that duplicate-ID data is handled per that rule.

Do not use `TreeSet` as an ad-hoc deduplication mechanism when the comparator sorts by only a few attributes. A comparator does not automatically know full business equality.

## 10. Domain Rules for Identifiers and Numbers with Multiple Representations

A comparator should reflect domain semantics, not just Java types.

### Case-Sensitive Identifiers

```java
Comparator<String> caseSensitiveId = Comparator.naturalOrder();
Comparator<String> caseInsensitiveId = String.CASE_INSENSITIVE_ORDER;
```

These two comparators yield different results for `"UserA"` and `"usera"`. If the identifier system is case-sensitive, using a case-insensitive comparator merges two distinct IDs into one equivalence class. If the system is case-insensitive, canonicalize using an agreed rule at the input boundary and apply the same rule across the database, cache, and application.

Do not call zero-argument `String.toLowerCase()` to normalize identifiers: its result depends on the JVM's default locale. If the domain genuinely requires locale-independent case folding, use `toLowerCase(Locale.ROOT)` as an explicitly defined canonicalization step; for natural-language collation, consider `Collator` with an explicit locale configuration.

### `BigDecimal`: Numeric Value vs. Scale Representation

`BigDecimal.compareTo` compares numeric values, whereas `BigDecimal.equals` considers both value and scale:

```java
BigDecimal onePointZero = new BigDecimal("1.0");
BigDecimal onePointZeroZero = new BigDecimal("1.00");

assertEquals(0, onePointZero.compareTo(onePointZeroZero));
assertNotEquals(onePointZero, onePointZeroZero);
```

If a monetary domain treats `1.0` and `1.00` as the same value, a comparator using `BigDecimal.compareTo` matches numeric equality. However, `TreeSet<BigDecimal>` will keep only one of the two representations. If scale carries business meaning or entered decimal places must be preserved, do not use numeric comparison as unique identity.

## 11. Testing the Comparator in a Real Sorting Flow

After verifying the contract, test the output of the operation the application actually uses:

```java
List<Event> events = new ArrayList<>(List.of(
        new Event(id(3), Instant.parse("2026-11-27T10:00:00Z"), "third"),
        new Event(id(1), Instant.parse("2026-11-27T09:00:00Z"), "first"),
        new Event(id(2), Instant.parse("2026-11-27T10:00:00Z"), "second")
));
events.add(new Event(id(4), null, "unknown time"));

events.sort(EVENT_ORDER);

assertEquals(List.of(id(1), id(2), id(3), id(4)),
        events.stream().map(Event::id).toList());
```

This test confirms ascending time, the ID tie-breaker for equal timestamps, and placement of null timestamps at the end. It does not replace pair/triple contract tests; the two layers of testing catch different kinds of bugs.

When simply sorting a list and preserving equivalent elements, `List.sort` is stable: elements comparing as 0 keep their original relative order. However, if the input comes from a collection lacking a deterministic encounter order, a stable sort does not produce deterministic ordering for tied elements. For reproducible results across runs, add a complete tie-breaker.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming `compare(a,b)==0` always equals `a.equals(b)` | `TreeSet` may drop elements the application intended to keep. | Define domain equality and add a tie-breaker if needed. |
| Using `Comparator.naturalOrder()` on a nullable key | Can throw `NullPointerException`. | Choose `nullsFirst`/`nullsLast` or reject `null` at the boundary. |
| Wrapping the timestamp comparator for null without wrapping null events | Method reference still fails when the event itself is `null`. | Distinguish null elements from null sort keys. |
| Using `nullsFirst(null)` to sort strings | All non-null values are treated as equivalent. | Pass a real comparator, such as `naturalOrder()`. |
| Reversing `nullsLast(naturalOrder())` expecting `null` to stay last | `reversed()` moves `null` to the start. | Use `nullsLast(reverseOrder())` for descending order with `null` still last. |
| Using `LocalDateTime` to compare points in time across time zones | Two local values do not determine actual order. | Use `Instant` or convert offset/zoned date-times to `Instant`. |
| Using UUID as chronological order | UUID order is not a chronological guarantee. | Use domain timestamps/sequences; UUID only as a stable tie-breaker. |
| Comparing numbers via subtraction | Overflow corrupts ordering. | Use `Integer.compare`, `Long.compare`, `comparingInt`, or `comparingLong`. |
| Comparator reads a clock or mutable state | Results change across comparisons; sorts can fail or become nondeterministic. | Snapshot immutable sort keys before sorting. |
| Using `TreeSet` to deduplicate with a comparator sorting on a single field | Distinct elements get merged. | Use an equality-based collection or extend the comparator. |

## 13. Domain-Rule Testing Checklist

- [ ] Defined domain equality and the meaning of `compare(a, b) == 0`.
- [ ] Decided whether the comparator must be consistent with `equals`.
- [ ] Specified whether `null` goes first, last, or is rejected; distinguished null objects from null keys.
- [ ] Verified `nullsFirst(null)` is not used accidentally.
- [ ] Tested descending comparators and `null` placement after reversal.
- [ ] Selected `Instant`, `OffsetDateTime`, `ZonedDateTime`, `LocalDateTime`, or `LocalDate` matching the semantics.
- [ ] Identified the timestamp precision required by the domain/database.
- [ ] Selected a stable tie-breaker for records sharing the same timestamp.
- [ ] Avoided assuming UUIDs represent creation time.
- [ ] Tested identifier case rules and collation.
- [ ] Checked pairs/triples to detect comparator contract violations.
- [ ] Verified the effect of `compare == 0` in `TreeSet`/`TreeMap` if using sorted collections.
- [ ] Used overflow-safe numeric comparisons rather than subtracting two numbers that could overflow.
- [ ] Verified the comparator does not depend on clocks, randomness, or mutable state changing during sorting.

## Official References

- [Java SE 26 — `Comparator`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html)
- [Java SE 26 — `Comparable`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Comparable.html)
- [Java SE 26 — `TreeSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TreeSet.html)
- [Java SE 26 — `TreeMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/TreeMap.html)
- [Java SE 26 — `Instant`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html)
- [Java SE 26 — `OffsetDateTime`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/OffsetDateTime.html)
- [Java SE 26 — `UUID`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/UUID.html)
- [Java SE 26 — `BigDecimal`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigDecimal.html)
- [JUnit 5 User Guide — Assertions](https://junit.org/junit5/docs/current/user-guide/)

*Content updated: 2026-11-27. Examples use stable Java APIs. Null policy, equality, and tie-breakers must be chosen according to the application's data rules; no single ordering fits every business domain.*
