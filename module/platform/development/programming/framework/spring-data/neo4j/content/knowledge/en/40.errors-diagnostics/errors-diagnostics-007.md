# Duplicate Root Entities and Missing Relationship Collections

When using custom Cypher in Spring Data Neo4j (SDN), a confusing bug occurs when a repository returns multiple copies of the same root entity, while the relationship collection on each copy contains only partial data or is empty. The root cause usually lies in the result set shape: Cypher returns multiple records for the same root node, or returns only the root node without enough relationships and target nodes for SDN to build the object graph.

SDN processes custom query results record by record. If a Team has five members and the query returns five records—each containing the same Team with only one Membership and one Person—SDN may map this into five repeated Team instances, each holding only the relationship data present in its corresponding record. The fix is to design the result with one record per root entity and collect the relationships and target nodes into collections within that record.

This lesson focuses on identifying query-cardinality bugs, distinguishing them from genuinely duplicate nodes in the graph, structuring custom queries properly, and thoroughly testing relationship collections.

## 1. Understanding Two Symptoms That Often Appear Together

Suppose the domain has Team and Person. A Team has many Persons via the MEMBER_OF relationship. The Team entity declares a relationship collection:

~~~java
@Node("Team")
public class Team {

    @Id
    private String id;

    private String name;

    @Relationship(
        type = "MEMBER_OF",
        direction = Relationship.Direction.INCOMING
    )
    private Set<Person> members = new HashSet<>();

    // Constructors and accessors omitted.
}
~~~

A Team has three members: An, Binh, and Chi. If a custom query returns one row per member, the result set looks like this:

| Record | team | membership | person |
| --- | --- | --- | --- |
| 1 | Platform | MEMBER_OF | An |
| 2 | Platform | MEMBER_OF | Binh |
| 3 | Platform | MEMBER_OF | Chi |

The Platform root node appears three times. Because SDN maps record by record, a `List` result may contain three Team objects for the same root. Each record carries only one relationship and one Person, so the collection on each object does not necessarily include all three members.

Two symptoms to distinguish:

- **Duplicate roots due to result set:** The graph has only one Team, but the query produces multiple records for that Team.
- **Missing collection items due to incomplete records:** The query does not collect relationships and target nodes into collections within the same record for the root.

This is typically a custom query design issue, not SDN duplicating nodes in Neo4j.

## 2. Why Does a Custom Query Need One Record per Root?

SDN works with Neo4j result records. For a custom query mapped to an entity with relationships, results must contain enough data to construct the object graph. For a single root entity, the target is one record containing:

- The root node to map.
- The relationships corresponding to mapped fields.
- The target nodes at the other end of those relationships.
- Relationship properties if `@RelationshipProperties` is used.

For example, a Team has multiple Memberships. A query returning team, membership, and person separately per row produces multiple records. Instead, the query should return team, a collection of Memberships, and a collection of Persons in one record.

Here is the difference between the two result shapes:

~~~text
Unsuitable for a root with multiple relationships:

record 1: team + relationship 1 + person 1
record 2: team + relationship 2 + person 2
record 3: team + relationship 3 + person 3

Suitable:

record 1: team + [relationship 1, relationship 2, relationship 3]
               + [person 1, person 2, person 3]
~~~

Do not look solely at the returned row count. Check which columns each row holds and whether relationships are aggregated per root.

## 3. Reproducing the Bug with a Multi-Record Custom Query

The following query finds a Team and its members:

~~~cypher
MATCH (team:Team {id: $teamId})
      <-[membership:MEMBER_OF]-
      (person:Person)
RETURN team, membership, person
~~~

If the Team has three members, the query returns three records. When the repository returns List<Team>, the root Team may appear repeated as many times as relationships matched.

Repository example:

~~~java
public interface TeamRepository extends Neo4jRepository<Team, String> {

    @Query("""
        MATCH (team:Team {id: $teamId})
              <-[membership:MEMBER_OF]-
              (person:Person)
        RETURN team, membership, person
        """)
    List<Team> findWithMembersIncorrectly(
        @Param("teamId") String teamId
    );
}
~~~

The method name contains `Incorrectly` solely to illustrate the bug. The query returns multiple records with the same root and does not collect relationships. Do not use this pattern to hydrate a Team with a complete member collection.

If the query only returns team:

~~~cypher
MATCH (team:Team {id: $teamId})
RETURN team
~~~

SDN receives the root node, but the custom result carries none of the relationships and target nodes needed to build the collection. A Java field initialized with `new HashSet<>()` remains empty; that does not prove the graph lacks relationships.

## 4. Fixing with collect() to Yield One Record per Root

For a single relationship type, aggregate relationships and target nodes with `collect()`:

~~~cypher
MATCH (team:Team {id: $teamId})
OPTIONAL MATCH (team)<-[membership:MEMBER_OF]-(person:Person)
RETURN team,
       collect(DISTINCT membership) AS memberships,
       collect(DISTINCT person) AS people
~~~

The result for a Team with three members is a single record:

| team | memberships | people |
| --- | --- | --- |
| Platform | [Membership 1, Membership 2, Membership 3] | [An, Binh, Chi] |

SDN can use the root node along with the collections of relationships and target nodes to populate the `members` collection on the Team entity.

`DISTINCT` inside each collection deduplicates relationships or target nodes when the query has multiple paths reaching the same element. It does not substitute for aggregating rows into one record per root.

If you want to fetch multiple Teams, the query can still return one record per Team:

~~~cypher
MATCH (team:Team)
OPTIONAL MATCH (team)<-[membership:MEMBER_OF]-(person:Person)
RETURN team,
       collect(DISTINCT membership) AS memberships,
       collect(DISTINCT person) AS people
ORDER BY team.name
~~~

Cypher groups results by non-aggregated expressions—here, `team`. Each Team becomes a group, and its relationships/people are collected into corresponding collections.

Putting the query into the repository:

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface TeamRepository extends Neo4jRepository<Team, String> {

    @Query("""
        MATCH (team:Team {id: $teamId})
        OPTIONAL MATCH (team)<-[membership:MEMBER_OF]-(person:Person)
        RETURN team,
               collect(DISTINCT membership) AS memberships,
               collect(DISTINCT person) AS people
        """)
    Optional<Team> findWithMembers(@Param("teamId") String teamId);
}
~~~

Because the query identifies a single Team by unique ID, `Optional<Team>` clearly expresses that the root might not be found. If the query returns multiple Teams, use a collection return type while preserving the one-record-per-Team rule.

## 5. Using OPTIONAL MATCH to Keep Roots Without Relationships

If a mandatory `MATCH` is used:

~~~cypher
MATCH (team:Team {id: $teamId})
MATCH (team)<-[membership:MEMBER_OF]-(person:Person)
RETURN team, collect(membership), collect(person)
~~~

A Team with no members will not appear in results because the second pattern fails to match.

If the use case needs to return the Team even when its collection is empty, use `OPTIONAL MATCH`:

~~~cypher
MATCH (team:Team {id: $teamId})
OPTIONAL MATCH (team)<-[membership:MEMBER_OF]-(person:Person)
RETURN team,
       collect(DISTINCT membership) AS memberships,
       collect(DISTINCT person) AS people
~~~

When no relationships exist, `collect()` ignores null values and returns empty lists. The root is still returned.

Distinguish three scenarios:

| Result | Meaning |
| --- | --- |
| No root record | Root does not exist or a subsequent mandatory MATCH filtered out the root |
| Root present, empty collection | Root exists but has no relationships matching the pattern |
| Root present, single-element collection | Query found only one relationship or filtered down to one element |

Do not mechanically replace `MATCH` with `OPTIONAL MATCH`. Choose according to the business contract: if only Teams with members should be returned, `MATCH` is right; if all Teams should be returned with possibly empty collections, use `OPTIONAL MATCH`.

## 6. Mapping Relationships with Properties via @RelationshipProperties

When relationships carry their own data such as `joinedAt`, `role`, or `approvedBy`, entities should map the relationship with `@RelationshipProperties`.

Example:

~~~java
@Node("Team")
public class Team {

    @Id
    private String id;

    private String name;

    @Relationship(
        type = "MEMBER_OF",
        direction = Relationship.Direction.INCOMING
    )
    private Set<Membership> memberships = new HashSet<>();

    // Constructors and accessors omitted.
}
~~~

~~~java
@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long id;

    private Instant joinedAt;

    private String role;

    @TargetNode
    private Person person;

    // Constructors and accessors omitted.
}
~~~

The query must return both the relationships and the target nodes:

~~~cypher
MATCH (team:Team {id: $teamId})
OPTIONAL MATCH (team)<-[membership:MEMBER_OF]-(person:Person)
RETURN team,
       collect(DISTINCT membership) AS memberships,
       collect(DISTINCT person) AS people
~~~

`collect(membership)` preserves the relationships along with their `joinedAt` and `role` properties. `collect(person)` supplies the target nodes for SDN to attach to `@TargetNode`. If only `collect(person)` is returned, SDN lacks the full relationship records needed to construct `Membership` and its edge properties.

In tests, verify `Membership` count, target `Person`, and relationship property values. Checking only `memberships.size()` can miss dropped edge properties or mis-mapped target nodes.

## 7. Avoiding Cartesian Products When a Root Has Multiple Collections

A Team can have both multiple members and multiple tags:

- 3 `MEMBER_OF` relationships.
- 2 `HAS_TAG` relationships.

Sequentially matching two independent patterns:

~~~cypher
MATCH (team:Team {id: $teamId})
OPTIONAL MATCH (team)<-[membership:MEMBER_OF]-(person:Person)
OPTIONAL MATCH (team)-[tagging:HAS_TAG]->(tag:Tag)
RETURN team,
       collect(DISTINCT membership) AS memberships,
       collect(DISTINCT person) AS people,
       collect(DISTINCT tagging) AS taggings,
       collect(DISTINCT tag) AS tags
~~~

The two branches produce 3 × 2 = 6 intermediate rows. `collect(DISTINCT ...)` removes duplicate elements from the final collections, but does not stop the database from creating the cross product between branches before aggregation. The query wastes resources and becomes error-prone when predicates are added.

Isolate each branch into a correlated subquery to aggregate independently:

~~~cypher
MATCH (team:Team {id: $teamId})
CALL {
    WITH team
    OPTIONAL MATCH (team)<-[membership:MEMBER_OF]-(person:Person)
    RETURN collect(DISTINCT membership) AS memberships,
           collect(DISTINCT person) AS people
}
CALL {
    WITH team
    OPTIONAL MATCH (team)-[tagging:HAS_TAG]->(tag:Tag)
    RETURN collect(DISTINCT tagging) AS taggings,
           collect(DISTINCT tag) AS tags
}
RETURN team, memberships, people, taggings, tags
~~~

Each subquery receives one Team, processes one branch, and returns aggregated collections. The two branches do not multiply member rows with tag rows.

This approach is especially useful when a root has multiple independent relationship collections. Inspect the execution plan and actual data volume; subqueries avoid Cartesian products but do not eliminate the cost of reading all relationships that must be returned.

## 8. DISTINCT root Is Not a Complete Fix

A common attempt is:

~~~cypher
MATCH (team:Team {id: $teamId})
      <-[membership:MEMBER_OF]-
      (person:Person)
RETURN DISTINCT team
~~~

The query returns the root once, but returns neither `membership` nor `person`. Relationship collections have no data in the result record to hydrate from.

Another attempt:

~~~cypher
MATCH (team:Team {id: $teamId})
      <-[membership:MEMBER_OF]-
      (person:Person)
RETURN DISTINCT team, membership, person
~~~

`DISTINCT` applies to the entire tuple. Each distinct relationship/person pair still creates a separate record. The root still repeats per tuple.

The pattern to use is aggregating by root:

~~~cypher
MATCH (team:Team {id: $teamId})
      <-[membership:MEMBER_OF]-
      (person:Person)
RETURN team,
       collect(DISTINCT membership),
       collect(DISTINCT person)
~~~

Remember:

- `DISTINCT root` only deduplicates the root.
- `DISTINCT root, relationship, target` only removes completely duplicate tuples.
- `root, collect(DISTINCT relationship), collect(DISTINCT target)` creates one record per root and retains the collections needed for hydration.

## 9. Distinguishing Duplicate Records from Genuine Duplicate Nodes in Neo4j

Not every case where a repository returns two Teams with the same business ID is caused by the result set. The graph might genuinely contain two distinct nodes with the same business key—for example, from repeated `CREATE` statements or `MERGE` on an unstable set of properties.

Use a diagnostic query counting root nodes and rows after matching relationships:

~~~cypher
MATCH (team:Team {businessId: $businessId})
OPTIONAL MATCH (team)<-[membership:MEMBER_OF]-(person:Person)
RETURN count(*) AS rows,
       count(DISTINCT team) AS rootNodes,
       count(DISTINCT membership) AS memberships,
       count(DISTINCT person) AS people
~~~

Interpretation:

- `rootNodes = 1`, `rows > 1`: one Team node is multiplied into multiple records due to relationship matches.
- `rootNodes > 1`: there are genuinely multiple Team nodes with the same `businessId`.
- `memberships` less than `rows`: one or more relationships are repeated across query branches or other patterns.
- `people` less than `memberships`: one Person participates via multiple relationships or appears across multiple branches.

To check for real duplicate nodes, query only the nodes:

~~~cypher
MATCH (team:Team {businessId: $businessId})
RETURN count(team) AS matchingNodes,
       collect(elementId(team)) AS nodeElements
~~~

`elementId()` is useful for distinguishing physical nodes during diagnostics. Do not use element IDs as durable business keys in the application; use a domain-managed ID property.

If `businessId` must be unique across the whole database, create a uniqueness constraint after cleaning up existing duplicates:

~~~cypher
CREATE CONSTRAINT team_business_id_unique IF NOT EXISTS
FOR (team:Team)
REQUIRE team.businessId IS UNIQUE
~~~

If `businessId` is only unique within each tenant, use a composite uniqueness constraint:

~~~cypher
CREATE CONSTRAINT team_tenant_business_id_unique IF NOT EXISTS
FOR (team:Team)
REQUIRE (team.tenantId, team.businessId) IS UNIQUE
~~~

Constraints protect future data uniqueness. They do not automatically delete pre-existing duplicate nodes; locate duplicates, reconcile relationships, and clean up data before creating the constraint.

## 10. Checking Relationship Direction and Relationship Type

Collections can be empty even when nodes and relationships exist if the query matches the wrong direction or wrong type relative to domain mapping.

Suppose the entity declares:

~~~java
@Relationship(type = "MEMBER_OF", direction = Relationship.Direction.INCOMING)
private Set<Person> members;
~~~

The pattern from Team must reflect relationships incoming to Team:

~~~cypher
MATCH (team:Team {id: $teamId})
OPTIONAL MATCH (team)<-[membership:MEMBER_OF]-(person:Person)
RETURN team,
       collect(DISTINCT membership),
       collect(DISTINCT person)
~~~

If the actual graph stores relationships in the direction `(team)-[:MEMBER_OF]->(person)`, the query above will not match. Verify the actual direction in the graph and align either the model or the query with domain conventions.

Also check:

- Does the relationship type name match `@Relationship(type = "...")` exactly?
- Does the collection's `INCOMING`, `OUTGOING`, or `UNDIRECTED` direction match the graph?
- Is the query filtering a relationship property that drops valid edges?
- Is the `WHERE` condition attached directly to `OPTIONAL MATCH` or applied in a later `WITH`/`WHERE`?
- Do relationship properties have the exact names and types expected by `@RelationshipProperties`?

In Cypher, `WHERE` placed directly after `OPTIONAL MATCH` is part of the optional pattern; it filters matched relationships/nodes while still keeping the root with nulls if nothing matches. Conversely, passing rows through `WITH` and applying `WHERE` afterward can drop rows with null target nodes, causing the root to vanish. The following example keeps the Team even if it has no active members:

~~~cypher
MATCH (team:Team {id: $teamId})
OPTIONAL MATCH (team)<-[membership:MEMBER_OF]-(person:Person)
WHERE person.status = $status
RETURN team,
       collect(DISTINCT membership),
       collect(DISTINCT person)
~~~

Place predicates at the exact location matching your intended semantics, especially when refactoring queries into correlated subqueries or adding multiple `WITH` stages.

## 11. When Deeper Than One-Level Graph Mapping Is Needed

A query collecting direct relationships from Team to Person covers only that depth. If Person also has relationships that need hydration, the record must carry the nodes and relationships of deeper levels as well.

SDN needs record data to construct the object graph. Do not assume a custom query returning only Team will automatically load deep branches like SDN's generated finder queries do.

For graphs built from paths, you can collect nodes and relationships from paths into collections:

~~~cypher
MATCH path =
    (team:Team {id: $teamId})
    <-[:MEMBER_OF]-
    (:Person)
    -[:INTERESTED_IN]->
    (:Topic)
RETURN team,
       collect(nodes(path)),
       collect(relationships(path))
~~~

SDN supports nested collections of nodes and relationships in custom results and can flatten them during mapping. This is helpful when returning multi-branch graphs from paths. Ensure every node and relationship needed for entity mapping is included in the record.

If deep graphs produce many overlapping paths, consider database-side reduction with `reduce()` or client-side reduction. Database-side reduction builds intermediate paths and lists in database memory; client-side reduction transfers more data over the network and uses application memory. Choose based on graph size, path count, and resource limits.

## 12. Do Not Return Entities When the Query Only Produces Reporting Data

If a use case only needs statistics or a projection, do not try to map results into entities with relationship collections.

Example counting members per Team:

~~~cypher
MATCH (team:Team)
OPTIONAL MATCH (team)<-[:MEMBER_OF]-(person:Person)
RETURN team.id AS teamId,
       team.name AS teamName,
       count(DISTINCT person) AS memberCount
~~~

Results fit a DTO:

~~~java
public record TeamMemberCount(
    String teamId,
    String teamName,
    long memberCount
) {}
~~~

With projections/DTOs, result records contain scalar data matching the contract. There is no need to return node/relationship graphs just to obtain counts.

Conversely, if a method returns `Team`, the query must return a graph shape sufficient to hydrate `Team`. Pick the return type according to the goal: entities for object graphs requiring further manipulation, DTOs for reporting or specialized read views.

## 13. Testing Repositories to Catch Duplicate Roots and Missing Collections

Unit tests mocking repositories cannot verify SDN custom result mapping. Use repository tests backed by real Neo4j, such as via `@DataNeo4jTest` or `@SpringBootTest` with Testcontainers.

Fixtures should include:

- One root Team.
- At least three member Persons.
- One Person with multiple relationships if permitted by the domain.
- Another Team to confirm the query does not return the wrong root.
- A Team with zero members to test empty collections if required by the use case.

Example test:

~~~java
@Test
void returnsOneTeamWithAllMemberships() {
    List<Team> result = teamRepository.findWithMembers("team-1");

    assertEquals(1, result.size());

    Team team = result.get(0);
    assertEquals("team-1", team.getId());
    assertEquals(3, team.getMembers().size());
}
~~~

With `@RelationshipProperties`, also verify targets and relationship data:

~~~java
@Test
void mapsRelationshipPropertiesForEveryMember() {
    Team team = teamRepository.findWithMemberships("team-1")
        .orElseThrow();

    assertEquals(3, team.getMemberships().size());
    assertTrue(
        team.getMemberships().stream()
            .allMatch(membership -> membership.getJoinedAt() != null)
    );
    assertTrue(
        team.getMemberships().stream()
            .allMatch(membership -> membership.getPerson() != null)
    );
}
~~~

Method names and accessors in the examples are illustrative; adapt them to your actual domain model. Important assertions include:

1. Correct root entity count.
2. No root duplication across relationships.
3. Collections contain all elements.
4. No target nodes outside the tenant or query criteria.
5. Relationship properties are fully mapped.
6. Roots without relationships are still returned when required by the contract.
7. Multi-collection queries do not yield duplicate elements from Cartesian products.

## 14. Paginating Root Entities After Aggregation

If a repository returns a page or slice of roots with collections, apply `SKIP`/`LIMIT` at the root level after collecting relationships per root.

Example:

~~~cypher
MATCH (team:Team)
OPTIONAL MATCH (team)<-[membership:MEMBER_OF]-(person:Person)
WITH team,
     collect(DISTINCT membership) AS memberships,
     collect(DISTINCT person) AS people
ORDER BY team.name, team.id
SKIP $skip
LIMIT $limit
RETURN team, memberships, people
~~~

If rows are limited before `collect()`, a Team with many members can have part of its collection truncated. Stable ordering with a tie-breaker key like `team.id` ensures consistent pagination when multiple Teams share the same name.

For custom repository queries returning `Page`, the count query must count root Teams, not relationship records. Counting after expanding relationships yields a total larger than the root entity count, corrupting pagination metadata.

## 15. Diagnostic Checklist

When a repository returns duplicate roots or incomplete relationship collections, check in order:

1. Run the Cypher query in Neo4j Browser with the exact parameters.
2. Count total records and distinct root nodes.
3. Determine whether multiple physical nodes share the business key or one root is repeated across relationships.
4. Check whether each record contains the root, relationships, and target nodes.
5. If multiple records exist for one root, aggregate relationships and targets with `collect()`.
6. Use `OPTIONAL MATCH` if roots with empty collections must be preserved.
7. Use `collect(DISTINCT ...)` when multiple paths can repeat the same node/relationship.
8. If multiple independent collections exist, separate branches with correlated subqueries to prevent Cartesian products.
9. Check relationship types, directions, and property filters.
10. If a deeper graph is required, return sufficient nodes/relationships for all levels to hydrate.
11. If only statistics are needed, switch to a DTO/projection.
12. If paginating, aggregate first and apply `SKIP`/`LIMIT` to roots afterward.
13. Write repository tests covering multiple relationships as well as empty collections.

## 16. Common Pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Same Team appears multiple times in a List | Query returns multiple records for the same root | Aggregate by root to yield one record per root |
| Each Team has only one member even though graph has many | Each record returns only one relationship/target | `collect(relationship)` and `collect(target)` |
| `DISTINCT team` yields empty collections | Query returns only the root after deduplication | Return root along with collected relationships and targets |
| Team without members disappears | Mandatory `MATCH` used for relationships | Use `OPTIONAL MATCH` if the root must be kept |
| Members are not hydrated | Missing target nodes or relationships in result | Return both endpoints and relationships |
| Relationship properties are null | Only target nodes returned | Return relationship records in the collection |
| Collection has duplicate elements | Multiple paths or branches create repeated rows | Use `collect(DISTINCT ...)` and check for Cartesian products |
| Query runs slowly with multiple collections | Relationship branches cross-multiply | Aggregate each branch inside a subquery |
| Collection empty even though relationships exist | Wrong type, direction, or predicate | Compare graph pattern with mapping |
| Page results miss relationships | `SKIP`/`LIMIT` applied before aggregation | Aggregate by root before paginating |

## 17. Self-Check Exercises

1. Why can a custom query returning one record per relationship cause the root entity to repeat?
2. Why might each repeated root copy contain only part of the collection?
3. What role do `collect(relationship)` and `collect(target)` play when SDN hydrates entities?
4. Why does `RETURN DISTINCT root` fail to fix missing relationship collections?
5. When should `OPTIONAL MATCH` be used instead of `MATCH`?
6. What kinds of duplication does `collect(DISTINCT ...)` resolve?
7. Why can two independent relationship branches produce a Cartesian product?
8. How do correlated subqueries help aggregate multiple collections?
9. How do you distinguish duplicate result records from genuinely duplicate nodes in the graph?
10. Why does `@RelationshipProperties` require returning both relationships and target nodes?
11. When should you return a DTO instead of an entity graph?
12. Why must roots be aggregated before applying pagination?

Upon completing this lesson, you should be able to read the result set shape of custom Cypher, produce one complete record per root entity, collect the proper relationships and target nodes, and distinguish mapping errors from genuine duplicate graph data. This is an essential skill when using `@Query` or custom Cypher to return entity graphs in Spring Data Neo4j.

## References

- [Spring Data Neo4j – Custom queries](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j – Custom queries and custom mappings](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Neo4j Cypher Manual – Aggregating functions](https://neo4j.com/docs/cypher-manual/current/functions/aggregating/)
- [Neo4j Cypher Manual – OPTIONAL MATCH](https://neo4j.com/docs/cypher-manual/current/clauses/optional-match/)
- [Neo4j Cypher Manual – CALL subqueries](https://neo4j.com/docs/cypher-manual/current/subqueries/call-subquery/)
