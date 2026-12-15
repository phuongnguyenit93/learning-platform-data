# Reversing the Entire Comparator or Just One Criterion — Java 8+

> Topic: **Comparator**. This article explains the exact scope of `Comparator.reversed()` in a `thenComparing` chain, how to reverse primary/secondary criteria individually, and how to handle tie-breakers and nulls. All presented APIs have existed since Java 8 and remain applicable on modern JDKs. Examples can be compiled on JDK 17+ with `--release 8`.

## 1. Learning outcomes

After this lesson you will be able to:

- Distinguish `Comparator.reversed()` (reversing the **current comparator**) from `Comparator.reverseOrder()` (a comparator reversing **natural order**).
- Read criterion priority order in `comparing(...).thenComparing(...)`.
- Reverse an **entire** multi-criteria composite comparator, or reverse just one criterion in the chain.
- Distinguish reversing a comparator from reversing a List's element order.
- Preserve `nullsFirst`/`nullsLast` rules when you only want to flip non-null value direction.
- Avoid integer overflow, missing tie-breakers, comparator contract violations, and data loss in `TreeSet`.

## 2. How does a Comparator determine order?

`Comparator<T>` is a functional interface with the primary method:

```java
int compare(T left, T right);
```

| Result | Meaning |
| --- | --- |
| Negative | `left` precedes `right` |
| `0` | Equal **according to the comparator** |
| Positive | `left` follows `right` |

Never assume `compare` returns only -1, 0, and 1; only the **sign** of the result matters. A valid comparator must define a consistent comparison relation, be transitive, and satisfy the corresponding Javadoc rules.

```java
Comparator<Integer> increasing = Integer::compare;
Comparator<Integer> decreasing = increasing.reversed();
```

`reversed()` creates **a new comparator with the opposite ordering relation**. It does not mutate the original comparator, does not sort lists by itself, and does not modify data.

`Comparator.reverseOrder()` is a static factory creating a comparator that reverses natural order for `Comparable` types:

```java
Comparator<String> wordsDescending = Comparator.reverseOrder();
```

Choose `reversed()` when you already have a specific comparator; use `reverseOrder()` for values with a suitable natural order (like String, Integer). Natural order/reverseOrder directly can throw `NullPointerException` when encountering null.

## 3. Multi-criteria chains: `thenComparing` runs only on ties

Suppose employees must be sorted by:

1. `department` — department name;
2. `score` — evaluation score;
3. `name` — employee name.

```java
Comparator<Staff> allAscending = Comparator
        .comparing(Staff::department)
        .thenComparingInt(Staff::score)
        .thenComparing(Staff::name);
```

`thenComparing` uses the next criterion **only when** the previous criterion produces `0`.

```text
Compare department
     |-- different --> decide immediately
     |
     |-- equal     --> compare score
                           |-- different --> decide
                           |
                           |-- equal     --> compare name
```

A chain `A.thenComparing(B).thenComparing(C)` has priority order A → B → C. The order of these calls cannot be rearranged arbitrarily.

## 4. Most important distinction: where `reversed()` is placed

Let A be the ascending department comparator, B be the ascending score comparator, and C be the ascending name comparator.

| Composition | Meaning |
| --- | --- |
| `A.thenComparing(B).thenComparing(C)` | A asc, B asc, C asc |
| `A.thenComparing(B).thenComparing(C).reversed()` | **A desc, B desc, C desc** |
| `A.reversed().thenComparing(B).thenComparing(C)` | **A desc**, B asc, C asc |
| `A.thenComparing(B.reversed()).thenComparing(C)` | A asc, **B desc**, C asc |
| `A.thenComparing(B).thenComparing(C.reversed())` | A asc, B asc, **C desc** |

Why? `reversed()` is invoked on **the comparator object already constructed up to that point**.

```java
// Reverses DEPARTMENT, SCORE, AND NAME:
Comparator<Staff> wholeReverse = Comparator
        .comparing(Staff::department)
        .thenComparingInt(Staff::score)
        .thenComparing(Staff::name)
        .reversed();
```

The trailing call reverses the **comparison result of the entire chain**, not just name.

Conversely:

```java
// Department ASC, score DESC, name ASC:
Comparator<Staff> scoreOnlyReverse = Comparator
        .comparing(Staff::department)
        .thenComparing(
                Comparator.comparingInt(Staff::score).reversed())
        .thenComparing(Staff::name);
```

Here `reversed()` applies only to `Comparator.comparingInt(Staff::score)`; the department and name comparators keep their original direction.

### Naming sub-comparators to avoid confusion

```java
Comparator<Staff> departmentAsc =
        Comparator.comparing(Staff::department);
Comparator<Staff> scoreDesc =
        Comparator.comparingInt(Staff::score).reversed();
Comparator<Staff> nameAsc =
        Comparator.comparing(Staff::name);

Comparator<Staff> businessOrder = departmentAsc
        .thenComparing(scoreDesc)
        .thenComparing(nameAsc);
```

This style is easy to maintain when business requirements ask to flip **one** sort direction while keeping the other criteria unchanged.

## 5. Three common scenarios

### 5.1. Reversing all criteria at once

```java
Comparator<Staff> ascending = Comparator
        .comparing(Staff::department)
        .thenComparingInt(Staff::score)
        .thenComparing(Staff::name);

Comparator<Staff> descendingAll = ascending.reversed();
```

If ascending specifies `department ASC, score ASC, name ASC`, then descendingAll specifies `department DESC, score DESC, name DESC`.

### 5.2. Reversing only the primary criterion

```java
Comparator<Staff> departmentDesc = Comparator
        .comparing(Staff::department)
        .reversed()
        .thenComparingInt(Staff::score)
        .thenComparing(Staff::name);
// department DESC, score ASC, name ASC.
```

Notice `reversed` comes **before** `thenComparingInt`.

### 5.3. Reversing only a secondary criterion

```java
Comparator<Staff> scoreDesc = Comparator
        .comparing(Staff::department)
        .thenComparing(
                Comparator.comparingInt(Staff::score).reversed())
        .thenComparing(Staff::name);
// department ASC, score DESC, name ASC.
```

To reverse name while keeping the first two fields ascending:

```java
Comparator<Staff> nameDesc = Comparator
        .comparing(Staff::department)
        .thenComparingInt(Staff::score)
        .thenComparing(
                Comparator.comparing(Staff::name).reversed());
// department ASC, score ASC, name DESC.
```

An equivalent option for a String key is `Comparator.comparing(Staff::name, Comparator.reverseOrder())`. Note how this differs from calling `reversed` at the end of a chain already containing three keys.

## 6. Illustrative data table

| Department | Name | Score |
| --- | --- | ---: |
| Sales | Mai | 90 |
| Sales | An | 90 |
| Sales | Binh | 70 |
| Tech | Chi | 95 |
| Tech | Lan | 95 |
| Tech | Hoa | 80 |

With `department ASC, score ASC, name ASC`, the order is:

```text
Sales/Binh:70
Sales/An:90
Sales/Mai:90
Tech/Hoa:80
Tech/Chi:95
Tech/Lan:95
```

When calling `reversed()` on the entire comparator:

```text
Tech/Lan:95
Tech/Chi:95
Tech/Hoa:80
Sales/Mai:90
Sales/An:90
Sales/Binh:70
```

When reversing only `score` (department and name stay ascending):

```text
Sales/An:90
Sales/Mai:90
Sales/Binh:70
Tech/Chi:95
Tech/Lan:95
Tech/Hoa:80
```

When reversing only `name` (department and score stay ascending):

```text
Sales/Binh:70
Sales/Mai:90
Sales/An:90
Tech/Hoa:80
Tech/Lan:95
Tech/Chi:95
```

You can inspect each group to verify for yourself. When scores tie, name decides the order. When reversing the entire comparator, **the order of name ties is also reversed**.

## 7. Complete Java program and verified output

The following program constructs four comparators over the same data and illustrates another real-world pitfall: reversing an entire comparator containing `nullsLast` moves null to the front.

Save as **`ComparatorDirectionDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

public class ComparatorDirectionDemo {
    static final class Staff {
        private final String department;
        private final String name;
        private final int score;

        Staff(String department, String name, int score) {
            this.department = department;
            this.name = name;
            this.score = score;
        }

        String department() { return department; }
        String name() { return name; }
        int score() { return score; }

        @Override public String toString() {
            return department + "/" + name + ":" + score;
        }
    }

    static String sortedNames(List<Staff> source, Comparator<Staff> comparator) {
        return source.stream().sorted(comparator)
                .map(Staff::toString)
                .collect(Collectors.joining(", "));
    }

    public static void main(String[] args) {
        List<Staff> staff = Arrays.asList(
                new Staff("Sales", "Mai", 90),
                new Staff("Sales", "An", 90),
                new Staff("Sales", "Binh", 70),
                new Staff("Tech", "Chi", 95),
                new Staff("Tech", "Lan", 95),
                new Staff("Tech", "Hoa", 80));

        Comparator<Staff> allAsc = Comparator
                .comparing(Staff::department)
                .thenComparingInt(Staff::score)
                .thenComparing(Staff::name);

        Comparator<Staff> allDesc = allAsc.reversed();

        Comparator<Staff> scoreDescOnly = Comparator
                .comparing(Staff::department)
                .thenComparing(Comparator.comparingInt(Staff::score).reversed())
                .thenComparing(Staff::name);

        Comparator<Staff> nameDescOnly = Comparator
                .comparing(Staff::department)
                .thenComparingInt(Staff::score)
                .thenComparing(Comparator.comparing(Staff::name).reversed());

        List<String> words = Arrays.asList("z", null, "a");
        Comparator<String> nullLastAsc =
                Comparator.nullsLast(Comparator.naturalOrder());

        List<String> ascWords = new ArrayList<>(words);
        List<String> wholeReverseWords = new ArrayList<>(words);
        List<String> valuesReverseWords = new ArrayList<>(words);
        ascWords.sort(nullLastAsc);
        wholeReverseWords.sort(nullLastAsc.reversed());
        valuesReverseWords.sort(
                Comparator.nullsLast(Comparator.reverseOrder()));

        String allAscResult = sortedNames(staff, allAsc);
        String allDescResult = sortedNames(staff, allDesc);
        String scoreDescResult = sortedNames(staff, scoreDescOnly);
        String nameDescResult = sortedNames(staff, nameDescOnly);

        System.out.println("All ascending: " + allAscResult);
        System.out.println("Whole reversed: " + allDescResult);
        System.out.println("Only score descending: " + scoreDescResult);
        System.out.println("Only name descending: " + nameDescResult);
        System.out.println("Null last, values ascending: " + ascWords);
        System.out.println("Whole reversed, null first: " + wholeReverseWords);
        System.out.println("Values reversed, null still last: " + valuesReverseWords);

        if (!allAscResult.equals("Sales/Binh:70, Sales/An:90, Sales/Mai:90, Tech/Hoa:80, Tech/Chi:95, Tech/Lan:95")
                || !allDescResult.equals("Tech/Lan:95, Tech/Chi:95, Tech/Hoa:80, Sales/Mai:90, Sales/An:90, Sales/Binh:70")
                || !scoreDescResult.equals("Sales/An:90, Sales/Mai:90, Sales/Binh:70, Tech/Chi:95, Tech/Lan:95, Tech/Hoa:80")
                || !nameDescResult.equals("Sales/Binh:70, Sales/Mai:90, Sales/An:90, Tech/Hoa:80, Tech/Lan:95, Tech/Chi:95")
                || !ascWords.equals(Arrays.asList("a", "z", null))
                || !wholeReverseWords.equals(Arrays.asList(null, "z", "a"))
                || !valuesReverseWords.equals(Arrays.asList("z", "a", null))) {
            throw new AssertionError("Unexpected sort results");
        }
        System.out.println("Checks passed.");
    }
}
```

Compile with JDK 17+ and verify Java 8 compatibility:

```bash
javac --release 8 ComparatorDirectionDemo.java
java ComparatorDirectionDemo
```

Stdout executed and verified on OpenJDK 24:

```text
All ascending: Sales/Binh:70, Sales/An:90, Sales/Mai:90, Tech/Hoa:80, Tech/Chi:95, Tech/Lan:95
Whole reversed: Tech/Lan:95, Tech/Chi:95, Tech/Hoa:80, Sales/Mai:90, Sales/An:90, Sales/Binh:70
Only score descending: Sales/An:90, Sales/Mai:90, Sales/Binh:70, Tech/Chi:95, Tech/Lan:95, Tech/Hoa:80
Only name descending: Sales/Binh:70, Sales/Mai:90, Sales/An:90, Tech/Hoa:80, Tech/Lan:95, Tech/Chi:95
Null last, values ascending: [a, z, null]
Whole reversed, null first: [null, z, a]
Values reversed, null still last: [z, a, null]
Checks passed.
```

`source.stream().sorted(comparator)` does not sort `source` in place; it is an intermediate operation producing a sorted stream. If you want to reorder a list that supports in-place mutation, use `list.sort(comparator)`. In the example, each sort uses a fresh stream; a stream that has already run a terminal operation cannot be reused.

## 8. The `nullsLast` trap: reversing the whole comparator flips null placement too

Suppose the requirement is **values descending, with null placed last**.

This code **does not meet the requirement**:

```java
Comparator<String> nullLastAsc =
        Comparator.nullsLast(Comparator.naturalOrder());

Comparator<String> wrong =
        nullLastAsc.reversed();
```

Because `nullLastAsc` puts null after normal values, reversing the entire comparator moves null **to the front**:

```text
[a, z, null]    // nullsLast(naturalOrder)
[null, z, a]    // nullsLast(naturalOrder).reversed()
```

To reverse only the non-null values while keeping null last, place `reverseOrder()` **inside** `nullsLast`:

```java
Comparator<String> right =
        Comparator.nullsLast(Comparator.reverseOrder());
// [z, a, null]
```

Comparison:

| Comparator | Null | Non-null values |
| --- | --- | --- |
| `nullsLast(naturalOrder())` | Last | Ascending |
| `nullsLast(naturalOrder()).reversed()` | **First** | Descending |
| `nullsLast(reverseOrder())` | **Last** | Descending |
| `nullsFirst(reverseOrder())` | **First** | Descending |

**Distinguishing null objects from null fields:** For a nullable `Staff` object, wrap the object comparator with `Comparator.nullsLast(...)`. For a nullable `name()` field, put `nullsLast` on the key comparator:

```java
Comparator<Staff> byNullableNameDesc = Comparator.comparing(
        Staff::name,
        Comparator.nullsLast(Comparator.reverseOrder()));

// Only when Staff objects themselves can also be null is an outer wrapper needed:
Comparator<Staff> byNullableStaffAndName = Comparator.nullsLast(
        Comparator.comparing(
                Staff::name,
                Comparator.nullsLast(Comparator.reverseOrder())));
```

Never assume `Comparator.reverseOrder()` or `naturalOrder()` automatically accepts null.

## 9. `Comparator.reversed` vs. `Collections.reverse(List)`

`Comparator.reversed()` reverses the **comparison relation**. `Collections.reverse(list)` only reverses the **current element positions**, completely unaware of whatever comparator was used.

Example source `[A(score=90), B(score=90), C(score=70)]`:

| Operation | Result |
| --- | --- |
| Sort score ascending, **stable** | `[C,A,B]` |
| Then `Collections.reverse(list)` | `[B,A,C]` |
| Sort score descending, **stable** from original source | `[A,B,C]` |

Why are the results different? By Javadoc, `List.sort` is a **stable sort**: for two elements with `compare(a,b)==0`, their relative order is preserved. In the example, A and B have the same score, so A stays before B when sorting directly from the original source. `Collections.reverse` simply flips all positions, swapping A and B as well.

If the requirement is to **flip the sorting rule's direction**, use a comparator with the desired direction. Use `Collections.reverse` only when the requirement is genuinely to reverse the positions of the entire list.

## 10. Tie-breakers and determinism

`thenComparing` evaluates the next criterion only when the preceding criterion returns `0`:

```java
Comparator<Staff> scoreDescThenNameAsc =
        Comparator.comparingInt(Staff::score)
                .reversed()
                .thenComparing(Staff::name);
```

If two employees have different scores, name does not determine order. When scores tie, name acts as the tie-breaker.

When two records match across **all** criteria, the comparator returns `0`. `List.sort` preserves their relative input order. However, `TreeSet` and `TreeMap` use the comparator to identify equivalent elements/keys. If a comparator compares only `score`, two distinct employees with the same score may be treated as duplicates in a `TreeSet`.

```java
Comparator<Staff> byScoreOnly = Comparator.comparingInt(Staff::score);
Set<Staff> ranked = new TreeSet<>(byScoreOnly);
// Staff with equal scores may not be stored as separate elements.
```

The snippet above is illustrative only and must be placed in a file importing `Set`, `TreeSet`, and the `Staff` class. If business logic needs to keep all records in a `TreeSet`, add a unique, immutable ID criterion:

```java
Comparator<Employee> fullOrder = Comparator
        .comparing(Employee::department)
        .thenComparing(Comparator.comparingInt(Employee::score).reversed())
        .thenComparing(Employee::name)
        .thenComparingLong(Employee::id);
```

This is an illustrative snippet assuming an `Employee` class with the corresponding getter methods. `compare==0` differs from `equals==true` if the comparison policy is not aligned with object identity. Reversing a comparator does not resolve key-collision issues on its own.

## 11. Avoid subtraction when comparing integers

Here is a mistake that should not be used:

```java
Comparator<Integer> bad = (a, b) -> b - a;
```

Subtraction can overflow `int` when values are near `Integer.MIN_VALUE`/`MAX_VALUE`, producing the wrong comparison sign and violating transitivity/sign antisymmetry.

Replace with:

```java
Comparator<Integer> safe = (a, b) -> Integer.compare(b, a);

// Or:
Comparator<Integer> safe2 = Comparator.reverseOrder();
```

When sorting a primitive field:

```java
Comparator<Staff> byScoreDesc =
        Comparator.comparingInt(Staff::score).reversed();
```

`comparingInt` uses `ToIntFunction`, avoiding boxed `Integer` extraction in the comparison API. For `long`, use `Long.compare` or `comparingLong`; for `double`, use `Double.compare`/`comparingDouble` to handle NaN and signed zero accurately per Java rules. Do not create an unstable comparator by reading/mutating mutable state inside `compare`.

## 12. Ordering in other APIs

- **`List.sort(comparator)`:** sorts the existing List in place, stable; may throw `UnsupportedOperationException` if the List does not support element mutation.
- **`Stream.sorted(comparator)`:** creates a sorted pipeline without modifying the source; for ordered streams, the sort is stable; for unordered streams, stability is not guaranteed.
- **`Arrays.sort(Object[], comparator)`:** sorts object arrays and guarantees stability for elements treated as equal by the comparator.
- **`PriorityQueue<>(Comparator.reverseOrder())`:** changes which element is prioritized by `poll`/`peek`; **PriorityQueue's iterator is not guaranteed to traverse in priority order**.
- **`TreeSet/TreeMap`:** the comparator determines not only order, but also which keys are treated as equivalent under `compare`.

Example with a priority queue:

```java
PriorityQueue<Integer> queue =
        new PriorityQueue<>(Comparator.reverseOrder());

queue.add(20);
queue.add(10);
queue.add(30);

System.out.println(queue.poll()); // 30
```

Do not use `forEach` on a queue to obtain a sorted list; use `poll` per the priority contract or copy into a List and sort when an ordered traversal is needed.

## 13. Testing comparators for the exact reversal scope

A good test suite should include:

1. Two elements differing in the primary criterion, proving priority order.
2. Two elements matching in the primary criterion but differing in the secondary criterion, checking the secondary criterion's direction.
3. Two elements tying on the first two criteria and differing in the tie-breaker, verifying the final direction.
4. `null` if permitted by business rules, to avoid accidentally flipping `nullsFirst`/`nullsLast`.
5. `int`/`long` boundary values to catch overflow from subtraction-based comparisons.
6. Cases where the comparator returns `0` for distinct objects, testing consequences in `List.sort` and `TreeSet`.

Example test assertions (based on `Staff` in the complete example):

```java
Comparator<Staff> cmp = Comparator
        .comparing(Staff::department)
        .thenComparing(Comparator.comparingInt(Staff::score).reversed())
        .thenComparing(Staff::name);

Staff a = new Staff("Sales", "A", 90);
Staff b = new Staff("Sales", "B", 70);
Staff c = new Staff("Tech", "C", 95);

assert cmp.compare(a, b) < 0; // Same department: 90 precedes 70.
assert cmp.compare(b, c) < 0; // Sales precedes Tech.
```

Java `assert` statements may be disabled unless run with `-ea`. In real projects, use JUnit Jupiter or an equivalent assertion framework.

When verifying `reversed` obeys the contract, compare the **sign** of the results rather than assuming a comparator always returns -1 or 1:

```java
int sign1 = Integer.signum(cmp.compare(a, b));
int sign2 = Integer.signum(cmp.reversed().compare(a, b));

// sign2 == -sign1, if cmp obeys the Comparator contract.
```

Do not write `return -cmp.compare(a,b)` as a general replacement: negating `Integer.MIN_VALUE` still returns `Integer.MIN_VALUE` due to `int` overflow.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `reversed()` at the end of a chain when intending to reverse only score | All criteria get reversed | Reverse `comparingInt(score)` before `thenComparing` |
| `reversed()` before `thenComparing` when intending to reverse the whole chain | Only the preceding part is reversed | Reverse after the entire chain when that is the requirement |
| Using `reverseOrder` for a composite comparator | Cannot express multi-field order | Use `reversed` on the comparator at the right scope |
| Using `nullsLast(naturalOrder).reversed()` while wanting nulls last | Null jumps to the front | `nullsLast(reverseOrder())` |
| Missing tie-breaker in `TreeSet` | Objects equal under comparator may be treated as duplicates | Add a unique business ID |
| Using `b-a` when comparing `int` | Can overflow, wrong sign | `Integer.compare` or `comparingInt` |
| Using `Collections.reverse` instead of sorting descending directly | Flips the relative order of tied elements | Sort with a comparator in the right direction |
| Relying on `PriorityQueue.iterator()` order | Iterator does not guarantee sort order | `poll` by priority or sort a List |
| Comparator reads changing mutable state | Sort results can break / violate contract | Keep keys stable during sorting |
| Assuming `reversed` mutates the original comparator or List | Expected side effect does not occur | Pass the new comparator to `sort`/`sorted` |

## 15. Exercises and suggested answers

**Exercise 1:** Write a comparator for score descending, name ascending.

```java
Comparator<Person> cmp = Comparator.comparingInt(Person::score)
        .reversed()
        .thenComparing(Person::name);
```

`Person` is a hypothetical class with the corresponding two getters. Because `reversed` is called when the chain contains only score, name is added afterward and remains ascending.

**Exercise 2:** Write a comparator for department ascending, score descending, name descending.

```java
Comparator<Staff> cmp = Comparator
        .comparing(Staff::department)
        .thenComparing(Comparator.comparingInt(Staff::score).reversed())
        .thenComparing(Comparator.comparing(Staff::name).reversed());
```

**Exercise 3:** Given `["b", null, "a"]`, sort letters descending with null last. Answer: `Comparator.nullsLast(Comparator.reverseOrder())`, yielding `[b, a, null]`.

**Exercise 4:** Is `A.thenComparing(B).reversed()` equivalent to `A.reversed().thenComparing(B)`? **No.** The first reverses both A and B; the second reverses only A.

**Exercise 5:** Why is reversing a List with `Collections.reverse` not identical to sorting with a reversed comparator? Because stable sorting preserves relative order when compare returns 0, whereas positional reversal also flips tied elements.

**Exercise 6:** When two distinct objects have the same score, will a `TreeSet` comparing only `score` retain both? Likely **no**; a comparator returning 0 makes them equivalent to `TreeSet`. Add a unique key if both must be kept.

**Exercise 7:** Why avoid `(a,b)->b-a`? Because integer overflow can break comparator correctness; use `Integer.compare(b,a)` or a reversed primitive comparator.

## 16. Authoritative references still applicable

- [Oracle Java SE 26 — Comparator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Comparator.html): `reversed`, `reverseOrder`, `thenComparing`, `comparingInt`, `nullsFirst`/`nullsLast`, and the `compare` contract.
- [Oracle Java SE 26 — List](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html): `sort` is a stable sort.
- [Oracle Java SE 26 — Stream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): `sorted`, ordered/unordered, and stability.
- [Oracle Java SE 26 — PriorityQueue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/PriorityQueue.html): effect of comparator on priority.
- [Oracle Java SE 8 — Comparator](https://docs.oracle.com/javase/8/docs/api/java/util/Comparator.html): verifying the APIs available since Java 8.

**Conclusion:** `reversed()` always applies to **the Comparator receiving that method call**. If the comparator already combines A+B+C, reversing it reverses all of A+B+C. To reverse only B, write `A.thenComparing(B.reversed()).thenComparing(C)`. Pay special attention to `nullsLast`, tie-breakers, and numeric comparison consistency.
