# Mapping a single relationship with an entity property

In Neo4j, a relationship connects two nodes and expresses how entities relate to one another. With Spring Data Neo4j (SDN), when an entity only needs to reference a single node at the other end of a relationship, we can declare a single entity property and annotate it with `@Relationship`. SDN uses this metadata to read and write the link in the graph.

For example, each employee in the application model belongs to one department. The `Employee` entity has a `Department department` property; the `WORKS_IN` relationship connects the employee node to the department node. This mapping approach fits when the business model expects an employee to have at most one department at a time.

## 1. Relationships in the graph and entity properties

Neo4j stores relationships independently of node properties. A relationship has a type, a direction, and can have its own properties. For example:

```cypher
CREATE (e:Employee {employeeId: 'E-101', name: 'Lan'})
CREATE (d:Department {departmentId: 'D-01', name: 'Platform'})
CREATE (e)-[:WORKS_IN]->(d);
```

The graph has two nodes and a `WORKS_IN` relationship directed from `Employee` to `Department`:

```mermaid
graph LR
    E[Employee E-101] -->|WORKS_IN| D[Department D-01]
```

In Java, we can represent the other end of the relationship with an entity property:

```java
private Department department;
```

The `department` property is not a property stored directly on the `Employee` node. It is a reference to the `Department` node that SDN resolves through the declared relationship. The `WORKS_IN` relationship type remains a separate relationship in Neo4j.

## 2. Using `@Relationship` for a single property

The `@Relationship` annotation belongs to the `org.springframework.data.neo4j.core.schema` package. The `type` attribute specifies the relationship type in the graph; `direction` specifies the relationship direction relative to the entity's node that declares the property.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Direction;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Employee")
public class Employee {

    @Id
    private String employeeId;

    private String name;

    @Relationship(type = "WORKS_IN", direction = Direction.OUTGOING)
    private Department department;

    protected Employee() {
    }

    public Employee(String employeeId, String name) {
        this.employeeId = employeeId;
        this.name = name;
    }

    public void assignTo(Department department) {
        this.department = department;
    }

    public Department getDepartment() {
        return department;
    }
}
```

The node at the other end is also mapped as an entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Department")
public class Department {

    @Id
    private String departmentId;

    private String name;

    protected Department() {
    }

    public Department(String departmentId, String name) {
        this.departmentId = departmentId;
        this.name = name;
    }
}
```

In this example:

- `@Node("Employee")` and `@Node("Department")` define the labels of the two node types.
- `@Id` identifies the ID property of each entity. The identifiers in the example are application-assigned.
- `@Relationship(type = "WORKS_IN")` maps the `department` property via the `WORKS_IN` relationship type.
- `Direction.OUTGOING` means the relationship goes from the current `Employee` node to the `Department` node.
- The Java type `Department` is a single entity, so the property represents a single target link according to the object model.

When `direction` is omitted, SDN uses `Direction.OUTGOING` by default. It should be declared explicitly to improve readability or when the graph has many relationship types to avoid misunderstanding the direction.

## 3. Relationship direction is calculated from the property-owning entity

`direction` is interpreted relative to the node of the entity containing the `@Relationship` property. With `Employee.department` and `Direction.OUTGOING`, the corresponding pattern is:

```cypher
(employee:Employee)-[:WORKS_IN]->(department:Department)
```

If the graph data is stored in the opposite direction, the property on `Employee` must declare `Direction.INCOMING`:

```java
@Relationship(type = "WORKS_IN", direction = Direction.INCOMING)
private Department department;
```

The pattern is then:

```cypher
(department:Department)-[:WORKS_IN]->(employee:Employee)
```

Changing `direction` does not change the relationship type name and does not automatically reverse existing data in Neo4j. It changes the direction SDN uses to locate and manage the relationship when mapping the property. Match the annotation against the actual arrow direction in the graph.

## 4. Reading and saving an entity with a single relationship

Entity repositories still extend `Neo4jRepository` as usual:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface EmployeeRepository
        extends Neo4jRepository<Employee, String> {
}

public interface DepartmentRepository
        extends Neo4jRepository<Department, String> {
}
```

When assigning an employee to an existing department, the service can load both entities, assign the reference, and save the aggregate root:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EmployeeService {

    private final EmployeeRepository employees;
    private final DepartmentRepository departments;

    public EmployeeService(
            EmployeeRepository employees,
            DepartmentRepository departments) {
        this.employees = employees;
        this.departments = departments;
    }

    @Transactional
    public void assignDepartment(String employeeId, String departmentId) {
        Employee employee = employees.findById(employeeId)
                .orElseThrow(() -> new IllegalArgumentException("Employee not found"));
        Department department = departments.findById(departmentId)
                .orElseThrow(() -> new IllegalArgumentException("Department not found"));

        employee.assignTo(department);
        employees.save(employee);
    }
}
```

The example illustrates orchestration in the service layer: loading the required entities, updating the relationship property on `Employee`, and then saving `Employee` within a transaction. Configure the application's Neo4j transaction manager so `@Transactional` manages the repository operations within the same transaction.

When reading an entity via a repository, SDN uses mapping metadata to load the declared relationships according to the repository's query mechanism and SDN version. If a use case must guarantee that a relationship is loaded, inspect the actual query or use a custom query returning the full required data; do not assume a projection with only a few fields is equivalent to a full aggregate.

## 5. Updating or replacing a single relationship

In a model where an employee belongs to only one department, changing departments requires replacing the old relationship. If operating directly with Cypher, match both nodes first, then delete old relationships of the same type and create the new relationship in the same statement:

```cypher
MATCH (e:Employee {employeeId: $employeeId}),
      (d:Department {departmentId: $departmentId})
OPTIONAL MATCH (e)-[old:WORKS_IN]->()
WITH e, d, collect(old) AS oldRelationships
FOREACH (r IN oldRelationships | DELETE r)
CREATE (e)-[:WORKS_IN]->(d)
RETURN e, d;
```

Because both nodes are matched before the deletion step, if the employee or department does not exist, the query does not proceed to the modification part. `collect(old)` ignores null values when no old relationship exists; `FOREACH` then deletes nothing. The statement deletes `WORKS_IN` relationships leaving the employee and creates a new link to the selected department.

In an SDN application, the change can be performed through the entity's `department` property and saving the root, provided the entity is loaded with sufficient data and the save semantics of the SDN version in use are suitable. When using custom Cypher to modify relationships, consider synchronizing entity state in the persistence context and avoid continuing to save a stale object graph after the graph has been updated directly.

## 6. A single property does not automatically enforce cardinality in Neo4j

This is an important modeling point. The Java field `Department department` represents a single link target in the object model, yet Neo4j still allows an `Employee` node to have multiple `WORKS_IN` relationships pointing to multiple `Department` nodes.

For example, the following data is still valid at the graph level:

```cypher
MATCH (e:Employee {employeeId: 'E-101'})
MATCH (d1:Department {departmentId: 'D-01'})
MATCH (d2:Department {departmentId: 'D-02'})
CREATE (e)-[:WORKS_IN]->(d1)
CREATE (e)-[:WORKS_IN]->(d2);
```

However, this data contradicts the assumption of a single `department` property. SDN mapping is not a database cardinality constraint. The application must protect the single-department rule using service/domain logic or controlled write statements, and clean up stale data if multiple links already exist.

If an employee can work in multiple departments, model the cardinality properly with a collection:

```java
@Relationship(type = "WORKS_IN", direction = Direction.OUTGOING)
private List<Department> departments;
```

Or use `Set<Department>` if you need to represent a set of distinct targets based on entity equality. Choose the collection type based on business rules and how the application needs to handle ordering or duplicates.

## 7. When the relationship has its own properties

A single entity property is appropriate when you need to reference the target node and the relationship has no business data to map. If the relationship has properties such as `startDate`, `role`, `allocationPercent`, or `status`, use `@RelationshipProperties` together with `@TargetNode`.

For example, the relationship of an employee working in a department may need to store the start date:

```java
import java.time.LocalDate;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class DepartmentAssignment {

    @RelationshipId
    private Long id;

    private LocalDate startDate;

    @TargetNode
    private Department department;
}
```

Then the entity owning the relationship uses a property of the wrapper type:

```java
import org.springframework.data.neo4j.core.schema.Direction;
import org.springframework.data.neo4j.core.schema.Relationship;

@Relationship(type = "WORKS_IN", direction = Direction.OUTGOING)
private DepartmentAssignment assignment;
```

In this case, `assignment` represents a relationship object with properties and a target node. This is a different model from a direct `Department department`. Do not create a wrapper if the relationship only serves to connect two nodes and has no properties of its own.

## 8. Verifying the mapping with Cypher

When an entity is not loaded as expected, inspect the graph data independently of the Java mapping. With the `Employee` and `Department` example, you can run:

```cypher
MATCH (e:Employee {employeeId: $employeeId})-[r:WORKS_IN]->(d:Department)
RETURN e.employeeId AS employeeId,
       type(r) AS relationshipType,
       d.departmentId AS departmentId,
       d.name AS departmentName;
```

The query confirms four points:

1. The source node has the correct label and identifier.
2. The relationship has the exact type `WORKS_IN`.
3. The relationship direction goes from `Employee` to `Department`.
4. The target node has the expected label and identifier.

If the query returns no results, check whether the data was created, whether the type matches case sensitivity, and whether the `direction` annotation matches the direction in the graph. If it returns multiple rows for the same employee, check the cardinality rules of the single-property model.

## 9. Common mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Confusing an entity property with a node property | Searching for `department` as a property on `Employee` in Cypher while the actual data is on a relationship | Query using a relationship pattern |
| Setting the wrong `direction` | SDN fails to find the link according to the declared mapping | Match `OUTGOING`/`INCOMING` against the arrow direction in the graph |
| Using a single field when the graph has multiple target nodes | The object model does not reflect the actual cardinality | Clean up data or switch to a collection |
| Assuming a single field creates a database constraint | Other data writes can still create multiple relationships | Enforce cardinality in write logic and data validation |
| Using `@RelationshipProperties` when there are no relationship properties | Unnecessary mapping complexity | Use the target entity property directly |
| Using a partially loaded entity to save an entire aggregate | Risk of corrupting relationship state during synchronization | Load sufficient data needed for writing or use explicitly scoped Cypher commands |
| Updating with Cypher directly and then saving a stale object graph | In-memory state may no longer be in sync with the graph | Reload the entity or end the appropriate transaction/context before the next write |

## 10. Practice Exercises

Create an employee and a department, then connect them with a `WORKS_IN` relationship:

```cypher
CREATE (e:Employee {employeeId: 'E-201', name: 'Minh'})
CREATE (d:Department {departmentId: 'D-10', name: 'Engineering'})
CREATE (e)-[:WORKS_IN]->(d);
```

Complete the following tasks:

1. Write the `Employee` entity with a `Department department` property annotated with `@Relationship(type = "WORKS_IN", direction = Direction.OUTGOING)`.
2. Write the `Department` entity and repositories for both entities.
3. Use the repository to load the employee and verify the department is mapped to the `department` property.
4. Change the employee's department using a service with `@Transactional`.
5. Run Cypher to verify the relationship type and direction after the update.
6. Create a second `WORKS_IN` relationship to observe why graph cardinality can conflict with a single Java property.
7. If the business allows multiple departments, change the field to `List<Department>` and re-evaluate the mapping.

After the exercise, explain how `@Relationship` determines how SDN traverses the graph from an entity, how `direction` is evaluated relative to the entity containing the field, and how a single field type only expresses an object-model cardinality assumption.

## Conclusion

A single entity property annotated with `@Relationship` allows Spring Data Neo4j to map one target node via the declared relationship type and direction. `Direction.OUTGOING` and `Direction.INCOMING` are always interpreted relative to the node of the entity owning the property. A single field expresses the expectation of one link target in the Java model, but does not automatically create a cardinality constraint in Neo4j. Choose a single entity type or a collection based on business rules, use `@RelationshipProperties` when the relationship has its own data, and inspect the graph with Cypher whenever you need to verify the mapping.
