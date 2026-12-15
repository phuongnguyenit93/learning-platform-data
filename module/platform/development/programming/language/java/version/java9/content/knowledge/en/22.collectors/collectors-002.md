# Distinguishing Filtering Before groupingBy from Filtering Inside Groups

When using the Stream API to group data, where you place the filter condition can change the structure of the result. Filtering a stream before calling `groupingBy` can completely remove a group if none of its elements satisfy the condition. Using the `filtering` collector inside `groupingBy` keeps the group key created from the source data, while the downstream collector receives only the elements that satisfy the condition.

`Collectors.filtering` was added in Java 9. It is useful when you want to retain groups that appeared in the source, even when a group has no elements passing the filter condition.

## 1. Two Places to Put the Filter Condition

Suppose you have a list of orders. Each order belongs to a department and has an approved or unapproved status. The requirement is to group products by department, taking only approved orders.

**Filtering before grouping**

```java
orders.stream()
        .filter(Order::approved)
        .collect(groupingBy(Order::department));
```

`filter` runs on the entire stream first. Only approved orders reach `groupingBy`. If a department has no approved orders, none of its elements reach the grouping step, so that department's key does not appear in the resulting Map.

**Filtering inside each group**

```java
orders.stream()
        .collect(groupingBy(
                Order::department,
                filtering(Order::approved, toList())
        ));
```

Here `groupingBy` classifies each order by department first. Because the `filtering` collector is in the downstream position, it only decides which orders are passed to each group's `toList` collector. If a department had orders in the source but none were approved, the Map still contains that department's key with an empty list as its value.

## 2. Complete Runnable Example

The example uses a `record` to represent an order. `record` has been available since Java 16; `Collectors.filtering` has been available since Java 9. You can compile the example with JDK 17 or later.

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static java.util.stream.Collectors.counting;
import static java.util.stream.Collectors.filtering;
import static java.util.stream.Collectors.groupingBy;
import static java.util.stream.Collectors.mapping;
import static java.util.stream.Collectors.toList;

public class Main {
    record Order(String department, String item, boolean approved) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("North", "Keyboard", true),
                new Order("North", "Mouse", false),
                new Order("South", "Monitor", false),
                new Order("East", "Laptop", true),
                new Order("East", "Dock", false)
        );

        Map<String, List<String>> filteredBeforeGrouping = orders.stream()
                .filter(Order::approved)
                .collect(groupingBy(
                        Order::department,
                        LinkedHashMap::new,
                        mapping(Order::item, toList())
                ));

        Map<String, List<String>> filteredInsideGroup = orders.stream()
                .collect(groupingBy(
                        Order::department,
                        LinkedHashMap::new,
                        filtering(
                                Order::approved,
                                mapping(Order::item, toList())
                        )
                ));

        Map<String, Long> approvedCountByDepartment = orders.stream()
                .collect(groupingBy(
                        Order::department,
                        LinkedHashMap::new,
                        filtering(Order::approved, counting())
                ));

        System.out.println("Filter before groupingBy: " + filteredBeforeGrouping);
        System.out.println("filtering inside group: " + filteredInsideGroup);
        System.out.println("Approved orders by group: " + approvedCountByDepartment);
        System.out.println("Has South key in approach 1: "
                + filteredBeforeGrouping.containsKey("South"));
        System.out.println("Has South key in approach 2: "
                + filteredInsideGroup.containsKey("South"));
        System.out.println("South group empty in approach 2: "
                + filteredInsideGroup.get("South").isEmpty());
    }
}
```

Save as `Main.java` and run:

```bash
javac --release 17 Main.java
java Main
```

Stdout output:

```text
Filter before groupingBy: {North=[Keyboard], East=[Laptop]}
filtering inside group: {North=[Keyboard], South=[], East=[Laptop]}
Approved orders by group: {North=1, South=0, East=1}
Has South key in approach 1: false
Has South key in approach 2: true
South group empty in approach 2: true
```

In the source data:

- North has one approved order (Keyboard) and one unapproved order (Mouse).
- South has only one unapproved order (Monitor).
- East has one approved order (Laptop) and one unapproved order (Dock).

The results show:

1. Filtering before grouping removes the South order before `groupingBy` receives the data. Therefore, the `South` key is not created.
2. Filtering inside the group still lets `groupingBy` receive the South order and create the corresponding group. The `filtering` collector excludes Monitor from the downstream `toList`, so the group's value is `[]`.
3. When the downstream collector is `counting()`, the South group is still present with a value of `0`. This is useful when generating count reports by group.

The example passes `LinkedHashMap::new` as the map factory so that key order in the output stays deterministic according to first appearance in the data. If you use the simpler `groupingBy(classifier, downstream)` overload, you should not rely on the iteration order of keys in the resulting Map.

## 3. Understanding the Role of Downstream filtering

`groupingBy` takes a classifier to determine the key for each element and a downstream collector to accumulate the elements within each group.

General form:

```java
groupingBy(classifier, downstream)
```

`filtering` creates a downstream collector responsible for checking a predicate before forwarding elements to the next collector:

```java
filtering(predicate, downstream)
```

When combined:

```java
groupingBy(classifier, filtering(predicate, downstream))
```

logically, the processing flow is:

1. Receive an element from the source stream.
2. Run the classifier to determine the element's group.
3. Pass the element to the corresponding group's downstream collector.
4. `filtering` tests the predicate.
5. If the predicate is true, forward the element to the next collector; if false, do not accumulate that element.

Because the group's collector is created from grouping the source elements, the group can still exist even when `filtering` forwards no elements to the final collector.

This differs from `stream.filter` earlier in the pipeline: elements dropped there never reach `groupingBy` and cannot create a key for the group.

## 4. Comparing Results Across Scenarios

| Group situation in source | Filtering before `groupingBy` | Downstream `filtering` |
|---|---|---|
| Has matching elements | Group appears with matching elements | Group appears with matching elements |
| Has source elements, but none match | Group does not appear | Group appears; value depends on downstream, e.g., empty list or count of 0 |
| No elements for that key in source | Group does not appear | Group also does not appear |
| All source elements are rejected | Map may be empty | Map is also empty if the source produces no groups |

One point to distinguish: downstream `filtering` only keeps keys created by the classifier from at least one source element. It does not create groups that never appeared in the source.

For example, if a report must always include all departments North, South, East, and West even when the source has no orders for West, neither approach above is enough. You need a canonical list of groups or a department catalog data source, then initialize results for those groups and populate the corresponding aggregated results.

## 5. Combining filtering with Multiple Downstream Collectors

`filtering` is not limited to `toList`. It can wrap another downstream collector to compute results over the matching elements within each group.

**Counting matching elements**

```java
Map<String, Long> approvedCounts = orders.stream()
        .collect(groupingBy(
                Order::department,
                filtering(Order::approved, counting())
        ));
```

Each group gets the count of approved orders. A group that appeared in the source but has no approved orders will have a value of `0L`.

**Transforming data then collecting into a list**

```java
Map<String, List<String>> approvedItems = orders.stream()
        .collect(groupingBy(
                Order::department,
                filtering(
                        Order::approved,
                        mapping(Order::item, toList())
                )
        ));
```

`filtering` decides which orders are kept. `mapping` transforms an order into its item name. `toList` collects the item names into the group's list.

**Summing by group**

If `Order` also has an `amount` property, `filtering` can be combined with `summingInt`:

```java
Map<String, Integer> approvedTotals = orders.stream()
        .collect(groupingBy(
                Order::department,
                filtering(
                        Order::approved,
                        summingInt(Order::amount)
                )
        ));
```

This is a pipeline fragment using the same `orders` source from the previous example and assuming the `Order` record has an `amount()` accessor. A group with no approved orders can still have its key and a sum of `0`. Similarly, you can use `averagingInt`, `maxBy`, `minBy`, or a custom collector suited to the target result type.

When nesting collectors, read from the outside in: `groupingBy` determines the group; `filtering` decides which elements are forwarded; the innermost collector performs the final aggregation.

## 6. Choosing Where to Place the Filter Based on Business Requirements

Use filtering before `groupingBy` when you only want to report groups that have at least one element passing the condition. For example: a list of departments with approved orders, or statistics only for customers with valid transactions.

Use `filtering` inside `groupingBy` when you want to preserve groups that have source data even though they may have no elements meeting the condition. For example: a report of every department that had orders, along with the number of approved orders; a department with no approved orders yet must still be shown with a count of 0.

You can decide using these questions:

- Is the result allowed to omit a group if the group has no elements meeting the condition? If yes, filtering beforehand may be appropriate.
- Do you need to keep group keys that appeared in the source and represent groups without results as an empty list or 0? Use downstream `filtering`.
- Do you also need to display groups that never appeared in the source? You must supplement from a group catalog or canonical source; `filtering` does not solve this.

## 7. Common Mistakes

- **Thinking the two approaches only differ in where the code is written:** they can produce Maps with different key sets, directly affecting reports and subsequent processing.
- **Using `filter` beforehand while still expecting empty groups to remain:** rejected elements never reach `groupingBy`. Use downstream `filtering` if you need to keep keys that appeared.
- **Assuming downstream `filtering` creates all possible groups:** it only keeps groups with at least one source element classified into that key.
- **Placing `filtering` outside `groupingBy`:** `filtering` is a collector used inside `collect`; the stream filtering operation earlier in the pipeline is `filter`.
- **Confusing an empty list with a missing key:** check `containsKey` to distinguish between a group absent from the Map and a group present in the Map with no matching elements.
- **Forgetting to choose an appropriate downstream collector:** `filtering(predicate, toList())` yields an empty list when no elements match; `filtering(predicate, counting())` yields 0.
- **Relying on the default Map key order:** if the output needs a deterministic order, specify a map factory such as `LinkedHashMap::new` or sort explicitly when presenting the results.

## 8. Checklist When Designing a Grouping Pipeline

- Does the condition apply to the entire stream before grouping, or independently within each group?
- Does a group with no matching elements still need to appear?
- Does a group that never had elements in the source need to appear?
- Should the downstream collector return a list, count, sum, average, or another structure?
- Are there requirements on key order or element order in the result?
- Do the predicate and classifier avoid side effects so the pipeline behaves reliably?

Both `filter` and `Collectors.filtering` filter elements by a predicate, but their placement determines how groups are created. Filtering before `groupingBy` only groups the elements remaining after filtering; using downstream `filtering` preserves groups that appeared in the source even when no elements pass the condition. Choosing the right approach ensures the aggregated result accurately reflects the business requirements.