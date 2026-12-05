# Reading a Range of Data with `findInRange`

When a keyspace contains many entities, an application often only needs to read a subset of results at a time. Spring Data KeyValue provides `KeyValueTemplate.findInRange(...)` to retrieve a range of results by starting position and maximum count to read. This method is suitable for building list screens, batch processing, or splitting data into chunks.

`findInRange` takes a `KeyValueQuery`, an entity type, `offset`, and `rows`. The query determines which entities qualify; `offset` specifies how many results to skip from the beginning; `rows` limits the maximum number of results returned. The method returns an `Iterable<T>` and does not automatically construct a `Page` object with total page metadata.

## 1. Preparing the Entity and Query

Example using a `Person` entity in the `people` keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String name;
    private String status;
    private int age;

    protected Person() {
    }

    public Person(String id, String name, String status, int age) {
        this.id = id;
        this.name = name;
        this.status = status;
        this.age = age;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public String getStatus() { return status; }
    public int getAge() { return age; }
}
```

Create a query condition using `Criteria` and `KeyValueQuery`:

```java
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<Criteria> query = new KeyValueQuery<>(
    Criteria.where("status").is("ACTIVE")
);
```

This condition selects only `Person` records whose `status` is `ACTIVE`. Passing `Person.class` to the template lets Spring Data identify the entity metadata and the `people` keyspace.

## 2. Syntax and Meaning of `findInRange`

The call has the form:

```java
Iterable<Person> people = keyValueTemplate.findInRange(
    query,
    Person.class,
    offset,
    rows
);
```

The last two parameters define the result range:

| Parameter | Meaning | Example |
|---|---|---|
| `offset` | Number of matching results to skip from the beginning | `20` skips the first 20 results |
| `rows` | Maximum number of results to retrieve | `10` retrieves at most the next 10 results |

For example, `offset = 20` and `rows = 10` requests the result range from position 21 up to at most position 30 in the filtered result set. `offset` is zero-based.

If fewer than `rows` results remain, the method only returns the entities actually remaining. If `offset` is past the end of the result set or the query matches no entities, the result is an empty iterable.

## 3. Reading a Range of Results

Example retrieving 10 active `Person` entities, skipping the first 20 results:

```java
Iterable<Person> people = keyValueTemplate.findInRange(
    activePeopleQuery(),
    Person.class,
    20,
    10
);

for (Person person : people) {
    System.out.println(person.getId() + " - " + person.getName());
}
```

In this example:

1. `activePeopleQuery()` filters `Person` records with status `ACTIVE`.
2. `Person.class` identifies the entity type and keyspace.
3. `20` skips the first 20 results of the filtered set.
4. `10` caps the maximum number of returned entities.

`findInRange` does not mean fetching IDs from 20 to 30. It retrieves a range by position in the query result. Entity IDs may be non-contiguous or have no arithmetic relationship with `offset`.

## 4. Calculating Offset from Page Number and Page Size

At the application layer, the UI typically sends a page number and page size. You can convert them into `offset` and `rows`:

```java
public Iterable<Person> findActivePeople(int pageNumber, int pageSize) {
    if (pageNumber < 0) {
        throw new IllegalArgumentException("pageNumber must not be negative");
    }
    if (pageSize <= 0) {
        throw new IllegalArgumentException("pageSize must be greater than 0");
    }

    int offset = Math.multiplyExact(pageNumber, pageSize);

    return keyValueTemplate.findInRange(
        activePeopleQuery(),
        Person.class,
        offset,
        pageSize
    );
}
```

The formula is:

\[
\text{offset} = \text{pageNumber} \times \text{pageSize}
\]

With `pageNumber = 0` and `pageSize = 10`, offset is 0; the first page fetches up to 10 results. The second page has `pageNumber = 1`, offset 10; the third page has offset 20.

The `findInRange` API uses integers for offset and row count in the signature shown here. Validate inputs and avoid multiplication overflowing `int`; `Math.multiplyExact` detects overflow instead of silently producing a wrong offset.

## 5. Conditional Pagination

`findInRange` accepts a query, so filtering and range limiting can be combined in a single call:

```java
private KeyValueQuery<Criteria> activeAdultsQuery() {
    return new KeyValueQuery<>(
        Criteria.where("status").is("ACTIVE")
            .and("age").greaterThan(18)
    );
}

public Iterable<Person> findActiveAdults(int offset, int limit) {
    return keyValueTemplate.findInRange(
        activeAdultsQuery(),
        Person.class,
        offset,
        limit
    );
}
```

Query criteria are applied to determine the matching entity set; the range is selected from that result set. Thus, an offset of 10 here means skipping 10 `Person` records that satisfy both conditions, not skipping 10 arbitrary entities in the keyspace and filtering afterward.

Operators used in `Criteria` must be supported by the query engine and adapter in use. For example, `greaterThan` demonstrates an age-greater-than-18 condition; test against the target adapter when using complex operators.

## 6. `findInRange` Returns `Iterable`, Not `Page`

`findInRange` returns `Iterable<T>`. The result does not automatically include information such as:

- Total number of entities matching the query.
- Total number of pages.
- Current page number.
- Flag indicating whether a next page exists.

If the application API needs this information, call `count(query, type)` separately and combine it with the result range:

```java
long total = keyValueTemplate.count(query, Person.class);
Iterable<Person> content = keyValueTemplate.findInRange(
    query,
    Person.class,
    offset,
    pageSize
);
```

Simple DTO example:

```java
public record RangeResult<T>(
    List<T> content,
    long totalElements,
    int offset,
    int limit
) {
}
```

```java
public RangeResult<Person> searchActivePeople(int offset, int limit) {
    KeyValueQuery<Criteria> query = activePeopleQuery();

    List<Person> content = new ArrayList<>();
    keyValueTemplate.findInRange(query, Person.class, offset, limit)
        .forEach(content::add);

    long total = keyValueTemplate.count(query, Person.class);
    return new RangeResult<>(content, total, offset, limit);
}
```

This snippet materializes the iterable into a `List` to populate the DTO. If you only need to iterate over results, you can keep the `Iterable` and avoid allocating an extra collection.

The two calls `findInRange` and `count` are separate operations. If data changes between the two calls, the count and content may reflect two different points in time. Do not treat them as a consistent snapshot unless the adapter provides a corresponding mechanism.

## 7. Why Does Result Order Matter?

Offset paginates by position, so it requires a stable result order. If the result set is not sorted according to a deterministic rule, calls at different times may return different orders. In that case, an entity could appear on two pages or be skipped as users navigate pages.

For example, suppose 30 `Person` records match the criteria. If the first read returns them in order A, B, C... and the next read returns a different order due to data or Map iteration changes, offset 10 no longer points to the same logical boundary.

When the adapter/query engine supports sorting, attach an explicit sort rule to the query. Add a unique distinguishing property as a secondary criterion, such as `id`, to handle entities sharing the same sort property value.

Example of desired ordering:

```text
ORDER BY name ASC, id ASC
```

This expresses the sorting intent. How to configure `Sort` on a query and which sort properties are supported must be confirmed against the API of the Spring Data KeyValue version and query engine in use. Do not assume every adapter supports every sort expression.

## 8. Offset Pagination Can Shift

Offset-based pagination is easy to understand, but results can shift when data is added or deleted between reads.

For example:

1. A user reads the first page with offset 0 and limit 10.
2. A new entity is added at the beginning of the sort order.
3. The user reads the second page with offset 10.
4. An entity that appeared on the first page may repeat on the second page because positions of subsequent entities shifted.

Similarly, if an entity is deleted before the offset, the next page may skip an entity the user never saw. This is a characteristic of position-based pagination when the dataset changes, not a bug specific to `findInRange`.

If a use case requires stable traversal while data changes continuously, evaluate cursor/keyset pagination or backend-supported snapshots. `findInRange` with offset/rows does not provide cursors or snapshots on its own.

## 9. Offset Cost and Limitations of the Map Adapter

The Map adapter is useful for practice and temporary data, but do not assume offset pagination always has low cost.

- If the query criteria must scan many values, the engine may need to inspect many entities before determining the result range.
- Larger offsets may incur more work skipping earlier results, depending on how the query engine executes.
- Converting `Iterable` into `List` increases memory usage proportionally to the number of materialized entities.
- In-JVM Maps generally lose data when the process stops or restarts.
- Multiple application instances have separate Maps without a shared backend.

Therefore, `findInRange` is useful for reading in chunks, but does not turn the Map adapter into a datastore with indexes, physical pagination, durability, or unlimited scalability. For large datasets, evaluate an adapter/backend that properly supports querying, sorting, limiting, and pagination.

## 10. Handling Empty Ranges and Boundaries

The application should clearly define input behavior before calling the template:

| Case | Recommended Handling |
|---|---|
| `offset < 0` | Reject invalid parameter |
| `rows <= 0` | Reject or handle according to application API contract |
| Offset equals 0 | Start from the first result |
| Offset exceeds result count | Receive an empty iterable |
| Remaining results fewer than `rows` | Return the remaining items |
| No entities match the query | Return an empty iterable |
| `pageNumber * pageSize` calculation overflows | Detect and return an input error |

Do not rely on implicit adapter behavior for negative or invalid values. Validating inputs at the service layer gives the API consistent responses across adapters.

## 11. Complete Service Example

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.stereotype.Service;

@Service
public class PersonRangeService {

    private final KeyValueTemplate template;

    public PersonRangeService(KeyValueTemplate template) {
        this.template = template;
    }

    private KeyValueQuery<Criteria> activePeopleQuery() {
        return new KeyValueQuery<>(
            Criteria.where("status").is("ACTIVE")
        );
    }

    public List<Person> findActivePeople(int pageNumber, int pageSize) {
        if (pageNumber < 0) {
            throw new IllegalArgumentException("pageNumber must not be negative");
        }
        if (pageSize <= 0) {
            throw new IllegalArgumentException("pageSize must be greater than 0");
        }

        int offset = Math.multiplyExact(pageNumber, pageSize);
        List<Person> result = new ArrayList<>();

        template.findInRange(
            activePeopleQuery(),
            Person.class,
            offset,
            pageSize
        ).forEach(result::add);

        return result;
    }
}
```

The service validates parameters, computes the offset, calls `findInRange`, and collects results into a `List` because the service's return contract requires a collection. If the service only needs to stream over elements in a single pass, it can return or iterate over `Iterable` instead of materializing.

## 12. Testing `findInRange`

Tests should verify row limits, offsets, filter conditions, and out-of-bounds cases:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

@SpringBootTest
class PersonRangeTest {

    @Autowired
    KeyValueTemplate template;

    @Test
    void readsOnlyRequestedRange() {
        for (int i = 1; i <= 5; i++) {
            template.insert(new Person(
                "p-" + i, "Person " + i, "ACTIVE", 20 + i
            ));
        }

        KeyValueQuery<Criteria> query = new KeyValueQuery<>(
            Criteria.where("status").is("ACTIVE")
        );

        List<Person> result = new ArrayList<>();
        template.findInRange(query, Person.class, 1, 2)
            .forEach(result::add);

        assertThat(result).hasSize(2);
    }
}
```

The test above demonstrates requesting two results after skipping one result. If you need to verify exactly which entities appear, configure a stable order supported by the adapter and assert by ID. Do not assert implicit Map order without a sort contract.

Additional cases worth testing:

1. `offset = 0` reads from the beginning of the result set.
2. `rows` smaller than total results caps the exact entity count.
3. Offset near the end of the result set returns only the remaining items.
4. Offset exceeding total results returns an empty iterable.
5. A query matching no entities returns an empty iterable.
6. Query criteria are applied before selecting the range.
7. Negative inputs, zero page size, and multiplication overflow are handled in the service.
8. Stable sorting is tested on the actual adapter when order is required.

## 13. Common Mistakes

**Confusing offset with ID.** Offset is the number of results to skip, not a starting ID or ID sequence number.

**Confusing rows with total result count.** `rows` is the maximum number of results in the current read.

**Forgetting query criteria.** The range is taken from the result set matching the query; changing criteria alters the contents of each page.

**Assuming the result is a `Page`.** `findInRange` returns `Iterable`; total element count must be fetched separately with `count` if needed by the application.

**Not sorting before paginating.** Unstable ordering causes offset boundaries to change between calls.

**Assuming offset pagination is unaffected by data changes.** Adding or deleting entities before the offset position can duplicate or skip results.

**Using large offsets on very large datasets without benchmarking.** The query engine may have to scan many elements to skip results prior to the offset.

**Assuming the Map adapter is durable.** `findInRange` only limits read results; it does not alter the in-memory lifecycle of data.

## 14. Checklist Before Using `findInRange`

- Query specifies the correct entity type and keyspace.
- Criteria conditions reference valid properties and are supported by the query engine.
- Offset is zero-based and non-negative.
- Rows is greater than 0 and fits API limits.
- Offset calculation from page number cannot overflow.
- Stable ordering is in place if results are paginated for users.
- Understood that the method returns `Iterable`, without total count or page metadata.
- If total count is needed, call `count` and accept that it is a separate operation.
- Evaluated the impact of data changing between reads.
- Measured cost on the actual adapter and dataset size.

`findInRange` helps read a range of entities matching a query by combining criteria, offset, and row limit. For reliable pagination, the application must establish a stable order, validate input boundaries, understand the `Iterable` return type, and evaluate limitations of the query engine and adapter in use.
