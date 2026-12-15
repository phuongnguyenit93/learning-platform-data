# Using Records as Composite Keys for `groupingBy` and Data Lookup

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Record Applications. Records were standardized in Java 16 and remain useful in modern Java when value-based data representation is needed. This lesson shows how to use records as **composite keys** in `Map`, `Collectors.groupingBy`, and lookup operations.

## Objectives

After this lesson, you will be able to:

- Explain why multi-field keys need consistent `equals()` and `hashCode()` rules.
- Use a record to represent a composite key instead of string concatenation or unnecessarily nested `Map`s.
- Group data across multiple dimensions using `Collectors.groupingBy` and downstream collectors.
- Look up grouped results using a new record key with matching values.
- Design stable key components, normalize data, and avoid bugs caused by mutable values or special equality rules.

## 1. What Is a Composite Key?

A single key identifies a group by one value, such as a customer ID. However, reports and statistics often require multiple dimensions. You might group revenue by **region and month**, order counts by **customer and status**, or product quantities by **warehouse and SKU**.

Suppose sales data includes region, transaction month, transaction ID, and amount. To group by region *and* month, each group is identified by a pair of values:

```text
(region, month)
```

Using only `region` merges different months. Using only `month` merges different regions. A composite key holds both dimensions together as a single value.

### 1.1. Why Not Concatenate Strings as Keys?

One could write:

```java
String key = region + "|" + month;
```

This is short, but has drawbacks:

- You must define a delimiter and handle cases where data contains that delimiter.
- Type information is lost: the region is a string and the month is a `YearMonth`, yet after concatenation both collapse into `String`.
- On lookup, you must reconstruct the string using the exact same normalization rules.
- When adding a third dimension, concatenation and parsing logic become hard to maintain.

A record preserves each component's proper data type, gives it a clear name, and automatically generates equality based on the components.

## 2. Designing a Record as a Composite Key

A region-month key:

```java
import java.time.YearMonth;
import java.util.Locale;
import java.util.Objects;

public record SalesKey(String region, YearMonth month) {
    public SalesKey {
        Objects.requireNonNull(region, "region");
        region = region.strip().toUpperCase(Locale.ROOT);
        if (region.isEmpty()) {
            throw new IllegalArgumentException("region must not be blank");
        }
        Objects.requireNonNull(month, "month");
    }
}
```

Example:

```java
SalesKey first = new SalesKey("bac", YearMonth.of(2026, 11));
SalesKey second = new SalesKey("BAC", YearMonth.of(2026, 11));

System.out.println(first.equals(second)); // true
System.out.println(first.hashCode() == second.hashCode()); // true
```

A record automatically generates `equals()` and `hashCode()` based on its components. The compact constructor normalizes the region before values are assigned to fields, so `"bac"` and `"BAC"` become the same key.

`YearMonth` belongs to `java.time` and is immutable. A good composite key should use components whose values remain stable after creation, such as normalized `String`s, enums, `UUID`, `LocalDate`, `YearMonth`, or immutable value objects.

### 2.1. How Does Equality of a Record Key Work?

Given the record:

```java
record CustomerStatusKey(long customerId, String status) {}
```

Two instances are equal when each corresponding component is equal according to its component type's equality rules. For primitives, Java compares their values; for objects, the component's `equals()` method is used.

```java
CustomerStatusKey a = new CustomerStatusKey(42L, "ACTIVE");
CustomerStatusKey b = new CustomerStatusKey(42L, "ACTIVE");
CustomerStatusKey c = new CustomerStatusKey(42L, "LOCKED");

System.out.println(a.equals(b)); // true
System.out.println(a.equals(c)); // false
```

The fundamental rule of `Map` is: two equal keys must have the same `hashCode()`. A record provides this consistent pair of methods based on its components. When using a record as a `HashMap` key or grouping key, you normally do not need to write `equals()`/`hashCode()` manually.

Having the same hash code is not enough to conclude two keys are equal. A hash map uses `equals()` to distinguish keys when hash collisions occur; collisions are valid situations handled by the data structure.

### 2.2. Composite Keys with Three or More Dimensions

Records are not limited to two components:

```java
import java.time.YearMonth;

public record InventoryKey(
        String warehouseCode,
        String productCode,
        YearMonth month
) {}
```

This key identifies inventory by warehouse, product, and month. Include a component only when that dimension genuinely participates in defining a distinct group. If a field is merely descriptive metadata or an aggregated value, do not include it in the key, as doing so increases the number of groups and alters equality semantics.

## 3. Preparing Illustrative Data

We use a `Sale` type to hold sales transaction data. `Sale` and `SalesKey` are placed inside a utility class so the example fits cleanly in a single file. Member records are implicitly static, so no instance of the enclosing class is needed to instantiate them.

File `SalesAnalytics.java`:

```java
import java.math.BigDecimal;
import java.time.YearMonth;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public final class SalesAnalytics {
    private SalesAnalytics() {}

    public record Sale(
            String id,
            String region,
            YearMonth month,
            BigDecimal amount
    ) {
        public Sale {
            Objects.requireNonNull(id, "id");
            id = id.strip();
            if (id.isEmpty()) {
                throw new IllegalArgumentException("id must not be blank");
            }
            region = normalizeRegion(region);
            Objects.requireNonNull(month, "month");
            Objects.requireNonNull(amount, "amount");
            if (amount.signum() < 0) {
                throw new IllegalArgumentException("amount must not be negative");
            }
        }
    }

    public record SalesKey(String region, YearMonth month) {
        public SalesKey {
            region = normalizeRegion(region);
            Objects.requireNonNull(month, "month");
        }
    }

    public static Map<SalesKey, List<Sale>> groupSales(List<Sale> sales) {
        Objects.requireNonNull(sales, "sales");
        return sales.stream()
                .collect(Collectors.groupingBy(SalesAnalytics::keyOf));
    }

    public static Map<SalesKey, Long> countSales(List<Sale> sales) {
        Objects.requireNonNull(sales, "sales");
        return sales.stream()
                .collect(Collectors.groupingBy(
                        SalesAnalytics::keyOf,
                        Collectors.counting()
                ));
    }

    public static Map<SalesKey, BigDecimal> totalSales(List<Sale> sales) {
        Objects.requireNonNull(sales, "sales");
        return sales.stream()
                .collect(Collectors.groupingBy(
                        SalesAnalytics::keyOf,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                Sale::amount,
                                BigDecimal::add
                        )
                ));
    }

    private static SalesKey keyOf(Sale sale) {
        return new SalesKey(sale.region(), sale.month());
    }

    private static String normalizeRegion(String region) {
        Objects.requireNonNull(region, "region");
        String normalized = region.strip().toUpperCase(Locale.ROOT);
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("region must not be blank");
        }
        return normalized;
    }
}
```

In this example:

- `Sale` represents a transaction's data.
- `SalesKey` identifies a group by region and month.
- `keyOf` converts a transaction into a key for the collector.
- `normalizeRegion` ensures the same region has a consistent representation.

`amount` is assumed to be non-negative revenue. Real systems may represent refunds or adjustments using a separate transaction type or signed amounts according to defined business rules.

## 4. Using a Record Key with `Collectors.groupingBy`

`groupingBy` takes a classifier function to determine the key for each element. When the classifier returns a record key, the collector places elements with equal keys into the same group.

### 4.1. Grouping Transactions into Lists

```java
List<SalesAnalytics.Sale> sales = List.of(
        new SalesAnalytics.Sale(
                "S-001", "bac", YearMonth.of(2026, 11),
                new BigDecimal("120000")),
        new SalesAnalytics.Sale(
                "S-002", "BAC", YearMonth.of(2026, 11),
                new BigDecimal("80000")),
        new SalesAnalytics.Sale(
                "S-003", "nam", YearMonth.of(2026, 11),
                new BigDecimal("150000")),
        new SalesAnalytics.Sale(
                "S-004", "bac", YearMonth.of(2026, 10),
                new BigDecimal("50000"))
);

Map<SalesAnalytics.SalesKey, List<SalesAnalytics.Sale>> grouped =
        SalesAnalytics.groupSales(sales);
```

The result contains three groups:

| Key | Transactions |
|---|---|
| `(BAC, 2026-11)` | S-001, S-002 |
| `(NAM, 2026-11)` | S-003 |
| `(BAC, 2026-10)` | S-004 |

The first two transactions share a group because the region was normalized to `BAC` and the month is identical. Grouping only by region would merge October and November transactions, violating monthly reporting requirements.

### 4.2. Grouping and Counting Elements

If you only need the number of transactions in each group, there is no need to retain the full lists:

```java
Map<SalesAnalytics.SalesKey, Long> counts =
        SalesAnalytics.countSales(sales);
```

Illustrative result:

| Key | Transaction count |
|---|---:|
| `(BAC, 2026-11)` | 2 |
| `(NAM, 2026-11)` | 1 |
| `(BAC, 2026-10)` | 1 |

`Collectors.counting()` is a downstream collector: `groupingBy` determines the key, while `counting` counts elements within each group. This avoids allocating lists when the application only needs counts.

### 4.3. Grouping and Summing Revenue

With `BigDecimal`, use exact decimal addition:

```java
Map<SalesAnalytics.SalesKey, BigDecimal> totals =
        SalesAnalytics.totalSales(sales);
```

Result:

| Key | Total revenue |
|---|---:|
| `(BAC, 2026-11)` | 200000 |
| `(NAM, 2026-11)` | 150000 |
| `(BAC, 2026-10)` | 50000 |

In `totalSales`, the downstream collector `reducing` starts at `BigDecimal.ZERO` and adds each element's `Sale.amount()`. Do not use `double` for monetary calculations when decimal precision is required.

### 4.4. Transforming Elements Within Each Group

You can use `mapping` to keep only transaction IDs in each group:

```java
Map<SalesAnalytics.SalesKey, List<String>> idsByPeriod =
        sales.stream().collect(Collectors.groupingBy(
                sale -> new SalesAnalytics.SalesKey(
                        sale.region(), sale.month()),
                Collectors.mapping(
                        SalesAnalytics.Sale::id,
                        Collectors.toList()
                )
        ));
```

Here:

- `groupingBy` classifies by `SalesKey`.
- `mapping` transforms each `Sale` into its `id`.
- `toList` collects the IDs into a list.

`Collectors.toList()` does not guarantee that the resulting list is immutable. If the result needs to serve as an unmodifiable snapshot, use `Collectors.toUnmodifiableList()` or copy with `List.copyOf` after grouping.

## 5. Looking Up Results with a New Record Key

After grouping data, you often need the result for a specific region and month. Constructing a new record with the same components is sufficient:

```java
SalesAnalytics.SalesKey lookupKey =
        new SalesAnalytics.SalesKey(
                "bac",
                YearMonth.of(2026, 11)
        );

List<SalesAnalytics.Sale> novemberSales =
        grouped.getOrDefault(lookupKey, List.of());

long novemberCount = counts.getOrDefault(lookupKey, 0L);
BigDecimal novemberTotal =
        totals.getOrDefault(lookupKey, BigDecimal.ZERO);
```

Even though `lookupKey` is a different instance from the key created by the collector, `Map` finds the group because both records' `equals()` and `hashCode()` rely on the same component values.

You do not need to save the original key instance or write manual multi-field comparison logic for every lookup.

### 5.1. Using `containsKey` to Distinguish Missing Groups from Default Values

For a map of counts, `getOrDefault(key, 0L)` is convenient for reporting. However, if you need to distinguish "the group does not exist" from "the group exists with value 0", check `containsKey`:

```java
if (counts.containsKey(lookupKey)) {
    System.out.println("Group appeared in the dataset");
} else {
    System.out.println("No transactions for this key");
}
```

With `Map<SalesKey, List<Sale>>`, an existing group normally has a non-empty list. Making the distinction explicit is still useful when data follows special rules or when the map comes from another source.

### 5.2. Looking Up Keys Entered by Users

Input data must go through the same normalization rules as grouped data. For example, `"bac"` is converted to `"BAC"` in `SalesKey`'s constructor. If grouping used normalization while lookup used a different key type or skipped normalization, the entry may not be found.

Placing the normalization rule inside the record key's constructor guarantees uniform behavior everywhere a key is created.

## 6. Composite Key vs. Nested Maps

Another approach is to group by the first dimension and then by the second dimension:

```java
Map<String, Map<YearMonth, Long>> countsByRegionThenMonth =
        sales.stream().collect(Collectors.groupingBy(
                SalesAnalytics.Sale::region,
                Collectors.groupingBy(
                        SalesAnalytics.Sale::month,
                        Collectors.counting()
                )
        ));
```

Lookup:

```java
String region = "BAC";
YearMonth month = YearMonth.of(2026, 11);

long count = countsByRegionThenMonth
        .getOrDefault(region, Map.of())
        .getOrDefault(month, 0L);
```

Both approaches are valid, but express different structures:

| Criterion | Composite record key | Nested map |
|---|---|---|
| Key model | One value with names and types for each dimension | One map per level |
| Lookup by all dimensions | Construct one record and call `get` | Call `get` at each level |
| Query by a single dimension | Requires filtering keys or additional grouping | Can retrieve the first-level map directly |
| Passing as a method parameter | One clearly named key type | Must pass multiple parameters or nested maps |
| Adding a new dimension | Add a component to the record key | Add another map nesting level |
| Domain contract | Can place validation and normalization in constructor | Key rules often sit wherever the map is populated |

**Choose a record key** when the combined dimensions form a single identifying unit and the application typically looks up by the full tuple of values. **Choose nested maps** when hierarchical access is the primary goal, such as fetching all months for one region and operating on that subset.

Neither option is universally better. Choose the structure that reflects how the application queries data.

## 7. Commonly Used Downstream Collectors

Record keys compose cleanly with many standard collectors:

| Need | Downstream collector | Result type |
|---|---|---|
| Count elements | `Collectors.counting()` | `Map<Key, Long>` |
| Sum integers | `Collectors.summingInt(...)` | `Map<Key, Integer>` |
| Sum longs | `Collectors.summingLong(...)` | `Map<Key, Long>` |
| Transform elements | `Collectors.mapping(...)` | `Map<Key, Collection>` |
| Compute multi-metric summary | `Collectors.collectingAndThen(...)` or custom collector | `Map<Key, Result>` |
| Collect elements | `Collectors.toList()` or `toSet()` | `Map<Key, List/Set>` |

Example counting transactions per key:

```java
Map<SalesAnalytics.SalesKey, Long> counts =
        sales.stream().collect(Collectors.groupingBy(
                sale -> new SalesAnalytics.SalesKey(
                        sale.region(), sale.month()),
                Collectors.counting()
        ));
```

Example collecting transaction IDs per key:

```java
Map<SalesAnalytics.SalesKey, List<String>> ids =
        sales.stream().collect(Collectors.groupingBy(
                sale -> new SalesAnalytics.SalesKey(
                        sale.region(), sale.month()),
                Collectors.mapping(
                        SalesAnalytics.Sale::id,
                        Collectors.toList()
                )
        ));
```

The downstream collector does not alter how keys are determined. It only controls how elements placed into each group are aggregated.

## 8. Critical Pitfalls When Designing Composite Keys

### 8.1. Putting Mutable Components into a Key

Keys used in `HashMap`/`HashSet` must keep the values participating in `equals()` and `hashCode()` stable for as long as they are stored. If a mutable component changes after the key is placed into a map, the hash code can change and lookups may fail to find the entry.

Risky design example:

```java
import java.util.List;

record MutableKey(List<String> tags) {}
```

If `tags` is mutated after the key has been inserted into a map, the record's equality and hash code can change because `List` compares by contents.

If you genuinely must keep a collection in a key, copy defensively:

```java
import java.util.List;
import java.util.Objects;

record StableKey(List<String> tags) {
    StableKey {
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
    }
}
```

This prevents modifying the list via external references. List elements must also be immutable or copied appropriately; `List.copyOf` only performs a shallow copy.

### 8.2. Arrays Do Not Have Content-Based Equality by Default

Do not assume two arrays with identical elements make two record keys equal:

```java
record ByteKey(byte[] bytes) {}

ByteKey first = new ByteKey(new byte[] {1, 2});
ByteKey second = new ByteKey(new byte[] {1, 2});

System.out.println(first.equals(second)); // false
```

Arrays use reference-identity equality in this context, so two separate arrays are not automatically equal by content. If a key must compare binary contents, use a specialized value object type with defensive copying and content-based `equals()`/`hashCode()`, or convert the data into an appropriate immutable representation.

### 8.3. `BigDecimal` Distinguishes Scale

`BigDecimal.equals()` considers both value and scale:

```java
record AmountKey(BigDecimal amount) {}

System.out.println(
        new AmountKey(new BigDecimal("10.0"))
                .equals(new AmountKey(new BigDecimal("10.00")))
); // false
```

If the business domain treats these two numbers as the same key, normalize upon record creation:

```java
record NormalizedAmountKey(BigDecimal amount) {
    NormalizedAmountKey {
        Objects.requireNonNull(amount, "amount");
        amount = amount.stripTrailingZeros();
    }
}
```

Only normalize when business rules clearly establish that scale carries no meaning. For prices, decimal precision or currency units may matter; do not strip scale arbitrarily if it is part of the contract.

### 8.4. String Normalization and Locale

If keys are case-insensitive, normalize once in the constructor. When normalizing technical identifiers, `toUpperCase(Locale.ROOT)` avoids depending on the host machine's default locale.

Do not apply arbitrary normalization to all text. Personal names, display addresses, or natural-language content may follow different rules. Equality must reflect the domain's definition of equal values.

### 8.5. Consistent Null Handling

Do not leave one key dimension sometimes present and sometimes `null` without an explicit rule. In the `SalesKey` example, the constructor rejects blank regions and `null` months.

`Collectors.groupingBy` requires the classifier to produce non-`null` keys. If the classifier returns `null`, grouping can throw `NullPointerException`. Validate inputs or represent unknown states with an explicit domain value, such as an `UNKNOWN` enum constant, when appropriate for the domain.

## 9. Result Ordering and Map Immutability

The standard `groupingBy(classifier)` overload does not guarantee iteration order on the resulting map. If you need to present results ordered by region and then month, sort entries when reading:

```java
import java.util.Comparator;

Comparator<SalesAnalytics.SalesKey> order =
        Comparator.comparing(SalesAnalytics.SalesKey::region)
                .thenComparing(SalesAnalytics.SalesKey::month);

counts.entrySet().stream()
        .sorted(Map.Entry.comparingByKey(order))
        .forEach(entry -> System.out.println(
                entry.getKey() + " -> " + entry.getValue()));
```

You can supply a map factory in the `groupingBy(classifier, mapFactory, downstream)` overload if a specific map type is required. Even so, display ordering should be specified explicitly in the presentation layer or via a comparator rather than relying on unguaranteed behavior.

Maps and lists produced by `groupingBy` are typically mutable. If you need to return an unmodifiable snapshot:

```java
Map<SalesAnalytics.SalesKey, List<SalesAnalytics.Sale>> immutableGroups =
        grouped.entrySet().stream()
                .collect(Collectors.toUnmodifiableMap(
                        Map.Entry::getKey,
                        entry -> List.copyOf(entry.getValue())
                ));
```

`Collectors.toUnmodifiableMap` creates an unmodifiable map; `List.copyOf` creates an unmodifiable list for each group. In this example, both `SalesKey` and `Sale` contain only immutable types, so the resulting structure is suitable as a snapshot.

## 10. When Should You Use a Record Key?

Use a record as a composite key when:

- A group is defined by multiple clearly named and typed fields.
- Group equality matches component-based equality.
- Components have stable, immutable, or normalized values.
- The application needs to pass the key between methods or use it in a `Map`, cache, or set.
- A dedicated key type avoids duplicating string-concatenation and multi-field comparison logic.

Consider another approach when:

- There is only a single identifying dimension: use that component directly.
- Frequent hierarchical access is needed: nested maps may be easier to read.
- The key requires object identity or mutable state: a record key is usually unsuitable.
- Business equality differs from component equality: use a value object/class with intentional equality design.
- The key has mutable components or complex normalization rules: establish invariants before putting it into a map.

### Checklist

1. Does the record key contain the exact dimensions that define a group?
2. Do the components have suitable and stable data types?
3. Does the constructor normalize and validate required values?
4. Does the generated `equals()` match business equality?
5. Are there any array, mutable collection, or mutable object components?
6. Does the collector use an appropriate downstream collector to avoid retaining unnecessary data?
7. Do lookups construct record keys using the same normalization rules?
8. Have the ordering and mutability of the resulting map/lists been defined?

## 11. Practice Exercises

**Exercise 1 — Counting orders:** Create `CustomerMonthKey(long customerId, YearMonth month)`. Use `groupingBy` and `counting` to count orders per customer and month. Look up a customer's count using a newly constructed key.

**Exercise 2 — Inventory summary:** Create `WarehouseProductKey(String warehouse, String productCode)`. Normalize warehouse and product codes in the constructor. Group an inventory list by key and sum quantities with an appropriate downstream collector.

**Exercise 3 — Comparing with nested maps:** Using the same dataset, implement once with `Map<RegionMonthKey, List<Sale>>` and once with `Map<String, Map<YearMonth, List<Sale>>>`. Compare readability when looking up by both dimensions versus fetching all data for one region.

**Exercise 4 — Testing equality:** Try constructing keys with different casing, `BigDecimal` values with different scales, and a component list mutated after creation. Explain the equality outcomes and propose appropriate normalization or copying.

**Exercise 5 — Result snapshot:** Create an unmodifiable grouped map using `Collectors.toUnmodifiableMap` and `List.copyOf`. Test attempts to modify the map, modify a group list, and mutate the source list after grouping.

---

**Remember:** Records provide a clean, typed way to declare composite keys with value equality. Combined with `Collectors.groupingBy`, downstream collectors, and `Map.get()`, you can group and look up data across multiple dimensions without ad-hoc string concatenation or repetitive comparison logic. Key quality depends on choosing the right components, normalizing consistently, and keeping them stable throughout their lifetime as map keys.
