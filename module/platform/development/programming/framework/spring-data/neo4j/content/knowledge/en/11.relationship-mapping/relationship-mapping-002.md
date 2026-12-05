# OUTGOING, INCOMING relationships and understanding target nodes

## Lesson Objectives

After this lesson, you will be able to:

- Determine the direction of a relationship in a Neo4j graph.
- Explain the meaning of `Relationship.Direction.OUTGOING` and `Relationship.Direction.INCOMING` in Spring Data Neo4j (SDN).
- Distinguish between the node being mapped, the node referenced by the Java property, and the node at the arrowhead of the relationship.
- Read the same relationship from both sides using Cypher and annotations.
- Choose a single property or a collection type appropriate for the number of related nodes.

## 1. Relationships in Neo4j are always directed

A relationship in Neo4j connects two nodes, has a type, and has a direction. For example:

```cypher
(:Person)-[:WORKS_AT]->(:Company)
```

The pattern above represents a `Person` node having a `WORKS_AT` relationship going to a `Company` node.

You can visualize it as:

```mermaid
graph LR
    P["Person: An"] -->|"WORKS_AT"| C["Company: Acme"]
```

In this relationship:

- The start node (tail/source) is `Person`.
- The arrowhead node (head/target) is `Company`.
- The relationship type is `WORKS_AT`.
- The direction is defined from `Person` to `Company`.

Direction is part of the graph data. It carries business meaning: `Person -[:WORKS_AT]-> Company` can express that a person works at a company; if you reverse the arrow to `Company -[:WORKS_AT]-> Person`, that is a different directed structure.

## 2. OUTGOING and INCOMING in Spring Data Neo4j

In SDN, `@Relationship` declares the link between the current node and the entity referenced by the Java property. The `direction` attribute indicates how the relationship is oriented relative to the node being mapped.

- **OUTGOING:** the relationship leaves the current node. The node referenced by the Java property is at the arrowhead.
- **INCOMING:** the relationship enters the current node. The node referenced by the Java property is at the start of the relationship.

By default, `@Relationship` uses the `OUTGOING` direction if `direction` is not specified. Regardless of the direction used, the Java type of the property still describes the entity at the other end of the relationship.

Key point to remember: INCOMING does not reverse the relationship in the database. It states that the current node is the receiving end of the relationship, while the entity referenced by the property is the node at the starting end.

## 3. OUTGOING: relationships leaving the current node

Suppose a person works at a company. The `Person` entity can declare:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    @Relationship(
        type = "WORKS_AT",
        direction = Relationship.Direction.OUTGOING
    )
    private Company employer;

    protected Person() {
    }

    public Person(String id, String name, Company employer) {
        this.id = id;
        this.name = name;
        this.employer = employer;
    }

    public Company getEmployer() {
        return employer;
    }
}
```

In the example, SDN is mapping the `Person` node. The `employer` property references a `Company` entity. Because the direction is `OUTGOING`, the relationship starts at `Person` and goes to `Company`:

```cypher
MATCH (person:Person)-[:WORKS_AT]->(company:Company)
RETURN person, company
```

This can be read from the object's perspective:

- Current node: `Person`.
- Relationship property: `employer`.
- Referenced entity type: `Company`.
- Direction: leaving `Person`.
- Node at the arrowhead: `Company`.

Because each person in the example has only one current company, the property uses a single `Company` object. If the business rules allow a person to work at multiple companies, the Java model needs to use a collection such as `List<Company>` or `Set<Company>`.

## 4. INCOMING: relationships entering the current node

You can view the same `WORKS_AT` relationship from the company side. When mapping the `Company` node, the `employees` property references the `Person` nodes whose relationships enter the company:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Company")
public class Company {

    @Id
    private String id;

    private String name;

    @Relationship(
        type = "WORKS_AT",
        direction = Relationship.Direction.INCOMING
    )
    private List<Person> employees = new ArrayList<>();

    protected Company() {
    }

    public Company(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public List<Person> getEmployees() {
        return employees;
    }
}
```

Here, SDN is mapping the `Company` node. The `employees` property references `Person` entities, yet the relationship is still directed from person to company:

```cypher
MATCH (company:Company)<-[:WORKS_AT]-(person:Person)
RETURN company, person
```

How to read this from the object's perspective:

- Current node: `Company`.
- Relationship property: `employees`.
- Referenced entity type: `Person`.
- Direction: relationship entering `Company`.
- Node at the start: `Person`.

This is the most common point of confusion: the `employees` property resides on the `Company` entity and holds `Person` objects, but that does not mean the relationship goes from the company to the employees. The arrow in the graph still points from `Person` to `Company`.

## 5. Two perspectives, the same relationship

The two declarations above describe the same relationship in the graph:

- `Person.employer` uses `OUTGOING`: from Person to Company.
- `Company.employees` uses `INCOMING`: relationship from Person entering Company.

The two Java properties allow navigating from either side in the object model. They do not mean two different relationships need to be created in Neo4j. If the application needs bidirectional mapping, keep the same `type` and describe the direction corresponding to the node being mapped.

In a real-world example, you need to consider how to update the object graph to avoid accidentally creating two separate business links or making the two sides of the object graph inconsistent. Choose a clear owning side for updates in your service and verify the result after saving.

## 6. Reading the same relationship in Cypher in two orders

Cypher allows writing a pattern from the source node to the target node, or starting from the target node and writing the arrow pointing back from the source node.

The two queries below describe the same directed relationship:

```cypher
// Starting from Person
MATCH (person:Person)-[:WORKS_AT]->(company:Company)
RETURN person.name, company.name
```

```cypher
// Starting from Company
MATCH (company:Company)<-[:WORKS_AT]-(person:Person)
RETURN person.name, company.name
```

In the second query, the pattern is written from `Company` to `Person`, but the arrow still points toward `Company`. Therefore, the stored relationship is still:

```cypher
(person:Person)-[:WORKS_AT]->(company:Company)
```

Do not infer the relationship direction solely from the order in which nodes appear in the query. Look at the arrow.

A pattern without an arrow like the following:

```cypher
MATCH (a:Person)-[:KNOWS]-(b:Person)
RETURN a, b
```

will match relationships in both directions. This is a flexible search syntax in queries; it does not turn a relationship in Neo4j into an undirected relationship.

## 7. Another example: Movie and cast members

Suppose a movie model has the relationship:

```cypher
(:Person)-[:ACTED_IN]->(:Movie)
```

From the person side, we can map the movies that person acted in:

```java
@Node("Person")
public class Person {

    @Id
    private String id;

    @Relationship(
        type = "ACTED_IN",
        direction = Relationship.Direction.OUTGOING
    )
    private List<Movie> movies;
}
```

From the movie side, we can map the people who acted in it:

```java
@Node("Movie")
public class Movie {

    @Id
    private String id;

    @Relationship(
        type = "ACTED_IN",
        direction = Relationship.Direction.INCOMING
    )
    private List<Person> actors;
}
```

Both properties reference the node at the other end of the relationship:

- `Person.movies`: leaving Person to Movie.
- `Movie.actors`: relationship entering Movie from Person.

Corresponding Cypher:

```cypher
MATCH (person:Person)-[:ACTED_IN]->(movie:Movie)
RETURN person, movie
```

or written starting from the movie:

```cypher
MATCH (movie:Movie)<-[:ACTED_IN]-(person:Person)
RETURN movie, person
```

This perspective is useful when the same relationship type needs to be accessed from multiple entry points in the application, such as viewing an actor's filmography or a movie's cast list.

## 8. Choosing a single property vs. a collection

Relationship direction and the number of related nodes are two separate decisions.

- `direction` determines the relationship orientation relative to the current node.
- The Java property type determines how the application represents the number of nodes at the other end.

| Java property | Model meaning |
| --- | --- |
| `Company employer` | One Company node related to the current Person |
| `List<Company> companies` | Multiple Company nodes related to the current Person |
| `List<Person> employees` | Multiple Person nodes with relationships pointing into Company |
| `Person manager` | One Person node referenced at the other end |

For example, if a company has many employees, `List<Person>` is more suitable than a single `Person` property. If business rules guarantee that an employee has only one direct manager, a single property can be appropriate for that relationship.

The Java type does not automatically create a uniqueness rule at the database level. If business rules require a person to have only one primary company, that rule must be enforced via write workflows, constraints, or appropriate business validation.

## 9. Common mistakes

| Misconception | Correct understanding |
| --- | --- |
| `INCOMING` reverses the stored relationship direction | `INCOMING` maps relationships entering the current node; the stored direction remains unchanged |
| A field on Company holds Person, so the relationship goes from Company to Person | With `INCOMING`, Person is the source node and Company is the target node |
| The node referenced by the field is always the arrowhead | This is true for OUTGOING; with INCOMING, the field references the node at the start |
| Writing Cypher starting from Company makes Company the source | The arrow determines the direction; `(company)<-[:WORKS_AT]-(person)` is still Person → Company |
| Using OUTGOING and INCOMING creates two separate relationships | The two annotation directions can describe the same relationship from both sides |
| Using `List` means Neo4j stores a list-shaped relationship | `List` is how Java represents multiple related nodes; each link is still a relationship in the graph |

## 10. Self-check questions

Given the graph model:

```cypher
(:Person {name: 'An'})
    -[:PURCHASED]->
(:Product {name: 'Laptop'})
```

Answer the following:

1. If the `Person` entity has a field `Product purchasedProduct`, which direction fits this relationship?
2. If the `Product` entity has a field `List<Person> buyers`, which direction fits?
3. When mapping `Product.buyers` using `INCOMING`, which end of the relationship is the `Person` node on?
4. Do the two patterns `(p:Person)-[:PURCHASED]->(x:Product)` and `(x:Product)<-[:PURCHASED]-(p:Person)` describe two different relationships?
5. If a product has many buyers, should you use a single property or a collection on the `Product` side?

**Hint:** Identify the current node of the entity first. Then check whether the relationship is leaving or entering that node. Finally, determine the Java type of the referenced node.

## Conclusion

`OUTGOING` represents a relationship starting at the node being mapped; `INCOMING` represents a relationship ending at that node. The Java property always references the entity at the other end, but the referenced node will be the arrowhead for OUTGOING and the starting end for INCOMING.

When reading or designing relationship mappings in Spring Data Neo4j, identify the current node, the relationship type, the arrow direction in the graph, and the referenced node. These four elements help prevent reversing relationship directions, ensure the right target entity is chosen, and keep the Java model accurately reflecting the Neo4j data structure.
