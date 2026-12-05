# CALL, Subqueries, and Calling Procedures Within Version Support

## Lesson Objectives

Cypher provides two mechanisms commonly written with the `CALL` keyword: invoking a **procedure** provided by Neo4j or a plugin, and executing a **subquery** written directly in Cypher. These two mechanisms have different syntax, purposes, and compatibility requirements.

In a Spring Data Neo4j (SDN) application, you can use them inside `@Query` to fetch aggregated data, combine multiple query branches, invoke administrative functionality, or process large datasets across separate transactions. This lesson covers how to read the syntax, pass data between the outer query and a subquery, receive results via `YIELD` or `RETURN`, and verify support for your running Neo4j version.

## 1. Distinguishing Procedures and Subqueries

| Mechanism | What is invoked | Common purpose |
|---|---|---|
| Calling a procedure | A named procedure installed in Neo4j or a plugin | Fetching metadata, invoking built-in or extension functionality |
| Calling a subquery | A block of Cypher statements inside `CALL { ... }` | Isolating part of a query, importing outer variables, aggregating or processing in groups |

A procedure has a qualified name such as `db.labels` or `apoc.path.expandConfig`. Neo4j ships built-in procedures; plugins like APOC add their own procedures if installed and configured. Every procedure has a specific input and output signature.

A subquery is not a plugin or an installed function. It is a Cypher block that can contain `MATCH`, `WHERE`, `WITH`, `CREATE`, `SET`, `DELETE`, and other valid Cypher clauses. Subqueries are commonly used to process each input row, gather related data, or combine multiple result sets.

Although both use the `CALL` keyword, the two mechanisms are not interchangeable: a procedure is called by name and accepts arguments; a subquery is enclosed in curly braces and passes data out via `RETURN`.

## 2. Calling Procedures with CALL and YIELD

### Basic Structure

General syntax:

```cypher
CALL some.namespace.procedureName(arg1, arg2)
YIELD outputField1, outputField2
RETURN outputField1, outputField2;
```

- `CALL` invokes the procedure by its full name and passes arguments matching its signature.
- `YIELD` selects which output columns the query wants to use.
- You can filter yielded columns with `WHERE`, then continue processing or return results with `RETURN`.

Example using a built-in procedure to list labels present in the graph:

```cypher
CALL db.labels() YIELD label
RETURN label
ORDER BY label;
```

Similarly, you can list relationship types:

```cypher
CALL db.relationshipTypes() YIELD relationshipType
RETURN relationshipType
ORDER BY relationshipType;
```

Filtering right after `YIELD` reduces the data flowing into subsequent steps:

```cypher
CALL db.labels() YIELD label
WHERE label STARTS WITH 'P'
RETURN label;
```

Here `label` is the column name returned by the procedure. Output column names and types depend on each procedure's signature; use the exact names published by the procedure.

### Checking Available Procedures

You can inspect the list of procedures published by the server using an administrative command:

```cypher
SHOW PROCEDURES
YIELD name, signature, description
RETURN name, signature, description
ORDER BY name;
```

This listing helps confirm exact names, parameters, and return types before calling. Some metadata or administrative operations may require appropriate privileges. Calling a nonexistent procedure usually fails due to a misspelled name, an uninstalled plugin, a plugin not configured as allowed, or a server version that does not include that procedure.

Never assume every Neo4j instance has APOC installed. Before calling an APOC procedure, verify that the plugin is installed and properly configured for the target environment's Neo4j version. For applications deployed across multiple environments, check support at startup or during deployment verification rather than relying solely on your local development environment.

### Permissions and Side Effects of Procedures

Procedures can be read-only, write data, perform administrative actions, or access extension capabilities. Execution permissions depend on the procedure type and Neo4j security configuration. Grant only the privileges needed by the application account; do not grant broad administrative privileges just to make an ordinary query work.

Read the procedure documentation or signature before using it, especially for write procedures or procedures operating across many nodes. Never inject user input directly into Cypher strings to construct dynamic procedure names or statements; procedure names should be fixed in code, while input values are passed as parameters matching supported signatures.

## 3. Subqueries with CALL { ... }

### Structure and Variable Scope

A subquery is enclosed in curly braces:

```cypher
CALL {
    // Cypher clauses inside the subquery.
    MATCH (n:Person)
    RETURN n
}
RETURN n;
```

Variables created inside are scoped only to the subquery, except for columns exported via `RETURN`. The outer query can use those exported columns as results from that query block.

A subquery can be independent of outer data or receive variables from each input row. The latter is called a correlated subquery: the `CALL` block executes once per row passed in from the outer query.

### Passing Variables from the Outer Query

The traditional import syntax uses `WITH` at the very start of the subquery:

```cypher
MATCH (p:Person)
CALL {
    WITH p
    OPTIONAL MATCH (p)-[:MEMBER_OF]->(g:Group)
    RETURN collect(g.name) AS groupNames
}
RETURN p.name AS personName, groupNames
ORDER BY personName;
```

Walkthrough:

1. The outer query matches each `Person` node and binds the current node to `p`.
2. `WITH p` brings `p` into the subquery's scope.
3. `OPTIONAL MATCH` finds groups that the person belongs to; if none exist, the query still keeps the row.
4. `collect(g.name)` gathers group names into a list.
5. `RETURN` inside the subquery exports `groupNames` outward; the outer query combines that list with the person's name.

Each execution of a correlated subquery receives one input row. When there are multiple `Person` nodes, the subquery runs for each person. This is a clean way to compute per-node counts or related lists.

### Variable Scope Syntax in Newer Neo4j Versions

Starting in Neo4j 5.23, subqueries support declaring imported variables right in the `CALL` header, commonly known as the *scope clause*:

```cypher
MATCH (p:Person)
CALL (p) {
    OPTIONAL MATCH (p)-[:MEMBER_OF]->(g:Group)
    RETURN collect(g.name) AS groupNames
}
RETURN p.name AS personName, groupNames
ORDER BY personName;
```

`CALL (p)` explicitly declares which outer variable is allowed inside. This syntax makes variable scope visible right at the call site and is the preferred choice when supported by the server version.

On older versions, use `CALL { WITH p ... }` as in the previous example. Do not mix both styles in the same subquery. When deploying across multiple Neo4j versions, choose a shared syntax supported by all target versions or maintain version-specific queries.

### Combining Multiple Branches with UNION

A subquery can contain `UNION` to combine queries that produce the same result shape. For example, building a unified list of people a person follows and groups a person belongs to:

```cypher
CALL {
    MATCH (p:Person)-[:FOLLOWS]->(other:Person)
    RETURN p.name AS personName,
           'FOLLOWS' AS relationType,
           other.name AS relatedName

    UNION ALL

    MATCH (p:Person)-[:MEMBER_OF]->(g:Group)
    RETURN p.name AS personName,
           'MEMBER_OF' AS relationType,
           g.name AS relatedName
}
RETURN personName, relationType, relatedName
ORDER BY personName, relationType, relatedName;
```

Each branch must return the exact same number of columns, in the same order, with compatible data types. `UNION` removes duplicate rows; `UNION ALL` preserves all rows and typically avoids deduplication overhead. Choose based on data semantics, not habit.

## 4. Transactional Subqueries and Large Data Processing

### Splitting a Write Operation into Multiple Transactions

For large datasets, a single transaction can hold too much data in memory or hold locks for too long. A subquery can be executed in batches using `IN TRANSACTIONS`:

```cypher
MATCH (p:Person)
CALL {
    WITH p
    SET p.reviewed = true
} IN TRANSACTIONS OF 500 ROWS
RETURN count(*) AS processedPeople;
```

This example fetches `Person` nodes and updates them in batches of up to 500 rows. Each batch executes in its own transaction, capping transaction size. Choose the batch size based on data volume, update cost, and server resources.

This form of subquery is useful for maintenance tasks or bulk data migrations. It can also be combined with `LOAD CSV` for batched imports, though error handling and resumability must be planned carefully: committed batches persist even if a later batch fails.

### Transaction Limitations When Integrating with Spring

`CALL { ... } IN TRANSACTIONS` requires execution inside an implicit transaction opened by the driver for a single statement. It cannot run inside an already-open explicit transaction, such as a transaction boundary managed by `@Transactional`.

Therefore, do not place a query using `IN TRANSACTIONS` inside a service method already running in an explicit transaction. When using Spring Data Neo4j, check the actual execution path of your SDN and Neo4j Java Driver versions: a repository method or `Neo4jClient` may join the active Spring transaction. For batched jobs, choose an execution path that runs an implicit transaction in your architecture—such as a dedicated driver flow outside any open transaction—and test commit/rollback behavior thoroughly.

For business operations requiring all changes to succeed or roll back together, use a standard Spring-managed transaction and avoid splitting work with `IN TRANSACTIONS`. For bulk imports or updates where per-batch commits are acceptable, design a process that can resume or rerun safely.

## 5. Using CALL in Spring Data Neo4j

SDN lets you place Cypher inside `@Query`. Results from a procedure or subquery must be mapped according to the exact columns returned by the statement.

### Mapping Subquery Results to a Projection

Example query returning the number of groups per person:

```java
public interface PersonGroupCount {
    String getPersonName();
    Long getGroupCount();
}
```

```java
public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("MATCH (p:Person) " +
           "CALL { " +
           "  WITH p " +
           "  OPTIONAL MATCH (p)-[:MEMBER_OF]->(g:Group) " +
           "  RETURN count(g) AS groupCount " +
           "} " +
           "RETURN p.name AS personName, groupCount " +
           "ORDER BY personName")
    List<PersonGroupCount> findPersonGroupCounts();
}
```

The aliases `personName` and `groupCount` must match the projection getters. If using the Neo4j 5.23+ scope clause, the subquery can be written `CALL (p) { ... }`; verify your deployed Neo4j version before switching syntax.

### Mapping Procedure Results

Example reading the list of labels through a built-in procedure:

```java
public interface LabelView {
    String getLabel();
}
```

```java
public interface GraphMetadataRepository extends Neo4jRepository<Person, String> {

    @Query("CALL db.labels() YIELD label RETURN label ORDER BY label")
    List<LabelView> findGraphLabels();
}
```

Projections keep results in the exact shape the application needs. If a procedure returns multiple columns, create a projection with matching getters or use a return type compatible with SDN mapping. Verify column names in `YIELD` and `RETURN` before troubleshooting mapping errors.

For complex queries or finer execution control, `Neo4jClient` and the Neo4j Java Driver are also options within the Spring Data Neo4j ecosystem. Whichever approach you choose, ensure parameters are passed separately, result types are explicitly mapped, and transaction handling matches the statement type.

## 6. Version Compatibility Considerations

Cypher syntax and available procedures vary by Neo4j version, server configuration, and installed plugins. The table below serves as a baseline guide when selecting syntax; verify against the actual Neo4j version in your deployment environment.

| Feature | Version support note | How to choose |
|---|---|---|
| Calling procedures with `CALL ... YIELD` | Depends on specific procedure and server version | Verify the procedure appears in the server's listing and signature |
| Subquery `CALL { ... }` | Available since Neo4j 4.0 | Use in Neo4j environments supporting subqueries |
| `IN TRANSACTIONS` subquery | Available since Neo4j 4.4 | Use only for batched jobs executed via implicit transactions |
| Scope clause `CALL (p) { ... }` | Available since Neo4j 5.23 | Use this syntax on supported versions; older versions use `WITH p` |
| APOC procedures | Depends on version and plugin install/config | Verify APOC matches Neo4j version and is enabled in the target environment |

When an application must support multiple versions, do not check only the Spring Data Neo4j version. Statement execution also depends on the Neo4j server version and the Cypher syntax that server accepts. Identify the lowest supported server version, test queries against that version, and update documentation upon upgrades.

## 7. Common Errors and How to Fix Them

| Error | Cause | How to fix |
|---|---|---|
| Calling a nonexistent procedure | Misspelled name, plugin not installed, or version incompatibility | Check `SHOW PROCEDURES`, signatures, and plugin configuration |
| Wrong column after `YIELD` | Mistaken output column name or type from procedure | Read the procedure signature and yield only valid columns |
| Outer variable unavailable in subquery | Variable not imported via `WITH` or scope clause | Use `WITH p` on older versions or `CALL (p)` on newer versions |
| Outer query cannot see inner variable | Subquery did not export the variable via `RETURN` | Return needed columns with clear aliases |
| Incompatible `UNION` branches | Differing column count, order, or data types | Standardize column lists and return types across branches |
| `IN TRANSACTIONS` fails inside service | Statement is participating in an explicit transaction | Execute via an implicit transaction outside `@Transactional` boundaries |
| Projection fails to map results | Cypher aliases do not match getters or data types | Align aliases, getters, and Java types |

## 8. Self-Check

1. What is the fundamental difference between `CALL db.labels() YIELD label` and `CALL { MATCH ... RETURN ... }`?
2. Why does a query using `CALL { WITH p ... }` need to pass `p` into the subquery?
3. When should `UNION ALL` be used instead of `UNION`?
4. Why is `CALL { ... } IN TRANSACTIONS` unsuitable inside an explicit transaction managed by `@Transactional`?
5. If an application runs on both Neo4j 5.22 and 5.23, what should you pay attention to when choosing how to pass variables into a subquery?
6. When a procedure does not exist in a deployment environment, what should you check before changing application code?

Practice: run `CALL db.labels() YIELD label RETURN label`; then write a subquery that counts how many groups each person belongs to. Try both the `WITH p` syntax and the `CALL (p)` scope clause on servers whose versions support them. Finally, test a batched update query in a staging/test environment to observe per-batch commit boundaries.
