# Custom Cypher pagination with $skip and $limit

When a graph has many nodes matching search criteria, returning all results at once can increase query execution time, network transfer volume, and application memory usage. Neo4j provides two Cypher clauses, **SKIP** and **LIMIT**, to fetch a slice of results. When writing custom queries for Spring Data Neo4j (SDN), you can bind pagination values through the **$skip** and **$limit** parameters.

Offset pagination requires a deterministic order, an accurate way to calculate the starting position, and a matching count query if the API needs the total page count. For graphs with one-to-many relationships, you must paginate on the unique root node set before expanding branches; if you paginate over rows multiplied by relationships, a single entity can occupy multiple positions or be split across pages.

## SKIP and LIMIT in Cypher

- **SKIP** skips the first N rows of the result set.
- **LIMIT** caps the maximum number of rows returned after skipping.
- **ORDER BY** determines row ordering before pagination.

Example fetching the first 20 people by name:

~~~cypher
MATCH (p:Person)
RETURN p
ORDER BY p.fullName ASC, p.employeeCode ASC
SKIP 0
LIMIT 20;
~~~

Here, the query sorts by name ascending, then by employee code to distinguish people with the same name. **SKIP 0** means skip zero rows; **LIMIT 20** retrieves at most the first 20 rows.

These values can be passed as parameters:

~~~cypher
MATCH (p:Person)
RETURN p
ORDER BY p.fullName ASC, p.employeeCode ASC
SKIP $skip
LIMIT $limit;
~~~

Parameter names in Cypher begin with **$**. The application supplies values for these two parameters when executing the query. Parameters allow reusing the same Cypher statement across pages and avoid concatenating input values directly into the query string.

## Calculating offset from page and page size

APIs typically receive a page number and page size, whereas Cypher receives the number of rows to skip. With zero-based pagination:

\[
skip = page \times pageSize
\]

Example with a page size of 20:

| Page (0-based) | Skip | Limit | Fetched rows |
|---:|---:|---:|---|
| 0 | 0 | 20 | 1–20 |
| 1 | 20 | 20 | 21–40 |
| 2 | 40 | 20 | 41–60 |
| 3 | 60 | 20 | 61–80 |

If your product API uses 1-based page numbering, convert to a 0-based index before calculating offset: **skip = (pageNumber - 1) × pageSize**. Never mix the two conventions, as doing so will drop data from the first page or duplicate results across adjacent pages.

**skip** and **limit** values must be valid integers. Typically:

- **skip** must be greater than or equal to 0.
- **limit** must be greater than 0 for a page containing data.
- **page** must be greater than or equal to 0 if the API uses zero-based indexing.
- **pageSize** should have an application-enforced maximum cap to prevent a single request from asking for too much data.

Never trust the page size value directly from clients. Validate and cap it at the service or controller layer. When multiplying page by page size, use overflow-checked multiplication so the offset does not wrap to a negative value if inputs are too large.

## Declaring a custom query in the repository

Suppose the application needs to find people by active status. Minimal entity:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String employeeCode;

    private String fullName;
    private Boolean active;

    protected Person() {
    }

    public String getEmployeeCode() {
        return employeeCode;
    }

    public String getFullName() {
        return fullName;
    }

    public Boolean getActive() {
        return active;
    }
}
~~~

The repository declares a query accepting two pagination parameters:

~~~java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person)
        WHERE p.active = $active
        RETURN p
        ORDER BY p.fullName ASC, p.employeeCode ASC
        SKIP $skip
        LIMIT $limit
        """)
    List<Person> findPage(
        @Param("active") boolean active,
        @Param("skip") long skip,
        @Param("limit") long limit
    );

    @Query("""
        MATCH (p:Person)
        WHERE p.active = $active
        RETURN count(p)
        """)
    long countMatching(@Param("active") boolean active);
}
~~~

**findPage** returns only the Person nodes on the current page. **countMatching** uses the same filter condition without SKIP or LIMIT to count all matching results. Keep the WHERE condition identical between the data query and the count query so total pages match the paginated content.

In this example, **employeeCode** is assumed to be unique and stable. It acts as the secondary sort criterion after **fullName**. If you only sort by fullName, multiple people with the same name can change relative positions across calls; a person could then appear on two pages or be skipped.

## Binding $skip and $limit from Java

You can use a service to validate input, compute the offset, and assemble page content with the total result count:

~~~java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;

@Service
public class PersonSearchService {

    private static final int MAX_PAGE_SIZE = 100;

    private final PersonRepository people;

    public PersonSearchService(PersonRepository people) {
        this.people = people;
    }

    public Page<Person> findPeople(boolean active, int page, int pageSize) {
        if (page < 0) {
            throw new IllegalArgumentException("Page must be zero or greater");
        }

        if (pageSize < 1 || pageSize > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException("Page size is outside the allowed range");
        }

        long skip;
        try {
            skip = Math.multiplyExact((long) page, (long) pageSize);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException("Requested page offset is too large", ex);
        }

        List<Person> content = people.findPage(active, skip, pageSize);
        long total = people.countMatching(active);

        return new PageImpl<>(
            content,
            PageRequest.of(page, pageSize),
            total
        );
    }
}
~~~

The service performs these steps:

1. Rejects negative page numbers.
2. Rejects page sizes of 0 or above the application limit.
3. Computes **skip** as page times page size and checks for overflow.
4. Passes **skip** and **pageSize** to the custom query.
5. Executes the count query with the same filter condition.
6. Builds **Page<Person>** containing page content, page request metadata, and total element count.

The value **MAX_PAGE_SIZE = 100** is only an illustrative policy. Real systems must pick a limit based on entity size, returned graph breadth, database load, and UI requirements.

Example calling the service:

~~~java
Page<Person> firstPage = personSearchService.findPeople(true, 0, 20);
Page<Person> secondPage = personSearchService.findPeople(true, 1, 20);

List<Person> peopleInFirstPage = firstPage.getContent();
long totalPeople = firstPage.getTotalElements();
int totalPages = firstPage.getTotalPages();
~~~

The first page passes **page = 0**, **pageSize = 20**, so the query receives **skip = 0**, **limit = 20**. The second page passes **page = 1**, so the query receives **skip = 20**, **limit = 20**.

## Binding parameters in Neo4jClient

If you need query control in a custom repository layer, you can bind values using **Neo4jClient**:

~~~java
import java.util.List;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PersonPageReader {

    private final Neo4jClient neo4jClient;

    public PersonPageReader(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public List<PersonSummary> findPage(
            boolean active,
            long skip,
            long limit) {

        return neo4jClient.query("""
                MATCH (p:Person)
                WHERE p.active = $active
                RETURN p.employeeCode AS employeeCode,
                       p.fullName AS fullName
                ORDER BY p.fullName ASC, p.employeeCode ASC
                SKIP $skip
                LIMIT $limit
                """)
            .bind(active).to("active")
            .bind(skip).to("skip")
            .bind(limit).to("limit")
            .fetchAs(PersonSummary.class)
            .mappedBy((typeSystem, record) -> new PersonSummary(
                record.get("employeeCode").asString(),
                record.get("fullName").asString()
            ))
            .all();
    }
}
~~~

A DTO containing only the data needed for display:

~~~java
public record PersonSummary(
    String employeeCode,
    String fullName
) {
}
~~~

With **Neo4jClient**, each value is bound to its matching parameter name. This approach is useful when mapping records to DTOs, combining multiple queries, or implementing custom pagination logic. Validate **skip** and **limit** before binding just as when calling a repository.

## Always have a deterministic ORDER BY

Cypher does not guarantee result ordering if a query does not specify **ORDER BY**. Therefore, adding **SKIP** and **LIMIT** without sorting is insufficient for reliable pagination.

Unstable example:

~~~cypher
MATCH (p:Person)
RETURN p
SKIP $skip
LIMIT $limit;
~~~

The database can return rows in different orders across executions. A person may appear on the first page in one call and shift to another page in the next call.

More deterministic example:

~~~cypher
MATCH (p:Person)
RETURN p
ORDER BY p.fullName ASC, p.employeeCode ASC
SKIP $skip
LIMIT $limit;
~~~

Sort criteria should include a unique property or a combination of properties that uniquely determines node order. In the example, if two people share the same fullName, employeeCode distinguishes their positions.

If sorting by creation time, you can use the timestamp along with a stable ID as a secondary criterion:

~~~cypher
MATCH (p:Person)
RETURN p
ORDER BY p.createdAt DESC, p.employeeCode ASC
SKIP $skip
LIMIT $limit;
~~~

Filter conditions, ordering, and null-handling rules must also stay consistent across page calls. If a sort property can be null, decide where nodes missing that value should appear and express it explicitly in the query.

## Paginating when a query traverses relationships

A common mistake is applying **SKIP** and **LIMIT** after expanding a one-to-many relationship. When doing so, Cypher paginates over the joined rows rather than unique root nodes.

Suppose each person can have multiple skills:

~~~cypher
MATCH (p:Person)-[:HAS_SKILL]->(skill:Skill)
RETURN p, skill
ORDER BY p.fullName
SKIP $skip
LIMIT $limit;
~~~

If one person has five skills, that person occupies five rows. With **LIMIT 10**, the result might contain only a couple of people even when many others match. A subsequent page might even continue returning skills of the same person.

If the goal is to paginate people, deduplicate and paginate Person nodes first:

~~~cypher
MATCH (p:Person)-[:HAS_SKILL]->(:Skill)
WHERE p.active = $active
WITH DISTINCT p
ORDER BY p.fullName ASC, p.employeeCode ASC
SKIP $skip
LIMIT $limit
RETURN p;
~~~

**WITH DISTINCT p** establishes a set of unique root nodes before paginating. This query returns only Person, so the skills collection is not mapped from the result. If the page also needs skills, expand relationships after selecting the page:

~~~cypher
MATCH (p:Person)
WHERE p.active = $active
WITH DISTINCT p
ORDER BY p.fullName ASC, p.employeeCode ASC
SKIP $skip
LIMIT $limit

OPTIONAL MATCH (p)-[r:HAS_SKILL]->(skill:Skill)
RETURN p,
       collect(DISTINCT r) AS skillRelationships,
       collect(DISTINCT skill) AS skills
ORDER BY p.fullName ASC, p.employeeCode ASC;
~~~

This approach selects the page of Person nodes first, then collects the skills for each person on the page. If you need direct mapping to SDN entities, check your project version's custom result mapping rules for returned nodes, relationships, and collections. If you only need screen data, a DTO/projection with a list of skill names or codes often provides a clearer contract.

## The count query must match the page query

For **Page<T>**, the application typically needs total elements to calculate total pages. The count query must use the same filters as the data query and omit SKIP/LIMIT.

If filtering only on the Person node:

~~~cypher
MATCH (p:Person)
WHERE p.active = $active
RETURN count(p);
~~~

If filtering people through relationships:

~~~cypher
MATCH (p:Person)-[:WORKS_ON]->(project:Project)
WHERE project.status = $projectStatus
RETURN count(DISTINCT p);
~~~

Use **count(DISTINCT p)** when one Person can match multiple projects. Using **count(p)** over rows multiplied by relationships inflates the total element count beyond the number of unique Person nodes.

Example page query for the same condition:

~~~cypher
MATCH (p:Person)-[:WORKS_ON]->(project:Project)
WHERE project.status = $projectStatus
WITH DISTINCT p
ORDER BY p.fullName ASC, p.employeeCode ASC
SKIP $skip
LIMIT $limit
RETURN p;
~~~

The count query and content query must keep the same **project.status = $projectStatus** condition. If one applies an extra filter that the other lacks, totalElements and page content will be inconsistent.

Count queries can be expensive on large graphs or multi-relationship patterns. If the UI only needs to know whether a next page exists without needing total pages, consider fetching one extra element beyond the page size to determine **hasNext** instead of always running a count query. Choose the response shape based on actual API needs.

## Limitations of offset pagination

**SKIP/LIMIT** is easy to understand and suits lists requiring navigation to an arbitrary page. However, large offsets can consume significant resources because the database must locate and skip many rows before returning the requested slice. Deeper pages can become increasingly expensive.

Offset pagination can also drift when data changes between two requests. For example, a user reads page 0; before they request page 1, a new node is inserted at the start of the sort order. Using the same offset, a node can appear on both pages. If a node is deleted before the offset, another node can be skipped.

Risk mitigation measures:

- Use deterministic **ORDER BY** with a unique distinguishing criterion.
- Keep filter and sort conditions consistent across requests.
- Choose a moderate page size and cap the maximum page size.
- Avoid very deep offsets if data grows rapidly.
- For reports requiring a consistent snapshot, define an explicit snapshot strategy or data timestamp.
- For very large or continuously updated lists, consider keyset/cursor pagination.

### When should you switch to keyset pagination?

Keyset pagination uses the values of the last record on the previous page as an anchor for the next page. Example sorting by **fullName** and **employeeCode**:

~~~cypher
MATCH (p:Person)
WHERE p.active = $active
  AND (
      p.fullName > $lastFullName
      OR (
          p.fullName = $lastFullName
          AND p.employeeCode > $lastEmployeeCode
      )
  )
RETURN p
ORDER BY p.fullName ASC, p.employeeCode ASC
LIMIT $limit;
~~~

The application sends **lastFullName** and **lastEmployeeCode** from the last element of the previous page. The query only fetches nodes following that pair of values under the chosen ordering. This avoids skipping all rows before the offset, but requires the sort order to be representable as a cursor and the API to manage cursors properly.

The first page has no cursor yet, so it needs a query variant without the anchor condition or a condition explicitly designed for an empty cursor. Do not use empty strings or arbitrary defaults if they distort data ordering.

## Do not bind property names or sort directions as parameters

Cypher parameters substitute **values**, not property names, labels, relationship types, or syntax keywords. For example, the following does not make ORDER BY dynamic based on the parameter value:

~~~cypher
MATCH (p:Person)
RETURN p
ORDER BY $sortProperty
SKIP $skip
LIMIT $limit;
~~~

Here **$sortProperty** is treated as a constant parameter value for every row, not a property name read from each node. Some Cypher versions support dynamic property access syntax such as **p[$sortProperty]**; check compatibility and restrict property choices using an application whitelist. Parameters still cannot arbitrarily substitute syntax keywords or directions such as **ASC**/**DESC**, labels, or relationship types. Never concatenate arbitrary content from requests directly into Cypher.

With a small set of fixed options, you can create separate query methods or templates for each supported ordering. If building dynamic Cypher with Neo4jClient, only assemble syntax fragments taken from an internal whitelist; all data values must still be bound via parameters.

## Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using SKIP/LIMIT without ORDER BY | Unstable results across pages | Sort by properties and add a unique key as a secondary criterion |
| Computing skip as page times pageSize when page is 1-based | Skips the wrong number of rows | Convert page to 0-based before computing |
| Allowing arbitrary pageSize | Requests can load excessive amounts of data | Validate page size and enforce a maximum cap |
| Not checking integer overflow when computing offset | Offset can become an invalid value | Use overflow-checked multiplication |
| Paginating after a one-to-many MATCH | One root node occupies multiple rows | WITH DISTINCT root node before SKIP/LIMIT |
| Count query using count(*) after relationships | Total element count is inflated | Use count(DISTINCT root) |
| Count query has different filters than content query | TotalElements mismatches data | Synchronize filter conditions between both queries |
| Expecting relationship collections to auto-load when only RETURNing root node | Entity lacks related data | Return relationships and endpoints or use a DTO |
| Binding a property name as a parameter value | Query does not sort dynamically as expected | Choose syntax from a whitelist or use dedicated queries |
| Using very deep offsets on a large graph | Query latency increases | Consider keyset/cursor pagination |

## Hands-on exercise

Given a Person entity with properties **employeeCode**, **fullName**, and **active**, complete the following:

1. Write custom Cypher filtering active people, sorting by fullName and employeeCode, and using **SKIP $skip** and **LIMIT $limit**.
2. Declare a repository method accepting **skip** and **limit** via **@Param**.
3. Write a service accepting page and pageSize, validating inputs, computing the offset, and calling the repository.
4. Write a count query with the same filter condition and build a **Page<Person>** result.
5. Test page 0, page 1, the last page, and a page beyond total pages; verify content and metadata.
6. Create a graph where one person has multiple Skills; compare paginating directly on relationship rows against paginating on **WITH DISTINCT p**.
7. Write a query counting people across relationships with **count(DISTINCT p)** and compare with **count(p)**.
8. Add relationship collection expansion after the root-node pagination step or map results to a DTO.
9. Try inserting a new node before the current position between two requests and observe the effect on offset pagination.
10. Design a cursor based on fullName and employeeCode and explain when keyset pagination is a better fit.

When implementing custom Cypher pagination in Spring Data Neo4j, bind **$skip** and **$limit** from validated values, sort results in a deterministic order, and keep the count query consistent with the content query. If the graph has multiple relationships, select the unique set of root nodes before applying the offset so each page accurately represents the number of entities the API promises to return.
