# Restricting Exposed Methods by Use Case

Spring Data Neo4j (SDN) provides a repository abstraction for working with entity graphs. Interfaces such as `Neo4jRepository` expose many built-in CRUD methods, yet a given use case usually needs only a small subset of them. A lookup screen may only need reading by ID and searching by status; a profile update feature needs to read an entity and save it; only an administrative feature might need deletion.

If every application component depends on a repository exposing full CRUD, callers can invoke operations beyond what their business logic requires. You can restrict a repository's API by extending the `Repository<T, ID>` marker interface and declaring only the necessary methods. That way, the Java contract clearly expresses the operations a use case is permitted to request.

## 1. Marker Repository and CRUD Repository

`org.springframework.data.repository.Repository<T, ID>` is a marker interface that lets Spring Data recognize a repository. It does not expose any CRUD methods on its own. By contrast, `CrudRepository` provides the basic CRUD method set, while `Neo4jRepository` is specialized for Neo4j and further extends Spring Data's repository capabilities.

| Interface type | Meaning | Impact on application API |
| --- | --- | --- |
| `Repository<T, ID>` | Marker telling Spring Data to create a repository proxy | Only methods explicitly declared in the extending interface exist |
| `CrudRepository<T, ID>` | Provides generic CRUD operations | Exposes all CRUD operations inherited by the interface |
| `Neo4jRepository<T, ID>` | Neo4j-specialized repository | Exposes broad CRUD operations and Spring Data Neo4j features |

When you want to restrict methods, use `Repository<T, ID>` as the base and redeclare only the required signatures. Spring Data can provide implementations for selected standard methods—such as `findById`, `save`, or `deleteById`—as long as their signatures and types match the store's repository support.

## 2. Designing Repositories by Use Case

Suppose an application manages `Person`. A directory feature only needs to read profiles and search people by status. The read repository exposes only those operations:

~~~java
import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.Repository;

public interface PersonDirectoryRepository extends Repository<Person, String> {
    Optional<Person> findById(String id);

    List<PersonSummary> findByStatus(String status);
}
~~~

A projection used for the list contains only the data needed for display:

~~~java
public interface PersonSummary {
    String getId();
    String getName();
}
~~~

`PersonDirectoryRepository` does not extend `CrudRepository` or `Neo4jRepository`, so callers cannot see `save`, `deleteAll`, or `findAll` through this interface. The `findByStatus` method is a derived query: Spring Data parses the method name and builds a query based on the entity's `status` property.

If a use case needs a custom graph query, you can declare `@Query` on the same repository and return a projection:

~~~java
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (team:Team {id: $teamId})-[:HAS_MEMBER]->(person:Person)
    RETURN person.id AS id, person.name AS name
    ORDER BY name
    """)
List<PersonSummary> findMembersOfTeam(@Param("teamId") String teamId);
~~~

The `id` and `name` aliases in Cypher correspond to the projection's getters. The query returns only the fields required for the list; it does not have to load the full entity and other relationships of `Person`.

## 3. Separating Read and Write Capabilities

When read and write use cases have different requirements, you can create separate interfaces for each group of operations. The read repository continues using the `Repository` marker and declares only query methods:

~~~java
public interface PersonReadRepository extends Repository<Person, String> {
    Optional<Person> findById(String id);
    List<PersonSummary> findByStatus(String status);
}
~~~

The write repository exposes only save and delete operations if business logic truly requires them:

~~~java
public interface PersonWriteRepository extends Repository<Person, String> {
    <S extends Person> S save(S entity);
    void deleteById(String id);
}
~~~

Both interfaces are Spring Data repositories for the same entity, but with different contracts. Lookup services only need to depend on `PersonReadRepository`; editing services can inject both read and write repositories. If a project does not need separate beans, a single marker interface with a small set of methods is also a valid choice. Choose the least complex organization that still clarifies the operational permissions of each use case.

## 4. Placing Business Rules in the Service

Repositories limit which persistence operations can be called. Services remain responsible for enforcing business rules, validating input data, and managing transactions.

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonProfileService {
    private final PersonReadRepository readRepository;
    private final PersonWriteRepository writeRepository;

    public PersonProfileService(PersonReadRepository readRepository,
                                PersonWriteRepository writeRepository) {
        this.readRepository = readRepository;
        this.writeRepository = writeRepository;
    }

    @Transactional
    public void rename(String personId, String newName) {
        Person person = readRepository.findById(personId)
            .orElseThrow(() -> new IllegalArgumentException("Person not found"));

        person.rename(newName);
        writeRepository.save(person);
    }
}
~~~

This example assumes the `Person` entity has a business method `rename`. The service loads the entity, checks existence, invokes domain behavior, and persists the change inside a transaction. The repository does not decide whether the new name is valid or whether the caller is authorized to rename; those rules belong in the business and security layers.

If you only update a single field via custom Cypher, consider a command method named after its intent, such as `changeDisplayName`, rather than exposing `save` to every caller. With custom write queries, verify how your SDN version handles results and transactions; do not assume every `@Query` automatically enforces optimistic locking the way entity saves do.

## 5. Expose Only the CRUD Methods Truly Needed

Not every repository needs full CRUD. You can follow these principles:

- **Lookups:** expose `findById`, derived queries, or specific `@Query` methods. Use projections when callers only need a subset of fields.
- **Creates or updates:** expose `save` only where persisting entities is genuinely required. Perform business checks in the service before calling it.
- **Deletes:** expose `deleteById` or a specialized delete method only when there is an explicit delete use case. Avoid exposing `deleteAll` to ordinary services.
- **Existence checks:** use `existsById` or derived `existsBy...` queries when only a boolean is needed, instead of loading the entire entity.
- **Batch reads:** add `findAllById` only when the use case needs to read multiple identifiers. If the list can be large, consider pagination or bounded queries.

A minimal interface helps the compiler and IDE catch early when code attempts to call a method outside the use case's contract. It also helps readers see which behaviors the repository supports.

## 6. Reusing Common Methods While Keeping APIs Small

If multiple repositories need the same small set of basic methods, you can create a shared interface that is not registered as a standalone repository using `@NoRepositoryBean`:

~~~java
import java.util.Optional;

import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

@NoRepositoryBean
public interface ReadByIdRepository<T, ID> extends Repository<T, ID> {
    Optional<T> findById(ID id);
}
~~~

Concrete repositories extend this interface:

~~~java
public interface PersonDirectoryRepository
        extends ReadByIdRepository<Person, String> {
    List<PersonSummary> findByStatus(String status);
}
~~~

`@NoRepositoryBean` instructs Spring Data not to create a repository bean for the intermediate generic interface. Only concrete interfaces are instantiated. Include in the shared interface only methods that genuinely fit every extending repository; do not turn it into a large CRUD base interface and defeat the goal of restricting the API.

## 7. Repository APIs Do Not Replace Authorization

Omitting `deleteById` from a read interface prevents code using that interface from invoking deletion through that contract. However, this is a code-design boundary, not a database security mechanism. Another component can still inject a write repository or use `Neo4jClient` if the application allows it.

Access permissions must be enforced at the service or security layer appropriate to the application. Neo4j database accounts should also follow least-privilege permissions per deployment role. Never treat hiding repository methods as a user authorization boundary.

Furthermore, if an interface extends `Neo4jRepository<Person, String>`, all inherited methods remain part of that interface's API. Declaring a few selective methods does not make the rest of the CRUD methods disappear. To truly restrict the contract, start from the `Repository` marker or a narrow application-defined base interface.

## 8. Common Design Mistakes

| Design | Issue | Improvement |
| --- | --- | --- |
| Injecting full `Neo4jRepository` in every service | Callers can invoke operations unrelated to the use case | Create a marker repository with only required methods |
| Read repository returning full entities for lists | Loads unnecessary properties and relationships | Use projections or DTOs |
| Encoding business rules in repository method names | Repository absorbs domain logic and becomes hard to test | Move rules to service/domain; keep queries in repository |
| Using `deleteAll` to delete a small subset | Deletion scope is too broad and hard to control | Use delete-by-ID or a targeted conditional method |
| Assuming a read interface without `save` guarantees security | Other components can still use write APIs or direct connections | Enforce permissions at service/security and database layers |
| Extending `Neo4jRepository` and calling only a few methods | All inherited methods remain publicly exposed | Use `Repository<T, ID>` when you need to restrict the contract |

## 9. Process for Designing a Repository for a Use Case

Before declaring a repository, describe the use case using business verbs: view profile, find active people, rename, add member, or delete a profile. Then determine the inputs, required return shape, and whether writes are necessary.

A short process:

1. Determine whether the use case is read-only, write-only, or combined.
2. List the minimum persistence methods needed.
3. Choose `Repository<T, ID>` as the marker if unused CRUD methods should be hidden.
4. Choose entity, projection, or DTO based on the amount of data to return.
5. Place validation, authorization, and transactions in the appropriate service layer.
6. Verify that the interface does not accidentally inherit a broader CRUD API than required.

## 10. Self-Check Exercise

1. How does `Repository<T, ID>` differ in role from `CrudRepository<T, ID>`?
2. Why does adding `findById` and `save` to an interface extending `Repository` produce a narrower API than `Neo4jRepository`?
3. Design a repository that only allows looking up people by status and viewing a profile by ID. Which methods should be exposed?
4. A service needs to rename a `Person`. Why should validation live in the service/domain rather than in the repository?
5. What effect does `@NoRepositoryBean` have on an intermediate generic interface?
6. Why does restricting repository methods not replace authorization?

By the end of this lesson, you should be able to design repositories tailored to each use case's exact needs, exposing only necessary persistence operations while maintaining clear boundaries between data queries, business rules, transactions, and authorization in Spring Data Neo4j applications.
