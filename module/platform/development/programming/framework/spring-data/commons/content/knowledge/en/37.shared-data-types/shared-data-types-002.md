# Combining Range with temporal, numeric, or query conditions

## 1. Objectives and scope

In the **Shared Data Types** chapter of the **Spring Data Commons** module, `Range<T>` represents a range of values using a lower bound and an upper bound. Each bound can be inclusive, exclusive, or unbounded.

The type to use is:

~~~java
org.springframework.data.domain.Range
~~~

Do not confuse it with `java.util.stream.IntStream.range`, a range from another library, or a database-specific interval type.

After this lesson, you should be able to:

- Choose the right inclusive, exclusive, or unbounded endpoints.
- Represent price, quantity, and time filters using Range.
- Convert a calendar day in a time zone into an explicit Instant range.
- Validate the ordering and semantics of endpoints.
- Translate each bound into its corresponding query operator.
- Distinguish Commons' representation capabilities from a store's execution capabilities.
- Test boundary values and precision when persisting data.

The Java examples use Java 17 or later. The query examples choose Spring Data JPA with the Jakarta Criteria API; this is one way to apply Range, not a universal query implementation across all stores.

## 2. Range describes an interval, not a query

A price range:

~~~java
import java.math.BigDecimal;

import org.springframework.data.domain.Range;

Range<BigDecimal> prices = Range.closed(
        new BigDecimal("100.00"),
        new BigDecimal("500.00"));
~~~

represents values from 100.00 to 500.00, inclusive of both endpoints under the corresponding comparison.

It does not yet:

- Choose the property name to filter on.
- Choose the currency unit.
- Call a repository.
- Generate SQL, a MongoDB query, or another store query language.
- Apply tenant scope or access permissions.
- Set a limit on the number of results.

A filter model can hold Range alongside other fields:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;

import org.springframework.data.domain.Range;

public record OrderFilter(
        Range<Instant> createdAt,
        Range<BigDecimal> total,
        Currency currency) {
}
~~~

This record only groups the input data. The application still has to validate it and define the query policy for each component.

## 3. Inclusive bounds, exclusive bounds, and unbounded endpoints

Mathematical conventions:

| Notation | Meaning |
| --- | --- |
| `[a, b]` | Includes a and b |
| `(a, b)` | Excludes a and b |
| `(a, b]` | Excludes a, includes b |
| `[a, b)` | Includes a, excludes b |
| `[a, +∞)` | Has a lower bound, no finite upper bound |
| `(-∞, b)` | No finite lower bound, excludes b |
| `(-∞, +∞)` | Unbounded on both sides |

Corresponding factory methods:

~~~java
Range<Integer> closed = Range.closed(10, 20);
Range<Integer> open = Range.open(10, 20);
Range<Integer> leftOpen = Range.leftOpen(10, 20);
Range<Integer> rightOpen = Range.rightOpen(10, 20);

Range<Integer> atLeastTen = Range.of(
        Range.Bound.inclusive(10),
        Range.Bound.unbounded());

Range<Integer> belowTwenty = Range.of(
        Range.Bound.unbounded(),
        Range.Bound.exclusive(20));

Range<Integer> any = Range.unbounded();
Range<Integer> exactlyTen = Range.just(10);
~~~

Read the names carefully:

- `leftOpen` is open on the left: `(10, 20]`.
- `rightOpen` is open on the right: `[10, 20)`.
- `just(10)` represents a single value under the comparison semantics of the type used.

An unbounded bound must not be represented by a business value such as 0 or a far-future date.

Do not use `Range.closed(null, end)` to represent a missing endpoint. Use `Range.Bound.unbounded()` when there is no finite bound.

## 4. Checking value containment and distinguishing other operations

With a suitable Comparable type:

~~~java
Range<Integer> quantities = Range.rightOpen(10, 20);

boolean includesTen = quantities.contains(10);    // true
boolean includesNineteen = quantities.contains(19); // true
boolean includesTwenty = quantities.contains(20); // false
~~~

`contains` checks a value in memory. It does not prove that the database applied the same rule.

Range also does not automatically:

- Enumerate every element of the interval.
- Define a step size.
- Count elements for an arbitrary type T.
- Compute a Duration between two temporal values.
- Provide an optimal query limit for the store.

For example, Range<Instant> can have very fine resolution; treating it as a list of timestamps to iterate over is an entirely different design.

For types without an appropriate natural ordering, an explicit comparison rule is required. Do not create a Range of an arbitrary object and assume `contains` knows the business ordering.

## 5. Applying Range to quantities, scores, and prices

### 5.1. Integer quantities

~~~java
Range<Integer> smallOrders = Range.closed(1, 10);
Range<Long> largeCounts = Range.of(
        Range.Bound.inclusive(1_000L),
        Range.Bound.unbounded());
~~~

Do not use negative numbers as an "unbounded" marker if that is not the actual business contract. The unbounded marker already exists in Bound.

Range<Integer> does not automatically forbid negative values. If quantities must be non-negative, that is domain data validation.

### 5.2. Money and BigDecimal

~~~java
Range<BigDecimal> budget = Range.closed(
        new BigDecimal("100.00"),
        new BigDecimal("500.00"));

boolean eligible = budget.contains(
        new BigDecimal("100.0"));
~~~

Under BigDecimal's natural comparison, 100.00 and 100.0 have equal numeric values.

Do not mechanically replace domain comparison with `equals`: BigDecimal.equals also considers scale, while compareTo expresses numeric order.

When constructing exact decimal values, use strings or a controlled conversion rule. Avoid introducing floating-point calculation errors from double into money filter endpoints.

Range<BigDecimal> does not store currency. Both endpoints must share the same unit, and the query must filter by the right currency if the data contains multiple currencies.

### 5.3. Floating-point numbers and special values

If using Double or Float, you must decide how to handle NaN, infinities, and rounding errors. Do not assume any value that Comparable can order is also a valid business endpoint.

For example, temperature can allow negative numbers, whereas inventory stock may not. Domain policy cannot be inferred from the Range type name.

## 6. Time intervals should usually use an exclusive upper bound

An event interval:

~~~java
import java.time.Instant;

import org.springframework.data.domain.Range;

Instant from = Instant.parse("2026-11-25T00:00:00Z");
Instant until = Instant.parse("2026-11-26T00:00:00Z");

Range<Instant> period = Range.rightOpen(from, until);
~~~

means:

~~~text
createdAt >= from
AND
createdAt < until
~~~

This is the interval `[from, until)`.

Two consecutive windows:

~~~text
[a, b)
[b, c)
~~~

do not both include an event occurring at exactly timestamp b. That event belongs to the second window.

This pattern is useful for daily reports, windowed batch processing, and historical queries.

### 6.1. No need to construct the "last moment of the day"

Avoid a contract like:

~~~text
start of day <= createdAt <= 23:59:59.999...
~~~

with an arbitrarily chosen number of fractional digits.

Databases, drivers, and data types may have different precisions. A "last" timestamp at millisecond precision will not properly cover microsecond or nanosecond data if the handling policy does not match.

Using the start of the next day as the upper bound with `<` expresses the intent more clearly.

It still requires data to be converted and stored with consistent time rules; Range does not automatically fix precision differences between Java and the store.

### 6.2. Closed intervals still have their place

If the business genuinely requires including the end timestamp, use `Range.closed` and map it to `<=`.

Do not pick a half-open interval merely out of habit. What matters is that the notation, parameter names, and query operators express one consistent contract.

## 7. From a time-zoned date to Range<Instant>

A date on a UI is typically a LocalDate in a business time zone, not a default UTC day.

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

import org.springframework.data.domain.Range;

LocalDate day = LocalDate.parse("2026-11-25");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();

Range<Instant> localDay = Range.rightOpen(start, end);
~~~

Both bounds are computed from two calendar dates in the same time zone.

Do not replace that rule with:

~~~java
Instant guessedEnd = start.plusSeconds(24 * 60 * 60);
~~~

if the intent is "end of the calendar day in the chosen time zone". In time zones with daylight saving time transitions or relevant historical rule changes, one day does not always equal exactly 24 hours on the timeline.

### 7.1. Choosing temporal types by meaning

| Type | Meaning to note |
| --- | --- |
| Instant | A point on the timeline |
| LocalDate | A calendar date, without a specific time zone/instant |
| LocalDateTime | Local date and time, without an offset or zone |
| OffsetDateTime | Date and time with an offset |
| ZonedDateTime | Date and time with a zone and associated rules |

When a database field represents an instant in time, input typically needs to be normalized to Instant or a compatible timeline representation before comparison.

Do not assign a LocalDateTime to UTC just to make the code run if the input is actually interpreted in the user's time zone.

### 7.2. Date filters inclusive of the end date

If the UI lets users select from day 01 through the end of day 30, you can convert:

~~~text
fromDate -> start of day 01
throughDate -> start of day 31 as the exclusive upper bound
~~~

In code, compute this from `throughDate.plusDays(1)` in the selected zone.

Name parameters clearly: `until` or `toExclusive` does not have the same meaning as `throughDate`, which includes the end date. Do not rename a parameter while keeping a different implicit meaning.

## 8. Validating endpoints against application policy

Range does not replace business validation. Do not rely on a factory call succeeding to conclude that min is not greater than max or that the interval makes sense to the application.

A validating factory can enforce a policy:

- Reject null bounds.
- If both finite endpoints are present, lower must not be greater than upper.
- If both endpoints are equal, accept only a range that is inclusive on both sides.

~~~java
import java.util.Objects;
import java.util.Optional;

import org.springframework.data.domain.Range;

public final class CheckedRanges {

    private CheckedRanges() {
    }

    public static <T extends Comparable<? super T>> Range<T> of(
            Range.Bound<T> lower,
            Range.Bound<T> upper) {

        Objects.requireNonNull(lower, "lower");
        Objects.requireNonNull(upper, "upper");

        Optional<T> lowerValue = lower.getValue();
        Optional<T> upperValue = upper.getValue();

        if (lowerValue.isPresent() && upperValue.isPresent()) {
            int comparison = lowerValue.get()
                    .compareTo(upperValue.get());

            if (comparison > 0) {
                throw new IllegalArgumentException(
                        "Lower bound must not exceed upper bound");
            }

            if (comparison == 0
                    && (!lower.isInclusive()
                        || !upper.isInclusive())) {

                throw new IllegalArgumentException(
                        "Range does not contain a shared endpoint");
            }
        }

        return Range.of(lower, upper);
    }
}
~~~

Rejecting empty ranges is a policy choice in this example. Another application might accept them and return an empty result set, provided it does so consistently.

The function above does not analyze full domain discreteness. For instance, `(10, 11)` contains no integers even though lower is less than upper. If you need to detect every valueless range in a discrete domain, add domain-specific logic.

### 8.1. Equal-endpoint ranges

| Range | Meaning for a value a |
| --- | --- |
| `[a, a]` | Contains a |
| `(a, a)` | Contains no values |
| `[a, a)` | Contains no values |
| `(a, a]` | Contains no values |

Do not automatically swap the two endpoints when the user enters min greater than max unless the contract explicitly permits it. Auto-correcting can turn an input error into a query that differs from the client's intent.

### 8.2. Additional validation

For monetary prices, you may need:

- Non-negative endpoints.
- Specified currency.
- Appropriate scale or rounding rules.
- Price range not wider than endpoint policy allows.

For time intervals, you may need:

- Specified time zone.
- Query window not longer than the allowed limit.
- Rejection of timestamps outside representable/storable limits.
- Clear policy for single-ended unbounded ranges.

These rules cannot be inferred merely from T being Instant or BigDecimal.

## 9. Translating each bound into query operators

Baseline rules:

| Bound | Corresponding condition |
| --- | --- |
| Lower inclusive a | `value >= a` |
| Lower exclusive a | `value > a` |
| Upper inclusive b | `value <= b` |
| Upper exclusive b | `value < b` |
| Lower unbounded | Add no lower bound condition |
| Upper unbounded | Add no upper bound condition |

Finite conditions are combined with AND.

For `Range.rightOpen(from, until)`:

~~~sql
WHERE created_at >= :from
  AND created_at < :until
~~~

For a price closed on both ends:

~~~sql
WHERE total >= :minimum
  AND total <= :maximum
~~~

SQL here illustrates operator semantics, not mandatory table or column names for every application.

Do not mechanically replace every Range with `BETWEEN`. A BETWEEN predicate inclusive of both endpoints cannot preserve an exclusive upper bound contract.

There is no need to invent dummy extreme endpoints to write `OR :parameter IS NULL` if a query builder can omit the condition for an unbounded bound altogether.

## 10. Adapter example with JPA Specification

Suppose the JPA entity `PurchaseOrder` has the properties:

~~~text
id        : Long
tenantId  : Long
createdAt : Instant
total     : BigDecimal
~~~

Repository:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long>,
                JpaSpecificationExecutor<PurchaseOrder> {
}
~~~

Adapter accepting a server-selected property name and a Range:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import jakarta.persistence.criteria.Path;
import jakarta.persistence.criteria.Predicate;

import org.springframework.data.domain.Range;
import org.springframework.data.jpa.domain.Specification;

public final class OrderSpecifications {

    private OrderSpecifications() {
    }

    public static <T extends Comparable<? super T>>
            Specification<PurchaseOrder> within(
                    String property,
                    Range<T> range) {

        Objects.requireNonNull(property, "property");
        Objects.requireNonNull(range, "range");

        return (root, query, builder) -> {
            Path<T> path = root.get(property);
            List<Predicate> conditions = new ArrayList<>();

            Range.Bound<T> lower = range.getLowerBound();
            Range.Bound<T> upper = range.getUpperBound();

            lower.getValue().ifPresent(value -> {
                Predicate condition = lower.isInclusive()
                        ? builder.greaterThanOrEqualTo(path, value)
                        : builder.greaterThan(path, value);

                conditions.add(condition);
            });

            upper.getValue().ifPresent(value -> {
                Predicate condition = upper.isInclusive()
                        ? builder.lessThanOrEqualTo(path, value)
                        : builder.lessThan(path, value);

                conditions.add(condition);
            });

            return builder.and(
                    conditions.toArray(Predicate[]::new));
        };
    }
}
~~~

When both bounds are unbounded, the adapter adds no value comparisons; an empty conjunction evaluates to true in this composition.

The adapter does not validate endpoint order itself. Inputs should be constructed through the validation policy chosen earlier.

### 10.1. Combining multiple Ranges and mandatory scopes

~~~java
Range<Instant> period = Range.rightOpen(from, until);

Range<BigDecimal> budget = CheckedRanges.of(
        Range.Bound.inclusive(new BigDecimal("100.00")),
        Range.Bound.inclusive(new BigDecimal("500.00")));

Specification<PurchaseOrder> tenantScope =
        (root, query, builder) ->
                builder.equal(
                        root.get("tenantId"),
                        currentTenantId);

Specification<PurchaseOrder> specification =
        OrderSpecifications.within("createdAt", period)
                .and(OrderSpecifications.within("total", budget))
                .and(tenantScope);

Page<PurchaseOrder> result =
        orders.findAll(specification, pageable);
~~~

This snippet assumes `orders`, `pageable`, `from`, `until`, and `currentTenantId` are already defined in the service, along with the appropriate Spring Data imports.

`currentTenantId` must come from the application's authenticated context. It must not be replaced by an unchecked client input.

The resulting semantics are:

~~~text
correct tenant
AND within createdAt window
AND within total range
~~~

An unbounded Range must drop only that filter, without dropping tenantScope.

### 10.2. Property names and types must be controlled by the application

In the snippet, `"createdAt"` and `"total"` are server-chosen constant names.

Do not take an arbitrary property name directly from HTTP and pass it into this adapter. A dynamic filtering contract needs an allowlist and corresponding type mapping.

The Criteria API above still uses string property names. A wrong name or passing a Range<BigDecimal> for a temporal property might only be detected when building or executing the query. You can use a static metamodel or specialized adapters to strengthen type safety in a project.

### 10.3. Do not apply JPA code verbatim to every store

`Specification`, CriteriaBuilder, and JpaSpecificationExecutor belong to the JPA integration. MongoDB, Elasticsearch, Cassandra, or another store requires the extension points and operators supported by that module.

The rule for translating bounds into comparisons is semantically reusable, but the API classes and execution capabilities are not the same.

A module may support Range directly in certain query methods or query APIs. Confirm the exact contract of the specific module and version instead of inferring it from the fact that Commons has the Range class.

## 11. Derived queries only fit when the signature preserves semantics

For a finite time interval `[from, until)`, a JPA method can be declared explicitly:

~~~java
Page<PurchaseOrder>
        findByTenantIdAndCreatedAtGreaterThanEqualAndCreatedAtLessThan(
                Long tenantId,
                Instant from,
                Instant until,
                Pageable pageable);
~~~

When using this signature, both endpoints must be present and must have the exact corresponding inclusive/exclusive policy.

It cannot handle every kind of Range simply by passing two values:

- A Range with an exclusive lower bound requires `>`, not `>=`.
- A Range with an inclusive upper bound requires `<=`, not `<`.
- A one-sided Range may require a different method or query branch.
- An unbounded Range has no two endpoints to extract.

If inputs flexibly support all four bound combinations and unbounded cases, a query builder adapter usually expresses the policy more clearly than a fixed method.

Do not assume declaring `findByCreatedAtBetween(Range<Instant> range)` will work on every repository. Accepting Range in a derived query is a module-specific contract.

## 12. Transforming Range must preserve meaning

An order-preserving transformation can be convenient:

~~~java
Range<Integer> original = Range.closed(10, 20);

Range<Integer> doubled = original.map(
        value -> Math.multiplyExact(value, 2));
~~~

The result has endpoints 20 and 40, keeping the bound types according to Range's map mechanism.

However, map is not a proof that every transformation function preserves order and semantics.

For example, multiplying by a negative number reverses value order. Rounding time or money can collapse two distinct endpoints into the same value, changing the meaning of an open interval.

If you change units, scale, precision, or time zone, check:

1. Does the transformation function preserve order?
2. Is there any precision loss or overflow?
3. Does it cause the two endpoints to coincide?
4. Are the bound types still appropriate?
5. Which representation does the store compare against?

Do not use map to silently "fix" an invalid input range.

## 13. SQL NULL and unbounded bounds are different concepts

An unbounded bound expresses the absence of a limit on that side.

It does not mean:

~~~sql
value IS NULL
~~~

An SQL comparison condition against an endpoint typically does not match rows with NULL values as ordinary values inside the range.

If an adapter omits both comparisons for an unbounded Range, rows with a NULL field may still appear in the result set under other query conditions. Range.unbounded does not automatically add `IS NOT NULL`.

When the business distinguishes "no price yet", "any price", and "price within range", a dedicated NULL filter option is needed rather than using null endpoints to represent every case.

## 14. Testing endpoints and real queries

### 14.1. In-memory checks

For prices from 100 to less than 500:

~~~java
Range<BigDecimal> prices = Range.rightOpen(
        new BigDecimal("100.00"),
        new BigDecimal("500.00"));

assertTrue(prices.contains(new BigDecimal("100.00")));
assertTrue(prices.contains(new BigDecimal("499.99")));
assertFalse(prices.contains(new BigDecimal("500.00")));
assertFalse(prices.contains(new BigDecimal("99.99")));
~~~

This snippet assumes the corresponding static assertion imports. It verifies bound type selection, not store query execution.

### 14.2. Testing consecutive time intervals

Given two windows `[a, b)` and `[b, c)`, create test data:

| createdAt value | First window | Second window |
| --- | --- | --- |
| Before a | No | No |
| Exactly a | Yes | No |
| Between a and b | Yes | No |
| Exactly b | No | Yes |
| Between b and c | No | Yes |
| Exactly c | No | No |

If a record at b appears in both queries, check whether the upper bound was turned into `<=` or an inclusive BETWEEN.

### 14.3. Additional test matrix

| Category | Scenarios to verify |
| --- | --- |
| Bound types | All four inclusive/exclusive combinations |
| Missing endpoints | Lower only, upper only, both unbounded |
| Ordering | Lower less than, equal to, and greater than upper |
| Numeric types | BigDecimal with different scales, negatives per domain |
| Temporal | Calendar dates in chosen zone, offset transition days if supported |
| Precision | Values read back from store near endpoints |
| NULL | NULL values handled per separate contract |
| Composition | Two Ranges combined with AND |
| Scoping | Unbounded Range still preserves tenant/access permissions |
| Performance | Appropriate filters, indexes, sorting, and page size |

### 14.4. Readback and store precision

A Java Instant may be stored at a different precision depending on column type, driver, and configuration.

In integration tests, persist fixtures, read back the actual stored values, and verify boundary queries against the supported representation. If you only rely on the pre-save object to infer exact record placement, you may miss rounding or precision truncation.

Similarly, prices must be stored with the scale and numeric type matching the contract.

Range holds two endpoints in Java; it does not synchronize precision rules between Java and the database.

## 15. Common mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Confusing leftOpen with rightOpen | Wrong endpoint included/excluded | Write mathematical notation before choosing factory |
| Passing null to finite factory | Cannot express unbounded intent | Use Bound.unbounded |
| Using BETWEEN for every Range | Loses exclusive bounds | Translate each bound into an operator |
| Not checking lower/upper | Meaningless or unintentionally empty filter | Apply domain validation |
| Using double for money bounds | Endpoints have out-of-contract precision errors | Use BigDecimal with explicit rules |
| Adding exactly 24 hours for every calendar day | Window drift on some zones/dates | Compute starts of two calendar dates in the zone |
| Creating end-of-day with milliseconds | Misses higher-precision data | Use start of next day as exclusive bound |
| Assuming Range generates queries automatically | Missing filter or unsupported method | Use the specific module's API |
| Dropping scope when Range is unbounded | Query wider than permitted scope | Keep mandatory conditions independent |
| Treating unbounded as IS NULL | Wrong semantics for missing data | Design a separate NULL filter |
| Mapping with order-reversing function | Transformed range is wrong | Re-check and build appropriate bound policy |
| Only testing contains | Misses adapter/store bugs | Also test integration queries and readback |

## 16. Practice exercises

1. Create Range<BigDecimal> for prices inclusive on both ends and for prices with an exclusive upper bound.
2. Create a Range with only a lower bound and explain why a dummy max value is not used.
3. Convert a user-selected calendar date into Range<Instant> in a business time zone.
4. Explicitly define behavior when lower is greater than upper or both endpoints are equal.
5. Write an adapter translating each bound into the right operators for the store in use.
6. Combine a time interval, a price range, and a tenant scope with AND.
7. Verify records exactly at lower and upper bounds.
8. Verify that two consecutive time windows do not both match a record at the shared boundary.
9. Persist and read back fixtures to verify actual precision.
10. Explain which limitations belong to Range, which belong to validation, and which belong to the storage module.

The exercise is complete when **data types, endpoints, and interval notation share the same meaning**, and actual queries preserve the published **boundary operators, data scope, and precision policy**.
