# Nodes, Multiple Labels, and the Role of Labels in Queries

In Neo4j, a node represents an entity in the business domain, while labels indicate which entity groups the node belongs to. A single node can carry multiple labels at the same time. Understanding the relationship between nodes and labels helps you model data clearly, write accurate Cypher queries, and map entities appropriately with Spring Data Neo4j.

## 1. Nodes store entities and properties

Neo4j is a graph database based on the property graph model. A graph typically consists of three components:

- **Node**: represents an entity, such as an employee, department, product, or database.
- **Relationship**: represents a directed link between two nodes, such as an employee `WORKS_IN` a department.
- **Property**: a key–value pair attached to a node or relationship, such as `employeeId`, `name`, or `createdAt`.

For example, the following node represents an employee:

```cypher
CREATE (p:Person {
    employeeId: 'E-104',
    name: 'Lan',
    department: 'Platform'
})
RETURN p;
```

In this example, `Person` is the label; `employeeId`, `name`, and `department` are properties. Labels classify the node, whereas properties describe the data of a specific node. Therefore, `Person` is not a property, and `name: 'Lan'` is not a label.

A node can exist without any labels or properties. However, in application models, we usually attach at least one label to identify the entity type and help queries start from an appropriate set of nodes.

## 2. A node can have multiple labels

Labels are a set of classification tags attached to a node. A node can carry multiple labels simultaneously—for instance, a person who is both a `Person` and an `Employee`:

```cypher
CREATE (p:Person:Employee {
    employeeId: 'E-104',
    name: 'Lan',
    department: 'Platform'
})
RETURN p, labels(p) AS nodeLabels;
```

The node above has two labels: `Person` and `Employee`. Both labels describe the same node; they do not create two separate nodes and do not create a relationship between two data types.

Key points to remember:

- Labels are for classification. `Person` can describe the group of people, while `Employee` describes the group of people who hold an employee role.
- Multiple labels can coexist on one node. A node can carry `Person`, `Employee`, and `Manager` if those classifications fit the domain.
- Labels do not create a data-type inheritance mechanism. Attaching `Employee` to a node does not automatically give the node the required properties of an `Employee` class in Java.
- Labels do not enforce a property schema. Two nodes both carrying `Person` can still have different sets of properties, unless the application or constraints enforce otherwise.
- Label names are case-sensitive. Maintain a consistent naming convention—for example, using `Person` rather than mixing `person` and `PERSON`.

Labels are also distinct from relationship types. `Employee` can be a node label, whereas `WORKS_IN` is a relationship type connecting an employee node to a department node:

```cypher
MATCH (p:Person:Employee), (d:Department)
CREATE (p)-[:WORKS_IN]->(d);
```

## 3. Labels determine match conditions in Cypher

When you place a label in a `MATCH` pattern, Cypher returns only nodes that have the requested label. When multiple labels are written together, the node must have **all** of those labels.

```cypher
// Every node classified as Person
MATCH (p:Person)
RETURN p;

// Only nodes that have both Person and Employee
MATCH (p:Person:Employee)
RETURN p;
```

If a node only has `Person`, the first query will find it, whereas the second query will not match it. The order of labels in the pattern does not change the condition's meaning: `:Person:Employee` requires both labels simultaneously.

You can also check labels in the `WHERE` clause:

```cypher
MATCH (n:Person)
WHERE n:Employee
RETURN n;
```

The query above is semantically equivalent to `MATCH (n:Person:Employee)`. Writing the label check in `WHERE` is useful when the label condition needs to be combined with other predicates:

```cypher
MATCH (p:Person)
WHERE p:Employee
  AND p.department = 'Platform'
RETURN p.employeeId, p.name;
```

### Finding nodes with one of several labels

If the goal is to retrieve nodes belonging to `Person` **or** `Organization`, do not write the two labels consecutively because that means AND. You can use an OR condition:

```cypher
MATCH (n)
WHERE n:Person OR n:Organization
RETURN n;
```

Similarly, you can exclude a group of nodes using `NOT`:

```cypher
MATCH (p:Person)
WHERE NOT p:Employee
RETURN p;
```

The final query returns nodes that have the `Person` label but do not have the `Employee` label.

### Reading a node's list of labels

The `labels()` function returns the list of labels currently attached to a node:

```cypher
MATCH (n)
WHERE n.employeeId = 'E-104'
RETURN labels(n) AS labels;
```

The result is a list. You should not rely on element order in the list to infer which label is primary or secondary; instead, check for label presence according to your exact needs.

## 4. Adding and removing labels

Cypher provides `SET` to add labels and `REMOVE` to remove labels. These operations update the matched node in place:

```cypher
// Add the Employee label to a Person
MATCH (p:Person {employeeId: 'E-104'})
SET p:Employee
RETURN p;

// Remove the Employee label while keeping the node and its properties
MATCH (p:Person {employeeId: 'E-104'})
REMOVE p:Employee
RETURN p;
```

`REMOVE p:Employee` only removes the specified label; it does not delete the node or its properties. By contrast, `DELETE p` deletes the node and only succeeds when the node has no remaining relationships; `DETACH DELETE p` also deletes any relationships attached to the node. Choose the operation that matches your business intent.

When adding labels, make sure the node lookup condition is sufficiently precise. If you use a business identifier property such as `employeeId`, ensure that its value is unique within the corresponding label using an appropriate constraint. This prevents accidentally updating multiple nodes and supports reliable queries.

## 5. Mapping nodes and labels with Spring Data Neo4j

Spring Data Neo4j (SDN) maps nodes in Neo4j into Java objects. The `@Node` annotation specifies the primary label used for the entity:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String employeeId;

    private String name;
    private String department;

    protected Person() {
    }

    public Person(String employeeId, String name, String department) {
        this.employeeId = employeeId;
        this.name = name;
        this.department = department;
    }

    // Getters and setters omitted to focus on node mapping.
}
```

When saving a `Person`, SDN maps the object to a node carrying the `Person` label and the corresponding properties. The `employeeId` field in this example is an application-assigned identifier; therefore, the application must ensure it is populated and unique according to its data rules. In a project using Neo4j-generated identifiers, choose the `@Id` and `@GeneratedValue` declarations appropriate for your SDN version.

A repository can declare a Cypher query to filter across multiple labels simultaneously:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person:Employee)
        WHERE p.department = $department
        RETURN p
        """)
    List<Person> findEmployeesByDepartment(String department);
}
```

The method above returns nodes that have both `Person` and `Employee` and whose `department` equals the parameter value. The parameter is passed separately rather than concatenating input into the Cypher string, keeping the query clear and preventing errors when input contains special characters.

If the application needs additional labels that change according to business logic, define clearly where they are managed. You can update labels via Cypher queries in a repository, or map dynamic labels using SDN's `@DynamicLabels` mechanism when the entity model needs to read and write that set of labels. Do not assume every additional label on a node corresponds to a separate Java class.

Example repository method updating a label in a single statement:

```java
@Query("""
    MATCH (p:Person {employeeId: $employeeId})
    SET p:Employee
    RETURN p
    """)
Person markAsEmployee(String employeeId);
```

When updating a label is part of a multi-step write flow, wrap the related operations in the same transaction using Spring's transaction mechanism, such as `@Transactional` in the service layer. This ensures that data changes belonging together commit or roll back together.

## 6. Using labels to write optimization-friendly queries

Labels do more than make queries easier to read. Neo4j can use labels to narrow the set of nodes to inspect and select indexes bound to a label and property pair. For instance, if the application frequently looks up employees by identifier code, create a constraint or index on that property:

```cypher
CREATE CONSTRAINT person_employee_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.employeeId IS UNIQUE;
```

Queries can then specify both the label and property:

```cypher
MATCH (p:Person {employeeId: $employeeId})
RETURN p;
```

A uniqueness constraint both protects data integrity and creates a backing index to speed up lookups. The constraint syntax above is for Neo4j versions that support modern syntax; check your server version if the project runs an older release.

Practical guidelines:

1. Name labels after stable business domain concepts, such as `Person`, `Product`, and `Department`.
2. Use multiple labels when a node genuinely belongs to multiple groups with independent meaning, such as `Person` and `Employee`.
3. In queries, specify the most selective label possible to limit the node set and express intent clearly.
4. Create indexes or constraints on properties commonly used for lookups, paired with the corresponding label.
5. Avoid creating arbitrary labels from user input or using labels for every kind of flexible categorization. For highly volatile data, properties or category nodes connected via relationships may fit better.

To inspect the execution plan, use `EXPLAIN` to view the plan without executing the query, or `PROFILE` to run the query and collect actual execution metrics:

```cypher
EXPLAIN
MATCH (p:Person {employeeId: 'E-104'})
RETURN p;
```

Plans can vary based on Neo4j version, existing indexes, data statistics, and predicate selectivity. Therefore, evaluate with queries and datasets representative of your application's actual workload.

## 7. Common mistakes

| Pattern or assumption | Issue | How to handle it |
|---|---|---|
| `MATCH (n:Person:Employee)` intending OR | Cypher requires the node to have both labels | Use `WHERE n:Person OR n:Employee` |
| Treating labels like properties | Labels and properties serve different roles | Use `labels(n)` to inspect labels; access `n.name` to read a property |
| Assuming labels create Java inheritance | Neo4j does not automatically create class structure or required properties from labels | Design mappings and validate data in the application layer or constraints |
| Using `REMOVE` to delete a node | `REMOVE` only detaches the specified label or property | Use `DELETE` or `DETACH DELETE` when you actually want to delete the node |
| Querying `MATCH (n)` and filtering later when node type is known | May scan a broad set of nodes and obscure query intent | Add the appropriate label directly in the pattern |
| Using display names as unique identifiers | Multiple entities can share a name or change names | Use a stable business key and a uniqueness constraint |

## 8. Putting it together

Create a few nodes with different labels:

```cypher
CREATE
  (:Person:Employee {employeeId: 'E-104', name: 'Lan', department: 'Platform'}),
  (:Person {employeeId: 'C-201', name: 'Minh'}),
  (:Organization {organizationId: 'ORG-01', name: 'Rental App'});
```

Try each of the following queries in turn and explain the differences:

```cypher
// A. All nodes that are Person
MATCH (n:Person)
RETURN n;

// B. Only Person nodes that are also Employee
MATCH (n:Person:Employee)
RETURN n;

// C. Person or Organization
MATCH (n)
WHERE n:Person OR n:Organization
RETURN n;

// D. View labels of each node
MATCH (n)
RETURN n.name, labels(n);
```

Expected takeaway: query A returns Lan and Minh; query B returns only Lan; query C returns both `Person` nodes and the `Organization` node. Query D shows that each node can carry one or multiple labels. From there, choose appropriate labels for each entity in SDN and write repository queries based on the exact classification rules of your data.

## Conclusion

Nodes are entities, properties describe entities, and labels classify nodes. A single node can carry multiple labels, and a Cypher query with multiple consecutive labels requires the node to match all of them. When using Spring Data Neo4j, map the primary label with `@Node`, manage additional labels deliberately, and write repository queries that accurately reflect AND/OR semantics. This modeling approach keeps graph data clear, queries accurate, and indexes effective.
