# ignoreCase, nullHandling, and Store Support Levels

In the **Sorting** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), `Sort.Order` describes more than just property names and ascending or descending directions. It can also carry a case-insensitive comparison request and hints for the placement of null values.

Commons provides a common expression model. The store module, query construction path, persistence API version, provider, and database determine how that model is translated into actual ordering. Therefore, you must distinguish **declared metadata** from **behavior executed by the datastore**.

## 1. What information does an Order contain?

Suppose the `Customer` model has the following Java properties:

| Property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Unique identifier, non-null in the examples. |
| `displayName` | `String` | Display name, may be absent. |
| `region` | `String` | Region code for filtering data. |

You can create a sort request:

```java
import org.springframework.data.domain.Sort;

Sort.Order byName = Sort.Order.asc("displayName")
    .ignoreCase()
    .nullsLast();

Sort sort = Sort.by(
    byName,
    Sort.Order.asc("id")
);
```

Intent of the example:

1. Compare names in ascending order.
2. Ignore case differences in the way the store can perform it.
3. Place null name values at the end.
4. Use ascending ID to break ties among records considered equal by name.

You can inspect the metadata:

```java
System.out.println(byName.getProperty());     // displayName
System.out.println(byName.getDirection());    // ASC
System.out.println(byName.isIgnoreCase());    // true
System.out.println(byName.getNullHandling()); // NULLS_LAST
```

This check proves the Order carries the desired flags. It does not verify the generated query, collation, or order of returned records.

Methods such as `ignoreCase()`, `nullsFirst()`, and `nullsLast()` return a new Order. Therefore, you must keep the return value. See [Sort.Order API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Sort.Order.html).

Example where the return value is forgotten:

```java
Sort.Order order = Sort.Order.asc("displayName");

order.ignoreCase();
order.nullsLast();
```

In this snippet, the `order` variable still points to the initial configuration. The proper way is to reassign or chain calls as in the first example.

## 2. ignoreCase affects comparison during sorting

`ignoreCase()` expresses a case-insensitive sorting request for an appropriate property, typically a string.

For example, a store might translate that request into a comparison based on:

```text
lower(displayName)
```

Another store might require collation configuration. Do not equate the Commons flag with a fixed SQL syntax across all modules.

### Not a filter predicate

The following two requests are different:

```java
List<Customer> findByDisplayNameIgnoreCase(String displayName);
```

and:

```java
Sort.Order.asc("displayName").ignoreCase();
```

In the first method, `IgnoreCase` belongs to the derived query's predicate and relates to value matching, if supported by the module.

In the second Order, the flag relates to how ordering comparison is performed. It does not add a search filter and does not make the query select only matching names.

### Does not automatically normalize stored data

Setting `ignoreCase()` does not mean:

- Names in the database are converted to lowercase.
- Returned entity values have their casing altered.
- Strings are trimmed or stripped of diacritics.
- All Unicode rules and all languages are handled identically.
- This flag makes sense for numeric, temporal, or arbitrary custom types.

For Vietnamese names, requirements regarding casing, diacritics, and locale ordering must be specified separately. A single ignoreCase flag does not fully describe those choices.

## 3. nullHandling is a hint about null placement

`Sort.NullHandling` has three values:

| Value | Intent |
| --- | --- |
| `NATIVE` | Let the store decide how to place nulls. |
| `NULLS_FIRST` | Request nulls to appear before non-null values. |
| `NULLS_LAST` | Request nulls to appear after non-null values. |

The corresponding declarations:

```java
Sort.Order nativeOrder =
    Sort.Order.asc("displayName").nullsNative();

Sort.Order nullsFirst =
    Sort.Order.asc("displayName").nullsFirst();

Sort.Order nullsLast =
    Sort.Order.asc("displayName").nullsLast();
```

The API calls these **hints**. Execution capability depends on the datastore and query processing path. See [Sort.NullHandling API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Sort.NullHandling.html).

`NATIVE` does not mean enabling a native SQL query. It simply delegates the null-placement policy to the store in the current query context.

### Sort direction and null placement are two separate choices

If supported exactly as requested:

```java
Sort.Order.desc("displayName").nullsLast();
```

expresses non-null names in descending order, followed by records with null names.

Do not infer that nulls always come last on ASC or always come first on DESC on every store. That may be the default of one specific system, not a universal Commons rule.

### Does not filter out null records

`nullsLast()` changes the desired position of records with null values; it does not add an `IS NOT NULL` condition.

In Java, null, the empty string `""`, and whitespace-only strings are distinct values. Whether the store or mapping normalizes them must be evaluated separately. Do not use nullHandling as a data-cleaning mechanism.

Nullability annotations in Java code also do not determine null position during sorting.

## 4. Combining ignoreCase, nullHandling, and secondary criteria

Use a fixed dataset:

| id | displayName |
| --- | --- |
| 11 | An |
| 12 | an |
| 13 | Binh |
| 14 | null |
| 15 | BINH |
| 16 | an |

Assume the environment implements the following contract accurately:

```text
Names ascending, case-insensitive.
Null names last.
Names considered equal are broken by id ascending.
```

Expected ID order:

```text
11, 12, 16, 13, 15, 14
```

The `An/an` group has three elements; the `Binh/BINH` group has two elements. The ID criterion establishes order within each group.

If you change only the name direction to DESC while keeping `NULLS_LAST` and ID ASC:

```java
Sort sort = Sort.by(
    Sort.Order.desc("displayName").ignoreCase().nullsLast(),
    Sort.Order.asc("id")
);
```

then the expectation under this comparison model is:

```text
13, 15, 11, 12, 16, 14
```

You do not simply reverse the entire ASC list: the ID criterion remains ascending and nulls are still requested at the end.

The orders above are expectations for the stated ASCII dataset and assumed comparison contract. For data with diacritics or other locale characters, determine the corresponding collation before locking in expectations.

## 5. Support level depends on both version and query construction path

You can visualize the steps:

```text
Sort.Order
  -> module receives Sort
  -> translates to Criteria, query string, or store command
  -> provider/driver processes
  -> store compares according to data type and collation
```

A limitation at any step can cause the request to be rejected or fail to take effect as the author expected.

### Concrete example in Spring Data JPA's Criteria path

In the Spring Data JPA `3.5.x` source branch, `QueryUtils.toJpaOrder(...)` rejects null handling other than `NATIVE` with `UnsupportedOperationException`. That same path applies ignoreCase using a lower expression when the property is a String. See [QueryUtils on the 3.5.x branch](https://github.com/spring-projects/spring-data-jpa/blob/3.5.x/spring-data-jpa/src/main/java/org/springframework/data/jpa/repository/query/QueryUtils.java).

At tag `4.1.0`, the corresponding Criteria path converts the hint to `jakarta.persistence.criteria.Nulls` and passes it into CriteriaBuilder overloads; String expressions with ignoreCase still go through lower. See [QueryUtils at tag 4.1.0](https://github.com/spring-projects/spring-data-jpa/blob/4.1.0/spring-data-jpa/src/main/java/org/springframework/data/jpa/repository/query/QueryUtils.java).

These two examples show why you should not generalize that "JPA always supports" or "JPA never supports" based on experience with a single version.

| Observed evidence | Conclusion you can draw |
| --- | --- |
| Order creation succeeds | Commons metadata has been expressed. |
| A version forwards the hint to Criteria API | A forwarding path exists in that version; a compatible provider environment is still needed. |
| A Criteria path rejects the hint | That path cannot satisfy the requirement via this hint. |
| A native query runs properly | The specific query and store can execute the written order. |
| A test on another store passes | Not sufficient proof that the deployment environment behaves identically. |

Do not infer the capabilities of declared JPQL, native queries, and derived queries from a Criteria path alone. When diagnosing, note the exact version, query type, and provider rather than just the module name.

## 6. Collation describes more than case insensitivity

Collation governs how strings are compared. Depending on the store and configuration, it can involve:

- Language or locale.
- Case sensitivity.
- Diacritic sensitivity.
- Handling of whitespace, punctuation, or numeric substrings.
- Unicode normalization and character comparison.

Therefore, two environments both described as "case-insensitive" can still yield different orders for certain data.

### Example in MongoDB

Spring Data MongoDB has a `Collation` abstraction for MongoDB's string comparison rules. It can be applied via query/operation options and repository mechanisms supported by the module.

An important note is that collation applies to the entire operation, not as an arbitrary per-field flag. If you change collation to serve sorting, also consider its impact on string comparisons within that operation.

Index collation must also match the operation so that the index can serve the required comparisons. See [Spring Data MongoDB — Collations](https://docs.spring.io/spring-data/mongodb/reference/mongodb/collation.html).

Do not assume that `Sort.Order.ignoreCase()` is translated into every collation configuration needed by the business. For stores with their own mechanisms, use and verify the module's mechanism.

### With Vietnamese data

If the product requires sorting names according to Vietnamese rules, explicitly document cases that must be distinguished, such as:

```text
An, an, Án
Dang, Đặng
Diacritic strings represented in different Unicode forms
```

Do not finalize the ordering of these values solely from the ignoreCase flag name. Choose the comparison rule and then build an appropriate verification dataset.

## 7. Applying Sort to a repository when the query path supports it

Illustrative repository:

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {

    List<Customer> findByRegion(String region, Sort sort);

    Page<Customer> findByRegion(
        String region,
        Pageable pageable
    );
}
```

In an environment confirmed to support the chosen sort contract:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
    Sort.Order.asc("displayName").ignoreCase().nullsLast(),
    Sort.Order.asc("id")
);

Pageable request = PageRequest.of(0, 3, sort);

Page<Customer> page = repository.findByRegion("SOUTH", request);
```

`displayName` is the Java property of the model. Do not replace it with the SQL column name `display_name` in a derived query's Sort.

For queries with `Pageable`, place Sort inside Pageable. Do not add a separate Sort parameter alongside Pageable in the same query method.

Flags are set on individual Order instances. `ignoreCase()` on the displayName Order does not mean other criteria, such as ID, are also switched to string comparison.

### Pagination requires a total ordering

When ignoring letter case, multiple name values with different spellings can fall into the same comparison group. The ID criterion provides a complete ordering for the dataset under consideration.

It does not freeze data between two page requests. If data changes, pagination strategy and consistency guarantees still need to be designed around business requirements.

## 8. When you need to express ordering directly in the store

If the current query path does not satisfy the contract via hints, one option is to declare a query or implement a custom repository tailored to the store's exact capabilities.

**PostgreSQL-specific** SQL example, assuming the table has columns `id`, `display_name`, `region`:

```sql
SELECT id, display_name, region
FROM customer
ORDER BY lower(display_name) ASC NULLS LAST,
         id ASC;
```

The query writes three decisions directly:

- Use PostgreSQL's `lower` as the name comparison expression.
- Place nulls last.
- Break ties on equal values using ID.

PostgreSQL allows specifying `NULLS FIRST` or `NULLS LAST` per ORDER BY expression. See [PostgreSQL — Sorting Rows](https://www.postgresql.org/docs/current/queries-order.html).

PostgreSQL's `lower` function operates according to the database's locale rules. Do not treat it as diacritic stripping or comprehensive case folding for all Unicode. See [PostgreSQL — String Functions](https://www.postgresql.org/docs/current/functions-string.html).

This is a store-specific approach. When putting it into a Spring Data JPA native query or another adapter, configure the corresponding bindings, mappings, and result types.

If the query also has filter predicates, pagination, or a separate count query, keep the contract consistent across all those parts. Switching to an explicit query does not automatically solve all mapping and performance issues.

## 9. Java Comparator has a different scope from store sorting

For a small dataset intentionally loaded in full, you can sort in memory:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

Comparator<Customer> comparator = Comparator
    .comparing(
        Customer::getDisplayName,
        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
    )
    .thenComparing(Customer::getId);

List<Customer> sorted = new ArrayList<>(customers);
sorted.sort(comparator);
```

This assumes `customers` is the complete set to sort and ID is non-null.

This Comparator applies the chosen Java rules; it does not guarantee matching database collation.

### Do not re-sort individual pages as a substitute for sorting the whole set

If the database already selected a page using a different order, sorting the contents of that single page will not bring records belonging to other pages into the right position.

For example, the first page might have picked up a null record while leaving a non-null name on a later page. Moving null to the end of the first page still fails to satisfy "nulls last" across the entire result set.

Therefore, choosing Java-side processing must be tied to a clear contract: full data in memory, or another intentionally designed aggregation mechanism.

### Reversing direction and nulls requires preserving operation order

If you want descending names while keeping nulls last in a Comparator, reverse the comparator of non-null values before wrapping:

```java
Comparator<String> namesDescendingWithNullLast =
    Comparator.nullsLast(
        String.CASE_INSENSITIVE_ORDER.reversed()
    );
```

Reversing a comparator already wrapped with nullsLast reverses the null position as well. This is an example showing why normal value direction and null position must be read separately in each API.

## 10. Metadata verification and store verification answer two different questions

A metadata check can confirm:

```text
property     = displayName
direction    = ASC
ignoreCase   = true
nullHandling = NULLS_LAST
```

To verify behavior, you must run a real query against the appropriate module and store environment.

A representative set of cases:

| Data or configuration case | What to observe |
| --- | --- |
| An and an | Are they treated as the same comparison group per the contract? |
| Two equal name values | Does the ID criterion break ties correctly? |
| Null alongside non-null names | Do nulls appear at the declared position? |
| DESC combined with NULLS_LAST | Are nulls still last or simply inverted by store default? |
| Empty string, whitespace, null | Are they conflated by mapping or store rules? |
| Names with diacritics and different Unicode forms | Does collation satisfy the chosen language rules? |
| Fetching multiple pages from fixed data | Is cross-page order consistent with the overall query? |
| Unsupported hint | Does the application reflect the limitation accurately instead of silently changing the contract? |

When the environment uses JPA, record the JPA module version, provider, and query type. When using MongoDB, record the collation and related index configuration. A test that merely prints Sort cannot replace these verifications.

If using a substitute database in testing, evaluate differences in null ordering and collation before using those results to draw conclusions about the deployment environment.

## 11. Designing the sorting contract and handling support limits

A sufficiently clear requirement can be written as:

```text
Within the set of customers for the selected region:
- names ascending according to the defined comparison rule;
- case-insensitive according to that rule;
- null names at the end;
- ID ascending when names are considered equal.
```

Then choose an implementation approach that meets the contract in the real environment.

If the store or query path does not support it, options can include:

1. Using an explicit query or appropriate store API.
2. Designing a normalized sort key according to business rules and keeping it synchronized with the source data.
3. Processing in memory when data volume and scope allow.
4. Declaring a different fallback policy if the product accepts it and callers understand the change.

You should not catch an "unsupported" error, drop ignoreCase/nullHandling, and proceed as if the original requirement had been fully satisfied.

Regarding performance, comparison expressions, collation, and null ordering can affect how the store uses indexes or executes sorts. Inspect the actual query and execution plan; do not assume adding flags is always free or always invalidates indexes.

## 12. Practice with the dataset in this lesson

Using IDs 11 through 16 stated earlier, write and compare three requests:

**Request A:** name ASC, case-insensitive, nulls last, ID ASC.

```text
Expectation under the chosen comparison model:
11, 12, 16, 13, 15, 14
```

**Request B:** name DESC, case-insensitive, nulls last, ID ASC.

```text
Expectation:
13, 15, 11, 12, 16, 14
```

**Request C:** name ASC, case-insensitive, nulls first, ID ASC.

```text
Expectation:
14, 11, 12, 16, 13, 15
```

For each request, answer separately:

- Does the Sort object carry the right flags?
- Can the query path and version in use accept them?
- Does the actual result order satisfy the contract?
- Do the conclusions still hold when adding names with diacritics or switching stores?

This set of questions keeps the responsibilities of Commons, the module, and the store's comparison rules clear when implementing sorting with ignoreCase and nullHandling.
