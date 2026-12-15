# Flattening Nested Collections and Preserving Emission Order Within Each Mapper

`Stream.mapMulti` can flatten nested collection data by iterating over each child collection and calling `Consumer.accept` for each element to emit. Each source element can contribute zero, one, or many elements to the resulting Stream.

When processing nested collections, order matters. If the source Stream has an encounter order and the child collections have a deterministic iteration order, you can preserve that order by emitting results in the exact order of the loop. `mapMulti` does not sort or reverse elements on its own; output order depends on the order of source elements, the iteration order of child collections, and the order in which `accept` is called inside the mapper.

## 1. Flattening Mechanism Using a Consumer

Suppose the source Stream contains lists of integers. Each list is a source element; we want to concatenate the numbers across all lists into a single Stream.

```java
import java.util.List;

List<List<Integer>> groups = List.of(
    List.of(3, 1),
    List.of(4, 2, 5),
    List.of()
);

List<Integer> flattened = groups.stream()
    .<Integer>mapMulti((group, emit) -> {
        for (Integer number : group) {
            emit.accept(number);
        }
    })
    .toList();
```

Result:

```text
[3, 1, 4, 2, 5]
```

The mapper is invoked for each list in the source Stream. The loop iterates over the elements of the current list and emits each number via `emit.accept`.

- The first list emits `3`, then `1`.
- The second list emits `4`, then `2`, then `5`.
- The empty list does not call `accept`, so it contributes no output elements.

The resulting Stream is the concatenation of child elements in the iteration order of each list, as well as the encounter order of the source Stream.

## 2. The Order of accept Calls Determines Order Within a Mapper

Within a single mapper invocation, statements execute in program order. If you call `accept` sequentially with A, B, and then C, the mapper emits A, B, and then C.

```java
import java.util.List;

List<String> values = List.of("first", "second");

List<String> expanded = values.stream()
    .<String>mapMulti((value, emit) -> {
        emit.accept(value + "-1");
        emit.accept(value + "-2");
        emit.accept(value + "-3");
    })
    .toList();
```

Result:

```text
[
  first-1, first-2, first-3,
  second-1, second-2, second-3
]
```

Results are emitted in the order `accept` is called within each mapper invocation. The mapper for the next source element continues contributing results according to encounter order when the Stream is ordered.

If you change the order of `accept` calls, the order of the corresponding output elements changes as well. Therefore, the loop and child collection iteration order determine the sequence of the flattened data.

## 3. Flattening Line-Item Lists in Orders

In real applications, an order has multiple line items. We can turn a list of orders into a list of line items while preserving both the order of orders and the order of line items within each order.

```java
import java.util.List;

record LineItem(String sku, int quantity) {}
record Order(String id, List<LineItem> items) {}

List<Order> orders = List.of(
    new Order("O-100", List.of(
        new LineItem("BOOK-01", 2),
        new LineItem("PEN-02", 1)
    )),
    new Order("O-101", List.of(
        new LineItem("BAG-03", 1),
        new LineItem("NOTE-04", 4)
    ))
);

List<LineItem> allItems = orders.stream()
    .<LineItem>mapMulti((order, emit) -> {
        for (LineItem item : order.items()) {
            emit.accept(item);
        }
    })
    .toList();
```

Result in order:

```text
BOOK-01, PEN-02, BAG-03, NOTE-04
```

The two line items of order `O-100` come before the two line items of `O-101`, because the source Stream has an encounter order from a `List`. Within each order, line items are emitted in the order they appear in `order.items()`.

This style is useful when parent-child data needs to be turned into a flat flow for further filtering, calculation, or transformation.

## 4. Filtering Child Elements While Preserving Remaining Order

Flattening does not mean emitting every child element. The mapper can check conditions before calling the Consumer. Kept elements still appear in their original traversal order.

For example, taking only line items with a positive quantity:

Continuing with the `Order`, `LineItem` types and the `orders` list declared in section 3:

```java
List<String> availableSkus = orders.stream()
    .<String>mapMulti((order, emit) -> {
        for (LineItem item : order.items()) {
            if (item.quantity() > 0) {
                emit.accept(item.sku());
            }
        }
    })
    .toList();
```

The mapper iterates over line items in order within each order. Invalid items are not emitted; the remaining items keep their relative order. This is the property often called stability with respect to filtering: removing some elements does not reorder the relative positions of the remaining ones.

If you want to sort the SKUs, perform a separate sorting operation in the pipeline. `mapMulti` only emits in the traversed order and does not sort on its own.

## 5. Flattening Multiple Levels of Collections with Nested Loops

Data can be nested deeper than two levels. For instance, a company has multiple departments, each department has multiple teams, and each team has multiple employees. You can traverse each level inside the same mapper:

```java
import java.util.List;

record Employee(String name) {}
record Team(String name, List<Employee> employees) {}
record Department(String name, List<Team> teams) {}

List<Department> departments = List.of(
    new Department("Engineering", List.of(
        new Team("Platform", List.of(
            new Employee("An"),
            new Employee("Binh")
        )),
        new Team("Mobile", List.of(
            new Employee("Chi")
        ))
    )),
    new Department("Support", List.of(
        new Team("Customer Care", List.of(
            new Employee("Dung")
        ))
    ))
);

List<String> employeeNames = departments.stream()
    .<String>mapMulti((department, emit) -> {
        for (Team team : department.teams()) {
            for (Employee employee : team.employees()) {
                emit.accept(employee.name());
            }
        }
    })
    .toList();
```

Result:

```text
[An, Binh, Chi, Dung]
```

The order is determined across three levels:

1. Encounter order of departments in the source Stream.
2. Order of teams in each department's list.
3. Order of employees in each team's list.

The outer loop finishes all teams of one department before moving to the next department. Therefore, the resulting list accurately reflects the nested traversal order.

If any level contains an empty collection, the loop at that level does not run and emits no elements. This naturally corresponds to a source branch contributing zero output elements.

## 6. Comparing with flatMap

`flatMap` can also flatten nested collections. Continuing with `orders`, `Order`, and `LineItem` from section 3, an equivalent way is:

```java
List<LineItem> allItems = orders.stream()
    .flatMap(order -> order.items().stream())
    .toList();
```

Using `mapMulti`:

```java
List<LineItem> allItems = orders.stream()
    .<LineItem>mapMulti((order, emit) -> {
        for (LineItem item : order.items()) {
            emit.accept(item);
        }
    })
    .toList();
```

Both pipelines concatenate the line items of each order into a single resulting Stream. With an ordered Stream and child collections that have a deterministic iteration order, both approaches preserve encounter order.

The difference lies in how they are expressed:

- `flatMap` takes a nested Stream for each source element and flattens the nested Streams.
- `mapMulti` takes a Consumer and lets the mapper emit each element directly.
- `mapMulti` is convenient when traversing child collections involves loops, conditions, or multiple emission branches.
- `flatMap` is natural when child data already exists as a Stream and you want to compose Stream operations on child data.

There is no rule that `mapMulti` is always faster than `flatMap`. The API does not guarantee that every implementation avoids buffers or that every workload has the same performance characteristics. Choose the more readable style and measure if optimization is needed.

## 7. Child Collection Order Depends on Collection Type

`mapMulti` preserves the order in which the mapper emits elements. However, the mapper can only iterate in the order provided by the child collection. Not every collection type guarantees a stable encounter order.

| Collection | Iteration order characteristic |
|---|---|
| `List` | Ordered by element position |
| `LinkedHashSet` | Preserves insertion order |
| `TreeSet` | Follows comparator order or natural order |
| `HashSet` | Does not guarantee iteration order |

For example, if each group stores data in a `HashSet`, you should not assume elements will be emitted in insertion order. `mapMulti` cannot restore an insertion order that the collection does not guarantee.

`Map` does not implement `Collection`, but if you flatten Map values using `map.values()`, iteration order also depends on the Map type: `LinkedHashMap` preserves insertion order, `TreeMap` iterates in key order, and `HashMap` does not guarantee order.

If business order matters, choose an appropriately ordered collection or sort the data before emitting. With a `List`, positional order is already well defined, so a for-each loop is sufficient.

## 8. Encounter Order of the Source Stream

In addition to child collection order, consider the order of the source Stream:

- `list.stream()` has an encounter order matching the order of elements in the List.
- `Stream.of(a, b, c)` has an encounter order matching the order of arguments.
- A Stream from an unordered source, such as a `HashSet`, does not provide a reliable business order.
- Calling `unordered()` allows the pipeline to drop encounter-order constraints, which can help some parallel processing but is unsuitable when order is an output requirement.

For a Stream with encounter order, `mapMulti` is an order-preserving operation: groups of results associated with source elements are combined according to the source's encounter order, and within each group results are emitted in the order the Consumer is called.

Example:

```java
List<List<String>> groups = List.of(
    List.of("A", "B"),
    List.of("C", "D")
);

List<String> result = groups.stream()
    .<String>mapMulti((group, emit) -> {
        group.forEach(emit);
    })
    .toList();
```

The result is `[A, B, C, D]`. If the source or child collections do not have a defined order, the result cannot be treated as having a fixed business order.

## 9. Ordering When Using a Parallel Stream

For a Stream with encounter order, switching to parallel does not automatically erase result order. Mappers for different source elements may execute concurrently, yet an ordered pipeline still maintains encounter order in order-preserving operations such as `toList()`.

Example:

```java
List<List<Integer>> groups = List.of(
    List.of(1, 2),
    List.of(3, 4),
    List.of(5, 6)
);

List<Integer> result = groups.parallelStream()
    .<Integer>mapMulti((group, emit) -> {
        for (Integer number : group) {
            emit.accept(number);
        }
    })
    .toList();
```

With an ordered List source, the result of `toList()` still follows encounter order: `[1, 2, 3, 4, 5, 6]`. However, do not rely on the order in which mappers start or finish to perform side effects such as logging in business order. Mappers for multiple source elements may run concurrently.

If the terminal operation is `forEach`, the action may be invoked in arbitrary order when running in parallel. Use `forEachOrdered` if the final action needs to execute in encounter order:

Continuing with the `groups` list declared in the parallel Stream example above:

```java
groups.parallelStream()
    .<Integer>mapMulti((group, emit) -> {
        group.forEach(emit);
    })
    .forEachOrdered(System.out::println);
```

In a parallel Stream, do not update a shared mutable collection from the mapper. Emit elements through the Consumer and let the Stream or collector manage combining the results.

## 10. Downstream Operations Can Change Order

`mapMulti` emits elements in the mapper's sequence, but downstream operations can alter the ordering:

- `sorted()` reorders elements by natural order or a comparator.
- `unordered()` drops the pipeline's encounter-order constraint.
- `distinct()` removes duplicates; on an ordered Stream, it keeps the first occurrence in encounter order.
- `limit()` keeps only the first few elements in encounter order if the pipeline is ordered.

For example, the following pipeline flattens and then re-sorts the results:

```java
import java.util.List;

List<List<Integer>> groups = List.of(
    List.of(3, 1),
    List.of(4, 2, 5)
);

List<Integer> sorted = groups.stream()
    .<Integer>mapMulti((group, emit) -> {
        group.forEach(emit);
    })
    .sorted()
    .toList();
```

The result is sorted in natural order and no longer reflects the original order of the groups. If the goal is to keep the emission order, do not add order-changing operations after `mapMulti`.

## 11. Common Mistakes

**Thinking mapMulti sorts collections automatically.** The method only emits in the order the mapper iterates and calls `accept`. To sort, use an ordered collection or a separate sorting operation.

**Assuming every Collection has a stable order.** `List` has positional order, whereas `HashSet` and `HashMap` do not guarantee iteration order. Choose data sources suited to your ordering requirements.

**Reversing the nesting of loops.** The outer loop determines which group is emitted first; the inner loop determines the order of elements within the group. Nest loops according to the desired business order.

**Using a parallel Stream and relying on when mappers run.** Mappers can run concurrently. Distinguish the result order of an encounter-ordered pipeline from the execution order of side effects.

**Adding unordered() while still expecting order to be preserved.** After dropping encounter-order constraints, do not rely on output positions to represent business order.

**Adding sorted() while expecting original order to remain.** `sorted()` changes result order according to a comparator or natural order. Use it only when sorting is actually wanted.

**Keeping the Consumer to call after the mapper.** Call `accept` immediately within the mapper invocation. Do not store the Consumer to emit results asynchronously after the mapper finishes.

## 12. Key Takeaways

- Iterate over child collections and call `emit.accept(value)` to flatten data.
- The order of `accept` calls determines the order of elements emitted within one mapper.
- With an encounter-ordered source Stream and child collections with deterministic iteration order, flattened results preserve source order and per-collection order.
- `List` has positional order; `LinkedHashSet` preserves insertion order; `TreeSet` follows comparator order; `HashSet` does not guarantee order.
- An ordered Stream can still process in parallel while preserving result order in encounter-order-preserving operations like `toList()`.
- Parallel mappers can execute concurrently; do not rely on side-effect ordering.
- `sorted()` and `unordered()` can change or drop ordering constraints; use them when appropriate for your requirements.
- Choose `mapMulti` when a loop emitting child data is clear; choose `flatMap` when a nested Stream is the natural representation.

When you account for source Stream order, child collection iteration order, and Consumer call order, you can flatten nested collections with `mapMulti` while preserving the exact data sequence your application needs.
