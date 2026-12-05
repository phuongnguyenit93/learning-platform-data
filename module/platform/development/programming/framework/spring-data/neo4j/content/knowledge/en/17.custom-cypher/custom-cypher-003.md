# Returning Entities, Scalars, or DTOs Based on Query Goals

With Spring Data Neo4j (SDN), a custom Cypher query can return a node to be mapped into an entity, a single value such as a number or string, or a compact data structure for screens and APIs. The repository method's return type should accurately reflect the data the use case needs.

If you only need to count connections, returning an integer is clearer and lighter than loading all related nodes. If you need to display a few fields, a projection or DTO avoids pulling an entire entity graph into the presentation layer. If the business logic needs to work with modeled entities and relationships, return the node along with the portion of the graph needed for mapping.

## 1. Three Common Result Types

| Result Type | Cypher Example | Common Java Types | When Appropriate |
| --- | --- | --- | --- |
| Entity | `RETURN p` | `Person`, `Optional<Person>`, `List<Person>` | Need to work with nodes via the domain model |
| Scalar | `RETURN count(p) AS total` | `Long`, `Boolean`, `String`, `List<String>` | Only need a single value or a simple column |
| Projection/DTO | `RETURN p.id AS id, p.name AS name` | Interface projection or DTO | Need a specific set of fields for the use case |

No single return type is always best. Start from the business question: does the caller need to modify the entity, display a few fields, or simply get a computed result? The answer determines both the Cypher `RETURN` clause and the Java type on the repository.

## 2. Returning an Entity When the Domain Model Is Needed

Suppose the `Person` entity is mapped from a node labeled `Person`:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {
    @Id
    private String id;

    private String name;

    private String status;

    // Constructors, getters, and setters omitted.
}
~~~

When reading a node by ID with custom Cypher, the repository can return the entity:

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {id: $personId})
        RETURN p
        """)
    Optional<Person> findPersonGraphById(@Param("personId") String personId);
}
~~~

`RETURN p` returns the `Person` node so SDN maps the properties declared by the entity. `Optional<Person>` is appropriate when the query is expected to return at most one node; if multiple results are possible, use `List<Person>` or an appropriate collection type.

If the entity has `@Relationship` fields and the use case needs those relationships, the query must provide the graph data required by the mapper. For example, to fetch a person along with related teams, the query needs to return the corresponding nodes and relationships instead of returning only `p`:

~~~cypher
MATCH (p:Person {id: $personId})-[r:MEMBER_OF]->(team:Team)
RETURN p, r, team
~~~

The returned graph shape must be compatible with the entity mapping and the SDN version in use. With multi-branch relationships, verify the actual results and avoid returning nodes or relationships outside the required domain scope. If the caller only needs team names, a projection is usually more appropriate than assembling the entire graph.

## 3. Returning Scalars for Simple Results

A scalar is a single value such as a count, string, boolean, or timestamp. For example, counting active people:

~~~java
@Query("""
    MATCH (p:Person {status: $status})
    RETURN count(p) AS total
    """)
Long countByStatus(@Param("status") String status);
~~~

`count(p)` produces one result row with a numeric value. The Neo4j Driver represents Cypher integers as 64-bit integers, so `Long` is a suitable choice for potentially large counts. If the business logic requires a value that is always present, you can use the corresponding primitive type, though wrapper types help express the possibility of `null` when a query returns no rows.

A query can return a boolean to check existence:

~~~java
@Query("""
    MATCH (p:Person {id: $personId})
    RETURN count(p) > 0 AS found
    """)
Boolean existsPerson(@Param("personId") String personId);
~~~

Or return a single-column list:

~~~java
@Query("""
    MATCH (p:Person {status: $status})
    RETURN p.name AS name
    ORDER BY name
    """)
List<String> findNamesByStatus(@Param("status") String status);
~~~

When a query returns only a single scalar column, choose the Java type corresponding to the Cypher type. Do not declare `Person` as the return type if Cypher only returns `p.name`; the mapper cannot build a complete entity from a name string.

## 4. Returning Interface Projections When Only Part of the Data Is Needed

Projections let you define a read contract consisting only of the fields a use case needs. For example, a directory page that only displays ID and name:

~~~java
public interface PersonSummary {
    String getId();
    String getName();
}
~~~

The repository returns the projection by setting aliases in Cypher that match the property/getter names:

~~~java
@Query("""
    MATCH (p:Person {status: $status})
    RETURN p.id AS id,
           p.name AS name
    ORDER BY name
    """)
List<PersonSummary> findSummariesByStatus(@Param("status") String status);
~~~

The alias `id` matches `getId()` and the alias `name` matches `getName()`. Explicit aliasing makes the contract between the query and Java easy to read and avoids depending on Cypher's default expression names.

Computed fields can be added to a projection. For instance, a profile page needs the name and follower count:

~~~java
public interface PersonProfileView {
    String getId();
    String getName();
    Long getFollowerCount();
}
~~~

~~~java
@Query("""
    MATCH (p:Person {id: $personId})
    OPTIONAL MATCH (p)<-[:FOLLOWS]-(follower:Person)
    RETURN p.id AS id,
           p.name AS name,
           count(DISTINCT follower) AS followerCount
    """)
Optional<PersonProfileView> findProfile(@Param("personId") String personId);
~~~

`OPTIONAL MATCH` preserves the matched person even when they have no followers yet. When there are no followers, `count(DISTINCT follower)` returns 0. The result contains only the three requested fields instead of loading the follower list or the entire entity graph.

## 5. Using a DTO Class or Record

Interface projections fit many fixed read queries. If the application wants to return a concrete data type that it manages directly, you can use a DTO class or Java record. For dynamic Cypher results or when you need explicit control over type conversion, `Neo4jClient` lets you map each column into a DTO:

~~~java
public record PersonProfileDto(
    String id,
    String name,
    Long followerCount
) {}
~~~

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jClient;

public class PersonReadService {
    private final Neo4jClient neo4jClient;

    public PersonReadService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Optional<PersonProfileDto> findProfile(String personId) {
        return neo4jClient.query("""
                MATCH (p:Person {id: $personId})
                OPTIONAL MATCH (p)<-[:FOLLOWS]-(follower:Person)
                RETURN p.id AS id,
                       p.name AS name,
                       count(DISTINCT follower) AS followerCount
                """)
            .bind(personId).to("personId")
            .fetchAs(PersonProfileDto.class)
            .mappedBy((typeSystem, record) -> new PersonProfileDto(
                record.get("id").asString(),
                record.get("name").asString(),
                record.get("followerCount").asLong()
            ))
            .one();
    }
}
~~~

Here, `mappedBy` converts values from the Neo4j Driver record into constructor arguments of the Java record. This clarifies data types and conversion rules, and is especially useful when results contain nullable values or specialized types. Check for `null` values before calling methods such as `asString()` or `asLong()` if the query does not guarantee a field always has a value.

## 6. Choosing the Right Result Cardinality

The return type also expresses expectations about how many rows the query produces:

| Java Type | Intended Usage |
| --- | --- |
| `Person` | One entity, when the query guarantees a single matching result |
| `Optional<Person>` | Zero or one entity |
| `List<Person>` | Zero or many entities |
| `Long`, `Boolean`, `String` | One scalar value |
| `List<String>` | Multiple scalar values of the same type |
| `Optional<PersonSummary>` | Zero or one projection |
| `List<PersonSummary>` | Multiple projections |

If a query can return multiple rows but the method declares a single-result type, fix the query to restrict to one result or change the return type. Do not use `LIMIT 1` merely to hide insufficiently precise filter conditions; if multiple nodes can match, define the selection rule using `ORDER BY` and business criteria.

With aggregates like `count`, a query normally returns one row even when no nodes match. With regular node-finding queries, no matches can produce `Optional.empty()` or an empty collection depending on the return type.

## 7. Avoiding Over-Fetching Data

A common mistake is returning an entity graph when an API only needs a few fields. For instance, a list screen only needs ID and name, yet the repository returns `List<Person>` with large relationships. That can increase data read volume, object mapping overhead, and API payload size.

Follow these rules:

1. If you need to update an entity or apply domain behavior, return the entity and load the required relationships.
2. If you only need counts, aggregate in Cypher and return a scalar.
3. If you need a few fixed fields, return an interface projection or DTO.
4. If the result has a dynamic structure, use `Neo4jClient` and map records explicitly.
5. Only return the necessary nodes, relationships, and properties in the `RETURN` clause.

Avoid `RETURN *` in queries serving APIs. It ties the result contract to every variable currently present in `MATCH`, easily causes excess data, and makes mapping hard to control as queries grow.

## 8. Checking Aliases and Data Types

When a query returns a DTO or projection, aliases and data types must match the Java contract. For example:

| Cypher | Common Java Type |
| --- | --- |
| `p.id` as string | `String` |
| `p.age` as integer | `Long` or an appropriate numeric type after conversion |
| `count(p)` | `Long` |
| `p.active` | `Boolean` |
| `collect(p.name)` | `List<String>` |

If an alias is renamed from `followerCount` to `followers`, a projection with getter `getFollowerCount()` will no longer match. Treat aliases as part of the repository method contract and update tests when they change.

For dates/times, decimals, lists, and nullable values, select the corresponding Java type and verify conversions for the Neo4j Driver/SDN version in use. Do not cast arbitrarily just to make the code compile.

## 9. Testing Queries and Return Types

Every `@Query` method should have integration tests against Neo4j or a compatible test environment. Basic test cases include:

- Exactly one matching node exists and is mapped to the entity.
- No matching node exists and `Optional` or the collection properly represents an empty result.
- Scalar queries return the expected type and value, including when no nodes match.
- Projections/DTOs receive the expected aliases and data types.
- Queries returning multiple rows are not mistakenly declared as single-result methods.
- Required relationships are present in the returned graph when the method needs relationship mapping.

An example test can verify the total number of people by status:

~~~java
assertThat(personRepository.countByStatus("ACTIVE")).isEqualTo(3L);
~~~

Also verify that projections contain only the expected fields and do not trigger unnecessary relationship loading. Testing queries is the way to catch alias mismatches, return type bugs, and result shape changes early.

## 10. Self-Check Exercises

1. When should a repository method return `Person` instead of `PersonSummary`?
2. Why does the query `RETURN count(p) AS total` fit the `Long` return type?
3. How should aliases in Cypher correspond to a Java projection?
4. When should you use `Neo4jClient.fetchAs(...).mappedBy(...)` to build a DTO?
5. Why might `RETURN p` be insufficient if the use case needs related relationships mapped?
6. What issues can occur if a method returns a single entity while the query actually produces multiple rows?

Upon completing this lesson, you should be able to select entities, scalars, or DTOs/projections based on query goals, and design consistent `RETURN` clauses, aliases, and Java types. This forms the foundation for writing clear, data-efficient, and testable custom Cypher in Spring Data Neo4j.
