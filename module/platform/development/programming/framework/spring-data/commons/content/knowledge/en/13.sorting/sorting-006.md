# Static Sorting in Method Names and Dynamic Sorting

In Spring Data, filter conditions and result ordering are two separate parts of the query contract. A method that finds orders with status `PAID` does not specify which order comes first, especially when results are limited or paginated.

There are two common approaches in repositories:

- **Static sorting:** embed the property path and sort direction into the derived method name using `OrderBy`.
- **Dynamic sorting:** pass a `Sort` specification, or pass a `Pageable` containing a `Sort`, when calling the method.

Spring Data Commons provides abstractions such as `Sort`, `Sort.Order`, and `Pageable`. Each store module is responsible for translating that specification into an actual query. Not every query type or store supports every form of sorting.

After this lesson, you should be able to:

- Read the `OrderBy` portion of a method name accurately.
- Build multi-criteria ordering using `Sort`.
- Choose where to place default ordering and tie-breaker keys.
- Understand how static and dynamic ordering combine in contexts that support both.
- Avoid sorting the wrong scope of data during pagination.
- Constrain dynamic sort fields from an API under an explicit contract.

## 1. Model and data used in this lesson

Suppose the `PurchaseOrder` domain has the following properties:

| Java property | Illustrative type | Role |
|---|---|---|
| `id` | `Long` | Unique identifier, non-null |
| `status` | `String` | Order status |
| `createdAt` | `Instant` | Creation timestamp |
| `total` | `BigDecimal` | Total amount |
| `customer` | `Customer` | Object/association with separate mapping |

The main repository examples are placed in a Spring Data JPA context with appropriate mapping, connectivity, and repository scanning. Shared concepts are separated from store-specific constraints in later sections.

Illustrative data, all with status `PAID`:

| id | createdAt | total |
|---:|---|---:|
| 105 | 10:15 | 50 |
| 104 | 10:15 | 200 |
| 103 | 10:12 | 100 |
| 102 | 10:10 | 300 |

Three different requirements produce three different orders:

| Requirement | Criteria | id order |
|---|---|---|
| Newest first, break ties by id descending | `createdAt DESC, id DESC` | 105, 104, 103, 102 |
| Highest total first | `total DESC, id DESC` | 102, 104, 103, 105 |
| Newest first, when same timestamp prioritize total | `createdAt DESC, total DESC, id DESC` | 104, 105, 103, 102 |

Criteria are evaluated left to right. Subsequent criteria only break ties among records equal on preceding criteria.

### 1.1. No declared order means no ordering contract

A query without sorting may happen to return results by id or by how data was read on a single run. Do not rely on that observation as a contract.

Do not assume "natural order" means insertion order, primary-key order, or newest-first order. Access plans and data modifications can change the observed order.

## 2. Static sorting via OrderBy in method names

A derived method:

```java
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    List<PurchaseOrder>
    findByStatusOrderByCreatedAtDescIdDesc(String status);
}
```

Can be read as:

```text
find
  By Status
  OrderBy CreatedAt Desc
          Id        Desc
```

Meaning:

1. Filter by `status` using the argument value.
2. Sort descending by `createdAt`.
3. If timestamps are equal, sort descending by `id`.

The method accepts only one argument, `status`. `CreatedAt` and `Id` after `OrderBy` are sorting properties and do not create extra filter parameters.

### 2.1. A property can appear in both roles

Example:

```java
List<PurchaseOrder>
findByStatusAndTotalGreaterThanOrderByTotalAscIdAsc(
    String status,
    BigDecimal minimumTotal
);
```

Here:

- `TotalGreaterThan` is a filter condition, requiring the `minimumTotal` value.
- `TotalAsc` is ordering, requiring no extra total argument.
- `IdAsc` breaks ties when multiple orders have the same total.

The two roles are independent even though both mention the `total` property.

### 2.2. Limiting results still needs ordering

```java
List<PurchaseOrder>
findTop10ByStatusOrderByCreatedAtDescIdDesc(String status);
```

In modules supporting this derivation, the method expresses "fetch at most 10 orders according to the defined newest-first order."

Writing only `findTop10ByStatus` is not enough to express "the 10 newest orders." `Top10` limits the count; `OrderBy` describes the order.

### 2.3. When is static ordering appropriate?

Static sorting is appropriate when the order is a stable part of the use case:

- Fetching the newest orders for a specific feature.
- Polling a queue by a fixed priority.
- Returning chronological history with a clear tie-breaking rule.
- Creating a method where every caller needs the exact same order.

Changing static ordering requires changing the repository declaration. It is easy to read when there are few criteria, though method names can grow long if they combine many predicates and many sort criteria.

## 3. Dynamic sorting with Sort

When the same set of filter conditions needs multiple views, accept `Sort`:

```java
import java.util.List;

import org.springframework.data.domain.Sort;

List<PurchaseOrder> findByStatus(String status, Sort sort);
```

Invocation:

```java
Sort newestFirst = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);

List<PurchaseOrder> orders =
    repository.findByStatus("PAID", newestFirst);
```

`Sort` is a query control parameter. It does not become a value compared against a field named `sort`.

Another caller can use:

```java
Sort highestTotalFirst = Sort.by(
    Sort.Order.desc("total"),
    Sort.Order.desc("id")
);

List<PurchaseOrder> orders =
    repository.findByStatus("PAID", highestTotalFirst);
```

The filter condition stays the same, while result priority changes from creation timestamp to total amount.

### 3.1. Same direction for multiple properties

```java
Sort sort = Sort.by("createdAt", "id").descending();
```

This form sets descending direction for both properties. It does not mean reversing only the last property's direction.

### 3.2. Different directions for individual properties

```java
Sort sort = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.asc("id")
);
```

When timestamps match, smaller id comes first. This is a different contract from `id DESC`; choose intentionally.

### 3.3. Combining Sort is not in-place mutation

```java
Sort primary = Sort.by("createdAt").descending();
Sort combined = primary.and(Sort.by("id").descending());
```

`combined` has two criteria. `primary` remains the original specification.

If you only call `primary.and(...)` and discard the return value, do not expect the `primary` variable to have been modified.

### 3.4. Requesting no dynamic sort

```java
List<PurchaseOrder> orders =
    repository.findByStatus("PAID", Sort.unsorted());
```

Use `Sort.unsorted()` instead of passing null for the special parameter per the API contract.

For a method with only dynamic sorting, this means issuing no dynamic ordering request. It does not automatically choose id or creation timestamp as a default order.

If the method also has a static `OrderBy`, `Sort.unsorted()` is not a request to remove the static ordering.

## 4. When a method has both static OrderBy and dynamic Sort

Example in Spring Data JPA derived queries using the `PartTree` query-creation mechanism:

```java
List<PurchaseOrder> findByStatusOrderByCreatedAtDesc(
    String status,
    Sort sort
);
```

Invocation:

```java
Sort extraOrder = Sort.by(
    Sort.Order.desc("total"),
    Sort.Order.desc("id")
);

repository.findByStatusOrderByCreatedAtDesc("PAID", extraOrder);
```

In this mechanism, static ordering is placed first, and dynamic ordering is appended afterwards:

```text
createdAt DESC
total     DESC
id        DESC
```

The result against the table at the top of the lesson is `104, 105, 103, 102`.

`total DESC` only breaks ties among orders sharing the same `createdAt`. It does not move order id 102 to the front even though it has the largest total.

For other modules or query types, verify how sorting is actually applied. Do not extrapolate JPA derived query rules into a promise for every declared query or native query.

### 4.1. Dynamic Sort does not mean overriding static ordering

If the caller wants total amount as the primary criterion, a method with `OrderByCreatedAtDesc` cannot express that requirement under the combination rule above.

A cleaner design is using a method that only accepts `Sort`, then passing the complete desired order:

```java
repository.findByStatus(
    "PAID",
    Sort.by(
        Sort.Order.desc("total"),
        Sort.Order.desc("id")
    )
);
```

The default order can then live in the service or API parameter conversion layer. Callers can choose a different order without a static criterion sitting ahead of it.

### 4.2. Placing a unique key too early renders later criteria ineffective

Consider the method:

```java
List<PurchaseOrder> findByStatusOrderByCreatedAtDescIdDesc(
    String status,
    Sort sort
);
```

If `total ASC` is also passed, the logical order is:

```text
createdAt DESC, id DESC, total ASC
```

Because `id` is unique, there are no two orders tied after the id criterion for `total` to distinguish. Dynamic ordering is still described, yet it cannot alter order rankings.

If the requirement is "newest first, when same timestamp then lowest total first, and finally by id," the id key must come after total.

Do not place a static unique tie-breaker key ahead of criteria that callers still expect to have an effect.

### 4.3. Do not use Sort.and as an overriding map

```java
Sort conflicting = Sort.by("createdAt").descending()
    .and(Sort.by("createdAt").ascending());
```

`and` appends ordering specifications; it does not mean "replace the old direction of createdAt with the new direction."

A request containing the same property with two opposite directions is not a clean override. A module may turn it into redundant ordering or handle it under its own limits; do not rely on that to control priority.

Build a unified list of criteria without unintended duplicate properties.

### 4.4. Unsorted only omits the dynamic request

For a method with `OrderByCreatedAtDesc`:

```java
repository.findByStatusOrderByCreatedAtDesc(
    "PAID",
    Sort.unsorted()
);
```

Static ordering remains. If the API needs an option that truly applies no default order, the service/repository contract must be designed to represent that choice, rather than just passing `Sort.unsorted()` into a method that already has static ordering.

## 5. Domain property names and nested paths

### 5.1. Use Java properties in query derivation

If the Java property is `createdAt`, while the relational column is `created_at`:

```java
Sort.by("createdAt").descending();
```

is the domain-oriented expression in the JPA derived query example.

Do not switch to `Sort.by("created_at")` simply from seeing the column name in the database. Translating property names to storage identifiers belongs to the module's mapping.

For declared queries with aliases or specialized sort mechanisms, check that query type's contract; do not generalize an alias rule into assuming every `Sort` accepts arbitrary column names.

### 5.2. Nested paths

Suppose `Customer` has property `name`, and mapping permits querying through `PurchaseOrder.customer`.

A method name can be written as:

```java
List<PurchaseOrder>
findByStatusOrderByCustomer_NameAscIdAsc(String status);
```

The `_` explicitly marks the boundary between `customer` and `name`. It does not require a Java field named `customer_name`.

With a dynamic sort API supporting dot paths:

```java
Sort byCustomer = Sort.by(
    Sort.Order.asc("customer.name"),
    Sort.Order.asc("id")
);
```

Both approaches intend to sort by customer name, then by order id, in a supported module context.

### 5.3. A valid path does not guarantee all behaviors

You should also check:

- Whether the property path is ambiguous or misspelled.
- Whether the store supports traversing that embedded object, association, or reference.
- If an intermediate object is missing/null, how records are handled.
- Whether sorting introduces extra joins or increases query cost.
- If traversing a collection, what rule determines how an order with multiple child values is sorted.

Sorting through an association does not mean the entire association has been fetched for the caller. In JPA, fetch plans remain a separate concern.

## 6. Sorting with Pageable

A pagination contract:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

Page<PurchaseOrder> findByStatus(
    String status,
    Pageable pageable
);
```

Invocation:

```java
import org.springframework.data.domain.PageRequest;

Sort newestFirst = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);

Pageable request = PageRequest.of(0, 20, newestFirst);

Page<PurchaseOrder> page =
    repository.findByStatus("PAID", request);
```

Page index in `PageRequest` starts at 0. Sort inside `Pageable` is the ordering requirement accompanying limit/pagination.

### 6.1. Place sort in one place in pagination signatures

Do not add a separate `Sort` parameter alongside `Pageable` expecting two ordering control sources:

```java
// Do not use this pattern as a pagination contract:
Page<PurchaseOrder> findByStatus(
    String status,
    Pageable pageable,
    Sort sort
);
```

`Pageable` already contains sort. Special parameter combinations must still obey Spring Data rules; do not assume the framework automatically resolves priority between them.

Build `Pageable` with the final ordering the API needs.

### 6.2. Stable ordering requires a tie-breaker key

Sorting solely by `createdAt DESC` does not determine the order between id 105 and 104 in the example data, because they share the same timestamp.

Adding `id DESC` establishes the order between those records. In a model assuming id is unique and non-null, this is a suitable tie-breaker criterion.

This gives pages and limited result sets well-defined meaning. However, deterministic ordering does not create an immutable snapshot. When data is inserted/deleted/updated between two reads, offset pagination can still exhibit duplicate or skipped items.

If the use case requires cursor/keyset scrolling or a consistent snapshot, choose a mechanism aligned with the module and data requirements.

### 6.3. Sorting after fetching a page only reorders within the page

Suppose the repository already selected 20 records for the first page without applying the desired total-amount order. Then the service sorts those 20 elements in Java.

The result is merely "20 already-fetched records, reordered by total." It is not "the 20 orders with the highest total across the entire matching set."

Ordering that must affect which records belong in the page must be applied in the query before limiting data. Loading everything and sorting in memory has a different cost and scope, which must be intentionally designed.

## 7. Sort direction, letter case, and nulls

`Sort.Order` holds more than a property name. It can also carry requirements for direction, case handling, and null placement.

Example creating a specification:

```java
Sort.Order nameOrder = Sort.Order.asc("customer.name")
    .ignoreCase()
    .nullsLast();
```

This is a desired specification. It does not prove the module and store will execute every option completely.

### 7.1. IgnoreCase is not a universal collation rule

How uppercase/lowercase, Vietnamese diacritics, and Unicode characters sort depends on the store, collation, and how the module generates expressions.

`ignoreCase()` may require transforming expressions or a specialized mechanism. It does not automatically deliver linguistically accurate sorting for every language, and it can alter index usage.

If the business requires sorting Vietnamese names, examine collation and concrete data cases rather than checking only a single uppercase/lowercase pair.

### 7.2. NullsFirst/NullsLast are requests requiring verification

The options `nullsFirst()`, `nullsLast()`, and `nullsNative()` express null-handling policy in the sort specification.

A module may support, be unable to apply, or reject an option in the query type in use. For example, do not assume every JPA Criteria query-building path can translate these null-handling hints into corresponding expressions.

`nullsNative()` lets the store decide per native behavior; it does not mean nulls always appear last.

### 7.3. Data types affect ordering

A total amount stored with a proper numeric type does not sort the same way as a string representing numbers. Similarly, timestamps stored as strings with inconsistent formats may fail to produce chronological ordering.

Switching from static sort to dynamic sort cannot fix incorrectly typed data mappings.

## 8. Designing constrained dynamic sorting for APIs

Do not accept an arbitrary property string from clients and use it unchecked as a public query contract. Clients need a stable set of choices; the domain can evolve.

One approach is mapping public keys to internal properties:

| Public key | Domain property | Purpose |
|---|---|---|
| `created` | `createdAt` | Creation timestamp |
| `amount` | `total` | Total amount |

The id key is appended on the server as a tie-breaker criterion, rather than allowing it to repeat arbitrarily in inputs.

### 8.1. Factory producing complete ordering

The following example uses a switch expression, assuming Java 17 or later:

```java
import org.springframework.data.domain.Sort;

public final class OrderSorts {

    private OrderSorts() {
    }

    public static Sort from(
        String requestedKey,
        String requestedDirection
    ) {
        String key = requestedKey == null
            ? "created"
            : requestedKey;

        String property = switch (key) {
            case "created" -> "createdAt";
            case "amount" -> "total";
            default -> throw new IllegalArgumentException(
                "Unsupported sort key: " + key
            );
        };

        Sort.Direction direction = requestedDirection == null
            ? Sort.Direction.DESC
            : Sort.Direction.fromString(requestedDirection);

        return Sort.by(new Sort.Order(direction, property))
            .and(Sort.by(Sort.Order.desc("id")));
    }
}
```

Invocation:

```java
Sort defaultSort = OrderSorts.from(null, null);
// createdAt DESC, id DESC

Sort amountAscending = OrderSorts.from("amount", "asc");
// total ASC, id DESC
```

In this example, id is always descending per the API policy. It does not have to share the same direction as the primary criterion; what matters is an explicit, deterministic rule.

Keys outside the list are rejected. Invalid directions are also rejected by the `Sort.Direction` API. The HTTP layer should map input errors to responses matching the application contract.

### 8.2. Placing defaults at a chosen boundary

The service uses a method with only dynamic sorting:

```java
Sort sort = OrderSorts.from(sortKey, sortDirection);

List<PurchaseOrder> result =
    repository.findByStatus(status, sort);
```

Or uses the same sort for pagination:

```java
Pageable request = PageRequest.of(
    pageNumber,
    pageSize,
    OrderSorts.from(sortKey, sortDirection)
);

Page<PurchaseOrder> result =
    repository.findByStatus(status, request);
```

In this design:

- The repository receives the full resolved ordering.
- Defaults live in the factory/service.
- Client-selected ordering can act as the primary criterion.
- The tie-breaker key is added once.

Do not simultaneously put an unreplaceable static default order in the method name and interpret dynamic sort as the ability to completely override that default.

### 8.3. Sort input is query configuration

Constrain based on the use case:

- Which fields are allowed for sorting.
- Whether nested paths are permitted.
- Maximum number of criteria.
- Whether duplicate properties are stripped or rejected.
- Which default is used when sort is omitted.
- How invalid input values are reported.

Do not concatenate raw input strings directly into SQL/JPQL or expression names. If sorting by a computed expression is needed, that is a specific capability of the query type/module and must be designed explicitly.

Sort only controls ordering. It does not enforce authorization conditions or restrict the dataset; filter conditions must be maintained properly in the query.

## 9. Support scope by store and query type

| Context | What to verify |
|---|---|
| JPA derived query | Persistent properties, paths, static/dynamic combination, and actual query |
| JPA declared query | JPQL/native query, aliases, ability to apply or rewrite sort |
| MongoDB | Mapped fields, embedded/reference data, collation, arrays, and indexes |
| JDBC/R2DBC | Derived query vs. declared SQL; dialect and sort parameter support |
| Cassandra | ORDER BY restrictions by CQL clustering columns and partition scope |
| Neo4j | Property/node/relationship mapping and corresponding Cypher queries |
| Elasticsearch | Fields with sortable mappings, e.g., keyword for strings; nested/multi-value if any |

### 9.1. Declared queries do not derive full semantics from method names

When a declared query is used, that query string or declaration mechanism is the primary source of the query. Do not assume an `OrderBy` fragment in the method name is still applied as in a derived query.

Similarly, a `Sort` parameter is not a guarantee that the module can automatically rewrite every complex SQL statement. Native queries, functions, aliases, groupings, and unions may have different limitations.

Distinguish "static sort in a derived name" from "fixed ORDER BY in a declared query." Both are static in source code, yet they do not share identical processing rules.

### 9.2. Sort does not create access operations the store does not offer

CQL does not become an engine capable of global sorting on arbitrary columns just because a method accepts `Sort`. A document reference does not automatically become a join to sort by fields in another document.

If requirements exceed query derivation capabilities, use an appropriate API or fragment, or revisit the data model.

### 9.3. Projections do not automatically define storage paths

A DTO having a display property `displayAmount` does not mean the domain has a queryable property with that name.

When sorting projection results, check whether the module accepts domain property names, aliases, or expressions. Map API choices to identifiers supported by the query type, rather than exposing every DTO getter name as a sort key.

## 10. Performance: dynamic sorting also needs a query budget

Static ordering helps predict common access paths. Dynamic sorting opens up more possibilities, while also potentially generating queries that struggle to use indexes.

With relational stores, a query filtering on status and sorting by timestamp/id may need an index aligned with both the filter and the ordering. Exact design depends on the DBMS, sort directions, selectivity, and execution plan.

You do not need to create indexes for every permutation a client could invent. The set of allowed sort keys should reflect application needs and operational capacity.

What to observe:

- Number of records scanned before gathering enough results.
- Whether sorting is index-backed or processes a large intermediate set.
- Join costs for nested paths.
- Latency on deep pages.
- Whether ignore-case/collation options affect the access plan.

Successfully constructing a `Sort` object only proves the specification was built. It does not evaluate execution cost.

## 11. Choosing an ordering approach by use case

| Use case | Suitable organization |
|---|---|
| Every caller always needs the same order | Derived method with explicit static `OrderBy` |
| Callers can choose the primary criterion | Method accepting `Sort`, default resolved in service/API |
| One fixed priority, callers only choose secondary tie-breaking | Can combine static/dynamic if module supports it and priority order is clearly documented |
| Paginated results | Put final ordering into `Pageable`, with an appropriate tie-breaker key |
| Sorting by expressions or complex structures | Declared query or specialized API/fragment supported by the module |

An application can use different approaches for different use cases. There is no need to force every repository method into one style if business contracts differ.

What matters is that callers know whether they are choosing the entire order or only adding secondary criteria. Method names, sort factories, and API documentation must be consistent on this point.

## 12. Diagnosing common issues

| Symptom | Possible cause | What to check |
|---|---|---|
| Chose dynamic sort yet results still prioritize creation date | Static ordering is prepended | `OrderBy` portion and query combination rules |
| Added dynamic sort yet saw no effect | Unique key already appears earlier | Position of id in the criteria list |
| Called `and` yet new criterion is missing | Return value discarded | Final Sort variable passed to the query |
| Column name matches DB yet sort errors | Column name used instead of domain property | Mapping and naming contract of the query type |
| Two records with the same timestamp swap positions | Incomplete tie-breaking order | Add a suitable key, usually the identifier |
| Top/Page contains the wrong group of records | Sorting only occurred after fetching data | Placement of sort relative to limit/pagination |
| Nulls do not appear as desired or query rejected | Hint unsupported or native behavior differs | Module, query type, and null policy |
| Vietnamese names sort unexpectedly | Different collation or string rules | Store configuration and representative data |
| Nested sort slows down query | Joins/data traversal incurred | Actual query and indexes |
| `Sort.unsorted()` still produces ordered results | Ordering already embedded in name/query | Sources of ordering outside the dynamic parameter |

### 12.1. Distinguish specification errors from execution errors

`Sort.by("unknownProperty")` can build a string specification. That does not prove the domain has that property.

Errors may arise when the module resolves paths or builds/executes the query. A check that merely constructs a `Sort` object does not verify the full repository contract.

Conversely, out-of-order data bugs can happen even when the query is valid: criteria were combined with a different priority than the caller expected.

### 12.2. Read the final order from left to right

When diagnosing, write out the full logical order:

```text
1. createdAt DESC
2. total ASC
3. id DESC
```

Then ask:

- Is the first criterion the one that needs global priority?
- Which two records remain tied after each step?
- Is an earlier criterion already unique?
- Is a property repeated with opposing directions?
- Which part comes from the method name, and which part from the caller?

Reading this way often reveals the cause before any query changes are needed.

## 13. Verifying behavior in real projects

With the four orders at the start of the lesson, you can use these expectations:

| Case | Expected order |
|---|---|
| Static `CreatedAtDescIdDesc` | 105, 104, 103, 102 |
| Dynamic `total DESC, id DESC` | 102, 104, 103, 105 |
| Dynamic `total ASC, id DESC` | 105, 103, 104, 102 |
| Static `createdAt DESC` then dynamic `total DESC, id DESC` in the stated JPA context | 104, 105, 103, 102 |
| Fetch at most 2 by `createdAt DESC, id DESC` | 105, 104 |

Data with two orders sharing the same timestamp helps catch tie-breaking bugs. If every value is distinct, a wrong or missing secondary criterion may go unnoticed.

Additionally, cover these cases:

- No results.
- Single element.
- Multiple elements sharing the primary criterion.
- Invalid sort keys and invalid directions.
- No sort selection passed, using the default policy.
- Empty collections or null values on relevant properties if allowed by the domain.
- Paginated queries, especially boundaries between two pages.
- Real query types/stores with their own sort limitations.

A mock repository does not prove how the module combines static and dynamic sorting. Verifying combination rules and queries must go through a real repository appropriate for the project.

Do not expect a query missing a tie-breaker key to change order between two runs before considering it nondeterministic. Two runs happening to match does not create a new guarantee.

## 14. Practice exercises

### Exercise 1: Reading parameters and ordering correctly

Does the method:

```java
findByStatusOrderByCreatedAtDescIdDesc(String status)
```

need to accept `createdAt` and `id` as extra arguments?

**Solution hint:** No. The two properties after `OrderBy` describe ordering. The `status` argument serves the filter condition before `OrderBy`.

### Exercise 2: Can dynamic Sort replace static priority?

In a JPA derived query under the mechanism described, a method has `OrderByCreatedAtDesc`. The caller passes `Sort.by("total").descending()` and expects the order with the largest total at the top of the entire result set.

**Solution hint:** That expectation does not match the combination rule. `createdAt DESC` remains the primary criterion, and `total DESC` only breaks ties afterwards. To let callers choose the primary criterion, use a method taking only Sort and resolve defaults in the service/API.

### Exercise 3: A criterion with no chance to break ties

The final order is:

```text
createdAt DESC, id DESC, total ASC
```

With a unique id, can `total ASC` ever change the order between two orders?

**Solution hint:** No. After the id criterion, no two distinct orders remain tied for total to differentiate. Place id after business criteria that still need to have an effect.

### Exercise 4: Sorting in Java after fetching a page

The service fetches the first page of 20 orders in a different order, then sorts those 20 orders by total descending. Can this be called the 20 highest-total orders of the entire set?

**Solution hint:** No. The service only reorders the already-selected subset of data. Ordering that determines which records enter the page must be applied before result limiting in an appropriate query.

### Exercise 5: Distinguishing column names and properties

The column is `created_at`, and the Java property is `createdAt`. In a standard JPA derived query, which name should be passed to Sort?

**Solution hint:** Use `createdAt`. Mapping translates it to the column name. Do not arbitrarily apply column-name or alias rules from a specialized query to all repositories.

### Exercise 6: NullsLast has been specified

Code constructs `Sort.Order.asc("customer.name").nullsLast()`. Can you conclude every store/query will place nulls at the end?

**Solution hint:** No. This is a request inside the sort specification. You must verify the capability of the module, query type, and store; in some cases the option is not applied or is rejected.

### Exercise 7: Deterministic ordering and changing data

`createdAt DESC, id DESC` is in place. Can you guarantee offset pagination will never duplicate or skip elements when data is continuously inserted/deleted?

**Solution hint:** No. A tie-breaker key clarifies ordering over the current dataset, but does not create a snapshot. Consistent scrolling requirements must be designed around the store's pagination mechanism and consistency guarantees.

## 15. Points to remember

- `OrderBy` in a method name sets static ordering for a derived query.
- `Sort` or sort inside `Pageable` lets callers supply dynamic ordering requirements within what the module supports.
- Criteria are evaluated left to right; unique keys should be placed after criteria that still need to break ties.
- In the illustrated JPA derived query, the dynamic part is appended after the static part rather than overriding it.
- `Sort.and` combines specifications and returns a new value; use the returned object.
- Ordering must be applied before limit/pagination if it determines which group of records is retrieved.
- Use property/domain path names per the query contract, constrain public choices, and add tie-breaker keys deliberately.
- Mapping, null handling, collation, indexes, and each store's capabilities still determine actual runtime behavior.
