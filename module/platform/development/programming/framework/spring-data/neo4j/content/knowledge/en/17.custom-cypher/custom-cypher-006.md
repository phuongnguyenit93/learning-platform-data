# Distinguishing Value Parameters from Labels, Relationship Types, and Cypher Structure

When writing custom Cypher in Spring Data Neo4j (SDN), you often pass input data using parameters such as `$email`, `$status`, or `$createdAfter`. These parameters represent **values** in the query. They do not automatically substitute for every part of Cypher syntax, such as node labels, relationship types, property names, or sorting keywords.

Distinguishing between these two groups is critical. Value binding keeps queries safe, reusable, and free from errors when data contains special characters. Meanwhile, elements shaping query structure must be written explicitly, or use dynamic label/type/property syntax supported by the corresponding Neo4j version. When building dynamic query structure is necessary, the application must strictly control the permitted choices.

## 1. Value Parameters in Cypher

Value parameters are prefixed with `$` and used in expression positions that accept values. For example:

```cypher
MATCH (p:Person)
WHERE p.email = $email
  AND p.active = $active
RETURN p;
```

In this query:

- `Person` is a fixed label in the syntax.
- `email` and `active` are fixed property keys.
- `$email` and `$active` are values supplied at execution time.

Values can be strings, numbers, booleans, dates/times, lists, or maps appropriate for the usage position. For instance, the `$email` parameter can accept the string `an@example.com`; Cypher does not need structural changes when the value changes.

## 2. Binding Parameters in Spring Data Neo4j

With repository methods using `@Query`, Java parameters are linked to Cypher placeholders. Use `@Param` to make binding names explicit, especially when Java parameter names are not retained as compile-time metadata.

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, Long> {

    @Query("""
        MATCH (p:Person)
        WHERE p.email = $email
        RETURN p
        """)
    Optional<Person> findByEmail(@Param("email") String email);
}
```

When calling `findByEmail("an@example.com")`, SDN binds the input string to `$email`. There is no need to concatenate the email into the Cypher string. This keeps the query stable while preventing user input from being interpreted as Cypher syntax.

With `Neo4jClient`, you can bind parameters via the fluent API:

```java
return neo4jClient.query("""
        MATCH (p:Person)
        WHERE p.email = $email
        RETURN p.name AS name
        """)
    .bind(email).to("email")
    .fetchAs(String.class)
    .mappedBy((typeSystem, record) -> record.get("name").asString())
    .all();
```

The name in `.to("email")` must match `$email` in Cypher. Data is transmitted separately from the statement, even when values contain quotes, spaces, or special characters.

## 3. Why `$label` Cannot Be Used Like a Regular Value

A misleading pattern is:

```cypher
MATCH (n:$label)
RETURN n;
```

In standard Cypher syntax, `$label` is a placeholder for a value. The label `Person`, however, is a structural element of the node pattern. Therefore, you cannot simply pass the string `"Person"` into `$label` to swap labels the way an email is passed into `$email`.

The same applies to relationship types:

```cypher
MATCH (a)-[r:$relationshipType]->(b)
RETURN a, r, b;
```

Do not assume `$relationshipType` will be substituted into a relationship type name. Standard parameter syntax is not an arbitrary syntax-token replacement mechanism.

## 4. Dynamic Labels and Dynamic Relationship Types

Recent Neo4j versions support dynamic label and dynamic relationship type syntax via `$(...)` expressions. For example:

```cypher
MATCH (n:$($label))
WHERE n.name = $name
RETURN n;
```

And for relationships:

```cypher
MATCH (a)-[r:$($relationshipType)]->(b)
WHERE a.name = $sourceName
RETURN a, r, b;
```

In these examples, `$(...)` is the dynamic label/type expression syntax; `$label` and `$relationshipType` are bound parameters. This feature depends on the Neo4j/Cypher version. Dynamic labels and relationship types in `MATCH` patterns are supported starting in Neo4j 5.26; check the server version and Cypher mode of your environment before using it.

When supported, values can be bound via `Neo4jClient`:

```java
return neo4jClient.query("""
        MATCH (n:$($label))
        WHERE n.name = $name
        RETURN n.name AS name
        """)
    .bind(label).to("label")
    .bind(name).to("name")
    .fetchAs(String.class)
    .mappedBy((typeSystem, record) -> record.get("name").asString())
    .all();
```

Not every Neo4j environment has the same dynamic label/type capabilities. If the application must support older servers, choose one of the controlled approaches shown in the later section.

## 5. Property Names and Dynamic Property Access

A property name written directly in an expression like `n.email` is part of the query structure. If the property name needs to vary based on input, you cannot write `n.$propertyName` like a regular placeholder.

Cypher supports dynamic property access using square brackets:

```cypher
MATCH (n:Person)
WHERE n[$propertyKey] = $value
RETURN n;
```

Here `$propertyKey` provides the property name to read and `$value` provides the comparison value. When updating a dynamic property, the corresponding syntax can be used in `SET`:

```cypher
MATCH (n:Person {id: $id})
SET n[$propertyKey] = $value
RETURN n;
```

This example still requires restricting editable keys according to business rules. Do not let clients arbitrarily update every property on a node simply because Cypher supports dynamic key access.

## 6. Map and List Value Parameters

Parameters can hold maps or lists, not only scalar values. For example, creating a node with a property map:

```cypher
CREATE (p:Person $properties)
RETURN p;
```

The `$properties` parameter can contain key/value pairs such as `name`, `email`, and `active`. The `Person` label is still written explicitly in the pattern. For matching against a set of values, use `IN`:

```cypher
MATCH (p:Person)
WHERE p.email IN $emails
RETURN p;
```

The application passes `$emails` as a list, such as `List<String>`. Validate map and list contents at the application layer to avoid writing out-of-scope fields or querying with excessively large input sets.

## 7. Structural Elements Requiring Special Handling

| Element | Fixed Example | How to Handle When Dynamic |
|---|---|---|
| Property value | `p.email = $email` | Bind normal value parameter |
| Value list | `p.status IN $statuses` | Bind list or collection |
| Property map on node creation | `CREATE (p:Person $properties)` | Bind validated map |
| Node label | `MATCH (n:Person)` | Use dynamic label `:$(...)` if supported; otherwise pick from an allow-list and construct query from the validated choice |
| Relationship type | `MATCH (a)-[:KNOWS]->(b)` | Use dynamic type `:$(...)` if supported; otherwise pick from an allow-list |
| Property key | `p.email` | Use dynamic access `p[$propertyKey]` when appropriate, while restricting allowed keys |
| Keywords and query structure | `ORDER BY p.name DESC` | Never bind syntax tokens; choose structure from predefined query branches or controlled sorting APIs |

A practical rule: parameterize data, while query structure must remain within choices controlled by the application. Dynamic syntax is an exception with dedicated Cypher support; it does not turn every part of Cypher into an arbitrary placeholder.

## 8. Building Safe Dynamic Queries on Older Servers

If the Neo4j version does not yet support dynamic labels/types at the desired position, build fixed query branches against an allow-list. For example:

```java
String query = switch (entityKind) {
    case "person" -> "MATCH (n:Person) WHERE n.email = $value RETURN n.name AS name";
    case "company" -> "MATCH (n:Company) WHERE n.domain = $value RETURN n.name AS name";
    default -> throw new IllegalArgumentException("Unsupported entity kind");
};

return neo4jClient.query(query)
    .bind(value).to("value")
    .fetchAs(String.class)
    .mappedBy((typeSystem, record) -> record.get("name").asString())
    .all();
```

`entityKind` is checked against an allow-list via `switch`; the query string is selected exclusively from application-defined templates. The `$value` parameter is still bound separately. Never concatenate a user-supplied label, relationship type, or Cypher fragment directly into the query.

If there are several variants, an enum can be used instead of free-form strings:

```java
enum EntityKind {
    PERSON,
    COMPANY
}
```

Enums constrain input to a valid set of choices. Similarly, sort fields and sort directions should be mapped from enums or allow-lists rather than taken verbatim from requests.

## 9. Security Risks of Concatenating Cypher Strings

Concatenating input strings into queries can cause data to be interpreted as syntax. Unsafe example:

```java
String query = "MATCH (p:Person) WHERE p.email = '" + email + "' RETURN p";
```

If `email` contains quotes and additional Cypher syntax, the query structure can be altered. The right approach is using parameters:

```java
String query = "MATCH (p:Person) WHERE p.email = $email RETURN p";

return neo4jClient.query(query)
    .bind(email).to("email")
    .fetch().all();
```

For dynamic labels/types, supported `$(...)` syntax avoids concatenating identifiers into the query, yet the application still needs an allow-list aligned with business permissions. Users should not be able to choose arbitrary labels or relationship types merely because parameters are bound.

## 10. Performance and Index Utilization

Queries with fixed labels or relationship types let the planner recognize structure clearly and leverage corresponding indexes. Dynamic labels/types can alter how the planner builds execution plans or utilizes indexes depending on the Neo4j version. Therefore:

- Use fixed labels and relationship types when business rules do not require changing them.
- Only use dynamic labels/types when genuinely required and supported by the server.
- Inspect execution plans with `EXPLAIN` or `PROFILE` on the target Neo4j version.
- Measure performance with representative datasets rather than assuming performance solely because parameters are bound.
- For queries dynamic across multiple entity kinds, compare a single dynamic query against fixed queries selected from an allow-list.

Parameterization improves safety and query reuse; it does not automatically guarantee fast queries. Indexes must still align with the queried labels and properties.

## 11. Common Mistakes

| Mistake | Cause | Resolution |
|---|---|---|
| Writing `MATCH (n:$label)` | Using a value placeholder in a label syntax position | Use `:$(...)` if supported by Neo4j or select a query from an allow-list |
| Writing `[r:$type]` for a relationship type | Confusing regular parameters with structural tokens | Use supported dynamic relationship type syntax or fixed queries |
| Concatenating emails or names into Cypher strings | Not binding input values | Use `$parameter` with `.bind(...).to(...)` or `@Param` |
| Using raw input as a label/type | Can form query structures outside business scope | Validate against an allow-list or enum |
| Using dynamic syntax on an unsupported server | Version-incompatible syntax | Check the Neo4j/Cypher version and fall back to fixed queries if needed |
| Allowing unrestricted dynamic property keys | Could modify sensitive properties or system fields | Restrict keys using an allow-list |
| Assuming bound parameters always make queries fast | Parameterization does not replace indexes and query planning | Use `EXPLAIN`/`PROFILE` to evaluate |

## 12. Self-Check

1. Why can `$email` be used as a condition value while `$label` cannot replace a label in `MATCH` by default?
2. How does `:$(...)` syntax address dynamic labels and relationship types?
3. When should you use `n[$propertyKey]` instead of `n.propertyName`?
4. If you must support a Neo4j version without dynamic labels/types, how do you build safe dynamic queries?
5. Why should user data never be concatenated directly into Cypher strings?
6. Does parameterization automatically ensure a query uses indexes and runs fast?

Remember to distinguish input data from query structure. Bind values using Cypher parameters; use dynamic syntax only when supported by the server and properly controlled; and confine other structural choices to query templates managed by the application.
