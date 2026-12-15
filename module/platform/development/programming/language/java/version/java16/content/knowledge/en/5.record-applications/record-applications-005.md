# Local Records as Intermediate Results in Stream Pipelines

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Record Applications. Local records were standardized in Java 16 and remain useful in modern Java whenever a pipeline needs intermediate data with multiple components, clear names, and value-based equality. This lesson focuses on declaring and using local records inside Stream-processing methods.

## Objectives

After this lesson, you will be able to:

- Explain what a local record is, its scope, and why it is implicitly static.
- Use local records to bundle multiple values into an intermediate object across `map`, `filter`, `sorted`, and `collect` steps.
- Use a local record as a grouping key in `Collectors.groupingBy` or as intermediate data for aggregation.
- Distinguish local records from `Map.Entry`, ad-hoc array/collection tuples, and class-level records.
- Know when to convert intermediate data into a public DTO/record before returning from a method.

## 1. What Is a Local Record?

A local record is a record declared inside a block, typically a method body. It introduces a named data type that can only be referenced within the scope of that enclosing block.

Example:

```java
public class ReportService {
    public List<String> describe(List<Sale> sales) {
        record SaleView(String region, BigDecimal amount) {}

        return sales.stream()
                .map(sale -> new SaleView(sale.region(), sale.amount()))
                .map(view -> view.region() + ": " + view.amount())
                .toList();
    }
}
```

`SaleView` exists solely for the pipeline inside `describe`. Readers clearly see that each intermediate element consists of `region` and `amount`. The type does not need to be exposed to the package or become part of `ReportService`'s API.

A local record is a special kind of local class. It has all standard record features: components, canonical constructor, accessors, `equals()`, `hashCode()`, and `toString()` generated automatically. However, the type name's scope is restricted to the declaring block.

### 1.1. Local Records Are Implicitly Static

A local record is implicitly static and is not an inner class. It holds no implicit reference to an enclosing instance. Consequently:

- It cannot directly access instance fields or instance methods of the enclosing object.
- It does not capture local variables or parameters of the enclosing method, even if they are effectively final.
- It can use needed values if they are passed into its constructor as components.
- It can access eligible static members of the enclosing type.
- It can declare its own generic type parameters.

The following example is invalid because the local record tries to use the local variable `taxRate` without passing it as a component:

```java
import java.math.BigDecimal;
import java.util.List;

class TaxCalculator {
    public List<BigDecimal> calculate(List<BigDecimal> prices) {
        BigDecimal taxRate = new BigDecimal("0.10");

        record PriceWithTax(BigDecimal price) {
            BigDecimal total() {
                // Invalid if uncommented: local records cannot capture taxRate.
                // return price.multiply(BigDecimal.ONE.add(taxRate));
                return price;
            }
        }

        return prices.stream()
                .map(price -> new PriceWithTax(price).total())
                .toList();
    }
}
```

The right approach is to pass the tax rate into the record's components or compute inside the lambda:

```java
import java.math.BigDecimal;
import java.util.List;

class TaxCalculator {
    public List<BigDecimal> calculate(List<BigDecimal> prices) {
        BigDecimal taxRate = new BigDecimal("0.10");

        record PriceWithTax(BigDecimal price, BigDecimal taxRate) {
            BigDecimal total() {
                return price.multiply(BigDecimal.ONE.add(taxRate));
            }
        }

        return prices.stream()
                .map(price -> new PriceWithTax(price, taxRate).total())
                .toList();
    }
}
```

The lambda in the second example can capture `taxRate` because it is effectively final. The local record does not capture it; the lambda explicitly passes the value to the constructor. This distinction keeps the local record explicit about every piece of data the intermediate object depends on.

### 1.2. Local Records Can Have Constructors and Methods

A local record is more than a temporary pair of values. It can normalize data and provide behavior tied to that data. For example, declared inside a method body:

```java
import java.util.Locale;

public class UserProcessor {
    public void process() {
        record UserName(String value) {
            UserName {
                if (value == null || value.isBlank()) {
                    throw new IllegalArgumentException("Name is required");
                }
                value = value.strip();
            }

            String normalized() {
                return value.toLowerCase(Locale.ROOT);
            }
        }

        UserName user = new UserName("  Linh  ");
        System.out.println(user.normalized());
    }
}
```

The constructor ensures components are valid immediately upon creation. `normalized()` is derived behavior computed from components without needing extra mutable state. These rules match regular records; the main difference is the type's visibility scope.

## 2. Why Use Local Records in Stream Pipelines?

A pipeline often transforms data through several shapes:

```text
Data source
    -> normalize
    -> combine related fields
    -> filter
    -> group / sort / aggregate
    -> final result
```

At each step, you sometimes need to carry multiple values together. With a single value, you can keep passing that single element. When two, three, or more related values are needed, a local record names the intermediate data shape.

For example, suppose you need to normalize a region name, extract the month from a transaction date, and retain the amount. A local record can represent a normalized revenue row:

```java
record NormalizedSale(
        String region,
        YearMonth month,
        BigDecimal amount
) {}
```

Instead of passing an `Object[]` with hard-to-remember indices, the pipeline works with `row.region()`, `row.month()`, and `row.amount()`. The compiler also enforces type safety at compile time.

### 2.1. Comparison with Ad-Hoc Array or List Tuples

| Representation | Advantages | Limitations |
|---|---|---|
| Local record | Named components, concrete types, value equality | Only usable within declaring scope |
| `Object[]` | Can hold multiple values of different types | Requires casting and remembering element indices |
| `List<Object>` | Easy to construct dynamically | Loses concrete types, easy to mix up order |
| `Map<String, Object>` | Can look up by key name | No compile-time type safety on retrieval, error-prone key strings |
| `Map.Entry<K,V>` | Fits a single key/value pair well | Does not express three or more distinct fields cleanly |
| Package/class-level record | Reusable across multiple methods | Expands type scope and can bloat internal APIs |

A local record is a great choice when intermediate data has a stable structure within one method and benefits from clear component names. There is no need to create a top-level type just to pass a few values between pipeline stages.

## 3. Complete Pipeline: Normalizing and Aggregating Revenue

Let us build a method that aggregates revenue by region and month. The input consists of transactions with dates. The pipeline will:

1. Copy and validate the input list.
2. Normalize the region, convert the date to `YearMonth`, and create an intermediate row.
3. Exclude zero-amount transactions per the illustrative reporting rule.
4. Group by the region-month key.
5. Sum revenue for each group.
6. Convert results to a public record and sort them.

File `SalesReport.java`:

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public final class SalesReport {
    private SalesReport() {}

    public record Sale(
            String region,
            LocalDate soldOn,
            BigDecimal amount
    ) {
        public Sale {
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(soldOn, "soldOn");
            Objects.requireNonNull(amount, "amount");

            if (amount.signum() < 0) {
                throw new IllegalArgumentException("amount must not be negative");
            }
        }
    }

    public record MonthlyTotal(
            String region,
            YearMonth month,
            BigDecimal total
    ) {}

    public static List<MonthlyTotal> totals(List<Sale> sales) {
        List<Sale> input = List.copyOf(
                Objects.requireNonNull(sales, "sales"));

        // Intermediate type needed only within this method.
        record NormalizedSale(
                String region,
                YearMonth month,
                BigDecimal amount
        ) {
            NormalizedSale {
                Objects.requireNonNull(region, "region");
                region = region.strip().toUpperCase(Locale.ROOT);
                if (region.isEmpty()) {
                    throw new IllegalArgumentException("region must not be blank");
                }
                Objects.requireNonNull(month, "month");
                Objects.requireNonNull(amount, "amount");
            }
        }

        // Grouping key also meaningful only inside this aggregation.
        record RegionMonth(String region, YearMonth month) {}

        Map<RegionMonth, BigDecimal> totals = input.stream()
                .map(sale -> new NormalizedSale(
                        sale.region(),
                        YearMonth.from(sale.soldOn()),
                        sale.amount()
                ))
                .filter(row -> row.amount().signum() > 0)
                .collect(Collectors.groupingBy(
                        row -> new RegionMonth(row.region(), row.month()),
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                NormalizedSale::amount,
                                BigDecimal::add
                        )
                ));

        return totals.entrySet().stream()
                .map(entry -> new MonthlyTotal(
                        entry.getKey().region(),
                        entry.getKey().month(),
                        entry.getValue()
                ))
                .sorted(Comparator
                        .comparing(MonthlyTotal::region)
                        .thenComparing(MonthlyTotal::month))
                .toList();
    }
}
```

Usage:

```java
List<SalesReport.Sale> sales = List.of(
        new SalesReport.Sale(
                "bac", LocalDate.of(2026, 11, 5),
                new BigDecimal("120000")),
        new SalesReport.Sale(
                "BAC", LocalDate.of(2026, 11, 18),
                new BigDecimal("80000")),
        new SalesReport.Sale(
                "nam", LocalDate.of(2026, 11, 20),
                new BigDecimal("150000")),
        new SalesReport.Sale(
                "bac", LocalDate.of(2026, 10, 9),
                new BigDecimal("50000"))
);

List<SalesReport.MonthlyTotal> report = SalesReport.totals(sales);
report.forEach(System.out::println);
```

The result has three summary rows:

| Region | Month | Total |
|---|---|---:|
| BAC | 2026-10 | 50000 |
| BAC | 2026-11 | 200000 |
| NAM | 2026-11 | 150000 |

### 3.1. Role of Each Local Record

`NormalizedSale` represents a transaction after normalization. It bundles three related values: region, month, and amount. Converting `LocalDate` to `YearMonth` happens once in the `map` step.

`RegionMonth` represents the grouping key. Two `NormalizedSale` rows with the same region and month produce two `RegionMonth` instances that are equal by component value. Therefore, `groupingBy` places them in the same group.

Both types only need to exist inside `totals()`. Declaring them as public class-level records would give them a broader scope than intended and add extra contracts to maintain.

### 3.2. Why Copy the Input List?

`List.copyOf` creates an unmodifiable list and rejects `null` elements. The method operates on a snapshot of the input list throughout the pipeline, preventing callers from mutating list structure during processing.

This is a shallow copy. The example remains safe because `Sale` is a record containing only `String`, `LocalDate`, and `BigDecimal`, which are all immutable. If elements were mutable objects, copying the list would not make the elements themselves immutable.

### 3.3. Meaning of the Filter Step

`filter(row -> row.amount().signum() > 0)` removes zero-amount transactions. This is a reporting rule chosen for the example, not a requirement of `groupingBy`. If a report must include zero-sum groups, remove the filter or adjust the condition accordingly.

Input from `Sale` already rejects negative amounts. If the system needs to represent refunds, define the rule explicitly: either allow negative amounts in the same group or model a distinct transaction type. Do not use a filter merely to hide invalid data.

### 3.4. Why Convert Back to a Public Record Before Returning?

`RegionMonth` is a local record, so it cannot appear as the declared return type in `totals()`'s public method signature. The method converts each entry into `MonthlyTotal`, a class-level record usable as the return type.

This is a clean boundary: internal types serving the algorithm stay inside the method, while the return type defines the contract exposed to callers.

## 4. Using Local Records to Bundle Data Across Multiple map/filter Steps

Another scenario is combining data from multiple components before filtering. For example, computing line subtotals from SKU, quantity, and unit price:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

record OrderLine(String sku, int quantity, BigDecimal unitPrice) {
    OrderLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (sku.isBlank() || quantity <= 0 || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }
}

public class OrderLineReports {
    public List<String> expensiveLines(List<OrderLine> lines) {
        record PricedLine(
                String sku,
                int quantity,
                BigDecimal subtotal
        ) {}

        return lines.stream()
                .map(line -> new PricedLine(
                        line.sku(),
                        line.quantity(),
                        line.unitPrice().multiply(BigDecimal.valueOf(line.quantity()))
                ))
                .filter(row -> row.subtotal().compareTo(new BigDecimal("100000")) >= 0)
                .sorted((a, b) -> b.subtotal().compareTo(a.subtotal()))
                .map(row -> row.sku() + ": " + row.subtotal())
                .toList();
    }
}
```

`PricedLine` represents the output of the calculation step. Subsequent steps do not need to recompute the subtotal or retain a reference to `OrderLine` just to read three values. Component names make it clear what data is being filtered and sorted.

In a real file, `OrderLine` might be a domain type or class/package-level record. The local record `PricedLine` is strictly the intermediate data shape for this processing step.

### 4.1. Local Record as a Key for `groupingBy`

When you need to group across multiple dimensions and the key is only used inside one statistical method, declare the key right inside the method:

```java
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Collectors;

public class OrderStatistics {
    public record RegionStatusCount(
            String region,
            OrderStatus status,
            long count
    ) {}

    public List<RegionStatusCount> countByRegionAndStatus(List<Order> orders) {
        record RegionStatus(String region, OrderStatus status) {}

        Map<RegionStatus, Long> counts = orders.stream()
                .collect(Collectors.groupingBy(
                        order -> new RegionStatus(
                                order.region().strip().toUpperCase(Locale.ROOT),
                                order.status()
                        ),
                        Collectors.counting()
                ));

        return counts.entrySet().stream()
                .map(entry -> new RegionStatusCount(
                        entry.getKey().region(),
                        entry.getKey().status(),
                        entry.getValue()
                ))
                .toList();
    }
}
```

`RegionStatus` has equality across both region and status. The intermediate map lives only inside the method. Before returning, data is transformed into `RegionStatusCount`, a class-level record so callers can access each dimension with concrete types. The snippet assumes domain types `Order` and `OrderStatus` already exist in the application.

This example assumes `Order` and `OrderStatus` are existing domain types and `region()` always returns a non-`null` string. In real code, normalize/validate the region in a constructor or appropriate conversion function to avoid duplicating rules.

## 5. Local Records vs. `Map.Entry` and Tuple Types

`Map.Entry<K,V>` is well-suited when data is genuinely a key/value pair, such as a map entry. However, when intermediate data has three fields or distinct domain meaning, a local record is usually easier to understand.

Example of a pair that can use `Map.entry`:

```java
Map<String, Integer> stock = Map.of("BOOK", 10, "PEN", 25);

List<Map.Entry<String, Integer>> entries = stock.entrySet().stream()
        .toList();
```

For data consisting of SKU, quantity, and unit price, a record lets you name all three components:

```java
record StockLine(String sku, int quantity, BigDecimal unitPrice) {}
```

Comparison:

| Need | Suitable choice |
|---|---|
| A true key/value pair | `Map.Entry<K,V>` |
| Two or more values with distinct names and meanings, used only in one method | Local record |
| Data type shared across multiple methods/packages | Class-level or package-level record |
| Need mutable state or class inheritance | Regular class |
| Only need a single simple value | Pass the component directly |

Avoid using `Object[]`, `List<Object>`, or `Map<String,Object>` merely to avoid declaring a type. They sacrifice component names or static type checking, making pipelines harder to read and prone to casting errors.

## 6. Local Records and Generic Stream Pipelines

A local record can declare its own type parameters:

```java
public <T> List<String> describeAll(
        List<T> values,
        Function<T, String> formatter
) {
    record Formatted<U>(U original, String text) {}

    return values.stream()
            .map(value -> new Formatted<T>(
                    value,
                    formatter.apply(value)
            ))
            .filter(item -> !item.text().isBlank())
            .map(Formatted::text)
            .toList();
}
```

`Formatted<U>` has its own generic parameter. It does not capture `T` from the method; instead, the method passes `T` as the type argument to the generic record upon instantiation. This is useful when a pipeline must retain both the original value and a formatted representation across multiple steps.

The snippet above requires importing `java.util.List` and `java.util.function.Function`. `Formatted` is used only inside the method, so callers do not see intermediate implementation details.

## 7. Scope, Reusability, and Limitations

A local record is only appropriate when intermediate data is tied to a single method or block. Promote the record to class or package level when:

- Multiple methods need the same intermediate type.
- The type appears in method signatures, APIs, or other modules.
- The type is a domain concept with a stable name needing separate documentation and testing.
- It must serve as a long-lived payload for caches, messages, persistence, or serialization.

Do not make every intermediate type a public record. Doing so exposes implementation details and can couple callers to internal changes. Conversely, do not keep duplicate local records if multiple methods end up redefining the exact same structure.

### 7.1. Local Records Are Not Places to Hold Mutable Pipeline State

Because record components are final, local records are meant for carrying data between steps. If an algorithm requires a mutable counter, cache, mutable accumulator, or repeated state updates, use an appropriate collector, a controlled state-management class, or standard Stream aggregations.

For instance, do not create a local record merely to hold a mutable counter and mutate it. For counts, use `Collectors.counting()`; for integer sums, use `summingInt()`; for monetary totals, use `reducing()` or an appropriate collector.

### 7.2. Avoid Declaring Too Many Tiny Local Records

You do not need a record for every `map` step. If you are only converting a value to a string or extracting one component, a simple lambda suffices. Local records shine when multiple related values must be carried together, named clearly, validated, or compared by value.

A pipeline with too many consecutive intermediate types may indicate the method is doing too much. Split it into smaller methods or introduce named domain/DTO types if each step represents an independent concept.

## 8. `Stream.toList()` and Pipeline Results in Modern Java

Since Java 16, `Stream.toList()` returns an *unmodifiable list*. This API remains appropriate whenever you want a pipeline result as a read-only list:

```java
List<String> names = users.stream()
        .map(User::displayName)
        .filter(Objects::nonNull)
        .toList();
```

The returned list does not support adding, removing, or replacing elements. This is structural list immutability, not deep copying of contained objects. If elements are mutable, their state can still change.

If callers need a mutable list for additions or removals, construct one explicitly:

```java
List<String> mutableNames = new ArrayList<>(
        users.stream()
                .map(User::displayName)
                .toList()
);
```

`Collectors.toList()` and `Stream.toList()` do not offer the same mutability guarantee: the `toList()` collector makes no guarantees on concrete type or mutability, whereas `Stream.toList()` returns an unmodifiable list. Choose the API matching your required contract.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming local records capture local variables | Code fails to compile | Pass needed values through components |
| Using a local record in a public signature | Local types cannot be referenced outside the block | Promote to a class-level record or map to a public return type |
| Using `Object[]` as a tuple | Must remember indices and cast manually | Declare a local record with clear components |
| Declaring a local record for a single value | Unnecessary complexity | Use the value or lambda directly |
| Using a local record holding a mutable collection as a key | Equality/hashCode can shift | Copy defensively and use immutable elements |
| Duplicating identical local records across methods | Code duplication, hard to keep consistent | Promote the shared type to class/package level |
| Returning a local record as `Object` | Callers cannot use the type safely | Convert to a public DTO/record before returning |
| Assuming `Stream.toList()` is mutable | `UnsupportedOperationException` on modification | Wrap in `new ArrayList<>(stream.toList())` if mutation is needed |

## 10. Design Checklist

Before adding a local record to a pipeline, ask yourself:

1. Does the intermediate data have two or more components with distinct meanings?
2. Do the component names make the pipeline easier to read?
3. Is the type only used within one method/block, or should it be shared more broadly?
4. Is the local record attempting to access enclosing local variables or instance members?
5. Are components immutable or defensively copied where needed?
6. Could a downstream collector replace manual mutable state tracking?
7. Is the returned result converted to a type accessible to callers?
8. Does the result list need to be mutable or unmodifiable?

## 11. Practice Exercises

**Exercise 1 — Order metrics:** Create a method taking a list of orders, declare a local record `OrderMetric(orderId, customerId, total)`, use a pipeline to filter orders above a threshold, sort by total descending, and return a list of order IDs.

**Exercise 2 — Grouping by region and month:** Declare a local record `RegionMonth` inside a reporting method. Use `groupingBy` to count transactions across both dimensions. Look up one group by constructing a new key.

**Exercise 3 — Pairing formatted data:** Given a list of employees, create a local generic record holding the original object and its formatted name. Filter out blank names and map to a list of strings. Explain why the record cannot capture the formatter from the enclosing scope.

**Exercise 4 — Comparing representations:** For the same pipeline, try holding three values with `Object[]`, `Map.Entry`, and a local record. Compare readability, type safety, and maintainability.

**Exercise 5 — API boundary:** Write a method using a local record as an intermediate type while returning a public `MonthlySummary` record. Explain why internal types should not become caller contracts.

---

**Remember:** A local record is a concise tool for naming structured intermediate data inside a method. In Stream pipelines, it lets `map`, `filter`, `grouping`, and `sorting` steps operate on clearly typed components. Use it when intermediate data has distinct meaning and strictly local scope; promote it to a class-level record when that shape becomes a shared contract.
