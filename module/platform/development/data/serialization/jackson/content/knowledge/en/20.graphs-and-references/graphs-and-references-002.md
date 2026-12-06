# Detecting Infinite Recursion When Serializing Bidirectional Relationships

In Java, an object can reference another object, and that object can reference back to the original object. This relationship is very common in parent-child models, category-product models, department-employee models, or JPA entity relationships. However, JSON is a nested structure of objects, arrays, and values; it cannot inherently represent a circular object reference in the way the Java heap holds it.

When Jackson serializes a cyclic object graph without a reference-handling mechanism, the library may follow getters in an infinite loop: A contains B, B contains A, and A contains B again. The result is typically a recursion error, such as `JsonMappingException` with an infinite recursion message or `StackOverflowError` with a stack trace repeating serializer frames.

To handle this properly, you must first identify cyclic object graphs and determine how the API actually intends to represent that relationship. Jackson provides `@JsonManagedReference`/`@JsonBackReference` and `@JsonIdentityInfo`; you can also omit one reference direction using `@JsonIgnore`. For public APIs, DTOs designed around response requirements are usually the clearest way to control the contract.

## 1. Why do bidirectional relationships cause recursion?

Suppose a category has many products. Each product also holds a reference to the category containing it:

```java
public class Category {
    private Long id;
    private String name;
    private List<Product> products;
}

public class Product {
    private Long id;
    private String name;
    private Category category;
}
```

Relationship in memory:

```text
Category
   |
   | products
   v
 Product A ------------------+
   |                         |
   | category                |
   +-------------------------+
```

When serializing `Category`, Jackson reads `products` and serializes each `Product`. Upon reaching `Product.category`, Jackson encounters the original `Category` again. Jackson reads `Category.products` again, then `Product.category`, and so on.

The call flow can loop as follows:

```text
serialize(Category)
  -> serialize(Category.products)
      -> serialize(Product)
          -> serialize(Product.category)
              -> serialize(Category.products)
                  -> serialize(Product)
                      -> ...
```

This is not a JSON syntax error in input data. It is an issue arising when converting a cyclic object graph into a nested JSON representation without reference rules.

## 2. Distinguishing true cycles from shared references

Not every object referenced from multiple places creates infinite recursion.

### 2.1. Cycle

A cycle occurs when following references leads back to an already-visited object:

```text
A -> B -> A
```

Or longer:

```text
Order -> Customer -> Account -> Order
```

When the serializer continues following every reference, it may never exit the cycle.

### 2.2. Shared reference without a cycle

For example, two orders reference the same customer, but the customer does not reference back to the orders:

```text
Order A ----+
            +----> Customer
Order B ----+
```

This is a shared object (shared reference), but there is no path back to `Order A` or `Order B`. The default serializer may write the customer content twice across both branches. That can enlarge the JSON, but it does not necessarily cause infinite recursion.

### 2.3. Direct self-reference

An object can reference itself:

```java
Node node = new Node();
node.setNext(node);
```

This is a cycle of length one. It also needs to be handled, though some Jackson configurations have a dedicated feature for direct self-references. Do not confuse direct self-reference detection with the ability to handle arbitrary multi-object cycles.

## 3. Identifying errors in stack traces

When an endpoint throws an error during serialization, look for the cause in the response-writing phase, not just in the controller or repository.

Common symptoms:

- `Infinite recursion (StackOverflowError)` message inside `JsonMappingException`.
- `StackOverflowError` with many repeating frames between serializers of the two related types.
- A reference path in the exception repeating a property chain, for example `Category["products"] -> Product["category"] -> Category["products"]`.
- The error only appears when serializing an entity with bidirectional relationships; simple DTOs or objects without back references work normally.
- The error appears after adding a getter or changing a fetch graph, even if the controller barely changed.

An illustrative reference path:

```text
Category["products"]
  -> Product["category"]
      -> Category["products"]
          -> Product["category"]
              -> ...
```

Class and property names in the stack trace help pinpoint the reference pair. Check fields, getters, record accessors, or annotations that Jackson inspects. A relationship might not be obvious from fields if a getter returns a parent object or child collection.

Do not simply increase the JVM stack size or catch `StackOverflowError` and return empty JSON. That does not resolve the cycle in the model and can make responses inconsistent.

## 4. Minimal example reproducing the issue

```java
public class Department {
    private String name;
    private List<Employee> employees = new ArrayList<>();

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public List<Employee> getEmployees() {
        return employees;
    }
}

public class Employee {
    private String name;
    private Department department;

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
```

Create a bidirectional graph:

```java
Department department = new Department();
department.setName("Engineering");

Employee employee = new Employee();
employee.setName("Lan");
employee.setDepartment(department);

department.getEmployees().add(employee);
```

Attempt to serialize:

```java
ObjectMapper mapper = new ObjectMapper();
String json = mapper.writeValueAsString(department);
```

Jackson starts at `department`, goes down into `employees`, and from `employee` returns to `department`. Without appropriate annotations or an identity mechanism, graph traversal will loop.

Note: `toString()` generated by Lombok `@Data` or IDE-generated methods can also recurse when logging an object graph. That is a separate issue with calling `toString()`, not Jackson serialization, even though both stem from bidirectional relationships. If the stack trace is inside `toString`, check Lombok `@ToString.Exclude` or design a concise `toString()` manually; do not treat it as an `ObjectMapper` bug.

## 5. Approach 1: Using @JsonManagedReference and @JsonBackReference

Jackson provides a pair of annotations to describe the two sides of a parent-child relationship:

- `@JsonManagedReference`: marks the primary side that is serialized normally, typically the child collection in the parent object.
- `@JsonBackReference`: marks the reverse side; this side is omitted during serialization to avoid returning to the parent object.

Example:

```java
import com.fasterxml.jackson.annotation.JsonBackReference;
import com.fasterxml.jackson.annotation.JsonManagedReference;
import java.util.ArrayList;
import java.util.List;

public class Department {
    private String name;

    @JsonManagedReference
    private List<Employee> employees = new ArrayList<>();

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public List<Employee> getEmployees() {
        return employees;
    }
}

public class Employee {
    private String name;

    @JsonBackReference
    private Department department;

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
```

Serializing `Department` produces JSON like:

```json
{
  "name": "Engineering",
  "employees": [
    {
      "name": "Lan"
    }
  ]
}
```

`Employee.department` is not written to JSON, so the serializer does not loop back to `Department`.

### 5.1. Role during deserialization

These two annotations also support restoring the reverse relationship when reading JSON. When Jackson deserializes `Department` along with its `employees` list, the managed side is read; Jackson can assign the parent reference back into each employee's back-reference-annotated property.

Example:

```java
Department restored = mapper.readValue(json, Department.class);
Employee first = restored.getEmployees().get(0);

assertSame(restored, first.getDepartment());
```

The parent-child relationship in memory is restored even though the JSON contains no `department` field inside each employee.

### 5.2. Naming multiple relationship pairs

By default, both annotations use the reference name `defaultReference`. If a class has multiple bidirectional relationships, give each pair a distinct name:

```java
public class School {
    @JsonManagedReference("school-classes")
    private List<SchoolClass> classes;

    @JsonManagedReference("school-events")
    private List<SchoolEvent> events;
}

public class SchoolClass {
    @JsonBackReference("school-classes")
    private School school;
}

public class SchoolEvent {
    @JsonBackReference("school-events")
    private School school;
}
```

The name on `@JsonManagedReference` must match the name on the corresponding `@JsonBackReference`. Naming lets Jackson know which reference to restore for which property.

### 5.3. Limitations of managed/back references

- This approach fits relationships with one clear primary direction and one reverse direction.
- The back-reference property must be a single reference to the parent object; do not use a collection, map, or array as a back reference.
- JSON does not show the reverse link on the child side when serialized.
- If consumers need to traverse from child to parent in JSON, this approach does not preserve full graph topology.
- With multiple relationship pairs, you must assign distinct reference names and match them accurately.
- Immutable classes, complex constructors, or models without setters may require custom deserialization design; do not assume every object type automatically restores back references like a simple JavaBean.

Choose this approach when the JSON contract is naturally a parent tree containing a list of children, while the back reference only needs to exist in the Java object graph after deserialization.

## 6. Approach 2: Using @JsonIdentityInfo to represent objects by ID

If JSON needs to preserve links between objects, you can use object identity instead of removing the back reference. `@JsonIdentityInfo` tells Jackson how to assign an ID to each object and refer back to it by ID when encountered again.

Example using the `id` property as the object ID:

```java
import com.fasterxml.jackson.annotation.JsonIdentityInfo;
import com.fasterxml.jackson.annotation.ObjectIdGenerators;

@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id"
)
public class Department {
    private Long id;
    private String name;
    private List<Employee> employees = new ArrayList<>();

    // Getters and setters.
}

@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id"
)
public class Employee {
    private Long id;
    private String name;
    private Department department;

    // Getters and setters.
}
```

When serializing an object for the first time, Jackson writes the full object along with its ID. When encountering the exact same object again through another reference, Jackson can write the ID instead of serializing the entire object again.

Illustrative JSON might look like:

```json
{
  "id": 10,
  "name": "Engineering",
  "employees": [
    {
      "id": 101,
      "name": "Lan",
      "department": 10
    }
  ]
}
```

Here, `department: 10` is a reference to the previously written `Department` object rather than expanding the department again.

### 6.1. Requirements for object IDs

When using `PropertyGenerator`, the property chosen as the ID must exist and have a valid value during serialization. The ID must be unique within the object type's identity scope. If multiple objects of the same type have null or duplicate IDs, referencing may be incorrect or Jackson may fail to establish identity as intended.

For example, if each object type has its own `id`, you can use the default or class scope to distinguish types. If IDs have special scoping, you need to understand Jackson's `scope` and resolver options.

If an object does not yet have an ID property, you can use a sequential generator:

```java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.IntSequenceGenerator.class,
    property = "@objectId"
)
public class GraphNode {
    private String name;
    private GraphNode next;

    // Getters and setters.
}
```

A sequential generator is suitable when identity is only needed within the current serialized document. If JSON is stored long-term or sent to clients for later reference, a stable business ID is usually easier to understand and handle than an ID generated per serialization pass.

### 6.2. Always writing references as IDs

`@JsonIdentityReference(alwaysAsId = true)` can require a property to be represented by an ID instead of the full object:

```java
@JsonIdentityReference(alwaysAsId = true)
private Department department;
```

This can produce more compact JSON, but consumers need to know how to look up the ID and resolve the reference. If an ID is emitted before the full object appears, or the object is absent from the document, deserialization may need to handle unresolved references. Test ID ordering and scope against your contract.

### 6.3. When should you use object identity?

Suitable when:

- Consumers need to preserve relationships between objects and do not want to drop the back reference.
- JSON represents a graph with multiple shared references.
- Objects have stable, unique IDs that can be referenced.
- Consumers understand ID-based reference formatting and can reconstruct the graph.

Do not choose it merely to avoid stack overflow errors without considering the contract. JSON containing ID references is no longer a completely self-describing object tree; consumers must understand identity semantics.

## 7. Approach 3: Using @JsonIgnore to omit one side of a reference

If the API only needs one direction of a relationship, you can omit the reverse property:

```java
import com.fasterxml.jackson.annotation.JsonIgnore;

public class Employee {
    private String name;

    @JsonIgnore
    private Department department;

    // Getters and setters.
}
```

When serializing `Department`, the employee is written while `department` is ignored. This is a simple approach when back references are not needed in JSON.

However, `@JsonIgnore` typically excludes the property from both serialization and deserialization. If you want to omit the property from output JSON while still allowing it to accept values when reading JSON, you can use an access mode or `@JsonIgnoreProperties` with `allowSetters` depending on the contract.

Example:

```java
@JsonIgnoreProperties(value = "department", allowSetters = true)
public class Employee {
    private String name;
    private Department department;
}
```

`allowSetters = true` allows the setter to be used during deserialization for a property ignored during serialization. Test with your actual accessor configuration, especially when other annotations exist on fields/getters.

`@JsonIgnore` is a quick option, though it can lose information on round-trips. If you need to restore the parent-child relationship in the object graph after deserialization, `@JsonManagedReference`/`@JsonBackReference` usually express the intent better.

## 8. Approach 4: Using DTOs to shape cycle-free responses

For public APIs, you should generally avoid serializing entities with bidirectional relationships directly. Instead, create DTOs representing the exact data the endpoint needs to return.

Example response for a category:

```java
public record CategoryResponse(
    Long id,
    String name,
    List<ProductSummary> products
) {
}

public record ProductSummary(
    Long id,
    String name
) {
}
```

Mapper converting entity to DTO:

```java
public CategoryResponse toResponse(Category category) {
    List<ProductSummary> products = category.getProducts().stream()
        .map(product -> new ProductSummary(
            product.getId(),
            product.getName()
        ))
        .toList();

    return new CategoryResponse(
        category.getId(),
        category.getName(),
        products
    );
}
```

Output JSON:

```json
{
  "id": 10,
  "name": "Books",
  "products": [
    {"id": 101, "name": "Java Basics"},
    {"id": 102, "name": "Jackson Guide"}
  ]
}
```

`ProductSummary` does not contain `Category`, so it cannot loop back to the parent. The response is a finite tree matching the endpoint's exact needs.

If an endpoint needs details of a single product, you can define `ProductResponse` with `categoryId` or `CategorySummary` instead of embedding the entire `Category` along with its product list. This prevents responses from bloating through nested relationships.

### 8.1. DTOs give more control beyond avoiding loops

- Include only fields permitted to be public in the response.
- Avoid accidentally returning password hashes, tokens, internal state, or audit metadata.
- Prevent JSON from coupling directly to the database schema.
- Limit depth and element counts in collections.
- Simplify API versioning and contract testing.
- Choose different projections for list, detail, admin, and public endpoints.

Therefore, DTOs are usually the best choice when the response is an API contract rather than a mirror of the entire object graph.

## 9. Comparing the approaches

| Approach | JSON shape | Keeps back reference? | Suitable when |
|---|---|---|---|
| `@JsonManagedReference` / `@JsonBackReference` | Serializes managed side only; back side is ignored | Can restore on deserialization | Parent-child relationship with one primary direction |
| `@JsonIdentityInfo` | Full object first time, ID on subsequent references | Yes, by identity | Consumers need to preserve graph/shared references |
| `@JsonIgnore` | Omits annotated property | Usually not via the ignored property | That side of the reference is unnecessary |
| Dedicated DTO | Includes only designed fields | Preserves only explicitly modeled links | Public APIs, stable and safe responses |
| Custom serializer | Application-defined | Depends on serializer logic | Special structures hard to express cleanly with annotations |

No annotation automatically determines the right API structure. Choose based on how consumers need to read data and how the application needs to reconstruct the object graph.

## 10. Bidirectional relationships in JPA/Hibernate

Bidirectional relationships are very common in JPA entities:

```java
@Entity
public class Category {
    @Id
    private Long id;

    @OneToMany(mappedBy = "category")
    private List<Product> products = new ArrayList<>();
}

@Entity
public class Product {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Category category;
}
```

In this relationship:

- `Category.products` is the inverse side of the `OneToMany` relationship.
- `Product.category` is the owning side typically holding the foreign key.
- Both sides in Java must be kept synchronized when adding/removing elements.
- Jackson can see both sides when serializing and enter a cycle.

### 10.1. Synchronizing both sides in the domain model

You can create helpers to keep the relationship consistent:

```java
public void addProduct(Product product) {
    products.add(product);
    product.setCategory(this);
}

public void removeProduct(Product product) {
    products.remove(product);
    product.setCategory(null);
}
```

This is a consistency rule for object graphs and persistence relationships. It does not solve serialization by itself; Jackson still needs a graph representation policy.

### 10.2. Lazy loading and extra queries during serialization

When Jackson calls a getter on a lazy collection or association, Hibernate may load data from the database. Serializing entities can therefore:

- Trigger unexpected additional queries.
- Cause N+1 queries when serializing a list of entities.
- Throw `LazyInitializationException` if the session is closed.
- Pull in a much larger graph than the response needs.
- Enter cycles between entities.

A Jackson module for Hibernate can help handle proxies/lazy associations according to the corresponding version's configuration. However, that module does not replace response design and does not automatically resolve all bidirectional cycles. Control your fetch plan and convert entities to DTOs within the appropriate transaction/use case.

## 11. Be careful with Lombok and custom getters

Jackson typically introspects getters, setters, and fields based on configuration. A getter can return a back reference even if the field is not directly serialized:

```java
public Department getDepartment() {
    return department;
}
```

Thus, inspect the stack trace by the properties Jackson reads, not just field annotations.

Lombok `@Data` generates getters/setters as well as `equals`, `hashCode`, and `toString`. On entities with bidirectional relationships, auto-generated `toString()` or `equals()` can also recurse or trigger lazy loading. Restrict which fields participate in `toString`, `equals`, and `hashCode`:

```java
@ToString.Exclude
@EqualsAndHashCode.Exclude
private Category category;
```

These Lombok annotations govern Lombok-generated methods, not Jackson annotations. If the error occurs in the serializer, use appropriate Jackson annotations or DTOs; if it occurs in logging/`toString`, handle the Lombok side separately.

## 12. Direct self-reference and FAIL_ON_SELF_REFERENCES

Jackson has the feature `SerializationFeature.FAIL_ON_SELF_REFERENCES` for cases where a bean directly references itself without object identity handling. This feature is enabled by default in standard Jackson Databind configurations.

Example:

```java
Node node = new Node();
node.setNext(node);
```

This feature causes Jackson to report a clear error for direct self-references. However, do not treat it as a complete detector for all multi-object cycles like `Department -> Employee -> Department`. Indirect cycles still need to be modeled with managed/back references, object identity, ignore rules, or DTOs.

Some Jackson versions include additional features related to writing direct self-references as null. Do not enable that behavior as a general fix because it can silently lose links and does not solve indirect cycles. Check the documentation for your Jackson version if you need to adjust self-reference behavior.

## 13. Do not fix cycles by increasing stack size or catching errors

The following approaches do not solve the root cause:

```text
-Xss increase stack size
```

Increasing the stack size only delays failure while the serializer continues following the cycle. Catching `StackOverflowError` also does not guarantee that the JVM and request pipeline remain in a healthy state to continue.

Similarly, disabling `FAIL_ON_SELF_REFERENCES` does not automatically turn a bidirectional graph into finite JSON. You must choose an explicit representation policy before serializing.

## 14. Testing bidirectional relationships

When fixing the issue, test both the output JSON and the deserialized object graph if the contract requires link restoration.

### 14.1. Testing managed/back references

```java
class DepartmentJsonTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void serializesChildrenWithoutBackReference() throws Exception {
        Department department = new Department();
        department.setName("Engineering");

        Employee employee = new Employee();
        employee.setName("Lan");
        employee.setDepartment(department);
        department.getEmployees().add(employee);

        JsonNode json = mapper.readTree(
            mapper.writeValueAsString(department)
        );

        assertEquals("Engineering", json.path("name").asText());
        assertEquals("Lan", json.path("employees").get(0)
            .path("name").asText());
        assertFalse(json.path("employees").get(0).has("department"));
    }

    @Test
    void restoresBackReferenceWhenDeserializing() throws Exception {
        String json = """
            {
              "name": "Engineering",
              "employees": [
                {"name": "Lan"}
              ]
            }
            """;

        Department department = mapper.readValue(json, Department.class);

        assertSame(
            department,
            department.getEmployees().get(0).getDepartment()
        );
    }
}
```

This test confirms that JSON contains no reverse reference and that Jackson restores the relationship in the object graph when read back.

### 14.2. Testing object identity

With `@JsonIdentityInfo`, check that:

- The first occurrence of an object is serialized with its ID and content per the contract.
- Subsequent references use the ID instead of repeating the whole object.
- IDs are unique within the required scope.
- Deserialization restores references to the same object instance when data provides sufficient identity.
- Behavior with objects referenced before appearing or nonexistent IDs matches expectations.

### 14.3. Testing DTO responses

With DTOs, verify allowed fields appear and disallowed fields do not. Do not just test that the request no longer throws `StackOverflowError`; the response must conform to the contract and not leak unintended data.

## 15. Workflow for investigating infinite recursion errors

When Jackson reports a recursion error during serialization:

1. Determine whether the error occurred during response serialization, `toString()` logging, or another step.
2. Read the reference path in the exception to find the repeating property pair.
3. Inspect the related getters, fields, collections, and bidirectional associations.
4. Sketch a small object graph showing outgoing and returning references.
5. Decide whether JSON needs to retain the back reference, needs only one direction, or only needs a summary.
6. Choose `@JsonManagedReference`/`@JsonBackReference`, `@JsonIdentityInfo`, `@JsonIgnore`, or a DTO.
7. With JPA, inspect lazy loading, fetch plans, and persistence context.
8. Write tests for serialization; if needed, test deserialization and identity/reference restoration.
9. Verify the actual response has no sensitive fields or unexpectedly large graphs.
10. Do not rely on increasing stack size or catching `StackOverflowError` to mask cycles.

## 16. Choosing a strategy by API goal

| Goal | Suggestion |
|---|---|
| JSON is a parent tree containing a list of children; parent not needed in each child | `@JsonManagedReference` + `@JsonBackReference` |
| JSON needs to preserve graph and multiple shared references | `@JsonIdentityInfo` |
| Reverse property not needed in either direction | `@JsonIgnore` |
| Only omit property when serializing, still accept when deserializing | `@JsonIgnoreProperties(..., allowSetters = true)` or appropriate access rule |
| Public API needing compact, stable, safe responses | Dedicated DTO/projection |
| Special structures needing manual control | Custom serializer/deserializer |
| JPA entity with lazy associations and many relationships | Intentional fetching, convert to DTO before serialization |

## 17. Conclusion

Infinite recursion occurs when Jackson follows an object reference and returns to an already-visited object, commonly caused by bidirectional relationships like parent-child or JPA entities. Find the repeating property pair in the exception's reference path and distinguish true cycles from an object merely shared across branches.

If JSON only needs a single parent-to-child direction, `@JsonManagedReference` and `@JsonBackReference` are usually suitable. If you need to preserve the graph using IDs, use `@JsonIdentityInfo` with unique IDs and a contract consumers understand. If the back reference is unneeded, omit it with `@JsonIgnore`. For public APIs, DTOs typically provide the best control over structure, sensitive data, depth, and size. For JPA/Hibernate, control both fetch plans and lazy loading; avoid letting the serializer traverse the entire entity graph on its own.