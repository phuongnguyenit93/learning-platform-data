# Ordered Sets and the Need to Find the Nearest Element

## 1. From "Whether It Exists" to "Where It Sits"

Suppose a system supports capacity tiers of 10, 20, 35, and 50 GB. A customer requests 26 GB. The question "is there a 26 tier?" only tells us it does not exist, without helping pick a suitable tier.

There are at least three different requirements:

- Want the largest tier **not exceeding** 26: pick 20.
- Want the smallest tier **providing at least** 26: pick 35.
- Want the tier with the **smallest arithmetic distance** to 26: compare 20 and 35, then pick 20.

This is why we need a set that maintains order and allows finding neighbors of a value. In Java, `NavigableSet<E>` expresses that capability. It extends `SortedSet<E>` with operations to find elements near a target according to the set's ordering. `TreeSet<E>` is a commonly used implementation.

This lesson builds the mental model first: **unique set → comparison rule → relative position → business selection rule**. The APIs used still apply in modern Java; the examples run on Java 17 and later.

## 2. An "Ordered Set" Consists of Two Conditions

### Set: does not keep multiple elements considered equal

If we need the available capacity tiers, adding tier 20 twice does not create two 20 tiers in a `TreeSet<Integer>`.

This fits "allowed values". However, if two different orders both have a price of 20, storing only prices in the set loses the order count information. In that case, a different data model or a distinguishing key per object is needed.

### Ordered: order is determined by comparison

`SortedSet` maintains the natural ordering of elements or the order provided by a `Comparator`. Iterating over the set follows that order. `SortedSet` does not mean preserving insertion order; "first" and "last" are tied to the comparison. See [SortedSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/SortedSet.html).

Example with integers and natural ordering:

```text
Insertion order: 35, 10, 50, 20
TreeSet iteration order: 10, 20, 35, 50
```

Do not interpret "ordered" as "indexed". The `NavigableSet` interface does not have `get(2)` to fetch the third element like `List`. Its strength lies in lookups by **value and ordering relationship**.

When looking at variable type names, you can trace their capabilities:

```text
Set
  -> holds non-duplicate elements
SortedSet
  -> adds ordering rules
NavigableSet
  -> adds neighbor lookups relative to a target
TreeSet
  -> a concrete implementation class
```

This is a capability hierarchy, not advice that every problem needs the class at the bottom of the diagram.

## 3. Determining "Nearest" from Which Side

For the ascending set `[10, 20, 35, 50]`, four methods express the condition precisely:

| Method | Meaning in ascending natural order | With target 26 | With target 20 |
| --- | --- | --- | --- |
| `lower(x)` | Greatest element strictly less than x | 20 | 10 |
| `floor(x)` | Greatest element less than or equal to x | 20 | 20 |
| `ceiling(x)` | Least element greater than or equal to x | 35 | 20 |
| `higher(x)` | Least element strictly greater than x | 35 | 35 |

If no element satisfies the condition, the result is `null`. These lookup operations are read-only and do not remove elements. See [NavigableSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableSet.html).

Distinguish two important pairs:

- `floor/ceiling` accept the target itself if the target is present in the set.
- `lower/higher` skip an element equal to the target, finding the element strictly before or after it.

Business examples:

- Spending cap 26: `floor(26)` finds the highest tier still within budget.
- Must meet at least 26 GB: `ceiling(26)` finds the closest sufficient tier from above.
- Find the next record after ID 20: `higher(20)` avoids returning ID 20 itself.

You can visualize the query position without requiring the target to exist in the set:

```text
10 -------- 20 ---- 26 ------ 35 -------- 50
            ^                 ^
         floor(26)        ceiling(26)
```

## 4. Nearest by Order Differs from Nearest by Distance

`NavigableSet` has no general `nearest(x)` method that returns the element with the smallest distance.

Reason: **order comparison does not define distance**. For product codes or strings, knowing A comes before B is not enough to say how far A is from B in business terms. `Comparator` defines before/after/equal relationships in the ordering; the magnitude of the integer returned by `compare` is not a distance. See [Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html).

For integers arranged in natural order, we can define distance ourselves as the absolute difference. Then only two candidates are needed:

1. `floor(x)`: candidate on the side not exceeding x.
2. `ceiling(x)`: candidate on the side not less than x.
3. If one side is missing, pick the remaining side.
4. If both exist, compare distances; on a tie, there must be a clear rule.

Why is it unnecessary to examine every element? Below x, every other element is no greater than `floor(x)`, so none can be closer to x by arithmetic distance. The same reasoning applies to `ceiling(x)` above.

This reasoning is for **ascending arithmetic order and arithmetic distance**. Do not apply it mechanically to orderings by string length, priority level, or an arbitrary `Comparator`.

## 5. Java Program: Finding Neighbors and Selecting the Nearest Tier

The program below specifies:

- Data consists of integers in a `TreeSet` with natural ordering.
- Distance is arithmetic difference.
- If two tiers are equidistant, pick the smaller tier.
- If the set is empty, there is no result.

Save file `NearestLevelDemo.java`:

```java
import java.util.List;
import java.util.NavigableSet;
import java.util.OptionalInt;
import java.util.TreeSet;

public class NearestLevelDemo {
    // Precondition: values uses natural ascending integer order.
    // Tie rule: prefer the smaller value.
    static OptionalInt nearest(NavigableSet<Integer> values, int target) {
        Integer below = values.floor(target);
        Integer above = values.ceiling(target);

        if (below == null && above == null) {
            return OptionalInt.empty();
        }
        if (below == null) {
            return OptionalInt.of(above);
        }
        if (above == null) {
            return OptionalInt.of(below);
        }

        long distanceBelow = (long) target - below;
        long distanceAbove = (long) above - target;
        return OptionalInt.of(
                distanceBelow <= distanceAbove ? below : above);
    }

    static String show(OptionalInt result) {
        return result.isPresent()
                ? Integer.toString(result.getAsInt())
                : "none";
    }

    public static void main(String[] args) {
        NavigableSet<Integer> levels =
                new TreeSet<>(List.of(35, 10, 50, 20));

        System.out.println("levels=" + levels);
        System.out.println("add.20=" + levels.add(20));
        System.out.println("contains.26=" + levels.contains(26));
        System.out.println("lower.20=" + levels.lower(20));
        System.out.println("floor.20=" + levels.floor(20));
        System.out.println("ceiling.20=" + levels.ceiling(20));
        System.out.println("higher.20=" + levels.higher(20));
        System.out.println("floor.26=" + levels.floor(26));
        System.out.println("ceiling.26=" + levels.ceiling(26));

        for (int target : new int[] {26, 30, 5, 60, 20}) {
            System.out.println("nearest." + target + "="
                    + show(nearest(levels, target)));
        }

        NavigableSet<Integer> tie =
                new TreeSet<>(List.of(10, 20));
        System.out.println("tie.15=" + show(nearest(tie, 15)));

        NavigableSet<Integer> empty = new TreeSet<>();
        System.out.println("empty="
                + show(nearest(empty, 26)));

        NavigableSet<Integer> extremes = new TreeSet<>(
                List.of(Integer.MIN_VALUE, Integer.MAX_VALUE));
        System.out.println("extreme.0="
                + show(nearest(extremes, 0)));

        levels.add(25);
        System.out.println("after.add.25=" + levels);
        System.out.println("nearest.26.after="
                + show(nearest(levels, 26)));
    }
}
```

Compile/run with JDK 17 or later:

```shell
javac --release 17 NearestLevelDemo.java
java NearestLevelDemo
```

Exact stdout:

```text
levels=[10, 20, 35, 50]
add.20=false
contains.26=false
lower.20=10
floor.20=20
ceiling.20=20
higher.20=35
floor.26=20
ceiling.26=35
nearest.26=20
nearest.30=35
nearest.5=10
nearest.60=50
nearest.20=20
tie.15=10
empty=none
extreme.0=2147483647
after.add.25=[10, 20, 25, 35, 50]
nearest.26.after=25
```

How to read the output:

- `contains(26)` only answers that the exact value 26 is absent. The two navigation calls still find 20 and 35.
- For 26, distance to 20 is 6, to 35 is 9; 20 is chosen.
- For 30, distance to 20 is 10, to 35 is 5; 35 is chosen.
- Target 5 is lower than all tiers, so only the upper candidate exists; target 60 is higher than all tiers, so only the lower candidate exists.
- Case 15 in `[10, 20]` verifies the tie-breaking rule: 10 is chosen.
- After adding 25, querying 26 returns 25 without needing to manually re-sort a list.

The `nearest` method accepts `NavigableSet<Integer>` to use the navigation contract, but the algorithm has a precondition on ordering. Callers must not pass a set with a different comparator and expect the same distance semantics.

## 6. Conditions Easily Overlooked

### A result may not exist

`floor` returns `null` if the target is smaller than all elements. `ceiling` returns `null` if the target is larger than all elements. An empty set leaves both with no result.

Do not assign the result directly into an `int` variable before checking: unboxing `null` throws `NullPointerException`. The example uses `Integer` for the two candidates and `OptionalInt` to represent the tier-selection function having no result.

With `TreeSet<Integer>` using natural ordering as in the program, do not add `null`. That way, `null` returned from a query unambiguously means no candidate exists.

### Avoiding overflow when computing distance

Two valid `int` values can have a difference exceeding the `int` range. You must cast to `long` **before subtracting**:

```java
long distance = (long) target - below; // Cast before subtraction.
```

Do not replace this with `(long) (target - below)`: the inner subtraction is already performed as `int`, so it can overflow before casting. Nor should you assume `Math.abs(target - value)` is safe for every pair of integers.

In the two-extremes example, 0 is 2,147,483,647 away from `Integer.MAX_VALUE` and 2,147,483,648 away from `Integer.MIN_VALUE`. Picking the maximum value is correct, not a tie.

### Comparator determines both ordering and duplicate identity in TreeSet

`TreeSet` uses comparison to recognize whether two elements are equivalent: if comparison returns 0, the second element is treated as already present. The ordering should be consistent with `equals` to properly satisfy the general `Set` contract. See [TreeSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html).

For example, comparing people only by age causes two people of the same age to be considered duplicates in that set. If the problem requires keeping both, you must design an additional distinguishing key and an appropriate equality definition, or choose a structure representing groups of people by age.

Similarly, do not mutate the field used for comparison of an object while it is still inside the tree. If that field must be updated, remove the object from the set first, modify it, and then re-add it so the order is established properly.

## 7. When Should You Choose NavigableSet?

`NavigableSet` is valuable when an application needs to answer many threshold/target-based queries while data is also being added or removed: price tiers near a budget, versions before/after a given version, or timestamps closest before/after a point in time.

With `TreeSet`, basic operations `add`, `remove`, and `contains` cost O(log n); it is backed by `TreeMap`. This is a property of the implementation class, not a complexity guarantee for every `NavigableSet` implementation. `TreeSet` is also not automatically synchronized for concurrent write access. See [TreeSet characteristics](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html).

Choose based on the actual question:

| Primary question | Structure direction |
| --- | --- |
| Only need to know if a value exists, no order needed | Consider `HashSet` |
| Need to preserve insertion order | Consider `LinkedHashSet` |
| Need to maintain unique values in order and find neighbors | `NavigableSet`, commonly `TreeSet` |
| Need to keep multiple occurrences of the same value | `List` or an appropriate counting/grouping model |
| Data is mostly fixed, need indexed access | Consider a sorted list/array and binary search |
| Need to retrieve additional info associated with a neighboring key | Consider `NavigableMap` |

There is no need to switch to a tree just for a single one-off query over a few elements. However, when the question "what is immediately before/after this target?" repeats and data changes, letting the structure maintain order avoids rescanning all data on every query.

## 8. Model Self-Check

Given the ascending natural-order set `[100, 150, 220]`:

1. For a maximum budget of 180, do you need `floor` or `ceiling`? What is the result?
2. For a capacity requirement of at least 180, which method is needed? What is the result?
3. Finding the tier immediately after 150, excluding 150 itself: which method should be used?
4. If you need the tier closest to 180 by distance, which two candidates must be compared?
5. Will two different products with the same price 150 both be kept if only prices are stored in `TreeSet<Integer>`?

Answer guide: (1) `floor(180)=150`; (2) `ceiling(180)=220`; (3) `higher(150)=220`; (4) compare 150 and 220, pick 150 because distance 30 is smaller than 40; (5) no, a set of prices cannot represent two distinct products.

Before using a neighbor-lookup operation, state all three things clearly: what ordering is in use, whether equality with the target is accepted, and if "nearest" is needed, how distance and tie-breaking are defined.
