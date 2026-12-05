# Paginating root nodes before expanding relationships

## Objectives

After this lesson, you will be able to:

- Explain why root nodes must be paginated before querying their relationships.
- Distinguish paginating over root nodes from paginating over rows produced after joining relationships.
- Write Cypher using WITH, ORDER BY, SKIP, and LIMIT to select a deterministic page of root nodes.
- Combine OPTIONAL MATCH and collect to map a root node together with its relationships into a single record.
- Configure Page or Slice in a Spring Data Neo4j repository.
- Write a countQuery that accurately counts root nodes and avoids duplicate counting from relationships.
- Recognize when to separately limit the number of relationships per root.

## 1. The problem: paginating a list with relationships

Suppose an application manages Person nodes. Each person can follow many others and work with many colleagues:

~~~text
(Person)-[:FOLLOWS]->(Person)
(Person)-[:WORKS_WITH]->(Person)
~~~

A list screen needs to display 20 Persons per page, where each Person includes their name and the list of people they follow.

A common approach is to MATCH Person, expand the FOLLOWS relationship, and place SKIP and LIMIT at the end. That approach ends up paginating rows after relationship expansion rather than paginating Persons.

Suppose the data is:

| Person | Number of followed people |
|---|---:|
| An | 4 |
| Binh | 1 |
| Chi | 3 |
| Dung | 2 |

If the query returns one row per Person-friend pair, four Persons generate ten rows. When limiting results to five rows, An can take up four rows and Binh takes one row. The first page only contains data for two Persons, even though the limit was set to five.

This is a business-level bug: the application wants five Persons, but the query is limiting to five relationship rows.

## 2. Distinguishing root nodes and relationship rows

In a graph query, a root node is the entity that the API intends to paginate. Relationships and nodes on the other end are expanded data belonging to the root.

For example, a Person has four FOLLOWS relationships. When expanding:

~~~cypher
MATCH (p:Person {personId: "p-1"})-[r:FOLLOWS]->(friend:Person)
RETURN p, r, friend
~~~

Neo4j returns four records, each containing the same node p along with a different relationship and friend.

If LIMIT 2 is applied to these records, the result contains only two relationships of Person p-1. It does not mean two root Persons were fetched.

Determine the pagination unit upfront:

- If the API returns a list of Persons, each page item must correspond to one root Person.
- If the API returns a list of relationships, each page item can correspond to one relationship.
- If the API returns a list of paths, the pagination unit is a path or path record per the query design.

This lesson focuses on the first case: paginating root nodes first, and only then fetching the relationships needed to display for each node.

## 3. Using WITH to paginate roots first

Cypher allows WITH to pass a result set into the next part of the query. ORDER BY, SKIP, and LIMIT placed on WITH sort and bound the root set before subsequent MATCH clauses execute.

Example fetching 20 active Persons:

~~~cypher
MATCH (p:Person)
WHERE p.active = true
WITH p
ORDER BY p.createdAt DESC, p.personId ASC
SKIP 0
LIMIT 20
OPTIONAL MATCH (p)-[r:FOLLOWS]->(friend:Person)
RETURN p, collect(DISTINCT r), collect(DISTINCT friend)
~~~

Execution flow:

1. MATCH finds matching Persons.
2. WITH p forwards those Persons to the next part.
3. ORDER BY establishes a deterministic order.
4. SKIP and LIMIT select exactly 20 root Persons.
5. OPTIONAL MATCH expands FOLLOWS for each selected Person.
6. collect aggregates relationships and target nodes into one record per Person.

Because pagination happens before OPTIONAL MATCH, the number of roots on the page is unaffected by whether each Person has one or many relationships.

### Why is a deterministic ORDER BY needed?

Without ORDER BY, Neo4j does not guarantee record order across executions. A node can appear on a previous page in one call and shift to another page in the next call.

Even when sorting by a property, if multiple nodes share the same value, the order between them remains underspecified. Add a unique property as a tie-breaker:

~~~cypher
WITH p
ORDER BY p.createdAt DESC, p.personId ASC
SKIP $skip
LIMIT $limit
~~~

In this example, createdAt determines the primary order and personId distinguishes nodes with the same creation timestamp.

Deterministic ordering makes pagination predictable. If data is continuously added or modified while users navigate pages, offset pagination can still shift results; the end of this lesson discusses keyset pagination further.

## 4. Why must OPTIONAL MATCH and collect come after pagination?

After root nodes have been selected, the query expands relationships:

~~~cypher
OPTIONAL MATCH (p)-[r:FOLLOWS]->(friend:Person)
RETURN p, collect(DISTINCT r), collect(DISTINCT friend)
~~~

OPTIONAL MATCH preserves a Person even if they do not follow anyone yet. Using a mandatory MATCH would drop Persons with no FOLLOWS relationships from the results.

collect aggregates multiple relationships and target nodes into collections. When no relationships exist, the resulting collections are empty rather than dropping the root node.

In custom queries mapped to SDN entities, returning the root node alongside collections of relationships and target nodes enables the framework to hydrate relationships declared in the domain model.

Example entity:

~~~java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private String fullName;
    private boolean active;
    private LocalDateTime createdAt;

    @Relationship(type = "FOLLOWS", direction = Relationship.Direction.OUTGOING)
    private Set<Person> follows = new LinkedHashSet<>();
}
~~~

The query returns one record per root Person with the FOLLOWS collection aggregated. If only p is returned, SDN may not receive the relationship data the screen needs from the custom query.

## 5. Repository with Page and countQuery

Spring Data Neo4j supports Page and Slice on repositories.

For derived finder methods, SDN handles Pageable for the query generated from the method name. For custom @Query, the Cypher statement must manually use the two pagination parameters $skip and $limit.

A derived finder can be declared concisely:

~~~java
Page<Person> findByActiveTrue(Pageable pageable);
~~~

With this method, SDN generates the query and applies Pageable. The application can pass Sort inside Pageable to choose ordering. When writing Cypher manually with @Query, put ORDER BY directly in the query and pass an unsorted Pageable; SDN does not automatically inject ordering from Pageable into custom queries.

Example repository returning Page<Person>:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    @Query(
        value = """
            MATCH (p:Person)
            WHERE p.active = $active
            WITH p
            ORDER BY p.createdAt DESC, p.personId ASC
            SKIP $skip
            LIMIT $limit
            OPTIONAL MATCH (p)-[r:FOLLOWS]->(friend:Person)
            RETURN p, collect(DISTINCT r), collect(DISTINCT friend)
            """,
        countQuery = """
            MATCH (p:Person)
            WHERE p.active = $active
            RETURN count(DISTINCT p)
            """
    )
    Page<Person> findActivePeopleWithFollows(
        @Param("active") boolean active,
        Pageable pageable
    );
}
~~~

Key points:

- $skip and $limit are bound by SDN from Pageable.
- The main query paginates root Persons inside WITH before expanding FOLLOWS.
- countQuery runs separately to compute the total number of root Persons matching the filter.
- countQuery does not need to expand relationships if filter criteria depend only on Person properties.
- countQuery must reflect the exact same root node set used by the main query.

When using Page, Spring needs total elements to compute totalElements and totalPages. Therefore, custom queries need a dedicated countQuery.

The rule of passing an unsorted Pageable also applies to custom queries returning Page. Let ORDER BY in Cypher determine the deterministic ordering of root nodes.

### Choosing Slice when total pages are not needed

Slice only needs to know whether a next page exists. It does not need the exact total element count, so no countQuery is required.

~~~java
@Query("""
    MATCH (p:Person)
    WHERE p.active = $active
    WITH p
    ORDER BY p.createdAt DESC, p.personId ASC
    SKIP $skip
    LIMIT $limit
    OPTIONAL MATCH (p)-[r:FOLLOWS]->(friend:Person)
    RETURN p, collect(DISTINCT r), collect(DISTINCT friend)
    """)
Slice<Person> findActivePeopleSlice(
    @Param("active") boolean active,
    Pageable pageable
);
~~~

For custom queries returning Slice:

- The query must include both $skip and $limit.
- A deterministic ORDER BY must be provided directly in Cypher.
- The passed Pageable should be unsorted; SDN does not use Pageable's Sort to modify custom queries.
- No countQuery is needed.

The unsorted Pageable rule applies here as well because the query already declares its own ORDER BY.

If you only need a slice of results without Page metadata, you can use List<T> with Pageable. However, List does not provide totalElements or next-page indicators like Page and Slice.

## 6. Filtering by relationships without multiplying roots

A common scenario is fetching only Persons belonging to a specific Group. If you MATCH across the relationship before paginating:

~~~cypher
MATCH (p:Person)-[:MEMBER_OF]->(g:Group {groupCode: $groupCode})
RETURN p
~~~

A Person may have multiple matching MEMBER_OF relationships, causing root p to appear multiple times. If you paginate over these rows, the same Person can occupy multiple positions.

There are two ways to handle this.

### Using EXISTS to filter roots

If you only need to check whether a Person has at least one matching relationship, EXISTS keeps results at the Person level:

~~~cypher
MATCH (p:Person)
WHERE p.active = true
  AND EXISTS {
      MATCH (p)-[:MEMBER_OF]->(:Group {groupCode: $groupCode})
  }
WITH p
ORDER BY p.createdAt DESC, p.personId ASC
SKIP $skip
LIMIT $limit
OPTIONAL MATCH (p)-[r:FOLLOWS]->(friend:Person)
RETURN p, collect(DISTINCT r), collect(DISTINCT friend)
~~~

Corresponding countQuery:

~~~cypher
MATCH (p:Person)
WHERE p.active = true
  AND EXISTS {
      MATCH (p)-[:MEMBER_OF]->(:Group {groupCode: $groupCode})
  }
RETURN count(p)
~~~

EXISTS only checks pattern existence. It does not duplicate Person based on the number of matching Group relationships.

### Using DISTINCT when relationship MATCH is needed

If data from Group is needed for filtering or sorting, use DISTINCT to reduce the result set to one root per Person before paginating:

~~~cypher
MATCH (p:Person)-[:MEMBER_OF]->(g:Group)
WHERE g.groupCode IN $groupCodes
WITH DISTINCT p
ORDER BY p.createdAt DESC, p.personId ASC
SKIP $skip
LIMIT $limit
OPTIONAL MATCH (p)-[r:FOLLOWS]->(friend:Person)
RETURN p, collect(DISTINCT r), collect(DISTINCT friend)
~~~

countQuery must count the same set of unique Persons:

~~~cypher
MATCH (p:Person)-[:MEMBER_OF]->(g:Group)
WHERE g.groupCode IN $groupCodes
RETURN count(DISTINCT p)
~~~

Ensure the predicates in countQuery match the predicates used to select roots in the main query. If one side filters differently, totalElements and data pages will be inconsistent.

## 7. Expanding multiple relationship branches after pagination

A Person may have both FOLLOWS and WORKS_WITH relationships. If two independent branches are MATCHed in the same query section, intermediate row counts can multiply.

For example, a Person has 4 followed people and 3 colleagues. Matching both branches can generate 12 rows for the same root. This duplicates data and complicates graph mapping.

Paginate roots first, then aggregate each branch separately using subqueries:

~~~cypher
MATCH (p:Person)
WHERE p.active = true
WITH p
ORDER BY p.createdAt DESC, p.personId ASC
SKIP $skip
LIMIT $limit

CALL {
    WITH p
    OPTIONAL MATCH (p)-[f:FOLLOWS]->(friend:Person)
    RETURN collect(DISTINCT f) AS followsRelationships,
           collect(DISTINCT friend) AS followedPeople
}

CALL {
    WITH p
    OPTIONAL MATCH (p)-[w:WORKS_WITH]->(colleague:Person)
    RETURN collect(DISTINCT w) AS workRelationships,
           collect(DISTINCT colleague) AS colleagues
}

RETURN p,
       followsRelationships,
       followedPeople,
       workRelationships,
       colleagues
~~~

Each subquery receives one Person already selected for the page. It collects the relationships and target nodes for its respective branch independently. The final result still has one record per root Person.

If using custom queries to hydrate entities, returned collections must match the relationships declared in the domain model. If the query only serves a UI view, a DTO projection may fit better than full entity hydration.

## 8. A complete example with Page<Person>

Domain model:

~~~java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private String fullName;
    private boolean active;
    private LocalDateTime createdAt;

    @Relationship(type = "FOLLOWS")
    private Set<Person> follows = new LinkedHashSet<>();

    @Relationship(type = "WORKS_WITH")
    private Set<Person> colleagues = new LinkedHashSet<>();

    // Constructor, getters, and setters omitted.
}
~~~

Repository:

~~~java
public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    @Query(
        value = """
            MATCH (p:Person)
            WHERE p.active = $active
            WITH p
            ORDER BY p.createdAt DESC, p.personId ASC
            SKIP $skip
            LIMIT $limit

            CALL {
                WITH p
                OPTIONAL MATCH (p)-[f:FOLLOWS]->(friend:Person)
                RETURN collect(DISTINCT f) AS followsRelationships,
                       collect(DISTINCT friend) AS followedPeople
            }

            CALL {
                WITH p
                OPTIONAL MATCH (p)-[w:WORKS_WITH]->(colleague:Person)
                RETURN collect(DISTINCT w) AS workRelationships,
                       collect(DISTINCT colleague) AS colleagues
            }

            RETURN p,
                   followsRelationships,
                   followedPeople,
                   workRelationships,
                   colleagues
            """,
        countQuery = """
            MATCH (p:Person)
            WHERE p.active = $active
            RETURN count(p)
            """
    )
    Page<Person> findActivePeopleWithNetwork(
        @Param("active") boolean active,
        Pageable pageable
    );
}
~~~

Service:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonDirectoryService {

    private final PersonRepository people;

    public PersonDirectoryService(PersonRepository people) {
        this.people = people;
    }

    @Transactional(readOnly = true)
    public Page<Person> findActivePeople(int page, int size) {
        Pageable pageable = PageRequest.of(page, size);
        return people.findActivePeopleWithNetwork(true, pageable);
    }
}
~~~

In this example, the query defines its own order so Pageable does not pass Sort. Each page has at most `size` root Persons; relationships are loaded after the roots have been chosen.

In real applications, cap the maximum `size` to prevent a single request from asking for thousands of roots along with all their relationships. Also consider the average and maximum number of relationships per root.

## 9. Verifying root and relationship counts

To verify that a query paginates properly at the root level, check three separate quantities:

1. Number of root nodes on the page.
2. Total number of relationships expanded for those roots.
3. Total number of matching roots across the entire database.

Example checking the first page:

~~~cypher
MATCH (p:Person)
WHERE p.active = true
WITH p
ORDER BY p.createdAt DESC, p.personId ASC
SKIP 0
LIMIT 20
RETURN count(p) AS rootCount
~~~

Expected result: rootCount does not exceed 20.

Checking total relationships on the page:

~~~cypher
MATCH (p:Person)
WHERE p.active = true
WITH p
ORDER BY p.createdAt DESC, p.personId ASC
SKIP 0
LIMIT 20
OPTIONAL MATCH (p)-[r:FOLLOWS]->()
RETURN count(DISTINCT p) AS rootCount,
       count(r) AS followsCount
~~~

rootCount reflects the number of Persons on the page; followsCount reflects the number of FOLLOWS relationships for those Persons. The two numbers do not have to be equal.

Checking total roots for countQuery:

~~~cypher
MATCH (p:Person)
WHERE p.active = true
RETURN count(p) AS totalActivePeople
~~~

If countQuery and the main query use the same root-selection conditions, total pages are calculated accurately by Person rather than by relationship row count.

## 10. Limiting relationships per root individually

Root pagination does not limit how many relationships each root has. One Person might follow 10 people, while another follows hundreds of thousands.

If a screen only needs the five most recently followed people per Person, limit the relationship branch individually using a correlated subquery:

~~~cypher
MATCH (p:Person)
WHERE p.active = true
WITH p
ORDER BY p.createdAt DESC, p.personId ASC
SKIP $skip
LIMIT $limit

CALL {
    WITH p
    OPTIONAL MATCH (p)-[r:FOLLOWS]->(friend:Person)
    WITH r, friend
    ORDER BY r.createdAt DESC, friend.personId ASC
    LIMIT 5
    RETURN collect(r) AS recentFollowRelationships,
           collect(friend) AS recentFollowedPeople
}

RETURN p,
       recentFollowRelationships,
       recentFollowedPeople
~~~

Each root still stays on the selected page, while the relationship collection contains at most five items.

Understand clearly that this is a partially loaded graph. If the domain entity maps the entire FOLLOWS relationship, returning a collection of only five items does not mean the Person only has five relationships in the database.

For read-only display data, return a DTO or projection that makes clear this is a bounded list. Avoid saving back an entity hydrated with missing relationships as if it were the full node state; a save operation may delete relationships absent from the hydrated graph.

If the API needs to paginate a relationship list independently, create a separate query accepting personId and Pageable to return that Person's relationships or target nodes.

## 11. Offset pagination and keyset pagination

Page and Slice with SKIP/LIMIT are offset pagination. This fits UIs with page numbers and the need to jump to a specific page.

However, for very deep pages, the database must skip many roots before returning results. When data changes frequently, node positions across pages can also shift.

Keyset pagination uses the last values from the previous page as an anchor to find the next page. Example sorting by createdAt descending and personId ascending:

~~~cypher
MATCH (p:Person)
WHERE p.active = true
  AND (
      p.createdAt < $lastCreatedAt
      OR (
          p.createdAt = $lastCreatedAt
          AND p.personId > $lastPersonId
      )
  )
WITH p
ORDER BY p.createdAt DESC, p.personId ASC
LIMIT $limit
OPTIONAL MATCH (p)-[r:FOLLOWS]->(friend:Person)
RETURN p, collect(DISTINCT r), collect(DISTINCT friend)
~~~

The first call needs a separate query without the anchor condition. Subsequent calls pass createdAt and personId from the last root of the previous page.

Keyset pagination avoids skipping a large number of roots like SKIP does. It fits infinite-scroll lists or large datasets, though it does not provide page numbers or total pages like Page. If using a cursor, include all sort fields in the cursor and ensure the ordering has a unique tie-breaker.

## 12. Common mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Page has fewer Persons than page size | LIMIT applied after expanding relationship rows | Paginate roots in WITH before OPTIONAL MATCH |
| A Person appears on multiple pages | Root duplicated by MATCH across multiple relationships | Use EXISTS or WITH DISTINCT p before pagination |
| Persons without relationships disappear | Using MATCH instead of OPTIONAL MATCH | Use OPTIONAL MATCH when the branch may not exist |
| Relationships duplicated in entity | Multiple branches create a Cartesian product | Aggregate each branch with collect or subquery |
| totalElements larger than actual Person count | countQuery counts relationship rows | Count roots with count(DISTINCT p) or use EXISTS |
| Page order changes across calls | Missing deterministic ORDER BY or non-unique sort | Add a unique tie-breaker |
| Custom Slice returns wrong number of results | Query missing $skip or $limit | Include both parameters in custom Cypher |
| Pageable sort has no effect | Custom query already declares its own ORDER BY | Pass an unsorted Pageable and manage ordering in Cypher |
| Query returns some Persons with missing relationships | Collection individually capped per root | Represent bounded data via a DTO or separate query |
| Save drops relationships | Saving an entity hydrated from a partial graph | Separate read models and write entities; load full graph to preserve |

## 13. Hands-on exercise

Create Person data with varying relationship counts:

~~~cypher
CREATE (an:Person {personId: "p-1", fullName: "An", active: true, createdAt: datetime("2025-01-05T10:00:00")})
CREATE (binh:Person {personId: "p-2", fullName: "Binh", active: true, createdAt: datetime("2025-01-04T10:00:00")})
CREATE (chi:Person {personId: "p-3", fullName: "Chi", active: true, createdAt: datetime("2025-01-03T10:00:00")})
CREATE (dung:Person {personId: "p-4", fullName: "Dung", active: true, createdAt: datetime("2025-01-02T10:00:00")})
CREATE (hoa:Person {personId: "p-5", fullName: "Hoa", active: true, createdAt: datetime("2025-01-01T10:00:00")})
CREATE (an)-[:FOLLOWS]->(binh)
CREATE (an)-[:FOLLOWS]->(chi)
CREATE (an)-[:FOLLOWS]->(dung)
CREATE (an)-[:FOLLOWS]->(hoa)
CREATE (binh)-[:FOLLOWS]->(chi)
CREATE (chi)-[:FOLLOWS]->(dung)
~~~

Tasks:

1. Write a query fetching the first two root Persons ordered by createdAt.
2. Expand FOLLOWS after the two roots have been selected.
3. Rewrite the query by MATCHing FOLLOWS first and placing LIMIT at the end; compare the actual root counts.
4. Create a repository method returning Slice<Person> with Pageable.
5. Create Page<Person> along with a countQuery counting root nodes.
6. Add a filter condition for Persons belonging to a Group and ensure countQuery does not double-count.
7. Add a WORKS_WITH branch and collect the two branches separately.
8. Limit to at most two FOLLOWS per root and explain why the result is a partially loaded graph.

Self-check questions:

- Why must root pagination occur before expanding relationships?
- When should EXISTS be used instead of a relationship MATCH?
- Why does Page require countQuery while Slice does not?
- Why should ORDER BY include an additional unique property?
- If each root has very many relationships, is root pagination alone enough to bound total returned data?
- Why should you avoid saving an entity hydrated from a capped relationship collection?

## Conclusion

When an API needs to paginate root nodes together with their relationships, select root nodes first using MATCH, WITH, ORDER BY, SKIP, and LIMIT. Only then use OPTIONAL MATCH to expand relationships and collect to aggregate nodes and relationships into one record per root.

With repository custom queries, Page needs a countQuery that accurately counts root nodes; Slice needs $skip and $limit along with deterministic ordering but does not need total pages. If filters rely on relationships, use EXISTS or DISTINCT to avoid duplicating roots. If a root has too many relationships, bound the branch individually or build a relationship pagination endpoint, while treating that result as a partially loaded graph and not using it to overwrite the full entity.

## References

- [Spring Data Neo4j 8.2: FAQ — Page and Slice with custom queries](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Neo4j Cypher Manual: WITH — ORDER BY, SKIP, and LIMIT before subsequent clauses](https://neo4j.com/docs/cypher-manual/current/clauses/with/)
- [Neo4j Cypher Manual: Clauses and query processing order](https://neo4j.com/docs/cypher-manual/current/clauses/)
