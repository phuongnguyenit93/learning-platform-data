# Applying NavigableSet to Look Up Thresholds, Ranges, and Schedules

## 1. Why Do We Need a Set with Navigation Capabilities?

A regular `Set` helps answer "does this value exist?". In many problems, the real question is instead:

- Which minimum level to achieve has already been crossed so far?
- What is the next milestone not less than the current value?
- Which values lie within a range?
- When is the earliest scheduled start from a given time onward?

`NavigableSet` is useful when data consists of **unique values organized in an order**, and the application frequently queries neighbors or ranges. `TreeSet` is a familiar implementation for use in single-threaded programs.

Determine the meaning of the order before choosing a method. For instance, "threshold already reached" typically moves toward less-than-or-equal, whereas "next threshold to reach" moves toward greater-than. Two linguistically similar questions produce different results.

Navigation operations and range queries remain current APIs; see [NavigableSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableSet.html).

## 2. Turning a Business Requirement into a Clear Relation

With natural ordering of numbers or dates/times:

| Requirement | Method |
| --- | --- |
| Greatest milestone not exceeding x | `floor(x)` |
| Greatest milestone strictly less than x | `lower(x)` |
| Smallest milestone not lower than x | `ceiling(x)` |
| Smallest milestone strictly greater than x | `higher(x)` |
| Milestones between two bounds | `subSet(...)` |
| Milestones before a bound | `headSet(...)` |
| Milestones after a bound | `tailSet(...)` |

`floor/lower/ceiling/higher` return `null` if no element qualifies; they do not fabricate new milestones. Decide upfront whether **equality with the query target** is accepted. Exact contracts are described at [NavigableSet navigation methods](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableSet.html).

If the set uses a reverse comparator or custom rule, "less than/greater than" must be interpreted under that comparator. In the lesson's examples, integers and `LocalDateTime` both use natural order so business meaning is easy to verify.

## 3. First Application: Threshold Lookups

Suppose a system has minimum score tiers:

```text
0, 50, 100, 200
```

With score 135:

- `floor(135)` is 100: this is the highest threshold already reached.
- `ceiling(135)` is 200: this is the lowest threshold not below the score.

With exact score 100:

- `floor(100)` and `ceiling(100)` both return 100.
- `lower(100)` returns 50.
- `higher(100)` returns 200.

If "next tier" means **a new tier higher than the current tier**, use `higher`. If it means **a tier meeting the condition of at least the input**, use `ceiling`. Writing out the condition clearly prevents bugs right at boundary points.

### Having no result is a business state

`floor(-1)` returns `null` because the lowest threshold has not been reached. The application can reject negative input or report insufficient eligibility, depending on the rule.

`ceiling(250)` returns `null` because no milestone in the data is greater than or equal to 250. It does not mean the lookup failed; it may simply mean the highest configured tier has been exceeded.

Keep the reference type to check before unboxing:

```java
// minimumScores is NavigableSet<Integer>.
Integer threshold = minimumScores.floor(score);
if (threshold == null) {
    // Handle the case where no threshold matches.
} else {
    int reached = threshold;
    // Use the threshold found.
}
```

The snippet above illustrates usage, not a standalone program.

### When is another structure needed?

`NavigableSet<Integer>` stores only the milestones. If each milestone also carries a tier name, rate, or associated config, a `NavigableMap` from milestone to data usually expresses the requirement more directly.

Do not assume `ceiling(x)` means "closest to x by distance". It searches in only one direction. For nearest-by-arithmetic-distance problems, check both `floor` and `ceiling`, handle a missing side, and define the rule when distances tie.

## 4. Second Application: Value Range Queries

With codes `[10, 20, 30, 40, 50, 60]`:

```java
// codes is NavigableSet<Integer>.
NavigableSet<Integer> selected = codes.subSet(20, true, 50, false);
```

The result is `[20, 30, 40]`, corresponding to the half-open interval `[20, 50)`. Bound 20 is permitted; bound 50 is excluded.

Half-open intervals are useful when partitioning contiguous segments. Two segments `[0, 100)` and `[100, 200)` do not count 100 twice.

Bounds do not need to exist beforehand. `subSet(21, true, 49, true)` is still valid and yields `[30, 40]`. Boundary inclusion flags only control the comparison condition; they do not synthesize 21 or 49.

A range query result is a view sharing data with the backing set. To keep an independent result set at query time, copy with `new TreeSet<>(selected)`. Mutating the view directly affects the backing set as well. See [TreeSet view contract](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeSet.html).

## 5. Third Application: Looking Up Milestones in a Schedule

Suppose the schedule on 2026-11-02 has start times 08:30, 10:00, 13:30, and 18:00.

At reference time 10:00:

- "From now onward, possibly including 10:00 itself": `ceiling(reference)` returns 10:00.
- "After 10:00, must be a later milestone": `higher(reference)` returns 13:30.
- "Closest milestone no later than 10:00": `floor(reference)` returns 10:00.
- "Milestone before 10:00": `lower(reference)` returns 08:30.

This searches within **existing start times**. Do not call `floor(reference)` the "currently running appointment" without checking duration and end time.

### Capturing an entire day with two bounds

You can fetch a day's schedule with a range:

```java
// starts is NavigableSet<LocalDateTime>, day is LocalDate.
NavigableSet<LocalDateTime> today = starts.subSet(
        day.atStartOfDay(), true,
        day.plusDays(1).atStartOfDay(), false);
```

This includes the exact start of the day and excludes the start of the next day. There is no need to guess a value like `23:59:59.999`, which easily misses higher-precision timestamps.

In the example, `LocalDateTime` represents a local date and time within the same calendar context. It contains no time zone and does not by itself identify an absolute instant. See [LocalDateTime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/LocalDateTime.html).

## 6. Complete Program Running on Java 17+

The example fixes data and query timestamps so stdout is always reproducible. It does not depend on the machine's current clock.

File `NavigableSetApplications.java`:

```java
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;
import java.util.NavigableSet;
import java.util.TreeSet;

public class NavigableSetApplications {
    private static void thresholds() {
        NavigableSet<Integer> minimumScores =
                new TreeSet<>(List.of(0, 50, 100, 200));

        System.out.println("threshold floor(135)=" + minimumScores.floor(135));
        System.out.println("threshold ceiling(135)=" + minimumScores.ceiling(135));
        System.out.println("threshold floor(100)=" + minimumScores.floor(100));
        System.out.println("threshold lower(100)=" + minimumScores.lower(100));
        System.out.println("threshold ceiling(100)=" + minimumScores.ceiling(100));
        System.out.println("threshold higher(100)=" + minimumScores.higher(100));
        System.out.println("threshold floor(-1)=" + minimumScores.floor(-1));
        System.out.println("threshold ceiling(250)=" + minimumScores.ceiling(250));
    }

    private static void valueRanges() {
        NavigableSet<Integer> codes =
                new TreeSet<>(List.of(10, 20, 30, 40, 50, 60));

        System.out.println("codes [20,50)="
                + codes.subSet(20, true, 50, false));
        System.out.println("codes <30=" + codes.headSet(30, false));
        System.out.println("codes >=30=" + codes.tailSet(30, true));
        System.out.println("codes [21,49]="
                + codes.subSet(21, true, 49, true));
    }

    private static void schedule() {
        LocalDate day = LocalDate.of(2026, 11, 2);
        NavigableSet<LocalDateTime> starts = new TreeSet<>(List.of(
                day.atTime(8, 30),
                day.atTime(10, 0),
                day.atTime(13, 30),
                day.atTime(18, 0),
                day.plusDays(1).atStartOfDay()
        ));

        LocalDateTime reference = day.atTime(10, 0);
        System.out.println("schedule at-or-after=" + starts.ceiling(reference));
        System.out.println("schedule strictly-after=" + starts.higher(reference));
        System.out.println("schedule at-or-before=" + starts.floor(reference));
        System.out.println("schedule strictly-before=" + starts.lower(reference));

        NavigableSet<LocalDateTime> today = starts.subSet(
                day.atStartOfDay(), true,
                day.plusDays(1).atStartOfDay(), false);
        System.out.println("schedule day=" + today);
        System.out.println("schedule [09:00,14:00)=" + starts.subSet(
                day.atTime(9, 0), true, day.atTime(14, 0), false));
        System.out.println("schedule due-by-10:00="
                + today.headSet(reference, true));

        NavigableSet<LocalDateTime> snapshot = new TreeSet<>(today);
        snapshot.remove(reference);
        System.out.println("snapshot size=" + snapshot.size());
        System.out.println("original day size=" + today.size());

        LocalDateTime afterLast = day.plusDays(1).atTime(23, 0);
        System.out.println("schedule after-last=" + starts.ceiling(afterLast));
    }

    public static void main(String[] args) {
        thresholds();
        valueRanges();
        schedule();
    }
}
```

Compile and run:

```shell
javac -encoding UTF-8 NavigableSetApplications.java
java NavigableSetApplications
```

Output:

```text
threshold floor(135)=100
threshold ceiling(135)=200
threshold floor(100)=100
threshold lower(100)=50
threshold ceiling(100)=100
threshold higher(100)=200
threshold floor(-1)=null
threshold ceiling(250)=null
codes [20,50)=[20, 30, 40]
codes <30=[10, 20]
codes >=30=[30, 40, 50, 60]
codes [21,49]=[30, 40]
schedule at-or-after=2026-11-02T10:00
schedule strictly-after=2026-11-02T13:30
schedule at-or-before=2026-11-02T10:00
schedule strictly-before=2026-11-02T08:30
schedule day=[2026-11-02T08:30, 2026-11-02T10:00, 2026-11-02T13:30, 2026-11-02T18:00]
schedule [09:00,14:00)=[2026-11-02T10:00, 2026-11-02T13:30]
schedule due-by-10:00=[2026-11-02T08:30, 2026-11-02T10:00]
snapshot size=3
original day size=4
schedule after-last=null
```

### Reading the meaningful details

The original schedule also contains `2026-11-03T00:00`, yet querying the whole day of Nov 02 excludes that milestone. Thus a task right at 00:00 of the next day is not mistakenly assigned to the previous day.

`today.headSet(reference, true)` returns milestones on that day no later than 10:00. The label `due-by-10:00` only expresses a time relation; the example data does not store processed vs. unprocessed status. One cannot conclude that every item in the result is a pending task.

The program removes 10:00 from `snapshot`, while `today` still has four elements. This demonstrates a structural copy independent of the original view.

When querying after the last stored milestone, the result is `null`. The structure does not auto-generate schedules for days not yet entered into the data.

## 7. What Limitations Does the Schedule Model Have?

### Multiple tasks can share the same start time

A `TreeSet<LocalDateTime>` holds only one value for a given date and time. If three tasks start at 10:00, storing the same `LocalDateTime` three times will not keep three tasks.

You can use a map from start time to a list of tasks, or use objects with an identifier and a complete comparison rule. For objects in a `TreeSet`, the comparator decides which elements are treated as duplicates; the ordering design must align with identity requirements and the `equals` contract. See [TreeSet and comparison rules](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeSet.html).

### Having start times does not imply non-overlapping schedules

Suppose there is an appointment from 09:00–11:00. A new request for 10:00–10:30 finds no existing start time inside `[10:00, 10:30)`, yet the two appointments still overlap.

For half-open intervals `[startA, endA)` and `[startB, endB)` of positive length, the overlap condition is:

```text
startA < endB AND startB < endA
```

A set storing only start times lacks the information needed to evaluate this formula. You need to store end times and select a lookup algorithm suited to schedule constraints. Do not run a single `subSet` query on start times and conclude the entire time window is free.

### Local date-time vs. absolute instants

If users or tasks span multiple time zones, distinguish:

- Local calendar time, such as "09:00 in a city".
- An instant on the timeline, such as an `Instant` value.

A local time in a daylight-saving-time region may not exist or may correspond to two offsets. `ZonedDateTime` combines date-time, time zone, and offset, and has rules to handle those cases. See [ZonedDateTime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/ZonedDateTime.html).

If storing `Instant` to query a day in a user's time zone, determine the two day boundaries in that time zone and then convert to `Instant`. Do not assume every calendar day is exactly 24 hours long.

### Schedule lookup is not schedule execution

`NavigableSet` is a data structure. It does not automatically wake threads when due, execute jobs, persist data, generate recurring schedules, or guarantee once-only execution.

A real scheduler also needs a clock, waiting/execution mechanisms, cancellation, error handling, and restart recovery. A set can serve as a lookup-supporting index within such a design.

## 8. Applying Without Breaking Requirements

Before writing API calls, determine:

1. **What value is being stored?** A single milestone, threshold, start time, or an entire time interval?
2. **What is the order?** Natural ordering, reverse comparator, or a business priority?
3. **Is equality included?** Choose the right `lower/floor`, `higher/ceiling`, and boundary flags.
4. **What does "not found" mean?** Threshold not reached, end of schedule, invalid input, or more data needs to be loaded?
5. **Must duplicate elements or attached data be kept?** If so, a single-value set may not be suitable.
6. **Is the result allowed to mutate the source?** Distinguish a live view from a copy.

The example is single-threaded only. If multiple threads access a `TreeSet` concurrently and any thread mutates it, an appropriate synchronization mechanism is required; short query calls do not create thread-safety guarantees. See [TreeSet synchronization contract](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeSet.html).

## 9. Testing and Practice

- For thresholds: test below the lowest tier, right on each milestone, between two milestones, and above the highest tier. Separately test the `null` return case.
- For ranges: test existing/missing bounds, all four boundary-inclusion combinations, and a range with no elements.
- For schedules: test right on a start time, between two times, before the first time, after the last time, and right at 00:00 of the next day.
- For data: test two tasks at the same time and verify whether the design keeps both.
- For time: keep query timestamps fixed in tests; with time-zone handling, add cases for offset-transition days.

Exercise: change the query timestamp from 10:00 to 10:01 and predict all four navigation results before running. Then add 09:30 and check the `[09:00, 14:00)` query. Finally, explain why seeing all start times within the interval still does not prove there is no long appointment that started before that interval.
