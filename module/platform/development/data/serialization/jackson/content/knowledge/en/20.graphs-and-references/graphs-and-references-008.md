# Handling Duplicate Identifiers or Unresolved References

## 1. Object identity in a JSON graph

A standard JSON object is a tree structure: each object or array contains child values. However, Java models in an application can be **object graphs**, where multiple properties point to the same object, or objects reference one another circularly.

For instance, two employees might reference the same manager:

    Manager
      /   \
     v     v
    EmployeeA  EmployeeB

If serialized using simple nested structures, Jackson can encounter the same object multiple times. With circular relationships such as parent/child or friend/friend, serialization may loop infinitely without an appropriate identity-handling mechanism.

Jackson supports **object identity** via the `JsonIdentityInfo` annotation. This mechanism attaches an ID to an object when it is written the first time. When the same object is referenced subsequently, Jackson can write the ID instead of rewriting the whole object. During deserialization, Jackson uses the ID to connect references back to the single instance.

Conceptual example:

    {
      "id": 1,
      "name": "Lan",
      "manager": {
        "id": 2,
        "name": "Minh"
      },
      "mentor": 2
    }

In this example, the object with ID `2` already appeared in full at `manager`. The `mentor` property only needs to reference that ID. This structure expresses relationships between objects without repeating all the data.

Two issues require specific handling:

- **Duplicate identifiers:** two different objects declare the same ID within the same identity scope.
- **Unresolved references:** JSON contains a reference ID, but no corresponding object is found during reading.

## 2. Declaring identity with JsonIdentityInfo

To let Jackson manage identity, place `JsonIdentityInfo` on the object type that will be referenced:

~~~java
import com.fasterxml.jackson.annotation.JsonIdentityInfo;
import com.fasterxml.jackson.annotation.ObjectIdGenerators;

@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id"
)
public class GraphNode {
    private Long id;
    private String name;
    private GraphNode parent;

    public GraphNode() {
    }

    public GraphNode(Long id, String name) {
        this.id = id;
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public GraphNode getParent() {
        return parent;
    }

    public void setParent(GraphNode parent) {
        this.parent = parent;
    }
}
~~~

`ObjectIdGenerators.PropertyGenerator` instructs Jackson to take the ID value from the specified property. In this example, the `id` property must have a valid value that is unique within the graph's identity scope.

Built-in generators include:

| Generator | How IDs are produced | When suitable |
|---|---|---|
| `PropertyGenerator` | Uses an existing property on the object | Objects with a business ID or primary key |
| `IntSequenceGenerator` | Generates an integer sequence during serialization | Graphs needing only temporary IDs to link references in one document |
| `UUIDGenerator` | Generates a UUID | Need general IDs unlikely to collide across a wide scope |
| `StringIdGenerator` | Uses string identifiers per generator mechanism | Models using string-typed IDs |

With `PropertyGenerator`, the ID field must be visible to Jackson during both serialization and deserialization. If the ID is null, missing, or unstable, reference generation will be unreliable. Verify that IDs are populated before serializing.

## 3. The same object referenced multiple times

The following example creates two nodes. Node `alice` points to `bob`, and `bob` points back to `alice`:

~~~java
GraphNode alice = new GraphNode(1L, "Alice");
GraphNode bob = new GraphNode(2L, "Bob");

alice.setParent(bob);
bob.setParent(alice);
~~~

This is a cyclic graph. Without identity handling, Jackson might continue following `parent` endlessly. With `JsonIdentityInfo`, the object is written in full on its first encounter; on subsequent encounters of the same instance, Jackson writes the reference ID.

~~~java
ObjectMapper mapper = new ObjectMapper();
String json = mapper.writeValueAsString(alice);
System.out.println(json);
~~~

The JSON shape may look like:

~~~json
{
  "id": 1,
  "name": "Alice",
  "parent": {
    "id": 2,
    "name": "Bob",
    "parent": 1
  }
}
~~~

`Bob`'s `parent` is `1`, pointing back to the already-declared `Alice`. Jackson does not need to expand `Alice` again.

When reading back:

~~~java
GraphNode restored = mapper.readValue(json, GraphNode.class);

System.out.println(restored.getName()); // Alice
System.out.println(restored.getParent().getName()); // Bob
System.out.println(
        restored == restored.getParent().getParent()
); // true
~~~

The final identity comparison checks Java references. Returning `true` shows that the circular reference is wired back to the same `restored` instance, not another `Alice` copy with identical data.

## 4. Distinguishing the same object from two objects with the same ID

This is a key point when diagnosing identity issues:

- The same Java instance appearing in multiple places in the graph is the scenario identity is designed to handle.
- Two distinct Java instances that both have `id = 7` represent an identity conflict if they belong to the same identity scope.

Example:

~~~java
GraphNode first = new GraphNode(7L, "First");
GraphNode second = new GraphNode(7L, "Second");

// These are two distinct objects:
System.out.println(first == second); // false
~~~

Both objects declare ID `7`. With `PropertyGenerator`, this ID is used to resolve references. During deserialization, the default resolver cannot unambiguously map the same ID to two distinct objects. `SimpleObjectIdResolver` detects binding an ID that is already associated with another instance and reports an error.

A payload illustrating this conflict:

~~~json
{
  "nodes": [
    {"id": 7, "name": "First"},
    {"id": 7, "name": "Second"}
  ]
}
~~~

When both elements are read into the same type configured with `JsonIdentityInfo`, Jackson must register two distinct objects under the same object ID. With the default resolver, the second bind operation causes a conflict, typically surfacing as a mapping error caused by an `IllegalStateException` from the resolver.

Do not handle this error by arbitrarily picking the first or last object. If two distinct objects share an ID, every reference to that ID becomes ambiguous. Fix the source data or define a valid identity rule.

## 5. ID uniqueness scope: scope

`JsonIdentityInfo` has a `scope` attribute to define the identity scope. An ID is not evaluated merely as a standalone number; Jackson builds the identity key from the generator, scope, and ID value.

Example:

~~~java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id",
        scope = GraphNode.class
)
public class GraphNode {
    // ...
}
~~~

`scope` is useful when groups of types have separate ID spaces. However, `scope` is not a cure for duplicate IDs within the same group of objects. If two `GraphNode` objects in the same scope share an ID yet are different entities, the conflict remains.

When designing IDs, clearly establish:

- Is the ID unique within one object type, within one document, or system-wide?
- Do subtypes share a single ID namespace?
- Can two data sources generate colliding IDs?
- Is the ID stable when persisted and read back across versions?

If an ID is unique only per tenant or per node type, you may need a composite ID, a namespaced resolver, or a data model explicitly capturing that scope. Do not assume a plain integer is globally unique if the system does not guarantee it.

## 6. Reference appearing before the object is defined

A reference can appear in JSON before the full object is read. This case is called a **forward reference**.

For example, an envelope has a `selected` property referencing ID `2`, while the object with ID `2` is only declared later in the `nodes` list:

~~~json
{
  "selected": 2,
  "nodes": [
    {"id": 1, "name": "A"},
    {"id": 2, "name": "B"}
  ]
}
~~~

Java classes:

~~~java
public class GraphEnvelope {
    private GraphNode selected;
    private List<GraphNode> nodes;

    public GraphNode getSelected() {
        return selected;
    }

    public void setSelected(GraphNode selected) {
        this.selected = selected;
    }

    public List<GraphNode> getNodes() {
        return nodes;
    }

    public void setNodes(List<GraphNode> nodes) {
        this.nodes = nodes;
    }
}
~~~

When Jackson reads `selected: 2`, the object with ID `2` is not yet bound. Jackson can record a pending forward reference. Upon reading the element with `id` `2`, the resolver registers the object, and the pending reference is wired to that object.

~~~java
GraphEnvelope envelope = mapper.readValue(json, GraphEnvelope.class);

GraphNode selected = envelope.getSelected();
GraphNode nodeWithId2 = envelope.getNodes().get(1);

System.out.println(selected == nodeWithId2); // true
~~~

This allows property or element order in JSON not to require defining every object before every place referencing it.

## 7. References that are never resolved

If JSON references ID `99` yet no object carries that ID within the resolver's scope, Jackson cannot connect the reference:

~~~json
{
  "selected": 99,
  "nodes": [
    {"id": 1, "name": "A"},
    {"id": 2, "name": "B"}
  ]
}
~~~

Under standard default settings, `DeserializationFeature.FAIL_ON_UNRESOLVED_OBJECT_IDS` is enabled. If unresolved object references remain when reading finishes, Jackson throws `UnresolvedForwardReference`.

Example catching the error:

~~~java
try {
    mapper.readValue(json, GraphEnvelope.class);
    throw new AssertionError("Expected an unresolved object reference");
} catch (UnresolvedForwardReference expected) {
    System.out.println("Reference target was not found");
}
~~~

This error differs from an unknown property or unknown type ID:

| Error type | Meaning |
|---|---|
| `UnrecognizedPropertyException` | JSON has a field the Java type does not recognize |
| `InvalidTypeIdException` | Type discriminator cannot be mapped to a subtype |
| `UnresolvedForwardReference` | JSON contains an object ID reference, but no matching object was found |
| Object ID bind conflict | Multiple distinct objects were registered under one ID within the same scope |

When encountering `UnresolvedForwardReference`, check whether the referenced ID exists, whether the ID data type matches, whether the defining object lies in the same identity scope, and whether the property is being read with an identity-configured type.

## 8. Policy for unresolved references

You can disable `FAIL_ON_UNRESOLVED_OBJECT_IDS`:

~~~java
ObjectMapper tolerantMapper = new ObjectMapper()
        .disable(
                DeserializationFeature.FAIL_ON_UNRESOLVED_OBJECT_IDS
        );
~~~

When this feature is disabled, unresolved references may be ignored and the corresponding property set to null. This is a tolerant policy, though it drops reference information from the payload.

Use it only when business rules allow a nonexistent link to be treated as absent—for example, optional metadata that can be skipped if the target object was deleted. For mandatory relationships such as transaction owner, source account, or parent node required for graph integrity, keep the strict policy and raise an error.

Disabling the feature does not create the missing object and does not fix invalid IDs. It only changes how Jackson handles dangling references at the end of deserialization.

## 9. What is ObjectIdResolver responsible for?

Jackson uses `ObjectIdResolver` to manage linking object IDs to Java objects during deserialization. A resolver supports these primary operations:

- `bindItem(id, object)`: registers an object under an identity key.
- `resolveId(id)`: looks up a registered object by identity key.
- `newForDeserialization(context)`: creates a resolver for a data-reading pass.
- `canUseFor(resolverType)`: determines whether the current resolver can be reused for the requested resolver type.

The default resolver is typically `SimpleObjectIdResolver`. It holds mappings in memory for the deserialization pass. Once an ID is bound to an object, binding the same ID to a different object causes a conflict rather than silently replacing it.

You can specify a resolver in the annotation:

~~~java
@JsonIdentityInfo(
        generator = ObjectIdGenerators.PropertyGenerator.class,
        property = "id",
        resolver = SimpleObjectIdResolver.class
)
public class GraphNode {
    // ...
}
~~~

Usually there is no need to declare the default resolver explicitly. The `resolver` attribute is useful when the application has a specialized identity resolution strategy.

## 10. When is a custom resolver needed?

A custom resolver can be useful if object IDs must be looked up from a controlled registry or data store, or if the system needs a custom identity namespace. However, the resolver must adhere to Jackson's deserialization lifecycle and contract.

Skeleton for a local resolver:

~~~java
import com.fasterxml.jackson.annotation.ObjectIdGenerator;
import com.fasterxml.jackson.annotation.ObjectIdResolver;

import java.util.HashMap;
import java.util.Map;

public class ApplicationObjectIdResolver implements ObjectIdResolver {
    private final Map<ObjectIdGenerator.IdKey, Object> items =
            new HashMap<>();

    @Override
    public void bindItem(
            ObjectIdGenerator.IdKey id,
            Object value
    ) {
        Object existing = items.get(id);
        if (existing != null && existing != value) {
            throw new IllegalStateException(
                    "Duplicate object identity: " + id.key
            );
        }
        items.put(id, value);
    }

    @Override
    public Object resolveId(ObjectIdGenerator.IdKey id) {
        return items.get(id);
    }

    @Override
    public ObjectIdResolver newForDeserialization(Object context) {
        return new ApplicationObjectIdResolver();
    }

    @Override
    public boolean canUseFor(ObjectIdResolver resolverType) {
        return resolverType != null
                && resolverType.getClass() == getClass();
    }
}
~~~

This is an illustrative local resolver skeleton, not a global registry. In real applications, adjust signatures to the Jackson version in use and consider thread safety, tenant scope, context lifecycle, and handling of missing IDs. Do not maintain a mutable map shared across multiple deserialization passes without clear synchronization and data isolation design.

A custom resolver should also not silently ignore duplicate IDs. If the same ID is attached to two different objects, determine whether it is a data error or an intentional merging rule. If a merging rule exists, it must be clearly defined and ensure all references point to the same meaningful entity.

## 11. Using JsonIdentityReference(alwaysAsId = true)

`JsonIdentityInfo` lets Jackson write the full object the first time and use the ID on later references. If a property should always emit only the ID, you can use `JsonIdentityReference(alwaysAsId = true)`:

~~~java
public class GraphEnvelope {
    @JsonIdentityReference(alwaysAsId = true)
    private GraphNode selected;

    private List<GraphNode> nodes;

    // getters/setters
}
~~~

When serialized, `selected` can be written as a numeric ID instead of a nested object. The `nodes` list must contain the full objects so consumers can resolve the ID.

Illustrative shape:

~~~json
{
  "selected": 2,
  "nodes": [
    {"id": 1, "name": "A"},
    {"id": 2, "name": "B"}
  ]
}
~~~

If a payload contains only `selected: 2` without an object with ID `2` elsewhere, consumers need a resolver capable of finding that object; otherwise, the reference remains unresolved. `alwaysAsId` does not generate target data on its own.

## 12. Distinguishing object identity from managed/back references

Jackson also has `JsonManagedReference` and `JsonBackReference` for handling certain bidirectional relationships, typically parent/child:

- `JsonManagedReference` marks the direction serialized normally.
- `JsonBackReference` marks the reverse direction, which is omitted from JSON and restored during deserialization.

This approach fits when a relationship has one primary direction and one reverse direction used only for navigating the Java model.

`JsonIdentityInfo` solves a broader problem: representing object identity via IDs so multiple branches can reference the same object and graphs can contain cycles.

| Need | Typically suitable mechanism |
|---|---|
| Parent has a list of children, child has a back reference to parent | Managed/back references |
| Multiple properties point to one shared object | Object identity |
| Cyclic graph needing same-instance preservation after deserialization | Object identity |
| Payload needing explicit ID references to objects | Object identity |

Do not apply both mechanisms onto the same relationship without understanding the order and semantics of each annotation. Choose the representation model fitting your JSON contract.

## 13. Testing duplicate identities and unresolved references

A test suite for object graphs should check both valid cases and data errors:

| Test case | Input | Expected outcome |
|---|---|---|
| T01 — Shared reference | Two properties reference the same ID/object | After deserialization, both properties point to the same instance |
| T02 — Circular reference | A references B, B references A | Graph is read without infinite looping |
| T03 — Forward reference | Referenced ID appears before full object | Reference is wired once the object is registered later |
| T04 — Missing target | Referenced ID appears nowhere | `UnresolvedForwardReference` under strict setting |
| T05 — Tolerant unresolved | `FAIL_ON_UNRESOLVED_OBJECT_IDS` disabled | Unresolved reference handled per tolerant policy, typically null |
| T06 — Duplicate identity | Two different objects share an ID in the same scope | Default resolver reports conflict |
| T07 — Null identity | Object uses property ID but ID lacks valid value | Caught via validation or identity error depending on context |

Example test for unresolved references:

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.deser.UnresolvedForwardReference;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ObjectIdentityTest {
    private final ObjectMapper strictMapper = new ObjectMapper();

    @Test
    void rejectsReferenceWhoseTargetDoesNotExist() {
        String json = """
                {
                  "selected": 99,
                  "nodes": [
                    {"id": 1, "name": "A"}
                  ]
                }
                """;

        assertThrows(
                UnresolvedForwardReference.class,
                () -> strictMapper.readValue(json, GraphEnvelope.class)
        );
    }

    @Test
    void canApplyTolerantPolicyForUnresolvedReference() throws Exception {
        ObjectMapper tolerantMapper = new ObjectMapper()
                .disable(
                        DeserializationFeature.FAIL_ON_UNRESOLVED_OBJECT_IDS
                );

        String json = """
                {
                  "selected": 99,
                  "nodes": [
                    {"id": 1, "name": "A"}
                  ]
                }
                """;

        GraphEnvelope result = tolerantMapper.readValue(
                json,
                GraphEnvelope.class
        );

        assertNull(result.getSelected());
    }
}
~~~

Depending on how the property is declared and the Jackson version, the exception may be wrapped in a mapping error at the call boundary. When testing, verify the root exception type or underlying cause if a framework wraps exceptions.

## 14. Validating IDs before serialization

With property-based IDs, validate uniqueness before producing JSON. A straightforward way is traversing the graph and detecting two distinct instances sharing an ID:

~~~java
Map<Long, GraphNode> byId = new HashMap<>();

for (GraphNode node : allNodes) {
    GraphNode previous = byId.putIfAbsent(node.getId(), node);
    if (previous != null && previous != node) {
        throw new IllegalArgumentException(
                "Duplicate GraphNode id: " + node.getId()
        );
    }
}
~~~

The snippet above assumes `allNodes` is already the list of nodes to validate and IDs are non-null. For graphs that may contain cycles, collecting nodes requires an identity-based set to avoid infinite traversal. You can use `IdentityHashMap` or an identity-based set rather than `equals`, because two nodes may be considered equal by business fields yet still be two distinct instances.

If IDs are auto-generated, ensure the generator does not issue duplicates within the chosen scope. If IDs are database keys, enforce uniqueness at the storage layer and ensure the object graph does not contain conflicting copies of the same key.

## 15. Considerations when processing untrusted data

Object identity affects how Jackson links objects in memory. Input data could intentionally supply:

- Duplicate IDs to trigger conflicts or corrupt relationships.
- References to nonexistent IDs to cause reading failures.
- Graphs with extreme depth or node counts to consume CPU and heap.
- Extensive cross-references making the structure hard to inspect.

To maintain control:

- Enforce body size, nesting depth, and token length limits via appropriate parser configuration.
- Limit node counts and relationship counts permitted by business rules.
- Validate null IDs, duplicate IDs, and missing references at the input boundary.
- Do not disable `FAIL_ON_UNRESOLVED_OBJECT_IDS` merely to avoid errors if relationships are mandatory.
- Do not share a global resolver across requests without tenant isolation, synchronization, and lifecycle management.
- Allow only types and relationships modeled in the contract.

A successfully deserialized payload still needs business validation. Jackson only enforces mapping per configuration; it does not prove the graph is semantically valid or that the sender is authorized to establish those relationships.

## 16. Workflow for diagnosing identity errors

When encountering an error during serialization or deserialization, check step by step:

1. Is the target type annotated with `JsonIdentityInfo`?
2. Does the generator match the ID model? If using `PropertyGenerator`, is the ID property recognized and populated?
3. Are IDs unique within the same generator and scope?
4. Do two reference sites truly point to the same instance, or are they two distinct instances with the same ID?
5. Does the JSON contain an object defining the referenced ID?
6. Does the defining object appear after the reference (forward reference), or is it completely absent?
7. Is `FAIL_ON_UNRESOLVED_OBJECT_IDS` enabled or disabled?
8. Does any custom resolver alter bind/resolve rules or identity scope?
9. Does the relationship truly require object identity, or are managed/back references sufficient?

Keep a minimal JSON fixture reproducing the issue and a dedicated test for each case. This helps separate duplicate IDs from unresolved references, which have different fixes.

## 17. Conclusion

`JsonIdentityInfo` enables Jackson to represent object graphs via IDs: an object is written in full on its first encounter, subsequent references can write only the ID, and on deserialization references are wired back to the same instance. With `PropertyGenerator`, IDs must be stable and unique within the identity scope. Two distinct objects sharing an ID cause a resolver conflict; a reference ID without a matching object produces an unresolved forward reference. `FAIL_ON_UNRESOLVED_OBJECT_IDS` is enabled by default to catch missing references; disabling it can turn unresolved references into null and fits only when business rules allow it. Validate IDs prior to serialization, test shared/circular/forward references, and choose resolvers or managed/back references according to your exact graph structure.