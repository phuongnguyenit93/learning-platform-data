# Reading Node and Relationship Patterns in Cypher Queries

## Lesson Objectives

After this lesson, you will be able to:

- Read and identify node patterns by their variable, label, and properties.
- Analyze relationship patterns by their variable, relationship type, properties, and connection direction.
- Interpret a Cypher pattern containing multiple nodes and relationships as a path in the graph.
- Understand how `MATCH`, `WHERE`, and `RETURN` work together to find and present results.
- Read Cypher queries placed in a Spring Data Neo4j repository.

## 1. Cypher Describes the Shape of the Data to Find

Neo4j stores data as a graph consisting of nodes, relationships, and properties. Cypher is the language used to describe the graph pattern to find or modify. When reading a query, pay attention to the parentheses and arrows: they tell you which entities are being matched, how they connect to one another, and the direction of the links.

A graph pattern typically looks like this:

```cypher
MATCH (person:Person)-[relationship:KNOWS]->(friend:Person)
RETURN person.name, friend.name
```

You can read the statement in order:

1. `MATCH` asks Neo4j to find parts of the graph that match the pattern.
2. `(person:Person)` is a node with the variable `person` and the label `Person`.
3. `-[relationship:KNOWS]->` is a relationship with the variable `relationship`, the type `KNOWS`, and a direction from the left node to the right node.
4. `(friend:Person)` is the target node, also with the label `Person`.
5. `RETURN` selects the values to return for each matching result.

The key point is that the part inside `MATCH` describes a graph structure, not a character string to search for. Neo4j finds actual nodes and relationships whose structure matches that pattern.

## 2. Reading Node Patterns

A node is written inside parentheses `()`. Inside, it can have a variable name, labels, and properties.

### 2.1. Node Variables

```cypher
MATCH (person)
RETURN person
```

`person` is the variable representing the matched node. The variable name is chosen by the query author and can be used in later clauses such as `WHERE` or `RETURN`.

A node does not need a variable if the query does not need to reference it:

```cypher
MATCH (:Person)-[:KNOWS]->(:Person)
RETURN count(*) AS numberOfConnections
```

Both nodes in the pattern are still matched and checked, but there are no variables to access each individual node. This style is suitable when you only need to count or check for the existence of a pattern.

### 2.2. Node Labels

A label comes after a colon and is used to categorize nodes:

```cypher
MATCH (person:Person)
RETURN person
```

The pattern above only matches nodes carrying the `Person` label. A node can have multiple labels. For example:

```cypher
MATCH (employee:Person:Employee)
RETURN employee.name
```

A node must carry both the `Person` and `Employee` labels to match this pattern.

Labels help queries clearly express the entity type and are often combined with indexes or constraints to find nodes more efficiently. A label is part of the node pattern, whereas a variable name is an alias used to reference the node within the query.

### 2.3. Node Properties

Properties are placed in a map inside the parentheses:

```cypher
MATCH (person:Person {name: 'An', active: true})
RETURN person
```

This pattern finds nodes with the `Person` label, property `name` equal to `An`, and property `active` equal to `true`. Key-value pairs in the map are separated by commas.

Some common notations:

| Pattern | Meaning |
| --- | --- |
| `(n)` | Any node, bound to the variable `n` |
| `(n:Person)` | A node with the `Person` label |
| `(n {name: 'An'})` | A node with property `name` equal to `An` |
| `(n:Person {name: 'An'})` | A node with the `Person` label and matching property |
| `(:Person)` | A node with the `Person` label, with no variable bound |

You can access a node's property using dot notation:

```cypher
MATCH (person:Person)
WHERE person.age >= 18
RETURN person.name AS name, person.age AS age
```

Here, `person.age` is the `age` property of the node currently bound to the variable `person`. The filter condition is placed in `WHERE`; the `RETURN` clause names the result columns using the `AS` alias.

In an application, input values should be passed as parameters rather than concatenated into the query string:

```cypher
MATCH (person:Person {name: $name})
RETURN person
```

`$name` is a query parameter. This approach lets you reuse the query with different values and avoids injecting raw input data directly into the Cypher string.

## 3. Reading Relationship Patterns

A relationship is placed inside square brackets `[]`, positioned between two nodes. The dashes and arrows outside the square brackets indicate the connection direction.

### 3.1. Relationship Types

```cypher
MATCH (person:Person)-[:KNOWS]->(friend:Person)
RETURN person, friend
```

`KNOWS` is the relationship type. Based on the semantics of this example, it represents one person knowing another person. The relationship type is written after a colon inside the square brackets.

If you do not need to use the relationship elsewhere in the query, you can omit the variable name as shown in the example. If you need to read properties or inspect the relationship type, assign a variable to the relationship.

### 3.2. Relationship Variables

```cypher
MATCH (person:Person)-[r:KNOWS]->(friend:Person)
RETURN person.name, type(r), friend.name
```

`r` is the variable referencing the matched relationship. The `type(r)` function returns the relationship type, which in this example is `KNOWS`.

A relationship variable is useful when you need to read properties, filter by properties, or return information about the link itself. Variable names are optional, though choosing meaningful names like `friendship`, `membership`, or `purchase` makes queries easier to understand.

### 3.3. Relationship Direction

In a Cypher pattern, direction is determined by the position of the arrow:

```cypher
// From person to friend
MATCH (person:Person)-[:KNOWS]->(friend:Person)
RETURN person, friend
```

```cypher
// From person on the right to company on the left
MATCH (company:Company)<-[:WORKS_AT]-(person:Person)
RETURN person, company
```

```cypher
// Match the relationship in either direction
MATCH (a:Person)-[:KNOWS]-(b:Person)
RETURN a, b
```

The `->` arrow indicates direction from left to right; `<-` indicates direction from right to left. When there is no arrow, the relationship pattern matches in either direction.

Neo4j still stores relationships as directed. Omitting the arrow in a read pattern simply means the query accepts the relationship in either direction; it does not turn the stored relationship into an undirected one. When using an undirected pattern, check whether results duplicate in the way your application expects and consider `DISTINCT` if you need a unique list of nodes.

### 3.4. Relationship Properties

Relationships can also hold properties. The property map is placed inside the square brackets:

```cypher
MATCH (person:Person)-[r:KNOWS {since: 2021}]->(friend:Person)
RETURN person.name, friend.name, r.since
```

This pattern only matches `KNOWS` relationships whose `since` property equals `2021`. Relationship properties typically describe the connection itself, such as start time, role, score, or status.

You can filter properties using `WHERE` instead of placing equality conditions in the pattern:

```cypher
MATCH (person:Person)-[r:KNOWS]->(friend:Person)
WHERE r.since >= 2020
RETURN person.name, friend.name, r.since
```

The two styles serve different purposes: a property map in the pattern expresses exact values to match directly; `WHERE` allows conditional expressions such as comparisons, combining multiple conditions, or checking values.

## 4. Combining Nodes and Relationships into a Path

A complete pattern often consists of multiple nodes chained together through relationships. When reading one, go from left to right, identify each node and relationship, and then check the direction of each arrow.

Suppose the graph has the following structure:

```mermaid
graph LR
    An["An: Person"] -->|"KNOWS, since 2021"| Binh["Bình: Person"]
    An -->|"KNOWS"| Chi["Chi: Person"]
    Binh -->|"WORKS_AT"| Acme["Acme: Company"]
```

A query to find the workplaces of the people An knows:

```cypher
MATCH (an:Person {name: 'An'})
      -[:KNOWS]->(friend:Person)
      -[:WORKS_AT]->(company:Company)
RETURN friend.name AS friend,
       company.name AS company
```

You can read the pattern segment by segment:

1. `(an:Person {name: 'An'})`: start at the `Person` node named An.
2. `-[:KNOWS]->`: follow the `KNOWS` relationship from An to the next node.
3. `(friend:Person)`: the next node is bound to the variable `friend` and must have the `Person` label.
4. `-[:WORKS_AT]->`: from that friend, follow the `WORKS_AT` relationship.
5. `(company:Company)`: the target node must have the `Company` label and is bound to the variable `company`.

The query only returns paths that satisfy the entire pattern. If An knows Bình and Bình works at Acme, the result contains one row with Bình and Acme. If a friend has no `WORKS_AT` relationship to a `Company` node, that person does not produce a result for this pattern.

### 4.1. One Pattern Can Produce Multiple Result Rows

Suppose An knows Bình and Chi, and both work at Acme. When running the query above, the result may have two rows:

| friend | company |
| --- | --- |
| Bình | Acme |
| Chi | Acme |

Each row corresponds to one combination of nodes and relationships matching the pattern. Therefore, a single node can appear in multiple rows if there are multiple matching paths.

If you only need each company name once, you can use:

```cypher
MATCH (an:Person {name: 'An'})
      -[:KNOWS]->(:Person)
      -[:WORKS_AT]->(company:Company)
RETURN DISTINCT company.name AS company
```

`DISTINCT` removes duplicate rows from the result set. It does not change the data stored in Neo4j.

### 4.2. Patterns Sharing Variables

A query can describe multiple pattern segments and connect them via the same variable:

```cypher
MATCH (person:Person)-[:KNOWS]->(friend:Person),
      (person)-[:WORKS_AT]->(company:Company)
RETURN person.name, friend.name, company.name
```

The `person` variable appears in both segments, so both patterns refer to the same node. The result includes the person, the people they know, and the company where that person works.

When two patterns do not share a variable, they can produce a Cartesian product of their matches. This can cause the row count to grow rapidly. When reading a multi-pattern query, check which variables are shared to understand how the parts of the query are connected.

## 5. Reading a Query from Start to Finish

The clauses that commonly appear together in a read query are `MATCH`, `WHERE`, and `RETURN`:

```cypher
MATCH (person:Person)-[r:KNOWS]->(friend:Person)
WHERE person.name = $name
  AND r.since >= 2020
RETURN friend.name AS friendName,
       r.since AS connectedSince
ORDER BY friendName
```

Meaning of each clause:

| Clause | How to read it |
| --- | --- |
| `MATCH` | Find a pattern consisting of a person, a `KNOWS` relationship, and the connected person |
| `WHERE` | Keep only results where the person's name equals the parameter `$name` and the relationship has `since` from 2020 onward |
| `RETURN` | Return the connected person's name and the year the relationship started |
| `AS` | Give readable names to the result columns |
| `ORDER BY` | Sort the results by the connected person's name |

Distinguish between these three operations:

- `MATCH` describes the structure to find in the graph.
- `WHERE` filters the matched combinations according to conditions.
- `RETURN` decides which data is sent back to the caller.

A query may match many nodes and relationships while returning only a few properties. Therefore, do not assume that the data appearing in `RETURN` is all the data that was queried or mapped.

## 6. Reading Cypher in Spring Data Neo4j

Spring Data Neo4j lets you place Cypher in a repository using the `@Query` annotation. Reading patterns works the same way as in standard Cypher queries:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (person:Person {personId: $personId})
              -[:KNOWS]->(friend:Person)
        RETURN friend
        ORDER BY friend.name
        """)
    List<Person> findFriends(@Param("personId") String personId);
}
```

In this example:

- `@Query` holds the Cypher statement that Neo4j will execute.
- `$personId` is a parameter bound from the `personId` argument of the repository method.
- The pattern finds the person node with the matching `personId`, then follows the `KNOWS` relationship to friend nodes.
- `RETURN friend` returns the target nodes so Spring Data Neo4j maps them into `Person` objects.
- The `List<Person>` return type indicates that the method can receive multiple matching nodes.

When modifying the `RETURN` clause, ensure the Java return type is compatible with the data returned by Cypher. If returning properties like `friend.name` or aliased expressions, the result may require a scalar type, projection, or DTO instead of the `Person` entity.

Using parameters also makes the query reusable without concatenating input data into the Cypher string. This is the recommended approach for values coming from requests or business logic.

## 7. Common Mistakes When Reading Patterns

| Misconception | Correct understanding |
| --- | --- |
| `Person` in `(p:Person)` is the variable name | `p` is the variable; `Person` is the label |
| `KNOWS` in `[:KNOWS]` is a property name | `KNOWS` is the relationship type |
| `-` and `->` mean the same thing | The arrow specifies direction; omitting the arrow matches in either direction |
| The node on the right is always the business target node | Actual direction depends on the relationship arrow |
| `MATCH` creates new nodes and relationships | `MATCH` finds existing data; `CREATE` creates new data, while `MERGE` finds or creates if absent |
| A pattern matching one node produces only one row | Each matching combination of nodes and relationships can produce a row |
| `RETURN friend` and `RETURN friend.name` return the same data shape | One returns a node; the other returns a node property |

Useful questions to ask when reading any pattern:

1. Which nodes are required? What variables and labels do they have?
2. What type, variable, or properties does each relationship have?
3. Which direction do the arrows point?
4. Which variables connect the pattern segments together?
5. Are the filter conditions in the pattern or in `WHERE`?
6. Does `RETURN` return nodes, relationships, or properties?

## 8. Self-Check Exercise

Given the following pattern:

```cypher
MATCH (buyer:Person {name: 'An'})
      -[purchase:PURCHASED]->(product:Product)
WHERE purchase.quantity >= 2
RETURN buyer.name AS buyer,
       product.name AS product,
       purchase.quantity AS quantity
```

Try answering on your own:

1. How many nodes are in the pattern, and what label does each node have?
2. Which component does the `purchase` variable represent?
3. From which node to which node does the `PURCHASED` relationship go?
4. Does the condition `purchase.quantity >= 2` check a node property or a relationship property?
5. Which properties are returned in the result?
6. If An bought the same product across multiple different relationships, why might that product appear in multiple rows?

**Hint:** Read each pair of parentheses first, then read the square brackets between the two nodes. Finally, compare `WHERE` and `RETURN` to determine the conditions and the shape of the result.

## Summary

Node patterns in Cypher are written with parentheses and can include variables, labels, and properties. Relationship patterns sit inside square brackets, specify the relationship type, variable, and properties, and are surrounded by direction indicators. Combining these pieces forms the path that `MATCH` looks for in the graph.

When reading a query, trace the pattern from the first node through each relationship to the next node, identify shared variables, and then read `WHERE` and `RETURN`. This analysis helps you understand exactly which connections the query is searching for and what data Spring Data Neo4j will map back to the application.
