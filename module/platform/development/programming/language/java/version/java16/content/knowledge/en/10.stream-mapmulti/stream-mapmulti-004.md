# Choosing map, filter, flatMap, or mapMulti Based on Output Shape

When building a Stream pipeline, start with the question: **how many output elements can each input element produce?** The answer usually tells you whether to use `map`, `filter`, `flatMap`, or `mapMulti`.

- Use `map` when each element produces exactly one corresponding value.
- Use `filter` when you only need to keep or discard the element itself.
- Use `flatMap` when each element is converted into a Stream and those nested Streams need to be flattened.
- Use `mapMulti` when you need to emit zero, one, or many values directly using a Consumer, typically through loops or multiple conditional branches.

All of these methods belong to the current Stream API. `mapMulti` was added in Java 16 and remains useful in modern Java when the emission model fits.

## 1. Identify the Output Shape

Look at the relationship between a source element and the results it contributes:

| Output shape | Suitable operation | Example |
|---|---|---|
| One input to exactly one output | `map` | Convert names to uppercase |
| One input to zero or one output, preserving element type | `filter` | Keep only valid orders |
| One input to a nested Stream, then flattened | `flatMap` | Each customer has a Stream of orders |
| One input emitting zero, one, or many outputs via Consumer | `mapMulti` | Iterate over line items and emit valid SKUs |

The key distinction is that `map` and `filter` represent single-element transformations. `flatMap` and `mapMulti` handle cases where one source element can contribute multiple elements to the resulting Stream.

## 2. Use map for a One-to-One Relationship

Choose `map` when each source element always produces exactly one output value. The mapper returns the new value for the current element.

Example converting user names to uppercase:

```java
import java.util.List;

List<String> names = List.of("An", "Binh", "Chi");

List<String> normalizedNames = names.stream()
    .map(String::toUpperCase)
    .toList();
```

Result:

```text
[AN, BINH, CHI]
```

Each name contributes exactly one normalized name. If the mapper returns `null`, the Stream still has an output element with a null value; `map` does not automatically drop that element.

Use `map` when you can clearly express a one-value-to-one-value transformation. There is no need to use `mapMulti` just to call the Consumer exactly once per element.

## 3. Use filter When Only Keeping or Dropping Elements

Choose `filter` when elements satisfying a condition are kept as-is and those that do not are dropped. The predicate returns `true` or `false`.

Example getting paid orders:

```java
import java.util.List;

record Order(String id, boolean paid) {}

List<Order> orders = List.of(
    new Order("O-100", true),
    new Order("O-101", false),
    new Order("O-102", true)
);

List<Order> paidOrders = orders.stream()
    .filter(Order::paid)
    .toList();
```

The result is the two orders `O-100` and `O-102`. Each source element is either kept or discarded; `filter` does not create a replacement value.

If you want to both filter and change the type or content, combine `filter` with `map`:

```java
List<String> paidOrderIds = orders.stream()
    .filter(Order::paid)
    .map(Order::id)
    .toList();
```

This pipeline keeps paid orders, then transforms each remaining order into an order ID. Splitting it this way is usually easier to read than using a result-emitting mapper when there is at most one result.

## 4. Use flatMap When Each Element Produces a Nested Stream

Choose `flatMap` when the transformation naturally returns a Stream for each source element. `flatMap` takes the elements from each nested Stream and concatenates them into a single resulting Stream.

For example, each department has a list of employees. We want to create a Stream containing all employees:

```java
import java.util.List;

record Employee(String name) {}
record Department(String name, List<Employee> employees) {}

List<Department> departments = List.of(
    new Department("Engineering", List.of(
        new Employee("An"),
        new Employee("Binh")
    )),
    new Department("Support", List.of(
        new Employee("Chi")
    ))
);

List<Employee> allEmployees = departments.stream()
    .flatMap(department -> department.employees().stream())
    .toList();
```

Each department produces a Stream of employees. `flatMap` flattens those nested Streams into a single Stream of employees. A department with an empty list contributes zero employees; a department with one or more employees contributes that number of elements.

Nested data can be filtered right inside the nested Stream or downstream:

```java
List<String> employeeNames = departments.stream()
    .flatMap(department -> department.employees().stream())
    .map(Employee::name)
    .filter(name -> !name.isBlank())
    .toList();
```

Use `flatMap` when a nested Stream is the natural representation of the transformation, or when you want to continue applying Stream operations to the child data.

## 5. Use mapMulti When You Want to Emit Results Directly

Choose `mapMulti` when each source element can produce zero, one, or many values and the emission logic fits a loop or conditional branches.

For example, each order has multiple line items. We only want to emit SKUs for items with a positive quantity:

```java
import java.util.List;

record LineItem(String sku, int quantity) {}
record OrderWithItems(String id, List<LineItem> items) {}

List<OrderWithItems> ordersWithItems = List.of(
    new OrderWithItems("O-200", List.of(
        new LineItem("BOOK-01", 2),
        new LineItem("PEN-02", 0)
    )),
    new OrderWithItems("O-201", List.of(
        new LineItem("BAG-03", 1),
        new LineItem("NOTE-04", 3)
    )),
    new OrderWithItems("O-202", List.of())
);

List<String> purchasedSkus = ordersWithItems.stream()
    .<String>mapMulti((order, consumer) -> {
        for (LineItem item : order.items()) {
            if (item.quantity() > 0) {
                consumer.accept(item.sku());
            }
        }
    })
    .toList();
```

Result:

```text
[BOOK-01, BAG-03, NOTE-04]
```

The mapper iterates over the line items and calls `consumer.accept` for each valid SKU. A line item with zero quantity emits no result; an empty order also emits no result. There is no need to create a separate nested Stream for each order.

## 6. Comparing flatMap and mapMulti on the Same Data

Both `flatMap` and `mapMulti` can flatten nested data. With the order example above, `flatMap` can be used as follows:

```java
List<String> purchasedSkus = ordersWithItems.stream()
    .flatMap(order -> order.items().stream()
        .filter(item -> item.quantity() > 0)
        .map(LineItem::sku))
    .toList();
```

Or using `mapMulti`:

```java
List<String> purchasedSkus = ordersWithItems.stream()
    .<String>mapMulti((order, consumer) -> {
        for (LineItem item : order.items()) {
            if (item.quantity() > 0) {
                consumer.accept(item.sku());
            }
        }
    })
    .toList();
```

Both express the same rule and produce identical results. Choose based on the structure of the logic:

- `flatMap` fits well when each element is easily turned into a nested Stream and filtering or mapping inside the nested Stream keeps the code clear.
- `mapMulti` fits well when you want to iterate over child data directly, have multiple emission branches, or do not need to construct a nested Stream expression.

Do not conclude that `mapMulti` is always faster than `flatMap`. Actual cost depends on the data, number of results, how the mapper is written, and the JDK version. Choose the clearer approach first; optimize based on measurements only when performance is genuinely required.

## 7. Using mapMulti for Zero or One Result

`mapMulti` can emit zero or one value, but that does not mean it is always the best choice.

For example, emitting a user's display name only if present:

```java
import java.util.List;

record UserProfile(String displayName) {}

List<UserProfile> profiles = List.of(
    new UserProfile("An"),
    new UserProfile(""),
    new UserProfile("Binh")
);

List<String> displayNames = profiles.stream()
    .<String>mapMulti((profile, consumer) -> {
        String name = profile.displayName();

        if (name != null && !name.isBlank()) {
            consumer.accept(name.trim());
        }
    })
    .toList();
```

This case can also be expressed using `map` combined with `filter`:

```java
List<String> displayNames = profiles.stream()
    .map(UserProfile::displayName)
    .filter(name -> name != null && !name.isBlank())
    .map(String::trim)
    .toList();
```

If the logic is simply turning an optional value into zero or one result, `map` and `filter` are usually easier to understand. Choose `mapMulti` when emitting results is part of a larger processing rule or can expand into multiple results.

## 8. When Is mapMulti Not the Right Choice?

Avoid using `mapMulti` in the following situations if a simpler Stream operation already expresses your intent accurately:

- Each input always produces exactly one output: use `map`.
- You only need to keep or discard the current element: use `filter`.
- The mapper naturally returns a Stream and nested Stream operations are easy to read: use `flatMap`.
- Emission logic is too long and makes the pipeline hard to understand: extract the business rule into a separate method or use a clearly structured nested Stream.

`mapMulti` is also not the place to update a shared collection. Emit data via the Consumer and use a terminal operation or collector to gather the results. This is especially important for parallel Streams, where mappers for multiple source elements may run concurrently.

## 9. Paying Attention to Output Data Types

The element type of the resulting Stream is determined by type `R` of `map`, `flatMap`, or `mapMulti`. When using `mapMulti`, if the compiler cannot infer the output type from context, you can specify the type explicitly:

```java
import java.util.List;

record SourceValue(boolean valid, String label) {}

List<SourceValue> source = List.of(
    new SourceValue(true, "active"),
    new SourceValue(false, "hidden")
);

List<String> labels = source.stream()
    .<String>mapMulti((value, consumer) -> {
        if (value.isValid()) {
            consumer.accept(value.label());
        }
    })
    .toList();
```

For primitive numeric data, the Stream API provides the `mapMultiToInt`, `mapMultiToLong`, and `mapMultiToDouble` variants. They emit values via `IntConsumer`, `LongConsumer`, or `DoubleConsumer` and return the corresponding specialized Stream. Use these variants when the result type matches and subsequent arithmetic operations need to work directly on primitive types.

## 10. Decision Tree for Choosing an Operation

You can follow this sequence of questions when designing a pipeline:

```text
How should each source element produce results?
             |
             +-- Always exactly one value
             |       |
             |       +-- map
             |
             +-- Keep or discard the element itself
             |       |
             |       +-- filter
             |
             +-- Convert into a nested Stream
             |       |
             |       +-- flatMap
             |
             +-- Directly emit 0, 1, or many values
                     |
                     +-- mapMulti
```

This is a practical selection guide, not a rigid rule. Some cases can be written with several different operations. Choose the approach that accurately represents the data structure and is easiest to understand for whoever maintains the pipeline.

## 11. Key Takeaways

- `map`: one source element produces exactly one output value.
- `filter`: keeps or discards source elements based on a condition.
- `flatMap`: converts each element into a nested Stream and then flattens.
- `mapMulti`: emits zero, one, or many values using a Consumer.
- Use `mapMulti` when loops or conditional branches describe the emission logic naturally.
- Do not assume `mapMulti` is always faster than `flatMap`; measure performance if optimization is needed.

When you start from the output shape, you usually pick the right Stream operation right away. As a result, the pipeline becomes concise, readable, and clearly expresses the data processing intent.
