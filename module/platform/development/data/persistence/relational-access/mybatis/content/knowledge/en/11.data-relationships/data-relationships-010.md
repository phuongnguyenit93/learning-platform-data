# Risk of Loading Relationships at Unexpected Times

In MyBatis, a Mapper call can return an object where some relationships are not yet loaded. When the program accesses those properties, MyBatis executes the corresponding SQL statement. This is the deferred-loading (*lazy loading*) mechanism for relationships using nested select.

This mechanism is useful when a relationship might go unused. However, it also shifts SQL execution timing away from the Mapper call site: a log line, JSON serialization, or inspecting a variable in a debugger can become the place where queries are triggered.

In the **Data Relationships** chapter of the **MYBATIS** module, the goal of this lesson is to identify unexpected trigger points and design data loading that can be observed, tested, and controlled in Java applications.

## 1. A Returned Object Does Not Necessarily Hold All Data Yet

Suppose the application has orders and customers:

```java
public class Order {
    private Long id;
    private String orderNumber;
    private Long customerId;
    private Customer customer;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public void setOrderNumber(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public Customer getCustomer() {
        return customer;
    }

    public void setCustomer(Customer customer) {
        this.customer = customer;
    }
}
```

`Customer` is a JavaBean with `id` and `name` properties plus getters and setters. The Mapper maps the relationship using nested select:

```xml
<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderWithLazyCustomer"
               type="com.example.order.Order">
        <id property="id" column="id"/>
        <result property="orderNumber" column="order_number"/>
        <result property="customerId" column="customer_id"/>

        <association property="customer"
                     javaType="com.example.customer.Customer"
                     column="customer_id"
                     select="selectCustomerById"
                     fetchType="lazy"/>
    </resultMap>

    <select id="selectById"
            resultMap="orderWithLazyCustomer">
        SELECT id, order_number, customer_id
        FROM orders
        WHERE id = #{id}
    </select>

    <select id="selectCustomerById"
            resultType="com.example.customer.Customer">
        SELECT id, name
        FROM customers
        WHERE id = #{id}
    </select>

</mapper>
```

Corresponding Java interface:

```java
public interface OrderMapper {
    Order selectById(@Param("id") long id);

    Customer selectCustomerById(@Param("id") long id);
}
```

`select="selectCustomerById"` references a statement in the same namespace. The `customer_id` value from the order result row is used as the parameter for the customer query.

With this relationship, execution can proceed as follows:

```java
Order order = mapper.selectById(100L);

// These columns are already in the order query result.
Long orderId = order.getId();
String number = order.getOrderNumber();

// This point may run SELECT customers.
String customerName = order.getCustomer().getName();
```

MyBatis attaches deferred loading to the returned object via a proxy. The object is still used as type `Order`, yet a method call can cause MyBatis to load the relationship before returning a result.

Do not assume `customer` is `null` before calling the getter, or that you can check unloaded state via `getCustomer() == null`. The check through the getter itself can trigger loading.

### Scope of the Mechanism

In this example, deferred loading comes from `association` with `select`. `collection` using nested select has the same concern.

If relationship data is fetched immediately via a JOIN and mapped with nested results, the related rows already came over JDBC in the initial SQL statement. Adding a "lazy" notion to the object design does not make those JOIN rows load at another time. Distinguish data-fetching strategy from Java object organization.

## 2. Settings That Govern Trigger Scope

Three settings (and relationship configuration) should be read together:

| Setting | What matters |
| --- | --- |
| `lazyLoadingEnabled` | Enables or disables lazy loading at the global configuration level. |
| `fetchType` on `association` or `collection` | Chooses `lazy` or `eager` for a nested select relationship, overriding the global choice for that relationship. |
| `aggressiveLazyLoading` | When enabled, calling any method on the object can trigger loading of all deferred relationships on that object. When disabled, MyBatis can load per accessed property, except for separately configured trigger methods. |
| `lazyLoadTriggerMethods` | List of method names that trigger loading of deferred relationships when invoked. |

Example configuration for analyzing behavior clearly:

```xml
<configuration>
    <settings>
        <setting name="lazyLoadingEnabled" value="true"/>
        <setting name="aggressiveLazyLoading" value="false"/>
        <setting name="lazyLoadTriggerMethods"
                 value="equals,clone,hashCode,toString"/>
    </settings>
</configuration>
```

This is an illustrative choice declared explicitly. On a real project, check the actual configuration being loaded and the MyBatis version in use.

With the configuration above, `aggressiveLazyLoading=false` does not mean only the relationship getter can run SQL. `toString()`, `equals()`, or `hashCode()` can still act as triggers because they appear in `lazyLoadTriggerMethods`.

Furthermore, if an application-defined method calls `getCustomer()` internally, it can still trigger customer loading even if that method's name is not in the trigger list.

These settings control how the proxy loads data. They do not replace designing data boundaries and do not guarantee that every library only touches expected properties.

## 3. Places That Frequently Load Relationships Unexpectedly

### 3.1. Logging Objects

```java
Order order = mapper.selectById(100L);
log.info("Loaded order: {}", order);
```

A logger typically needs to convert the object to a string when actually writing a log message. If `toString` is a trigger, that operation can load pending relationships.

Even if `toString` is removed from the trigger list, the class's `toString()` implementation still matters:

```java
@Override
public String toString() {
    return "Order{id=" + getId()
        + ", customerName=" + getCustomer().getName() + "}";
}
```

The method above calls the relationship getter directly. When executed, it can still emit a query.

An even subtler pattern:

```java
log.debug("Customer name: {}", order.getCustomer().getName());
```

Java arguments are evaluated before calling `debug`. Thus the getter still executes even when DEBUG level is disabled. Placeholder log syntax only avoids some formatting cost; it does not defer normal Java argument evaluation.

If the goal is merely confirming the order was read, log values already present:

```java
log.info("Loaded order id={}, number={}, customerId={}",
    order.getId(),
    order.getOrderNumber(),
    order.getCustomerId());
```

This logging style works cleanly when those scalar properties are already loaded and the proxy configuration does not enable loading all relationships on any method call.

### 3.2. Converting Objects to JSON

```java
@GetMapping("/orders/{id}")
public Order getOrder(@PathVariable long id) {
    return orderService.findById(id);
}
```

A JSON serializer can discover and call getters to construct the response. When it reaches `getCustomer()`, it can trigger a query.

Common consequences:

- SQL executes after the service method has returned.
- An endpoint intended only for order info ends up reading customer data as well.
- Adding a property to the response can increase query count.
- Bidirectional relationships can cause serialization cycles in addition to data-loading issues.
- Query errors can surface during HTTP response writing.

Exact behavior depends on the serialization library and configuration. What must be controlled is not letting response shape accidentally dictate database access patterns.

### 3.3. Equality, Hashing, and Placing into Collections

```java
Set<Order> orders = new HashSet<>();
orders.add(order);
```

`HashSet` needs to compute `hashCode()`. If that method is a trigger, adding the element can load relationships.

Similarly, `contains()`, `equals()`, or a deduplication operation can cause SQL to run where no explicit Mapper call exists.

If using Lombok or code generators, inspect how `equals`, `hashCode`, and `toString` are generated. Including relationships in those methods can cause extra queries, cycles, or heavy overhead. Excluding relationships from generated code avoids traversing relationships directly, though you still need to check MyBatis's trigger method list.

### 3.4. Debuggers and Inspection Tools

An IDE can automatically render objects via `toString()`, or evaluate a user-selected expression. If that expression touches a relationship getter, data can load while the program is paused.

Therefore, "only seeing queries while debugging" is a useful clue. In this situation:

1. Disable automatic `toString` or getter evaluation if your IDE supports it.
2. Rerun the scenario without a debugger attached.
3. Correlate SQL logs with where the program actually accesses the relationship.

Inspecting an object is not always a passive operation.

### 3.5. DTO Mapping, Templates, and Stream Processing

```java
List<String> customerNames = orders.stream()
    .map(order -> order.getCustomer().getName())
    .toList();
```

Code that looks like pure in-memory processing can execute many SELECT statements. DTO mappers or templates can similarly invoke getters.

Placing code inside a lambda does not take away its ability to hit the database. With streams, pay attention to when the terminal operation runs; that is when getters in the pipeline are called.

## 4. Transaction Boundaries May Not Match Data-Loading Boundaries

Consider a service reading an order inside a transaction and returning the object outside:

```java
@Transactional(readOnly = true)
public Order findById(long id) {
    return orderMapper.selectById(id);
}
```

Assume the call goes through a Spring proxy so the transaction is genuinely opened. The `customer` relationship has not been accessed inside the method.

A possible timeline:

| Time | Event |
| --- | --- |
| T1 | Spring opens a transaction for the service. |
| T2 | Mapper runs the query fetching the order. |
| T3 | Service returns the object; transaction ends. |
| T4 | Serializer calls `getCustomer()`. |
| T5 | MyBatis attempts to execute the customer query. |

Do not assume T5 is guaranteed to fail immediately just because the initial session closed. In MyBatis, the relationship loader can create an executor and acquire another connection when the old executor is no longer usable or when execution conditions allow, if the environment and DataSource permit.

Conversely, do not assume T5 always succeeds either. It depends on environment configuration, connections, transaction factory, and resource state. The design takeaway to remember is: **an object leaving the service does not guarantee all subsequent accesses are pure in-memory operations**.

If the later query runs on another connection, it does not automatically join the transaction that ended at T3. Nor does `readOnly=true` on the service method extend transaction lifetime to cover later accesses.

### Data Can Be Observed at Two Different Points in Time

For example:

1. T2 reads an order with `customer_id=7`.
2. Another transaction updates customer 7's name.
3. T5 reads customer 7's details.

The returned object may combine the order state at T2 with the customer state at T5. That may be acceptable for one screen, or it may violate business requirements.

If consistency is required, intentionally load data within an appropriate transaction scope. Exact behavior also depends on isolation levels, query types, and database; placing two SELECTs inside one method does not by itself prove both saw the same snapshot.

### Do Not Pass Deferred Proxies to Another Thread

Avoid passing objects with unloaded relationships to `CompletableFuture`, background tasks, or internal queues and calling getters there.

`SqlSession` is not safe for sharing across threads. Spring transaction contexts are normally bound to the execution thread and do not automatically propagate to async tasks. The fact that MyBatis may try to allocate resources to load relationships later is not a guarantee of thread safety or consistency.

Pass DTOs containing already-loaded data, or pass IDs so the background task can call a query service within its own resource boundaries.

## 5. Deferred Loading Can Turn Into N+1 in Outer Layers

Suppose a page has 50 orders:

```java
List<Order> orders = orderMapper.selectPage(offset, pageSize);
```

The initial query fetches the order list. Afterward, response-building code reads the customer of each order:

```java
for (Order order : orders) {
    responseRows.add(new OrderRow(
        order.getId(),
        order.getOrderNumber(),
        order.getCustomer().getName()
    ));
}
```

If each customer load hits the database, total queries can be one list query plus up to one query per order.

Actual query count does not have to equal exactly 51. Multiple orders may point to the same customer; local cache, second-level cache, or already-loaded data can reduce SQL trips. However, do not use warm-cache numbers to conclude the design has no N+1 risk.

The surprise is that N+1 may not reside in the repository. It emerges when controllers, serializers, or response mappers iterate over the list.

Changing `fetchType` from `lazy` to `eager` on a nested select merely moves relationship loading time to initial result reading. It does not merge queries into a JOIN and does not solve N+1.

## 6. Choosing Loading Approaches Based on Use-Case Data Needs

### 6.1. Use Projections or DTOs to Fix Output Data

If a list screen always needs customer names, query those columns directly:

```java
public class OrderSummary {
    private Long id;
    private String orderNumber;
    private String customerName;

    // Standard getters and setters.
}
```

```xml
<resultMap id="orderSummary"
           type="com.example.order.OrderSummary">
    <id property="id" column="order_id"/>
    <result property="orderNumber" column="order_number"/>
    <result property="customerName" column="customer_name"/>
</resultMap>

<select id="selectSummaries" resultMap="orderSummary">
    SELECT o.id AS order_id,
           o.order_number,
           c.name AS customer_name
    FROM orders o
    LEFT JOIN customers c ON c.id = o.customer_id
    ORDER BY o.id
    LIMIT #{limit} OFFSET #{offset}
</select>
```

The pagination syntax above should be adjusted to your DBMS. The DTO holds directly mapped values only, so reading `customerName` does not require loading another `Customer` object.

With one-to-many relationships, be careful with JOINs and pagination because multiple child rows can multiply rows for a single parent entity. In that case, paginate parent entity IDs first and load related data by ID set.

### 6.2. Load Explicitly Before Building the Response

A detail view may still use nested select, yet finish reading and DTO conversion inside the service:

```java
public record OrderDetailResponse(
    Long id,
    String orderNumber,
    String customerName
) {
}
```

```java
@Transactional(readOnly = true)
public OrderDetailResponse getDetail(long id) {
    Order order = orderMapper.selectById(id);

    if (order == null) {
        throw new OrderNotFoundException(id);
    }

    // Relationship loading, if needed, happens inside the service boundary.
    Customer customer = order.getCustomer();

    return new OrderDetailResponse(
        order.getId(),
        order.getOrderNumber(),
        customer == null ? null : customer.getName()
    );
}
```

The key point is not merely having called the getter once. The returned response holds the required values and retains no references to objects that could trigger further relationship loading.

DTOs must also follow this rule. A DTO with an `Order order` or `Customer customer` field still holding an unloaded proxy can still leak the risk to outer layers.

### 6.3. Batch Load When Many Related Objects Are Needed

For an order page, a better-suited strategy is typically:

1. Read the page of orders.
2. Collect the distinct `customer_id` set, filtering out values that do not need querying.
3. Call one statement fetching customers using `WHERE id IN (...)`.
4. Match results via `Map<Long, Customer>`.
5. Construct complete DTOs.

MyBatis does not automatically turn deferred nested selects into an `IN` query like this. The application must explicitly write the statement and data-merging logic.

Handle empty ID sets, database parameter limits, and batch sizes. Do not replace set-based loading by calling a Mapper once per ID and naming the method "batch".

### 6.4. Use Lazy Loading Only When Access Timing Is Controlled

Lazy loading fits better when:

- The relationship may genuinely go unread in the use case.
- Object usage scope is short and well-defined.
- Code knows which getters can perform I/O.
- Query counts are tested or monitored.
- Objects are not passed directly to uncontrolled serializers or background tasks.

For data mandatory to completing a response, explicit queries usually make behavior easier for code readers to predict.

## 7. Verifying When SQL Executes

Do not test only return values. With a deferred relationship, also verify when queries execute.

### Setting Up a Simple Observation

Use a test environment with deterministic data:

- An existing order referencing an existing customer.
- A fresh `SqlSession` for the test scenario.
- Second-level cache not interfering with the scenario, e.g., cache disabled in test config.
- No logging code or debugger automatically calling trigger methods.
- A SQL counter or JDBC log recording actual queries.

Then divide operations into checkpoints:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);

    Order order = mapper.selectById(100L);
    // Checkpoint A: observe SQL after Mapper call.

    Long id = order.getId();
    // Checkpoint B: observe SQL after reading scalar property.

    Customer first = order.getCustomer();
    // Checkpoint C: observe SQL after first relationship access.

    Customer second = order.getCustomer();
    // Checkpoint D: observe SQL after repeated access.
}
```

With the illustrative mapping and configuration, valid data, and no cache interference, the expectation is: order query at A, no customer query yet at B, customer query at C, and no reload of the same relationship merely because the getter is called again at D.

A JDBC-level counter is useful when you need exact database round-trip counts. Mapper or executor call counters at another layer may include operations served by cache; be clear about what you are measuring.

### Testing the Entire HTTP Path

A test that only calls the service and stops there can miss queries triggered by JSON serialization. To catch problems, test the actual path you need to guarantee:

| Scenario | What to verify |
| --- | --- |
| Reading a list | Query count does not grow linearly by accident as order count increases. |
| Logging an object | Does SQL run after calling logger or `toString`? |
| Building HTTP response | All data is loaded before the response-writing layer starts. |
| Service has returned | Accessing the response DTO needs no database connection. |
| Customer does not exist | DTO handles missing relationship per business rules. |
| Background task | Task opens its own query boundaries rather than relying on request proxies. |

When testing query counts, keep data, cache, and measurement scope consistent. A pagination total count query or another business query must be distinguished from relationship-loading queries.

## 8. Symptom-Based Diagnosis

| Symptom | Where to check |
| --- | --- |
| SQL appears after service finishes | Look for getters called in serializers, templates, or response mappers. |
| Adding a log line increases query count | Check log arguments, `toString`, and `lazyLoadTriggerMethods`. |
| Behavior occurs only while debugging | Check IDE auto-evaluation of getters or `toString`. |
| Putting object in `HashSet` triggers queries | Check `hashCode`, `equals`, and trigger methods. |
| One getter call loads multiple relationships | Check `aggressiveLazyLoading`, triggers, and internal getter calls inside methods. |
| Larger pages produce more SELECTs | Look for nested selects invoked per item; re-measure without cache masking behavior. |
| Switched to eager yet SELECT count stays high | Check whether strategy is still nested select per relationship instead of changing the query approach. |
| Relationship data changes between two observations | Check load timing, transaction boundaries, isolation levels, and where objects are passed. |

When reading logs, correlate queries with requests and business checkpoints to separate intentional queries from property-access queries. Avoid diagnosing by adding a log line printing the whole object, as that log line itself can alter the behavior under observation.

## 9. Design Principles to Maintain

A relationship declared as lazy is not a relationship that "costs nothing until the user asks for it". It will be loaded whenever the program or a library touches a trigger point, even if the use-case author did not intend a query right then.

To keep active control over SQL in Java applications using MyBatis:

- Treat getters on objects with deferred relationships as potential I/O points.
- Specify required data per use case and load it within defined service boundaries.
- Return DTOs holding complete values to HTTP responses, messages, or background jobs.
- Read relationship mappings, proxy configuration, and consuming code together.
- Measure query counts at the right scope and test through final output generation.

When loading timing is designed explicitly, object mapping remains convenient while query counts, transaction boundaries, and returned data stay predictable.
