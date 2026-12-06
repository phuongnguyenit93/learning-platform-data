# Eager and Lazy Loading by Relationship Configuration

An order details screen may always need the customer name while only occasionally needing order lines. If all relationships are loaded immediately, the application reads extra data that may go unused. If everything is deferred, subsequent getter calls may emit SQL in an unexpected place.

In the **Data Relationships** chapter of MYBATIS, eager and lazy loading are choices about **when relationship-fetching queries execute**. MyBatis lets Java applications stay in control of writing SQL while configuring how parameters and results map to objects. Therefore, loading strategy must be read alongside Mappers, `resultMap`, `SqlSession`, and transaction boundaries.

This lesson uses nested select to read orders, customers, and order lines. The SQL examples can be practiced on PostgreSQL. The Java examples use beans with getters/setters so MyBatis's proxy mechanism can intercept relationship access.

## 1. When Do Eager and Lazy Loading Differ in Timing?

**Eager loading** fetches relationship data while processing the initial query's results. By the time the mapper returns, relationships configured as eager have already been resolved during that read flow, either via secondary queries or cached data.

**Lazy loading** registers the work of fetching a relationship to run when the relationship is accessed or another operation triggers loading. A call such as `getItems()` may therefore do more than read an in-memory field.

```text
Eager:
Call mapper
    → SELECT order
    → SELECT customer
    → SELECT order lines
    → return object with eagerly loaded relationships already populated

Lazy for order lines:
Call mapper
    → SELECT order
    → prepare how to fetch order lines
    → return object
Call getItems()
    → SELECT order lines if not yet resolved
    → return collection
```

These two concepts do not correspond to two SQL styles:

- Eager does not require a single JOIN query. An eager nested select can still run extra SQL statements.
- Lazy is not an asynchronous background mechanism. The triggering access may have to wait for the query to finish.
- Lazy does not reduce total work if the application ends up accessing every relationship anyway.

## 2. Which Relationships in MyBatis Can Defer Queries?

Consider two declarations:

```xml
<collection property="items"
            column="{orderId=order_id}"
            select="findItemsByOrderId"
            fetchType="lazy"/>
```

and:

```xml
<collection property="items"
            resultMap="itemMap"
            columnPrefix="item_"/>
```

In the first form, `select` points to another mapped statement. MyBatis has a relationship query it can run immediately or defer.

In the second form, line-item columns are already in the same result set, usually from a JOIN. MyBatis builds the collection from rows already queried. Attaching a lazy intent to this mapping style does not stop the database from sending the columns or defer the JOIN cost that already occurred.

This lesson focuses on `association` and `collection` using the `select` attribute. When evaluating laziness, first determine whether the relationship is actually fetched by nested select or nested result.

## 3. Global Configuration and Local Precedence

### 3.1. lazyLoadingEnabled

This can be set in MyBatis configuration:

```xml
<settings>
    <setting name="lazyLoadingEnabled" value="true"/>
    <setting name="aggressiveLazyLoading" value="false"/>
</settings>
```

`lazyLoadingEnabled` determines the default behavior for nested select relationships when the mapping does not declare its own choice. The typical default value of this setting is `false`.

Enabling it globally does not mean every scalar column is lazy-loaded. Nor does it turn data already read via JOIN into separate queries deferred until getters are called.

### 3.2. fetchType on Each Relationship

```xml
fetchType="eager"
```

or:

```xml
fetchType="lazy"
```

lets you choose directly at the `association` or `collection`. This local setting overrides the default from `lazyLoadingEnabled` for that relationship.

| lazyLoadingEnabled | fetchType on nested select | Relationship behavior |
|---|---|---|
| `false` | Not declared | Eager |
| `true` | Not declared | Lazy |
| `false` | `lazy` | Lazy |
| `true` | `eager` | Eager |
| Any | `eager` | Eager |
| Any | `lazy` | Lazy |

`fetchType` is not a parameter of the secondary SQL query and does not change query predicates. What data gets fetched is still defined by the referenced statement.

A global change can affect many mappers that do not declare `fetchType`. For relationships critical to an API, declaring it explicitly in place helps readers understand when data is fetched.

## 4. Practice Schema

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
VALUES
    (1001, 'ORD-1001', 101),
    (1002, 'ORD-1002', 101);

INSERT INTO order_item (item_id, order_id, sku, quantity)
VALUES
    (5001, 1001, 'SKU-A', 1),
    (5002, 1001, 'SKU-B', 2);
```

Two orders belong to the same customer. Order `1001` has two items; order `1002` has none. This dataset lets us observe both a many-to-one relationship sharing an ID and an empty collection.

## 5. JavaBeans for Mapping

### CustomerView

```java
package example.orders;

public class CustomerView {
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

### OrderItemView

```java
package example.orders;

public class OrderItemView {
    private Long id;
    private String sku;
    private Integer quantity;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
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

### OrderView

```java
package example.orders;

import java.util.ArrayList;
import java.util.List;

public class OrderView {
    private Long id;
    private String code;
    private CustomerView customer;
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

    public CustomerView getCustomer() {
        return customer;
    }

    public void setCustomer(CustomerView customer) {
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

In this model, the parent object's proxy can intercept when a relationship getter is called. An initially empty collection does not prove the line-item query has already run. On a lazy object, distinguish the Java field state you see from pending loading work still registered by MyBatis.

Do not inspect fields directly to test a lazy relationship. The loading mechanism relies on proxy-intercepted methods, not arbitrary direct memory reads.

## 6. Mapper: Eager Customer, Lazy Order Lines

### 6.1. Interface

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderView findById(@Param("id") Long id);

    List<OrderView> findAll();

    CustomerView findCustomerById(@Param("customerId") Long customerId);

    List<OrderItemView> findItemsByOrderId(@Param("orderId") Long orderId);
}
```

### 6.2. The resultMaps

```xml
<resultMap id="customerMap"
           type="example.orders.CustomerView"
           autoMapping="false">
    <id property="id" column="customer_id"/>
    <result property="name" column="customer_name"/>
</resultMap>

<resultMap id="itemMap"
           type="example.orders.OrderItemView"
           autoMapping="false">
    <id property="id" column="item_id"/>
    <result property="sku" column="sku"/>
    <result property="quantity" column="quantity"/>
</resultMap>

<resultMap id="orderMap"
           type="example.orders.OrderView"
           autoMapping="false">
    <id property="id" column="order_id"/>
    <result property="code" column="order_code"/>

    <association property="customer"
                 javaType="example.orders.CustomerView"
                 column="{customerId=customer_id}"
                 select="findCustomerById"
                 fetchType="eager"/>

    <collection property="items"
                ofType="example.orders.OrderItemView"
                column="{orderId=order_id}"
                select="findItemsByOrderId"
                fetchType="lazy"/>
</resultMap>
```

Both relationships have their own policy:

| Relationship | Key read from order row | Secondary statement | Expected timing |
|---|---|---|---|
| `customer` | `customer_id` | `findCustomerById` | During the initial read flow |
| `items` | `order_id` | `findItemsByOrderId` | When the relationship needs to be accessed |

`column="{orderId=order_id}"` passes the `order_id` column value into the parameter named `orderId` for the secondary query. It differs from `#{orderId}` in SQL: one prepares the relationship parameter from the result row, while the other binds the value into the SQL statement.

### 6.3. Statement SQL

```xml
<select id="findById" resultMap="orderMap">
    SELECT order_id, order_code, customer_id
    FROM purchase_order
    WHERE order_id = #{id}
</select>

<select id="findAll" resultMap="orderMap">
    SELECT order_id, order_code, customer_id
    FROM purchase_order
    ORDER BY order_id
</select>

<select id="findCustomerById" resultMap="customerMap">
    SELECT customer_id, customer_name
    FROM customer
    WHERE customer_id = #{customerId}
</select>

<select id="findItemsByOrderId" resultMap="itemMap">
    SELECT item_id, sku, quantity
    FROM order_item
    WHERE order_id = #{orderId}
    ORDER BY item_id
</select>
```

All resultMaps and statements are placed inside:

```xml
<mapper namespace="example.orders.OrderMapper">
    <!-- Declarations for the example are placed here. -->
</mapper>
```

No JOIN is required for nested select to work. The order query must return all key columns used as parameters by relationships; if `customer_id` is omitted or aliased differently, the contract must be updated accordingly.

## 7. Observing When Getters Run SQL

The following snippet assumes `SqlSessionFactory sqlSessionFactory` is configured, the mapper is registered, and the stated lazy settings are active:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);
    OrderView order = mapper.findById(1001L);

    if (order == null) {
        throw new IllegalStateException("Sample order not found");
    }

    System.out.println(order.getCode());
    System.out.println(order.getCustomer().getName());

    int firstCount = order.getItems().size();
    int secondCount = order.getItems().size();

    System.out.println(firstCount);
    System.out.println(secondCount);
}
```

In a cold-cache read with no debugger or other triggers interfering, the expected flow is:

1. `findById` queries the order and fetches the customer eagerly.
2. `getCode()` only needs an already-present value, given `aggressiveLazyLoading=false` and that the getter is not in the special trigger method set.
3. `getCustomer()` reads the already-fetched relationship.
4. The first `getItems()` resolves the lazy relationship, potentially running the line-item query.
5. Subsequent access uses the already-loaded relationship on that object, rather than re-querying by default on every getter call.

With the sample data, both item counts are `2`.

Physical SQL ordering and count also depend on cached data, session scope, and accesses outside the snippet. Therefore observe actual SQL logs rather than merely counting mapper method calls appearing directly in application code.

## 8. aggressiveLazyLoading and Trigger Methods

### 8.1. aggressiveLazyLoading

When `aggressiveLazyLoading=true`, calling a method on the proxy can trigger loading of all lazy relationships on the object. When set to `false`, normal access can load only the needed relationship.

Do not explain a `fetchType="lazy"` configuration while ignoring this setting. If reading an order and calling an unrelated method immediately fetches order lines, check the trigger mechanism before concluding `fetchType` was ignored.

The example uses `false` to preserve per-relationship access observability.

### 8.2. lazyLoadTriggerMethods

MyBatis also has a set of methods that trigger loading of lazy relationships. The typical default set includes:

```text
equals, clone, hashCode, toString
```

This matters in scenarios such as:

- Logging the whole object with a tool that calls `toString()`.
- Putting a proxy into a data structure that calls `hashCode()` or `equals()`.
- An IDE or debugger evaluating an object's representation automatically.
- A data conversion library calling getters to build JSON.

A serializer can load relationships through the getters themselves, even without using a method from the list above. Turning off aggressive loading does not guarantee logging or serialization performs no I/O.

The trigger set can be customized as needed, but changes should be grounded in understood behavior. Removing a name from the list does not stop the method body itself or another library from calling a relationship getter.

## 9. Proxies Impose Requirements on Java Classes

MyBatis uses a proxy mechanism to intercept method calls and resolve lazy relationships. Therefore, a lazy result is not just a plain bean that already contains all its data.

Design conditions to consider:

- The class and intercepted methods must be compatible with the active proxy mechanism.
- A `final` class, record, or `final` getter is not a candidate you can assume works as a lazy bean in this example.
- Constructors, properties, and setters must be compatible with how MyBatis instantiates and populates objects.
- Do not rely on exact runtime class names via `getClass()` to identify every proxied object as an unproxied bean.
- Do not share the same `SqlSession` for access across multiple threads; sessions are not designed for such concurrent sharing.

An immutable DTO can be great for returning from an API once data has been fully prepared. That is different from asking that same DTO to hold MyBatis loaders for later fetching.

If a model requires special constructor mapping, verify both object instantiation and the relationship-loading mechanism. SQL returning the right columns alone does not prove lazy proxies work with every Java type.

## 10. Can a Closed SqlSession Still Lazy Load?

Do not apply a simplistic rule that every lazy getter after closing the session is guaranteed to fail, nor rely on it succeeding once as a stable contract.

In some environments, when the original executor is no longer usable, MyBatis can create an executor for deferred loading based on environment configuration, data source, and transaction factory. If required conditions are absent, loading can fail.

Even if data can still be fetched afterward, this does not guarantee:

- Using the same connection as the initial order query.
- Remaining inside the already-ended service transaction.
- Observing the same data snapshot.
- Catching SQL errors in the same layer responsible for business reads.

A getter running in the response serialization layer can therefore issue SQL and throw an error after the service method has already returned.

If an API needs complete relationships, load and transform the data inside a managed service/transaction boundary. Lazy loading fits when the application actively controls access timing, not as a default way to push every query into outer callers.

## 11. When Integrating with Spring Boot

With MyBatis-Spring, mappers typically participate in Spring-managed transactions. A transactional service method can read the order, access required relationships, and build a DTO before that flow finishes.

Conceptual snippet showing data preparation in a service method with an injected `OrderMapper mapper`:

```java
@org.springframework.transaction.annotation.Transactional(readOnly = true)
public OrderView loadOrderWithItems(Long id) {
    OrderView order = mapper.findById(id);
    if (order == null) {
        return null;
    }

    // Intentional access within service scope to resolve the collection.
    order.getItems().size();
    return order;
}
```

This is an illustrative method body assuming Spring transaction configuration is actually active at the call site. In an API requiring a persistence-independent data contract, the next step is typically copying needed fields into a plain DTO right inside the service method.

Calling `size()` here is meant to illustrate resolving the collection; it is not advice to call every getter indiscriminately. The service should know exactly which relationships belong in the response.

Do not manually open a separate `SqlSession` inside a Spring method just to load additional relationships when operations must share the same transaction. Nor should you rely on a serializer to finish loading on behalf of the service under the same read conditions.

`readOnly=true` does not mean all data is loaded eagerly or that every read sees the same snapshot. Isolation levels and transaction mechanisms still govern those guarantees.

## 12. Lazy Loading and the N+1 Problem

Suppose `findAll()` returns `N` orders, each with a lazy `items` collection. If only order codes are used, item queries may not need to run yet.

However, this code:

```java
for (OrderView order : orders) {
    System.out.println(order.getItems().size());
}
```

can trigger one line-item query for each distinct `orderId`. On a cold cache, loading orders and line items can become `1 + N` queries, not counting other relationships like an eager customer.

Lazy loading deferred the cost until the loop; it did not automatically combine `N` keys into a single `WHERE order_id IN (...)` query.

For shared customers, caching may avoid repeated queries for the same statement and parameter. However, orders with different IDs have different sets of line items; cached data for one order cannot fulfill another order's child set.

If a screen always needs items for an entire page of orders, consider:

- Nested result with a JOIN and clear identity mappings.
- Fetching the order page followed by a batch query fetching lines for the page's ID set.
- A projection containing only the summary info the screen needs, such as item count or total amount.

Measure SQL counts, transferred rows, and latency under realistic access patterns. "Lazy" is not a performance guarantee.

## 13. Consistency and Deferred Loading Errors

Data can change between reading the order and fetching order lines. Even within the same transaction, statements may observe different snapshots depending on DBMS isolation levels.

If a business flow needs a dataset consistent under a specific rule, choose an appropriate query and transaction strategy. Do not treat "already holding the parent object" as proof that all later relationships reflect the same point in time.

Deferred loading also shifts where errors surface:

```text
Eager: relationship query errors can surface during the initial mapper call.
Lazy: errors can surface on the first getter call needing the relationship.
```

A failing getter must not be treated like a valid empty list. Distinguish between:

- Relationship loaded successfully and has no child rows.
- Relationship not yet loaded.
- Relationship failed to load.

Order `1002` in the example should receive an empty collection after a successful line-item fetch. That is not the same state as SQL failing to run.

## 14. Changing Configuration by Scenario

| Requirement | Configuration or design direction |
|---|---|
| Details always need customer | `fetchType="eager"` for the appropriate association |
| A relationship rarely used in a controlled flow | Consider lazy nested select with explicit access timing |
| API always returns all items of all orders on a page | Evaluate JOIN or batch loading to avoid N+1 |
| List only needs order codes | A dedicated projection may be clearer than returning the full relationship model |
| Response must be session-independent | Prepare data and plain DTOs at the service boundary |
| Relationship data already fetched via JOIN | Control SQL and nested result; lazy does not undo join cost |
| Want to change application defaults | Audit relationships without `fetchType` before changing globally |

An application can use eager and lazy for different relationships. What matters is that each mapper reflects one use case's read needs, rather than reusing the same object graph across every screen and letting getters decide query counts accidentally.

## 15. Diagnosing Unexpected Behaviors

| Symptom | What to check |
|---|---|
| Configured lazy yet data loads early | `fetchType`, caching, aggressive loading, and which methods were called |
| Simply logging causes many SQL statements | Does the logger call `toString` or getters? |
| Disabled aggressive yet serializer still loads children | Is the serializer calling relationship getters directly? |
| Eager still runs many SQL statements | Is the relationship using nested select instead of JOIN? |
| Reading list is fast yet serialization is slow | Are relationship SQL queries deferred until response rendering? |
| Getter fails after service ends | Session scope, environment config, and transactions during deferred loading |
| Collection looks empty when inspecting field | Is that the initial value before the lazy getter is resolved? |
| Same getter called multiple times yet only one query | Relationship was already loaded or result was served from cache |
| Lazy does not seem to work with immutable model | Are the class, methods, and proxy creation compatible? |
| Query count grows with order count | Were all lazy collections iterated, creating an N+1 pattern? |

To diagnose, you need to know which operations are actually invoked between the mapper and the getter under observation. IDEs, loggers, and object mappers can all be part of that access path.

## 16. Practice Exercises

Using the lesson's schema and mapper, run separate trials while keeping cache state clear:

1. Read order `1001` and access only order code and customer name; observe which queries ran.
2. Call `getItems()` a first time and then a second time on the same object; compare query count with getter call count.
3. Read order `1002` and identify when the empty collection is successfully fetched.
4. Change `items` to `fetchType="eager"`, keep the SQL unchanged, and observe that query timing shifts while the number of needed statements may not decrease.
5. Remove `fetchType` from one relationship, toggle `lazyLoadingEnabled` across runs, and determine the role of the global default.
6. Observe aggressive loading and triggers via a controlled logging flow; prevent debugger auto-evaluation from distorting the observation.
7. Read a list of orders and then access all `items`; explain why lazy can still produce N+1 and design a batch-loading approach for the same page.
8. Identify which fields an API needs to return, then prepare a DTO containing that data inside the service boundary instead of letting serialization load additional relationships.

A clear relationship configuration should answer which SQL query fetches the data, at what time, within which transaction context, and which Java operations can trigger additional I/O. When these answers are clear, eager and lazy become controllable choices in query design and result mapping.
