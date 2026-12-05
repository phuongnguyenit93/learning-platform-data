# Property Access During Comparison and Null Value Handling

When sorting results in Spring Data KeyValue, `Sort` describes ordering by entity property name. The query engine must access that property to retrieve its value and compare objects. If the property does not exist, is inaccessible, has an incompatible data type, or contains `null`, the sort result may differ from what you expect.

Spring Data provides `Sort.Order` with null-handling options such as `nullsFirst()` and `nullsLast()`. These are hints regarding null ordering; the adapter or query engine determines execution and level of support. Therefore, distinguish between a null leaf property value and a null intermediate object in a nested property path, and test on the actual adapter.

## 1. Sort Accesses Entity Properties

Suppose the `Person` entity has properties `firstname`, `lastname`, and `age`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String firstname;
    private String lastname;
    private Integer age;

    public String getId() { return id; }
    public String getFirstname() { return firstname; }
    public String getLastname() { return lastname; }
    public Integer getAge() { return age; }

    // Constructors and setters omitted.
}
```

To sort by last name ascending, you can create a `Sort` as follows:

```java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(Sort.Order.asc("lastname"));
```

When using `KeyValueTemplate`, attach the sort to `KeyValueQuery`:

```java
import java.util.List;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query = new KeyValueQuery<>("age >= 18");
query.setSort(Sort.by(Sort.Order.asc("lastname")));

List<Person> people = template.find(query, Person.class);
```

The name `lastname` is the entity's property name. It is not the getter name `getLastname()`, nor is it necessarily a column name or physical backend field name. Use property names according to the Java model and Spring Data mapping.

## 2. How Are Properties Accessed?

To sort by a property, the query engine needs to retrieve the property value on each entity. In the standard JavaBean model, properties are exposed via getters/setters:

```java
public String getLastname() {
    return lastname;
}
```

When using property access, `Sort.Order.asc("lastname")` requests reading the `lastname` property. Do not pass the method name `getLastname`, because that is the accessor name, not the property name.

Some principles to verify:

- The property name must match the entity, including letter casing.
- The property must be accessible via the mapping/property accessor mechanism used by the query engine.
- Values being compared must have a type compatible with sort ordering.
- Do not confuse Java property names with column names or physical keys used by the backend.
- If the entity uses custom accessors or special mapping, test reading the property through the query engine.

For example, if the entity declares `private Integer age`, sort by `"age"`; do not use `"getAge"`. If the actual property is named `createdAt`, use `"createdAt"` instead of a database column name mapped in another backend.

## 3. Ascending and Descending Sorting

`Sort.Order.asc(property)` represents ascending order; `Sort.Order.desc(property)` represents descending order.

```java
Sort oldestFirst = Sort.by(Sort.Order.asc("age"));
Sort youngestFirst = Sort.by(Sort.Order.desc("age"));
```

You can sort by multiple properties. Subsequent properties are used when values in preceding properties are equal:

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastname"),
        Sort.Order.asc("firstname"),
        Sort.Order.asc("id")
);
```

In this example, results are sorted by last name, then first name, and finally by ID. Adding a tie-breaker criterion like ID makes ordering more stable when multiple entities have the same last and first name. This is especially helpful when results are split across multiple pages: if ordering among equal records is undefined, an entity can appear on a different page in subsequent queries.

Do not assume the natural order of a Map or backend is always stable. If ordering is part of a business requirement, declare `Sort` explicitly.

## 4. Sorting by Nested Properties

An entity may contain nested objects, for example `Person` has an `Address`:

```java
public class Address {

    private String city;
    private String country;

    public String getCity() { return city; }
    public String getCountry() { return country; }
}
```

If the query engine supports nested property path access, you can specify a path such as `address.city`:

```java
Sort sort = Sort.by(
        Sort.Order.asc("address.city"),
        Sort.Order.asc("id")
);
```

This path instructs the query engine to fetch `address` first and then read `city`. Support for nested property paths and exact syntax depend on the property accessor/query engine of the adapter in use. Verify with tests; do not infer that every backend can sort by any nested path just because `Sort` accepts a property string.

If nested sorting is unsupported or incurs high cost, consider a derived property such as `addressCity` in a read model. In that case, the application must update the derived property whenever the address changes to prevent stale sort data.

## 5. Null Values in Sorted Properties

A property can be null. For example, some people have not provided a nickname:

```java
private String nickname;
```

When sorting by `nickname`, the application must decide whether nulls should appear before or after other values. `Sort.Order` provides these methods:

```java
Sort.Order nullFirst = Sort.Order.asc("nickname").nullsFirst();
Sort.Order nullLast = Sort.Order.asc("nickname").nullsLast();
Sort.Order nativeNullOrder = Sort.Order.asc("nickname").nullsNative();
```

Meaning:

| Configuration | Intent |
|---|---|
| `nullsFirst()` | Requests null values to be placed before other values. |
| `nullsLast()` | Requests null values to be placed after other values. |
| `nullsNative()` | Leaves null handling to the datastore/query engine's default. |

Spring Data represents this choice via `Sort.NullHandling`. It is a hint to the datastore, not a guarantee that all adapters execute it identically. One query engine may honor the hint, while another may use its default ordering or lack full support.

### 5.1. Combining Null Handling with Multiple Sort Criteria

Example placing people without a nickname at the end of the list, then sorting by last name and ID:

```java
Sort sort = Sort.by(
        Sort.Order.asc("nickname").nullsLast(),
        Sort.Order.asc("lastname"),
        Sort.Order.asc("id")
);
```

Read the order from left to right: first compare nicknames and apply the null hint; if two nicknames are equivalent according to the comparator, compare last names next; if still equal, use ID as the final criterion.

If the adapter does not support null ordering as desired, check the results and pick another strategy, such as normalizing nulls into a domain-appropriate substitute value or sorting at the application layer on a bounded result set.

## 6. Leaf Property Null vs. Intermediate Object Null

These are two distinct situations:

**Leaf property null:** the `Person` object exists, the `address` object exists, yet `address.city == null`.

**Intermediate object null:** `Person.address == null`, so the query engine has no object from which to continue reading `city`.

Example data:

| Person | address | city |
|---|---|---|
| P1 | Address object | `Hanoi` |
| P2 | Address object | `null` |
| P3 | `null` | not applicable |

When sorting by `address.city`, P2 has a null leaf property. P3 has a null intermediate object. `nullsFirst()` or `nullsLast()` describes how to handle null sort values; it does not automatically guarantee that accessing `address.city` is safe when `address` is null.

Depending on how the property accessor and query engine evaluate paths, nested access through a null object may return null or throw an evaluation error. Do not assume identical behavior across adapters. Write dedicated tests for both P2 and P3.

Approaches when an intermediate object can be null:

- Initialize an empty child object if the domain model allows it and it makes semantic sense.
- Normalize data before saving to enforce object graph invariants.
- Use a derived property whose value is computed safely.
- If the query engine supports it, use an accessor or custom query with explicit null handling.
- If it cannot be handled in the datastore, split the query and handle it under controlled bounds at the application layer.

Do not create a dummy Address object solely to avoid sort errors if doing so alters the business meaning of "no address".

## 7. Null, Empty Strings, and Default Values

Null is not the same as an empty string, the number 0, or the boolean value `false`:

```java
person.setNickname(null); // no value yet
person.setNickname("");   // empty string
person.setAge(0);         // number 0, if using a primitive type or corresponding value
```

When sorting, an empty string is still a comparable string; it is not automatically treated as null. If business logic wants to group "no nickname" states together, normalize them according to clear rules before saving or use a derived property.

For primitive types like `int` or `boolean`, a property cannot hold null. If you need to distinguish "unknown" from `0` or `false`, use wrapper types `Integer`/`Boolean` or an appropriate state representation.

## 8. Compared Values Must Have Compatible Types

Sorting relies on values returned by the property accessor. If the same property holds inconsistent types of data, the comparator may fail to compare them or yield unexpected results.

For example, storing age sometimes as `Integer` and sometimes as `String` can make sorting inconsistent. Strings `"100"` and `"20"` are compared using string rules, not numeric values. Keep property types uniform and convert input data before saving.

With String, default ordering typically depends on how the comparator compares strings; it is not automatically equivalent to locale-based language ordering, nor does it ignore case by default. If business logic needs collation, case-insensitivity, or Unicode normalization, define the rules and use a supported backend/comparator, or store an additional normalized sort key.

## 9. Sorting During Pagination

When results are split into multiple pages, sorting must produce a sufficiently deterministic order to prevent equal records from swapping positions between queries. For example:

```java
Sort sort = Sort.by(
        Sort.Order.asc("lastname").nullsLast(),
        Sort.Order.asc("id")
);
```

ID is added as the final criterion to distinguish people with the same last name. If sorting only by `lastname`, multiple entities sharing the same value may lack a stable relative order.

The pagination API and how `Pageable` combines with sort depend on the repository/adapter in use. Verify whether the adapter supports backend paging or whether the result set must be sliced at the application layer. Regardless of where pagination happens, sort order must be consistent and sort properties must be accessible.

Offset pagination can also change page results when data is added/deleted while the user is browsing. Stable sorting establishes order within a single data snapshot, but does not by itself provide snapshot isolation or cursor pagination.

## 10. Combined Example with KeyValueTemplate

The following example sorts adults by nickname, puts nulls last, and uses ID as a tie-breaker:

```java
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class PersonDirectory {

    private final KeyValueTemplate template;

    public PersonDirectory(KeyValueTemplate template) {
        this.template = template;
    }

    public List<Person> findAdultsSorted() {
        KeyValueQuery<String> query = new KeyValueQuery<>("age >= 18");
        query.setSort(Sort.by(
                Sort.Order.asc("nickname").nullsLast(),
                Sort.Order.asc("id")
        ));

        return template.find(query, Person.class);
    }
}
```

This is an example of configuring sort at the `KeyValueQuery` level. Null ordering results and property access must be verified against the actual query engine/adapter. If the adapter does not support nested properties or null ordering as expected, choose a different strategy rather than relying on implicit behavior.

## 11. Testing Property Access and Null Ordering

Create test data covering multiple cases:

| ID | nickname | address | city |
|---|---|---|---|
| `p-1` | `"Zed"` | Address | `Hanoi` |
| `p-2` | `null` | Address | `HCMC` |
| `p-3` | `"Amy"` | Address | `null` |
| `p-4` | `"Amy"` | `null` | not applicable |
| `p-5` | `"Amy"` | Address | `Danang` |

Check sequentially:

1. Sort by `nickname` ascending and observe null placement under the adapter's default.
2. Sort by `nickname` with `nullsFirst()`.
3. Sort by `nickname` with `nullsLast()`.
4. Sort by `address.city` when the Address object exists.
5. Sort by `address.city` when city is null.
6. Sort by `address.city` when address is null and record actual behavior.
7. Add `id` as a secondary criterion and re-run multiple times to verify ordering among records with the same nickname.
8. Repeat with another backend if the application supports multiple adapters.

Do not merely check that the list has the right element count; assert the exact ID order and check for exceptions if a property path is inaccessible.

## 12. Common Mistakes

| Mistake | Cause | Resolution |
|---|---|---|
| Using `getLastname` in Sort | Passing getter name instead of property name | Use `lastname`. |
| Property is inaccessible | Wrong name or incompatible accessor/mapping | Check property and getter on the entity. |
| Nested sort fails when address is null | Intermediate object does not exist | Test separately and normalize or handle nulls explicitly. |
| Null appears in unexpected position | Adapter ignores `NullHandling` or uses a different default | Test `nullsFirst`/`nullsLast` on the real adapter. |
| Sorting numeric strings yields wrong order | Values compared as String instead of numbers | Use a consistent numeric type. |
| Result pages change order between calls | Sort lacks a tie-breaker criterion or data changed | Add ID as final criterion and evaluate snapshot requirements. |
| Relying on Map's default order | Iteration order is not a business contract | Declare Sort explicitly. |

## 13. Exercises and Checklist

**Exercise 1 — Single property:** sort Person by `lastname` ascending and `age` descending. Verify property names used in `Sort`.

**Exercise 2 — Null ordering:** save Persons with null and non-null nicknames; compare `nullsFirst()`, `nullsLast()`, and `nullsNative()`.

**Exercise 3 — Nested property:** sort by `address.city`; test separately when address exists with null city and when address is null.

**Exercise 4 — Stable ordering:** create multiple Persons with the same lastname, add ID as the final criterion, and observe results across multiple queries.

**Exercise 5 — Data types:** try sorting a property with inconsistent numeric and string data; explain why types must be normalized.

**Exercise 6 — Pagination:** combine deterministic sorting with the paging mechanism supported by the adapter; add/remove data between page fetches and note the limitations of offset pagination.

- [ ] I use property names instead of getter names in `Sort`.
- [ ] I understand the query engine needs to access properties for comparison.
- [ ] I can declare ascending/descending order and multiple sort criteria.
- [ ] I understand `nullsFirst`, `nullsLast`, and `nullsNative` are hints requiring adapter support.
- [ ] I distinguish a null leaf property from a null intermediate object.
- [ ] I maintain consistent data types for sorted properties.
- [ ] I add ID or a unique key as a tie-breaker when stable ordering is required.
- [ ] I test sorting and null ordering on the actual adapter.

When sorting data, determine which property is being read, at which level the value can be null, and how the adapter enforces ordering. `Sort.Order` expresses intent for ordering and null handling, while the query engine/backend is responsible for execution. Testing single properties, nested paths, nulls, and tie-breakers will make results more consistent, especially when combined with pagination.
