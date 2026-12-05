# Controlling Labels, Relationship Types, and Dynamic Query Structure

## Objectives

After this lesson, you will be able to:

- Distinguish data values from Cypher structural elements such as labels, relationship types, property keys, and relationship directions.
- Explain why binding a normal parameter cannot directly substitute every element in a pattern.
- Use dynamic labels and dynamic relationship types in Neo4j 5.26 and later.
- Restrict allowed labels, relationship types, and properties through an application-layer allowlist.
- Use `Neo4jClient` to bind parameters and execute queries with dynamic tokens safely.
- Organize fixed query templates when relationship direction or statement structure must vary.
- Prevent Cypher injection, cross-tenant data exposure, and over-privileged access.
- Test dynamic queries, access permissions, and performance across Neo4j versions.

## 1. What Are Labels, Relationship Types, and Query Structure?

In Neo4j, a label categorizes a node, while a relationship type describes the kind of connection between two nodes. A node can carry multiple labels, whereas each relationship has exactly one type.

Example:

~~~cypher
(:Person {personId: 'p-100'})
    -[:REPORTS_TO {since: date('2024-01-01')}]->
(:Person {personId: 'p-200'})
~~~

In this pattern:

- `Person` is the node label.
- `REPORTS_TO` is the relationship type.
- `personId` and `since` are property keys.
- `'p-100'`, `'p-200'`, and the date are data values.
- The arrow `->` is the relationship direction.

An application may need to query different node types or relationship types depending on the feature. For example, an admin screen may allow searching `Person` or `Team`, while a relationship graph screen may allow choosing `KNOWS` or `REPORTS_TO`.

Risk arises when the application concatenates request data directly into a Cypher string. If a value is inserted into a syntactic position, a user can alter the pattern or inject unexpected clauses.

Three layers of control must be distinguished:

1. **Parameter binding:** keeps data values separate from the query.
2. **Allowlist:** permits the application to select only the labels, types, and properties defined by business rules.
3. **Database authorization:** restricts the Neo4j account to reading or writing only the necessary portion of the graph.

Parameter binding prevents data from becoming query syntax. The allowlist determines whether a selection is valid for the business domain. Database permissions limit blast radius if the application contains a bug.

## 2. Standard Parameters Do Not Directly Substitute Labels or Relationship Types

For ordinary data, always use parameters:

~~~cypher
MATCH (p:Person)
WHERE p.personId = $personId
RETURN p
~~~

The `personId` value is bound separately at execution time. There is no need to concatenate values into the query string.

However, the following syntax is invalid:

~~~cypher
MATCH (n:$label)
RETURN n
~~~

The `$label` parameter is placed in a label token position in the standard parameter form. Cypher does not interpret it as a label name.

Similarly, this syntax is also invalid:

~~~cypher
MATCH (a)-[r:$relationshipType]->(b)
RETURN a, r, b
~~~

The reason is that labels and relationship types in patterns are structural elements of the query. Property value binding like `$personId` does not automatically apply to every syntactic construct.

Starting with Neo4j 5.26, Cypher added dynamic label and dynamic relationship type syntax. This syntax lets you express dynamic tokens via expressions and parameters without concatenating query strings.

## 3. Using Dynamic Labels and Relationship Types Since Neo4j 5.26

### Dynamic Labels in `MATCH`

Syntax:

~~~cypher
MATCH (n:$($label))
RETURN n
~~~

`$label` is a parameter evaluated inside the `$()` expression to determine which label to match.

Example:

~~~cypher
MATCH (n:$($label))
WHERE n.tenantId = $tenantId
  AND n.externalId = $externalId
RETURN n.externalId AS id,
       n.displayName AS displayName
~~~

The application binds three values: `label`, `tenantId`, and `externalId`. The label is passed using dynamic token syntax; the other two values are standard property parameters.

### Dynamic Relationship Types in `MATCH`

Syntax:

~~~cypher
MATCH (a)-[r:$($relationshipType)]->(b)
RETURN a, type(r) AS relationshipType, b
~~~

Example:

~~~cypher
MATCH (source:Person {
    tenantId: $tenantId,
    personId: $sourceId
})-[r:$($relationshipType)]->(target:Person {
    tenantId: $tenantId
})
RETURN target.personId AS targetId,
       type(r) AS relationshipType
~~~

The `relationshipType` parameter selects the relationship type at runtime. The relationship direction is still determined by the `->` pattern.

The dynamic expression must evaluate to a `STRING NOT NULL` or a list of non-null strings. For a single relationship pattern, a relationship has exactly one type; passing a list with multiple types will not match any relationship. In typical use cases, bind a single string obtained from `RelationshipKind`.

Dynamic token syntax does not mean every user-submitted string should be accepted. The application must still validate the selection against permissions and business rules before binding.

### Dynamic Labels and Relationship Types in `CREATE` or `MERGE`

Neo4j 5.26 and later also support dynamic tokens in `CREATE` and `MERGE`.

~~~cypher
CREATE (n:$($label) {
    tenantId: $tenantId,
    externalId: $externalId,
    displayName: $displayName
})
RETURN labels(n) AS labels,
       n.externalId AS externalId
~~~

~~~cypher
MATCH (a:Person {
    tenantId: $tenantId,
    personId: $sourceId
})
MATCH (b:Person {
    tenantId: $tenantId,
    personId: $targetId
})
MERGE (a)-[r:$($relationshipType)]->(b)
ON CREATE SET r.createdAt = $createdAt
RETURN type(r) AS relationshipType
~~~

For write operations, allowlists and authorization are especially important. A syntactically valid label or relationship type may still not be permitted to be created in the current use case.

Dynamic token syntax was introduced in Neo4j 5.26. If the application must run on older servers, use fixed query templates selected from an allowlist; never fall back to concatenating request data into Cypher.

## 4. Allowlisting Labels at the Application Layer

Suppose an API supports searching two node types: `Person` and `Team`. Represent this choice with an enum:

~~~java
import java.util.Arrays;

public enum NodeKind {

    PERSON("Person"),
    TEAM("Team");

    private final String label;

    NodeKind(String label) {
        this.label = label;
    }

    public String label() {
        return label;
    }

    public static NodeKind fromApi(String value) {
        return Arrays.stream(values())
            .filter(kind -> kind.name().equalsIgnoreCase(value))
            .findFirst()
            .orElseThrow(() ->
                new IllegalArgumentException("Unsupported node kind")
            );
    }
}
~~~

The API receives a business selection such as `PERSON`. The application converts it into the enum and retrieves the fixed label from the enum.

Never use `request.getLabel()` directly as a query label. For example:

~~~java
// Unsafe: the request directly determines the query structure.
String query = "MATCH (n:" + request.getLabel() + ") RETURN n";
~~~

Instead, map the input value to a validated selection:

~~~java
NodeKind kind = NodeKind.fromApi(request.getKind());
String label = kind.label();
~~~

If the value is not in the allowlist, reject the request before sending a query. Do not try to "sanitize" by stripping spaces or punctuation and continuing to use arbitrary token names; that approach can turn an invalid input into an unintended selection.

An allowlist also bounds business scope. An application account might have permission to query `Person` and `Team`, but that does not mean a public search API should be able to select internal labels such as `Credential`, `AuditRecord`, or `PaymentSecret`.

## 5. Binding Dynamic Labels with `Neo4jClient`

`Neo4jClient` provides a fluent API to bind parameters to a query. The example below assumes the searched node types all share `tenantId`, `externalId`, and `displayName`.

~~~java
import java.util.Collection;
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class GraphSearchRepository {

    private final Neo4jClient client;

    public GraphSearchRepository(Neo4jClient client) {
        this.client = client;
    }

    public Collection<Map<String, Object>> search(
            NodeKind kind,
            String tenantId,
            String searchText,
            int requestedLimit
    ) {
        int limit = Math.max(1, Math.min(requestedLimit, 100));

        return client.query("""
                MATCH (n:$($label))
                WHERE n.tenantId = $tenantId
                  AND n.displayName CONTAINS $searchText
                RETURN n.externalId AS id,
                       n.displayName AS displayName
                ORDER BY displayName
                LIMIT $limit
                """)
            .bind(kind.label()).to("label")
            .bind(tenantId).to("tenantId")
            .bind(searchText).to("searchText")
            .bind(limit).to("limit")
            .fetch()
            .all();
    }
}
~~~

Key points to note:

- The query template remains explicitly declared in code.
- `label` comes from an allowlisted enum.
- `tenantId`, `searchText`, and `limit` are bound as data.
- Results return only the two required fields rather than the entire node.
- `limit` is capped at the application layer to prevent requests from fetching excessive amounts of data.

This example assumes the same property contract for `Person` and `Team`. If labels have different property structures, define separate DTOs and query templates per type rather than assuming every node shares the same schema.

## 6. Allowlisting Relationship Types

Create a dedicated enum for the relationship types a use case is allowed to query:

~~~java
import java.util.Arrays;

public enum RelationshipKind {

    KNOWS("KNOWS"),
    REPORTS_TO("REPORTS_TO");

    private final String type;

    RelationshipKind(String type) {
        this.type = type;
    }

    public String type() {
        return type;
    }

    public static RelationshipKind fromApi(String value) {
        return Arrays.stream(values())
            .filter(kind -> kind.name().equalsIgnoreCase(value))
            .findFirst()
            .orElseThrow(() ->
                new IllegalArgumentException(
                    "Unsupported relationship kind"
                )
            );
    }
}
~~~

The repository can accept this enum and bind the type:

~~~java
public Collection<Map<String, Object>> findOutgoingPeople(
        RelationshipKind relationshipKind,
        String tenantId,
        String sourcePersonId
) {
    return client.query("""
            MATCH (source:Person {
                tenantId: $tenantId,
                personId: $sourcePersonId
            })-[r:$($relationshipType)]->(target:Person {
                tenantId: $tenantId
            })
            RETURN target.personId AS targetId,
                   type(r) AS relationshipType
            ORDER BY targetId
            """)
        .bind(relationshipKind.type()).to("relationshipType")
        .bind(tenantId).to("tenantId")
        .bind(sourcePersonId).to("sourcePersonId")
        .fetch()
        .all();
}
~~~

The enum prevents the API from selecting a relationship type outside the feature's scope. Dynamic token syntax keeps the type inside a parameter instead of concatenating it into the query string.

Clearly define what each relationship type means. For example, `REPORTS_TO` may be allowed in an org-chart screen, while `OWNS_CREDENTIAL` must never appear in a public relationship lookup even if the query could execute it.

## 7. Relationship Direction and Other Structural Query Parts

Dynamic relationship types only make the type dynamic. Relationship direction remains part of the pattern:

- `-[r:TYPE]->` is outgoing.
- `<-[r:TYPE]-` is incoming.
- `-[r:TYPE]-` is undirected.

You cannot bind an ordinary parameter to change `->` into `<-`. If the API allows choosing direction, convert the selection into an enum and pick one of the fixed query templates.

Example:

~~~java
public enum TraversalDirection {
    OUTGOING,
    INCOMING,
    UNDIRECTED
}
~~~

~~~java
private static final String OUTGOING_QUERY = """
    MATCH (source:Person {
        tenantId: $tenantId,
        personId: $personId
    })-[r:$($relationshipType)]->(target:Person {
        tenantId: $tenantId
    })
    RETURN target.personId AS targetId,
           type(r) AS relationshipType
    """;

private static final String INCOMING_QUERY = """
    MATCH (source:Person {
        tenantId: $tenantId,
        personId: $personId
    })<-[r:$($relationshipType)]-(target:Person {
        tenantId: $tenantId
    })
    RETURN target.personId AS targetId,
           type(r) AS relationshipType
    """;

private static final String UNDIRECTED_QUERY = """
    MATCH (source:Person {
        tenantId: $tenantId,
        personId: $personId
    })-[r:$($relationshipType)]-(target:Person {
        tenantId: $tenantId
    })
    RETURN target.personId AS targetId,
           type(r) AS relationshipType
    """;

private static String queryFor(TraversalDirection direction) {
    return switch (direction) {
        case OUTGOING -> OUTGOING_QUERY;
        case INCOMING -> INCOMING_QUERY;
        case UNDIRECTED -> UNDIRECTED_QUERY;
    };
}

public Collection<Map<String, Object>> findPeople(
        TraversalDirection direction,
        RelationshipKind relationshipKind,
        String tenantId,
        String personId
) {
    return client.query(queryFor(direction))
        .bind(relationshipKind.type()).to("relationshipType")
        .bind(tenantId).to("tenantId")
        .bind(personId).to("personId")
        .fetch()
        .all();
}
~~~

`queryFor` simply selects among three constant query strings in source code. No part of the request is appended to the query string.

The same approach applies to other structural options such as:

- With or without `OPTIONAL MATCH`.
- One of several predefined path patterns.
- One of the supported sort orders.
- One of the controlled `UNION` branches.
- One of the procedures or clauses permitted by the application.

When a query has many structural combinations, build a query builder backed by enum choices or use an appropriate Cypher DSL. Never create an arbitrary query language by accepting raw Cypher fragments from the client.

## 8. Dynamic Property Keys and Sorting

Property keys also require special handling. Syntax like the following is invalid:

~~~cypher
MATCH (n:Person)
WHERE n.$propertyName = $value
RETURN n
~~~

Cypher supports dynamic property access using square brackets:

~~~cypher
MATCH (n:Person)
WHERE n[$propertyName] = $value
RETURN n.personId AS personId
~~~

With Neo4j supporting dynamic property access, `$propertyName` is a bound value. When updating:

~~~cypher
MATCH (n:Person {
    tenantId: $tenantId,
    personId: $personId
})
SET n[$propertyName] = $value
RETURN n.personId AS personId
~~~

However, clients must not be allowed to freely choose arbitrary properties. Restrict them using an enum:

~~~java
public enum EditablePersonProperty {

    DISPLAY_NAME("displayName"),
    STATUS("status");

    private final String propertyName;

    EditablePersonProperty(String propertyName) {
        this.propertyName = propertyName;
    }

    public String propertyName() {
        return propertyName;
    }
}
~~~

Do not allow requests to update fields such as `tenantId`, `ownerId`, `createdBy`, `role`, or security metadata through a generic property-update endpoint. Those fields require dedicated use cases and explicit authorization.

For `ORDER BY`, you can use a dynamic property expression like `n[$sortProperty]`, provided only a defined list of properties is permitted. If ascending/descending order is needed, map the direction to an enum and select a fixed query template or expression; never concatenate `ASC` or `DESC` directly from the request.

## 9. Repository `@Query` or `Neo4jClient`?

Repository queries are well suited when the pattern and node types are known in advance:

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

// Assumes Person is a @Node entity in the same package.
public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {
            tenantId: $tenantId,
            personId: $personId
        })
        RETURN p
        """)
    Optional<Person> findPerson(
        @Param("tenantId") String tenantId,
        @Param("personId") String personId
    );
}
~~~

The values `tenantId` and `personId` are bound as parameters. The `Person` label is fixed in the query.

When dynamic labels or relationship types are needed, `Neo4jClient` is usually a better fit because the service can choose the query template, bind dynamic tokens, and map results as required.

| Approach | When to Use | Required Controls |
|---|---|---|
| Repository `@Query` | Fixed pattern, methods tied to a domain entity | Bind all data values |
| `Neo4jClient` with dynamic tokens | Label/type varies within an allowlist, server supports Neo4j 5.26+ | Enum allowlist, bind tokens and properties |
| Multiple fixed query templates | Older server or varying pattern/direction structure | Select template only from an enum or internal map |
| Cypher DSL / query builder | Queries with many application-constructed structural combinations | Builder accepts only validated components |

Regardless of which API is used, never allow users to submit raw queries, raw patterns, or arbitrary procedure names.

## 10. Cypher Injection and Unsafe Implementations

### Concatenating Labels or Relationship Types into the Query

Do not do this:

~~~java
String query = "MATCH (n:" + request.label() + ") RETURN n";
return client.query(query).fetch().all();
~~~

When request data is concatenated directly into a query, users can influence Cypher structure. Checking that a string is non-empty or stripping a few characters is not a reliable defense.

Use dynamic token parameters on Neo4j 5.26+:

~~~java
return client.query("""
        MATCH (n:$($label))
        WHERE n.tenantId = $tenantId
        RETURN n.externalId AS id
        """)
    .bind(validatedKind.label()).to("label")
    .bind(tenantId).to("tenantId")
    .fetch()
    .all();
~~~

Or select a fixed query template via an allowlist when the server does not support dynamic tokens.

### Concatenating Property Values into the Query

Do not do this:

~~~java
String query = "MATCH (p:Person {name: '" + request.name() + "'}) RETURN p";
~~~

Instead do this:

~~~java
client.query("""
        MATCH (p:Person {name: $name})
        RETURN p.personId AS personId
        """)
    .bind(request.name()).to("name")
    .fetch()
    .all();
~~~

### Accepting Raw Queries from Clients

Do not build APIs like:

~~~json
{
  "cypher": "MATCH (n) RETURN n"
}
~~~

Public APIs should accept strongly typed filters such as `nodeKind`, `relationshipKind`, `direction`, `searchText`, and `limit`. The server is responsible for constructing queries from validated selections.

### Manually Escaping Identifiers with Backticks

Cypher allows backticks to quote identifiers. However, manually concatenating identifiers and escaping backticks is prone to edge-case bugs with Unicode or special characters. Avoid this technique when parameterized dynamic tokens or fixed query templates can be used.

## 11. Parameterization Does Not Replace Authorization

A query with parameter binding can still access unauthorized data if the database account has overly broad privileges or the query omits authorization conditions.

In multi-tenant applications, obtain the tenant ID from the authenticated security context rather than from a request body field the client can tamper with.

~~~java
public Collection<Map<String, Object>> findPeople(
        NodeKind kind,
        SearchRequest request
) {
    String tenantId = currentTenant.requireTenantId();

    return graphSearchRepository.search(
        kind,
        tenantId,
        request.searchText(),
        request.limit()
    );
}
~~~

The query must include the tenant scope in its pattern or filter predicate:

~~~cypher
MATCH (p:Person {
    tenantId: $tenantId,
    personId: $personId
})
RETURN p.personId AS personId,
       p.displayName AS displayName
~~~

Do not rely on dynamic labels for tenant isolation. Two tenants may share the `Person` label; tenant boundaries must be enforced via a tenant key and/or the database authorization model.

### Applying Least Privilege in Neo4j

Neo4j supports role-based access control with read, graph traversal, and write privileges. On versions/editions supporting graph privileges, permissions can be restricted by label, relationship type, and property.

Illustrative example for an account that only reads `Person` nodes:

~~~cypher
GRANT ACCESS
ON DATABASE neo4j
TO app_reader;

GRANT TRAVERSE
ON GRAPH neo4j NODES Person
TO app_reader;

GRANT TRAVERSE
ON GRAPH neo4j RELATIONSHIPS KNOWS
TO app_reader;

GRANT READ {personId, displayName, tenantId}
ON GRAPH neo4j NODES Person
TO app_reader;
~~~

Exact syntax and privilege support depend on your deployed Neo4j version and edition. Verify supported privileges in your actual environment before placing them in migrations.

Runtime application accounts should not by default hold schema administration rights, permissions to create new labels/types, database deletion rights, or permission to execute arbitrary procedures. Separate read and write credentials if the application runs workloads with differing privilege requirements.

## 12. Result Limits and Dynamic Query Performance

Dynamic labels and relationship types allow query template reuse, yet they do not guarantee identical performance across all patterns.

Keep in mind:

- Limit results with `LIMIT` and use pagination when needed.
- Avoid `RETURN n` if the client only needs a few properties.
- Create appropriate indexes for frequently filtered properties such as `tenantId`, `personId`, or `externalId`.
- Use `EXPLAIN` and `PROFILE` to inspect the actual execution plan on your running Neo4j version.
- Compare dynamic queries against fixed-label/type queries on high-traffic query paths.
- Avoid unbounded projections or unbounded traversal depths driven by request data.
- Configure timeouts and concurrency limits for resource-intensive graph operations.

Dynamic token syntax does not eliminate search cost. In particular, the implementation and index utilization of dynamic labels/types can vary across Neo4j versions. Measure using query plans and production-like data instead of guessing from syntax.

Current Cypher documentation describes the following planner milestones for dynamic `MATCH`:

| Neo4j Version | Documented Planner Behavior |
|---|---|
| 5.26 through 2025.07 | Does not yet leverage index scan/seek for dynamic tokens; planner must fall back to `AllNodesScan` |
| 2025.08 through 2025.10 | Can use token lookup index for dynamic labels/types, but not yet indexes on property values |
| 2025.11 onward | Can use exact seek on range indexes for property values; does not yet support full-text/spatial seeks, index-backed order, or combining multiple index seeks for multiple dynamic labels |

This describes `MATCH` planner behavior in current version documentation; verify against your exact server version and application query plans before drawing conclusions for a specific workload.

If a use case only supports two fixed labels and requires predictable performance, two static query templates may be easier to optimize than one generic dynamic query. Choose based on the number of token types, maintainability, and benchmark results.

## 13. Troubleshooting Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| `MATCH (n:$label)` throws a syntax error | Parameter used directly in the label position | Use `MATCH (n:$($label))` on Neo4j 5.26+ |
| Dynamic token reports unsupported | Neo4j server is older than the required version | Use fixed query templates selected from an allowlist |
| Query runs but returns no results | Label or relationship type does not match stored data | Check enum mapping and actual tokens |
| User can pick an unauthorized node type | Missing application-layer allowlist | Map request to an enum and reject unknown values |
| Query returns another tenant's data | Missing tenant predicate or tenant taken from untrusted request | Obtain tenant from security context and check all patterns |
| `n.$property` throws an error | Property key written like an ordinary parameter | Use `n[$property]` if supported, paired with an allowlist |
| Query changes when given unusual input | Input string concatenated into query structure | Use parameters or fixed templates |
| Dynamic query is slower than expected | Planner does not pick the same plan/index as a static query | Run `PROFILE`, add indexes, and benchmark |
| Account can write out-of-scope labels/types | Database privileges are too broad | Restrict `CREATE`, `SET LABEL`, and relationship type privileges |
| API returns too much data | Missing `LIMIT`, pagination, or field projection | Cap output size and return only needed fields |

## 14. Security Testing for Dynamic Queries

A test suite should verify both selection validity and data boundaries:

1. Valid enum values produce the expected query and return expected results.
2. Labels outside the allowlist are rejected before calling `Neo4jClient`.
3. Relationship types outside the allowlist are rejected.
4. Invalid directions cannot be used to construct queries.
5. Search strings containing quotes or Cypher characters are treated strictly as data values.
6. `tenantId` from the security context is bound into every query requiring tenant isolation.
7. Users cannot request sensitive properties via a dynamic property endpoint.
8. The `limit` cap is enforced even when the request supplies a very large number.
9. Read-only accounts cannot execute write operations.
10. Dynamic queries run against the exact Neo4j version supported by the application.

Example unit test for an allowlist:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class NodeKindTest {

    @Test
    void acceptsSupportedKind() {
        assertThat(NodeKind.fromApi("PERSON"))
            .isEqualTo(NodeKind.PERSON);
    }

    @Test
    void rejectsUnknownKind() {
        assertThatThrownBy(() ->
            NodeKind.fromApi("AUDIT_RECORD")
        ).isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

Unit tests validate input selection. Integration tests with Neo4j verify that dynamic token syntax is supported by the server and the query returns the right graph. Authorization tests must run with actual credentials/roles rather than merely mocking repositories.

## 15. Pre-Release Checklist for Dynamic Queries

- [ ] All data values are bound as parameters.
- [ ] Labels and relationship types come exclusively from an allowlist.
- [ ] Dynamic token syntax is used only when supported by the Neo4j server.
- [ ] Direction and clauses are selected from fixed query templates.
- [ ] Dynamic property keys are restricted per use case.
- [ ] No raw Cypher or raw patterns are accepted from clients.
- [ ] Tenant ID comes from a trusted security context.
- [ ] Queries return only properties the caller is permitted to see.
- [ ] The Neo4j account adheres to least privilege.
- [ ] Appropriate `LIMIT`, pagination, and timeouts are enforced.
- [ ] `EXPLAIN`/`PROFILE` have been checked on production-like data.
- [ ] Allowlist unit tests and integration tests exist on the target Neo4j version.

## 16. Hands-On Exercise

Build a graph search API for an application with two labels `Person`, `Team` and two relationship types `KNOWS`, `REPORTS_TO`.

Steps:

1. Create a `NodeKind` enum with the two allowed labels.
2. Create a `RelationshipKind` enum with the two allowed types.
3. Create a `TraversalDirection` enum for outgoing, incoming, and undirected.
4. Write an API accepting node kind, search keyword, and result limit.
5. Use `Neo4jClient` and dynamic label syntax to search nodes.
6. Write a dynamic relationship type query to find neighbors of a `Person`.
7. Select relationship direction using three fixed query templates.
8. Obtain tenant ID from the security context and bind it into every query.
9. Enforce a maximum cap of 100 results.
10. Write tests rejecting labels/types not in the allowlist.
11. Test a search string containing quotes and confirm it does not alter the query.
12. Run integration tests on Neo4j 5.26+ and compare against static query templates.
13. Use `PROFILE` to compare execution plans and timings.
14. Create a read-only role and verify that account cannot write to the graph.

Self-check questions:

- Why is `MATCH (n:$label)` not a valid way to bind a label?
- From which Neo4j version is `MATCH (n:$($label))` supported?
- Do dynamic tokens replace the need for an allowlist?
- Why does relationship direction require separate query templates?
- When should you use `@Query` vs. `Neo4jClient`?
- Which syntax is used to access dynamic property keys?
- How do parameterization and authorization differ?
- Why must the tenant ID come from the security context?
- How can RBAC restrict privileges by label and relationship type?
- What should you inspect with `EXPLAIN` and `PROFILE` before releasing?

## Conclusion

Controlling labels, relationship types, and query structure requires cleanly separating Cypher tokens from data values. Parameter binding is the default choice for property values. Starting in Neo4j 5.26, dynamic token syntax `:$($label)` and `:$($relationshipType)` enables dynamic labels/types without concatenating query strings. Applications still need allowlists to constrain selections to business rules.

For relationship direction and other structural elements, choose among fixed query templates or a query builder that accepts only validated components. Combining `Neo4jClient` binding, tenant scoping, RBAC least privilege, result limits, and testing on the target server version ensures dynamic queries remain secure and operable.

## References

- [Neo4j Cypher Manual: Parameters](https://neo4j.com/docs/cypher-manual/current/syntax/parameters/)
- [Neo4j Cypher Manual: MATCH with dynamic node labels and relationship types](https://neo4j.com/docs/cypher-manual/25/clauses/match/)
- [Neo4j Cypher Manual: CREATE with dynamic node labels and relationship types](https://neo4j.com/docs/cypher-manual/current/clauses/create/)
- [Neo4j Cypher Manual: MERGE with dynamic node labels and relationship types](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)
- [Neo4j Java Driver Manual: Further query mechanisms](https://neo4j.com/docs/java-manual/current/query-advanced/)
- [Spring Data Neo4j: Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Neo4j Operations Manual: Role-based access control](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-privileges/)
- [Neo4j Operations Manual: Write privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/privileges-writes/)
