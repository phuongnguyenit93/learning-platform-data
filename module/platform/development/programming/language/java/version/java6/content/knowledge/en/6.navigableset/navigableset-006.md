# TreeSet Implementing NavigableSet

## 1. From Business Requirements to Concrete Structure

Suppose an application stores allowed price tiers: 40, 10, 30, and 20. Each tier only needs to be kept once, yet the application must also find the tier just below a budget, the first tier meeting a requirement, or iterate from lowest to highest.

A set that only answers "does this value exist?" is not enough. We need three capabilities:

1. Do not store duplicate elements according to the comparison rule.
2. Maintain elements in a deterministic order.
3. Find neighboring elements or obtain a range according to that order.

`NavigableSet<E>` defines the contract providing these capabilities. `TreeSet<E>` is a concrete implementation class. A common declaration is:

```java
NavigableSet<Integer> prices = new TreeSet<>();
```

This is an illustrative declaration; it belongs inside a method and requires importing `java.util.NavigableSet` and `java.util.TreeSet`. Callers work with the navigation capabilities of the interface; the `TreeSet` instance handles storing and organizing the data.

This lesson explains the relationship **contract → implementation → comparison rule → observable behavior → selection criteria**. The APIs used still apply in modern Java; examples use Java 17+ syntax.

## 2. What Does the Interface Specify, and What Does the Class Decide?

You can view the capability hierarchy in a simplified diagram:

```text
Set
  -> SortedSet
      -> NavigableSet
          <- implemented by TreeSet
```

- `Set`: the set model.
- `SortedSet`: adds ordering to elements.
- `NavigableSet`: adds neighbor lookups, reverse iteration, and range extraction with explicit bounds.
- `TreeSet`: provides the data storage mechanism to perform those operations.

The `NavigableSet` interface does not require every implementation class to use the same algorithm or have the same concurrency characteristics. When you need to know operation costs, duplicate detection rules, and safe usage conditions, inspect the concrete class being instantiated.

According to the [TreeSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html) documentation, this class is backed by `TreeMap`, uses natural ordering or a supplied `Comparator`, and guarantees O(log n) for `add`, `remove`, and `contains`.

## 3. Why Does a Tree Structure Help Order-Based Lookups?

A simple mental model is that on each comparison against a value in the tree, the search decides whether to go before or after in the order. It does not scan every element to know which side the target lies on.

`TreeMap`, the foundation of `TreeSet`, uses a red-black tree, a kind of self-balancing search tree. Balancing prevents the tree from degenerating into a long chain when data is inserted in sorted order. See the implementation description of [TreeMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html).

The diagram below only illustrates ordering relationships, not the exact shape or node colors a given JDK version will produce:

```text
        30
       /  \
     20    40
    /
   10
```

In this example, searching for 25 goes toward the side smaller than 30, then toward the side larger than 20. Even though 25 does not exist, the search process has enough information to identify the two neighboring candidates 20 and 30.

Do not write code depending on a specific root node, tree rotation order, or node color. Programs should rely on the ordering contract and query results, leaving tree organization to the implementation class.

## 4. Two Ways to Define Order

### Natural ordering

`new TreeSet<Integer>()` uses `Integer`'s natural ordering: smaller numbers precede larger ones. Elements must support appropriate comparison.

For custom types, if no suitable natural ordering exists, supply a comparator instead of assuming Java knows which fields to sort by.

### Supplied Comparator

You can create a descending set of integers with:

```java
NavigableSet<Integer> descending =
        new TreeSet<>(Comparator.reverseOrder());
```

This illustrative snippet requires importing `java.util.Comparator`. Then 40 precedes 30. `first()` returns the element standing first by the comparator, not necessarily the arithmetically smallest number.

For objects, the comparator should express business order. For instance, sorting tasks by priority and then by ID. Using `Comparator.comparingInt` and `thenComparing` expresses each criterion cleanly instead of subtracting two numbers at risk of overflow.

A comparator must be consistent: before/after/equal relationships must satisfy the comparison contract. An ordering consistent with `equals` means comparison returns 0 if and only if two elements are equal by `equals`. See [Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html).

## 5. TreeSet Detects Duplicates Using Comparison

An easily overlooked point: `TreeSet` uses `compareTo` or `Comparator.compare` to decide whether two elements are considered the same set element.

- Result less than 0: first element comes before.
- Result greater than 0: first element comes after.
- Result equal to 0: the two elements are considered equivalent in `TreeSet`.

Therefore, a comparator that compares only priority will treat two tasks with different IDs but the same priority as duplicates. The second `add` returns `false`; the set does not keep both and does not use that call to replace the earlier object.

That can be a data-modeling bug. If distinct tasks must be preserved, you must design ordering and equality appropriately, or use a structure able to represent multiple tasks within the same priority group.

The [TreeSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html) documentation emphasizes that ordering should be consistent with `equals` to fully obey the `Set` contract. You cannot assume that merely overriding `hashCode` will allow two elements comparing to 0 to coexist in the tree.

## 6. Java Program: Observing Contracts Through TreeSet

The program below has two independent parts:

- Price tiers are `Integer`, using natural order.
- Tasks are `record Task`, with both priority and ID participating in value definition.

Save file `TreeSetNavigableDemo.java`:

```java
import java.util.Comparator;
import java.util.List;
import java.util.NavigableSet;
import java.util.TreeSet;

public class TreeSetNavigableDemo {
    record Task(int priority, String id) {}

    public static void main(String[] args) {
        NavigableSet<Integer> prices =
                new TreeSet<>(List.of(40, 10, 30, 20));

        System.out.println("prices=" + prices);
        System.out.println("add.20=" + prices.add(20));
        System.out.println("contains.25=" + prices.contains(25));
        System.out.println("floor.25=" + prices.floor(25));
        System.out.println("ceiling.25=" + prices.ceiling(25));
        System.out.println("lower.20=" + prices.lower(20));
        System.out.println("higher.20=" + prices.higher(20));
        System.out.println("first=" + prices.first());
        System.out.println("last=" + prices.last());
        System.out.println("range="
                + prices.subSet(20, true, 40, false));
        System.out.println("descending=" + prices.descendingSet());
        System.out.println("poll.first=" + prices.pollFirst());
        System.out.println("after.poll=" + prices);

        Comparator<Task> byPriority =
                Comparator.comparingInt(Task::priority);
        NavigableSet<Task> incomplete =
                new TreeSet<>(byPriority);
        incomplete.add(new Task(1, "A"));
        System.out.println("priority.only.add.B="
                + incomplete.add(new Task(1, "B")));
        System.out.println("priority.only.size="
                + incomplete.size());

        Comparator<Task> byPriorityAndId =
                byPriority.thenComparing(Task::id);
        NavigableSet<Task> tasks =
                new TreeSet<>(byPriorityAndId);
        tasks.add(new Task(2, "C"));
        tasks.add(new Task(1, "B"));
        tasks.add(new Task(1, "A"));
        System.out.println("task.ids="
                + tasks.stream().map(Task::id).toList());
        System.out.println("task.duplicate="
                + tasks.add(new Task(1, "A")));
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac --release 17 TreeSetNavigableDemo.java
java TreeSetNavigableDemo
```

Stdout:

```text
prices=[10, 20, 30, 40]
add.20=false
contains.25=false
floor.25=20
ceiling.25=30
lower.20=10
higher.20=30
first=10
last=40
range=[20, 30]
descending=[40, 30, 20, 10]
poll.first=10
after.poll=[20, 30, 40]
priority.only.add.B=false
priority.only.size=1
task.ids=[A, B, C]
task.duplicate=false
```

Self-check:

1. Traversal order differs from initial insertion order because the tree maintains comparison order.
2. Value 25 is absent, yet the tiers immediately below and above it are still found.
3. `subSet` includes 20 and 30 because 20 is inclusive and 40 is exclusive.
4. `pollFirst` both returns 10 and removes 10; the earlier `floor/ceiling` queries did not remove data.
5. The priority-only comparator loses the ability to keep both A and B.
6. The comparator by priority then ID keeps A and B while treating two `Task(1, "A")` instances as duplicates. With non-null IDs in the example, this order matches the two-component record equality.

## 7. Behaviors You Need to Know in Practical Use

### Neighbor queries may have no result

`lower`, `floor`, `ceiling`, and `higher` return `null` when no element satisfies the condition. `pollFirst/pollLast` also return `null` when empty. Meanwhile, `first/last` throw `NoSuchElementException` on an empty set. See [NavigableSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NavigableSet.html).

If using integers, capture navigation results in `Integer` and check before converting to `int`. Unboxing `null` does not produce a default value.

### Null rules depend on ordering

`TreeSet` with natural ordering does not accept `null`. A comparator designed for null might permit it, though then a null return from a navigation method becomes ambiguous.

For sets used for neighbor lookups, it is usually best to require non-null elements so "no result" is expressed unambiguously. Do not generalize that every `TreeSet` constructor and comparator handles null the same way.

### Mutating fields used in comparison can break tree invariants

If a task is already inside the tree and that object's priority is mutated, the tree is not notified to move it to a new position.

In the program, the record keeps its components immutable, avoiding that direct-mutation hazard. For mutable classes, remove the object from the tree before changing its comparison key and re-add it afterward. Changing a comparator based on external state can cause similar problems: the same two elements must not compare one way today and another way tomorrow within the same set.

### Views are not copies

`subSet`, `headSet`, `tailSet`, and `descendingSet` create views linked to the backing data. Removing elements via a view can remove from the backing set; adding via a bounded view must stay within the permitted range.

When an independent set is needed, make an intentional structural copy. If custom ordering matters, ensure the copy uses the right comparator; do not overlook the source type and constructor being selected.

## 8. Performance Characteristics and Suitable Scope

For n elements, `TreeSet`'s O(log n) guarantee for add/remove/contains rests on its tree organization and comparisons. If the comparator itself performs expensive work, real-world cost also reflects the comparator. O(log n) does not mean a fixed number of milliseconds.

Iterating and printing the entire set still requires processing each element. You cannot print n elements in constant time just because they sit in a tree. Nor is there `get(index)` access on this interface like a list.

Suitable scenarios:

- Maintaining unique price tiers and finding tiers just below/above a budget.
- Iterating sorted keys while frequently adding/removing.
- Working with value windows defined by bounds.
- Holding objects with well-designed ordering and duplicate-detection rules.

If you only need existence checks without order, consider `HashSet`. If insertion order must be preserved, consider `LinkedHashSet`. If multiple distinct elements can share the same key value, design an appropriate grouping or occurrence-counting model.

`TreeSet` is not automatically synchronized. If multiple threads access it concurrently and any thread mutates data, design a synchronization mechanism or choose a suitable concurrent implementation. Obtaining a view from the tree does not automatically make that data thread-safe either.

## 9. Comprehension Check Exercises

1. Why can a variable declared as `NavigableSet<Integer>` use an object created with `new TreeSet<>()`?
2. With `[10, 20, 30]`, what are `floor(25)` and `ceiling(25)`? Are any elements removed?
3. What happens to two tasks with different IDs but equal priority if the comparator only checks priority?
4. If both must be kept, besides "sorting nicely", what else must the comparator align with?
5. Why does a class with a mutable priority field require more caution than the record in the example?

Guide: (1) the class implements the interface contract; (2) 20 and 30, nothing removed; (3) the second addition is treated as a duplicate; (4) element identity rules and data equality; (5) mutating the comparison key while inside the tree can leave its stored position inconsistent.

When choosing `TreeSet`, clearly define the ordering in use, when two elements are considered duplicates, and who is allowed to mutate data. That is the foundation for `NavigableSet` methods to produce results matching requirements.
