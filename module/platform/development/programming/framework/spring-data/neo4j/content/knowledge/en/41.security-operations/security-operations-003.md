# Parameter Binding to Prevent Cypher Injection

Cypher injection occurs when user-controlled data is concatenated directly into a query string, causing Neo4j to parse that data as part of the Cypher syntax. An attacker can alter filter conditions, broaden read scope, or inject write/delete operations if the database account has the corresponding privileges.

The fundamental defense is to **keep the query fixed and pass data via query parameters**. Spring Data Neo4j (SDN) supports parameters in `@Query`; `Neo4jClient` supports `.bind()` and `.bindAll()`; and the Neo4j Java Driver accepts a parameter `Map` when executing a query. Neo4j treats bound values strictly as data and does not parse their string contents as Cypher syntax.

## 1. How Does Cypher Injection Form?

Suppose a service looks up a person by email. An unsafe string concatenation approach:

```java
String cypher = "MATCH (p:Person) WHERE p.email = '" + email + "' RETURN p";
```

If the input is a normal email, the query works as expected. But if the input contains quotes and Cypher syntax such as:

```text
' OR true //
```

The concatenated string becomes:

```cypher
MATCH (p:Person) WHERE p.email = '' OR true //' RETURN p
```

The `OR true` condition causes the filter to match every `Person`; `//` comments out the rest of the line. An input meant to be just an email has altered the query's structure.

The impact depends on the query and the privileges of the Neo4j connection account. Injection can expose data, bypass tenant filters, modify nodes/relationships, or delete the graph. Therefore, never concatenate any untrusted data into a query string.

## 2. Query Parameters Separate Syntax from Data

Rewrite the query using a placeholder:

```cypher
MATCH (p:Person)
WHERE p.email = $email
RETURN p;
```

The `email` value is sent separately at execution time. If the value is `' OR true //`, Neo4j compares the email property against that exact literal string. Quotes, keywords, and comment markers inside the value never become query syntax.

Keeping the query template stable also allows Neo4j to reuse the execution plan across calls that differ only in parameter values. Thus, parameterization simultaneously supports security and query plan reuse; you should not rely on auto-parameterization as a substitute for explicit binding in application code.

The two parts are kept separate:

| Component | Example | Source |
|---|---|---|
| Query template | `MATCH (p:Person) WHERE p.email = $email RETURN p` | Application code, reviewed and version-controlled |
| Parameter | `email = "alice@example.com"` | Request, message, or validated business data |

Parameters must be written directly using the `$name` syntax. Do not put placeholders inside quotes:

```cypher
// Correct: email is a parameter
MATCH (p:Person {email: $email}) RETURN p;

// Wrong: this is the literal string "$email", not a parameter
MATCH (p:Person {email: '$email'}) RETURN p;
```

The parameter name is separate from its value. For example, `$email` is the placeholder name; the string bound to `email` can contain any characters valid for Neo4j's data types.

## 3. Using Parameters in Spring Data Neo4j `@Query`

In repositories, declare static Cypher and bind values with `@Param`:

```java
import java.util.Collection;
import java.util.List;
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, Long> {

    @Query("""
        MATCH (p:Person {email: $email})
        RETURN p
        """)
    Optional<Person> findByEmail(@Param("email") String email);
}
```

Minimal entity used in the examples:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {
    @Id
    @GeneratedValue
    private Long id;

    private String code;
    private String email;
    private String name;

    protected Person() {
    }

    public Person(String code, String email) {
        this.code = code;
        this.email = email;
    }

    public String getCode() { return code; }
    public String getEmail() { return email; }
    public String getName() { return name; }
}
```

Because `Person.id` uses `@GeneratedValue`, the repository declares its ID type as `Long`. The `@Query` methods above can reside in the same interface.

`@Param("email")` links the Java parameter to the `$email` placeholder. Declaring it explicitly avoids depending on parameter names being preserved in bytecode. Without `@Param`, Spring Data can still resolve parameter names if the project is compiled with the `-parameters` flag; the Spring Boot Maven/Gradle plugins typically configure this option.

Do not use legacy parameter syntax `${email}` or `{email}` for new queries. Since Neo4j 4.0, Cypher parameter syntax is `$email`.

Multiple parameters can be bound in the same query:

```java
@Query("""
    MATCH (p:Person)
    WHERE p.status = $status
      AND p.email IN $emails
    RETURN p
    ORDER BY p.name
    """)
List<Person> findByStatusAndEmails(
    @Param("status") String status,
    @Param("emails") Collection<String> emails
);
```

The email collection is passed as a list value. Do not join elements into a string like `'a@example.com','b@example.com'` to place inside `IN`.

## 4. Using `Neo4jClient.bind()` and `bindAll()`

`Neo4jClient` provides a fluent API to bind values to a query:

```java
import java.util.List;
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PersonLookup {
    private final Neo4jClient neo4jClient;

    public PersonLookup(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public List<Map<String, Object>> findByEmail(String email) {
        return neo4jClient.query("""
                MATCH (p:Person {email: $email})
                RETURN p.code AS code, p.name AS name
                """)
            .bind(email).to("email")
            .fetch()
            .all();
    }
}
```

The query string never changes with `email`. `.bind(email).to("email")` binds the value to `$email`; `.fetch().all()` returns result rows as maps.

When there are multiple parameters, you can use `.bindAll()`:

```java
Map<String, Object> parameters = Map.of(
    "status", "ACTIVE",
    "codes", List.of("P-100", "P-200")
);

List<Map<String, Object>> rows = neo4jClient.query("""
        MATCH (p:Person)
        WHERE p.status = $status
          AND p.code IN $codes
        RETURN p.code AS code, p.name AS name
        ORDER BY p.name
        """)
    .bindAll(parameters)
    .fetch()
    .all();
```

Key names in the map must match placeholders in the query. `Neo4jClient` does not automatically validate that every placeholder has been bound or that there are no unused keys; the driver will raise an error at execution time if a required parameter is missing.

## 5. Binding Parameters with the Neo4j Java Driver

If the application uses the Driver directly, pass the query and parameter map as two separate arguments:

```java
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;

public List<String> findNamesByEmail(Driver driver, String email) {
    try (Session session = driver.session()) {
        return session.run("""
                MATCH (p:Person {email: $email})
                RETURN p.name AS name
                """, Map.of("email", email))
            .list(record -> record.get("name").asString());
    }
}
```

With the modern Driver, you can use `driver.executableQuery(...).withParameters(Map.of(...)).execute()`. Both approaches keep parameters outside the query string. Use `try-with-resources` to close the session when finished.

```java
var result = driver.executableQuery("""
        MATCH (p:Person {email: $email})
        RETURN p.name AS name
        """)
    .withParameters(Map.of("email", email))
    .execute();
```

Do not pass a client-submitted Cypher statement as a parameter expecting Neo4j to execute it. A parameter is data for the current query; it is not recursively parsed into a new query.

## 6. Supported Parameter Types

Cypher parameters support many value types:

| Type | Example |
|---|---|
| String | `String email` |
| Integer / Float | `Long age`, `Double score` |
| Boolean | `Boolean active` |
| List | `List<String> codes` |
| Map | `Map<String, Object> properties` |
| Temporal | `LocalDate`, `LocalDateTime`, `ZonedDateTime` when driver conversion is supported |
| Node/relationship ID | ID value appropriate for the Neo4j API and version |

Example passing a list to filter multiple codes:

```cypher
MATCH (p:Person)
WHERE p.code IN $codes
RETURN p;
```

Example passing a map to create a node:

```cypher
CREATE (p:Person $properties)
RETURN p;
```

The `$properties` map is sent as a data value. However, you must still control which keys are permitted to be written; parameterization prevents syntax injection but does not restrict property modification permissions on its own.

## 7. Parameterize All Values, Including LIMIT and SKIP

Values used in filters, pagination, ranges, and aggregations should all be bound:

```cypher
MATCH (p:Person)
WHERE p.age >= $minAge
  AND p.status IN $statuses
RETURN p
ORDER BY p.name
SKIP $offset
LIMIT $limit;
```

In Java, validate business bounds before binding:

```java
if (offset < 0 || limit < 1 || limit > 100) {
    throw new IllegalArgumentException("Invalid pagination range");
}
```

Binding ensures values cannot alter query structure. Validation is still necessary to prevent users from requesting excessive rows, excessive traversal depth, or invalid ranges that overload the database.

## 8. Why Can't You Write `$label`, `$relationshipType`, or `$property` Directly?

Standard query parameters substitute literal/expression values. Labels, relationship types, and property keys are syntactic elements in the query plan, so the following forms are invalid:

```cypher
// Invalid: a parameter cannot sit directly in the label position
MATCH (n:$label) RETURN n;

// Invalid: a parameter cannot sit directly in the relationship type position
MATCH (a)-[r:$relationshipType]->(b) RETURN r;

// Invalid: cannot access a property via dot syntax with a parameter
MATCH (n:Person) WHERE n.$property = $value RETURN n;
```

Do not work around this limitation by concatenating raw input into the query. For variable structural elements, use Neo4j-supported dynamic expressions or select a fixed query template from a server-managed allowlist.

## 9. Dynamic Property Access Using Square Brackets

Cypher supports accessing a property by dynamic name via the `[]` operator:

```cypher
MATCH (p:Person)
WHERE p[$propertyName] = $value
RETURN p;
```

Here both `$propertyName` and `$value` are parameters. Java example:

```java
@Query("""
    MATCH (p:Person)
    WHERE p[$propertyName] = $value
    RETURN p
    """)
List<Person> findByDynamicProperty(
    @Param("propertyName") String propertyName,
    @Param("value") String value
);
```

Dynamic property access avoids concatenating property names into the Cypher string. Even so, `propertyName` must still be allowlisted per use case. For instance, a search API might only allow filtering by `name`, `email`, or `status`; clients must not be allowed to arbitrarily pick `passwordHash`, `tenantId`, or other internal fields. Injection-safe syntax does not mean the caller should be authorized to access every property.

## 10. Dynamic Labels and Relationship Types Since Neo4j 5.26

Starting in Neo4j 5.26, Cypher supports dynamic labels and relationship types in patterns using the `$()` expression:

```cypher
MATCH (n:$($label))
RETURN n;
```

```cypher
MATCH (source)-[r:$($relationshipType)]->(target)
RETURN source, r, target;
```

`label` and `relationshipType` are bound as normal parameters. Values must be a non-null string or list of non-null strings as required by the syntax. A relationship has exactly one type, so a multi-element list will not create a relationship with multiple types.

Example using `Neo4jClient`:

```java
import java.util.List;
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jClient;

public List<Map<String, Object>> findByLabelAndProperty(
        Neo4jClient neo4jClient,
        String label,
        String propertyName,
        String value) {

    return neo4jClient.query("""
            MATCH (n:$($label))
            WHERE n[$propertyName] = $value
            RETURN n
            """)
        .bind(label).to("label")
        .bind(propertyName).to("propertyName")
        .bind(value).to("value")
        .fetch()
        .all();
}
```

For Neo4j versions prior to 5.26, do not use this dynamic label/type syntax. Choose among fixed query templates via an enum/allowlist or upgrade the server. Dynamic matching can have query plan and performance differences depending on the Neo4j version; check `EXPLAIN`/`PROFILE` on your target version, especially when index utilization is needed.

Even when dynamic labels/types are safely bound, you must still allowlist permitted labels/types. For example, a public search endpoint might only permit `Person` and `Company`, disallowing queries against internal labels or administrative data.

## 11. Selecting Query Templates via Allowlist for Older Version Compatibility

On older servers that do not support dynamic labels/types, you can select one of several fixed queries:

```java
enum SearchKind {
    PERSON,
    COMPANY
}

String queryFor(SearchKind kind) {
    return switch (kind) {
        case PERSON -> "MATCH (n:Person) WHERE n.name = $value RETURN n";
        case COMPANY -> "MATCH (n:Company) WHERE n.name = $value RETURN n";
    };
}
```

`SearchKind` must be resolved from a validated choice at the API/service layer. User input is only used to pick a valid enum branch; it is never concatenated into the query string. The `$value` parameter is still bound separately:

```java
neo4jClient.query(queryFor(kind))
    .bind(searchValue).to("value")
    .fetch()
    .all();
```

Here, the allowlist consists of developer-defined literal query strings. Do not build an allowlist by accepting an arbitrary string and loosely checking it with a regex; map the request to an enum or predefined domain value.

## 12. Sort Fields and Sort Direction

Sort field and direction values are often used to build `ORDER BY`. You cannot write `ORDER BY $field $direction` and expect parameters to act as identifiers or keywords. For a finite set of choices, pick a fixed query template:

```java
enum PersonSort {
    NAME_ASC,
    NAME_DESC,
    CREATED_ASC,
    CREATED_DESC
}

String sortQuery(PersonSort sort) {
    return switch (sort) {
        case NAME_ASC -> "MATCH (p:Person) RETURN p ORDER BY p.name ASC LIMIT $limit";
        case NAME_DESC -> "MATCH (p:Person) RETURN p ORDER BY p.name DESC LIMIT $limit";
        case CREATED_ASC -> "MATCH (p:Person) RETURN p ORDER BY p.createdAt ASC LIMIT $limit";
        case CREATED_DESC -> "MATCH (p:Person) RETURN p ORDER BY p.createdAt DESC LIMIT $limit";
    };
}
```

Then bind only `limit`. Never concatenate `sort` or `direction` values from the request directly into the query. If you use dynamic property access like `p[$sortProperty]` on a supported version, you still need to allowlist sortable properties; the direction must be selected from fixed query branches.

## 13. Parameterization Does Not Replace Authorization

A safely bound query can still return data a user is not permitted to see if authorization conditions are missing.

Example that is insufficiently secure for business rules:

```cypher
MATCH (p:Person {code: $personCode})
RETURN p;
```

The query is safe from injection, but if the API accepts a `personCode` from any tenant without checking permissions, a user can still read another tenant's data.

In multi-tenant systems, the tenant ID should come from the authenticated security principal and always appear in the predicate:

```cypher
MATCH (p:Person {tenantId: $tenantId, code: $personCode})
RETURN p;
```

The service retrieves `$tenantId` from a trusted server-side context rather than trusting a client-supplied tenant value. Verify resource permissions before reading/writing, and write tests confirming one tenant cannot access nodes belonging to another tenant.

In addition to parameterization, apply least-privilege Neo4j permissions to the application user. If a service is read-only, grant appropriate read privileges; do not use a database admin account for every endpoint. Database-level authorization acts as an extra defense-in-depth layer if an application logic bug occurs.

## 14. Parameter Maps and `SET` Property Operations

Cypher can accept a map parameter to create nodes or update multiple properties. However, you must understand the semantics of each operator:

```cypher
MATCH (p:Person {code: $code})
SET p += $properties
RETURN p;
```

`SET p += $properties` merges the properties in the map onto the node; properties absent from the map are preserved. Conversely:

```cypher
MATCH (p:Person {code: $code})
SET p = $properties
RETURN p;
```

`SET p = $properties` replaces all existing properties with the passed-in map. Properties absent from the map are removed. This is not Cypher injection, but a client-controlled map can cause over-privileged updates or unintended data deletion.

Construct the map from explicitly allowed fields in a command object instead of forwarding the raw request body as a graph write map. For sensitive fields such as `tenantId`, `roles`, `status`, `createdAt`, or version fields, only the server should determine their values.

## 15. User-Supplied Regex and Expressions

Binding a regex also prevents the regex string from becoming Cypher syntax, yet the value is still interpreted as a regular expression:

```cypher
MATCH (p:Person)
WHERE p.name =~ $regex
RETURN p;
```

If a user enters `.*`, they can match nearly every name. This is not injection because the query structure does not change, but it can make the query much broader than intended. Complex regexes can also consume significant resources.

If the business requirement only needs literal substring matching, prefer `CONTAINS`, `STARTS WITH`, or `=` with parameters:

```cypher
MATCH (p:Person)
WHERE p.name CONTAINS $searchText
RETURN p;
```

If regex is genuinely needed, restrict length, syntax, and result scope; consider escaping regex metacharacters according to the semantics required by the application. Parameterization protects Cypher structure; it does not automatically turn a regex into a literal search.

## 16. Caution with APOC and Dynamically Executed Queries

Some APOC procedures accept a Cypher string and execute a second query inside the procedure. When using such APIs, the outer query's parameters and the inner query's parameters are two separate layers.

Guidelines:

- Keep the query string inside the procedure as an application-managed template.
- Pass data through the procedure's parameter map if the procedure supports it.
- Never concatenate request data into the second Cypher string.
- Check the documentation and security guidelines for the specific procedure; not all procedures share the same semantics or safety guarantees.
- Do not grant permission to call dangerous procedures to database users that do not need them.

Parameterizing the outer APOC call does not automatically protect a new Cypher statement that the procedure builds via string concatenation. Review the entire execution chain from outer query to inner query.

## 17. Testing to Prove Inputs Are Treated as Data

Write tests using values containing characters likely to break syntax:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;

@DataNeo4jTest
class PersonCypherParameterTests {

    @Autowired
    PersonRepository repository;

    @Test
    void suspiciousLookingEmailIsTreatedAsLiteralData() {
        String unusualEmail = "' OR true //";
        repository.save(new Person("P-ATTACK", unusualEmail));

        var result = repository.findByEmail(unusualEmail);

        assertThat(result).isPresent();
        assertThat(result.orElseThrow().getCode()).isEqualTo("P-ATTACK");
    }
}
```

This test assumes `Person` has the appropriate constructor and getters, the repository uses the `$email` query parameter shown earlier, and a test database is configured. Inputs containing quotes, the `OR` keyword, and comment markers are stored and queried as a literal email string.

You can expand tests with values such as:

```text
O'Reilly@example.com
name`WITH`MATCH@example.com
' OR true //
Nguyễn Văn A@example.com
text with spaces
line-one
line-two
```

Also verify that:

1. The query returns only the node matching the literal value.
2. Input resembling Cypher syntax does not create extra nodes or relationships.
3. Queries with a tenant predicate never return data from another tenant.
4. Empty or large list parameters are handled per application policy.
5. Values for `limit`, `offset`, and traversal depth remain within permitted bounds.

## 18. Code Review Checklist to Prevent Cypher Injection

When reviewing repositories/services with dynamic queries, check:

- [ ] Query strings do not contain request data concatenated via `+`, `String.format`, template interpolation, or `formatted()`.
- [ ] Every scalar value uses a `$parameter`.
- [ ] `@Query` uses explicit `@Param` or the project is configured with `-parameters`.
- [ ] `Neo4jClient` uses `.bind()`/`.bindAll()`; the Driver uses a parameter map.
- [ ] Placeholders are never placed inside quotes.
- [ ] List filters use list parameters rather than building a literal list via string concatenation.
- [ ] Dynamic labels/types/property keys use Neo4j-supported dynamic syntax or fixed query templates from an allowlist.
- [ ] Sort fields/directions are chosen from an enum or fixed query templates.
- [ ] Tenant ID and access scope come from an authenticated context.
- [ ] Graph write maps contain only fields the caller is permitted to modify.
- [ ] Regex and pagination inputs are validated to control query scope and cost.
- [ ] APOC or procedures executing dynamic Cypher are reviewed including their nested inner queries.
- [ ] The database user follows least privilege.
- [ ] Integration tests include inputs with quotes, comment markers, backticks, and Cypher-like strings.

## 19. Common Mistakes

| Mistake | Why It Is Unsafe or Incorrect | How to Fix |
|---|---|---|
| Concatenating email into the query string | Input can alter Cypher syntax | Use `$email` and bind the value |
| Using `'$email'` in Cypher | Neo4j sees the literal string `$email` | Use `email: $email` without quotes |
| Using `$label` directly after `:` | Parameters cannot sit directly in the label position | Neo4j 5.26+: `:$($label)`; older versions: query allowlist |
| Using `$type` directly in `[:$type]` | Parameters cannot sit directly in the relationship type position | Neo4j 5.26+: `[:$($type)]`; older versions: query allowlist |
| Using `n.$property` | Property keys cannot be parameterized with dot syntax | Use `n[$property]` or a fixed query |
| Concatenating `ORDER BY` from the request | Field/direction becomes query syntax | Use an enum and fixed query templates |
| Accepting a raw request map for `SET n = $map` | Can replace/delete all properties on the node | Build the map from allowlisted fields; understand `SET n +=` vs `SET n =` |
| Binding parameters while omitting the tenant predicate | Not injection, yet still allows cross-tenant reads | Obtain tenant from principal and enforce authorization |
| Allowing arbitrary regex | Query can be overly broad or resource-intensive | Choose appropriate search semantics and validate regex |
| Assuming binding the outer query makes inner APOC queries safe | The procedure may build a second query from strings | Bind parameters for the nested query and review the procedure |
| Relying on Neo4j auto-parameterization | Does not guarantee input was not concatenated into query structure | Explicitly parameterize every value |

## 20. Implementation Workflow

1. Write a fixed Cypher template for the use case.
2. Replace every literal originating from the request with a `$name` placeholder.
3. Use `@Param`, `Neo4jClient.bind()`/`bindAll()`, or a Driver parameter map to pass data.
4. For lists, maps, dates, and numbers, pass native data types instead of serializing into Cypher fragments.
5. For dynamic labels/types/properties, use version-appropriate dynamic expressions or pick a template from an allowlist.
6. Validate bounds for row counts, traversal depth, regexes, and sort fields.
7. Obtain tenant/access scope from the security context and enforce it in the query.
8. Restrict database user privileges to match the service's function.
9. Write integration tests with payloads containing special characters and verify the graph is not unexpectedly modified.
10. Review every procedure/APOC call capable of executing nested Cypher.

## 21. Self-Check

1. How does Cypher injection differ from normal data input?
2. Why does binding `$email` prevent `' OR true //` from altering the query structure?
3. How do you declare `@Query` with `@Param` in Spring Data Neo4j?
4. What are the roles of `Neo4jClient.bind()` and `bindAll()`?
5. Why must placeholders not be placed inside quotes?
6. Can lists be bound for `IN` conditions and values for `LIMIT`?
7. Why cannot `$label` and `$relationshipType` be used directly in every syntactic position?
8. Starting from which Neo4j version are dynamic labels/types with `:$(expr)` supported?
9. How does dynamic property access `n[$propertyName]` differ from `n.$propertyName`?
10. Why is an allowlist still required even when using dynamic expressions?
11. Does parameterization automatically isolate data across tenants?
12. How does `SET n = $properties` differ from `SET n += $properties`?
13. Why can a regex parameter be syntactically safe yet produce a resource-expensive query?
14. When using APOC to execute dynamic Cypher, which query layers must be inspected?

## References

- [Neo4j Cypher Manual — Parameters](https://neo4j.com/docs/cypher-manual/current/syntax/parameters/)
- [Neo4j Cypher Manual — Dynamic labels, types and properties](https://neo4j.com/docs/cypher-manual/current/clauses/where/)
- [Neo4j Java Driver Manual — Query parameters](https://neo4j.com/docs/java-manual/current/query-simple/)
- [Neo4j Java Driver Manual — Dynamic values in property keys, relationship types and labels](https://neo4j.com/docs/java-manual/current/query-advanced/)
- [Spring Data Neo4j — Custom queries and parameters](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j — Neo4jClient parameter binding](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Neo4j APOC — Security guidelines](https://neo4j.com/docs/apoc/current/security-guidelines/)
