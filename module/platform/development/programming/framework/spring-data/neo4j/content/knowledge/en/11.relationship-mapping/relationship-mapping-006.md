# Self-referencing relationships and cycles in the Java model

In a graph, a node can link to another node with the same label and the same entity type. For example, a category has subcategories, an employee has a manager who is also an employee, or a service depends on another service. This is a self-referencing relationship. When links loop back to the starting point, the graph forms a cycle.

Spring Data Neo4j (SDN) can map self-referencing relationships by declaring a relationship property directly inside the entity of that same type. However, you must distinguish between the graph structure and the Java object graph: a cycle in Neo4j can be valid data, whereas circular references in Java objects can cause infinite recursion when logging, comparing objects, or serializing to JSON. This lesson covers how to model, orient relationships, detect cycles, and control graph loading, updating, and serialization.

## Self-referencing relationships in Neo4j

A self-referencing relationship occurs when both ends of a relationship are nodes of the same type or label. For example, a category tree can use a single **Category** label for both parent and child categories:

~~~cypher
CREATE (books:Category {id: "CAT-BOOKS", name: "Books"})
CREATE (fiction:Category {id: "CAT-FICTION", name: "Fiction"})
CREATE (history:Category {id: "CAT-HISTORY", name: "History"})
CREATE (books)-[:PARENT_OF]->(fiction)
CREATE (books)-[:PARENT_OF]->(history);
~~~

All three nodes carry the **Category** label. The **PARENT_OF** relationship indicates the direction from the parent category to the child category. The graph does not need separate labels like **ParentCategory** and **ChildCategory**, because the parent/child role is determined by the relationship direction in each connection.

Self-referencing relationships commonly appear in these models:

- Parent and child categories.
- Employees and managers.
- Users following or referring other users.
- Software components depending on other components.
- Pages or documents linking to related pages or documents.
- Workflow steps with predecessor/successor relationships.

A node can have multiple relationships of the same type. For example, a category has many children; a subcategory can have one parent in a hierarchical tree or multiple parents in a DAG-style taxonomy graph. Determine the business rules before choosing whether the Java property type is a single object or a collection.

## Mapping a self-reference with Spring Data Neo4j

Suppose an application manages a category tree where each category can have many subcategories. This can be represented by a **Category** entity with a **children** property referencing the **Category** type itself:

~~~java
import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Direction;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.UUIDStringGenerator;

@Node("Category")
public class Category {

    @Id
    @GeneratedValue(UUIDStringGenerator.class)
    private String id;

    private String name;

    @Relationship(type = "PARENT_OF", direction = Direction.OUTGOING)
    private Set<Category> children = new LinkedHashSet<>();

    protected Category() {
    }

    public Category(String name) {
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Set<Category> getChildren() {
        return children;
    }

    public void addChild(Category child) {
        if (child == null) {
            throw new IllegalArgumentException("Child category is required");
        }
        if (this == child || (id != null && id.equals(child.id))) {
            throw new IllegalArgumentException("A category cannot be its own child");
        }
        children.add(child);
    }
}
~~~

Key components:

- **@Node("Category")** maps all categories to the **Category** label.
- **@Id** marks the entity's identifier property.
- **@GeneratedValue(UUIDStringGenerator.class)** generates a string ID for new nodes.
- **Set<Category>** indicates that a category can link to multiple subcategories.
- **@Relationship(type = "PARENT_OF")** defines the relationship type in the graph.
- **Direction.OUTGOING** defines the relationship going from the current node to the elements in **children**.

With this mapping, the **children** property describes the outgoing edges from the current category. For instance, **books.getChildren()** represents the nodes connected by **(:Category)-[:PARENT_OF]->(:Category)**. The default direction of **@Relationship** is outgoing, but explicitly specifying **Direction.OUTGOING** helps readers recognize the graph convention directly on the entity.

### Mapping the reverse direction

If the primary use case is accessing the parent category from a subcategory, you can map the incoming relationship:

~~~java
@Relationship(type = "PARENT_OF", direction = Direction.INCOMING)
private Category parent;
~~~

In this declaration, **parent** is the node at the start of the relationship pointing into the current node. The relationship in the graph still has the direction **parent -[:PARENT_OF]-> child**; **Direction.INCOMING** tells SDN how to read the link from the child entity's perspective.

If a category can have multiple parents, use a collection:

~~~java
@Relationship(type = "PARENT_OF", direction = Direction.INCOMING)
private Set<Category> parents = new LinkedHashSet<>();
~~~

Choose the mapping according to the application's primary access direction. You do not need to declare both **children** and **parent** just to traverse in both directions; the other direction can be queried with Cypher or a dedicated repository method. If you intentionally map both sides in the same model, verify read/write behavior with integration tests and do not update the two collections inconsistently.

## Distinguishing between graph cycles and Java reference cycles

These two concepts are related but not identical.

A **graph cycle** is a path that starts and ends at the same node. For example:

~~~cypher
CREATE (a:Service {name: "Catalog"})
CREATE (b:Service {name: "Pricing"})
CREATE (c:Service {name: "Inventory"})
CREATE (a)-[:DEPENDS_ON]->(b)
CREATE (b)-[:DEPENDS_ON]->(c)
CREATE (c)-[:DEPENDS_ON]->(a);
~~~

The graph above contains the cycle **Catalog -> Pricing -> Inventory -> Catalog**. Cycles can be valid in certain business domains, such as social networks or links between documents. However, if the model represents a hierarchical tree, a cycle usually violates the rule: a category cannot be its own ancestor.

A **reference cycle in a Java object graph** occurs when objects hold mutual references. For example, **parent.children** contains **child**, while **child.parent** points back to **parent**. During full object serialization, the serializer may walk from parent to child and back to parent, looping infinitely unless there is identity handling or depth limiting.

Therefore, you cannot conclude a graph is invalid just because the Java object graph has circular references. You must determine whether cycles are permitted by the domain, and handle object serialization separately.

## When are cycles allowed?

The rule depends on the graph type:

| Model | Is a cycle valid? | Common rule |
|---|---|---|
| Category tree | No | Each child node has at most one parent; no node is its own ancestor |
| Organization chart | Usually no | Reporting lines do not loop back to a superior |
| Social network | Possibly | Users can follow each other |
| Dependency graph | Usually no if build order is needed | Cycles prevent topological execution ordering |
| Document link graph | Possibly | Documents can cross-reference each other |
| State workflow | Depends on design | Allow cycles only if business rules have controlled loops |

For a category tree, the **PARENT_OF** relationship should form an acyclic structure. For a social network, **FOLLOWS** can form two-way loops or long cycles, which is not necessarily an error. Do not apply a single blanket rule banning cycles across every graph.

## Detecting operations that could create a cycle

Suppose the current graph has the following edges:

~~~cypher
CREATE (a:Category {id: "A", name: "Root"})
CREATE (b:Category {id: "B", name: "Books"})
CREATE (c:Category {id: "C", name: "Fiction"})
CREATE (a)-[:PARENT_OF]->(b)
CREATE (b)-[:PARENT_OF]->(c);
~~~

If you want to add the relationship **C -[:PARENT_OF]-> A**, the graph would form the cycle **A -> B -> C -> A**. Before adding an edge from **parent** to **child**, you need to check whether a path already exists from **child** back to **parent**.

The following query returns **true** if adding the edge would create a cycle:

~~~cypher
MATCH (child:Category {id: $childId})
MATCH (parent:Category {id: $parentId})
RETURN EXISTS {
    MATCH (child)-[:PARENT_OF*1..]->(parent)
} AS wouldCreateCycle;
~~~

Explanation:

1. Find the node that will become the child and the node that will become the parent.
2. Search for a directed **PARENT_OF** path from the current child node to the intended parent node.
3. If such a path exists, adding the edge **parent -> child** will close a cycle.
4. If no path exists, the operation does not create a cycle based on the inspected graph state.

In addition to checking paths, reject the case where **parentId** and **childId** are identical. The query only looks for paths of length one relationship or more, so a node connecting to itself should be checked separately.

You can place this query in a repository:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface CategoryRepository extends Neo4jRepository<Category, String> {

    @Query("""
        MATCH (child:Category {id: $childId})
        MATCH (parent:Category {id: $parentId})
        RETURN EXISTS {
            MATCH (child)-[:PARENT_OF*1..]->(parent)
        } AS wouldCreateCycle
        """)
    boolean wouldCreateCycle(
        @Param("parentId") String parentId,
        @Param("childId") String childId
    );
}
~~~

The query uses Java text block syntax and Cypher existential subqueries. Ensure the Java and Neo4j versions in your project support these features. For older versions, you can write the query as concatenated strings or use **OPTIONAL MATCH** with path counting.

### Checking in the service before writing the relationship

Business rules should live in the service so every endpoint applies the same validation:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CategoryService {

    private final CategoryRepository categories;

    public CategoryService(CategoryRepository categories) {
        this.categories = categories;
    }

    @Transactional
    public void addChild(String parentId, String childId) {
        if (parentId.equals(childId)) {
            throw new IllegalArgumentException("A category cannot be its own child");
        }

        Category parent = categories.findById(parentId)
            .orElseThrow(() -> new IllegalArgumentException("Parent category not found"));

        Category child = categories.findById(childId)
            .orElseThrow(() -> new IllegalArgumentException("Child category not found"));

        if (categories.wouldCreateCycle(parentId, childId)) {
            throw new IllegalArgumentException("The relationship would create a cycle");
        }

        parent.addChild(child);
        categories.save(parent);
    }
}
~~~

The processing order matters: check for self-referencing IDs, verify both nodes exist, check for paths that would create a cycle, and only then update the graph. The example assumes **Category** only manages outgoing edges via **children**.

**@Transactional** groups read and write operations into a single transaction, but it does not automatically create a general constraint guaranteeing the graph always remains acyclic. If multiple concurrent requests can modify the same tree or the same graph region, two requests might both inspect the old state and write edges that form a cycle. For systems with concurrent updates, serialize structural changes on the same scope or use an appropriate locking/synchronization mechanism, and re-verify before writing.

## Limiting traversal and object graph loading

A self-reference can lead to a very deep or heavily branched graph. Loading the entire structure on every repository call can produce a large volume of data and objects. In graphs with cycles, unbounded traversal also risks generating a huge number of distinct paths.

Clearly define the read use case:

- A category screen that only needs the root category and direct children: fetch only one level.
- A detail page needing a subtree up to a fixed depth: use bounded traversal.
- A report needing all descendants: use a dedicated query with appropriate pagination or result limits.
- An API that only needs to display a list of related IDs: return a DTO or projection instead of the full entity graph.

Example retrieving nodes in a subtree up to three levels deep:

~~~cypher
MATCH path = (root:Category {id: $rootId})-[:PARENT_OF*0..3]->(node:Category)
RETURN node.id AS id,
       node.name AS name,
       length(path) AS depth
ORDER BY depth, name;
~~~

This is a flat result containing ID, name, and depth. It can be mapped to DTOs and grouped by parent/child relationships at the application layer if the UI needs a nested tree. This approach limits the depth of returned data and avoids forcing the API to serialize the entire object graph.

For networks with cycles, consider querying by visited node sets or limiting path length. A path-finding query in a cyclic graph can return many paths; if you only need to know whether a connection exists, use **EXISTS** to stop as soon as a matching path is found.

## Avoiding infinite recursion when using objects in Java

### Do not automatically include relationships in equals, hashCode, and toString

If you use Lombok **@Data** on an entity with self-referencing relationships, Lombok may generate **equals**, **hashCode**, and **toString** based on all fields. When one object contains another and that object references the original one, these methods can recurse infinitely or throw **StackOverflowError**.

For entities using Lombok **@Data** (or **@ToString** and **@EqualsAndHashCode**), exclude relationship fields from Lombok-generated methods:

~~~java
import lombok.EqualsAndHashCode;
import lombok.ToString;

@ToString.Exclude
@EqualsAndHashCode.Exclude
@Relationship(type = "PARENT_OF", direction = Direction.OUTGOING)
private Set<Category> children = new LinkedHashSet<>();
~~~

Do not include relationship collections in an entity's **equals** or **hashCode**. If using **Set**, element comparison rules must remain stable; relationship fields may change while the object is stored inside a hash-based collection.

### Do not serialize the entity graph directly to JSON

An entity with **children** and a child entity with **parent** can create circular references when Jackson converts objects to JSON. A safer approach is to create a DTO with only the required data:

~~~java
import java.util.List;

public record CategoryResponse(
    String id,
    String name,
    List<String> childIds
) {
}
~~~

Convert the entity to a DTO by taking only the IDs of child nodes:

~~~java
CategoryResponse toResponse(Category category) {
    List<String> childIds = category.getChildren().stream()
        .map(Category::getId)
        .toList();

    return new CategoryResponse(
        category.getId(),
        category.getName(),
        childIds
    );
}
~~~

The DTO holds no back-reference to the parent entity, so it does not create an object cycle during serialization. If the API needs a nested tree, limit the depth or use a visited-ID set to avoid re-adding already seen nodes. Jackson's identity handling can be used where appropriate, but DTOs generally keep the API contract clear and decoupled from persistence structures.

## Checking for cycles and data consistency

In addition to pre-write checks, you can run audit queries to detect existing cycles. For example, finding paths that return to the starting node:

~~~cypher
MATCH path = (start:Category)-[:PARENT_OF*1..]->(start)
RETURN path
LIMIT 20;
~~~

This query can be resource-intensive if the graph is large or has many cycles. Run it only on the scope that needs inspection, consider filtering by root node, and limit the results. Do not run a query enumerating all paths in a dense graph as a routine check.

For tree models, verify these additional rules:

- A node must not be its own parent.
- A child node has at most one parent node if the domain requires a tree structure.
- No path exists from the child node back to the parent node before adding a parent-child edge.
- Deleting or moving a node must preserve rules regarding parents, children, and root nodes.
- If multiple parents are allowed, clearly define whether the model is a DAG or a general graph, along with the cycle-handling policy.

Neo4j can enforce property uniqueness and certain type/existence constraints depending on the version, but it does not have a general uniqueness constraint to guarantee a node has only one incoming relationship or to forbid all cycles in the graph. These structural rules must be checked in business logic and data write workflows.

## Common mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Not declaring the right **Direction** | Queries or mappings view the relationship in the wrong direction | Explicitly choose **OUTGOING** or **INCOMING** according to the edge direction in the graph |
| Using a single object instead of a collection even though a node has multiple related nodes | Only one link can be represented in the Java model | Use **Set** or **List** according to cardinality |
| Treating every cycle as invalid data | Rejects valid relationships such as mutual following | Define cycle rules per domain |
| Allowing a category tree to add edges arbitrarily | Cycles can form and corrupt the hierarchy | Check paths before adding edges |
| Maintaining bidirectional object references without synchronization | Java object graph and Neo4j graph fall out of sync | Map only one side or update both sides through a helper/service |
| Letting Lombok generate **toString**, **equals**, **hashCode** on relationships | Infinite recursion or unstable object comparisons | Exclude relationship fields and use stable identity |
| Returning entity graphs directly via REST | Circular JSON serialization, oversized payloads, or leaking persistence details | Use bounded DTOs/projections |
| Loading the entire self-referencing graph for a small screen | High memory usage and query latency | Use depth-limited Cypher and projections |
| Checking for cycles only in the controller | Other write paths can bypass the rule | Place checks in the service/domain and apply to batch/imports as well |

## Practice Exercises

Build a category tree model with the **Category** label and **PARENT_OF** relationship:

1. Create a **Category** entity with a String ID, name, and self-referencing **children** collection.
2. Map **children** using **@Relationship** with the outgoing direction.
3. Create a repository supporting category lookup and checking for a path from the child node to the intended parent node.
4. Write a service to add a subcategory; reject when both IDs are identical or when the operation creates a cycle.
5. Create data **Books -> Fiction -> Mystery**, then try adding **Mystery -> Books** and confirm the service rejects it.
6. Create a DTO containing only ID, name, and list of child IDs; verify the API does not serialize circular entity references.
7. Try modeling a social network with a **FOLLOWS** relationship and explain why cycles may be permitted in that domain.

When designing self-referencing relationships in Spring Data Neo4j, clearly define the relationship direction, cardinality, and domain cycle rules. Map one side when possible, control traversal depth, and use DTOs to protect the API layer from reference cycles in the Java object graph.
