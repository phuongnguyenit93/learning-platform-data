# The `save` Processing Path from Root Entity to Related Nodes and Relationships

In Spring Data Neo4j (SDN), calling `save` on a root entity's repository can persist the entire object graph referenced by that entity. SDN uses mapping metadata to identify nodes, properties, and relationships in the Java model, then coordinates with the Neo4j Java Driver to execute Cypher operations within a transaction.

This means `save` does not simply write the fields of a single Java object. If the root entity contains related entities via `@Relationship`, SDN must also handle the target nodes and the edges connecting them. For relationships with properties, the framework also needs to write the edge properties. Understanding this path helps you predict the impact of a save operation, avoid accidentally writing an incomplete graph, and choose the right API when you only want to update part of the data.

## 1. The Graph Model Being Saved

Suppose an application manages departments and employees. A department has multiple employees, and each `EMPLOYS` relationship includes role information. The graph model looks like this:

```mermaid
flowchart LR
    D[Department] -->|EMPLOYS {role}| E1[Employee]
    D -->|EMPLOYS {role}| E2[Employee]
    D -->|EMPLOYS {role}| E3[Employee]
```

In Java, `Department` is the root entity. The relationship collection on this entity holds `Employment` objects; each `Employment` object holds the target `Employee` node along with the relationship property.

## 2. Declaring the Root Entity and Related Nodes

The `Employee` entity represents the node at the target end:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Employee")
public class Employee {

    @Id
    @GeneratedValue
    private Long id;

    private String name;
    private String email;

    protected Employee() {
    }

    public Employee(String name, String email) {
        this.name = name;
        this.email = email;
    }

    public Long getId() {
        return id;
    }
}
```

The `Department` entity is the root node that the repository will save:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Department")
public class Department {

    @Id
    @GeneratedValue
    private Long id;

    private String code;
    private String name;

    @Relationship(type = "EMPLOYS", direction = Relationship.Direction.OUTGOING)
    private List<Employment> employments = new ArrayList<>();

    protected Department() {
    }

    public Department(String code, String name) {
        this.code = code;
        this.name = name;
    }

    public void addEmployee(Employee employee, String role) {
        employments.add(new Employment(employee, role));
    }

    public Long getId() {
        return id;
    }

    public List<Employment> getEmployments() {
        return employments;
    }
}
```

The relationship properties class describes the `EMPLOYS` edge:

```java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Employment {

    @RelationshipId
    private Long id;

    @TargetNode
    private Employee employee;

    private String role;

    protected Employment() {
    }

    public Employment(Employee employee, String role) {
        this.employee = employee;
        this.role = role;
    }

    public Employee getEmployee() {
        return employee;
    }

    public String getRole() {
        return role;
    }
}
```

`@Relationship` on `Department` defines the edge type and direction. `@RelationshipProperties` describes the data attached to the edge; `@TargetNode` points to the `Employee` entity; `@RelationshipId` is the persistence identifier of an existing relationship. Generated IDs do not need to be assigned by the application when creating a new graph.

## 3. Repository and Root Entity Save Operation

The repository declares the entity type and its corresponding ID type:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface DepartmentRepository
        extends Neo4jRepository<Department, Long> {

    Optional<Department> findByCode(String code);
}
```

The repository for the related node can be declared separately:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface EmployeeRepository extends Neo4jRepository<Employee, Long> {
}
```

When creating a department along with two new employees, the service builds the graph in memory and calls `save` once on the root entity:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DepartmentService {

    private final DepartmentRepository departments;

    public DepartmentService(DepartmentRepository departments) {
        this.departments = departments;
    }

    @Transactional
    public Department createDepartment() {
        Department department = new Department("ENG", "Engineering");

        Employee an = new Employee("An Nguyen", "an@example.com");
        Employee binh = new Employee("Binh Tran", "binh@example.com");

        department.addEmployee(an, "Lead");
        department.addEmployee(binh, "Developer");

        return departments.save(department);
    }
}
```

`departments.save(department)` is the starting point of the persistence operation. Because the two `Employee` objects are referenced through the `employments` collection, they are part of the graph that SDN needs to process when saving the root entity. Each relationship also carries the `role` property that must be written with the edge.

Use the object returned from `save`. With generated IDs, the saved result may contain identifiers that the original object did not yet have. This is also important for immutable entities or entities that use a copy mechanism when assigning IDs.

## 4. Processing Path from Repository to Neo4j

Conceptually, a `save` call goes through the following steps:

```mermaid
sequenceDiagram
    participant S as Service
    participant R as DepartmentRepository
    participant T as SDN Template / Operations
    participant M as Mapping metadata / converter
    participant D as Neo4j Java Driver
    participant N as Neo4j
    S->>R: save(department)
    R->>T: Request to save root entity
    T->>M: Analyze entity and referenced graph
    M-->>T: Nodes, properties, relationships, and targets
    T->>D: Execute Cypher operations
    D->>N: Write nodes and relationships in transaction
    N-->>D: Results and generated IDs
    D-->>T: Execution result
    T-->>R: Saved entity
    R-->>S: Return entity
```

The mapping and writing steps here describe the flow of responsibilities; they do not assert that SDN always emits exactly one Cypher statement or always writes each node in a fixed order. Depending on the graph structure, metadata, and SDN version, the framework may generate multiple statements or group operations appropriately to ensure nodes and relationships are persisted consistently.

Key responsibilities:

1. **Repository receives the root entity:** `save` takes `Department` and delegates the request to SDN's persistence mechanism.
2. **Mapping metadata analyzes the graph:** SDN identifies node labels, properties, IDs, declared relationships, and referenced target nodes.
3. **Data conversion:** Converters transform Java values into Neo4j-storable data types and extract relationship properties information.
4. **Write operation generation:** SDN constructs Cypher operations for the nodes and relationships in the graph.
5. **Driver execution:** The Neo4j Java Driver sends the commands to the server within the appropriate transaction.
6. **Return result:** Generated IDs and necessary data are reflected in the returned entity.

## 5. New Nodes and Existing Nodes

A graph can contain both new nodes and existing nodes. For entities using `@GeneratedValue`, a new object typically has no ID before saving. When saved, Neo4j creates the node and SDN receives the identifier to manage that entity.

When the graph references an entity that already has an identifier, SDN has the information needed to recognize that node during persistence. The object's data and state should accurately reflect what the application intends to save. Avoid creating a stripped-down object with only an ID and placing it in the graph if you do not intend to update the other properties of that node.

For example, if an employee already exists and the service wants to add them to a new department, load the employee entity first and create the relationship to that entity:

```java
Employee employee = employeeRepository.findById(employeeId)
    .orElseThrow(() -> new IllegalArgumentException("Employee not found"));

department.addEmployee(employee, "Reviewer");
departments.save(department);
```

In this example, `employeeRepository` is the repository for `Employee`. Loading the entity ensures the application works with the existing data and avoids accidentally writing an object missing other properties. If the business logic only needs to create an edge without loading the full entity, an explicit Cypher query with the appropriate business identifier can be used.

## 6. Relationships Are Also Part of the Saved Graph

SDN does not just save two nodes and ignore the edge. Relationships declared in the root entity are part of the mapping. For simple relationships, SDN reads the type and direction from `@Relationship`. For relationship properties, SDN also maps fields like `role` from the `Employment` object into properties on the edge.

The persisted graph can be inspected using Cypher:

```cypher
MATCH (d:Department {code: 'ENG'})-[r:EMPLOYS]->(e:Employee)
RETURN d.name AS department,
       e.name AS employee,
       r.role AS role;
```

The result shows three distinct parts: the `Department` node, the `Employee` node, and the `EMPLOYS` relationship carrying the `role` property. If the relationship mapping is missing in the entity or the collection does not contain the expected relationship objects, the persisted graph may not match the intended business structure.

## 7. Updating the Graph and the Significance of Relationship Collections

When you read an entity with relationships, modify the collection, and call `save`, SDN can synchronize changes according to the state of the mapped object graph. Therefore, the relationship collection is not merely auxiliary data for display; it participates in the persistence state of the entity.

For example, adding an employee to a previously loaded department:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DepartmentMembershipService {

    private final DepartmentRepository departments;
    private final EmployeeRepository employees;

    public DepartmentMembershipService(DepartmentRepository departments,
                                       EmployeeRepository employees) {
        this.departments = departments;
        this.employees = employees;
    }

    @Transactional
    public Department addEmployee(String departmentCode, Long employeeId, String role) {
        Department department = departments.findByCode(departmentCode)
            .orElseThrow(() -> new IllegalArgumentException("Department not found"));

        Employee employee = employees.findById(employeeId)
            .orElseThrow(() -> new IllegalArgumentException("Employee not found"));

        department.addEmployee(employee, role);
        return departments.save(department);
    }
}
```

When an element is removed from the collection and the entity is saved, the corresponding relationship may be deleted according to the graph state managed by SDN; the target node is not automatically deleted just because a relationship is removed. Distinguish between deleting an edge and deleting a node.

You should not create a new root entity containing only an `id` and an empty collection and save it as if it were the entire state of the graph, when the goal is only to change a single property. A stripped-down graph may not carry enough relationship information to express the intended update. For narrow updates, use an explicit Cypher query or read the existing entity, modify what needs to change, and then save.

## 8. Transactions and Graph Consistency

Saving a graph can involve multiple nodes and relationships. Those operations must execute within a transaction to avoid partial writes if a step fails. Repository write methods are transactional according to Spring Data configuration; for a use case involving multiple reads/writes or multiple repositories, place the transaction boundary at the service layer using `@Transactional`.

For example, `createDepartment` creates one department, two employees, and two relationships. If one write operation fails within the transaction, the changes belonging to that transaction roll back together. This prevents the graph from being partially saved relative to the use case's intent.

For reactive applications, use the corresponding reactive repository and reactive transaction manager. Do not mix imperative calls or manually open an external driver session inside a reactive transaction and assume they automatically participate in the same context.

## 9. When to Use `save`, and When to Use Direct Cypher?

| Need | Appropriate Approach |
|---|---|
| Create or update an entity along with its mapped relationship graph | `repository.save(entity)` |
| Add a loaded related entity to a relationship collection | Modify the object graph, then `save` the root entity |
| Update properties of a mapped relationship | Modify relationship properties, then `save` the root entity |
| Update a property across a large number of nodes | Direct Cypher via `@Query` or `Neo4jClient` |
| Create or delete edges based on complex conditions | Explicit Cypher via repository/client |
| Write very large graphs or batch operations | Design batched Cypher queries; avoid building the entire graph in memory |

`save` is convenient when the Java graph accurately reflects the state you want to persist. Direct Cypher is suitable when the operation has a narrow scope, requires bulk updates, or needs precise control over which edges are affected. With custom Cypher, bind parameters properly and verify the returned data explicitly.

## 10. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Assuming `save(root)` only writes the root node's fields | Referenced nodes and relationships may be overlooked in the developer's mental model | Treat the entire mapped object graph as the persistence scope to inspect |
| Placing an ID-only target object into the graph without understanding its state | May write incomplete data or unintentionally alter properties | Load the existing entity or use Cypher to create the edge by business ID |
| Saving a separately constructed root entity with an empty collection | Relationship state may not reflect the current graph | Read the existing entity and modify the collection, or use a scoped Cypher update |
| Forgetting to declare `@TargetNode` in relationship properties | SDN cannot identify the target node of the relationship object | Declare the target node explicitly |
| Manually assigning `@RelationshipId` | Interferes with internal identifiers managed by Neo4j/SDN | Let the framework manage relationship IDs |
| Performing multiple write operations without a business transaction | Graph may end up in a partial state when an error occurs | Place `@Transactional` around the use case |
| Using `save` for bulk updates on large graphs | High memory usage and many persistence operations | Use batched Cypher or set-based operations |

## 11. Self-Check

1. When calling `departmentRepository.save(department)`, why must SDN also process the referenced `Employee` objects?
2. What information do `@Relationship` and `@RelationshipProperties` provide for the graph-saving process?
3. Why should you use the entity returned from `save` when IDs are auto-generated?
4. When adding an existing employee to a department, why should you load that entity before creating the relationship?
5. What is the difference between removing a relationship from a collection and deleting a target node?
6. When should you use direct Cypher instead of saving the entire object graph via a repository?

By understanding `save` as a persistence operation on the graph mapped from the root entity, you can control the scope of affected nodes and relationships, organize transaction boundaries properly, and choose between object mapping and direct Cypher based on business needs.
