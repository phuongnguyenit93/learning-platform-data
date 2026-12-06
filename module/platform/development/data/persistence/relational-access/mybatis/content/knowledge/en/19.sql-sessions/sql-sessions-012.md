# Avoiding Holding Mappers or Lazy-Loaded Results Beyond Session Lifecycle

A Mapper obtained from a plain `SqlSession` is a proxy using the session that issued it. A result with lazy relations may still carry unexecuted data-loading logic. Neither should be treated as complete Java data that can be retained or passed elsewhere without regard to the database-access lifecycle.

The goal is not keeping sessions open longer so all objects keep working. The goal is placing database access inside a clear scope, then returning data that is already sufficient for the consumer. Distinguish raw Mappers, MyBatis-Spring managed Mapper beans, fully loaded DTOs, and objects still holding unloaded relations.

## 1. Classify what is being retained accurately

| Object | Can it carry execution dependencies? | Appropriate management |
|---|---|---|
| Mapper obtained from raw `SqlSession` | Yes, the proxy holds the session | Use within the raw session scope that owns it |
| MyBatis-Spring Mapper bean | Goes through the session-managing template | Can be injected per configured framework lifecycle |
| DTO containing only loaded values | Needs no further queries to read those values | Can be returned out of session scope |
| Object with unloaded lazy relations | Has loading logic triggered on property access/triggers | Materialize needed data before crossing the boundary |
| Unconsumed Cursor/result stream | Still depends on reading resources | Consume and close within proper resource scope |

Having scalar fields `id` and `status` loaded does not prove `customer` or `lines` are loaded too. Similarly, a Mapper interface having no fields in source code does not mean its proxy holds no execution resources.

## 2. A raw Mapper does not automatically move to another session

Bug example:

```java
public OrderMapper createOrderMapper() {
    try (SqlSession session = sqlSessionFactory.openSession()) {
        return session.getMapper(OrderMapper.class);
    }
}
```

When the method returns, the session is closed. The Mapper remains attached to the old session; calling SQL afterward will not create a new session for the proxy.

Another variant is storing a raw Mapper in a field of a long-lived service or a static cache. If the session closes, the proxy goes out of usable scope; if the session stays open forever, resources, transactions, and local caches extend across unrelated tasks.

With plain MyBatis, retain the factory and obtain the Mapper within the work scope:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);
    // Call Mapper inside this block.
}
```

The Mapper does not need a separate close. The session opened by the calling code must be closed. Mapper and session scopes are described in the [MyBatis guide](https://mybatis.org/mybatis-3/getting-started.html#scope-and-lifecycle).

## 3. Lazy loading can happen after the parent query has finished

Assume `purchase_order` and `customer` both have `tenant_id`; identifiers are scoped within each tenant. The order object contains a `Customer customer` property.

Customer mapper:

```java
package com.example.orders;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface CustomerMapper {
    @Select({
        "SELECT id, name FROM customer",
        "WHERE tenant_id = #{tenantId} AND id = #{customerId}"
    })
    Customer findByKey(@Param("tenantId") Long tenantId,
                       @Param("customerId") Long customerId);
}
```

Order mapper:

```java
package com.example.orders;

import org.apache.ibatis.annotations.One;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.mapping.FetchType;

public interface OrderMapper {
    @Select({
        "SELECT id, tenant_id, customer_id, status",
        "FROM purchase_order",
        "WHERE tenant_id = #{tenantId} AND id = #{orderId}"
    })
    @Results(id = "orderDetailMap", value = {
        @Result(column = "id", property = "id", id = true),
        @Result(column = "status", property = "status"),
        @Result(
            column = "{tenantId=tenant_id,customerId=customer_id}",
            property = "customer",
            one = @One(
                select = "com.example.orders.CustomerMapper.findByKey",
                fetchType = FetchType.LAZY
            )
        )
    })
    OrderDetail findById(@Param("tenantId") Long tenantId,
                         @Param("orderId") Long orderId);
}
```

Result classes using proxy-capable JavaBeans:

```java
package com.example.orders;

public class Customer {
    private Long id;
    private String name;

    public Customer() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
```

```java
package com.example.orders;

public class OrderDetail {
    private Long id;
    private String status;
    private Customer customer;

    public OrderDetail() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Customer getCustomer() { return customer; }
    public void setCustomer(Customer customer) { this.customer = customer; }
}
```

The example assumes both Mappers are properly registered and a suitable lazy-proxy mechanism is available. Classes holding lazy properties and methods requiring interception should not be designed in ways that prevent proxies from working.

When `findById` is called, the order query may complete while `customer` has not yet been queried. The subsequent `getCustomer()` call can be the moment the database is accessed.

## 4. MyBatis does not always fail immediately on lazy load after close

A common misconception is "every lazy access after session close definitely throws an error." With MyBatis, you cannot rely on that rule across all configurations.

In the lazy-loading implementation, if the original executor is closed or loading occurs on another thread, MyBatis may create a new executor based on the `Environment`, datasource, and transaction factory. If required configuration or resources are missing, loading can fail. This mechanism is implemented in [MyBatis's ResultLoader](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/loader/ResultLoader.html).

Takeaway:

```text
Reading a relation outside the original scope
    -> May fail.
    -> May also emit new SQL under a different execution context.
```

Cases that succeed may still violate the application contract:

- The child query no longer belongs to the original parent read transaction.
- Another connection may have to be acquired.
- Child data may be read at a different point in time than parent data.
- Database errors may surface during serialization or response handling.
- Query count is shifted to a layer where the service no longer has clear control.

Do not expect an exception named after another ORM to catch the problem. With MyBatis, inspecting when and in what context SQL runs matters more than just waiting for a "lazy error."

## 5. Example of returning a lazy graph out of a service

```java
public OrderDetail findOrder(Long tenantId, Long orderId) {
    try (SqlSession session = sqlSessionFactory.openSession()) {
        OrderMapper mapper = session.getMapper(OrderMapper.class);
        return mapper.findById(tenantId, orderId);
    }
}
```

This code does not return a Mapper, yet it can still return an incomplete object. The controller or serializer calls:

```java
OrderDetail order = service.findOrder(10L, 100L);
String customerName = order.getCustomer().getName();
```

Fetching the name can trigger a query after the parent-reading session has closed. Besides lifecycle issues, there is also the case where no matching customer exists, so consuming code must handle null per business rules.

If another transaction renames the customer between the two reads, the response can contain the order status from an earlier point in time and the customer name from a later point in time. Having the Java object created does not turn the whole graph into a consistent snapshot.

## 6. Return a complete DTO before leaving the read scope

With Java 17, a simple response DTO can be a record:

```java
package com.example.orders;

public record OrderResponse(Long id, String status, String customerName) {
}
```

A converter actively accesses the relations needed for the response:

```java
package com.example.orders;

public final class OrderResponses {
    private OrderResponses() {}

    public static OrderResponse from(OrderDetail order) {
        Customer customer = order.getCustomer();
        String customerName = customer == null ? null : customer.getName();
        return new OrderResponse(order.getId(), order.getStatus(), customerName);
    }
}
```

With plain MyBatis, perform the conversion before closing the session:

```java
public OrderResponse findOrderResponse(Long tenantId, Long orderId) {
    try (SqlSession session = sqlSessionFactory.openSession()) {
        OrderMapper mapper = session.getMapper(OrderMapper.class);
        OrderDetail order = mapper.findById(tenantId, orderId);
        if (order == null) {
            throw new java.util.NoSuchElementException("Order not found");
        }
        return OrderResponses.from(order);
    }
}
```

Once the method returns, `OrderResponse` holds only already-read values. When the serializer accesses the record, it does not need to invoke a Mapper or persistence model lazy loader again.

If a DTO contains a list, convert each element into a completed DTO and copy the collection per contract. Merely copying a `List` while leaving proxy/lazy elements inside does not establish a full data boundary.

Loading within the same read scope helps control the transaction, though consistency across multiple statements still depends on isolation level and database behavior. If a strict snapshot is required, design an appropriate read/transaction strategy; a DTO does not create a database snapshot on its own.

## 7. With Spring, load and convert inside a transactional service method

```java
package com.example.orders;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderQueryService {
    private final OrderMapper orderMapper;

    public OrderQueryService(OrderMapper orderMapper) {
        this.orderMapper = orderMapper;
    }

    @Transactional(readOnly = true)
    public OrderResponse findResponse(Long tenantId, Long orderId) {
        OrderDetail order = orderMapper.findById(tenantId, orderId);
        if (order == null) {
            throw new java.util.NoSuchElementException("Order not found");
        }
        return OrderResponses.from(order);
    }
}
```

The example assumes the service is called through Spring's transaction proxy, the Mapper is managed by MyBatis-Spring, and the factory uses the right datasource/transaction manager. `readOnly = true` expresses read-transaction intent; it does not automatically guarantee all statements see an immutable snapshot on every database.

The Mapper injected in the field is a framework Mapper bean, not a raw Mapper created and detached from a session. `SqlSessionTemplate` manages selecting the session for the current transaction. Thus, keeping this bean in a service under normal configuration is valid; do not equate it with caching a raw Mapper. See the [SqlSessionTemplate documentation](https://mybatis.org/spring/sqlsession.html).

Do not open another raw session inside the DTO conversion function expecting it to join the active read transaction. The converter's purpose is finalizing data within the scope already managed by the service.

## 8. Choose a fetching strategy based on data actually needed

A DTO is not an excuse to load an entire graph only to discard most of it. You can select a suitable strategy right from the query:

| Need | Read approach worth considering |
|---|---|
| One detail needs customer and a few relations | Load deliberately in the service, then build a DTO |
| Screen only needs customer name | Join projection selecting only the required columns |
| List of many orders and order lines | Read by key set, group results, control N+1 |
| Relation is always used in the use case | Eager mapping or a dedicated query serving that case |
| Relation is rarely used inside a controlled scope | Lazy can be useful if loading timing is verified |

Making every relation eager can increase data volume and query count. Keeping every relation lazy and letting the serializer decide makes cost unpredictable. What needs to be chosen is the data contract for each use case.

With nested selects, a list of `N` parent records where every element's relation is accessed can still lead to N+1 queries. Lazy only defers loading; it does not automatically batch keys into one query.

## 9. Loggers, debuggers, and serializers can trigger loading

Lazy loading does not only occur on an obvious business-code line calling a getter. These operations can access properties or fire triggers:

- Printing the entire object with `toString()`.
- A serializer invoking getters to produce JSON.
- A debugger automatically expanding or evaluating objects.
- `equals`/`hashCode` implemented based on relations.
- Placing the object into a data structure that invokes those methods.

MyBatis has `aggressiveLazyLoading` and `lazyLoadTriggerMethods` settings. They affect loading behavior, so control them when counting queries or diagnosing lazy loading. See [lazy loading configuration](https://mybatis.org/mybatis-3/configuration.html#settings).

Do not use `toString()` as a trick to "initialize the whole graph" before closing the session. It depends on configuration, may load more than needed, and obscures the data contract the response actually requires.

When testing SQL execution timing, record query counts before printing or serializing objects. Otherwise, the act of observing can alter the behavior being measured.

## 10. Caches, queues, and async tasks need explicit data

Do not store raw Mappers or raw sessions in caches, HTTP sessions, or job messages. Nor should you assume a serializable object is an independent, stable persistence payload.

When sending work to another thread, prefer one of two contracts:

```text
Send ID + required business context
    -> Task opens its own read/write scope at execution time.

Send a completed snapshot DTO
    -> Task processes the exact data captured when the snapshot was built.
```

These two approaches have different meanings: sending an ID means the task may read newer state; sending a snapshot means the task uses captured data. Choose based on business logic; do not let the decision accidentally depend on a lazy getter.

Raw Mapper scope violation example:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);
    executor.submit(() -> mapper.findById(10L, 100L));
}
```

The task may run after close or concurrently with the session-owning thread. Each task needs resources for its own work scope, rather than capturing a raw Mapper from the calling task.

That a lazy loader can create another executor when switching threads does not make the whole mutable graph safe for concurrent access. With Spring, thread-bound transactions also do not automatically follow into a new task.

## 11. Do not extend sessions just to postpone data design

Keeping a session open until response rendering can cause queries to fire at the UI layer, hold resources longer, and make database errors appear late. An intentional architecture can define a broader read scope, provided query counts, transactions, and resource-closing responsibilities are well understood.

In most query services with a clear response contract, the easiest path to control is finishing data retrieval in the service. Do not let controllers, templates, serializers, or logging tasks implicitly decide what data must be loaded.

If a response is too large to load entirely into memory, design streaming/chunking or a `Cursor` with an explicit resource scope. Do not return an unconsumed read cursor after closing the session expecting it to behave like a complete list.

Closing sessions on time and returning completed data complement each other. Do not sacrifice resource cleanup to mask an unclear lazy contract.

## 12. Verifying data boundaries and query timing

A useful verification goal is: after the service returns a DTO, reading or serializing the DTO produces no additional SQL.

| Scenario | What to observe |
|---|---|
| Raw Mapper called after close in a test fixture | Out-of-scope proxy usage is caught |
| Reading only already-present scalar fields | Does not load unintended relations under the chosen config |
| Accessing customer inside the service | Relation SQL runs within the managed read scope |
| Serializing OrderResponse after service | No new queries are emitted |
| No matching customer | DTO represents null or alternative state per contract |
| Logger/debugger touches lazy graph | Triggers changing query counts are recognized |
| List of many parent records | Count queries to detect N+1 |
| Passing to another thread | Does not capture raw Mapper or incomplete graph |
| Data modified between parent and child reads | Meets the consistency level the product requires |
| Caching response payload | Does not store unloaded proxies or persistence resources |

Do not write tests assuming every lazy access after close must throw the same exception; behavior depends on configuration and ability to open a new executor. Instead, verify the application contract: where SQL runs, whether results are complete, and whether any query leaks outside service scope.

Mocking a Mapper cannot reproduce lazy proxies or session context. Use a real MyBatis configuration, control caches, and observe queries along the actual integration path in use.

Boundaries should be clear on both sides: execution proxies stay with their session management mechanism, while data passed outward is already prepared for the consumer. Organizing things this way lets MyBatis keep control of SQL without the application depending on hidden loads beyond the session lifecycle.