# Distinguishing Embedded Objects from ID References

When a Java object holds a reference to another object, JSON can represent that relationship in two main ways. The first is **embedding the object**: writing all data of the related object directly at the property location. The second is **referencing by identifier**: writing only an ID to indicate which object is being referred to. These two approaches produce different JSON structures and lead to different Jackson serialization and deserialization behaviors.

For example, an order belongs to a customer. The embedded form writes the entire customer inside the order:

```json
{
  "id": "ORD-100",
  "total": 250000,
  "customer": {
    "id": "CUS-42",
    "name": "An"
  }
}
```

The reference form writes only the customer ID:

```json
{
  "id": "ORD-100",
  "total": 250000,
  "customer": "CUS-42"
}
```

Embedding is convenient when consumers need a complete data snapshot and the relationship has a simple tree structure. Referencing is more compact when multiple objects point to the same entity or when avoiding data duplication. With Jackson, `@JsonIdentityInfo` declares the object identification mechanism; `@JsonIdentityReference` controls whether a property is written as an ID. Choosing the right model depends on the JSON contract, object lifecycle, and how consumers resolve IDs.

## 1. Embedding objects: representing data in a tree structure

In nested JSON, a property can directly contain another object. Java DTOs reflect this structure via fields with class types:

```java
public class Customer {
    private String id;
    private String name;

    public Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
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
}

public class Order {
    private String id;
    private BigDecimal total;
    private Customer customer;

    // Getters and setters
}
```

Jackson serializes an `Order` instance according to the object structure of its properties:

```java
ObjectMapper mapper = new ObjectMapper();

Customer customer = new Customer("CUS-42", "An");
Order order = new Order();
order.setId("ORD-100");
order.setTotal(new BigDecimal("250000"));
order.setCustomer(customer);

String json = mapper.writeValueAsString(order);
```

The result has the `customer` property as a JSON object:

```json
{
  "id": "ORD-100",
  "total": 250000,
  "customer": {
    "id": "CUS-42",
    "name": "An"
  }
}
```

When deserializing into `Order.class`, Jackson creates a new `Customer` object from the content inside `customer`. Consumers do not need a separate lookup step to know the customer's name because the data is already in the payload.

### 1.1. Advantages of embedding objects

- Self-contained payload: consumers receive all needed data in a single read.
- JSON structure directly reflects relationships between DTOs.
- No object ID resolver needed to restore relationships.
- Well suited for response DTOs, snapshots, or data with small, rarely shared relationships.
- Easy to read and inspect manually when payload size is moderate.

### 1.2. Limitations of embedding objects

If multiple orders belong to the same customer, each order may repeat all customer information:

```json
[
  {
    "id": "ORD-100",
    "customer": {
      "id": "CUS-42",
      "name": "An"
    }
  },
  {
    "id": "ORD-101",
    "customer": {
      "id": "CUS-42",
      "name": "An"
    }
  }
]
```

JSON does not express that the two `customer` objects in the document are actually the same Java instance. When deserializing, Jackson can create two separate `Customer` objects even though they have the same `id` value.

This can lead to:

- Larger payloads due to duplicated data.
- Consumers having to manually merge objects with the same ID if shared identity is needed.
- Customer data changes creating multiple inconsistent copies within one payload.
- Bidirectional relationships risking infinite recursion when object A contains B and B contains A.

Embedding objects fits when an independent data tree is needed. When the model is a graph with shared objects or reference cycles, a different representation is required.

## 2. Referencing by identifier: passing only the ID

Instead of embedding the entire object, JSON can contain an identifier value:

```json
{
  "id": "ORD-100",
  "total": 250000,
  "customer": "CUS-42"
}
```

Here, `customer` is a scalar ID rather than an object. This reduces data duplication, though consumers need to know how to locate the object corresponding to `CUS-42`.

An explicit API design approach is using a `customerId` property in the DTO:

```java
public class OrderRequest {
    private String id;
    private BigDecimal total;
    private String customerId;

    // Getters and setters
}
```

After deserialization, the service uses `customerId` to look up the customer:

```java
OrderRequest request = mapper.readValue(json, OrderRequest.class);
Customer customer = customerRepository.findById(request.getCustomerId())
        .orElseThrow(() -> new IllegalArgumentException("Customer not found"));

Order order = createOrder(request, customer);
```

This is a referencing model at the API/domain layer: JSON contains the ID and the application actively resolves the relationship. It is usually easy for consumers to understand and clarifies the boundary between data parsing and persistence retrieval.

Jackson can also keep the Java field as `Customer` while serializing that property as an ID via object identity. This is the purpose of combining `@JsonIdentityInfo` with `@JsonIdentityReference`.

## 3. @JsonIdentityInfo declares identity for objects

`@JsonIdentityInfo` tells Jackson how to generate or extract an object ID to identify an object during serialization and deserialization. The annotation is usually placed on the class or type that needs identity.

In Jackson 2.x, the annotation belongs to the `com.fasterxml.jackson.annotation` package:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
public class Customer {
    private String id;
    private String name;

    // Getters and setters
}
```

Key attributes:

- `generator`: how to generate or extract the object ID.
- `property`: the property name holding the ID when using `PropertyGenerator`.
- `scope`: the identity scope; defaults to the broadest object type per annotation configuration, and can be explicitly specified to separate ID groups.

With `ObjectIdGenerators.PropertyGenerator`, Jackson uses the value of the existing `id` property on the object. Therefore, the class needs an appropriate identifying property whose value is available when the object is serialized.

### 3.1. PropertyGenerator: using an existing business ID

This is usually the natural choice for entities with stable keys:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
public class Customer {
    private String id;
    private String name;

    public Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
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
}
```

The `id` property serves as both ordinary object data and object identity. When Jackson encounters a `Customer` object for the first time in a document, it serializes the full object. When encountering the same identity again, Jackson can write the ID instead of the entire object.

### 3.2. IntSequenceGenerator: generating IDs for a document

If a class has no business ID, Jackson can generate sequential object IDs:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.IntSequenceGenerator.class,
        property = "@id"
)
public class GraphNode {
    private String label;
    private GraphNode next;

    // Getters and setters
}
```

With this generator, Jackson creates IDs for objects within the serialization scope. The `@id` property name is where the ID is written when the object is emitted in full. Subsequent references can be written as ID values.

Sequential IDs are useful for temporary graphs within a single document. They are not durable database IDs and should not be treated as identifiers usable across multiple requests or files.

### 3.3. UUIDGenerator and custom generators

Jackson also provides generators such as `UUIDGenerator`. When custom identification rules are needed, you can implement a custom `ObjectIdGenerator`. However, if an entity already has a stable business key, using `PropertyGenerator` is usually easier to integrate and avoids introducing a secondary ID type.

Do not choose a generator merely because its name sounds convenient. Determine whether the ID needs to be stable across documents, whether external lookups are needed, and whether consumers know how to interpret that ID.

## 4. Default behavior: first time full embed, subsequent times ID reference

Simply enabling `@JsonIdentityInfo` does not mean every referencing property will always be a scalar ID. By default, Jackson serializes the first appearance of an object in full along with its ID, and uses the ID for subsequent appearances of the same object identity.

Example:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
public class Customer {
    private String id;
    private String name;
    // Getters/setters
}

public class Order {
    private String id;
    private Customer customer;
    // Getters/setters
}
```

If a graph contains the same `Customer` instance in multiple places, the first time might appear as:

```json
{
  "id": "CUS-42",
  "name": "An"
}
```

Subsequent times might appear as just:

```json
"CUS-42"
```

This behavior helps Jackson avoid data duplication and supports object graphs with repeated references. The exact result depends on traversal order: whichever position is serialized first contains the full object; later positions become ID references.

This differs from always emitting an ID. To make a property always serialize as an ID—even on its first occurrence at that property—use `@JsonIdentityReference(alwaysAsId = true)`.

## 5. @JsonIdentityReference(alwaysAsId = true)

`@JsonIdentityReference` controls how an object that already has identity is represented at a specific position. With `alwaysAsId = true`, Jackson uses the ID instead of the full object.

Example:

```java
public class Order {
    private String id;
    private BigDecimal total;

    @JsonIdentityReference(alwaysAsId = true)
    private Customer customer;

    // Getters and setters
}
```

Combined with `@JsonIdentityInfo` on `Customer`:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
public class Customer {
    private String id;
    private String name;

    // Getters and setters
}
```

When serializing `Order`, the `customer` property is written as an ID:

```json
{
  "id": "ORD-100",
  "total": 250000,
  "customer": "CUS-42"
}
```

The customer's `name` data does not appear in this property. Consumers need another source to resolve `CUS-42`, or the full object must be defined elsewhere in the same JSON graph.

### 5.1. Identity annotation and reference annotation have different responsibilities

| Annotation | Responsibility |
|---|---|
| `@JsonIdentityInfo` | Declares how an object obtains an ID and how Jackson identifies it |
| `@JsonIdentityReference(alwaysAsId = true)` | Requires a property to use the ID instead of the full object |
| `@JsonProperty` | Sets the JSON property name |
| `@JsonTypeInfo` | Selects a polymorphic subtype; not an object identity mechanism |

`@JsonIdentityReference` requires a usable identity mechanism on the referenced type. If you only attach `alwaysAsId = true` while the target type lacks identity metadata or a suitable resolver, Jackson has no basis to know which ID represents the object.

### 5.2. Placing the annotation on a property vs. a type

You can place `@JsonIdentityReference` on a specific property if only one relationship needs an ID. This keeps other relationships embedded.

If placed on the type, its effect can be broader across locations using that type. In integration DTOs, placing it on the property usually clarifies exactly which relationship is a reference.

## 6. Complete example: Order embeds data and references Customer by ID

Suppose a response needs to contain order information and line items, while needing only the customer ID:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
public class Customer {
    private String id;
    private String name;

    public Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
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
}

public class OrderLine {
    private String sku;
    private int quantity;

    // Getters and setters
}

public class Order {
    private String id;
    private BigDecimal total;

    @JsonIdentityReference(alwaysAsId = true)
    private Customer customer;

    private List<OrderLine> lines;

    // Getters and setters
}
```

With a customer instance that already has an ID:

```java
Customer customer = new Customer("CUS-42", "An");

Order order = new Order();
order.setId("ORD-100");
order.setTotal(new BigDecimal("250000"));
order.setCustomer(customer);
order.setLines(List.of(new OrderLine("SKU-1", 2)));
```

The JSON looks like:

```json
{
  "id": "ORD-100",
  "total": 250000,
  "customer": "CUS-42",
  "lines": [
    {
      "sku": "SKU-1",
      "quantity": 2
    }
  ]
}
```

The line items are still fully embedded; the customer is referenced by ID. This is a hybrid contract: embedded objects for data needed in the response, ID references for relationships consumers can look up separately.

Point to note: deserializing the JSON above into `Order` does not automatically query the database to fetch `Customer`. If the ID `CUS-42` has not been registered as an object identity in the document or resolver, Jackson cannot create a `Customer` object with name `An` on its own.

## 7. Defined references vs. ID-only references

Object identity in Jackson can be resolved when the full object has appeared elsewhere in the same document. For example:

```json
{
  "customer": {
    "id": "CUS-42",
    "name": "An"
  },
  "orders": [
    {
      "id": "ORD-100",
      "customer": "CUS-42"
    },
    {
      "id": "ORD-101",
      "customer": "CUS-42"
    }
  ]
}
```

If the `Customer` type has `@JsonIdentityInfo(property = "id")`, Jackson can register the customer object when reading the `customer` section, then resolve the two `CUS-42` references in the order list back to the same object identity.

Conversely, if the document only has:

```json
{
  "id": "ORD-100",
  "customer": "CUS-42"
}
```

then the payload contains no full `Customer` object. Jackson lacks the data to construct an object with a name and other properties. Without a custom resolver or an external resolution mechanism outside Jackson, the reference may remain unresolved and cause an unresolved object ID error.

This is a foundational distinction:

- **Reference to an object already present in the document:** Jackson can look up the registered object by ID.
- **Reference to an object existing only in a database or external system:** the application must supply a lookup mechanism; Jackson does not know which repository to call.

## 8. ObjectIdResolver and the limits of ID lookup

When deserializing object identity, Jackson uses `ObjectIdResolver` to store and look up objects by ID. The default resolver serves to link IDs to objects while reading a document. It does not automatically connect to a database, HTTP service, or application cache.

A custom resolver can be used when the application wants to provide its own ID resolution logic. The resolver contract includes operations such as:

- Creating a new resolver for a deserialization pass.
- Checking whether the resolver can be reused for the current scope.
- Binding an object to an object ID when the full object is read.
- Resolving an ID to a known object.

Skeleton implementation example:

```java
public class CustomerResolver implements ObjectIdResolver {
    private final Map<ObjectIdGenerator.IdKey, Object> items = new HashMap<>();

    @Override
    public void bindItem(ObjectIdGenerator.IdKey id, Object pojo) {
        Object previous = items.putIfAbsent(id, pojo);
        if (previous != null && previous != pojo) {
            throw new IllegalStateException("Duplicate object id: " + id.key);
        }
    }

    @Override
    public Object resolveId(ObjectIdGenerator.IdKey id) {
        return items.get(id);
    }

    @Override
    public ObjectIdResolver newForDeserialization(Object context) {
        return new CustomerResolver();
    }

    @Override
    public boolean canUseFor(ObjectIdResolver resolverType) {
        return resolverType != null
                && resolverType.getClass() == getClass();
    }
}
```

This is an in-memory map-based resolver for a single deserialization pass, illustrating the basic contract. To integrate with a repository, you must explicitly decide on transactions, caching, missing-ID errors, and whether the resolver may be called multiple times. Do not implicitly call the database inside a resolver if doing so makes Jackson binding depend on hard-to-control side effects.

You can attach a resolver in the annotation:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id",
        resolver = CustomerResolver.class
)
public class Customer {
    // ...
}
```

In real implementations, the resolver must handle scope and lifecycle properly. A new resolver is typically created per deserialization context; do not use a global static map unless you want IDs from one document to affect another.

## 9. Cyclic graphs and shared objects

An object graph can be a tree, a graph with shared nodes, or a graph with cycles.

### 9.1. Tree without back references

For example, `Order` contains `OrderLine`, and each line contains simple values. No object points back to `Order`. Embedding objects is natural:

```json
{
  "id": "ORD-100",
  "lines": [
    {"sku": "SKU-1", "quantity": 2},
    {"sku": "SKU-2", "quantity": 1}
  ]
}
```

### 9.2. Graph with shared objects

Two orders reference the same `Customer`. If embedded, the customer may be duplicated in the payload and become two instances after deserialization. If identity is configured, Jackson can write the object once and reference subsequent occurrences by ID.

### 9.3. Bidirectional cycle

Example:

```text
Customer
   |
   | orders
   v
 Order
   |
   | customer
   +----------> Customer
```

If serialized purely with embedded objects, Jackson may go from `Customer` to `Order` and back to `Customer`, continuing to recurse. `JsonMappingException: Infinite recursion` or a similar error may occur.

Object identity lets Jackson recognize an already-processed object and use its ID to represent subsequent references:

```json
{
  "id": "CUS-42",
  "name": "An",
  "orders": [
    {
      "id": "ORD-100",
      "total": 250000,
      "customer": "CUS-42"
    }
  ]
}
```

This approach preserves the bidirectional relationship in the graph without infinitely repeating the full object.

## 10. Comparing @JsonIdentityInfo with @JsonManagedReference/@JsonBackReference

Jackson also has `@JsonManagedReference` and `@JsonBackReference` for common bidirectional relationships like parent-child. They are often confused with object ID references, though their goals differ.

Parent-child example:

```java
public class Parent {
    private String id;

    @JsonManagedReference
    private List<Child> children;

    // Getters/setters
}

public class Child {
    private String id;

    @JsonBackReference
    private Parent parent;

    // Getters/setters
}
```

When serializing `Parent`, Jackson writes the `children` list; the `parent` back-reference property is omitted from JSON to avoid returning to `Parent`. On deserialization, Jackson sets the reverse relationship via the managed/back reference mechanism.

| Criterion | Object identity | Managed/back reference |
|---|---|---|
| Annotations | `@JsonIdentityInfo`, optionally `@JsonIdentityReference` | `@JsonManagedReference`, `@JsonBackReference` |
| JSON representation | Full object and ID references | Writes managed side, omits back side |
| Preserves shared object identity | Yes | Not the primary goal |
| Explicit ID references on wire | Can have | No |
| Multiple relationships / complex graphs | More flexible if IDs are properly managed | Primarily for parent-child pairs |
| Cross-language consumers | Can understand ID references if contract is clear | Sees one side omitted |
| External document lookup | Requires resolver or application lookup | Provides no ID lookup mechanism |

Use managed/back references if you only need to drop a reverse reference edge in JSON and have a clear parent-child relationship. Use object identity when you need to preserve shared references or emit IDs on the wire.

Do not attach both mechanisms arbitrarily to the same relationship. Decide how the JSON contract should preserve relationships before choosing annotations.

## 11. Using ID references on one property while embedding objects elsewhere

A graph may need both approaches. For example, a customer-list response wants to return full customer objects, while each nested order only needs the customer ID to avoid duplication:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
public class Customer {
    private String id;
    private String name;
    private List<Order> orders;

    // Getters/setters
}

public class Order {
    private String id;

    @JsonIdentityReference(alwaysAsId = true)
    private Customer customer;

    // Getters/setters
}
```

If the response root is `Customer`, the JSON can contain the full customer while orders reference the ID:

```json
{
  "id": "CUS-42",
  "name": "An",
  "orders": [
    {
      "id": "ORD-100",
      "customer": "CUS-42"
    }
  ]
}
```

Here:

- The root customer is a full embedded object.
- Orders are embedded in the list.
- The `Order.customer` property always uses the ID.
- No need to re-emit customer name and data in each order.

This is a useful pattern for aggregate responses. However, when deserializing, the ID reference must be resolved within the same graph or by a designed resolver.

## 12. Identity generators and ID requirements

Choosing a generator directly affects the wire format and read-back capability.

| Generator | How it works | Suitable case |
|---|---|---|
| `PropertyGenerator` | Uses an existing property on the object | Entities with stable IDs |
| `IntSequenceGenerator` | Generates sequential numbers within generator scope | Temporary graphs within a document |
| `UUIDGenerator` | Generates UUIDs as object IDs | Objects without business IDs needing identity in a document |
| Custom generator | Follows application rules | Systems with custom identification conventions |

### 12.1. PropertyGenerator requires a populated ID

With:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
```

Jackson takes the ID from the `id` property. If a new object has not yet been assigned an ID, serialization may fail or fail to produce the expected identity. Ensure IDs are assigned before serializing.

Do not use a transient field or collision-prone value as identity. Two different objects sharing the same ID in the same scope can cause conflicts or cause consumers to link the wrong object.

### 12.2. IDs must be unique within scope

If `Customer` and `Order` both use IDs like `"100"`, consider using `scope` or namespaces so identities do not collide. Scope separates object identity by type/range. In wire contracts, you can also use explicitly namespaced IDs such as `CUS-100` and `ORD-100`.

Do not assume an ID is globally unique if the system only guarantees uniqueness per entity type or tenant.

### 12.3. Sequential IDs are not durable keys

`IntSequenceGenerator` generates IDs to serve referencing during serialization of a single graph. Another serialization pass may generate a different ID sequence. Do not store these IDs as long-term keys, do not use them for database lookups, and do not assume ID `1` in one document relates to ID `1` in another.

## 13. Forward references and appearance order

An ID reference may appear before the corresponding full object in JSON. This is a forward reference.

Example:

```json
{
  "order": {
    "id": "ORD-100",
    "customer": "CUS-42"
  },
  "customer": {
    "id": "CUS-42",
    "name": "An"
  }
}
```

Jackson can support some forward-reference cases by holding the unresolved reference and completing it when the object with that ID is read later. This capability depends on the property type and how the object is constructed. With setters/mutable properties, Jackson can defer assignment; with creator parameters or special structures, behavior may be limited.

To keep contracts easy to handle and compatible across consumers, it is generally better to emit full objects before references that depend on them. If ordering cannot be guaranteed, explicitly test forward-reference behavior with your exact DTO types and Jackson version.

An ID appearing with no full object anywhere in the document is a different case: an external reference. Jackson needs a resolver or application lookup; reordering JSON will not solve it.

## 14. Object identity scope and resolver lifecycle

Object identity in Jackson is bound to a specific serialization or deserialization pass and the generator/resolver scope. Do not assume one JSON read shares an object cache with another JSON read.

For example, two files:

```json
{"id":"CUS-42","name":"An"}
```

and:

```json
{"orderId":"ORD-100","customer":"CUS-42"}
```

If each file is read via two independent `readValue()` calls, the ID registered when reading the first file is not automatically present in the reading context of the second file. The default resolver is not an application-wide session cache.

If you need to link objects across documents or requests, handle it at the application layer:

1. Deserialize the ID into a DTO/reference token.
2. Look up the entity via a repository/service.
3. Check access permissions and tenant.
4. Attach the entity to the domain object.
5. Handle cases where the ID does not exist or is unauthorized to reference.

This clarifies boundaries and avoids treating Jackson like an ORM.

## 15. Explicit ID DTOs vs. keeping object-typed fields?

There are two Java design styles when JSON contains IDs.

### 15.1. DTO with an ID property

```java
public class OrderRequest {
    private String customerId;

    public String getCustomerId() {
        return customerId;
    }

    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }
}
```

Advantages:

- Clear JSON contract.
- Deserialization needs no object identity resolver.
- Service explicitly looks up the entity.
- Easy to validate ID, tenant, and permissions.
- No dependency on Jackson-specific annotations.

This is usually the simplest choice for client requests/commands.

### 15.2. DTO with an object-typed property and identity reference

```java
public class OrderRequest {
    @JsonIdentityReference(alwaysAsId = true)
    private Customer customer;

    // Getters/setters
}
```

Advantages:

- Java model preserves `Customer`-typed relationships.
- Can use object identity when a graph contains full objects and repeated references.
- Useful when serializing/deserializing a graph within the same document.

Limitations:

- ID-only input does not automatically turn into a database entity.
- Requires `@JsonIdentityInfo` and an appropriate resolver.
- Consumers must understand Jackson's identity semantics if the wire format relies on annotations.

### 15.3. Selection rules

| Need | Suitable approach |
|---|---|
| API receives `customerId` and service looks it up | DTO with `customerId` |
| One JSON document contains full objects and references to the same object | `@JsonIdentityInfo` |
| A property must always emit an ID even if the object has not appeared yet | `@JsonIdentityReference(alwaysAsId = true)` combined with identity definition |
| Need to drop a back-reference edge in a parent-child relationship | `@JsonManagedReference` / `@JsonBackReference` |
| Need a self-contained snapshot for consumers | Embedded DTO |
| Payload needs shared objects and graph identity preservation | Object identity or an explicit reference schema |

## 16. Common mistakes

**Using only @JsonIdentityReference without declaring identity.** Jackson needs to know where the ID comes from and how to resolve it. Configure `@JsonIdentityInfo` on the referenced type or provide an equivalent mechanism.

**Assuming alwaysAsId automatically queries the database.** The annotation only controls ID representation. Jackson never automatically calls repositories or HTTP services to fetch entities.

**Using null or unassigned IDs.** With `PropertyGenerator`, IDs must be present and meaningful. Assign IDs before serializing.

**Using duplicate IDs within the same scope.** Consumers may link the wrong object or Jackson may encounter an object identity conflict. Guarantee uniqueness within the designed scope.

**Assuming the first occurrence is always an ID when using JsonIdentityInfo.** By default, the first occurrence is usually the full object with ID; later occurrences are references. To force a property to always use an ID, set `alwaysAsId = true`.

**Assuming ID-only JSON can always be deserialized.** If the object has not appeared in the document and the resolver does not know the ID, Jackson lacks data to instantiate the object.

**Confusing object identity with polymorphic type IDs.** Identity answers "which object instance is this?"; a type discriminator answers "which subtype is this object?". A payload may need both, as they solve two separate problems.

**Using identity references to replace all embedded objects.** If consumers need full data and have no lookup service, ID-only payloads are not self-contained.

**Using managed/back references when IDs are needed on the wire.** That annotation pair mainly omits one relationship side from JSON; it does not emit scalar IDs for consumers to reference.

**Assuming an identity cache persists across multiple readValue() calls.** By default, object ID mapping belongs to a single document-processing context. Cross-request linking must be managed by a resolver or application layer.

## 17. Testing embedded objects and ID references

Test the actual JSON structure, not just the objects after deserialization.

### 17.1. Testing embedded objects

```java
@Test
void shouldSerializeCustomerAsNestedObject() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    Order order = orderWithCustomer(
            new Customer("CUS-42", "An")
    );

    JsonNode json = mapper.readTree(mapper.writeValueAsString(order));

    assertTrue(json.path("customer").isObject());
    assertEquals("CUS-42", json.path("customer").path("id").asText());
}
```

### 17.2. Testing alwaysAsId

```java
@Test
void shouldSerializeCustomerPropertyAsId() throws Exception {
    ObjectMapper mapper = new ObjectMapper();

    Order order = orderWithCustomer(
            new Customer("CUS-42", "An")
    );

    JsonNode json = mapper.readTree(mapper.writeValueAsString(order));

    assertTrue(json.path("customer").isTextual());
    assertEquals("CUS-42", json.path("customer").asText());
}
```

This test assumes `Customer` has `@JsonIdentityInfo(generator = PropertyGenerator.class, property = "id")` and `Order.customer` has `@JsonIdentityReference(alwaysAsId = true)`.

### 17.3. Testing references defined in the same document

Use a DTO graph containing both a full customer object and orders referencing the same ID. After deserialization, check that both properties point to the same object instance:

```java
assertSame(result.getCustomer(), result.getOrders().get(0).getCustomer());
```

This verifies identity semantics, not merely that two objects have equal field values.

### 17.4. Testing unresolved external IDs

If a payload contains only an ID without the full object, write tests verifying the intended behavior:

- Jackson reports an unresolved object ID error; or
- A custom resolver finds the object from a configured source; or
- A DTO receives the scalar ID and the service handles the lookup separately.

Do not let tests accidentally depend on static data or a resolver shared across tests.

### 17.5. Testing cycles and shared objects

Create a graph with bidirectional relationships and confirm serialization finishes without infinite recursion. Also verify JSON has the proper IDs on reference edges and does not duplicate payloads unexpectedly.

## 18. Comprehensive example: Customer and Order graph

Define `Customer` with identity:

```java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
public class Customer {
    private String id;
    private String name;
    private List<Order> orders = new ArrayList<>();

    // Getters and setters
}
```

`Order` embeds its own data while referencing `Customer` by ID:

```java
public class Order {
    private String id;
    private BigDecimal total;

    @JsonIdentityReference(alwaysAsId = true)
    private Customer customer;

    // Getters and setters
}
```

Create the graph:

```java
Customer customer = new Customer();
customer.setId("CUS-42");
customer.setName("An");

Order first = new Order();
first.setId("ORD-100");
first.setTotal(new BigDecimal("250000"));
first.setCustomer(customer);

Order second = new Order();
second.setId("ORD-101");
second.setTotal(new BigDecimal("125000"));
second.setCustomer(customer);

customer.setOrders(List.of(first, second));
```

Serialize root `customer`:

```java
String json = mapper.writeValueAsString(customer);
```

Illustrative JSON:

```json
{
  "id": "CUS-42",
  "name": "An",
  "orders": [
    {
      "id": "ORD-100",
      "total": 250000,
      "customer": "CUS-42"
    },
    {
      "id": "ORD-101",
      "total": 125000,
      "customer": "CUS-42"
    }
  ]
}
```

The JSON contains full customer information only once. Both orders reference the same ID. When deserializing the entire root graph, Jackson can link references back to the `Customer` object already read. If taking a standalone order JSON with `customer: "CUS-42"`, the application must provide a way to resolve the ID.

## 19. Choosing a model by API boundary

Embedded/reference design should follow consumer needs and data boundaries:

- **Self-contained responses:** embed objects consumers need to display immediately, avoiding forcing consumers to make extra API calls.
- **Requests creating relationships:** usually send `customerId`, `productId`, or similar IDs; the service validates and looks up the entity.
- **Internal graphs within one document:** object identity preserves shared relationships and circular references.
- **Event messages:** prefer stable IDs and needed snapshots; do not emit the entire persistence object graph if consumers do not need it.
- **Access-controlled data:** ID references must still undergo permission and tenant checks in the service; knowing an ID does not mean the caller is authorized to access the entity.
- **Polyglot consumers:** explicit scalar ID schemas are usually easier to understand than relying on annotation-specific object identity semantics.

Do not optimize payloads by turning every object into an ID if consumers then have to issue many extra requests to assemble a simple view. Conversely, do not embed the entire entity graph if data is heavily duplicated or contains fields that should not be public.

## 20. Conclusion

Embedding objects represents relationships via nested JSON structures and fits when consumers need full data in the same payload. Referencing by identifier represents relationships via IDs, reducing data duplication and supporting object graphs with shared nodes or cycles. In Jackson, `@JsonIdentityInfo` declares object identity; `@JsonIdentityReference(alwaysAsId = true)` requires a property to always emit an ID instead of the object.

Distinguish ID references within the same JSON document from entity IDs residing outside the document. Jackson can resolve objects registered within the graph, but does not automatically query a database for a standalone ID. If the contract only needs to pass an ID for service lookup, a DTO with a property like `customerId` is usually clearer. Choosing embedded objects, identity references, or managed/back references according to graph shape and consumer needs keeps payloads readable, avoids unnecessary data duplication, and keeps object relationships consistent.

## References

- [Jackson Annotations — JsonIdentityInfo API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonIdentityInfo.html)
- [Jackson Annotations — JsonIdentityReference API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonIdentityReference.html)
- [Jackson Annotations — ObjectIdGenerators API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/ObjectIdGenerators.html)
- [Jackson Annotations — ObjectIdResolver API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/ObjectIdResolver.html)
- [Jackson Annotations — JsonManagedReference API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonManagedReference.html)
- [Jackson Annotations — JsonBackReference API](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-annotations/latest/com/fasterxml/jackson/annotation/JsonBackReference.html)
