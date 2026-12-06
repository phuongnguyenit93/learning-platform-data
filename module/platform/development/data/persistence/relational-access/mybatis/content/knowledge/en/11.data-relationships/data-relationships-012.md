# Breaking Circular Relationships and Limiting Read Model Depth

A customer has a list of orders; each order in turn references a customer. If a read model expands both directions fully, the application can traverse from customer to order, back to customer, and continue reading orders. Similar situations appear in parent–child departments, nested comment replies, or multi-level categories.

In the **Data Relationships** chapter of MYBATIS, you must design stopping points in your read models rather than letting every database relationship become an object-expansion path. MyBatis lets Java applications take control of writing SQL and mapping parameters and results to objects; the scope of data read remains a decision for SQL, Mappers, `resultMap`, and the service layer.

This lesson presents two complementary approaches: breaking cycles using DTOs and identifier references, and limiting depth when hierarchical data genuinely needs to be read. SQL examples use PostgreSQL; the tree section uses a recursive CTE with a path array to prevent revisiting nodes on the same branch.

## 1. Cycles in Data, Cycles in Mapping, and Cycles in Objects

Three forms of cycles should be distinguished:

| Form | Example | What to control |
|---|---|---|
| Bidirectional traversable relationship | Customer has Orders, Order has Customer | Read model shape for each use case |
| Mapping call path looping back | findCustomer → findOrders → findCustomer | Query count, parameters, and relationship stopping points |
| Object references forming a cycle | order.customer.orders contains order again | Object traversal, serialization, equals, hashCode, toString |

A valid bidirectional relationship in the business domain is not necessarily bad data. Still, not every API response needs to embed both directions in full.

Conversely, a department table with a single `parent_id` column can still contain data cycles if records point to parents in a loop. A foreign-key constraint only guarantees the referenced parent record exists; it does not prove the structure is an acyclic tree.

A cycle-free model can also be too deep. A chain of 10,000 distinct nodes has no repeated IDs yet can still cause excessive queries, memory usage, or processing depth.

## 2. Why Expanding Every Relationship Is a Hard-to-Control Contract

Consider the structure:

```text
Customer
    orders[]
        customer
            orders[]
                customer
                    ...
```

If mappers keep issuing queries for each relationship, SQL counts can surge. Even if an object-reuse mechanism preserves the same entity in memory, the graph still contains reference cycles.

Bugs can appear in multiple places:

- Nested selects produce repeated queries or multi-level N+1.
- Serialization walking getters continues expanding lazy relationships.
- Recursive `toString()` across both sides creates huge logs or stack overflows.
- `equals()` and `hashCode()` traverse cyclic relationship graphs.
- Responses return data beyond screen requirements or the use case's read permissions.

MyBatis has mechanisms to recognize and handle references in certain mapping flows. Do not treat them as a business depth-limiting policy. A configuration that avoids infinite recursion can still return an oversized graph or fail to serialize per the desired contract.

## 3. Define Read Models per Requirement

A useful design starts with the question: what does the caller need to know in this response?

| Use case | Suitable read structure to consider |
|---|---|
| Single order details | Order, summary customer, needed order lines |
| Customer's order list | A page of summary orders, each keeping `customerId` if needed |
| Customer details | Customer info and statistics or a link to the orders page |
| Department tree | One root and child levels within defined bounds |
| Navigating from child to parent | `parentId` or a summary parent object with a stopping point |

There is no rule that one table can map to only one Java class across all queries. You can have `OrderSummary`, `OrderDetailView`, `CustomerSummary`, and dedicated reporting projections.

A read model is a structure serving data retrieval, not necessarily a mirror of every schema relationship or every domain model behavior.

## 4. Breaking Cycles with Summary Objects and ID References

For an order details screen, choose the structure:

```text
OrderDetailView
    id
    code
    customer: CustomerSummary
        id
        name
    items[]: OrderItemView
        id
        orderId
        sku
        quantity
```

Stopping points are expressed directly in the types:

- `CustomerSummary` has no `orders` collection.
- `OrderItemView` holds `orderId`, without an `order` field pointing back to the full parent.
- History, addresses, or relationships outside the response are not expanded further.

An ID reference does not erase the relationship in the database. It preserves identity and intentional navigation without re-embedding the entire graph.

If a screen needs parent info, use a `ParentSummary` containing only ID and name, rather than nesting the full parent type inside children and looping back to the child list.

## 5. Complete Example: Non-Circular Order Read Model

### 5.1. Practice Schema

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE purchase_order (
    order_id BIGINT PRIMARY KEY,
    order_code VARCHAR(40) NOT NULL,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(customer_id)
);

CREATE TABLE order_item (
    item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_order(order_id)
);

CREATE INDEX idx_order_item_order_id ON order_item(order_id);

INSERT INTO customer (customer_id, customer_name)
VALUES (101, 'Nguyễn An');

INSERT INTO purchase_order (order_id, order_code, customer_id)
VALUES (1001, 'ORD-1001', 101);

INSERT INTO order_item (item_id, order_id, sku, quantity)
VALUES
    (5001, 1001, 'SKU-A', 1),
    (5002, 1001, 'SKU-B', 2);
```

### 5.2. CustomerSummary

```java
package example.orders;

public class CustomerSummary {
    private Long id;
    private String name;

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
}
```

### 5.3. OrderItemView

```java
package example.orders;

public class OrderItemView {
    private Long id;
    private Long orderId;
    private String sku;
    private Integer quantity;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getOrderId() {
        return orderId;
    }

    public void setOrderId(Long orderId) {
        this.orderId = orderId;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }
}
```

### 5.4. OrderDetailView

```java
package example.orders;

import java.util.ArrayList;
import java.util.List;

public class OrderDetailView {
    private Long id;
    private String code;
    private CustomerSummary customer;
    private List<OrderItemView> items = new ArrayList<>();

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }

    public CustomerSummary getCustomer() {
        return customer;
    }

    public void setCustomer(CustomerSummary customer) {
        this.customer = customer;
    }

    public List<OrderItemView> getItems() {
        return items;
    }

    public void setItems(List<OrderItemView> items) {
        this.items = items;
    }
}
```

These beans contain no property pointing back to the full parent. `autoMapping` is also turned off in the example so the scope of mapped properties is explicitly declared.

Omitting a relationship from a read DTO does not delete foreign keys, alter the schema, or cause MyBatis to execute write operations automatically. If the application needs to update data, write mappers remain a separate contract.

## 6. resultMap with Explicit Stopping Points

Interface:

```java
package example.orders;

import org.apache.ibatis.annotations.Param;

public interface OrderReadMapper {
    OrderDetailView findDetailById(@Param("id") Long id);
}
```

XML:

```xml
<mapper namespace="example.orders.OrderReadMapper">
    <resultMap id="customerSummaryMap"
               type="example.orders.CustomerSummary"
               autoMapping="false">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
    </resultMap>

    <resultMap id="itemViewMap"
               type="example.orders.OrderItemView"
               autoMapping="false">
        <id property="id" column="id"/>
        <result property="orderId" column="order_id"/>
        <result property="sku" column="sku"/>
        <result property="quantity" column="quantity"/>
    </resultMap>

    <resultMap id="orderDetailMap"
               type="example.orders.OrderDetailView"
               autoMapping="false">
        <id property="id" column="order_id"/>
        <result property="code" column="order_code"/>

        <association property="customer"
                     resultMap="customerSummaryMap"
                     columnPrefix="customer_"
                     notNullColumn="id"/>

        <collection property="items"
                    resultMap="itemViewMap"
                    columnPrefix="item_"
                    notNullColumn="id"/>
    </resultMap>

    <select id="findDetailById" resultMap="orderDetailMap">
        SELECT
            o.order_id AS order_id,
            o.order_code AS order_code,
            c.customer_id AS customer_id,
            c.customer_name AS customer_name,
            i.item_id AS item_id,
            i.order_id AS item_order_id,
            i.sku AS item_sku,
            i.quantity AS item_quantity
        FROM purchase_order o
        LEFT JOIN customer c ON c.customer_id = o.customer_id
        LEFT JOIN order_item i ON i.order_id = o.order_id
        WHERE o.order_id = #{id}
        ORDER BY i.item_id
    </select>
</mapper>
```

`customerSummaryMap` does not reference any order mapping. `itemViewMap` does not reference `orderDetailMap` either. The expansion path stops after the specified property groups.

The mapping still retains parent and child IDs to identify objects across repeated join rows. `notNullColumn` prevents creating phantom child elements when the child side has no rows; it is not a depth-limiting attribute.

This SQL reads a single order. Collection breadth still depends on that order's line-item count. For very large orders, a separate paginated line-item endpoint or query may be needed; a depth-bounded model does not automatically guarantee small size.

## 7. Using the Model Without Opening Extra Relationships

The following snippet assumes `SqlSessionFactory sqlSessionFactory` is configured and the mapper is registered:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderReadMapper mapper = session.getMapper(OrderReadMapper.class);
    OrderDetailView order = mapper.findDetailById(1001L);

    if (order == null) {
        throw new IllegalStateException("Sample order not found");
    }

    System.out.println(order.getCustomer().getName());
    for (OrderItemView item : order.getItems()) {
        System.out.println(item.getOrderId() + ": " + item.getSku());
    }
}
```

With the example's data and foreign keys, the customer exists. An application adding authorization filters or optional relationships must handle relationship absence per its own contract.

The stopping point does not rely on callers "remembering not to call another getter". `CustomerSummary` provides no `getOrders()`, and order lines provide no `getOrder()` returning to a full parent graph.

A corresponding response has a finite shape:

```json
{
  "id": 1001,
  "code": "ORD-1001",
  "customer": {
    "id": 101,
    "name": "Nguyễn An"
  },
  "items": [
    {"id": 5001, "orderId": 1001, "sku": "SKU-A", "quantity": 1},
    {"id": 5002, "orderId": 1001, "sku": "SKU-B", "quantity": 2}
  ]
}
```

Callers can use `customer.id` or `orderId` to request another resource when genuinely needed, instead of receiving every related resource in a single read.

## 8. Lazy Loading and Caching Are Not Depth Limits

### Lazy Only Changes When Relationships Are Fetched

If the mapping remains:

```text
Customer → orders → customer → orders → ...
```

making branches lazy does not define where it ends. A serializer walking getters can trigger those relationships one after another.

Lazy loading can avoid reading unaccessed data, but it does not replace a clearly scoped response model.

### Caching Only Reuses Matching Results

Caching can avoid repeated queries for the same key and statement. It does not dictate that a response is only two levels deep and does not guarantee a cyclic graph serializes as intended.

### autoMapping=false Only Controls Automatic Property Matching

This setting does not disable explicitly declared associations or collections. A cyclic nested select path still needs redesigning; disabling auto-mapping does not break that path by itself.

MyBatis does not offer a universal `maxDepth` attribute across all `resultMap`s to automatically cap every relationship in a model. If an application exposes a depth parameter, SQL or the data-loading layer must actually enforce that policy.

## 9. When Reading Trees, Define Depth First

For a department tree, you can define:

```text
Root node:        depth = 0
Direct children:  depth = 1
Grandchildren:    depth = 2
```

When `maxDepth = 2`, expand only up to nodes two edges away from the root. This definition must be part of the contract; saying "two levels" without specifying whether the root counts easily causes misunderstandings.

The depth limit must be enforced during data fetching or in a bounded loading algorithm. Loading the entire tree via many nested selects and only trimming the final DTO afterward does not avoid the SQL cost already incurred.

A hierarchy can be read as flat rows containing ID, `parentId`, and `depth`, then assembled into DTOs in the service layer. A `resultMap` does not have to recurse across every level on its own.

## 10. Recursive CTE Example with Depth Limit and Path Cycle Guard

### 10.1. Department Table

```sql
CREATE TABLE department (
    department_id BIGINT PRIMARY KEY,
    parent_id BIGINT,
    department_name VARCHAR(100) NOT NULL,
    FOREIGN KEY (parent_id) REFERENCES department(department_id)
);

CREATE INDEX idx_department_parent_id ON department(parent_id);

INSERT INTO department (
    department_id, parent_id, department_name
)
VALUES
    (1, NULL, 'Company'),
    (2, 1, 'Engineering'),
    (3, 2, 'Platform Group'),
    (4, 3, 'Data Team'),
    (5, 1, 'Operations');
```

### 10.2. Result Row as a Flat DTO

With Java 17, you can use a record and explicit constructor mapping:

```java
package example.departments;

public record DepartmentRow(
    Long id,
    Long parentId,
    String name,
    Integer depth
) {
}
```

Interface:

```java
package example.departments;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface DepartmentReadMapper {
    List<DepartmentRow> findSubtree(
        @Param("rootId") Long rootId,
        @Param("maxDepth") int maxDepth
    );
}
```

### 10.3. Mapper Reading a Bounded Subtree

```xml
<mapper namespace="example.departments.DepartmentReadMapper">
    <resultMap id="departmentRowMap"
               type="example.departments.DepartmentRow"
               autoMapping="false">
        <constructor>
            <idArg column="department_id" javaType="java.lang.Long"/>
            <arg column="parent_id" javaType="java.lang.Long"/>
            <arg column="department_name" javaType="java.lang.String"/>
            <arg column="depth" javaType="java.lang.Integer"/>
        </constructor>
    </resultMap>

    <select id="findSubtree" resultMap="departmentRowMap">
        WITH RECURSIVE department_tree AS (
            SELECT
                d.department_id,
                d.parent_id,
                d.department_name,
                0 AS depth,
                ARRAY[d.department_id] AS path
            FROM department d
            WHERE d.department_id = #{rootId}

            UNION ALL

            SELECT
                child.department_id,
                child.parent_id,
                child.department_name,
                tree.depth + 1 AS depth,
                tree.path || child.department_id AS path
            FROM department child
            JOIN department_tree tree
              ON child.parent_id = tree.department_id
            WHERE tree.depth &lt; #{maxDepth}
              AND NOT (child.department_id = ANY(tree.path))
        )
        SELECT
            department_id,
            parent_id,
            department_name,
            depth
        FROM department_tree
        ORDER BY path
    </select>
</mapper>
```

`&lt;` represents `<` in XML. The four constructor arguments are declared in the order matching the four record components; the example does not rely on inferring property names for the constructor.

The query has two independent stopping conditions:

| Condition | Purpose |
|---|---|
| `tree.depth < maxDepth` | Generate child level only when parent is not yet at the depth limit |
| Child node not yet in `tree.path` | Do not revisit an ID already present on the same path |

With root `1` and `maxDepth = 2`, the result includes nodes at levels 0, 1, and 2; node `4` at level 3 is not expanded.

`path` is query-supporting data and is not mapped into a cyclic Java parent–child relationship. `ORDER BY path` orders by IDs along the path in this example; if business logic requires a specific display order, add corresponding rules.

## 11. Limits Must Take Effect During Expansion

In the CTE example, the depth predicate sits inside the recursive member. Adding a depth filter only in the outer SELECT while letting recursion continue does not guarantee avoiding the cost of expanding deeper levels.

Before calling the mapper, the service can enforce an intentionally small range:

```java
if (maxDepth < 0 || maxDepth > 3) {
    throw new IllegalArgumentException("Depth must be between 0 and 3");
}
```

The limit `3` here is an illustrative contract choice, not a MyBatis default. When `maxDepth = 0`, only the root is read. When the root does not exist, the result is an empty list.

In multi-tenant systems or with per-branch view permissions, scope predicates must be maintained in both the anchor and recursive steps as appropriate. Do not filter permissions in one place and let recursive expansion wander into unauthorized data.

If not using a recursive CTE, you can load level by level using queries over sets of `parentId`, controlling the frontier and depth in the service. That approach requires a dedicated loading algorithm; a nested select calling itself does not automatically become a bounded algorithm.

## 12. Blocking Path Cycles Differs from Dropping Every Repeated ID

In the single-parent department example, checking IDs in `path` prevents revisiting an ancestor on the same branch.

In a general graph, a node can be reached via multiple valid paths. Two policies have different semantics:

- **Current path's ID set:** blocks returning to a node already on that branch.
- **Globally visited ID set across the traversal:** each node is processed only once in the entire result.

The second policy can lose a path the user needs to see. The first policy can retain multiple paths to the same ID and enlarge the result.

Choose according to contract: return a display tree, a list of distinct nodes, or a set of paths. Do not use a global `visited` set without confirming whether dropping another occurrence is valid.

A depth limit remains necessary even with cycle blocking, because a long chain with no repeated nodes can still exceed the read budget.

## 13. Distinguishing Leaf Nodes from Unexpanded Nodes

If a node at the depth boundary has `children = []`, callers may mistakenly think that node genuinely has no children in the data.

You can use an explicit status in the response DTO:

```json
{
  "id": 3,
  "name": "Platform Group",
  "children": [],
  "childrenState": "NOT_EXPANDED"
}
```

An illustrative contract:

| Status | Meaning |
|---|---|
| `LOADED` | Child set within the requested scope has been fully read |
| `NOT_EXPANDED` | Child expansion at this level was not requested or not permitted |
| `TRUNCATED` | Partially read, stopped due to a declared limit |

The names above are an application DTO design, not built-in MyBatis attributes.

If a node genuinely had its children read and has none, it can carry `childrenState = LOADED` with an empty collection. Do not set `hasChildren=false` on a node stopped by depth without data proving it.

To return an accurate `hasChildren` flag at the boundary, use an appropriate existence check, ideally batched rather than a nested select per node. This extra metadata must also be factored into query cost.

## 14. Depth Does Not Limit Breadth or Size

A tree only one level deep can still have 100,000 children. Therefore a large read contract may require multiple budgets:

- Maximum expansion depth.
- Maximum node count or child element count.
- Page size at appropriate resources.
- Acceptable response size and processing time.

The CTE example above bounds depth and guards against branch cycles; it does not yet enforce a total node budget. Do not treat it as a guarantee that a tree of arbitrary breadth will process at low cost.

Adding `LIMIT` in the final SELECT can cap rows returned to the application, but it is not a general guarantee that the database only performs that amount of work, especially with recursion and sorting involved. Nor should you silently truncate rows and present the result as a complete tree.

If strict control over large trees is needed, fetch direct children by page or load level by level within budget, accompanied by metadata about truncated portions. Ordering and continuation rules must be defined so callers can expand data reliably.

## 15. Cutting at Serialization vs. Cutting at Read Layer Have Different Goals

JSON libraries can offer annotations to ignore properties or handle references. Those mechanisms help format a graph already in memory, but they do not prove the SQL query was bounded.

| Control | What it can solve | What still needs design |
|---|---|---|
| Ignoring a field at serialization | Avoids emitting a branch in the response | Whether that branch was loaded beforehand |
| Using DTOs with no back-references | Response shape has stopping points | SQL supplying right data, collection breadth |
| Bounding inside query or loading algorithm | Scope of expanded data | Metadata on unread parts and API contract |
| Blocking cycles during traversal | Not revisiting nodes per policy | Depth, node count, and meaning of repeated occurrences |

A DTO built by first traversing an entire lazy graph and only dropping fields afterward can still pay a huge loading cost. Design projections or DTO assembly to touch only needed data.

In Spring Boot, you can finalize DTOs inside the service under managed transaction boundaries, then return a plain structure free of lazy loaders. Do not let serialization decide accidentally which parts of the persistence model get loaded next.

## 16. Common Pitfalls

| Symptom | Cause to check |
|---|---|
| Response keeps nesting customer and orders | Both relationship directions use full types without stopping points |
| No cycles yet still runs too many SQL queries | Deep tree or multiple nested select branches causing N+1 |
| JSON has no cycles yet read time does not drop | Cutting only at serializer after data was already loaded |
| Marked lazy yet serialization still emits queries | Relationship getters still traversed and trigger loaders |
| Has `visited` set yet valid paths disappear | Global set used where contract needs multiple paths to same node |
| Depth limited yet deep work still happens | Filtering only at the final step instead of bounding expansion |
| Boundary node reported as childless | Not distinguishing unexpanded from fully loaded and empty |
| Small depth yet huge response | Unbounded child count or total node count |
| Bounded SQL yet logs overflow stack | Object `equals`, `hashCode`, or `toString` still walks cyclic references |
| New read model accidentally pulls extra relationships | Reusing a full `resultMap` or unsuitable projection |

When reusing a `resultMap` by ID or `extends`, inspect inherited associations and collections from the base configuration. A `resultMap` named like a summary that inherits deep relationships can still expand outside intended bounds.

## 17. Practice Exercises

Using the lesson's examples:

1. Sketch the Customer–Order cycle if both sides use full types, then point out the edge cut by `CustomerSummary` and `orderId`.
2. Read order `1001`, verifying parent ID, customer ID, and line IDs in the bounded model.
3. Design a customer order-list response without re-embedding the full customer and another order list.
4. Read the department tree from root `1` with `maxDepth` equal to `0`, `1`, and `2`; determine the exact node set on each run.
5. Analyze a hypothetical cycle in department data and point out which path condition prevents revisiting an earlier node on the branch.
6. Design metadata for node `3` when stopped at depth `2`, avoiding falsely asserting it has no children.
7. Analyze the case where the root has a very large number of children and add policies for node counts, pagination, or per-branch expansion.
8. Identify in your design which parts are SQL limits, DTO limits, and serialization policies; do not let one layer substitute for all three by default.

A well-scoped read model needs clear expansion directions, summary types or IDs at stopping points, and execution limits when hierarchies are traversed dynamically. When unread portions exist, the response must represent that state accurately so compact Java structures preserve data meaning.
