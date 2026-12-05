# Duplicate Root Entities, Cartesian Products, and Missing Relationships in Results

When writing custom Cypher for Spring Data Neo4j (SDN), a query may return multiple rows containing the same root node, produce unnecessary row combinations, or return only the root node while dropping the relationships to be mapped. Such results can cause a repository to return duplicate entities, inflated statistics, or Java objects missing links that actually exist in the graph.

To avoid these issues, you must understand two separate layers: **how Cypher produces the result row set** and **how SDN uses the values in each row to map entities**. A node appearing in the MATCH clause is not automatically included in the returned data. For SDN to map a relationship, the query must return the required nodes and relationships according to the entity's mapping. At the same time, you must control the number of rows before mapping, especially when the query traverses multiple one-to-many branches.

## Model Used in This Lesson

Suppose an application manages a person, the projects they work on, and the skills they possess. One Person can work on multiple Projects and have multiple Skills.

~~~java
import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String employeeCode;

    private String fullName;

    @Relationship(type = "WORKS_ON")
    private Set<Project> projects = new LinkedHashSet<>();

    @Relationship(type = "HAS_SKILL")
    private Set<Skill> skills = new LinkedHashSet<>();

    protected Person() {
    }

    public String getEmployeeCode() {
        return employeeCode;
    }

    public String getFullName() {
        return fullName;
    }

    public Set<Project> getProjects() {
        return projects;
    }

    public Set<Skill> getSkills() {
        return skills;
    }
}
~~~

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Project")
public class Project {

    @Id
    private String projectCode;

    private String name;

    protected Project() {
    }
}
~~~

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Skill")
public class Skill {

    @Id
    private String skillCode;

    private String name;

    protected Skill() {
    }
}
~~~

An illustrative graph might contain:

~~~cypher
CREATE (p:Person {employeeCode: "E-01", fullName: "Lan Nguyen"})
CREATE (pr1:Project {projectCode: "PR-01", name: "Graph Search"})
CREATE (pr2:Project {projectCode: "PR-02", name: "Knowledge Hub"})
CREATE (s1:Skill {skillCode: "SK-01", name: "Java"})
CREATE (s2:Skill {skillCode: "SK-02", name: "Cypher"})
CREATE (s3:Skill {skillCode: "SK-03", name: "Spring Data Neo4j"})
CREATE (p)-[:WORKS_ON]->(pr1)
CREATE (p)-[:WORKS_ON]->(pr2)
CREATE (p)-[:HAS_SKILL]->(s1)
CREATE (p)-[:HAS_SKILL]->(s2)
CREATE (p)-[:HAS_SKILL]->(s3);
~~~

One person has two projects and three skills. When querying each branch separately, the row count is small and easy to understand. When combining multiple branches, the row count can grow by the product of the element counts in each branch.

## Cypher Returns Rows, Not Automatically a Single Entity

Cypher returns a result table. Every combination matching the pattern forms one row. If a root node connects to multiple target nodes, the root node can appear repeatedly across multiple rows.

Example:

~~~cypher
MATCH (p:Person {employeeCode: $employeeCode})-[:WORKS_ON]->(project:Project)
RETURN p, project;
~~~

With two projects, the result has two rows:

| Row | p | project |
|---|---|---|
| 1 | Person E-01 | Project PR-01 |
| 2 | Person E-01 | Project PR-02 |

This is not duplicated graph data. There is still only one Person node; it appears in two rows because there are two pairings with Project.

If a repository returns List<Person> from a custom query with multiple rows like this, you should not assume SDN will always merge all rows sharing the same root node into a single element across all query types and versions. Design the result so the row count matches the cardinality declared by the repository method, and verify the mapping behavior with integration tests.

### When You Only Need the Root Entity

If the goal is to retrieve a list of people matching a condition without needing project data in the result, deduplicate the root node:

~~~cypher
MATCH (p:Person)-[:WORKS_ON]->(:Project)
WHERE p.fullName CONTAINS $keyword
RETURN DISTINCT p
ORDER BY p.fullName;
~~~

RETURN DISTINCT p returns each Person node once, even if that person has multiple matching projects. Because the query only returns the root node, relationship collections on the entity are not populated from this result. If you need projects or skills, you must also return the corresponding relationship data.

DISTINCT applies to the entire set of returned expressions. For example:

~~~cypher
MATCH (p:Person)-[:WORKS_ON]->(project:Project)
RETURN DISTINCT p, project;
~~~

The result still has multiple rows for the same p when the projects differ, because each (p, project) pair is a distinct combination. DISTINCT does not mean “keep only one row per root entity” when the remaining columns differ.

## Cartesian Products When Combining Multiple Relationship Branches

A bigger problem arises when a query expands multiple independent one-to-many branches from the same root node. For example, a person has both projects and skills:

~~~cypher
MATCH (p:Person {employeeCode: $employeeCode})-[:WORKS_ON]->(project:Project)
MATCH (p)-[:HAS_SKILL]->(skill:Skill)
RETURN p, project, skill;
~~~

Both branches expand from p. With two projects and three skills, each project is paired with every skill, producing six rows:

| Row | Project | Skill |
|---|---|---|
| 1 | PR-01 | SK-01 |
| 2 | PR-01 | SK-02 |
| 3 | PR-01 | SK-03 |
| 4 | PR-02 | SK-01 |
| 5 | PR-02 | SK-02 |
| 6 | PR-02 | SK-03 |

The intermediate row count is the product of the elements in the two branches: \(2 \times 3 = 6\). If another branch CERTIFIED_IN with four certifications is added, the combinations can grow to \(2 \times 3 \times 4 = 24\). This is a Cartesian product between the result sets of the branches.

This phenomenon does not just repeat p. Project and skill nodes also appear repeatedly across the combinations. If you use count(*), the total row count can be mistaken for the count of people, projects, or skills. If you call collect(project) and collect(skill) directly, the collections can contain the same node multiple times.

OPTIONAL MATCH does not automatically eliminate Cartesian products. The following query can still multiply rows if both branches match multiple elements:

~~~cypher
MATCH (p:Person {employeeCode: $employeeCode})
OPTIONAL MATCH (p)-[:WORKS_ON]->(project:Project)
OPTIONAL MATCH (p)-[:HAS_SKILL]->(skill:Skill)
RETURN p, project, skill;
~~~

OPTIONAL MATCH keeps people who have no projects or skills by supplying null for the unmatched branch. However, when both branches have multiple elements, they still combine with each other into multiple rows.

## Using DISTINCT and collect When Grouping Results by Root Node

If you want one row per person with collections containing the related data, you can aggregate the results:

~~~cypher
MATCH (p:Person {employeeCode: $employeeCode})
OPTIONAL MATCH (p)-[workRel:WORKS_ON]->(project:Project)
OPTIONAL MATCH (p)-[skillRel:HAS_SKILL]->(skill:Skill)
RETURN p,
       collect(DISTINCT workRel) AS workRelationships,
       collect(DISTINCT project) AS projects,
       collect(DISTINCT skillRel) AS skillRelationships,
       collect(DISTINCT skill) AS skills;
~~~

collect(DISTINCT ...) removes duplicate elements inside each collection. With the sample data, projects has two nodes, skills has three nodes, and each relationship collection contains the corresponding edges. Grouping by p yields one row in the final result for the selected person.

However, distinguish two things:

- collect(DISTINCT ...) cleans up the resulting collections and groups rows by the root node.
- It does not prevent intermediate rows from being generated by a Cartesian product. If the branches are very wide, Cypher still has to process many combinations before aggregation completes.

For small graphs, this query may be clear enough. With multiple one-to-many branches or high connectivity, split each branch into a correlated subquery to avoid multiplying branches together.

## Splitting Each Branch with a Correlated Subquery

You can compute the project collection and skill collection in two independent subqueries. Each subquery receives p via WITH, expands one branch, and collects its results before returning to the outer query:

~~~cypher
MATCH (p:Person {employeeCode: $employeeCode})

CALL {
    WITH p
    OPTIONAL MATCH (p)-[workRel:WORKS_ON]->(project:Project)
    RETURN collect(DISTINCT workRel) AS workRelationships,
           collect(DISTINCT project) AS projects
}

CALL {
    WITH p
    OPTIONAL MATCH (p)-[skillRel:HAS_SKILL]->(skill:Skill)
    RETURN collect(DISTINCT skillRel) AS skillRelationships,
           collect(DISTINCT skill) AS skills
}

RETURN p,
       workRelationships,
       projects,
       skillRelationships,
       skills;
~~~

Here, the first subquery handles only the WORKS_ON relationship, and the second handles only HAS_SKILL. Each subquery returns a single row aggregated for p; the outer query combines the already-collected lists instead of pairing every project with every skill. This reduces the risk of creating a Cartesian product between independent branches.

CALL { ... } with a variable imported via WITH is a correlated subquery. Verify that this syntax is supported by the Neo4j version your project uses. For versions that do not support it, you can run each branch query separately within the same transaction or use another query form compatible with your version.

When using a custom query to map Person, check whether your project's SDN version recognizes the nodes and relationships inside the returned collections as expected. The query must return the root node, target nodes, and relationships required for the @Relationship properties; if the result is only for reporting, consider mapping to a DTO instead of an entity.

You can place this query in a repository to return a Person with both relationship collections:

~~~java
import java.util.Optional;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {employeeCode: $employeeCode})
        CALL {
            WITH p
            OPTIONAL MATCH (p)-[workRel:WORKS_ON]->(project:Project)
            RETURN collect(DISTINCT workRel) AS workRelationships,
                   collect(DISTINCT project) AS projects
        }
        CALL {
            WITH p
            OPTIONAL MATCH (p)-[skillRel:HAS_SKILL]->(skill:Skill)
            RETURN collect(DISTINCT skillRel) AS skillRelationships,
                   collect(DISTINCT skill) AS skills
        }
        RETURN p, workRelationships, projects, skillRelationships, skills
        """)
    Optional<Person> findPersonGraphByEmployeeCode(
        @Param("employeeCode") String employeeCode
    );
}
~~~

The employeeCode predicate must uniquely identify a single Person so that Optional<Person> accurately reflects the expected result. The return structure above is one row for the root node together with lists of relationships and target nodes; you should still run an integration test with your exact SDN/Neo4j versions to verify collection mapping against entity metadata.

## Missing Relationships Because the Query Does Not Return the Relationship

Another mistake is a query that traverses a relationship in MATCH but only returns the root node:

~~~cypher
MATCH (p:Person)-[:WORKS_ON]->(project:Project)
WHERE p.employeeCode = $employeeCode
RETURN p;
~~~

The pattern traverses WORKS_ON to filter for people with projects. However, the result contains only p. SDN cannot infer from a single returned node that the application wants to load the projects collection, nor does the record contain the relationships and target nodes needed to map them. The entity may receive Person's own properties while missing the project collection.

To map relationships, return the root node along with the relationships and target nodes:

~~~cypher
MATCH (p:Person {employeeCode: $employeeCode})
OPTIONAL MATCH (p)-[r:WORKS_ON]->(project:Project)
RETURN p, collect(DISTINCT r), collect(DISTINCT project);
~~~

The result contains the components required to map the WORKS_ON relationship: the Person node, the r relationships, and the Project nodes. Use OPTIONAL MATCH if you still want to return a person who has not joined any project yet. If you use a mandatory MATCH for the project branch, people without projects will be excluded from the result.

With multiple branches, return the required relationships and endpoints for every @Relationship property. For example, the Person entity has projects and skills; the query needs to return WORKS_ON, the Projects, HAS_SKILL, and the Skills if you want SDN to populate both collections.

Returning p does not cause SDN to automatically run extra queries for every relationship declared on the entity. The mapping scope of a custom query depends on the data structure returned by the query and the mapping mechanism of your SDN version.

## Distinguishing Entity Mapping from DTO/Projection

Not every query needs to return an entity graph. If a screen only displays a person's name, project names, and skill names, a DTO may be a better fit:

~~~java
import java.util.List;

public record PersonOverview(
    String employeeCode,
    String fullName,
    List<String> projectNames,
    List<String> skillNames
) {
}
~~~

Cypher can return the values aggregated per root node:

~~~cypher
MATCH (p:Person {employeeCode: $employeeCode})
CALL {
    WITH p
    OPTIONAL MATCH (p)-[:WORKS_ON]->(project:Project)
    RETURN collect(DISTINCT project.name) AS projectNames
}
CALL {
    WITH p
    OPTIONAL MATCH (p)-[:HAS_SKILL]->(skill:Skill)
    RETURN collect(DISTINCT skill.name) AS skillNames
}
RETURN p.employeeCode AS employeeCode,
       p.fullName AS fullName,
       projectNames,
       skillNames;
~~~

A DTO contains only the values needed for the screen; it does not require SDN to reconstruct a full entity graph. When using a projection or DTO, the returned column names must match the constructor/properties expected by the mapping mechanism. When using Neo4jClient, you can map each record explicitly.

Do not return DTO columns while declaring a method returning Person, or vice versa. The repository return type must match the data structure returned by Cypher. If you need to update an entity after reading a DTO, reload the entity for the update use case or execute a targeted write query.

## Counting and Pagination with Multiple Relationships

Cartesian products also distort statistics if you count rows instead of counting root nodes. Example:

~~~cypher
MATCH (p:Person)-[:WORKS_ON]->(project:Project)
MATCH (p)-[:HAS_SKILL]->(skill:Skill)
RETURN count(*) AS rows,
       count(DISTINCT p) AS people,
       count(DISTINCT project) AS projects,
       count(DISTINCT skill) AS skills;
~~~

For one person with two projects and three skills, count(*) will be six, whereas the count of people is one, projects is two, and skills is three. Choose the count function according to the business object you want to measure.

If paginating a list of people with multiple relationships, determine the page from the set of unique root nodes. You can separate selecting and paginating root nodes before expanding related branches, or use subqueries to collect relationships after choosing the nodes to return. Avoid applying SKIP/LIMIT on a row set already multiplied by multiple branches, because a person with many links can occupy multiple slots on a page.

Example paginating root nodes first:

~~~cypher
MATCH (p:Person)
WHERE p.active = true
WITH DISTINCT p
ORDER BY p.fullName, p.employeeCode
SKIP $skip
LIMIT $limit

CALL {
    WITH p
    OPTIONAL MATCH (p)-[r:WORKS_ON]->(project:Project)
    RETURN collect(DISTINCT r) AS projectRelationships,
           collect(DISTINCT project) AS projects
}

RETURN p, projectRelationships, projects
ORDER BY p.fullName, p.employeeCode;
~~~

The WITH DISTINCT p step establishes the set of unique people before pagination. Then the subquery fetches relationships for each person on the page. Add any other required branches and ensure the sort order includes a stable tie-breaker, such as employeeCode when multiple people share the same fullName.

## Diagnostic Workflow When Results Are Duplicated or Missing Relationships

When a repository returns unexpected data, check in this order:

1. **Run the Cypher directly.** Inspect the row count, returned columns, and how many times the root node appears.
2. **Check the cardinality of each branch.** Count the projects, skills, or related nodes per root to compute the expected row count.
3. **Look for Cartesian products.** Check whether multiple independent one-to-many patterns are combined in the same query.
4. **Inspect RETURN.** Confirm that the root node, relationships, and endpoints to be mapped are all present in the result.
5. **Choose how to deduplicate or group.** Use RETURN DISTINCT root if you only need the root; use collect(DISTINCT ...) or subqueries if you need relationship collections.
6. **Verify the return type.** Use an entity for an entity graph result, and a DTO/projection for aggregated or UI-oriented data.
7. **Write an integration test.** Create test data with multiple items per branch as well as cases with no relationships to confirm mapping.

An important test case should have at least one person with two projects and three skills. If you only test with one project and one skill, a Cartesian product bug may stay hidden because 1 x 1 is still just one row.

## Common Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| One-to-many MATCH then RETURN root, child | Root repeats for each child | Use RETURN DISTINCT root if only the root is needed |
| Combining two independent one-to-many branches | Row count grows by the product of cardinalities | Collect each branch via a subquery or separate queries |
| Using only collect() after a Cartesian product | Collections can still contain duplicate items | Use collect(DISTINCT ...); split branches if intermediate rows are large |
| Using RETURN DISTINCT root, child hoping for one row per root | Each distinct child still produces a separate row | Return only the root or aggregate children |
| Mandatory MATCH for an optional relationship | Roots without relationships are excluded from the result | Use OPTIONAL MATCH when the root must be preserved |
| Returning only root after MATCHing a relationship | Entity lacks relationship data to map | Return root, relationships, and target nodes |
| Using count(*) to count roots after multiple branches | Statistics are inflated | Use count(DISTINCT root) |
| Paginating after expanding branches | A single root can take multiple positions or split across pages | Paginate unique roots before expanding relationships |
| Using an entity for arbitrary aggregated results | Unpredictable mapping or missing fields | Use a DTO/projection with explicit aliases |

## Practice Exercises

Using the Person, Project, and Skill graph from the beginning of the lesson:

1. Create a Person with two Projects and three Skills.
2. Run a query returning p and project and count the rows; explain why p appears twice.
3. Run a query expanding both WORKS_ON and HAS_SKILL simultaneously; confirm the row count increases to six.
4. Use RETURN DISTINCT p to retrieve only unique people and observe that relationships are not returned.
5. Use collect(DISTINCT ...) to collect the nodes and relationships of each branch.
6. Split the two branches using correlated subqueries and compare the intermediate row counts and result structure.
7. Write a query that only executes RETURN p after a relationship MATCH, then compare it with a query returning the node, relationship, and target node.
8. Add a person with no projects or skills; test MATCH and OPTIONAL MATCH to see the difference.
9. Write summary statistics using count(*) and count(DISTINCT p), and explain why the results differ.
10. Write an integration test verifying that a person with two projects and three skills maps cleanly into both collections with no duplicates or missing elements.

When writing custom queries for SDN, control the number of rows Cypher generates and return sufficient data for the part of the graph you want to map. Use DISTINCT when you only need unique root nodes, collect(DISTINCT ...) when aggregating relationships, and split one-to-many branches with subqueries whenever there is a risk of a Cartesian product. For aggregated results intended for UIs or reports, DTOs/projections usually express the data contract more clearly than an entity graph.
