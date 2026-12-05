# Reading with `findById`, `findAll`, and `findAllById`

Spring Data KeyValue provides basic read operations through repositories so applications can retrieve entities by identifier or iterate over a collection of entities. The three commonly used methods are `findById`, `findAll`, and `findAllById`. They have different return types and contracts: looking up a single ID returns `Optional`, reading all returns `Iterable`, and reading by multiple IDs also returns `Iterable` and may not find every requested ID.

With Spring Data KeyValue, a repository operates on its declared entity type. Mapping metadata determines the keyspace and `@Id` property; the adapter performs the actual data read from the store. Therefore, `findById("p-101")` in `PersonRepository` looks up the `Person` entity with that ID inside `Person`'s keyspace, rather than searching a string ID across all keyspaces.

## 1. Preparing the Entity and Repository

The example uses a `Person` entity stored in the `people` keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String name;
    private String email;

    protected Person() {
    }

    public Person(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

Repository declaration:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface PersonRepository extends KeyValueRepository<Person, String> {
}
```

The first generic parameter is the entity type (`Person`), and the second is the ID type (`String`). The repository must be discovered by Spring Data KeyValue through repository configuration, such as `@EnableMapRepositories` when using Map repositories.

`@KeySpace("people")` defines the logical region holding `Person` records. `@Id` marks the property used as the key within that region. When the repository reads by ID, entity metadata allows the adapter to locate the right keyspace before looking up the ID.

## 2. Reading a Single Entity with `findById`

`findById(ID id)` looks up a single entity by identifier and returns `Optional<T>`:

```java
import java.util.Optional;

Optional<Person> result = personRepository.findById("p-101");

if (result.isPresent()) {
    Person person = result.get();
    System.out.println(person.getName());
}
```

`Optional` expresses two clear outcomes:

- Present `Optional`: an entity with the requested ID was found.
- `Optional.empty()`: no entity corresponds to that ID.

You can handle the not-found case with `orElse`, `orElseGet`, or `orElseThrow` depending on the use case requirements:

```java
Person person = personRepository.findById("p-101")
    .orElseThrow(() -> new IllegalArgumentException("Person not found"));
```

If not finding a record is a normal condition, you can keep the `Optional` result so the caller decides how to respond. If the use case requires the entity to exist, `orElseThrow` converts the missing-data state into an appropriate domain or application exception.

### Input Contract

The passed ID must not be `null`. Lookup by ID requires a concrete identifier; `null` is not a way to express "no filter" or "fetch all". If you need to read multiple entities, use `findAll` or `findAllById`.

`findById` does not mutate data. It only reads the entity at the logical address consisting of keyspace and ID. A not-found result does not mean the repository created a new entity.

## 3. Reading All Entities with `findAll`

`findAll()` returns an `Iterable<T>` containing the entities belonging to the repository:

```java
Iterable<Person> people = personRepository.findAll();

for (Person person : people) {
    System.out.println(person.getId() + " - " + person.getName());
}
```

The result can be empty if the keyspace has no data yet. The return type is `Iterable`, so process it by iterating or converting to a collection when the use case truly needs collection operations.

Example converting the result into a `List`:

```java
import java.util.ArrayList;
import java.util.List;

List<Person> result = new ArrayList<>();
personRepository.findAll().forEach(result::add);
```

`findAll()` takes no filtering criteria. It asks the repository to return every entity within the repository's scope. If you only need a subset of records, consider a conditional query or `findAllById` instead of reading everything and filtering in the application layer.

### Caution About Data Volume

Reading everything can consume significant memory and time when the keyspace is large. With the Map adapter, data is already held in JVM memory; building an additional result list can increase heap usage. Avoid calling `findAll()` on every request if the dataset can grow unbounded.

The `Iterable` return type does not itself guarantee lazy reading, pagination, or streaming. How results are materialized depends on the repository implementation and adapter. If you need record limits or sorting, check the abstractions and query capabilities supported by the adapter in use.

## 4. Reading Multiple Entities with `findAllById`

`findAllById(Iterable<ID> ids)` accepts a collection of IDs and returns the entities found:

```java
import java.util.List;

List<String> ids = List.of("p-101", "p-103", "p-108");
Iterable<Person> people = personRepository.findAllById(ids);

for (Person person : people) {
    System.out.println(person.getName());
}
```

This method fits when the use case already knows which IDs need to be read. It expresses intent to retrieve by a set of identifiers rather than requesting the entire dataset.

### Missing IDs

If one or more IDs are not present in the store, the method returns the entities that were found; missing IDs do not produce dummy entities and do not cause the method to fail solely because they are absent. Therefore, the number of returned entities may be smaller than the number of input IDs.

Example:

```text
Input IDs:         [p-101, p-102, p-103]
Present in store:  [p-101, p-103]
Found results:     [Person(p-101), Person(p-103)]
```

If business rules require all IDs to exist, the application must compare the requested ID set against the returned entities and handle the missing ones. `findAllById` does not return a separate `Optional` per ID and does not raise an error just because an ID was not found.

### Input Contract

The passed `Iterable` of IDs must not be `null` and must not contain `null` elements. If there are no IDs to look up, pass an empty iterable to receive an empty result.

### Result Order

There is no guarantee that the order of returned entities matches the order of input IDs. For example, passing `[p-103, p-101]` does not mean the result must be `[Person(p-103), Person(p-101)]`. You should also not rely on the internal iteration order of a Map or adapter.

If business logic requires preserving the requested order, reorder the results in the application layer by ID after reading.

## 5. Comparing the Three Methods

| Method | Input | Return Type | Scope |
|---|---|---|---|
| `findById(id)` | A non-`null` ID | `Optional<T>` | At most one entity |
| `findAll()` | None | `Iterable<T>` | All entities in the repository |
| `findAllById(ids)` | Non-null `Iterable` of IDs containing no `null` | `Iterable<T>` | Entities found among the given IDs |

A quick guide to choosing:

- Have a single ID and need to know whether the entity exists: use `findById`.
- Need to list all data in the repository scope and dataset size is controlled: use `findAll`.
- Already have a list of IDs and only want the matching entities: use `findAllById`.

## 6. Using Read Methods in a Service

The service layer can encapsulate repository operations into clear use cases:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class PersonQueryService {

    private final PersonRepository repository;

    public PersonQueryService(PersonRepository repository) {
        this.repository = repository;
    }

    public Optional<Person> findOne(String id) {
        return repository.findById(id);
    }

    public List<Person> findAllPeople() {
        List<Person> result = new ArrayList<>();
        repository.findAll().forEach(result::add);
        return result;
    }

    public List<Person> findPeopleByIds(Iterable<String> ids) {
        List<Person> result = new ArrayList<>();
        repository.findAllById(ids).forEach(result::add);
        return result;
    }
}
```

The service does not need to know the internal Map structure inside the adapter. It uses the repository contract to read entities. If you later replace the Map adapter with another adapter, repository-calling code can stay the same while performance characteristics and query capabilities may change.

## 7. Preserving Order According to the Requested ID List

Because `findAllById` does not guarantee ordering, a use case that needs to display results in the exact input order must explicitly reorder them.

Example:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public List<Person> findInRequestedOrder(List<String> requestedIds) {
    List<Person> found = new ArrayList<>();
    repository.findAllById(requestedIds).forEach(found::add);

    Map<String, Person> byId = new HashMap<>();
    for (Person person : found) {
        byId.put(person.getId(), person);
    }

    List<Person> ordered = new ArrayList<>();
    for (String id : requestedIds) {
        Person person = byId.get(id);
        if (person != null) {
            ordered.add(person);
        }
    }

    return ordered;
}
```

In this example, missing IDs are skipped. If business rules require reporting an error when any ID is missing, check the result list after reordering and return an error listing the missing IDs. This approach also preserves duplicate occurrences of an ID in the requested list; if you do not want duplicate results, normalize the input ID list before querying.

## 8. Identifying Missing IDs

`findById` explicitly represents the not-found state with `Optional.empty()`. With `findAllById`, the result contains only the entities found. If you need to identify exactly which IDs are missing, you can compare the input ID set against the IDs in the result.

Example:

```java
import java.util.HashSet;
import java.util.Set;

Set<String> requested = new HashSet<>(ids);
Set<String> found = new HashSet<>();

personRepository.findAllById(requested)
    .forEach(person -> found.add(person.getId()));

requested.removeAll(found);
Set<String> missingIds = requested;
```

After this snippet, `missingIds` holds the IDs that had no result. If you need to preserve the order or duplicate counts of input IDs, use `List` instead of `Set` and build an appropriate comparison.

Do not infer that the number of returned entities always equals the number of input IDs. An ID may not exist; the input iterable may also contain duplicate IDs. Establish clear business rules before asserting on result counts.

## 9. Relationship Between Repository, Keyspace, and Adapter

With `PersonRepository`, `Person`'s mapping metadata specifies the `people` keyspace, while the `id` property determines the key inside that keyspace. Read operations can be visualized as follows:

```mermaid
flowchart TD
    A["PersonRepository"] --> B["Mapping metadata of Person"]
    B --> C["Keyspace: people"]
    C --> D["Adapter / KeyValue store"]
    D --> E["Lookup by ID"]
    E --> F["Person or empty result"]
```

With the Map adapter, you can think of the store as an outer Map mapping keyspace names to inner Maps. Each inner Map holds ID-to-value pairs:

```text
store["people"]
  ├── "p-101" -> Person(...)
  ├── "p-102" -> Person(...)
  └── "p-103" -> Person(...)
```

`findById("p-101")` needs to locate the `people` Map and read the `p-101` entry. `findAll()` needs to retrieve entities within the repository's keyspace scope. `findAllById(ids)` asks the adapter to find the supplied IDs within that same scope.

This is a logical model; implementation details and the cost of each method depend on the adapter and query engine. The repository API unifies how calls are written, but does not guarantee every backend uses the same algorithm or has the same complexity.

## 10. Limitations When Using an In-Memory Map

The Map adapter is useful for learning, testing, and temporary data. However, when data is kept in JVM memory:

- `findAll()` can return a large result set and increase memory pressure.
- `findAllById` expresses a multi-ID read request, but is not guaranteed to be handled in a single access or faster than a loop on every adapter.
- Lookups by ID and queries by property have different costs; the query engine may need to scan data for unindexed conditions.
- Data is normally lost when the process stops or restarts.
- Separate application instances each have their own Map unless another sharing mechanism is used.
- You should not infer transactions, consistent snapshots, or concurrency guarantees merely from the use of `ConcurrentHashMap`.

Therefore, consider entity count and read frequency before calling `findAll`. If the dataset is large or needs pagination, choose abstractions and backends that support result limits, pagination, or suitable queries; do not assume `Iterable` implies constant-memory streaming.

## 11. Testing Read Operations

A repository test should verify both found and not-found cases:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PersonRepositoryTest {

    @Autowired
    PersonRepository repository;

    @Test
    void readsOnePersonById() {
        repository.save(new Person("p-101", "An", "an@example.test"));

        assertThat(repository.findById("p-101"))
            .hasValueSatisfying(person -> assertThat(person.getName()).isEqualTo("An"));

        assertThat(repository.findById("missing")).isEmpty();
    }

    @Test
    void readsAllRequestedPeopleThatExist() {
        repository.save(new Person("p-101", "An", "an@example.test"));
        repository.save(new Person("p-102", "Binh", "binh@example.test"));

        List<Person> found = new ArrayList<>();
        repository.findAllById(List.of("p-101", "missing", "p-102"))
            .forEach(found::add);

        assertThat(found).hasSize(2);
        assertThat(found).extracting(Person::getId)
            .containsExactlyInAnyOrder("p-101", "p-102");
    }
}
```

The example demonstrates a Spring Boot test with a configured Map repository. If you add multiple tests sharing the store in the same application context, clean up data or use distinct IDs so tests do not depend on execution order.

Beyond the cases in the example, you should test:

1. `findAll()` returns an empty collection when there is no data and the matching entities after saving.
2. `findAllById` handles an empty iterable.
3. `findAllById` returns partial results when some IDs do not exist.
4. The application properly handles `null` input IDs per the API contract.
5. Use cases requiring ordered results reorder them based on the requested IDs.
6. Read operations run against the entity's intended keyspace.

## 12. Common Mistakes

**Using `findById` as if it returned the entity directly.** The method returns `Optional<T>`, so you must handle both present and empty cases.

**Assuming `findAll` always returns a `List`.** The contract type is `Iterable<T>`. If you need a `List`, convert explicitly and weigh the memory cost.

**Assuming `findAllById` returns as many entities as input IDs.** Missing IDs are omitted from the result. If business logic requires all to exist, the application must cross-check and report missing items.

**Relying on the order of `findAllById`.** The API does not guarantee results follow the input iterable's order. Reorder them if order is part of the requirement.

**Calling `findAll` to filter a small set of IDs.** Use `findAllById` when you already have the ID list; use conditional queries when searching by properties.

**Assuming read methods perform identically across all adapters.** The repository abstraction unifies the API, while algorithms and costs depend on the adapter, query engine, and data size.

## 13. Read API Selection Checklist

- A specific ID and need to know whether it exists: `findById`.
- Need to read all entities in repository scope and dataset size is appropriate: `findAll`.
- Already have a set of IDs and only need the found entities: `findAllById`.
- Decided how to handle non-existent IDs.
- Not relying on `findAllById` result order without explicit reordering.
- Not passing `null` IDs or iterables containing `null` elements.
- Evaluated the adapter's memory and query costs.
- Tested the keyspace, empty case, and missing-data cases.

The three methods `findById`, `findAll`, and `findAllById` form the foundation for reading data through Spring Data KeyValue repositories. Choosing the right method for the ID scope to be read, explicitly handling missing results, and understanding adapter limitations will give the application layer predictable behavior.
