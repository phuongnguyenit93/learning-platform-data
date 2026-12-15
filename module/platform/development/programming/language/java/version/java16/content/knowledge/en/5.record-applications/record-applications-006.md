# Using Accessor Method References for Sorting and Mapping

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Record Applications. Records provide accessors matching component names, such as `title()`, `price()`, or `createdAt()`. In modern Java, these accessors can be passed directly as method references to `Comparator` and Stream operations, making sorting, extraction, and data transformation concise and type-safe.

## Objectives

After this lesson, you will be able to:

- Distinguish record accessors from JavaBeans-style getters.
- Use `RecordType::componentName` as a method reference in `Comparator.comparing`, `thenComparing`, and `Stream.map`.
- Sort by multiple criteria, handle ascending/descending order, and deal with `null` values.
- Choose specialized comparators for `int`, `long`, and `double` data.
- Map lists of records to lists of components, other records, or aggregated values.
- Recognize when a method reference is not clear enough and a lambda should be used instead.

## 1. Record Accessors and Method References

Given the declaration:

```java
public record Product(
        String code,
        String name,
        int price,
        int stock
) {}
```

Java generates public accessors named after the components: `code()`, `name()`, `price()`, and `stock()`. These are accessors, not getters prefixed with `get`. When calling directly, you write `product.name()`; when passing that method as behavior, you can use the method reference `Product::name`.

Example:

```java
List<String> names = products.stream()
        .map(Product::name)
        .toList();
```

`Product::name` refers to the `name()` accessor of a `Product` object. In the context of `map`, it corresponds to a function taking a `Product` and returning a `String`—namely `Function<Product, String>`.

### 1.1. Unbound `Type::instanceMethod` Method References

The syntax `Product::name` is an instance method reference not bound to a specific object. The Stream passes each element into that method:

```java
Function<Product, String> getName = Product::name;

Product product = new Product("P-01", "Keyboard", 750000, 12);
String name = getName.apply(product);

System.out.println(name); // Keyboard
```

Equivalent lambda form:

```java
Function<Product, String> getName = product -> product.name();
```

When a lambda merely calls one accessor and returns its result, a method reference is usually more concise and clarifies intent.

### 1.2. Bound `instance::method` Method References

If you already have a specific object, you can create a bound method reference:

```java
Product product = new Product("P-01", "Keyboard", 750000, 12);

Supplier<String> nameSupplier = product::name;

System.out.println(nameSupplier.get()); // Keyboard
```

| Syntax | Meaning | Typical functional interface |
|---|---|---|
| `Product::name` | Takes a `Product` and calls its accessor | `Function<Product, String>` |
| `product::name` | Calls the accessor on a specific `Product` | `Supplier<String>` |

In Stream pipelines, the element being processed changes on every item, so `Product::name` is normally the right form. `product::name` is useful when retrieving a value from one known instance.

## 2. Using Accessors as Sort Criteria

`Comparator.comparing` accepts a *key extractor* function. Record accessors satisfy this requirement directly.

Example sorting products by name:

```java
List<Product> byName = products.stream()
        .sorted(Comparator.comparing(Product::name))
        .toList();
```

Equivalent form:

```java
List<Product> byName = products.stream()
        .sorted(Comparator.comparing(product -> product.name()))
        .toList();
```

The method reference immediately highlights that the sort criterion is the `name` component. The `Comparator` is inferred from the Stream element type and the accessor's return type.

### 2.1. Sorting by Numeric Components

For `int` components, prefer `comparingInt`:

```java
List<Product> byPrice = products.stream()
        .sorted(Comparator.comparingInt(Product::price))
        .toList();
```

Specialized comparators:

| Component type | API |
|---|---|
| `int` | `Comparator.comparingInt` |
| `long` | `Comparator.comparingLong` |
| `double` | `Comparator.comparingDouble` |
| Object types like `String`, `BigDecimal`, `LocalDate` | `Comparator.comparing` |

Using specialized comparators avoids unnecessary boxing when comparing primitive values. For wrapper types such as `Integer` or `Long`, `comparing` works as well; specialized comparators require the extractor to return the corresponding primitive.

Example:

```java
public record Employee(
        long id,
        String name,
        int age,
        double rating
) {}
```

```java
employees.stream()
        .sorted(Comparator.comparingInt(Employee::age))
        .toList();

employees.stream()
        .sorted(Comparator.comparingLong(Employee::id))
        .toList();

employees.stream()
        .sorted(Comparator.comparingDouble(Employee::rating))
        .toList();
```

### 2.2. Passing a Custom Comparator

`Comparator.comparing` has an overload accepting a comparator for the component type. For example, sorting names case-insensitively:

```java
List<Product> byNameIgnoreCase = products.stream()
        .sorted(Comparator.comparing(
                Product::name,
                String.CASE_INSENSITIVE_ORDER
        ))
        .toList();
```

The supplied comparator governs how the component is compared; the accessor merely extracts the value to compare. This is helpful when business ordering differs from the data type's natural order.

## 3. Sorting by Multiple Accessors with `thenComparing`

Lists often need multiple sort criteria. For instance, sorting products by price ascending, then by name:

```java
List<Product> sorted = products.stream()
        .sorted(
                Comparator.comparingInt(Product::price)
                        .thenComparing(Product::name)
        )
        .toList();
```

Evaluation order:

1. Compare `price` first.
2. If two products have the same price, compare `name` next.
3. If both criteria are equal, the comparator treats the two elements as equivalent in ordering.

Multiple criteria can be chained:

```java
List<Employee> ranked = employees.stream()
        .sorted(
                Comparator.comparingInt(Employee::age)
                        .thenComparing(Employee::name)
                        .thenComparingLong(Employee::id)
        )
        .toList();
```

In this example, employees are sorted by age, then name, and finally ID. Criteria order matters: the first criterion has the highest precedence.

### 3.1. Descending Order

To reverse the entire comparator:

```java
List<Product> byPriceDescending = products.stream()
        .sorted(Comparator.comparingInt(Product::price).reversed())
        .toList();
```

If you need price descending but name ascending, reverse only the price criterion's comparator:

```java
Comparator<Product> comparator =
        Comparator.comparingInt(Product::price)
                .reversed()
                .thenComparing(Product::name);

List<Product> result = products.stream()
        .sorted(comparator)
        .toList();
```

Do not put `reversed()` at the end of the comparator chain in this case, as it would reverse both price and name ordering. Reverse only the specific criterion that should be descending.

### 3.2. Using Nested Accessors

Suppose an order contains a customer record:

```java
record Customer(String id, String name) {}

record Order(
        String orderCode,
        Customer customer,
        BigDecimal total
) {}
```

To sort orders by customer name, write:

```java
orders.stream()
        .sorted(Comparator.comparing(
                order -> order.customer().name()
        ))
        .toList();
```

You cannot write a method reference like `Order::customer.name`, because method reference syntax references a single method or constructor and cannot chain multiple accessors directly. Use a lambda for nested accessor chains. If this logic is reused in many places, you can define a named comparator or an appropriate computed accessor on the type.

## 4. Handling Nullable Components

`Comparator.comparing(Product::name)` assumes the returned value is comparable under the comparator used. If `name` can be `null`, natural ordering can throw `NullPointerException`.

If nulls are permitted and should appear at the end of the list:

```java
Comparator<Product> byNameNullLast =
        Comparator.comparing(
                Product::name,
                Comparator.nullsLast(Comparator.naturalOrder())
        );

List<Product> sorted = products.stream()
        .sorted(byNameNullLast)
        .toList();
```

If nulls should appear first:

```java
Comparator<Product> byNameNullFirst =
        Comparator.comparing(
                Product::name,
                Comparator.nullsFirst(Comparator.naturalOrder())
        );
```

This can be combined with subsequent criteria:

```java
Comparator<Product> comparator = Comparator
        .comparing(
                Product::name,
                Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
        )
        .thenComparingInt(Product::price);
```

Here, products with a null name are placed after named products; products with equal names are then compared by price.

For DTOs or value objects, it is usually better to decide explicitly which components are required and validate them in the constructor. Use null-aware comparators only when `null` is genuinely a valid state in the data.

## 5. Using Accessors with `Stream.map` to Extract Data

`map` transforms each source element into another value. A record accessor is a natural method reference when extracting a single component.

Extracting a list of names:

```java
List<String> names = products.stream()
        .map(Product::name)
        .toList();
```

Extracting a list of prices:

```java
List<Integer> prices = products.stream()
        .map(Product::price)
        .toList();
```

For primitive components, `mapToInt` avoids boxing when subsequent steps operate on an integer stream:

```java
int totalStock = products.stream()
        .mapToInt(Product::stock)
        .sum();
```

Similarly:

```java
long totalIds = employees.stream()
        .mapToLong(Employee::id)
        .sum();

double averageRating = employees.stream()
        .mapToDouble(Employee::rating)
        .average()
        .orElse(0.0);
```

Choose `mapToInt`, `mapToLong`, or `mapToDouble` when you need a numeric pipeline. If you need a list of boxed wrappers or want to continue object-based processing, `map` remains suitable.

### 5.1. Mapping to Another Record

Accessors are also commonly used as arguments to a target record's constructor:

```java
public record ProductView(String name, int price) {}

List<ProductView> views = products.stream()
        .map(product -> new ProductView(
                product.name(),
                product.price()
        ))
        .toList();
```

Here, a lambda is used because two accessors must be combined to invoke the constructor. When passing a single component or invoking an existing function, a method reference can be shorter. Constructors taking multiple fields typically call for a lambda or a factory method.

### 5.2. Combining Accessors with `map` and `flatMap`

If a record holds a list of child records, `map` extracts the child list, whereas `flatMap` flattens all child lists into a single Stream.

```java
record OrderLine(String sku, int quantity) {}

record Order(String code, List<OrderLine> lines) {}

List<OrderLine> allLines = orders.stream()
        .flatMap(order -> order.lines().stream())
        .toList();
```

`Order::lines` returns `List<OrderLine>`, so it cannot be passed directly to `flatMap` on a `Stream<Order>`, which expects a `Stream`. The lambda `order -> order.lines().stream()` performs both steps. If you prefer a method reference, you can reference a Stream-returning method defined on the type:

```java
record Order(String code, List<OrderLine> lines) {
    public Stream<OrderLine> lineStream() {
        return lines.stream();
    }
}

List<OrderLine> allLines = orders.stream()
        .flatMap(Order::lineStream)
        .toList();
```

Only add a method like `lineStream()` if it makes sense in the type's API; there is no need to add one merely to replace a short lambda.

## 6. Putting It Together: Sorting and Building a Product Report

The example below uses record accessors throughout: filtering in-stock products, sorting by stock descending and name ascending, and mapping to a report record.

```java
import java.util.Comparator;
import java.util.List;

public final class ProductReports {
    private ProductReports() {}

    public record Product(
            String code,
            String name,
            int price,
            int stock
    ) {}

    public record ProductReport(
            String code,
            String name,
            int stock
    ) {}

    public static List<ProductReport> availableProducts(List<Product> products) {
        return products.stream()
                .filter(product -> product.stock() > 0)
                .sorted(
                        Comparator.comparingInt(Product::stock)
                                .reversed()
                                .thenComparing(Product::name)
                )
                .map(product -> new ProductReport(
                        product.code(),
                        product.name(),
                        product.stock()
                ))
                .toList();
    }
}
```

Usage:

```java
List<ProductReports.Product> products = List.of(
        new ProductReports.Product("P-01", "Keyboard", 750000, 12),
        new ProductReports.Product("P-02", "Mouse", 250000, 30),
        new ProductReports.Product("P-03", "Monitor", 3200000, 0),
        new ProductReports.Product("P-04", "Headset", 950000, 12)
);

List<ProductReports.ProductReport> report =
        ProductReports.availableProducts(products);

report.forEach(System.out::println);
```

Output sorted by stock descending, then name ascending when stock ties:

| Code | Name | Stock |
|---|---|---:|
| P-02 | Mouse | 30 |
| P-04 | Headset | 12 |
| P-01 | Keyboard | 12 |

`Monitor` is excluded by `filter` because its stock is zero. The two products with stock 12 are ordered further by name. Finally, the pipeline converts `Product` to `ProductReport`, retaining only the components needed for reporting.

## 7. Comparator and Record Equality Are Distinct Concepts

A record generates `equals()`/`hashCode()` from all components. A `Comparator`, on the other hand, may inspect only one or a subset of components.

Example:

```java
Product first = new Product("P-01", "Keyboard", 750000, 12);
Product second = new Product("P-02", "Keyboard", 900000, 20);

System.out.println(first.equals(second)); // false

int comparison = Comparator.comparing(Product::name)
        .compare(first, second);

System.out.println(comparison); // 0
```

The two products differ under record equality because their code, price, and stock differ. Yet the comparator only compares names, so it returns 0.

This is valid when the goal is simply sorting by name. However, if you need a deterministic total order or want to distinguish products with identical names, add a tie-breaker criterion:

```java
Comparator<Product> byNameThenCode =
        Comparator.comparing(Product::name)
                .thenComparing(Product::code);
```

Do not assume a comparator returning 0 means two records are equal. It only means the two objects are equivalent with respect to the criteria that comparator inspects.

### 7.1. Stable Sorting and Order on Ties

`Stream.sorted(comparator)` is a stable sort for ordered streams: elements for which the comparator returns 0 retain their original relative order. For unordered streams, there is no guarantee of preserving that relative order.

If display order must be deterministic regardless of source order, add a unique tie-breaker such as code or ID. Do not rely on accidental source order or iteration order of unordered data structures.

## 8. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Writing `Product::getName` when the record only has component `name` | No matching accessor exists unless a getter was declared manually | Use `Product::name` |
| Treating `Product::name` as if it were a `String` | Confusing a method reference with a method call result | Call `product.name()` or use the reference in a functional context |
| Using `comparing` for primitive components needlessly | May introduce unnecessary boxing | Use `comparingInt`, `comparingLong`, `comparingDouble` |
| Calling `reversed()` at the end of a multi-criteria comparator | Reverses secondary criteria too | Reverse only the comparator for the specific descending criterion |
| Accessor returns null with natural order | Can throw `NullPointerException` | Validate data or use `nullsFirst`/`nullsLast` |
| Trying to write `Order::customer.name` | Method reference syntax does not support accessor chaining | Use lambda `order -> order.customer().name()` |
| Assuming comparator returning 0 means two records are equal | Confusing sort order with equality | Add a tie-breaker criterion when distinction is needed |
| Using `map` when the component is a collection and wanting a flat Stream | Results in a Stream of collections | Use `flatMap` with a Stream-producing lambda |

## 9. Checklist for Using Method References with Accessors

Before writing a pipeline, verify:

1. Does the accessor match the component name and return type?
2. Does the method reference match the functional signature expected by `map`, `comparing`, or the target API?
3. Should you use `comparingInt`/`comparingLong`/`comparingDouble` or `comparing`?
4. Does the comparator need an extra `thenComparing` tie-breaker?
5. Is ascending/descending order reversed on the right criterion?
6. Can any component be null, and where should null appear?
7. When accessing nested components, is a lambda clearer than a method reference?
8. Does `Stream.toList()`'s unmodifiable list result match your requirements?

## 10. Practice Exercises

**Exercise 1 — Sorting employees:** Create `Employee(id, name, department, age, salary)`. Sort by department ascending, salary descending, and name ascending. Use accessor method references for single criteria.

**Exercise 2 — Data extraction:** From a list of `Product`, use `map(Product::name)` to build a list of names and `mapToInt(Product::stock)` to sum total stock. Compare the two pipeline styles.

**Exercise 3 — Null handling:** Create a record with a nullable `nickname` component. Sort nulls last, then sort by ID. Explain the role of `Comparator.nullsLast`.

**Exercise 4 — DTO mapping:** Create `OrderView` from `Order` by extracting order code, customer name, and total amount. Use a lambda where multiple accessors are combined, and explain why `Order::customer.name` is invalid.

**Exercise 5 — Comparator vs. equality:** Create two records with the same name but different other components. Show that a name-only comparator returns 0 even when `equals()` returns false; then add a tie-breaker criterion to distinguish them.

---

**Remember:** Record accessors can be passed directly as method references such as `Product::name` or `Product::price`. Combining them with `Comparator.comparing`, `thenComparing`, and `Stream.map` keeps sorting, extraction, and transformation pipelines clean. Choose comparators suited to component types, handle nulls intentionally, and add tie-breakers when deterministic ordering is required.
