# Copying Trees and Managing Sharing of Mutable Nodes

In Jackson's tree model, JsonNode is the foundational type representing a JSON value. ObjectNode and ArrayNode are mutable containers: applications can add, replace, or remove child nodes after parsing. Therefore, when attaching a node to multiple trees or passing a tree across multiple components, you need to understand the difference between **reference sharing**, **shallow copy**, and **deep copy**.

A Java variable does not hold a copy of an object; it typically holds a reference to that object. If two variables point to the same ObjectNode, changes through one variable are visible through the other. Similarly, if the same child node is attached to two parent objects, both trees can observe changes inside that child node.

Jackson provides deepCopy() to recursively copy a node tree. Using it properly helps create independent snapshots, avoid side effects between processing steps, and reduce risks when sharing data across components.

## 1. Mutable container nodes

In Jackson's tree model, different node types serve different roles:

- JsonNode is the base type for referencing any kind of JSON value.
- ObjectNode represents a JSON object and allows adding, modifying, and removing properties.
- ArrayNode represents a JSON array and allows adding, replacing, and removing elements.
- Value nodes such as TextNode, IntNode, BooleanNode, and NullNode represent scalar values.

For example:

~~~java
ObjectNode profile = mapper.createObjectNode();
profile.put("name", "Linh");
profile.put("active", true);

ObjectNode preferences = profile.putObject("preferences");
preferences.put("theme", "light");

ArrayNode tags = profile.putArray("tags");
tags.add("java");
tags.add("jackson");
~~~

The profile tree can continue to be edited:

~~~java
profile.put("active", false);
preferences.put("theme", "dark");
tags.add("serialization");
~~~

ObjectNode and ArrayNode hold mutable state in memory. When multiple variables reference the same container, they all observe the current state of that container.

Standard scalar nodes such as TextNode, IntNode, BooleanNode, and NullNode are designed to be immutable. Sharing these value nodes is generally safe. The primary concern is container nodes and wrappers that might hold mutable Java objects.

## 2. References in Java: two variables can point to the same node

Consider an example:

~~~java
ObjectNode original = mapper.createObjectNode();
original.put("status", "new");

ObjectNode alias = original;
alias.put("status", "changed");
~~~

The assignment `alias = original` does not create a new object. Both variables point to the same ObjectNode.

~~~text
original ─────┐
              ├────> ObjectNode { status: "changed" }
alias ────────┘
~~~

Therefore, when calling `alias.put()`, the data is modified directly in the object that `original` also references.

You can verify with:

~~~java
System.out.println(original.path("status").asText()); // changed
System.out.println(alias.path("status").asText());    // changed
System.out.println(original == alias);                // true
~~~

This is aliasing: multiple references accessing the same object. Aliasing is not always bad. It avoids unnecessary data copying and allows multiple components to read the same structure. Problems arise when one side modifies a node while another side assumes its data is independent.

If you need an independent copy of the data, create a copy rather than simply assigning a variable.

## 3. Attaching a child node to multiple objects also creates reference sharing

Assigning two variables is not the only way to create aliases. Jackson node-attaching APIs such as ObjectNode.set() also store the passed node directly in the target tree.

For example:

~~~java
ObjectNode sharedSettings = mapper.createObjectNode();
sharedSettings.put("theme", "light");

ObjectNode userView = mapper.createObjectNode();
userView.set("settings", sharedSettings);

ObjectNode adminView = mapper.createObjectNode();
adminView.set("settings", sharedSettings);
~~~

Both userView and adminView reference the same sharedSettings:

~~~text
userView ── settings ──┐
                       ├──> ObjectNode { theme: "light" }
adminView ─ settings ──┘
~~~

If the child node is modified through one branch:

~~~java
((ObjectNode) userView.path("settings")).put("theme", "dark");
~~~

then reading through the other branch also sees the value dark:

~~~java
String theme = adminView.path("settings").path("theme").asText();
// dark
~~~

This happens because `set()` does not automatically deep copy the child node. It attaches the node reference to the parent object.

Similarly, when adding a node to an ArrayNode:

~~~java
ObjectNode item = mapper.createObjectNode();
item.put("sku", "BOOK-01");

ArrayNode firstList = mapper.createArrayNode();
firstList.add(item);

ArrayNode secondList = mapper.createArrayNode();
secondList.add(item);
~~~

Both arrays contain the same ObjectNode. Modifying `item` through one array will be visible through the other array.

If you want two independent branches, deep copy the child node before attaching:

~~~java
userView.set("settings", sharedSettings.deepCopy());
adminView.set("settings", sharedSettings.deepCopy());
~~~

Or create two copies from the source node at the time of use. The choice depends on whether the branches are actually supposed to share updates.

## 4. How do shallow copy and deep copy differ?

A shallow copy creates a new container, but child nodes can still be shared. A deep copy recursively copies child containers so structural changes in one tree do not affect the other.

Suppose the source tree is:

~~~json
{
  "name": "Linh",
  "settings": {
    "theme": "light",
    "notifications": {
      "email": true
    }
  }
}
~~~

A shallow copy at the root level can create a new ObjectNode while reusing the `settings` and `notifications` nodes:

~~~text
source ObjectNode
  |
  +-- name: TextNode
  |
  +-- settings: ObjectNode ── notifications: ObjectNode
              ^
              |
shallow ObjectNode
~~~

The two roots are different, but the `settings` node inside is still one shared object.

With a deep copy:

~~~text
source ObjectNode
  |
  +-- settings: ObjectNode ── notifications: ObjectNode

deep copy ObjectNode
  |
  +-- settings: ObjectNode ── notifications: ObjectNode
~~~

Each mutable container is copied separately. Immutable standard scalar values can be reused.

Comparison table:

| Characteristic | Shallow copy | Deep copy |
|---|---|---|
| Root container | New | New |
| Nested container nodes | May share references | Copied recursively |
| Mutating child node | May affect source tree | Does not affect corresponding container in source tree |
| Memory/time cost | Lower | Higher, proportional to tree size |
| Purpose | Create a new view or container while intentionally sharing contents | Create an independent snapshot for separate editing |

Shallow copy is not necessarily a bug. It is suitable when you only want a new container while still sharing certain child nodes. However, if the goal is complete independence, shallow copy does not satisfy the requirement.

## 5. Using JsonNode.deepCopy() for deep copying

JsonNode provides the `deepCopy()` method to create a copy of the node and its mutable child containers.

For example:

~~~java
ObjectNode original = mapper.createObjectNode();

ObjectNode settings = original.putObject("settings");
settings.put("theme", "light");

ObjectNode notifications = settings.putObject("notifications");
notifications.put("email", true);

ObjectNode copy = original.deepCopy();
~~~

Then modify the copy:

~~~java
((ObjectNode) copy.path("settings")).put("theme", "dark");

((ObjectNode) copy.path("settings").path("notifications"))
    .put("email", false);
~~~

The source tree still retains its original data:

~~~java
String originalTheme =
    original.path("settings").path("theme").asText();

boolean originalEmail =
    original.path("settings").path("notifications").path("email").asBoolean();

// originalTheme = "light"
// originalEmail = true
~~~

You can use `deepCopy()` with a `JsonNode`-typed variable:

~~~java
JsonNode source = mapper.readTree(json);
JsonNode snapshot = source.deepCopy();
~~~

If you know the root is an ObjectNode or ArrayNode, you can preserve the specific type:

~~~java
ObjectNode objectCopy = sourceObject.deepCopy();
ArrayNode arrayCopy = sourceArray.deepCopy();
~~~

The method returns the matching node type thanks to the API's generic return type. When the source variable only has type JsonNode, using JsonNode for the copy is clean and avoids unnecessary casts.

`deepCopy()` is the standard way to copy a Jackson tree. There is no need to recursively traverse every object and array yourself just to create an independent copy.

## 6. Demonstrating the difference between shallow copy and deep copy

You can build a shallow copy of an ObjectNode manually by creating a new object and reattaching child nodes:

~~~java
ObjectNode shallowCopy(ObjectNode source, ObjectMapper mapper) {
    ObjectNode copy = mapper.createObjectNode();

    source.fields().forEachRemaining(entry ->
        copy.set(entry.getKey(), entry.getValue())
    );

    return copy;
}
~~~

In this example, a new root is created, but `entry.getValue()` is a child node reference from `source`. Nested containers can therefore still be shared.

Compare with deep copy:

~~~java
ObjectNode deep = source.deepCopy();
~~~

Complete example:

~~~java
ObjectNode source = mapper.createObjectNode();
source.putObject("settings").put("theme", "light");

ObjectNode shallow = shallowCopy(source, mapper);
ObjectNode deep = source.deepCopy();

((ObjectNode) shallow.path("settings")).put("theme", "dark");

String sourceTheme =
    source.path("settings").path("theme").asText();

String deepTheme =
    deep.path("settings").path("theme").asText();

// sourceTheme = "dark"
// deepTheme = "light"
~~~

The result shows that the shallow copy has its own root, while the `settings` node is shared. Deep copy keeps the child structure independent.

Note: shallow copy here is a custom example built by reattaching child nodes. Do not assume all copy APIs or collection operations share the same semantics. Check the contract of each specific method; for Jackson's tree model, `deepCopy()` is the explicit choice when recursive copying is needed.

## 7. Copying ArrayNode and nested elements

An ArrayNode can also contain ObjectNodes, ArrayNodes, or value nodes. Creating a new array and re-adding existing elements still creates reference sharing:

~~~java
ArrayNode source = mapper.createArrayNode();

ObjectNode first = source.addObject();
first.put("sku", "BOOK-01");
first.put("quantity", 2);

ArrayNode shallow = mapper.createArrayNode();

for (JsonNode element : source) {
    shallow.add(element);
}
~~~

The root array `shallow` is a new object, but element `first` is reused.

Mutating the element through `shallow`:

~~~java
((ObjectNode) shallow.get(0)).put("quantity", 9);
~~~

causes `source` to see quantity equal to 9.

To create a deep copy:

~~~java
ArrayNode deep = source.deepCopy();
~~~

Or if you only need to copy a single element:

~~~java
JsonNode copiedItem = source.get(0).deepCopy();
~~~

When adding an element to another array:

~~~java
ArrayNode independent = mapper.createArrayNode();
independent.add(source.get(0).deepCopy());
~~~

This keeps the child structure independent.

For arrays containing immutable scalar nodes, sharing value elements normally produces no side effects because those nodes are not mutated. However, if the array contains child objects or arrays, deep copying is needed when isolation is required.

## 8. setAll() is not a deep copy

ObjectNode provides `setAll()` methods to copy properties from another object into the target object:

~~~java
ObjectNode source = mapper.createObjectNode();
source.putObject("preferences").put("theme", "light");

ObjectNode target = mapper.createObjectNode();
target.setAll(source);
~~~

`setAll()` is useful when you want to merge properties into another object. However, it should not be treated as a deep copy operation. Child nodes attached to `target` may still be the same references as child nodes in `source`.

Similarly, manually re-adding each element of an ArrayNode with `add(node)` passes the existing node references.

If you want to create an independent object, use:

~~~java
ObjectNode target = source.deepCopy();
~~~

If you want to merge properties while keeping subtrees isolated, you can deep copy first:

~~~java
ObjectNode target = mapper.createObjectNode();
ObjectNode copiedFields = source.deepCopy();

target.setAll(copiedFields);
~~~

Or copy each child node when attaching. The goal is to ensure no mutable container in the target tree is shared with the source tree.

## 9. deepCopy() and immutable value nodes

A JSON tree contains both containers and value nodes. During deep copy:

- ObjectNode is created as a new object.
- ArrayNode is created as a new array.
- Child containers are copied recursively.
- Standard immutable value nodes such as TextNode, IntNode, BooleanNode, and NullNode may be reused.

Reusing scalar nodes is safe because their content cannot be modified through standard APIs.

However, a tree model can contain special nodes such as POJONode, custom nodes, or wrappers holding a Java object. If the wrapped object is mutable, `deepCopy()` on the Jackson tree should not be assumed to deep-clone arbitrary Java objects wrapped inside.

For example, if a POJONode holds an ArrayList, copying the tree should not be viewed as a mechanism for cloning that ArrayList. Define an explicit copying strategy for wrapped Java objects or avoid putting mutable objects into the tree if independent snapshots are needed.

In other words, `deepCopy()` guarantees copying the node structure according to Jackson's node contract. It does not replace a general-purpose deep-cloning library for arbitrary Java objects living outside the tree model.

## 10. equals() and == when verifying copies

After copying, two trees may have identical content while being two distinct objects.

- `==` checks whether two variables reference the same object.
- `equals()` on standard Jackson nodes compares JSON structure and values.

For example:

~~~java
ObjectNode original = mapper.createObjectNode();
original.putObject("settings").put("theme", "light");

ObjectNode copy = original.deepCopy();

boolean sameReference = original == copy;
boolean sameContent = original.equals(copy);

// sameReference = false
// sameContent = true
~~~

After modifying the copy:

~~~java
copy.path("settings"); // this node still belongs to the copy
((ObjectNode) copy.path("settings")).put("theme", "dark");

boolean stillEqual = original.equals(copy); // false
~~~

In tests, verify both content and independence:

~~~java
assertEquals(original, copy);       // Initial content is equal.
assertNotSame(original, copy);       // Roots do not share the same reference.
assertNotSame(
    original.get("settings"),
    copy.get("settings")
);                                  // Child containers are independent.
~~~

Do not use `==` to check whether two JSON trees have the same data. Conversely, using `equals()` alone does not prove they are reference-independent. Each check answers a different question.

For immutable scalar nodes, two copies may share the same instance. Therefore, do not require every child node, including TextNode or IntNode, to have a distinct reference after `deepCopy()`. Focus checks on mutable containers when proving independent mutability.

## 11. Using deep copy to create snapshots before transforming

A common scenario is receiving an original JSON document and then producing multiple different output versions.

For example, a system needs an internal payload retaining all data and a public payload with private information stripped:

~~~java
ObjectNode original = (ObjectNode) mapper.readTree(json);

ObjectNode internalPayload = original.deepCopy();

ObjectNode publicPayload = original.deepCopy();
publicPayload.remove("internalNote");
publicPayload.remove("accessToken");
~~~

The two payloads can be transformed independently. Without deep copy, calling `remove()` on one branch could mutate the original object or the other branch if they shared a root.

Another example is adding processing metadata without modifying source data:

~~~java
ObjectNode outgoing = incoming.deepCopy();

outgoing.put("processed", true);
outgoing.put("processedAt", Instant.now().toString());
~~~

`incoming` remains unchanged, while `outgoing` contains the added information.

Snapshots are useful when:

- One payload must be sent to multiple systems with different structures.
- The original must be kept for auditing or comparison.
- A pipeline has multiple independent transformation steps.
- Rollback or before/after comparison is needed.
- Tests require baseline data not to be altered across cases.

If no tree modification is needed, sharing a single node for reading may suffice. Deep copies should be created when ownership boundaries or independent mutations are needed, avoiding copying everything out of habit.

## 12. Copying at boundaries between components

When passing a JsonNode across multiple services, establish who owns the right to mutate the node.

Common patterns:

**Single owner, others read-only.** The component creating the tree retains write ownership; other components receive references for reading only by convention. This saves memory, though the convention must be respected.

**Each component has its own copy.** A component receiving data makes a deep copy before modifying. This makes ownership clear and reduces side effects, at the cost of extra memory and time.

**Ownership transfer.** One component builds a tree and passes it to the next component; the previous component stops using or mutating the tree. This is an architectural convention; Java does not enforce ownership transfer automatically.

Boundaries can be illustrated as:

~~~text
HTTP payload
    |
    v
Parser creates source tree
    |
    +---------------------+
    |                     |
    v                     v
Deep copy             Read-only view
    |                     |
    v                     v
Transformer A         Validator B
    |
    v
Output tree
~~~

If Validator B only reads, it does not need its own copy. If Validator B might mutate nodes or call uncontrolled code, consider copying before handing over.

An API accepting JsonNode should document whether the node is allowed to be mutated. Because Java has no dedicated read-only JsonNode type, this is usually a convention at the interface, documentation, and test levels.

## 13. Sharing JsonNode across multiple threads

ObjectMapper can be shared across multiple threads once configuration is complete. That does not mean any ObjectNode or ArrayNode is safe when multiple threads mutate it concurrently.

Dangerous example:

~~~java
ObjectNode shared = mapper.createObjectNode();
shared.put("status", "new");

executor.submit(() -> shared.put("status", "worker-a"));
executor.submit(() -> shared.put("status", "worker-b"));
~~~

Two threads write concurrently to a mutable container. The outcome depends on execution order and cannot be considered a synchronized update workflow.

If each thread needs a data copy to transform, create a deep copy before submitting work:

~~~java
ObjectNode taskAInput = shared.deepCopy();
ObjectNode taskBInput = shared.deepCopy();

executor.submit(() -> process(taskAInput));
executor.submit(() -> process(taskBInput));
~~~

Each task has its own tree. Modifications in `taskAInput` do not affect `taskBInput` or `shared`.

If multiple threads only read the same tree and no thread mutates it, sharing is usually simpler. Ensure the tree is completely constructed before publishing to other threads and no mutation occurs during reads.

If a JSON tree must be cached, you can store a snapshot that is never mutated by convention. When a request needs to transform cached data, create a deep copy from the snapshot and edit the private copy. Never let one request mutate data that another request is reading.

## 14. Cost of deep copy and reasonable usage

Deep copy traverses the tree structure and allocates new containers for mutable nodes. Therefore, time and memory grow with tree size and container count.

If a tree has deep nesting or hundreds of thousands of elements, copying repeatedly at every step can create memory and garbage collection pressure.

Ways to reduce cost:

- Only deep copy when independent mutation is required.
- If only reading is required, pass the node under a read-only convention.
- If only a small portion changes, consider creating a new object containing just the needed portion instead of cloning the entire document.
- If the payload is very large and needs sequential processing, consider the Streaming API instead of holding the full tree.
- Avoid repeatedly deep copying the same subtree within a pipeline when a single copy suffices for the entire processing branch.
- Create snapshots at clear ownership boundaries rather than copying arbitrarily in every helper method.

Example keeping only a portion of metadata:

~~~java
ObjectNode result = mapper.createObjectNode();
result.put("orderId", source.path("orderId").asText());

JsonNode metadata = source.get("metadata");

if (metadata != null) {
    result.set("metadata", metadata.deepCopy());
}
~~~

Here, the application builds a new output and copies only the `metadata` subtree. Other fields are omitted because they do not belong to the required output.

If you need to keep the entire tree and modify multiple places, `deepCopy()` at the root is usually simpler and less error-prone than manually copying individual branches.

## 15. Limitations to keep in mind when using deepCopy()

`deepCopy()` solves structural node separation, but does not take over other responsibilities:

- Does not validate JSON against a schema.
- Does not check business values.
- Does not strip sensitive data.
- Does not guarantee arbitrary Java objects inside a POJONode are cloned.
- Does not make the tree immutable.
- Does not automatically synchronize access across threads.
- Does not copy external resources that a custom node might reference.

After deep copying, the copy is still a mutable ObjectNode or ArrayNode. If the copy is handed to multiple components that mutate it, aliasing can reappear inside the copy itself.

Therefore, deep copy is a tool for establishing a new ownership boundary at a point in time. It is not an automatic mechanism protecting a tree from all future mutations.

## 16. Testing independence with JUnit

A test should prove that the root and child containers are copied, and then confirm that mutations do not propagate back to the source.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.junit.jupiter.api.Test;

class JsonNodeCopyTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void deepCopySeparatesNestedMutableNodes() {
        ObjectNode original = mapper.createObjectNode();
        original.putObject("settings").put("theme", "light");

        ObjectNode copy = original.deepCopy();

        assertNotSame(original, copy);
        assertNotSame(original.get("settings"), copy.get("settings"));
        assertEquals(original, copy);

        ((ObjectNode) copy.get("settings")).put("theme", "dark");

        assertEquals(
            "light",
            original.path("settings").path("theme").asText()
        );
        assertEquals(
            "dark",
            copy.path("settings").path("theme").asText()
        );
    }

    @Test
    void attachingSameChildSharesMutableReference() {
        ObjectNode child = mapper.createObjectNode();
        child.put("theme", "light");

        ObjectNode first = mapper.createObjectNode();
        ObjectNode second = mapper.createObjectNode();

        first.set("settings", child);
        second.set("settings", child);

        ((ObjectNode) first.get("settings")).put("theme", "dark");

        assertEquals("dark", second.path("settings").path("theme").asText());
    }
}
~~~

The first test checks that the two trees initially have equal content while their roots and child containers do not share references. After mutation, the values in the two trees differ.

The second test confirms reference-sharing behavior when the same child node is attached to two parent objects. This is an important check to prevent mistakenly assuming `set()` automatically creates a copy.

Similar tests can be added for ArrayNode, nested arrays, and snapshots before running different transformers. For POJONode or custom nodes, test the copying strategy for the wrapped Java object separately.

## 17. Practical rules when working with JSON trees

When receiving a JsonNode, determine:

1. Which component owns the node and has permission to modify it?
2. Are other components read-only, or can they also mutate?
3. Is the node attached to multiple objects or arrays?
4. Do we need to preserve a snapshot of the original data?
5. Are there mutable Java objects wrapped in special nodes?
6. Is the tree small enough to deep copy in full, or should only a subtree be copied?

Easy-to-apply rules:

- Use variable assignment when you intend to share the same object and accept shared mutations.
- Use `set()`, `add()`, or `setAll()` when attaching existing nodes and accepting shared references.
- Use `deepCopy()` when you need an independent tree for editing.
- Use `equals()` to compare content and `==` or `assertNotSame` to check identity.
- Do not mutate a tree while other threads are reading it.
- Create a snapshot before passing a node to code that might modify data.
- Do not treat `deepCopy()` as a deep-cloning mechanism for arbitrary Java objects wrapped in the tree.

## Conclusion

ObjectNode and ArrayNode are mutable containers. Assigning variables, calling `set()`, `add()`, or merging properties can cause multiple trees to reference the same child node. When one branch mutates that node, other branches can observe the change.

Use `JsonNode.deepCopy()` to create a recursive copy of a tree when a snapshot or independent transformation is needed. Understand that shallow copy only creates a new container while subtrees may be shared; standard immutable scalar nodes can be reused, whereas wrappers holding mutable Java objects require their own strategy. Clearly defining ownership, avoiding concurrent mutations, and testing both content and identity will keep tree model management safe and predictable.
