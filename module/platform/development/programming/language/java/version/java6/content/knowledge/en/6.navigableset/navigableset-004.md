# subSet, headSet, tailSet, and Boundary Inclusion Flags

## 1. Obtaining a Range According to NavigableSet Order

`NavigableSet<E>` maintains elements in natural order or according to a `Comparator`. When you only need to work with a segment of the set, the following three methods directly express the required range:

- `subSet`: the portion between two bounds.
- `headSet`: the portion before a bound.
- `tailSet`: the portion after a bound.

For example, an ordered set of codes `[20, 40, 60, 80, 100]`. To view codes from 40 to 80, you must clearly decide: **include 40 or not, include 80 or not?** The two boolean flags in the `NavigableSet` overloads answer those exact two questions.

The result is a **range view** of the backing set. Understanding both boundary conditions and data sharing is essential before adding, removing, or passing the result elsewhere. These APIs are still used in current Java; see [NavigableSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableSet.html).

## 2. Signatures and How to Read Each Argument

```java
NavigableSet<E> subSet(E fromElement, boolean fromInclusive,
                       E toElement, boolean toInclusive);

NavigableSet<E> headSet(E toElement, boolean inclusive);

NavigableSet<E> tailSet(E fromElement, boolean inclusive);
```

These are API illustration signatures, not a standalone program.

`true` means **allow an element equal to the bound to belong to the range**; `false` means **exclude the point equal to the bound**. It does not mean reversing order or starting/stopping filtering.

With natural integer ordering:

| Call | Condition for element x |
| --- | --- |
| `subSet(a, true, b, true)` | `a <= x && x <= b` |
| `subSet(a, true, b, false)` | `a <= x && x < b` |
| `subSet(a, false, b, true)` | `a < x && x <= b` |
| `subSet(a, false, b, false)` | `a < x && x < b` |
| `headSet(b, true)` | `x <= b` |
| `headSet(b, false)` | `x < b` |
| `tailSet(a, true)` | `x >= a` |
| `tailSet(a, false)` | `x > a` |

Brackets `[` or `]` indicate inclusive bounds; parentheses `(` or `)` indicate exclusive bounds. For example, `[40, 80)` corresponds to `subSet(40, true, 80, false)`.

These conditions must be interpreted according to the comparator if the set uses a custom ordering. Contracts and parameter meanings are described at [NavigableSet.subSet/headSet/tailSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableSet.html).

### Bounds do not need to exist in the set

With data `[20, 40, 60, 80, 100]`, `subSet(25, true, 75, true)` returns `[40, 60]`. Bounds specify range conditions; they do not require 25 or 75 to already exist.

The `true` flag also does not automatically insert a missing boundary value. If you need to add a value, that is a separate mutating operation.

## 3. Which Convention Do the Flagless Overloads Use?

The overloads inherited from `SortedSet` remain valid and have fixed conventions:

| Short call | Equivalent |
| --- | --- |
| `subSet(a, b)` | `subSet(a, true, b, false)` |
| `headSet(b)` | `headSet(b, false)` |
| `tailSet(a)` | `tailSet(a, true)` |

Thus `subSet(a, b)` is the half-open interval `[a, b)`; `headSet` excludes the bound by default, while `tailSet` includes the bound by default. Do not memorize that all short overloads share the same default boolean value. See [SortedSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SortedSet.html).

On a `NavigableSet<E>` variable, the flagless overloads are declared to return `SortedSet<E>`. To keep navigation methods on the result at the call site, use the overloads with flags:

```java
// set is NavigableSet<Integer>.
NavigableSet<Integer> range = set.subSet(40, true, 80, false);
```

No cast is needed just to restore navigability.

## 4. Complete Example Running on Java 17+

Save file `NavigableSetRangeDemo.java`:

```java
import java.util.List;
import java.util.NavigableSet;
import java.util.SortedSet;
import java.util.TreeSet;

public class NavigableSetRangeDemo {
    private static void expectRangeError(String label, Runnable action) {
        try {
            action.run();
            throw new AssertionError(label + ": missing exception");
        } catch (IllegalArgumentException expected) {
            System.out.println(label + "=IllegalArgumentException");
        }
    }

    public static void main(String[] args) {
        NavigableSet<Integer> set =
                new TreeSet<>(List.of(20, 40, 60, 80, 100));

        System.out.println("[40,80]=" + set.subSet(40, true, 80, true));
        System.out.println("[40,80)=" + set.subSet(40, true, 80, false));
        System.out.println("(40,80]=" + set.subSet(40, false, 80, true));
        System.out.println("(40,80)=" + set.subSet(40, false, 80, false));
        System.out.println("<60=" + set.headSet(60, false));
        System.out.println("<=60=" + set.headSet(60, true));
        System.out.println(">60=" + set.tailSet(60, false));
        System.out.println(">=60=" + set.tailSet(60, true));
        System.out.println("[25,75]=" + set.subSet(25, true, 75, true));
        System.out.println("[40,40]=" + set.subSet(40, true, 40, true));
        System.out.println("[40,40)=" + set.subSet(40, true, 40, false));

        SortedSet<Integer> defaultRange = set.subSet(40, 80);
        System.out.println("default subset=" + defaultRange);
        System.out.println("default head=" + set.headSet(60));
        System.out.println("default tail=" + set.tailSet(60));

        NavigableSet<Integer> live = set.subSet(40, true, 80, false);
        live.add(50);
        System.out.println("base after view add=" + set);
        set.add(70);
        System.out.println("view after base add=" + live);
        System.out.println("remove outside view=" + live.remove(100));
        expectRangeError("add excluded upper", () -> live.add(80));
        expectRangeError("reversed bounds",
                () -> set.subSet(80, true, 40, true));
        expectRangeError("nested outside bounds",
                () -> live.subSet(20, true, 60, true));

        NavigableSet<Integer> copy = new TreeSet<>(live);
        live.clear();
        System.out.println("base after view clear=" + set);
        System.out.println("copy after view clear=" + copy);
        set.add(55);
        System.out.println("view after later add=" + live);

        NavigableSet<Integer> descending = set.descendingSet();
        System.out.println("descending=" + descending);
        System.out.println("descending [100,20)="
                + descending.subSet(100, true, 20, false));
        System.out.println("descending head(80,true)="
                + descending.headSet(80, true));
        System.out.println("descending tail(80,false)="
                + descending.tailSet(80, false));
    }
}
```

Compile and run with JDK 17 or newer:

```shell
javac -encoding UTF-8 NavigableSetRangeDemo.java
java NavigableSetRangeDemo
```

Exact output:

```text
[40,80]=[40, 60, 80]
[40,80)=[40, 60]
(40,80]=[60, 80]
(40,80)=[60]
<60=[20, 40]
<=60=[20, 40, 60]
>60=[80, 100]
>=60=[60, 80, 100]
[25,75]=[40, 60]
[40,40]=[40]
[40,40)=[]
default subset=[40, 60]
default head=[20, 40]
default tail=[60, 80, 100]
base after view add=[20, 40, 50, 60, 80, 100]
view after base add=[40, 50, 60, 70]
remove outside view=false
add excluded upper=IllegalArgumentException
reversed bounds=IllegalArgumentException
nested outside bounds=IllegalArgumentException
base after view clear=[20, 80, 100]
copy after view clear=[40, 50, 60, 70]
view after later add=[55]
descending=[100, 80, 55, 20]
descending [100,20)=[100, 80, 55]
descending head(80,true)=[100, 80]
descending tail(80,false)=[55, 20]
```

## 5. A Live View, Not a Copy

In the program:

```java
NavigableSet<Integer> live = set.subSet(40, true, 80, false);
```

`live` represents the interval `[40, 80)` over the same backing data as `set`.

- `live.add(50)` adds 50 to the backing set as well.
- `set.add(70)` makes 70 appear in the view because it falls within the range.
- `live.remove(100)` returns `false` in the `TreeSet` example: 100 is in the backing set, but outside the range visible to the view.
- `live.clear()` removes the elements belonging to the range from the backing set. It does not remove 20, 80, and 100.
- After clearing, `set.add(55)` causes `live` to contain 55 again. The view still retains the range `[40, 80)`.

This is a bidirectional data relationship, not an operation that re-runs a filter and saves old results. The data-sharing contract and insertion-range restrictions are confirmed at [TreeSet: range views](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeSet.html).

### When independent data is needed

The program creates a copy before clearing:

```java
NavigableSet<Integer> copy = new TreeSet<>(live);
```

The constructor taking `SortedSet` keeps the same ordering as the source. When `live.clear()` mutates the backing set, `copy` still holds `[40, 50, 60, 70]`. The copied set is structurally independent, though if elements are mutable objects, element references can still be shared. See [TreeSet constructor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/TreeSet.html).

This copy does not inherit the range constraint of `live`: it is a new `TreeSet` containing the copied elements. If you later add a value outside the old range that is valid under the comparator, the copied set does not reject it merely because it was once out of range.

## 6. Valid Ranges and Boundary Errors

### Adding at an excluded point does not just "not show up"

With `live = set.subSet(40, true, 80, false)`, 80 is an excluded upper bound. `live.add(80)` throws `IllegalArgumentException`. It does not silently add 80 to the backing set and hide it from the view.

Similarly, `live.add(30)` falls below the bound and is also invalid. Distinguish **adding through a bounded view** from adding directly to the backing set: `set.add(30)` can succeed, yet 30 does not appear in `live`.

### from must precede or equal to in set order

Under natural order, `subSet(80, true, 40, true)` throws `IllegalArgumentException`. Boolean flags cannot fix swapped bounds.

When taking a further sub-range from an already bounded view, you cannot widen beyond the parent range. For instance, `live.subSet(20, true, 60, true)` crosses below the lower bound 40 and fails. This is not an automatic intersection that discards the out-of-bounds part.

If a bound coincides with an excluded bound of the parent range, you must also check whether the flag asks to include that point. When nesting multiple ranges, write down the condition of each layer clearly rather than looking solely at the numeric values of the two bounds.

### Equal bounds

If both bounds are equal according to comparison:

- Both flags `true`: the range allows elements comparing equal to that bound. For a valid set, there is at most one representative.
- At least one flag `false`: the range is empty.

In the example, `subSet(40, true, 40, true)` is `[40]`; `subSet(40, true, 40, false)` is `[]`. If the backing set does not yet contain 40, even the closed range `[40, 40]` has no elements; it does not create 40 automatically.

Conditions on bounds, nested ranges, and exceptions are described at [NavigableSet.subSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableSet.html).

## 7. Reverse Comparator Changes How head and tail Are Understood

After the modifications in the example, the backing set is `[20, 55, 80, 100]`. The reverse view sees `[100, 80, 55, 20]`.

In this order:

- `subSet(100, true, 20, false)` goes from 100 up to before 20, yielding `[100, 80, 55]`.
- `headSet(80, true)` takes the portion before or equal to 80 in reverse order, yielding `[100, 80]`.
- `tailSet(80, false)` takes the portion after 80 in reverse order, yielding `[55, 20]`.

Do not mechanically apply the arithmetic condition `x < 80` to `headSet(80, false)` when the comparator is reversed. "Less than", "greater than", "before", and "after" in the API are all tied to the active order. See [NavigableSet.descendingSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/NavigableSet.html).

An easy self-check is to write out the set's iteration order first, then mark the two bounds along that order. On a reversed set, calling `subSet(20, true, 100, true)` has its bounds inverted according to the comparator, even though 20 is arithmetically smaller than 100.

## 8. Applying to Real-World Requirements

### Partitioning contiguous intervals

Half-open intervals `[a, b)` are useful when partitioning data into segments: `[0, 100)`, `[100, 200)`, `[200, 300)`. Value 100 belongs to the second segment and is not counted twice.

For dates, you can use `NavigableSet<LocalDate>` and take data from the start date up to before the end date using `subSet(start, true, end, false)`. Clarify whether the requirement means "through the end of the day" or "before the day" before picking flags.

### Deleting by range

When you intentionally want to delete data within a range, `set.subSet(...).clear()` expresses the goal directly. However, if you are only computing or displaying data, do not call `clear()` on the result assuming it is a temporary set.

### Bounds are not indices

`subSet(20, true, 80, false)` does not mean "elements from position 20 to position 79". Both bounds are **compared values**. `NavigableSet` does not provide indexed access like `List`.

## 9. Notes and How to Test

- Bounds must be comparable with the data under the comparator. An incompatible type or unsupported `null` bound can throw an exception; for example, `TreeSet` in natural order does not accept `null` as a bound.
- A `TreeSet` view introduces no new thread-safety mechanism. Do not mutate through the backing set while an iterator on the view is traversing and rely on luck.
- A method that accepts a view and removes elements can mutate the caller's data. When passing data across component boundaries, clearly specify whether mutating the original data is permitted.
- Do not assume all operations on a range have the same complexity or cost as reading a variable. Creating a view and iterating over all elements are two different kinds of work.

Test cases should cover: all four flag combinations; existing and non-existing bounds; equal bounds; a range containing no elements; adding inside/outside the range; mutating via the backing set; `clear()`; and a reverse comparator. For mutating operations, inspect both the view and the backing set, not just the return value.

## 10. Practice

1. With `[10, 20, 30, 40, 50]`, predict all four results of `subSet(20, ..., 40, ...)` before running.
2. Create two views `headSet(30, false)` and `tailSet(30, true)`. Show that 30 belongs only to the second view and the two ranges do not overlap.
3. Create `subSet(20, false, 40, false)`, add 25 through the view, then add 35 through the backing set. Compare data in both variables.
4. Copy the range via `new TreeSet<>(range)`, clear the original range, and confirm the copy still holds data. Try adding a value outside the old range to the copy and explain the result.
5. Switch to `descendingSet()`, rewrite the bounds so they are valid in reverse order, and predict the results of `headSet/tailSet` using iteration order.
