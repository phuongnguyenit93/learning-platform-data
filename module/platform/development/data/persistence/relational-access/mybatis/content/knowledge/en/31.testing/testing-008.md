# Testing resultMap, JOINs, and Nested Relationship Results

One SQL row does not always correspond to one root object in MyBatis. When joining orders with line items and tags, the database can return multiple rows for the same order; `resultMap` must assemble them into a single object with the right associations and collections.

Tests that only check "the query threw no error" or "the list has one element" easily miss missing children, duplicated rows, phantom associations from LEFT JOINs, and mis-grouped objects. You must verify the shape of the entire result: identifiers, attributes, counts, relationships between objects, and how the query executed.

## 1. Distinguish SQL rows from the object graph

Suppose order 100 has two line items and two tags:

```text
Order 100
    customer: Customer 10
    items: Item 1001, Item 1002
    tags: Tag 501, Tag 502
```

Joining both collections simultaneously can produce four rows:

| order_id | item_id | tag_id |
|---|---|---|
| 100 | 1001 | 501 |
| 100 | 1001 | 502 |
| 100 | 1002 | 501 |
| 100 | 1002 | 502 |

The expected Java result is still one Order, two Items, and two Tags—not four Orders, four Items, or four Tags.

```mermaid
flowchart LR
    A["4 JOIN rows"] --> B["resultMap and parent/child identity"]
    B --> C["1 Order"]
    C --> D["1 Customer"]
    C --> E["2 Items"]
    C --> F["2 Tags"]
```

A good test intentionally creates data exhibiting this row multiplication rather than using only one parent and one child.

## 2. Define the graph contract upfront

Example return model:

```text
OrderView
    tenantId: Long
    id: Long
    orderNumber: String
    customer: CustomerView or null
    items: List<ItemView>
    tags: List<TagView>

CustomerView
    id: Long
    name: String

ItemView
    id: Long
    sku: String
    quantity: Integer

TagView
    id: Long
    label: String
```

These classes are JavaBeans with constructors and getters/setters compatible with MyBatis. `items` and `tags` are initialized as empty collections per instance; `customer` defaults to null.

Example contract:

- A parent row is identified by tenant and local ID.
- When no customer exists, `customer == null`.
- When no items or tags exist, the collections are empty.
- Children with different IDs must remain separate even if other attributes match.
- Repeated rows from JOINs do not create duplicate children.
- Parent/child order follows SQL ordering if the API promises ordering.

Do not require two associations pointing to the same customer ID to be the exact same Java reference unless the application explicitly defines such an identity-map contract. Data equality and Java reference identity are two different things.

## 3. SQL uses explicit aliases for each column group

Illustrative schema:

```text
orders(tenant_id, id, order_number, customer_id)
customer(tenant_id, id, name)
order_item(tenant_id, id, order_id, sku, quantity)
order_tag(tenant_id, id, order_id, label)
```

SQL:

```xml
<select id="findGraphs" resultMap="orderGraph">
  SELECT
    o.tenant_id AS order_tenant_id,
    o.id AS order_id,
    o.order_number AS order_number,
    c.id AS customer_id,
    c.name AS customer_name,
    i.id AS item_id,
    i.sku AS item_sku,
    i.quantity AS item_quantity,
    t.id AS tag_id,
    t.label AS tag_label
  FROM orders o
  LEFT JOIN customer c
    ON c.tenant_id = o.tenant_id
   AND c.id = o.customer_id
  LEFT JOIN order_item i
    ON i.tenant_id = o.tenant_id
   AND i.order_id = o.id
  LEFT JOIN order_tag t
    ON t.tenant_id = o.tenant_id
   AND t.order_id = o.id
  WHERE o.tenant_id = #{tenantId}
  ORDER BY o.tenant_id, o.id, i.id, t.id
</select>
```

Do not use `SELECT *` for a graph joining multiple tables that share `id`, `name`, or `status` columns. Explicit aliases make the contract between SQL and `resultMap` visible and reduce sensitivity to column order or how the driver handles duplicate column names.

JOIN conditions include both tenant and ID because in this example IDs are tenant-local. Joining only on `order_id` could attach child rows from another tenant even when the parent WHERE clause filters by tenant.

## 4. resultMap uses explicit identity and columnPrefix

The maps below belong to the same namespace as the statement:

```xml
<resultMap id="customer" type="com.example.view.CustomerView"
           autoMapping="false">
  <id property="id" column="id"/>
  <result property="name" column="name"/>
</resultMap>

<resultMap id="item" type="com.example.view.ItemView"
           autoMapping="false">
  <id property="id" column="id"/>
  <result property="sku" column="sku"/>
  <result property="quantity" column="quantity"/>
</resultMap>

<resultMap id="tag" type="com.example.view.TagView"
           autoMapping="false">
  <id property="id" column="id"/>
  <result property="label" column="label"/>
</resultMap>

<resultMap id="orderGraph" type="com.example.view.OrderView"
           autoMapping="false">
  <id property="tenantId" column="order_tenant_id"/>
  <id property="id" column="order_id"/>
  <result property="orderNumber" column="order_number"/>

  <association property="customer"
               resultMap="customer"
               columnPrefix="customer_"
               notNullColumn="id"/>

  <collection property="items"
              resultMap="item"
              columnPrefix="item_"
              notNullColumn="id"/>

  <collection property="tags"
              resultMap="tag"
              columnPrefix="tag_"
              notNullColumn="id"/>
</resultMap>
```

### Role of id

`<id>` lets MyBatis identify objects when folding multiple rows into a graph. Parent and child identifiers must match the data model.

Without `<id>`, MyBatis falls back to comparing all mapped properties to build a composite key; not every case immediately produces duplicates. However, comparing ordinary fields can be more expensive and fails to represent business identity accurately. Two children sharing the same `sku` and `quantity` are still two distinct rows if their IDs differ.

When identity has multiple parts, declare all required `<id>` elements. If a graph can legitimately hold multiple tenants whose local IDs overlap, a single `<id>` on order ID alone will not distinguish parents. Permission to read across multiple tenants remains a separate policy, never granted merely because `resultMap` supports composite identity.

### Role of prefix

The `item` map declares local column names `id`, `sku`, `quantity`. `columnPrefix="item_"` matches them to `item_id`, `item_sku`, `item_quantity` in the outer query.

`notNullColumn="id"` here is evaluated with the prefix, meaning it checks column `item_id`. Do not pre-prepend the prefix and configure `item_item_id`.

Verify aliases and prefixes against real results, not merely by confirming the XML parses cleanly.

### Role of notNullColumn

LEFT JOINs can produce rows where all child columns are null. `notNullColumn` designates the presence marker for the child using an appropriate key column, preventing phantom child objects.

This matters especially when SQL contains `COALESCE`, defaults, or expressions that yield a non-null non-key column even when no child exists. Never rely on a display column that could default to an empty string as proof a child row exists.

## 5. Fixtures must be able to expose mapping errors

A small but purposeful dataset:

| Tenant | Order | Customer | Item | Tag | Purpose |
|---|---|---|---|---|---|
| 7 | 100 | 10 | 1001, 1002 | 501, 502 | Row multiplication across two collections |
| 7 | 101 | 10 | None | None | Parent remains when LEFT JOIN has no children |
| 7 | 102 | None | None | 503 | Null association while another collection has data |
| 8 | 100 | 10 | 9001 | 9501 | Detect JOIN missing tenant predicate |

Add these properties:

- Items 1001 and 1002 have the same `sku` and `quantity` but different IDs.
- Tags 501 and 502 may share the same `label` with different IDs if the schema permits.
- Tenant 8's Customer 10 has a different name from tenant 7's Customer 10.
- Item 9001 and Tag 9501 have values easily recognizable as outside tenant 7.

If the schema forbids two tags with the same label on one order, do not insert violating data just for testing. Use two children matching on other allowed attributes, or focus the duplicate-attribute test on items compatible with real constraints.

Querying tenant 7 in this setup returns three Orders. Under the right relationships, tenant 7's JOIN rows consist of four rows for Order 100 and one row each for Orders 101 and 102. The SQL row count and root object count differ intentionally.

## 6. Assert all critical relationships

A JUnit 5 test against an integration fixture with prepared data:

```java
@Test
void mapsJoinedRowsIntoTheExpectedOrderGraphs() {
    List<OrderView> orders = mapper.findGraphs(7L);

    assertEquals(3, orders.size());
    assertEquals(
        List.of(100L, 101L, 102L),
        orders.stream().map(OrderView::getId).toList()
    );

    OrderView first = orders.get(0);
    assertEquals(Long.valueOf(7L), first.getTenantId());
    assertNotNull(first.getCustomer());
    assertEquals(Long.valueOf(10L), first.getCustomer().getId());
    assertEquals("Customer A", first.getCustomer().getName());

    assertEquals(2, first.getItems().size());
    assertEquals(
        List.of(1001L, 1002L),
        first.getItems().stream().map(ItemView::getId).toList()
    );
    assertEquals("SAME-SKU", first.getItems().get(0).getSku());
    assertEquals("SAME-SKU", first.getItems().get(1).getSku());

    assertEquals(2, first.getTags().size());
    assertEquals(
        List.of(501L, 502L),
        first.getTags().stream().map(TagView::getId).toList()
    );

    OrderView withoutChildren = orders.get(1);
    assertNotNull(withoutChildren.getCustomer());
    assertTrue(withoutChildren.getItems().isEmpty());
    assertTrue(withoutChildren.getTags().isEmpty());

    OrderView withoutCustomer = orders.get(2);
    assertNull(withoutCustomer.getCustomer());
    assertTrue(withoutCustomer.getItems().isEmpty());
    assertEquals(
        List.of(503L),
        withoutCustomer.getTags().stream().map(TagView::getId).toList()
    );
}
```

The example uses Java 17 for `Stream.toList()`. DTO types and fixtures must match the exact names and values shown.

These assertions detect multiple classes of bugs arising from one graph contract:

- Wrong parent count.
- Dropping children with identical non-key attributes.
- Duplicating children due to JOIN row multiplication.
- Turning an absent association into an empty object.
- Dropping a parent that has no children.
- Leaking another tenant's data into the graph.
- Ordering drifting from the contract.

If the API does not guarantee order, compare as sets or maps by ID. Do not rely on incidental database return order when the query lacks `ORDER BY`.

## 7. LEFT JOIN semantics can be broken by WHERE

Suppose you want to keep every order, including orders without items. Writing:

```sql
LEFT JOIN order_item i ON ...
WHERE i.active = TRUE
```

can drop orders without items because the WHERE condition fails on the null rows produced on the joined side.

If the intent is to include only active items in the collection while preserving the parent, the predicate may belong in the `ON` clause depending on the contract:

```sql
LEFT JOIN order_item i
  ON i.tenant_id = o.tenant_id
 AND i.order_id = o.id
 AND i.active = TRUE
```

Tests with a childless parent and a parent having only filtered-out children catch this difference. Do not assert only on a parent that happens to have several active items.

Optional associations need similar tests. A fixture where every order has a customer cannot detect accidentally turning a LEFT JOIN into an INNER JOIN.

## 8. Two collections and incomplete identity

With two collections, physical rows can grow as the product of child counts. Common pitfalls:

| Mistake | Observable symptom | Fixture needed |
|---|---|---|
| Missing child `<id>` | Collection contains duplicates or collapses rows | Two collections each with multiple items |
| Using display fields as identity | Two distinct-ID children merge into one | Two children sharing all display fields |
| Wrong alias/prefix | Child IDs or fields are null/wrong | Tables sharing column names with distinct values |
| Broken JOIN condition | Children from another parent/tenant appear | Overlapping local IDs and out-of-scope rows |
| Missing parent `<id>` part | Parents merge or split improperly | Identity parts that overlap across scopes |

Do not simply switch to a `Set` collection to hide duplicate objects. If SQL or mapping is merging wrongly, changing the collection type masks the symptom without fixing the root cause.

`<id>` in `resultMap` is also not a database uniqueness constraint. The schema still needs proper keys and constraints; graph tests do not replace data-integrity checks.

## 9. Paginating over JOIN rows can truncate collections

Adding `LIMIT 2` to a query joining Order 100 with two items and two tags tells the database to limit JOIN result rows, not return two complete Orders.

A page can end up holding a parent with truncated collections. Even the number of returned parents can be smaller than the expected page size.

Test when:

- The first parent has more children than the row limit.
- A parent straddles a page boundary.
- Two collections multiply rows.
- A count query must count parents, not JOIN rows.

Common designs paginate parents first and then load children, or cap the parent set inside a subquery/CTE before joining. The right choice depends on the database and use case.

Do not check only `orders.size()` for a page. Verify each parent's collections are complete per contract. A page returning one expected parent missing half its items is still wrong.

If using `RowBounds` or a pagination plugin with nested results, verify the configuration and limitations of that path rather than extrapolating from a flat query.

## 10. resultOrdered only works when row ordering meets its assumption

MyBatis provides `resultOrdered` for certain nested-result processing paths. It assumes all rows belonging to a root object are grouped contiguously in matching order.

When enabling this option to manage memory or streaming lifecycle, the query must guarantee proper parent grouping. An `ORDER BY` driven primarily by a child attribute can interleave rows of the same parent.

Tests should construct data likely to interleave multiple parents and children, then confirm the graph remains valid under that setting. Never enable an optimization flag just because its name sounds like it sorts results automatically.

`<id>` identifies objects; it does not generate an `ORDER BY`. `resultOrdered` does not replace SQL sorting either.

## 11. Nested results vs. nested selects require different test strategies

### Nested results from JOIN

Data arrives in the JOIN query's result set and is assembled via association/collection as shown. Tests focus on aliases, identity, nulls, cardinality, and pagination boundaries.

### Nested select

An association or collection can call another statement to load data. Beyond the graph itself, verify:

- Which parameters are passed to the child statement.
- Whether tenant or composite key parts are preserved.
- Actual query count.
- Whether session and transaction remain valid when data loads.
- How caching affects query counts.

A list of parents can trigger additional queries, commonly known as the N+1 problem. However, the count is not always one plus parent count: local cache, repeated keys, and fetch settings can alter actual counts. Measure and set expectations against the designed contract.

### Lazy loading

A test that returns a graph and never touches a lazy association does not prove child data works in real execution flows.

Explicitly control access timing:

```text
Fetch parent list
    → access collection/association
    → map to DTO or serialize per application flow
    → close resources per contract.
```

Calls such as `toString`, equality checks, or serializers can trigger loading depending on configuration. Measure queries before and after those steps to see where work actually occurs.

Do not assume lazy access outside a transaction always fails or is always safe. Check the mechanism of the version/configuration in use and the data-consistency level the use case requires.

## 12. Count queries at the right layer

If your goal is real JDBC query counts, observe at the datasource/JDBC layer or an appropriate test hook. Counting `Executor.query(...)` calls does not always match SQL sent to the database because of caching or internal calls.

Points to maintain:

- Reset counters before the behavior under measurement, after fixtures are created.
- Exclude migration or cleanup statements from the use case's query count.
- Distinguish the main query from nested queries and serializer-triggered work.
- Avoid logging all sensitive parameters just to count queries.
- Fix cache configuration in tests so results never depend on test execution order.

Query-count checks catch N+1 issues, but do not prove a large JOIN is fast. Two high-cardinality collections can still produce huge row counts even in a single SQL statement.

## 13. Other mapping branches need dedicated fixtures

If `resultMap` adds constructor mapping, discriminators, or special types, test those branches per contract:

- Constructor receives exact columns, types, and nullability.
- Each discriminator value instantiates the expected subtype or structure.
- Child enum codes and `TypeHandler`s apply properly.
- Nullable fields do not turn into unintended defaults.
- Aliases when mapping the same object type in two roles never swap.

For example, an order with `billingAddress` and `shippingAddress` of the same Java type needs two distinct prefixes. Fixtures should give the two addresses different contents; using identical contents can hide swapped mappings.

For aggregate fields, check the Java type of `COUNT`/`SUM` and null when no rows match. A matching column alias with an undersized Java type is still a mapping bug.

## 14. Organize tests so failure causes are clear

You can split by contract:

```text
OrderGraphMapperTest
    → aliases and basic attributes
    → one parent, many children
    → two collections multiplying rows
    → absent association/collection
    → tenant and composite keys
    → ordering and pagination

OrderLazyLoadingTest
    → load timing
    → query counts
    → session/transaction lifecycle
```

There is no need to isolate every single assertion into its own test method when they prove one cohesive graph. Conversely, one giant test mixing eager, lazy, caching, and pagination modes makes failures hard to diagnose.

Fixtures should be small, with clear names and IDs, while obeying real constraints. The target database or a closely matching environment verifies aliases, JDBC types, and query syntax far more accurately than a mock Mapper.

## 15. Evaluation criteria for a graph test

A thorough test answers:

1. Were the exact expected parents returned?
2. Does each parent hold the exact expected association and child IDs?
3. Do distinct-identity children with matching attributes stay separate?
4. Do repeated JOIN rows avoid creating duplicates?
5. Do empty LEFT JOINs yield null/empty collections per contract?
6. Are ordering, tenant isolation, pagination, and query count upheld as designed?

`resultMap` is the contract translating relational row sets into Java structures. Testing that contract requires data with multiple parents, multiple children, duplicate attributes, and intentional absent relationships so correctness is proved on real object graphs rather than just SQL execution success.