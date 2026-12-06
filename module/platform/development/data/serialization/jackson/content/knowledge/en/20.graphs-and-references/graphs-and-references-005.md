# Representing Object Identity with JsonIdentityInfo

A Java object graph may contain multiple references to the same instance, or circular relationships between objects. For example, a `User` has many `Order` objects, and each `Order` references back to the `User` that owns it. If serialized using ordinary bean serialization, Jackson may repeat data or encounter an endless reference cycle.

Jackson provides the `@JsonIdentityInfo` annotation to represent an object's identity in JSON. When an object is encountered for the first time, Jackson writes the full object along with its identifier. When the same object is referenced again, Jackson can write an ID value in place of the entire object. During deserialization, Jackson uses the ID to link references back to the same instance.

This mechanism is useful when you need to preserve graph structure, handle bidirectional relationships, or avoid data duplication in payloads. However, object identity in Jackson is a mechanism for linking objects during serialization/deserialization; it does not query a database, replace ORM primary keys, or define a linking contract across multiple independent JSON documents.

## 1. Object graphs and the repeated reference problem

An object graph is a collection of objects linked by references to one another. Links can form trees, graphs with shared nodes, or graphs with cycles.

Example `User` and `Order` model:

~~~java
public class User {
    public Long id;
    public String name;
    public List<Order> orders = new ArrayList<>();
}

public class Order {
    public Long id;
    public String number;
    public User owner;
}
~~~

A `User` can own multiple `Order` objects. Each `Order` holds a back reference to that same `User`.

In-memory graph:

~~~text
User#1
  |
  +---- orders ----> Order#101
  |                    |
  |                    +---- owner ----+
  |                                    |
  +------------------------------------+
                       |
                       +----> Order#102
                                |
                                +---- owner ----> User#1
~~~

This is a cyclic graph. If Jackson serializes `User` and traverses into `orders`, it serializes `Order`. Upon reaching `owner`, it encounters the original `User` again. Without a circular-reference handling policy, the serializer may continue recursing, duplicate data, or throw a self-reference error depending on structure and configuration.

Another issue is that the same object can be referenced from multiple places without creating a cycle. If the entire object is serialized every time it is encountered, JSON will duplicate data, and reading it back may create multiple independent instances instead of one shared instance.

## 2. What does @JsonIdentityInfo solve?

`@JsonIdentityInfo` marks an object type as having identity. Jackson uses an object ID to recognize instances during serialization and deserialization.

General model:

~~~text
First encounter with object
       |
       v
Write full object + object ID
       |
       v
Encounter same object again
       |
       v
Write ID value instead of object
       |
       v
Deserialize: look up ID and link to instance
~~~

Example JSON might be represented as follows:

~~~json
{
  "id": 1,
  "name": "An",
  "orders": [
    {
      "id": 101,
      "number": "ORD-101",
      "owner": 1
    }
  ]
}
~~~

`User` is written in full the first time. When `Order.owner` references the already-written `User`, Jackson writes only the ID `1`.

Benefits:

- Prevents infinite recursive expansion in cyclic graphs.
- Reduces data duplication when multiple properties reference the same object.
- Can preserve identity relationships during deserialization.
- Represents object graphs more complex than ordinary JSON trees.

`@JsonIdentityInfo` does not turn JSON into an independent self-describing reference format. Consumers must understand that an ID value at the defined position is a reference to an object with the corresponding identity.

## 3. Using PropertyGenerator with an existing ID

If the object already has an identifying property like `id`, you can use `ObjectIdGenerators.PropertyGenerator`.

~~~java
import com.fasterxml.jackson.annotation.JsonIdentityInfo;
import com.fasterxml.jackson.annotation.ObjectIdGenerators;

@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id",
    scope = User.class
)
public class User {
    public Long id;
    public String name;
    public List<Order> orders = new ArrayList<>();
}
~~~

`Order` can also have its own identity:

~~~java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id",
    scope = Order.class
)
public class Order {
    public Long id;
    public String number;
    public User owner;
}
~~~

With data:

~~~java
User user = new User();
user.id = 1L;
user.name = "An";

Order order = new Order();
order.id = 101L;
order.number = "ORD-101";
order.owner = user;

user.orders.add(order);
~~~

Serialize `User`:

~~~java
String json = mapper.writeValueAsString(user);
~~~

A typical representation:

~~~json
{
  "id": 1,
  "name": "An",
  "orders": [
    {
      "id": 101,
      "number": "ORD-101",
      "owner": 1
    }
  ]
}
~~~

`PropertyGenerator` takes the value from an existing property. The specified property must exist in the model visible to Jackson and must have a stable identifier value when references need to be generated.

### 3.1. IDs must be unique within the identity scope

If two different objects share ID `1` and are treated as belonging to the same identity namespace, Jackson may link them incorrectly or detect a conflict depending on processing.

Therefore:

- IDs must be unique within the chosen object type/scope.
- Do not use null as an ID for objects that need to be referenced.
- Do not reuse IDs across two different instances in the same graph.
- ID values must remain stable throughout serialization/deserialization.
- The ID property must be serialized or provided per the contract so consumers can resolve references.

For entities with database keys, `PropertyGenerator` is usually natural because `id` is already part of the model. However, database uniqueness and JSON identity scope uniqueness must be understood properly. If multiple entity types share a generator and scope, separate their scopes or namespaces.

### 3.2. Using scope to separate ID spaces

The `scope` attribute of `@JsonIdentityInfo` defines the identity scope. The default is `Object.class`. You can specify a scope per type:

~~~java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id",
    scope = User.class
)
public class User {
    public Long id;
}
~~~

~~~java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id",
    scope = Order.class
)
public class Order {
    public Long id;
}
~~~

This is particularly useful when `User#1` and `Order#1` share the same numeric value but are two distinct objects.

Do not arbitrarily assign the same scope to multiple object types that can share ID values. Clear namespace design prevents mis-referencing.

## 4. Using Jackson-generated IDs

Not every object has a pre-existing identifying key. Jackson can generate object IDs using a generator.

Example using `IntSequenceGenerator`:

~~~java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.IntSequenceGenerator.class,
    property = "objectId"
)
public class GraphNode {
    public String label;
    public GraphNode next;
}
~~~

The JSON can contain Jackson-generated IDs:

~~~json
{
  "objectId": 1,
  "label": "A",
  "next": {
    "objectId": 2,
    "label": "B",
    "next": 1
  }
}
~~~

Generated IDs serve to identify objects within that serialization pass. They are not database IDs and should not be treated as long-term identifiers across multiple data exports.

Commonly used generators:

| Generator | Characteristics | Suitable case |
|---|---|---|
| `PropertyGenerator` | Uses an existing property on the object | Entities/value objects that already have an ID |
| `IntSequenceGenerator` | Generates sequential numeric IDs | Temporary graphs without natural IDs |
| `UUIDGenerator` | Generates UUIDs | Need IDs unlikely to collide across a broad graph |
| `StringIdGenerator` | Generates string IDs per generator mechanism | Contracts requiring string identifiers |

When using a generating ID generator, the property chosen to write the ID may be metadata added to the output by Jackson. Inspect the actual JSON and agree on the property name with consumers.

If you need to deserialize the payload back, the generated ID must be present in the JSON and references must use that exact value. Do not take a sequence ID from one document as a key to look up an entity in a later API call.

## 5. How are object IDs written?

By default, when an object is serialized for the first time, Jackson writes the full object along with its ID. When encountering an already-identified object again, it writes the ID in place of the object.

For example, the same `Address` referenced from two orders:

~~~java
Address sharedAddress = new Address();
sharedAddress.id = 55L;
sharedAddress.city = "Hanoi";

Order first = new Order();
first.id = 101L;
first.shippingAddress = sharedAddress;

Order second = new Order();
second.id = 102L;
second.shippingAddress = sharedAddress;
~~~

If `Address` uses `@JsonIdentityInfo` with `PropertyGenerator`, JSON can represent it as:

~~~json
[
  {
    "id": 101,
    "shippingAddress": {
      "id": 55,
      "city": "Hanoi"
    }
  },
  {
    "id": 102,
    "shippingAddress": 55
  }
]
~~~

The address is written in full the first time. The second reference needs only the ID.

This can significantly reduce payload size when shared objects appear in many places. It also enables the deserializer to link positions to the same instance instead of creating independent copies, provided references are resolved within the same binding pass.

### 5.1. Identity is based on object graph, not equals()

Object identity must be distinguished from `equals`/`hashCode`.

Two instances can have identical data and `equals()` returning `true`, yet still be two different objects in memory. Conversely, the same instance can appear across multiple properties.

Jackson uses its object ID mechanism to manage references according to the configured generator and ID. Do not rely on `equals()` to infer that two objects will automatically be merged into a single identity.

If you create two separate `User` instances both having ID `1`, that is an identity conflict in the graph rather than a valid way to represent two independent objects. Ensure each ID uniquely represents one object within the scope.

## 6. Using @JsonIdentityReference(alwaysAsId = true)

`@JsonIdentityInfo` specifies that an object has identity. `@JsonIdentityReference` can change how a property referencing that object is serialized.

When `alwaysAsId = true` is set, the property is always represented as an ID, even if the object has not yet been written in full at that position.

Example:

~~~java
public class OrderSummary {
    public Long id;

    @JsonIdentityReference(alwaysAsId = true)
    public Customer customer;
}
~~~

`Customer` must have `@JsonIdentityInfo`:

~~~java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id",
    scope = Customer.class
)
public class Customer {
    public Long id;
    public String name;
}
~~~

`OrderSummary` can serialize to:

~~~json
{
  "id": 101,
  "customer": 7
}
~~~

Instead of embedding the entire `Customer`.

### 6.1. Only use alwaysAsId when consumers can resolve the ID

With `alwaysAsId = true`, the payload may contain only an ID without a full object definition elsewhere in the document.

This means the deserializer needs the corresponding object already registered in the same graph or a custom resolver capable of finding the object. Without an appropriate definition or resolver, Jackson cannot guess who `Customer#7` is.

Do not enable `alwaysAsId` on every property merely to shorten JSON. Ensure the contract clearly specifies the source providing the object definition and the resolution mechanism.

### 6.2. Difference between default and alwaysAsId

| Usage | First encounter with object | Repeated reference |
|---|---|---|
| `@JsonIdentityInfo` only | Writes full object and ID | Writes ID |
| `@JsonIdentityReference(alwaysAsId = true)` | Writes ID | Writes ID |
| Without identity | Writes object by normal properties | May duplicate data or hit reference cycles |

`@JsonIdentityReference` can be placed on a specific property so one relationship is always an ID, while other locations can still write the full object on first encounter.

## 7. Deserializing objects and ID references

When reading JSON with identity, Jackson must perform two tasks:

1. Upon encountering a full object, create the instance and register its object ID.
2. Upon encountering an ID value at a reference position, find the registered instance and assign it to the property.

Example JSON:

~~~json
{
  "id": 1,
  "name": "An",
  "orders": [
    {
      "id": 101,
      "number": "ORD-101",
      "owner": 1
    }
  ]
}
~~~

Code:

~~~java
User user = mapper.readValue(json, User.class);

Order order = user.orders.get(0);

assertSame(user, order.owner);
~~~

`assertSame` checks that two references point to the exact same Java instance. This differs from `assertEquals`, which only checks equality via `equals()`.

If identity is configured properly and references are resolved within the same deserialization pass, `Order.owner` points back to the `User` created at the root.

### 7.1. References must have an object definition

A JSON document containing only:

~~~json
{
  "customer": 7
}
~~~

is not enough to construct a `Customer` if there is no object definition or resolver providing `Customer#7`.

Jackson can report an unresolved object ID error when the corresponding ID cannot be found. This is the right behavior: a reference without a target cannot automatically become a valid object.

If the API merely wants to pass `customerId` for the service to query the database, use a DTO with a `customerId` field instead of assuming `@JsonIdentityInfo` will load the entity on its own.

### 7.2. References appearing before object definitions

Some graph structures may encounter a reference before the full object. Jackson supports a deferred resolution mechanism for certain forward references during databinding, though handling capability depends on property/container context and the resolver.

Do not rely on forward references arbitrarily. A simpler and more compatible approach is serializing object definitions before references to them. If the contract must allow arbitrary ordering, write tests for the exact structures and Jackson version in use.

If an ID remains undefined when deserialization completes, an unresolved reference error may occur.

## 8. ObjectIdResolver and ID resolution scope

Jackson uses `ObjectIdResolver` to manage linking IDs to objects during deserialization.

The default resolver is usually suitable for object graphs within a single JSON read. It is not a repository and does not automatically call the database.

A resolver can:

- Store mappings from object IDs to created instances.
- Check for duplicate IDs.
- Look up references within the deserialization scope.
- Define bind/resolve policies per the contract.

`@JsonIdentityInfo` allows specifying a resolver:

~~~java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id",
    resolver = SimpleObjectIdResolver.class,
    scope = Customer.class
)
public class Customer {
    public Long id;
    public String name;
}
~~~

In most cases, the default resolver suffices. Implement a custom resolver only when there is a clear requirement, such as linking with an identity map managed across a processing session.

### 8.1. Why is a resolver not an ORM?

Suppose JSON contains customer ID `7`. The default `ObjectIdResolver` does not mean Jackson will call:

~~~java
customerRepository.findById(7L)
~~~

Jackson knows nothing about your repositories, transactions, or authorization rules. An identity resolver only resolves associations between IDs and objects according to the configured Jackson mechanism.

If you want IDs in JSON to reference persisted entities, use a DTO containing the ID and perform the lookup in the service:

~~~java
public record OrderRequest(Long customerId, List<OrderLineRequest> lines) {}
~~~

The service can check permissions and find the `Customer`:

~~~java
Customer customer = customerRepository.findById(request.customerId())
    .orElseThrow(CustomerNotFoundException::new);
~~~

This keeps database access and authorization in the business layer.

## 9. Identity across multiple object types

When a graph has multiple entity types using numeric IDs, define clear identity namespaces.

Example:

~~~java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id",
    scope = Customer.class
)
public class Customer {
    public Long id;
    public String name;
}

@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id",
    scope = Product.class
)
public class Product {
    public Long id;
    public String sku;
}
~~~

`Customer#10` and `Product#10` are two different objects. Scope helps distinguish the two identifier spaces.

In an inheritance hierarchy, decide whether identity is defined on the base class or each subtype. If all subtypes share an ID namespace, a common scope can be used. If each subtype has its own IDs, design scopes and generators accordingly.

Do not place identity annotations arbitrarily on both base and subtypes with conflicting rules. Verify the exact declared property types and runtime instance types in tests.

## 10. Identity and bidirectional relationships in domain models

A common example is `Parent` having a list of `Child` objects, and `Child` having a back reference to `Parent`.

Without identity, the object graph has a cycle:

~~~text
Parent
  |
  +---- children ----> Child
                         |
                         +---- parent ----> Parent
~~~

With identity:

~~~java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id",
    scope = Parent.class
)
public class Parent {
    public Long id;
    public String name;
    public List<Child> children = new ArrayList<>();
}

@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id",
    scope = Child.class
)
public class Child {
    public Long id;
    public String name;
    public Parent parent;
}
~~~

JSON can be:

~~~json
{
  "id": 1,
  "name": "Parent A",
  "children": [
    {
      "id": 11,
      "name": "Child A",
      "parent": 1
    },
    {
      "id": 12,
      "name": "Child B",
      "parent": 1
    }
  ]
}
~~~

`Parent` is written in full at the root. Each `Child` is written in full on its first encounter; the child's `parent` is ID `1`.

This mechanism preserves the back link without repeating the entire `Parent` inside each `Child`.

## 11. Comparing @JsonIdentityInfo with managed/back references

Jackson also has `@JsonManagedReference` and `@JsonBackReference` for handling bidirectional parent-child relationships.

| Mechanism | Representation | Preserves general shared identity? | ID-based JSON references? |
|---|---|---|---|
| `@JsonIdentityInfo` | Full object first time, then ID reference | Yes | Yes |
| `@JsonManagedReference` / `@JsonBackReference` | Serializes managed side, omits back side | Not the primary goal | No |
| `@JsonIgnore` | Omits annotated property | No | No |
| ID-only DTO | Application designs links explicitly | Model-dependent | Possible |

Managed/back references suit a directional parent-child relationship: parent contains children, while child does not need to serialize parent back. On deserialization, Jackson can re-establish the back-reference link.

`@JsonIdentityInfo` is better suited when preserving multiple references, objects shared across multiple positions, or graphs with more complex cycles.

`@JsonIgnore` is simplest if the reverse relationship does not need to appear in the API. DTOs with explicit IDs are usually easiest to control for public APIs, since consumers do not have to understand Jackson's object identity rules.

## 12. Identity is not a substitute for API DTOs

You can use `@JsonIdentityInfo` on JPA entities to avoid duplicating data, but that does not mean an entity graph makes a good API contract.

An entity may contain:

- Lazy collections.
- ORM-generated proxies.
- Internal relationships not permitted for public exposure.
- Sensitive fields.
- Very large or potentially unboundedly loaded relationships.
- Lifecycles tied to the persistence context.

Directly serializing entities with identity can still trigger lazy loading, leak fields, or produce oversized payloads. Jackson does not replace DTO design and output data governance.

For public APIs, it is usually better to:

1. Select the data allowed to be returned.
2. Create response DTOs.
3. Use scalar IDs for relationships needing links.
4. Use `@JsonIdentityInfo` only if consumers truly need an identity-preserving object graph within the same payload.

## 13. Identity and references across multiple JSON documents

By default, object IDs are managed within the scope of a single serialization/deserialization pass and its corresponding resolver/context. Do not assume an ID in File A will automatically reference an object declared in File B.

Example of two independent payloads:

File A:
~~~json
{
  "id": 7,
  "name": "An"
}
~~~

File B:
~~~json
{
  "customer": 7
}
~~~

If File B is read in a separate deserialization pass, Jackson does not know about `Customer#7` from File A. To resolve cross-document references, the application must have an external mechanism such as:

- A DTO containing `customerId` that the service looks up.
- A session-managed registry/identity map.
- A custom `ObjectIdResolver` with clear lifecycle and data source.
- An API returning the full object where needed.

Do not treat `@JsonIdentityInfo` as a global linking mechanism across requests or files.

## 14. When to use generated IDs vs. property IDs?

| Need | Choice |
|---|---|
| Entity already has a stable key | `PropertyGenerator` |
| Temporary DTO graph without IDs | `IntSequenceGenerator` or `UUIDGenerator` |
| Consumer needs to reference objects within the same payload | `@JsonIdentityInfo` |
| Consumer only needs database key to call another API | DTO containing scalar ID |
| Colliding IDs across object types | Set distinct scope/namespace |
| Need object always emitted as ID | `@JsonIdentityReference(alwaysAsId = true)` with clear resolver/definition |
| Need references across multiple documents | Application-managed resolver or lookup |

`PropertyGenerator` is usually suitable for entities with stable IDs. Auto-generating generators fit when internal IDs are only needed for one serialization pass. If IDs are stored by consumers or reused across APIs, stable contract-managed identifiers are required.

## 15. Common pitfalls when using JsonIdentityInfo

| Error | Cause | Resolution |
|---|---|---|
| Object ID not found on deserialization | Reference present without object definition or resolver | Include definition in graph or provide suitable resolver |
| Two objects linked incorrectly | Duplicate IDs in the same scope | Ensure unique IDs and separate scopes |
| ID property not found | Wrong property name or property invisible to Jackson | Check name, getter/field, and annotations |
| Reference before definition causes failure | Forward reference unsupported in that context | Place definition first or test resolver/context |
| JSON has scalar ID while consumer expects object | Reference contract not reflected in DTO | Use identity-aware base type or DTO with ID |
| Payload has only ID without object | `alwaysAsId` enabled without resolver/definition | Use only when consumer has resolution source |
| Sequence IDs change across exports | Generator creates temporary IDs | Use stable property ID if persistence is needed |
| Entity graph loads too much data | Directly serializing entities/proxies | Use DTOs and control fetching |
| `@JsonIdentityInfo` fails to resolve cross-file refs | Default resolver is context-scoped only | Use lookup or resolver with clear lifecycle |
| Loop still happens in another type | Only some types have identity | Identify all types in cycle needing identity or use DTOs |

## 16. Testing serialization and object identity

Do not only test that JSON has the right content. Verify whether object references after deserialization point to the same instance.

Example:

~~~java
@Test
void preservesBackReferenceUsingObjectIdentity() throws Exception {
    User user = new User();
    user.id = 1L;
    user.name = "An";

    Order order = new Order();
    order.id = 101L;
    order.number = "ORD-101";
    order.owner = user;

    user.orders.add(order);

    String json = mapper.writeValueAsString(user);

    User restored = mapper.readValue(json, User.class);

    assertEquals(1L, restored.id);
    assertEquals(1, restored.orders.size());
    assertSame(restored, restored.orders.get(0).owner);
}
~~~

`assertSame` is the critical check: it confirms Jackson linked `Order.owner` back to the exact `User` instance at the root.

### 16.1. Testing IDs are written properly

~~~java
@Test
void writesObjectIdAndReference() throws Exception {
    User user = new User();
    user.id = 1L;
    user.name = "An";

    Order order = new Order();
    order.id = 101L;
    order.owner = user;

    user.orders = List.of(order);

    JsonNode json = mapper.readTree(
        mapper.writeValueAsString(user)
    );

    assertEquals(1, json.path("id").asInt());
    assertEquals(
        1,
        json.path("orders").get(0).path("owner").asInt()
    );
}
~~~

This test confirms the reference is represented by a scalar ID per the chosen contract.

### 16.2. Testing duplicate IDs and nonexistent references

You should test:

- Two different objects using the same ID within one scope.
- A reference pointing to an undefined ID.
- Null or missing ID when using `PropertyGenerator`.
- The same ID across two different scopes.
- Forward references if the contract allows them.
- Identity inside `List` and `Map`.
- `alwaysAsId` when the object definition appears at another location.
- Custom resolvers if present.

### 16.3. Round-trip tests alone are not enough

A test that serializes and deserializes successfully does not prove the payload suits clients. Inspect literal JSON or `JsonNode` structure:

- First occurrence writes the full object.
- Subsequent references are IDs.
- ID property name is correct.
- ID value has the expected type.
- No internal fields are leaked externally.
- Relationships are linked back using `assertSame`.

## 17. Workflow for designing object identity for a graph

1. Determine whether the graph has cycles or multiple properties sharing an object.
2. Determine whether consumers need shared identity preserved after deserialization.
3. If only database-key linking is needed, consider DTOs containing IDs instead of an object graph.
4. Choose a stable ID property or a temporary generator.
5. Place `@JsonIdentityInfo` on types needing identification.
6. Choose appropriate scopes to avoid ID collisions across object types.
7. Decide between default references or always-as-ID using `@JsonIdentityReference`.
8. Define where object definitions appear and how references are resolved.
9. Choose the default resolver or a custom resolver with a clear lifecycle.
10. Test cycles, shared references, missing IDs, duplicate IDs, and forward references.
11. Verify the payload fits the public schema and data-exposure limits.

## 18. Principles to uphold

- Use `@JsonIdentityInfo` when you need to represent object identity within a JSON graph.
- `PropertyGenerator` fits when objects have stable, unique IDs.
- Sequence/UUID generators create IDs for graph serialization; they do not automatically become database keys.
- Scope helps separate ID spaces.
- The first occurrence of an object is usually written in full; later references can be written as IDs.
- `@JsonIdentityReference(alwaysAsId = true)` forces a property to always emit an ID; consumers must have a resolution source.
- Deserialization requires an object definition or resolver for every reference.
- The default resolver does not automatically query databases or link across multiple independent documents.
- Use `assertSame` to verify identity after deserialization.
- Compare against managed/back references, `@JsonIgnore`, and ID-based DTOs before choosing a mechanism.
- Do not directly serialize the entire entity graph just because identity annotations are present.
- Treat ID names and types as part of the JSON contract if clients observe them.

`@JsonIdentityInfo` enables Jackson to represent an object graph with shared references or cycles by attaching an ID to objects and using that ID on subsequent references. This mechanism fits when consumers need to preserve links between objects within the same payload. Choose IDs and scopes clearly, ensure all references can be resolved, and distinguish Jackson identity from persistence keys or IDs used for lookups across requests.