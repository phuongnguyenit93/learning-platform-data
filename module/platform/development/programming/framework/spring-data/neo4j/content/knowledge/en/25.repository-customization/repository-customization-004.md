# Reusing Fragments Across Multiple Repositories

When multiple repositories need the same group of behaviors, you should not copy query methods and implementations into each interface. Spring Data supports composing repositories from small building blocks called **repository fragments**. Each fragment has its own interface and corresponding implementation; a repository can combine shared fragments with fragments specialized for its domain.

In Spring Data Neo4j (SDN), this organization is useful when multiple aggregates need the same capability, such as tracking change history, querying data under a common rule, or executing a shared set of Cypher statements. Fragments keep reusable behavior in one place while each repository retains operations specific to its entity.

## 1. What Is Repository Composition?

A Spring Data repository typically combines several parts:

- The repository interface declares the entity and ID types and inherits CRUD operations such as find-by-ID, save, and delete methods.
- Repository fragments add custom behavior.
- Spring Data composes these components into a single repository proxy that the application injects and uses.

For example, MovieRepository might need custom movie search criteria, while both MovieRepository and ActorRepository need to record and read change history. The audit history fragment can be reused across both repositories.

```mermaid
flowchart TD
    M["MovieRepository"] --> CRUD["Neo4jRepository<Movie, String>"]
    M --> AUDIT["AuditTrailFragment"]
    M --> MOVIE["MovieSearchFragment"]
    A["ActorRepository"] --> CRUD2["Neo4jRepository<Actor, String>"]
    A --> AUDIT
    AUDIT --> IMPL["AuditTrailFragmentImpl"]
    MOVIE --> MIMPL["MovieSearchFragmentImpl"]
```

Repository composition allows one fragment to be composed into multiple repositories. A fragment does not need to extend Neo4jRepository, nor does it need to know the full structure of the repositories that host it.

Fragments differ from a custom repository base class. A custom base class typically alters the foundational implementation for all repositories within a configuration scope. Fragments are composed selectively: whichever repository extends a fragment interface receives that behavior. Therefore, fragments fit well when you want to share a capability across a subset of repositories without applying it to every repository in the application.

## 2. Creating a Shared Fragment Interface

Start with a behavior that has the same meaning across multiple aggregates. For example, the application needs to store change history for movies and actors. Each history entry has an aggregate type, aggregate ID, action, and timestamp.

Declare the fragment interface:

```java
public interface AuditTrailFragment {

    String recordChange(
            String aggregateType,
            String aggregateId,
            String action);

    List<AuditEntry> findHistory(
            String aggregateType,
            String aggregateId);
}
```

Returned DTO:

```java
public record AuditEntry(
        String id,
        String aggregateType,
        String aggregateId,
        String action,
        ZonedDateTime occurredAt) {
}
```

AuditTrailFragment describes a shared capability rather than a specific business node type. aggregateType distinguishes Movie, Actor, or other aggregate types; aggregateId identifies the instance whose history is queried.

In this example, each history record is stored as an independent AuditEvent node holding the aggregate type and ID. If business requirements call for traversing history via direct relationships from aggregate nodes, the model can be extended with a specialized fragment or a linking mechanism tailored to each node type.

## 3. Implementing the Fragment Once

The fragment implementation uses Neo4jClient to write and read AuditEvent nodes. This fits well because the read result is the AuditEntry DTO rather than a business entity of the calling repository.

```java
public class AuditTrailFragmentImpl implements AuditTrailFragment {

    private final Neo4jClient neo4jClient;

    public AuditTrailFragmentImpl(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Override
    public String recordChange(
            String aggregateType,
            String aggregateId,
            String action) {

        return neo4jClient.query("""
                CREATE (event:AuditEvent {
                    id: randomUUID(),
                    aggregateType: $aggregateType,
                    aggregateId: $aggregateId,
                    action: $action,
                    occurredAt: datetime()
                })
                RETURN event.id AS id
                """)
                .bind(aggregateType).to("aggregateType")
                .bind(aggregateId).to("aggregateId")
                .bind(action).to("action")
                .fetchAs(String.class)
                .mappedBy((typeSystem, record) -> record.get("id").asString())
                .one()
                .orElseThrow(() -> new IllegalStateException(
                        "Could not create audit event"));
    }

    @Override
    public List<AuditEntry> findHistory(
            String aggregateType,
            String aggregateId) {

        return neo4jClient.query("""
                MATCH (event:AuditEvent {
                    aggregateType: $aggregateType,
                    aggregateId: $aggregateId
                })
                RETURN event.id AS id,
                       event.aggregateType AS aggregateType,
                       event.aggregateId AS aggregateId,
                       event.action AS action,
                       event.occurredAt AS occurredAt
                ORDER BY occurredAt DESC
                """)
                .bind(aggregateType).to("aggregateType")
                .bind(aggregateId).to("aggregateId")
                .fetchAs(AuditEntry.class)
                .mappedBy((typeSystem, record) -> new AuditEntry(
                        record.get("id").asString(),
                        record.get("aggregateType").asString(),
                        record.get("aggregateId").asString(),
                        record.get("action").asString(),
                        record.get("occurredAt").asZonedDateTime()))
                .all();
    }
}
```

The implementation depends only on Neo4jClient and holds no state specific to MovieRepository or ActorRepository. As a result, the same fragment can serve multiple repositories. randomUUID() generates an event identifier; datetime() stores the timestamp using Neo4j's temporal type.

Parameters are bound separately. Never concatenate aggregateType, aggregateId, or action into the Cypher string. aggregateType in this example is a property value, not a label dynamically interpolated into the MATCH syntax.

## 4. Composing the Fragment into Multiple Repositories

Each repository simply extends the fragment interface:

```java
public interface MovieRepository
        extends Neo4jRepository<Movie, String>, AuditTrailFragment {
}
```

```java
public interface ActorRepository
        extends Neo4jRepository<Actor, String>, AuditTrailFragment {
}
```

Both repositories expose recordChange and findHistory, provided by the same AuditTrailFragmentImpl. Each repository can still declare additional fragments for specialized behavior:

```java
public interface MovieRepository
        extends Neo4jRepository<Movie, String>,
                AuditTrailFragment,
                MovieSearchFragment {
}
```

When invoked through a repository, callers use the fragment as part of the repository API:

```java
movieRepository.recordChange("Movie", movieId, "PUBLISHED");

actorRepository.recordChange("Actor", actorId, "RENAMED");

List<AuditEntry> history =
        movieRepository.findHistory("Movie", movieId);
```

There is no need to rewrite audit queries in each repository. Both call the same fragment contract and implementation.

## 5. Naming Rules and Implementation Placement

By Spring Data's default convention, a fragment implementation is named after the interface plus the Impl suffix. For the AuditTrailFragment fragment, the implementation name is AuditTrailFragmentImpl.

A few notes on package organization:

- Place the fragment interface in a package accessible to the repositories.
- Place the implementation according to Spring Data's discovery convention, usually in the same package or a subpackage covered by repository scanning.
- If an implementation must live in a different package, configure bean registration and repository composition explicitly according to the application's structure.
- The default suffix is Impl and can be changed via the repository implementation postfix configuration.

Example of a simple layout:

```text
com.example.persistence
├── MovieRepository.java
├── ActorRepository.java
├── AuditTrailFragment.java
├── AuditTrailFragmentImpl.java
├── MovieSearchFragment.java
└── MovieSearchFragmentImpl.java
```

Do not confuse a fragment implementation with a single MovieRepositoryImpl class holding every custom method. Repository composition encourages splitting behavior into small parts with dedicated contracts, making reuse and testing easier.

## 6. Transactions for Shared Fragments

A fragment may be called from many different services. Transaction boundaries should be placed at the business level on the service calling the fragment, especially when updating an aggregate and writing an audit record must commit or roll back together.

```java
@Service
public class MovieService {

    private final MovieRepository movieRepository;

    public MovieService(MovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }

    @Transactional
    public void publish(String movieId) {
        Movie movie = movieRepository.findById(movieId)
                .orElseThrow(() -> new IllegalArgumentException("Movie not found"));

        movie.publish();
        movieRepository.save(movie);
        movieRepository.recordChange("Movie", movieId, "PUBLISHED");
    }
}
```

If save or the audit write fails and an exception triggers a transaction rollback, both Neo4j changes within the same transaction are reverted. Another service can use ActorRepository and call the same fragment with aggregateType set to Actor.

Do not assume that simply because a method resides in a fragment, every call automatically shares a transaction with its caller. Declare @Transactional on the service to define the unit of work. If a fragment method is invoked standalone, define an explicit transaction policy for that case.

## 7. Shared Fragments vs. Specialized Fragments

Not every behavior belongs in a shared fragment. A fragment should be shared when:

- Multiple repositories genuinely need the exact same behavioral contract.
- The methods carry consistent meaning across every repository that uses them.
- The implementation can operate without relying on implicit state of a specific repository.
- Input and output types can be shared or cleanly modeled.

Examples:

| Behavior | Appropriate scope |
|---|---|
| Writing and reading audit events across multiple aggregate types | Shared fragment |
| Finding movies by actor and release year | Specialized fragment for Movie |
| Finding actors by role | Specialized fragment for Actor or Casting |
| Common pagination rules for the same data shape | Shared fragment possible if the contract is truly identical |
| Business rules meaningful only to a single aggregate | Place in a dedicated repository/service |

Avoid creating a giant fragment containing every query in the system. An overly broad fragment couples repositories to unrelated APIs and makes independent evolution harder.

## 8. Combining Multiple Fragments in One Repository

A repository can combine multiple fragments:

```java
public interface MovieSearchFragment {
    List<Movie> searchByTitleAndYear(String title, Integer minYear);
}
```

```java
public interface MovieRepository
        extends Neo4jRepository<Movie, String>,
                AuditTrailFragment,
                MovieSearchFragment {
}
```

MovieSearchFragmentImpl can use Neo4jTemplate or Cypher-DSL to build dynamic queries, while AuditTrailFragmentImpl continues handling auditing. Each fragment focuses on one responsibility group, and the repository combines them into a domain-appropriate API.

When multiple fragments declare methods with the same name and signature, conflicts must be avoided. Name methods to clearly reflect their behavior or structure interfaces so two implementations do not compete for the same method. For signature collisions between a fragment and the base repository, check Spring Data's precedence rules; do not rely on extends order for implicit behavior.

## 9. When Are Generic Fragments Needed?

You can create a generic fragment when the same behavior applies to multiple entity types and the implementation has a clear way to determine the domain type. However, generic fragments are more complex than non-generic ones because the implementation must know the entity class, metadata, or corresponding result mapping.

If a method operates solely on a common data model such as AuditEvent, generics over the root entity are unnecessary. For instance, AuditTrailFragment accepts aggregateType and aggregateId, so the same implementation works across repositories without inferring T.

If a generic entity fragment is truly required, verify how domain type resolution from repository metadata works in your Spring Data version and design fragment instantiation carefully. Avoid storing Class<T> in a shared singleton if that value actually differs across repositories. A domain-specific fragment adapter can extend a shared base implementation when domain type binding must happen at initialization time.

## 10. Testing Reusable Fragments

Verify that two distinct repositories can invoke the same fragment implementation and that data is separated by aggregate type and ID.

```java
@DataNeo4jTest
class AuditTrailFragmentTest {

    @Autowired
    MovieRepository movieRepository;

    @Autowired
    ActorRepository actorRepository;

    @Test
    void sharesAuditFragmentAcrossRepositories() {
        String movieEventId = movieRepository.recordChange(
                "Movie", "movie-42", "PUBLISHED");

        String actorEventId = actorRepository.recordChange(
                "Actor", "actor-17", "RENAMED");

        List<AuditEntry> movieHistory =
                movieRepository.findHistory("Movie", "movie-42");
        List<AuditEntry> actorHistory =
                actorRepository.findHistory("Actor", "actor-17");

        assertThat(movieHistory)
                .extracting(AuditEntry::id)
                .contains(movieEventId);
        assertThat(actorHistory)
                .extracting(AuditEntry::id)
                .contains(actorEventId);
    }
}
```

This example assumes the test context configures Neo4j and the Movie and Actor repositories. The test verifies that both repositories expose the fragment methods and that histories are isolated by aggregate type/ID pair.

Additional tests to consider:

- Calling the fragment from multiple repositories within the same service transaction.
- An audit write failure rolling back the aggregate change when sharing a transaction.
- Histories of two aggregates sharing the same ID but having different aggregateType values not mixing together.
- Aliases and mappers returning accurate timestamps, actions, and IDs.
- A repository combining shared and specialized fragments without method conflicts.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Copying the same query into each repository | Logic fragments across files; updates in one place are missed elsewhere | Extract shared behavior into a fragment |
| Fragment contains logic suited to only one aggregate | Other repositories expose confusing or unusable APIs | Split into a specialized fragment |
| Incorrect implementation name | Spring Data fails to find the fragment implementation by convention | Use interface name + Impl postfix or configure discovery explicitly |
| Fragment implementation holds repository-specific state | During reuse, data can bleed across repositories | Keep implementations stateless; inject dependencies via constructor |
| Using a generic fragment without resolving the domain type | Incorrect mapping or complex configuration | Use a domain-independent fragment or specialized adapters |
| Putting all custom methods into one large RepositoryImpl | Hard to reuse and maintain | Split into responsibility-focused fragments |
| Not defining transactions at the service layer | Business steps may commit separately | Place @Transactional on the unit of work |
| Using the same ID across aggregate types without filtering by type | Audit queries may return history from another entity type | Filter by both aggregateType and aggregateId |
| Concatenating request data directly into Cypher | Injection risk | Bind parameters for all values |

## 12. Shared Fragment Design Checklist

1. Do at least two repositories genuinely need the same behavior?
2. Does the fragment contract have consistent meaning across every repository using it?
3. Can the fragment operate without storing repository-specific state?
4. Is the implementation named and packaged for Spring Data to discover it properly?
5. Do queries bind parameters instead of concatenating strings?
6. Is the return type (entity, DTO, or scalar) and its mapping clearly defined?
7. Are transaction boundaries placed at the service layer according to business logic?
8. Do any fragments have colliding method names or conflicts with the base repository?
9. Have integration tests verified the same fragment working across multiple repositories?

## 13. Self-Check

1. How does a repository fragment differ from a custom base repository class?
2. How is a single fragment interface composed into multiple repositories?
3. What is the default naming convention for the implementation of AuditTrailFragment?
4. Why should a shared implementation avoid storing state specific to the calling repository?
5. When should you create a shared fragment versus a specialized fragment?
6. Why does the audit example need to filter by both aggregateType and aggregateId?
7. Should transaction boundaries be placed on the fragment or the service? Explain in terms of unit of work.
8. What must be considered for a generic fragment when the implementation needs the domain type?
9. How do you test the same fragment working through both MovieRepository and ActorRepository?

By learning to split repositories into responsibility-driven fragments, learners can reuse shared behavior across multiple SDN repositories, keep implementations independent of specific domains, and combine common capabilities with specialized queries without duplicating code.
