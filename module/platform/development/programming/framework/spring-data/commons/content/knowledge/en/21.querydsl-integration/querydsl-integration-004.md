# Combining Predicate with Sort and Pageable

When searching with Querydsl in Spring Data, the application typically has to answer three separate questions: which records are selected, how the results are ordered, and which slice of the result set is needed. `Predicate`, `Sort`, and `Pageable` take on those three roles.

Spring Data Commons provides `QuerydslPredicateExecutor` to expose repository operations that accept Querydsl predicates. It is the specific store module that implements translating the predicate, ordering, and pagination into queries. Therefore, a shared interface does not mean every store supports Querydsl or that every sort expression executes identically.

This lesson focuses on combining those three components, choosing the right overload, and preserving the proper semantics of paginated results. Examples assume the project already has a Querydsl integration suitable for the store, Q-types are properly generated, and the repository can use the corresponding executor.

## 1. Distinguishing the Three Parts of a Search Request

| Component | Question Answered | Example |
| --- | --- | --- |
| Querydsl `Predicate` | Which records are allowed into the result set? | ACTIVE customers who spent at least one million |
| Spring Data `Sort` | In what order do matching records appear? | Newly created first, ties broken by larger id first |
| Spring Data `Pageable` | Which page, how many items, and in what order? | Page 0, 20 items per page |

A request can be read in logical sequence:

```text
Dataset
    -> filter by Predicate
    -> order by Sort
    -> pick slice by Pageable
    -> map returned results
```

Predicate does not contain a page number. Sort does not exclude records. Pageable does not replace filter conditions, though it already carries the Sort configuration inside it.

When an ordered page is needed, the primary call is:

```java
Page<Customer> result = repository.findAll(predicate, pageable);
```

The ordering resides in `pageable.getSort()`. No separate Sort parameter is needed alongside Pageable.

## 2. Model and Repository Used in the Examples

Suppose `Customer` has the following domain properties:

| Property | Java Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Unique identifier |
| `tenantId` | `String` | Customer data scope |
| `fullName` | `String` | Full name |
| `email` | `String` | Email |
| `status` | `CustomerStatus` | Business status |
| `totalSpent` | `BigDecimal` | Total spend |
| `createdAt` | `Instant` | Creation timestamp |

```java
public enum CustomerStatus {
    ACTIVE,
    SUSPENDED,
    CLOSED
}
```

In the main examples, `createdAt` is non-null and `id` is unique. If the model allows `createdAt` to be null, you must also decide where nulls belong in the ordering according to store capabilities.

Assume the generated Q-type is `QCustomer`, with root variable `QCustomer.customer`. Properties such as `customer.status` and `customer.totalSpent` have corresponding Querydsl types. JPA mapping, document mapping, and Q-type generation configuration must match the project; this lesson does not define a single mapping used verbatim across all data stores.

Repository:

```java
import org.springframework.data.querydsl.QuerydslPredicateExecutor;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long>,
                QuerydslPredicateExecutor<Customer> {
}
```

Keep the imports distinct:

```java
import com.querydsl.core.BooleanBuilder;
import com.querydsl.core.types.Predicate;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
```

`Predicate` here is `com.querydsl.core.types.Predicate`, not `java.util.function.Predicate`. Querydsl's Predicate describes an expression for the store to translate into a query. Java's Predicate tests an object in memory; they cannot be substituted directly for each other in a repository.

## 3. Choosing the Right QuerydslPredicateExecutor Overload

Common overloads:

| Call | Return Type | Need |
| --- | --- | --- |
| `findAll(predicate)` | `Iterable<T>` | Fetch matching results, no pagination requested |
| `findAll(predicate, sort)` | `Iterable<T>` | Fetch matching results in order |
| `findAll(predicate, pageable)` | `Page<T>` | Fetch one page with metadata |
| `findAll(predicate, orderSpecifiers...)` | `Iterable<T>` | Sort using Querydsl OrderSpecifier |
| `count(predicate)` | `long` | Count matching records |
| `exists(predicate)` | `boolean` | Check whether a matching record exists |

The contract requires a valid predicate; do not pass `null` to mean "no filter." If the application genuinely allows querying all records, use a valid representation and API, and explicitly decide the data scope of that operation.

There is no general overload like:

```java
// Not a signature of QuerydslPredicateExecutor.
repository.findAll(predicate, sort, pageable);
```

The way to combine them is to put Sort inside Pageable:

```java
Sort sort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id"));

Pageable pageable = PageRequest.of(0, 20, sort);
Page<Customer> result = repository.findAll(predicate, pageable);
```

A return type of `Iterable<T>` does not prove data is streamed element-by-element from the store or automatically bounded. Do not use the Sort overload when the actual requirement is only to fetch one bounded page.

## 4. Building a Dynamic Predicate with a Mandatory Scope

Suppose a search request has optional filters:

- Name contains a text snippet.
- Status equals a chosen value.
- Total spend is greater than or equal to a minimum threshold.

The tenant scope comes from an established application context rather than taking an arbitrary caller-supplied string in place of scope enforcement.

```java
import java.math.BigDecimal;

import com.querydsl.core.BooleanBuilder;
import com.querydsl.core.types.Predicate;

static Predicate customerPredicate(
        String currentTenantId,
        String fullName,
        CustomerStatus status,
        BigDecimal minimumSpent) {

    if (currentTenantId == null || currentTenantId.isBlank()) {
        throw new IllegalArgumentException("Missing tenant scope");
    }
    if (minimumSpent != null && minimumSpent.signum() < 0) {
        throw new IllegalArgumentException(
                "Minimum spend must not be negative");
    }

    QCustomer customer = QCustomer.customer;
    BooleanBuilder predicate = new BooleanBuilder(
            customer.tenantId.eq(currentTenantId));

    if (fullName != null && !fullName.isBlank()) {
        predicate.and(customer.fullName.containsIgnoreCase(fullName.trim()));
    }
    if (status != null) {
        predicate.and(customer.status.eq(status));
    }
    if (minimumSpent != null) {
        predicate.and(customer.totalSpent.goe(minimumSpent));
    }

    return predicate;
}
```

A fresh `BooleanBuilder` is created each time conditions are constructed because it mutates when `and` or `or` is called. Do not hold a shared builder in a field and append conditions from different requests.

In the example, when no optional filters are passed, the predicate still retains the tenant condition. Do not use an empty `BooleanBuilder` as a way to obscure how broad a query is. Also be careful if calling `getValue()` on an empty builder because the returned value may not be a valid predicate for a subsequent call.

Name and spend thresholds are placed into typed Querydsl expressions rather than concatenated manually into JPQL or SQL text. How `containsIgnoreCase` is translated and string comparison rules still need to be understood according to the store, collation, and indexes.

## 5. Combining Predicate with Sort When Pagination Is Not Needed Yet

Example fetching ACTIVE customers who spent at least one million, newest first:

```java
Predicate predicate = customerPredicate(
        currentTenantId,
        null,
        CustomerStatus.ACTIVE,
        new BigDecimal("1000000"));

Sort sort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id"));

Iterable<Customer> customers = repository.findAll(predicate, sort);
```

Filter condition and ordering are independent:

```text
tenantId equals current tenant
AND status equals ACTIVE
AND totalSpent >= 1000000

ORDER BY createdAt DESC, id DESC
```

Names in Sort are domain property names. If Java uses `createdAt` while the column is `created_at`, standard configuration still uses `createdAt` per the repository's mapping contract, not the SQL column name.

An advantage of Sort is that it can be built from application-layer sort choices. In exchange, string property names lack the refactor checking of Q-type paths. A wrong path may only be caught at runtime.

This overload is appropriate when the application genuinely needs all matching results and the dataset size is controlled. If only a few dozen items are needed, use Pageable or another limiting API supported by the store to avoid fetching everything and slicing in memory.

## 6. Typed Ordering with OrderSpecifier and QSort

Querydsl has its own ordering type, `OrderSpecifier`. Q-type paths can be used:

```java
QCustomer customer = QCustomer.customer;

Iterable<Customer> customers = repository.findAll(
        predicate,
        customer.createdAt.desc(),
        customer.id.desc());
```

The names `createdAt` and `id` are referenced through the Q-type. When domain properties change and Q-types are regenerated, code using stale paths can be caught at compile time.

`OrderSpecifier` differs from Spring Data `Sort`:

| Aspect | Sort | OrderSpecifier |
| --- | --- | --- |
| API source | Spring Data Commons | Querydsl |
| Typical property descriptor | Path name string | Querydsl expression or path |
| Compiler check on property names | Limited with strings | Available when using Q-types |
| Direct combination with Pageable | Yes | Needs an appropriate bridge |

Spring Data provides `QSort` to represent order specifiers as a Sort. With a Querydsl implementation that supports this bridge:

```java
import org.springframework.data.querydsl.QSort;

QCustomer customer = QCustomer.customer;

QSort typedSort = new QSort(
        customer.createdAt.desc(),
        customer.id.desc());

Pageable pageable = PageRequest.of(0, 20, typedSort);
Page<Customer> result = repository.findAll(predicate, pageable);
```

This is still the `Pageable` overload; `QSort` is placed inside PageRequest because it is a Sort implementation. Do not turn arbitrary OrderSpecifiers into strings and expect every Querydsl expression to be preserved.

The example uses only simple scalar paths. Sorting by complex expressions, functions, or relationship paths must be verified against the store and implementation. The existence of an expression in the Querydsl API does not prove every module's executor accepts it.

## 7. Combining Predicate with Pageable

A complete paginated call:

```java
Predicate predicate = customerPredicate(
        currentTenantId,
        null,
        CustomerStatus.ACTIVE,
        new BigDecimal("1000000"));

Sort sort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id"));

PageRequest request = PageRequest.of(0, 20, sort);
Page<Customer> page = repository.findAll(predicate, request);
```

Page numbers in `PageRequest` start at 0:

| Page number | Page size | Logical offset |
| --- | --- | --- |
| 0 | 20 | 0 |
| 1 | 20 | 20 |
| 2 | 20 | 40 |

Offset corresponds to `pageNumber * pageSize`. The store applies its corresponding limit and skip mechanism; do not assume a single fixed SQL syntax across all data stores.

Information commonly read from Page:

```java
List<Customer> content = page.getContent();
int pageNumber = page.getNumber();
int pageSize = page.getSize();
int returnedCount = page.getNumberOfElements();
long totalMatches = page.getTotalElements();
int totalPages = page.getTotalPages();
boolean hasNext = page.hasNext();
```

`getNumberOfElements()` is the number of items on the current page. `getTotalElements()` is the total matching elements determined for the paginated result under the query condition, not the total customers across all tenants.

The last page may have fewer items than page size. If you request a page beyond the range that has data, content may be empty even though total matching records is still greater than 0. Do not use empty content to automatically conclude that the predicate matched zero records.

## 8. Why Pagination Needs a Deterministic Total Order

Suppose several customers share the same `createdAt`. If you sort only by timestamp, records tied on that key have no fully determined order.

```java
// Does not break ties for records with the same creation timestamp.
Sort sort = Sort.by("createdAt").descending();
```

When splitting into multiple pages, order variations among tied records can make results unpredictable. Adding a unique key pins down positions within the dataset under consideration:

```java
Sort sort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id"));
```

### Illustration with Data

Suppose we have the following customers; all timestamps are in the same time zone:

| id | tenantId | status | totalSpent | createdAt |
| --- | --- | --- | --- | --- |
| 101 | A | ACTIVE | 1500000 | 2026-11-20 09:00 |
| 102 | A | ACTIVE | 2000000 | 2026-11-21 10:00 |
| 103 | A | SUSPENDED | 3000000 | 2026-11-22 10:00 |
| 104 | A | ACTIVE | 500000 | 2026-11-23 10:00 |
| 105 | B | ACTIVE | 4000000 | 2026-11-24 10:00 |
| 106 | A | ACTIVE | 2500000 | 2026-11-21 10:00 |

Predicate is tenant A, ACTIVE, and spend at least one million. Sort is `createdAt DESC, id DESC`.

Matching set after sorting:

```text
106 -> 102 -> 101
```

With page size 2:

| Request | Content by id | Number of elements | Total elements | Total pages |
| --- | --- | --- | --- | --- |
| Page 0 | 106, 102 | 2 | 3 | 2 |
| Page 1 | 101 | 1 | 3 | 2 |
| Page 2 | Empty | 0 | 3 | 2 |

Id 106 comes before 102 because the two records share the same creation timestamp and id is sorted descending. Id 105 does not participate despite being newer and having higher spend because it does not satisfy the tenant scope.

A deterministic order does not automatically create a snapshot across multiple requests. If a new record is inserted before a page boundary or a sort key is modified between two reads, offset pagination can still experience positional shifts. Requirements for stable traversal over changing data must be evaluated separately, possibly using keyset or scrolling mechanisms supported by the store.

## 9. Page and Count Queries

To produce total element and total page metadata, the implementation may need a count operation in addition to the content query.

You can visualize it as:

```text
Content query:
    Predicate + Sort + offset + page size

Total-count query:
    Same Predicate semantics, not counting just the current page slice
```

Do not claim every Page call always generates exactly two statements. The implementation can deduce the total in certain cases or optimize counting. Conversely, a query with complex relationships may require more work than this simple model.

What must be verified is that content and total count reflect the same business condition. If an application extends a repository manually, do not drop the tenant condition or an optional filter from the count query and return a total that disagrees with the data.

### Changing the Variable Type to Slice Does Not Eliminate Counting

`Page` also provides the capabilities of a slice. However, assigning the result to a `Slice`-typed variable does not change which executor method was invoked:

```java
// Still calling the method whose contract returns Page.
Slice<Customer> slice = repository.findAll(predicate, pageable);
```

Do not treat changing the reference type as a guaranteed way to avoid a count query. If you only need to know whether more data follows, pick an actual slice API or a custom query supported by the store rather than relying on the caller's variable type. Using the snippet above requires importing `org.springframework.data.domain.Slice`.

Similarly, `Pageable.unpaged()` is not a small default limit. It represents unpaginated retrieval; if used in a flow with large data volumes, understand how many results the implementation will fetch.

## 10. Validating Pageable and Sort Choices from Input

The application layer should have clear conventions for page numbers, maximum page size, and sort options exposed to the UI.

Example mapping two UI keys to domain properties:

```java
static Pageable customerPageable(
        int pageNumber,
        int pageSize,
        String sortKey,
        boolean descending) {

    if (pageNumber < 0) {
        throw new IllegalArgumentException("Page number must not be negative");
    }
    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException(
                "Page size must be between 1 and 100");
    }

    String property;
    if ("created".equals(sortKey)) {
        property = "createdAt";
    } else if ("name".equals(sortKey)) {
        property = "fullName";
    } else {
        throw new IllegalArgumentException("Unsupported sort key");
    }

    Sort primary = descending
            ? Sort.by(property).descending()
            : Sort.by(property).ascending();

    Sort complete = primary.and(Sort.by("id").descending());
    return PageRequest.of(pageNumber, pageSize, complete);
}
```

Here `id DESC` is the tie-breaker rule chosen by the application for primary-key ties. If the product requires another rule, change it deliberately.

Combining with the predicate:

```java
Predicate predicate = customerPredicate(
        currentTenantId,
        requestedName,
        requestedStatus,
        requestedMinimumSpent);

Pageable pageable = customerPageable(
        requestedPage,
        requestedSize,
        requestedSortKey,
        requestedDescending);

Page<Customer> page = repository.findAll(predicate, pageable);
```

Restricting sort choices also prevents paths absent from the model or expensive relationship traversals that the screen does not need. If the UI numbers pages starting from 1, convert at the input boundary using a consistent convention without altering PageRequest's zero-based contract.

## 11. Relationships, Collections, and Executor Limits

A Querydsl Predicate can express more than a QBE example object. However, `QuerydslPredicateExecutor` is not an arbitrary API for constructing full queries with every join, fetch plan, grouping, projection, and custom count query.

Cases requiring careful review:

| Scenario | Issue to Resolve |
| --- | --- |
| Sorting across a to-one relationship | Path traversal capability, joins, and records without the relation |
| Sorting across a collection relationship | One root record may correspond to multiple sort values |
| Joining a one-to-many to filter | Can multiply rows at the query layer, affecting content and total |
| Fetching a collection with pagination | Depends on store/provider; check limits and cost |
| Grouping or aggregation | Result item definition and totals no longer match simple entity queries |
| Predicate or order using store-specific functions | Translation and optimization depend on the store |

For example, a requirement to "sort customers by most recent order timestamp" needs a single representative value per customer. Do not merely pass a collection path into Sort and assume the system picked MAX and kept pagination intact.

When you need to control joins, EXISTS, aggregates, or separate count queries, extend the repository with a module-appropriate query implementation. Querydsl can still be used at that layer, though it is a fuller query design than the executor's built-in overloads.

Q-types check expression types. They do not automatically ensure suitable indexes, semantically right join types, absence of duplicate rows, or good performance across all datasets.

## 12. Mapping Page to Output While Preserving Metadata

If you need to return DTOs, map each element with `Page.map`:

```java
public record CustomerRow(Long id, String fullName, String email) {
    public static CustomerRow from(Customer customer) {
        return new CustomerRow(
                customer.getId(),
                customer.getFullName(),
                customer.getEmail());
    }
}
```

```java
Page<CustomerRow> response = repository
        .findAll(predicate, pageable)
        .map(CustomerRow::from);
```

The record example assumes Java 17 or later. Each entity maps to exactly one `CustomerRow`, so pagination metadata remains meaningful over the same record set.

Do not perform an in-memory Java filter after fetching a Page while keeping the original total:

```text
Fetch 20 customers via repository
-> filter further by business rules in memory
-> 7 customers remain
-> still return the original totalElements
```

At that point page size and total no longer reflect the final condition. Other valid records might sit on later pages, yet the application returned an underfilled page. Conditions deciding which records qualify must go into the predicate or an appropriate query mechanism before pagination.

`Page.map` also does not replace query-level projection. If the executor loads full entities before mapping to DTOs, the amount of data read depends on the initial query. If the goal is to read only specific columns or fields, select a projection API supported by the store and inspect the actual query.

## 13. Common Pitfalls

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Three-argument overload not found | Passing Predicate, Sort, and Pageable separately | Put Sort inside PageRequest |
| Wrong Predicate type | Imported `java.util.function.Predicate` | Use `com.querydsl.core.types.Predicate` |
| First page skipped | Passing 1 thinking PageRequest is 1-based | Convert UI convention to 0-based indexing |
| Unstable positions for tied sort keys | Sort lacks a tie-breaker key | Add id or a suitable unique property |
| Sort path fails at runtime | Used column name or nonexistent field name | Use domain property or supported QSort |
| Fetching too much data | Used findAll with Sort instead of Pageable | Choose the paginated overload when only a slice is needed |
| Changed variable to Slice but count cost remains | Call still invokes the Page-returning method | Use a true slice API if the store provides one |
| Total count mismatches content | Count query has different conditions or row multiplication | Check predicate, joins, and count semantics |
| Search requests interfere with each other | Reused mutable BooleanBuilder | Create a new builder per request |
| Sorting across collection yields confusing results | Representative value per root record not defined | Design an aggregate or custom query |
| After Java filtering, page is short but total is large | Filter applied after pagination | Move condition into query before pagination |

## 14. Interpreting a Repository Call Yourself

Given the call:

```java
Page<Customer> page = repository.findAll(
        customerPredicate(
                currentTenantId,
                requestedName,
                CustomerStatus.ACTIVE,
                new BigDecimal("1000000")),
        PageRequest.of(
                0,
                20,
                Sort.by("createdAt").descending()
                        .and(Sort.by("id").descending())));
```

You should be able to read its full meaning:

1. Only customers belonging to the current tenant are considered.
2. If a search name is present, apply the name condition alongside ACTIVE status and spend threshold filters.
3. The matching set is sorted by creation timestamp descending, then id descending.
4. Fetch the first page under the zero-based contract, up to 20 items in content.
5. Total metadata must reflect the same filter criteria, according to how the implementation determines totals.
6. Execution capability and cost must still be evaluated against the actual store, mapping, and data.

Keeping the three roles distinct enables controlled repository scaling: Predicate determines the result set, Sort determines the order, and Pageable determines the slice to fetch along with that slice's order. When requirements exceed the built-in overloads, extending queries must keep content, count, and the business meaning of each item consistent.