# Declaring @Query from the Modern Spring Data Neo4j Package

## Objectives

After this lesson, you can:

- Identify the correct package of the @Query annotation in modern Spring Data Neo4j (SDN).
- Declare custom Cypher queries on repository methods.
- Pass parameters using the $name syntax and @Param.
- Choose the appropriate return type: domain entity, projection, or DTO.
- Return relationship data in a format that SDN can map accurately.
- Declare pagination, use SpEL for query structure, and avoid common pitfalls.

## 1. What is @Query Used For?

Spring Data Neo4j supports derived queries, meaning queries generated from repository method names. This approach is convenient for common search conditions. When you need to describe exact graph paths, combine multiple relationships, use Cypher functions, or return aggregated data, you can write queries directly in Cypher via the @Query annotation.

In modern SDN, this annotation resides in the package:

~~~java
import org.springframework.data.neo4j.repository.query.Query;
~~~

A repository often uses both Neo4jRepository and @Query:

~~~java
import java.util.List;
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface MovieRepository extends Neo4jRepository<Movie, String> {

    @Query("""
        MATCH (m:Movie {title: $title})
        RETURN m
        """)
    Optional<Movie> findOneByTitleWithCypher(@Param("title") String title);

    @Query("""
        MATCH (m:Movie)
        RETURN m
        ORDER BY m.title
        """)
    List<Movie> findAllWithCypher();
}
~~~

@Query is placed on a repository method. The string inside the annotation is the Cypher statement sent to Neo4j. SDN uses the method's return type together with domain metadata to map records into Java objects.

Do not confuse the modern import with older examples from Spring Data Neo4j documentation based on Neo4j-OGM or with the @Query annotation from another Spring Data module. Use the exact package from the SDN dependency that the project is using.

## 2. Writing Cypher Inside the Annotation

You can pass a query using a regular string:

~~~java
@Query("MATCH (p:Person) RETURN p")
List<Person> findAllPeople();
~~~

For longer queries, Java text blocks help keep Cypher formatting more readable:

~~~java
@Query("""
    MATCH (p:Person)
    WHERE p.fullName CONTAINS $keyword
    RETURN p
    ORDER BY p.fullName
    """)
List<Person> searchByName(@Param("keyword") String keyword);
~~~

A text block is just Java syntax for writing multiline strings. At runtime, SDN still sends a single Cypher statement to the database.

Keep the query clear enough so readers can immediately identify:

- The root node that the repository needs to return.
- The relationships being traversed and their traversal directions.
- The filter conditions.
- The variables returned in RETURN.
- How results are grouped if there are multiple relationship branches.

A custom query is not automatically rewritten to match Java field names. Labels, relationship types, and properties in Cypher must match the Neo4j data model.

## 3. Passing Parameters with $name and @Param

Cypher parameters use the $parameterName syntax, similar to running queries in Neo4j Browser or Cypher Shell:

~~~java
@Query("""
    MATCH (p:Person {personId: $personId})
    RETURN p
    """)
Optional<Person> findPerson(@Param("personId") String id);
~~~

@Param("personId") binds the Java parameter id to the Cypher parameter $personId. The name inside @Param must match the name referenced in the query.

You can omit @Param if the project is compiled with the option to preserve parameter names (-parameters) so that Spring can read Java parameter names:

~~~java
@Query("""
    MATCH (p:Person {personId: $personId})
    RETURN p
    """)
Optional<Person> findPerson(String personId);
~~~

Spring Boot's Maven and Gradle plugins typically configure this option. However, using @Param explicitly makes the method easier to understand and independent of compilation settings.

SDN also supports positional parameter references such as $0, though meaningful names are usually easier to maintain:

~~~java
@Query("""
    MATCH (m:Movie)
    WHERE m.released >= $0
    RETURN m
    """)
List<Movie> findReleasedSince(int year);
~~~

### Do Not Concatenate Input Data into Cypher

Do not build queries by concatenating user-supplied values as strings:

~~~java
// Avoid: concatenating input data directly into the query string.
String query = "MATCH (p:Person {fullName: '" + name + "'}) RETURN p";
~~~

This approach can break query syntax when data contains quotes and opens up the risk of Cypher injection.

Use parameters instead:

~~~java
@Query("""
    MATCH (p:Person {fullName: $name})
    RETURN p
    """)
List<Person> findByFullName(@Param("name") String name);
~~~

Parameters are suitable for property values, numbers, dates, and lists of values. In Cypher, label names and relationship types are structural parts of the query and cannot be replaced with regular value parameters. The next section explains how to handle that case.

## 4. When Dynamic Labels or Relationship Types Are Needed

Suppose you want to find nodes by a label determined by configuration. You cannot write MATCH (n:$label) and expect Cypher to treat $label as a dynamic label. Cypher parameters only represent values.

SDN provides SpEL and the literal extension for structural positions where Cypher does not accept parameters:

~~~java
@Query("""
    MATCH (n:`:#{literal(#label)}`)
    RETURN n
    """)
List<Person> findByDynamicLabel(@Param("label") String label);
~~~

literal(#label) inserts the value as a Cypher literal. A similar idea can be applied when dynamic relationship types are needed.

Only allow labels or relationship types from a list controlled by the application. Do not treat arbitrary data from a request as a valid part of the query structure. In most cases, regular $name parameters remain the better choice.

### SpEL for Parameter Values

SpEL can produce parameter values inside :#{...} expressions:

~~~java
@Query("""
    MATCH (p:Person)
    WHERE p.fullName = :#{#firstName + ' ' + #lastName}
    RETURN p
    """)
Optional<Person> findByFullNameParts(
    @Param("firstName") String firstName,
    @Param("lastName") String lastName
);
~~~

The SpEL expression is evaluated in Spring, and the resulting value is passed into the query. Do not confuse SpEL's :#{...} with Cypher's $name parameter syntax. When dynamic expressions are unnecessary, use Cypher parameters directly to keep queries simpler.

## 5. Choosing the Return Type of a @Query Method

The return type determines how SDN processes each record. Ensure the RETURN clause corresponds to the Java type.

### Returning a Domain Entity

When you want to read a Movie, return the Movie node:

~~~java
@Query("""
    MATCH (m:Movie {title: $title})
    RETURN m
    """)
Optional<Movie> findMovie(@Param("title") String title);
~~~

For multiple nodes of the same type, you can return List<Movie> or an appropriate collection type. When a result may have no matching record, Optional<Movie> clearly expresses the not-found case.

Do not return only a single property such as m.title while declaring the return type as Movie. If you only need the title, return String or an appropriate projection.

### Returning a Projection or DTO

If an API needs a data shape different from the domain entity, you can use an interface projection or a DTO.

Example of an aggregated DTO:

~~~java
public record MovieSummary(
    String title,
    Long actorCount
) {
}
~~~

Repository:

~~~java
@Query("""
    MATCH (m:Movie {title: $title})
    OPTIONAL MATCH (m)<-[:ACTED_IN]-(p:Person)
    RETURN m.title AS title,
           count(p) AS actorCount
    """)
Optional<MovieSummary> findSummary(@Param("title") String title);
~~~

The alias names in RETURN such as title and actorCount must match the properties or accessors provided by the DTO. DTO projections are useful when a query returns aggregated data that the domain entity does not have, such as counts, ratings, or computed statuses.

Interface projections are suitable when you need a restricted view over properties and relationships already described in the domain model. Do not use a projection as a full domain entity to write data back if the projection only contains part of the graph.

### Returning a Single Scalar Value

If the query only needs a single number, you can return a scalar type:

~~~java
@Query("""
    MATCH (m:Movie)
    RETURN count(m)
    """)
long countMoviesWithCypher();
~~~

In this case, the query returns a numeric value rather than a node. Choose a Java type compatible with the data type returned by Neo4j.

## 6. Returning Entities with Relationships

When a query needs to hydrate a Movie along with its actors and ACTED_IN relationships, returning only the Movie node may not provide enough data for the relationships declared by the domain model.

Suppose the domain model looks like this:

~~~java
@Node("Movie")
public class Movie {

    @Id
    private String title;

    @Relationship(
        type = "ACTED_IN",
        direction = Relationship.Direction.INCOMING
    )
    private Set<ActingCredit> actors = new LinkedHashSet<>();
}

@RelationshipProperties
public class ActingCredit {

    @RelationshipId
    private Long id;

    private List<String> roles;

    @TargetNode
    private Person person;
}
~~~

The custom query should return the root node, the relationships, and the related nodes:

~~~java
@Query("""
    MATCH (m:Movie {title: $title})
    OPTIONAL MATCH (m)<-[r:ACTED_IN]-(p:Person)
    RETURN m, collect(r), collect(p)
    """)
Optional<Movie> findMovieWithActors(@Param("title") String title);
~~~

The collections are aggregated to produce a single record for the root Movie. SDN can use this record to attach each relationship and target node to the right entity.

### Avoiding Multiple Records for the Same Root

Suppose a Movie has 5 actors. The following query returns 5 records, each repeating the Movie node:

~~~cypher
MATCH (m:Movie {title: $title})
MATCH (m)<-[r:ACTED_IN]-(p:Person)
RETURN m, r, p
~~~

When SDN maps the result, Movie may appear repeatedly and relationships may not be gathered into a complete graph as expected.

For a root entity with multiple relationships, collect the relationships and target nodes:

~~~cypher
MATCH (m:Movie {title: $title})
OPTIONAL MATCH (m)<-[r:ACTED_IN]-(p:Person)
RETURN m, collect(r), collect(p)
~~~

If a query expands multiple independent branches, those branches can produce a Cartesian product. In that case, collect each branch before combining them, or use subqueries to preserve the proper record count. The key rule is that a root entity should be returned in a record containing sufficient data to hydrate the required relationships.

SDN operates record by record; the framework does not assume that multiple records repeating the same root should be merged into an arbitrary aggregate.

### Notes When Returning Paths

Cypher can return a named path. SDN supports certain ways of mapping a path into the entities along the path. However, if the goal is to hydrate a root entity together with its relationship branches, you must inspect the record structure and ensure all required nodes and relationships are returned.

For queries that construct a graph for a single root, the most controllable approach is usually returning the root node along with collections of nodes and relationships. Do not assume that a single path variable can replace every result structure needed by domain mapping.

## 7. Pagination with @Query

Derived queries can handle Pageable automatically. With custom queries, the Cypher statement must handle pagination parameters.

Example returning Page<Movie>:

~~~java
@Query(
    value = """
        MATCH (m:Movie)
        WHERE m.title CONTAINS $keyword
        RETURN m
        ORDER BY m.title
        SKIP $skip
        LIMIT $limit
        """,
    countQuery = """
        MATCH (m:Movie)
        WHERE m.title CONTAINS $keyword
        RETURN count(m)
        """
)
Page<Movie> findMoviePage(
    @Param("keyword") String keyword,
    Pageable pageable
);
~~~

Key points to remember:

- Custom queries need to use $skip and $limit to apply pagination.
- Page<T> requires a separate countQuery to compute the total number of elements.
- Slice<T> does not need to know the total number of pages, so it does not require a count query.
- Provide a stable ordering, such as ORDER BY m.title.
- With custom queries, do not rely on Sort inside Pageable to automatically alter the Cypher ordering; declare the required order in the query and pass an unsorted Pageable.

Without SKIP and LIMIT in the query, results may not follow pagination as the caller expects.

## 8. Queries Can Perform Data Writes

@Query can contain either read or write Cypher statements. For example, updating a Person's name and returning the updated node:

~~~java
@Query("""
    MATCH (p:Person {personId: $personId})
    SET p.fullName = $newName
    RETURN p
    """)
Optional<Person> rename(
    @Param("personId") String personId,
    @Param("newName") String newName
);
~~~

If a business operation consists of multiple steps that must succeed or roll back together, place the transaction boundary in the service layer:

~~~java
@Service
public class PersonService {

    private final PersonRepository people;

    public PersonService(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public Person rename(String id, String newName) {
        return people.rename(id, newName)
            .orElseThrow(() ->
                new IllegalArgumentException("Person not found")
            );
    }
}
~~~

Do not use a custom query that reads only part of the graph and then save that entity back as if it contained the full data. If the query did not return existing relationships, a subsequent write operation can lose or alter data that the query never loaded.

For data returned solely for screens or reports, prefer projections or DTOs. If you need to modify part of the graph, design the query and write operation so that the scope of updates is clearly defined.

## 9. When Should You Use @Query?

Use @Query when:

- Finder methods cannot clearly express the required Cypher paths or conditions.
- You need to call Cypher functions, subqueries, aggregations, or handle multiple branches.
- You need a projection/DTO with additional aggregated data.
- You need precise control over the returned records for SDN graph mapping.

If you only need simple property filtering, derived queries are usually more concise. If you need complex dynamic queries, varying query structures, or custom mapping, consider repository fragments, Neo4jClient, Neo4jTemplate, or Cypher-DSL instead of cramming all logic into a single long annotation string.

## 10. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Annotation not found on import | Using a package from older SDN examples or another Spring Data module | Use org.springframework.data.neo4j.repository.query.Query |
| Parameter cannot be bound | $parameter name does not match @Param | Match the names in the query and annotation |
| Query syntax error when data has quotes | Concatenating input strings directly into Cypher | Use $parameter |
| Cannot match dynamic label | Attempting to use $label as a Cypher label | Use the literal extension with allowlisted values |
| Returned entity is missing relationships | Query only returns root node or misses related relationships/nodes | Return the collections of relationships and nodes needed for hydration |
| Root entity is duplicated | One root produces multiple records due to multiple MATCH branches | Aggregate each branch with collect and check for Cartesian products |
| DTO has null values | RETURN aliases do not match DTO property names | Use exact aliases |
| Page has wrong total element count | Missing or incorrect countQuery | Create a count query with the same filter conditions |
| Page/Slice does not limit results | Custom query is missing $skip or $limit | Add both pagination parameters to Cypher |
| Data lost after saving an entity read from a custom query | Partially hydrated entity was used for writing as a full graph | Use projections/DTOs for reads or load the full scope needed for writes |

## 11. Practice: Creating a Repository Using @Query

Suppose the application manages Movie and Person. Create the repository:

~~~java
import java.util.List;
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface MovieRepository extends Neo4jRepository<Movie, String> {

    @Query("""
        MATCH (m:Movie {title: $title})
        RETURN m
        """)
    Optional<Movie> findMovie(@Param("title") String title);

    @Query("""
        MATCH (m:Movie)
        WHERE m.released >= $year
        RETURN m
        ORDER BY m.released DESC, m.title
        """)
    List<Movie> findReleasedAfter(@Param("year") int year);

    @Query("""
        MATCH (m:Movie {title: $title})
        OPTIONAL MATCH (m)<-[r:ACTED_IN]-(p:Person)
        RETURN m, collect(r), collect(p)
        """)
    Optional<Movie> findMovieWithActors(@Param("title") String title);
}
~~~

Try these exercises:

1. Call findMovie with an existing title and a non-existent title.
2. Call findReleasedAfter with different years.
3. Call findMovieWithActors and verify the actors collection is mapped properly.
4. Try replacing collect(r), collect(p) with r, p and observe the number of records returned when a movie has multiple actors.
5. Create a MovieSummary DTO with properties title and actorCount, then write a query returning aliases matching those two property names.
6. Try adding Pageable and countQuery for the movie list.

Queries can be tested directly in Neo4j Browser before placing them into the annotation:

~~~cypher
MATCH (m:Movie {title: $title})
OPTIONAL MATCH (m)<-[r:ACTED_IN]-(p:Person)
RETURN m, collect(r), collect(p)
~~~

Once the query runs properly on sample data, place the same Cypher statement into @Query and declare the corresponding parameters and return type.

## Conclusion

In modern Spring Data Neo4j, the @Query annotation is imported from org.springframework.data.neo4j.repository.query.Query and placed on repository methods to declare custom Cypher. Use $name for value parameters, @Param for explicit name binding, and choose a return type that matches the records produced by the query.

When returning entities with relationships, ensure the query provides all nodes and relationships needed for hydration, typically by collecting branches into one record per root. For DTOs, use aliases matching property names; for Page or Slice, declare pagination directly in Cypher. Use controlled SpEL literals for structural elements such as labels or relationship types, while binding data values as Cypher parameters.

## References

- [Spring Data Neo4j 8.2: Custom queries](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j: FAQ on Page, Slice, and custom queries](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j: Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
