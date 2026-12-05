# Domain Wrappers Accepting Streamable and Framework Recognition Rules

## 1. Why Return a Domain Wrapper?

A multi-result query typically returns `List<Invoice>`. If several places compute the total amount or filter invoices using the same rules, those operations easily get duplicated across services.

A domain wrapper like `Invoices` gives a name to the entire result set and provides a business-oriented API:

```java
Invoices invoices = repository.findByStatusOrderByIdAsc("PENDING");

BigDecimal total = invoices.totalAmountVnd();
Invoices largeInvoices = invoices.atLeast(new BigDecimal("100000"));
```

Here, `Invoice` represents one invoice, while `Invoices` represents a queried group of invoices. The wrapper is not a new entity to persist to the database.

Spring Data Commons has a mechanism that lets you use this kind of wrapper directly as a query method return type. The goal of this lesson is to understand the recognition contract and design wrappers that work properly within that scope.

## 2. Two Core Recognition Conditions

According to [Spring Data Commons — Returning Custom Streamable Wrapper Types](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.collections-and-iterables.streamable-wrapper), a wrapper must:

1. Implement `org.springframework.data.util.Streamable<T>`.
2. Provide a constructor taking `Streamable`, or a static factory named `of` or `valueOf` taking `Streamable`.

One of the following entry point forms is sufficient for wrapper creation:

```java
public Invoices(Streamable<Invoice> source)

// Or:
public static Invoices of(Streamable<Invoice> source)

// Or:
public static Invoices valueOf(Streamable<Invoice> source)
```

These are illustrative alternative signatures, not declarations to place simultaneously into a Java file without method bodies.

Beyond the entry point, the class must implement the element-iteration contract. The usual approach is holding a `Streamable<Invoice>` and delegating `iterator()` to it.

No dedicated annotation is required to mark a wrapper for this mechanism. Plural class naming only helps readers; the framework relies on the type and an eligible object creation entry point.

### 2.1. Why Having Only a Field Is Not Enough

The following declaration merely expresses data containment:

```java
final class Invoices {
    private final Streamable<Invoice> source;

    public Invoices(Streamable<Invoice> source) {
        this.source = source;
    }
}
```

This class does not implement `Streamable<Invoice>`, so it fails to meet both conditions. Similarly, implementing `Iterable<Invoice>` alone does not replace the `Streamable` implementation requirement of the wrapper mechanism covered here.

### 2.2. Factory Names and Parameter Types Matter

| Sole entry point provided | Evaluation under this lesson's contract |
|---|---|
| Constructor `Invoices(Streamable<Invoice>)` | Valid parameter type |
| Static `Invoices of(Streamable<Invoice>)` | Valid name and parameter type |
| Static `Invoices valueOf(Streamable<Invoice>)` | Valid name and parameter type |
| Static `Invoices from(Streamable<Invoice>)` | `from` is not one of the two documented factory names |
| Static `Invoices of(List<Invoice>)` | Not the required `Streamable`-accepting entry point |
| Static `Invoices of(Stream<Invoice>)` | Confuses Java `Stream` with Spring Data `Streamable` |
| Instance method `Invoices of(Streamable<Invoice>)` | Not a static factory |
| Constructor `Invoices(Streamable<Invoice>, String currency)` | Requires an extra argument that the wrapper creation contract does not supply |
| Builder only | A builder does not act as a constructor/factory under this contract |

The table assumes the class has no other valid constructor or factory. When designing a wrapper, expose one clear entry point returning the wrapper type itself; avoid relying on how the framework picks among multiple overloads.

## 3. What Does Streamable Provide?

`Streamable<T>` extends `Iterable<T>` and `Supplier<Stream<T>>`. It provides utility methods such as `stream()`, `map()`, `filter()`, `and()`, and `toList()`; `stream()` creates a non-parallel stream over the underlying data by default. See the [Streamable Javadoc](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/util/Streamable.html).

For a wrapper, the only implementation typically required is:

```java
@Override
public Iterator<Invoice> iterator() {
    return source.iterator();
}
```

The default methods rely on this iteration capability. However, the word `Streamable` does not guarantee lazy database querying, does not automatically open a cursor, and does not promise constant memory.

Distinguish the layers of behavior:

| Component | Responsibility |
|---|---|
| Query method | Selects data according to store-supported predicates and ordering |
| Result conversion mechanism | Creates the appropriate wrapper from the result set |
| `Streamable` | Provides iteration and transformation over the element collection |
| Domain wrapper | Gives business naming and encapsulates operations over the result set |
| Service | Coordinates transactions, authorization, and side-effecting business steps |

A `filter` call invoked on a wrapper is a Java operation over the wrapper's data source. It does not automatically append a `WHERE` clause to the query already executed by the repository.

## 4. Complete Example of an Invoices Wrapper

### 4.1. Data Contract of the Example

Assume `Invoice` is already an entity mapped appropriately for the store and has these properties:

| Property | Type | Assumption |
|---|---|---|
| `id` | `Long` | Invoice identifier |
| `status` | `String` | For example `PENDING`, `PAID` |
| `amountVnd` | `BigDecimal` | Non-null, non-negative, all in VND |

The entity provides `getId()`, `getStatus()`, and `getAmountVnd()`. Entity mapping depends on the store, while the wrapper below uses no JPA or MongoDB annotations.

Fixing the currency unit to VND makes addition meaningful in the example. If data includes multiple currencies, separate grouping or currency-conversion rules are needed; do not add amounts in different currencies into a single sum.

### 4.2. Implementation Using a Static Factory

```java
import java.math.BigDecimal;
import java.util.Iterator;
import java.util.Objects;

import org.springframework.data.util.Streamable;

public final class Invoices implements Streamable<Invoice> {

    private final Streamable<Invoice> source;

    private Invoices(Streamable<Invoice> source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    public static Invoices of(Streamable<Invoice> source) {
        return new Invoices(source);
    }

    @Override
    public Iterator<Invoice> iterator() {
        return source.iterator();
    }

    public BigDecimal totalAmountVnd() {
        return stream()
                .map(Invoice::getAmountVnd)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public Invoices atLeast(BigDecimal minimumAmountVnd) {
        Objects.requireNonNull(minimumAmountVnd, "minimumAmountVnd");

        if (minimumAmountVnd.signum() < 0) {
            throw new IllegalArgumentException(
                    "minimumAmountVnd must not be negative");
        }

        return Invoices.of(filter(invoice ->
                invoice.getAmountVnd()
                        .compareTo(minimumAmountVnd) >= 0));
    }
}
```

The exposed creation entry point is `of(Streamable<Invoice>)`. The private constructor supports the factory implementation. There is no need to both make the constructor public and expose two different factories.

`iterator()` delegates iteration to the wrapped source. `totalAmountVnd()` sums the amounts of the current elements. `atLeast()` adds business semantics and returns a new `Invoices`.

The total is recalculated on each call. This avoids keeping a cached total that goes stale if underlying entities change.

### 4.3. Repository Declaration

```java
import org.springframework.data.repository.Repository;

public interface InvoiceRepository extends Repository<Invoice, Long> {

    Invoices findByStatusOrderByIdAsc(String status);
}
```

The repository declares the entity as `Invoice`, not `Invoices`. The `findByStatusOrderByIdAsc` name describes the query; the return type describes how the result set is delivered to the caller.

The example assumes the store and version in use support this return type. Commons' list of return types is a general contract; verify concrete support in your store module. See [Repository query return types](https://docs.spring.io/spring-data/commons/reference/repositories/query-return-types-reference.html).

Conceptually, the processing flow can be understood as:

```text
Repository caller
        |
        v
Execute query to retrieve Invoices
        |
        v
Prepare result iterable as Streamable
        |
        v
Create Invoices via eligible entry point
        |
        v
Return Invoices to caller
```

The diagram describes responsibilities; it does not require every store to share the same internal class structure.

### 4.4. Expected Business Outcome

Given the following `PENDING` invoices:

| id | amountVnd |
|---|---:|
| 1 | 120000 |
| 2 | 80000 |
| 3 | 150000 |

Usage snippet:

```java
Invoices pending =
        repository.findByStatusOrderByIdAsc("PENDING");

BigDecimal total = pending.totalAmountVnd();

Invoices selected =
        pending.atLeast(new BigDecimal("100000"));

BigDecimal selectedTotal = selected.totalAmountVnd();
```

Expected results:

- `total` has numeric value 350000 VND.
- `selected` contains invoices 1 and 3.
- `selectedTotal` has numeric value 270000 VND.

The threshold filter in this snippet runs on the fetched set of invoices. If you need to reduce rows read from the database, push the threshold into the query method or an appropriate store query mechanism.

## 5. When to Use a Constructor vs. a Factory?

### 5.1. Public Constructor

An alternative design removes the factory and exposes the constructor:

```java
public Invoices(Streamable<Invoice> source) {
    this.source = Objects.requireNonNull(source, "source");
}
```

The rest of the wrapper still implements `Streamable<Invoice>` as before. Since this variant drops the `of` factory, `Invoices.of(...)` inside `atLeast()` also needs to change to `new Invoices(...)`. This design is simple when wrapper creation needs no special naming.

### 5.2. valueOf Factory

If the team adopts the `valueOf` convention, you can replace the `of` factory with:

```java
public static Invoices valueOf(Streamable<Invoice> source) {
    return new Invoices(source);
}
```

When switching this way, the internal call inside `atLeast()` must also change to `Invoices.valueOf(...)`.

There is no need to add multiple creation entry points to "help the framework find one". A single eligible entry point with an explicit parameter type and consistent behavior reduces confusion.

### 5.3. Wrappers Are Not Dependency-Injected Beans

Constructors/factories for result conversion should focus on the wrapped data. Do not add repositories, services, user context, or exchange-rate clients to the required signature.

If computing a total needs exchange rates, valuation timestamps, or caller permissions, a service can accept `Invoices` and coordinate the extra context. Wrapper creation from `Streamable` is not a dependency injection contract.

Factories should also avoid issuing queries or causing side effects. Performing expensive computation right inside the factory forces every repository call to pay that cost, even when the caller only wants to iterate elements.

## 6. Empty Sets, Nulls, and Immutability

### 6.1. Accepting an Empty Result Set

A multi-result query might match zero elements. The wrapper should represent this case cleanly:

```java
Invoices empty = Invoices.of(Streamable.<Invoice>empty());

boolean noInvoices = empty.isEmpty();
BigDecimal total = empty.totalAmountVnd();
```

`noInvoices` is `true`; the total is zero due to the identity value of `reduce`.

Do not throw an exception merely because the source is empty if the query's contract permits no results. Spring Data distinguishes an empty multi-result outcome from failing to find a single result; see [Null Handling of Repository Methods](https://docs.spring.io/spring-data/commons/reference/repositories/null-handling.html).

### 6.2. A Null Source Is a Different Input Error

`Objects.requireNonNull(source)` in the wrapper enforces an invariant: there is always a source object to iterate. It does not forbid an empty source.

For `amountVnd`, the example assumes each entity has a non-null value. If real data permits nulls, explicitly decide whether that represents a data error, an undetermined state, or zero per business rules. Silently converting null to zero can mask an invoice missing an amount.

### 6.3. A final Field Does Not Make the Entire Result Immutable

`private final Streamable<Invoice> source` only prevents reassigning the source reference after wrapper creation. It does not prevent:

- The wrapped collection from being mutated elsewhere.
- A delegated iterator from being able to mutate the collection.
- Properties of an `Invoice` entity from being updated.

If you want to freeze membership of the result set when creating the wrapper, snapshot it into a list:

```java
private Invoices(Streamable<Invoice> source) {
    Objects.requireNonNull(source, "source");
    this.source = Streamable.of(source.toList());
}
```

`toList()` produces a structurally unmodifiable list per Javadoc. Even so, it remains a shallow copy: the `Invoice` elements keep the same references. It does not freeze entity state, preload lazy associations, and incurs the cost of iterating and storing the entire source.

Only choose this snapshotting approach when those semantics are needed and the dataset size is appropriate.

## 7. What a Wrapper Does Not Automatically Provide

### 7.1. Does Not Automatically Preserve the Domain Type Across All Transformations

Inherited methods have return types defined by the `Streamable` contract:

```java
Streamable<Invoice> filtered =
        pending.filter(invoice ->
                invoice.getAmountVnd().signum() > 0);
```

`filtered` does not automatically become `Invoices`. Repository result wrapping does not re-run after every ordinary Java call.

If you need to continue calling domain APIs, wrap explicitly:

```java
Invoices positive = Invoices.of(filtered);
```

The `atLeast()` method in the example already performs this step for the caller.

### 7.2. Does Not Turn Java Summation into an Aggregate Query

`totalAmountVnd()` sums the amounts of elements currently held by the wrapper. It does not execute `SUM(amount)` across the whole table.

If the query only fetched 20 invoices, the sum is for those 20 invoices. If you need a database-level sum without reading individual entities, define a dedicated aggregate query supported by the store.

### 7.3. Does Not Automatically Carry Pagination Metadata

`Streamable` describes iteration capability; it does not add total record counts, page numbers, or next cursors. If the business logic needs such metadata, choose `Page`, `Slice`, `Window`, or a dedicated result design.

Do not add a `totalElements` field to the wrapper expecting a factory taking only `Streamable` to magically know the total row count of the whole query.

### 7.4. Does Not Turn into a Database Streaming Cursor

Java `Stream` has its own lifecycle and should only be consumed once. Storing a single stream and returning its iterator multiple times is a broken design:

```java
// Do not retain the same Stream for repeated traversal.
private final Stream<Invoice> oneStream;

@Override
public Iterator<Invoice> iterator() {
    return oneStream.iterator();
}
```

A single sum computation may already consume that stream; the next traversal can fail. The stream usage contract is documented in the [Java Stream API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html).

Wrapper design should use a source matching expected usage. With an in-memory collection source, creating a new iterator normally allows repeated traversal. With a custom source, explicitly verify that capability.

A wrapper also does not replace transaction management. If a computation accesses lazy associations on a JPA entity, success still depends on persistence context boundaries and data-fetching strategies.

## 8. Type Metadata and Support Scope

Declaring `implements Streamable<Invoice>` conveys the wrapper's element type. Keep the concrete generic argument rather than using a raw type:

```java
// Avoid losing type information.
class Invoices implements Streamable {
    // ...
}
```

A concrete wrapper like `Invoices` is usually easier to read than a generic wrapper carrying an unresolved type. If using `ResultGroup<T>`, `T` must be resolvable at the repository signature and verified on the actual version stack.

Distinctions to maintain when applying this pattern:

| Element | Role |
|---|---|
| `Repository<Invoice, Long>` | Declares the repository's domain type and ID |
| `Invoices implements Streamable<Invoice>` | Declares the wrapper for a collection of `Invoice` elements |
| Constructor/factory taking `Streamable<Invoice>` | Entry point creating the wrapper from returned data |
| Mapping of `Invoice` | Converts store data into elements |
| DTO/projection mapping if any | A separate mechanism requiring corresponding configuration and support |

A constructor taking a single DTO does not replace a constructor taking the full `Streamable`. A result-set wrapper also does not automatically become a per-row projection.

When changing stores or upgrading versions, verify that the query method actually returns the wrapper and inner elements of the expected type. Calling `Invoices.of(...)` manually only verifies your wrapper code; it does not verify the repository's conversion path.

## 9. Practical Scenarios to Observe

You do not need to change the entire application to understand the mechanism. You can start with a small dataset and manually verifiable outcomes:

| Scenario | Expected outcome |
|---|---|
| Call repository for a status with the three example invoices | Receive `Invoices`, iterate all three elements |
| Status with no invoices | Receive an empty wrapper result per the supported query path, without requiring at least one element |
| Compute total then iterate the collection source again | Both operations succeed |
| Filter with threshold 100000 | Invoices 1 and 3 remain, total 270000 |
| Negative threshold | `atLeast()` rejects input per the example's rule |
| Factory renamed to `from` with no other valid entry point | Detect that the wrapper fails the recognition contract |
| Source field changed from `Streamable` to `List`, constructor changed accordingly | Re-check because the framework-required signature was altered |
| Query has a row limit | Wrapper total reflects only the fetched elements |
| Use wrapper with lazy associations | Observe transactions and additional queries triggered |
| Source or entity mutated after wrapper creation | Outcome must match the documented delegation or snapshot choice |

These are scenarios to verify when introducing the pattern into a project, not confirmed execution outputs for an unspecified store.

## 10. Design Choices in Practice

Use a domain wrapper when it helps callers understand the result set and encapsulates repeated business operations. For example, `Invoices.totalAmountVnd()` or `Invoices.atLeast(...)` expresses intent more clearly than identical stream snippets scattered across services.

If you only need to return a few elements to a single consumer with no shared behavior, `List<Invoice>` or `Streamable<Invoice>` may already suffice. If you need paginated results, database-level aggregations, or reading very large datasets, choose the right contract before adding a wrapper.

A clearly documented design should specify: the element type, the recognized wrapper entry point, empty behavior, calculation rules, and whether the data source supports repeated traversal. Those choices keep the domain API clean while accurately reflecting the capabilities of the repository and store.