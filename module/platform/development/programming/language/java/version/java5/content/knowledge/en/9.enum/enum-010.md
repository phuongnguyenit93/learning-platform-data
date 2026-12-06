# Comparing Enum Constants and Natural Ordering

In Java, `enum` represents a finite set of named, strongly typed values. Since Java 5, enums have supported **constant comparison** and **natural ordering**. This remains practical knowledge when writing modern Java systems: checking statuses, sorting severity levels, managing status sets, and using `EnumSet`, `EnumMap`, and `TreeSet`.

The most important point: **the natural ordering of enum constants is their declaration order in source code**. This order does not automatically reflect business priority, chronological order, severity, or state transition steps. When a business ordering is needed, model it explicitly and use a dedicated `Comparator`.

> Lesson scope: focuses on enum features introduced in Java 5 that remain useful today. Some examples use modern Java's `List.of` or `List.sort` for conciseness; those are not APIs introduced in Java 5.

## 1. An Enum Is a Data Type, and Enum Constants Are Unique Values

Example:

```java
enum JobStatus {
    CREATED,
    QUEUED,
    RUNNING,
    SUCCEEDED,
    FAILED
}
```

Each constant `JobStatus.CREATED`, `JobStatus.QUEUED`, etc. is a unique object of type `JobStatus` within the corresponding class-loading context. They are not ordinary strings and not programmer-assigned integers.

We can check whether **two enum variables hold the same constant**:

```java
JobStatus a = JobStatus.CREATED;
JobStatus b = JobStatus.CREATED;
JobStatus c = JobStatus.QUEUED;

System.out.println(a == b);      // true
System.out.println(a.equals(b)); // true
System.out.println(a == c);      // false
```

For enum values of the same type:

- `==` compares constant identity; this is natural, clear, and preferred when checking for an exact constant.
- `equals(Object)` also checks for the same constant; `Enum.equals` cannot be overridden, so its result is equivalent to `==`.
- `==` is safe when an enum variable is `null`; for instance, `a == JobStatus.CREATED` simply returns `false` if `a == null`. Calling `a.equals(...)` when `a == null` throws `NullPointerException`.

Equality comparison does not tell which constant **comes before** another. That is the role of natural ordering or a `Comparator`.

## 2. How Is Natural Ordering Determined?

Enum classes in Java extend `java.lang.Enum<E>`, which implements `Comparable<E>`. Therefore, an enum value can use `compareTo` to compare against another value of **the same enum type**.

With the `JobStatus` declaration above, the natural ordering is:

```text
CREATED  <  QUEUED  <  RUNNING  <  SUCCEEDED  <  FAILED
   0           1          2           3           4
               vị trí khai báo (ordinal)
```

Each constant has an `ordinal()` value, starting at `0` and increasing in declaration order. `compareTo` uses that order to determine the relationship:

```java
JobStatus x = JobStatus.CREATED;
JobStatus y = JobStatus.RUNNING;

System.out.println(x.compareTo(y) < 0);  // true: CREATED đứng trước RUNNING
System.out.println(y.compareTo(x) > 0);  // true: RUNNING đứng sau CREATED
System.out.println(x.compareTo(x) == 0); // true: cùng một hằng

System.out.println(JobStatus.FAILED.ordinal()); // 4
```

The `Comparable` contract only requires checking the **sign** of the result:

| Result of `a.compareTo(b)` | Meaning |
| --- | --- |
| Less than `0` | `a` comes before `b` in natural ordering |
| Equal to `0` | `a` and `b` are the same enum constant |
| Greater than `0` | `a` comes after `b` in natural ordering |

Do not assume the return values are always `-1`, `0`, or `1`; when writing conditions, compare against `0`.

### Why Cannot `compareTo` Be Changed in an Enum?

`Enum.compareTo` is a `final` method. Developers cannot override it to turn declaration order into another priority order. This is fixed enum behavior so APIs relying on natural ordering behave consistently.

For example, you cannot write:

```java
// Ví dụ KHÔNG hợp lệ: phương thức compareTo của Enum là final.
// enum Priority {
//     HIGH, LOW;
//     @Override
//     public int compareTo(Priority other) { return 0; }
// }
```

If another order is needed, create an external `Comparator<Priority>` rather than redefining natural ordering. Section 5 shows how.

### Only Constants of the Same Type Can Be Compared

`JobStatus.CREATED.compareTo(JobStatus.FAILED)` is valid; `JobStatus.CREATED.compareTo(AlertLevel.HIGH)` is invalid by type. The generic bound `Comparable<JobStatus>` lets the compiler catch this mistake. Do not use raw casts to bypass type checking.

In addition, both `compareTo(null)` and calling `compareTo` on a `null` variable lead to `NullPointerException`. If data permits `null`, handle that case explicitly or use a `null`-safe comparator.

## 3. Which APIs Expose Declaration Order?

An enum's natural ordering does not only appear when calling `compareTo`; many standard APIs rely on it.

| API or Operation | Resulting Order | Notes |
| --- | --- | --- |
| `JobStatus.values()` | Declaration order | Returns an array of constants; does not depend on call order or list construction |
| `a.compareTo(b)` | Declaration order | Should only be used to determine relative declaration position |
| `Arrays.sort(enumArray)` | Natural ordering | Sorts the passed array in place |
| `list.sort(null)` or `list.sort(Comparator.naturalOrder())` | Natural ordering | The list must support modification |
| `EnumSet` when iterating | Declaration order | Independent of insertion order |
| `EnumMap` when iterating keys | Key declaration order | Independent of `put` order |
| `TreeSet` / `TreeMap` without a comparator | Natural ordering | Can pass a `Comparator` to sort by another rule |
| `HashSet` / `HashMap` | No guaranteed iteration order | Do not use when stable ordered output is needed |

### 3.1. Sorting a List Using Natural Ordering

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

class JobSortExample {
    enum JobStatus {
        CREATED, QUEUED, RUNNING, SUCCEEDED, FAILED
    }

    public static void main(String[] args) {
        List<JobStatus> statuses = new ArrayList<>(
                List.of(JobStatus.FAILED, JobStatus.RUNNING, JobStatus.CREATED)
        );

        statuses.sort(Comparator.naturalOrder());
        System.out.println(statuses);
        // [CREATED, RUNNING, FAILED]
    }
}
```

`List.of` creates an unmodifiable list; therefore, the example constructs an `ArrayList` before calling `sort`. Calling `sort` directly on `List.of(...)` throws `UnsupportedOperationException`.

### 3.2. `EnumSet` and `EnumMap` Always Iterate in Declaration Order

```java
import java.util.EnumMap;
import java.util.EnumSet;

class EnumCollectionsExample {
    enum JobStatus {
        CREATED, QUEUED, RUNNING, SUCCEEDED, FAILED
    }

    public static void main(String[] args) {
        EnumSet<JobStatus> selected = EnumSet.of(
                JobStatus.FAILED, JobStatus.CREATED, JobStatus.RUNNING
        );
        System.out.println(selected);
        // [CREATED, RUNNING, FAILED]

        EnumMap<JobStatus, Integer> counts = new EnumMap<>(JobStatus.class);
        counts.put(JobStatus.FAILED, 2);
        counts.put(JobStatus.CREATED, 5);
        counts.put(JobStatus.RUNNING, 3);
        System.out.println(counts);
        // {CREATED=5, RUNNING=3, FAILED=2}
    }
}
```

`EnumSet` and `EnumMap` are specialized collections for enums, generally compact and efficient. Their iteration order is fixed by the enum declaration; **you cannot pass a custom comparator into either structure**. To present data in another order, build a list and sort it with a `Comparator`, or use a comparator-supporting structure like `TreeSet` / `TreeMap` when appropriate.

## 4. Distinguishing Natural Ordering from Business Ordering

In the `JobStatus` example:

```text
Thứ tự khai báo:
CREATED -> QUEUED -> RUNNING -> SUCCEEDED -> FAILED
```

The relation `SUCCEEDED < FAILED` in natural ordering **does not mean** failure occurs after success or that failure has higher priority. Those two states may simply be two alternative terminal outcomes. Nor is an object in `FAILED` necessarily allowed to transition to `SUCCEEDED`.

Similarly:

- **Workflow states:** an enum can represent the set of states; rules for which transitions are allowed from one state to another must be described separately.
- **Priority levels:** which level should be processed first must be determined from business rules, not inferred from declaration position.
- **UI order:** display sorting or grouping requirements may change without wanting to alter enum source code.
- **Persisted and interchange data:** changing declaration positions changes `ordinal`, so never store `ordinal()` in a database, send it over an API, or use it as a stable identifier.

`ordinal()` is appropriate when understanding how Java defines natural ordering or for internal logic genuinely tied to declaration order. It is not a public business attribute.

## 5. Creating Business Ordering with `Comparator`

Suppose a monitoring system defines alert levels by name:

```java
enum AlertLevel {
    LOW(40),
    CRITICAL(10),
    MEDIUM(30),
    HIGH(20);

    private final int handlingPriority;

    AlertLevel(int handlingPriority) {
        this.handlingPriority = handlingPriority;
    }

    public int handlingPriority() {
        return handlingPriority;
    }
}
```

In this design, a smaller number means earlier handling is needed. The enum's natural ordering is `LOW, CRITICAL, MEDIUM, HIGH`, whereas the handling order must be `CRITICAL, HIGH, MEDIUM, LOW`.

Instead of changing `Enum.compareTo`, we create a `Comparator`:

```java
List<AlertLevel> levels = new ArrayList<>(
        List.of(AlertLevel.LOW, AlertLevel.HIGH,
                AlertLevel.CRITICAL, AlertLevel.MEDIUM)
);

Comparator<AlertLevel> byPriority =
        Comparator.comparingInt(AlertLevel::handlingPriority);

levels.sort(byPriority);
System.out.println(levels);
// [CRITICAL, HIGH, MEDIUM, LOW]
```

In this snippet, `AlertLevel`, `List`, `ArrayList`, and `Comparator` are used in the same scope, with corresponding imports from `java.util`. The `handlingPriority` values are a business attribute independent of `ordinal()`; changing the declaration order does not alter priority-based comparison results.

### 5.1. When Two Constants Share the Same Rank

A `Comparator` is used as the criterion for distinguishing elements in `TreeSet` and keys in `TreeMap`. If the comparator returns `0` for **two different constants**, the ordered set/map treats them as equivalent for storage purposes: one element may fail to be added or one key may overwrite the other key's value.

For example, if two constants have the same `handlingPriority`, the comparator above returns `0`. When you need to keep every constant distinct, add a tie-breaker:

```java
Comparator<AlertLevel> stableForSortedSet =
        Comparator.comparingInt(AlertLevel::handlingPriority)
                  .thenComparing(AlertLevel::name);

TreeSet<AlertLevel> levelsByPriority = new TreeSet<>(stableForSortedSet);
levelsByPriority.add(AlertLevel.LOW);
levelsByPriority.add(AlertLevel.HIGH);
levelsByPriority.add(AlertLevel.CRITICAL);
levelsByPriority.add(AlertLevel.MEDIUM);

System.out.println(levelsByPriority);
// [CRITICAL, HIGH, MEDIUM, LOW]
```

`name()` is unique within an enum, so the secondary criterion prevents two distinct constants from comparing as equal. If order stability across releases is a business requirement, explicitly specify the rank and a stable secondary key; renaming constants can also affect sorting based on `name()`.

### 5.2. Descending Order and Null Values

Java's standard comparator utilities also apply to enums:

```java
Comparator<AlertLevel> lowUrgencyFirst =
        Comparator.comparingInt(AlertLevel::handlingPriority).reversed();

Comparator<AlertLevel> nullsLast =
        Comparator.nullsLast(
                Comparator.comparingInt(AlertLevel::handlingPriority)
        );
```

`reversed()` reverses the comparison direction: in this example, lower handling priority comes first. `nullsLast` places `null` after valid values without invoking `compareTo` on a `null` reference. Only allow `null` if it is a data state explicitly defined by the program's contract.

## 6. Choosing the Right Comparison Style

| Goal | What to Use | Reason |
| --- | --- | --- |
| Check whether status is `RUNNING` | `status == JobStatus.RUNNING` | Clear constant comparison without needing ordering |
| Know which constant is declared earlier | `a.compareTo(b) < 0` | Expresses natural ordering |
| List all constants as declared | `JobStatus.values()` | Array in exact declaration order |
| Keep a compact enum set, iterated in declaration order | `EnumSet` | Purpose-built for enums |
| Map enum keys, iterated in declaration order | `EnumMap` | Purpose-built for enums |
| Rank by priority or display order | `Comparator.comparingInt(...)` | Based on a business attribute |
| Maintain business ordering in a sorted set/map | `TreeSet` / `TreeMap` with a valid comparator | Allows custom ordering; watch out for comparators returning `0` |
| Persist enum values across an API or database | Explicitly defined stable code | Avoids depending on `ordinal()` and declaration order |

No rule requires business order to match declaration order; two orders might match by coincidence and diverge later when someone adds a new constant.

## 7. Practical Scenario: Declaration Changes Can Alter Results

Suppose an application has:

```java
enum TaskStage {
    NEW, ASSIGNED, EXECUTING, DONE
}
```

A piece of code uses:

```java
boolean beyondAssigned = stage.compareTo(TaskStage.ASSIGNED) > 0;
```

This code only holds under a very specific business definition: every constant declared after `ASSIGNED` must mean "past the assignment stage." When `CANCELLED` or `ON_HOLD` is added, or the workflow changes, that assumption may no longer hold. If `TaskStage` describes a branching workflow, define conditions and transitions explicitly.

For example, if the real intent is identifying states that are no longer processed, stating it directly is clearer:

```java
boolean isTerminal(TaskStage stage) {
    return stage == TaskStage.DONE;
}
```

When the workflow adds another terminal state, only the `isTerminal` business rule needs updating; there is no need to guess from `compareTo`.

Similarly, if a requirement states that priority statuses must preserve ordering across application versions, define a separate `priority` or `displayOrder` field; do not use `ordinal` as a storage format.

## 8. Self-Check Questions

1. Given `enum Flag { C, A, B }`, what is the result of `Arrays.toString(Flag.values())`? Is `Flag.C.compareTo(Flag.B)` negative or positive?
2. Why is `JobStatus.CREATED == JobStatus.CREATED` an appropriate comparison? When `status` is `null`, does `status == JobStatus.CREATED` throw an error?
3. Why does `EnumSet.of(JobStatus.FAILED, JobStatus.CREATED)` not iterate in the order arguments were passed to `of(...)`?
4. When should `Comparator.comparingInt(AlertLevel::handlingPriority)` be chosen over `compareTo`?
5. What can happen when `TreeSet` uses a comparator that only compares priority levels and two constants have the same priority?
6. Why can inserting an enum constant into the middle of the declaration list break data stored using `ordinal()`?

**Suggested answers:**

1. `[C, A, B]` because `values()` returns declaration order; `C.compareTo(B)` is negative because `C` is declared before `B`.
2. An enum has one unique constant per name; `==` compares identity directly. When `status == null`, `status == JobStatus.CREATED` evaluates to `false`.
3. `EnumSet` iterates in enum declaration order, not element insertion order.
4. When a business-defined ordering is needed independent of declaration position.
5. Two distinct constants can be treated as the same element by the comparator; a secondary comparison key is needed to distinguish them.
6. The `ordinal` of subsequent constants can shift, causing stored numeric values to no longer represent their original constants.

## Takeaways

- Use `==` to test for an exact enum constant; `equals` has the same semantics, though `null` on the receiver requires care.
- `Enum.compareTo` gives natural ordering based on **declaration position** and cannot be overridden; test the result against `0`.
- `values()`, `EnumSet`, and `EnumMap` reflect declaration order; `TreeSet` and `TreeMap` can use another comparator.
- Separate business ordering into an explicit attribute and sort with a `Comparator`; avoid using `ordinal()` as a durable identifier.
- When using a comparator with `TreeSet` or `TreeMap`, ensure constants that must stay distinct do not accidentally compare equal.
