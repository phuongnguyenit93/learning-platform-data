# readOnly Mode and Value Copying in Mutable Caches

When enabling the second-level cache for a MyBatis mapper, an important question arises: do readers receive the exact same Java object, or does each receive a copy? The `readOnly` attribute of `<cache>` determines this policy for the default cache mechanism.

`readOnly="true"` requires the application to treat results as read-only data and allows the cache to share objects. `readOnly="false"`, which is also the default value, uses copying via Java serialization to prevent one consumer from mutating an object fetched from cache and thereby altering the data received by another consumer.

The naming can be misleading: `readOnly=true` does not automatically make Java objects immutable; nor does `readOnly=false` make MyBatis automatically persist object mutations to the database. This lesson focuses on object ownership, copy timing, and how to choose the appropriate configuration.

## 1. Scope of `readOnly`

XML configuration:

```xml
<mapper namespace="com.example.persistence.ProductMapper">
    <cache readOnly="false"/>

    <select id="findById" resultType="com.example.domain.Product">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

This attribute belongs to the mapper namespace's **second-level cache**. It does not control:

- The local cache of a `SqlSession`.
- Read-only mode of the JDBC connection.
- Write privileges of the database user account.
- Spring's `@Transactional(readOnly = true)`.
- Whether setters can be invoked on Java objects.

If the namespace has no second-level cache, discussing the namespace cache's copying mode changes nothing for its queries. Statements must also be allowed to use the cache and meet the corresponding usage conditions.

The explanations below assume the standard cache assembled by MyBatis. With a custom cache `type` or external caching system, inspect the actual storage mechanism and decorators; do not assume every implementation follows the same serialization policy.

## 2. What Do the Two Modes Mean?

| XML Configuration | Behavior with Standard Cache | Consequence for Application |
|---|---|---|
| `readOnly="true"` | Does not use a serialization-copying wrapper for cached values | Can share the same object graph across readers; application must keep data read-only |
| `readOnly="false"` | Uses a read/write cache mechanism with serialization | Values read from cache are reconstructed from serialized data; the object graph must be serializable |

In MyBatis documentation and code, you may encounter the name **read/write cache** for `readOnly=false`. This name refers to the caller's ability to mutate its copy of a cached value without directly altering the shared stored copy. It does not turn the cache into a store for business mutations.

With the default configuration:

```xml
<cache/>
```

the copying policy can be understood as equivalent to:

```xml
<cache readOnly="false"/>
```

## 3. `readOnly=true`: Fast Sharing, Yet Requires Immutable Data

Example cache storing product read results:

```xml
<cache readOnly="true"/>
```

When multiple sessions hit the same second-level cache entry, results can reference the exact same Java objects held in the cache. The cache does not need to serialize and reconstruct a separate copy for each read.

```mermaid
flowchart LR
    Cache[One object graph in cache] --> A[Session A reads]
    Cache --> B[Session B reads]
    Cache --> C[Session C reads]
    B --> M[Mutates a shared object]
    M --> Cache
```

If results are truly immutable, sharing references is a sensible choice. If results have setters or contain mutable collections, it can cause cross-request data corruption bugs.

### 3.1. Example of Data Being Mutated in Cache Memory

Suppose the cache has been warmed with a read and appropriate session/transaction completion:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    mapper.findById(10L);
    session.commit();
}
```

Session B reads from cache and mutates the object for display:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product product = mapper.findById(10L);
    product.setName("Temporary name for screen B");

    // Does not run UPDATE.
    session.commit();
}
```

Session C afterwards may receive the name modified in memory:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    Product product = session.getMapper(ProductMapper.class).findById(10L);
    System.out.println(product.getName());
    session.commit();
}
```

This can happen even though the name in the database never changed. The sessions shared a reference from the second-level cache that was mutated by application code.

Calling commit in the example does not make MyBatis detect setters and generate SQL. It merely represents an explicit transaction/session lifecycle; the cause of the cache change is that the shared object was mutated directly.

### 3.2. Closing the Session Does Not Reclaim Returned Objects

If application code still holds a reference to the shared object, closing the session does not invalidate that reference. A UI layer, background task, or later code path can still mutate the object and alter the cached value as long as that object remains in the cache.

Therefore, merely agreeing “do not mutate inside the DAO” is insufficient. The entire path of the result must honor the read-only contract, or the returning layer must create a copy before handing it to code allowed to mutate it.

## 4. `readOnly=false`: Copying via Java Serialization

With the standard cache:

```xml
<cache readOnly="false"/>
```

MyBatis uses a copying decorator, commonly known via `SerializedCache`. Primary operation:

1. When publishing a value to the cache, the value is serialized into binary data.
2. The underlying cache holds that serialized representation.
3. On a cache hit, MyBatis deserializes it to construct a returned object graph.

```mermaid
flowchart LR
    Q[Java result to cache] --> S[Serialization]
    S --> Bytes[Binary data in cache]
    Bytes --> D1[Deserialization for read A]
    Bytes --> D2[Deserialization for read B]
    D1 --> A[Object graph A]
    D2 --> B[Object graph B]
```

If consumer A mutates a property on the object reconstructed from cache, the binary representation held by the cache does not change along with that setter. Consumer B can receive a different object graph, reconstructed from the stored value.

### 4.1. Example Where Modifying a Copy Does Not Alter Shared Cache Value

After warming the cache with the name `Bàn phím`:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    Product product = session.getMapper(ProductMapper.class).findById(10L);
    product.setName("Temporary name used only in B");
    session.commit();
}
```

A new session hitting the same cache entry will typically still receive the name `Bàn phím`, because modifying the deserialized object does not alter the byte array stored in cache.

This is object isolation at the cache layer, not an automatic rollback mechanism for all Java variables and not a business data update.

### 4.2. Does Not Call `clone()` on Entities

The default mechanism does not require domain classes to implement `Cloneable`, does not rely on an application-written `clone()` method, and does not just copy a few fields directly.

Java serialization traverses serializable objects in the object graph. Exact behavior is also governed by `transient`, custom serialization methods, and Java serialization rules. Therefore, understand it as a copy under the serialization contract, not a promise to copy arbitrary runtime state of any object.

## 5. `Serializable` Must Hold for the Entire Object Graph

Result object example:

```java
package com.example.domain;

import java.io.Serializable;
import java.math.BigDecimal;

public class Product implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long id;
    private String name;
    private BigDecimal price;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }
}
```

`Long`, `String`, and `BigDecimal` support standard serialization, so the example fits the default read/write cache.

Yet simply adding `implements Serializable` to the root class may not be enough:

```java
public class ProductDetail implements java.io.Serializable {
    private static final long serialVersionUID = 1L;

    private Category category;
    // If Category is not serializable, the object graph can still fail.
}
```

Child objects reached by serialization must also support serialization properly. Inspect:

- Nested entities or DTOs.
- Elements inside `List`, `Set`, `Map`.
- Concrete collection classes held inside the object.
- Proxies, lazy loaders, or auxiliary fields added by frameworks.
- Fields referencing resources such as connections, streams, or services.

Do not place runtime resources into cached DTOs. An independent, clearly scoped data DTO is usually much easier to control than a large graph tied to infrastructure.

### 5.1. `transient` Is Not the Fix for Every Serialization Error

You can mark a field `transient` to exclude it from default serialization. After deserialization, that field typically loses its previous value unless custom reconstruction logic exists.

If the field holds business data that must be returned, marking it `transient` just to silence exceptions will alter the content retrieved from cache. Decide based on data semantics, not merely whether serialization runs without crashing.

### 5.2. Records Still Need the Serialization Contract When Using This Mechanism

A record used as a DTO is not automatically serializable merely because it is a record. When the read/write cache needs Java serialization, declare and ensure compatible components:

```java
public record ProductSnapshot(
        Long id,
        String name,
        java.math.BigDecimal price
) implements java.io.Serializable {
}
```

The record example assumes a Java version supporting records. Choosing a record primarily expresses property-level immutability; it does not replace the requirements of the cache being used.

## 6. Copy Timing: Watch Out for Cache-Miss Results Before Commit

`readOnly=false` does not guarantee that a result is snapshotted into a copy the instant a SELECT statement returns.

MyBatis manages the second-level cache via a transactional cache mechanism. A newly read result can be held pending publication into the cache until the session/transaction completes. With the standard mechanism, serialization happens when the value is put into the underlying cache.

Consider a cache miss:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product product = mapper.findById(10L); // Cache miss, reads DB.
    product.setName("Name modified before cache publication");

    session.commit();
}
```

If the pending-publication result holds the same reference as the object just mutated, the value serialized during publication may already contain the new in-memory name. Later reads can receive that value even though no UPDATE ever changed the name in the database.

Thus, the protection provided by `readOnly=false` applies clearly to **values already stored in cache and read back as copies**. It does not allow application code to freely mutate cache-miss results before publication time without affecting what gets cached.

A safe design is treating data returned by mappers as read data, then creating a dedicated DTO or copy before mutating for display, computation, or preparing update commands.

## 7. Local Cache Is Not Copied Merely Because `readOnly=false`

Configuring `<cache readOnly="false"/>` does not change the reference-retaining policy of the local cache within a `SqlSession`.

Suppose a query goes down to the local executor and the result is held there:

```java
Product first = mapper.findById(10L);
first.setName("Name modified only in session");
Product second = mapper.findById(10L);
```

If the second call reads from the local cache, `second` can observe changes on the same object. You cannot deduce that every mapper call in the same session always receives an independent copy just because the second-level cache uses read/write mode.

The actual execution path depends on whether the call hits the second-level cache or goes down to the local cache. The accurate phrasing is: `readOnly` controls the storage and retrieval mechanism of the standard second-level cache; it does not promise “every mapper result is isolated.”

| Result Source | Does Second-Level Cache `readOnly=false` Guarantee Copying Here? |
|---|---|
| Standard second-level cache already populated | Has serialization/deserialization mechanism per configuration |
| Session local cache | Does not impose a copying policy on the local cache |
| Newly read result straight from JDBC | Does not snapshot a copy by default before returning |
| Custom cache | Must inspect actual implementation mechanism |

If the application needs to avoid keeping local cache across independent calls, consider `localCacheScope=STATEMENT`. That is a separate decision from `readOnly` and still does not make result objects immutable.

## 8. Read-Only Cache and Thread Safety

The standard cache can use wrappers to synchronize internal map reads/writes. That does not automatically make all cached objects thread-safe.

With `readOnly=true`, two threads can simultaneously hold a `Product` with setters. If one thread modifies the name and another modifies the price, the application can encounter inconsistent state, lost in-memory updates, or observe data at unintended moments.

The lock protecting cache map retrieval is normally not held throughout the entire time application code uses the object. Therefore, you cannot rely on the cache “being synchronized” to freely mutate shared data.

With genuinely read-only data, sharing immutable object graphs greatly reduces this class of bugs. Yet immutability must cover all reachable state, not only direct fields of the root class.

## 9. Shallow Immutability vs. Deep Immutability

A record containing a collection is not necessarily deeply immutable:

```java
public record CategoryView(Long id, java.util.List<String> labels) {
}
```

Callers can still do:

```java
category.labels().add("New label");
```

if `labels` is a mutable list. When using `readOnly=true`, that mutation can affect everyone sharing the same graph.

A stricter option is creating an unmodifiable copy when constructing the DTO:

```java
public record CategoryView(Long id, java.util.List<String> labels) {
    public CategoryView {
        labels = java.util.List.copyOf(labels);
    }
}
```

In this example, elements are `String`, which is inherently immutable. If the list contains mutable child objects with setters, `List.copyOf` alone still does not provide deep immutability for the elements.

Similarly, `Collections.unmodifiableList` is a view disallowing mutation through that view itself; if another place still holds a mutable backing list, data can still change. Control ownership of both collections and elements when choosing reference sharing.

MyBatis can also cache entire result collections internally. Not just entities—mutating returned lists must also respect the ownership contract of the active query and cache path.

## 10. Annotation Configuration Uses Opposite Naming from XML

In XML:

```xml
<cache readOnly="true"/>
```

In annotations, the corresponding attribute of `@CacheNamespace` is **`readWrite`**:

```java
@org.apache.ibatis.annotations.CacheNamespace(readWrite = false)
public interface CategoryMapper {
    // Statements reading immutable categories.
}
```

Comparison table:

| XML | Annotation | Meaning |
|---|---|---|
| `readOnly="true"` | `readWrite = false` | Allows value sharing; disables default read/write copying |
| `readOnly="false"` | `readWrite = true` | Uses default read/write copying policy |

This naming difference easily causes inverted configuration. Do not set `readWrite=false` thinking it increases protection for mutable objects; in the standard mechanism, it removes that copying layer.

If a namespace uses `cache-ref` or an annotation referencing another namespace's cache, the copying policy belongs to the cache actually referenced. Inspect the target cache definition rather than only looking at the mapper file executing the SELECT.

## 11. Do Not Confuse with Spring `@Transactional(readOnly=true)`

These two configurations are not interchangeable:

```xml
<cache readOnly="true"/>
```

```java
@org.springframework.transaction.annotation.Transactional(readOnly = true)
public Product getProduct(long id) {
    return productMapper.findById(id);
}
```

Spring's annotation describes transaction attributes and may be used by the transaction manager, driver, or database as appropriate. It does not create immutable DTOs, forbid setters on results, or configure `SerializedCache`.

Conversely, `readOnly=true` on a cache does not forbid running mapper updates and does not turn the connection read-only. DML still has its own transaction and cache invalidation rules.

In Spring applications, do not call `commit()` or `close()` on `SqlSessionTemplate` to control copying. Let MyBatis-Spring and the transaction manager handle session lifecycle; design object ownership at service/API boundaries.

## 12. Copying Cost and How to Evaluate It

Serialization is not free. A large cached result can require:

- CPU to convert the object graph to binary data.
- Memory for the serialized representation.
- CPU and object allocations during deserialization.
- Garbage collection for short-lived copies created under heavy reads.

Cost generally scales with graph size and complexity. Do not assume a “cache hit” is always cheaper than a very small query for every result shape.

On the other hand, removing copying to switch to `readOnly=true` can introduce hard-to-reproduce shared-state bugs. Only switch after verifying data immutability or establishing application-controlled copy boundaries.

Manageable improvements include:

1. Caching compact DTOs containing only data needed by the use case.
2. Avoiding overly deep graphs and unbounded collections.
3. Selecting queries that genuinely have high reuse likelihood.
4. Measuring cache hit latency, serialization time, and allocation rates with realistic data.
5. Reviewing immutability before opting for reference sharing.

Entry count does not translate directly into a fixed object count or memory footprint. One entry can be a list containing many records and many related objects.

## 13. Typical Design Choices

| Case | Option to Consider |
|---|---|
| Small catalog, deeply immutable results, very heavy reads | `readOnly=true` can fit after auditing all usage paths |
| DTO with setters, readers often create variants for display | Keep `readOnly=false`, and copy before mutating newly read results |
| Results with proxies or non-serializable fields | Design an independent DTO or skip second-level cache for this query |
| Large graph, high copying overhead | Trim results, measure real load, re-evaluate cache scope |
| Continuously changing data or many external write paths | Evaluate consistency and invalidation policy before enabling cache |
| Custom or distributed cache | Inspect the actual implementation's serialization, copying, and object-sharing mechanism |

Not every query needs second-level caching. When consistency management and copying overhead outweigh the benefit, keeping the query out of the second-level cache can be the sound choice.

## 14. Testing Object Isolation Across Multiple Sessions

To test `readOnly`, distinguish second-level cache hits from local cache hits. A meaningful test structure includes:

1. Prepare a record with a known name in the database.
2. Clear or isolate the cache under test.
3. Session A reads and commits explicitly to warm the second-level cache.
4. Close A, open session B, and confirm the query reads from the second-level cache.
5. B mutates an object property without calling mapper DML.
6. Open session C to read again.
7. Query the database directly or via a cache-bypassing path to cross-check.

Expectations to distinguish:

| Mode | Observable Outcome When B Mutates a Cached Object |
|---|---|
| `readOnly=true` with mutable object | C may see the change in shared memory, while DB retains original value |
| `readOnly=false` with properly serializable graph | C receives data from the cached copy, not automatically seeing B's copy setter |

Add a separate test for **cache miss then mutate before commit**. That case confirms read/write cache does not replace controlling result ownership right when the mapper returns it.

Other helpful tests:

- DTO containing a non-`Serializable` child object to catch graph errors.
- `transient` field with business significance, to verify data after reading from cache.
- Two calls in the same session to distinguish local cache.
- Collection containing mutable elements, to verify deep immutability.

Do not rely solely on `equals()` to verify copying: two valid copies can be equal in data. Observe the effect of a controlled mutation while also verifying cache hits and database state.

If a test runs inside an auto-rolling-back Spring transaction, the cache may not be published at the expected time. Actively create explicit transaction boundaries or verify through completed service calls.

## 15. Practical Principles

Choose `readOnly` based on object graph mutability permissions, not just the name or a desire to cut latency. With the standard cache, `readOnly=false` provides serialization-based copying and requires a serializable graph; `readOnly=true` avoids copying by allowing value sharing, so data must be used as immutable.

In both modes, MyBatis does not persist setters to the database automatically, the local cache still behaves independently, and newly read results may be published to cache afterward. An easily maintainable design keeps mapper-returned data in a read-only role, constructs separate objects when transformations are needed, and uses explicit SQL for business changes.