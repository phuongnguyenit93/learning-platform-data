# Using Records with Streams and Supported Library APIs (Java 17+)

## 1. Objectives and Scope

A `record` is a Java **data-carrier class type**. It is well-suited for passing structured records through a `Stream` pipeline, grouping results, representing composite keys, serving as API DTOs, and acting as result objects when libraries support records.

Example:

```java
record OrderItem(String product, int quantity, long unitPrice) {
    long total() {
        return (long) quantity * unitPrice;
    }
}
```

For this record, Java automatically provides the accessors `product()`, `quantity()`, and `unitPrice()`, along with `equals`, `hashCode`, and `toString` based on the record components. These methods make very convenient **method references** when working with Streams:

```java
// Snippet inside a method, given List<OrderItem> items:
List<String> products = items.stream()
        .map(OrderItem::product)
        .distinct()
        .sorted()
        .toList();
```

Key points:

- **Streams do not need a special API for records.** A record is still a regular Java object; `map`, `filter`, `sorted`, `collect`, and `groupingBy` work normally.
- Record accessors are named `component()`, such as `product()`, rather than assuming `getProduct()` as in JavaBeans conventions.
- Records are well-suited for **result values** and **record keys** when components carry value semantics and have stable `equals`/`hashCode`.
- A third-party library outside the JDK can automatically read/write records only when **the library's version and mapping mechanism** support record constructors and component metadata.

**Version:** records became official in **Java 16**. The exercises run standalone on **Java 17+** and use only APIs still present in modern Java. No `--enable-preview` or Java 14 preview record syntax is needed.

## 2. Using Records in a Stream Pipeline

Suppose we have the record:

```java
record Sale(String region, String product, int quantity, int unitPrice) {
    long total() {
        return (long) quantity * unitPrice;
    }
}
```

Each `Sale` carries the data belonging to one transaction. Calling `Sale::quantity`, `Sale::region`, or `Sale::total` references no-argument instance methods and uses their return values in the pipeline.

| Operation | Role | Example with record |
| --- | --- | --- |
| `filter` | Keeps records matching a condition | `.filter(s -> s.quantity() >= 3)` |
| `map` | Transforms a record into another value or record | `.map(s -> new SaleView(s.product(), s.quantity()))` |
| `mapToLong` | Converts to a primitive `LongStream` for aggregation | `.mapToLong(Sale::total).sum()` |
| `sorted` | Sorts by a component or criterion | `.sorted(Comparator.comparing(Sale::product))` |
| `distinct` | Removes duplicates based on `equals` | `.distinct()` |
| `collect` | Builds maps, groups, or statistics | `.collect(Collectors.groupingBy(Sale::region))` |
| `toList` | Collects results into a list | `.toList()` (Java 16+) |

Records **do not implement `Comparable` by default**. Calling parameterless `sorted()` requires elements to have a compatible natural ordering; for custom records, you usually pass an explicit `Comparator`.

### 2.1. From Raw Data to a Result Record

Instead of returning `Object[]` or cryptic index-based lists, you can create a record describing the display data:

```java
record SaleView(String product, int quantity) {}

// Snippet inside a method that has List<Sale> sales:
List<SaleView> large = sales.stream()
        .filter(s -> s.quantity() >= 3)
        .map(s -> new SaleView(s.product(), s.quantity()))
        .sorted(Comparator.comparing(SaleView::product)
                .thenComparingInt(SaleView::quantity))
        .toList();
```

`filter` keeps orders with at least 3 items; `map` creates a new DTO; `sorted` orders by product then quantity. There are no setters or mutations of component fields: each element is transformed into **another record**.

**Note on `toList()`:** `Stream.toList()` returns an **unmodifiable** list. It preserves *encounter order* if the input stream is ordered. Do not assume the result is an `ArrayList` or supports `add`. `Collectors.toList()` has its own contract, making **no guarantee** about the returned type or mutability; if you definitely need a mutable list, use `collect(Collectors.toCollection(ArrayList::new))`. When an unmodifiable list is explicitly desired, `Stream.toList()` and `Collectors.toUnmodifiableList()` differ in contract (for example, `toUnmodifiableList` rejects `null` elements).

### 2.2. Aggregating Numeric Data

Regular methods on a record work just like accessors in method references:

```java
long totalRevenue = sales.stream()
        .mapToLong(Sale::total)
        .sum();
```

`mapToLong` avoids boxing into a `Stream<Long>` at every step; `sum()` is the terminal operation. When multiplying two `int` values to obtain a `long`, cast **before** multiplying—`(long) quantity * unitPrice`—to prevent `int` multiplication from overflowing before widening to `long`.

## 3. Grouping by Component and Using Composite Keys

### 3.1. `groupingBy` with a Single Component

```java
Map<String, Long> unitsByRegion = sales.stream()
        .collect(Collectors.groupingBy(
                Sale::region,
                TreeMap::new,
                Collectors.summingLong(Sale::quantity)));
```

- `Sale::region` produces the `String` group key.
- `summingLong(Sale::quantity)` sums quantities per region.
- `TreeMap::new` builds a map with keys sorted ascending so the example output has a stable order. If ordering is not required, you can use `groupingBy(Sale::region, ...)` and **not rely on the iteration order** of the returned map.

With inputs validated so `region != null`, grouping behaves consistently. Do not assume `groupingBy` handles `null` keys smoothly; validate inputs to avoid runtime errors from invalid grouping keys.

### 3.2. Using a Record as a Composite Key

When grouping by **multiple components**, a record is a cleaner key type than string concatenation such as `region + "|" + product`:

```java
record RegionProduct(String region, String product) {}

// Excerpt:
Map<RegionProduct, Long> revenueByKey = sales.stream()
        .collect(Collectors.groupingBy(
                s -> new RegionProduct(s.region(), s.product()),
                Collectors.summingLong(Sale::total)));

long revenue = revenueByKey.get(
        new RegionProduct("HN", "Book"));
```

`RegionProduct("HN", "Book")` serves as a key based on the **values of both components** thanks to the automatically generated `equals`/`hashCode`. When looking up with **another record instance holding equivalent component values**, `Map.get` still finds the entry. You do not need to write a custom key class and boilerplate comparison methods.

**Important condition:** key components must have proper and **stable** `equals`/`hashCode` semantics. If a key record contains an array or a mutable object, mutating internal data can break map lookups. For arrays, the auto-generated `equals` compares array references rather than element contents, so do not treat `record ArrayKey(byte[] bytes)` as a safe content-based key without explicit defensive copying and custom `equals`/`hashCode`.

### 3.3. Computing Multiple Aggregates with `teeing`

`Collectors.teeing` (Java 12+) combines **two downstream collectors** and produces one result via a merger function. A record is convenient for holding that combined result:

```java
record RegionStats(long units, long revenue) {}

Map<String, RegionStats> byRegion = sales.stream()
        .collect(Collectors.groupingBy(
                Sale::region,
                TreeMap::new,
                Collectors.teeing(
                        Collectors.summingLong(Sale::quantity),
                        Collectors.summingLong(Sale::total),
                        RegionStats::new)));
```

Within each group, the first collector totals units and the second totals revenue; `RegionStats::new` is a **constructor reference** creating the record with the two components `units` and `revenue`. There is no need to open multiple separate streams to compute each aggregate.

## 4. `toMap` and Duplicate Keys: Need a Merge Function

If `product` is used as the key, multiple records may share the same product. The statement below can throw `IllegalStateException` when two elements produce the same key:

```java
// INTENTIONALLY MISSING MERGE FUNCTION when product appears multiple times:
Map<String, Long> bad = sales.stream()
        .collect(Collectors.toMap(
                Sale::product,
                Sale::total));
```

How to handle it when business logic wants to sum revenue per product:

```java
Map<String, Long> byProduct = sales.stream()
        .collect(Collectors.toMap(
                Sale::product,
                Sale::total,
                Long::sum,
                TreeMap::new));
```

`Long::sum` is invoked on duplicate keys and adds the two values. This is an explicit domain choice; if you want to retain **all** records per key, use `groupingBy` to produce `Map<String, List<Sale>>` rather than letting `toMap` drop elements.

If you need to keep only the old or new value, pass an appropriate merge function, but base the decision on data rules. **Records do not make key collisions disappear:** records themselves provide value comparison, while duplicate-key handling in `toMap` must still be specified.

## 5. Complete Java 17+ Program to Run and Observe

Save the code verbatim as **`RecordStreamDemo.java`**:

```java
import java.lang.reflect.RecordComponent;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class RecordStreamDemo {
    record Sale(String region, String product, int quantity, int unitPrice) {
        Sale {
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(product, "product");
            if (quantity <= 0 || unitPrice < 0) {
                throw new IllegalArgumentException("invalid sale");
            }
        }

        long total() {
            return (long) quantity * unitPrice;
        }
    }

    record RegionProduct(String region, String product) {}
    record SaleView(String product, int quantity) {}
    record RegionStats(long units, long revenue) {}

    public static void main(String[] args) {
        List<Sale> sales = List.of(
                new Sale("HN", "Book", 2, 100),
                new Sale("HCM", "Pen", 5, 10),
                new Sale("HN", "Book", 1, 100),
                new Sale("HCM", "Book", 3, 100),
                new Sale("HN", "Pen", 4, 10)
        );

        List<SaleView> large = sales.stream()
                .filter(s -> s.quantity() >= 3)
                .map(s -> new SaleView(s.product(), s.quantity()))
                .sorted(Comparator.comparing(SaleView::product)
                        .thenComparingInt(SaleView::quantity))
                .toList();
        System.out.println("large=" + large);

        long grandTotal = sales.stream().mapToLong(Sale::total).sum();
        System.out.println("grandTotal=" + grandTotal);

        Map<String, RegionStats> byRegion = sales.stream().collect(
                Collectors.groupingBy(Sale::region, TreeMap::new,
                        Collectors.teeing(
                                Collectors.summingLong(Sale::quantity),
                                Collectors.summingLong(Sale::total),
                                RegionStats::new)));
        System.out.println("byRegion=" + byRegion);

        Map<RegionProduct, Long> byCompositeKey = sales.stream().collect(
                Collectors.groupingBy(
                        s -> new RegionProduct(s.region(), s.product()),
                        Collectors.summingLong(Sale::total)));
        System.out.println("hnBook=" + byCompositeKey.get(
                new RegionProduct("HN", "Book")));

        Map<String, Long> byProduct = sales.stream().collect(
                Collectors.toMap(Sale::product, Sale::total,
                        Long::sum, TreeMap::new));
        System.out.println("byProduct=" + byProduct);

        System.out.println("isRecord=" + Sale.class.isRecord());
        String fields = Arrays.stream(Sale.class.getRecordComponents())
                .map(RecordComponent::getName)
                .collect(Collectors.joining(","));
        System.out.println("components=" + fields);

        try {
            large.add(new SaleView("Test", 1));
        } catch (UnsupportedOperationException expected) {
            System.out.println("large is unmodifiable");
        }
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac --release 17 RecordStreamDemo.java
java RecordStreamDemo
```

Verified output:

```text
large=[SaleView[product=Book, quantity=3], SaleView[product=Pen, quantity=4], SaleView[product=Pen, quantity=5]]
grandTotal=690
byRegion={HCM=RegionStats[units=8, revenue=350], HN=RegionStats[units=7, revenue=340]}
hnBook=300
byProduct={Book=600, Pen=90}
isRecord=true
components=region,product,quantity,unitPrice
large is unmodifiable
```

### Breakdown of the Results

1. **`large`:** retains only elements with `quantity >= 3`, maps to `SaleView`, then sorts by `product` and `quantity`. `SaleView[...]` is the `toString()` representation provided by the record.
2. **`grandTotal=690`:** 200 + 50 + 100 + 300 + 40, computed using `mapToLong` and `sum`.
3. **`byRegion`:** HCM has 8 units / 350 revenue; HN has 7 units / 340 revenue. `TreeMap` orders keys as HCM then HN, while `RegionStats` holds the aggregated stats.
4. **`hnBook=300`:** the key `RegionProduct("HN", "Book")` matches by value the key built during `groupingBy`, retrieving 200 + 100.
5. **`byProduct`:** thanks to `Long::sum`, `Book` entries are summed to 600 and `Pen` entries to 90. Without a merge function, `toMap` would fail on duplicate keys.
6. **`isRecord=true`:** JDK reflection recognizes `Sale` as a record.
7. **`components=...`:** record components are returned in header declaration order.
8. **`large is unmodifiable`:** the list returned by `Stream.toList()` does not allow `add`.

This is a **complete JDK-only example**, so it requires no Jackson, Spring, or third-party dependencies to run.

## 6. Standard JDK APIs Supporting Records Directly

| API | How it applies | Things to keep in mind |
| --- | --- | --- |
| `java.util.stream.Stream` | Processes records like any element, using method references to accessors | Pipelines are lazy until the terminal operation; streams cannot be reused after a terminal operation |
| `java.util.stream.Collectors` | `groupingBy`, `mapping`, `summingLong`, `teeing`, `toMap`, `toUnmodifiableList` | Provide a merge function for duplicate keys; choice of map/list affects mutability and ordering |
| `java.util.Comparator` | `comparing(RecordType::component)` and `thenComparing...` | Records have no automatic natural ordering |
| `java.util.Map` and `Set` | Records as keys or elements when `equals`/`hashCode` are sound | Avoid mutable components that alter hash/equality |
| `java.util.Optional` | Record values that may be absent after `findFirst`, `max`, `min` | Check `isPresent`/`orElse`/`map` rather than calling `get` unconditionally |
| `java.lang.Class` | `isRecord()` and `getRecordComponents()` | Reflection on the **declared type**; does not guarantee a library knows how to deserialize it |
| `java.lang.reflect.RecordComponent` | `getName()`, `getType()`, `getAccessor()` | Part of reflection; check module/access permissions for deep access and do not assume external formats auto-support it |

### 6.1. Record Reflection: Metadata for Libraries to Inspect

For `record Product(String sku, int stock) {}`:

```java
System.out.println(Product.class.isRecord()); // true
for (java.lang.reflect.RecordComponent component
        : Product.class.getRecordComponents()) {
    System.out.println(component.getName()
            + ": " + component.getType().getSimpleName());
}
```

This is an **illustrative snippet inside a method** after `Product` is declared. It prints component names in order: `sku: String`, `stock: int`. `Class.getRecordComponents()` is one of the standard APIs enabling mappers, serializers, validators, or libraries to discover record structure when designed to do so.

**Do not equate "the JDK has reflection for records" with "every library automatically supports records".** Each framework has its own rules for constructor mapping, annotations, nullability, and version compatibility. Libraries that understand only JavaBeans `getX()/setX()` may require a version upgrade or adapter because records generate no setters and default accessors are named `x()`.

## 7. JSON: Jackson Supports Records in Compatible Versions

**Jackson Databind** is a non-JDK library for reading and writing JSON. Jackson 2.12 introduced official support for `java.lang.Record`; newer versions also require checking the corresponding documentation, configuration, and dependency alignment in your application.

Example **illustrating Jackson 2.x integration with record support** (not JDK-only code; requires compatible `jackson-databind` dependency):

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public class JacksonRecordExample {
    public record OrderDto(String id, int quantity) {}

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        OrderDto source = new OrderDto("A-7", 3);
        String json = mapper.writeValueAsString(source);
        OrderDto restored = mapper.readValue(json, OrderDto.class);

        System.out.println(json);
        System.out.println(restored.equals(source));
    }
}
```

When the library is configured to support records, the JSON contains two properties corresponding to `id` and `quantity`; Jackson can invoke the canonical constructor to reconstruct `OrderDto`. The example does not pin down property ordering in the JSON string because output ordering can depend on configuration. `restored.equals(source)` evaluates to `true` when mapping preserves all component values.

Practical notes:

- Verify a **Jackson version** compatible with your JDK and framework; do not mix major versions or mismatched package imports.
- The Jackson 2.x APIs in this example use package `com.fasterxml.jackson.databind`; when using another major version, follow that version's official API documentation.
- Default JSON field names typically match component names; when different property names are needed, check how annotations like `@JsonProperty` and creator handling work in the chosen version.
- A record's canonical or compact constructor may validate inputs; if JSON is missing a property, passes `null`, or yields an invalid primitive default for business rules, deserialization can fail. Handle and test missing/invalid input cases.
- Records with generic components, date/time types, polymorphism, or custom serialization require appropriate configuration and type metadata; do not claim "every record automatically deserializes" in all scenarios.

Information on Jackson's record support is noted in the [Jackson 2.12 release notes](https://github.com/FasterXML/jackson/wiki/Jackson-Release-2.12).

## 8. Spring Data JPA: Records as DTO Projections, Not Entities

In the Spring Data JPA ecosystem, records are a good fit for **class-based projections/DTOs** representing a selected subset of queried attributes.

Example **illustrating integration in a Spring Data JPA project with configured entities and repositories**:

```java
// DTO record:
public record NamesOnly(String firstname, String lastname) {}

// Repository sketch; PersonEntity is an entity defined separately:
interface PersonRepository
        extends org.springframework.data.repository.Repository<PersonEntity, Long> {
    java.util.List<NamesOnly> findByLastname(String lastname);
}
```

This is an **integration sketch**, not a standalone source file compiled with JDK alone. It requires `PersonEntity`, JPA configuration, and actual Spring Data JPA dependencies. When the framework/version supports that projection style, the record constructor turns the selected columns into typed DTOs with standard `equals`/`hashCode`/`toString`.

**Important distinction:**

- **DTO/projection:** a record can serve as the return type of a repository method or query result class when supported by the framework.
- **JPA `@Entity`:** according to Jakarta Persistence, **do not use records as entities**; records are `final` and incompatible with the entity contract (such as a no-arg constructor and managed mutable state). When an entity with lifecycle and mutable state is needed, use a standard entity class and map to a record DTO at the application boundary.
- For manual `@Query` queries, native queries, or mismatched field names, verify constructor expression rules, aliases, mapping, and parameter order/types in your Spring Data JPA / JPA provider version.

Official documentation: [Spring Data JPA — Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html) and [Jakarta Persistence — `Entity`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/Entity.html).

## 9. Safe Workflow Combining Records, Streams, and APIs

A common pipeline looks like:

1. **Receive data from a source** (HTTP, database, file, or integration library) and map it into a record DTO with clear components.
2. **Validate/normalize inputs** in a compact constructor if the record contract requires non-null values, valid numbers, or defensively copied lists.
3. **Process with Streams** using `filter`, `map`, `groupingBy`, `sorted`, and aggregations; use `RecordType::component` method references and avoid looking for setters.
4. **Produce result records** with business-meaningful component names; use constructor references when convenient with collectors.
5. **Emit to APIs** through a mapper/serializer **that supports records**. Test round-trip conversion, missing fields, and component names.
6. **Verify result stability**: ordering, mutability, duplicate-key handling, arithmetic overflow, and parallel execution behavior if used.

Architectural example: `PersonEntity` (JPA entity) → Spring Data projection `NamesOnly` (record) → Stream filtering/transformation → response DTO record → Jackson serialization. At each boundary, use supporting library versions and follow constructor/component mapping rules.

### 9.1. Are Records Deeply Immutable Automatically?

**No.** Primitive or immutable components (such as `String`) generally yield records with stable value semantics. However:

```java
record Tags(List<String> values) {}

List<String> mutable = new java.util.ArrayList<>(List.of("java"));
Tags tags = new Tags(mutable);
mutable.add("updated");
System.out.println(tags.values()); // [java, updated]
```

The `values` field is `private final`, yet the referenced list can still be modified. If the record is a DTO that must stay stable:

```java
record Tags(List<String> values) {
    Tags {
        values = List.copyOf(values);
    }
}
```

`List.copyOf` makes the list structure unmodifiable, and that copy will not change when the caller mutates the input collection afterward. It is still a **shallow copy**; if elements are mutable objects, additional element-level design is required.

### 9.2. Side Effects, Single-Use Streams, and Parallel Streams

Functions passed to `map`/`filter` should avoid mutating external state so the pipeline stays predictable and safer across execution strategies. Streams are **single-use**: after a terminal operation like `toList()` or `collect()`, call `sales.stream()` again to create a fresh stream if you need another pass.

`parallelStream()` does not automatically improve performance. When running in parallel, avoid mutating shared `ArrayList`/`HashMap` instances from lambdas; choose proper collectors and benchmark performance. `Stream.toList()` preserves encounter order when present, whereas `Map` ordering depends on the collector/map implementation. In the runnable example, `TreeMap` gives the map output a deterministic order for verification.

## 10. Common Errors

### Error A — Calling `getProduct()` on a Record Without Declaring It

```java
record Sale(String product) {}
// Sale s = new Sale("Book");
// s.getProduct(); // ERROR: default accessor is product()
```

Use `s.product()` or `Sale::product`. Frameworks relying on JavaBeans conventions may not automatically recognize record accessor names; they need record support or explicit mapping.

### Error B — Forgetting the Merge Function in `Collectors.toMap`

With multiple `Sale` entries having `product="Book"`, `toMap(Sale::product, Sale::total)` throws `IllegalStateException` on duplicate keys. If you want to sum, add `Long::sum`; if you want to keep multiple records, use `groupingBy`.

### Error C — Assuming Records Always Have Natural Ordering

`sales.stream().sorted()` can throw `ClassCastException` at runtime if the record does not implement `Comparable`. Use `sorted(Comparator.comparing(Sale::region).thenComparing(Sale::product))` or another business-appropriate order.

### Error D — Expecting `Stream.toList()` to Be Modifiable

Calling `list.add(...)` on the result of `Stream.toList()` throws `UnsupportedOperationException`. If you need a modifiable `ArrayList`, collect with `collect(Collectors.toCollection(ArrayList::new))`.

### Error E — Using a Mutable Record Key in a Map

Records containing arrays or mutable objects do not automatically provide stable key semantics. Prefer immutable components, defensive copying, and custom `equals`/`hashCode` when specialized content equality (such as for arrays) is required.

### Error F — Treating a Record DTO as an `@Entity`

Jakarta Persistence does not allow records as `@Entity` classes. Keep entities as standard classes and use records for DTOs/projections where supported by the library. Note that provider-specific quirks do not replace portable JPA contracts.

### Error G — Believing Every JSON Framework Supports Records

Java records do not create JSON support by themselves. Libraries may require compatible versions, constructor mapping, and annotations; test serialization and deserialization on the exact deployed version.

## 11. Self-Check Exercises

**Question 1.** Is `record Key(String group, int id) {}` suitable as a `Map` key when both components are immutable?

**Answer:** Yes. Two records with equal `group` and `id` compare equal by component values, so `Map.get(new Key("A", 1))` can find an entry inserted with a different `new Key("A", 1)` instance.

**Question 2.** Why can `sales.stream().map(Sale::total).reduce(0L, Long::sum)` be written more cleanly as `mapToLong(Sale::total).sum()`?

**Answer:** Both express summing revenue; `mapToLong` uses a primitive stream and avoids boxing `Long` for every element. Ensure `total()` returns `long` properly.

**Question 3.** Does `record UserDto(String name) {}` automatically provide a `getName()` method for JavaBeans-based libraries?

**Answer:** No. The default accessor is `name()`. Choose a library with record support or add compatible mapping as needed.

**Question 4.** Do `Stream.toList()` and `Collectors.toList()` share the same mutability guarantee?

**Answer:** No. `Stream.toList()` guarantees an unmodifiable list; `Collectors.toList()` makes no guarantee on mutability or list implementation type. If a specific type is required, use `toCollection`.

**Question 5.** Can a record be used as a JPA entity or as a Spring Data DTO projection?

**Answer:** A record is **not** a valid portable JPA `@Entity`. Spring Data JPA does support records as **class-based DTO projections**, depending on query type, mapping, version, and configuration.

**Question 6.** In `toMap(Sale::product, Sale::total)`, why can two distinct `Sale` records still cause a duplicate-key error?

**Answer:** The chosen key is only `product`. Two different `Sale` instances can share the same product and therefore produce the same `String` key. You must specify a merge function or group into a list according to business rules.

## 12. Implementation Checklist

- [ ] Use records for values/DTOs with meaningful components; call accessors as `component()`.
- [ ] Use `map` to produce new result records rather than looking for setters to mutate old records.
- [ ] Specify sorting/comparators and encounter order when output order matters.
- [ ] For `toMap` where duplicate keys are possible, supply a merge function; for composite keys, consider records with immutable components.
- [ ] Choose list/map implementations according to mutability, null, and ordering requirements. Do not assume `Collectors.toList()` returns an `ArrayList`.
- [ ] Use `mapToLong` for revenue totals and check arithmetic types to prevent overflow.
- [ ] Defensively copy mutable components when stable values are required; records provide only shallow immutability.
- [ ] Verify record support in the actual versions of Spring Data/Jackson/frameworks in use, without assuming setters or no-arg constructors.
- [ ] Use records as Spring Data DTOs/projections where suitable; keep JPA entities aligned with JPA requirements.
- [ ] Test the full path JSON/DB → record → Stream → DTO → JSON in the application environment.

## Applicable References

- [Oracle — Java SE 25 Stream API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): `map`, `filter`, `sorted`, `toList`, and ordering/mutability contracts.
- [Oracle — Java SE 25 Collectors API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html): `groupingBy`, `teeing`, `summingLong`, `toMap`.
- [Oracle — Java SE 25 Class API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): `isRecord()` and `getRecordComponents()`.
- [Oracle — Java SE 17 Record Classes](https://docs.oracle.com/en/java/javase/17/language/records.html): record fields/accessors/constructors and official record semantics.
- [FasterXML — Jackson 2.12 Release](https://github.com/FasterXML/jackson/wiki/Jackson-Release-2.12): milestone adding `java.lang.Record` support.
- [Spring Data JPA — Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html): records as class-based DTO projections.
- [Jakarta Persistence API — Entity](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/Entity.html): entity validity requirements, including excluding records.