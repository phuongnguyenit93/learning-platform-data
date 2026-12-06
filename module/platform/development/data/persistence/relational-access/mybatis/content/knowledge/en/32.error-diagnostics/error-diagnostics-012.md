# Cursor or Lazy-Loaded Relation Used After Resource Closure

A mapper method returning an object does not mean all underlying data has been read. A `Cursor` still reads subsequent rows from JDBC; a lazy relation may not have run its secondary query until a getter is invoked. If resources or transaction context have already ended, using them in an outer caller can fail or execute queries in an unintended context.

This lesson belongs to the **Error Diagnostics** chapter of the **MYBATIS** module. The goal is to distinguish cursor lifecycle from lazy-loading mechanics, identify where `SqlSession` closes, and design data reading so SQL, result mapping, and transactions have clear scopes in Java and Spring Boot.

## 1. Not all mapper results share the same lifecycle

| Result | What has usually happened when method returns? | What may still be pending? |
| --- | --- | --- |
| `List<UserRow>` without lazy mapping | Query rows have been read and mapped | Application processing on already-loaded data |
| `Cursor<UserRow>` | A cursor handle exists to iterate results | Reading further rows from the ResultSet |
| Object with lazy nested select | Root object has been constructed | Relation query when triggered |
| Fully constructed DTO | Needed values have been copied into DTO | No relation loading needed if DTO holds no proxy/cursor |

A `List` can still hold objects with lazy relations. Materializing the outer list does not automatically materialize every nested relation inside.

Also separate two mechanisms:

- **Cursor** depends directly on live JDBC resources to continue iteration.
- **Lazy relation** depends on a deferred loader. Under certain conditions, MyBatis can open a new executor and transaction to load after the original executor closed; that does not guarantee keeping the original context.

Therefore, do not mechanically conclude "closing the session guarantees every lazy getter throws". With lazy loading, both failures and silent queries running in a different context can happen.

## 2. Lifecycle of a Cursor

MyBatis `Cursor` implements `Iterable` and can be closed via `close()`. It lets applications consume results progressively rather than loading everything into a list upfront.

Involved resources normally include:

```text
SqlSession
  -> Executor
     -> JDBC Connection / Statement
        -> ResultSet
           -> Cursor iterating
```

Closing the session or underlying resources can prevent the cursor from reading further. Closing the cursor also releases reading resources tied to it per the implementation.

Messages you may see, depending on version and driver:

```text
A Cursor is already closed.
```

```text
ResultSet is closed
```

```text
Statement is closed
```

If all data has been copied into standalone DTOs before resource closure, using those DTOs is no longer cursor iteration. Distinguish the two cases when reading code.

### Cursor state flags do not replace lifecycle design

`Cursor` exposes `isOpen()`, `isConsumed()`, and `getCurrentIndex()`. They are useful for observation, not for "keeping resources alive".

In particular, in the default implementation, a newly created cursor may not yet be in the open-reading state until iteration begins. Thus, `isOpen() == false` right after creation does not by itself prove the session was already closed. Consider both timing and consumption state.

Nor is a cursor an arbitrarily repeatable collection. Some implementations allow only a single iterator; errors about not opening multiple iterators are cursor-usage bugs, distinct from closed-resource errors.

## 3. Anti-pattern: returning a cursor out of try-with-resources

```java
public Cursor<UserRow> openUsers(long tenantId) {
    try (SqlSession session = sqlSessionFactory.openSession()) {
        return session.getMapper(UserMapper.class).scan(tenantId);
    }
}
```

Even though `return` sits inside the block, Java executes closing `session` before returning control to the caller. The caller receives a cursor with no guaranteed live resources left to iterate.

```java
try (Cursor<UserRow> users = service.openUsers(tenantId)) {
    for (UserRow user : users) {
        export(user);
    }
}
```

Wrapping the cursor in `try` at the caller only closes the cursor. It does not reopen the session already closed inside `openUsers`.

The rule to remember is that **the scope creating the resource must enclose the entire consumption process depending on that resource**.

## 4. Plain MyBatis right way: create and iterate in the same scope

Mapper:

```java
package com.example.user;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.cursor.Cursor;

public interface UserMapper {
    Cursor<UserRow> scan(@Param("tenantId") long tenantId);
}
```

Illustrative XML:

```xml
<select id="scan"
        resultType="com.example.user.UserRow"
        fetchSize="200"
        resultSetType="FORWARD_ONLY">
  SELECT id, display_name AS displayName
  FROM app_user
  WHERE tenant_id = #{tenantId}
  ORDER BY id
</select>
```

Assume `UserRow` has `id` and `displayName` properties with matching mapping paths. `fetchSize` is a driver hint; it does not guarantee the driver streams batches or caps memory at exactly 200 rows. Actual streaming behavior depends on the database, JDBC driver, and connection/transaction configuration.

Consumption:

```java
public long processUsers(long tenantId, Consumer<UserRow> consumer) {
    long count = 0;

    try (SqlSession session = sqlSessionFactory.openSession();
         Cursor<UserRow> users = session.getMapper(UserMapper.class)
             .scan(tenantId)) {

        for (UserRow user : users) {
            consumer.accept(user);
            count++;
        }
    }
    return count;
}
```

The example uses `java.util.function.Consumer`, `org.apache.ibatis.session.SqlSession`, and `org.apache.ibatis.cursor.Cursor`. `sqlSessionFactory` is a dependency provided to the class.

Resources close in reverse order: cursor first, session second. If the consumer throws or the loop exits early, the block still closes resources.

The consumer is invoked directly within that scope. If the consumer pushes an object with lazy relations into a queue for later processing, deferred work can still escape the intended lifecycle; when passing data onward, pass DTOs that already contain all needed values.

## 5. Spring Boot: the transaction must enclose the entire loop

When a mapper runs through MyBatis-Spring without an enclosing transaction, the session for the mapper call can close as soon as the call finishes. Returning a `Cursor` and iterating it later in a caller service or controller is a common bug source.

A suitable pattern keeps the entire iteration inside a transactional service method:

```java
@Service
public class UserExportService {
    private final UserMapper userMapper;

    public UserExportService(UserMapper userMapper) {
        this.userMapper = userMapper;
    }

    @Transactional(readOnly = true)
    public long processUsers(long tenantId, Consumer<UserRow> consumer) {
        long count = 0;
        try (Cursor<UserRow> users = userMapper.scan(tenantId)) {
            for (UserRow user : users) {
                consumer.accept(user);
                count++;
            }
        }
        return count;
    }
}
```

Annotations belong to Spring; remaining types match the prior example. This pattern assumes the mapper, `SqlSessionFactory`, datasource, and transaction manager are properly wired under MyBatis-Spring configuration.

Three conditions to verify:

1. The method actually executes through Spring's transaction management, typically via a bean proxy call.
2. Iteration occurs on the same thread and before the transactional method exits.
3. The transaction manager manages the exact datasource used by the mapper's factory.

Under standard proxy behavior, calling a `@Transactional` method from another method on the same instance does not trigger transaction advice the way an external call through the proxy does. Never judge solely by the presence of the annotation whether a transaction is active.

Do not manually close `SqlSessionTemplate` or manage commits on a Spring-managed session yourself. Under standard MyBatis-Spring configuration, let the transaction manager govern the session/transaction and close only the cursor within the consumption scope.

### Putting @Transactional on a method returning a cursor is still insufficient

```java
@Transactional(readOnly = true)
public Cursor<UserRow> openUsers(long tenantId) {
    return userMapper.scan(tenantId);
}
```

If this method itself is the transaction boundary and the caller begins iterating only after it returns, the transaction has already ended. The annotation holds resources open for execution inside the method, not automatically through the end of the caller's loop.

If a real outer transaction is active and encloses the caller, behavior may differ. Inspect the actual end-to-end transaction boundaries rather than drawing conclusions from one method alone.

## 6. Streams, HTTP streaming, and async tasks

Deferred APIs often hide when data is actually read:

```java
@Transactional(readOnly = true)
public Stream<UserRow> streamUsers(long tenantId) {
    // Returns a lazy stream backed by a cursor.
    return createStreamFromCursor(userMapper.scan(tenantId));
}
```

`createStreamFromCursor` is merely an illustrative name for conversion code, not a built-in MyBatis API. The stream's terminal operation can execute after the method has returned. Resources are not protected just because stream creation occurred inside a transaction.

Likewise, HTTP streaming callbacks may run on another thread or after the controller/service returns. In Spring with thread-bound transaction managers, transactions do not follow objects handed off to a new thread.

Design resource acquisition and cursor consumption inside the task that actually reads data. For async tasks, that task must own its own resource scope; never share a plain `SqlSession` or active cursor across threads.

Nor should you keep database connections open while waiting indefinitely for slow clients to download. For large exports, consider paged or keyset reading, generating a file in a background job and then serving the file, depending on consistency requirements and data volume.

## 7. Lazy loading: deferred relation queries

Nested select example:

```xml
<resultMap id="userWithOrders" type="com.example.user.User">
  <id property="id" column="id"/>
  <result property="displayName" column="display_name"/>
  <collection property="orders"
              ofType="com.example.order.Order"
              column="id"
              select="com.example.order.OrderMapper.findByUserId"
              fetchType="lazy"/>
</resultMap>
```

In this example, `User` has a compatible `orders` property. When MyBatis uses lazy loading for this mapping, the order list may not be loaded together with the initial user query.

```java
User user = userMapper.findWithOrders(id);
// An eligible access can trigger the nested select.
List<Order> orders = user.getOrders();
```

Triggering the query also depends on proxy configuration, `lazyLoadingEnabled`, `aggressiveLazyLoading`, `lazyLoadTriggerMethods`, and the specific mapping. Do not assume only `getOrders()` triggers loading. Serializers, debuggers, `toString()`, `equals()`, or logging code can also touch the proxy depending on configuration.

Thus, the point where a getter appears in business code may not be the first moment the relation actually loads.

## 8. Lazy loading after session closure: may fail or open a new context

MyBatis includes a deferred result-loader mechanism. When the original executor is closed, or loading happens on another thread under relevant conditions, the loader may construct a new executor from the configured environment, datasource, and transaction factory to run the query.

Important consequences:

- Not every lazy access outside a session throws a closed-connection error.
- One successful access does not prove it ran inside the original transaction.
- Connections, data snapshots, caches, and datasource routing context may differ.
- Loading may fail if no suitable environment/datasource exists or required context is gone.

Business example:

1. In transaction A, read user details.
2. Transaction A finishes.
3. Another transaction modifies orders.
4. During response serialization, the lazy query reads the orders list.

The response can combine user info from an earlier point in time with orders from a later point. Having zero exceptions does not rule out consistency bugs.

If datasources are routed by tenant or request/thread-bound metadata, delayed loading requires extra scrutiny of the active context. Never rely on proxies to implicitly reconstruct all context from the initial read.

Treat lazy loading as a mechanism that executes deferred queries requiring explicit management, not a guarantee that data is already self-contained inside a POJO.

## 9. Preparing data before leaving the access scope

### 9.1. Build complete DTOs in the service

```java
@Transactional(readOnly = true)
public UserDetailsDto getDetails(long id) {
    User user = userMapper.findWithOrders(id);
    if (user == null) {
        throw new UserNotFoundException(id);
    }

    List<OrderDto> orders = user.getOrders().stream()
        .map(order -> new OrderDto(order.getId(), order.getTotal()))
        .toList();

    return new UserDetailsDto(
        user.getId(), user.getDisplayName(), orders
    );
}
```

The DTOs and exception here are application types. The example assumes the mapping returns a non-null collection per contract or the application handles null explicitly.

DTO construction happens inside the transaction and copies required values. The DTO retains no `Cursor`, lazy proxy, or child objects carrying deferred relations that the response layer might trigger later.

Do not simply call one getter to "initialize" and return the whole entity graph if a serializer traverses additional unloaded relations.

### 9.2. Choose query strategy per use case

| Need | Suitable option |
| --- | --- |
| Single small entity needing relations | Load needed relations intentionally inside service |
| List needing the same relation for many items | Batch query by id set or appropriate JOIN |
| API needing only a few columns | Mapper returns DTO projection directly |
| Scanning large datasets | Cursor within resource scope, or paged/keyset reads |
| Response not needing relations | DTO omits those relations |

Switching every relation to eager loading can stop late queries while introducing N+1 queries, row multiplication in JOINs, or memory bloat. Choose based on data contracts and actual query counts.

With a cursor yielding objects that have lazy relations, accessing relations inside the loop can fire secondary queries while the main ResultSet is still open. Whether a connection supports concurrent statements in that setup depends on the driver/database, and it easily causes N+1 queries. Prefer projections, batched lookups, or suited read flows instead of assuming that combination always behaves well.

## 10. Diagnosing an error occurring after a method returns

### Step 1: Identify which object holds deferred work

Is it a cursor, a stream wrapping a cursor, a bean with lazy relations, or a callback? Do not judge merely from a `List` return type or familiar DTO class name; inspect contents and mappings.

### Step 2: Plot creation, closure, and usage points

```text
t0: open session / begin transaction
 t1: call mapper, receive cursor or object with lazy relations
 t2: method returns, resource/transaction ends
 t3: caller iterates cursor or serializer invokes getter
```

If resource-dependent work happens at `t3`, determine how it accesses data. For cursors, the old session is generally unusable. For lazy relations, check whether a new query fires in a different context.

### Step 3: Read the cause chain

Distinguish:

- Cursor already closed.
- ResultSet/statement/connection already closed.
- Failure creating executor or acquiring connection for lazy load.
- SQL error inside the nested select even though resource lifecycle was intact.
- Mapping error while reading rows, not a session error.

Do not blame every exception thrown inside `getOrders()` on session closure. The getter may simply be where a broken SQL query gets triggered.

### Step 4: Verify actual transaction and thread

Record trace ID, task name, thread name, datasource/factory, and begin/end points at appropriate log levels. Check whether calls crossed a proxy and whether callbacks were deferred or moved across threads.

Spring transaction diagnostic APIs can inspect status, yet a "transaction active" flag alone does not prove the right datasource participated. Check multi-datasource configuration if the app uses multiple datasources.

### Step 5: Fix the scope and verify data

Move consumption inside the resource scope, or materialize required data before exiting. Then inspect query count, row count, data consistency, and connection hold times. Absence of exceptions is insufficient if the fix introduces N+1 queries or holds connections too long.

## 11. Testing lifecycles meaningfully

A solid test suite should cover these cases:

| Case | What to confirm |
| --- | --- |
| Iterating cursor inside session | Reads all rows and closes resources |
| Stopping loop early | Cursor and session still close |
| Consumer throws error | No connection leak, error propagates cleanly |
| Spring method enclosing full loop | Transaction remains active throughout iteration |
| Method merely returning cursor | Catches designs crossing resource boundaries |
| Serializing DTO outside service | Zero unexpected lazy queries triggered |
| Handing off task to another thread | Task establishes its own valid resource scope |
| Large dataset | Memory and connection duration suit the real driver |

For lazy loading, tests should observe SQL or query counters to see when relation queries execute. Do not assert only "getter does not throw", as it may have opened a fresh query outside the intended transaction.

Beware tests wrapped in `@Transactional`: the test transaction can stay alive past the service call, hiding bugs production hits when the service returns. Design tests that reproduce transaction termination before callers or serializers use the result.

Similarly, debuggers can accidentally trigger lazy loads while inspecting variables. Verify loading timing using SQL observation and controlled test code rather than variable watches alone.

## 12. Fixes that usually miss the real issue

- Keeping sessions open arbitrarily until request end without clear ownership of when and who closes them.
- Returning a cursor from a transactional method and assuming the annotation stays active with the cursor.
- Passing a cursor or plain session to another executor thread for iteration.
- Calling `toString()` hoping all lazy relations got loaded.
- Switching all relations to eager without checking query counts or result sizes.
- Materializing huge datasets into a list solely to avoid lifecycle errors, blowing memory budgets.
- Relying on MyBatis opening a new executor while assuming data stays in the same snapshot/transaction.

Good fixes start from the use-case contract: which data must be ready before the method exits, which work needs streaming, which resource must enclose that work, and who owns closing it.

Cursors must be consumed while reading resources remain live. Lazy relations must be intentionally loaded prior to consistency boundaries, or replaced by explicit queries/DTOs. Both rules prevent closed-resource failures and hidden late queries in MyBatis applications.