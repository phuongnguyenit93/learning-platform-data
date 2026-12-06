# Resolving Cyclic Object Graphs with DTOs or Reference Identifiers

Java object graphs frequently have bidirectional relationships or multiple paths pointing to the same object. For example, a `Department` holds a list of `Employee`s while each `Employee` references its `Department`; a `Node` has `parent` and `children`; or two objects reference the same `Address`. These relationships make sense in memory, yet JSON is represented as a tree. If a cyclic graph is serialized directly, Jackson can follow references endlessly until overflowing the stack or producing massive repetitive output.

There are two main approaches:

- **Convert the graph into explicitly structured DTOs**: select only the data and link directions the API actually needs, usually using IDs instead of backward object references.
- **Represent identity/references in output**: use annotations such as **`@JsonManagedReference`**, **`@JsonBackReference`**, or **`@JsonIdentityInfo`** so Jackson knows which relationships to serialize in full and which to emit as references.

DTOs are usually the easiest option to control for public APIs. Identity annotations help when consumers need to reconstruct the graph or when object structures are already tightly defined. Choose based on the wire contract, how consumers read the data, and which semantics must be preserved — not merely to make recursion errors go away.

## 1. How Object Graphs Differ from JSON Trees

In Java, objects can point to other objects via fields, collections, or maps. One object can be referenced from multiple places, and a cycle can loop back to an earlier object.

Example:

~~~text
Department A
    |
    | employees
    v
Employee 1 -------- department --------+
    |                                   |
    +-----------------------------------+
                                        |
                                        v
                                   Department A
~~~

In memory, this is a graph. JSON objects and arrays nest in a tree structure:

~~~json
{
  "id": 10,
  "name": "Engineering",
  "employees": [
    {
      "id": 101,
      "name": "Linh"
    }
  ]
}
~~~

JSON has no built-in pointer syntax like Java object references. Writing the entire `Department` inside `Employee` and then `Employee` inside `Department` would require infinite nesting or a custom identity convention.

Distinguish:

- **Cycle**: following a chain of references back to an already visited object, e.g., A → B → A.
- **Shared reference**: two properties pointing to the same object, without necessarily forming a cycle.
- **Multi-path graph**: the same object can be reached along multiple distinct branches.
- **Tree**: every node (except root) has exactly one parent and no cycles.

Cycles and shared references are different issues. A serializer might avoid infinite recursion yet duplicate the same object across branches, losing identity upon deserialization. If identity is a business requirement, choose a representation with explicit IDs or references.

## 2. Why Direct Serialization Causes Recursion

Suppose two classes have a bidirectional relationship:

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

When Jackson serializes `Department`:
1. Reads the `employees` property.
2. Serializes each `Employee`.
3. `Employee` has a `department` property.
4. Serializes `Department` again.
5. `Department` again has `employees`.
6. Loops back to the initial `Employee`.

Without identity/reference handling, this process continues until stack overflow or another limit stops it.

Common symptoms:
- `StackOverflowError` while writing JSON.
- Deeply repeated, huge JSON output.
- Serialization tests running very slowly or hanging.
- An API request failing only when the object graph has both sides loaded.
- Serialization works when only one side of the relationship is loaded, yet fails when both sides are loaded concurrently.

Never merely catch `StackOverflowError` and return empty JSON. Identify which graph produces the cycle and pick an intentional wire representation.

## 3. Determine Whether Consumers Need a Tree or a Graph

Before choosing annotations, answer:

1. Does the consumer need to navigate from child back to parent?
2. Must shared references be preserved so two properties point to the exact same object after deserialization?
3. Does the consumer mutate the object graph and send it back while keeping identity relationships?
4. Can the graph be large or deep enough to require pagination or lazy loading?
5. Are IDs in the graph public identifiers or internal database primary keys?
6. Are there multiple relationship types between the same two objects?
7. Will the data be read by Java consumers or across multiple languages?

If the consumer only needs to display a list of `Employee`s inside a `Department`, there is no need to serialize `Department` inside every `Employee`. A one-directional DTO suffices.

If the consumer edits the graph and must know which nodes share identity, JSON should carry IDs/references or a flat list of nodes and edges.

If the graph is a genuine tree, nested DTOs work. If the graph has shared nodes or cycles, use IDs or an explicit graph model.

## 4. Approach 1: Using DTOs to Break Cycles at the Wire Boundary

A DTO is an object designed for data exchange. It does not need to mirror every relationship of domain entities.

Instead of:

~~~java
class Department {
    Long id;
    List<Employee> employees;
}

class Employee {
    Long id;
    Department department;
}
~~~

Create response models:

~~~java
public record DepartmentResponse(
    Long id,
    String name,
    List<EmployeeSummary> employees
) {}

public record EmployeeSummary(
    Long id,
    String name
) {}
~~~

`EmployeeSummary` has no `Department` property. Thus the domain graph is projected into a bounded JSON tree:

~~~json
{
  "id": 10,
  "name": "Engineering",
  "employees": [
    {"id": 101, "name": "Linh"},
    {"id": 102, "name": "Minh"}
  ]
}
~~~

Benefits of this approach:
- Zero dependency on serialization annotations on entities.
- Explicit control over public fields.
- Avoids leaking internal fields, lazy proxies, and unnecessary relationships.
- Domain models can evolve without breaking the API.
- Limits response depth and size.
- Easy to document with OpenAPI or JSON Schema.

DTOs are not just a trick to avoid cycles. They establish an independent contract between producer and consumer.

## 5. Using IDs Instead of Backward Object References in DTOs

If consumers need to know which `Department` an `Employee` belongs to, include the identifier:

~~~java
public record DepartmentResponse(
    Long id,
    String name,
    List<EmployeeResponse> employees
) {}

public record EmployeeResponse(
    Long id,
    String name,
    Long departmentId
) {}
~~~

JSON:

~~~json
{
  "id": 10,
  "name": "Engineering",
  "employees": [
    {
      "id": 101,
      "name": "Linh",
      "departmentId": 10
    }
  ]
}
~~~

Consumers can link employees to departments by ID without nesting `Department` again.

Another pattern is a flat response:

~~~json
{
  "departments": [
    {"id": 10, "name": "Engineering"}
  ],
  "employees": [
    {"id": 101, "name": "Linh", "departmentId": 10}
  ]
}
~~~

Flat models work especially well when many nodes are shared or graphs contain multiple cycles. Each node appears once; relationships are represented via IDs.

Use identifiers appropriate for the public contract. Never expose internal database keys by default if they are implementation details or mutable. Use UUIDs/public keys or other stable identifiers.

## 6. Mapping Entities to DTOs Explicitly

A simple manual mapper:

~~~java
DepartmentResponse toResponse(Department department) {
    List<EmployeeResponse> employees =
        department.getEmployees().stream()
            .map(employee -> new EmployeeResponse(
                employee.getId(),
                employee.getName(),
                department.getId()
            ))
            .toList();

    return new DepartmentResponse(
        department.getId(),
        department.getName(),
        employees
    );
}
~~~

The mapper navigates only in the intended direction and never calls back through `employee.getDepartment()` to re-serialize `Department`.

For complex graphs, split mappers by use case:
- `toDepartmentSummary()`
- `toDepartmentDetail()`
- `toEmployeeDetail()`
- `toGraphSnapshot()`

Never build a catch-all mapper that traverses every relationship. It easily triggers lazy loading, recursion, and unexpected database queries.

If using MapStruct or other mapping libraries, explicitly configure which relationships are cut and which fields become IDs. Mapping tools do not decide wire contracts on their own.

## 7. Nested DTOs Require Depth Limits

Sometimes consumers want a hierarchical tree, such as `Category` with `children`. If the data is a genuine tree, nested DTOs work:

~~~java
public record CategoryTree(
    Long id,
    String name,
    List<CategoryTree> children
) {}
~~~

However, if the domain permits a `Category` to have multiple parents or cycles, this model can duplicate nodes or recurse infinitely.

You can enforce a depth limit:

~~~java
CategoryTree toTree(Category category, int depth, int maxDepth) {
    if (depth >= maxDepth) {
        return new CategoryTree(
            category.getId(),
            category.getName(),
            List.of()
        );
    }

    List<CategoryTree> children =
        category.getChildren().stream()
            .map(child -> toTree(child, depth + 1, maxDepth))
            .toList();

    return new CategoryTree(
        category.getId(),
        category.getName(),
        children
    );
}
~~~

Depth limits stop overly deep trees, yet do not inherently handle shared references or cycles. If a node can appear in multiple branches or point back to an ancestor, a visited set or ID-based relation representation is needed.

Do not silently truncate data if consumers need to know the response was capped. Return metadata such as `truncated`, `nextPageToken`, or a separate endpoint to fetch children.

## 8. Using a Visited Set When Converting a Graph to DTOs

When traversing a graph, track visited objects using identity semantics. `IdentityHashMap` compares references via `==`, making it suitable for detecting the exact same Java instance.

Example traversal producing a flat node list:

~~~java
void visit(
        Node node,
        Set<Node> visited,
        List<NodeSummary> result) {

    if (node == null || !visited.add(node)) {
        return;
    }

    result.add(new NodeSummary(node.getId(), node.getName()));

    for (Node child : node.getChildren()) {
        visit(child, visited, result);
    }
}
~~~

Initializing the visited set:

~~~java
Set<Node> visited =
    Collections.newSetFromMap(new IdentityHashMap<>());
~~~

After collecting nodes, build an edge list using IDs:

~~~java
public record NodeSummary(Long id, String name) {}

public record Edge(Long fromId, Long toId, String relation) {}

public record GraphResponse(
    List<NodeSummary> nodes,
    List<Edge> edges
) {}
~~~

A visited set prevents revisiting the same instance and avoids infinite recursion. However, it is only a traversal guard; it does not replace defining the output format. Consumers still need node IDs and edge semantics to reconstruct relationships.

If the domain creates separate object instances with the same database ID, `IdentityHashMap` treats them as distinct objects. To deduplicate by business ID, use a map keyed by ID and define how to handle two instances sharing an ID with differing data.

## 9. Approach 2: `@JsonManagedReference` and `@JsonBackReference`

Jackson Databind provides two annotations for common bidirectional parent-child relationships:

- **`@JsonManagedReference`** marks the forward/parent side. This side is serialized normally.
- **`@JsonBackReference`** marks the back/child side. This side is omitted during serialization to avoid looping back to the parent.

Example:

~~~java
public class Department {

    private Long id;
    private String name;

    @JsonManagedReference("department-employees")
    private List<Employee> employees;

    // getters/setters
}

public class Employee {

    private Long id;
    private String name;

    @JsonBackReference("department-employees")
    private Department department;

    // getters/setters
}
~~~

When serializing `Department`, the output includes `employees`, while each `Employee` omits `Department`:

~~~json
{
  "id": 10,
  "name": "Engineering",
  "employees": [
    {"id": 101, "name": "Linh"},
    {"id": 102, "name": "Minh"}
  ]
}
~~~

This model fits well when:
- The relationship has one primary serialization direction.
- The parent holds a collection of children.
- Each child holds a back-pointer to the parent.
- Consumers do not need the parent repeated inside every child.

## 10. `@JsonManagedReference` and `@JsonBackReference` During Deserialization

These two annotations affect more than writing. When deserializing a managed/back relationship, Jackson can re-link the child's back reference to the parent after constructing the children from the managed property.

Example:

~~~java
Department department =
    mapper.readValue(json, Department.class);

Employee employee = department.getEmployees().get(0);

assertSame(department, employee.getDepartment());
~~~

`assertSame` verifies exact object instance identity, not merely equal IDs or `equals()`.

This differs from DTOs carrying only `departmentId`. DTOs pass identifiers; managed/back references can restore Java object references in memory when reading matching structures.

A back reference must point to a single object, not a collection/array/map. The managed side can hold either a single object or a collection. If the relationship does not fit this parent-child shape, consider `@JsonIdentityInfo` or DTOs.

Do not use these two annotations to model arbitrary graphs. They work best for a single bidirectional relationship with an explicit serialization direction.

## 11. Naming References When Multiple Relationships Exist

By default, both annotations share a default reference name. If a class has multiple relationships, name each pair explicitly:

~~~java
public class Project {

    @JsonManagedReference("project-tasks")
    private List<Task> tasks;

    @JsonManagedReference("project-members")
    private List<Member> members;
}

public class Task {

    @JsonBackReference("project-tasks")
    private Project project;
}

public class Member {

    @JsonBackReference("project-members")
    private Project project;
}
~~~

Names must match between corresponding managed and back references. Never reuse the same name for independent relationships, as Jackson may fail to match the right pairs.

If the same two classes share multiple distinct relationships — e.g., `Employee` having both `department` and `approver` — use distinct names and test each path. Ambiguous relationship setups can fail during introspection or deserialization.

## 12. Limitations of Managed/Back References

Managed/back references are not general-purpose object identity:

- Only the forward side is serialized; the back property is omitted.
- If a child is serialized as the root, the parent back reference is still omitted.
- Cannot properly represent graphs with arbitrary shared references.
- Cannot solve multiple nodes pointing to a single node along multiple paths.
- Back references are designed for a single property pointing to a managed parent.
- Does not automatically provide public IDs/references in JSON for consumers.

If consumers need the parent ID inside each child, add an ID field to a DTO or use an explicit property. Never assume `@JsonBackReference` serializes the parent as an ID.

When a model has many complex relationships, adding annotations to break one cycle might hide only one recursion path while another path still loops back into the graph.

## 13. Approach 3: `@JsonIdentityInfo` to Emit Object IDs and References

`@JsonIdentityInfo` lets Jackson represent objects using an object identifier. The first time an object appears, it can be serialized in full along with its ID; subsequent references can be emitted as just the ID instead of repeating the whole object.

Example using the `id` property:

~~~java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id"
)
public class Node {

    private Long id;
    private String name;
    private Node parent;
    private List<Node> children;

    // getters/setters
}
~~~

If root and child reference each other, Jackson can write the full object once and use the ID for the subsequent reference. Exact JSON layout depends on traversal order and annotation configuration, yet the meaning is a node with shared identity rather than infinite nesting.

Simplified example:

~~~json
{
  "id": 1,
  "name": "root",
  "children": [
    {
      "id": 2,
      "name": "child",
      "parent": 1
    }
  ]
}
~~~

Here `parent: 1` represents a reference back to the already-identified object with ID `1`. This becomes part of the JSON contract; consumers must understand ID references instead of expecting `parent` to always be a full nested object.

## 14. Choosing the Right `ObjectIdGenerator`

Jackson provides several generators; common ones include:

| Generator | Meaning |
|---|---|
| `PropertyGenerator` | Uses the value of an existing property on the object, e.g., `id` |
| `IntSequenceGenerator` | Generates sequential integer IDs scoped to serialization |
| `UUIDGenerator` | Generates UUIDs |
| `StringIdGenerator` | Generates string identifiers per generator |

For APIs or events needing stable IDs, `PropertyGenerator` is usually easiest to understand because the ID already lives in the domain/wire model. However, the property must be populated and unique within the identity scope managed by Jackson.

Example:

~~~java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id",
    scope = Node.class
)
public class Node {
    public Long id;
    public String name;
}
~~~

Never use an ID that can collide between nodes in the same scope if consumers need to distinguish them. If multiple object types use overlapping IDs while referencing one another, define explicit scopes and identity types.

`IntSequenceGenerator` is convenient within a transient document, yet generated IDs are not database IDs and must not be treated as durable identifiers across messages.

## 15. Scope and Lifecycle of Object Identity

Jackson's object identity is scoped to the serializer/deserializer and object ID generator/resolver. It does not automatically translate IDs into database queries.

Key points to remember:
- `PropertyGenerator` uses a property's value as the ID.
- IDs must be unique within the defined type/scope.
- `scope` helps separate identity domains.
- Reference IDs are meaningful only within the document or stream where consumers can resolve them.
- Default resolvers do not load entities from a database by ID.
- Never store a standalone reference ID expecting the mapper to locate the object in a later request.

If input contains an ID whose target object has not been read/registered during the same deserialization pass, Jackson may throw an unresolved object ID error. If an API wants to accept a database ID and load an entity, use a DTO containing the ID and resolve it via a repository/service with proper authorization and transactions.

Never confuse Jackson object identity with JPA persistence identity. The two mechanisms serve different goals and lifecycles.

## 16. `@JsonIdentityReference(alwaysAsId = true)`

`@JsonIdentityReference` adjusts how a property referencing an object with identity is serialized. When `alwaysAsId = true` is set, the property is written as an ID even if the object has not yet appeared in full earlier in traversal.

Example:

~~~java
public class GraphEnvelope {

    private Node root;

    @JsonIdentityReference(alwaysAsId = true)
    private List<Node> relatedNodes;
}
~~~

If `Node` has `@JsonIdentityInfo`, `relatedNodes` can be emitted as a list of IDs instead of a list of full objects.

This shortens output and avoids data duplication, yet consumers must know how to resolve those IDs. During deserialization, `alwaysAsId` does not automatically query databases or services to fetch objects. IDs must resolve within Jackson's identity context or via a custom resolver explicitly supplied by the application.

Use this annotation when the contract intentionally wants that property to always be a reference. Do not apply it globally if some consumers expect full objects.

## 17. Comparing Managed/Back References vs. Object Identity

| Criterion | Managed/Back Reference | Object Identity |
|---|---|---|
| Goal | Cut a bidirectional parent-child link | Preserve identity/references within a graph |
| Output | Forward object; back property omitted | Full object on first occurrence, reference ID later |
| Consumer needs to understand IDs | Not necessarily | Yes |
| Deserialization | Can auto-wire back reference | Resolves ID within object identity context |
| Shared references | Not the primary goal | Better suited |
| Multi-relation graphs | Limited | More flexible, though contract is more complex |
| Public API | Good when one direction suffices | Good when consumers truly need graph identity |
| Clarity for multi-language consumers | Easy if output is a tree | Requires explicit ID reference convention |

If consumers do not need graph identity, DTOs are usually clearer than either annotation. When preserving object graphs in Java is required, `@JsonIdentityInfo` can fit well.

## 18. Flat Graph Model with Nodes and Edges

For graphs with many cycles, an explicit representation separates nodes and edges:

~~~java
public record GraphNodeDto(
    String id,
    String label
) {}

public record GraphEdgeDto(
    String from,
    String to,
    String relation
) {}

public record GraphDto(
    List<GraphNodeDto> nodes,
    List<GraphEdgeDto> edges
) {}
~~~

JSON:

~~~json
{
  "nodes": [
    {"id": "A", "label": "Node A"},
    {"id": "B", "label": "Node B"},
    {"id": "C", "label": "Node C"}
  ],
  "edges": [
    {"from": "A", "to": "B", "relation": "parent"},
    {"from": "B", "to": "A", "relation": "child"},
    {"from": "A", "to": "C", "relation": "related"}
  ]
}
~~~

Consumers first build an ID → node map, then iterate over `edges` to link relationships. This model:
- Has no nested cycles.
- Emits every node once.
- Supports shared references and multiple relationship types.
- Allows paginating nodes/edges.
- Makes checking duplicate IDs and dangling edges straightforward.

In exchange, consumers need a graph reconstruction step after parsing. This is a strong option when graphs are primary domain data, such as dependency graphs, networks, or workflow graphs.

## 19. Custom Serializers When Wire Formats Need Custom Design

When DTOs or annotations cannot express the desired output, a custom serializer can be used. For instance, writing only the relationship's ID:

~~~java
public class EmployeeSerializer
        extends StdSerializer<Employee> {

    public EmployeeSerializer() {
        super(Employee.class);
    }

    @Override
    public void serialize(
            Employee employee,
            JsonGenerator generator,
            SerializerProvider provider)
            throws IOException {

        generator.writeStartObject();
        generator.writeNumberField("id", employee.getId());
        generator.writeStringField("name", employee.getName());

        Department department = employee.getDepartment();

        if (department == null) {
            generator.writeNullField("departmentId");
        } else {
            generator.writeNumberField(
                "departmentId",
                department.getId()
            );
        }

        generator.writeEndObject();
    }
}
~~~

This serializer does not follow the `Department` object reference, preventing cycles. However, custom serializers increase maintenance burden:
- Output must stay synchronized with the contract.
- Nulls and types must be handled manually.
- Fields can be missed as DTOs evolve.
- A matching deserializer is needed if reading back.
- Must be tested with the production mapper.

If mapping logic is complex, DTO mappers are usually easier to test than custom serializers tied directly to domain entities.

## 20. `@JsonIgnore` or Omitting One Direction

In simple cases, the back property can be ignored:

~~~java
public class Employee {
    private Long id;
    private String name;

    @JsonIgnore
    private Department department;
}
~~~

This avoids serializing `department` from `Employee`. However, it ignores the property across normal serialization/deserialization per annotation rules unless overridden by access modes or other config.

If a property must be read but never written, use an explicit access mode:

~~~java
@JsonProperty(access = JsonProperty.Access.WRITE_ONLY)
private String secret;
~~~

For relationships, be careful: `@JsonIgnore` can prevent restoring the graph during deserialization. It works well when the property does not belong to the wire contract or only one clear direction is needed.

Never slap `@JsonIgnore` on just to suppress recursion without verifying whether consumers need the omitted data.

## 21. JPA/Hibernate and Lazy Relationships

JPA entities commonly have bidirectional relationships:

~~~java
@Entity
class DepartmentEntity {

    @OneToMany(mappedBy = "department")
    private List<EmployeeEntity> employees;
}

@Entity
class EmployeeEntity {

    @ManyToOne
    private DepartmentEntity department;
}
~~~

Directly serializing entities can:
- Trigger lazy loading when Jackson calls getters.
- Cause N+1 query storms.
- Pull huge unexpected object graphs.
- Encounter proxy types or collection wrappers.
- Hit recursion across bidirectional relationships.
- Expose persistence fields outside the API.

The reliable approach is querying exact data for the use case, then mapping to DTOs within an appropriate transaction. Fetch strategies must be designed intentionally; never rely on serializer annotations as a substitute for query planning.

If nested responses are needed, use bounded projections/fetch joins/entity graphs and map to DTOs immediately after loading. Avoid letting Jackson inadvertently drive database traversal by invoking getters.

## 22. Do Not Expose Database Entities Just Because Jackson Can Serialize Them

Entities are persistence models; DTOs are exchange contracts. The two have different lifecycles and purposes.

Entities can contain:
- Internal IDs.
- Audit metadata.
- Version fields.
- Private relationships.
- Lazy proxies.
- Password hashes or tokens.
- Transaction-only fields.
- Cycle-forming relationships.

Returning entities directly causes database mapping changes to alter API output. DTOs keep exposed fields and formatting independent.

Specifically, never let `@JsonIdentityInfo` turn internal database IDs into public references without evaluating privacy, enumeration risks, and structural data exposure.

## 23. Limiting Graph Size and Depth

Even after resolving cycles, graphs can still be enormous. A root node with hundreds of thousands of descendants produces massive JSON.

Set limits on:
- Node count.
- Edge count.
- Traversal depth.
- Children per node.
- Total response bytes.
- Expanded relationships.
- Database query count and duration.

For large graphs, use pagination or dedicated endpoints to fetch neighbors/children rather than embedding the entire graph. Return metadata like `nextCursor`, `hasMore`, or `truncated` so consumers know data is partial.

`StreamReadConstraints` protects the parser when reading input; it does not limit how many nodes the application chooses to serialize. Graph limits must be enforced in queries, mappers, or domain services.

## 24. Protecting Deserialization from Invalid Reference IDs

When JSON carries object identities, input can:
- Reference an ID not present in the document.
- Use duplicate IDs.
- Use wrong ID types.
- Build massive graphs.
- Form cycles forbidden by business rules.
- Point to objects the caller lacks permission to access.

Jackson can resolve identities within a document, yet does not replace business validation. After deserializing, check:
- All references resolved.
- IDs are unique per contract.
- Relationships are domain-valid.
- No unauthorized edges exist.
- Node counts and depth stay within limits.
- Caller is authorized to reference external resource IDs.

If IDs represent database resources, resolve them through services/repositories and check authorization. Never assume an ID present in JSON means the caller is authorized to attach that object to the graph.

## 25. Testing Valid Cycles and Invalid Cycles

Not every cycle is an error. A dependency graph may permit cycles in data while downstream algorithms detect them. An organizational hierarchy may forbid an employee from being their own manager or forming management loops.

After deserialization:
- Run DFS with unvisited/visiting/visited states to detect back edges.
- Or run a strongly connected components algorithm when finding full cycle components.
- Validate domain invariants, not just that Jackson parsed without errors.

Example DFS cycle check:

~~~java
boolean hasCycle(Node node, Set<Node> visiting, Set<Node> visited) {
    if (visiting.contains(node)) {
        return true;
    }

    if (visited.contains(node)) {
        return false;
    }

    visiting.add(node);

    for (Node child : node.getChildren()) {
        if (hasCycle(child, visiting, visited)) {
            return true;
        }
    }

    visiting.remove(node);
    visited.add(node);
    return false;
}
~~~

This snippet assumes single-direction child traversal and no concurrent mutation. For large graphs, consider iterative DFS to prevent stack overflow inside the cycle checker itself.

Domain cycle detection is an independent validation step. `@JsonIdentityInfo` enables representing identity; it does not validate that every cycle is business-legal.

## 26. Testing That Serialization No Longer Recurses

For managed/back references, verify both output and restored relationships:

~~~java
@Test
void managedAndBackReferencesSerializeAndRestore() throws Exception {
    Department department = new Department();
    department.setId(10L);

    Employee employee = new Employee();
    employee.setId(101L);

    department.setEmployees(List.of(employee));
    employee.setDepartment(department);

    String json = mapper.writeValueAsString(department);

    assertFalse(json.contains("\"department\":"));

    Department restored =
        mapper.readValue(json, Department.class);

    assertSame(
        restored,
        restored.getEmployees().get(0).getDepartment()
    );
}
~~~

This assumes Databind-compatible getters/setters and constructors. If using immutable records or custom creators, verify how your Jackson version supports back references.

Do not just assert that serialization throws no exception. Confirm the output shape is right and the graph restores expected invariants.

## 27. Testing `@JsonIdentityInfo` and Shared References

An identity test should confirm two properties point to the exact same instance after deserialization:

~~~java
@Test
void preservesSharedObjectIdentity() throws Exception {
    Node shared = new Node(3L, "shared");

    GraphEnvelope original = new GraphEnvelope(
        new Node(1L, "root", List.of(shared)),
        shared
    );

    String json = mapper.writeValueAsString(original);

    GraphEnvelope restored =
        mapper.readValue(json, GraphEnvelope.class);

    assertSame(
        restored.root().children().get(0),
        restored.relatedNode()
    );
}
~~~

This test illustrates the invariant. Models and property annotations must be configured so both properties share `Node`'s identity. If `relatedNode` uses `alwaysAsId = true`, ensure the node ID resolves during deserialization according to input layout.

Additional tests:
- Duplicate IDs.
- References with missing targets.
- Targets appearing after references if forward references are allowed by contract.
- Null relationships.
- Multiple nodes with identical IDs in separate scopes.
- Objects with unassigned IDs.

Do not just check that JSON contains numeric IDs. Verify the real reader reconstructs the exact object graph.

## 28. Testing That DTOs Do Not Leak Cycles

For DTOs, tests should confirm output contains only published fields:

~~~java
@Test
void departmentResponseContainsOnlyPublicEmployeeSummary()
        throws Exception {

    DepartmentResponse response = mapper.toResponse(sampleDepartment());

    String json = objectMapper.writeValueAsString(response);
    JsonNode tree = objectMapper.readTree(json);

    assertTrue(tree.path("employees").isArray());
    assertFalse(
        tree.path("employees").get(0).has("department")
    );
    assertTrue(
        tree.path("employees").get(0).has("departmentId")
    );
}
~~~

Beyond output shape, check:
- Accurate employee count.
- Accurate relation IDs.
- Accurate null semantics.
- No unintended lazy loading triggered.
- Query count within limits if tests use JPA.
- Response depth/size conforms to contract.

DTO tests are generally easier to read and less coupled to Jackson annotation details.

## 29. Choosing a Strategy by Scenario

| Scenario | Suitable Strategy |
|---|---|
| REST response only needs one relation direction | DTO projection |
| Child needs parent ID | DTO with identifier |
| Simple bidirectional parent-child wanting graph restoration | Managed/back reference |
| Shared references must preserve exact object instance | Object identity |
| Graph with many cycles and edge types | Nodes + edges DTO |
| JSON simply omits back relation | `@JsonIgnore` or DTO |
| JPA entity with complex lazy relations | Query/projection + DTO |
| Multi-language consumers | DTO with explicit ID/reference contract |
| Large or deep graphs | Pagination, bounded traversal, and ID references |

A useful rule: if consumers do not require object identity, avoid putting identity metadata into the wire format just to save a few lines of JSON. ID reference models add complexity to consumers and require extra validation.

## 30. Common Anti-Patterns

| Anti-Pattern | Consequence | Alternative |
|---|---|---|
| Serializing bidirectional entities directly | Recursion or bloated output | DTO projection |
| Catching `StackOverflowError` only | Hides root cause, unpredictable responses | Break cycles at wire boundary |
| Spraying `@JsonIgnore` across entities | Confusing API, data loss on read | DTOs or explicit references |
| Using managed/back for arbitrary graphs | Cannot express general shared references | Object identity or nodes/edges |
| Exposing database IDs without contract review | Leaks internal keys | Public identifiers or DTO mapping |
| Expecting Jackson IDs to load DB entities | Unresolved references or security bugs | Resolve via services/repositories |
| Traversing graphs without a visited set | Duplicate nodes or infinite recursion | Identity/ID-based traversal |
| Embedding huge complete graphs | Heap and response spikes | Pagination, bounded depth |
| Testing with simulated `ObjectMapper` differing from production | Misses actual configuration issues | Test production mapper/converters |

## 31. Implementation Workflow

When handling cyclic object graphs:

1. Sketch the domain graph and locate cycles/shared references.
2. Document whether consumers need a tree, object identity, or relation lists.
3. If consumers do not need graph identity, design DTOs and use IDs for back references.
4. For simple bidirectional parent-child relations, consider `@JsonManagedReference` and `@JsonBackReference`.
5. When preserving shared object identity, configure `@JsonIdentityInfo` with unique IDs.
6. Only use `@JsonIdentityReference(alwaysAsId = true)` when consumers understand ID-only references.
7. For complex graphs, consider a nodes/edges model.
8. Bound depth, node count, edge count, and response size.
9. If using JPA, query exact relations and map DTOs within an appropriate transaction.
10. Validate IDs, references, authorization, and cycle rules post-deserialization.
11. Test output shape, reference resolution, and identity with `assertSame` when needed.
12. Verify using real production mapper and consumer configurations.

## Conclusion

Cycles in object graphs are a valid feature of Java models, yet JSON defaults to tree structures and cannot nest objects infinitely. Decide explicitly what data expands, what cuts off, and which relationships are expressed via IDs.

DTOs are the easiest option to control for APIs and integrations; `@JsonManagedReference`/`@JsonBackReference` fit simple bidirectional parent-child relations; `@JsonIdentityInfo` helps when consumers must preserve identity and shared references. For complex graphs, a nodes/edges model is usually more transparent. Whichever approach you pick, verify the output contract, bound graph sizes, and confirm deserialization restores the exact relationships your application needs.
