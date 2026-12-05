# Sort, Sort.Order, and Sort.Direction

A request like "newest customers first, and if they have the same timestamp, sort by ID ascending" contains multiple pieces of information: there are two criteria, each criterion has its own direction, and the first criterion takes precedence over the second. Spring Data Commons represents that request using `Sort`, `Sort.Order`, and `Sort.Direction`.

In the **Sorting** chapter of the `SPRING_DATA_COMMONS` module, this lesson guides you through creating, combining, and passing sort objects into repositories. The goal is to read the order configuration accurately and understand which parts belong to the Commons contract and which parts must be translated by the store module into concrete query operations.

## 1. Three components and three responsibilities

| Component | What does it represent? | Example |
| --- | --- | --- |
| `Sort.Direction` | Sort direction | `ASC`, `DESC` |
| `Sort.Order` | A criterion consisting of a property, direction, and related options | `createdAt DESC` |
| `Sort` | A list of criteria in priority order | `createdAt DESC`, then `id ASC` |

You can visualize it as:

```text
Sort
  ├── Order(property = "createdAt", direction = DESC)
  └── Order(property = "id",        direction = ASC)
```

`Direction` does not contain a property name. `Order` describes a single criterion. `Sort` combines one or more criteria, or represents no dynamic sorting requirement.

These classes reside in the `org.springframework.data.domain` package:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.domain.Sort.Direction;
import org.springframework.data.domain.Sort.Order;
```

`Direction` and `Order` are nested types inside `Sort`; importing them separately simply keeps examples shorter.

## 2. Sort is a request description, not a Java collection sorter

Creating a `Sort` object does not change the order of any list:

```java
Sort sort = Sort.by(Direction.DESC, "createdAt");
```

You need to pass that object into a supported API, such as a repository method that accepts `Sort`, or place it inside a `Pageable`.

```mermaid
flowchart LR
    A["Application creates Sort"] --> B["Repository accepts Sort or Pageable"]
    B --> C["Store module interprets properties and options"]
    C --> D["Query operation with corresponding ordering"]
    D --> E["Results returned per store capability and contract"]
```

The diagram does not imply every store uses SQL. With JPA, the order may be translated into an appropriate query expression; a document store or another module has its own representation.

If you already have a `List<Customer>` in memory and want to sort it in Java, you need to use APIs like `Comparator` and `List.sort`. `Sort` does not act as a `Comparator` itself and does not reorder a list just because it was instantiated alongside it.

## 3. Creating Sort for one or more properties with the same direction

Suppose the `Customer` model has the following Java properties:

```text
Customer
  id: Long
  firstName: String
  lastName: String
  createdAt: Instant
  priority: Integer
```

The examples assume the store module supports sorting on these respective properties. `priority` can be nullable to illustrate null-handling options later.

### 3.1. Default is ascending

```java
Sort byLastName = Sort.by("lastName");
```

This configuration represents `lastName ASC`.

Multiple properties with the default direction:

```java
Sort byName = Sort.by("lastName", "firstName");
```

The order of criteria is:

```text
1. lastName ASC
2. firstName ASC
```

`firstName` only distinguishes elements that are equal on the `lastName` criterion. It does not take precedence simply because it appears last.

### 3.2. Specifying the direction explicitly

```java
Sort newestFirst = Sort.by(Direction.DESC, "createdAt");

Sort nameAscending = Sort.by(
    Direction.ASC,
    "lastName",
    "firstName"
);
```

In the overload accepting one `Direction` and multiple properties, that direction applies to all passed properties.

For example:

```java
Sort sort = Sort.by(Direction.DESC, "createdAt", "id");
```

means `createdAt DESC`, then `id DESC`. It does not express the case of `createdAt DESC`, then `id ASC`.

### 3.3. Properties must have meaning in the query model

`Sort.by("lastName")` takes a string, not a compiler-checked field reference. A typo like `"lastNmae"` will still compile, but fails when the module resolves the property or builds/executes the query.

When the error is detected depends on the API and store. Successfully creating a `Sort` object does not by itself prove the property exists and is sortable.

## 4. Sort.Order for criteria with different directions

Use individual `Order` instances when each property needs its own direction or options:

```java
Sort newestThenId = Sort.by(
    Order.desc("createdAt"),
    Order.asc("id")
);
```

This configuration is precisely:

```text
createdAt DESC
id ASC
```

An `Order` criterion contains information about the property, direction, case-insensitivity request, and suggested null handling. Getters can be used to inspect the configuration:

```java
Order order = Order.desc("createdAt");

String property = order.getProperty();
Direction direction = order.getDirection();
boolean ignoreCase = order.isIgnoreCase();
Sort.NullHandling nullHandling = order.getNullHandling();
```

This reads the request metadata. It does not verify whether the database accepts or applies every option.

### 4.1. Comparing by priority order

With two criteria:

```text
createdAt DESC, id ASC
```

the ordering is interpreted lexicographically:

1. Compare `createdAt` descending.
2. Only when equal on that criterion, compare `id` ascending.
3. If still equal across all criteria, the configuration does not distinguish between the two elements.

If you want ID to be the primary criterion, you must place it first. `Sort.by(Order.asc("id"), Order.desc("createdAt"))` has a different meaning.

### 4.2. A verifiable example

Assume all `createdAt` values are non-null:

| Illustrative input data order | `id` | `createdAt` |
| --- | --- | --- |
| A | 42 | `2026-11-21T10:00:00Z` |
| B | 7 | `2026-11-20T10:00:00Z` |
| C | 21 | `2026-11-21T10:00:00Z` |
| D | 19 | `2026-11-20T10:00:00Z` |

With `createdAt DESC, id ASC`, the expected ID order is:

```text
21, 42, 7, 19
```

The two newer elements come first; within each group sharing the same timestamp, the smaller ID comes first. The input data order is not an implicit criterion of the query.

## 5. Combining Sort instances and keeping configuration results

### 5.1. and appends additional criteria to the end

```java
Sort primary = Sort.by(Direction.DESC, "createdAt");
Sort secondary = Sort.by(Direction.ASC, "id");

Sort combined = primary.and(secondary);
```

`combined` represents `createdAt DESC`, then `id ASC`. The criteria of `secondary` are appended after the existing criteria, so they have lower priority.

`and` is not a filter-joining operation. It does not add a `WHERE` expression with an `AND` operator; it combines the ordering list.

### 5.2. Keeping the return value

Configuration operations such as `and`, `ascending`, `descending`, and `Order` options return the resulting configuration. Do not assume calling them mutates the original variable in place.

An easy-to-miss example:

```java
Sort sort = Sort.by("lastName");
sort.and(Sort.by("firstName"));
```

The snippet above ignores the returned value. If you want the combined configuration:

```java
Sort sort = Sort.by("lastName")
    .and(Sort.by("firstName"));
```

Or keep separate variables:

```java
Sort base = Sort.by("lastName");
Sort detailed = base.and(Sort.by("firstName"));
```

This usage rule makes it clear which configuration is the base and which is the extended configuration, without relying on in-place mutation side effects.

### 5.3. ascending and descending apply to all criteria

```java
Sort mixed = Sort.by(
    Order.desc("createdAt"),
    Order.asc("id")
);

Sort allDescending = mixed.descending();
```

`allDescending` has `createdAt DESC`, `id DESC`. It does not flip each relative direction to become `createdAt ASC`, `id DESC`.

Similarly, `mixed.ascending()` sets all criteria to ascending. To preserve different directions, build or adjust each `Order` according to your intent.

### 5.4. Do not use and as a property override

For example:

```java
Sort conflicting = Sort.by(Order.asc("id"))
    .and(Sort.by(Order.desc("id")));
```

`and` concatenates criteria; do not use it expecting the later criterion to replace an earlier criterion for the same property.

If the application allows the caller to change an existing sort direction, rebuild the final configuration after resolving duplicate properties. A criterion repeated with two directions makes the configuration hard to read and can produce redundant expressions in the store.

## 6. Sort.unsorted expresses no dynamic sorting requirement

```java
Sort none = Sort.unsorted();

boolean unsorted = none.isUnsorted();
boolean sorted = none.isSorted();
```

In this example, `unsorted` is `true`, while `sorted` is `false`.

Use `Sort.unsorted()` when an API accepts `Sort` but the caller adds no dynamic ordering. Do not pass null to represent this intent when the API requires a non-null parameter.

### 6.1. Unsorted is not a default order you can rely on

If the final query has no defined order, do not assume data will be ordered by ID, creation time, or insertion order. One run may look right due to the current query plan, but that is not an ordering contract.

On the other hand, `Sort.unsorted()` does not ask to remove any ordering already present in the query. A method with static ordering or a declared query with `ORDER BY` can still produce ordered results.

Strictly speaking, an unsorted configuration carries no additional dynamic `Order` entries. Final behavior still depends on reading the full query and module rules.

### 6.2. isSorted only describes the configuration object

`sort.isSorted()` indicates that the configuration has sorting criteria. It does not prove that the store supports all properties, applied case-insensitive sorting, or executed the query successfully.

To read each criterion:

```java
for (Order order : sort) {
    System.out.println(
        order.getProperty() + " " + order.getDirection()
    );
}
```

`Sort` allows iterating over its `Order` instances in the configuration's order. This is also the priority order that must be preserved when forwarding or transforming the sort request.

When using `getOrderFor`, handle the case where it is not found:

```java
Order idOrder = sort.getOrderFor("id");
if (idOrder != null) {
    System.out.println(idOrder.getDirection());
}
```

Do not treat the string produced by `toString()` as a SQL fragment that can be concatenated into a query. It is a representation of the configuration, not a generic query language contract.

## 7. Ignore case and null handling are requests requiring store support

### 7.1. Case-insensitive sorting

```java
Order nameOrder = Order.asc("lastName").ignoreCase();
Sort sort = Sort.by(nameOrder);
```

`ignoreCase()` attaches a case-insensitive sorting request to that criterion. It does not modify stored values, nor does it add a case-insensitive filter condition.

For example, an ordering instruction for `lastName` is different from a derived query with a `LastNameIgnoreCase` predicate. One specifies how to order the result set; the other specifies how to compare values to select elements.

How it is interpreted depends on the store, collation, data type, and query API. Do not infer that enabling `ignoreCase()` will simultaneously remove Vietnamese diacritics, normalize all Unicode forms, or apply a specific locale rule.

### 7.2. Suggesting nulls first or nulls last

```java
Order priorityOrder = Order.asc("priority").nullsLast();

Order nameOrder = Order.asc("lastName")
    .ignoreCase()
    .nullsFirst();
```

The values in `Sort.NullHandling`:

| Value | Intended meaning |
| --- | --- |
| `NATIVE` | Let the store use its native null handling |
| `NULLS_FIRST` | Suggest placing null values before non-null values |
| `NULLS_LAST` | Suggest placing null values after non-null values |

The `Order.asc` and `Order.desc` factories default to native null handling. You can restate that choice explicitly with `nullsNative()` when building a configuration.

**Null handling is a hint in the Commons abstraction.** A module or query path may support, be unable to apply, or reject the option. Being able to create `Order.nullsLast()` does not mean the final query is guaranteed to fulfill that request.

### 7.3. Direction and null position are two different pieces of information

`ASC` or `DESC` determines the direction of compared values according to store rules. It does not by itself define a uniform null rule across all database systems.

If null placement is a business requirement, verify support and results on the actual store. Do not assume `DESC` always means nulls last, or `ASC` always means nulls first.

If a module does not support the desired null placement, you may need to use a query expression or store-specific solution. Do not mutate null data into another value just to make a Sort configuration appear to work.

## 8. Property names and the boundary with the query language

### 8.1. Use names in the model that the query recognizes

Consider a JPA property:

```java
@Column(name = "last_name")
private String lastName;
```

The usual configuration is:

```java
Sort.by("lastName");
```

Do not change it to `Sort.by("last_name")` just because the column has that name. The physical column name and the Java property name are two different layers of information; the module performs the corresponding mapping.

With declared queries, some modules may accept aliases selected in the query according to their own rules. That capability does not turn every column name or alias into a valid property across all repository queries.

### 8.2. Nested paths depend on store capabilities

If the model adds `address` with a `city` property, a configuration can be:

```java
Sort.by("address.city");
```

This example is only meaningful when the module and query in use support that path. It does not require every store to automatically create joins, traverse every kind of reference, or produce the same semantics as a nested document.

Paths across multi-valued relationships can make the ordering requirement even more complex: you must determine which element provides the sort value and whether the query alters the result set. A property string does not replace query design for that scenario.

Do not mechanically copy the `_` convention from derived query names into every property string of every API. Use the path syntax that the specific API and module accept and support.

### 8.3. Sort is not a place to pass SQL or arbitrary expressions

A string like `"length(lastName)"` does not become a standard Commons property just by passing it to `Sort.by`.

If you need to sort by a function, computed expression, aggregation, or native query, you must use the appropriate mechanism supported by the module. Declared queries and native queries can also have their own restrictions on how dynamic Sort is accepted.

Separate the two cases clearly:

```text
Sorting by a supported domain property
Sorting by a store-specific query expression
```

This helps avoid writing a configuration that looks generic but only has meaning in one specific query path.

## 9. Passing Sort into a repository

A synchronous repository example:

```java
import java.util.List;

import org.springframework.data.repository.PagingAndSortingRepository;
import org.springframework.data.domain.Sort;

interface CustomerRepository
        extends PagingAndSortingRepository<Customer, Long> {

    List<Customer> findByLastName(String lastName, Sort sort);
}
```

This assumes the store managing the repository supports the corresponding find and sort APIs. The base interface declares operations like `findAll(Sort)`; additional derived methods allow filtering while passing dynamic ordering.

How to call it:

```java
Sort sort = Sort.by(
    Order.desc("createdAt"),
    Order.asc("id")
);

Iterable<Customer> all = repository.findAll(sort);

List<Customer> matching = repository.findByLastName(
    "Nguyen",
    sort
);
```

`lastName` is the filter value. `sort` is a control parameter; it is not bound as a business property in the method's predicate.

When adding no dynamic sort:

```java
List<Customer> matching = repository.findByLastName(
    "Nguyen",
    Sort.unsorted()
);
```

The returned items may still follow a static order if the method/query declares ordering elsewhere. Read the full query contract to know the final order.

### Projection results still require validly interpreted ordering

A query can return a projection instead of an entity and still accept Sort if the module supports it. However, which properties or aliases can be sorted must be determined by the actual query.

Do not assume that adding an accessor to a projection is enough for the store to automatically sort by a computed expression. Nor assume that only properties visible on the projection are allowed for sorting by every store; this rule must be checked against the module and query type.

## 10. Sort inside Pageable and stable ordering during pagination

To use the same ordering requirement in pagination:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Sort sort = Sort.by(
    Order.desc("createdAt"),
    Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 20, sort);
```

`0` is the first page index in this API, and `20` is the page size. `Sort` resides inside `Pageable` and is passed along with the page request.

An illustrative method can be:

```java
Page<Customer> findByLastName(String lastName, Pageable pageable);
```

This snippet uses `org.springframework.data.domain.Page`. For query methods accepting `Pageable`, place the sort configuration inside that object itself; do not add a separate `Sort` parameter to duplicate the same role.

### 10.1. Adding a criterion to distinguish tied values

If you only sort by `createdAt`, multiple customers may be equal on that single criterion. The store has no ordering constraint among those elements.

Adding a unique, non-null, sortable `id` helps define a clearer order across the dataset under consideration:

```text
createdAt DESC, id ASC
```

This is useful when paginating, taking the top group of elements, or comparing results across runs on unchanging data.

### 10.2. Deterministic ordering is not a data snapshot

If data is inserted, deleted, or modified between two page fetches, element positions can still shift. A unique tie-breaker does not by itself create a snapshot across multiple requests.

Therefore, distinguish two requirements: unambiguous ordering on a dataset and consistency when the dataset changes. The second requirement also involves pagination strategy, transactions, and store capabilities.

## 11. Parsing sort direction from input data

`Direction` has two values:

```java
Direction.ASC;
Direction.DESC;
```

You can parse a string using the API:

```java
Direction ascending = Direction.fromString("asc");
Direction descending = Direction.fromString("DESC");
```

The API accepts direction names case-insensitively. An invalid value such as `"up"` is not a defined direction and will be rejected with `IllegalArgumentException`.

The application should explicitly define how to handle missing or blank strings, instead of expecting every input format to normalize itself automatically:

```java
static Direction parseDirection(String value) {
    if (value == null || value.isBlank()) {
        return Direction.ASC;
    }
    return Direction.fromString(value.trim());
}
```

This is an example policy: missing direction defaults to ascending; the string is trimmed before parsing; any word other than ASC/DESC remains an error. `String.isBlank()` requires Java 11 or later.

Do not catch every exception and silently turn it into ASC if the API contract requires reporting an invalid direction. Callers need to know whether their request was accepted or replaced with a default.

## 12. Mapping application sort keys to properties

Public names on an API do not have to match Java property names. You can restrict choices and map them explicitly:

```java
import java.util.Map;

import org.springframework.data.domain.Sort;
import org.springframework.data.domain.Sort.Direction;
import org.springframework.data.domain.Sort.Order;

final class CustomerSorts {

    private static final Map<String, String> PROPERTIES = Map.of(
        "name", "lastName",
        "created", "createdAt",
        "priority", "priority"
    );

    private CustomerSorts() {
    }

    static Sort resolve(String requestedKey, String requestedDirection) {
        String key = requestedKey == null || requestedKey.isBlank()
            ? "name"
            : requestedKey.trim();

        String property = PROPERTIES.get(key);
        if (property == null) {
            throw new IllegalArgumentException(
                "Unsupported sort key: " + key
            );
        }

        Direction direction =
            requestedDirection == null || requestedDirection.isBlank()
                ? Direction.ASC
                : Direction.fromString(requestedDirection.trim());

        return Sort.by(
            new Order(direction, property),
            Order.asc("id")
        );
    }
}
```

How to call it:

```java
Sort sort = CustomerSorts.resolve("created", "desc");
```

The resulting configuration is `createdAt DESC`, then `id ASC`.

The choices in this example are explicitly documented:

| Input | Policy |
| --- | --- |
| Missing key | Use `name`, mapped to `lastName` |
| Missing direction | Use ASC |
| Key outside the list | Throw error |
| Direction outside ASC/DESC | Throw error |
| Secondary criterion | Always append `id ASC` |

Restricting and mapping keeps the API from directly depending on every internal property, while making supported choices controllable. The names in the list must still match the domain and queries of the actual store.

The example only accepts a single primary key. If supporting multiple criteria from the caller, preserve priority order, decide how to handle duplicate properties, and avoid re-adding an already present tie-breaker under a conflicting policy.

Hints like `ignoreCase` or null placement should also be added based on business requirements and verified store capabilities. Do not treat them as universally effective flags across all properties and modules.

## 13. Practice scenarios

Reuse the four rows of data from section 4, with non-null `createdAt`. The results below describe the expected order if the store supports the query and applies the corresponding criteria:

| Configuration | Expected ID order |
| --- | --- |
| `Sort.by(Order.desc("createdAt"), Order.asc("id"))` | `21, 42, 7, 19` |
| `Sort.by(Direction.DESC, "createdAt", "id")` | `42, 21, 19, 7` |
| `Sort.by(Order.asc("id"), Order.desc("createdAt"))` | `7, 19, 21, 42` |
| `mixed.ascending()` with `mixed` from section 5 | `7, 19, 21, 42` |
| `mixed.descending()` with `mixed` from section 5 | `42, 21, 19, 7` |

These are practice design scenarios, not the output of a test suite executed in this lesson.

### 13.1. Checking that return values are kept

Compare the configuration created by:

```java
Sort base = Sort.by(Order.desc("createdAt"));
base.and(Sort.by(Order.asc("id")));
```

with:

```java
Sort complete = Sort.by(Order.desc("createdAt"))
    .and(Sort.by(Order.asc("id")));
```

In the first snippet, `base` still lacks the secondary criterion simply because `and` was called and its result ignored. Data with identical timestamps will help expose that omission.

### 13.2. Checking unsorted by contract instead of accidental order

With `Sort.unsorted()`, verify that the configuration adds no dynamic criteria. Do not hardcode a fixed ID list as the default order if the query has no other ordering requirement.

If a repository method already has static ordering, verify the combined behavior of that specific query rather than using a blanket assumption for every method.

### 13.3. Verifying hints on the actual store

Prepare data containing:

- String values differing in letter case.
- Null and non-null values on a nullable property.
- Equal values on the primary criterion.

Cross-check store support, collation, and actual results. A check that only inspects `order.isIgnoreCase()` or `order.getNullHandling()` only verifies configuration metadata, not whether the store executes according to the hint.

## 14. Diagnosing configurations that do not produce expected results

| Symptom | What to check |
| --- | --- |
| Created Sort but in-memory list did not change | Was Sort actually passed into a supported API? |
| Secondary criterion has no effect | Is the combination order and return value of `and` kept? |
| Directions of multiple properties changed unintentionally | Was `ascending()` or `descending()` called on the whole Sort? |
| Query reports missing property | Java name, mapping, path, and query alias |
| Null placement is not as expected | Is the hint supported by the module and query type? |
| Upper/lowercase order differs from expectation | Collation, data type, and applicability of ignoreCase |
| Results swap positions between page fetches | Do criteria distinguish all elements and did data change? |
| Used unsorted but results are still ordered | Does the query have static ordering or a declared ORDER BY? |
| Configuration contains the same property multiple times | Is the combination policy mistaking `and` for an override? |

When troubleshooting a specific case, write out the final configuration in order:

```text
1. property, direction, ignoreCase, nullHandling
2. property, direction, ignoreCase, nullHandling
...
```

Then identify the query actually selected and how the store interprets the configuration. This way of reading separates Sort creation bugs from property mapping bugs, query capabilities, and storage engine comparison rules.

## 15. Self-check questions

1. Why is `Direction.DESC` alone not enough to express a sort criterion?
2. How does `Sort.by(Direction.DESC, "createdAt", "id")` differ from two `Order` instances with DESC and ASC directions?
3. Where does `and` add criteria, and what does that mean for priority?
4. Why must you keep the return value when building configurations through combining operations?
5. Does `Sort.unsorted()` guarantee ordering by ID or remove an existing ORDER BY?
6. What requirements do `nullsLast()` and `ignoreCase()` declare, and what still needs to be verified on the store?
7. Why is a physical column name not automatically a universal property name for Sort?
8. What does a unique tie-breaker help with during pagination, and why does it not create a snapshot across requests?

When building ordering for a repository, first determine **the properties to sort by**, **the direction of each property**, and **the priority among criteria**. Then add supported hints and pass the configuration into the appropriate API. `Sort`, `Order`, and `Direction` help express the requirement consistently; the store module decides how to execute that requirement against actual data.
