# Distinguishing Tree Data from Object Graphs with Cycles

JSON is organized in a nested structure: objects contain properties, arrays contain elements, and each value can in turn be another object or array. This structure forms a **data tree**. In Java, objects can reference one another, multiple objects can point to the same instance, and an object can reference back to the object that created it. Therefore, a Java model can be an **object graph**, including graphs with cycles.

This difference is critical when using Jackson. An object graph may contain reference cycles that ordinary nested JSON cannot directly represent. If you serialize a graph with cycles without a handling strategy, Jackson may recurse repeatedly, throw an error, or overflow the stack. Conversely, if a graph has multiple references pointing to the same object, default JSON may write that object's content multiple times and create separate instances when read back.

To handle this properly, you need to understand JSON's tree structure, Java's reference structure, and then choose an appropriate representation: convert the graph into a tree-shaped DTO, ignore one reference direction, use a managed/back reference pair, or use object identity to preserve reference relationships.

## 1. What is tree data?

A data tree has one root node. Child nodes are connected downward from parent nodes. In a typical tree, each node (except the root) has one parent node, and there is no path leading back to an already-visited node.

JSON objects and arrays can be nested:

~~~json
{
  "orderId": "ORD-100",
  "customer": {
    "id": "CUS-01",
    "name": "An"
  },
  "items": [
    {
      "sku": "KB-01",
      "quantity": 2
    },
    {
      "sku": "MS-02",
      "quantity": 1
    }
  ]
}
~~~

You can visualize the structure:

~~~mermaid
flowchart TD
    R[Root object] --> O[orderId]
    R --> C[customer]
    R --> I[items array]
    C --> CI[id]
    C --> CN[name]
    I --> E0[Item 0]
    I --> E1[Item 1]
    E0 --> S0[sku]
    E0 --> Q0[quantity]
    E1 --> S1[sku]
    E1 --> Q1[quantity]
~~~

Characteristics of this representation:

- There is a single starting point: the root.
- Every property or element resides inside a parent object/array.
- Data flows downward from the root to child branches.
- There is no standard JSON syntax for a value to declare that it is the same object appearing at another location.
- There is no standard JSON syntax for a node to point back up to its parent.

A JSON document can repeat the same content in multiple places, but each occurrence is still a separate value in the document. Plain JSON does not store the concept that "these two locations reference the exact same Java instance."

## 2. What is a Java object graph?

In Java, an object variable stores a reference to an instance. One instance can be referenced by multiple other objects; an object can also hold references to other objects. When representing instances as nodes and reference fields as edges, we have an object graph.

A graph can have:
- A parent object referencing multiple child objects.
- A child object holding a back reference to its parent object.
- Two objects referencing the same third object.
- Objects referencing one another in a loop to form a cycle.
- Multiple different paths leading to the same instance.

### 2.1. Unidirectional reference

For example, `Order` referencing `Customer`:

~~~java
public class Order {
    private String id;
    private Customer customer;

    // Constructor, getters, and setters.
}

public class Customer {
    private String name;

    // Constructor, getters, and setters.
}
~~~

Java relationship:

~~~mermaid
flowchart LR
    O[Order] --> C[Customer]
~~~

This is a unidirectional relationship and does not create a cycle. Jackson can serialize it into nested JSON naturally:

~~~json
{
  "id": "ORD-100",
  "customer": {
    "name": "An"
  }
}
~~~

### 2.2. Bidirectional reference creating a cycle

In a parent-child relationship model, the parent object often holds a list of children, while each child object holds a reference back to the parent:

~~~java
public class Department {
    private String name;
    private List<Employee> employees;

    // Constructor, getters, and setters.
}

public class Employee {
    private String name;
    private Department department;

    // Constructor, getters, and setters.
}
~~~

When wiring the relationship:

~~~java
Department department = new Department();
department.setName("Engineering");

Employee employee = new Employee();
employee.setName("An");

employee.setDepartment(department);
department.setEmployees(List.of(employee));
~~~

The graph now has a cycle:

~~~mermaid
flowchart LR
    D[Department] -->|employees| E[Employee]
    E -->|department| D
~~~

If Jackson serializes `Department`, it traverses to `employees`, then to `Employee`'s `department`, and then back to `Department`'s `employees`. The process can repeat indefinitely because each object leads back to an already-visited object.

This is the fundamental difference between an object graph and a JSON tree: a graph has edges pointing back to previously visited nodes; nested JSON has no such object references.

## 3. Sharing the same instance is also different from duplicating data

It is not only cycles that create differences. A graph may have no cycles yet still have multiple edges pointing to the same instance.

For example, two addresses sharing a single `Address` object:

~~~java
Address address = new Address("12 Nguyen Hue", "HCMC");

Customer customer = new Customer();
customer.setBillingAddress(address);
customer.setShippingAddress(address);
~~~

Java graph:

~~~mermaid
flowchart TD
    C[Customer] --> B[billingAddress]
    C --> S[shippingAddress]
    B --> A[Address instance]
    S --> A
~~~

`billingAddress` and `shippingAddress` are two properties, but both reference the same `Address` instance.

If serialized using default nested JSON, the result typically looks like:

~~~json
{
  "billingAddress": {
    "street": "12 Nguyen Hue",
    "city": "HCMC"
  },
  "shippingAddress": {
    "street": "12 Nguyen Hue",
    "city": "HCMC"
  }
}
~~~

The `Address` content is written twice. JSON does not indicate that the two branches originally pointed to a single instance.

When deserializing the JSON above into `Customer`, Jackson typically creates two independent `Address` objects. The data may be equal, but the identity relationship is lost:

~~~java
assertEquals(
        customer.getBillingAddress(),
        customer.getShippingAddress()
);

// Fails without an object identity mechanism:
assertSame(
        customer.getBillingAddress(),
        customer.getShippingAddress()
);
~~~

`assertEquals` may pass if `Address` implements value-based `equals`. `assertSame` passes only when both properties point to the exact same instance.

You need to distinguish:

- **Value equality**: two objects have equivalent data.
- **Object identity**: two references point to the exact same instance.
- **Graph topology**: how instances are linked together.

Default nested JSON primarily preserves values, not the identity and full topology of a Java object graph.

## 4. Why can Jackson fail when serializing cycles?

Jackson Databind typically traverses an object's properties to produce JSON. When encountering a property containing another object, the serializer continues serializing that object. If the child object references the original object, the serializer can return to an already-visited node.

For example:

~~~java
public class Node {
    private String name;
    private Node next;

    // Getters and setters.
}
~~~

Creating a self-referencing cycle:

~~~java
Node node = new Node();
node.setName("A");
node.setNext(node);

String json = mapper.writeValueAsString(node);
~~~

The graph is:

~~~mermaid
flowchart LR
    A[Node A] -->|next| A
~~~

Without an identity configuration or a way to remove circular references, Jackson cannot represent this cycle with ordinary nested JSON. Depending on the cycle's shape, serializer/configuration, and version, it may detect a direct self-reference and throw `JsonMappingException`, or continue recursing on indirect cycles until hitting an error or stack overflow.

An indirect cycle:

~~~java
Node first = new Node();
Node second = new Node();

first.setName("A");
second.setName("B");

first.setNext(second);
second.setNext(first);
~~~

Relationship:

~~~mermaid
flowchart LR
    A[Node A] --> B[Node B]
    B --> A
~~~

You should not rely on Jackson automatically figuring out how to break the cycle. The application must decide the JSON representation for that graph.

## 5. Approach 1: Convert the object graph into a tree-shaped DTO

For REST APIs or messages exchanged between systems, the easiest-to-control approach is usually designing a DTO that contains only the data the client needs. A DTO does not need to replicate all bidirectional relationships of an entity.

For example, an entity/domain model with a bidirectional relationship:

~~~java
public class Department {
    private Long id;
    private String name;
    private List<Employee> employees;
}

public class Employee {
    private Long id;
    private String name;
    private Department department;
}
~~~

The DTO can represent it unidirectionally:

~~~java
public record DepartmentResponse(
        Long id,
        String name,
        List<EmployeeSummary> employees
) {
}

public record EmployeeSummary(
        Long id,
        String name
) {
}
~~~

Manual mapper:

~~~java
DepartmentResponse toResponse(Department department) {
    List<EmployeeSummary> employees = department.getEmployees()
            .stream()
            .map(employee -> new EmployeeSummary(
                    employee.getId(),
                    employee.getName()
            ))
            .toList();

    return new DepartmentResponse(
            department.getId(),
            department.getName(),
            employees
    );
}
~~~

Resulting JSON:

~~~json
{
  "id": 10,
  "name": "Engineering",
  "employees": [
    {
      "id": 101,
      "name": "An"
    }
  ]
}
~~~

The DTO does not include `Department` again inside each `EmployeeSummary`, so the output structure is a tree without cycles.

Advantages:
- Clear JSON contract, decoupled from the entire entity graph.
- Avoids accidentally serializing internal relationships.
- Controls response depth and size.
- Easier API versioning.
- Avoids exposing every database relationship externally.

This is usually the best option when JSON is a public API contract. If the client needs to load the department from an employee, you can return `departmentId` or a separate reference endpoint instead of embedding the entire parent object again.

## 6. Approach 2: @JsonManagedReference and @JsonBackReference

Jackson provides an annotation pair to handle bidirectional parent-child relationships in a single serialization direction.

- `@JsonManagedReference`: marks the forward/parent reference side, which is serialized normally.
- `@JsonBackReference`: marks the back reference side to the parent, which is omitted during serialization; during deserialization, Jackson can reattach the back reference.

### 6.1. Declaring the parent side and child side

~~~java
import com.fasterxml.jackson.annotation.JsonBackReference;
import com.fasterxml.jackson.annotation.JsonManagedReference;

public class Department {

    private String name;

    @JsonManagedReference
    private List<Employee> employees;

    public Department() {
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public List<Employee> getEmployees() {
        return employees;
    }

    public void setEmployees(List<Employee> employees) {
        this.employees = employees;
    }
}
~~~

~~~java
public class Employee {

    private String name;

    @JsonBackReference
    private Department department;

    public Employee() {
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Department getDepartment() {
        return department;
    }

    public void setDepartment(Department department) {
        this.department = department;
    }
}
~~~

### 6.2. Serialization result

When serializing `Department`:

~~~java
String json = mapper.writeValueAsString(department);
~~~

JSON only follows the `Department -> employees` direction:

~~~json
{
  "name": "Engineering",
  "employees": [
    {
      "name": "An"
    },
    {
      "name": "Binh"
    }
  ]
}
~~~

The `department` property in `Employee` is omitted on the serialization side, eliminating the loop.

### 6.3. Deserialization result

When reading the JSON into `Department`:

~~~java
Department restored = mapper.readValue(json, Department.class);

Employee employee = restored.getEmployees().get(0);

assertSame(restored, employee.getDepartment());
~~~

Jackson can bind `Employee`'s back reference to the exact `Department` being created. Thus, the Java object graph can restore the bidirectional relationship even though the JSON represents only one direction.

### 6.4. Limitations of managed/back references

This annotation pair fits parent-child relationships that have one clear forward direction and one back direction. It is not a general solution for all graphs:

- A back reference must correspond to a matching managed reference.
- If there are multiple parent-child relationships in the same class, use the `value` name to define separate reference pairs.
- The back reference is the direction omitted from JSON; clients do not receive both directions explicitly.
- Not suitable when a node has multiple independent parents or a graph has arbitrary linking paths.
- Does not replace a graph format with explicit object identity.

If there are multiple relationship pairs:

~~~java
@JsonManagedReference("department-employees")
private List<Employee> employees;

@JsonBackReference("department-employees")
private Department department;
~~~

Pair names help Jackson distinguish different relationships.

## 7. Approach 3: @JsonIgnore on the back reference

If you only need to prevent serialization of a property that causes a loop and do not need Jackson to automatically reattach the back reference during deserialization, you can use `@JsonIgnore`.

~~~java
public class Employee {

    private String name;

    @JsonIgnore
    private Department department;

    // Getters and setters.
}
~~~

When serializing `Department`, `Employee`'s `department` property is ignored. The JSON has a unidirectional structure similar to managed/back reference.

Key differences:
- `@JsonIgnore` excludes the property from Jackson processing according to annotation configuration.
- `@JsonBackReference` is part of a relationship pair; Jackson knows how to reattach the back reference during deserialization.
- `@JsonIgnore` is simpler if the back link is purely internal data and does not require automatic restoration.

Choose based on read-back requirements. If you need to restore the parent-child relationship on deserialization, managed/back references usually express the intent better.

## 8. Approach 4: @JsonIdentityInfo to represent object identity

If clients need to preserve reference relationships between objects, cutting one direction may lose information. In that case, object identity can be used.

`@JsonIdentityInfo` instructs Jackson to identify objects using an ID. Once an object has appeared in the JSON, subsequent references can be represented by the ID instead of re-serializing the entire object.

### 8.1. Using an existing ID in the model

Example `GraphNode` graph:

~~~java
import com.fasterxml.jackson.annotation.JsonIdentityInfo;
import com.fasterxml.jackson.annotation.ObjectIdGenerators;

@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
public class GraphNode {

    private String id;
    private List<GraphNode> neighbors;

    public GraphNode() {
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public List<GraphNode> getNeighbors() {
        return neighbors;
    }

    public void setNeighbors(List<GraphNode> neighbors) {
        this.neighbors = neighbors;
    }
}
~~~

Creating a cycle:

~~~java
GraphNode a = new GraphNode();
a.setId("A");

GraphNode b = new GraphNode();
b.setId("B");

a.setNeighbors(new ArrayList<>(List.of(b)));
b.setNeighbors(new ArrayList<>(List.of(a)));
~~~

Relationship:

~~~mermaid
flowchart LR
    A[Node A] --> B[Node B]
    B --> A
~~~

Serialize:

~~~java
String json = mapper.writeValueAsString(a);
~~~

An illustrative JSON form:

~~~json
{
  "id": "A",
  "neighbors": [
    {
      "id": "B",
      "neighbors": [
        "A"
      ]
    }
  ]
}
~~~

Object `A` is written in full on its first appearance. When `B` references `A` back, Jackson can write the ID `"A"` instead of expanding `A` again. Thus, the cycle is represented via an ID reference.

The exact JSON format depends on where the object is first encountered and the identity configuration. The core idea is that an object is identified by a stable ID, and subsequent references use that ID.

### 8.2. Using PropertyGenerator

`ObjectIdGenerators.PropertyGenerator` uses an existing property in the class as the object ID, such as the `id` property above.

Important conditions:
- The ID must have a value at serialization time.
- The ID must be unique within the identity scope managed by Jackson.
- The ID must be stable and not change during serialization.
- Objects in the same scope must not share duplicate IDs if identity needs to be distinguished.

If two different objects both have id `"A"`, Jackson cannot use that ID to distinguish them accurately.

### 8.3. Using sequence IDs generated by Jackson

If the model does not have a natural ID, you can use a generator that creates IDs during serialization:

~~~java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.IntSequenceGenerator.class,
        property = "@id"
)
public class GraphNode {
    // Fields and methods.
}
~~~

Jackson generates sequential numeric IDs for objects within the corresponding processing pass. The JSON can contain the serializer-generated identity property, and subsequent references use the corresponding ID.

This approach is useful for temporary payloads that do not need business IDs. If the JSON is stored long-term or exchanged across multiple systems, a stable business ID is usually easier to understand and control than an ID generated by serialization order.

### 8.4. Deserializing to restore the same instance

When JSON contains identity IDs and references to declared IDs, Jackson can link those references back to the same object:

~~~java
GraphNode restored = mapper.readValue(json, GraphNode.class);

GraphNode restoredB = restored.getNeighbors().get(0);
GraphNode referenceToA = restoredB.getNeighbors().get(0);

assertSame(restored, referenceToA);
~~~

The difference compared to default nested JSON is that graph topology and object identity can be restored, not just field values.

Make sure IDs and references in the payload adhere to the identity rules supported by Jackson. A reference without a corresponding object ID can cause an unresolved object ID error during deserialization.

### 8.5. @JsonIdentityReference(alwaysAsId = true)

You can require a property to always serialize an object as an ID rather than expanding the object at that property:

~~~java
public class OrderReference {

    @JsonIdentityReference(alwaysAsId = true)
    private GraphNode node;

    // Getters and setters.
}
~~~

This approach requires an appropriate object identity mechanism on the referenced type. It is useful when a property only needs to link to an already-identified object.

Distinguish between:
- `@JsonIdentityInfo`: defines how an object is assigned/identified by an ID.
- `@JsonIdentityReference`: controls how a reference is represented.
- `@JsonManagedReference`/`@JsonBackReference`: cuts one direction of a parent-child relationship.

## 9. Comparing cycle-handling strategies

| Strategy | JSON representation | Graph restoration | Suitable for |
|---|---|---|---|
| Tree-shaped DTO | Contains only needed data in one direction | Rebuild relationships manually if needed | REST APIs, stable responses |
| `@JsonManagedReference` / `@JsonBackReference` | Writes forward direction, omits back direction | Can reattach back reference | Bidirectional parent-child relationships |
| `@JsonIgnore` | Omits annotated property | Does not automatically restore ignored property | Internal references not needed for input/output |
| `@JsonIdentityInfo` | Full object first time, ID reference afterward | Can restore the same instance | Graphs with shared references or cycles |
| Custom serializer/deserializer | Follows application-designed schema | Follows custom logic | Specialized formats or complex integrations |

There is no single best choice for all cases. If an API only needs display data, a tree-shaped DTO is usually easy to maintain. If you need a bidirectional parent-child relationship in Java, managed/back references may suffice. If you need to preserve identity and graph links, object identity is more suitable.

## 10. Jackson Tree Model and Java object graphs

Jackson Tree Model represents JSON using nodes such as `ObjectNode`, `ArrayNode`, `TextNode`, and `NumericNode`. When reading a valid JSON document with `readTree()`, the result has a nested structure corresponding to the JSON tree.

~~~java
JsonNode root = mapper.readTree(json);
JsonNode customer = root.path("customer");
JsonNode name = customer.path("name");
~~~

A `JsonNode` tree does not inherently carry the identity of the source Java objects. If two properties in Java point to the same `Address` instance, when serialized to standard JSON, the `Address` data may be written in two branches. When reading the tree back, the two branches are two independent data locations.

Similarly, JSON has no standard syntax for a child node to point back to its parent node. If you need to represent references, you must use a convention such as an ID or a specific graph format.

The Streaming API also does not automatically preserve Java object graphs. `JsonParser` reads tokens sequentially; `JsonGenerator` writes tokens sequentially. Preserving or restoring identity remains the responsibility of the schema and data-binding logic.

## 11. Be careful when using entities as JSON responses

A common cause of circular references is directly serializing entities with bidirectional relationships, such as ORM models:

- `Department` has an `employees` collection.
- `Employee` has a `department` field.
- Jackson traverses from `Department` to `Employee` and back to `Department`.

Even if loops are avoided, serializing an entire entity graph can cause:
- Overly deep or overly large responses.
- Exposure of internal properties not meant for clients.
- Unexpected lazy relationship access.
- Many database queries during serialization.
- API contract changes whenever entity relationships change.

An easier-to-control design approach is mapping entities to DTOs in the service/application layer. The DTO contains only the data to return and can use an ID in place of a parent or related object.

Example `EmployeeResponse`:

~~~java
public record EmployeeResponse(
        Long id,
        String name,
        Long departmentId,
        String departmentName
) {
}
~~~

This DTO lets the client know which department the employee belongs to without embedding the entire `Department` and its `Employee` list again.

## 12. Cycles also affect equals, hashCode, and toString

Circular references do not only cause issues during JSON serialization. If classes use `equals()`, `hashCode()`, or `toString()` that automatically traverse all fields, bidirectional relationships can cause recursion.

For example:
- `Department.equals()` compares `employees`.
- `Employee.equals()` compares `department`.
- `Department.equals()` compares `employees` again.
- The process repeats.

Some code-generation tools like Lombok `@Data` generate `equals`, `hashCode`, and `toString` based on fields. When a model has bidirectional relationships, you need to exclude cycle-causing relationships or implement methods based on an appropriate identity/business key.

This is a Java object model concern, independent of Jackson. Using `@JsonIgnore` can solve serialization, but it does not automatically fix `equals`/`hashCode`/`toString`.

## 13. Testing tree data and graph identity

You should test both the JSON structure and the object topology after deserialization.

### 13.1. Testing managed/back reference

~~~java
@Test
void serializesParentChildWithoutBackCycle() throws Exception {
    Department department = createDepartmentWithEmployee();

    String json = mapper.writeValueAsString(department);

    assertFalse(json.contains("\"department\""));

    Department restored = mapper.readValue(json, Department.class);
    Employee employee = restored.getEmployees().get(0);

    assertSame(restored, employee.getDepartment());
}
~~~

The test verifies:
- JSON does not contain the back reference property.
- Jackson can reattach `employee` to the right `department` when read back.

### 13.2. Testing object identity

~~~java
@Test
void restoresCyclicGraphUsingObjectIdentity() throws Exception {
    GraphNode a = new GraphNode();
    a.setId("A");

    GraphNode b = new GraphNode();
    b.setId("B");

    a.setNeighbors(new ArrayList<>(List.of(b)));
    b.setNeighbors(new ArrayList<>(List.of(a)));

    String json = mapper.writeValueAsString(a);
    GraphNode restored = mapper.readValue(json, GraphNode.class);

    GraphNode restoredB = restored.getNeighbors().get(0);
    GraphNode referenceToA = restoredB.getNeighbors().get(0);

    assertSame(restored, referenceToA);
}
~~~

This test verifies that a cyclic graph is restored with the same object identity.

### 13.3. Testing shared reference

~~~java
@Test
void restoresSharedAddressIdentity() throws Exception {
    Address address = new Address("12 Nguyen Hue", "HCMC");

    Customer customer = new Customer();
    customer.setBillingAddress(address);
    customer.setShippingAddress(address);

    String json = mapper.writeValueAsString(customer);
    Customer restored = mapper.readValue(json, Customer.class);

    assertSame(
            restored.getBillingAddress(),
            restored.getShippingAddress()
    );
}
~~~

This test can only pass if `Address` is configured with appropriate object identity and the JSON contains an ID reference instead of repeating two independent objects.

## 14. How to choose the right model for each need

Before serializing an object graph, answer these questions:

1. Does the JSON need to contain every relationship of the Java object?
2. Does the client need to know which objects are the same instance, or only need equal data?
3. Are there back references creating cycles?
4. Can one node be referenced by multiple other nodes?
5. Do you need to restore the object graph on deserialization, or just create a new DTO?
6. Is the object's ID stable and unique?
7. Can the parent object be replaced by an ID or summary to produce tree-shaped JSON?
8. Is the data an internal entity with lazy relationships or sensitive fields?

Selection suggestions:

- Typical API responses: tree-shaped DTOs, clearly limiting the data to send.
- Bidirectional parent-child relationships within an object model: `@JsonManagedReference` and `@JsonBackReference`.
- Back reference is purely an internal detail: `@JsonIgnore`.
- Graph with shared references or cycles needing identity preservation: `@JsonIdentityInfo`.
- Specialized formats or complex linking rules: custom serializer/deserializer or dedicated graph schema.

## 15. Key takeaways

- JSON objects/arrays form a tree data structure; plain JSON has no object references or cycles.
- Java object graphs can have multiple references to the same instance and can contain cycles.
- Jackson serializes object graphs into nested JSON; without a handling strategy, cycles can lead to errors or infinite recursion.
- Shared references are usually written redundantly as separate JSON branches when object identity is not enabled.
- When deserializing JSON with duplicated data, branches usually become separate instances; value equality does not imply object identity.
- Tree-shaped DTOs are an easily controllable choice for APIs.
- `@JsonManagedReference`/`@JsonBackReference` suit bidirectional parent-child relationships.
- `@JsonIgnore` removes a property from mapping but does not automatically restore back references.
- `@JsonIdentityInfo` allows representing objects by ID and referencing already-identified objects.
- Tree Model and Streaming API do not automatically preserve Java graph identity.
- Cycles can also affect `equals`, `hashCode`, and `toString`.
- Always test both JSON output and object relationships after deserialization if identity matters.

Distinguishing tree data from cyclic object graphs helps you choose the right representation when using Jackson. Nested JSON fits tree data; Java can contain richer graphs with shared references and cycles. Applications must decide whether to convert the graph into a tree-shaped DTO, cut one reference direction, or put object IDs into JSON to preserve topology. With clear choices, serialization and deserialization behave predictably, and JSON contracts are easier to maintain.