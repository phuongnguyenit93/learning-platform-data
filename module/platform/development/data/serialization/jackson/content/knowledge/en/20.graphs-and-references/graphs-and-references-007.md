# Designing Link Restoration During Deserialization

When JSON describes an object graph, the same object can be referenced from multiple places. For example, an employee can appear in an employee list while simultaneously being referenced by the `manager` property of several other employees. If JSON repeats the entire object at every location, data bloats and circular relationships can cause infinite recursion. If JSON sends only an identifier at reference locations, Jackson needs a way to restore those links to the exact same Java object.

Jackson supports object identity via `@JsonIdentityInfo`, combined with an object ID type and `ObjectIdResolver`. When an object is defined in full, Jackson records its ID; reference positions can use the ID in place of the whole object. During deserialization, Jackson uses the ID to wire references back to the right instance. If a reference appears before the object defining the ID, Jackson can defer assigning the link in supported cases.

Good design requires explicitly deciding which scope an ID belongs to, where full objects appear, whether forward references are permitted, how missing/duplicate IDs are handled, and when objects outside the JSON document need to be looked up.

## 1. The object graph and linking problem

Suppose an employee management system. Each employee can have one manager and multiple direct reports:

```java
public class Employee {
    private String id;
    private String name;
    private Employee manager;
    private List<Employee> directReports;

    // constructors, getters and setters
}
```

Relationships among employees can form a graph:

```text
             Employee E-1
             (manager)
                  |
          +-------+-------+
          |               |
          v               v
     Employee E-2    Employee E-3
          |               |
          +-------+-------+
                  |
                  v
             Employee E-4
```

In the Java object graph, `E-2.manager` can point to the exact `E-1` instance already in the list; `E-1.directReports` contains the `E-2` instance. This is a bidirectional relationship. If the serializer writes both sides in full, it can repeatedly write the same objects.

JSON must represent two concepts:

- **Object definition:** where the full content and ID of an object are provided.
- **Object reference:** where the ID of an already-defined or upcoming object is specified.

Jackson can use object identity to manage both roles automatically.

## 2. Declaring object identity with `@JsonIdentityInfo`

Place `@JsonIdentityInfo` on the type to be identified. For example, using the `id` property as the object ID:

```java
import com.fasterxml.jackson.annotation.JsonIdentityInfo;
import com.fasterxml.jackson.annotation.ObjectIdGenerators;

@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
public class Employee {
    private String id;
    private String name;
    private Employee manager;
    private List<Employee> directReports;

    public Employee() {
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Employee getManager() {
        return manager;
    }

    public void setManager(Employee manager) {
        this.manager = manager;
    }

    public List<Employee> getDirectReports() {
        return directReports;
    }

    public void setDirectReports(List<Employee> directReports) {
        this.directReports = directReports;
    }
}
```

Meaning:

- `@JsonIdentityInfo` enables identity management for `Employee` instances.
- `ObjectIdGenerators.PropertyGenerator` obtains the ID from an existing property on the object.
- `property = "id"` specifies the property used as the ID.

The ID must have a stable value and be unique within the corresponding identity scope. With `PropertyGenerator`, the `id` property must exist in the model and be readable/writable by Jackson per configuration. If the ID is still null during serialization, Jackson lacks a reliable business identifier to restore links.

## 3. JSON representing full objects and ID references

When Jackson serializes an object graph with identity, the first time an object is encountered it is typically written in full along with its ID; subsequent references can be written as the ID instead of repeating the whole object.

Illustrative JSON example:

```json
{
  "id": "E-1",
  "name": "An",
  "manager": null,
  "directReports": [
    {
      "id": "E-2",
      "name": "Binh",
      "manager": "E-1",
      "directReports": []
    },
    {
      "id": "E-3",
      "name": "Chi",
      "manager": "E-1",
      "directReports": []
    }
  ]
}
```

In this example, `E-1` is defined in full at the root. The `manager` properties of `E-2` and `E-3` contain only the ID string `"E-1"`. When reading the JSON, Jackson can restore both links to the same `E-1` object.

The actual format depends on object graph traversal order and property configuration. What matters is that JSON contains enough information to identify an object and reference positions follow the same ID convention.

## 4. `ObjectIdGenerators.PropertyGenerator` and application-managed IDs

`PropertyGenerator` fits when objects already have business or database IDs:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
public class Product {
    private Long id;
    private String sku;
    private String name;

    // getters and setters
}
```

JSON:

```json
{
  "id": 1001,
  "sku": "KB-01",
  "name": "Keyboard"
}
```

Application-managed IDs have advantages:

- Multiple branches of a graph can reference the same object.
- IDs have stable meaning across exports/imports if the system guarantees uniqueness.
- Easy to reconcile with databases or external registries.
- Does not depend on serializer traversal order to generate IDs.

Do not use a mutable attribute such as display name as identity. If `name` changes, old references will no longer point to the right object. Use immutable keys or a dedicated identifier.

## 5. Using Jackson-generated IDs with `IntSequenceGenerator` or `UUIDGenerator`

When objects lack business IDs, Jackson can generate object IDs:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.IntSequenceGenerator.class,
        property = "@id"
)
public class GraphNode {
    private String label;
    private GraphNode next;

    // getters and setters
}
```

Jackson generates sequential IDs during serialization. JSON can take the form:

```json
{
  "@id": 1,
  "label": "first",
  "next": {
    "@id": 2,
    "label": "second",
    "next": 1
  }
}
```

You can use the UUID generator when IDs should be represented as UUIDs:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.UUIDGenerator.class,
        property = "@id"
)
public class GraphNode {
    // ...
}
```

Jackson-generated IDs are convenient for representing graphs within a single serialization/deserialization pass. However, if IDs need to persist across multiple files, requests, or systems, application-managed IDs are usually easier to control over their lifecycle. Do not treat a sequence ID generated within a single document as a long-term database key.

## 6. Scoping IDs with `scope`

`@JsonIdentityInfo` has a `scope` attribute to separate object ID namespaces. By default `scope` is `Object.class`; you can specify a concrete type:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id",
        scope = Employee.class
)
public class Employee {
    // ...
}
```

Scope is part of the identity key Jackson uses when managing object IDs. It separates distinct ID domains—for example, `Employee` and `Department` both having ID `"1"` without being the same kind of object.

Choose `scope` consistently wherever the same identity is declared. Do not arbitrarily change scopes across DTOs or mix-ins if they reference the same object type.

## 7. Always referencing by ID with `@JsonIdentityReference`

By default, Jackson may write the full object the first time and use the ID on subsequent occurrences. If a property must always be written as an ID, use `@JsonIdentityReference(alwaysAsId = true)`:

```java
import com.fasterxml.jackson.annotation.JsonIdentityReference;

public class Department {
    private String id;
    private String name;

    @JsonIdentityReference(alwaysAsId = true)
    private Employee manager;

    // getters and setters
}
```

The `Employee` type must be annotated with `@JsonIdentityInfo`. When serializing `Department`, the `manager` property contains only the employee's ID, for example:

```json
{
  "id": "D-1",
  "name": "Engineering",
  "manager": "E-1"
}
```

This keeps payloads compact and clearly indicates a link. However, the JSON must define employee `E-1` in full elsewhere, or the resolver must be able to look up that object. With only an ID and no definition or lookup source, Jackson cannot instantiate the full object on its own.

`alwaysAsId = true` is a JSON representation choice; it does not create an object definition elsewhere and does not load objects from the database.

## 8. Restoring links when objects are defined before references

The simplest case is when JSON contains full objects first, followed by other properties referencing their IDs. As Jackson reads a full object, it registers the ID in the resolver for the current deserialization pass. Later references can find the registered instance.

Example:

```json
{
  "employees": [
    {
      "id": "E-1",
      "name": "An",
      "manager": null
    },
    {
      "id": "E-2",
      "name": "Binh",
      "manager": "E-1"
    }
  ]
}
```

If `Employee` is configured with `@JsonIdentityInfo`, `E-2`'s `manager` can be restored to the exact `E-1` instance read in the preceding element.

Structuring data with definitions before references makes reading predictable and more compatible across model types, especially with immutable objects or constructor-based deserialization.

## 9. Forward references: ID appearing before object definition

Sometimes JSON references an ID before the object carrying that ID appears. This is a **forward reference**.

For example, the `manager` property appears before the staff list defining the manager:

```json
{
  "manager": "E-2",
  "staff": [
    {
      "id": "E-1",
      "name": "An",
      "manager": null
    },
    {
      "id": "E-2",
      "name": "Binh",
      "manager": null
    }
  ]
}
```

If the property is a bean property assignable after the parent object is constructed, Jackson can record an unresolved reference, wait until object `E-2` is read and its ID is bound, and then complete the link.

Illustrative class pattern:

```java
public class Department {
    private Employee manager;
    private List<Employee> staff;

    public Employee getManager() {
        return manager;
    }

    public void setManager(Employee manager) {
        this.manager = manager;
    }

    public List<Employee> getStaff() {
        return staff;
    }

    public void setStaff(List<Employee> staff) {
        this.staff = staff;
    }
}
```

Deserialize:

```java
Department department = mapper.readValue(json, Department.class);
Employee manager = department.getManager();
```

With object identity configured on `Employee`, Jackson can defer assigning `manager` until ID `E-2` is bound from the full object in `staff`.

Do not assume every position supports forward references equally. Deferral capability depends on the property deserializer and how the object is constructed. Bean properties with setters or certain collection/map contexts are common supported cases; constructor/creator parameters on immutable objects, custom deserializers, or special structures must be tested individually. If data order can be controlled, prefer defining objects before references.

## 10. Verifying links point to the exact same instance

Restoring links is not merely having two objects with the same ID value. The goal of object identity is usually having properties reference the exact same Java instance.

Verification example:

```java
Department department = mapper.readValue(json, Department.class);

Employee manager = department.getManager();
Employee managerFromStaff = department.getStaff().stream()
        .filter(employee -> "E-2".equals(employee.getId()))
        .findFirst()
        .orElseThrow();

if (manager != managerFromStaff) {
    throw new IllegalStateException("Object identity was not restored");
}
```

The `==` comparison checks for the same instance. `equals()` may only compare values and does not prove the graph was rewired with the same object. If the domain defines `equals()` by ID, two distinct instances would still be considered equal under `equals()`.

In unit tests, use `assertSame()` when verifying identity; use `assertEquals()` when verifying values.

## 11. Role of `ObjectIdResolver`

`ObjectIdResolver` is the component managing the association between object IDs and Java objects. Jackson uses the resolver to:

- Register a newly deserialized object along with its ID.
- Find the corresponding object when encountering an ID reference.
- Create a new resolver for a deserialization pass.
- Determine whether a resolver is compatible with another resolver.

The interface in Jackson Databind defines these core methods:

```java
public interface ObjectIdResolver {
    void bindItem(ObjectIdGenerator.IdKey id, Object pojo);

    Object resolveId(ObjectIdGenerator.IdKey id);

    ObjectIdResolver newForDeserialization(Object context);

    boolean canUseFor(ObjectIdResolver resolverType);
}
```

`bindItem()` records an object definition; `resolveId()` looks up a registered object; `newForDeserialization()` creates a resolver for a new read context; `canUseFor()` indicates whether a resolver can be reused by type.

Jackson provides `SimpleObjectIdResolver` as the default resolver for standard object identity. This resolver maintains the ID-to-object mapping within the scope of a deserialization pass. When a different lookup policy is needed, the application can implement a custom resolver and declare it via the `resolver` attribute of `@JsonIdentityInfo`.

## 12. Resolver lifecycle scope

The default resolver is not a global object store shared across all requests. Each deserialization needs its own identity scope so IDs from one document do not accidentally point to objects from another document.

For example, two files both have employee ID `E-1`, but the contents of the two files belong to different tenants or different snapshots. If a global static map were used across all reads, a reference from the second file could point to an object from the first file.

When implementing a custom resolver, explicitly design:

- Is a new resolver instance created per deserialization pass?
- Is a shared registry scoped to a tenant, transaction, import batch, or application?
- When are entries evicted or invalidated?
- Are IDs partitioned by object type or tenant?
- Are duplicate IDs rejected, replaced, or handled according to a specific rule?

Generally, avoid using a mutable static map to hold all read objects. It can cause memory leaks, mix data between requests, and produce hard-to-reproduce linking bugs.

## 13. When is a custom `ObjectIdResolver` needed?

The default resolver fits when all object definitions and references reside in the same document or deserialization pass. A custom resolver may be needed when the application wants to look up IDs from a pre-populated registry, a clearly scoped cache, or an external data store.

A custom resolver typically needs to:

1. Receive object definitions via `bindItem()` and register them in the read pass's local identity map.
2. When `resolveId()` is called, check the local map first.
3. If the contract permits external references, look up the preloaded registry or appropriate data source.
4. Return `null` when not found so Jackson applies the unresolved reference policy.
5. Create a properly scoped new resolver instance in `newForDeserialization()`.

Do not execute a separate database query or HTTP request for every `resolveId()` call if a document has thousands of references. That can cause N+1 queries, raise latency, and couple deserialization to external infrastructure. Preload needed objects in batches, or deserialize IDs into DTOs and resolve links in the application service.

### 13.1. Registering a resolver on an object type

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id",
        resolver = ImportObjectIdResolver.class
)
public class Employee {
    private String id;
    private String name;

    // getters and setters
}
```

`ImportObjectIdResolver` must implement `ObjectIdResolver` and be instantiable by Jackson per the application's configuration mechanism. For resolvers needing dependencies such as a repository or tenant context, design an explicit way to supply context—such as via Jackson's handler instantiation mechanism or a linking step in the application service. Do not rely on global static variables to pass dependencies.

### 13.2. Duplicate ID rules

If two distinct object definitions both declare ID `E-2`, the resolver cannot tell which object is authoritative unless the contract specifies it. The safe policy is usually rejecting duplicate IDs rather than silently overwriting:

```text
bindItem("E-2", employeeA)
bindItem("E-2", employeeB)
                 |
                 v
       Duplicate identity error
```

If two graph branches intentionally reference the same object, the JSON should define the object once and other locations should use only the reference ID. Do not send two full object copies with the same ID but differing data.

## 14. Handling undefined IDs

A reference containing only an ID with no object definition in the document and nothing found via the resolver is an unresolved reference.

Example:

```json
{
  "manager": "E-404",
  "staff": [
    {
      "id": "E-1",
      "name": "An",
      "manager": null
    }
  ]
}
```

No object carries ID `E-404`. Jackson cannot build a complete `Employee` from this ID string alone.

In Jackson 2.x, `DeserializationFeature.FAIL_ON_UNRESOLVED_OBJECT_IDS` controls whether an error is thrown at the end of reading if unresolved object references remain. This feature is enabled by default.

```java
ObjectMapper mapper = new ObjectMapper()
        .enable(DeserializationFeature.FAIL_ON_UNRESOLVED_OBJECT_IDS);
```

When enabled, unresolved references fail deserialization with an appropriate mapping error. This is usually the safe choice for data requiring a consistent graph.

You can disable the feature:

```java
mapper.disable(DeserializationFeature.FAIL_ON_UNRESOLVED_OBJECT_IDS);
```

When disabled, unresolved references may be ignored, leaving the associated property null or unassigned. This can leave the graph incomplete without throwing an error at the end of reading. Use this only when business rules allow optional links and the application performs a subsequent validation step. Do not disable the feature merely to hide missing reference data.

## 15. Distinguishing internal references from external-document references

`@JsonIdentityInfo` with the default resolver fits graphs whose object definitions lie within the same deserialization pass. However, a JSON payload might contain only the ID of an object already residing in the database:

```json
{
  "id": "D-10",
  "managerId": "E-200"
}
```

Here, `E-200` is not defined in the payload. This is an external reference. There are two design options:

**Option A — Resolver capable of looking up external IDs:** use a custom `ObjectIdResolver` backed by a pre-populated and clearly scoped registry/lookup.

**Option B — Deserialize the ID into a DTO and link in the application layer:** receive `managerId` as an ordinary value, load the corresponding `Employee`, and attach it to the domain object after validation.

Option B usually makes transactions, authorization, not-found errors, and batch querying easier to control. Option A is useful when you want a unified object identity mechanism within a Jackson model, though resolver lifecycle and performance must be managed carefully.

## 16. Two-phase pattern: create objects first, wire links later

When data contains many reference IDs, a predictable approach is splitting deserialization into two phases:

1. Read each record into a DTO containing only IDs and scalar data.
2. Construct all domain objects and store them in an `id -> object` map.
3. Iterate over the DTOs again to wire references.
4. Report an error if a referenced ID does not exist or is duplicated.

DTO:

```java
public record EmployeeInput(
        String id,
        String name,
        String managerId) {
}
```

Domain object:

```java
public class Employee {
    private final String id;
    private final String name;
    private Employee manager;

    public Employee(String id, String name) {
        this.id = Objects.requireNonNull(id);
        this.name = Objects.requireNonNull(name);
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Employee getManager() {
        return manager;
    }

    public void setManager(Employee manager) {
        this.manager = manager;
    }
}
```

Building the graph:

```java
Map<String, Employee> byId = new LinkedHashMap<>();

// Phase 1: create all nodes first.
for (EmployeeInput input : inputs) {
    Employee employee = new Employee(input.id(), input.name());
    Employee previous = byId.putIfAbsent(input.id(), employee);
    if (previous != null) {
        throw new IllegalArgumentException("Duplicate employee id: " + input.id());
    }
}

// Phase 2: wire graph edges.
for (EmployeeInput input : inputs) {
    if (input.managerId() == null) {
        continue;
    }

    Employee employee = byId.get(input.id());
    Employee manager = byId.get(input.managerId());
    if (manager == null) {
        throw new IllegalArgumentException(
                "Unknown manager id: " + input.managerId());
    }

    employee.setManager(manager);
}
```

Because all nodes are created before wiring edges, record order does not affect finding the manager. This approach also supports cycles if the domain allows them; if business rules forbid management cycles, validate that rule after wiring the graph.

If the manager may reside outside the payload, replace `byId.get()` with a batch lookup from a repository or registry, then verify the referenced person exists and the caller is authorized to link to them.

## 17. Handling cycles in object graphs

A graph may contain cycles:

```text
Employee A.manager -> Employee B
Employee B.manager -> Employee A
```

In terms of Java references, cycles can exist. In JSON, objects cannot be nested infinitely to represent them. Object identity solves this by writing one full object and using an ID on the returning edge.

However, technically restoring a cycle does not mean the cycle is valid business-wise. For instance, an employee management system may require that a person cannot be their own manager and that no management loops exist. After restoring the graph, the application/domain layer must still enforce invariants.

If the graph can be very large, cycle traversal for validation should use state-marking algorithms or a visited set to avoid infinite loops.

## 18. Comparing `@JsonIdentityInfo` with `@JsonManagedReference` and `@JsonBackReference`

Jackson has another mechanism for handling bidirectional relationships: managed/back references.

| Mechanism | Representation | Capability to preserve multiple links to the same object |
|---|---|---|
| `@JsonManagedReference` / `@JsonBackReference` | Serializes managed side; omits back-reference side from JSON and restores reverse link on read | Fits directional parent-child relationships; does not represent arbitrary edges by ID |
| `@JsonIdentityInfo` | Writes object definitions and ID references | Fits general graphs, multiple sites referencing one instance, and cycles |

Managed/back example:

```java
public class Department {
    @JsonManagedReference
    private List<Employee> employees;
}

public class Employee {
    @JsonBackReference
    private Department department;
}
```

On serialization, the `department` property on the back side typically does not appear. On deserialization, Jackson can assign the reverse link based on the matching managed/back pair.

If JSON needs to store explicit ID references, or if the same object is shared across multiple branches that do not form a simple parent-child pair, `@JsonIdentityInfo` is usually more suitable.

Do not apply both mechanisms onto the same property arbitrarily. Choose the representation based on graph structure and the JSON contract.

## 19. Object identity with immutable objects and constructor-based deserialization

Object identity is easier to manage when an object can be instantiated first and reference properties assigned afterward. With immutable objects, properties are typically passed to a constructor and no setters exist for later updates.

Example:

```java
public record EmployeeRecord(
        String id,
        String name,
        EmployeeRecord manager) {
}
```

If `manager` is only an ID referencing an object appearing later, Jackson must resolve the ID before it can invoke the canonical constructor. You cannot assume the forward-reference deferral mechanism of mutable beans applies identically to constructor parameters.

Design options:

- Place object definitions before references so the resolver can find the ID immediately when building constructor arguments.
- Deserialize into a DTO with `managerId`, then build the immutable domain graph in two phases.
- Use a factory/application service that constructs the graph in the proper order.
- Write a custom deserializer if the format and lifecycle demand specialized restoration.

Do not add public setters to domain models just to appease the deserializer if doing so breaks invariants. Keep a clean boundary between communication models and domain models.

## 20. Ensuring ID uniqueness and consistency

For links to be restored accurately, enforce these rules:

- IDs must be non-null for referenced objects.
- IDs must be unique within the chosen namespace/scope.
- The same object must not be defined multiple times with conflicting data.
- Every reference ID must have an object definition or valid lookup source.
- ID data types must be consistent: e.g., always string or always number per the schema.
- If IDs can collide across tenants or object types, include tenant/type in the scope or resolver key.

Do not switch IDs between strings and numbers across payloads. `"42"` and `42` are two distinct JSON types; if one side sends a string while the other expects a number, resolution may fail to match by type metadata.

## 21. Testing link restoration cases

A useful test suite should cover:

| Case | Expected outcome |
|---|---|
| Object definition before reference | Reference points to the right instance |
| Reference before object definition | Deferred if position and model type support forward references |
| Reference without definition | Fails when `FAIL_ON_UNRESOLVED_OBJECT_IDS` is enabled |
| Two object definitions with the same ID | Rejected per duplicate ID policy |
| Multiple properties referencing the same ID | Properties point to the same instance |
| Two object types sharing an ID value under different scopes | Namespaces do not collide |
| ID existing only in database outside payload | Resolved via resolver/lookup or application linking phase |
| Cyclic graph | Deserializes by identity, then domain validation checks rules |

JUnit 5 example verifying identity:

```java
@Test
void restoresForwardReferenceToSameEmployeeInstance() throws Exception {
    String json = """
            {
              "manager": "E-2",
              "staff": [
                {"id": "E-1", "name": "An", "manager": null},
                {"id": "E-2", "name": "Binh", "manager": null}
              ]
            }
            """;

    Department department = mapper.readValue(json, Department.class);
    Employee managerFromReference = department.getManager();
    Employee managerFromList = department.getStaff().get(1);

    assertSame(managerFromList, managerFromReference);
}
```

This test requires mutable `Department` and `Employee` models as in the earlier example, along with `@JsonIdentityInfo` on `Employee`. Run it with your actual Jackson version and exact property types used by the application; if forward references appear in constructors or custom deserializers, write dedicated tests for those paths.

Testing unresolved references:

```java
@Test
void rejectsReferenceWithoutDefinition() {
    String json = """
            {
              "manager": "E-404",
              "staff": []
            }
            """;

    assertThrows(JsonProcessingException.class,
            () -> mapper.readValue(json, Department.class));
}
```

Tests should use a mapper with `FAIL_ON_UNRESOLVED_OBJECT_IDS` enabled and verify failure at the deserialization boundary rather than letting an incomplete graph reach business logic.

## 22. Common pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Jackson repeats objects or recurses infinitely | Object identity not configured for cyclic graph | Use `@JsonIdentityInfo` or managed/back references for suitable relationships |
| ID reference is not restored | Referenced type lacks identity metadata or ID does not match | Check `@JsonIdentityInfo`, ID property, scope, and JSON type |
| Unresolved forward reference | Referenced ID not yet bound, or position does not support deferral | Define before reference, use supported mutable properties, or split linking step |
| Reference remains null | `FAIL_ON_UNRESOLVED_OBJECT_IDS` disabled or resolver did not find object | Enable fail-fast and verify ID source |
| Two references with same ID point to two instances | Data deserialized across two scopes/resolvers or model uses plain IDs instead of object identity | Use shared identity context or application identity map |
| Duplicate object ID | Two object definitions share the same ID in the same scope | Reject duplicates or normalize data prior to deserialization |
| Database ID outside payload not found | Default resolver contains only objects bound during read | Use custom resolver with registry or application-level lookup |
| Constructor parameter fails to resolve forward ref | Object cannot be instantiated while reference is unresolved | Use definition-first ordering, two-phase DTOs, or factory |
| Wrong link across tenants/object types | ID namespace not partitioned | Use scope/registry keys with appropriate tenant and type |

## 23. Process for designing link restoration

When designing JSON for an object graph, follow these steps:

1. Identify which object types can be referenced from multiple places or participate in cycles.
2. Choose stable, non-null IDs unique within the required scope.
3. Annotate types with `@JsonIdentityInfo`; use `PropertyGenerator` if business IDs exist, or another generator if IDs serve only a single document.
4. Choose how references are represented: full object first time and ID later, or `@JsonIdentityReference(alwaysAsId = true)` for properties always using IDs.
5. Specify where object definitions live and whether references may appear before definitions.
6. Keep `FAIL_ON_UNRESOLVED_OBJECT_IDS` enabled if all links are mandatory.
7. Use a custom `ObjectIdResolver` only when a registry or different lookup policy is needed; define resolver lifecycle and scope.
8. For external IDs or complex immutable graphs, consider deserializing DTOs and wiring links in an application service.
9. Test duplicate IDs, missing IDs, scopes, cycles, and identity.

## 24. Summary notes

Restoring links during deserialization is the problem of wiring reference IDs back to the right object instances within a graph. `@JsonIdentityInfo` defines the identity mechanism; `ObjectIdGenerators.PropertyGenerator` uses an existing ID; `@JsonIdentityReference(alwaysAsId = true)` forces a property to be represented as an ID; `ObjectIdResolver` manages ID-to-object mappings within the read scope.

Forward references can be deferred in supported positions, though not every model type can resolve references appearing before object definitions. Keep object definitions before references when possible; enable unresolved ID checks; reject duplicate IDs; and use custom resolvers or a separate linking step when looking up objects outside the document. When ID, resolver, and error-policy boundaries are well defined, the application can restore consistent graphs without repeating full objects in JSON.