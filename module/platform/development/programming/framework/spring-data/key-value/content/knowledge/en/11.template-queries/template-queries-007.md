# Executing Queries with `find`, `count`, and `exists`

`KeyValueTemplate` provides direct query operations over entities in Spring Data KeyValue. The three methods `find`, `count`, and `exists` use the same query condition to answer three different questions: which entities match the condition, how many entities match, and whether at least one entity matches.

Queries are built from `KeyValueQuery` and `Criteria`. At execution time, the application also passes the entity type so Spring Data can determine the metadata, keyspace, and how to convert results. The adapter and query engine are responsible for evaluating the condition on the specific store. Therefore, the template API unifies how calls are made, while query capabilities and performance still depend on the adapter.

## 1. Preparing the Entity and Template

Example using the `Person` entity in the `people` keyspace:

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

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getStatus() {
        return status;
    }

    public int getAge() {
        return age;
    }
}
```

Assume the application has configured `KeyValueTemplate` with an appropriate adapter and can inject that bean into a service:

```java
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonQueryService {

    private final KeyValueTemplate template;

    public PersonQueryService(KeyValueTemplate template) {
        this.template = template;
    }
}
```

`@KeySpace("people")` defines the entity's logical region; `@Id` identifies each Person's key within that region. When calling query methods, the `Person.class` argument tells the template which entity type to query.

## 2. Building Conditions with `Criteria` and `KeyValueQuery`

`Criteria` describes conditions on entity properties. `KeyValueQuery` encapsulates the condition to pass to `KeyValueTemplate`.

Example finding people whose status is `ACTIVE`:

```java
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<Criteria> query = new KeyValueQuery<>(
    Criteria.where("status").is("ACTIVE")
);
```

In this example, `status` is the property name on `Person`, and `ACTIVE` is the value to compare against. Conditions are built according to entity metadata, not SQL column names or keyspace names.

You can extract a helper method to keep the query creation rule in one place:

```java
private KeyValueQuery<Criteria> activePeopleQuery() {
    return new KeyValueQuery<>(
        Criteria.where("status").is("ACTIVE")
    );
}
```

Separating query construction allows `find`, `count`, and `exists` to share the exact same condition. When business criteria change, you can update them in a single place.

## 3. Retrieving Matching Entities with `find`

`find(query, type)` returns the entities satisfying the condition as an `Iterable<T>`:

```java
Iterable<Person> activePeople = template.find(
    activePeopleQuery(),
    Person.class
);

for (Person person : activePeople) {
    System.out.println(person.getName());
}
```

If no entity matches, the result is an empty iterable. The method does not return `Optional`, because a query can match zero, one, or many entities.

If the use case needs a `List`, convert explicitly:

```java
import java.util.ArrayList;
import java.util.List;

List<Person> result = new ArrayList<>();
template.find(activePeopleQuery(), Person.class).forEach(result::add);
```

Converting materializes all results into application memory. Only do this when the use case requires a collection and the result size is appropriate.

### How Does `find` Differ from `findAll`?

`findAll(Person.class)` reads all entities within the specified type/keyspace scope. `find(query, Person.class)` applies a query condition and returns only matching entities. When only a subset is needed, a conditional query clearly expresses intent and avoids requesting all data just to filter it manually at the application layer.

## 4. Counting Results with `count`

`count(query, type)` returns the number of entities matching the condition as a `long`:

```java
long activeCount = template.count(
    activePeopleQuery(),
    Person.class
);
```

The result is a number, not an entity list. Use `count` when the UI or business logic only needs the total count, such as displaying the total number of active people.

Do not call `find` merely to count:

```java
// No need to load all entities when only the count is needed.
long count = template.count(activePeopleQuery(), Person.class);
```

However, `count` is not guaranteed to be cheap. The adapter or query engine may have to scan values to evaluate the condition. An API returning a number does not imply the backend has an index or optimized counter for every criterion.

### Counting All Entities of a Type

When you need the count of all entities within a type's scope, `KeyValueTemplate` also provides the `count(type)` overload:

```java
long totalPeople = template.count(Person.class);
```

`count(Person.class)` applies no condition. `count(query, Person.class)` counts only the entities matching the query.

## 5. Checking Whether Results Exist with `exists`

`exists(query, type)` returns a `boolean`:

```java
boolean hasActivePeople = template.exists(
    activePeopleQuery(),
    Person.class
);
```

- `true`: at least one entity matches the condition.
- `false`: no entity matches the condition.

When you only need to know whether results exist, `exists` expresses intent more clearly than calling `find` and checking whether the iterable has elements. The adapter/query engine may take advantage of short-circuiting, but do not assume every implementation provides the same level of optimization.

### Checking Existence by ID

Beyond query criteria, `KeyValueOperations` also provides an operation to check an ID within an entity type:

```java
boolean personExists = template.exists("p-101", Person.class);
```

This operation answers whether an entity with ID `p-101` exists in `Person`'s keyspace. It differs from `exists(query, Person.class)`, which checks conditions on properties.

## 6. Using the Same Condition for All Three Operations

A single use case might need the result list, the total count, and a flag indicating whether data exists. Keep the query criteria consistent:

```java
public class PersonQueryService {

    private final KeyValueTemplate template;

    public PersonQueryService(KeyValueTemplate template) {
        this.template = template;
    }

    private KeyValueQuery<Criteria> activePeopleQuery() {
        return new KeyValueQuery<>(
            Criteria.where("status").is("ACTIVE")
        );
    }

    public Iterable<Person> findActivePeople() {
        return template.find(activePeopleQuery(), Person.class);
    }

    public long countActivePeople() {
        return template.count(activePeopleQuery(), Person.class);
    }

    public boolean hasActivePeople() {
        return template.exists(activePeopleQuery(), Person.class);
    }
}
```

Within a business flow, the three results answer different questions:

| Method | Question | Example Result |
|---|---|---|
| `find` | Which Persons are ACTIVE? | Iterable containing matching Persons |
| `count` | How many Persons are ACTIVE? | `12L` |
| `exists` | Is there at least one ACTIVE Person? | `true` |

If all three calls are made at different moments against a changing store, results can differ because data changed between calls. Do not treat three separate calls as a consistent snapshot unless the adapter provides a corresponding mechanism.

## 7. Combining Multiple Conditions

Criteria can express conditions over multiple properties. For example, finding people who both have status `ACTIVE` and are older than a threshold:

```java
KeyValueQuery<Criteria> query = new KeyValueQuery<>(
    Criteria.where("status").is("ACTIVE")
        .and("age").greaterThan(18)
);
```

Property names must match the entity's properties and the operator must be supported by the query engine. The example above shows a combined condition; the available operators and how they are processed depend on the Spring Data KeyValue version and the configured query engine.

Do not assume every adapter supports all Criteria expressions, comparison operators, combinations, or nested queries identically. When complex expressions are needed, verify the query engine's capabilities and test on the actual adapter.

## 8. Query Scope and Keyspace

The entity type parameter in `find`, `count`, and `exists` is essential. It determines the mapping metadata and keyspace on which the template operates.

Example:

```java
@KeySpace("people")
public class Person {
    @Id
    private String id;
    private String status;
}

@KeySpace("orders")
public class Order {
    @Id
    private String id;
    private String status;
}
```

Both entities may have a `status` property, yet:

```java
template.find(activePeopleQuery(), Person.class);
template.count(activeOrdersQuery(), Order.class);
```

Each operation uses a different entity type, so mapping directs it to the corresponding keyspace. A `status = ACTIVE` condition on `Person` does not mean the template scans all keyspaces looking for every object with a `status` field.

If multiple entity types intentionally share a keyspace, check how the adapter/query engine filters and converts runtime types. Do not assume the repository or template automatically distinguishes all subtypes if the backend does not store appropriate type metadata.

## 9. Query Engine and Adapter Limitations

`KeyValueTemplate` is a query API layer; it does not turn every key-value store into a database management system with identical capabilities. The adapter and query engine determine how Criteria are executed.

With the in-memory Map adapter:

- ID-based lookups can look up entries directly in the keyspace's Map.
- Property-based queries typically evaluate values via the query engine mechanism; do not assume indexes exist for every property.
- `find` can produce a result set that needs to be iterated or materialized.
- `count` must determine how many entities match the condition; cost depends on how the engine executes.
- `exists` only needs a boolean answer, though early termination is an implementation detail.

The Map adapter is useful for learning, testing, and temporary data. Data held in the JVM is usually lost when the process stops or restarts; separate instances also have separate Maps. When data is large, needs to be shared across instances, or requires indexing, transactions, and durability, evaluate a more suitable backend.

## 10. Common Mistakes

**Confusing `find` with `findAll`.** `find` applies a query; `findAll` retrieves every entity within the type's scope.

**Using `find` just to get a count.** If you do not need the entities, `count` states the goal directly and avoids converting results into a collection at the application layer.

**Using `count` for a boolean check.** If you only need to know whether results exist, `exists` expresses intent properly. There is no need to retrieve the count and compare it with 0.

**Assuming `exists` is always faster.** The API returns a boolean, but actual performance depends on the query engine and adapter.

**Using the wrong field name.** `Criteria.where("status")` must reference a property in the entity model. SQL column names or keyspace names do not replace property names.

**Assuming Criteria supports every operator.** Check the query engine and adapter before relying on complex conditions.

**Forgetting the entity type when calling the template.** `Person.class` helps the template determine metadata and keyspace. Passing the wrong type can route the query into a different data region.

**Treating consecutive find/count/exists calls as one snapshot.** If data changes between calls, results may no longer correspond to the same store state.

## 11. Testing Queries

With a configured adapter, test both matching and non-matching results:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class PersonQueryTest {

    private final KeyValueTemplate template;

    PersonQueryTest(KeyValueTemplate template) {
        this.template = template;
    }

    @Test
    void findCountAndExistsUseTheSameCriteria() {
        template.insert(new Person("p-101", "An", "ACTIVE", 25));
        template.insert(new Person("p-102", "Binh", "INACTIVE", 30));

        KeyValueQuery<Criteria> query = new KeyValueQuery<>(
            Criteria.where("status").is("ACTIVE")
        );

        Iterable<Person> found = template.find(query, Person.class);

        assertThat(found).extracting(Person::getId)
            .containsExactly("p-101");
        assertThat(template.count(query, Person.class)).isEqualTo(1L);
        assertThat(template.exists(query, Person.class)).isTrue();
    }
}
```

This is an illustrative example; the test must be supplied with a configured `KeyValueTemplate` and should clean up the store between tests if sharing a context. Depending on the adapter, you may also need to verify result ordering or convert the iterable to a list before asserting.

Additional cases worth testing:

1. A non-matching query returns an empty iterable, `count` equals 0, and `exists` is `false`.
2. Multiple matching entities return the right result set and count.
3. Conditions combining multiple properties are supported by the query engine.
4. Having the same property name in two entities across different keyspaces does not query the wrong data region.
5. Test on the target adapter instead of relying only on the Map adapter if the application deploys a different backend.

## 12. Method Selection Checklist

- Need the entities matching a condition: use `find(query, type)`.
- Need the number of entities matching a condition: use `count(query, type)`.
- Only need to know if at least one match exists: use `exists(query, type)`.
- Need all entities unconditionally: consider `findAll(type)`.
- Criteria condition references the correct entity property.
- Passed entity type matches the keyspace to query.
- Query engine and adapter support the operators being used.
- Query cost, memory usage, and consistency under store mutations have been evaluated.
- Both matching and non-matching cases have been tested.

`find`, `count`, and `exists` allow expressing three different read needs over the same key-value condition. Choosing the right method, specifying the entity type clearly, and verifying the adapter's capabilities will keep queries through `KeyValueTemplate` clear and predictable.
