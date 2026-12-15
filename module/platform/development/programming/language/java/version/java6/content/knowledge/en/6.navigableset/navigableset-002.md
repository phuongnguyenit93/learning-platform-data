# lower, floor, ceiling, and higher in NavigableSet

## 1. Problem: Finding Elements Near a Target

Suppose the available price tiers are `10, 20, 30, 40`. A user provides a target x. We may need:

- The tier immediately before x, not accepting equality with x.
- The largest tier still not exceeding x.
- The smallest tier reaching at least x.
- The tier immediately after x, not accepting equality with x.

A regular `Set` answers "is this element present?" well. `NavigableSet<E>` additionally models ordering relationships to answer questions near a target via `lower`, `floor`, `ceiling`, and `higher`. `TreeSet<E>` is a commonly used implementation when you need to both keep unique values and query by order.

The key is separating two decisions: **which side of x to search** and **whether to accept an element equal to x**.

## 2. The Four Contracts and How to Remember Them

In this section, assume the set uses ascending natural order. For result y:

| Method | Condition | Selected element |
| --- | --- | --- |
| `lower(x)` | `y < x` | Greatest element strictly less than x |
| `floor(x)` | `y <= x` | Greatest element not exceeding x |
| `ceiling(x)` | `y >= x` | Smallest element not less than x |
| `higher(x)` | `y > x` | Smallest element strictly greater than x |

All four return an **element of type E**, or `null` if no element satisfies the condition. They do not return indices and do not require x to be in the set. This is the current contract of [NavigableSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableSet.html).

How to remember:

- `lower` and `higher` are **strict** on both sides, skipping an element equal to the target.
- `floor` and `ceiling` **allow equality**.
- "Floor" picks from below; "ceiling" picks from above, according to the ordering the set uses.

These names are not floating-point rounding operations like `Math.floor` or `Math.ceil`. The set can hold integers, strings, dates/times, or business objects; the result must always be an actual element present in the set.

### 2.1. When x is in the set

With `[10, 20, 30, 40]` and `x = 20`:

```text
lower(20)   -> 10
floor(20)   -> 20
ceiling(20) -> 20
higher(20)  -> 30
```

The middle two methods accept 20. The other two must move past 20 to find the neighbor on the respective side.

### 2.2. When x lies between two elements

With the same set and `x = 25`:

```text
lower(25)   -> 20
floor(25)   -> 20
ceiling(25) -> 30
higher(25)  -> 30
```

Because there is no element equal to 25, "allowing equality" makes no difference. This often leads learners to think the two method pairs are identical; testing with a target present in the set makes the difference clear immediately.

### 2.3. When x lies outside the data range

| x | lower(x) | floor(x) | ceiling(x) | higher(x) |
| --- | --- | --- | --- | --- |
| 5 | null | null | 10 | 10 |
| 10 | null | 10 | 10 | 20 |
| 40 | 30 | 40 | 40 | null |
| 45 | 40 | 40 | null | null |

Having no matching element is a normal result, not a data structure error. For an empty set and a valid target, all four results are `null`.

## 3. "Less Than" and "Equal" Are Determined by the Set's Order

### 3.1. Natural ordering or Comparator

`NavigableSet` does not necessarily sort by ascending numeric value. It uses the natural ordering of elements or a configured `Comparator`.

If we call the set's comparison function c, the general contract is:

| Method | Condition for candidate y and target x |
| --- | --- |
| `lower(x)` | `c.compare(y, x) < 0`, picks the last element before x |
| `floor(x)` | `c.compare(y, x) <= 0`, picks the last element not after x |
| `ceiling(x)` | `c.compare(y, x) >= 0`, picks the first element not before x |
| `higher(x)` | `c.compare(y, x) > 0`, picks the first element after x |

"First" and "last" here are both according to the set's order. For ascending integers, that aligns with smaller/larger value intuition; for reversed order or multi-field keys, you must re-read the comparison condition.

Do not implement a comparator with subtraction like `a - b` for integers that can be large: subtraction can overflow and corrupt the ordering. Use `Integer.compare`, `Long.compare`, `Comparator.comparingInt`, or `comparingLong` depending on the data.

### 3.2. descendingSet reverses navigation semantics too

With the ascending set `[10, 20, 30, 40]`, the descending view is `[40, 30, 20, 10]`.

On this view:

```text
descending.lower(20)   -> 30
descending.floor(20)   -> 20
descending.ceiling(20) -> 20
descending.higher(20)  -> 10
```

In descending order, 30 comes before 20, and 10 comes after 20. Therefore `lower` no longer means "smaller number".

Useful equivalence relationships for original set `s` and `d = s.descendingSet()`:

```text
d.lower(x)   corresponds to s.higher(x)
d.floor(x)   corresponds to s.ceiling(x)
d.ceiling(x) corresponds to s.floor(x)
d.higher(x)  corresponds to s.lower(x)
```

`descendingSet()` is a view linked to the backing set. Simply calling queries on it does not reverse or modify data in the backing set. If you add/remove through a view that supports mutation, the backing set is also affected.

### 3.3. Equal by comparator is not necessarily equals

Suppose a price object has two fields `amount` and `label`, but the comparator only inspects `amount`. Two objects `Price(200, "standard")` and `Price(200, "lookup")` compare equal according to the comparator.

When the set currently holds the first object:

- `floor(lookup)` and `ceiling(lookup)` return the **stored object** with price 200.
- `lower(lookup)` skips all positions comparing equal to 200.
- `higher(lookup)` also moves to a position other than 200.
- Adding another object with the same amount may return `false`, even if the label differs.

The complete example below intentionally illustrates this point. `record Price` defaults `equals` to compare both fields, so a comparator based solely on amount is inconsistent with `equals`. Navigation behavior remains deterministic, but such a design does not fully obey the general `Set` contract.

In real data, choose a consistent model: if the primary elements are price tiers, use `NavigableSet<Long>`; if each price tier has associated data, consider `NavigableMap<Long, Price>`; if multiple objects with the same price must all exist in the set, an additional tie-breaking key is needed. When adding a tie-breaking field to the comparator, search boundaries become boundaries of the **entire key**, no longer just the price. Ordering, uniqueness, and `equals` characteristics are described in the [TreeSet API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html).

Do not directly mutate a field participating in sorting on an element currently inside a `TreeSet`. The set does not automatically reposition the element after the field changes, causing both lookups and neighbor queries to fail. Use immutable keys or remove the element under its old state and re-insert the new version.

## 4. Handling null Results Properly

The following snippet has a bug risk:

```java
// Illustrative snippet: values currently holds 10, 20, 30, 40.
int next = values.higher(40); // Auto-unboxing null -> NullPointerException.
```

`higher` returns `Integer`, while the receiving variable is `int`. The error occurs during unboxing, not because the navigation method throws a "not found" exception.

Keep the object type and check first:

```java
// Illustrative snippet, in a context with variable values.
Integer next = values.higher(40);
if (next == null) {
    System.out.println("Khong co muc tiep theo");
} else {
    System.out.println(next);
}
```

Do not arbitrarily replace `null` with 0, -1, or a "sentinel" value if that value is also valid in the data domain. Choosing the fallback belongs to business logic.

In this lesson, none of the sets contain `null` elements, so a `null` result unambiguously means no candidate exists. The `NavigableSet` contract in general allows implementations with different null policies; if an implementation permits null elements, navigation results can become ambiguous. With `TreeSet` in natural order, do not use null as an element or search target. Queried objects must also be compatible with the set's comparison; using an incomparable type can cause `ClassCastException`.

## 5. Bounded Views Only Search Within Their Region

Suppose:

```java
// Illustrative snippet with values = [10, 20, 30, 40].
NavigableSet<Integer> window = values.subSet(20, true, 40, false);
```

`window` holds `[20, 30]`: includes endpoint 20, excludes endpoint 40.

```text
window.ceiling(35) -> null
values.ceiling(35) -> 40
```

40 exists in the backing set but does not belong to the view. Navigation methods do not "escape" the bounds to fetch it.

This is useful when picking elements within a valid range, such as a time slot or filtered price range. If business logic wants to search the entire set, call on the backing set. If searching within a bounded range, `null` must be interpreted as "no candidate within the range".

Linked views are not independent snapshots. When the backing set changes, query results on the view can change accordingly. Merely reading a result also does not reserve or lock that element for the next processing step.

## 6. Complete Program to Verify Behavior

Save as **NavigableBoundaries.java**. The program runs on Java 17 or later, printing all cases: present target, absent target, out-of-bounds, descending order, bounded view, and object comparison.

```java
import java.util.Comparator;
import java.util.List;
import java.util.NavigableSet;
import java.util.TreeSet;

public class NavigableBoundaries {
    record Price(long amount, String label) { }

    static void printRow(NavigableSet<Integer> set, int target) {
        System.out.printf("%d | %s | %s | %s | %s%n",
                target, set.lower(target), set.floor(target),
                set.ceiling(target), set.higher(target));
    }

    public static void main(String[] args) {
        NavigableSet<Integer> values =
                new TreeSet<>(List.of(10, 20, 30, 40));
        System.out.println("Ascending: " + values);
        System.out.println("x | lower | floor | ceiling | higher");
        for (int target : new int[]{5, 10, 20, 25, 40, 45}) {
            printRow(values, target);
        }

        System.out.println("Descending: " + values.descendingSet());
        printRow(values.descendingSet(), 20);
        printRow(values.descendingSet(), 25);
        System.out.println("Unchanged: " + values);

        Integer next = values.higher(40);
        System.out.println("Next after 40: " +
                (next == null ? "none" : next));

        NavigableSet<Integer> window = values.subSet(20, true, 40, false);
        System.out.println("Window: " + window);
        System.out.println("Window ceiling(35): " + window.ceiling(35));
        System.out.println("Full ceiling(35): " + values.ceiling(35));

        NavigableSet<Price> prices =
                new TreeSet<>(Comparator.comparingLong(Price::amount));
        prices.add(new Price(100, "basic"));
        prices.add(new Price(200, "standard"));
        prices.add(new Price(300, "premium"));
        Price lookup = new Price(200, "lookup");
        System.out.println("Object floor: " + prices.floor(lookup));
        System.out.println("Object ceiling: " + prices.ceiling(lookup));
        System.out.println("Object lower: " + prices.lower(lookup));
        System.out.println("Object higher: " + prices.higher(lookup));
        System.out.println("Duplicate amount added: " +
                prices.add(new Price(200, "alternative")));
        System.out.println("Object count: " + prices.size());

        NavigableSet<Integer> empty = new TreeSet<>();
        System.out.printf("Empty: %s, %s, %s, %s%n",
                empty.lower(20), empty.floor(20),
                empty.ceiling(20), empty.higher(20));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 NavigableBoundaries.java
java NavigableBoundaries
```

Standard output:

```text
Ascending: [10, 20, 30, 40]
x | lower | floor | ceiling | higher
5 | null | null | 10 | 10
10 | null | 10 | 10 | 20
20 | 10 | 20 | 20 | 30
25 | 20 | 20 | 30 | 30
40 | 30 | 40 | 40 | null
45 | 40 | 40 | null | null
Descending: [40, 30, 20, 10]
20 | 30 | 20 | 20 | 10
25 | 30 | 30 | 20 | 20
Unchanged: [10, 20, 30, 40]
Next after 40: none
Window: [20, 30]
Window ceiling(35): null
Full ceiling(35): 40
Object floor: Price[amount=200, label=standard]
Object ceiling: Price[amount=200, label=standard]
Object lower: Price[amount=100, label=basic]
Object higher: Price[amount=300, label=premium]
Duplicate amount added: false
Object count: 3
Empty: null, null, null, null
```

The `Unchanged` line shows that the previous queries did not remove elements. The four methods being studied only search; operations like `pollFirst` and `pollLast` retrieve and then remove elements.

## 7. Choosing the Right Method for Business Requirements

The scenarios below assume ascending order.

### 7.1. Effective-from threshold: floor

If configuration thresholds are 0, 100, and 500, where the configuration at each threshold applies from that threshold up to just before the next threshold, then value 320 uses threshold `floor(320) = 100`.

Using `lower` at exact threshold 100 would pick the preceding threshold and misapply the "effective from 100" rule. You must clearly decide whether the endpoint itself is accepted before writing code.

If no threshold is less than or equal to the input, define the behavior: use a default, reject, or require configuration. Do not let a null unboxing error make the business decision for you.

### 7.2. Finding the minimum sufficient tier: ceiling

Supported capacities are 128, 256, 512. Demand 200 picks `ceiling(200) = 256`. Exact demand 256 still picks 256, without needing to jump to tier 512.

Using `higher` skips the option equal to demand and can unnecessarily increase cost. If demand exceeds 512, `null` means no tier satisfies it.

### 7.3. Moving to the next or previous element: higher/lower

A screen needing a "page with next ID" button after the currently viewed ID uses `higher(currentId)`; a button to return to the previous ID uses `lower(currentId)`.

If you use `ceiling(currentId)` on an ID still in the set, the result is the current ID itself. In a loop, this can prevent the program from advancing.

The four methods do not store traversal history. For an unchanged set and the same x, calling `higher(x)` multiple times always gives the same result; to continue advancing, you must update the target to the result just received.

### 7.4. "Nearest" by distance requires additional rules

`floor` and `ceiling` only provide candidates on the two sides. Neither method automatically compares absolute distances to find the element closest to x.

Example set `[10, 100]`, target 90:

```text
floor(90)   -> 10, distance 80
ceiling(90) -> 100, distance 10
```

To choose the closest by numeric value, you must check both sides, handle a missing side, and define how to resolve equal distances. For `Integer`, cast to `long` before subtraction to avoid overflow. For strings or a business comparator, a meaningful notion of distance may not exist.

## 8. Search Mechanism and Performance Limits

You can picture `TreeSet` searching along an ordered search tree and keeping the best candidate encountered so far. For example, finding `floor(x)`:

- If a node equal to x by the comparator is encountered, we already have the result.
- If a node is less than x, it is a candidate; try going toward the larger side to find a closer candidate.
- If a node is greater than x, we must search on the smaller side.
- When unable to go further, return the held candidate or `null`.

That is a way to explain the algorithm, not an implication that users need to directly access internal `TreeSet` nodes.

With `TreeSet` based on a balanced tree, navigation queries follow the tree height, costing O(log n) comparisons. If the comparator processes long strings or expensive logic, actual cost also depends on each comparison. `NavigableSet` is a behavioral interface; do not infer that every implementation has the same complexity.

Building an entire `TreeSet` from data just to ask one query can cost more than scanning the data once. An ordered structure pays off when data must be maintained and queried repeatedly. When iterating sequentially over the entire unchanged set, an iterator is usually more reasonable than repeatedly calling `higher` for each element; n lookups can become O(n log n).

`TreeSet` is not automatically synchronized for multi-threaded access. In particular, the sequence "find candidate then process/remove candidate" takes multiple steps; the found result is not guaranteed to remain there if another thread modifies the set. An appropriate ownership/synchronization mechanism is needed when correctness depends on the whole sequence of operations.

## 9. Common Mistakes

| Misconception | How to recognize and fix |
| --- | --- |
| `lower` also accepts equality | Test with a target present in the set; use `floor` if accepting equality |
| `higher` is the same as `ceiling` | With an existing target, `higher` must advance further |
| No result throws an exception | Keep type E and check for `null` |
| Result is a position/index | Result is an actual element in the set |
| x must be in the set | Test with a target between two elements |
| `lower` is always the smaller number | Check against the comparator and descending view |
| floor/ceiling use `equals` for equality | Check the condition where comparator returns 0 |
| Queries automatically remove elements | Inspect the set before/after; distinguish from `poll` operations |
| View results can exceed bounds | Queries only consider elements belonging to the view |
| "Adjacent to target" means "nearest by distance" | Fetch both candidates then apply the distance rule |

## 10. Self-Check Exercises

1. With `[2, 6, 9]`, predict all four results for x equal to 1, 2, 5, 6, and 10. Specifically, x = 6 must give `2, 6, 6, 9` in the order lower, floor, ceiling, higher.
2. Switch to `descendingSet()` and check x = 6. The result must be `9, 6, 6, 2`; explain via the comparator instead of memorizing values.
3. Write a function to select the smallest capacity meeting demand from `[128, 256, 512]`. Demand 256 selects 256; demand 513 must clearly indicate no option exists.
4. With `[10, 20, 30, 40]`, create a view accepting only `[20, 40)`. Explain why `floor(100)` on the view returns 30 while on the backing set it returns 40.
5. Write a function to find the integer closest to a target. Test empty set, single element, equidistant sides, and values near `Integer.MIN_VALUE`/`Integer.MAX_VALUE`. State the rule clearly when two candidates are equidistant.

Before every query, determine the set's ordering, the side to search, whether equality is accepted, and the behavior when no candidate exists. These four decisions suffice to choose correctly among `lower`, `floor`, `ceiling`, and `higher`.
