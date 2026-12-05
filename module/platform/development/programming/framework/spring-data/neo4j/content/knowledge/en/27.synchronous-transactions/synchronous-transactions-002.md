# Default CRUD Transactions and Custom-Declared Query Methods

Spring Data Neo4j (SDN) provides default transactions for CRUD operations inherited from repositories. Basic read operations are marked read-only; write operations such as `save()` and `delete()` open read/write transactions. Custom query methods declared by the application require separate consideration: SDN cannot infer whether every Cypher statement is read-only or mutates the graph, so the appropriate transaction configuration must be declared explicitly.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building a graph data layer using node entities, relationships, repositories, and Cypher. The examples use `Person`, `Movie`, and `ACTED_IN` to distinguish default CRUD transactions from transactions for derived queries or `@Query`, while designing synchronous transaction boundaries at the service layer.

## 1. Why Do Repository Operations Need Transactions?

Neo4j is a transactional database. A write operation must be executed inside a transaction so that Neo4j can commit or roll back changes. SDN integrates with Spring's transaction manager so that repository, template, and client calls can participate in the same unit of work.

In a synchronous (*imperative*) application, transactions are managed along the synchronous execution thread and are typically opened via `@Transactional` or `TransactionTemplate`. `Neo4jTransactionManager` connects Spring's transaction to Neo4j's transaction.

An independent repository call can still be managed by the default transaction of the CRUD method itself. However, if a use case consists of multiple reads and writes, a transaction must be placed at the service layer so all steps commit or roll back together.

## 2. Default Transactions of CRUD Repositories

The default implementation of an SDN repository is `SimpleNeo4jRepository`. This class is annotated with `@Transactional(readOnly = true)`. Write methods override that configuration with standard `@Transactional`, meaning a read/write transaction.

| CRUD Method | Default Transaction | Meaning |
|---|---|---|
| `findById(id)` | Read-only | Read entity by ID |
| `findAll()` / `findAllById(ids)` | Read-only | Read one or more entities |
| `findAll(Pageable)` / `findAll(Sort)` | Read-only | Read entities with pagination or sorting |
| `existsById(id)` | Read-only | Check existence |
| `count()` | Read-only | Count entities of the repository |
| `save(entity)` / `saveAll(entities)` | Read/write | Create or update graph |
| `delete(entity)` / `deleteById(id)` | Read/write | Delete entity |
| `deleteAll(...)` / `deleteAllById(...)` | Read/write | Delete by input collection or all of the domain type |

CRUD read methods inherit the read-only configuration of the repository class. Write methods are individually annotated with `@Transactional` to override the class's `readOnly = true`.

Example:

```java
public interface PersonRepository extends Neo4jRepository<Person, Long> {
}
```

There is no need to add annotations to each standard CRUD method:

```java
Person person = personRepository.findById(personId)
    .orElseThrow();

person.setName("Keanu Reeves");
Person saved = personRepository.save(person);
```

The `findById()` call uses the default read transaction; `save()` uses the default write transaction if there is no outer transaction. When both calls are placed inside a service annotated with `@Transactional`, both join that outer transaction.

## 3. Custom-Declared Query Methods Are Not Automatically Marked Read-Only

A repository can declare a derived query:

```java
List<Person> findByNameContaining(String fragment);
```

Or a custom Cypher query:

```java
@Query("""
    MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
    WHERE m.title = $title
    RETURN DISTINCT p
    """)
List<Person> findActorsForMovie(String title);
```

Even though the `find...` name or query body appears read-only, SDN does not parse Cypher to conclude that every custom-declared method is read-only. A `@Query` statement can use `MERGE`, `CREATE`, `SET`, `DELETE`, or call a procedure with write effects. Therefore, you should not assume custom-declared query methods carry `readOnly = true` like built-in CRUD read methods.

If you know for sure that a method is read-only, mark it explicitly:

```java
@Transactional(readOnly = true)
List<Person> findByNameContaining(String fragment);
```

If the method modifies the graph, use a read/write transaction:

```java
@Transactional
@Query("""
    MATCH (p:Person {personId: $personId})
    SET p.name = $newName
    """)
void renamePerson(String personId, String newName);
```

`@Transactional` without `readOnly = true` corresponds to the default write transaction configuration. Explicit declaration informs readers that the method can modify the graph and prevents accidentally running it inside a read-only transaction.

## 4. Setting Read-Only as the Default at the Repository Level

If most custom-declared methods in a repository are read-only, you can place `@Transactional(readOnly = true)` on the interface:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.transaction.annotation.Transactional;

@Transactional(readOnly = true)
public interface PersonRepository extends Neo4jRepository<Person, Long> {

    List<Person> findByNameContaining(String fragment);

    @Query("""
        MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
        WHERE m.title = $title
        RETURN DISTINCT p
        """)
    List<Person> findActorsForMovie(String title);

    @Transactional
    @Query("""
        MATCH (p:Person {personId: $personId})
        SET p.name = $newName
        """)
    void renamePerson(String personId, String newName);
}
```

The two search methods use the interface-level read-only configuration. `renamePerson()` overrides that configuration with `@Transactional` to get a read/write transaction.

This is a convenient convention when the repository primarily serves queries. If the repository has many write methods or each method has different requirements, declaring annotations on each method can be clearer.

## 5. What Does Read-Only Mean in Neo4j?

`readOnly = true` describes the data access intent of a transaction. It is not an authorization mechanism replacing Neo4j database accounts and should not be used as a security check guaranteeing that a Cypher statement cannot write.

In a Neo4j cluster environment with a primary and read replicas, read-only metadata is especially important: read queries can be routed appropriately to read-serving members, whereas write operations must be sent to the primary. SDN and the Neo4j Java Driver do not parse Cypher contents to guess whether a statement is a read or write; by default, the system must stay safe in case a query modifies data.

Therefore:

- Mark queries that are guaranteed to be read-only with `readOnly = true`.
- Use standard `@Transactional` for write queries or procedures with write side effects.
- Do not mark an entire repository as read-only if it contains write methods without overrides.
- Do not treat read-only as a security boundary; actual permissions must still be configured in Neo4j.

If you run a write query inside a transaction marked read-only, the behavior is not a supported way to "test whether writing is allowed". The query may fail or be routed improperly in a cluster. Declare the correct access mode from the start.

## 6. Grouping Multiple Repository Calls in a Service Transaction

Default transactions on a repository protect each individual CRUD call. They do not automatically turn multiple consecutive calls into a shared transaction if the service does not establish a transaction boundary.

For example, a use case that reads a person, finds the movies they acted in, and then creates an audit record needs a shared read/write transaction:

```java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonService {

    private final PersonRepository personRepository;
    private final MovieRepository movieRepository;
    private final AuditRepository auditRepository;

    public PersonService(
            PersonRepository personRepository,
            MovieRepository movieRepository,
            AuditRepository auditRepository) {
        this.personRepository = personRepository;
        this.movieRepository = movieRepository;
        this.auditRepository = auditRepository;
    }

    @Transactional
    public List<Movie> recordProfileView(Long personId) {
        Person person = personRepository.findById(personId)
            .orElseThrow();

        List<Movie> movies = movieRepository
            .findByActorsPersonId(person.getPersonId());

        auditRepository.save(new AuditEvent(
            "PERSON_PROFILE_VIEWED",
            person.getPersonId()
        ));

        return movies;
    }
}
```

This example assumes the supporting repositories and entities are already declared. `@Transactional` on the service creates a unit of work: the repository calls join the same current transaction. If saving the audit record fails and an exception rolls back the transaction, the write operations within that same transaction are also undone.

If the use case is read-only, it can be annotated as:

```java
@Transactional(readOnly = true)
public PersonDetails getPersonDetails(Long personId) {
    // Read Person and related Movies in the same transaction.
}
```

Placing the boundary at the service ensures the transaction covers the entire business operation instead of depending on individual repository calls.

## 7. Outer Transaction Configuration Takes Precedence

Spring uses `REQUIRED` propagation by default for `@Transactional`. When a service has already opened a transaction, repository methods called inside typically join the current transaction rather than opening a new independent transaction.

This means the outer transaction's configuration determines the actual behavior of the unit of work. For example:

```java
@Transactional(readOnly = true)
public PersonDetails loadDetailsAndUpdate(Long personId) {
    Person person = personRepository.findById(personId).orElseThrow();
    person.setName("New name");
    return new PersonDetails(personRepository.save(person));
}
```

This code is poorly designed: the inner `save()` call does not automatically convert the outer read-only transaction into a write transaction. Do not place graph-mutating operations inside a service transaction marked read-only.

Use a write transaction for use cases that perform any data modification:

```java
@Transactional
public Person rename(Long personId, String newName) {
    Person person = personRepository.findById(personId).orElseThrow();
    person.setName(newName);
    return personRepository.save(person);
}
```

If reads and writes need to be separated, design separate services/use cases with clear transaction boundaries. Do not expect annotations on a child repository to override the access mode of a transaction already opened at a higher layer.

## 8. Customizing CRUD Method Transactions

If a CRUD method needs a timeout or other transaction attributes, you can redeclare the method in the repository and add the appropriate annotation:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.transaction.annotation.Transactional;

public interface MovieRepository extends Neo4jRepository<Movie, Long> {

    @Override
    @Transactional(readOnly = true, timeout = 5)
    Page<Movie> findAll(Pageable pageable);
}
```

This example illustrates redeclaring to adjust transaction metadata. Only set a timeout when there is a specific operational requirement and the value fits actual query execution times. When the method is called inside an existing service transaction, the outer transaction still governs behavior according to propagation.

## 9. Transactions via Proxy and Internal Calls

Annotation-based `@Transactional` is applied by Spring through proxies/AOP. Calls from outside the bean go through the proxy and are processed according to the transaction configuration. One method in the same class calling another directly (`self-invocation`) usually bypasses the proxy, so the annotation on the internally called method may not take effect as expected.

Example to avoid:

```java
@Service
public class ImportService {

    public void importAll() {
        importOne(); // Internal call, does not go through proxy.
    }

    @Transactional
    public void importOne() {
        // Write to the graph.
    }
}
```

If a transaction is needed for the entire import, place the annotation on the public method called from outside:

```java
@Transactional
public void importAll() {
    importOne();
}
```

Or extract the operation into another Spring bean so the call goes through the proxy. For internal logic that requires programmatic transaction control, using `TransactionTemplate` is a clear option.

## 10. Using TransactionTemplate When Programmatic Control Is Needed

`TransactionTemplate` is useful when transaction boundaries cannot be conveniently expressed with proxy annotations, such as running an internal block of code inside a read-only transaction:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class PersonReadService {

    private final TransactionTemplate readOnlyTransaction;
    private final PersonRepository personRepository;

    public PersonReadService(
            PlatformTransactionManager transactionManager,
            PersonRepository personRepository) {
        this.readOnlyTransaction = new TransactionTemplate(transactionManager);
        this.readOnlyTransaction.setReadOnly(true);
        this.readOnlyTransaction.setPropagationBehavior(
            TransactionDefinition.PROPAGATION_REQUIRED
        );
        this.personRepository = personRepository;
    }

    public Person load(Long id) {
        return readOnlyTransaction.execute(status ->
            personRepository.findById(id).orElseThrow()
        );
    }
}
```

`TransactionTemplate` uses the injected transaction manager. In an application with multiple transaction managers, inject the right Neo4j bean. There is no need to use `TransactionTemplate` for every repository call; `@Transactional` on the service remains the simplest and most common approach for business boundaries.

## 11. Default Rollback Rules

When a Spring transaction encounters an error, rollback rules determine whether changes are committed or undone. By default, Spring marks a transaction for rollback on `RuntimeException` or `Error`. Checked exceptions do not automatically trigger a rollback under the default rules.

If a use case needs to roll back on checked exceptions as well, declare:

```java
@Transactional(rollbackFor = Exception.class)
public void importPeople() throws Exception {
    // Multiple graph write operations.
}
```

Do not catch an exception and ignore it if the business logic requires a rollback. If error translation is needed, rethrow an appropriate exception or explicitly mark the transaction as rollback-only.

## 12. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Assuming every query method starting with `find` is automatically read-only | A custom `@Query` may contain `MERGE` or write operations | Mark `@Transactional(readOnly = true)` when guaranteed read-only |
| Assuming class-level read-only automatically applies properly to all custom methods | Query methods may get an inappropriate access mode | Declare transactions explicitly on the repository or service |
| Marking a repository read-only without overriding write methods | Write methods run in a read-only transaction | Add `@Transactional` to write methods or move the boundary up to the service |
| Calling multiple repository methods and expecting them to share a transaction automatically | Each independent call may get its own transaction | Place `@Transactional` on the service/facade |
| Calling `save()` inside a read-only service | The outer transaction still governs | Change the service to a write transaction |
| Treating `readOnly` as write-protection permission | Confuses access mode with authorization | Manage permissions in Neo4j and declare the proper transaction |
| Using `@Transactional` on private methods or via self-invocation | Proxy may not apply the annotation | Use a public boundary through the proxy or `TransactionTemplate` |
| Using checked exceptions and expecting automatic rollback | Transaction may commit by default | Configure `rollbackFor` or throw an appropriate unchecked exception |
| Using the wrong transaction manager in a multi-database application | Calls do not join the intended Neo4j transaction | Specify the correct transaction manager bean |

## 13. Synchronous Transaction Design Checklist

- Identify whether a method is an inherited CRUD method or a custom-declared query method.
- Remember that `SimpleNeo4jRepository` defaults to read-only; CRUD write methods have overriding annotations.
- Explicitly mark read-only query methods with `@Transactional(readOnly = true)`.
- Use standard `@Transactional` for query methods that mutate the graph.
- Place the transaction boundary at the service when a use case comprises multiple repository/client calls.
- Do not place write operations inside an outer read-only transaction.
- Use the correct Neo4j transaction manager if the application has multiple managers.
- Ensure transactional calls go through the Spring proxy; consider `TransactionTemplate` for internal logic.
- Define rollback rules for checked exceptions if the use case requires them.
- Test both commit and rollback cases with Neo4j integration tests.

## 14. Practice Exercises

1. Create `PersonRepository` and list which read and write CRUD methods have which default transactions.
2. Write `findByNameContaining` and annotate it with `@Transactional(readOnly = true)`.
3. Write a `@Query` using `SET p.name = $newName`; annotate it with `@Transactional` and explain why it must not be read-only.
4. Place `@Transactional(readOnly = true)` at the repository level and override an update method with `@Transactional`.
5. Create a service calling `PersonRepository` and `MovieRepository` in the same read-only transaction.
6. Create a service that saves an entity and writes an audit record in one transaction; intentionally throw an exception to verify rollback.
7. Try calling a write method inside a read-only service and explain why the child method's annotation does not convert the outer transaction to read/write.
8. Create a private method annotated with `@Transactional`, call it internally, and observe proxy behavior; then fix it using `TransactionTemplate`.
9. Add a checked exception to a use case and configure `rollbackFor` to verify rollback.

Upon completion, you should be able to distinguish default inherited CRUD transactions from custom-declared query method transactions. CRUD write operations have read/write transactions, standard CRUD reads are marked read-only, while query methods must be annotated according to the true nature of their Cypher. Placing transactions at the service turns multiple graph operations into a consistent unit of work.

## References

- [Spring Data Neo4j — FAQ: read-only transactions and repository methods](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — SimpleNeo4jRepository API 8.1.x](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/support/SimpleNeo4jRepository.html)
- [Spring Data Neo4j — Query Methods](https://docs.spring.io/spring-data/neo4j/reference/8.1/repositories/query-methods.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring Framework — Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
