# Nested Record Patterns for Traversing Multi-Level Data Structures

A record pattern lets you test whether a value belongs to an expected record type while extracting the record's components into variables right at the check site. When a component is itself a record, you can place another record pattern inside it to deconstruct multiple levels of data within the same expression.

In `JAVA_VERSION_JAVA21` (Java 21), Record Patterns are a stable feature since JEP 440. They are especially useful when a business domain model is represented by nested records, such as an event containing an order, an order containing a customer, and a customer containing an address. The goal is to clarify the structure being processed and reduce scattered accessor call chains and type checks.

## Multi-Level Data Model

Suppose a system receives an order event. The data is split into small records, each responsible for representing one concept:

```java
import java.math.BigDecimal;
import java.time.Instant;

record Address(String city, String district) {}

record Customer(String name, Address address) {}

record Order(String code, Customer customer, BigDecimal total) {}

record OrderEvent(Order order, Instant occurredAt) {}
```

The following demonstration methods are placed inside an application class and use the records declared above.

The relationships among the records can be visualized as follows:

```text
OrderEvent
├── order: Order
│   ├── code: String
│   ├── customer: Customer
│   │   ├── name: String
│   │   └── address: Address
│   │       ├── city: String
│   │       └── district: String
│   └── total: BigDecimal
└── occurredAt: Instant
```

Using accessors alone, code retrieving the customer's city traverses multiple levels:

```java
static String cityOf(OrderEvent event) {
    return event.order().customer().address().city();
}
```

This style is completely valid and suitable when only one or two values are needed. When you need to check structure, types, and multiple components simultaneously, nested record patterns express the condition in one unified pattern.

## Deconstructing Multiple Levels with a Single Record Pattern

The following example checks whether an input value is an `OrderEvent` with the full substructure required for processing:

```java
static String describe(Object value) {
    if (value instanceof OrderEvent(
            Order(
                    String orderCode,
                    Customer(
                            String customerName,
                            Address(String city, String district)),
                    BigDecimal total),
            Instant occurredAt)) {

        return "Order " + orderCode
                + " by " + customerName
                + " at " + district + ", " + city
                + ", total " + total
                + ", at " + occurredAt;
    }

    return "Value does not match the expected OrderEvent structure";
}
```

The outer pattern `OrderEvent(...)` checks the outermost record type. Its first component is checked with `Order(...)`; inside `Order`, the customer component is further checked with `Customer(...)`; and the address is deconstructed with `Address(...)`. The variables `orderCode`, `customerName`, `city`, `district`, `total`, and `occurredAt` are usable only inside the branch where the entire pattern matched.

Component order in the pattern must match the exact declaration order of components in the record. `Order` declares `code`, `customer`, `total`, so the pattern must also have three components in that order. Record patterns do not look up components by name.

## Combining Deconstruction Levels with `var` Patterns

When component types are already known from record declarations, you can use `var` so the compiler infers the bound variable types. This makes the pattern more concise when the structure is clear:

```java
static void printOrder(Object value) {
    if (value instanceof OrderEvent(
            Order(
                    var orderCode,
                    Customer(var customerName,
                            Address(var city, var district)),
                    var total),
            var occurredAt)) {

        System.out.printf(
                "Order %s, customer %s, address %s - %s, total %s, at %s%n",
                orderCode, customerName, district, city, total, occurredAt);
    }
}
```

`var` does not mean the component is converted to `Object`; the variable type is inferred from the declared component type. If you want to verify that a component has a specific type before binding, you can write a type pattern such as `String city` or `BigDecimal total` as in the previous example.

You do not have to deconstruct all the way down. You can deconstruct only the levels needed and bind a child record to a variable to use regular accessors:

```java
if (value instanceof OrderEvent(
        Order(var orderCode, Customer(var customerName, Address address), var total),
        var occurredAt)) {

    String city = address.city();
    // Process orderCode, customerName, total, occurredAt, and city.
}
```

This selective style is often easier to read if a child record has many components while business logic needs only a few values. Deconstruct deeply when expressing the nested structure makes the condition clearer; if the pattern becomes too long, bind a child record and continue processing with accessors or dedicated methods.

## Using Nested Record Patterns in `switch`

Java 21 also finalized Pattern Matching for `switch` (JEP 441). You can combine `switch` with nested record patterns to select actions based on data structure:

```java
static String route(Object value) {
    return switch (value) {
        case null -> "No event";

        case OrderEvent(
                Order(
                        String orderCode,
                        Customer(String customerName,
                                Address(String city, String district)),
                        BigDecimal total),
                Instant occurredAt) ->
                "Processing order " + orderCode
                        + " by " + customerName
                        + " at " + district + ", " + city
                        + ", total " + total
                        + ", at " + occurredAt;

        default -> "Unsupported event data type";
    };
}
```

`case null` handles `null` input separately. The record pattern branch handles events matching the described structure; `default` receives values of other types or values that fail to match the nested pattern. With a sealed hierarchy and branches covering every variant, you can take advantage of switch exhaustiveness checking to detect when the model is extended.

A pattern can be accompanied by a `when` guard if business conditions are needed in addition to structure. For example, after binding `total`, you can select a branch only for orders with a positive total:

```java
case OrderEvent(
        Order(var orderCode, var customer, BigDecimal total),
        var occurredAt) when total.signum() > 0 ->
        "Valid order by total: " + orderCode;
```

A guard is evaluated only after the pattern matches, so variables bound in the pattern can be used in the `when` condition. Keep guards short and readable; complex business conditions should be extracted into clearly named methods.

## Patterns Do Not Automatically Traverse `List` or `Map`

A nested record pattern deconstructs record components. It does not automatically iterate over a `List`, `Set`, `Map`, array, or an entire object graph. If a record contains a collection, a pattern can bind that collection; the program still has to traverse the collection using a loop or the Stream API and apply patterns to individual elements when needed.

```java
import java.util.List;

record OrderBatch(List<OrderEvent> events) {}

static void printBatch(Object value) {
    if (value instanceof OrderBatch(var events)) {
        for (Object event : events) {
            if (event instanceof OrderEvent(
                    Order(var code,
                            Customer(var name, Address(var city, var district)),
                            var total),
                    var occurredAt)) {

                System.out.printf("%s - %s - %s, %s - %s - %s%n",
                        code, name, district, city, total, occurredAt);
            }
        }
    }
}
```

Here, the pattern `OrderBatch(var events)` only extracts the `events` collection. The `for` loop performs the iteration over each element; the nested pattern on each `OrderEvent` deconstructs the record structure of that element. If the collection has a specific element type such as `List<OrderEvent>`, you can use that type directly in the loop instead of `Object` while still keeping the record pattern where structural checking is needed.

## When Does a Nested Pattern Fail to Match?

A record pattern matches only when the value at that position is an instance of the named record and all child components match their corresponding patterns. Common situations include:

- The outermost value is `null`: `instanceof` returns `false`; in a switch, `case null` is needed if you want to handle it separately rather than letting the switch throw `NullPointerException`.
- The value has a type different from the required record: the pattern does not match and the next branch is evaluated.
- A component needs to match a nested record pattern, but the component value is `null` or has a different type: the nested pattern does not match, so the entire outer pattern fails to match as well.
- The number or order of components in the pattern does not match the record declaration: the code fails to compile.

If data from JSON, a database, or an external service may have missing components, clearly define the nullability contract before using nested patterns. You can bind a nullable component at one level and check it separately, or validate data at the boundary when converting into records. Do not assume a nested pattern will silently skip a `null` component.

A record pattern retrieves data through the record's accessors. Therefore, explicitly written accessors should maintain simple, stable behavior without side effects. Deconstruction should be a read operation, not a place that triggers queries or mutates state.

## Avoiding Overly Deep Pattern Nesting

Nested patterns are useful when the data structure has clear meaning and moderate depth. A long pattern with many nesting levels can make it hard for readers to spot the important conditions. The following guidelines can be applied:

| Situation | Approach to Consider |
| --- | --- |
| Need only a few outer-level components | Use a record pattern at the outer level and bind the child record to a variable |
| Need multiple components from two or three record levels | Use a nested record pattern to express the structure in one place |
| Pattern is too long or repeated in multiple places | Extract into a processing method or transformation function with a clear name |
| Data may be missing or malformed | Validate at the input boundary and handle null explicitly |
| Need to traverse a collection or map | Use a loop/Stream API, then apply a record pattern to each element |

Do not replace every accessor call with a pattern. If you only need to read `event.order().total()`, direct accessors are usually simpler. Patterns shine when checking types and deconstructing multiple components simultaneously makes the logic clearer.

## Distinguishing Stable Syntax from Preview in Java 21

Record Patterns were finalized in Java 21, so the examples above using `instanceof`, nested record patterns, `var` component patterns, and Pattern Matching for `switch` do not require enabling preview features.

Java 21 has Unnamed Patterns and Variables in preview (JEP 443). Therefore, do not use an underscore `_` as an unnamed pattern in code that requires stable Java 21 syntax. If you need to keep a component without using it, give the variable a meaningful name such as `var ignoredTimestamp`; even better, consider binding the child record instead of deconstructing unneeded components. If you intentionally experiment with a preview feature, you must enable `--enable-preview` for the matching JDK and accept separate compatibility requirements.

## Workflow for Applying Nested Patterns to Real Models

1. **Identify the root record and child records.** Check the order, data types, and nullability of every component in the model.
2. **List the values you need.** Deconstruct only as deep as necessary; keep a child record intact if the rest can be read with accessors.
3. **Choose the check construct.** Use `instanceof` when you need a single conditional branch; use `switch` when there are multiple data shapes or corresponding actions.
4. **Handle non-matching data.** Clearly define how to handle `null`, wrong types, nullable components, and invalid input data.
5. **Traverse collections separately.** Use loops or the Stream API for collection structures, then apply patterns to individual records.
6. **Keep patterns readable.** If a pattern becomes too deep or repetitive, extract a method and name the operation.
7. **Compile targeting Java 21.** Use JDK 21 or an appropriate `--release 21` configuration to ensure code relies on the finalized syntax of this release.

Nested record patterns fit well when data is modeled as nested records and logic needs to inspect multiple levels of structure at a single processing point. They help code clearly express the shape of the data and the extracted values. Combine them with accessors, loops, and data validation steps according to each tool's proper role.
