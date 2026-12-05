# Implementing CRUD Repositories and Derived Queries

## Capstone Objectives

In this lab, you will build a movie catalog using Spring Data Neo4j. Once finished, you will be able to:

- Declare a repository for each node entity using `Neo4jRepository<T, ID>`.
- Perform create, read, update, and delete operations through repositories.
- Write derived queries from method names to filter by properties, combine conditions, limit, and sort results.
- Create derived queries that traverse relationships and relationship properties.
- Coordinate multiple repositories in a service with transactions.
- Test CRUD and derived queries against Neo4j.
- Recognize when method names become overly complex and should move to `@Query` or `Neo4jClient`.

## 1. Problem Statement and Graph Model

The catalog stores movies and viewers. One person can like many movies; one movie can be liked by many people. The timestamp when a person liked a movie is stored on the relationship.

The graph to build:

~~~cypher
(:Person {name: 'Mina', email: 'mina@example.test'})
    -[:LIKES {likedAt: datetime('2026-01-10T09:00:00Z')}]->
(:Movie {title: 'The Graph Journey', releaseYear: 2025, genre: 'Adventure'})
~~~

The Java model consists of:

- `Person`: viewer node, with name and email.
- `Movie`: movie node, with title, release year, and genre.
- `Like`: relationship properties for `LIKES`, holding when the viewer liked the movie and a reference to `Person`.

`Movie` is the right entry point for the query "movies liked by a person named Mina." The derived query follows the path:

~~~text
Movie
  └── likedBy          (relationship properties: Like)
        └── person     (target node: Person)
              └── name
~~~

The corresponding method name is `findByLikedByPersonName(String name)`. This is a derived query across relationships supported by Spring Data Neo4j; the SDN FAQ documentation also uses this exact `MovieRepository.findByLikedByPersonName(String name)` example.

## 2. Declaring Node Entities and Relationship Properties

### Person

Use application-generated UUIDs as IDs so nodes have stable identifiers when exchanged across components. The `@Version` field supports optimistic locking when multiple operations update the same entity.

~~~java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.UUIDStringGenerator;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue(UUIDStringGenerator.class)
    private String id;

    @Version
    private Long version;

    private String name;
    private String email;

    protected Person() {
    }

    public Person(String name, String email) {
        this.name = requireText(name, "name");
        this.email = requireText(email, "email");
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value.trim();
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }

    public void rename(String name) {
        this.name = requireText(name, "name");
    }
}
~~~

### Like

`Like` is not a node entity. It is a relationship with its own property, so it is annotated with `@RelationshipProperties`. The `@RelationshipId` field is managed by SDN to identify the existing relationship when saving the graph.

~~~java
import java.time.Instant;
import java.util.Objects;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Like {

    @RelationshipId
    private Long relationshipId;

    private Instant likedAt;

    @TargetNode
    private Person person;

    protected Like() {
    }

    public Like(Person person, Instant likedAt) {
        this.person = Objects.requireNonNull(person, "person is required");
        this.likedAt = Objects.requireNonNull(likedAt, "likedAt is required");
    }

    public Person getPerson() {
        return person;
    }

    public Instant getLikedAt() {
        return likedAt;
    }
}
~~~

### Movie

The relationship is declared on the `Movie` side as incoming. That means from the Movie node's perspective, the `LIKES` relationship points into Movie: `(:Person)-[:LIKES]->(:Movie)`.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.UUIDStringGenerator;

@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue(UUIDStringGenerator.class)
    private String id;

    @Version
    private Long version;

    private String title;
    private Integer releaseYear;
    private String genre;

    @Relationship(
        type = "LIKES",
        direction = Relationship.Direction.INCOMING
    )
    private List<Like> likedBy = new ArrayList<>();

    protected Movie() {
    }

    public Movie(String title, Integer releaseYear, String genre) {
        this.title = requireText(title, "title");
        this.releaseYear = Objects.requireNonNull(
            releaseYear, "releaseYear is required"
        );
        this.genre = requireText(genre, "genre");
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value.trim();
    }

    public void addLike(Person person, java.time.Instant likedAt) {
        Objects.requireNonNull(person, "person is required");

        if (person.getId() == null) {
            throw new IllegalArgumentException(
                "Save the person before linking it to a movie"
            );
        }

        boolean alreadyLiked = likedBy.stream()
            .anyMatch(like ->
                like.getPerson().getId().equals(person.getId())
            );

        if (alreadyLiked) {
            throw new IllegalStateException(
                "This person has already liked the movie"
            );
        }

        likedBy.add(new Like(person, likedAt));
    }

    public void changeGenre(String genre) {
        this.genre = requireText(genre, "genre");
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getTitle() {
        return title;
    }

    public Integer getReleaseYear() {
        return releaseYear;
    }

    public String getGenre() {
        return genre;
    }

    public List<Like> getLikedBy() {
        return List.copyOf(likedBy);
    }
}
~~~

In this example, the service finds and saves `Person` first, then adds `Like` to `Movie`, and finally saves `Movie`. That ensures both endpoints of the relationship already have identities.

## 3. Creating CRUD Repositories

A repository is an interface; Spring Data Neo4j generates the implementation at runtime. The first generic parameter is the node entity type, and the second is that entity's ID type.

### PersonRepository

~~~java
import java.util.List;
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    Optional<Person> findByEmailIgnoreCase(String email);

    boolean existsByEmailIgnoreCase(String email);

    List<Person> findByNameContainingIgnoreCase(String name);
}
~~~

### MovieRepository

~~~java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface MovieRepository extends Neo4jRepository<Movie, String> {

    List<Movie> findByTitleContainingIgnoreCase(String title);

    List<Movie> findByReleaseYearBetween(
        Integer fromYear,
        Integer toYear
    );

    List<Movie> findByLikedByPersonName(String name);

    long countByGenre(String genre);

    List<Movie> findTop5ByGenreOrderByReleaseYearDesc(String genre);

    Slice<Movie> findByGenre(String genre, Pageable pageable);
}
~~~

You do not need to write implementation classes for these methods. Spring Data parses method names, validates property paths against the domain model, and generates the corresponding queries.

## 4. Performing CRUD Through Repositories

`Neo4jRepository` inherits Spring Data's CRUD operations. Commonly used methods:

| Method | Purpose | Return value |
|---|---|---|
| `save(entity)` | Create a new entity or persist changes | Saved entity |
| `saveAll(entities)` | Save multiple entities of the same type | Iterable of entities |
| `findById(id)` | Find by identity marked with `@Id` | `Optional<T>` |
| `findAll()` | Retrieve all entities of the repository's type | Iterable |
| `existsById(id)` | Check whether an identity exists | boolean |
| `count()` | Count entities of the repository's type | long |
| `delete(entity)` | Delete the specified entity | void |
| `deleteById(id)` | Delete by identity | void |
| `deleteAll()` | Delete all entities of the repository's type | void |

Example creating and reading a Person:

~~~java
Person person = personRepository.save(
    new Person("Mina", "mina@example.test")
);

String personId = person.getId();

Person loaded = personRepository.findById(personId)
    .orElseThrow();

boolean exists = personRepository.existsById(personId);
long totalPeople = personRepository.count();
~~~

Always use the entity returned by `save`. SDN may assign IDs and update the version during persistence. For a new entity, the ID might not exist before calling `save`.

Example creating and updating a Movie:

~~~java
Movie movie = movieRepository.save(
    new Movie("The Graph Journey", 2025, "Adventure")
);

movie.changeGenre("Science Fiction");

Movie updated = movieRepository.save(movie);
~~~

`save` handles both creation and updates. Newness detection depends on ID generation and newness metadata such as `@Version`. Do not manually assign values to auto-generated IDs or versions.

Example deleting by ID:

~~~java
if (movieRepository.existsById(movieId)) {
    movieRepository.deleteById(movieId);
}
~~~

In a real application, deletions must follow business policy. If an entity has relationships, decide beforehand which links to keep, detach, or handle alongside the delete. Do not use `deleteAll()` in normal business flows; it is better suited to tests or strictly controlled administrative tasks.

## 5. Understanding Derived Query Naming Structure

A derived query typically has two parts:

~~~text
find...By + property conditions
└── subject   └── predicate
~~~

Example:

`findByTitleContainingIgnoreCase(String title)`

- `find` indicates a read query.
- `By` marks the start of the criteria section.
- `Title` is a property of Movie.
- `Containing` requests substring matching.
- `IgnoreCase` requests case-insensitive comparison for compatible properties.

Another example:

~~~java
List<Movie> findByGenreAndReleaseYearGreaterThan(
    String genre,
    Integer year
);
~~~

Conditions are combined with `AND`. Parameter order must match the property order in the method name.

Commonly used keywords:

| Category | Keywords | Meaning |
|---|---|---|
| Combination | `And`, `Or` | Combine criteria |
| Comparison | `GreaterThan`, `LessThan`, `Between` | Compare numbers, dates, or compatible types |
| String | `Containing`, `StartingWith`, `EndingWith` | Match substring, prefix, or suffix |
| Collection | `In`, `NotIn` | Match against a set of values |
| Null | `IsNull`, `IsNotNull` | Check for null |
| Boolean | `True`, `False` | Check boolean values |
| Case sensitivity | `IgnoreCase`, `AllIgnoreCase` | Adjust string comparison |
| Static sorting | `OrderByPropertyAsc`, `OrderByPropertyDesc` | Sort by property |
| Limiting | `First`, `Top` | Limit result count |

Not every generic Spring Data keyword makes sense for every property type or datastore. Check the keyword reference for your SDN version and actual data types.

## 6. Derived Queries Across Relationships

This is the key graph-specific part of the capstone.

The method:

~~~java
List<Movie> findByLikedByPersonName(String name);
~~~

is resolved to the property path:

~~~text
Movie.likedBy.person.name
~~~

Where:

- `likedBy` is the relationship field on Movie.
- `person` is the `@TargetNode` field in the `Like` class.
- `name` is the property on Person.

The application can call:

~~~java
List<Movie> moviesLikedByMina =
    movieRepository.findByLikedByPersonName("Mina");
~~~

You do not need to write manual Cypher for this condition. SDN uses mapping metadata to traverse the relationships declared in the domain model.

Conceptually, you can think of the equivalent Cypher query as:

~~~cypher
MATCH (person:Person)-[:LIKES]->(movie:Movie)
WHERE person.name = $name
RETURN movie
~~~

This is a conceptual diagram to understand the query path; the actual Cypher generated by SDN adds the projection clauses needed to map entities and relationship properties.

If a method returns root entities that could match multiple relationship paths, consider the `Distinct` modifier when business logic requires deduplicating results:

~~~java
List<Movie> findDistinctByLikedByPersonName(String name);
~~~

Add `Distinct` only when those semantics are genuinely needed, and verify the query against a test database.

## 7. Derived Queries with Multiple Conditions, Limits, and Sorting

The methods below illustrate querying by node properties:

~~~java
List<Movie> findByTitleContainingIgnoreCase(String title);

List<Movie> findByReleaseYearBetween(
    Integer fromYear,
    Integer toYear
);

long countByGenre(String genre);

List<Movie> findTop5ByGenreOrderByReleaseYearDesc(String genre);
~~~

How to invoke them:

~~~java
List<Movie> scienceFiction =
    movieRepository.findByTitleContainingIgnoreCase("graph");

List<Movie> moviesFromPeriod =
    movieRepository.findByReleaseYearBetween(2020, 2026);

long adventureCount =
    movieRepository.countByGenre("Adventure");

List<Movie> latestFive =
    movieRepository.findTop5ByGenreOrderByReleaseYearDesc("Adventure");
~~~

Method names should reflect a readable condition. If a name grows too long or contains many conditional branches, consider a query declared with `@Query` instead of cramming all logic into the method name.

### Pagination with Pageable and Slice

`Pageable` lets you pass page number, page size, and dynamic sorting:

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

var pageable = PageRequest.of(
    0,
    20,
    Sort.by("releaseYear").descending()
);

Slice<Movie> firstSlice =
    movieRepository.findByGenre("Adventure", pageable);
~~~

`Slice` indicates whether a next page exists without calculating total pages. If the business case needs total records and total pages, you can return `Page<Movie>`:

Add the following method to `MovieRepository` (the repository already imports `Page`):

~~~java
Page<Movie> findPageByGenre(String genre, Pageable pageable);
~~~

`Page` usually requires an extra count query to compute total results. For large datasets, counting can be expensive. If the UI only needs a "Load more" button, `Slice` is usually a better fit.

Offset pagination can also degrade when offsets become very large because the database must process preceding results before reaching the requested slice. For large datasets, consider scrolling or keyset pagination strategies suited to your API and Spring Data version.

## 8. Special Method Names and Property Path Errors

Some methods inherited from repositories are reserved methods. For example, `findById(id)` always searches by the property annotated with `@Id`, regardless of what that identifier field is actually named.

Suppose an entity has:

~~~java
@Id
private String movieKey;

private String id;
~~~

The method:

~~~java
Optional<Movie> findById(String id);
~~~

still targets `movieKey` because it is a reserved repository method. If you want to search by the regular property named `id`, use a descriptive token to avoid the collision:

~~~java
Optional<Movie> findMovieById(String id);
~~~

### Ambiguous Property Paths

Suppose a class has both a direct `addressZip` property and an `address.zipCode` nested object. A method named `findByAddressZipCode` could be misinterpreted by the parser as targeting a direct property.

You can use an underscore to mark path boundaries explicitly:

~~~java
List<Person> findByAddress_ZipCode(String zipCode);
~~~

The underscore serves as a path delimiter. Therefore, follow standard Java camelCase naming for properties and reserve underscores for disambiguating derived query paths.

### Invalid Property Names

If an entity lacks a property referenced by a method, the repository can fail when Spring initializes the application context. Cross-check every segment of the method name against fields on the entity, relationship properties class, and target node.

## 9. When to Switch to @Query or Neo4jClient?

Derived queries suit conditions on properties and modeled relationship paths. They are not the right tool for every graph query.

| Need | Approach |
|---|---|
| Filtering by a few properties | Derived query |
| Combining simple criteria and sorting | Derived query |
| Querying across mapped relationships | Derived query with property path |
| Custom graph patterns or variable-length paths | `@Query` or `Neo4jClient` |
| Aggregations, projections, or multi-step Cypher | `@Query` or `Neo4jClient` |
| Procedures, dynamic query structures, or custom record mapping | `Neo4jClient` |
| Queries hard to read as method names | `@Query` |

Example custom query written directly in the repository:

Add the following method to §MovieRepository§ and import §Query§ and §Param§ from Spring Data Neo4j/Spring Data Commons:

~~~java
@Query("""
    MATCH (person:Person)-[:LIKES]->(movie:Movie)
    WHERE person.email = $email
RETURN DISTINCT movie
    """)
List<Movie> findMoviesLikedByEmail(@Param("email") String email);
~~~

When using `@Query`, always bind values via named parameters. Never concatenate raw user input into Cypher strings.

## 10. Organizing CRUD and Derived Queries in Services

Repositories should stay focused on persistence. Services orchestrate business logic, enforce invariants, and define transaction boundaries.

Example service:

~~~java
import java.time.Clock;
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class MovieCatalogService {

    private final MovieRepository movies;
    private final PersonRepository people;
    private final Clock clock;

    public MovieCatalogService(
            MovieRepository movies,
            PersonRepository people,
            Clock clock
    ) {
        this.movies = movies;
        this.people = people;
        this.clock = clock;
    }

    @Transactional
    public Movie createMovie(
            String title,
            Integer releaseYear,
            String genre
    ) {
        return movies.save(
            new Movie(title, releaseYear, genre)
        );
    }

    @Transactional(readOnly = true)
    public Movie getMovie(String movieId) {
        return movies.findById(movieId)
            .orElseThrow(() ->
                new MovieNotFoundException(movieId)
            );
    }

    @Transactional
    public Movie changeGenre(String movieId, String genre) {
        Movie movie = movies.findById(movieId)
            .orElseThrow(() ->
                new MovieNotFoundException(movieId)
            );

        movie.changeGenre(genre);
        return movies.save(movie);
    }

    @Transactional
    public Movie likeMovie(String movieId, String personId) {
        Movie movie = movies.findById(movieId)
            .orElseThrow(() ->
                new MovieNotFoundException(movieId)
            );

        Person person = people.findById(personId)
            .orElseThrow(() ->
                new PersonNotFoundException(personId)
            );

        movie.addLike(person, clock.instant());

        return movies.save(movie);
    }

    @Transactional(readOnly = true)
    public List<Movie> findMoviesLikedBy(String personName) {
        return movies.findByLikedByPersonName(personName);
    }

    @Transactional
    public void deleteMovie(String movieId) {
        Movie movie = movies.findById(movieId)
            .orElseThrow(() ->
                new MovieNotFoundException(movieId)
            );

        movies.delete(movie);
    }
}
~~~

Domain exceptions:

~~~java
public class MovieNotFoundException extends RuntimeException {

    public MovieNotFoundException(String movieId) {
        super("Movie not found: " + movieId);
    }
}
~~~

~~~java
public class PersonNotFoundException extends RuntimeException {

    public PersonNotFoundException(String personId) {
        super("Person not found: " + personId);
    }
}
~~~

Configuring the `Clock` bean in the application:

~~~java
import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TimeConfiguration {

    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
~~~

Key takeaways:

- The service loads both Movie and Person within the same business operation.
- If either node does not exist, the service stops with a domain exception.
- Relationship changes are applied to the Movie aggregate, which is then saved.
- `@Transactional` ensures multiple repository calls within one service method share the same transaction.
- `readOnly = true` makes the intent of read flows explicit.
- Using `Clock` makes testing `likedAt` timestamps deterministic.

When multiple repository calls must be consistent, place the transaction boundary on the coordinating service method. Do not rely on individual repository methods forming a shared transaction on their own.

## 11. Caveats When Saving Aggregates with Relationships

SDN persists an entity together with the entities and relationships declared in the object graph it manages. Therefore, clearly establish which root entity owns each relationship.

In this capstone:

- `Movie` owns the `likedBy` field.
- `Like` holds relationship metadata.
- `Person` is the target node of the relationship.
- Adding a Like is performed through Movie, followed by `movieRepository.save(movie)`.

Avoid loading a partial graph, mutating an incomplete relationship collection, and saving it back unless you fully understand the impact on mapped relationships. An incomplete object graph can cause unintended relationship changes. Define aggregate boundaries clearly, verify data after saving, and write integration tests for adding, updating, and removing relationships.

The duplicate-like guard inside `Movie.addLike` is an in-memory domain check. Under concurrent requests, two transactions could both pass that check before either saves. If uniqueness of the link must be strictly enforced, design an idempotent database operation with Cypher `MERGE` or model the link as a node with a business key and uniqueness constraint.

## 12. Testing Repositories with Neo4j

Unit tests can verify `addLike` logic or enum parsing. However, proving that SDN creates the right nodes, relationship types, directions, and properties requires integration tests against Neo4j.

Example repository test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;

@DataNeo4jTest
class MovieRepositoryIntegrationTest {

    @Autowired
    private PersonRepository people;

    @Autowired
    private MovieRepository movies;

    @Test
    void findsMoviesThroughLikedByRelationship() {
        Person person = people.save(
            new Person("Mina", "mina@example.test")
        );

        Movie movie = new Movie(
            "The Graph Journey",
            2025,
            "Adventure"
        );

        movie.addLike(
            person,
            Instant.parse("2026-01-10T09:00:00Z")
        );

        movies.save(movie);

        var result = movies.findByLikedByPersonName("Mina");

        assertThat(result)
            .extracting(Movie::getTitle)
            .contains("The Graph Journey");
    }

    @Test
    void supportsCrudLifecycle() {
        Movie saved = movies.save(
            new Movie("Temporary Film", 2024, "Drama")
        );

        assertThat(saved.getId()).isNotBlank();
        assertThat(movies.existsById(saved.getId())).isTrue();

        Movie loaded = movies.findById(saved.getId()).orElseThrow();
        assertThat(loaded.getTitle()).isEqualTo("Temporary Film");

        movies.deleteById(saved.getId());

        assertThat(movies.existsById(saved.getId())).isFalse();
    }
}
~~~

`@DataNeo4jTest` configures the Spring Data Neo4j test slice. It does not spin up a Neo4j server on its own. Provide a suitable test connection, such as Neo4j Test Harness or Testcontainers with a compatible Neo4j version.

The integration test suite should verify:

1. Saving a new Person and confirming the ID is generated.
2. Saving a new Movie and reading it back by ID.
3. Updating a Movie property and reading it back to confirm the change.
4. Creating a LIKES relationship along with its likedAt property.
5. Querying Movies via the likedBy → person → name path.
6. Confirming derived queries accurately filter by genre, release year, and title.
7. Confirming Movie deletion follows the application's relationship policy.
8. Verifying two consecutive update saves handle version numbers as expected.

Tests should use isolated data and clean database state between runs so earlier tests never affect subsequent ones.

## 13. Diagnosing Common Errors

| Symptom | Possible cause | Fix |
|---|---|---|
| Application context fails to start | Property name in derived query does not exist | Match method name against the domain model |
| `findById` returns unexpected results | Reserved method always targets the `@Id` field | Use a descriptive name like `findMovieById` to search a regular property named `id` |
| Derived query across relationship returns nothing | Wrong path name, relationship type, or direction | Check the relationship field and actual graph structure |
| Same Movie returned multiple times | Multiple relationship paths match the condition | Consider `Distinct` and verify query semantics |
| Movie saved without LIKES | Person was not saved or relationship wasn't added to aggregate root | Save Person, add Like to Movie, then save Movie |
| likedAt property disappears after update | Relationship identity not mapped or object graph missing metadata | Check `@RelationshipId` and `@TargetNode` |
| Property changes are not persisted | Mutated object without calling save in write flow | Call repository.save with the aggregate root |
| Optimistic locking failure | Stale version due to another transaction updating the entity | Reload the latest entity and handle the conflict |
| Page loads slowly | Using Page when total count isn't needed or offset is huge | Consider Slice/scrolling and inspect the query plan |
| Derived query is too long and unreadable | Method expresses too many conditions or complex graph patterns | Switch to `@Query` or `Neo4jClient` |

## 14. Capstone Completion Exercises

Complete the catalog according to these requirements:

1. Create Person and Movie with UUID-generated IDs.
2. Create relationship properties Like with likedAt and target node Person.
3. Declare two repositories extending Neo4jRepository.
4. Add CRUD operations for Person and Movie.
5. Add a derived query finding Person by email case-insensitively.
6. Add a derived query finding Movie by title containing a keyword.
7. Add a derived query finding Movie within a release year range.
8. Add a derived query finding Movie via the likedBy → person → name relationship.
9. Add a count query by genre.
10. Add a top 5 query by genre ordered by release year descending.
11. Add a paginated query with Slice and Pageable.
12. Write a service to create Movies, change genre, like Movies, and delete Movies.
13. Place transactions on use cases requiring multiple repository operations.
14. Write integration tests for CRUD and derived queries across relationships.
15. Inspect the graph with Cypher to verify nodes, relationship types, directions, and likedAt.
16. Attempt concurrent updates to a Movie from two transactions to observe optimistic locking.

Cypher to inspect the graph after running:

~~~cypher
MATCH (person:Person)-[like:LIKES]->(movie:Movie)
RETURN person.name AS person,
       movie.title AS movie,
       like.likedAt AS likedAt
ORDER BY likedAt DESC
~~~

Self-check questions:

- What information do the repository generic type arguments specify?
- What is the difference between `findById` and a derived query `findBy...`?
- Which properties does `findByLikedByPersonName` traverse?
- Why does a relationship properties class need `@RelationshipId` and `@TargetNode`?
- When should you return `Slice` instead of `Page`?
- Why should the entity returned by `save` be used afterward?
- When should `@Transactional` be placed on a service?
- Why is checking duplicate relationships in Java insufficient for concurrent requests?
- When should you switch from derived queries to `@Query` or `Neo4jClient`?
- What must integration tests verify that unit tests cannot?

## Conclusion

Spring Data Neo4j provides CRUD repositories and method-name query derivation. With a clearly declared graph model, repositories can match nodes by direct properties or across multiple relationship hops. In this capstone, `MovieRepository.findByLikedByPersonName` queries Movies through the `Like` relationship properties and target node `Person` without writing Cypher manually.

Let repositories handle data access, services coordinate business logic and transactions, and the domain model express relationships and invariants. Test CRUD, derived queries, and relationship mapping against Neo4j to verify the full save and read lifecycle works properly.

## References

- [Spring Data Neo4j: FAQ — derived queries across relationships and repository usage](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j: Defining Query Methods](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-methods-details.html)
- [Spring Data Neo4j: Repository query keywords](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-keywords-reference.html)
- [Spring Data Neo4j: Metadata-based Mapping — relationships and relationship properties](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j: Neo4jRepository API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/Neo4jRepository.html)
- [Spring Boot: Testing Spring Boot applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
